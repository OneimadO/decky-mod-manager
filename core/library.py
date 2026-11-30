"""Read-only game discovery. No commands, no filesystem crawling, no launcher writes."""
from pathlib import Path
import hashlib, json, os, re, sqlite3, struct, tempfile

MAX_FILE=16*1024*1024
MAX_ROWS=5000

def load_bytes(p):
    with p.open("rb") as f:
        data=f.read(MAX_FILE+1)
    if len(data)>MAX_FILE:raise ValueError("Fichier de catalogue trop volumineux")
    return data

def load_json(p):
    return json.loads(load_bytes(p))

def vdf_text(p):
    # KeyValues text, with quoted strings, comments and unquoted atoms.
    tokens=re.compile(r'//[^\n]*|"(?:\\.|[^"\\])*"|[{}]|[^\s{}"]+')
    seq=[m.group() for m in tokens.finditer(load_bytes(p).decode("utf-8-sig","replace")) if not m.group().startswith("//")]
    i=0
    def atom(t):
        return re.sub(r'\\(["\\])',r'\1',t[1:-1]) if t.startswith('"') else t
    def read(depth=0):
        nonlocal i
        if depth>24:raise ValueError("VDF trop imbriqué")
        obj={}
        while i<len(seq):
            token=seq[i];i+=1
            if token=="}":
                if not depth:raise ValueError("VDF invalide")
                return obj
            if token=="{" or i>=len(seq):raise ValueError("VDF invalide")
            val=seq[i];i+=1
            if val=="}":raise ValueError("VDF invalide")
            obj[atom(token)]=read(depth+1) if val=="{" else atom(val)
        if depth:raise ValueError("VDF tronqué")
        return obj
    return read()

def vdf_binary(data):
    """Bounded Valve binary KeyValues parser for shortcuts.vdf (including integer AppIDs)."""
    pos=0; items=0
    def take(n):
        nonlocal pos
        if pos+n>len(data):raise ValueError("Raccourcis VDF tronqués")
        v=data[pos:pos+n];pos+=n;return v
    def string():
        nonlocal pos
        n=data.find(b'\0',pos)
        if n<0 or n-pos>65536:raise ValueError("Chaîne VDF invalide")
        s=data[pos:n].decode("utf-8","replace");pos=n+1;return s
    def read(depth=0):
        nonlocal items
        if depth>24:raise ValueError("VDF trop imbriqué")
        result={}
        while pos<len(data):
            t=take(1)[0]
            if t==8:return result
            key=string();items+=1
            if items>100000:raise ValueError("VDF trop volumineux")
            if t==0:value=read(depth+1)
            elif t==1:value=string()
            elif t==2:value=struct.unpack("<I",take(4))[0]
            elif t in (3,4,6):value=take(4).hex()
            elif t==7:value=struct.unpack("<Q",take(8))[0]
            else:raise ValueError("Type de raccourci non reconnu : "+str(t))
            result[key]=value
        if depth:raise ValueError("VDF tronqué")
        return result
    return read()

def keymap(o):
    return {str(k).casefold():v for k,v in o.items()} if isinstance(o,dict) else {}

def strval(v):
    return v.strip() if isinstance(v,str) else ""

def identifier(*values):
    return hashlib.sha256("\0".join(map(str,values)).encode()).hexdigest()[:24]

def norm_name(name):
    return re.sub(r"[^a-z0-9]+","",str(name).casefold())

def steam_roots(home):
    roots=[home/".local/share/Steam",home/".steam/steam",home/".steam/Steam",home/".var/app/com.valvesoftware.Steam/data/Steam"]
    out=[]
    for p in roots:
        try:
            if (p/"steamapps").is_dir() or (p/"userdata").is_dir():out.append(p.resolve())
        except OSError:pass
    return list(dict.fromkeys(out))

