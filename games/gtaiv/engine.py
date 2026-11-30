#!/usr/bin/env python3
"""GTA IV Deck RP v4 — installateur local et réversible.
Steam Complete Edition 1.2.0.59. Python 3.9+, aucun sudo.
Mode B : téléchargements publics uniquement, sans Nexus ni compte.
ZIP/RAR/7z, configuration Steam et restauration. Mode A : guidé.
Utilisation personnelle : jamais de stockage de clé API, pas de redistribution des mods.
"""
import os, re, sys, json, shutil, subprocess, tempfile, zipfile, stat, struct
import hashlib, urllib.request, time, fcntl, shlex
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from core.integrity import verify

HOME = Path.home()
DATA = HOME / ".local/share/gtaiv-deck-rp"
STATE = DATA / "etat.json"
APP = "12210"
FF_URL = "https://github.com/ThirteenAG/GTAIV.EFLC.FusionFix/releases/download/v5.1.2/GTAIV.EFLC.FusionFix.zip"
FF_PAGE = "https://github.com/ThirteenAG/GTAIV.EFLC.FusionFix/releases/tag/v5.1.2"
HOOK_PAGE = "https://github.com/Tomasak/gta4_scripthookdotnet/releases/tag/release"
SAVE_PAGE = "https://www.gtainside.com/gta4/savegames/198107-gta-iv-complete-edition-100/"
TRAINER_PAGE = "https://gtaforums.com/topic/973091-gta-iv-12043-libertys-legacy-trainer/"

GUIDE = "https://gillian-guide.github.io/resources/mod-dependencies/#getting-scripthookdotnet-and-iv-sdk-net-to-work-on-linux"
LAUNCH = 'WINEDLLOVERRIDES="dinput8=n,b" %command%'
class Stop(Exception): pass
AUTO = False
CACHE_LIMIT = 8*1024**3
GCU_URL = "https://files.gtainside.com/202311/1726308535_GCU_Car_Pack_v1.3.zip"
GCU_PAGE = "https://www.gtainside.com/gta4/mods/192707-gcu-car-pack-v1-3/download/"
PUBLIC_DOWNLOADS = {
    "dayl": ("DayL Natural Timecycle", "https://files.gtainside.com/202102/1783642034_Natural%20Timecycle%20by%20DayL.rar"),
    "pedactions": ("Various Pedestrian Actions", "https://files.gtainside.com/202110/V60IBKvx_Various_Pedestrian_Actions.zip"),
    "save": ("Sauvegarde 100 %", "https://files.gtainside.com/202405/1716237360_1716200365_GTA%20IV%20Complete%20Edition%20100%20percent%20save.rar"),
    "unlocked": ("Liberty Unlocked", "https://files.gtainside.com/202608/Op3wWPVa_LibertyUnlocked.zip"),
    "textures": ("Higher Resolution Miscellaneous Pack 3.1", "https://files.gtainside.com/202310/4V6VI0GR_Ash_HiRes_Misc31.zip"),
    "overhaul": ("GTA IV Overhaul — NellyD", "https://files.gtainside.com/202610/EeHyxbGE_GTA_IV_Overhaul_mod.zip"),
    "fusionfix": ("FusionFix 5.1.2", FF_URL),
    "hook": ("ScriptHookDotNet 1.7.1.8 — Tomasak", None),
}
ALLOWED_DOWNLOAD_HOSTS={"github.com","api.github.com","release-assets.githubusercontent.com","objects.githubusercontent.com","github-releases.githubusercontent.com","files.gtainside.com"}
def permitted_url(url):
    from urllib.parse import urlsplit
    v=urlsplit(url)
    return v.scheme=="https" and v.hostname in ALLOWED_DOWNLOAD_HOSTS and not v.username and not v.password
