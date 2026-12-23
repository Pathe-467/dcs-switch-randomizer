# aircraft_settings.py — DCS Switch Randomizer (DSR) profile editor

import os, json, copy
from pathlib import Path
from typing import NamedTuple
from cockpit_policy import enforce_locks, is_locked
from installation_files import edit_files
from math import gcd
from functools import reduce
from fractions import Fraction

from PyQt5.QtWidgets import (
    QComboBox, QLineEdit, QSlider, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QScrollArea, QSpinBox,
    QCheckBox, QSizePolicy, QMessageBox, QDial, QButtonGroup, QDialog, QPlainTextEdit
)
from PyQt5.QtCore import Qt, QTimer, QEvent, QRectF, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPalette

# ── Palette ───────────────────────────────────────────────────────────────────
TB    = "#111111"
ACC   = "#9ae69b"

def scroll_area_style(background=TB, accent=ACC):
    return f"""
    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{
        background: {background}; width: 8px; margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {accent}; border-radius: 4px; min-height: 20px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""

# Surface colors are shared by the workspace and the editor.
class Theme(NamedTuple):
    background: str
    surface: str
    card: str
    text: str
    secondary: str
    accent: str
    bar: str
    track: str
    field: str
    texture: float
    light: bool = False

    @property
    def on_accent(self):
        return "#ffffff" if self.light else "#101417"

    def mix(self, ink, amount, base=None):
        """Blend a foreground into an opaque surface for subtle borders and fills."""
        bg, fg = QColor(base or self.surface), QColor(ink)
        return QColor(*(round(a + (b - a) * amount) for a, b in
                        zip(bg.getRgb()[:3], fg.getRgb()[:3]))).name()

    @property
    def line(self):
        return self.mix(self.text, .22)

    @property
    def selected(self):
        return self.mix(self.accent, .12 if self.light else .16)


DEFAULT_THEME = "Olive"
THEMES = {
    "Dim": Theme("#141819", "#15191a", "#1d2223", "#adb8b5", "#99a7a3",
                 "#81ad90", "#6a9179", "#333c39", "#171b1b", 0),
    "Classic": Theme("#111111", "#101313", "rgba(25,29,29,234)", "#edf0ef", "#dddddd",
                     "#9ae69b", "#9ae69b", "#353e3b", "#111111", .18),
    "Midnight": Theme("#101725", "#121c2c", "#1c283d", "#d6e3f7", "#abbdd7",
                      "#91bcff", "#79a7ea", "#354661", "#121d30", .035),
    "Ocean": Theme("#0c2127", "#0f262e", "#17343c", "#d0e9eb", "#a4c6cb",
                   "#66d4c9", "#58bdb5", "#30515a", "#102931", .05),
    "Ember": Theme("#241b19", "#281f1c", "#352925", "#f1ded1", "#d0b7aa",
                   "#ffae75", "#e99a62", "#56423a", "#261d1b", .035),
    "Olive": Theme("#1a2019", "#20251d", "#2a3126", "#dce2cf", "#b9c4aa",
                   "#bed283", "#a7bb72", "#424c39", "#1d231a", .06),
    "Amethyst": Theme("#1e1b29", "#24202f", "#302a40", "#e4dff2", "#c5b9da",
                      "#c5a5f2", "#b091db", "#4e435f", "#211e2d", 0),
    "Graphite": Theme("#1c1d20", "#202124", "#2b2d31", "#e1e3e7", "#bec2c9",
                      "#cad1dc", "#acb5c4", "#494d55", "#202227", 0),
    "Porcelain": Theme("#e6ecf2", "#eff4f8", "#fbfdff", "#203347", "#445b72",
                       "#205c91", "#306ea1", "#d6e2ec", "#f3f7fb", 0, True),
    "Mint": Theme("#dceae6", "#eaf4f0", "#f7fcfa", "#1e3834", "#43635d",
                  "#116958", "#227c69", "#cde3da", "#eff8f4", 0, True),
}


def widget_theme(widget):
    return getattr(widget.window(), "theme", THEMES[DEFAULT_THEME])


class ThemeCombo(QComboBox):
    """Keep the arrow legible on both light and dark surfaces."""

    def set_theme(self, theme):
        self.setStyleSheet(f"""
            QComboBox {{ background:{theme.field}; border:1px solid {theme.line};
                border-radius:6px; padding:0 24px 0 10px; color:{theme.text}; font:15px 'Segoe UI'; }}
            QComboBox:hover, QComboBox:focus {{ border-color:{theme.accent}; }}
            QComboBox::drop-down {{ border:none; width:24px; }}
            QComboBox::down-arrow {{ image:none; }}
            QComboBox QAbstractItemView {{ background:{theme.field}; color:{theme.text};
                border:1px solid {theme.line}; selection-background-color:{theme.selected};
                selection-color:{theme.accent}; font:15px 'Segoe UI'; outline:0; }}
            QComboBox QAbstractItemView::item {{ min-height:30px; }}
        """)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(widget_theme(self).secondary), 1.6, Qt.SolidLine, Qt.RoundCap))
        p.translate(self.width() - 16, self.height() // 2)
        p.drawLine(-4, -2, 0, 2)
        p.drawLine(0, 2, 4, -2)


class ActiveWindowFrame:
    """Keep both bands inside the client area at fractional display scales."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setContentsMargins(4, 4, 4, 4)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WA_NoSystemBackground)
        palette = self.palette()
        palette.setColor(QPalette.Window, QColor("#161919"))
        self.setPalette(palette)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.ActivationChange, QEvent.WindowStateChange):
            self.update()

    def draw_active_frame(self, painter):
        # Filled bands snap to physical pixel boundaries without a centered pen.
        scale = painter.device().devicePixelRatioF()
        painter.save()
        painter.scale(1 / scale, 1 / scale)
        for inset, thickness, color in [(0, 4, "#050606"), (2, 1, "#78ae80")]:
            if inset and not self.isActiveWindow():
                break
            inset = round(inset * scale)
            thickness = max(1, round(thickness * scale))
            width = int(self.width() * scale + 0.5) - 2 * inset
            height = int(self.height() * scale + 0.5) - 2 * inset
            ink = QColor(color)
            painter.fillRect(inset, inset, width, thickness, ink)
            painter.fillRect(inset, inset + height - thickness, width, thickness, ink)
            painter.fillRect(inset, inset, thickness, height, ink)
            painter.fillRect(inset + width - thickness, inset, thickness, height, ink)
        painter.restore()


