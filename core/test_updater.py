import hashlib, json, tempfile, unittest, zipfile, os, stat
from pathlib import Path
from unittest.mock import patch
from core import updater as u
from core.storage import tree

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.home=Path(self.tmp.name)
        self.root=self.home/"plugin";self.root.mkdir()
        for f in u.REQUIRED|{"LICENSE"}:
            p=self.root/f;p.parent.mkdir(parents=True,exist_ok=True);p.write_text("test")
        (self.root/"plugin.json").write_text(json.dumps({"name":u.NAME,"api_version":1,"flags":[]}))
        (self.root/"package.json").write_text(json.dumps({"name":"decky-mod-manager","version":"0.4.0"}))
    def release(self,v="0.5.0"):
        return {"draft":False,"prerelease":False,"tag_name":"v"+v,"body":"Add game", "assets":[{
            "name":u.ASSET,"state":"uploaded","size":100,"digest":"sha256:"+"a"*64,
            "browser_download_url":f"https://github.com/{u.REPO}/releases/download/v{v}/{u.ASSET}"}]}
    def test_version_and_asset(self):
        self.assertTrue(u.release_info(self.release(),"0.4.0")["available"])
        self.assertFalse(u.release_info(self.release(),"0.10.0")["available"])
        for bad in ("0.5.0-rc1","1.0","x"):
            with self.assertRaises(ValueError):u.release_info(self.release(bad),"0.4.0")
        for key,value in (("digest",""),("browser_download_url","https://evil.test/plugin.zip"),("size",u.LIMIT+1)):
            x=self.release();x["assets"][0][key]=value
            with self.assertRaises(ValueError):u.release_info(x,"0.4.0")
    def test_archive_validation(self):
        out=self.home/"test.zip";d=u.package_runtime(self.root,out,"0.4.0")
        self.assertEqual(d,u.sha(out));self.assertTrue(u.validate_zip(out,"0.4.0"))
        with self.assertRaises(ValueError):u.validate_zip(out,"0.4.1")
        with zipfile.ZipFile(out,"a") as z:z.writestr(u.ROOT+"/../escape","bad")
        with self.assertRaises(ValueError):u.validate_zip(out,"0.4.0")
    def test_symlink_archive(self):
        out=self.home/"test.zip";u.package_runtime(self.root,out,"0.4.0")
        with zipfile.ZipFile(out,"a") as z:
            i=zipfile.ZipInfo(u.ROOT+"/evil");i.create_system=3;i.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(i,"/home/deck")
        with self.assertRaises(ValueError):u.validate_zip(out,"0.4.0")
    def test_stage_and_rollback(self):
        out=self.home/"release.zip"
        (self.root/"package.json").write_text(json.dumps({"name":"decky-mod-manager","version":"0.5.0"}))
        digest=u.package_runtime(self.root,out,"0.5.0")
        (self.root/"package.json").write_text(json.dumps({"name":"decky-mod-manager","version":"0.4.0"}))
        with patch.object(u,"latest",return_value={"available":True,"latest":"0.5.0","digest":digest}),patch.object(u,"fetch_zip",side_effect=lambda i,p:p.write_bytes(out.read_bytes())):
            ret=u.stage(self.home,self.root,"0.5.0")
            self.assertEqual(ret["hash"],digest);self.assertEqual(ret["name"],u.NAME)
            self.assertTrue(Path(ret["backup"]).exists())
            with self.assertRaises(ValueError):u.stage(self.home,self.root,"0.6.0")
        (self.root/"package.json").write_text(json.dumps({"name":"decky-mod-manager","version":"0.5.0"}))
        ret=u.stage(self.home,self.root,"0.4.0",True)
        self.assertTrue(ret["rollback"]);self.assertTrue(Path(ret["artifact"][7:]).is_file())
        Path(ret["artifact"][7:]).write_bytes(b"tampered")
        with self.assertRaises(ValueError):u.stage(self.home,self.root,"0.4.0",True)
    def test_storage_hardlink_symlink(self):
        folder=self.home/"game";folder.mkdir();a=folder/"a";a.write_bytes(b"x"*4096)
        os.link(a,folder/"b");(folder/"outside").symlink_to(self.root)
        res=tree(folder);self.assertTrue(res["complete"]);self.assertEqual(res["logical"],4096)
        self.assertEqual(res["bytes"],a.stat().st_blocks*512)
        self.assertFalse(tree(folder,max_entries=1)["complete"])

if __name__=="__main__":unittest.main()
