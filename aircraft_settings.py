# aircraft_settings.py — DCS Switch Randomizer (DSR) Aircraft Settings Dialog

import sys, os, json, copy
from pathlib import Path
from cockpit_policy import enforce_locks, is_locked
from installation_files import edit_files
from math import gcd
from functools import reduce
from fractions import Fraction

from PyQt5.QtWidgets import (
    QApplication, QDialog, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QScrollArea, QSpinBox,
    QCheckBox, QSizePolicy, QMessageBox, QDial, QButtonGroup
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor, QPainter, QPixmap, QPen

# ── Palette ───────────────────────────────────────────────────────────────────
BG    = "#111111"
PANEL = "#222222"
TB    = "#111111"
HL    = "#9ae69b"
ACC   = "#9ae69b"
FG    = "#dddddd"
MUTED = "#666666"
WHITE = "#ffffff"
GREEN = "#9ae69b"
DARK  = "#111111"

SCROLL_AREA_STYLE = f"""
    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{
        background: {TB}; width: 8px; margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {ACC}; border-radius: 4px; min-height: 20px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""

class DragBar(QWidget):
    """Move a window or a docked pair together. Buttons consume their own clicks."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._start = None

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return super().mousePressEvent(event)
        window = self.window()
        parent = window.parentWidget()
        if getattr(parent, "_persistent_settings_dlg", None) is window:
            window = parent
        self._target = window
        self._start = event.globalPos() - window.pos()
        self._other = getattr(window, "_persistent_settings_dlg", None)
        if self._other is not None:
            self._offset = self._other.pos() - window.pos()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self._start is not None and event.buttons() & Qt.LeftButton:
            pos = event.globalPos() - self._start
            if self._other is None:
                self._target.move(pos)
                return
            # Keep both panels under the cursor instead of re-docking mid-drag.
            self._target._moving_pair = True
            try:
                self._target.move(pos)
                self._other.move(pos + self._offset)
            finally:
                self._target._moving_pair = False

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._start = self._target = self._other = None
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


def style_msgbox(dlg: QMessageBox) -> None:
    dlg.setStyleSheet(f"""
        QMessageBox {{ background-color: #222222; }}
        QMessageBox QLabel {{ color: {FG}; font-size: 11pt; font-family: Consolas; }}
        QMessageBox QPushButton {{
            background: #1a1a1a; color: {FG};
            font-size: 11pt; font-family: Consolas;
            border: 1px solid #333333; border-radius: 6px;
            padding: 6px 14px;
        }}
        QMessageBox QPushButton:hover {{ background: #222222; border: 1px solid {ACC}; }}
        QMessageBox QPushButton:default {{ background: {ACC}; color: #111111; border: none; }}
        QMessageBox QPushButton:default:hover {{ background: #eae8eb; }}
    """)
    # Allow for translated captions, mnemonic markers and Windows font scaling.
    for button in dlg.buttons():
        button.ensurePolished()
        text = button.text().replace("&", "")
        button.setMinimumWidth(max(112, button.fontMetrics().horizontalAdvance(text) + 44))
        button.setMinimumHeight(max(38, button.fontMetrics().height() + 16))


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

    def set_locked(self, locked: bool, style_locked: str, style_normal: str):
        self._locked = locked
        self.setEnabled(not locked)
        self.setStyleSheet(style_locked if locked else style_normal)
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
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(8)

        def_lbl = QLabel("★" if is_default else "  ")
        def_lbl.setStyleSheet(f"color: {ACC}; font-size: 11pt; background: transparent;")
        def_lbl.ensurePolished()
        def_lbl.setFixedWidth(max(18, def_lbl.fontMetrics().horizontalAdvance('\u2605') + 2))
        lay.addWidget(def_lbl)

        name_lbl = QLabel(pos_data["label"])
        name_lbl.setMinimumWidth(60)
        name_lbl.setWordWrap(True)
        name_lbl.setStyleSheet(f"color: {FG}; font-size: 12pt; "
                                f"font-family: Consolas; background: transparent;")
        lay.addWidget(name_lbl, 1)

        self.spin = QSpinBox()
        self.spin.setRange(0, 100)
        self.spin.setValue(int(pos_data["weight"]))
        self.spin.setAlignment(Qt.AlignRight)
        self.spin.setReadOnly(True)
        self.spin.setButtonSymbols(QSpinBox.NoButtons)

        spin_border_color = MUTED if is_default else ACC
        self.spin.setStyleSheet(f"""
            QSpinBox {{
                background: {DARK};
                color: {FG};
                border: 1px solid {spin_border_color};
                border-radius: 4px;
                font-family: Consolas;
                font-size: 12pt;
                padding: 2px 6px;
            }}
            QSpinBox::up-button   {{ width: 0px; }}
            QSpinBox::down-button {{ width: 0px; }}
        """)

        btn_style = f"""
            QPushButton {{
                background: {ACC}; color: #111111;
                border: none; border-radius: 3px;
                font-size: 10pt; padding: 0px;
            }}
            QPushButton:hover   {{ background: #eae8eb; }}
            QPushButton:pressed {{ background: #22cc00; }}
        """

        self.spin.ensurePolished()
        metrics = self.spin.fontMetrics()
        arrow_height = max(15, (metrics.height() + 7) // 2)
        arrow_width = max(22, arrow_height + 4)
        self.spin.setFixedSize(max(56, metrics.horizontalAdvance("100") + 18), 2 * arrow_height + 2)
        spin_grp = QHBoxLayout()
        spin_grp.setContentsMargins(0, 0, 0, 0)
        spin_grp.setSpacing(3)
        spin_grp.addWidget(self.spin)

        self._btn_up = None
        if not is_default:
            self._btn_up = RepeatButton("▲", lambda: self.spin.setValue(min(100, self.spin.value() + 1)))
            self._btn_up.setFixedSize(arrow_width, arrow_height)
            self._btn_up.setStyleSheet(btn_style)
            self._btn_up.setCursor(Qt.PointingHandCursor)

            btn_dn = RepeatButton("▼", lambda: self.spin.setValue(max(0, self.spin.value() - 1)))
            btn_dn.setFixedSize(arrow_width, arrow_height)
            btn_dn.setStyleSheet(btn_style)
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

        if is_default:
            self._update_color()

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
            default_row._update_color()
            self._sync_up_buttons(locked=(new_default == 0))
        if self._change_callback is not None:
            self._change_callback()

    def _update_color(self):
        color = GREEN if self.spin.value() == 100 else FG
        self.spin.setStyleSheet(f"""
            QSpinBox {{
                background: {DARK}; color: {color};
                border: 1px solid {MUTED};
                border-radius: 4px;
                font-family: Consolas; font-size: 12pt;
                padding: 2px 6px;
            }}
            QSpinBox::up-button   {{ width: 0px; }}
            QSpinBox::down-button {{ width: 0px; }}
        """)

    def _sync_up_buttons(self, locked: bool):
        btn_style_disabled = f"""
            QPushButton {{
                background: #222222; color: {MUTED};
                border: none; border-radius: 3px;
                font-size: 10pt; padding: 0px;
            }}
        """
        btn_style_normal = f"""
            QPushButton {{
                background: {ACC}; color: #111111;
                border: none; border-radius: 3px;
                font-size: 10pt; padding: 0px;
            }}
            QPushButton:hover   {{ background: #eae8eb; }}
            QPushButton:pressed {{ background: #22cc00; }}
        """
        for row in self._rows:
            if row._btn_up is not None:
                row._btn_up.set_locked(locked, btn_style_disabled, btn_style_normal)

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
        ink = QColor(ACC if self.isEnabled() else MUTED)
        p.setPen(QPen(QColor("#444444"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(3, 3, 38, 38, 240 * 16, -300 * 16)
        p.setPen(QPen(ink, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(3, 3, 38, 38, 240 * 16, -3 * self.value() * 16)
        p.setBrush(QColor("#202522"))
        p.setPen(QPen(ink if self.hasFocus() else QColor("#555555"), 1))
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
            button.setStyleSheet(f"""
                QPushButton {{ color: #bbb; background: #181818; border: 1px solid #444;
                    border-radius: 5px; font: 10pt Consolas; }}
                QPushButton:hover {{ border-color: {ACC}; }}
                QPushButton:checked {{ color: #111; background: {ACC}; border-color: {ACC}; }}
                QPushButton:disabled {{ background: #222; border-color: #333; color: #666; }}
            """)
            button.ensurePolished()
            metrics = button.fontMetrics()
            button.setFixedSize(max(69, metrics.horizontalAdvance("Random") + 16),
                                max(28, metrics.height() + 8))
            modes.addButton(button)
            layout.addWidget(button)
        fixed = "fixed_percent" in ctrl
        (self.fixed if fixed else self.random).setChecked(True)
        self.dial = PositionDial(ctrl.get("fixed_percent", 50))
        self.dial.setAccessibleName(ctrl["label"] + " position (%)")
        self.readout = QLabel()
        self.readout.setAlignment(Qt.AlignCenter)
        self.readout.setStyleSheet(f"color: {ACC}; font: bold 11pt Consolas;")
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

class ControlCard(QFrame):
    def __init__(self, ctrl: dict, change_callback=None, *, locked=False):
        super().__init__()
        self._ctrl            = ctrl
        self.locked = locked
        self._pos_rows: list[PositionRow] = []
        self._change_callback = change_callback

        self.setObjectName("panel")
        self.setStyleSheet(f"QFrame#panel {{ background: rgba(24, 26, 25, 203); border-radius: 6px; }}")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 6, 8)
        outer.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)

        self.chk = QCheckBox()
        self.chk.setChecked(ctrl.get("enabled", True))
        self.chk.setStyleSheet(f"""
            QCheckBox::indicator {{
                width: 18px; height: 18px;
                border: 2px solid {MUTED};
                border-radius: 3px;
                background: {DARK};
            }}
            QCheckBox::indicator:checked {{
                background: {ACC};
                border: 2px solid {ACC};
                image: none;
            }}
            QCheckBox::indicator:unchecked {{
                background: #1a0000;
                border: 2px solid #c0392b;
                image: none;
            }}
        """)
        if locked:
            self.chk.setChecked(False)
            self.chk.setEnabled(False)
            self.chk.setStyleSheet("QCheckBox::indicator { width: 20px; height: 20px; "
                                   "background: #282828; border: 1px solid #555; border-radius: 4px; }")
        else:
            self.chk.stateChanged.connect(self._on_toggle)
        top.addWidget(self.chk)

        lbl = QLabel(abbreviate_label(ctrl["label"]))
        lbl.setStyleSheet(f"color: {FG}; font-size: 12pt; "
                           f"font-family: Consolas; font-weight: bold; background: transparent;")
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
        top.addWidget(lbl, 1)

        if locked:
            note = QLabel("Locked")
            note.setStyleSheet("color: #bbb; font: 10pt Consolas; padding: 4px;")
            self.setToolTip("Protected control. DSR sends no command.")
            top.addWidget(note)
            outer.addLayout(top)
            return

        t = ctrl["type"]
        if t == "continuous":
            self.knob = KnobEditor(ctrl, change_callback)
            top.addWidget(self.knob)
        outer.addLayout(top)

        self._body = QVBoxLayout()
        self._body.setContentsMargins(26, 0, 0, 0)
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
        if defaults and defaults[0]["weight"] == 0:
            self._pos_rows[-1]._sync_up_buttons(locked=True)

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
                item.widget().setStyleSheet(item.widget().styleSheet())

    def is_valid(self) -> tuple[bool, str]:
        if self.locked or self._ctrl["type"] not in ("discrete", "select_one"):
            return True, ""
        total = sum(r.get_weight() for r in self._pos_rows)
        if total != 100:
            return False, self._ctrl["label"]
        return True, ""

    def flush_to_data(self):
        if self.locked:
            return
        if self._ctrl["type"] in ("discrete", "select_one"):
            positions = self._ctrl["positions"]
            # _pos_rows are ordered non-defaults first, then defaults.
            # Match by label to avoid index mismatch.
            label_to_weight = {r._pos["label"]: r.get_weight() for r in self._pos_rows}
            for p in positions:
                if p["label"] in label_to_weight:
                    p["weight"] = label_to_weight[p["label"]]


# ── AircraftSettingsDialog ────────────────────────────────────────────────────

class AircraftSettingsDialog(QDialog):
    def __init__(self, aircraft_key: str | None, scripts_dir: str | None = None,
                 parent=None):
        super().__init__(parent)
        self._dirty = False
        self._key         = aircraft_key
        self._scripts_dir = scripts_dir
        self._cards: list[ControlCard] = []

        self.setWindowTitle("DCS Switch Randomizer — Settings")
        screen = QApplication.desktop().availableGeometry()
        self.setFixedSize(min(800, screen.width()), min(1280, screen.height()))
        self.setStyleSheet(f"QDialog {{ background: transparent; }}")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)

        # Arka plan görseli
        _this_dir = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                                   else os.path.abspath(__file__))
        bg_path = os.path.join(_this_dir, "DSR", "right-side-bg.png")
        self._bg_pixmap = QPixmap(bg_path) if os.path.isfile(bg_path) else None

        # Placeholder modu — uygulama açılışında hiçbir uçak seçilmemiş
        if aircraft_key is None:
            self._build_placeholder_ui()
            return

        # DÜZELTME: scripts_dir'i load_metadata'ya ilet — kaydedilmiş ayarlar orada
        self._meta = load_metadata(aircraft_key, scripts_dir)
        if self._meta is None:
            self._show_no_metadata()
            return

        self._build_ui()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self._bg_pixmap and not self._bg_pixmap.isNull():
            scaled = self._bg_pixmap.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (scaled.width()  - self.width())  // 2
            y = (scaled.height() - self.height()) // 2
            painter.fillRect(self.rect(), QColor(BG))
            painter.setOpacity(0.18)
            painter.drawPixmap(-x, -y, scaled)
            painter.setOpacity(1.0)
        super().paintEvent(event)

    def load_aircraft(self, aircraft_key: str | None, scripts_dir: str | None = None):
        """Mevcut dialog penceresini yeni uçakla yeniden doldur. None → placeholder."""
        self._dirty = False
        self._key         = aircraft_key
        self._scripts_dir = scripts_dir if scripts_dir is not None else self._scripts_dir
        self._cards       = []

        # Mevcut layout'u temizle
        old_layout = self.layout()
        if old_layout:
            while old_layout.count():
                item = old_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            QWidget().setLayout(old_layout)

        if aircraft_key is None:
            self._build_placeholder_ui()
            return

        self._meta = load_metadata(aircraft_key, self._scripts_dir)
        if self._meta is None:
            self._show_no_metadata()
            return
        self._build_ui()

    def _build_placeholder_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Başlık çubuğu
        tb = DragBar()
        tb.setMinimumHeight(40)
        tb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        tb.setStyleSheet("background: transparent;")
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(16, 0, 8, 0)

        title_lbl = QLabel("Switch Settings")
        title_lbl.setStyleSheet(
            f"color: {FG}; font-family: Consolas; font-size: 10pt; background: transparent;")
        title_lbl.setWordWrap(True)
        tb_lay.addWidget(title_lbl, 1)

        root.addWidget(tb)

        # Divider
        div = QFrame(); div.setFixedHeight(1)
        div.setStyleSheet(f"background: #222222;")
        root.addWidget(div)

        # Ortalanmış mesaj
        body = QWidget()
        body.setStyleSheet(f"background: transparent;")
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(32, 0, 32, 0)
        body_lay.setSpacing(0)

        hint = QLabel("Click the gear icon next to an aircraft\nto configure its switch settings.")
        hint.setStyleSheet(
            f"color: {WHITE}; font-family: Consolas; font-size: 13pt; background: transparent;")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)

        status_title = QLabel("CURRENT TESTING STATUS")
        status_title.setStyleSheet(
            "color: #e74c3c; font-family: Consolas; font-size: 11pt; "
            "font-weight: bold; background: transparent;")
        status_title.setAlignment(Qt.AlignCenter)

        notice = QLabel(
            'New profiles use local DCS definitions or published DCS-BIOS mappings. '
            'In-cockpit testing is pending.<br><br>'
            'Hover over a control name to see its commands and arguments. '
            'F-14A and F-14B share settings. Locked controls are always skipped. Select Fixed to set a knob position, '
            'then drag its dial or use the arrow keys.<br><br>'
            'Please report any incorrect switch mappings, naming errors, or unexpected '
            'randomization behavior by opening an issue on '
            '<a href="https://github.com/onur-karabiber/dcs-switch-randomizer/issues" '
            'style="color:#4ea3ff; text-decoration:underline;">GitHub</a>.')
        notice.setTextFormat(Qt.RichText)
        notice.setOpenExternalLinks(True)
        notice.setStyleSheet(
            "color: #e74c3c; font-family: Consolas; font-size: 10pt; background: transparent;")
        notice.setAlignment(Qt.AlignLeft)
        notice.setWordWrap(True)

        body_lay.addStretch()
        body_lay.addWidget(hint)
        body_lay.addSpacing(32)
        body_lay.addWidget(status_title, alignment=Qt.AlignHCenter)
        body_lay.addSpacing(14)
        body_lay.addWidget(notice)
        body_lay.addStretch()

        root.addWidget(body, stretch=1)

    def _show_no_metadata(self):
        lay = QVBoxLayout(self)
        lbl = QLabel(f"No metadata found for '{self._key}'.\n\n"
                     f"Expected: {self._key}.json next to this script.")
        lbl.setStyleSheet(f"color: {HL}; font-family: Consolas; font-size: 12pt;")
        lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(lbl)
        btn = QPushButton("Close")
        btn.clicked.connect(self.reject)
        lay.addWidget(btn)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Başlık çubuğu ─────────────────────────────────────────────────
        tb = DragBar()
        tb.setMinimumHeight(40)
        tb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        tb.setStyleSheet("background: transparent;")
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(16, 0, 8, 0)

        title_lbl = QLabel(
            f"{self._meta.get('display_name', self._key)}  —  Switch Settings")
        title_lbl.setStyleSheet(
            f"color: {FG}; font-family: Consolas; font-size: 11pt; background: transparent;")
        title_lbl.setWordWrap(True)
        tb_lay.addWidget(title_lbl, 1)
        if self._meta.get("bios_module"):
            source = QLabel("DCS-BIOS  /  BETA")
            source.setStyleSheet(f"color: {ACC}; font: 10pt Consolas;")
            source.setToolTip("Published mappings only. In-cockpit testing pending.")
            tb_lay.addWidget(source)

        cls_btn = QPushButton("✕")
        cls_btn.setFixedSize(32, 32)
        cls_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {MUTED};
                          font-size: 13pt; border: none; }}
            QPushButton:hover {{ background: #1a0000; color: #e74c3c; }}
        """)
        cls_btn.setCursor(Qt.PointingHandCursor)
        cls_btn.clicked.connect(self._cancel)
        tb_lay.addWidget(cls_btn)

        root.addWidget(tb)

        # Divider
        div1 = QFrame(); div1.setFixedHeight(1)
        div1.setStyleSheet(f"background: #222222;")
        root.addWidget(div1)

        # ── Scroll area ────────────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setStyleSheet(SCROLL_AREA_STYLE)

        inner = QWidget()
        inner.setStyleSheet(f"background: transparent;")
        inner.setAttribute(Qt.WA_TranslucentBackground)
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(16, 12, 16, 12)
        inner_lay.setSpacing(8)

        controls = self._meta.get("controls", [])
        for ctrl in controls:
            card = ControlCard(ctrl, change_callback=self._mark_pending,
                               locked=is_locked(self._meta["aircraft"], ctrl))
            self._cards.append(card)
            inner_lay.addWidget(card)

        inner_lay.addStretch()
        scroll.setWidget(inner)
        root.addWidget(scroll)

        # Divider
        div2 = QFrame(); div2.setFixedHeight(1)
        div2.setStyleSheet(f"background: #222222;")
        root.addWidget(div2)

        # ── Alt butonlar ───────────────────────────────────────────────────
        bottom = DragBar()
        self._bottom = bottom
        bottom.setStyleSheet("background: transparent;")
        bot_lay = QHBoxLayout(bottom)
        bot_lay.setContentsMargins(16, 10, 16, 10)
        bot_lay.setSpacing(8)

        self._status_lbl = QLabel("")
        self._status_lbl.setWordWrap(True)
        self._status_lbl.setStyleSheet(
            f"color: {MUTED}; font-family: Consolas; font-size: 10pt; background: transparent;")
        bot_lay.addWidget(self._status_lbl)
        bot_lay.addStretch()

        for text, style, slot in [
            ("Close",         "secbtn", self._cancel),
            ("Save && Apply", "apply",  self._save),   # [3] && = literal &
        ]:
            btn = QPushButton(text)
            btn.setMinimumHeight(40)
            btn.setMinimumWidth(150)
            btn.setCursor(Qt.PointingHandCursor)
            if style == "apply":
                btn.setStyleSheet(f"""
                    QPushButton {{ background: transparent; color: {FG};
                        font-family: Consolas; font-size: 12pt; font-weight: bold;
                        border: 1px solid {ACC}; border-radius: 6px; padding: 0 16px; }}
                    QPushButton:hover {{ background: rgba(154,230,155,0.12); }}
                    QPushButton:pressed {{ background: rgba(154,230,155,0.25); }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{ background: transparent; color: {WHITE};
                        font-family: Consolas; font-size: 12pt;
                        border: 1px solid #333333; border-radius: 6px; padding: 0 16px; }}
                    QPushButton:hover {{ background: rgba(34,34,34,0.5); border: 1px solid {ACC}; }}
                """)
            btn.clicked.connect(slot)
            bot_lay.addWidget(btn)
            if style == "apply":
                self._btn_save = btn
            else:
                self._btn_cancel = btn

        root.addWidget(bottom)

    # ── Pending state ─────────────────────────────────────────────────────────

    def _mark_pending(self):
        """Bir parametre değişti — Save & Apply butonunu amber renge boyar."""
        self._dirty = True
        btn = getattr(self, "_btn_save", None)
        if btn is not None:
            btn.setStyleSheet(f"""
                QPushButton {{ background: #ebd805; color: #111111;
                    font-family: Consolas; font-size: 12pt; font-weight: bold;
                    border: none; border-radius: 6px; padding: 0 16px; }}
                QPushButton:hover   {{ background: #d4a017; }}
                QPushButton:pressed {{ background: #8b6508; }}
            """)
        cancel_btn = getattr(self, "_btn_cancel", None)
        if cancel_btn is not None:
            cancel_btn.setText("Cancel")
        self._status("Click Save & Apply to save changes.", "#f0c040")

    def _clear_pending(self):
        """Kayıt tamamlandı — Save & Apply butonunu normal stiline döndür."""
        self._dirty = False
        btn = getattr(self, "_btn_save", None)
        if btn is not None:
            btn.setStyleSheet(f"""
                QPushButton {{ background: transparent; color: {ACC};
                    font-family: Consolas; font-size: 12pt; font-weight: bold;
                    border: 1px solid {ACC}; border-radius: 6px; padding: 0 16px; }}
                QPushButton:hover   {{ background: rgba(154,230,155,0.12); }}
                QPushButton:pressed {{ background: rgba(154,230,155,0.25); }}
            """)
        cancel_btn = getattr(self, "_btn_cancel", None)
        if cancel_btn is not None:
            cancel_btn.setText("Close")

    # ── Save ──────────────────────────────────────────────────────────────────

    def confirm_leave(self):
        if not self._dirty:
            return True
        msg = QMessageBox(self)
        msg.setWindowTitle("Unsaved aircraft settings")
        msg.setText(f"Save changes to {self._meta['display_name']}?")
        msg.setStandardButtons(QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        msg.setDefaultButton(QMessageBox.Cancel)
        style_msgbox(msg)
        choice = msg.exec_()
        if choice == QMessageBox.Save:
            self._save()
            return not self._dirty
        return choice == QMessageBox.Discard

    def _save(self):
        try:
            self._save_impl()
        except Exception as e:
            import traceback
            print(f"[SAVE ERROR]\n{traceback.format_exc()}")
            try:
                self._status(f"Error: {e}", HL)
            except Exception:
                pass

    def _save_impl(self):
        errors = []
        for card in self._cards:
            card.flush_to_data()
            ok, label = card.is_valid()
            if not ok:
                errors.append(label)

        if errors:
            msg = QMessageBox(self)
            msg.setWindowTitle("Cannot Save — Weight Errors")
            msg.setIcon(QMessageBox.Warning)
            style_msgbox(msg)
            detail_lines = "\n".join(f"  • {name}" for name in errors)
            msg.setText(
                "The weights for the following switches do not add up to 100 %.\n"
                "Correct them before saving.\n\n" + detail_lines
            )
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec_()
            self._status(
                f"⚠  {len(errors)} switch{'es' if len(errors) > 1 else ''} with invalid weights — not saved.",
                HL)
            return

        if self._scripts_dir:
            write_profile(Path(self._scripts_dir) / "DSR", self._key, self._meta)
            self._clear_pending()
            self._status("Saved.", GREEN)
        else:
            print("\n" + "="*60)
            print(generate_lua(self._meta))
            print("="*60)
            self._status("Generated (test mode)", MUTED)

    def reject(self):
        p = self.parent()
        if p is not None and hasattr(p, "_persistent_settings_dlg"):
            self.load_aircraft(None)
        else:
            super().reject()

    def _cancel(self):
        self.reject()

    def _after_save(self):
        # Kalıcı mod: parent MainWindow — placeholder'a dön
        from PyQt5.QtWidgets import QWidget as _QW
        p = self.parent()
        if p is not None and hasattr(p, "_persistent_settings_dlg"):
            self.load_aircraft(None)
        else:
            self.accept()

    def _status(self, msg: str, color: str = MUTED):
        self._status_lbl.setStyleSheet(
            f"color: {color}; font-family: Consolas; font-size: 10pt; background: transparent;")
        self._status_lbl.setText(msg)


# ── Standalone test ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    dlg = AircraftSettingsDialog("fa18c", scripts_dir=None)
    dlg.show()
    sys.exit(app.exec_())