class DragBar(QWidget):
    """Move the window. Buttons consume their own clicks."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._start = None

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return super().mousePressEvent(event)
        self._start = event.globalPos() - self.window().pos()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self._start is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPos() - self._start)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._start = None
            self.unsetCursor()


def load_metadata(key: str, scripts_dir: str | None = None) -> dict | None:
    """
    JSON metadata'yı yükler.
    Arama sırası (DÜZELTME: scripts_dir öncelikli):
      1. scripts_dir/DSR/<key>.json  ← kaydedilmiş ayarlar burada
      2. Bu .py dosyasıyla aynı dizinde <key>.json
      3. THIS_DIR/DSR/<key>.json
      4. THIS_DIR/metadata/<key>.json
    """
    here = os.path.dirname(os.path.abspath(__file__))

    search_paths = []

    # 1. Önce scripts_dir içine bak (Save & Apply buraya yazar)
    if scripts_dir:
        search_paths.append(os.path.join(scripts_dir, "DSR", f"{key}.json"))

    # 2. exe/script yanı
    search_paths.append(os.path.join(here, f"{key}.json"))
    search_paths.append(os.path.join(here, "DSR", f"{key}.json"))
    search_paths.append(os.path.join(here, "metadata", f"{key}.json"))

    for path in search_paths:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return enforce_locks(json.load(f))

    return None


def weights_to_vals(positions: list) -> list:
    fracs = [Fraction(p["weight"]).limit_denominator(10000) for p in positions]
    denoms = [fr.denominator for fr in fracs]
    lcm_d = reduce(lambda a, b: a * b // gcd(a, b), denoms)
    ints = [int(fr * lcm_d) for fr in fracs]
    g = reduce(gcd, ints)
    result = []
    for i, p in enumerate(positions):
        val = None if p.get("skip_command") else p["delta"]
        result += [val] * (ints[i] // g)
    return result


def format_delta(v) -> str:
    if v is None:
        return "false"
    if v == "true":
        return "true"
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


_LABEL_ABBREVS = [
    ('Brightness', 'Brt.'),
    ('Rheostat',   'Rheo.'),
    ('Instrument', 'Instr.'),
    ('Altitude',   'Alt.'),
    ('Setting',    'Set.'),
    ('Switch',     'Sw.'),
    ('Station',    'Stn.'),
    ('Secondary',  'Sec.'),
    ('Console',    'Cons.'),
    ('Squelch',    'Sql.'),
    ('Selector',   'Sel.'),
    ('Sighting',   'Sight.'),
    ('Frequency',  'Freq.'),
    ('Receiver',   'Rcvr.'),
    ('control',    'ctrl.'),
    ('Master',     'Mstr.'),
    ('Control',    'Ctrl.'),
    ('Lights',     'Lts.'),
    ('Panel',      'Pnl.'),
    ('Light',      'Lt.'),
]
_LABEL_THRESHOLD = 36


def abbreviate_label(label: str) -> str:
    """Shorten display labels that would cause horizontal scroll.
    Only trailing/middle words are replaced; JSON data is untouched."""
    if len(label) <= _LABEL_THRESHOLD:
        return label
    result = label
    for word, short in _LABEL_ABBREVS:
        if len(result) <= _LABEL_THRESHOLD:
            break
        result = result.replace(word, short)
    return result


class Prompt(QDialog):
    """Use the workspace palette and keep the safe action as the default."""
    SAVE = (QMessageBox.Save, QMessageBox.Discard, QMessageBox.Cancel)
    CONFIRM = (QMessageBox.Yes, QMessageBox.No)
    CAPTIONS = {QMessageBox.Save: "Save", QMessageBox.Discard: "Discard",
                QMessageBox.Cancel: "Cancel", QMessageBox.Yes: "Yes",
                QMessageBox.No: "No", QMessageBox.Ok: "OK"}

    def __init__(self, parent, title, message, choices=(QMessageBox.Ok,), *, error=False):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowTitle(title)
        theme = widget_theme(parent or self)
        accent = ("#a82d28" if theme.light else "#ff9986") if error else theme.accent
        self.setStyleSheet(f"""
            QDialog {{background:{theme.surface}; border:1px solid {theme.line};}}
            QLabel, QPlainTextEdit {{color:{theme.text}; font:16px 'Segoe UI';}}
            QLabel#heading {{color:{accent}; font:bold 19px 'Segoe UI';}}
            QPlainTextEdit {{background:{theme.field}; border:none;}}
            QPushButton {{color:{theme.text}; background:{theme.field}; border:1px solid {theme.line};
                          border-radius:6px; padding:6px 14px; font:16px 'Segoe UI';}}
            QPushButton:hover, QPushButton:focus {{border-color:{theme.accent};}}
            QPushButton:default {{background:{theme.accent}; color:{theme.on_accent};}}
        """)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("heading")
        layout.addWidget(heading)
        if len(message) > 320 or message.count("\n") > 6 or any(len(word) > 48 for word in message.split()):
            body = QPlainTextEdit()
            body.setReadOnly(True)
            body.setPlainText(message)
            body.setFixedHeight(148)
        else:
            body = QLabel()
            body.setTextFormat(Qt.PlainText)
            body.setText(message)
            body.setWordWrap(True)
            body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(body)
        layout.addSpacing(4)
        row = QHBoxLayout()
        row.addStretch()
        layout.addLayout(row)
        for choice in choices:
            button = QPushButton(self.CAPTIONS[choice])
            row.addWidget(button)
            button.setCursor(Qt.PointingHandCursor)
            button.ensurePolished()
            button.setMinimumWidth(max(112, button.fontMetrics().horizontalAdvance(button.text()) + 44))
            button.setMinimumHeight(max(38, button.fontMetrics().height() + 16))
            button.clicked.connect(lambda checked=False, result=choice: self.done(result))
            if choice == choices[-1]:
                button.setDefault(True)
                button.setFocus()

    def exec_(self):
        try:
            return super().exec_()
        finally:
            self.deleteLater()


DEFAULT_VALUES = [0, 0.25, 0.5, 0.75, 1.0]


def knob_values(ctrl):
    samples = ctrl.get("values", DEFAULT_VALUES)
    if "fixed_percent" not in ctrl:
        return samples
    percent = ctrl["fixed_percent"]
    if type(percent) is not int or not 0 <= percent <= 100:
        raise ValueError(f"Invalid fixed percentage for {ctrl['id']}")
    start, end = samples[0], samples[-1]
    return [round(start + (end - start) * percent / 100, 6)]


def knob_draws(ctrl):
    samples = knob_values(ctrl)
    if "fixed_percent" in ctrl or "sample_weights" not in ctrl:
        return samples
    weights = ctrl["sample_weights"]
    if (len(weights) != len(samples) or any(type(w) is not int or w < 0 for w in weights)
            or sum(weights) != 100):
        raise ValueError(f"Invalid sample weights for {ctrl['id']}")
    return weights_to_vals([{"delta": value, "weight": w}
                            for value, w in zip(samples, weights)])


def merge_preferences(factory, saved, previous=None):
    """Keep trusted commands and ranges. Match preferences by ID and position name."""
    result = enforce_locks(copy.deepcopy(factory))
    if saved["aircraft"] != factory["aircraft"]:
        raise ValueError(f"Wrong aircraft in settings for {factory['aircraft']}")
    old = {c["id"]: c for c in saved["controls"]}
    baseline = {c["id"]: c for c in (previous or {}).get("controls", [])}

    def weights(c):
        return {p["label"]: p["weight"] for p in c.get("positions", [])}

    for ctrl in result["controls"]:
        key = ctrl["id"]
        if is_locked(factory["aircraft"], ctrl) or key not in old:
            continue
        src, base = old[key], baseline.get(key, {})
        enabled = src.get("enabled")
        if isinstance(enabled, bool) and enabled != base.get("enabled"):
            ctrl["enabled"] = enabled
        if ctrl["type"] == src.get("type") == "continuous" and "fixed_percent" in src:
            ctrl["fixed_percent"] = src["fixed_percent"]
            knob_values(ctrl)  # Validate against the current factory range.
        prefs = weights(src)
        if not prefs or prefs == weights(base) or prefs.keys() != weights(ctrl).keys():
            continue
        if any(type(w) is not int or not 0 <= w <= 100 for w in prefs.values()) or sum(prefs.values()) != 100:
            raise ValueError(f"Invalid position weights for {key}")
        for p in ctrl["positions"]:
            p["weight"] = prefs[p["label"]]
    return result


def stage_profile(directory, key, metadata):
    """Generate both files in an isolated edit_files working directory."""
    enforce_locks(metadata)
    script = generate_lua(metadata)
    (directory / f"{key}.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf8")
    (directory / f"{key}.lua").write_text(script, encoding="utf8")


def write_profile(directory, key, metadata):
    dest = Path(directory)
    names = [Path(dest.name) / f"{key}.{ext}" for ext in ("json", "lua")]
    with edit_files(dest.parent, names) as work:
        (work / dest.name).mkdir(exist_ok=True)
        stage_profile(work / dest.name, key, metadata)


def generate_lua(metadata: dict) -> str:
    lines = []
    lines.append(f'-- Generated by DCS Switch Randomizer (DSR)')
    lines.append(f'-- Aircraft: {metadata["display_name"]}')
    lines.append(f'-- DO NOT EDIT MANUALLY — use the Settings dialog\n')
    lines.append(f'CR.register("{metadata["aircraft"]}", {{')
    lines.append('')

    for ctrl in metadata["controls"]:
        if is_locked(metadata["aircraft"], ctrl):
            continue
        enabled = ctrl.get("enabled", True)
        t       = ctrl["type"]
        label   = ctrl["label"]
        dev     = ctrl["dev"]
        cmd     = ctrl.get("cmd")
        comment = f"    -- {label}"
        options = ""
        if "arg" in ctrl:
            options += f"arg={ctrl['arg']}, "
        if "release" in ctrl:
            options += f"release={ctrl['release']}, "
        if ctrl.get("interface") == "LoSetCommand":
            options += "toggle=true, "

        if t == "run":
            run_note = ctrl.get("run_note", "")
            lua_body = ctrl.get("lua_body", "")
            cmd_str  = str(cmd) if cmd is not None else "nil"
            if not enabled:
                lines.append(f"    -- [DISABLED] {label} (dev={dev}, cmd={cmd_str})")
                if run_note:
                    lines.append(f"    -- {run_note}")
            else:
                lines.append(comment)
                if run_note:
                    lines.append(f"    -- {run_note}")
                lines.append(f"    {{")
                lines.append(f"        dev={dev}, cmd={cmd_str}, label=\"{label}\",")
                lines.append(f"        run=function(device)")
                if lua_body:
                    for body_line in lua_body.splitlines():
                        lines.append(body_line)
                else:
                    lines.append(f"            -- [lua_body tanımsız]")
                lines.append(f"        end")
                lines.append(f"    }},")
            lines.append('')

        elif t == "continuous":
            values = knob_draws(ctrl)
            values_lua = "{" + ", ".join(str(v) for v in values) + "}"
            if not enabled:
                lines.append(
                    f"    -- [DISABLED] {{ dev={dev}, cmd={cmd}, {options}"
                    f"vals={values_lua}, label=\"{label}\" }},")
            else:
                lines.append(comment)
                lines.append(
                    f"    {{ dev={dev}, cmd={cmd}, {options}"
                    f"vals={values_lua}, label=\"{label}\" }},")
            lines.append('')

        elif t == "select_one":
            # Radio-group: each position has its own cmd.
            # Build a weighted vals list of cmd indices, then emit a run block.
            positions = ctrl.get("positions", [])
            if not enabled:
                lines.append(f"    -- [DISABLED] {label} (select_one, dev={dev})")
            else:
                lines.append(comment)
                pos_comment = " / ".join(
                    f"{p['label']}={p['weight']}%{'(default)' if p.get('is_default') else ''}"
                    for p in positions
                )
                lines.append(f"    -- {pos_comment}")
                # Build weighted cmd list
                from math import gcd
                from functools import reduce
                from fractions import Fraction
                fracs = [Fraction(p["weight"]).limit_denominator(10000) for p in positions]
                denoms = [fr.denominator for fr in fracs]
                lcm_d = reduce(lambda a, b: a * b // gcd(a, b), denoms)
                ints  = [int(fr * lcm_d) for fr in fracs]
                g     = reduce(gcd, ints)
                weighted_cmds = []
                for i, p in enumerate(positions):
                    weighted_cmds += [p["cmd"]] * (ints[i] // g)
                cmds_str = "{" + ", ".join(str(c) for c in weighted_cmds) + "}"
                if all("arg" in p for p in positions):
                    args = ", ".join(f"[{p['cmd']}]={p['arg']}" for p in positions)
                    lines.append(f'    {{ dev={dev}, choices={{{args}}}, '
                                 f'vals={cmds_str}, label="{label}" }},')
                    lines.append('')
                    continue
                lines.append(f"    {{")
                lines.append(f"        dev={dev}, cmd=nil, label=\"{label}\",")
                lines.append(f"        run=function(device)")
                lines.append(f"            local cmds = {cmds_str}")
                lines.append(f"            device:performClickableAction(cmds[math.random(#cmds)], 1)")
                lines.append(f"        end")
                lines.append(f"    }},")
            lines.append('')

        elif t == "discrete":
            positions = ctrl.get("positions", [])
            # Some spring-loaded switches use separate commands on either side.
            actions = []
            for p in positions:
                if "cmd" in p or "release" in p:
                    action = f"cmd={p.get('cmd', cmd)}"
                    if "release" in p:
                        action += f", release={p['release']}"
                    actions.append(f"[{format_delta(p['delta'])}]={{{action}}}")
            if actions:
                options += "actions={" + ", ".join(actions) + "}, "
            vals = weights_to_vals(positions)
            vals_str = "{" + ", ".join(format_delta(v) for v in vals) + "}"
            pos_comment = " / ".join(
                f"{p['label']}={p['weight']}%{'(default)' if p.get('is_default') else ''}"
                for p in positions
            )
            if not enabled:
                lines.append(
                    f"    -- [DISABLED] {{ dev={dev}, cmd={cmd}, {options}"
                    f"vals=..., label=\"{label}\" }},")
                lines.append(f"    -- {pos_comment}")
            else:
                lines.append(comment)
                lines.append(f"    -- {pos_comment}")
                lines.append(
                    f"    {{ dev={dev}, cmd={cmd}, {options}"
                    f"vals={vals_str}, label=\"{label}\" }},")
            lines.append('')

    lines.append(f'}}, {metadata.get("delay", 3.0)})')
    for alias in metadata.get("aliases", []):
        lines.append(f'CR.AIRCRAFT["{alias}"] = CR.AIRCRAFT["{metadata["aircraft"]}"]')
    lines.append('')
    return "\n".join(lines)


# ── RepeatButton ──────────────────────────────────────────────────────────────

class RepeatButton(QPushButton):
    INITIAL_DELAY  = 400
    START_INTERVAL = 80
    MIN_INTERVAL   = 25
    ACCEL_STEP     = 4

    def __init__(self, text: str, callback, **kwargs):
        super().__init__(text, **kwargs)
        self._callback   = callback
        self._locked     = False
        self._timer      = QTimer(self)
        self._timer.setSingleShot(False)
        self._timer.timeout.connect(self._on_tick)
        self.pressed.connect(self._on_press)
        self.released.connect(self._timer.stop)
        self._interval   = self.START_INTERVAL
        self._hold_steps = 0

    def set_locked(self, locked: bool):
        self._locked = locked
        self.setEnabled(not locked)
        if locked:
            self._timer.stop()

    def _on_press(self):
        self._callback()
        if not self._locked:
            self._interval = self.START_INTERVAL
            self._hold_steps = 0
            self._timer.start(self.INITIAL_DELAY)

    def _on_tick(self):
        if self._locked or not self.isEnabled() or not self.isDown():
            self._timer.stop()
            return
        if self._timer.interval() == self.INITIAL_DELAY:
            self._timer.setInterval(self._interval)
        self._callback()
        self._hold_steps += 1
        new_interval = max(self.MIN_INTERVAL, self._interval - self.ACCEL_STEP)
        if new_interval != self._interval:
            self._interval = new_interval
            self._timer.setInterval(self._interval)


# ── PositionRow ───────────────────────────────────────────────────────────────

class ProbabilityBar(QSlider):
    """The track always represents 0–100%, even when only a few points remain."""

    def __init__(self, label, automatic):
        super().__init__(Qt.Horizontal)
        self.setRange(0, 100)
        self.setAccessibleName(label + " probability")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setFixedHeight(30)
        self.setAttribute(Qt.WA_Hover)
        if automatic:
            self.setEnabled(False)
            self.setToolTip("The starred position gets the remaining probability.")
        else:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Click or drag to set the probability. Use the arrow keys for 1% steps.")

    def paintEvent(self, event):
        theme = widget_theme(self)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.track))
        track = QRectF(0, (self.height()-7)/2, self.width(), 7)
        painter.drawRoundedRect(track, 3.5, 3.5)
        x = self.width() * self.value() / 100
        painter.setBrush(QColor(theme.bar if self.parentWidget().isEnabled() else theme.line))
        if x:
            track.setWidth(x)
            painter.drawRoundedRect(track, 3.5, 3.5)
        if self.isEnabled() and (self.hasFocus() or self.underMouse() or self.isSliderDown()):
            painter.setBrush(QColor(theme.accent))
            painter.drawEllipse(QRectF(max(0, min(self.width()-14, x-7)), 8, 14, 14))

    def _set_from_mouse(self, event):
        self.setValue(round(event.x() * 100 / max(1, self.width() - 1)))

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            event.ignore()
            return
        self.setSliderDown(True)
        self._set_from_mouse(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown() and event.buttons() & Qt.LeftButton:
            self._set_from_mouse(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown() and event.button() == Qt.LeftButton:
            self._set_from_mouse(event)
            self.setSliderDown(False)

    def wheelEvent(self, event):
        # Let the scroll area handle wheel movement without editing a switch.
        event.ignore()


class PositionRow(QWidget):
    def __init__(self, pos_data: dict, all_rows_ref: list, is_default: bool,
                 change_callback=None):
        super().__init__()
        self._pos             = pos_data
        self._rows            = all_rows_ref
        self._is_default      = is_default
        self._updating        = False
        self._change_callback = change_callback

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 3, 0, 3)
        lay.setSpacing(8)

        def_lbl = QLabel("★" if is_default else "  ")
        def_lbl.setObjectName("defaultStar")
        def_lbl.setFixedWidth(20)
        lay.addWidget(def_lbl)

        name_lbl = QLabel(pos_data["label"])
        name_lbl.setMinimumWidth(108)
        name_lbl.setWordWrap(True)
        name_lbl.setObjectName("position")
        lay.addWidget(name_lbl, 3)
        self.bar = ProbabilityBar(pos_data["label"], is_default)
        lay.addWidget(self.bar, 7)
        lay.addSpacing(18)

        self.spin = QSpinBox()
        self.spin.setRange(0, 100)
        self.spin.setValue(int(pos_data["weight"]))
        self.spin.setSuffix(" %")
        self.bar.setValue(self.spin.value())
        self.spin.valueChanged.connect(self.bar.setValue)
        if not is_default:
            self.bar.valueChanged.connect(self.spin.setValue)
        self.spin.setAlignment(Qt.AlignRight)
        self.spin.setReadOnly(True)
        self.spin.setButtonSymbols(QSpinBox.NoButtons)

        if is_default:
            self.spin.setObjectName("remainder")
            for widget in (self, def_lbl, name_lbl, self.spin):
                widget.setToolTip(self.bar.toolTip())
        arrow_height, arrow_width = 15, 26
        self.spin.setFixedSize(78, 32)
        spin_grp = QHBoxLayout()
        spin_grp.setContentsMargins(0, 0, 0, 0)
        spin_grp.setSpacing(3)
        spin_grp.addWidget(self.spin)

        self._btn_up = None
        if not is_default:
            self._btn_up = RepeatButton("▲", lambda: self.spin.setValue(min(100, self.spin.value() + 1)))
            self._btn_up.setFixedSize(arrow_width, arrow_height)
            self._btn_up.setCursor(Qt.PointingHandCursor)

            btn_dn = RepeatButton("▼", lambda: self.spin.setValue(max(0, self.spin.value() - 1)))
            btn_dn.setFixedSize(arrow_width, arrow_height)
            btn_dn.setCursor(Qt.PointingHandCursor)

            btn_col = QVBoxLayout()
            btn_col.setContentsMargins(0, 0, 0, 0)
            btn_col.setSpacing(2)
            btn_col.addWidget(self._btn_up)
            btn_col.addWidget(btn_dn)
            spin_grp.addLayout(btn_col)
        else:
            spacer = QWidget()
            # spin_grp already inserts the gap before the arrow column.
            spacer.setFixedSize(arrow_width, self.spin.height())
            spin_grp.addWidget(spacer)

        lay.addLayout(spin_grp)
        self.spin.valueChanged.connect(self._on_change)

    def _on_change(self, val):
        if self._updating:
            return
        if self._is_default:
            self._pos["weight"] = val
            return

        self._pos["weight"] = val
        default_row = next((r for r in self._rows if r._is_default), None)
        if default_row is not None:
            others_sum = sum(r.spin.value() for r in self._rows if r is not default_row)
            new_default = max(0, 100 - others_sum)
            default_row._updating = True
            default_row.spin.setValue(new_default)
            default_row._pos["weight"] = new_default
            default_row._updating = False
            self._sync_up_buttons(new_default)
        if self._change_callback is not None:
            self._change_callback()

    def _sync_up_buttons(self, remaining):
        for row in self._rows:
            if row._btn_up is not None:
                row._btn_up.set_locked(remaining == 0)
                maximum = row.spin.value() + remaining
                row.bar.setMaximum(maximum)
                row.spin.setMaximum(maximum)

    def get_weight(self) -> float:
        return self.spin.value()


class PositionDial(QDial):
    """A signed or limited device range is shown as 0–100% of travel."""

    def __init__(self, value):
        super().__init__()
        self.setRange(0, 100)
        self.setValue(value)
        self.setFixedSize(44, 44)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.SizeVerCursor)
        self._drag_y = None

    # Qt's angular mapping jumps to the cursor angle on press. Use vertical
    # travel instead and keep fractional steps across small mouse moves.
    PIXELS_PER_STEP = 3

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            event.ignore()
            return
        self.setFocus(Qt.MouseFocusReason)
        self._drag_y = event.globalY()
        self._travel = self.value() * self.PIXELS_PER_STEP
        self.setSliderDown(True)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_y is None or not event.buttons() & Qt.LeftButton:
            event.ignore()
            return
        delta = self._drag_y - event.globalY()
        self._drag_y = event.globalY()
        step = self.PIXELS_PER_STEP
        self._travel = min(self.maximum() * step, max(self.minimum() * step, self._travel + delta))
        self.setSliderPosition(round(self._travel / step))
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._drag_y is None:
            event.ignore()
            return
        self._drag_y = None
        self.setSliderDown(False)
        event.accept()

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        theme = widget_theme(self)
        ink = QColor(theme.accent if self.isEnabled() else theme.line)
        p.setPen(QPen(QColor(theme.track), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(3, 3, 38, 38, 240 * 16, -300 * 16)
        p.setPen(QPen(ink, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(3, 3, 38, 38, 240 * 16, -3 * self.value() * 16)
        p.setBrush(QColor(theme.field))
        p.setPen(QPen(ink if self.hasFocus() else QColor(theme.line), 1))
        p.drawEllipse(8, 8, 28, 28)
        p.translate(22, 22)
        p.rotate(3 * self.value() - 150)
        p.setPen(QPen(ink, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(0, -5, 0, -12)


class KnobEditor(QWidget):
    def __init__(self, ctrl, changed):
        super().__init__()
        self.ctrl = ctrl
        self.changed = changed
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        modes = QButtonGroup(self)
        self.random = QPushButton("Random")
        self.fixed = QPushButton("Fixed")
        for button in (self.random, self.fixed):
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet("font: 15px 'Segoe UI';")
            button.ensurePolished()
            metrics = button.fontMetrics()
            button.setFixedSize(max(78, metrics.horizontalAdvance("Random") + 16),
                                max(34, metrics.height() + 8))
            modes.addButton(button)
            layout.addWidget(button)
        fixed = "fixed_percent" in ctrl
        (self.fixed if fixed else self.random).setChecked(True)
        self.dial = PositionDial(ctrl.get("fixed_percent", 50))
        self.dial.setAccessibleName(ctrl["label"] + " position (%)")
        self.readout = QLabel()
        self.readout.setAlignment(Qt.AlignCenter)
        self.readout.setObjectName("knobValue")
        self.readout.setStyleSheet("font: bold 19px Consolas;")
        self.readout.ensurePolished()
        self.readout.setFixedWidth(max(49, self.readout.fontMetrics().horizontalAdvance("100%") + 6))
        layout.addWidget(self.dial)
        layout.addWidget(self.readout)
        self._sync()
        self.fixed.toggled.connect(self._update_value)
        self.dial.valueChanged.connect(self._update_value)

    def _sync(self):
        fixed = self.fixed.isChecked()
        self.dial.setEnabled(fixed)
        self.readout.setText(f"{self.dial.value()}%" if fixed else "—")
        self.dial.setToolTip("Drag up to increase or down to decrease.\nDCS input: " + ", ".join(map(str, knob_values(self.ctrl))))
        weights = self.ctrl.get("sample_weights")
        if weights:
            self.random.setToolTip("\n".join(
                f"{value}  ({weight}%)" for value, weight in
                zip(self.ctrl.get("values", DEFAULT_VALUES), weights)))

    def _update_value(self):
        if self.fixed.isChecked():
            self.ctrl["fixed_percent"] = self.dial.value()
        else:
            self.ctrl.pop("fixed_percent", None)
        self._sync()
        if self.changed:
            self.changed()


# ── ControlCard ───────────────────────────────────────────────────────────────

class ControlLabel(QLabel):
    def sizeHint(self):
        # Let the name wrap only when the available space actually requires it.
        self.ensurePolished()
        return self.fontMetrics().size(Qt.TextSingleLine, self.text())


class ControlCheckBox(QCheckBox):
    """Draw the tick at any display scale without relying on a symbol font."""

    def __init__(self, label, bind_label=True):
        super().__init__()
        self.setAccessibleName(label.text())
        self.setFixedSize(26, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Enable or disable this control in DSR.")
        self.setAttribute(Qt.WA_Hover)
        self._label = label if bind_label else None
        self._label_pressed = False
        label.setCursor(Qt.PointingHandCursor)
        if bind_label:
            label.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self._label:
            if event.type() in (QEvent.Enter, QEvent.Leave):
                self.update()
            elif event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._label_pressed = True
                return True
            elif event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                if self._label_pressed and obj.rect().contains(event.pos()):
                    self.click()
                self._label_pressed = False
                return True
        return super().eventFilter(obj, event)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        checked = self.isChecked()
        theme = widget_theme(self)
        tone = theme.accent if self.isEnabled() else theme.line
        p.setBrush(QColor(tone if checked else theme.field))
        p.setPen(QPen(QColor(tone if checked else theme.secondary), 2))
        p.drawRoundedRect(3, 3, 20, 20, 3, 3)
        if checked:
            tick = QPainterPath()
            tick.moveTo(7, 13)
            tick.lineTo(11, 17)
            tick.lineTo(19, 9)
            p.setPen(QPen(QColor(theme.on_accent), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.strokePath(tick, p.pen())
        if self.hasFocus() or self.underMouse() or (self._label and self._label.underMouse()):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(theme.text), 1.2))
            p.drawRoundedRect(QRectF(0.9, 0.9, 24.2, 24.2), 5, 5)


class ControlCard(QFrame):
    def __init__(self, ctrl: dict, change_callback=None, *, locked=False, compact=False, parent=None):
        super().__init__(parent)
        self._ctrl            = ctrl
        self.locked = locked
        self._pos_rows: list[PositionRow] = []
        self._change_callback = change_callback

        self.setObjectName("panel")
        self.compact = compact
        self.built = False
        if parent is None:
            self.ensure_editor()
        else:
            # Reserve the row's space without building hundreds of hidden widgets.
            if locked:
                height = 62
            elif ctrl["type"] == "continuous":
                height = 110 if compact else 94
            else:
                height = 71 + 40 * len(ctrl.get("positions", []))
            self.setMinimumHeight(height)

    def ensure_editor(self):
        if self.built:
            return
        self.built = True
        ctrl, compact, locked = self._ctrl, self.compact, self.locked
        outer = QVBoxLayout(self)
        pad = 10 if compact else 17
        outer.setContentsMargins(pad, 16, pad+4, 16)
        outer.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)

        lbl = ControlLabel(abbreviate_label(ctrl["label"]))
        if locked:
            self.chk = QCheckBox()
            self.chk.setEnabled(False)
            self.chk.setObjectName("lockedCheck")
        else:
            self.chk = ControlCheckBox(lbl)
            self.chk.setChecked(ctrl.get("enabled", True))
            self.chk.stateChanged.connect(self._on_toggle)
        top.addWidget(self.chk)

        lbl.setObjectName("controlName")
        if ctrl.get("interface") == "LoSetCommand":
            tip = f"LoSetCommand({ctrl['cmd']})"
        elif ctrl.get("cmd"):
            tip = f"Device {ctrl['dev']}  /  Command {ctrl['cmd']}"
            if "arg" in ctrl:
                tip += f"  /  Argument {ctrl['arg']}"
            if ctrl["type"] == "continuous":
                tip += "\nRandom inputs: " + ", ".join(map(str, ctrl.get("values", DEFAULT_VALUES)))
            for p in ctrl.get("positions", []):
                value = "skip" if p.get("skip_command") else p["delta"]
                tip += f"\n{p['label']}: {p.get('cmd', ctrl['cmd'])} / {value}"
                release = p.get("release", ctrl.get("release"))
                if release is not None and not p.get("skip_command"):
                    tip += f" → {release}"
        else:
            tip = "\n".join(f"{p['label']}: {ctrl['dev']} / {p['cmd']} / {p.get('arg', '-')}"
                            for p in ctrl.get("positions", []) if "cmd" in p)
        lbl.setToolTip(tip)
        lbl.setWordWrap(True)
        top.addWidget(lbl, 1, Qt.AlignLeft | Qt.AlignVCenter)

        if locked:
            note = QLabel("Locked")
            note.setObjectName("lockedNote")
            self.setToolTip("Protected control. DSR sends no command.")
            top.addWidget(note)
            outer.addLayout(top)
            return

        t = ctrl["type"]
        if t == "continuous":
            self.knob = KnobEditor(ctrl, self._change_callback)
            if not compact:
                self.setMinimumHeight(94)
                top.addWidget(self.knob)
        outer.addLayout(top)
        if t == "continuous" and compact:
            outer.addWidget(self.knob, alignment=Qt.AlignRight)
        elif t != "continuous":
            rule = QFrame()
            rule.setFixedHeight(1)
            rule.setObjectName("cardRule")
            outer.addWidget(rule)

        self._body = QVBoxLayout()
        self._body.setContentsMargins(3, 0, 0, 0)
        self._body.setSpacing(2)
        outer.addLayout(self._body)

        if t in ("discrete", "select_one"):
            self._build_positions()
        self._set_body_enabled(ctrl.get("enabled", True))

    def _build_positions(self):
        # Default position is last (bottom), non-defaults first.
        positions = self._ctrl.get("positions", [])
        non_defaults = [p for p in positions if not p.get("is_default", False)]
        defaults     = [p for p in positions if p.get("is_default", False)]
        for pos in non_defaults + defaults:
            is_def = pos.get("is_default", False)
            row = PositionRow(pos, self._pos_rows, is_def,
                              change_callback=self._change_callback)
            self._pos_rows.append(row)
            self._body.addWidget(row)
        if defaults:
            self._pos_rows[-1]._sync_up_buttons(defaults[0]["weight"])

    def _on_toggle(self, state):
        enabled = bool(state)
        self._ctrl["enabled"] = enabled
        self._set_body_enabled(enabled)
        if self._change_callback is not None:
            self._change_callback()

    def _set_body_enabled(self, enabled: bool):
        if self._ctrl["type"] == "continuous":
            self.knob.setEnabled(enabled)
        for i in range(self._body.count()):
            item = self._body.itemAt(i)
            if item and item.widget():
                item.widget().setEnabled(enabled)

    def is_valid(self) -> tuple[bool, str]:
        if self.locked or self._ctrl["type"] not in ("discrete", "select_one"):
            return True, ""
        total = sum(p["weight"] for p in self._ctrl["positions"])
        if total != 100:
            return False, self._ctrl["label"]
        return True, ""

    def flush_to_data(self):
        if self.locked or not self.built:
            return
        if self._ctrl["type"] in ("discrete", "select_one"):
            positions = self._ctrl["positions"]
            # _pos_rows are ordered non-defaults first, then defaults.
            # Match by label to avoid index mismatch.
            label_to_weight = {r._pos["label"]: r.get_weight() for r in self._pos_rows}
            for p in positions:
                if p["label"] in label_to_weight:
                    p["weight"] = label_to_weight[p["label"]]


class SearchField(QLineEdit):
    def __init__(self, text):
        super().__init__()
        self.setPlaceholderText(text)
        self.setAccessibleName(text)
        self.setClearButtonEnabled(True)
        self.setFixedHeight(42)
        self.setMinimumWidth(80)

    def set_theme(self, theme):
        self.setStyleSheet(f"""
            QLineEdit {{ background:{theme.field}; color:{theme.text}; padding:0 9px 0 42px;
                font:16px 'Segoe UI'; border:1px solid {theme.line}; border-radius:6px; }}
            QLineEdit:focus {{ border-color:{theme.accent}; }}
        """)
        palette = self.palette()
        palette.setColor(QPalette.PlaceholderText, QColor(theme.secondary))
        self.setPalette(palette)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(widget_theme(self).secondary), 1.7))
        p.drawEllipse(14, 13, 13, 13)
        p.drawLine(25, 24, 31, 30)


def search_key(text):
    return ''.join(c for c in text.casefold() if c.isalnum())


def aircraft_label(name):
    # Keep the original DCS unit ID and previously saved profiles intact.
    return "C-130J" if name == "C-130J-30" else name


class SettingsPanel(QWidget):
    """One profile editor inside the workspace. Filtering never rebuilds a card."""

    changed = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, aircraft_key, scripts_dir, compact=False, *, theme=None):
        super().__init__()
        self._scripts_dir = scripts_dir
        self._key = None
        self._cards = []
        self._dirty = False
        self.compact = compact
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        margin = 12 if compact else 26
        header = QVBoxLayout()
        header.setContentsMargins(margin, 14, margin, 18)
        header.setSpacing(9)
        titles = QHBoxLayout()
        self.title = QLabel()
        self.title.setFixedHeight(44)
        self.title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.title.setMinimumWidth(40)
        titles.addWidget(self.title)
        self.subtitle = QLabel("Switch settings")
        titles.addSpacing(12)
        titles.addWidget(self.subtitle)
        titles.addStretch()
        self.count = QLabel()
        titles.addWidget(self.count)
        header.addLayout(titles)
        tools = QHBoxLayout()
        tools.setSpacing(12)
        self.search = SearchField("Find a switch or knob")
        tools.addWidget(self.search, 1)
        self.filter = ThemeCombo()
        self.filter.setAccessibleName("Filter controls")
        self.filter.addItems(["All controls", "Switches", "Knobs", "Enabled", "Disabled", "Locked"])
        self.filter.setFixedSize(135 if compact else 200, 42)
        tools.addWidget(self.filter)
        header.addLayout(tools)
        root.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        root.addWidget(self.scroll, 1)
        self.search.textChanged.connect(self.apply_filter)
        self.filter.currentIndexChanged.connect(self.apply_filter)
        self._render = QTimer(self)
        self._render.setSingleShot(True)
        self._render.timeout.connect(self._build_visible)
        self.scroll.verticalScrollBar().valueChanged.connect(self._schedule_visible)
        self.scroll.viewport().installEventFilter(self)
        # Qt can cache the first stylesheet before the cards are attached.
        # Start with the window's actual palette, including on a saved theme.
        self.set_theme(theme or THEMES[DEFAULT_THEME])
        self.load_aircraft(aircraft_key)

    def set_theme(self, theme):
        self.setStyleSheet(f"""
            QFrame#panel {{ background:{theme.card}; border:1px solid {theme.line}; border-radius:9px; }}
            #cardRule {{ background:{theme.mix(theme.text, .14)}; }}
            QCheckBox#lockedCheck::indicator {{width:20px; height:20px; background:{theme.track};
                border:1px solid {theme.line}; border-radius:4px;}}
            QLabel#lockedNote {{color:{theme.secondary}; font:15px 'Segoe UI'; padding:4px;}}
            QLabel#empty {{color:{theme.secondary}; font:16px 'Segoe UI'; padding:20px;}}
            QLabel#controlName {{ color:{theme.text}; font:bold {17 if self.compact else 20}px Consolas; }}
            QLabel#position {{ color:{theme.secondary}; font:17px Consolas; }}
            QLabel#defaultStar {{ color:{theme.accent}; font:17px Consolas; }}
            QSpinBox {{background:{theme.field}; color:{theme.text}; font:17px Consolas;
                       border:1px solid {theme.mix(theme.text, .36)}; border-radius:4px; padding:2px 6px;}}
            QSpinBox#remainder {{border-color:{theme.line};}}
            QSpinBox::up-button, QSpinBox::down-button {{width:0; height:0;}}
            RepeatButton {{background:{theme.selected}; color:{theme.accent}; border:none;
                          border-radius:3px; font:11px 'Segoe UI Symbol'; padding:0;}}
            RepeatButton:hover {{background:{theme.accent}; color:{theme.on_accent};}}
            RepeatButton:pressed {{background:{theme.bar}; color:{theme.on_accent};}}
            RepeatButton:disabled {{background:{theme.field}; color:{theme.line};}}
            KnobEditor QPushButton {{color:{theme.secondary}; background:{theme.field};
                border:1px solid {theme.line}; border-radius:5px; font:15px 'Segoe UI';}}
            KnobEditor QPushButton:checked {{color:{theme.on_accent}; background:{theme.accent};}}
            KnobEditor QPushButton:hover {{border-color:{theme.accent};}}
            KnobEditor QPushButton:disabled {{color:{theme.secondary}; background:{theme.track};}}
            QLabel#knobValue {{color:{theme.accent}; font:bold 19px Consolas;}}
        """)
        self.search.set_theme(theme)
        self.filter.set_theme(theme)
        self.scroll.setStyleSheet(scroll_area_style(theme.background, theme.accent))
        self.title.setStyleSheet(f"color:{theme.text}; font:bold {18 if self.compact else 26}px Consolas;")
        self.subtitle.setStyleSheet(f"color:{theme.secondary}; font:20px 'Segoe UI'; "
                                    f"border-left:1px solid {theme.line}; padding-left:18px;")
        self.count.setStyleSheet(f"color:{theme.secondary}; font:16px 'Segoe UI';")
        self.update()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Show, QEvent.Resize):
            self._schedule_visible()
        return super().eventFilter(obj, event)

    def _schedule_visible(self):
        self._render.start(0)

    def _build_visible(self):
        if not self._cards:
            return
        view = self.scroll.viewport()
        inner = self.scroll.widget()
        inner.layout().activate()
        top = self.scroll.verticalScrollBar().value()
        bottom = top + max(300, view.height())
        for card in self._cards:
            if card.built or card.isHidden():
                continue
            if card.y() > bottom + 140:
                break
            if card.y() + card.height() >= top - 100:
                card.ensure_editor()

    def load_aircraft(self, key):
        data = load_metadata(key, self._scripts_dir) if key else None
        if key and data is None:
            raise ValueError(f"Missing profile {key}. Run Update first.")
        inner = QWidget()
        inner.setObjectName("controls")
        inner.setStyleSheet("QWidget#controls {background:transparent;}")
        layout = QVBoxLayout(inner)
        margin = 12 if self.compact else 26
        layout.setContentsMargins(margin, 0, margin - 8, 18)
        layout.setSpacing(12)
        cards = []
        if data:
            for ctrl in data["controls"]:
                card = ControlCard(ctrl, self._mark_pending, locked=is_locked(data["aircraft"], ctrl),
                                   compact=self.compact, parent=inner)
                card.search_text = search_key(ctrl["label"] + " " + ctrl["id"] + " " +
                                             " ".join(p["label"] for p in ctrl.get("positions", [])))
                layout.addWidget(card)
                cards.append(card)
        self.empty = QLabel("No matching controls" if key else "Update DSR to edit profiles.")
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty)
        layout.addStretch()
        self._cards, self._key, self._meta = cards, key, data
        self._baseline = copy.deepcopy(data)
        self._dirty = False
        name = aircraft_label(data["display_name"]) if key else "Switch settings"
        beta = bool(data and data.get("bios_module"))
        self.subtitle.setText("DCS-BIOS / BETA" if beta else "Switch settings")
        self.subtitle.setVisible(bool(key) and not self.compact)
        if beta and self.compact:
            name += " · BETA"
        self.title.setToolTip(name)
        self.title.setText(name)
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.scroll.setWidget(inner)
        self.search.clear()
        self.filter.setCurrentIndex(0)
        self.search.setEnabled(bool(key))
        self.filter.setEnabled(bool(key))
        self.apply_filter()
        self.changed.emit()

    def apply_filter(self, *args, reset=True):
        text = search_key(self.search.text())
        mode = self.filter.currentText()
        visible = 0
        for card in self._cards:
            knob = card._ctrl["type"] == "continuous"
            enabled = card._ctrl.get("enabled", True) and not card.locked
            match = (mode == "All controls" or
                     mode == "Knobs" and knob or mode == "Switches" and not knob or
                     mode == "Locked" and card.locked or
                     mode == "Enabled" and enabled or
                     mode == "Disabled" and not card.locked and not enabled)
            show = match and text in card.search_text
            card.setVisible(show)
            visible += int(show)
        self.empty.setVisible(not visible)
        total = len(self._cards)
        self.count.setText(f"{visible} / {total}" if visible != total else f"{total} controls")
        if reset:
            self.scroll.verticalScrollBar().setValue(0)
        self._build_visible()
        self._schedule_visible()

    def _mark_pending(self):
        self._dirty = self._meta != self._baseline
        if self.filter.currentText() in ("Enabled", "Disabled"):
            self.apply_filter(reset=False)
        self.changed.emit()

    def change_count(self):
        if not self._dirty:
            return 0
        return sum(a != b for a, b in zip(self._baseline["controls"], self._meta["controls"]))

    def mark_saved(self):
        self._baseline = copy.deepcopy(self._meta)
        self._dirty = False
        self.changed.emit()

    def confirm_leave(self):
        if not self._dirty:
            return True
        name = aircraft_label(self._meta["display_name"])
        choice = Prompt(self, "Unsaved aircraft settings", f"Save changes to {name}?", Prompt.SAVE).exec_()
        if choice == QMessageBox.Save:
            try:
                self._save_impl()
            except Exception as e:
                self.error.emit(str(e))
                return False
            return True
        if choice == QMessageBox.Discard:
            # Export may leave this same editor on screen after the prompt.
            try:
                self.load_aircraft(self._key)
                return True
            except (OSError, ValueError, KeyError, TypeError) as e:
                self.error.emit(str(e))
        return False

    def validate(self):
        for card in self._cards:
            card.flush_to_data()
            valid, label = card.is_valid()
            if not valid:
                raise ValueError(f"Weights for {label} must total 100%.")

    def _save_impl(self):
        self.validate()
        write_profile(Path(self._scripts_dir) / "DSR", self._key, self._meta)
        self.mark_saved()
