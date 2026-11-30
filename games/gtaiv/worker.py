"""Worker non-root, shared journal with the earlier desktop installer."""
import json, os, sys, re, shutil, fcntl, subprocess, tempfile, hashlib, time, stat, shlex
from pathlib import Path
import engine as e
from core.integrity import assess, verify
from core.storage import tree
from games.registry import GAMES
GAME=GAMES["gtaiv"]

DATA=e.DATA
JOB=DATA/"decky-job.json"
LOG=DATA/"decky.log"
MODS=GAME.mods+GAME.retired
BASE=("fusionfix","unlocked","textures","cars","population")
ARCH=re.compile(r"12210\.deckrp-(?:backup|after)-\d{8}-\d{6}-\d{1,6}")
ROOTS={"plugins","update","scripts","liberty's legacy","gta4sounds"}
ACTIONS=GAME.actions

def write_json(path, obj):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(obj,f,ensure_ascii=False); f.flush();os.fsync(f.fileno())
    tmp.replace(path)

def safe_data(create=True):
    e.require(os.geteuid()!=0,"Decky doit exécuter le plugin comme utilisateur normal, jamais root.")
    e.require(DATA.resolve()==DATA,"Dossier de données redirigé : arrêt.")
    if create: DATA.mkdir(parents=True,exist_ok=True)
    for n in ("etat.json","etat.tmp","lock","saves","downloads","backups","tmp","decky-job.json","decky-job.tmp","decky.log"):
        e.require(not (DATA/n).is_symlink(),"Lien non autorisé dans le dossier de données : "+n)

def locations():
    games=[]; prefixes=[]
    for lib in e.steam_libraries():
        app=lib/"steamapps"
        m=app/"appmanifest_12210.acf"
        if m.is_file():
            match=re.search(r'"installdir"\s*"([^"]+)"',m.read_text(errors="replace"))
            if match:
                name=match.group(1)
                if Path(name).name==name and name not in (".",".."):
                    base=app/"common"/name
                    for game in (base/"GTAIV",base):
                        if (game/"GTAIV.exe").is_file() and game.resolve()==game:
                            games.append(game)
        p=app/"compatdata/12210"
        if (p/"pfx/system.reg").is_file() and p.resolve()==p and not (p/"pfx").is_symlink():
            prefixes.append(p)
    return list(dict.fromkeys(games)),list(dict.fromkeys(prefixes))

def state(require_game=True):
    selected=os.environ.get("DECKY_MOD_GAME_PATH")
    if e.STATE.exists():
        s=json.loads(e.STATE.read_text())
        e.require(isinstance(s.get("stages"),dict),"Journal invalide.")
        if require_game:
            games,prefixes=locations()
            e.require(Path(s["game"]) in games and Path(s["prefix"]) in prefixes,
                      "Installation déplacée ou préfixe introuvable. Aucun fichier modifié.")
        e.require(not selected or str(s["game"])==selected,"Le journal ne correspond pas au dossier sélectionné.")
        return s
    games,prefixes=locations()
    e.require(len(games)==1,"GTA IV Steam introuvable ou plusieurs installations. Installe/lance le jeu depuis Steam.")
    e.require(len(prefixes)==1,"Lance GTA IV une première fois, connecte Rockstar, puis quitte.")
    e.require(not selected or str(games[0])==selected,"Le dossier du jeu a changé depuis la sélection.")
    return {"game":str(games[0]),"prefix":str(prefixes[0]),"stages":{},"dependencies":{},"saves":[]}

def profiles(prefix):
    # Complete Edition can use LOCALAPPDATA; older profiles can be in Documents.
    u=Path(prefix)/"pfx/drive_c/users/steamuser"
    out=[]
    for root in (u/"Documents",u/"My Documents",u/"AppData/Local",u/"Local Settings/Application Data"):
        root=root/"Rockstar Games/GTA IV"
        for parent in (root/"Profiles",root/"savegames"):
            if not parent.is_dir():continue
            if any(p.is_file() and re.fullmatch(r"SGTA4\d\d",p.name,re.I) for p in parent.iterdir()):out.append(parent.resolve())
            for p in parent.iterdir():
                if p.is_dir() and (re.fullmatch(r"[0-9a-fA-F]{8,32}",p.name) or any(x.is_file() and re.fullmatch(r"SGTA4\d\d",x.name,re.I) for x in p.iterdir())):
                    out.append(p.resolve())
    return sorted(set(out),key=str)