def steam_libraries(home):
    out=[]
    for root in steam_roots(home):
        if (root/"steamapps").is_dir():out.append(root)
        for v in (root/"steamapps/libraryfolders.vdf",root/"config/libraryfolders.vdf"):
            if not v.is_file():continue
            try:
                parsed=keymap(vdf_text(v));entries=parsed.get("libraryfolders",parsed)
                for k,entry in entries.items():
                    if not str(k).isdigit():continue
                    raw=keymap(entry).get("path") if isinstance(entry,dict) else entry
                    if isinstance(raw,str) and Path(raw).is_absolute() and (Path(raw)/"steamapps").is_dir():
                        out.append(Path(raw).resolve())
            except (OSError,ValueError,TypeError,AttributeError):pass
    # Older and manually mounted Deck microSD libraries not yet in libraryfolders.vdf.
    for parent in (Path("/run/media")/home.name,Path("/run/media/deck"),Path("/media")/home.name):
        try:
            for p in parent.iterdir():
                for r in (p,p/"SteamLibrary"):
                    if (r/"steamapps").is_dir():out.append(r.resolve())
        except OSError:pass
    return list(dict.fromkeys(out))

def path_value(value,home):
    s=strval(value)
    if len(s)>=2 and s[0]==s[-1] and s[0] in ('"',"'"):s=s[1:-1]
    if s.startswith("~/"):s=str(home/s[2:])
    # Steam shortcuts may have flags in Exe. Never execute or expand arbitrary commands.
    if not s or "\0" in s or "\n" in s or not Path(s).is_absolute():return None
    try:
        p=Path(s)
        if p.exists():return p.resolve()
    except (OSError,RuntimeError):pass
    return None

def user_game_dir(p,home):
    """Avoid claiming flatpak/launchers, system executables and generic folders as game roots."""
    if not p or not p.is_dir():return False
    allowed=(home,Path("/run/media"),Path("/media"),Path("/mnt"))
    if not any(p!=r and p.is_relative_to(r) for r in allowed):return False
    generic={home/"Games",home/"games",home/"Downloads",home/"Applications",home/"Desktop",home/".local",home/".config",home/".var"}
    if p in generic:return False
    if any(part in ("dosdevices","compatdata","drive_c") for part in p.parts) and p.name in ("pfx","drive_c","Program Files","Program Files (x86)","users"):return False
    return True

def make_row(provider,name,path,external,*,steam=False,appid=None,exe=None,hint=None,path_kind=None,library=None):
    return {"id":identifier(provider,external, str(path) if steam else ""),
            "name":str(name)[:240],"provider":provider,"steam":steam,"appid":appid,
            "path":str(path) if path else None,"executable":str(exe) if exe else None,
            "path_kind":path_kind,"hint":hint,"library":str(library) if library else None,
            "adapter":None,"supported":False,"enabled":False,"can_enable":False}

def steam_apps(home,warnings):
    rows=[]
    for library in steam_libraries(home):
        for p in sorted((library/"steamapps").glob("appmanifest_*.acf"))[:MAX_ROWS]:
            try:
                v=keymap(keymap(vdf_text(p)).get("appstate",{}))
                a=strval(v.get("appid"));name=strval(v.get("name"));d=strval(v.get("installdir"))
                if not a.isdigit() or p.name!=f"appmanifest_{a}.acf" or not d or Path(d).name!=d or d in (".",".."):continue
                base=library/"steamapps/common"/d
                # An ACF without a real install directory is not an installed game.
                if not base.is_dir():continue
                path=base.resolve()
                exe=None;kind="Manifeste Steam"
                if a=="12210":
                    for candidate in (base/"GTAIV/GTAIV.exe",base/"GTAIV.exe"):
                        if candidate.is_file() and candidate.resolve()==candidate:
                            exe=candidate;path=candidate.parent;break
                row=make_row("Steam",name or d,path,a,steam=True,appid=a,exe=exe,path_kind=kind,library=library)
                size=strval(v.get("sizeondisk"))
                if size.isdigit() and len(size)<=16:row["declared_bytes"]=int(size)
                row["install_root"]=str(base.resolve())
                rows.append(row)
            except (OSError,ValueError,RuntimeError,TypeError) as e:warnings.append("Manifeste Steam illisible : "+p.name)
    return rows

