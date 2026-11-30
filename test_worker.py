"""Synthetic filesystem tests; no Steam/game/network access."""
import os, tempfile, sys, struct, zipfile, json
from pathlib import Path
from unittest import mock

with tempfile.TemporaryDirectory(prefix="decky-rp-test-") as td:
    home=Path(td);os.environ["HOME"]=str(home)
    import worker as w
    import engine as e
    e.guard=lambda:None;e.AUTO=True;e.yes=lambda _:True
    # Fabricated Steam installation, including one unrelated game's shader cache.
    lib=home/"Steam"; game=lib/"steamapps/common/GTA IV/GTAIV"; game.mkdir(parents=True)
    (lib/"steamapps/appmanifest_12210.acf").write_text('"installdir" "GTA IV"')
    exe=game/"GTAIV.exe";exe.write_bytes(struct.pack("<4I",0xFEEF04BD,0x00010000,0x00010002,59))
    (game/"base.dat").write_bytes(b'original')
    (game/"other-user-files").mkdir();(game/"other-user-files/data").write_bytes(b"keep")
    prefix=lib/"steamapps/compatdata/12210";(prefix/"pfx").mkdir(parents=True);(prefix/"pfx/system.reg").write_text("reg")
    profile=prefix/"pfx/drive_c/users/steamuser/AppData/Local/Rockstar Games/GTA IV/savegames"/"ab123456"
    profile.mkdir(parents=True);(profile/"SGTA400").write_bytes(b"personal original"*100)
    (prefix/"unrelated").write_bytes(b"base")
    e.steam_libraries=lambda:[lib]
    assert w.locations()==([game],[prefix])
    assert w.profiles(prefix)==[profile]
    w.safe_data(); s=w.state();e.persist(s)
    # Snapshot before mod dependencies changed.
    e.snapshot(s);snapshot=Path(s["snapshot"])
    assert snapshot.is_dir()
    (prefix/"extra-dotnet").mkdir();(prefix/"extra-dotnet"/"file").write_bytes(b"runtime")
    # A mod legitimately creates a new root and leaves generated configuration behind.
    source=home/"plugin";source.write_bytes(b"mod")
    e.install(s,"fusionfix",{"plugins/FusionFix.asi":source})
    (game/"plugins/generated.log").write_bytes(b"log")
    e.install(s,"textures",{"update/test.wtd":source})
    w.disable(s,"textures")
    assert not (game/"update/test.wtd").exists() and (game/".deck-rp-recovery").is_dir()
    e.install(s,"textures",{"update/test.wtd":source})
    try:w.disable(s,"fusionfix");raise AssertionError("Dependency guard failed")
    except e.Stop:pass
    # Save import does not touch occupied slot; supports AppData/Local.
    savezip=home/"save.zip"
    with zipfile.ZipFile(savezip,"w") as z:z.writestr("SGTA400",b"T"*4096)
    e.public_download=lambda key:savezip
    w.install_save(s)
    assert (profile/"SGTA400").read_bytes()==b"personal original"*100
    assert (profile/"SGTA401").read_bytes()==b"T"*4096
    w.save_remove(s)
    assert not (profile/"SGTA401").exists()
    w.install_save(s)
    # Now the imported save contains real progress: it must not be removed.
    (profile/"SGTA401").write_bytes(b"NEW PROGRESS"*1000)
    w.save_remove(s);assert (profile/"SGTA401").is_file()
    # Existing save modified since initial Proton snapshot: restore latest.
    (profile/"SGTA400").write_bytes(b"NEW ORIGINAL"*1000)
    downloads=e.DATA/"downloads";downloads.mkdir();(downloads/"small.zip").write_bytes(b"cache")
    shader=lib/"steamapps/shadercache/12210";shader.mkdir(parents=True);(shader/"shader").write_bytes(b"shader")
    other=shader.parent/"999";other.mkdir();(other/"shader").write_bytes(b"keep")
    unrelated=prefix.parent/"12210.unrelated";unrelated.mkdir();(unrelated/"keep").write_bytes(b"keep")
    assert w.measure(s)>0
    w.cache(s,True)
    assert not downloads.exists() and not shader.exists() and other.exists()
    assert (game/"plugins/FusionFix.asi").exists()
    # Clean restores original Proton and removes tracked files+archives.
    w.clean(s)
    assert exe.exists() and (game/"base.dat").read_bytes()==b"original"
    assert (game/"other-user-files/data").exists()
    assert not (game/"plugins").exists() and not (game/"update").exists()
    assert not (game/".deck-rp-recovery").exists() and not w.archives(prefix)
    assert prefix.exists() and not (prefix/"extra-dotnet").exists()
    assert (profile/"SGTA400").read_bytes()==b"NEW ORIGINAL"*1000
    assert (profile/"SGTA401").read_bytes()==b"NEW PROGRESS"*1000
    assert unrelated.exists() and other.exists() and e.DATA.joinpath("saves").exists()
    assert not s["stages"] and not s.get("snapshot")
    # Symlink target must never be traversed; no malicious path action.
    link=e.DATA/"downloads";link.symlink_to(game,target_is_directory=True)
    try:w.cache(s,False);raise AssertionError("Symlink guard failed")
    except e.Stop:pass
    assert exe.exists()
    link.unlink()
    assert not w.valid_action("on:../../")
    assert not w.valid_action("on:fusionfix:foo")
    assert not w.valid_action("save:evil")
    assert w.valid_action("save:1234567890abcdef")
    assert w.status()["ready"]
    # Repair command targets exclusively the GTA IV Proton prefix.
    with mock.patch.object(w,"proton",return_value=["protontricks"]), mock.patch.object(w.subprocess,"run") as cmd:
        w.repair_windows()
        cmd.assert_called_once_with(["protontricks","-c","winecfg -v win10","12210"],check=True,timeout=180)
    # .NET failure must restore OS version without converting failure into success.
    for fail in (False,True):
        error=RuntimeError(".NET failure")
        with mock.patch.object(w,"proton",return_value=["protontricks"]), mock.patch.object(w.e,"dependencies",side_effect=error if fail else None) as dep, mock.patch.object(w,"repair_windows") as fix:
            try:w.prepare_proton({"dependencies":{"d3dx9_43":True,"vcrun2022":True}},True)
            except RuntimeError as ex:assert fail and ex is error
            else:assert not fail
            dep.assert_called_once()
            fix.assert_called_once_with()
    # Independent repair still works when a stage was interrupted or version changed.
    with mock.patch.object(w,"repair_windows") as fix, mock.patch.object(w.e,"version",return_value=None):
        w.run_action("repair_windows",{**s,"stages":{"overhaul":{"status":"en cours"}}})
        fix.assert_called_once_with()
    print("PASS: Windows repair command, success and failure recovery, independent repair.")
    print("PASS: 28 checks — detect, save import/retire, rollback, dependencies, cache, restore prefix, preserve personal data, symlink protections.")
