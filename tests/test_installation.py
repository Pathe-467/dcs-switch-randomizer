"""Exercise the public commands on disposable Scripts folders only."""
import importlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from installation_files import edit_files, RecoveryNeeded
gui = importlib.import_module("dcs-switch-randomizer-qt")


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and "DSR_Backups" not in p.relative_to(root).parts}


class InstallationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.scripts = self.home / "Scripts"
        self.scripts.mkdir()
        self.root = self.scripts / "DSR"
        self.export = self.scripts / "Export.lua"
        self.config = self.root / "gui_config.json"
        self.stock = self.scripts / "Export.lua.stock_backup"
        self.backups = self.scripts / "DSR_Backups"
        env = patch.dict(os.environ, USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.w = Mock(scripts_dir=str(self.scripts), _rows=[], _settings=None, _paused=False)
        self.w._ask.return_value = True
        self.assertEqual(self.home / "Scripts", Path(self.w.scripts_dir))

    def install(self):
        self.w._notice_accepted_now = True
        gui.MainWindow._do_install(self.w)
        self.w._err.assert_not_called()
        self.assertTrue((self.root / "core.lua").exists())

    def test_install_apply_deactivate_update_uninstall(self):
        original = b"\xef\xbb\xbf-- third-party \xff\r\ndofile('first.lua')"
        self.export.write_bytes(original)
        other = [self.scripts / "hooks" / "keep.lua", self.root / "manual.txt",
                 self.root / "json_defaults" / "private.json", self.root / "mods" / "mine.lua"]
        for path in other:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"\x01\x02custom")
        self.install()
        self.assertEqual(self.export.read_bytes(), original)
        self.assertFalse(self.stock.exists())
        self.w._selected_keys.return_value = set(gui.PROFILE_KEYS)
        gui.MainWindow._do_apply(self.w)
        self.assertEqual(self.stock.read_bytes(), original)
        self.assertEqual(self.export.read_bytes().count(b"dofile(base"), 45)
        gui.MainWindow._deactivate(self.w)
        self.assertEqual(self.export.read_bytes(), original)
        self.assertEqual(set(gui.load_config(self.scripts)["selected"]), set(gui.PROFILE_KEYS))
        gui.MainWindow._do_update(self.w)
        self.assertEqual(set(gui.load_config(self.scripts)["selected"]), set(gui.PROFILE_KEYS))
        self.assertEqual(self.export.read_bytes(), original)
        gui.MainWindow._do_apply(self.w)
        after = b"-- later hook\n"
        self.export.write_bytes(self.export.read_bytes() + after)
        custom = self.root / "f16c.lua"
        custom.write_bytes(b"-- handmade")
        prior = snapshot(self.scripts)
        gui.MainWindow._do_uninstall(self.w)
        self.w._err.assert_not_called()
        for path in other:
            self.assertEqual(path.read_bytes(), b"\x01\x02custom")
        self.assertEqual(custom.read_bytes(), b"-- handmade")
        self.assertEqual(self.export.read_bytes(), original + b"\r\n" + after)
        self.assertEqual(self.stock.read_bytes(), original)
        self.assertFalse(gui.is_installed(self.scripts))
        backup = next(self.backups.glob("*-uninstall-*"))
        for path, data in snapshot(backup).items():
            self.assertEqual(prior[path], data)
        for key in gui.PROFILE_KEYS:
            self.assertTrue((backup / "DSR" / f"{key}.json").exists())
            self.assertFalse((self.root / f"{key}.json").exists())

    def test_unknown_core_and_name_collisions(self):
        self.root.mkdir()
        for name in ["core.lua", "f5e.lua", "gui_config.json", "version.txt"]:
            with self.subTest(file=name):
                path = self.root / name
                path.write_bytes(b"not DSR")
                prior = snapshot(self.scripts)
                with self.assertRaises(ValueError):
                    gui.copy_lua_files(self.scripts, install=True)
                if name == "core.lua":
                    with self.assertRaises(ValueError):
                        gui.uninstall_files(self.scripts)
                    with self.assertRaises(ValueError):
                        gui.copy_lua_files(self.scripts)
                self.assertEqual(prior, snapshot(self.scripts))
                path.unlink()

    def test_untrusted_and_stale_export(self):
        self.stock.write_bytes(b"-- stale file\n")
        gui.update_export(self.scripts, [])
        self.assertFalse(self.export.exists())
        block = gui.build_fresh_export_lua(["f4e"]).encode()
        for raw in [block.replace(b"end)", b"dofile('third-party')\nend)"),
                    b"-- [DSR:begin] user code\n", b"\xff\xfeh\x00i\x00"]:
            self.export.write_bytes(raw)
            prior = snapshot(self.scripts)
            for keys in [[], ["f4e"]]:
                with self.assertRaises(ValueError):
                    gui.update_export(self.scripts, keys, persist=True)
                self.assertEqual(prior, snapshot(self.scripts))
        self.export.write_bytes(b"-- current\n")
        gui.update_export(self.scripts, ["f4e"])
        gui.update_export(self.scripts, [])
        self.assertEqual(self.export.read_bytes(), b"-- current\n")
        self.assertEqual(self.stock.read_bytes(), b"-- stale file\n")

    def test_stale_stock_preserves_exact_current_content_and_existence(self):
        self.stock.write_bytes(b"-- old")
        for raw in [None, b"", b"-- current", b"-- old\n", b"--old\r\n--current",
                    b"\xef\xbb\xbf", b"\xef\xbb\xbf-- \xff", b"-- end\r"]:
            with self.subTest(original=raw):
                if raw is not None:
                    self.export.write_bytes(raw)
                gui.update_export(self.scripts, ["f4e"], persist=True)
                gui.update_export(self.scripts, ["f5e"], persist=True)
                gui.update_export(self.scripts, [], persist=True)
                self.assertEqual(self.export.read_bytes() if self.export.exists() else None, raw)
                self.assertEqual(self.stock.read_bytes(), b"-- old")
                self.assertFalse((self.scripts / gui.ORIGIN).exists())

    def test_wrong_install_folder_and_package_source_blocked(self):
        for folder in [self.home, self.root]:
            with self.assertRaises(ValueError):
                gui.copy_lua_files(folder, install=True)
        with patch.object(gui, "LUA_SRC_DIR", str(self.root)):
            with self.assertRaises(ValueError):
                gui.uninstall_files(self.scripts)
        (self.home / "autoupdate.cfg").write_bytes(b"sim")
        with self.assertRaises(ValueError):
            gui.copy_lua_files(self.scripts, install=True)
        self.assertFalse(self.root.exists())

    def test_corrupt_export_and_selection_are_not_reported_as_success(self):
        self.install()
        (self.root / "f5e.json").write_bytes(b"{}")
        with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(self.home)):
            gui.MainWindow._do_export_settings(self.w)
        self.w._err.assert_called_once()
        self.assertFalse(list(self.home.glob("DSR_Backup_*")))
        self.config.write_bytes(b'{"selected":"f5e"}')
        prior = snapshot(self.scripts)
        with self.assertRaises(ValueError):
            gui.update_export(self.scripts, ["f5e"], persist=True)
        self.assertEqual(prior, snapshot(self.scripts))

    def test_failure_between_export_and_config(self):
        self.root.mkdir()
        gui.save_config(self.scripts, ["f4e"])
        self.export.write_bytes(b"-- keep\n")
        for keys in [["f5e"], []]:
            if not keys:
                gui.update_export(self.scripts, ["f4e"])
            prior = snapshot(self.scripts)
            real = os.replace
            def lock_config(src, dst):
                if Path(dst) == self.config:
                    raise PermissionError("locked")
                real(src, dst)
            with patch("os.replace", side_effect=lock_config):
                with self.assertRaises(PermissionError):
                    gui.update_export(self.scripts, keys, persist=True)
            self.assertEqual(prior, snapshot(self.scripts))

    def test_failed_uninstall_restores_hooks_and_scripts(self):
        self.install()
        gui.update_export(self.scripts, ["f5e"], persist=True)
        prior = snapshot(self.scripts)
        original = Path.unlink
        def locked(path, *args, **kwargs):
            if path == self.root / "core.lua":
                raise PermissionError("locked")
            return original(path, *args, **kwargs)
        with patch.object(Path, "unlink", locked):
            with self.assertRaises(PermissionError):
                gui.uninstall_files(self.scripts)
        self.assertEqual(prior, snapshot(self.scripts))

    def test_failed_install_rolls_back_created_files(self):
        self.export.write_bytes(b"-- keep\n")
        prior = snapshot(self.scripts)
        real = os.replace
        def lock_core(src, dst):
            if Path(dst) == self.root / "core.lua":
                raise PermissionError("locked")
            real(src, dst)
        with patch("os.replace", side_effect=lock_core):
            with self.assertRaises(PermissionError):
                gui.copy_lua_files(self.scripts, install=True)
        self.assertEqual(prior, snapshot(self.scripts))
        self.assertFalse(self.root.exists())

    def test_unrecoverable_failure_preserves_recovery_copy(self):
        self.export.write_bytes(b"old")
        real = os.replace
        def fail_after_first(src, dst):
            if Path(dst) == self.stock or Path(src).name == "restore":
                raise PermissionError("locked")
            real(src, dst)
        with patch("os.replace", side_effect=fail_after_first):
            with self.assertRaisesRegex(RecoveryNeeded, "Recovery files"):
                gui.update_export(self.scripts, ["f4e"])
        previous = next(self.scripts.glob(".dsr-*/previous/Export.lua"))
        self.assertEqual(previous.read_bytes(), b"old")

    def test_path_and_concurrent_change_guards(self):
        with self.assertRaises(ValueError):
            with edit_files(self.scripts, ["../outside"]):
                self.fail()
        with self.assertRaisesRegex(RuntimeError, "changed during"):
            with edit_files(self.scripts, ["Export.lua"]) as stage:
                (stage / "Export.lua").write_bytes(b"ours")
                self.export.write_bytes(b"external")
        self.assertEqual(self.export.read_bytes(), b"external")
        original = Path.lstat
        def junction(path):
            if path == self.root:
                return Mock(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return original(path)
        with patch.object(Path, "lstat", junction):
            with self.assertRaises(ValueError):
                gui.update_export(self.scripts, [], persist=True)

    def test_update_rejects_damaged_profile_and_old_defaults(self):
        self.install()
        for folder in [self.root, self.root / "json_defaults"]:
            file = folder / "yak52.json"
            data = file.read_bytes()
            file.write_bytes(b"{}")
            prior = snapshot(self.scripts)
            with self.assertRaises(ValueError):
                gui.copy_lua_files(self.scripts)
            self.assertEqual(prior, snapshot(self.scripts))
            file.write_bytes(data)

    def test_update_failure_does_not_publish_new_version_or_mix_profiles(self):
        self.install()
        version = self.root / "version.txt"
        version.write_bytes(b"3.0.1")
        modified = {}
        for key in ["f5e", "ah64d"]:
            target = self.root / f"{key}.json"
            data = gui.read_profile(target)
            ctrl = next(c for c in data["controls"] if c["enabled"])
            modified[key] = ctrl["id"]
            ctrl["enabled"] = False
            target.write_text(json.dumps(data), encoding="utf8")
        prior = snapshot(self.scripts)
        original = os.replace
        def fail_at_version(src, dst):
            if Path(dst) == version:
                raise PermissionError("locked")
            original(src, dst)
        with patch("os.replace", side_effect=fail_at_version):
            with self.assertRaises(PermissionError):
                gui.copy_lua_files(self.scripts)
        self.assertEqual(prior, snapshot(self.scripts))
        self.assertEqual(gui.installed_version(self.scripts), "3.0.1")
        gui.copy_lua_files(self.scripts)
        self.assertEqual(gui.installed_version(self.scripts), gui.exe_version())
        for key in ["f5e", "ah64d"]:
            controls = gui.read_profile(self.root / f"{key}.json")["controls"]
            self.assertFalse(next(c for c in controls if c["id"] == modified[key])["enabled"])

    def test_clean_reinstall_and_missing_selected_script(self):
        self.install()
        self.w._selected_keys.return_value = {"ah64d"}
        (self.root / "ah64d.lua").unlink()
        prior = snapshot(self.scripts)
        gui.MainWindow._do_apply(self.w)
        self.w._err.assert_called_once()
        self.w._err.reset_mock()
        self.assertEqual(prior, snapshot(self.scripts))
        gui.copy_lua_files(self.scripts)
        gui.MainWindow._do_apply(self.w)
        self.w._err.assert_not_called()
        gui.uninstall_files(self.scripts)
        self.assertFalse(self.export.exists())
        self.assertFalse(self.root.exists())
        self.install()
        self.assertEqual(set(gui.load_config(self.scripts)["selected"]), set(gui.DEFAULT_KEYS))
        self.assertFalse(self.export.exists())

    def test_invalid_backup_never_partially_imports(self):
        self.install()
        prior = snapshot(self.scripts)
        backup = self.home / "incoming"
        backup.mkdir()
        a = gui.read_profile(self.root / "f5e.json")
        a["controls"][0]["enabled"] = False
        (backup / "f5e.json").write_text(json.dumps(a), encoding="utf8")
        b = gui.read_profile(self.root / "ah64d.json")
        target = backup / "ah64d.json"
        knob = next(c for c in b["controls"] if c["type"] == "continuous")
        for invalid in [b"{", b"{}", json.dumps(a).encode(),
                        json.dumps(dict(b, controls=b["controls"] * 2)).encode(),
                        json.dumps(dict(b, controls=[dict(knob, fixed_percent=101)])).encode()]:
            target.write_bytes(invalid)
            with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(backup)):
                gui.MainWindow._do_import_settings(self.w)
            self.w._err.assert_called_once()
            self.w._err.reset_mock()
            self.assertEqual(prior, snapshot(self.scripts))

    def test_restore_rolls_back_earlier_profile_and_json_lua_pair(self):
        self.install()
        profiles = {k: gui.prepare_profile(k) for k in ["f5e", "ah64d"]}
        for data in profiles.values():
            next(c for c in data["controls"] if c["enabled"])["enabled"] = False
        prior = snapshot(self.scripts)
        original = os.replace
        def fail_last(src, dst):
            if Path(dst) == self.root / "ah64d.lua":
                raise PermissionError("locked")
            original(src, dst)
        for operation in ["import", "defaults"]:
            with patch("os.replace", side_effect=fail_last):
                with self.assertRaises(PermissionError):
                    gui.restore_profiles(self.scripts, profiles, operation)
            self.assertEqual(prior, snapshot(self.scripts))

    def test_failed_export_leaves_no_partial_backup(self):
        self.install()
        existing = self.home / "DSR_Backup_earlier"
        existing.mkdir()
        (existing / "keep").write_bytes(b"first")
        prior = snapshot(self.home)
        original = shutil.copy2
        def fail(src, dst):
            if Path(src).name == "f5e.json":
                raise OSError("disk full")
            original(src, dst)
        with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(self.home)):
            with patch.object(shutil, "copy2", side_effect=fail):
                gui.MainWindow._do_export_settings(self.w)
        self.w._err.assert_called_once()
        self.assertEqual(prior, snapshot(self.home))
        self.assertEqual(list(self.home.glob("DSR_Backup_*")), [existing])

    def test_cancel_keeps_pending_settings(self):
        self.install()
        dlg = self.w._settings = Mock(_key="f5e")
        dlg.confirm_leave.return_value = False
        prior = snapshot(self.scripts)
        with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(self.root)):
            for action in ["_do_update", "_do_import_settings", "_do_export_settings", "_do_uninstall"]:
                getattr(gui.MainWindow, action)(self.w)
                self.assertEqual(prior, snapshot(self.scripts))
        self.w._err.assert_not_called()
        self.assertEqual(dlg.confirm_leave.call_count, 4)
