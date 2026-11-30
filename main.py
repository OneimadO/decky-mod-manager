"""Decky RPC bridge. Only predefined actions and no root/remote commands."""
import asyncio, json, os, re, subprocess, sys
from pathlib import Path
import decky

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from games.registry import GAMES

class Plugin:
    async def _main(self):
        self.proc=None
        self.mutex=asyncio.Lock()
        self.home=Path(decky.DECKY_USER_HOME).resolve()
        self.data=None
        self.env=os.environ.copy()
        # Decky may inject bundled library paths that break host Python/Flatpak.
        for k in ("LD_LIBRARY_PATH","LD_PRELOAD","PYTHONPATH","PYTHONHOME"):
            self.env.pop(k,None)
        self.env.update(HOME=str(self.home),USER=decky.DECKY_USER,LOGNAME=decky.DECKY_USER,
                        XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}",PYTHONUNBUFFERED="1",
                        PATH="/usr/local/bin:/usr/bin:/bin:"+str(self.home/".local/bin"))
        self.env.setdefault("DBUS_SESSION_BUS_ADDRESS","unix:path="+self.env["XDG_RUNTIME_DIR"]+"/bus")
        decky.logger.info("Decky Mod Manager prêt (aucun changement automatique).")

    def _check(self,game_id):
        if game_id not in GAMES:raise RuntimeError("Jeu non pris en charge.")
        data=self.home/GAMES[game_id].data_dir
        if os.geteuid()==0:raise RuntimeError("Le plugin refuse de travailler en root.")
        if data.resolve()!=data:raise RuntimeError("Dossier de données redirigé.")
        if not Path("/usr/bin/python3").is_file():raise RuntimeError("Python système absent.")

    async def get_games(self):
        return [{"id":g.id,"name":g.name,"provider":g.provider,"appid":g.appid} for g in GAMES.values()]

    async def get_status(self,game_id="gtaiv"):
        try:
            self._check(game_id)
            proc=await asyncio.create_subprocess_exec("/usr/bin/python3",str(HERE/GAMES[game_id].worker),"status",env=self.env,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,stdin=asyncio.subprocess.DEVNULL)
            try:out,err=await asyncio.wait_for(proc.communicate(),20)
            except asyncio.TimeoutError:
                proc.kill();await proc.communicate();raise RuntimeError("Diagnostic trop long.")
            if proc.returncode:raise RuntimeError(err.decode(errors="replace")[-600:])
            result=json.loads(out)
            if self.proc and self.proc.poll() is None:result["busy"]=True
            return result
        except Exception as ex:return {"ready":False,"busy":False,"stages":{},"profiles":[],"error":str(ex)}

    async def start_action(self,game_id,action):
        if not isinstance(game_id,str) or game_id not in GAMES or not GAMES[game_id].allows(action):return {"ok":False,"message":"Action non autorisée."}
        async with self.mutex:
            try:
                self._check(game_id)
                if self.proc and self.proc.poll() is None:return {"ok":False,"message":"Une opération est en cours."}
                status=await self.get_status(game_id)
                if status.get("busy"):return {"ok":False,"message":"Une opération est en cours."}
                data=self.home/GAMES[game_id].data_dir
                data.mkdir(parents=True,exist_ok=True)
                log=data/"decky.log"
                if log.is_symlink():raise RuntimeError("Journal non sûr.")
                with log.open("ab",buffering=0) as out:
                    self.proc=subprocess.Popen(["/usr/bin/python3","-u",str(HERE/GAMES[game_id].worker),action],
                        stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,env=self.env,start_new_session=True)
                return {"ok":True,"message":"Opération lancée. Ne démarre pas GTA IV avant la fin."}
            except Exception as ex:return {"ok":False,"message":str(ex)}

    async def _unload(self):
        # Do not kill a transaction when navigating away or reloading Decky.
        decky.logger.info("Decky Mod Manager déchargé. Toute transaction en cours conserve son journal.")
