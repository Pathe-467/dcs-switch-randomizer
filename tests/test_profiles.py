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
from PyQt5.QtWidgets import QStyle, QStyleOptionComboBox, QStyleOptionSlider, QLabel, QToolTip
from PyQt5.QtCore import QEvent, QPoint, QRect, Qt
from PyQt5.QtGui import QImage, QMouseEvent, QPalette
from PyQt5.QtTest import QSignalSpy, QTest
from cockpit_policy import LOCKED, is_locked
from tools.build_guards import guards
from tools import audit_bios
from tools.audit_profiles import rows as command_rows
from aircraft_settings import SettingsPanel, ControlCard, generate_lua, merge_preferences, control_group

gui = importlib.import_module("dcs-switch-randomizer-qt")
SOURCE = Path(gui.LUA_SRC_DIR)
LIGHTS = {"a10a", "su33", "su25t", "f15ex"}
KEYS = gui.PROFILE_KEYS
UPDATED = (set(KEYS) | LIGHTS) - {"fa18c", "f4e"}


def profile(key):
    return gui.read_profile(SOURCE / f"{key}.json")


def adf_volume_card(panel):
    return next(card for card in panel._cards if card._ctrl["id"] == "plt_com_adf_vol")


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
    def test_single_writer_per_cockpit_command(self):
        for key in KEYS:
            writers = {}
            for row in command_rows(profile(key)):
                binding = row[4:6]
                self.assertEqual(writers.setdefault(binding, row[0]), row[0], (key, binding))

    def test_selector_ranges_and_order(self):
        cases = [
            ("c130j", "plt_ref_mode_select", [-.8, -.4, 0, .4, .8]),
            ("ah64d", "plt_mpd_l_mode", [0, .5, 1]),
            ("ch47f", "ext_light_form_mode", [0, .1, .2]),
            ("mig29", "landing_taxi_lights", [-1, 0, 1]),
            ("ajs37", "radar_mode", [-1, 0, 1]),
            ("f100d", "adf_mode", [0, .1, .2, .3, .4]),
        ]
        for key in ("f14b", "f14bu"):
            cases.extend([(key, "uhf_159_function", [0, 1/3, 2/3, 1]),
                          (key, "tacan_function", [0, .25, .5, .75, 1])])
        for key, cid, expected in cases:
            c, = [c for c in profile(key)["controls"] if c["id"] == cid]
            self.assertEqual([p["delta"] for p in c["positions"]], expected, (key, cid))
        lights = next(c for c in profile("mig29")["controls"] if c["id"] == "landing_taxi_lights")
        self.assertEqual([(p["label"], p["delta"]) for p in lights["positions"] if p["is_default"]],
                         [("OFF", -1)])

    def test_optional_breakers_and_pull_switches(self):
        for key, prefix, suffix, count in [
            ("c130j", "plt_ics_", "_button", 20),
            ("ah64d", "plt_com_", "_pw", 7),
            ("f100d", "cb_", "", 13),
        ]:
            controls = [c for c in profile(key)["controls"]
                        if c["id"].startswith(prefix) and c["id"].endswith(suffix)]
            self.assertEqual(len(controls), count)
            for c in controls:
                self.assertFalse(c["enabled"])
                if key == "f100d":
                    default, trip, reset = c["positions"]
                    self.assertTrue(default["skip_command"])
                    self.assertEqual((default["weight"], trip["weight"], reset["weight"]), (99, 1, 0))
                    self.assertEqual((trip["delta"], reset["delta"]), (1, 0))

    def test_bios_detents_require_complete_metadata(self):
        example = '''local positions = {
    MODE = { "A", "B", "C" },
}
M:defineTumb("MODE", 4, 3010, 12, 0.5, { 0, 1 }, nil, false, "Panel", "Mode", { positions = positions.MODE })
M:define3PosTumb("LAMP", 4, 3011, 13, "Panel", "Lamp", { positions = { "DIM", "OFF", "BRT" } })
M:defineMultipositionSwitch("SEL", 4, 3012, 14, 3, 0.1, "Panel", "Sel", { positions = positions.MODE })'''
        labels = {}
        found = audit_bios.definitions(example, labels)
        self.assertEqual(labels["lamp"], ["DIM", "OFF", "BRT"])
        self.assertEqual(found["lamp"][-1], [-1, 0, 1])
        self.assertEqual(found["sel"][-1], [0, .1, .2])
        self.assertEqual(found["mode"][-1], [0, .5, 1])
        for old, new in [("0.5", "0.25"), ("false", "true"), ("positions.MODE", "positions.MISSING")]:
            self.assertNotIn("mode", audit_bios.definitions(example.replace(old, new)))
        self.assertNotIn("sel", audit_bios.definitions(example.replace("3, 0.1", "4, 0.1")))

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
        ctrl = next(c for c in data["controls"] if c["id"] == "plt_com_adf_vol")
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
        storage = patch.object(gui.QStandardPaths, "writableLocation", return_value=home.name)
        storage.start()
        self.addCleanup(storage.stop)
        environment = patch.dict(os.environ, {"USERPROFILE": home.name})
        environment.start()
        self.addCleanup(environment.stop)

    def test_windows_icon_has_native_taskbar_sizes(self):
        icon = gui.application_icon()
        sizes = {size.width() for size in icon.availableSizes() if size.width() == size.height()}
        for side in (16, 20, 24, 32, 36, 40, 48, 64, 256):
            self.assertIn(side, sizes)
            self.assertFalse(icon.pixmap(side, side).isNull())

    def test_aircraft_scroll_backing_store_and_row_navigation(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts)
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            w = gui.MainWindow()
        self.assertEqual(Path(w.scripts_dir), scripts)
        self.addCleanup(w.hide)
        w.setFixedHeight(900)
        w.move(0, 0)
        w.show()
        QTest.mouseMove(w, QPoint(60, 20))
        QTest.qWait(40)
        scroll = w.aircraft_scroll
        bar = scroll.verticalScrollBar()
        screen = self.app.primaryScreen()
        area = QRect(scroll.mapTo(w, QPoint()), scroll.size()).adjusted(20, 0, -24, -2)

        def frame():
            # QWidget.grab() forces a fresh repaint and hides the stale pixels.
            return screen.grabWindow(int(w.winId()), area.x(), area.y(),
                                     area.width(), area.height()).toImage()

        for theme in ("Flight Deck", gui.DEFAULT_THEME):
            w.theme_picker.setCurrentText(theme)
            bar.setValue(930)
            QTest.qWait(30)
            initial = frame()
            self.assertFalse(initial.isNull())
            for offset in (50, 121, 370, 11, 1000, 0, bar.maximum(), 900, 930):
                bar.setValue(offset)
                QTest.qWait(12)
            self.assertEqual(frame(), initial, theme)
        w.theme_picker.setCurrentText(gui.DEFAULT_THEME)
        bar.setValue(0)
        QTest.qWait(30)
        row = w._rows[1]
        selection = w._selected_keys()
        for target in (row, row.lbl):
            QTest.mouseClick(target, Qt.RightButton)
            self.assertEqual(w._selected_keys(), selection)
        self.assertIsNone(w._settings._key)
        self.assertEqual(row.layout().count(), 2)
        self.assertLessEqual(row.width() - row.lbl.geometry().right(), 10)
        QTest.mouseClick(row, Qt.LeftButton, pos=QPoint(row.width()-14, row.height()//2))
        self.assertEqual(w._settings._key, row.key)
        for index, key in [(2, Qt.Key_Return), (3, Qt.Key_Space)]:
            target = w._rows[index]
            target.setFocus(Qt.TabFocusReason)
            QTest.keyClick(target, key)
            self.assertEqual(w._settings._key, target.key)
        self.assertEqual(w._selected_keys(), selection)
        row.check.click()
        self.assertEqual(w._settings._key, target.key)
        self.assertEqual(w._selected_keys(), selection | {row.key})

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
        for method in (gui.MainWindow._deactivate, gui.MainWindow._do_uninstall):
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
                        w = Mock(scripts_dir=str(scripts), _rows=[], _settings=None)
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
        w = Mock(scripts_dir=str(scripts), _settings=None)
        with patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(folder)):
            gui.MainWindow._do_export_settings(w)
            first = next(folder.glob("DSR_Backup_*"))
            original = (first / "ah64d.json").read_bytes()
            updated = json.loads(original)
            volume = next(c for c in updated["controls"] if c["id"] == "plt_com_adf_vol")
            volume["fixed_percent"] = 37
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
        d = w._settings
        self.addCleanup(d.hide)
        self.assertEqual(Path(d._scripts_dir), scripts)
        rows = {r.key: r for r in w._rows}
        d.load_aircraft("ah64d")
        knob = adf_volume_card(d).knob
        knob.fixed.click()
        knob.dial.setValue(67)
        with patch.object(gui.Prompt, "exec_", return_value=gui.QMessageBox.Cancel) as dialog:
            rows["ah64d"].click()
            dialog.assert_not_called()
            rows["f5e"].click()
            self.assertEqual(d._key, "ah64d")
            self.assertTrue(d._dirty)
            dialog.return_value = gui.QMessageBox.Save
            with patch("aircraft_settings.write_profile", side_effect=OSError("test")):
                with patch("builtins.print"):
                    rows["f5e"].click()
            self.assertEqual(d._key, "ah64d")
            self.assertTrue(d._dirty)
            rows["f5e"].click()
            self.assertEqual(d._key, "f5e")
            self.assertFalse(d._dirty)
            rows["ah64d"].click()
            self.assertEqual(adf_volume_card(d).knob.dial.value(), 67)
            adf_volume_card(d).knob.dial.setValue(23)
            dialog.return_value = gui.QMessageBox.Discard
            rows["f5e"].click()
            rows["ah64d"].click()
            self.assertEqual(adf_volume_card(d).knob.dial.value(), 67)

    def workspace(self, selected=()):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        gui.copy_lua_files(scripts, install=True)
        if selected:
            gui.save_config(scripts, selected)
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            w = gui.MainWindow()
        self.addCleanup(w.hide)
        w.show()
        self.app.processEvents()
        return w, scripts

    def test_fresh_selection_and_legacy_hook_without_config(self):
        w, scripts = self.workspace()
        self.assertEqual(gui.load_config(scripts), {"selected": []})
        self.assertFalse(w._selected_keys())
        self.assertFalse(any(row.current for row in w._rows))
        self.assertIsNone(w._settings._key)
        self.assertTrue(w._settings.empty.isVisible())
        self.assertTrue(w._settings.groups_toggle.isVisible())
        self.assertTrue(w._settings.groups.isVisible())
        self.assertFalse(w._settings.groups.buttons)
        w._settings.groups_toggle.click()
        self.assertFalse(w._settings.groups.isVisible())
        w._settings.groups_toggle.click()
        self.assertFalse(w._header.power_button.isEnabled())
        self.assertFalse(w._btn_discard.isEnabled())
        self.assertFalse((scripts / "Export.lua").exists())
        w._rows[2].check.click()
        self.assertEqual(w._settings._key, "f5e")
        self.assertTrue(w._settings.groups.isVisible())
        self.assertIn("", w._settings.groups.buttons)
        self.assertEqual(w._selected_keys(), {"f5e"})
        w._btn_discard.click()
        self.assertFalse(w._selected_keys())
        w._rows[3].click()
        self.assertEqual(w._settings._key, "f4e")
        self.assertFalse(w._selected_keys())
        w._rows[2].check.click()
        w._btn_apply.click()
        self.assertEqual(w.status_lbl.text(), "Saved · 1 profile active")
        self.assertEqual(gui.load_config(scripts), {"selected": ["f5e"]})
        (scripts / gui.CONFIG).unlink()
        self.assertEqual(gui.load_config(scripts), {"selected": ["f5e"]})
        gui.copy_lua_files(scripts)
        self.assertEqual(gui.load_config(scripts), {"selected": ["f5e"]})

    def test_header_actions_and_tooltips_while_editing(self):
        w, _ = self.workspace(["fa18c"])
        w._settings.search.setFocus()
        self.addCleanup(QToolTip.hideText)
        QTest.mouseMove(w, QPoint(20, 20))
        for name in ("import", "export", "update", "defaults", "deactivate", "uninstall", "settings"):
            button = w._header.findChild(gui.QPushButton, name)
            self.assertTrue(button.toolTip(), name)
            QTest.mouseMove(button, button.rect().center())
            for _ in range(60):
                QTest.qWait(25)
                if QToolTip.isVisible() and QToolTip.text() == button.toolTip():
                    break
            self.assertTrue(QToolTip.isVisible(), name)
            self.assertEqual(QToolTip.text(), button.toolTip(), name)
            self.assertIsNone(button.menu())
            self.assertTrue(button.isVisible())
        self.assertEqual(w._header.divider.mapTo(w, QPoint()).x(), w._divider.mapTo(w, QPoint()).x())

    def test_install_and_workspace_wordmarks_at_display_scale(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        scripts.mkdir()
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            w = gui.MainWindow()
        self.addCleanup(w.hide)
        w.show()
        self.app.processEvents()
        logo = w.findChild(gui.Banner)
        self.assertIsNotNone(logo)
        for banner, width in ((logo, 500), (gui.Banner(282), 242), (gui.Banner(399), 359)):
            banner.grab()
            self.assertTrue(banner.source.hasAlphaChannel())
            self.assertEqual(banner.scaled.devicePixelRatioF(), banner.devicePixelRatioF())
            self.assertEqual(banner.scaled.width(), round(width * banner.devicePixelRatioF()))
            self.assertLessEqual(banner.scaled.height(), round(banner.height() * banner.devicePixelRatioF()))

    def test_startup_leaves_toolbar_neutral_until_tab(self):
        w, _ = self.workspace()
        for stage in ("startup", "reopen"):
            if stage == "reopen":
                w._show_main_screen()
            self.app.processEvents()
            actions = w._header.actions_by_name
            self.assertFalse(any(b.hasFocus() for b in actions.values()), stage)
            QTest.keyClick(w, Qt.Key_Tab)
            self.assertTrue(actions["import"].hasFocus(), stage)
            QTest.keyClick(actions["import"], Qt.Key_Tab)
            self.assertTrue(actions["export"].hasFocus(), stage)

    def test_scaled_workspace_fits_two_and_three_columns(self):
        with patch.object(gui.QApplication.desktop(), "availableGeometry",
                          return_value=QRect(0, 0, 2560, 1440)):
            w, _ = self.workspace(["fa18c"])
        self.assertEqual((w.width(), w.height()), (1210, 828))
        d = w._settings
        for groups in (False, True):
            d.groups_toggle.setChecked(groups)
            QTest.qWait(50)
            self.assertEqual(d.groups.isVisible(), groups)
            self.assertEqual(d.scroll.horizontalScrollBar().maximum(), 0)
            card = d._cards[0]
            title = card.findChild(QLabel, "controlName")
            self.assertGreater(card.knob.x(), title.x() + title.width() - 1)
            self.assertLessEqual(card.knob.geometry().right(), card.width() - 1)
        with patch.object(gui.QApplication.desktop(), "availableGeometry",
                          return_value=QRect(0, 0, 1210, 720)):
            w._show_main_screen()
        self.assertEqual(w.height(), 720)

    def test_toolbar_draws_six_symbols_at_display_scale(self):
        w, _ = self.workspace()
        actions = {"import", "export", "update", "defaults", "deactivate", "uninstall"}
        draw = gui.draw_toolbar_icon
        painted = []

        def record(painter, key, color):
            painted.append(key)
            draw(painter, key, color)

        for width in (960, 1024, 1080, 1134, 1210, 1344):
            with patch.object(gui.QApplication.desktop(), "availableGeometry",
                              return_value=QRect(0, 0, width, 768)):
                w._show_main_screen()
            self.app.processEvents()
            self.assertEqual(set(w._header.actions_by_name), actions)
            narrow = width < gui.WorkspaceHeader.SINGLE_ROW_WIDTH
            self.assertEqual(w._header.height(), 76 if narrow else 56)
            self.assertEqual(w._bottom.height(), 56)
            self.assertEqual(w._btn_apply.size(), gui.QSize(140 if width < 990 else 166, 38))
            self.assertEqual(w._btn_discard.size(), gui.QSize(90 if width < 990 else 108, 38))
            banner = w._header.banner
            wordmark = QImage(banner.size() * banner.devicePixelRatioF(), QImage.Format_ARGB32)
            wordmark.setDevicePixelRatio(banner.devicePixelRatioF())
            wordmark.fill(Qt.transparent)
            banner.render(wordmark, flags=gui.QWidget.DrawChildren)
            self.assertEqual(banner.width(), w._sidebar_width)
            self.assertEqual(banner.scaled.width(), round(w._sidebar_width * banner.devicePixelRatioF()))
            self.assertLessEqual(banner.scaled.height(), w._header.height() * banner.devicePixelRatioF())
            if not narrow:
                self.assertTrue(banner.testAttribute(Qt.WA_TransparentForMouseEvents))
                self.assertLess(banner.geometry().bottom(), w.aircraft_heading.mapTo(
                    banner.parentWidget(), QPoint()).y())
                y = round((w._header.height() + 2) * banner.devicePixelRatioF())
                self.assertTrue(any(wordmark.pixelColor(x, y).alpha() > 128
                                    for x in range(wordmark.width() // 4)))
                self.assertFalse(any(wordmark.pixelColor(x, y).alpha()
                                     for x in range(wordmark.width() // 4, wordmark.width())))
            for name, button in w._header.actions_by_name.items():
                self.assertEqual(button.height(), 34 if narrow else 38)
                self.assertEqual(button.symbol_size, 17 if narrow else 20)
                self.assertTrue(w._header.rect().contains(button.geometry()), name)
                self.assertGreaterEqual(button.width(), button.symbol_size + 5 +
                                        button.fontMetrics().horizontalAdvance(button.text()), name)
                painted.clear()
                with patch.object(gui, "draw_toolbar_icon", record):
                    image = button.grab()
                self.assertEqual(painted, [name])
                self.assertAlmostEqual(image.width(), button.width() * button.devicePixelRatioF(), delta=1)
            close = w._header.findChild(gui.QPushButton, "quit")
            self.assertLessEqual(close.geometry().right(), w.width() - 1)

    def test_workspace_cross_guards_unsaved_edits(self):
        w, scripts = self.workspace()
        w._choose_aircraft("ah64d")
        d = w._settings
        cross = w._header.findChild(gui.QPushButton, "quit")
        knob = adf_volume_card(d).knob
        knob.fixed.click()
        knob.dial.setValue(67)
        files = [scripts / "DSR" / ("ah64d" + ext) for ext in (".json", ".lua")]
        original = [f.read_bytes() for f in files]
        with patch.object(gui.Prompt, "exec_", return_value=gui.QMessageBox.Cancel) as prompt:
            QTest.mouseClick(cross, Qt.LeftButton)
            prompt.assert_called_once()
            self.assertTrue(d._dirty)
            self.assertEqual(knob.dial.value(), 67)
            prompt.return_value = gui.QMessageBox.Save
            with patch.object(gui, "stage_profile", side_effect=OSError("test")), patch.object(w, "_err"):
                cross.click()
            self.assertTrue(w.isVisible())
            self.assertTrue(d._dirty)
            self.assertEqual([f.read_bytes() for f in files], original)
            cross.click()
            self.assertFalse(w.isVisible())
            self.assertFalse(d._dirty)
            saved = [f.read_bytes() for f in files]
            self.assertTrue(all(a != b for a, b in zip(original, saved)))
            w.show()
            d.load_aircraft("ah64d")
            self.assertEqual(adf_volume_card(d).knob.dial.value(), 67)
            adf_volume_card(d).knob.dial.setValue(23)
            prompt.return_value = gui.QMessageBox.Discard
            cross.click()
            self.assertFalse(w.isVisible())
            self.assertEqual([f.read_bytes() for f in files], saved)
            self.assertEqual(prompt.call_count, 4)

    def test_workspace_close_and_escape_respect_cancel(self):
        w, scripts = self.workspace()
        w._rows[0].check.click()
        d = w._settings
        d.search.setText("test")
        d.search.setFocus()
        with patch.object(gui.Prompt, "exec_", return_value=gui.QMessageBox.Cancel) as prompt:
            QTest.keyClick(d.search, Qt.Key_Escape)
            self.assertEqual(d.search.text(), "")
            prompt.assert_not_called()
            for leave in (w.close, lambda: QTest.keyClick(w, Qt.Key_Escape),
                          w._header.findChild(gui.QPushButton, "quit").click):
                leave()
                self.assertTrue(w.isVisible())
            self.assertEqual(prompt.call_count, 3)
            prompt.return_value = gui.QMessageBox.Discard
            w.close()
            self.assertFalse(w.isVisible())
            self.assertFalse((scripts / "Export.lua").exists())
            self.assertEqual(prompt.call_count, 4)

    def test_single_window_filters_and_joint_save(self):
        w, scripts = self.workspace(["fa18c", "f4e"])
        d = w._settings
        self.assertIs(d.window(), w)
        self.assertFalse(d.isWindow())
        enabled = w._selected_keys()
        w.aircraft_search.setText("f4e")
        self.assertEqual([r.key for r in w._rows if not r.isHidden()], ["f4e"])
        row = w._rows[3]
        QTest.mouseClick(row.lbl, Qt.LeftButton)
        self.assertEqual(d._key, "f4e")
        self.assertTrue(row.current)
        self.assertEqual(enabled, w._selected_keys())
        d.search.setText("navigation mode")
        cards = [c for c in d._cards if not c.isHidden()]
        self.assertEqual(len(cards), 1)
        self.app.processEvents()
        card = cards[0]
        pos, pool = card._pos_rows[0], card._pos_rows[-1]
        pos._btn_up.click()
        self.assertEqual((pos.bar.value(), pool.bar.value()), (8, 86))
        d.filter.setCurrentText("Knobs")
        self.assertFalse(d.empty.isHidden())
        d.search.clear()
        knobs = [c for c in d._cards if not c.isHidden()]
        self.assertTrue(knobs)
        self.assertTrue(all(c._ctrl["type"] == "continuous" for c in knobs))
        self.assertTrue(all(hasattr(c, "knob") or c.locked for c in knobs if c.built))
        self.assertTrue(card.isHidden())
        row.check.click()
        self.assertEqual(w._selected_keys(), enabled - {"f4e"})
        self.assertTrue(d._dirty)
        w._btn_apply.click()
        self.assertFalse(d._dirty)
        self.assertEqual(set(gui.load_config(scripts)["selected"]), enabled - {"f4e"})
        data = gui.read_profile(scripts / "DSR/f4e.json")
        self.assertEqual(next(c for c in data["controls"] if c["id"] == "select_navigation_mode"),
                         card._ctrl)
        self.assertEqual((scripts / "DSR/f4e.lua").read_text(encoding="utf8"), generate_lua(data))
        self.assertNotIn("f4e.lua", (scripts / "Export.lua").read_text(encoding="utf8"))

    def test_power_button_preserves_selection_across_restart(self):
        w, scripts = self.workspace()
        w._settings.groups_toggle.setChecked(True)
        w.theme_picker.setCurrentText("Flight Deck")
        power = w._header.power_button
        export = scripts / "Export.lua"
        original = b"\xef\xbb\xbf-- unrelated hook \xff"
        export.write_bytes(original)
        self.assertEqual(w._activation.text(), "DSR inactive")
        chosen = {"f5e", "ah64d", "f14bu"}
        for row in w._rows:
            row.set_checked(row.key in chosen)
        w._btn_apply.click()
        self.assertEqual(power.text(), "Deactivate")
        self.assertEqual(w._activation.text(), "DSR active")
        saved = (scripts / gui.CONFIG).read_bytes()
        active = export.read_bytes()
        with patch.object(w, "_ask") as ask:
            power.click()
            ask.assert_not_called()
        self.assertEqual(power.text(), "Activate")
        self.assertEqual(w._activation.text(), "DSR paused")
        self.assertEqual(w._selected_keys(), chosen)
        self.assertEqual(export.read_bytes(), original)
        self.assertEqual(gui.load_config(scripts), {**json.loads(saved), "paused": True})
        self.assertFalse(w._rows[0].check.isEnabled())
        w.close()
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            other = gui.MainWindow()
        self.addCleanup(other.hide)
        other.show()
        self.app.processEvents()
        power = other._header.power_button
        self.assertEqual(other.theme_picker.currentText(), "Flight Deck")
        self.assertTrue(other._settings.groups.isVisible())
        self.assertEqual(other._activation.text(), "DSR paused")
        self.assertEqual(other._selected_keys(), chosen)
        self.assertEqual(power.text(), "Activate")
        self.assertFalse(other._rows[0].check.isEnabled())
        with patch.object(other, "_ask") as ask:
            power.click()
            ask.assert_not_called()
        self.assertTrue(other._rows[0].check.isEnabled())
        self.assertEqual((scripts / gui.CONFIG).read_bytes(), saved)
        self.assertEqual(power.text(), "Deactivate")
        self.assertEqual(export.read_bytes(), active)
        power.click()
        export.write_bytes(original + b"\r\n-- added while paused\r\n")
        power.click()
        self.assertEqual(export.read_bytes().count(gui.CR_BLOCK_START.encode()), 1)
        power.click()
        self.assertEqual(export.read_bytes(), original + b"\r\n-- added while paused\r\n")

    def test_pause_recovers_actual_selection_and_preserves_metadata(self):
        w, scripts = self.workspace()
        export = scripts / "Export.lua"
        block = gui.build_cr_block(["f14b", "ah64d"]).replace("f14b.lua", "f14a.lua")
        export.write_bytes(block.encode())
        config = scripts / gui.CONFIG
        config.write_text(json.dumps({"selected": ["f4e"], "extra": 42}))
        w._read_activation()
        w._header.power_button.click()
        self.assertEqual(gui.load_config(scripts), {
            "selected": ["ah64d", "f14b"], "paused": True, "extra": 42})
        self.assertEqual(w._selected_keys(), {"ah64d", "f14b"})
        w._header.power_button.click()
        self.assertIn(b'"f14b.lua"', export.read_bytes())
        self.assertNotIn(b'"f4e.lua"', export.read_bytes())

    def test_power_button_protects_pending_changes(self):
        w, scripts = self.workspace(["fa18c"])
        power = w._header.power_button
        self.assertEqual(power.text(), "Activate")
        self.assertTrue(w._rows[0].check.isEnabled())
        power.click()
        saved = w._selected_keys()
        active = (scripts / "Export.lua").read_bytes()
        w._rows[1].check.click()
        w._choose_aircraft("ah64d")
        w._settings._cards[0].chk.click()
        pending = w._selected_keys()
        with patch.object(w, "_ask", return_value=False) as ask:
            power.click()
            ask.assert_called_once()
            self.assertEqual(power.text(), "Deactivate")
            ask.return_value = True
            with patch.object(gui, "save_config", side_effect=PermissionError("locked")), patch.object(w, "_err"):
                power.click()
            self.assertEqual((scripts / "Export.lua").read_bytes(), active)
            self.assertEqual(w._selected_keys(), pending)
            self.assertTrue(w._settings._dirty)
            power.click()
        self.assertFalse(w._settings._dirty)
        self.assertEqual(w._selected_keys(), saved)
        self.assertEqual(power.text(), "Activate")
        self.assertFalse(w._do_apply())
        self.assertFalse(w._btn_apply.isEnabled())
        actions = w._header.actions_by_name
        for name in ("import", "defaults"):
            self.assertFalse(actions[name].isEnabled())
        for name in ("export", "update", "uninstall"):
            self.assertTrue(actions[name].isEnabled())
        w._rows[1].check.click()
        self.assertEqual(w._selected_keys(), saved)
        w._choose_aircraft("f4e")
        d = w._settings
        d.search.setText("navigation mode")
        QTest.qWait(50)
        card = next(c for c in d._cards if not c.isHidden())
        self.assertFalse(card.chk.isEnabled())
        card.chk.click()
        card._pos_rows[0]._btn_up.click()
        self.assertFalse(d._dirty)
        w._do_update()
        self.assertTrue(w._paused)
        self.assertFalse(w._rows[0].check.isEnabled())
        w._header.power_button.click()
        self.assertTrue(w._btn_apply.isEnabled())
        self.assertEqual(w._selected_keys(), saved)
        self.assertEqual((scripts / "Export.lua").read_bytes(), active)

    def test_discard_reverts_edits_in_place(self):
        w, scripts = self.workspace(["fa18c"])
        w._choose_aircraft("f4e")
        d = w._settings
        w.theme_picker.setCurrentText("Flight Deck")
        d.groups_toggle.setChecked(True)
        d.groups.buttons["Navigation"].click()
        d.search.setText("navigation mode")
        QTest.qWait(60)
        def current():
            return next(c for c in d._cards if not c.isHidden())
        current()._pos_rows[0]._btn_up.click()
        w._btn_apply.click()
        saved = copy.deepcopy(d._meta)
        keys = w._selected_keys()
        files = [scripts / p for p in ("DSR/f4e.json", "DSR/f4e.lua", gui.CONFIG, "Export.lua")]
        before = [p.read_bytes() for p in files]
        self.assertFalse(w._btn_discard.isEnabled())
        current()._pos_rows[0]._btn_up.click()
        current().chk.click()
        w._rows[0].check.click()
        self.assertTrue(w._btn_discard.isEnabled())
        w._btn_discard.click()
        QTest.qWait(50)
        self.assertTrue(w.isVisible())
        self.assertEqual(d._key, "f4e")
        self.assertEqual(d.search.text(), "navigation mode")
        self.assertEqual(d._group, "Navigation")
        self.assertEqual(current()._pos_rows[0].bar.value(), 8)
        self.assertEqual(d._meta, saved)
        self.assertEqual(w._selected_keys(), keys)
        self.assertFalse(w._btn_discard.isEnabled())
        self.assertEqual(before, [p.read_bytes() for p in files])
        d.groups_toggle.click()
        self.assertFalse(d._group)
        d.search.clear()
        d.filter.setCurrentText("Knobs")
        QTest.qWait(60)
        knob = current().knob
        knob.fixed.click()
        knob.dial.setValue(42)
        self.assertTrue(d._dirty)
        w._btn_discard.click()
        self.assertEqual(d._meta, saved)
        self.assertEqual(d.filter.currentText(), "Knobs")

    def test_discard_respects_alphabetical_display_order(self):
        w, _ = self.workspace(["fa18c"])
        d = w._settings
        original = copy.deepcopy(d._meta)
        row = next(i for i, card in enumerate(d._cards)
                   if card._ctrl["id"] != original["controls"][i]["id"] and not card.locked)
        d._cards[row].ensure_editor()
        d._cards[row].chk.click()
        self.assertEqual(d.change_count(), 1)
        d.discard_changes()
        self.assertEqual(d._meta, original)
        controls = sorted(d._meta["controls"], key=lambda c: c["label"].casefold())
        for card, ctrl in zip(d._cards, controls):
            self.assertIs(card._ctrl, ctrl)

    def test_groups_cover_all_profiles_and_preserve_selection(self):
        w, scripts = self.workspace()
        d = w._settings
        selected = w._selected_keys()
        d.groups_toggle.setChecked(True)
        for key in KEYS:
            w._choose_aircraft(key)
            controls = profile(key)["controls"]
            self.assertEqual(d.filter.currentText(), "All Controls (A-Z)")
            expected = [c["id"] for c in sorted(controls, key=lambda c: c["label"].casefold())]
            self.assertEqual([c["id"] for c in d._meta["controls"]], [c["id"] for c in controls])
            self.assertEqual([c._ctrl["id"] for c in d._cards if not c.isHidden()], expected)
            seen = []
            for name, button in d.groups.buttons.items():
                if name:
                    button.click()
                    visible = [c for c in d._cards if not c.isHidden()]
                    self.assertTrue(visible, (key, name))
                    self.assertTrue(all(c.group == name for c in visible))
                    seen.extend(c._ctrl["id"] for c in visible)
            self.assertCountEqual(seen, expected)
            self.assertFalse(d._dirty)
            self.app.processEvents()
        self.assertEqual(control_group("Flight Recorder"), "Avionics")
        self.assertEqual(control_group("Flight Instruments Lights"), "Lighting")
        self.assertEqual(w._selected_keys(), selected)
        self.assertFalse((scripts / "Export.lua").exists())

    def test_power_button_rechecks_hook_and_handles_errors(self):
        w, scripts = self.workspace(["fa18c"])
        power = w._header.power_button
        export = scripts / "Export.lua"
        power.click()
        active = export.read_bytes()
        with patch.object(gui, "update_export", side_effect=PermissionError("locked")), patch.object(w, "_err"):
            power.click()
            self.assertEqual(power.text(), "Deactivate")
            self.assertEqual(export.read_bytes(), active)
        export.write_bytes(b"-- outside change")
        power.click()
        self.assertEqual(power.text(), "Activate")
        self.assertEqual(export.read_bytes(), b"-- outside change")
        export.write_bytes(gui.CR_BLOCK_START.encode())
        power.click()
        self.assertFalse(power.isEnabled())
        self.assertEqual(power.text(), "Unknown")
        self.assertEqual(export.read_bytes(), gui.CR_BLOCK_START.encode())

    def test_joint_save_rolls_back_and_keeps_edits(self):
        w, scripts = self.workspace()
        w._choose_aircraft("ah64d")
        w._settings._cards[0].chk.click()
        w._rows[1].check.click()
        files = [scripts / p for p in ("DSR/ah64d.json", "DSR/ah64d.lua", gui.CONFIG)]
        before = [f.read_bytes() for f in files]
        with patch.object(w, "_err"), patch.object(gui, "save_config", side_effect=OSError("full")):
            self.assertFalse(w._do_apply())
        self.assertEqual(before, [f.read_bytes() for f in files])
        self.assertFalse((scripts / "Export.lua").exists())
        self.assertTrue(w._settings._dirty)
        self.assertTrue(w._do_apply())
        self.assertFalse(w._settings._dirty)

    def test_click_and_drag_probability_with_shared_pool(self):
        w, scripts = self.workspace()
        w._choose_aircraft("f4e")
        d = w._settings
        d.search.setText("navigation mode")
        QTest.qWait(40)
        card = next(c for c in d._cards if not c.isHidden())
        self.assertNotIn("Probability", [label.text() for label in card.findChildren(QLabel)])
        a, b, c, pool = card._pos_rows
        bar = a.bar
        self.assertFalse(pool.bar.isEnabled())
        QTest.mouseClick(pool.bar, Qt.LeftButton)
        QTest.mouseClick(bar, Qt.RightButton)
        self.assertFalse(d._dirty)
        mid = QPoint(bar.width() // 2, bar.height() // 2)
        QTest.mousePress(bar, Qt.LeftButton, pos=mid)
        self.assertEqual((a.get_weight(), pool.get_weight()), (50, 44))
        end = QPoint(bar.width() + 30, mid.y())
        self.app.sendEvent(bar, QMouseEvent(QEvent.MouseMove, end, bar.mapToGlobal(end),
                                           Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        self.assertEqual((bar.value(), pool.get_weight()), (94, 0))
        QTest.mouseRelease(bar, Qt.LeftButton, pos=end)
        self.assertFalse(b._btn_up.isEnabled())
        QTest.mouseClick(b.bar, Qt.LeftButton, pos=b.bar.rect().center())
        self.assertEqual(b.get_weight(), 4)
        QTest.mouseClick(bar, Qt.LeftButton, pos=QPoint(0, mid.y()))
        self.assertEqual(pool.bar.value(), 94)
        QTest.keyClick(bar, Qt.Key_Right)
        self.assertEqual((bar.value(), pool.get_weight()), (1, 93))
        self.assertEqual(sum(r.get_weight() for r in card._pos_rows), 100)
        self.assertTrue(w._do_apply())
        saved = gui.read_profile(scripts / "DSR/f4e.json")
        self.assertEqual(next(c for c in saved["controls"] if c["id"] == card._ctrl["id"]),
                         card._ctrl)

    def test_lazy_profiles_and_theme_keep_pending_edits(self):
        w, scripts = self.workspace(["fa18c"])
        d = w._settings
        self.assertLess(sum(c.built for c in d._cards), len(d._cards))
        first = next(c for c in d._cards if c.built and not c.locked)
        first.chk.click()
        value = first.chk.isChecked()
        bar = d.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        QTest.qWait(60)
        self.assertTrue(d._cards[-1].built)
        self.assertEqual(w.theme_picker.count(), len(gui.THEMES))
        self.assertIn("Flight Deck", gui.THEMES)
        self.assertNotIn("Soft", gui.THEMES)
        self.assertGreaterEqual(sum(t.light for t in gui.THEMES.values()), 2)
        for name in gui.THEMES:
            w.theme_picker.setCurrentText(name)
            self.app.processEvents()
            self.assertEqual(w.theme, gui.THEMES[name])
            self.assertTrue(d._dirty)
            self.assertEqual(first.chk.isChecked(), value)
        self.assertEqual(w._preferences.value("theme"), "Mint")
        bar.setValue(0)
        self.assertTrue(w._do_apply())
        self.assertEqual(gui.read_profile(scripts / "DSR" / (d._key + ".json"))["controls"],
                         d._meta["controls"])

    def test_classic_default_and_retired_theme_fallback(self):
        self.assertNotIn("Classic+", gui.THEMES)
        prefs = gui.appearance_preferences()
        prefs.setValue("theme", "Classic+")
        w, _ = self.workspace(["fa18c"])
        self.assertEqual(w.theme_picker.currentText(), "Classic")
        self.assertEqual(w.background_percent, 100)
        self.assertEqual(w.opacity_slider.value(), 100)
        self.assertEqual(w.appearance.restore.text(), "Restore Classic · 100%")
        self.assertFalse(w.appearance.reset.isEnabled())
        original = w.grab().toImage()
        w.opacity_slider.setValue(0)
        self.assertNotEqual(w.grab().toImage(), original)
        w.appearance.reset.click()
        self.assertEqual(w.grab().toImage(), original)

    def test_settings_gear_and_status_in_all_themes(self):
        with patch.object(gui.QApplication.desktop(), "availableGeometry",
                          return_value=QRect(0, 0, 960, 720)):
            w, _ = self.workspace(["f5e"])
        gear = w._header.settings_button
        label = w._activation
        self.assertFalse(label.icon.pixmap(32, 32).isNull())
        for name, theme in gui.THEMES.items():
            w.theme_picker.setCurrentText(name)
            self.app.processEvents()
            with patch.object(gui, "draw_toolbar_icon", wraps=gui.draw_toolbar_icon) as draw:
                gear.grab()
                self.assertEqual(draw.call_args.args[1:], ("settings", "#ffffff"), name)
            for state in ("inactive", "active", "paused", "unknown"):
                label.set_status(state, theme)
                label.ensurePolished()
                self.assertEqual(label.text(), "DSR " + state)
                self.assertEqual(label.font().pixelSize(), 20, name)
                self.assertTrue(label.font().bold(), name)
                self.assertLessEqual(label.fontMetrics().horizontalAdvance(label.text()) + label.indent(),
                                     label.contentsRect().width(), name)

    def test_apply_colors_follow_profile_and_selection_edits(self):
        w, _ = self.workspace(["fa18c"])
        button = w._btn_apply

        def fill():
            image = button.grab().toImage()
            return image.pixelColor(image.width() // 2, round(7 * image.devicePixelRatio())).name()

        self.assertEqual(fill(), "#eeefeb")
        w._settings._cards[0].chk.click()
        self.assertEqual(fill(), "#ffcf48")
        for name, theme in gui.THEMES.items():
            w.theme_picker.setCurrentText(name)
            self.assertEqual(fill(), "#ffcf48" if name == "Classic" else theme.accent, name)
        w._btn_discard.click()
        for name, theme in gui.THEMES.items():
            w.theme_picker.setCurrentText(name)
            self.assertEqual(fill(), "#eeefeb" if name == "Classic" else theme.field, name)
        w.theme_picker.setCurrentText("Classic")
        w._rows[1].check.click()
        self.assertEqual(fill(), "#ffcf48")
        w._rows[1].check.click()
        self.assertEqual(fill(), "#eeefeb")
        w._rows[1].check.click()
        with patch.object(gui, "update_export", side_effect=OSError("test")), patch.object(w, "_err"):
            self.assertFalse(w._do_apply())
        self.assertEqual(fill(), "#ffcf48")
        self.assertTrue(w._do_apply())
        self.assertEqual(fill(), "#eeefeb")
        w._header.power_button.click()
        self.assertFalse(button.isEnabled())
        self.assertEqual(fill(), w.theme.track)

    def test_restore_classic_keeps_other_opacities_and_edits(self):
        w, _ = self.workspace(["fa18c"])
        restore = w.appearance.restore
        self.assertFalse(restore.isEnabled())
        w.opacity_slider.setValue(83)
        w.theme_picker.setCurrentText("Ocean")
        w.opacity_slider.setValue(34)
        self.assertFalse(w._btn_discard.isEnabled())
        w._settings._cards[0].chk.click()
        restore.click()
        self.assertEqual(w.theme_picker.currentText(), "Classic")
        self.assertEqual(w.opacity_slider.value(), 100)
        self.assertFalse(restore.isEnabled())
        self.assertFalse(w._preferences.contains("background/Classic"))
        self.assertTrue(w._settings._dirty)
        self.assertTrue(w._btn_apply.property("pending"))
        w.theme_picker.setCurrentText("Ocean")
        self.assertEqual(w.opacity_slider.value(), 34)

    def test_background_reaches_aircraft_groups_cards_and_footer_in_every_theme(self):
        w, _ = self.workspace(["fa18c"])
        panel = w._settings
        panel.groups_toggle.setChecked(True)
        slider = w.opacity_slider
        self.app.processEvents()

        def sample(widget):
            # Capture the whole window so transparent panels include the photo.
            region = QRect(widget.mapTo(w, QPoint()), widget.size())
            return w.grab(region).toImage()

        areas = (w.aircraft_scroll.viewport(), panel.groups.viewport(), panel._cards[0], w._bottom)
        for name, theme in gui.THEMES.items():
            w.theme_picker.setCurrentText(name)
            self.app.processEvents()
            expected = {"Classic": 100, "Flight Deck": 100, "Olive": 60,
                        "Olive Classic": 70, "Olive Flight Deck": 60}.get(name, 50)
            self.assertEqual(slider.value(), expected, name)
            self.assertFalse(w.appearance.reset.isEnabled())
            slider.setValue(0)
            self.app.processEvents()
            plain = [sample(area) for area in areas]
            apply = w._btn_apply.grab().toImage()
            slider.setValue(100)
            self.app.processEvents()
            for area, before in zip(areas, plain):
                self.assertFalse(before.isNull())
                self.assertNotEqual(sample(area), before, (name, area))
            self.assertEqual(w._btn_apply.grab().toImage(), apply, name)
            self.assertFalse(panel._dirty)
            w.appearance.reset.click()
            self.assertEqual(slider.value(), expected, name)

    def test_cockpit_panel_covers_window_and_stays_fixed_across_groups(self):
        w, _ = self.workspace(["fa18c"])
        w.theme_picker.setCurrentText("Classic")
        source = w._panel_source
        self.assertFalse(source.isNull())
        for width, height in ((1210, 828), (930, 720)):
            w.setFixedSize(width, height)
            self.app.processEvents()
            w.grab()
            panel = w._panel_scaled
            target = w.size() * w.devicePixelRatioF()
            self.assertGreaterEqual(panel.width(), target.width())
            self.assertGreaterEqual(panel.height(), target.height())
            self.assertAlmostEqual(panel.width(), panel.height() * source.width() / source.height(), delta=2)
            key = panel.cacheKey()
            w._settings.groups_toggle.click()
            w.opacity_slider.setValue(72)
            self.app.processEvents()
            w.grab()
            self.assertEqual(w._panel_scaled.cacheKey(), key)

    def test_background_per_theme_reopen_reset_and_pending_edits(self):
        w, scripts = self.workspace(["fa18c"])
        w._header.settings_button.click()
        w.theme_picker.setCurrentText("Flight Deck")
        slider = w.opacity_slider
        QTest.mouseClick(slider, Qt.LeftButton, pos=slider.rect().center())
        self.assertAlmostEqual(slider.value(), 50, delta=1)
        QTest.keyClick(slider, Qt.Key_Right)
        deck = slider.value()
        self.assertEqual(w.appearance.value.text(), f"{deck}%")
        w._settings._cards[0].chk.click()
        w.theme_picker.setCurrentText("Classic")
        slider.setValue(83)
        self.assertTrue(w._settings._dirty)
        self.assertEqual(w._selected_keys(), {"fa18c"})
        w.hide()
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            other = gui.MainWindow()
        self.addCleanup(other.hide)
        self.assertEqual(other.opacity_slider.value(), 83)
        other.appearance.reset.click()
        self.assertEqual(other.opacity_slider.value(), 100)
        other.theme_picker.setCurrentText("Flight Deck")
        self.assertEqual(other.opacity_slider.value(), deck)
        other.appearance.reset.click()
        self.assertEqual(other.opacity_slider.value(), 100)
        self.assertFalse(other._preferences.contains("background/Flight Deck"))
        other._preferences.setValue("background/Olive", "bad")
        other.theme_picker.setCurrentText("Olive")
        self.assertEqual(other.opacity_slider.value(), gui.THEMES["Olive"].opacity_percent)

    def test_olive_variants_share_palette_and_remember_independent_opacity(self):
        w, scripts = self.workspace(["fa18c"])
        picker = w.theme_picker
        w._header.settings_button.click()
        base = gui.THEMES["Olive"]
        self.assertEqual(base.family, "Bahnschrift")
        choices = [("Olive", "Olive", 35), ("Olive Classic", "Classic", 45),
                   ("Olive Flight Deck", "Flight Deck", 70)]
        for name, source, percent in choices:
            picker.showPopup()
            self.app.processEvents()
            index = picker.model().index(picker.findText(name), 0)
            self.assertTrue(index.isValid())
            picker.menu.scrollTo(index)
            QTest.mouseClick(picker.menu.viewport(), Qt.LeftButton,
                             pos=picker.menu.visualRect(index).center())
            self.app.processEvents()
            self.assertEqual(picker.currentText(), name)
            default = 70 if name == "Olive Classic" else 60
            self.assertEqual(w.theme, base._replace(family=gui.THEMES[source].family, opacity_percent=default))
            self.assertEqual(w.opacity_slider.value(), default)
            opt = QStyleOptionComboBox()
            picker.initStyleOption(opt)
            field = picker.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, picker)
            self.assertGreaterEqual(field.width(), picker.fontMetrics().horizontalAdvance(name), name)
            w.opacity_slider.setValue(percent)
        w.hide()
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
            reopened = gui.MainWindow()
        self.addCleanup(reopened.hide)
        self.assertEqual(reopened.theme_picker.currentText(), "Olive Flight Deck")
        for name, _, percent in choices:
            reopened.theme_picker.setCurrentText(name)
            self.assertEqual(reopened.opacity_slider.value(), percent)

    def test_theme_fonts_apply_to_open_and_new_controls(self):
        w, _ = self.workspace(["fa18c"])
        self.assertEqual(gui.DEFAULT_THEME, "Classic")
        self.assertEqual(w.theme_picker.currentText(), gui.DEFAULT_THEME)
        families = [t.family for name, t in gui.THEMES.items() if name not in ("Olive Classic", "Olive Flight Deck")]
        self.assertEqual(len(set(families)), len(families))
        d = w._settings
        for i, (name, theme) in enumerate(gui.THEMES.items()):
            w.theme_picker.setCurrentText(name)
            self.app.processEvents()
            self.assertEqual(w.theme_picker.itemData(i, Qt.FontRole).family(), theme.family)
            opt = QStyleOptionComboBox()
            d.filter.initStyleOption(opt)
            field = d.filter.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, d.filter)
            self.assertGreaterEqual(field.width(), d.filter.fontMetrics().horizontalAdvance(d.filter.itemText(0)), name)
            for widget in (w._rows[0].lbl, w.aircraft_caption, w._header.power_button,
                           w._btn_apply, d.search, d.title, d.groups.heading.title,
                           d._cards[0].findChild(QLabel, "controlName")):
                self.assertEqual(widget.font().family(), theme.family, (name, widget))
            w._choose_aircraft("f4e" if d._key == "fa18c" else "fa18c")
            self.app.processEvents()
            label = d._cards[0].findChild(QLabel, "controlName")
            self.assertEqual(label.font().family(), theme.family)
            self.assertFalse(d._dirty)

    def test_flight_deck_typography_and_colors_are_local_to_theme(self):
        w, _ = self.workspace(["fa18c"])
        d = w._settings
        d.groups_toggle.setChecked(True)
        w.theme_picker.setCurrentText("Flight Deck")
        QTest.qWait(60)
        self.assertEqual((w.theme.background, w.theme.card, w.theme.text),
                         ("#000000", "#111111", "#ffffff"))
        for section in (w.aircraft_heading, d.titles, d.groups.heading):
            self.assertGreaterEqual(section.title.font().weight(), gui.QFont.Bold)
            self.assertEqual(section.count.font().capitalization(), gui.QFont.AllUppercase)
            self.assertGreater(section.count.y(), section.title.y())
            self.assertGreater(section.icon_size, 0)
        self.assertEqual(w._btn_apply.font().capitalization(), gui.QFont.AllUppercase)
        self.assertEqual(w.aircraft_search.palette().color(QPalette.PlaceholderText).name(),
                         w.theme.secondary)
        w.theme_picker.setCurrentText("Olive")
        self.app.processEvents()
        self.assertFalse(d.groups.heading.count.isVisible())
        self.assertEqual(d.titles.icon_size, 0)
        self.assertEqual(d.count.font().capitalization(), gui.QFont.MixedCase)
        self.assertEqual(w._btn_apply.font().capitalization(), gui.QFont.MixedCase)
        self.assertFalse(d._dirty)

    def test_c130_short_label_keeps_dcs_identifier(self):
        w, _ = self.workspace()
        w.aircraft_search.setText("C-130J-30")
        row, = [r for r in w._rows if not r.isHidden()]
        self.assertEqual(row.lbl.text(), "C-130J")
        row.click()
        self.assertEqual(w._settings.title.text().split(" · ")[0], "C-130J")
        self.assertEqual(w._settings._meta["aircraft"], "C-130J-30")
        self.assertIn('CR.register("C-130J-30"', generate_lua(w._settings._meta))

    def test_notice_once_on_first_run_and_again_on_reinstall(self):
        scripts = Path(os.environ["USERPROFILE"]) / "Scripts"
        scripts.mkdir()
        with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]), \
                patch.object(gui.MainWindow, "_info"), \
                patch.object(gui.MainWindow, "_err", side_effect=AssertionError):
            dialog = gui.StartupNotice()
            gui.QTimer.singleShot(0, lambda: (dialog.confirm.click(), dialog.proceed.click()))
            with patch.object(gui, "StartupNotice", return_value=dialog) as notice:
                first = gui.open_main_window()
                self.addCleanup(first.hide)
                first._do_install()
                notice.assert_called_once()
            first.close()
            with patch.object(gui, "StartupNotice", side_effect=AssertionError):
                normal = gui.open_main_window()
                self.addCleanup(normal.hide)
                self.assertIn(gui.ED_NOTICE, normal.status_lbl.text())
                self.assertIn("Pathe", normal.status_lbl.text())
                self.assertIn(gui.PROJECT_CONTACT, normal.status_lbl.text())
                self.assertIn(gui.PROJECT_CONTACT, normal.status_lbl.toolTip())
                self.assertTrue(normal._notice_timer.isActive())
                normal.show()
                self.app.processEvents()
                self.assertIn(gui.ED_NOTICE, normal.status_lbl.text())
                self.assertIn(gui.PROJECT_CONTACT, normal.status_lbl.toolTip())
                normal._rows[0].check.click()
                self.assertEqual(normal.status_lbl.text(), "1 unsaved change")
                self.assertFalse(normal._notice_timer.isActive())
                normal._fit_attribution()
                self.assertEqual(normal.status_lbl.text(), "1 unsaved change")
                normal._rows[0].check.click()
                normal._do_update()
                normal._do_uninstall()
                fresh = gui.open_main_window()
                self.addCleanup(fresh.hide)
            self.assertIsNone(fresh._settings)
            cancel = gui.StartupNotice(fresh)
            leave = next(b for b in cancel.findChildren(gui.QPushButton) if b.text() == "Cancel")
            gui.QTimer.singleShot(0, leave.click)
            with patch.object(gui, "StartupNotice", return_value=cancel), patch.object(gui, "copy_lua_files") as write:
                fresh._do_install()
                write.assert_not_called()
            self.assertFalse(gui.is_installed(scripts))
            accept = gui.StartupNotice(fresh)
            self.assertFalse(accept.confirm.isChecked())
            gui.QTimer.singleShot(0, lambda: (accept.confirm.click(), accept.proceed.click()))
            with patch.object(gui, "StartupNotice", return_value=accept):
                fresh._do_install()
            self.assertTrue(gui.is_installed(scripts))

    def test_first_paint_on_reopen_update_and_reinstall(self):
        desktop = patch.object(gui.QApplication.desktop(), "availableGeometry",
                               return_value=QRect(0, 0, 2560, 1440))
        desktop.start()
        self.addCleanup(desktop.stop)
        w, scripts = self.workspace(["fa18c"])
        self.assertTrue(w._settings.groups_toggle.isChecked())
        self.assertTrue(w._settings.groups.isVisible())
        w._settings.groups_toggle.click()
        self.assertFalse(w._settings.groups.isVisible())
        w.theme_picker.setCurrentText("Mint")
        w.hide()

        def open_window():
            with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
                window = gui.MainWindow()
            self.addCleanup(window.hide)
            window.show()
            self.app.processEvents()
            return window

        def check_palette(window, name):
            self.app.processEvents()
            panel = window._settings
            theme = gui.THEMES[name]
            self.assertEqual(window.theme_picker.currentText(), name)
            if not panel._key:
                window._choose_aircraft("fa18c")
                self.app.processEvents()
            # Check rendered pixels, not just the requested stylesheet.
            pic = panel._cards[0].grab().toImage()
            color = pic.pixelColor(pic.width() // 2, round(8 * pic.devicePixelRatio()))
            # Match Qt's premultiplied rounding for translucent cards.
            swatch = QImage(1, 1, pic.format())
            swatch.fill(theme.panel_color(window.background_percent))
            self.assertEqual(color, swatch.pixelColor(0, 0))
            hint = panel.search.palette().color(QPalette.PlaceholderText)
            self.assertEqual(hint.name(), theme.secondary)
            self.assertEqual(panel.scroll.verticalScrollBar().width(), 8)
            label = panel._cards[0].findChild(QLabel, "controlName")
            # The title wraps on narrow screens. Every line must still fit.
            bounds = label.fontMetrics().boundingRect(label.rect(), Qt.TextWordWrap, label.text())
            self.assertGreaterEqual(label.width(), bounds.width())
            self.assertGreaterEqual(label.height(), bounds.height())

        reopened = open_window()
        check_palette(reopened, "Mint")
        self.assertFalse(reopened._settings.groups.isVisible())
        reopened._do_update()
        check_palette(reopened, "Mint")
        self.assertFalse(reopened._settings.groups.isVisible())
        with patch.object(reopened, "_info"), patch.object(reopened, "_err") as error:
            reopened._do_uninstall()
            error.assert_not_called()
        installer = open_window()
        self.assertIsNone(installer._settings)
        with patch.object(gui, "acknowledge_notice", return_value=True):
            installer._do_install()
        self.app.processEvents()
        self.assertFalse(installer._selected_keys())
        self.assertIsNone(installer._settings._key)
        self.assertTrue(installer._settings.groups.isVisible())
        check_palette(installer, "Classic")
        self.assertEqual(installer.opacity_slider.value(), 100)
        self.assertTrue(installer._settings.groups.isVisible())
        installer.hide()
        fresh = open_window()
        check_palette(fresh, "Classic")
        self.assertEqual(fresh.opacity_slider.value(), 100)
        self.assertTrue(fresh._settings.groups_toggle.isChecked())
        self.assertTrue(fresh._settings.groups.isVisible())

    def test_theme_swatches_keep_accent_in_menu_and_field(self):
        w, _ = self.workspace()
        w._header.settings_button.click()
        picker = w.theme_picker
        menu = picker.menu
        for i, (name, theme) in enumerate(gui.THEMES.items()):
            picker.setCurrentIndex(i)
            picker.showPopup()
            self.app.processEvents()
            index = picker.model().index(i, 0)
            rect = menu.visualRect(index)
            self.assertEqual(menu.currentIndex(), index)
            for widget, x, y in ((menu.viewport(), rect.left() + 14, rect.center().y()),
                                 (picker, 18, picker.height() // 2)):
                image = widget.grab().toImage()
                scale = image.devicePixelRatioF()
                color = image.pixelColor(round(x * scale), round(y * scale))
                self.assertEqual(color.name(), theme.accent, name)
            picker.hidePopup()

    def test_inline_theme_menu_and_notifications(self):
        w, _ = self.workspace()
        picker = w.theme_picker
        self.assertEqual(picker.currentText(), "Classic")
        self.assertNotIn("Sand", gui.THEMES)
        self.assertFalse(picker.menu.isWindow())
        w._rows[0].check.click()
        w._header.settings_button.click()
        for opened in (True, False):
            QTest.mouseClick(picker, Qt.LeftButton, pos=picker.rect().center())
            self.assertEqual(picker.menu.isVisible(), opened)
        for _ in range(3):
            QTest.mouseClick(picker, Qt.LeftButton, pos=picker.rect().center())
            self.assertTrue(picker.menu.isVisible())
            QTest.keyClick(picker.menu, Qt.Key_Down)
            QTest.keyClick(picker.menu, Qt.Key_Escape)
            self.assertFalse(picker.menu.isVisible())
            self.assertEqual(picker.currentText(), "Classic")
        picker.showPopup()
        QTest.keyClick(picker.menu, Qt.Key_End)
        QTest.keyClick(picker.menu, Qt.Key_Return)
        self.assertEqual(picker.currentText(), "Mint")
        self.assertFalse(picker.menu.isVisible())
        picker.showPopup()
        QTest.mouseClick(w.aircraft_search, Qt.LeftButton)
        self.assertFalse(picker.menu.isVisible())
        self.assertFalse(w.appearance.isVisible())
        w._notify("Export complete", detail="Backup location")
        self.assertEqual(w.status_lbl.toolTip(), "Backup location")
        picker.setCurrentText("Classic")
        self.assertTrue(w._notice_timer.isActive())
        self.assertEqual(w.status_lbl.text(), "Export complete")
        expired = QSignalSpy(w._notice_timer.timeout)
        w._notice_timer.start(1)
        self.assertTrue(expired.wait(1000))
        self.assertEqual(w.status_lbl.text(), "1 unsaved change")

    def test_confirm_and_unsaved_dialog_safe_defaults(self):
        w, _ = self.workspace()
        for name in ("Olive", "Mint"):
            w.theme_picker.setCurrentText(name)
            for choices in (gui.Prompt.SAVE, gui.Prompt.CONFIRM):
                for key in (Qt.Key_Return, Qt.Key_Escape):
                    box = gui.Prompt(w._settings, "Unsaved changes", "Continue?", choices)
                    self.assertIn(w.theme.surface, box.styleSheet())
                    gui.QTimer.singleShot(10, lambda: QTest.keyClick(box, key))
                    self.assertEqual(box.exec_(), choices[-1] if key == Qt.Key_Return else 0)

    def test_settings_overlay_escape_mouse_and_dismissal(self):
        w, _ = self.workspace(["fa18c"])
        gear, panel = w._header.settings_button, w.appearance
        picker = w.theme_picker
        self.assertFalse(panel.isWindow())
        self.assertFalse(panel.isVisible())
        self.assertTrue(panel.isAncestorOf(picker))
        self.assertTrue(panel.isAncestorOf(w.opacity_slider))
        w._settings._cards[0].chk.click()
        active = w._settings._key
        QTest.mouseClick(gear, Qt.LeftButton)
        self.assertTrue(panel.isVisible())
        self.assertTrue(gear.isChecked())
        picker.showPopup()
        self.app.processEvents()
        index = picker.model().index(picker.findText("Olive"), 0)
        QTest.mouseClick(picker.menu.viewport(), Qt.LeftButton, pos=picker.menu.visualRect(index).center())
        self.assertEqual(picker.currentText(), "Olive")
        self.assertFalse(picker.menu.isVisible())
        self.assertTrue(panel.isVisible())
        QTest.keyClick(picker, Qt.Key_Tab)
        self.assertTrue(w.opacity_slider.hasFocus())
        QTest.keyClick(w.opacity_slider, Qt.Key_Tab)
        self.assertTrue(panel.restore.hasFocus())
        QTest.keyClick(panel.restore, Qt.Key_Tab)
        self.assertTrue(panel.close_button.hasFocus())
        QTest.keyClick(panel.close_button, Qt.Key_Tab)
        self.assertTrue(picker.hasFocus())
        picker.showPopup()
        QTest.keyClick(picker.menu, Qt.Key_Escape)
        self.assertFalse(picker.menu.isVisible())
        self.assertTrue(panel.isVisible())
        QTest.keyClick(picker, Qt.Key_Escape)
        self.assertFalse(panel.isVisible())
        for target in (panel.close_button, gear, w.aircraft_search):
            QTest.mouseClick(gear, Qt.LeftButton)
            self.assertTrue(panel.isVisible())
            QTest.mouseClick(target, Qt.LeftButton)
            self.assertFalse(panel.isVisible())
            self.assertFalse(gear.isChecked())
        self.assertTrue(w.isVisible())
        self.assertTrue(w._settings._dirty)
        self.assertEqual(w._settings._key, active)

    def test_settings_panel_and_footer_fit_workspace(self):
        w, _ = self.workspace()
        for width, height in ((800, 500), (1080, 720), (1210, 828)):
            with patch.object(gui.QApplication.desktop(), "availableGeometry",
                              return_value=QRect(0, 0, width, height)):
                w._show_main_screen()
            self.app.processEvents()
            panel = w.appearance
            w._header.settings_button.click()
            for name in gui.THEMES:
                w.theme_picker.setCurrentText(name)
                self.app.processEvents()
                for button in (w._btn_discard, w._btn_apply):
                    label = button.text().replace("&&", "&")
                    metrics = button.fontMetrics()
                    self.assertGreaterEqual(button.width(), metrics.horizontalAdvance(label) + 16, name)
                    self.assertGreaterEqual(button.height(), metrics.height() + 10, name)
                w.theme_picker.showPopup()
                self.app.processEvents()
                self.assertTrue(panel.parentWidget().rect().contains(panel.geometry()))
                self.assertTrue(panel.parentWidget().rect().contains(w.theme_picker.menu.geometry()))
                self.assertGreater(w.theme_picker.menu.height(), 50)
                for label in panel.findChildren(QLabel):
                    self.assertGreaterEqual(label.width(), label.fontMetrics().horizontalAdvance(label.text()), name)
                w.theme_picker.hidePopup()
            panel.dismiss()

    def test_footer_and_theme_fallback(self):
        base = gui.QStandardPaths.writableLocation(gui.QStandardPaths.GenericDataLocation)
        settings = gui.QSettings(str(Path(base) / "DSR/appearance.ini"), gui.QSettings.IniFormat)
        settings.setValue("theme", "Soft")
        settings.sync()
        w, _ = self.workspace()
        self.assertEqual(w.theme_picker.currentText(), "Classic")
        self.assertEqual(w._footer_divider.mapTo(w, QPoint()).x(), w._divider.mapTo(w, QPoint()).x())
        self.assertFalse(any("probability" in label.text() for label in w._bottom.findChildren(QLabel)))
        w._rows[0].check.click()
        for name in ("Olive", "Porcelain", "Mint"):
            w.theme_picker.setCurrentText(name)
            self.app.processEvents()
            self.assertEqual(w.status_lbl.text(), "1 unsaved change")
            self.assertFalse(w._bottom.isAncestorOf(w.theme_picker))
            self.assertFalse(w._bottom.isAncestorOf(w.opacity_slider))
            self.assertLess(w._activation.mapTo(w, QPoint()).x() + w._activation.width(),
                            w.status_lbl.mapTo(w, QPoint()).x())
            image = w._btn_apply.grab().toImage()
            x = image.width() // 2
            y = round(3 * image.devicePixelRatio())
            self.assertLess(image.pixelColor(x, y).lightness(), image.pixelColor(x, 3 * y).lightness())
        w._rows[0].check.click()
        self.assertFalse(w.status_lbl.text())

    def test_export_discard_restores_visible_profile_and_keeps_selection(self):
        w, scripts = self.workspace()
        w._choose_aircraft("ah64d")
        d = w._settings
        first = d._cards[0].chk.isChecked()
        d._cards[0].chk.click()
        w._rows[0].check.click()
        selected = w._selected_keys()
        with patch.object(gui.Prompt, "exec_", return_value=gui.QMessageBox.Discard), \
                patch.object(gui.QFileDialog, "getExistingDirectory", return_value=str(scripts.parent)), \
                patch.object(w, "_info"), patch.object(w, "_err") as error:
            w._do_export_settings()
        error.assert_not_called()
        self.assertFalse(d._dirty)
        self.assertEqual(d._cards[0].chk.isChecked(), first)
        self.assertEqual(w._selected_keys(), selected)
        self.assertNotEqual(w._saved_keys, selected)
        self.assertEqual(next(scripts.parent.glob("DSR_Backup_*/ah64d.json")).read_bytes(),
                         (scripts / "DSR/ah64d.json").read_bytes())

    def test_frame_tracks_the_combined_window(self):
        w, _ = self.workspace()
        w.activateWindow()
        self.app.processEvents()
        for name, edge in (("Classic", "#78ae80"), ("Flight Deck", "#ffffff")):
            w.theme_picker.setCurrentText(name)
            image = w.grab().toImage()
            for x, y in ((0, 25), (25, 0), (image.width()-1, 25), (25, image.height()-1)):
                self.assertEqual(image.pixelColor(x, y).name(), "#050606")
            inset = round(2 * image.devicePixelRatioF())
            for x, y in ((inset, 25), (25, inset), (image.width()-1-inset, 25), (25, image.height()-1-inset)):
                self.assertEqual(image.pixelColor(x, y).name(), edge)
        self.assertLessEqual(w.minimumSizeHint().width(), w.width())
        self.assertLessEqual(w.minimumSizeHint().height(), w.height())

    def test_control_heading_toggles_only_on_left_click(self):
        ctrl = next(c for c in profile("f4e")["controls"] if c["id"] == "select_navigation_mode")
        changed = Mock()
        card = ControlCard(ctrl, changed)
        card.show()
        self.addCleanup(card.hide)
        label = card.findChild(QLabel)
        self.assertEqual(label.text(), card.chk.accessibleName())
        self.assertIn("Command", label.toolTip())
        QTest.mouseClick(label, Qt.RightButton)
        changed.assert_not_called()
        QTest.mouseClick(label, Qt.LeftButton)
        self.assertFalse(ctrl["enabled"])
        self.assertFalse(card._pos_rows[0].isEnabled())
        QTest.mouseClick(card.chk, Qt.LeftButton)
        self.assertTrue(ctrl["enabled"])
        self.assertTrue(card._pos_rows[0].isEnabled())
        self.assertEqual(changed.call_count, 2)

    def test_locks_and_bottom_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts = Path(tmp) / "Scripts"
            gui.copy_lua_files(scripts)
            with patch.object(gui, "find_dcs_scripts_dirs", return_value=[str(scripts)]):
                w = gui.MainWindow()
            self.assertEqual(Path(w.scripts_dir), scripts)
            w.show()
            d = w._settings
            d.load_aircraft("mig21bis")
            self.app.processEvents()
            cards = {c._ctrl["id"]: c for c in d._cards}
            for key in ("can_emr_rel", "em_gear_rel", "hrns_sep"):
                card = cards[key]
                card.ensure_editor()
                self.assertFalse(card.chk.isEnabled())
                self.assertFalse(hasattr(card, "knob"))
                self.assertFalse(card._pos_rows)
                card.chk.click()
                QTest.mouseClick(card.findChild(QLabel), Qt.LeftButton)
                self.assertFalse(card._ctrl["enabled"])
            self.assertFalse({"KNOB", "SWITCH"} & {l.text() for l in d.findChildren(QLabel)})
            for area in (w.aircraft_scroll, d.scroll):
                bar = area.verticalScrollBar()
                self.assertEqual(bar.width(), 8)
                self.assertEqual(bar.mapTo(area, QPoint()).x() + bar.width(), area.width())
            for target in (w._bottom, w._header):
                start = w.pos()
                pos = QPoint(6, 6)
                delta = QPoint(12, 7)
                QTest.mousePress(target, Qt.LeftButton, pos=pos)
                self.app.sendEvent(target, QMouseEvent(QEvent.MouseMove, pos + delta,
                                   target.mapToGlobal(pos + delta), Qt.NoButton,
                                   Qt.LeftButton, Qt.NoModifier))
                QTest.mouseRelease(target, Qt.LeftButton, pos=pos)
                self.assertEqual(w.pos(), start + delta)
            for key, cid in [("a10cii", "master_arm"), ("uh1h", "cb_ext_stores_jettison_n_f")]:
                d.load_aircraft(key)
                control = next(card for card in d._cards if card._ctrl["id"] == cid)
                control.ensure_editor()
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
            d = SettingsPanel("ah64d", str(scripts))
            card = adf_volume_card(d)
            self.assertFalse(card.knob.dial.isEnabled())
            card.knob.fixed.click()
            card.knob.dial.setValue(67)
            card.chk.click()
            self.assertFalse(card.knob.isEnabled())
            card.chk.click()
            d._save_impl()
            gui.copy_lua_files(scripts)
            d.load_aircraft("ah64d")
            card = adf_volume_card(d)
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
            with patch.object(w, "_choose_aircraft") as configure:
                row.click()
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
                w = gui.MainWindow(notice_accepted_now=True)
            self.assertEqual(Path(w.scripts_dir), scripts)
            w._err = lambda *args: self.fail(str(args))
            w._ask = lambda *args: True
            w._info = lambda *args: None
            w.show()
            w._do_install()
            self.app.processEvents()
            self.assertFalse(w._selected_keys())
            self.assertFalse(any(row.current for row in w._rows))
            self.assertEqual(export.read_bytes(), b"-- existing hook\n".replace(b"\n", os.linesep.encode()))
            scroll = w.aircraft_scroll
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
            dlg = SettingsPanel("a10cii", str(scripts))
            dlg.show()
            self.app.processEvents()
            theme = gui.widget_theme(dlg)
            self.assertEqual(dlg.scroll.styleSheet(),
                             gui.scroll_area_style(theme.background, theme.scroll_thumb))
            self.assertTrue(all(c.is_valid()[0] for c in dlg._cards))
            dlg._save_impl()
            self.assertEqual(gui.read_profile(root / "a10cii.json"), profile("a10cii"))
            dlg.hide()
            w.hide()
