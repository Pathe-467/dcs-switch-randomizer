"""Run with python -m unittest discover -s tests. No DCS installation required."""
import copy
import importlib
import math
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from lupa.lua51 import LuaRuntime
from PyQt5.QtWidgets import QStyle, QStyleOptionSlider, QLabel
from PyQt5.QtCore import QEvent, QPoint, QRect, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtTest import QTest
from cockpit_policy import LOCKED, is_locked
from tools.build_guards import guards
from aircraft_settings import AircraftSettingsDialog, ControlCard, generate_lua, merge_preferences

gui = importlib.import_module("dcs-switch-randomizer-qt")
SOURCE = Path(gui.LUA_SRC_DIR)
LIGHTS = {"a10a", "su33", "su25t", "f15ex"}
KEYS = gui.PROFILE_KEYS
UPDATED = (set(KEYS) | LIGHTS) - {"fa18c", "f4e"}


def profile(key):
    return gui.read_profile(SOURCE / f"{key}.json")


def engine():
    lua = LuaRuntime()
    lua.execute("""
        events, calls, starts, stops, ticks = {}, {}, 0, 0, 0
        log = {write=function(_,_,msg)
            assert(not msg:find("FAIL:"), msg)
            table.insert(events,msg)
        end}
        function LuaExportStart() starts=starts+1 end
        function LuaExportStop() stops=stops+1 end
        function LuaExportActivityNextEvent(t) ticks=ticks+1; return t+.05 end
        function LoGetSelfData() return {Name=ac} end
        rpm = {left=0,right=0}
        function LoGetEngineInfo() return {RPM=rpm} end
        function LoSetCommand(c) table.insert(calls, {0,c}) end
        function GetDevice(id)
            return {
                performClickableAction=function(_,c,v)
                    assert(id and c and v~=false and v~=nil)
                    table.insert(calls,{id,c,v})
                end,
                get_argument_value=function(_,arg) return #calls end
            }
        end
    """)
    lua.execute((SOURCE / "core.lua").read_text(encoding="utf8"))
    return lua


