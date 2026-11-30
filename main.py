"""Decky RPC bridge. Only predefined actions and no root/remote commands."""
import asyncio, json, os, re, subprocess
from pathlib import Path
import decky

HERE=Path(__file__).resolve().parent
SIMPLE={"base","prepare_proton","repair_windows","rp","measure","clean","cache","clean_proton","save","save_remove","trainer","install_protontricks"}
MODS={"fusionfix","unlocked","textures","cars","population","native","hook","overhaul","trainer"}

def allowed(a):
    return isinstance(a,str) and (a in SIMPLE or a in ("pop:0","pop:15","pop:25","pop:40") or re.fullmatch(r"save:[a-f0-9]{16}",a) is not None or (a.startswith(("on:","off:")) and a.split(":",1)[1] in MODS))

class Plugin:
    async def _main(self):
        self.proc=None
        self.mutex=asyncio.Lock()
        self.home=Path(decky.DECKY_USER_HOME).resolve()
        self.data=self.home/".local/share/gtaiv-deck-rp"
        self.env=os.environ.copy()
        # Decky may inject bundled library paths that break host Python/Flatpak.
        for k in ("LD_LIBRARY_PATH","LD_PRELOAD","PYTHONPATH","PYTHONHOME"):
            self.env.pop(k,None)
        self.env.update(HOME=str(self.home),USER=decky.DECKY_USER,LOGNAME=decky.DECKY_USER,
                        XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}",PYTHONUNBUFFERED="1",
                        PATH="/usr/local/bin:/usr/bin:/bin:"+str(self.home/".local/bin"))
        self.env.setdefault("DBUS_SESSION_BUS_ADDRESS","unix:path="+self.env["XDG_RUNTIME_DIR"]+"/bus")
        decky.logger.info("GTA IV Liberty City RP prêt (aucun changement automatique).")

    def _check(self):
        if os.geteuid()==0:raise RuntimeError("Le plugin refuse de travailler en root.")
        if self.data.resolve()!=self.data:raise RuntimeError("Dossier de données redirigé.")
        if not Path("/usr/bin/python3").is_file():raise RuntimeError("Python système absent.")

    async def get_status(self):
        try:
            self._check()
            proc=await asyncio.create_subprocess_exec("/usr/bin/python3",str(HERE/"worker.py"),"status",env=self.env,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,stdin=asyncio.subprocess.DEVNULL)
            try:out,err=await asyncio.wait_for(proc.communicate(),20)
            except asyncio.TimeoutError:
                proc.kill();await proc.communicate();raise RuntimeError("Diagnostic trop long.")
            if proc.returncode:raise RuntimeError(err.decode(errors="replace")[-600:])
            result=json.loads(out)
            if self.proc and self.proc.poll() is None:result["busy"]=True
            return result
        except Exception as ex:return {"ready":False,"busy":False,"stages":{},"profiles":[],"error":str(ex)}

    async def start_action(self, action):
        if not allowed(action):return {"ok":False,"message":"Action non autorisée."}
        async with self.mutex:
            try:
                self._check()
                if self.proc and self.proc.poll() is None:return {"ok":False,"message":"Une opération est en cours."}
                status=await self.get_status()
                if status.get("busy"):return {"ok":False,"message":"Une opération est en cours."}
                self.data.mkdir(parents=True,exist_ok=True)
                log=self.data/"decky.log"
                if log.is_symlink():raise RuntimeError("Journal non sûr.")
                with log.open("ab",buffering=0) as out:
                    self.proc=subprocess.Popen(["/usr/bin/python3","-u",str(HERE/"worker.py"),action],
                        stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,env=self.env,start_new_session=True)
                return {"ok":True,"message":"Opération lancée. Ne démarre pas GTA IV avant la fin."}
            except Exception as ex:return {"ok":False,"message":str(ex)}

    async def _unload(self):
        # Do not kill a transaction when navigating away or reloading Decky.
        decky.logger.info("GTA IV RP déchargé. Toute transaction en cours conserve son journal.")
