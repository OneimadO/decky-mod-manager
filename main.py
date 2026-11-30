"""Decky RPC bridge: local catalog + static adapter dispatch, no arbitrary commands."""
import asyncio, json, os, subprocess, sys, time, shutil, fcntl
from pathlib import Path
import decky

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from games.registry import GAMES
from core import library, storage

class Plugin:
    async def _main(self):
        self.proc=None
        self.mutex=asyncio.Lock()
        self.home=Path(decky.DECKY_USER_HOME).resolve()
        self.catalog={}
        self.storage_cache={}
        self.storage_mutex=asyncio.Lock()
        self.env=os.environ.copy()
        for k in ("LD_LIBRARY_PATH","LD_PRELOAD","PYTHONPATH","PYTHONHOME"):
            self.env.pop(k,None)
        self.env.update(HOME=str(self.home),USER=decky.DECKY_USER,LOGNAME=decky.DECKY_USER,
                        XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}",PYTHONUNBUFFERED="1",
                        PATH="/usr/local/bin:/usr/bin:/bin:"+str(self.home/".local/bin"))
        self.env.setdefault("DBUS_SESSION_BUS_ADDRESS","unix:path="+self.env["XDG_RUNTIME_DIR"]+"/bus")
        decky.logger.info("Decky Mod Manager prêt (aucun changement automatique).")

    def _check(self, row=None):
        if os.geteuid()==0:raise RuntimeError("Le plugin refuse de travailler en root.")
        if not Path("/usr/bin/python3").is_file():raise RuntimeError("Python système absent.")
        if row:
            if row.get("adapter") not in GAMES:raise RuntimeError("Jeu non pris en charge.")
            data=self.home/GAMES[row["adapter"]].data_dir
            if data.resolve()!=data:raise RuntimeError("Dossier de données redirigé.")

    async def _scan(self):
        self._check()
        result=await asyncio.to_thread(library.discover,self.home)
        self.catalog={r["id"]:r for r in result["games"]}
        self.storage_cache.clear()
        return result

    async def get_games(self):
        try:return await self._scan()
        except Exception as ex:return {"games":[],"warnings":[],"error":str(ex)}

    async def measure_game(self,game_id,force=False):
        try:
            self._check()
            if not isinstance(game_id,str) or not isinstance(force,bool):raise RuntimeError("Requête invalide.")
            if game_id not in self.catalog:await self._scan()
            row=self.catalog.get(game_id)
            if not row or not row.get("path"):raise RuntimeError("Dossier du jeu non résolu.")
            root=Path(row.get("install_root") or row["path"])
            if root.resolve()!=root or not library.user_game_dir(root,self.home):
                raise RuntimeError("Dossier de jeu non sûr.")
            key=str(root)
            async with self.storage_mutex:
                old=self.storage_cache.get(key)
                if not force and old and time.monotonic()-old[0]<300:return old[1]
                result=await asyncio.to_thread(storage.tree,root)
                result["free"]=shutil.disk_usage(root).free
                self.storage_cache[key]=(time.monotonic(),result)
                return result
        except Exception as ex:return {"error":str(ex)}

    async def _update_worker(self,*args):
        self._check()
        proc=await asyncio.create_subprocess_exec("/usr/bin/python3",str(HERE/"core/updater.py"),*args,env=self.env,
                  stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,stdin=asyncio.subprocess.DEVNULL)
        try:out,err=await asyncio.wait_for(proc.communicate(),100)
        except asyncio.TimeoutError:
            proc.kill();await proc.communicate();raise RuntimeError("Vérification GitHub trop longue. Réessaie.")
        if proc.returncode:raise RuntimeError(err.decode(errors="replace")[-600:])
        return json.loads(out)

    async def check_update(self):
        try:return await self._update_worker("check")
        except Exception as ex:return {"error":str(ex)}

    async def stage_update(self,version,rollback=False):
        if not isinstance(version,str) or not isinstance(rollback,bool):return {"error":"Requête invalide."}
        async with self.mutex:
            locks=[]
            try:
                self._check()
                if self.proc and self.proc.poll() is None:raise RuntimeError("Attends la fin de l’opération de mods.")
                # A worker from a previous plugin instance may still own the lock.
                for adapter in GAMES.values():
                    p=self.home/adapter.data_dir/"lock"
                    if p.exists():
                        if p.resolve()!=p:raise RuntimeError("Verrou de jeu redirigé.")
                        f=p.open("r");locks.append(f)
                        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        except BlockingIOError:raise RuntimeError("Une opération de mods est en cours.")
                return await self._update_worker("rollback" if rollback else "stage",version)
            except Exception as ex:return {"error":str(ex)}
            finally:
                for f in locks:f.close()

    async def _edit(self,func,*args):
        async with self.mutex:
            try:
                self._check()
                if self.proc and self.proc.poll() is None:raise RuntimeError("Une opération de mods est en cours.")
                if func==library.enable and not args[1]:
                    row=self.catalog.get(args[0])
                    if row and row.get("adapter"):
                        st=await self.get_status(args[0])
                        if st.get("busy"):raise RuntimeError("Attends la fin de l’opération.")
                await asyncio.to_thread(func,self.home,*args)
                await self._scan()
                return {"ok":True,"message":"Bibliothèque mise à jour. Aucun fichier de jeu modifié."}
            except Exception as ex:return {"ok":False,"message":str(ex)}

    async def enable_game(self,game_id,enabled):
        if not isinstance(game_id,str) or not isinstance(enabled,bool):
            return {"ok":False,"message":"Requête invalide."}
        return await self._edit(library.enable,game_id,enabled)

    async def add_manual(self,name,path):
        if not isinstance(name,str) or not isinstance(path,str):return {"ok":False,"message":"Requête invalide."}
        return await self._edit(library.add_manual,name,path)

    async def associate_path(self,game_id,path):
        if not isinstance(game_id,str) or not isinstance(path,str):return {"ok":False,"message":"Requête invalide."}
        return await self._edit(library.associate,game_id,path)

    async def forget_manual(self,game_id):
        if not isinstance(game_id,str):return {"ok":False,"message":"Requête invalide."}
        return await self._edit(library.forget_manual,game_id)

    async def _row(self,game_id,scan=False):
        if not isinstance(game_id,str):raise RuntimeError("Identifiant invalide.")
        if scan or game_id not in self.catalog:await self._scan()
        row=self.catalog.get(game_id)
        if not row or not row.get("enabled") or not row.get("can_enable"):
            raise RuntimeError("Active d’abord une installation prise en charge dans la bibliothèque.")
        self._check(row)
        return row

    async def _status(self,row):
        worker=HERE/GAMES[row["adapter"]].worker
        proc=await asyncio.create_subprocess_exec("/usr/bin/python3",str(worker),"status",env={**self.env,"DECKY_MOD_GAME_PATH":row["path"]},
            stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,stdin=asyncio.subprocess.DEVNULL)
        try:out,err=await asyncio.wait_for(proc.communicate(),20)
        except asyncio.TimeoutError:
            proc.kill();await proc.communicate();raise RuntimeError("Diagnostic trop long.")
        if proc.returncode:raise RuntimeError(err.decode(errors="replace")[-600:])
        result=json.loads(out)
        if self.proc and self.proc.poll() is None:result["busy"]=True
        if result.get("game") and result["game"]!=row["path"]:
            raise RuntimeError("Le chemin du journal ne correspond pas à l’installation sélectionnée. Aucune écriture autorisée.")
        return result

    async def get_status(self,game_id):
        try:return await self._status(await self._row(game_id))
        except Exception as ex:return {"ready":False,"busy":False,"stages":{},"profiles":[],"error":str(ex)}

    async def start_action(self,game_id,action):
        async with self.mutex:
            try:
                row=await self._row(game_id,scan=True)
                adapter=GAMES[row["adapter"]]
                if not adapter.allows(action):raise RuntimeError("Action non autorisée.")
                if self.proc and self.proc.poll() is None:raise RuntimeError("Une opération est en cours.")
                status=await self._status(row)
                if status.get("busy"):raise RuntimeError("Une opération est en cours.")
                # The worker still independently validates the game/version/journal and guards its writes.
                if not status.get("ready") and action not in ("cache","install_protontricks"):
                    raise RuntimeError(status.get("error") or "Prépare d’abord le jeu.")
                data=self.home/adapter.data_dir
                data.mkdir(parents=True,exist_ok=True)
                log=data/"decky.log"
                if log.is_symlink():raise RuntimeError("Journal non sûr.")
                with log.open("ab",buffering=0) as out:
                    self.proc=subprocess.Popen(["/usr/bin/python3","-u",str(HERE/adapter.worker),action],stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,env={**self.env,"DECKY_MOD_GAME_PATH":row["path"]},start_new_session=True)
                return {"ok":True,"message":"Opération lancée. Ne démarre pas le jeu avant la fin."}
            except Exception as ex:return {"ok":False,"message":str(ex)}

    async def _unload(self):
        decky.logger.info("Decky Mod Manager déchargé. Toute transaction en cours conserve son journal.")