e.profile_dirs=profiles

def profile_key(p):return hashlib.sha256(str(p).encode()).hexdigest()[:16]
def sgta(p):return p.is_file() and not p.is_symlink() and re.fullmatch(r"SGTA4\d\d",p.name,re.I)
def proton():
    if shutil.which("protontricks"): return ["protontricks"]
    if shutil.which("flatpak") and subprocess.run(["flatpak","info","com.github.Matoking.protontricks"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
        return ["flatpak","run","com.github.Matoking.protontricks"]
    raise e.Stop("Protontricks absent. Utilise le bouton Installer Protontricks, puis réessaie.")
e.proton_cmd=proton

def install_save(s,key=""):
    e.guard()
    if any(Path(p).is_file() for p in s.get("saves",[])):
        print("Une sauvegarde a déjà été importée ; aucun doublon.");return
    profs=profiles(Path(s["prefix"]))
    if key:profs=[p for p in profs if profile_key(p)==key]
    e.require(len(profs)==1,"Choisis le profil Rockstar dans le panneau. Si aucun profil, lance le jeu jusqu'au premier moment jouable et quitte.")
    profile=profs[0]
    # Only recognized paths, never replace a saved game.
    names={p.name.casefold() for p in profile.iterdir()}
    slot=next((profile/f"SGTA4{i:02}" for i in range(12) if f"sgta4{i:02}" not in names),None)
    e.require(slot,"Aucun emplacement libre ; aucun fichier écrasé.")
    with tempfile.TemporaryDirectory(prefix="deckrp-save-") as td:
        root=e.source_root(e.public_download("save"),td)
        srcs=[p for p in e.files_under(root) if sgta(p) and p.name.upper()=="SGTA400"]
        e.require(len(srcs)==1,"Archive 100 % ambiguë : import arrêté.")
        src=srcs[0];e.require(1024<src.stat().st_size<64*1024**2,"Sauvegarde invalide.")
        backup=DATA/"saves"/("avant-import-"+e.stamp());backup.mkdir(parents=True)
        for p in profile.iterdir():
            if sgta(p):shutil.copy2(p,backup/p.name)
        with src.open("rb") as a,slot.open("xb") as b:shutil.copyfileobj(a,b)
        s.setdefault("saves",[]).append(str(slot))
        s.setdefault("decky_imports",{})[str(slot)]=e.sha(slot);e.persist(s)
    if s.get("auto_clean_downloads"):purge_download("save")
    print("Partie terminée importée dans",slot.name,". Dans GTA IV : Pause > Jeu > Charger une partie.")

def save_remove(s):
    # Save created by this plugin only, if unmodified. Modified slots = player's progress.
    allowed=set(profiles(Path(s["prefix"])))
    for p,digest in list(s.get("decky_imports",{}).items()):
        f=Path(p)
        if f.parent in allowed and sgta(f) and e.sha(f)==digest:
            f.unlink();s["decky_imports"].pop(p);s["saves"]=[x for x in s.get("saves",[]) if x!=p]
            print("Sauvegarde importée non modifiée retirée :",f.name)
        else:print("Sauvegarde modifiée, déplacée ou incertaine : conservée.")
    e.persist(s)

def module(s,key):
    e.guard()
    e.require(key in GAME.mods,"Ce module .NET historique ne peut plus être installé.")
    if key in s["stages"]:print(key,"déjà suivi ; ne pas réinstaller à l’aveugle.");return
    if key=="fusionfix":e.fusion(s)
    else:
        e.require("fusionfix" in s["stages"],"Installe FusionFix d'abord.")
        if key=="cars":e.install_cars(s)
        elif key=="population":e.population(s,25)
        elif key in ("unlocked","textures"):e.add_mod(s,key)
        elif key=="native":
            e.require("hook" not in s["stages"],"Hook complet déjà actif.")
            e.hook(s,native_only=True)
        elif key in ("dayl","pedactions"):
            data_mod(s,key)
        elif key=="trainer":
            e.require("hook" not in s["stages"],"Retire le hook .NET historique avant le trainer natif.")
            candidates=[p for p in e.download_dir().iterdir() if p.is_file() and "liberty" in p.name.casefold() and re.search(r"2[. _-]4[. _-]1",p.name) and e.archive_magic(p)] if e.download_dir().is_dir() else []
            e.require(len(candidates)==1,"Trainer optionnel : place l'archive 2.4.1 de GTAForums dans Téléchargements (pas de lien public direct validé).")
            e.trainer_archive=lambda:candidates[0]
            e.add_mod(s,key)
    if s.get("auto_clean_downloads"):
        purge_download(key)
    print(key,": fichiers installés ; vérifier en jeu.")

def data_mod(s,key):
    # Only a single unambiguous author's standard data variant. No DLLs or original-file
    # overwrites; archives that change layout or overlap another mod stop safely.
    with tempfile.TemporaryDirectory(prefix="decky-data-") as td:
        root=e.source_root(e.public_download(key),td)
        fs=e.files_under(root)
        sentinels={"timecyc.dat","timecycext.dat","timecyclemodifiers.dat","visualsettings.dat"} if key=="dayl" else {"ambient.dat"}
        excluded=("optional","extended","alternative","backup","original","enb","reshade")
        candidates=[]
        for p in fs:
            if p.name.lower() not in sentinels:continue
            rel=p.relative_to(root)
            if any(any(x in part.lower() for x in excluded) for part in rel.parts[:-1]):continue
            parts=rel.parts
            for i in range(len(parts)-2):
                if parts[i].lower() in ("common","pc") and parts[i+1].lower()=="data":
                    if key=="dayl" and not any("main files" in x.lower() or "fusionfix" in x.lower() for x in parts[:i]) and i>1:continue
                    candidates.append(root.joinpath(*parts[:i]))
                    break
        roots=set(candidates)
        # Normalize a wrapper "update" directory by choosing its contents.
        e.require(len(roots)==1,"Structure / variantes du mod ambiguës : arrêt, aucune modification.")
        chosen=next(iter(roots));payload={}
        allowed=sentinels if key=="pedactions" else sentinels|{"timecyclemodifiers2.dat","timecyclemodifiers3.dat"}
        for p in e.files_under(chosen):
            rel=p.relative_to(chosen)
            if p.name.lower() not in allowed:continue
            if len(rel.parts)==3 and rel.parts[0].lower() in ("common","pc") and rel.parts[1].lower()=="data":
                payload["update/"+"/".join(x.lower() for x in rel.parts)]=p
        e.require(payload and any(Path(x).name in sentinels for x in payload),"Fichiers de données standard introuvables.")
        e.install(s,key,payload)
        s["stages"][key]["source"]="Archive publique GTAinside, variante standard (expérimentale)"
        e.persist(s)

def verify_stage(s,key=None,confirm=False):
    if key:e.require(key in s["stages"],"Module non installé.")
    for k,rec in s["stages"].items():
        if key and key!=k:continue
        # Older population module already recorded its source-derived fingerprint.
        if k=="population" and rec.get("sha256") and len(rec.get("files",[]))==1:
            rec.setdefault("hashes",{rec["files"][0]:rec["sha256"]})
        result=verify(Path(s["game"]),rec,e.target)
        print(k,result["integrity"],f"{result['verified']}/{result['files']} vérifiés")
        for x in result["details"]:print(x)
        if confirm:
            e.require(result["integrity"]=="verified","Empreintes non conformes ou inconnues : confirmation refusée.")
            rec["user_confirmed"]=int(time.time())
        e.persist(s)
    return None

def status_stage(s,k,r):
    if k=="population" and r.get("sha256") and len(r.get("files",[]))==1:
        r.setdefault("hashes",{r["files"][0]:r["sha256"]})
    result=assess(Path(s["game"]),r,e.target)
    result.pop("observations",None)
    return {**result,"status":r["status"],"percent":r.get("percent")}


def disable(s,key):
    e.guard()
    if key not in s["stages"]:return
    e.require(key!="fusionfix" or len(s["stages"])==1,"Retire les modules dépendants d'abord (ou Nettoyage complet).")
    e.require(key not in ("hook","native") or not any(k in s["stages"] for k in ("trainer","overhaul","activities","survival")),"Retire les mods RP/trainer d'abord.")
    shared={r for k,rec in s["stages"].items() if k!=key for r in rec.get("shared",[])}
    e.require(not (set(s["stages"][key]["files"]) & shared),"Un autre module partage ces fichiers : retire-le d'abord.")
    e.rollback(s,key)

def archives(prefix):
    prefix=Path(prefix)
    if not (prefix.name=="12210" and prefix.parent.name=="compatdata" and prefix.resolve()==prefix and prefix.parent.is_dir()):return []
    return [p for p in prefix.parent.iterdir() if ARCH.fullmatch(p.name) and not p.is_symlink() and p.is_dir() and (p/"pfx/system.reg").is_file() and not (p/"pfx").is_symlink()]

def tree_size(path):
    # Allocated bytes, estimate (hardlinks/reflinks may differ).
    path=Path(path)
    if path.is_symlink() or not path.exists():return 0
    total=0
    if path.is_file():return path.stat().st_blocks*512
    for root,ds,fs in os.walk(path,followlinks=False):
        for n in fs:
            p=Path(root)/n
            try:
                st=p.lstat()
                if stat.S_ISREG(st.st_mode):total+=st.st_blocks*512
            except FileNotFoundError:pass
    return total

def purge_one(p,allowed_parent,name=None):
    p=Path(p);allowed_parent=Path(allowed_parent)
    e.require(p.parent==allowed_parent and (name is None or p.name==name) and p.resolve()==p and not p.is_symlink(),"Chemin de nettoyage refusé : "+str(p))
    if not p.exists():return
    size=tree_size(p)
    if p.is_dir():
        e.require(shutil.rmtree.avoids_symlink_attacks,"Suppression sécurisée indisponible.")
        shutil.rmtree(p)
    else:p.unlink()
    print(f"Effacé : {p.name} (~{size/1024**2:.0f} Mio)")

def cache(s,shaders=False):
    purge_one(DATA/"downloads",DATA,"downloads")
    purge_one(DATA/"tmp",DATA,"tmp")
    for n in ("GTAIV.EFLC.FusionFix-v5.1.2.zip","GTAIV.EFLC.FusionFix-v5.1.2.zip.part"):
        purge_one(DATA/n,DATA,n)
    if shaders:
        for lib in e.steam_libraries():
            parent=lib/"steamapps/shadercache"
            if parent.is_dir() and parent.resolve()==parent:
                purge_one(parent/"12210",parent,"12210")
    print("Caches du pack effacés. Les shaders GTA IV se recréeront si Steam/le jeu en a besoin.")

def backupsaves(prefix,label):
    # Separate snapshots of all SGTA4 files. External profile directories aren't deleted.
    root=DATA/"saves"/(label+"-"+e.stamp());root.mkdir(parents=True)
    records=[]
    for i,p in enumerate(profiles(prefix)):
        for f in p.iterdir():
            if not sgta(f):continue
            dst=root/str(i)/f.name;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(f,dst);e.require(e.sha(f)==e.sha(dst),"Copie save non vérifiée : arrêt.")
            records.append((f,dst))
    print("Copies vérifiées :",len(records),"dans",root)
    return records

def clean_prefix(s):
    prefix=Path(s["prefix"])
    candidates=archives(prefix)
    snap=Path(s.get("snapshot","/inexistant"))
    e.require(not s.get("snapshot") or snap in candidates,"Snapshot enregistré invalide : aucun préfixe archivé supprimé.")
    if s.get("snapshot"):
        e.require(not s["stages"],"Retire les mods avant de restaurer Proton.")
        latest=backupsaves(prefix,"avant-restauration")
        backupsaves(snap,"ancien-proton")
        # e.restore_prefix renames both directories transactionally, doesn't delete the current one.
        e.restore_prefix(s)
        for original,backup in latest:
            # If active saves were internal, put latest progress back into the restored prefix.
            if original.is_relative_to(prefix):
                dest=prefix/original.relative_to(prefix)
                if dest.resolve()==dest and dest.parent.resolve().is_relative_to(prefix):
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    tmp=dest.with_name(dest.name+".deckrp.tmp")
                    e.require(not tmp.exists() and not dest.is_symlink(),"Destination save incertaine. Copies conservées.")
                    shutil.copy2(backup,tmp);e.require(e.sha(tmp)==e.sha(backup),"Copie save invalide.")
                    tmp.replace(dest)
                else:print("Save interne non réinjectée ; disponible dans",backup)
        print("Préfixe Proton initial remis en place ; progression récente recopiée si chemin sûr.")
    elif s.get("dependencies"):
        print("Aucun snapshot valide. Dépendances du préfixe ACTIF conservées : pas de suppression dangereuse.")
    # Archive every remaining recognized former prefix, copy saves first.
    for p in archives(prefix):
        backupsaves(p,"archive-proton")
        purge_one(p,prefix.parent)
    print("Archives Proton retirées. Le préfixe actif et les copies de sauvegardes restent intacts.")

def clean(s):
    game=Path(s["game"])
    for k in list(s["stages"])[::-1]:disable(s,k)
    # A directory created by our pack can later contain somebody else's mods.
    # Remove empty roots only; never recursively delete unknown files.
    for rel in s.get("owned_roots",[]):
        if rel.casefold() in ROOTS and (game/rel).is_dir():
            p=e.target(game,rel)
            for root,dirs,files in os.walk(p,topdown=False,followlinks=False):
                d=Path(root)
                if not d.is_symlink():
                    try:d.rmdir()
                    except OSError:pass
            if p.exists():print("Dossier non vide, fichiers non suivis conservés :",p)
    s["owned_roots"]=[];e.persist(s)
    purge_archives(s)
    # Historical recovery entries outside the exact per-mod names are retained.
    if (game/".deck-rp-recovery").is_dir():print("Archives non reconnues conservées.")
    cache(s,True)
    # Remove unused small install backups only if no outstanding Steam config record.
    if not s.get("steam_launch"):
        purge_one(DATA/"backups",DATA,"backups")
    else:print("Ancien script : retire manuellement l'option WINEDLLOVERRIDES dans Steam si nécessaire.")
    clean_prefix(s)
    print("Nettoyage terminé. GTAIV.exe, jeu de base, préfixe actif, sauvegardes protégés.")
    print("Si des mods externes existaient, ils ne sont pas effacés ; vérifier intégrité Steam au besoin.")

# Wine can remember older OS versions per executable even after changing the default.
ROCKSTAR_EXES={"gtaiv.exe","playgtaiv.exe","launchgtaiv.exe","launcher.exe","rockstargameslauncher.exe","rockstarservice.exe","socialclubhelper.exe","launcherpatcher.exe","socialclub.exe"}
OLD_WINDOWS={"winxp","winxp64","win2000","win2003","win2008","win2008r2","vista","winvista","win7","win8","win81","win95","win98","winme","nt40","win31"}

def registry_overrides(prefix):
    found=[]
    for reg,hive in (("user.reg","HKCU"),("system.reg","HKLM")):
        f=Path(prefix)/"pfx"/reg
        if not f.is_file():continue
        e.require(not f.is_symlink(),"Registre Wine redirigé : arrêt.")
        section=""
        for line in f.read_text(errors="replace").splitlines():
            header=re.match(r'^\[([^\]]+)\]',line)
            if header:
                section=header.group(1).replace("\\\\","\\");continue
            value=re.match(r'^"Version"\s*=\s*"([^"]+)"\s*$',line,re.I)
            if not value:continue
            parts=section.split("\\")
            if len(parts)==4 and [x.casefold() for x in parts[:3]]==["software","wine","appdefaults"] and parts[3].casefold() in ROCKSTAR_EXES and value.group(1).casefold() in OLD_WINDOWS:
                found.append((hive+"\\"+section,value.group(1)))
    return list(dict.fromkeys(found))

def repair_windows(s=None):
    e.guard()
    s=state() if s is None else s
    prefix=Path(s["prefix"])
    e.require(prefix.name=="12210" and prefix.resolve()==prefix and (prefix/"pfx/system.reg").is_file(),"Préfixe GTA IV non reconnu.")
    e.require(locations()[1]==[prefix],"Plusieurs préfixes Proton détectés : réparation arrêtée pour protéger les données.")
    cmd=proton()
    s.pop("windows_repair",None);e.persist(s)
    overrides=registry_overrides(prefix)
    backup=DATA/"saves"/("registre-avant-win10-"+e.stamp());backup.mkdir(parents=True)
    for n in ("user.reg","system.reg","userdef.reg"):
        src=prefix/"pfx"/n
        if src.is_file() and not src.is_symlink():
            dst=backup/n;shutil.copy2(src,dst);e.require(e.sha(src)==e.sha(dst),"Copie registre non vérifiée.")
    print("Réparation Proton : rétablissement de Windows 10.",flush=True)
    # A static command passed to Protontricks, never interpolated from frontend input.
    subprocess.run(cmd+[e.APP,"win10"],check=True,timeout=180)
    for key,old in overrides:
        print("Correction de l’exception Windows :",key,old,"→ win10",flush=True)
        # key is parsed from a small executable allowlist, plus shell escaping.
        quoted=shlex.quote(key)
        subprocess.run(cmd+["-c",f"wine reg add {quoted} /v Version /t REG_SZ /d win10 /f",e.APP],check=True,timeout=120)
        q=subprocess.run(cmd+["-c",f"wine reg query {quoted} /v Version",e.APP],check=True,timeout=120,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        e.require(re.search(r"\bREG_SZ\s+win10\b",q.stdout,re.I),"Exception Wine non confirmée : "+key)
    # Verify the runtime's actual reported Windows version, not only command exit status.
    check=subprocess.run(cmd+["-c","wine cmd.exe /c ver",e.APP],check=True,timeout=120,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    version=re.search(r"\b10\.0\.\d+(?:\.\d+)?\b",check.stdout)
    e.require(version,"La commande a terminé, mais Windows 10/11 n’a pas pu être confirmé. Ouvre le journal avant de relancer.")
    s["windows_repair"]={"version":version.group(0),"overrides":len(overrides),"time":int(time.time())}
    e.persist(s)
    print("Version Windows annoncée par Wine :",version.group(0),"—",len(overrides),"exceptions corrigées. Relance GTA IV : le test Rockstar reste nécessaire.",flush=True)

def safe_launch(s):
    e.guard()
    # Archive only owned modules. No cache purge, save deletion, DLL guesses or prefix reset.
    remaining=list(s["stages"])[::-1]
    while remaining:
        failures={}
        for key in remaining:
            try:disable(s,key)
            except e.Stop as ex:failures[key]=str(ex)
        if len(failures)==len(remaining):
            raise e.Stop("Modules restants non retirés : "+"; ".join(f"{k}: {v}" for k,v in failures.items()))
        remaining=list(failures)
    repair_windows(s)
    game=Path(s["game"])
    residual=[p.name for p in game.iterdir() if p.name.casefold() in ("dinput8.dll","scripthook.dll","scripthookdotnet.asi","scripthookdotnet.dll","dxgi.dll","d3d9.dll","xlive.dll") or p.suffix.casefold()==".asi"]
    if residual:print("Modules externes non suivis (conservés) :",", ".join(sorted(residual)),". Vérifie les fichiers Steam et les options de lancement avant le test.")
    print("Mods suivis archivés. Sauvegardes et préfixe conservés. Lance GTA IV sans les mods suivis puis réinstalle-les un à un.")

def prepare_proton(s):
    proton()
    try:
        if "d3dx9_43" not in s.get("dependencies",{}):e.dependencies(s,"d3dx9_43")
    except BaseException as original:
        try:repair_windows(s)
        except Exception as fix:
            raise e.Stop(f"Installation interrompue : {original}. Réparation Windows 10 également en échec : {fix}.") from original
        raise
    else:repair_windows(s)
    print("FusionFix : option Steam requise si nécessaire : "+e.LAUNCH)

def download_files(key):
    """Only exact cache names generated by this manager, never ~/Downloads."""
    if key=="native":key="hook"
    folder=DATA/"downloads"
    if key=="cars":
        p=folder/"GCU-Car-Pack-v1.3.zip"
    elif key in e.PUBLIC_DOWNLOADS:
        p=folder/("public-v4-"+key+".archive")
    else:return []
    return [p,p.with_suffix(".sha256"),p.with_suffix(p.suffix+".part")]

def purge_download(key):
    e.guard()
    for p in download_files(key):
        if p.is_file() and not p.is_symlink() and p.resolve()==p:
            p.unlink()
            print("Téléchargement du pack retiré :",p.name)
        elif p.exists() or p.is_symlink():
            print("Cache non conforme, conservé :",p.name)

def archive_folders(s, key=None):
    root=Path(s["game"])/".deck-rp-recovery"
    if not root.is_dir() or root.resolve()!=root or root.is_symlink():return []
    keys=(key,) if key else MODS
    return [p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and p.resolve()==p
            and any(re.fullmatch(r"\d{8}-\d{6}-\d{1,6}-"+re.escape(k),p.name) for k in keys)]

def purge_archives(s,key=None):
    e.guard()
    root=Path(s["game"])/".deck-rp-recovery"
    for p in archive_folders(s,key):
        purge_one(p,root)
    if root.is_dir() and root.resolve()==root:
        try:root.rmdir()
        except OSError:pass

def storage_status(s):
    game=Path(s["game"])
    result={}
    deadline=time.monotonic()+2.0
    for key in MODS:
        fs=download_files(key)
        cached=sum(tree(p,seconds=.15)["bytes"] for p in fs)
        recs=archive_folders(s,key)
        values=[]
        for p in recs[:24]:
            remaining=deadline-time.monotonic()
            if remaining<=0:break
            values.append(tree(p,seconds=min(.25,remaining),max_entries=40000))
        result[key]={"download_bytes":cached,"archive_bytes":sum(x["bytes"] for x in values),
                     "archives_complete":len(recs)==len(values) and all(x["complete"] for x in values)}
    return {"mods":result,"downloads":tree(DATA/"downloads",seconds=.8),
            "archives":tree(game/".deck-rp-recovery",seconds=.8),
            "auto_clean_downloads":bool(s.get("auto_clean_downloads",False))}

def measure(s):
    game=Path(s["game"]);prefix=Path(s["prefix"])
    groups={"mods actifs":sum(tree_size(e.target(game,r)) for rec in s["stages"].values() for r in rec["files"]),
            "téléchargements":tree_size(DATA/"downloads")+tree_size(DATA/"tmp"),
            "archives mods":tree_size(game/".deck-rp-recovery"),
            "archives Proton":sum(tree_size(p) for p in archives(prefix)),
            "shaders GTA IV":sum(tree_size(l/"steamapps/shadercache/12210") for l in e.steam_libraries())}
    for k,b in groups.items():print(f"{k} : {b/1024**3:.2f} Gio")
    print(f"Total estimé : {sum(groups.values())/1024**3:.2f} Gio (pas garanti si fichiers liés/compressés).")
    return sum(groups.values())

def valid_action(a):
    return GAME.allows(a)

def run_action(a,s):
    e.require(valid_action(a),"Action inconnue.")
    e.AUTO=True;e.yes=lambda _:True
    if a=="verify" or a.startswith("verify:"):return verify_stage(s,a.partition(":")[2] or None)
    e.guard()
    if a.startswith("confirm:"):return verify_stage(s,a.partition(":")[2],True)
    cleanup=a in ("measure","clean","cache","clean_proton","save_remove","repair_windows","safe_launch") or a.startswith(("off:","purge_mod:","remove_mod:","purge_download:")) or a in ("downloads_clean","archives_clean","auto_downloads_on","auto_downloads_off")
    if not cleanup and a!="install_protontricks":
        e.require(e.version(Path(s["game"])/"GTAIV.exe")== (1,2,0,59),"Version non validée pour ce pack (cible 1.2.0.59).")
        e.require(not any(x["status"]=="en cours" for x in s["stages"].values()),"Installation interrompue : retire les modules incomplets d'abord.")
    if a=="base":
        prepare_proton(s)
        module(s,"fusionfix")
        errors=[]
        for k in BASE[1:]:
            try:module(s,k)
            except Exception as ex: errors.append(k+": "+str(ex));print("Option non installée :",errors[-1])
        if len(profiles(Path(s["prefix"])))==1:
            try:install_save(s)
            except Exception as ex:errors.append("save : "+str(ex));print(errors[-1])
        else: print("Sélectionne ton profil dans le menu Sauvegarde pour importer la partie libre.")
        e.require(not errors,"Pack partiel. "+ "; ".join(errors))
    elif a=="prepare_proton":prepare_proton(s)
    elif a=="repair_windows":repair_windows(s)
    elif a=="safe_launch":safe_launch(s)
    elif a=="downloads_clean":
        for k in MODS+("save",):purge_download(k)
        # Temporary extraction data is owned by the worker and no operation is running.
        purge_one(DATA/"tmp",DATA,"tmp")
    elif a=="archives_clean":purge_archives(s)
    elif a in ("auto_downloads_on","auto_downloads_off"):
        s["auto_clean_downloads"]=a.endswith("_on");e.persist(s)
        print("Suppression automatique des téléchargements :",s["auto_clean_downloads"])
    elif a.startswith("purge_download:"):purge_download(a.partition(":")[2])
    elif a.startswith("purge_mod:"):purge_archives(s,a.partition(":")[2])
    elif a.startswith("remove_mod:"):
        k=a.partition(":")[2];disable(s,k);purge_archives(s,k);purge_download(k)
    elif a=="measure":return measure(s)
    elif a=="clean":clean(s)
    elif a=="cache":cache(s,True)
    elif a=="clean_proton":
        e.require(not s["stages"],"Désactive les mods avant de restaurer Proton.");clean_prefix(s)
    elif a=="save_remove":save_remove(s)
    elif a=="save" or a.startswith("save:"):install_save(s,a.partition(":")[2])
    elif a=="trainer":module(s,"trainer")
    elif a=="install_protontricks":
        e.require(shutil.which("flatpak"),"Flatpak introuvable.")
        subprocess.run(["flatpak","install","--user","-y","flathub","com.github.Matoking.protontricks"],check=True,timeout=1800)
    elif a.startswith("on:"):module(s,a[3:])
    elif a.startswith("off:"):disable(s,a[4:])
    elif a.startswith("pop:"):e.population(s,int(a[4:]))
    return None

def status():
    safe_data(False)
    job={}
    if JOB.is_file():job=json.loads(JOB.read_text())
    busy=False
    if (DATA/"lock").is_file():
        with (DATA/"lock").open("r") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:busy=True
    if job.get("running") and not busy:
        # Startup race: a newly spawned worker may not have taken lock yet.
        if time.time()-job.get("started",0)>10:
            job={**job,"running":False,"ok":False,"message":"Opération interrompue. Journal conservé."}
    tail=""
    if LOG.is_file():
        with LOG.open("rb") as f:
            f.seek(max(0,LOG.stat().st_size-6000));tail=f.read().decode(errors="replace")
    result={"busy":busy or job.get("running",False),"job":job,"log":tail[-3600:],"ready":False,"stages":{},"profiles":[],"save":False}
    result["protontricks"]=bool(shutil.which("protontricks")) or bool(shutil.which("flatpak") and subprocess.run(["flatpak","info","com.github.Matoking.protontricks"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0)
    try:
        s=state()
        v=e.version(Path(s["game"])/"GTAIV.exe")
        result.update(ready=True,game=s["game"],version=".".join(map(str,v)) if v else "inconnue",
                      stages={k:status_stage(s,k,r) for k,r in s["stages"].items()},
                      profiles=[{"id":profile_key(p),"label":p.name} for p in profiles(Path(s["prefix"]))],
                      save=any(Path(p).is_file() for p in s.get("saves",[])),
                      dependencies=s.get("dependencies",{}),
                      snapshot=bool(s.get("snapshot")),windows_repair=s.get("windows_repair"),
                      free=shutil.disk_usage(DATA.parent if DATA.parent.exists() else e.HOME).free,
                      game_free=shutil.disk_usage(Path(s["game"])).free,storage=storage_status(s))
    except Exception as ex:result["error"]=str(ex)
    return result

def main():
    if len(sys.argv)>1 and sys.argv[1]=="status":
        try:print(json.dumps(status(),ensure_ascii=False))
        except Exception as ex:print(json.dumps({"ready":False,"busy":False,"error":str(ex),"stages":{},"profiles":[]}))
        return
    a=sys.argv[1] if len(sys.argv)==2 else ""
    safe_data()
    e.require(valid_action(a),"Action inconnue.")
    with (DATA/"lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:print("Autre opération en cours.");return
        # Large extraction goes to disk, not the SteamOS RAM-backed /tmp.
        if a not in ("cache","clean","clean_proton","measure","save_remove","repair_windows") and not a.startswith("off:"):
            (DATA/"tmp").mkdir(exist_ok=True);tempfile.tempdir=str(DATA/"tmp")
        started=time.time();write_json(JOB,{"running":True,"action":a,"started":started})
        try:
            print("\n---",time.strftime("%Y-%m-%d %H:%M:%S"),a,"---",flush=True)
            if a=="cache":
                e.AUTO=True;e.guard();cache({},True);space=None
            elif a=="install_protontricks":
                space=run_action(a,{})
            else:
                s=state()
                if not e.STATE.exists():e.persist(s)
                space=run_action(a,s)
            write_json(JOB,{"running":False,"ok":True,"action":a,"started":started,"message":"Terminé — tester en jeu si installation.","estimate":space})
        except BaseException as ex:
            print("ARRÊT SÛR :",str(ex),flush=True)
            write_json(JOB,{"running":False,"ok":False,"action":a,"started":started,"message":str(ex)})
            if isinstance(ex,(KeyboardInterrupt,SystemExit)):raise

if __name__=="__main__":main()
