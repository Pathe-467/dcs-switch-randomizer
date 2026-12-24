"""Mouse and caption regressions. Run with QT_QPA_PLATFORM=offscreen."""
import importlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtCore import QPoint, Qt, QEvent, QTimer
from PyQt5.QtGui import QMouseEvent, QWheelEvent
from PyQt5.QtWidgets import QApplication, QMessageBox, QStyle, QStyleOptionButton
from PyQt5.QtTest import QTest

from aircraft_settings import KnobEditor, Prompt

gui = importlib.import_module("dcs-switch-randomizer-qt")


class StartupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        path = patch.object(gui.QStandardPaths, "writableLocation", return_value=tmp.name)
        path.start()
        self.addCleanup(path.stop)

    def run_notice(self, action):
        dialog = gui.StartupNotice()
        QTimer.singleShot(0, lambda: action(dialog))
        with patch.object(gui, "StartupNotice", return_value=dialog):
            return gui.acknowledge_notice()

    def test_notice_fits_each_theme_and_identifies_project(self):
        for name, theme in gui.THEMES.items():
            with self.subTest(theme=name), patch.object(gui, "preferred_theme", return_value=theme):
                dialog = gui.StartupNotice()
                dialog.show()
                self.app.processEvents()
                try:
                    self.assertEqual(dialog.findChild(gui.QLabel, "independent").text(), gui.ED_NOTICE)
                    creator = dialog.findChild(gui.QLabel, "creator").text()
                    self.assertIn(gui.CREATOR, creator)
                    self.assertIn(gui.PROJECT_CONTACT, creator)
                    for label in dialog.findChildren(gui.QLabel):
                        if label.wordWrap():
                            self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
                finally:
                    dialog.close()

    def test_exit_close_and_escape_never_record_acknowledgement(self):
        for close in (lambda d: next(b for b in d.findChildren(gui.QPushButton)
                                    if b.text() == "Exit").click(),
                      lambda d: d.close(), lambda d: QTest.keyClick(d, Qt.Key_Escape)):
            def leave(d):
                d.confirm.click()
                close(d)
            self.assertFalse(self.run_notice(leave))
            self.assertFalse((self.folder / "DSR" / "notice.ini").exists())

    def test_continue_requires_checkbox_and_remembers_only_this_notice(self):
        states = []
        def proceed(d):
            states.append(d.proceed.isEnabled())
            d.proceed.click()
            for _ in range(3):
                d.confirm.click()
                states.append(d.proceed.isEnabled())
            d.proceed.click()
        self.assertTrue(self.run_notice(proceed))
        self.assertEqual(states, [False, True, False, True])
        self.assertTrue((self.folder / "DSR" / "notice.ini").is_file())
        self.assertTrue(gui.notice_is_current())
        with patch.object(gui, "NOTICE_REVISION", "next"):
            self.assertFalse(gui.notice_is_current())
            with patch.object(gui, "acknowledge_notice", return_value=False), \
                    patch.object(gui, "find_dcs_scripts_dirs", side_effect=AssertionError):
                self.assertIsNone(gui.open_main_window())

    def test_license_is_local_read_only_and_does_not_check_box(self):
        dialog = gui.StartupNotice()
        observed = []
        def inspect(reader):
            text = reader.findChild(gui.QPlainTextEdit)
            observed.append((text.isReadOnly(), text.toPlainText()))
        with patch.object(gui.QDialog, "exec_", inspect):
            dialog.view_license()
        self.assertEqual(observed, [(True, (Path(gui.THIS_DIR) / "LICENSE").read_text(encoding="utf8"))])
        with patch.object(gui, "THIS_DIR", self.folder), patch.object(Prompt, "exec_") as warn:
            dialog.view_license()
            warn.assert_called_once()
        self.assertFalse(dialog.confirm.isChecked())
        self.assertFalse(dialog.proceed.isEnabled())

    def test_unavailable_storage_warns_but_allows_this_session(self):
        def accept(d):
            d.confirm.click()
            d.proceed.click()
        with patch.object(gui.QStandardPaths, "writableLocation", return_value=""), \
                patch.object(Prompt, "exec_") as warn:
            self.assertTrue(self.run_notice(accept))
            warn.assert_called_once()


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.control = dict(id="test", label="Volume", fixed_percent=50)
        self.editor = KnobEditor(self.control, lambda: None)
        self.editor.show()
        self.addCleanup(self.editor.hide)
        self.app.processEvents()
        self.dial = self.editor.dial

    def move(self, x, y):
        pos = QPoint(x, y)
        event = QMouseEvent(QEvent.MouseMove, pos, self.dial.mapToGlobal(pos),
                            Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        self.app.sendEvent(self.dial, event)

    def test_relative_vertical_drag(self):
        d = self.dial
        start = QPoint(39, 22)
        QTest.mousePress(d, Qt.LeftButton, pos=start)
        self.assertTrue(d.isSliderDown())
        self.assertEqual(d.value(), 50)
        self.move(-100, 22)
        self.assertEqual(d.value(), 50)
        for y in [21, 20, 19]:
            self.move(12, y)
        self.assertEqual(d.value(), 51)
        self.move(42, -8)
        self.assertEqual(d.value(), 60)
        self.move(6, 52)
        self.assertEqual(self.control["fixed_percent"], 40)
        QTest.mouseRelease(d, Qt.LeftButton, pos=start)
        self.assertFalse(d.isSliderDown())
        self.assertEqual(self.editor.readout.text(), "40%")
        QTest.mouseClick(d, Qt.RightButton, pos=QPoint(4, 35))
        QTest.mouseClick(d, Qt.LeftButton, pos=QPoint(4, 35))
        self.assertEqual(d.value(), 40)

    def test_end_stops_reverse_and_wheel(self):
        d = self.dial
        QTest.mousePress(d, Qt.LeftButton, pos=QPoint(15, 17))
        for y, expected in [(-500, 100), (-497, 99), (500, 0), (497, 1)]:
            self.move(20, y)
            self.assertEqual(d.value(), expected)
        QTest.mouseRelease(d, Qt.LeftButton)
        d.setFocus()
        self.app.processEvents()
        pos = d.rect().center()
        event = QWheelEvent(pos, d.mapToGlobal(pos), QPoint(), QPoint(0, 120),
                            Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        self.app.sendEvent(d, event)
        self.assertGreater(d.value(), 1)
        old = d.value()
        QTest.keyClick(d, Qt.Key_Down)
        self.assertEqual(d.value(), old - 1)
        self.editor.random.click()
        self.assertFalse(d.isEnabled())
        self.assertNotIn("fixed_percent", self.control)

    def test_caption_space(self):
        for choices in (Prompt.SAVE, Prompt.CONFIRM, (QMessageBox.Ok,)):
            box = Prompt(None, "Unsaved changes", "Save changes to F-16C Viper?", choices)
            box.ensurePolished()
            box.layout().activate()
            box.resize(box.sizeHint())
            box.layout().activate()
            box.grab()
            for b in [*box.findChildren(gui.QPushButton), self.editor.random, self.editor.fixed]:
                opt = QStyleOptionButton()
                b.initStyleOption(opt)
                rect = b.style().subElementRect(QStyle.SE_PushButtonContents, opt, b)
                text = b.text().replace("&", "")
                self.assertGreaterEqual(rect.width(), b.fontMetrics().horizontalAdvance(text), text)
                self.assertGreaterEqual(rect.height(), b.fontMetrics().tightBoundingRect(text).height(), text)
