"""Mouse and caption regressions. Run with QT_QPA_PLATFORM=offscreen."""
import os
import unittest
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt5.QtCore import QPoint, Qt, QEvent
from PyQt5.QtGui import QMouseEvent, QWheelEvent
from PyQt5.QtWidgets import QApplication, QMessageBox, QStyle, QStyleOptionButton
from PyQt5.QtTest import QTest

from aircraft_settings import KnobEditor, style_msgbox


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
        for flags in (QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                      QMessageBox.Yes | QMessageBox.No, QMessageBox.Ok):
            box = QMessageBox()
            box.setText("Save changes to F-16C Viper?")
            box.setStandardButtons(flags)
            style_msgbox(box)
            box.ensurePolished()
            box.layout().activate()
            box.resize(box.sizeHint())
            box.layout().activate()
            box.grab()
            for b in [*box.buttons(), self.editor.random, self.editor.fixed]:
                opt = QStyleOptionButton()
                b.initStyleOption(opt)
                rect = b.style().subElementRect(QStyle.SE_PushButtonContents, opt, b)
                text = b.text().replace("&", "")
                self.assertGreaterEqual(rect.width(), b.fontMetrics().horizontalAdvance(text), text)
                self.assertGreaterEqual(rect.height(), b.fontMetrics().tightBoundingRect(text).height(), text)