def shortcut_apps(home,warnings):
    rows=[]
    for root in steam_roots(home):
        for f in sorted((root/"userdata").glob("*/config/shortcuts.vdf")):
            try:
                v=keymap(vdf_binary(load_bytes(f))).get("shortcuts",{})
                for idx,raw in list(v.items())[:MAX_ROWS]:
                    item=keymap(raw)
                    name=strval(item.get("appname"))
                    if not name:continue
                    exe=path_value(item.get("exe"),home)
                    start=path_value(item.get("startdir"),home)
                    path=None;kind=None;hint=None
                    if exe and exe.is_file() and user_game_dir(exe.parent,home):
                        # A launcher (Lutris/Heroic/etc.) is not the game's install path.
                        wrappers=("flatpak","lutris","heroic","wine","wine64","proton","bash","sh","env","steam","bottles","explorer.exe")
                        if exe.name.casefold() not in wrappers and not exe.name.casefold().startswith(("heroic-","lutris-","proton-")):
                            if exe.suffix.lower() not in (".sh",".desktop",".AppImage".lower()):
                                path=exe.parent;kind="Dossier de l’exécutable"
                                if start and user_game_dir(start,home) and exe.is_relative_to(start):
                                    path=start;kind="Dossier de travail + exécutable"
                    if not path:
                        hint="Le raccourci utilise un lanceur ou un chemin non résolu. Associe le dossier réel du jeu."
                        if start and user_game_dir(start,home):hint+=" Dossier de travail : "+str(start)
                    appid=item.get("appid")
                    ext=str(appid) if isinstance(appid,int) else str(idx)+":"+name
                    row=make_row("Non-Steam · raccourci",name,path,ext,appid=str(appid) if isinstance(appid,int) else None,exe=exe if path else None,hint=hint,path_kind=kind)
                    rows.append(row)
            except (OSError,ValueError,TypeError,AttributeError,RuntimeError) as e:warnings.append("Raccourcis Steam illisibles : "+f.parent.parent.name)
    return rows

def json_entries(v):
    if isinstance(v,list):return [(str(i),x) for i,x in enumerate(v) if isinstance(x,dict)]
    if isinstance(v,dict):
        for k in ("installed","games"):
            if isinstance(v.get(k),(list,dict)):return json_entries(v[k])
        return [(str(k),x) for k,x in v.items() if isinstance(x,dict)]
    return []

def heroic_apps(home,warnings):
    rows=[]
    configs=[home/".config",home/".var/app/com.heroicgameslauncher.hgl/config"]
    for c in configs:
        heroic=c/"heroic"
        candidates=[
           ("Epic / Legendary",c/"legendary/installed.json"),
           ("Epic / Heroic",heroic/"legendaryConfig/legendary/installed.json"),
           ("Epic / Heroic",heroic/"legendaryConfig/legendary/manifests/installed.json"),
           ("GOG / Heroic",heroic/"gog_store/installed.json"),
           ("Amazon / Heroic",heroic/"nile_store/installed.json"),
           ("Amazon / Heroic",heroic/"nileConfig/nile/installed.json")]
        for provider,f in candidates:
            if not f.is_file():continue
            try:
                for ext,raw in json_entries(load_json(f))[:MAX_ROWS]:
                    v=keymap(raw)
                    if v.get("is_dlc") is True:continue
                    path=path_value(v.get("install_path") or v.get("instapp_path") or v.get("installpath"),home)
                    if not path or not user_game_dir(path,home):continue
                    name=strval(v.get("title") or v.get("name") or v.get("app_title")) or path.name
                    appid=strval(v.get("app_name") or v.get("appname")) or ext
                    rows.append(make_row(provider,name,path,appid,path_kind="Manifeste du lanceur"))
            except (OSError,ValueError,TypeError,RuntimeError) as e:warnings.append("Catalogue "+provider+" illisible")
    return rows

def lutris_apps(home,warnings):
    rows=[]
    for db in (home/".local/share/lutris/pga.db",home/".var/app/net.lutris.Lutris/data/lutris/pga.db"):
        if not db.is_file():continue
        try:
            with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=1) as conn:
                conn.execute("PRAGMA query_only=ON")
                cols={r[1] for r in conn.execute("PRAGMA table_info(games)")}
                if not {"id","name","directory","installed"}.issubset(cols):continue
                for appid,name,directory,runner in conn.execute("SELECT id,name,directory,"+("runner" if "runner" in cols else "NULL")+" FROM games WHERE installed=1 LIMIT 5000"):
                    if runner=="steam":continue
                    p=path_value(directory,home)
                    if p and user_game_dir(p,home):
                        rows.append(make_row("Lutris",strval(name) or p.name,p,str(appid),path_kind="Dossier déclaré dans Lutris"))
        except (OSError,ValueError,sqlite3.Error,RuntimeError):warnings.append("Catalogue Lutris illisible")
    return rows

