"""Synthetic discovery fixtures, intentionally not reading the real user's files."""
import json, sqlite3, struct, tempfile, unittest
from pathlib import Path
from core import library as l

def write(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,bytes):p.write_bytes(data)
    else:p.write_text(data,encoding="utf-8")
    return p

def bkv(d):
    out=b""
    for k,v in d.items():
        key=k.encode()+b"\0"
        if isinstance(v,dict):out+=b"\0"+key+bkv(v)+b"\x08"
        elif isinstance(v,int):out+=b"\x02"+key+struct.pack("<I",v)
        else:out+=b"\x01"+key+v.encode()+b"\0"
    return out

def manifest(root,appid,name,folder):
    write(root/f'steamapps/appmanifest_{appid}.acf',f'"AppState" {{ "appid" "{appid}" "name" "{name}" "installdir" "{folder}" }}')
    d=root/"steamapps/common"/folder;d.mkdir(parents=True,exist_ok=True);return d

class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.h=Path(self.temp.name).resolve()
        self.steam=self.h/".local/share/Steam"
        self.gta=manifest(self.steam,"12210","Grand Theft Auto IV: Complete Edition","GTA IV")
        self.gtaexe=write(self.gta/"GTAIV/GTAIV.exe",b"stub")
        self.card=self.h/"Media Card/SteamLibrary"
        self.other=manifest(self.card,"456","Un autre jeu","Another Game")
        write(self.steam/"steamapps/libraryfolders.vdf",f'"libraryfolders" {{ "0" {{ "path" "{self.steam}" }} "1" {{ "path" "{self.card}" }} }}')
        folder=self.h/"Games/A Game"
        exe=write(folder/"abc.exe",b"stub")
        self.short=write(self.steam/"userdata/123/config/shortcuts.vdf",bkv({"shortcuts":{
            "0":{"appid":0xABCDEF12,"AppName":"A Game","Exe":f'"{exe}"',"StartDir":f'"{folder}"',"tags":{"0":"Non-Steam"}},
            "1":{"appid":0xABCDEF13,"AppName":"Epic Game","Exe":'"/usr/bin/flatpak"',"StartDir":'"/usr/bin"'},
            "2":{"appid":0xABCDEF14,"AppName":"Unresolved","Exe":'"/usr/bin/flatpak"',"StartDir":'"/usr/bin"'},
            "3":{"appid":0xABCDEF15,"AppName":"GTA IV non-Steam","Exe":f'"{self.gtaexe}"',"StartDir":f'"{self.gtaexe.parent}"'}
        }})+b"\x08")
        self.epic=self.h/"Games/Heroic/Epic Game";self.epic.mkdir(parents=True)
        write(self.h/".var/app/com.heroicgameslauncher.hgl/config/heroic/legendaryConfig/legendary/installed.json",
              json.dumps({"EpicID":{"title":"Epic Game","install_path":str(self.epic)}}))
        self.gog=self.h/"Games/GOG/GOG Game";self.gog.mkdir(parents=True)
        write(self.h/".config/heroic/gog_store/installed.json",json.dumps({"installed":[{"appName":"3","install_path":str(self.gog)}]}))
        self.lutris=self.h/"Games/Lutris/Lutris Game";self.lutris.mkdir(parents=True)
        db=self.h/".local/share/lutris/pga.db";db.parent.mkdir(parents=True)
        with sqlite3.connect(db) as c:
            c.execute("CREATE TABLE games(id integer,name text,directory text,installed integer,runner text)")
            c.execute("INSERT INTO games VALUES(1,'Lutris Game',?,1,'wine')",(str(self.lutris),))
        self.local=write(self.h/"Games/Standalone/Binaries/Win64/game.exe",b"stub")
        write(self.h/"Games/Installer Only/setup.exe",b"stub")

    def tearDown(self):self.temp.cleanup()
    def rows(self):return {r["name"]:r for r in l.discover(self.h)["games"]}
    def test_detect(self):
        rows=self.rows()
        gta=rows["Grand Theft Auto IV: Complete Edition"]
        self.assertEqual(gta["path"],str(self.gtaexe.parent))
        self.assertTrue(gta["supported"]);self.assertTrue(gta["can_enable"]);self.assertFalse(gta["enabled"])
        self.assertEqual(rows["Un autre jeu"]["path"],str(self.other))
        self.assertFalse(rows["Un autre jeu"]["supported"])
        self.assertEqual(rows["A Game"]["path"],str(self.h/"Games/A Game"))
        self.assertEqual(rows["Epic Game"]["path"],str(self.epic))
        self.assertEqual(rows["GOG Game"]["path"],str(self.gog))
        self.assertEqual(rows["Lutris Game"]["path"],str(self.lutris))
        self.assertEqual(rows["Standalone"]["path"],str(self.h/"Games/Standalone"))
        self.assertNotIn("Installer Only",rows)
        self.assertIsNone(rows["Unresolved"]["path"])
        self.assertFalse(rows["GTA IV non-Steam"]["supported"])
    def test_activate_and_manual_paths(self):
        rows=self.rows();gta=rows["Grand Theft Auto IV: Complete Edition"]
        with self.assertRaises(ValueError):l.enable(self.h,rows["Un autre jeu"]["id"],True)
        l.enable(self.h,gta["id"],True)
        self.assertTrue(self.rows()[gta["name"]]["enabled"])
        l.enable(self.h,gta["id"],False)
        self.assertFalse(self.rows()[gta["name"]]["enabled"])
        l.associate(self.h,rows["Unresolved"]["id"],str(self.epic))
        self.assertEqual(self.rows()["Unresolved"]["path"],str(self.epic))
        with self.assertRaises(ValueError):l.associate(self.h,gta["id"],str(self.epic))
        with self.assertRaises(ValueError):l.add_manual(self.h,"Invalid","/usr/bin")
        custom=self.h/"Custom";custom.mkdir()
        l.add_manual(self.h,"Custom Game",str(custom))
        r=self.rows()["Custom Game"];self.assertTrue(r["manual"]);self.assertFalse(r["can_enable"])
        l.forget_manual(self.h,r["id"]);self.assertNotIn("Custom Game",self.rows());self.assertTrue(custom.is_dir())
        self.assertEqual(self.gtaexe.read_bytes(),b"stub")
    def test_multiple_gta_and_corruption(self):
        duplicate=manifest(self.card,"12210","Grand Theft Auto IV: Complete Edition","GTAIV duplicate")
        write(duplicate/"GTAIV.exe",b"stub")
        rows=l.discover(self.h)["games"]
        self.assertEqual(sum(r["supported"] for r in rows),2)
        self.assertTrue(all(not r["can_enable"] for r in rows if r["supported"]))
        self.short.write_bytes(b"\x00broken")
        result=l.discover(self.h)
        self.assertTrue(any("Raccourcis" in w for w in result["warnings"]))
        self.assertTrue(any(r["steam"] for r in result["games"]))
    def test_keyvalues_limits(self):
        with self.assertRaises(ValueError):l.vdf_binary(b"\x01key\0truncated")
        bad=write(self.h/"bad.vdf",'"one" { "key" "value"')
        with self.assertRaises(ValueError):l.vdf_text(bad)

if __name__=="__main__":unittest.main()
