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
    # Audit install, modifications, missing files, shared and legacy states.
    audit_src=home/"audit-source";audit_src.write_bytes(b"known bytes")
    e.install(s,"audit",{"update/audit.dat":audit_src})
    assert w.status_stage(s,"audit",s["stages"]["audit"])["integrity"]=="verified"
    installed=game/"update/audit.dat";installed.write_bytes(b"altered bytes")
    assert w.status_stage(s,"audit",s["stages"]["audit"])["integrity"]=="stale"
    w.verify_stage(s,"audit")
    assert w.status_stage(s,"audit",s["stages"]["audit"])["integrity"]=="anomaly"
    installed.write_bytes(b"known bytes");w.verify_stage(s,"audit",True)
    assert w.status_stage(s,"audit",s["stages"]["audit"])["tested"]
    old=s["stages"]["audit"].pop("hashes")
    assert w.status_stage(s,"audit",s["stages"]["audit"])["integrity"]=="legacy"
    s["stages"]["audit"]["hashes"]=old
    installed.unlink()
    assert w.status_stage(s,"audit",s["stages"]["audit"])["missing"]==1
    e.rollback(s,"audit")
    assert not w.valid_action("rp") and not w.valid_action("on:hook") and not w.valid_action("on:overhaul")
    assert w.valid_action("off:overhaul") and w.valid_action("verify") and w.valid_action("confirm:fusionfix")
    assert not w.valid_action("verify:../../")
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
    # Optional data-only adapters: synthetic recognized layout, conflict protection.
    modzip=home/"dayl.zip"
    with zipfile.ZipFile(modzip,"w") as z:
        z.writestr("Main Files/update/common/data/timecyc.dat",b"time settings")
    with mock.patch.object(e,"public_download",return_value=modzip):
        w.data_mod(s,"dayl")
    assert (game/"update/common/data/timecyc.dat").read_bytes()==b"time settings"
    assert w.status_stage(s,"dayl",s["stages"]["dayl"])["integrity"]=="verified"
    w.disable(s,"dayl")
    conflict=game/"update/common/data/timecyc.dat";conflict.parent.mkdir(parents=True,exist_ok=True);conflict.write_bytes(b"user's mod")
    with mock.patch.object(e,"public_download",return_value=modzip):
        try:w.data_mod(s,"dayl");raise AssertionError("Collision allowed")
        except e.Stop:pass
    assert conflict.read_bytes()==b"user's mod"
    conflict.unlink()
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
    # Clean restores original Proton and removes tracked files+archives, retaining unknown items.
    unknown_archive=game/".deck-rp-recovery/my-manual-backup"
    unknown_archive.mkdir(parents=True);(unknown_archive/"keep").write_bytes(b"personal")
    w.clean(s)
    assert exe.exists() and (game/"base.dat").read_bytes()==b"original"
    assert (game/"other-user-files/data").exists()
    assert (game/"plugins/generated.log").read_bytes()==b"log" and not (game/"update").exists()
    assert not w.archive_folders(s) and not w.archives(prefix)
    assert (unknown_archive/"keep").read_bytes()==b"personal"  # unknown recovery directories remain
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
    # Repair command targets only GTA IV; also detect explicit legacy Rockstar settings.
    userreg=prefix/"pfx/user.reg"
    userreg.write_text(r'[Software\\Wine\\AppDefaults\\Launcher.exe] 1'+'\n"Version"="winxp"\n'+r'[Software\\Wine\\AppDefaults\\Other.exe] 1'+'\n"Version"="win7"\n')
    expected=[("HKCU\\Software\\Wine\\AppDefaults\\Launcher.exe","winxp")]
    assert w.registry_overrides(prefix)==expected
    with mock.patch.object(w,"proton",return_value=["protontricks"]), mock.patch.object(w.subprocess,"run") as cmd:
        cmd.side_effect=[mock.Mock(),mock.Mock(),mock.Mock(stdout="Version    REG_SZ    win10"),mock.Mock(stdout="Microsoft Windows [Version 10.0.19043]")]
        w.repair_windows(s)
        assert cmd.call_args_list[0].args[0]==["protontricks","12210","win10"]
        assert cmd.call_args_list[-1].args[0]==["protontricks","-c","wine cmd.exe /c ver","12210"]
        assert s["windows_repair"]["version"]=="10.0.19043" and s["windows_repair"]["overrides"]==1
        assert all("Other.exe" not in str(call) for call in cmd.call_args_list)
    # Deliberately refuse an unverified runtime version rather than report success.
    userreg.write_text("")
    with mock.patch.object(w,"proton",return_value=["protontricks"]),mock.patch.object(w.subprocess,"run",side_effect=[mock.Mock(),mock.Mock(stdout="Microsoft Windows [Version 5.1.2600]")]):
        try:w.repair_windows(s);raise AssertionError("False Windows success")
        except e.Stop:pass
        assert "windows_repair" not in s
    # Dependencies are limited to d3dx9_43, with Windows repair even on failure.
    for fail in (False,True):
        error=RuntimeError("Native dependency failure")
        with mock.patch.object(w,"proton",return_value=["protontricks"]), mock.patch.object(w.e,"dependencies",side_effect=error if fail else None) as dep, mock.patch.object(w,"repair_windows") as fix:
            example={"dependencies":{}}
            try:w.prepare_proton(example)
            except RuntimeError as ex:assert fail and ex is error
            else:assert not fail
            dep.assert_called_once_with(example,"d3dx9_43")
            fix.assert_called_once_with(example)
    # Independent repair still works when a stage was interrupted or version changed.
    with mock.patch.object(w,"repair_windows") as fix, mock.patch.object(w.e,"version",return_value=None):
        broken={**s,"stages":{"overhaul":{"status":"en cours"}}}
        w.run_action("repair_windows",broken)
        fix.assert_called_once_with(broken)
    # Diagnostic launch archives tracked modules, preserving untracked files and saves.
    e.install(s,"fusionfix",{"plugins/FusionFix.asi":source})
    e.install(s,"textures",{"update/test.wtd":source})
    with mock.patch.object(w,"repair_windows") as fix:
        w.safe_launch(s);fix.assert_called_once_with(s)
    assert not s["stages"] and (game/"plugins/generated.log").is_file()
    assert (profile/"SGTA401").is_file() and (game/".deck-rp-recovery").is_dir()
    # Per-module cleanup: remove only recognized cache/archives, keep user files and save.
    downloads=e.DATA/"downloads";downloads.mkdir(exist_ok=True)
    for p in w.download_files("textures"):p.write_bytes(b"cached"*100)
    manual=downloads/"manual.zip";manual.write_bytes(b"unmanaged")
    recovery=game/".deck-rp-recovery"
    unknown=recovery/"my-own-backup";unknown.mkdir();(unknown/"personal.dat").write_bytes(b"keep")
    assert w.storage_status(s)["mods"]["textures"]["download_bytes"]>0
    assert w.storage_status(s)["mods"]["textures"]["archive_bytes"]>0
    assert w.valid_action("remove_mod:textures") and not w.valid_action("purge_mod:../../")
    w.run_action("purge_mod:textures",s)
    assert not w.archive_folders(s,"textures") and w.archive_folders(s,"fusionfix")
    w.run_action("purge_download:textures",s)
    assert not any(p.exists() for p in w.download_files("textures"))
    assert manual.is_file() and (unknown/"personal.dat").is_file()
    w.run_action("auto_downloads_on",s);assert s["auto_clean_downloads"]
    for p in w.download_files("fusionfix"):p.write_bytes(b"cache")
    with mock.patch.object(e,"fusion",side_effect=lambda state:e.install(state,"fusionfix",{"plugins/FusionFix.asi":source})):
        w.module(s,"fusionfix")
    assert not any(p.exists() for p in w.download_files("fusionfix"))
    assert w.status_stage(s,"fusionfix",s["stages"]["fusionfix"])["disk_bytes"]>0
    w.run_action("remove_mod:fusionfix",s)
    assert not (game/"plugins/FusionFix.asi").exists() and not w.archive_folders(s,"fusionfix")
    assert (game/"plugins/generated.log").is_file() and (profile/"SGTA401").is_file()
    w.run_action("downloads_clean",s);assert manual.is_file()
    w.run_action("archives_clean",s);assert (unknown/"personal.dat").is_file()
    print("PASS: per-mod bytes, archive/download cleanup, auto-clean, untracked files and saves preserved.")
    print("PASS: Windows repair command, success and failure recovery, independent repair.")
    print("PASS: integrity (changed, missing, legacy, confirmation), no .NET action, safe routes.")
    print("PASS: scenarios — detect, save import/retire, rollback, dependencies, cache, restore prefix, preserve personal data, symlink protections.")