class Profiles(unittest.TestCase):
    def test_every_configurable_position(self):
        lua = engine()
        g = lua.globals()
        lua.execute("""
            function draw(idx)
                math.random = function(a,b) return b or (a and idx) or .5 end
                calls, events = {}, {}
                LuaExportStart()
                LuaExportActivityNextEvent(0)
                LuaExportActivityNextEvent(10)
                LuaExportStop()
            end
        """)
        for key in sorted(set(KEYS) | LIGHTS):
            data = profile(key)
            g.ac = data["aircraft"]
            for c in data["controls"]:
                c["enabled"] = True
                data["controls"] = [c]
                positions = [] if c["type"] == "continuous" else c.get("positions", [])
                for pos in positions:
                    pos["weight"] = 1
                lua.execute(generate_lua(data))
                if is_locked(g.ac, c):
                    g.draw(1)
                    self.assertEqual(len(g.calls), 0, (key, c["id"]))
                    continue
                samples = c.get("values", [0, .25, .5, .75, 1])
                weights = c.get("sample_weights", [20] * 5)
                if c["type"] == "continuous":
                    self.assertEqual(sum(weights), 100)
                    self.assertEqual(len(samples), len(weights))
                draws = positions
                if not positions:
                    # Lua stores integer weights divided by their greatest common divisor.
                    draws = [{"delta": value} for value, weight in zip(samples, weights)
                             for _ in range(weight // math.gcd(*weights))]
                    active = g.CR.AIRCRAFT[g.ac].switches[1]
                    self.assertEqual(len(active.vals), len(draws))
                for i, pos in enumerate(draws, 1):
                    g.draw(i)
                    expected = []
                    cmd = pos.get("cmd", c.get("cmd"))
                    if not pos.get("skip_command"):
                        if c.get("interface") == "LoSetCommand":
                            expected.append((0, cmd, None))
                        else:
                            delta = pos.get("delta", 1)
                            expected.append((c["dev"], cmd, True if delta == "true" else delta))
                            release = pos.get("release", c.get("release"))
                            if release is not None:
                                expected.append((c["dev"], cmd, release))
                    actual = [(a[1], a[2], a[3]) for a in g.calls.values()]
                    self.assertEqual(actual, expected, (key, c["id"], i))

    def test_all_fixed_percentages_and_disabled_controls(self):
        lua = engine()
        g = lua.globals()
        run = lua.eval("""function()
            calls, events = {}, {}
            LuaExportStart()
            LuaExportActivityNextEvent(0)
            LuaExportActivityNextEvent(10)
            LuaExportStop()
            return #calls
        end""")
        for key in KEYS:
            data = profile(key)
            g.ac = data["aircraft"]
            for c in data["controls"]:
                data["controls"] = [c]
                c["enabled"] = False
                lua.execute(generate_lua(data))
                self.assertEqual(run(), 0, (key, c["id"]))
                if c["type"] != "continuous" or is_locked(g.ac, c):
                    continue
                c["enabled"] = True
                samples = c.get("values", [0, 1])
                for pct in range(101):
                    c["fixed_percent"] = pct
                    lua.execute(generate_lua(data))
                    self.assertEqual(run(), 1, (key, c["id"], pct))
                    call = g.calls[1]
                    self.assertEqual((call[1], call[2]), (c["dev"], c["cmd"]))
                    expected = (samples[0] * (100 - pct) + samples[-1] * pct) / 100
                    self.assertAlmostEqual(call[3], expected, delta=.000001)

    def test_hornet_generator_override(self):
        data = profile("fa18c")
        for side in ("left", "right"):
            ctrl = next(c for c in data["controls"] if c["id"] == f"{side}_gen_switch")
            norm = next(p for p in ctrl["positions"] if p["label"] == "NORM")
            self.assertEqual(norm["delta"], 2)

    def test_approved_cockpit_mappings(self):
        hornet = {c["id"]: c for c in profile("fa18c")["controls"]}
        for cid, dev, cmd in [("hud_sym_reject_switch", 34, 3001),
                              ("hud_video_control_switch", 34, 3005),
                              ("ir_cooling_switch", 23, 3013)]:
            c = hornet[cid]
            self.assertEqual((c["dev"], c["cmd"]), (dev, cmd))
            self.assertEqual([p["delta"] for p in c["positions"]], [.2, .1, 0])
        phantom = profile("f4e")["controls"]
        iff, = [c for c in phantom if (c["dev"], c.get("cmd")) == (4, 3005)]
        self.assertEqual([(p["label"], p["delta"]) for p in iff["positions"]],
                         [("OFF", 0), ("SBY", .25), ("LOW", .5), ("NOR", .75), ("EMER", 1)])
        defog = next(c for c in phantom if c["id"] == "defog_handle")
        self.assertEqual((defog["dev"], defog["cmd"], defog["arg"]), (26, 3019, 1359))

    def test_iff_merge(self):
        factory = profile("f4e")
        first = next(c for c in factory["controls"] if c["id"] == "iff_master_mode")
        last = copy.deepcopy(first)
        last["id"] = "select_master_mode"
        old = {"aircraft": factory["aircraft"], "controls": [first, last]}
        for index in [0, 1]:
            baseline = copy.deepcopy(old)
            saved = copy.deepcopy(old)
            saved["controls"][index]["positions"].reverse()
            for pos in saved["controls"][index]["positions"]:
                pos["weight"] = 100 if pos["label"] == "LOW" else 0
            gui.migrate_iff(saved, baseline)
            active = merge_preferences(factory, saved, baseline)
            result = next(c for c in active["controls"] if c["id"] == "iff_master_mode")
            chosen, = [p for p in result["positions"] if p["weight"]]
            self.assertEqual((chosen["label"], chosen["delta"]), ("LOW", .5))

    def test_registration_and_cold_start(self):
        lua = engine()
        g = lua.globals()
        names = set()
        for key in [*KEYS, *LIGHTS]:
            data = profile(key)
            script = (SOURCE / f"{key}.lua").read_text(encoding="utf8")
            if key in UPDATED:
                self.assertEqual(generate_lua(data), script, key)
                self.assertEqual(len({c["id"] for c in data["controls"]}), len(data["controls"]))
                for c in data["controls"]:
                    if "positions" in c:
                        self.assertEqual(sum(p["weight"] for p in c["positions"]), 100, c["id"])
            lua.execute(script)
            for name in [data["aircraft"], *data.get("aliases", [])]:
                self.assertNotIn(name, names)
                names.add(name)
                g.ac = name
                self.assertIsNotNone(g.CR.AIRCRAFT[name])
                lua.execute("calls={}; math.random=function(a,b) return b or a or .5 end")
                g.LuaExportStart()
                self.assertEqual(g.LuaExportActivityNextEvent(0), .05)
                self.assertEqual(len(g.calls), 0)
                g.LuaExportActivityNextEvent(10)
                n = len(g.calls)
                self.assertGreater(n, 0, name)
                g.LuaExportActivityNextEvent(12)
                self.assertEqual(len(g.calls), n)
                if key in LIGHTS:
                    self.assertEqual(sorted(c[2] for c in g.calls.values()), [175, 300, 328])
                g.LuaExportStop()
        self.assertEqual(g.starts, g.stops)
        self.assertEqual(g.ticks, 3 * len(names))

    def test_locked_actions_and_aliases(self):
        self.assertIn(guards(), (SOURCE / "core.lua").read_text(encoding="utf8"))
        lua = engine()
        g = lua.globals()
        for key in KEYS:
            data = profile(key)
            ac = data["aircraft"]
            locked = [c for c in data["controls"] if is_locked(ac, c)]
            if not locked:
                continue
            for name in [ac, *data.get("aliases", [])]:
                self.assertEqual(LOCKED[name], {c["id"] for c in locked})
                for c in locked:
                    self.assertNotRegex(c["id"], r"(^cb_|_cb$|^master_arm)")
                    for cmd in {c["cmd"], *(p["cmd"] for p in c.get("positions", []) if "cmd" in p)}:
                        # Even a stale script registering a live command must be blocked.
                        g.ac, g.dev, g.cmd = name, c["dev"], cmd
                        lua.execute("""
                            CR.register(ac, {
                                {dev=dev,cmd=cmd,vals={0,1}},
                                {dev=dev,cmd=-1,actions={[1]={cmd=cmd}},vals={1}},
                                {dev=dev,choices={[cmd]=1},vals={cmd}}
                            })
                            assert(#CR.AIRCRAFT[ac].switches == 0)
                        """)
            saved = copy.deepcopy(data)
            for c in saved["controls"]:
                if is_locked(ac, c):
                    c.update(enabled=True, fixed_percent=100, locked=False)
            merged = merge_preferences(data, saved)
            for c in merged["controls"]:
                if is_locked(ac, c):
                    self.assertFalse(c["enabled"])
                    self.assertNotIn("fixed_percent", c)

    def test_fixed_inputs(self):
        lua = engine()
        g = lua.globals()
        data = profile("ah64d")
        g.ac = data["aircraft"]
        ctrl = data["controls"][0]
        data["controls"] = [ctrl]
        saved = copy.deepcopy(data)
        src = saved["controls"][0]
        src["values"] = [2, 3]
        for bounds, percent, expected in [
                ([-1, 1], 0, -1), ([0, .8], 100, .8), ([1, 0], 67, .33),
                ([-.5, .5], 50, 0), ([0, 1], 67, .67)]:
            ctrl["values"] = bounds
            src["fixed_percent"] = percent
            lua.execute(generate_lua(merge_preferences(data, saved)))
            for _ in range(3):
                lua.execute("calls={}; LuaExportStart(); LuaExportActivityNextEvent(0); "
                            "LuaExportActivityNextEvent(10); LuaExportStop()")
                self.assertEqual(len(g.calls), 1)
                self.assertAlmostEqual(g.calls[1][3], expected)
        for invalid in (True, -1, 101, 2.5, "80"):
            src["fixed_percent"] = invalid
            with self.assertRaises(ValueError):
                merge_preferences(data, saved)

    def test_rpm_and_skip(self):
        lua = engine()
        lua.execute("""
            ac="test"
            CR.register(ac, {{dev=8,cmd=1,label="skip",vals={false}},
                             {dev=8,cmd=2,label="zero",arg=42,vals={0}},
                             {dev=8,cmd=3,label="button",vals={1},release=0}}, 0)
            for _,v in ipairs({{left=10}, {right=80}, {}, false}) do
                rpm=v
                LuaExportStart()
                LuaExportActivityNextEvent(0)
                LuaExportStop()
                assert(#calls==0)
            end
            rpm={left=0}
            LuaExportStart()
            LuaExportActivityNextEvent(0)
            LuaExportActivityNextEvent(1)
            assert(#calls==3 and calls[1][2]==2 and calls[1][3]==0)
            assert(calls[2][2]==3 and calls[2][3]==1 and calls[3][3]==0)
            assert(events[#events]:find("arg=42 before=0.0000 after=3.0000"))
        """)

    def test_delay_restarts_when_the_unit_changes(self):
        lua = engine()
        lua.execute("""
            CR.register('A', {{dev=2,cmd=3,vals={1},label='A'}}, 2)
            CR.register('B', {{dev=3,cmd=4,vals={1},label='B'}}, 3)
            for _,interim in ipairs({'B', 'unknown', false}) do
                calls, ac = {}, 'A'
                LuaExportStart()
                LuaExportActivityNextEvent(0)
                ac = interim or nil
                LuaExportActivityNextEvent(2)
                assert(#calls == 0)
                ac = 'B'
                LuaExportActivityNextEvent(3)
                LuaExportActivityNextEvent(4.9)
                assert(#calls == 0)
                LuaExportActivityNextEvent(6)
                assert(#calls == 1 and calls[1][2] == 4)
                ac = 'A'
                LuaExportActivityNextEvent(10)
                LuaExportActivityNextEvent(20)
                assert(#calls == 1)
                LuaExportStop()
            end
        """)

    def test_specific_actions(self):
        data = profile("a10cii")
        by_id = {c["id"]: c for c in data["controls"]}
        data["controls"] = [by_id[k] for k in ("inverter_switch", "seat_adjust", "arc210_upper_fsk")]
        lua = engine()
        lua.execute(generate_lua(data))
        lua.execute("""
            ac="A-10C_2"
            math.random=function(a,b) return b or a or .5 end
            LuaExportStart()
            LuaExportActivityNextEvent(0)
            LuaExportActivityNextEvent(10)
            assert(#calls==5)
            assert(calls[1][2]==3002 and calls[1][3]==1)
            assert(calls[2][2]==3005 and calls[3][2]==3005 and calls[3][3]==0)
            assert(calls[4][2]==3005 and calls[4][1]==55 and calls[5][3]==0)
        """)
        self.assertFalse(any(c["dev"] == 57 for c in profile("a10cii")["controls"]))
        classic = profile("a10c")["controls"]
        self.assertFalse(any(c["dev"] == 75 or c["id"].startswith("arc210_") for c in classic))
        self.assertTrue(any(c["dev"] == 55 and c["arg"] == 133 for c in classic))
        self.assertEqual([p["delta"] for p in next(c for c in by_id.values()
                         if c["dev"] == 4 and c["cmd"] == 3010)["positions"]], [0, .1])
        for key, control, expected in [
            ("f5e", "radar_bright_knob", (17, 3008, 70)),
            ("f5e", "radar_persistence_knob", (17, 3009, 69)),
            ("f5e", "radar_video_knob", (17, 3010, 68)),
            ("uh1h", "cb_pressure_torque_n_f", (1, 3095, None)),
        ]:
            c = next(x for x in profile(key)["controls"] if x["id"] == control)
            for field, value in zip(("dev", "cmd", "arg"), expected):
                if value is not None:
                    self.assertEqual(c[field], value)

    def test_migration(self):
        new = profile("su33")
        old = copy.deepcopy(new)
        old["controls"][0]["positions"][0]["weight"] = 100
        old["controls"][0]["positions"][1]["weight"] = 0
        saved = copy.deepcopy(old)
        saved["controls"][0].update(cmd=9999, enabled=False)
        saved["controls"][1]["positions"].reverse()
        for p, w in zip(saved["controls"][1]["positions"], (12, 88)):
            p["weight"] = w
        merged = merge_preferences(new, saved, old)["controls"]
        self.assertFalse(merged[0]["enabled"])
        self.assertEqual(merged[0]["cmd"], new["controls"][0]["cmd"])
        self.assertEqual([p["weight"] for p in merged[0]["positions"]], [80, 20])
        self.assertEqual([p["weight"] for p in merged[1]["positions"]], [88, 12])
        saved["controls"][1]["positions"][0]["weight"] = -1
        with self.assertRaises(ValueError):
            merge_preferences(new, saved, old)


class Installer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = gui.QApplication.instance() or gui.QApplication([])
        cls.app.setStyleSheet(gui.STYLE)

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        environment = patch.dict(os.environ, {"USERPROFILE": home.name})
        environment.start()
        self.addCleanup(environment.stop)

    def test_aircraft_scroll_backing_store_and_gear(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts)
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            w = gui.MainWindow()
        self.assertEqual(Path(w.scripts_dir), scripts)
        self.addCleanup(w.hide)
        w.setFixedHeight(900)
        w.move(0, 0)
        w.show()
        w._anim.stop()
        w.setWindowOpacity(1)
        QTest.mouseMove(w, QPoint(60, 20))
        QTest.qWait(40)
        scroll = w.findChild(gui.QScrollArea)
        bar = scroll.verticalScrollBar()
        screen = self.app.primaryScreen()
        area = QRect(scroll.mapTo(w, QPoint()), scroll.size()).adjusted(20, 0, -24, -2)

        def frame():
            # QWidget.grab() forces a fresh repaint and hides the stale pixels.
            return screen.grabWindow(int(w.winId()), area.x(), area.y(),
                                     area.width(), area.height()).toImage()

        bar.setValue(930)
        QTest.qWait(30)
        initial = frame()
        self.assertFalse(initial.isNull())
        for offset in (50, 121, 370, 11, 1000, 0, bar.maximum(), 900, 930):
            bar.setValue(offset)
            QTest.qWait(12)
        self.assertEqual(frame(), initial)
        bar.setValue(0)
        QTest.qWait(30)
        row = w._rows[1]
        selection = w._selected_keys()
        for target in (row, row.lbl):
            QTest.mouseClick(target, Qt.RightButton)
            self.assertEqual(w._selected_keys(), selection)
        button = row._gear_btn

        def gear_color():
            image = button.grab().toImage()
            scale = image.devicePixelRatio()
            return image.pixelColor(round(18 * scale), round(11 * scale)).name()

        self.assertEqual(gear_color(), "#adadad")
        QTest.mouseMove(button, QPoint(18, 18))
        QTest.qWait(20)
        self.assertEqual(gear_color(), gui.ACC)
        QTest.mouseMove(w, QPoint(60, 20))
        QTest.qWait(20)
        self.assertEqual(gear_color(), "#adadad")

    def test_weight_column_and_empty_pool(self):
        for key, cid in [("f5e", "auto_flap_thumb_switch"), ("a10cii", "cdu_page_select"),
                         ("f14b", "nav_steer_select"), ("f4e", "anti_skid")]:
            ctrl = next(c for c in profile(key)["controls"] if c["id"] == cid)
            card = ControlCard(ctrl)
            card.resize(740, card.sizeHint().height())
            card.show()
            self.app.processEvents()
            rows = card._pos_rows
            pool = next(row for row in rows if row._is_default)
            self.assertIsNone(pool._btn_up)
            self.assertEqual(len({r.spin.mapTo(card, QPoint()).x() for r in rows}), 1)
            if pool.spin.value() == 0:
                empty = next(r for r in rows if r is not pool and r.spin.value() == 0)
                QTest.mouseClick(empty._btn_up, Qt.LeftButton)
                self.assertEqual(empty.spin.value(), 0)
                self.assertTrue(card.is_valid()[0])
            else:
                button = rows[0]._btn_up
                before = pool.spin.value()
                QTest.keyClick(button, Qt.Key_Space)
                self.assertEqual(pool.spin.value(), before - 1)
            card.hide()

    def test_other_export_hooks_survive(self):
        for method in (gui.MainWindow._do_reset, gui.MainWindow._do_uninstall):
            for with_backup in [True, False]:
                with self.subTest(action=method.__name__, with_backup=with_backup):
                    with tempfile.TemporaryDirectory() as tmp:
                        scripts = Path(tmp) / "Scripts"
                        (scripts / "DSR").mkdir(parents=True)
                        export = scripts / "Export.lua"
                        before = b"\xef\xbb\xbf-- old \xf6 \r\n\r\n" if with_backup else b""
                        after = b"-- new hook\r\n  dofile('other.lua')  \n"
                        if with_backup:
                            export.write_bytes(before)
                        gui.update_export(scripts, {"ah64d"})
                        export.write_bytes(export.read_bytes() + after)
                        gui.update_export(scripts, set(KEYS))
                        w = Mock(scripts_dir=str(scripts), _rows=[])
                        self.assertEqual(scripts, Path(w.scripts_dir))
                        method(w)
                        w._err.assert_not_called()
                        self.assertEqual(export.read_bytes(), before + after)

    def test_export_refuses_partial_or_duplicate_blocks(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        scripts.mkdir()
        export = scripts / "Export.lua"
        valid = gui.build_fresh_export_lua({"f14b"})
        for text in [gui.CR_BLOCK_START, gui.CR_BLOCK_END, valid * 2]:
            raw = (text + "\n-- external\n").encode()
            export.write_bytes(raw)
            for selected in [set(), {"f5e"}]:
                with self.assertRaises(ValueError):
                    gui.update_export(scripts, selected)
                self.assertEqual(export.read_bytes(), raw)
        raw = b"-- no final newline"
        export.write_bytes(raw)
        gui.update_export(scripts, {"f5e"})
        gui.update_export(scripts, set())
        self.assertEqual(export.read_bytes(), raw)

    def test_two_exports_do_not_overwrite_each_other(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts)
        folder = scripts.parent
        w = Mock(scripts_dir=str(scripts))
        with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(folder)):
            gui.MainWindow._do_export_settings(w)
            first = next(folder.glob("DSR_Backup_*"))
            original = (first / "ah64d.json").read_bytes()
            updated = json.loads(original)
            updated["controls"][0]["fixed_percent"] = 37
            (scripts / "DSR" / "ah64d.json").write_text(json.dumps(updated), encoding="utf8")
            gui.MainWindow._do_export_settings(w)
        w._err.assert_not_called()
        self.assertEqual(len(list(folder.glob("DSR_Backup_*"))), 2)
        self.assertEqual((first / "ah64d.json").read_bytes(), original)

    def test_pending_edits_on_aircraft_switch(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts)
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            w = gui.MainWindow()
        self.assertEqual(Path(w.scripts_dir), scripts)
        self.addCleanup(w.hide)
        w._open_persistent_settings_dialog()
        d = w._persistent_settings_dlg
        self.addCleanup(d.hide)
        self.assertEqual(Path(d._scripts_dir), scripts)
        rows = {r.key: r for r in w._rows}
        d.load_aircraft("ah64d")
        knob = d._cards[0].knob
        knob.fixed.click()
        knob.dial.setValue(67)
        with patch.object(gui.QMessageBox, "exec_", return_value=gui.QMessageBox.Cancel) as dialog:
            rows["ah64d"]._gear_btn.click()
            dialog.assert_not_called()
            rows["f5e"]._gear_btn.click()
            self.assertEqual(d._key, "ah64d")
            self.assertTrue(d._dirty)
            dialog.return_value = gui.QMessageBox.Save
            with patch("aircraft_settings.write_profile", side_effect=OSError("test")):
                with patch("builtins.print"):
                    rows["f5e"]._gear_btn.click()
            self.assertEqual(d._key, "ah64d")
            self.assertTrue(d._dirty)
            rows["f5e"]._gear_btn.click()
            self.assertEqual(d._key, "f5e")
            self.assertFalse(d._dirty)
            rows["ah64d"]._gear_btn.click()
            self.assertEqual(d._cards[0].knob.dial.value(), 67)
            d._cards[0].knob.dial.setValue(23)
            dialog.return_value = gui.QMessageBox.Discard
            rows["f5e"]._gear_btn.click()
            rows["ah64d"]._gear_btn.click()
            self.assertEqual(d._cards[0].knob.dial.value(), 67)

    def test_locks_and_bottom_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            gui.copy_lua_files(scripts)
            with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
                w = gui.MainWindow()
            self.assertEqual(Path(w.scripts_dir), scripts)
            w.show()
            w._open_persistent_settings_dialog()
            d = w._persistent_settings_dlg
            d.load_aircraft("mig21bis")
            self.app.processEvents()
            cards = {c._ctrl["id"]: c for c in d._cards}
            for key in ("can_emr_rel", "em_gear_rel", "hrns_sep"):
                card = cards[key]
                self.assertFalse(card.chk.isEnabled())
                self.assertFalse(hasattr(card, "knob"))
                self.assertFalse(card._pos_rows)
                card.chk.click()
                self.assertFalse(card._ctrl["enabled"])
            self.assertFalse({"KNOB", "SWITCH"} & {l.text() for l in d.findChildren(QLabel)})
            for win in [w, d]:
                bar = win.findChild(gui.QScrollArea).verticalScrollBar()
                self.assertEqual(bar.width(), 8)
                self.assertEqual(bar.mapTo(win, QPoint()).x() + bar.width(), win.width())
                start, other = w.pos(), d.pos()
                target = win._bottom
                pos = QPoint(6, 6)
                delta = QPoint(12, 7)
                QTest.mousePress(target, Qt.LeftButton, pos=pos)
                self.app.sendEvent(target, QMouseEvent(QEvent.MouseMove, pos + delta,
                                   target.mapToGlobal(pos + delta), Qt.NoButton,
                                   Qt.LeftButton, Qt.NoModifier))
                QTest.mouseRelease(target, Qt.LeftButton, pos=pos)
                self.assertEqual(w.pos(), start + delta)
                self.assertEqual(d.pos(), other + delta)
            for key, cid in [("a10cii", "master_arm"), ("uh1h", "cb_ext_stores_jettison_n_f")]:
                d.load_aircraft(key)
                control = next(card for card in d._cards if card._ctrl["id"] == cid)
                self.assertTrue(control.chk.isEnabled())
                self.assertTrue(control._pos_rows)
            d.hide()
            w.hide()

    def test_stock_arm_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            gui.copy_lua_files(scripts)
            root = scripts / "DSR"
            for key, cid, armed in [("f16c", "master_arm_switch", 1),
                                    ("fa18c", "master_arm_switch", 1),
                                    ("a10c", "master_arm", .2), ("a10cii", "master_arm", .2),
                                    ("uh1h", "armament_switch", 1)]:
                data = profile(key)
                c = next(c for c in data["controls"] if c["id"] == cid)
                lua = engine()
                lua.execute((root / (key + ".lua")).read_text(encoding="utf8"))
                controls = lua.globals().CR.AIRCRAFT[data["aircraft"]].switches
                sw = next(s for s in controls.values() if (s.dev, s.cmd) == (c["dev"], c["cmd"]))
                self.assertEqual(list(sw.vals.values()).count(armed) * 100, len(sw.vals), key)
            custom = root / "f16c.lua"
            custom.write_text("-- custom", encoding="utf8")
            gui.copy_lua_files(scripts)
            self.assertEqual(custom.read_text(encoding="utf8"), "-- custom")

    def test_stock_f16_migrates_json_only_for_known_scripts(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts)
        root = scripts / "DSR"
        script = root / "f16c.lua"
        factory = profile("f16c")
        self.assertEqual(script.read_text(encoding="utf8"), generate_lua(factory))
        data = copy.deepcopy(factory)
        laser = next(c for c in data["controls"] if c["id"] == "laser_arm_switch")
        for pos, weight in zip(laser["positions"], [93, 7]):
            pos["weight"] = weight
        prefs = root / "f16c.json"
        prefs.write_text(json.dumps(data), encoding="utf8")
        legacy = b"-- old stock\n"
        script.write_bytes(legacy.replace(b"\n", b"\r\n"))
        with patch.dict(gui.LEGACY_STOCK, f16c={gui.sha256(legacy).hexdigest()}):
            gui.copy_lua_files(scripts)
        self.assertEqual(script.read_text(encoding="utf8"), generate_lua(data))
        self.assertEqual(gui.read_profile(prefs), merge_preferences(factory, data))

    def test_fixed_dial_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            gui.copy_lua_files(scripts)
            path = scripts / "DSR" / "ah64d.json"
            d = AircraftSettingsDialog("ah64d", str(scripts))
            card = d._cards[0]
            self.assertFalse(card.knob.dial.isEnabled())
            card.knob.fixed.click()
            card.knob.dial.setValue(67)
            card.chk.click()
            self.assertFalse(card.knob.isEnabled())
            card.chk.click()
            d._save_impl()
            gui.copy_lua_files(scripts)
            d.load_aircraft("ah64d")
            card = d._cards[0]
            self.assertEqual(card.knob.dial.value(), 67)
            self.assertTrue(card.knob.fixed.isChecked())
            card.knob.random.click()
            d._save_impl()
            self.assertEqual(gui.read_profile(path), profile("ah64d"))
            self.assertEqual(path.with_suffix(".lua").read_text(encoding="utf8"),
                             generate_lua(profile("ah64d")))
            d.hide()

    def test_classic_tomcat_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            root = scripts / "DSR"
            defaults = root / "json_defaults"
            defaults.mkdir(parents=True)
            old = profile("f14b")
            names = old.pop("aliases")
            self.assertEqual(len(names), 3)
            for key, name in [("f14b", "F-14B"), ("f14a", names[0])]:
                old["aircraft"] = name
                for folder in (defaults, root):
                    (folder / f"{key}.json").write_text(json.dumps(old), encoding="utf8")
            old["controls"][0]["enabled"] = False
            (root / "f14a.json").write_text(json.dumps(old), encoding="utf8")
            gui.copy_lua_files(scripts)
            merged = gui.read_profile(root / "f14b.json")
            self.assertFalse(merged["controls"][0]["enabled"])
            self.assertEqual(merged["aliases"], names)
            self.assertEqual(merged["aircraft"], "F-14B")
            self.assertEqual(gui.tomcat_source(root), root / "f14b.json")

    def test_shared_tomcats_and_legacy_selection(self):
        self.assertEqual(len(gui.AIRCRAFT), 44)
        self.assertTrue(LIGHTS.isdisjoint(KEYS))
        self.assertEqual([name for name, _ in gui.AIRCRAFT if name.startswith("F-14")],
                         ["F-14A/B", "F-14B(U)"])
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            gui.copy_lua_files(scripts)
            gui.save_config(scripts, LIGHTS | {"f14a"})
            with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
                w = gui.MainWindow()
            self.assertEqual(Path(w.scripts_dir), scripts)
            self.assertEqual(w._selected_keys(), {"f14b"})
            row = next(r for r in w._rows if r.label == "F-14A/B")
            self.assertIsNone(row._gear_btn.menu())
            with patch.object(row, "_open_settings") as configure:
                row._gear_btn.click()
                configure.assert_called_once_with("f14b")
            w._do_apply()
            export = scripts / "Export.lua"
            block = export.read_text(encoding="utf8")
            self.assertIn(gui.build_cr_block({"f14b"}), block)
            self.assertNotIn("f14a.lua", block)
            self.assertNotIn("f14bu.lua", block)
            self.assertFalse(any(key + ".lua" in block for key in LIGHTS))
            row._toggle()
            self.assertFalse(w._selected_keys())
            export.write_text("-- another hook\n" + block, encoding="utf8")
            w._do_apply()
            self.assertEqual(export.read_text(encoding="utf8"), "-- another hook\n")
            w.hide()

    def test_install_update_apply_import_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            scripts.mkdir()
            export = scripts / "Export.lua"
            export.write_text("-- existing hook\n", encoding="utf8")
            with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
                w = gui.MainWindow()
            self.assertEqual(Path(w.scripts_dir), scripts)
            w._err = lambda *args: self.fail(str(args))
            w._ask = lambda *args: True
            w._info = lambda *args: None
            w.show()
            w._do_install()
            self.app.processEvents()
            self.assertEqual(w._selected_keys(), {"fa18c", "f16c", "f5e", "f4e", "f14b"})
            scroll = w.findChild(gui.QScrollArea)
            bar = scroll.verticalScrollBar()
            self.assertGreater(bar.maximum(), 0)
            self.assertEqual(bar.width(), 8)
            option = QStyleOptionSlider()
            bar.initStyleOption(option)
            thumb = bar.style().subControlRect(QStyle.CC_ScrollBar, option,
                                               QStyle.SC_ScrollBarSlider, bar)
            self.assertLessEqual(thumb.height(), 64)
            self.assertGreaterEqual(thumb.height(), 24)
            self.assertLessEqual(w.height(), gui.QApplication.desktop().availableGeometry().height())
            root = scripts / "DSR"
            for key in UPDATED - LIGHTS:
                self.assertEqual(gui.read_profile(root / f"{key}.json"), profile(key))
            for key in set(KEYS) - UPDATED:
                for ext in ("json", "lua"):
                    name = f"{key}.{ext}"
                    self.assertEqual((root / name).read_bytes(), (SOURCE / name).read_bytes())

            target = root / "f5e.json"
            altered = gui.read_profile(target)
            altered["controls"][0].update(enabled=False, cmd=9999)
            target.write_text(json.dumps(altered), encoding="utf8")
            (root / "version.txt").write_text("3.0.1", encoding="utf8")
            w._do_update()
            data = gui.read_profile(target)
            self.assertFalse(data["controls"][0]["enabled"])
            self.assertNotEqual(data["controls"][0]["cmd"], 9999)
            self.assertEqual(target.with_suffix(".lua").read_text(encoding="utf8"), generate_lua(data))
            for row in w._rows:
                row.set_checked(True)
            w._do_apply()
            w._do_apply()
            content = export.read_text(encoding="utf8")
            self.assertEqual(content.count(gui.CR_BLOCK_START), 1)
            self.assertIn("-- existing hook", content)
            self.assertIn(gui.build_cr_block(set(KEYS)), content)
            with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=tmp):
                w._do_export_settings()
            backup = next(Path(tmp).glob("DSR_Backup_*"))

            def select_reset(dialog):
                next(cb for cb in dialog.findChildren(gui.QCheckBox) if cb.text().startswith("F-5E")).setChecked(True)
                return gui.QDialog.Accepted

            # Reset must use the package even if an installed snapshot was edited.
            snapshot = root / "json_defaults" / "f5e.json"
            old = snapshot.read_bytes()
            snapshot.write_bytes(b'{"aircraft":"wrong","controls":[]}')
            untouched = (root / "ah64d.lua").read_bytes()
            with patch.object(gui.QDialog, "exec_", select_reset):
                w._do_reset_settings()
            self.assertEqual((root / "ah64d.lua").read_bytes(), untouched)
            snapshot.write_bytes(old)
            self.assertEqual(gui.read_profile(target), profile("f5e"))
            self.assertEqual(target.with_suffix(".lua").read_text(encoding="utf8"), generate_lua(profile("f5e")))
            with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(backup)):
                w._do_import_settings()
            self.assertEqual(gui.read_profile(target), data)
            self.assertEqual(target.with_suffix(".lua").read_text(encoding="utf8"), generate_lua(data))
            dlg = AircraftSettingsDialog("a10cii", str(scripts))
            dlg.show()
            self.app.processEvents()
            self.assertEqual(dlg.findChild(gui.QScrollArea).styleSheet(), gui.SCROLL_AREA_STYLE)
            self.assertTrue(all(c.is_valid()[0] for c in dlg._cards))
            dlg._save_impl()
            self.assertEqual(gui.read_profile(root / "a10cii.json"), profile("a10cii"))
            dlg.hide()
            w.hide()