class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require(permitted_url(newurl),"Redirection vers un hôte non autorisé : arrêt.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def public_open(url,timeout=90):
    require(permitted_url(url),"Hôte non approuvé : arrêt.")
    req=urllib.request.Request(url,headers={"User-Agent":"GTA-IV-Deck-RP/4.0","Accept":"*/*"})
    return urllib.request.build_opener(PublicRedirect()).open(req,timeout=timeout)
def hook_url():
    # Resolve only the public release of the author's exact CE version; never a source tarball.
    url="https://api.github.com/repos/Tomasak/gta4_scripthookdotnet/releases/tags/release"
    with public_open(url,30) as r:meta=json.load(r)
    require(meta.get("tag_name")=="release" and "1.7.1.8" in meta.get("name",""),"Version de ScriptHook inattendue.")
    assets=[x for x in meta.get("assets",[]) if x.get("name","").lower().endswith((".zip",".rar",".7z")) and x.get("browser_download_url","").startswith("https://github.com/Tomasak/gta4_scripthookdotnet/releases/download/release/")]
    require(len(assets)==1,"Archive de release absente ou ambiguë : aucun téléchargement hasardeux.")
    return assets[0]["browser_download_url"]

def download_blob(url,dest,expected_size=None):
    from urllib.parse import urlsplit
    require(permitted_url(url),"Seules les sources publiques autorisées sont utilisées.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    require(not dest.is_symlink(),"Cache non sûr.")
    p=dest.with_suffix(dest.suffix+".part")
    p.unlink(missing_ok=True)
    h=hashlib.sha256()
    try:
        with public_open(url,90) as src,p.open("xb") as out:
            length=src.headers.get("Content-Length")
            length=int(length) if length and length.isdigit() else None
            require(length is None or length<=CACHE_LIMIT,"Archive trop grosse.")
            require(shutil.disk_usage(dest.parent).free>(length or expected_size or 0)+128*1024**2,"Espace disque insuffisant.")
            n=0;last=0
            while True:
                b=src.read(1024*1024)
                if not b:break
                n+=len(b);require(n<=CACHE_LIMIT,"Limite de téléchargement dépassée.")
                h.update(b);out.write(b)
                if n-last>=32*1024**2:
                    print(f"  {dest.name}: {n/1024**2:.0f} Mio");last=n
            require(n>0 and (length is None or n==length),"Téléchargement incomplet.")
        with p.open("rb") as f:magic=f.read(8)
        require(magic.startswith((b"PK",b"Rar!",b"7z\xbc\xaf\x27\x1c")),"Contenu reçu non ZIP/RAR/7z.")
        p.replace(dest)
        return h.hexdigest()
    except BaseException:
        p.unlink(missing_ok=True);raise

def public_download(key):
    require(key in PUBLIC_DOWNLOADS,"Source hors catalogue.")
    label,url=PUBLIC_DOWNLOADS[key]
    folder=DATA/"downloads";folder.mkdir(parents=True,exist_ok=True)
    d=folder/("public-v4-"+key+".archive");meta=d.with_suffix(".sha256")
    if d.is_file() and not d.is_symlink() and meta.is_file() and sha(d)==meta.read_text().strip() and archive_magic(d):
        print("Cache vérifié :",label);return d
    print("Téléchargement public :",label);notify_gui("Téléchargement public : "+label)
    box=GuiProgress("Téléchargement : "+label,False) if GUI else None
    try:
        if url is None:url=hook_url()
        digest=download_blob(url,d)
        meta.write_text(digest)
        return d
    finally:
        if box:box.close()

def gcu_download():
    dest=DATA/"downloads/GCU-Car-Pack-v1.3.zip"
    meta=dest.with_suffix(".sha256")
    if dest.is_file() and meta.is_file() and sha(dest)==meta.read_text().strip():
        return dest
    print("GCU Car Pack v1.3 via le lien public GTAinside :",GCU_PAGE)
    digest=download_blob(GCU_URL,dest)
    meta.write_text(digest)
    return dest

def libarchive_extract(path,root):
    # La bibliothèque libarchive (présente avec bsdtar/pacman sur SteamOS)
    # permet de lire RAR/7z sans installer de paquets système.
    import ctypes as C,ctypes.util
    name=ctypes.util.find_library("archive")
    require(name,"libarchive absente : impossible d'extraire RAR/7z automatiquement.")
    a=C.CDLL(name)
    def bind(n,rest,*args):
        f=getattr(a,n);f.restype=rest;f.argtypes=list(args);return f
    ptr=C.c_void_p;cp=C.c_char_p;i=C.c_int;ll=C.c_longlong
    new=bind("archive_read_new",ptr)
    filters=bind("archive_read_support_filter_all",i,ptr)
    formats=bind("archive_read_support_format_all",i,ptr)
    op=bind("archive_read_open_filename",i,ptr,cp,C.c_size_t)
    next_header=bind("archive_read_next_header",i,ptr,C.POINTER(ptr))
    pathname=bind("archive_entry_pathname_utf8",cp,ptr)
    filetype=bind("archive_entry_filetype",i,ptr)
    size=bind("archive_entry_size",ll,ptr)
    symlink=bind("archive_entry_symlink",cp,ptr)
    hardlink=bind("archive_entry_hardlink",cp,ptr)
    mtime=bind("archive_entry_mtime",ll,ptr)
    read=bind("archive_read_data",C.c_ssize_t,ptr,ptr,C.c_size_t)
    free=bind("archive_read_free",i,ptr)
    ar=new();require(ar,"libarchive indisponible.")
    total=0;seen=set();num=0;buf=C.create_string_buffer(1024*1024)
    try:
        require(filters(ar)>=-20 and formats(ar)>=-20,"Format d'archive non pris en charge.")
        require(op(ar,os.fsencode(path),10240)==0,"Archive illisible.")
        while True:
            h=ptr();status=next_header(ar,C.byref(h))
            if status==1:break
            require(status==0,"Archive endommagée ou chiffrée.")
            num+=1;require(num<=100000,"Trop de fichiers.")
            raw=pathname(h);require(raw,"Chemin d'archive invalide.")
            rel=Path(raw.decode("utf-8").replace("\\","/"))
            require(not rel.is_absolute() and ".." not in rel.parts and ":" not in str(rel),"Chemin d'archive interdit.")
            require(not symlink(h) and not hardlink(h),"Lien d'archive refusé.")
            mode=filetype(h)
            if mode==stat.S_IFDIR:continue
            require(mode==stat.S_IFREG and len(rel.parts)>0,"Entrée d'archive spéciale refusée.")
            n=size(h)
            require(0<=n<=CACHE_LIMIT and total+n<=CACHE_LIMIT,"Archive décompressée trop volumineuse.")
            require(shutil.disk_usage(root).free>n+64*1024**2,"Espace insuffisant.")
            low=str(rel).casefold();require(low not in seen,"Collision archive.");seen.add(low)
            dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True)
            done=0
            with dest.open("xb") as f:
                while True:
                    got=read(ar,buf,len(buf))
                    require(got>=0,"Erreur extraction archive.")
                    if got==0:break
                    done+=got;require(done<=n,"Taille archive incohérente.")
                    f.write(buf.raw[:got])
            require(done==n,"Archive tronquée.");total+=done
            try:os.utime(dest,(mtime(h),mtime(h)))
            except (OSError,OverflowError):pass
    finally:free(ar)

def pe_year(path):
    try:
        data=path.read_bytes()
        offset=struct.unpack_from("<I",data,0x3c)[0]
        if data[:2]!=b"MZ" or data[offset:offset+4]!=b"PE\0\0":return None
        return time.gmtime(struct.unpack_from("<I",data,offset+8)[0]).tm_year
    except (ValueError,OverflowError,struct.error,OSError):return None

def budget_span(text):
    section=re.search(r"(?im)^\s*\[BudgetedIV\]\s*$",text)
    if not section:return None
    nxt=re.search(r"(?m)^\s*\[[^\]\r\n]+\]",text[section.end():])
    end=section.end()+(nxt.start() if nxt else len(text)-section.end())
    m=re.search(r"(?im)^(\s*VehicleBudget\s*=\s*)(\d+)([^\r\n]*)",text[section.end():end])
    if m:return section.end()+m.start(2),section.end()+m.end(2),m.group(2)
    return None

def budget_patch(s):
    game=Path(s["game"])
    p=target(game,"plugins/GTAIV.EFLC.FusionFix.ini")
    require(p.is_file(),"INI FusionFix absent : impossible de régler VehicleBudget de façon fiable.")
    raw=p.read_bytes();encoding="utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    txt=raw.decode(encoding)
    span=budget_span(txt);require(span,"VehicleBudget [BudgetedIV] absent : ne pas modifier au hasard.")
    a,b,old=span
    # 280 MB recommandé par l'auteur ; ne pas diminuer un réglage existant.
    val=str(max(int(old),280000000))
    if val==old:return
    backup=DATA/"backups"/(stamp()+"-FusionFix.ini");backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes(raw)
    s["stages"]["cars"]["budget"]={"path":str(p.relative_to(game)),"old":old,"new":val,"backup":str(backup)}
    persist(s)
    tmp=p.with_name(p.name+".deckrp.tmp");require(not tmp.exists(),"Fichier temporaire existe déjà.")
    tmp.write_bytes((txt[:a]+val+txt[b:]).encode(encoding));tmp.replace(p)
    ff=s["stages"].get("fusionfix",{});rel=str(p.relative_to(game))
    if ff.get("hashes",{}).get(rel)==hashlib.sha256(raw).hexdigest():
        ff["hashes"][rel]=sha(p);ff.pop("user_confirmed",None);verify(game,ff,target);persist(s)
    print("VehicleBudget :",old,"→",val)

def restore_budget(s,key):
    rec=s["stages"][key].get("budget")
    if not rec:return
    p=target(Path(s["game"]),rec["path"])
    if not p.is_file():return
    raw=p.read_bytes();encoding="utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    txt=raw.decode(encoding);span=budget_span(txt)
    if not span or span[2]!=rec["new"]:
        print("VehicleBudget modifié depuis : ton réglage actuel est conservé.");return
    a,b,_=span
    tmp=p.with_name(p.name+".deckrp.tmp");require(not tmp.exists(),"Fichier temporaire existe déjà.")
    tmp.write_bytes((txt[:a]+rec["old"]+txt[b:]).encode(encoding));tmp.replace(p)
    ff=s["stages"].get("fusionfix",{});rel=str(p.relative_to(Path(s["game"])))
    if ff.get("hashes",{}).get(rel)==hashlib.sha256(raw).hexdigest():
        ff["hashes"][rel]=sha(p);ff.pop("user_confirmed",None);verify(Path(s["game"]),ff,target);persist(s)

def install_cars(s):
    require("fusionfix" in s["stages"],"FusionFix requis.")
    require("cars" not in s["stages"],"Pack voitures déjà installé.")
    with tempfile.TemporaryDirectory(prefix="deckrp-gcu-") as tmp:
        root=source_root(gcu_download(),tmp)
        payload=collect_dir(root,"update")
        require(any(r.lower().endswith(".img") for r in payload),"Archive GCU sans IMG véhicule.")
        install(s,"cars",payload)
        try:budget_patch(s)
        except BaseException:
            rollback(s,"cars");raise
    print("GCU Car Pack installé. Teste les textures et la conduite en ville ; menu R > cars si soucis.")


# V4 : aucun compte, aucune authentification ni téléchargement Nexus.
GUI=False
LOG=DATA/"installation-v4.log"
DIALOG=None

MENU = [
    ("B","Installer / reprendre le pack — ZÉRO NEXUS"),
    ("M","Installer ou réparer un module séparément"),
    ("F","Densité des PNJ : +15 %, +25 %, +40 % ou désactiver"),
    ("I","Vérifier l'état de l'installation"),
    ("G","Réglages graphiques Steam Deck LCD"),
    ("R","Désinstaller un module"),
    ("D","Désinstaller tous les mods (sauvegardes conservées)"),
    ("P","Restaurer le préfixe Proton (après désinstallation)"),
    ("J","Afficher le journal complet"),
    ("Q","Quitter"),
]
MODULE_MENU = [
    ("1","FusionFix"),("2","d3dx9_43 — Protontricks"),
    ("3","Sauvegarde à 100 %"),("4",".NET Framework 4.7.2"),
    ("5","ScriptHookDotNet CE 1.7.1.8"),("6","GTA IV Overhaul — carrière criminelle (expérimental)"),
    ("7","Visual C++ x86 — Protontricks"),("8","Liberty Unlocked — intérieurs"),
    ("9","Textures légères"),("L","Liberty's Legacy Trainer — source GTAForums (option)"),
    ("C","GCU — véritables marques automobiles"),("T","Marquer un module testé"),
]
def dialog(*args, title="GTA IV • Deck RP"):
    require(DIALOG, "KDialog indisponible. Utilise le script Python dans Konsole.")
    return subprocess.run([DIALOG,"--title",title,*map(str,args)],text=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
def notify_gui(message):
    if GUI:
        subprocess.Popen([DIALOG,"--title","GTA IV • Deck RP","--passivepopup",str(message), "6"],
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def menu_gui(message, options):
    args=[x for pair in options for x in pair]
    r=dialog("--menu",message,*args)
    return r.stdout.strip() if r.returncode==0 else None
def gui_input(prompt=""):
    if prompt.startswith("Choix"):
        val=menu_gui("Liberty City RP • Steam Deck LCD\nSources publiques uniquement — sans Nexus",MENU)
        if val=="M":return menu_gui("Choisis le module à installer / tester",MODULE_MENU) or ""
        return val or "Q"
    if prompt.startswith("Jeu introuvable"):
        r=dialog("--getexistingdirectory",str(HOME))
    elif prompt.startswith("Chemin"):
        r=dialog("--getopenfilename",str(download_dir()),"*.zip *.rar *.7z *.archive|Archives")
    else:r=dialog("--inputbox",prompt)
    return r.stdout.rstrip("\n") if r.returncode==0 else ""
def download_dir():
    try:
        r=subprocess.run(["xdg-user-dir","DOWNLOAD"],capture_output=True,text=True,check=True)
        p=Path(r.stdout.strip())
        if p.is_absolute() and p.is_dir():return p
    except (OSError,subprocess.SubprocessError):pass
    for p in (HOME/"Téléchargements",HOME/"Downloads"):
        if p.is_dir():return p
    return HOME/"Downloads"
def archive_magic(p):
    try:
        if not p.is_file() or p.is_symlink():return False
        with p.open("rb") as f:return f.read(8).startswith((b"PK",b"Rar!",b"7z\xbc\xaf\x27\x1c"))
    except OSError:return False
def trainer_archive():
    # We have a verified author's forum page, not a verified direct binary URL.
    instructions=("Liberty's Legacy Trainer : téléchargement depuis la page GTAForums de l'auteur. "
      "Choisis l'archive 2.4.1 si elle est proposée ; sinon annule. Aucun renvoi vers Nexus. "
      "Une fois téléchargée, sélectionne l'archive pour l'installation automatique.")
    print(instructions)
    if GUI:
        choice=menu_gui(instructions,[("open","Ouvrir uniquement GTAForums"),("local","Utiliser mon archive locale"),("skip","Annuler")])
        require(choice in ("open","local"),"Trainer annulé.")
        if choice=="open":
            browser(TRAINER_PAGE)
            require(yes("L'archive officielle a été téléchargée ? (ne suis pas un lien Nexus)"),"Trainer annulé.")
        r=dialog("--getopenfilename",str(download_dir()),"*.zip *.rar *.7z|Archives")
        require(r.returncode==0 and r.stdout.strip(),"Trainer annulé.")
        p=Path(r.stdout.strip())
    else:
        browser(TRAINER_PAGE)
        p=Path(input("Chemin de l'archive officielle : ").strip()).expanduser()
    require(archive_magic(p),"Archive ZIP/RAR/7z invalide.")
    require(re.search(r"2[. _-]4[. _-]1",p.name) or yes("Tu confirmes la version 2.4.1 dans le fichier de présentation officiel ?"),"Version non confirmée.")
    return p

class GuiProgress:
    def __init__(self,label,cancellable=True):
        self.bus=None
        self.cmd=next((p for p in ("qdbus6","qdbus","qdbus-qt5","/usr/lib/qt6/bin/qdbus") if shutil.which(p)),None)
        if not self.cmd:return
        try:
            r=dialog("--progressbar",label,"0")
            parts=r.stdout.strip().split()
            if r.returncode==0 and len(parts)==2:
                self.bus=parts
                if cancellable:self.call("showCancelButton", "true")
        except (OSError,subprocess.SubprocessError):pass
    def call(self,method,*args):
        if self.bus:
            try:return subprocess.run([self.cmd,*self.bus,method,*args],capture_output=True,text=True,timeout=3).stdout.strip()
            except (OSError,subprocess.SubprocessError):pass
        return ""
    def cancelled(self):return self.call("wasCancelled").lower()=="true"
    def close(self):self.call("close")
def patch_population(raw,percent):
    # Ne touche qu'au champ #Peds des lignes de données introduites par un en-tête documenté.
    require(percent in (15,25,40),"Densité non autorisée.")
    output=[];expected=0;count=0
    for line in raw.splitlines(keepends=True):
        core=line.rstrip(b"\r\n")
        if re.match(rb"^\s*//\s*#Peds\s+#Scenario\s+#Cars\b",core,re.I):
            expected=len(core.lstrip().removeprefix(b"//").split())
        elif re.match(rb"^\s*//\s*POPCYCLE_ZONE_",core,re.I):
            expected=0
        elif expected and re.fullmatch(rb"\s*\d+(?:[ \t]+\d+)+[ \t]*",core):
            cols=core.split()
            require(len(cols)==expected,"Format popcycle.dat inconnu : aucun changement.")
            old=int(cols[0])
            # Keep the original time-of-day rhythm, leave traffic and group percentages alone.
            new=old if old>=110 else min(110,(old*(100+percent)+50)//100)
            line=re.sub(rb"^(\s*)\d+",lambda m:m.group(1)+str(new).encode(),line,count=1)
            count+=1
        output.append(line)
    require(count>=24,"En-têtes/lignes de popcycle.dat non reconnus : aucun changement.")
    return b"".join(output),count
def population(s,percent=25):
    require("fusionfix" in s["stages"],"FusionFix requis.")
    game=Path(s["game"])
    base=target(game,"common/data/popcycle.dat")
    overlay=target(game,"update/common/data/popcycle.dat")
    require(base.is_file(),"popcycle.dat original introuvable.")
    if "population" in s["stages"]:
        require(not overlay.is_file() or sha(overlay)==s["stages"]["population"].get("sha256"),"Population modifiée en dehors du script : aucun écrasement.")
    else:require(not overlay.exists(),"Un autre mod utilise déjà popcycle.dat : aucune superposition.")
    modified,count=patch_population(base.read_bytes(),percent) if percent else (None,0)
    if "population" in s["stages"]:rollback(s,"population")
    if not percent: print("Population d’origine restaurée.");return
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"popcycle.dat";p.write_bytes(modified)
        install(s,"population",{"update/common/data/popcycle.dat":p})
    s["stages"]["population"].update({"percent":percent,"sha256":sha(overlay)})
    persist(s);print(f"Population : +{percent} % sur les plafonds de piétons de {count} lignes, trafic inchangé. Test en jeu requis.")
def population_menu(s):
    opts=[("15","+15 % — prudent"),("25","+25 % — recommandé pour le Deck LCD"),("40","+40 % — expérimental"),("0","Désactiver (population originale)")]
    if GUI:choice=menu_gui("Densité locale des piétons — teste en ville avec ton plafond de 30 FPS.",opts)
    else:
        for a,b in opts:print(a,b)
        choice=input("Densité : ")
    if choice in ("15","25","40","0"):population(s,int(choice))

def gui_main():
    global GUI,DIALOG
    import builtins,traceback
    GUI=True;DIALOG=shutil.which("kdialog")
    if not DIALOG:
        raise Stop("KDialog absent : utilise le fichier Python en mode Konsole.")
    DATA.mkdir(parents=True,exist_ok=True)
    with LOG.open("a",encoding="utf-8",buffering=1) as lf:
        sys.stdout=lf;sys.stderr=lf
        builtins.input=gui_input
        # Retain output from external commands in the same log, including Protontricks.
        oldout=os.dup(1);olderr=os.dup(2)
        os.dup2(lf.fileno(),1);os.dup2(lf.fileno(),2)
        try:
            print("\n--- Session V4",time.strftime("%Y-%m-%d %H:%M:%S"),"---")
            main()
        except (Stop,OSError,ValueError,subprocess.SubprocessError) as e:
            print("ARRÊT :",e);dialog("--error",str(e))
        except Exception as e:
            traceback.print_exc();dialog("--error","Erreur inattendue : "+str(e)+"\nJournal : "+str(LOG))
        finally:
            lf.flush();os.dup2(oldout,1);os.dup2(olderr,2);os.close(oldout);os.close(olderr)
            sys.stdout=sys.__stdout__;sys.stderr=sys.__stderr__


def yes(question):
    if GUI:return dialog("--yesno",question).returncode==0
    return input(question + " [o/N] ").strip().lower() in ("o", "oui", "y", "yes")

def require(ok, message):
    if not ok: raise Stop(message)

def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + "-" + str(time.time_ns() % 1000000)

def persist(s):
    t = STATE.with_suffix(".tmp")
    with t.open("w") as f:
        json.dump(s, f, indent=2, ensure_ascii=False)
        f.flush(); os.fsync(f.fileno())
    t.replace(STATE)

def choose(title, paths):
    paths = list(dict.fromkeys(paths))
    require(paths, "Aucun résultat : " + title)
    if len(paths)==1:
        print(title + " :", paths[0]); return paths[0]
    if GUI:
        n=menu_gui(title,[(str(i),str(p)) for i,p in enumerate(paths)])
        require(n is not None,"Annulé.")
        return paths[int(n)]
    require(not AUTO,"Choix ambigu : "+title+". Utilise le menu individuel si nécessaire.")
    print(title)
    for i,p in enumerate(paths,1): print(f" {i}. {p}")
    try: n=int(input("Numéro (0 annule) : "))
    except ValueError: raise Stop("Annulé.")
    require(1<=n<=len(paths), "Annulé.")
    return paths[n-1]

def steam_libraries():
    roots = [HOME/".local/share/Steam", HOME/".steam/steam", HOME/".steam/Steam"]
    roots += list(Path("/run/media/deck").glob("*")) + list(Path("/run/media/deck").glob("*/SteamLibrary"))
    libs = []
    for r in roots:
        if (r/"steamapps").is_dir(): libs.append(r.resolve())
        v = r/"steamapps/libraryfolders.vdf"
        if v.is_file():
            for m in re.finditer(r'"path"\s*"([^"]+)"',v.read_text(errors="replace")):
                p = Path(m.group(1).replace("\\\\","\\"))
                if (p/"steamapps").is_dir(): libs.append(p.resolve())
    return list(dict.fromkeys(libs))

def detect():
    libs = steam_libraries()
    games=[]
    for l in libs:
        a=l/"steamapps"/f"appmanifest_{APP}.acf"
        if not a.is_file(): continue
        m=re.search(r'"installdir"\s*"([^"]+)"',a.read_text(errors="replace"))
        if m:
            base=l/"steamapps/common"/m.group(1)
            for g in (base,base/"GTAIV"):
                if (g/"GTAIV.exe").is_file(): games.append(g.resolve())
    if not games:
        p=input("Jeu introuvable. Colle le dossier contenant GTAIV.exe (vide = annuler) : ").strip().strip('"')
        require(p, "Installe GTA IV depuis Steam.")
        games=[Path(p).expanduser().resolve()]
    game=choose("Installation GTA IV",games)
    require((game/"GTAIV.exe").is_file(),"GTAIV.exe absent.")
    prefixes=[(l/"steamapps/compatdata"/APP).resolve() for l in libs if (l/"steamapps/compatdata"/APP/"pfx/system.reg").is_file()]
    if not prefixes:
        raise Stop("Préfixe introuvable : lance GTA IV depuis Steam, connecte Rockstar, puis quitte le jeu et le launcher.")
    prefix=choose("Préfixe Proton de GTA IV",prefixes)
    return game,prefix

def version(exe):
    # VS_FIXEDFILEINFO : signature, structure version, file version MS et LS.
    b=exe.read_bytes()
    for m in re.finditer(b'\xbd\x04\xef\xfe',b):
        if m.start()+16>len(b): continue
        _,st,ms,ls=struct.unpack_from("<4I",b,m.start())
        if st==0x00010000:
            return (ms>>16,ms&65535,ls>>16,ls&65535)

def guard():
    # Wine expose généralement le nom de l'exécutable dans comm/cmdline.
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            c=(proc/"comm").read_text().strip().lower()
            args=(proc/"cmdline").read_bytes().lower().split(b"\0")
            if c in ("gtaiv.exe","playgtaiv.exe","rockstarservic","launcher.exe","launcherpatcher"):
                raise Stop("Ferme GTA IV et Rockstar Launcher avant toute modification.")
            if any(a.replace(b"\\",b"/").split(b"/")[-1] in (b"gtaiv.exe",b"playgtaiv.exe") for a in args):
                raise Stop("GTA IV semble en cours : quitte-le.")
        except (FileNotFoundError, PermissionError, ProcessLookupError): pass
    require(AUTO or yes("GTA IV et Rockstar Launcher sont bien fermés ?"),"Annulé.")

def browser(url):
    require(url==TRAINER_PAGE,"Ouverture de site non autorisée.")
    print("Source officielle/auteur :",url)
    if shutil.which("xdg-open"): subprocess.Popen(["xdg-open",url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def ask_file(url,instructions):
    # Only used for the existing save importer.
    require(url==SAVE_PAGE,"Source non approuvée.")
    return public_download("save")

def safe_extract(zpath, root):
    with zipfile.ZipFile(zpath) as z:
        items=z.infolist()
        require(len(items)<100000 and sum(x.file_size for x in items)<8*1024**3,"Archive trop volumineuse.")
        require(shutil.disk_usage(root).free>sum(x.file_size for x in items)+128*1024**2,"Espace insuffisant pour extraire.")
        seen=set()
        for i in items:
            rel=Path(i.filename.replace("\\","/"))
            require(not rel.is_absolute() and ".." not in rel.parts and ":" not in str(rel),"Chemin interdit dans ZIP.")
            require(not stat.S_ISLNK(i.external_attr>>16),"Lien symbolique interdit dans ZIP.")
            if i.is_dir(): continue
            case=str(rel).casefold()
            require(case not in seen,"Nom de fichier ZIP ambigu.")
            seen.add(case)
            p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,p.open("xb") as dst: shutil.copyfileobj(src,dst)
            try:os.utime(p,(time.mktime(i.date_time+(0,0,-1)),)*2)
            except (ValueError,OverflowError,OSError):pass

def source_root(p, tmp):
    if p.is_dir(): return p
    if zipfile.is_zipfile(p):
        root=Path(tmp)/"extrait";root.mkdir();safe_extract(p,root);return root
    with p.open("rb") as f:magic=f.read(8)
    if magic.startswith((b"Rar!",b"7z\xbc\xaf\x27\x1c")):
        root=Path(tmp)/"extrait";root.mkdir();libarchive_extract(p,root);return root
    return p

def files_under(root):
    require(not root.is_symlink(),"Lien symbolique refusé.")
    if root.is_file():return [root]
    fs=[]
    for dp,ds,ns in os.walk(root,followlinks=False):
        d=Path(dp)
        require(not any((d/n).is_symlink() for n in ds+ns),"Lien symbolique dans le paquet.")
        fs += [d/n for n in ns]
    return fs

def locate_dir(root,name,required=True):
    if root.is_file():
        require(not required,f"Dossier {name} absent.");return None
    ds=[x for x in [root,*root.rglob("*")] if x.is_dir() and not x.is_symlink() and x.name.lower()==name.lower()]
    if not ds and not required:return None
    return choose(f"Dossier {name} à installer",ds)

def find_name(root,name,required=True):
    fs=[f for f in files_under(root) if f.name.lower()==name.lower()]
    if not fs and not required:return None
    return choose(f"Fichier {name}",fs)

def collect_dir(root,name,required=True):
    d=locate_dir(root,name,required)
    if not d:return {}
    return {str(Path(name)/p.relative_to(d)):p for p in files_under(d) if p.name!=".DS_Store"}

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def target(game,rel):
    p=Path(rel)
    require(not p.is_absolute() and ".." not in p.parts and len(p.parts)>0,"Chemin non autorisé.")
    # Les noms Windows sont insensibles à la casse. Ne pas créer un doublon.
    current=game
    for part in p.parts:
        if current.is_dir():
            matches=[x for x in current.iterdir() if x.name.casefold()==part.casefold()]
            require(len(matches)<=1,"Collision de casse : "+str(current/part))
            current=matches[0] if matches else current/part
        else:current=current/part
        require(not current.is_symlink(),"Lien dans la destination : "+str(current))
    require(current.is_relative_to(game),"Destination hors du jeu.")
    return current

def permitted(rel):
    p=Path(rel); a=p.parts[0].lower()
    if p.name.lower() in ("gtaiv.exe","playgtaiv.exe","launchgtaiv.exe","xlive.dll","d3d9.dll","dxgi.dll"):
        return False
    if p.suffix.lower() in (".exe",".bat",".cmd",".ps1",".sh",".msi",".lnk",".url"):
        return False
    if len(p.parts)>1:return a in ("plugins","update","scripts","liberty's legacy","gta4sounds")
    return a in ("gta4settings.ini","liberty's legacy.asi","dinput8.dll","scripthook.dll","scripthookdotnet.asi","scripthookdotnet.dll","scripthookdotnet.ini","acompleteeditionhook.asi") or a.startswith("scripthookdotnet.") and p.suffix.lower() in (".cfg",".xml",".txt")

def rollback(s, key):
    game=Path(s["game"]);rec=s["stages"].get(key)
    if not rec:return
    if key=="cars":restore_budget(s,key)
    folder=game/".deck-rp-recovery"/(stamp()+"-"+key)
    require(not (game/".deck-rp-recovery").is_symlink(),"Dossier récupération non sûr.")
    # Désactiver le loader ou le plugin d'abord si présent.
    paths=sorted(rec["files"],key=lambda x: 0 if Path(x).suffix.lower() in (".asi",".dll") else 1)
    for rel in paths:
        p=target(game,rel)
        if p.is_file():
            dst=folder/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            p.rename(dst)
        elif p.exists():
            raise Stop("Fichier devenu dossier, non modifié : "+str(p))
    for rel in sorted(rec.get("dirs",[]),key=lambda r:len(Path(r).parts),reverse=True):
        p=target(game,rel)
        if p.is_dir():
            try:p.rmdir()
            except OSError:pass
    del s["stages"][key];persist(s)
    print("Retiré :",key,"— fichiers conservés sous",folder)

def install(s,key, payload):
    require(key not in s["stages"],"Déjà installé. Retire d'abord cette étape si tu veux la réinstaller.")
    game=Path(s["game"]);planned={};seen=set();shared=[];hashes={}
    require(payload,"Aucun fichier à installer.")
    for rel,src in payload.items():
        require(permitted(rel),"Fichier non autorisé : "+rel)
        require(src.is_file() and not src.is_symlink(),"Source non sûre.")
        dst=target(game,rel);actual=str(dst.relative_to(game))
        require(actual.casefold() not in seen,"Collision dans le paquet : "+actual)
        seen.add(actual.casefold())
        hashes[actual]=sha(src)
        if dst.exists():
            require(dst.is_file() and sha(dst)==hashes[actual],"Conflit : "+actual+" existe déjà. Aucun fichier écrasé.")
            shared.append(actual)
            continue
        planned[actual]=src
    require(shutil.disk_usage(game).free>sum(p.stat().st_size for p in planned.values())+64*1024**2,"Espace insuffisant.")
    dirs=set()
    for rel in planned:
        for parent in Path(rel).parents:
            if parent!=Path(".") and not (game/parent).exists():dirs.add(str(parent))
    print(f"{key} : {len(planned)} nouveaux fichiers, {len(payload)-len(planned)} identiques conservés.")
    require(AUTO or yes("Installer cette étape ?"),"Annulé.")
    # Journal avant la première copie : même une interruption reste récupérable.
    s["stages"][key]={"files":list(planned),"dirs":list(dirs),"shared":shared,"hashes":hashes,"status":"en cours"}
    s["owned_roots"]=sorted(set(s.get("owned_roots",[])) | {d for d in dirs if len(Path(d).parts)==1})
    persist(s)
    try:
        for rel,src in planned.items():
            dst=target(game,rel);dst.parent.mkdir(parents=True,exist_ok=True)
            with src.open("rb") as a,dst.open("xb") as b:shutil.copyfileobj(a,b)
        s["stages"][key]["status"]="installé, test requis"
        result=verify(game,s["stages"][key],target)
        require(result["integrity"]=="verified","Contrôle après copie en échec.")
        persist(s)
    except BaseException:
        rollback(s,key);raise
    print("Installation terminée. Lance GTA IV, teste, puis ferme-le.")

def check_clean(s):
    g=Path(s["game"])
    if "fusionfix" not in s["stages"]:
        for p in g.iterdir():
            if p.name.lower() in ("dinput8.dll","scripts","plugins","update","xlive.dll","d3d9.dll","dxgi.dll","scripthook.dll") or p.suffix.lower()==".asi":
                require(not p.exists() or p.is_dir() and not any(p.iterdir()),f"Installation non vierge : {p.name}. Utilise une copie propre ou retire les anciens mods.")

def download_ff():
    return public_download("fusionfix")

def fusion(s):
    check_clean(s)
    with tempfile.TemporaryDirectory(prefix="deckrp-") as tmp:
        root=source_root(download_ff(),tmp)
        loader=find_name(root,"dinput8.dll")
        plug=collect_dir(root,"plugins")
        upd=collect_dir(root,"update")
        require(any("fusionfix" in r.lower() and r.lower().endswith(".asi") for r in plug),"Plugin FusionFix absent.")
        install(s,"fusionfix",{"dinput8.dll":loader,**plug,**upd})
    print("Dans Steam > Propriétés > Général > Options de lancement :\n"+LAUNCH)
    print("Tu dois aussi installer d3dx9_43 (menu 2). Distant Lights est intégré : pas de Project2DFX en double.")

def profile_dirs(prefix):
    u=Path(prefix)/"pfx/drive_c/users/steamuser"
    results=[]
    for doc in ("Documents","My Documents"):
        root=u/doc/"Rockstar Games/GTA IV"
        for parent in (root/"Profiles",root/"savegames"):
            if parent.is_dir():
                children=[p.resolve() for p in parent.iterdir() if p.is_dir() and re.fullmatch(r"[0-9a-fA-F]{8,32}",p.name)]
                results+=children
                if any(p.is_file() and re.fullmatch(r"SGTA4\d\d",p.name,re.I) for p in parent.iterdir()):results.append(parent.resolve())
        if (root/"Profiles").is_dir():
            results += [p.resolve() for p in (root/"Profiles").iterdir() if p.is_dir() and any(x.is_file() and re.fullmatch(r"SGTA4\d\d",x.name,re.I) for x in p.iterdir())]
    return list(dict.fromkeys(results))

def import_save(s):
    prefix=Path(s["prefix"])
    profs=profile_dirs(prefix)
    require(profs,"Aucun profil détecté. Lance GTA IV, connecte Rockstar et démarre si nécessaire jusqu'au premier moment jouable, quitte sans refaire les missions. Relance le script.")
    profile=choose("Profil de sauvegarde (Rockstar)",profs)
    with tempfile.TemporaryDirectory(prefix="deckrp-save-") as tmp:
        p=ask_file(SAVE_PAGE,"Prends la sauvegarde GTA IV (Niko) Complete Edition terminée à 100%, pas TLAD/TBoGT.")
        root=source_root(p,tmp)
        candidates=[p for p in files_under(root) if re.fullmatch(r"SGTA4\d\d",p.name,re.I)]
        f=choose("Sauvegarde à importer",[p for p in candidates if p.name.upper()=="SGTA400"] if AUTO else candidates)
        require(f.stat().st_size>1024 and f.stat().st_size<64*1024**2,"Taille de sauvegarde inhabituelle.")
        names={p.name.casefold() for p in profile.iterdir()}
        slot=next((profile/f"SGTA4{i:02}" for i in range(12) if f"sgta4{i:02}" not in names),None)
        require(slot,"Tous les emplacements manuels sont occupés : aucun n'a été écrasé.")
        backup=DATA/"saves"/stamp();backup.mkdir(parents=True)
        for p in profile.iterdir():
            if p.is_file() and re.fullmatch(r"SGTA4\d\d",p.name,re.I):shutil.copy2(p,backup/p.name)
        require(AUTO or yes(f"Importer {f.name} dans {slot.name} (nouvel emplacement) ?"),"Annulé.")
        with f.open("rb") as a,slot.open("xb") as b:shutil.copyfileobj(a,b)
        s.setdefault("saves",[]).append(str(slot));persist(s)
    print("Sauvegarde importée. Dans GTA IV > Pause > Jeu > Charger une partie. Choisis la partie terminée.")
    print("En cas de conflit Rockstar Cloud, ne sélectionne pas une version distante qui écrase tes saves.")

def snapshot(s):
    if s.get("snapshot") and Path(s["snapshot"]).is_dir():return
    prefix=Path(s["prefix"])
    require(prefix.name==APP and (prefix/"pfx/system.reg").is_file(),"Préfixe non reconnu.")
    require(not (prefix/"pfx").is_symlink(),"pfx est un lien : copie de sécurité manuelle nécessaire.")
    total=0
    for dp,ds,fs in os.walk(prefix,followlinks=False):
        for n in fs:
            p=Path(dp)/n
            if not p.is_symlink():
                try:total+=p.stat().st_size
                except OSError:pass
    require(shutil.disk_usage(prefix.parent).free>total+512*1024**2,"Espace insuffisant pour la sauvegarde du préfixe.")
    snap=prefix.parent/(APP+".deckrp-backup-"+stamp())
    print(f"Copie de sécurité du préfixe GTA IV (~{total/1024**3:.1f} Gio) :",snap)
    require(AUTO or yes("Créer cette copie avant Protontricks ?"),"Annulé.")
    shutil.copytree(prefix,snap,symlinks=True)
    # Les documents peuvent être externes au préfixe : copier aussi les saves.
    external=DATA/"saves"/("avant-proton-"+stamp());external.mkdir(parents=True)
    for i,p in enumerate(profile_dirs(prefix)):
        sub=external/str(i);sub.mkdir()
        for f in p.iterdir():
            if f.is_file() and re.fullmatch(r"SGTA4\d\d",f.name,re.I):shutil.copy2(f,sub/f.name)
    s["snapshot"]=str(snap);persist(s)

def proton_cmd():
    if shutil.which("protontricks"):return ["protontricks"]
    require(shutil.which("flatpak"),"Installe Protontricks via Discover.")
    app="com.github.Matoking.protontricks"
    if subprocess.run(["flatpak","info",app],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
        require(AUTO or yes("Installer Protontricks (Flatpak Flathub, sans sudo) ?"),"Installe Protontricks dans Discover.")
        subprocess.run(["flatpak","install","--user","-y","flathub",app],check=True)
    return ["flatpak","run",app]

def dependencies(s, which):
    snapshot(s)
    if which=="dotnet472":
        print("Risque de compatibilité Proton. Essai sur le préfixe existant, sauvegardé.")
        print("Si échec : ne réinstalle pas à l'aveugle. Menu restauration puis guide GE-Proton :\n"+GUIDE)
        require(AUTO or yes("Tenter .NET Framework 4.7.2 ? Cela peut durer 5 à 30 minutes."),"Annulé.")
    cmd=proton_cmd()
    box=GuiProgress("Installation de "+which+" — patiente, cela peut durer plusieurs minutes",False) if GUI else None
    try:subprocess.run(cmd+[APP,"-q",which],check=True)
    finally:
        if box:box.close()
    s.setdefault("dependencies",{})[which]="commande terminée, vérification en jeu requise"
    persist(s);print("Terminé :",which,". Le vrai test se fait dans le jeu.")

def restore_prefix(s):
    snap=Path(s.get("snapshot","/inexistant"))
    prefix=Path(s["prefix"])
    require(snap.is_dir() and snap.parent==prefix.parent and snap.name.startswith(APP+".deckrp-backup-") and (snap/"pfx/system.reg").is_file(),"Sauvegarde du préfixe introuvable.")
    require(yes("Restaurer l'ancien préfixe ? Le préfixe actuel entier sera archivé à côté, avec ses données internes."),"Annulé.")
    current=prefix.parent/(APP+".deckrp-after-"+stamp())
    prefix.rename(current)
    try:snap.rename(prefix)
    except BaseException:
        current.rename(prefix);raise
    s.pop("snapshot",None);s["dependencies"]={};persist(s)
    print("Préfixe restauré. Données récentes conservées dans",current)
    print("Les sauvegardes dans Documents externe ne sont pas modifiées.")

def hook(s,native_only=False):
    require("fusionfix" in s["stages"],"FusionFix requis.")
    require(not ("native" in s["stages"] and not native_only),"Hook natif déjà suivi : retire-le avant de passer au hook complet.")
    if not native_only:require(s.get("dependencies",{}).get("dotnet472") or yes(".NET 4.7.2 est déjà installé et vérifié ?"),"Installe .NET d'abord.")
    with tempfile.TemporaryDirectory(prefix="deckrp-hook-") as tmp:
        root=source_root(public_download("hook"),tmp)
        names=["ScriptHook.dll","aCompleteEditionHook.asi"]
        if not native_only:names.append("ScriptHookDotNet.asi")
        payload={n:find_name(root,n) for n in names}
        if not native_only:
            for n in ("ScriptHookDotNet.dll","ScriptHookDotNet.ini","ScriptHookDotNet.cfg","ScriptHookDotNet.xml"):
                f=find_name(root,n,False)
                if f:payload[n]=f
        install(s,"native" if native_only else "hook",payload)
        s["stages"]["native" if native_only else "hook"]["source"]="Tomasak 1.7.1.8; bundled CE patch";persist(s)
    print("Hook CE installé. Teste le jeu et le rechargement de sauvegarde avant de jouer longtemps.")
def add_mod(s,key):
    require("fusionfix" in s["stages"],"FusionFix requis.")
    require(key in ("overhaul","trainer","unlocked","textures"),"Module indisponible dans cette variante.")
    if key=="overhaul":
        require("hook" in s["stages"],"ScriptHookDotNet requis.")
        require(s["stages"]["hook"].get("source","").startswith("Tomasak 1.7.1.8"),"Hook précédent non validé pour Overhaul : retire-le puis installe le hook public Tomasak.")
        require(not any(k in s["stages"] for k in ("activities","survival")),"Retire les anciens modules RP avant Overhaul ; pas de superposition.")
        require(AUTO or yes("Ce mod est expérimental, testé par son auteur sur une configuration Windows. Installer pour essai ?"),"Annulé.")
    if key=="trainer":
        if not any(k in s["stages"] for k in ("hook","native")):
            require(yes("Installer d'abord le hook natif public ?"),"Annulé.")
            hook(s,native_only=True)
    with tempfile.TemporaryDirectory(prefix="deckrp-mod-") as tmp:
        root=source_root(trainer_archive() if key=="trainer" else public_download(key),tmp)
        if key=="overhaul":
            payload={"scripts/GTA4Overhaul.net.dll":find_name(root,"GTA4Overhaul.net.dll"),
              "GTA4Settings.ini":find_name(root,"GTA4Settings.ini")}
            payload.update(collect_dir(root,"GTA4Sounds"))
        elif key=="trainer":
            payload={"Liberty's Legacy.asi":find_name(root,"Liberty's Legacy.asi"),**collect_dir(root,"Liberty's Legacy")}
        else:
            payload=collect_dir(root,"update")
        install(s,key,payload)
    if key=="overhaul":print("Overhaul : F7 tutoriel, F10 téléphone, F5 réputation. Configure le pavé numérique via Steam Input. Surveille stabilité et RAM.")
    if key=="trainer":print("Trainer : RB+X ou F11. Teste séparément des autres scripts.")

def validated(s,key):
    if key in s["stages"]:
        require(yes("As-tu vraiment testé en jeu et rechargé la sauvegarde sans crash ?"),"Test requis.")
        s["stages"][key]["status"]="test utilisateur OK";persist(s)

def status(s):
    print("\nJeu :",s["game"],"\nPréfixe :",s["prefix"])
    print("Version :",version(Path(s["game"])/"GTAIV.exe"))
    for k,v in s["stages"].items():
        missing=[r for r in v["files"] if not (Path(s["game"])/r).is_file()]
        print(f"  {k}: {v['status']} ({len(v['files'])} fichiers; {len(missing)} manquants)" + (f" — +{v.get('percent',0)} % PNJ" if k=="population" else ""))
    for k,v in s.get("dependencies",{}).items():print(f"  {k}: {v}")
    for p in s.get("saves",[]):print("  Partie importée :",p)
    print("Backup préfixe :",s.get("snapshot","aucun"))

def settings():
    print("""
RÉGLAGES CONSEILLÉS — Deck LCD, objectif 30 FPS, pas garantie
Steam : 60 Hz, limite 30 FPS (ou 30 FPS FusionFix, pas deux limiteurs).
1280 x 800 (si disponible), textures élevées, ombres moyen,
ombres nocturnes faible/désactivé, reflets moyen, distance vue 25,
distance détails 30, densité véhicules 30, SMAA/FXAA.
Distant Lights activé (FusionFix), brouillard/occlusion modérés.
Pas de ReShade/ENB, DLL DXVK supplémentaires ni commandline.txt forcé.
Passer en 1152x720/FSR SteamOS si besoin, tester dehors et en conduite.
Steam > Propriétés > Général > Options de lancement :
"""+LAUNCH)
    print("Pour Overhaul, associe les raccourcis F7/F10 et les touches du pavé numérique dans Steam Input.")

def test_prompt(s,key):
    print("Teste l'étape en jeu, puis quitte complètement GTA IV et Rockstar.")
    if input("Écris OK seulement si le test en jeu est réussi (Entrée sinon) : ").strip().upper()!="OK":
        raise Stop("Installation guidée interrompue. Reprends via les options individuelles après diagnostic.")
    guard()
    if key in s["stages"]:
        s["stages"][key]["status"]="test utilisateur OK";persist(s)

def guided(s):
    full_auto(s)

def vdf_parse(text):
    # Petit parseur KeyValues 1 : conserve les positions, n'écrase pas le reste du fichier.
    rx=re.compile(r'//[^\n]*|"(?:\\.|[^"\\])*"|[{}]|[^\s{}"]+')
    tokens=[m for m in rx.finditer(text) if not m.group().startswith("//")]
    pos=0
    def val(t):
        st=t.group()
        return st[1:-1].replace('\\\"','"').replace('\\\\','\\') if st.startswith('"') else st
    def block(nested=False):
        nonlocal pos
        node={"children":[],"end":len(text)}
        while pos<len(tokens):
            k=tokens[pos];pos+=1
            if k.group()=="}":
                require(nested,"VDF invalide : accolade inattendue.")
                node["end"]=k.start();return node
            require(k.group()!="{","VDF invalide : clé absente.")
            require(pos<len(tokens),"VDF incomplet.")
            v=tokens[pos];pos+=1
            if v.group()=="{":
                child=block(True);child["start"]=k.start();child["stop"]=tokens[pos-1].end()
            else:
                require(v.group()!="}","VDF valeur absente.")
                child={"value":val(v),"start":k.start(),"stop":v.end(),"vstart":v.start(),"vstop":v.end()}
            child["key"]=val(k);node["children"].append(child)
        require(not nested,"VDF incomplet.")
        return node
    return block()

def vdf_child(node,key):
    choices=[x for x in node.get("children",[]) if x["key"].casefold()==key.casefold()]
    require(len(choices)<=1,"Clé VDF ambiguë : "+key)
    return choices[0] if choices else None

def vdf_path(node,keys):
    for k in keys:
        node=vdf_child(node,k)
        if node is None:return None
    return node

def vdf_quote(s):
    return '"'+s.replace('\\','\\\\').replace('"','\\"')+'"'

def steam_config():
    root=next((p.resolve() for p in (HOME/".local/share/Steam",HOME/".steam/steam",HOME/".steam/Steam") if (p/"userdata").is_dir()),None)
    require(root,"Steam userdata introuvable.")
    users=[p for p in (root/"userdata").glob("*/config/localconfig.vdf") if p.is_file()]
    if len(users)==1:return users[0]
    login=root/"config/loginusers.vdf"
    if login.is_file():
        node=vdf_path(vdf_parse(login.read_text(errors="strict")),["users"])
        if node:
            recent=[]
            for u in node.get("children",[]):
                f=vdf_child(u,"MostRecent")
                if f and f.get("value")=="1" and u["key"].isdigit():
                    uid=int(u["key"])-76561197960265728
                    p=root/"userdata"/str(uid)/"config/localconfig.vdf"
                    if p.is_file():recent.append(p)
            if len(recent)==1:return recent[0]
    return choose("Compte Steam actif",users)

def steam_running():
    return subprocess.run(["pgrep","-u",str(os.getuid()),"-x","steam"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0

def stop_steam():
    if not steam_running():return False
    require(shutil.which("steam"),"Ferme Steam manuellement avant de modifier ses options.")
    print("Fermeture de Steam (les autres téléchargements Steam peuvent être interrompus) …")
    subprocess.run(["steam","-shutdown"],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
    for _ in range(60):
        if not steam_running():
            time.sleep(2);return True
        time.sleep(1)
    raise Stop("Steam ne s'est pas fermé : configuration non modifiée.")

def restart_steam(was_running):
    if was_running and shutil.which("steam"):
        subprocess.Popen(["steam"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)

STEAM_VDF_PATH=["UserLocalConfigStore","Software","Valve","Steam","apps","12210"]
def edit_launch_text(text,expected=None,restore=False,new=None):
    app=vdf_path(vdf_parse(text),STEAM_VDF_PATH)
    require(app is not None and "children" in app,"Entrée GTA IV absente dans localconfig.vdf : lance une fois le jeu depuis Steam.")
    item=vdf_child(app,"LaunchOptions")
    old=item.get("value","") if item else None
    if restore:
        require(old==expected,"Les options Steam ont changé depuis : aucune modification automatique.")
        if new is None:
            # Retirer uniquement les caractères de la clé/valeur ajoutée.
            return text[:item["start"]]+text[item["stop"]:],old
        return text[:item["vstart"]]+vdf_quote(new)+text[item["vstop"]:],old
    if old and "WINEDLLOVERRIDES" in old:
        require(re.search(r'WINEDLLOVERRIDES=(?:"dinput8=n,b"|dinput8=n,b)(?:\s|$)',old),"WINEDLLOVERRIDES existant différent : conserve tes réglages, aucune écriture automatique.")
        return text,old
    if old:
        require("%command%" in old,"Options de lancement existantes non standard : ne pas modifier.")
        new='WINEDLLOVERRIDES="dinput8=n,b" '+old
    else:new=LAUNCH
    if item:return text[:item["vstart"]]+vdf_quote(new)+text[item["vstop"]:],old
    return text[:app["end"]]+'\n\t\t\t\t\t"LaunchOptions"\t\t'+vdf_quote(new)+'\n'+text[app["end"]:],old

def atomic_text_file(path,txt):
    tmp=path.with_name(path.name+".deckrp.tmp")
    require(not tmp.exists(),"Fichier temporaire existant : "+str(tmp))
    with tmp.open("x",encoding="utf-8",newline="") as f:
        f.write(txt);f.flush();os.fsync(f.fileno())
    shutil.copymode(path,tmp);tmp.replace(path)

def apply_steam_launch(s):
    p=steam_config()
    require(not p.is_symlink(),"localconfig.vdf est un lien : arrêt.")
    txt=p.read_bytes().decode("utf-8")
    new,old=edit_launch_text(txt)
    if new==txt:return
    newval=vdf_child(vdf_path(vdf_parse(new),STEAM_VDF_PATH),"LaunchOptions")["value"]
    backup=DATA/"backups"/(stamp()+"-localconfig.vdf");backup.parent.mkdir(parents=True,exist_ok=True);backup.write_bytes(p.read_bytes())
    s["steam_launch"]={"path":str(p),"old":old,"new":newval,"backup":str(backup)}
    persist(s);atomic_text_file(p,new)
    print("Option de lancement Steam ajoutée automatiquement (autres options conservées).")

def remove_steam_launch(s):
    rec=s.get("steam_launch")
    if not rec:return
    p=Path(rec["path"])
    if not p.is_file():print("Configuration Steam déplacée ; sauvegarde :",rec["backup"]);return
    has=stop_steam()
    try:
        txt=p.read_bytes().decode("utf-8")
        app=vdf_path(vdf_parse(txt),STEAM_VDF_PATH)
        node=vdf_child(app,"LaunchOptions") if app else None
        if (node.get("value") if node else None)==rec["old"]:
            s.pop("steam_launch",None);persist(s);return
        new,_=edit_launch_text(txt,expected=rec["new"],restore=True,new=rec["old"])
        atomic_text_file(p,new);s.pop("steam_launch",None);persist(s)
        print("Options de lancement Steam restaurées.")
    finally:restart_steam(has)

def full_auto(s):
    global AUTO
    require(yes("Pack public sans Nexus : FusionFix, sauvegarde 100 %, intérieurs, textures, voitures, population +25 %. Le script ferme temporairement Steam et sauvegarde le préfixe. Overhaul (RP criminel expérimental) sera proposé à part. Tu acceptes les téléchargements publics GTAinside et GitHub ?"),"Annulé.")
    AUTO=True;running=False
    try:
        guard()
        require(profile_dirs(Path(s["prefix"])),"Profil Rockstar absent. Lance le jeu une fois, connecte-toi et quitte.")
        if "fusionfix" not in s["stages"]:fusion(s)
        if "d3dx9_43" not in s.get("dependencies",{}):dependencies(s,"d3dx9_43")
        running=stop_steam()
        try:apply_steam_launch(s)
        finally:restart_steam(running);running=False
        if not s.get("saves"):import_save(s)
        skipped=[]
        for key,fn in [
            ("unlocked",lambda:add_mod(s,"unlocked")),
            ("textures",lambda:add_mod(s,"textures")),
            ("cars",lambda:install_cars(s)),
            ("population",lambda:population(s,25)),
        ]:
            if key in s["stages"]:continue
            try:fn()
            except (Stop,OSError,ValueError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
                print("Option non installée :",key,"—",str(e));skipped.append(key)
        if "overhaul" not in s["stages"] and yes("Ajouter GTA IV Overhaul ? Carrière criminelle, gangs, braquages, économie, planques. Expérimental : .NET + C++ et absence de validation sur Steam Deck. Tu peux le retirer ensuite."):
            try:
                require(not any(k in s["stages"] for k in ("activities","survival")),"Retire les anciens mods RP d'abord.")
                if "vcrun2022" not in s.get("dependencies",{}):dependencies(s,"vcrun2022")
                if "dotnet472" not in s.get("dependencies",{}):dependencies(s,"dotnet472")
                if "hook" not in s["stages"]:hook(s)
                add_mod(s,"overhaul")
            except (Stop,OSError,ValueError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
                print("RP expérimental non installé :",str(e));skipped.append("overhaul")
        status(s);settings()
        print("Installation de base terminée. Charge la sauvegarde 100 %. Aucun abonnement ni aucun accès Nexus.")
        print("Trainer optionnel : menu individuel L, archive officielle GTAForums si disponible. La faim/carburant n'est pas incluse.")
        if skipped:print("Modules à reprendre séparément :",", ".join(skipped))
    finally:
        AUTO=False;restart_steam(running)

def main():
    require(sys.version_info>=(3,9),"Python 3.9+ requis.")
    require(os.geteuid()!=0,"Ne lance pas avec sudo.")
    DATA.mkdir(parents=True,exist_ok=True)
    lock=(DATA/"lock").open("w")
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise Stop("Un autre installateur est déjà ouvert.")
    if STATE.exists():
        s=json.loads(STATE.read_text())
        require((Path(s["game"])/"GTAIV.exe").is_file(),"Jeu déplacé. Ne réinitialise pas le journal avant d'avoir retiré les mods.")
    else:
        g,p=detect();s={"game":str(g),"prefix":str(p),"stages":{},"dependencies":{},"saves":[]};persist(s)
    v=version(Path(s["game"])/"GTAIV.exe")
    print("GTA IV Deck RP v4 — Complete Edition 1.2.0.59 | Version détectée :",v)
    while True:
        print("""
 B  Installation automatique (sources publiques uniquement)
 F  Densité des PNJ
 J  Journal
 A  Installation guidée (reprise possible)
 1  FusionFix
 2  Dépendance d3dx9_43 (Protontricks)
 3  Importer une sauvegarde 100 %
 4  .NET Framework 4.7.2 (Protontricks)
 5  ScriptHookDotNet Tomasak 1.7.1.8 + hook CE
 6  GTA IV Overhaul (RP criminel, expérimental)
 7  Visual C++ x86 (Protontricks)
 8  Liberty Unlocked (option)
 9  Textures légères (option, Fusion Overloader)
 L  Liberty's Legacy (trainer, possible sans .NET)
 C  GCU Car Pack v1.3 (vraies voitures)
 T  Marquer une étape testée en jeu
 I  État + diagnostic
 G  Réglages Steam Deck
 R  Retirer un mod (ordre inverse conseillé)
 D  Retirer tous les mods installés par CE script
 P  Restaurer le préfixe Proton initial (optionnel)
 Q  Quitter
""")
        try:
            k=input("Choix : ").strip().upper()
            if k=="Q":return
            if k=="I":
                status(s)
                if GUI: dialog("--textbox",str(LOG),"850","500")
                continue
            if k=="G":
                settings()
                if GUI: dialog("--textbox",str(LOG),"850","500")
                continue
            if k=="J":
                if GUI:dialog("--textbox",str(LOG),"850","500")
                else:print("Journal disponible sous :",LOG)
                continue
            if k=="T":validated(s,choose("Étape",list(s["stages"])));continue
            if k not in ("A","B","1","2","3","4","5","6","7","8","9","L","C","F","R","D","P"):continue
            guard()
            if k not in ("R","D","P"):
                require(v==(1,2,0,59) or v is None and yes("Version inconnue. As-tu vérifié manuellement 1.2.0.59 dans les propriétés Windows du fichier ?"),"Version non ciblée. Aucun mod installé.")
                require(not any(x["status"]=="en cours" for x in s["stages"].values()),"Installation interrompue : retire l'étape incomplète avant de reprendre.")
            if GUI:notify_gui("Installation / modification en cours. Le journal sera affiché à la fin.")
            if k=="B":full_auto(s)
            elif k=="F":population_menu(s)
            elif k=="A":guided(s)
            elif k=="1":fusion(s)
            elif k=="2":dependencies(s,"d3dx9_43")
            elif k=="3":import_save(s)
            elif k=="4":dependencies(s,"dotnet472")
            elif k=="5":hook(s)
            elif k=="7":dependencies(s,"vcrun2022")
            elif k in ("6","8","9"):add_mod(s,{"6":"overhaul","8":"unlocked","9":"textures"}[k])
            elif k=="L":add_mod(s,"trainer")
            elif k=="C":install_cars(s)
            elif k=="R":
                stage=choose("Mod à retirer",list(s["stages"]))
                require(stage!="fusionfix" or len(s["stages"])==1,"Retire d'abord les autres mods.")
                require(stage!="hook" or not any(x in s["stages"] for x in ("activities","survival","overhaul")),"Retire d'abord les mods RP.")
                require(stage not in ("native","hook") or "trainer" not in s["stages"],"Retire d'abord le trainer.")
                shared={r for key,rec in s["stages"].items() if key!=stage for r in rec.get("shared",[])}
                require(not (set(s["stages"][stage]["files"]) & shared),"Fichiers partagés : retire d'abord le mod dépendant.")
                if yes("Retirer "+stage+" en conservant ses fichiers ?"):rollback(s,stage)
            elif k=="D":
                if yes("Retirer les fichiers de tous les mods suivis ? Les saves restent intactes."):
                    for stage in list(s["stages"])[::-1]:rollback(s,stage)
                    roots=[r for r in s.get("owned_roots",[]) if (Path(s["game"])/r).is_dir()]
                    if roots and yes("Archiver aussi les dossiers résiduels créés par le script (logs, configs et ajouts ultérieurs éventuels) ?"):
                        g=Path(s["game"])
                        folder=g/".deck-rp-recovery"/(stamp()+"-residus")
                        require(not (g/".deck-rp-recovery").is_symlink(),"Dossier récupération non sûr.")
                        for r in roots:
                            src=target(g,r);folder.mkdir(parents=True,exist_ok=True);src.rename(folder/r)
                        print("Résidus conservés dans",folder)
                    if s.get("steam_launch"):
                        try:remove_steam_launch(s)
                        except (Stop,OSError,ValueError) as e:print("Options Steam à vérifier :",e)
                    print("Mods retirés. Si l'option WINEDLLOVERRIDES a été ajoutée manuellement, supprime-la dans Steam. Les données générées non suivies sont inactives sans le loader.")
                    print("Menu P si tu veux aussi restaurer les dépendances du préfixe.")
            elif k=="P":
                require(not s["stages"],"Retire d'abord les mods avec D.");restore_prefix(s)
            if GUI:dialog("--textbox",str(LOG),"850","500")
        except (Stop,OSError,ValueError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
            print("\nARRÊT SÛR :",e)
            if GUI:dialog("--error",str(e)+"\nLes étapes terminées restent enregistrées.")
        except KeyboardInterrupt:print("\nInterrompu. Les étapes terminées restent suivies.")
        except EOFError:return

if __name__=="__main__":
    try:gui_main() if "--gui" in sys.argv else main()
    except (Stop,OSError,ValueError) as e:print("ARRÊT :",e);sys.exit(1)
    except (KeyboardInterrupt,EOFError):print("\nAnnulé.");sys.exit(1)