def standalone_apps(home,known):
    """Conservative, bounded scan of common game folders. Candidates, not proof of install."""
    roots=[home/"Games",home/"games"]
    for parent in (Path("/run/media")/home.name,Path("/run/media/deck"),Path("/media")/home.name):
        try:
            roots.extend(p/"Games" for p in parent.iterdir() if p.is_dir())
        except OSError:pass
    known_paths=[Path(r["path"]) for r in known if r.get("path")]
    excluded_names={"setup","install","installer","uninstall","unins000","redist","crashreporter","crashreportclient","vc_redist.x64","vc_redist.x86"}
    results=[];seen=set();budget=600
    def entries(p):
        try:
            with os.scandir(p) as d:
                from itertools import islice
                return [Path(x.path) for x in islice(d,350) if not x.is_symlink()]
        except OSError:return []
    def executable(p):
        if p.name.startswith(".") or p.stem.casefold() in excluded_names or "uninstall" in p.stem.casefold():return False
        try:
            if not p.is_file():return False
            if p.suffix.casefold()==".exe":return True
            if p.suffix or not os.access(p,os.X_OK):return False
            with p.open("rb") as f:return f.read(4)==b"\x7fELF"
        except OSError:return False
    def examine(folder,depth=0):
        nonlocal budget
        if budget<=0 or not folder.is_dir() or folder.is_symlink() or folder.name.startswith("."):return
        budget-=1
        try:folder=folder.resolve()
        except OSError:return
        if folder in seen:return
        seen.add(folder)
        if any(folder==r or folder.is_relative_to(r) for r in known_paths):return
        if any(r.is_relative_to(folder) for r in known_paths):
            if depth==0 and folder.name.casefold() in ("heroic","lutris","nonsteam","non-steam","recomp","epic","gog","standalone"):
                for child in entries(folder):examine(child,1)
            return
        candidates=[folder,folder/"bin",folder/"Binaries/Win64",folder/"Binaries/Linux",folder/"x64",folder/"Win64"]
        for d in candidates:
            exes=[p for p in entries(d) if executable(p)]
            if exes:
                row=make_row("Non-Steam · dossier détecté",folder.name,folder,str(folder),exe=exes[0] if len(exes)==1 else None,
                    path_kind="Candidat : exécutable local",hint="Dossier probable de jeu. Confirme son emplacement si nécessaire.")
                results.append(row);return
        # One grouping level (e.g. Games/Heroic/Name), never recursive through game contents.
        if depth==0 and folder.name.casefold() in ("heroic","lutris","nonsteam","non-steam","recomp","epic","gog","standalone"):
            for child in entries(folder):
                examine(child,1)
    for root in dict.fromkeys(roots):
        for child in entries(root):examine(child)
    return results

def preferences_path(home):
    p=home/".local/share/decky-mod-manager/library.json"
    if p.resolve()!=p:raise ValueError("Dossier de préférences redirigé")
    return p

def read_prefs(home):
    p=preferences_path(home)
    if not p.exists():return {"enabled":[],"manual":[],"overrides":{}}
    v=load_json(p)
    if not isinstance(v,dict):raise ValueError("Préférences invalides")
    return {"enabled":v.get("enabled",[]),"manual":v.get("manual",[]),"overrides":v.get("overrides",{})}

def save_prefs(home,prefs):
    p=preferences_path(home);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix="library-",suffix=".tmp",dir=p.parent)
    try:
        with os.fdopen(fd,"w") as f:json.dump(prefs,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def manual_path(home,value):
    p=path_value(value,home)
    if not p or not user_game_dir(p,home):
        raise ValueError("Indique un dossier existant du jeu, dans le dossier personnel, sur carte SD ou disque monté.")
    return p

def discover(home,prefs=None):
    prefs=read_prefs(home) if prefs is None else prefs
    warnings=[]
    steam=steam_apps(home,warnings)
    direct=heroic_apps(home,warnings)+lutris_apps(home,warnings)
    shortcuts=shortcut_apps(home,warnings)
    # Match only an unambiguous launcher name, never a guess across different paths.
    for row in shortcuts:
        if row["path"]:continue
        matches=[r for r in direct if norm_name(r["name"])==norm_name(row["name"])]
        paths={r["path"] for r in matches}
        if len(paths)==1:
            row["path"]=next(iter(paths));row["path_kind"]="Manifeste du lanceur (nom exact)";row["hint"]=None
    rows=steam+shortcuts+direct+standalone_apps(home,steam+shortcuts+direct)
    for entry in prefs["manual"]:
        if not isinstance(entry,dict):continue
        n=strval(entry.get("name"));p=path_value(entry.get("path"),home)
        if n:
            row=make_row("Non-Steam · manuel",n,p,entry.get("id"),path_kind="Dossier choisi",hint=None if p else "Dossier actuellement indisponible")
            row["id"]=entry["id"];row["manual"]=True;rows.append(row)
    for row in rows:
        if not row["steam"] and row["id"] in prefs["overrides"]:
            p=path_value(prefs["overrides"][row["id"]],home)
            if p and user_game_dir(p,home):
                row.update(path=str(p),path_kind="Dossier choisi",hint=None)
    # Deduplicate identical installs by actual provider/physical path. Prefer the Steam shortcut over a second launcher listing, but preserve Steam vs non-Steam editions.
    seen=set();seen_ids=set();unique=[]
    for row in rows:
        k=(row["steam"],norm_name(row["name"]),row["path"] or row["id"])
        if k in seen or row["id"] in seen_ids:continue
        seen.add(k);seen_ids.add(row["id"]);unique.append(row)
    gt=[r for r in unique if r["steam"] and r["appid"]=="12210" and r["executable"]]
    has_gta_prefix=bool(gt and any((lib/"steamapps/compatdata/12210/pfx/system.reg").is_file() for lib in steam_libraries(home)))
    for row in unique:
        if row["steam"] and row["appid"]=="12210":
            row.update(adapter="gtaiv",supported=True)
            if not row["executable"]:row["hint"]="GTAIV.exe introuvable : installation incomplète."
            elif len(gt)!=1:row["hint"]="Plusieurs installations GTA IV détectées : sélection sûre non disponible."
            else:
                row["can_enable"]=True
                if not has_gta_prefix:row["hint"]="Lance GTA IV une première fois via Steam, connecte Rockstar et quitte avant d’installer des mods."
        elif "gtaiv" in norm_name(row["name"]) or "grandtheftautoiv" in norm_name(row["name"]):
            row["hint"]="La section GTA IV existe uniquement pour l’édition Steam 12210. Cette installation non-Steam n’est pas encore prise en charge."
        row["enabled"]=bool(row["can_enable"] and row["id"] in prefs["enabled"])
    unique.sort(key=lambda r:(not r["enabled"],not r["supported"],r["name"].casefold(),r["provider"]))
    return {"games":unique,"warnings":list(dict.fromkeys(warnings))[:12]}

def enable(home,game_id,enabled):
    prefs=read_prefs(home);rows=discover(home,prefs)["games"]
    match=next((r for r in rows if r["id"]==game_id),None)
    if not match or not match["can_enable"]:raise ValueError("Jeu non pris en charge ou installation ambiguë.")
    current=set(prefs["enabled"])
    if enabled:current.add(game_id)
    else:current.discard(game_id)
    prefs["enabled"]=sorted(current);save_prefs(home,prefs)

def add_manual(home,name,path):
    name=strval(name)
    if not name or len(name)>200:raise ValueError("Nom du jeu obligatoire (200 caractères maximum).")
    p=manual_path(home,path);prefs=read_prefs(home)
    key=identifier("manual",name,str(p))
    if not any(r["id"]==key for r in prefs["manual"]):prefs["manual"].append({"id":key,"name":name,"path":str(p)})
    save_prefs(home,prefs)

def associate(home,game_id,path):
    p=manual_path(home,path);prefs=read_prefs(home)
    row=next((r for r in discover(home,prefs)["games"] if r["id"]==game_id),None)
    if not row or row["steam"]:raise ValueError("Seuls les jeux non-Steam peuvent être associés manuellement.")
    if row.get("manual"):
        next(x for x in prefs["manual"] if x["id"]==game_id)["path"]=str(p)
    else:prefs["overrides"][game_id]=str(p)
    save_prefs(home,prefs)

def forget_manual(home,game_id):
    prefs=read_prefs(home)
    prefs["manual"]=[r for r in prefs["manual"] if r["id"]!=game_id]
    prefs["enabled"]=[x for x in prefs["enabled"] if x!=game_id]
    prefs["overrides"].pop(game_id,None)
    save_prefs(home,prefs)
