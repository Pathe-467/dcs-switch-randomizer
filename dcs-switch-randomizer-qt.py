# dcs-switch-randomizer-qt.py v3.1.0
# PyQt5 port of DCS Switch Randomizer (DSR)
# Place this file next to the DSR\ folder.

import sys, os, shutil, json
from math import cos, radians, sin
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from installation_files import check_path, edit_files
from aircraft_settings import (ActiveWindowFrame, ControlCheckBox, DragBar, scroll_area_style,
                               SearchField, SettingsPanel, DEFAULT_THEME, THEMES, ThemeCombo,
                               CockpitPanel, PercentBar,
                               aircraft_label, widget_theme, search_key, SectionHeading,
                               generate_lua, merge_preferences, stage_profile, Prompt)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QSizePolicy,
    QFileDialog, QMessageBox, QAbstractButton,
    QDialog, QGridLayout, QCheckBox, QScrollArea, QProxyStyle, QStyle, QStyleOptionButton,
    QPlainTextEdit, QListView, QStyledItemDelegate
)
from PyQt5.QtCore import Qt, QEvent, QPoint, QPointF, QRectF, QSize, QSettings, QStandardPaths, QTimer
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap, QIcon, QPainterPath, QPen

# ── DPI awareness ─────────────────────────────────────────────────────────────
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

# ── Constants ─────────────────────────────────────────────────────────────────
APP_TITLE            = "DCS Switch Randomizer"
APP_VERSION_FALLBACK = "3.1.0"

AIRCRAFT = [
    ("F/A-18C Hornet",     "fa18c"),
    ("F-16C Viper",        "f16c"),
    ("F-5E (Remastered)",      "f5e"),
    ("F-4E Phantom II",    "f4e"),
    ("F-14A/B",            "f14b"),
    ("F-14B(U)",           "f14bu"),
    ("A-10C II",           "a10cii"),
    ("UH-1H Huey",         "uh1h"),
    ("MiG-21bis",          "mig21bis"),
    ("Spitfire LF Mk. IX / CW", "spitfirelfmkix"),
    ("A-10C Warthog",      "a10c"),
    ("AJS 37 Viggen",      "ajs37"),
    ("MiG-29 Fulcrum",     "mig29"),
    ("F-100D Super Sabre", "f100d"),
    ("TF-51D Mustang",     "tf51d"),
    # Additional profiles from published cockpit mappings.
    ("AH-64D Apache", "ah64d"),
    ("Bf 109 K-4", "bf109k4"),
    ("C-101CC / EB", "c101"),
    (aircraft_label("C-130J-30"), "c130j"),
    ("CH-47F Chinook", "ch47f"),
    ("Christen Eagle II", "ceii"),
    ("F-15E Strike Eagle", "f15e"),
    ("F-86F Sabre", "f86f"),
    ("F4U-1D Corsair", "f4u1d"),
    ("Fw 190 A-8", "fw190a8"),
    ("Fw 190 D-9", "fw190d9"),
    ("I-16", "i16"),
    ("JF-17 Thunder", "jf17"),
    ("Ka-50 / Ka-50 III", "ka50"),
    ("L-39C / ZA", "l39"),
    ("La-7", "la7"),
    ("M-2000C", "m2000c"),
    ("MB-339A / PAN", "mb339"),
    ("Mi-24P Hind", "mi24p"),
    ("Mi-8MTV2", "mi8mt"),
    ("MiG-15bis", "mig15bis"),
    ("MiG-19P", "mig19p"),
    ("Mirage F1", "miragef1"),
    ("Mosquito FB Mk. VI", "mosquito"),
    ("OH-58D Kiowa Warrior", "oh58d"),
    ("P-47D Thunderbolt", "p47d"),
    ("P-51D Mustang", "p51d"),
    ("SA342 Gazelle", "sa342"),
    ("Yak-52", "yak52"),
]

PROFILE_KEYS = [key for _, key in AIRCRAFT]
DEFAULT_KEYS = []

DCS_FOLDER_NAMES = ["DCS", "DCS.openbeta"]
PRESERVE_CUSTOM_PROFILES = {"fa18c", "f16c", "f4e"}

if getattr(sys, "frozen", False):
    THIS_DIR = os.path.dirname(sys.executable)
else:
    THIS_DIR = os.path.dirname(os.path.abspath(__file__))
LUA_SRC_DIR = os.path.join(THIS_DIR, "DSR")

# ── Palette ───────────────────────────────────────────────────────────────────
BG    = "#111111"
PANEL = "#222222"
TB    = "#0a0a0a"
HL    = "#9ae69b"
ACC   = "#9ae69b"
FG    = "#ffffff"
MUTED = "#777777"
GREEN = "#9ae69b"

# ── Version helpers ───────────────────────────────────────────────────────────
def read_version(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return None

def exe_version():
    v = read_version(os.path.join(THIS_DIR, "version.txt"))
    return v if v else APP_VERSION_FALLBACK

def installed_version(scripts_dir):
    return read_version(os.path.join(scripts_dir, "DSR", "version.txt"))

APP_VERSION = exe_version()

# ── Export.lua helpers ────────────────────────────────────────────────────────
CR_BLOCK_START = "-- [DSR:begin]"
CR_BLOCK_END   = "-- [DSR:end]"

def build_cr_block(selected_keys):
    dofiles = "\n".join(
        f'    dofile(base .. "{key}.lua")'
        for key in PROFILE_KEYS if key in selected_keys
    )
    return f"""{CR_BLOCK_START}
local cr_status, cr_err = pcall(function()
    local lfs = require('lfs')
    local base = lfs.writedir() .. "Scripts\\\\DSR\\\\"
    dofile(base .. "core.lua")
{dofiles}
end)
if not cr_status then
    log.write("DCS_SWITCH_RANDOMIZER", log.ERROR, "Load failed: " .. tostring(cr_err))
end
{CR_BLOCK_END}"""

def build_fresh_export_lua(selected_keys):
    return build_cr_block(selected_keys) + "\n"

ORIGIN = "DSR/export_origin.json"
EXPORT_FILES = ("Export.lua", "Export.lua.stock_backup", ORIGIN)
CONFIG = "DSR/gui_config.json"
LEGACY_KEYS = ("f14a", "a10a", "su33", "su25t", "f15ex")


def profile_files(keys, defaults=False):
    for key in keys:
        yield f"DSR/{key}.json"
        yield f"DSR/{key}.lua"
        if defaults:
            yield f"DSR/json_defaults/{key}.json"


INSTALL_FILES = [*profile_files(PROFILE_KEYS + list(LEGACY_KEYS), True),
                 "DSR/core.lua", CONFIG, "DSR/version.txt"]


def split_export(raw):
    """Locate one complete DSR block without decoding or normalizing other hooks."""
    bom = b"\xef\xbb\xbf"
    offset = len(bom) if raw.startswith(bom) else 0
    start = end = None
    for line in raw[offset:].splitlines(keepends=True):
        marker = line.strip()
        if any(m.encode() in marker and m.encode() != marker for m in (CR_BLOCK_START, CR_BLOCK_END)):
            raise ValueError("Ambiguous DSR marker in Export.lua. File left unchanged.")
        if marker == CR_BLOCK_START.encode():
            if start is not None:
                raise ValueError("Duplicate DSR block in Export.lua. File left unchanged.")
            start = offset
        offset += len(line)
        if marker == CR_BLOCK_END.encode():
            if start is None or end is not None:
                raise ValueError("Unexpected DSR end marker in Export.lua. File left unchanged.")
            end = offset
    if start is None:
        return raw, b"", b""
    if end is None:
        raise ValueError("Missing DSR end marker in Export.lua. File left unchanged.")
    # Do not remove third-party statements inserted between our markers.
    lines = [line.strip() for line in raw[start:end].splitlines() if line.strip()]
    template = [line.strip() for line in build_cr_block([]).encode().splitlines() if line.strip()]
    allowed = {f'dofile(base .. "{key}.lua")'.encode() for key in (*PROFILE_KEYS, *LEGACY_KEYS)}
    if (len(lines) < len(template) or lines[:5] != template[:5] or lines[-5:] != template[5:]
            or any(line not in allowed for line in lines[5:-5])):
        raise ValueError("Unrecognized code inside the DSR block in Export.lua. File left unchanged.")
    return raw[:start], raw[start:end], raw[end:]


def active_profile_keys(block):
    """Read only the DSR block already validated by split_export."""
    active = {key for key in PROFILE_KEYS if f'"{key}.lua"'.encode() in block}
    if b'"f14a.lua"' in block:
        active.add("f14b")
    return active


def update_export(scripts, selected, *, persist=False, profiles=None, pause=False):
    if set(selected) - set(PROFILE_KEYS):
        raise ValueError("Unknown aircraft selection")
    profiles = profiles or {}
    if set(profiles) - set(PROFILE_KEYS):
        raise ValueError("Unknown aircraft profile")
    names = [*EXPORT_FILES, *profile_files(profiles)]
    if persist or pause:
        names.append(CONFIG)
    with edit_files(scripts, names) as work:
        if pause:
            # Capture the active set, even when gui_config.json is missing or stale.
            block = split_export((work / "Export.lua").read_bytes())[1]
            if not block or selected or profiles:
                raise ValueError("Cannot pause without an active DSR block.")
            save_config(work, active_profile_keys(block), paused=True)
        for key, data in profiles.items():
            stage_profile(work / "DSR", key, data)
        _stage_export(work, selected)
        if persist and not pause:
            save_config(work, selected)


def _stage_export(scripts, selected):
    """Change only our block. A stale stock backup must never displace newer hooks."""
    path = Path(export_lua_path(scripts))
    backup = Path(backup_path(scripts))
    exists = path.is_file()
    raw = path.read_bytes() if exists else b""
    if b"\0" in raw:
        raise ValueError("Unsupported Export.lua encoding. File left unchanged.")
    before, old, after = split_export(raw)
    origin = Path(scripts) / ORIGIN
    state = read_profile(origin) if origin.exists() else {}
    if origin.exists() and state.get("format") != "DSR-export-1":
        raise ValueError(f"Unexpected file {ORIGIN}. No changes made.")
    if selected:
        if exists and not old and not backup.exists():
            shutil.copy2(path, backup)
        eol = b"\r\n" if b"\r\n" in raw else b"\n"
        if before not in (b"", b"\xef\xbb\xbf") and not before.endswith((b"\n", b"\r")):
            before += eol
        if not old:
            # A stock backup may be years older than the current file.
            state = {"format": "DSR-export-1", "created": not exists,
                     "prefix": sha256(before).hexdigest(), "added": len(before) - len(raw)}
            origin.parent.mkdir(exist_ok=True)
            origin.write_text(json.dumps(state), encoding="utf8")
        block = build_fresh_export_lua(selected).encode("utf8").replace(b"\n", eol)
        updated = before + block + after
    else:
        updated = before + after
        if old and not after and state.get("prefix") == sha256(before).hexdigest():
            count = state.get("added")
            if count in (1, 2) and before[-count:] in (b"\r\n", b"\n"):
                updated = before[:-count]
        if origin.exists():
            origin.unlink()
        if old and not updated and state.get("created", not backup.exists()):
            path.unlink()
            return

    if updated == raw:
        return
    path.write_bytes(updated)


def find_dcs_scripts_dirs():
    saved_games = os.path.join(
        os.environ.get("USERPROFILE", os.path.expanduser("~")), "Saved Games")
    found = []
    for name in DCS_FOLDER_NAMES:
        dcs_dir = os.path.join(saved_games, name)
        if os.path.isdir(dcs_dir):
            found.append(os.path.join(dcs_dir, "Scripts"))
    return found

def lua_files_in_src():
    if not os.path.isdir(LUA_SRC_DIR):
        return []
    return [f for f in os.listdir(LUA_SRC_DIR) if f.endswith(".lua")]

def read_profile(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_profile(data, factory, filename):
    """Validate preferences before merging. Never take device commands from backups."""
    allowed = {factory["aircraft"], *factory.get("aliases", [])}
    if data.get("aircraft") not in allowed or not isinstance(data.get("controls"), list):
        raise ValueError(f"Invalid aircraft profile: {filename}")
    seen = set()
    expected = {c["id"] for c in factory["controls"]}
    for c in data["controls"]:
        key = c["id"]
        if (not isinstance(key, str) or key in seen or not isinstance(c.get("enabled", True), bool)
                or c.get("type") not in ("continuous", "discrete", "select_one")):
            raise ValueError(f"Invalid or duplicate control in {filename}: {key}")
        seen.add(key)
        if "fixed_percent" in c and (c["type"] != "continuous"
                or type(c["fixed_percent"]) is not int or not 0 <= c["fixed_percent"] <= 100):
            raise ValueError(f"Invalid knob in {filename}: {key}")
        if c["type"] == "continuous":
            continue
        positions = c["positions"]
        weights = {p["label"]: p["weight"] for p in positions}
        # v3.0.1 A-10C II wheels repeated identical labels on wraparound.
        legacy_wheel = (factory["aircraft"] == "A-10C_2" and
                        (key.endswith("_a10c") or key == "preset_channel_selector"))
        if (sum(weights.values()) != 100 or
                (len(weights) != len(positions) and not legacy_wheel) or
                any(type(p["weight"]) is not int or not 0 <= p["weight"] <= 100
                    or weights[p["label"]] != p["weight"] for p in positions)):
            raise ValueError(f"Invalid position weights in {filename}: {key}")
    if not seen.intersection(expected):
        raise ValueError(f"No matching controls in {filename}")


def prepare_profile(key, source=None, defaults=None):
    factory = read_profile(Path(LUA_SRC_DIR) / f"{key}.json")
    validate_profile(factory, factory, key)
    if source is None:
        return factory
    previous = read_profile(defaults) if defaults and defaults.is_file() else None
    saved = read_profile(source)
    validate_profile(saved, factory, source.name)
    if previous is not None:
        validate_profile(previous, factory, defaults.name)
    if key == "f14b" and saved["aircraft"] in factory["aliases"]:
        saved["aircraft"] = factory["aircraft"]
    if key == "f4e":
        migrate_iff(saved, previous)
    return merge_preferences(factory, saved, previous)


def migrate_iff(saved, previous):
    """Merge the old two writes to device 4/3005, retaining user edits by label."""
    controls = {c["id"]: c for c in saved["controls"]}
    first, last = controls.get("iff_master_mode"), controls.get("select_master_mode")
    if not last:
        return
    baseline = {c["id"]: c for c in (previous or {}).get("controls", [])}
    def weights(control):
        return {p["label"]: p["weight"] for p in control.get("positions", [])}

    # The last enabled control used to override the earlier draw. Prefer a
    # single customized distribution over the other entry's factory settings.
    if first and first.get("enabled", True):
        before = baseline.get("iff_master_mode", {})
        after = baseline.get("select_master_mode", {})
        first_stock = weights(before) or dict(OFF=87, SBY=7, NOR=4, EMER=1, LOW=1)
        last_stock = weights(after) or dict(OFF=70, SBY=15, NOR=8, LOW=5, EMER=2)
        if not last.get("enabled", True) or (weights(first) != first_stock and weights(last) == last_stock):
            return
    saved["controls"] = [c for c in saved["controls"] if c is not first]
    last["id"] = "iff_master_mode"
    if previous:
        previous["controls"] = [c for c in previous["controls"] if c["id"] != "iff_master_mode"]



def tomcat_source(folder):
    """Prefer the existing B profile unless only the A profile was customized."""
    a, b = folder / "f14a.json", folder / "f14b.json"
    if not a.is_file():
        return b
    if not b.is_file():
        return a
    defaults = folder / "json_defaults"
    if (defaults / b.name).is_file() and (defaults / a.name).is_file():
        if ("aliases" not in read_profile(b)
                and read_profile(b) == read_profile(defaults / b.name)
                and read_profile(a) != read_profile(defaults / a.name)):
            return a
    return b


# Pre-dev.5 factory scripts, normalized to LF. Preserve third-party Lua edits.
# F-16C includes both the original and the earlier Master Arm correction.
LEGACY_STOCK = {
    "f16c": {
        "8778d4686c67b4f0e187504b8846769e1de4404f4224212ca8777c8a73df4e65",
        "3e62ae9b1470aade2158ca92b850598e5a77434844aeea6d8e6112c9fa45b6de",
    },
    "fa18c": {"aae29151f1eeb64941890d233a0b3b939f94f0cbcbb2e9fafc91dfb9c1e3368f"},
    "f4e": {"2ee5bd69df0ac51dd6a0dba63d20cf514ee7545fe531fd5fb97d534be1ef3eb5"},
}


def stock_or_generated(key, script, saved):
    if not script.is_file():
        return True
    normalized = script.read_bytes().replace(b"\r\n", b"\n")
    if sha256(normalized).hexdigest() in LEGACY_STOCK[key]:
        return True
    if not saved.is_file():
        return False
    return normalized == generate_lua(read_profile(saved)).encode("utf8")


def require_dsr_core(path):
    if b"DCS Switch Randomizer (DSR)" not in path.read_bytes()[:512]:
        raise ValueError("Unrecognized DSR/core.lua. No files changed.")


def known_script(script):
    header = script.read_bytes()[:512]
    return b"DCS Switch Randomizer" in header or b"CockpitRandomizer" in header


def check_destination(scripts):
    scripts = Path(scripts)
    check_path(scripts, directory=True)
    check_path(scripts / "DSR", directory=True)
    if scripts.name.lower() != "scripts" or (scripts.parent / "autoupdate.cfg").exists():
        raise ValueError("Select the Scripts folder in your DCS Saved Games directory.")
    if (scripts / "DSR").resolve() == Path(LUA_SRC_DIR).resolve():
        raise ValueError("Run DSR from a separate folder outside Scripts.")


def copy_lua_files(dst_scripts, *, install=False):
    scripts = Path(dst_scripts)
    check_destination(scripts)
    with edit_files(scripts, [*INSTALL_FILES, *EXPORT_FILES], "install" if install else "update") as work:
        root = work / "DSR"
        core = root / "core.lua"
        if core.exists():
            require_dsr_core(core)
        else:
            # Recover paired legacy preferences even when the old engine is missing.
            # A lone same-name file is insufficient evidence of a DSR install.
            paired = set()
            for key in (*PROFILE_KEYS, "f14a"):
                profile = root / f"{key}.json"
                defaults = root / "json_defaults" / profile.name
                if profile.exists() and defaults.exists():
                    prepare_profile("f14b" if key == "f14a" else key, profile, defaults)
                    paired.update((profile, defaults))
            for name in INSTALL_FILES:
                path = work / name
                if path.exists() and path not in paired:
                    raise ValueError(f"Existing file {name} found without a DSR installation. "
                                     "Move the existing files to a safe location before installing.")
        export = work / "Export.lua"
        block = split_export(export.read_bytes())[1] if export.exists() else b""
        _stage_install(work)
        if install and not (work / CONFIG).exists():
            save_config(work, active_profile_keys(block))


def _stage_install(dst_scripts):
    src = Path(LUA_SRC_DIR)
    dst = Path(dst_scripts) / "DSR"
    dst.mkdir(parents=True, exist_ok=True)
    defaults = Path(json_defaults_dir(dst_scripts))
    pending = {}
    for key in PROFILE_KEYS:
        name = f"{key}.json"
        saved = tomcat_source(dst) if key == "f14b" else dst / name
        script = dst / f"{key}.lua"
        if key not in PRESERVE_CUSTOM_PROFILES and script.is_file() and not known_script(script):
            raise ValueError(f"Unrecognized custom script: {script.name}. Move it before updating.")
        if key in PRESERVE_CUSTOM_PROFILES:
            prepare_profile(key)
            if not saved.is_file():
                shutil.copy2(src / name, saved)
                if not script.is_file():
                    shutil.copy2(src / script.name, script)
                    continue
            if not stock_or_generated(key, script, saved):
                continue
        pending[key] = prepare_profile(key, saved if saved.exists() else None, defaults / saved.name)

    for key, data in pending.items():
        stage_profile(dst, key, data)
    require_dsr_core(src / "core.lua")
    shutil.copy2(src / "core.lua", dst / "core.lua")
    save_json_defaults(dst_scripts)
    (dst / "version.txt").write_text(exe_version(), encoding="utf8")


def is_installed(scripts_dir):
    return os.path.isfile(os.path.join(scripts_dir, "DSR", "core.lua"))

def config_path(scripts_dir):
    return os.path.join(scripts_dir, "DSR", "gui_config.json")

def backup_path(scripts_dir):
    return os.path.join(scripts_dir, "Export.lua.stock_backup")

def json_defaults_dir(scripts_dir):
    """Fabrika JSON ayarlarının saklandığı dizin."""
    return os.path.join(scripts_dir, "DSR", "json_defaults")

def save_json_defaults(scripts_dir):
    """LUA_SRC_DIR'deki orijinal JSON'ları json_defaults klasörüne kopyalar."""
    src_dir = LUA_SRC_DIR
    dst_dir = json_defaults_dir(scripts_dir)
    os.makedirs(dst_dir, exist_ok=True)
    json_files = [f"{key}.json" for key in PROFILE_KEYS]
    for fname in json_files:
        shutil.copy2(os.path.join(src_dir, fname), os.path.join(dst_dir, fname))
    return len(json_files)

def export_lua_path(scripts_dir):
    return os.path.join(scripts_dir, "Export.lua")

def load_config(scripts_dir):
    p = config_path(scripts_dir)
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                if isinstance(cfg.get("selected"), list) and all(isinstance(k, str) for k in cfg["selected"]):
                    return cfg
        except Exception:
            pass
    # Older installations can have an active hook but no saved selection.
    path = Path(export_lua_path(scripts_dir))
    try:
        check_path(path)
        if path.is_file():
            return {"selected": sorted(active_profile_keys(split_export(path.read_bytes())[1]))}
    except (OSError, ValueError):
        pass
    return {"selected": DEFAULT_KEYS.copy()}

def save_config(scripts_dir, selected_keys, *, paused=False):
    path = Path(config_path(scripts_dir))
    path.parent.mkdir(exist_ok=True)
    cfg = read_profile(path) if path.exists() else {}
    if not isinstance(cfg, dict) or (path.exists() and
            (not isinstance(cfg.get("selected"), list) or not all(isinstance(k, str) for k in cfg["selected"]))):
        raise ValueError("Invalid gui_config.json. Export.lua was not changed.")
    cfg["selected"] = sorted(selected_keys)
    if paused and selected_keys:
        cfg["paused"] = True
    else:
        cfg.pop("paused", None)
    path.write_text(json.dumps(cfg, indent=2), encoding="utf8")


def uninstall_files(scripts):
    check_destination(scripts)
    with edit_files(scripts, [*EXPORT_FILES, *INSTALL_FILES], "uninstall") as work:
        _stage_export(work, set())
        root = work / "DSR"
        core = root / "core.lua"
        if not core.exists():
            return
        require_dsr_core(core)
        for name in INSTALL_FILES:
            path = work / name
            if not path.exists():
                continue
            if path.suffix == ".lua" and path != core and not known_script(path):
                continue
            if path.name == "version.txt":
                version = path.read_bytes().strip().split(b"-")[0].split(b".")
                if len(version) != 3 or not all(part.isdigit() for part in version):
                    continue
            if path.suffix == ".json":
                try:
                    data = read_profile(path)
                    if name == CONFIG:
                        if not isinstance(data.get("selected"), list):
                            continue
                    elif not isinstance(data.get("controls"), list) or not data.get("aircraft"):
                        continue
                    elif path.stem in PROFILE_KEYS:
                        factory = read_profile(Path(LUA_SRC_DIR) / path.name)
                        if data["aircraft"] not in [factory["aircraft"], *factory.get("aliases", [])]:
                            continue
                except (ValueError, AttributeError):
                    continue
            path.unlink()
    for folder in ("DSR/json_defaults", "DSR"):
        try:
            (Path(scripts) / folder).rmdir()
        except OSError:
            pass  # Preserve unrelated files, including nested folders.


def restore_profiles(scripts, profiles, operation):
    with edit_files(scripts, profile_files(profiles), operation) as work:
        dst = work / "DSR"
        dst.mkdir(exist_ok=True)
        for key, data in profiles.items():
            saved = dst / f"{key}.json"
            script = dst / f"{key}.lua"
            if (operation == "import" and key in PRESERVE_CUSTOM_PROFILES
                    and script.exists() and saved.exists() and data == read_profile(saved)
                    and not stock_or_generated(key, script, saved)):
                continue
            stage_profile(dst, key, data)


# ── QSS ──────────────────────────────────────────────────────────────────────
STYLE = f"""
* {{ font-family: Consolas; }}
QWidget#main   {{ background-color: transparent; }}
QWidget#tb     {{ background-color: {TB}; }}
QFrame#panel   {{ background-color: rgba(17, 17, 17, 77); border-radius: 6px; }}
QFrame#div     {{ background-color: #222222; }}
QFrame#content {{ background-color: transparent; }}

QLabel          {{ background-color: transparent; color: {FG}; }}
QLabel#title    {{ color: {HL};    font-size: 19pt; font-weight: bold; }}
QLabel#ver      {{ color: {MUTED}; font-size: 10pt; }}
QLabel#sel      {{ color: {MUTED}; font-size: 14pt; }}
QLabel#appname  {{ color: {MUTED}; font-size: 10pt; }}
QLabel#status   {{ color: {MUTED}; font-size: 10pt; }}
QLabel#body     {{ color: {FG};    font-size: 13pt; }}
QLabel#head     {{ color: {FG};    font-size: 15pt; font-weight: bold; }}

QPushButton#closebtn {{ background:transparent; color:{FG}; font-family:Consolas; font-size:12pt; border:1px solid #333333; border-radius:6px; padding:8px 24px; }}
QPushButton#closebtn:hover {{ background:rgba(34,34,34,0.5); border:1px solid {ACC}; }}

QPushButton#actbtn  {{ background:{ACC}; color:#111111; font-size:13pt; font-weight:bold; border:none; border-radius:8px; padding:10px; }}
QPushButton#actbtn:hover   {{ background:#eae8eb; }}
QPushButton#actbtn:pressed {{ background:#22cc00; }}

QPushButton#secbtn  {{ background:#1a1a1a; color:{FG}; font-size:13pt; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#secbtn:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#secbtn:pressed {{ background:#0a0a0a; }}

QPushButton#tb_cls {{ background: transparent; color: {MUTED}; font-size: 13pt; border: none; }}
QPushButton#tb_cls:hover {{ background:#1a0000; color:#e74c3c; }}

QToolTip {{
    background-color: #222222;
    color: {FG};
    border: 1px solid {ACC};
    border-radius: 4px;
    padding: 4px 8px;
    font-family: Consolas;
    font-size: 10pt;
}}
"""

# ── Title bar ─────────────────────────────────────────────────────────────────
class TitleBar(DragBar):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("tb")
        self.setFixedHeight(40)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 8, 0)
        lay.setSpacing(0)

        lbl = QLabel(APP_TITLE)
        lbl.setObjectName("appname")
        lay.addWidget(lbl)
        lay.addStretch()

        cls_btn = QPushButton("✕")
        cls_btn.setObjectName("tb_cls")
        cls_btn.setFixedSize(32, 32)
        cls_btn.setCursor(Qt.PointingHandCursor)
        cls_btn.setToolTip("Close")
        cls_btn.clicked.connect(parent.close)
        lay.addWidget(cls_btn)


NOTICE_REVISION = "1"  # Attribution does not change what users acknowledge.
ED_NOTICE = "THIS MATERIAL IS NOT MADE OR SUPPORTED BY EAGLE DYNAMICS SA."
PROJECT_CONTACT = "dcsswitchrandomizer@gmail.com"
CREATOR = "Pathe"
CREATOR_LINE = f"{CREATOR}  ·  {PROJECT_CONTACT}"


def appearance_preferences():
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    return QSettings(str(Path(base) / "DSR" / "appearance.ini"), QSettings.IniFormat) if base else None


def preferred_theme(settings):
    return THEMES.get(settings.value("theme") if settings else None, THEMES[DEFAULT_THEME])


class StartupNotice(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Before you continue")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setObjectName("notice")
        theme = self.theme = preferred_theme(appearance_preferences())
        self.setStyleSheet(f"""
            QLabel, QCheckBox, QPushButton {{font-family:'{theme.family}';}}
            QDialog#notice {{background:{theme.surface}; border:1px solid {theme.line};}}
            QWidget#tb {{background:{theme.field};}}
            QLabel#appname {{color:{theme.secondary};}}
            QLabel#noticeHeading {{font-size:24px; color:{theme.accent}; font-weight:bold;}}
            QLabel#noticeText, QCheckBox {{font-size:16px; color:{theme.text};}}
            QLabel#independent {{font-size:15px; font-weight:bold; color:{theme.text};}}
            QLabel#creator {{font-size:14px; color:{theme.secondary};}}
            QCheckBox {{spacing:10px;}}
            QCheckBox::indicator {{width:18px; height:18px;}}
            QPushButton {{padding:9px 17px; font-size:16px; border-radius:6px;
                         border:1px solid {theme.line}; color:{theme.text}; background:{theme.field};}}
            QPushButton:hover, QPushButton:focus {{border-color:{theme.accent};}}
            QPushButton#tb_cls {{padding:0; border:none; background:transparent; color:{theme.secondary};}}
            QPushButton#tb_cls:hover {{color:#e74c3c;}}
            QPushButton#proceed {{background:{theme.accent}; color:{theme.on_accent}; font-weight:bold;}}
            QPushButton#proceed:disabled {{background:{theme.track}; color:{theme.secondary};}}
        """)
        screen = QApplication.desktop().availableGeometry()
        self.setFixedWidth(min(660, screen.width()))
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self._title_bar = TitleBar(self)
        root.addWidget(self._title_bar)
        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 22)
        body.setSpacing(12)
        root.addLayout(body)
        heading = QLabel("Before you continue")
        heading.setObjectName("noticeHeading")
        body.addWidget(heading)
        independent = QLabel(ED_NOTICE)
        independent.setObjectName("independent")
        independent.setWordWrap(True)
        body.addWidget(independent)
        creator = QLabel(CREATOR_LINE)
        creator.setObjectName("creator")
        creator.setWordWrap(True)
        creator.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body.addWidget(creator)
        for text in (
            "DCS Switch Randomizer is a free community utility provided without warranty.",
            "DSR changes files in your DCS Saved Games Scripts folder, including Export.lua. "
            "Back up this folder before installing or updating DSR.",
            "Use DSR at your own risk. Liability is excluded to the fullest extent permitted by applicable law.",
        ):
            label = QLabel(text)
            label.setObjectName("noticeText")
            label.setWordWrap(True)
            body.addWidget(label)
        self.confirm = QCheckBox("I have read and understood this notice.")
        body.addWidget(self.confirm)
        row = QHBoxLayout()
        body.addLayout(row)
        view = QPushButton("View License")
        view.clicked.connect(self.view_license)
        row.addWidget(view)
        row.addStretch()
        leave = QPushButton("Cancel" if parent is not None else "Exit")
        leave.clicked.connect(self.reject)
        row.addWidget(leave)
        self.proceed = QPushButton("Continue")
        self.proceed.setObjectName("proceed")
        self.proceed.setEnabled(False)
        self.confirm.toggled.connect(self.proceed.setEnabled)
        self.proceed.clicked.connect(self.accept)
        row.addWidget(self.proceed)
        for button in (view, leave, self.proceed):
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
        # Qt otherwise caps the initial height at two thirds of a small
        # display, clipping wrapped text in the longer Windows fonts.
        self.ensurePolished()
        self.setMinimumHeight(root.totalHeightForWidth(self.width()))
        self.confirm.setFocus()

    def view_license(self):
        try:
            text = (Path(THIS_DIR) / "LICENSE").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            Prompt(self, "License unavailable",
                   "Extract the LICENSE file from the DSR ZIP next to the application.", error=True).exec_()
            return
        reader = QDialog(self)
        reader.setWindowTitle("GNU General Public License v3")
        reader.setStyleSheet(f"""
            QDialog, QPlainTextEdit {{background:{self.theme.surface}; color:{self.theme.text};}}
            QPushButton {{background:{self.theme.accent}; color:{self.theme.on_accent};
                          border-radius:5px; padding:8px 18px;}}
        """)
        screen = QApplication.desktop().availableGeometry(self)
        reader.resize(min(820, screen.width() - 40), min(720, screen.height() - 80))
        layout = QVBoxLayout(reader)
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(text)
        layout.addWidget(body)
        close = QPushButton("Close")
        close.clicked.connect(reader.reject)
        layout.addWidget(close, alignment=Qt.AlignRight)
        reader.exec_()
        reader.deleteLater()


def notice_settings():
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    return QSettings(str(Path(base) / "DSR" / "notice.ini"), QSettings.IniFormat) if base else None


def notice_is_current():
    settings = notice_settings()
    return settings is not None and settings.value("acknowledged") == NOTICE_REVISION


def acknowledge_notice(parent=None):
    notice = StartupNotice(parent)
    if notice.exec_() != QDialog.Accepted or not notice.confirm.isChecked():
        return False
    settings = notice_settings()
    if settings is not None:
        settings.setValue("acknowledged", NOTICE_REVISION)
        settings.sync()
    if settings is None or settings.status() != QSettings.NoError:
        Prompt(notice, APP_TITLE, "Could not save your acknowledgement. "
               "You may see this notice again next time.", error=True).exec_()
    return True


class AircraftScrollStyle(QProxyStyle):
    """Keep a compact thumb even when only a few rows overflow the viewport."""

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PM_ScrollBarExtent:
            return 8
        return super().pixelMetric(metric, option, widget)

    def subControlRect(self, control, option, part, widget=None):
        if control != QStyle.CC_ScrollBar:
            return super().subControlRect(control, option, part, widget)
        rect = option.rect
        height = rect.height()
        length = min(height, max(24, min(64, height // 5)))
        offset = QStyle.sliderPositionFromValue(
            option.minimum, option.maximum, option.sliderPosition, height - length,
            option.upsideDown)
        if part == QStyle.SC_ScrollBarGroove:
            return rect
        if part == QStyle.SC_ScrollBarSlider:
            return rect.adjusted(0, offset, 0, offset + length - height)
        if part == QStyle.SC_ScrollBarSubPage:
            return rect.adjusted(0, 0, 0, offset - height)
        if part == QStyle.SC_ScrollBarAddPage:
            return rect.adjusted(0, offset + length, 0, 0)
        return rect.adjusted(0, 0, 0, -height)

    def drawComplexControl(self, control, option, painter, widget=None):
        if control != QStyle.CC_ScrollBar:
            return super().drawComplexControl(control, option, painter, widget)
        thumb = self.subControlRect(control, option, QStyle.SC_ScrollBarSlider, widget)
        theme = widget_theme(widget) if widget else THEMES[DEFAULT_THEME]
        color = QColor(theme.scroll_thumb)
        painter.fillRect(option.rect, QColor(theme.background))
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(thumb, 4, 4)
        painter.restore()


# ── Aircraft row ──────────────────────────────────────────────────────────────
class AircraftRow(QAbstractButton):
    def __init__(self, label, key, saved, window, compact):
        super().__init__()
        self.key, self.label = key, label
        self._parent_win = window
        self.setFixedHeight(36 if compact else 38)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(f"Open settings for {label}")
        self.setToolTip(f"Open settings for {label}")
        self.clicked.connect(lambda: window._choose_aircraft(key))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(5 if compact else 14, 0, 7, 0)
        lay.setSpacing(8)
        self.lbl = QLabel(label)
        self.lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.check = ControlCheckBox(self.lbl, bind_label=False)
        self.check.setToolTip("Enable " + label + " for cold starts")
        self.check.setChecked(key in saved)
        self.check.toggled.connect(self._toggled)
        lay.addWidget(self.check)
        lay.addWidget(self.lbl, 1)
        self._compact = compact
        self.highlight(False)

    @property
    def _checked(self):
        return self.check.isChecked()

    def set_checked(self, val):
        self.check.setChecked(val)

    def _toggle(self):
        if self.check.isEnabled():
            self.check.toggle()

    def _toggled(self):
        self.highlight(self.current)
        if self._checked and self._parent_win._settings._key is None:
            self._parent_win._choose_aircraft(self.key)
        self._parent_win._mark_pending()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._compact and event.size().width() != event.oldSize().width():
            self.highlight(self.current)

    def highlight(self, current):
        self.current = current
        theme = self._parent_win.theme
        color = theme.accent if current else (theme.text if self._checked else theme.secondary)
        weight = "bold" if current or self._checked else "normal"
        if not self.check.isEnabled() and not current:
            color = theme.secondary
        face = f"'{theme.family}'"
        if theme.deck:
            weight = "700" if current else "bold" if self._checked else "normal"
        size = 14 if self._compact else 16
        if self._compact:
            # Check the widest state so ticking an aircraft never resizes its label.
            font = QFont(theme.family, -1, QFont.Black if theme.deck else QFont.Bold)
            font.setPixelSize(size)
            layout = self.layout()
            available = layout.contentsRect().width() - self.check.width() - layout.spacing()
            while size > 12 and QFontMetrics(font).horizontalAdvance(self.label) > available:
                size -= 1
                font.setPixelSize(size)
        self.lbl.setStyleSheet(f"color:{color}; font:{weight} {size}px {face};")
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        theme = self._parent_win.theme
        if self.current or self.underMouse() or self.hasFocus():
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(theme.selected if self.current else theme.mix(theme.text, .07)))
            border = theme.mix(theme.accent, .35) if self.current else theme.line
            p.setPen(QColor(theme.accent if self.hasFocus() else border))
            p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 7, 7)
            if self.current:
                p.fillRect(0, 4, 4, self.height()-8, QColor(theme.accent))
        else:
            p.setPen(QColor(theme.mix(theme.text, .10)))
            p.drawLine(12, self.height()-1, self.width()-12, self.height()-1)

    def enterEvent(self, event):
        self.update()

    def leaveEvent(self, event):
        self.update()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)


class Banner(QWidget):
    """Downsample the original artwork once per physical display size."""
    def __init__(self, width, filename="dsrbanner4.png", padding=20):
        super().__init__()
        self.setFixedWidth(width)
        self.padding = padding
        self.setToolTip(f"{APP_TITLE}  v{APP_VERSION}")
        self.source = QPixmap(os.path.join(LUA_SRC_DIR, filename))
        self.scaled = QPixmap()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.source.isNull():
            painter.setPen(QColor(FG))
            painter.drawText(self.rect(), Qt.AlignCenter, APP_TITLE)
            return
        ratio = self.devicePixelRatioF()
        width = round((self.width() - 2 * self.padding) * ratio)
        if self.scaled.width() != width or self.scaled.devicePixelRatioF() != ratio:
            self.scaled = self.source.scaledToWidth(width, Qt.SmoothTransformation)
            self.scaled.setDevicePixelRatio(ratio)
        self.draw_wordmark(painter, ratio)

    def draw_wordmark(self, painter, ratio):
        y = round((self.height() * ratio - self.scaled.height()) / 2) / ratio
        painter.drawPixmap(QPointF(self.padding, y), self.scaled)


class WorkspaceWordmark(Banner):
    """Extend the script S across the divider without moving the other letters."""
    OVERHANG = 8

    def __init__(self, workspace, slot):
        super().__init__(slot.width(), padding=0)
        self.setParent(workspace)
        self.setFixedHeight(slot.height() + self.OVERHANG)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        slot.setToolTip(self.toolTip())

    def draw_wordmark(self, painter, ratio):
        height = self.height() - self.OVERHANG
        y = round((height * ratio - self.scaled.height()) / 2) / ratio
        painter.translate(0, y)
        if self.source.size() != QSize(2051, 216):
            painter.drawPixmap(0, 0, self.scaled)
            return

        # Coordinates follow dsrbanner4.png. Keep the original artwork everywhere
        # except the bottom loop, which continues into the aircraft heading margin.
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self.scaled.width() / (ratio * 2051), self.scaled.height() / (ratio * 216))
        visible = QPainterPath()
        visible.addRect(QRectF(0, 0, 2051, 216))
        visible.moveTo(350, 149)
        visible.lineTo(518, 149)
        visible.lineTo(484, 216)
        visible.lineTo(300, 216)
        visible.closeSubpath()
        painter.save()
        painter.setClipPath(visible)
        painter.drawPixmap(QRectF(0, 0, 2051, 216), self.scaled, QRectF(self.scaled.rect()))
        painter.restore()

        outline = QPainterPath(QPointF(364, 144))
        outline.cubicTo(287, 190, 177, 297, 256, 304)
        outline.cubicTo(325, 311, 493, 193, 524, 143)
        outline.lineTo(461, 143)
        outline.cubicTo(406, 190, 338, 224, 310, 237)
        outline.cubicTo(335, 207, 383, 171, 425, 144)
        painter.fillPath(outline, QColor("#edece3"))

        loop = QPainterPath(QPointF(403, 140))
        loop.cubicTo(331, 176, 197, 288, 257, 294)
        loop.cubicTo(318, 300, 480, 183, 515, 141)
        loop.lineTo(483, 140)
        loop.cubicTo(419, 195, 316, 248, 285, 261)
        loop.cubicTo(300, 231, 372, 173, 416, 140)
        painter.fillPath(loop, QColor("#020202"))


def draw_toolbar_icon(p, name, color):
    """Draw directly in the button's paint device at the current monitor scale."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if name in ("import", "export"):
        if name == "export":
            p.translate(0, 24)
            p.scale(1, -1)
        p.drawLine(12, 3, 12, 16)
        p.drawLine(6, 10, 12, 16)
        p.drawLine(18, 10, 12, 16)
        p.drawLine(3, 21, 21, 21)
    elif name == "settings":
        cog = QPainterPath()
        for tooth in range(8):
            for offset, radius in ((-18, 8), (-10, 8), (-7, 10.5), (7, 10.5), (10, 8)):
                angle = radians(tooth * 45 + offset)
                point = QPointF(12 + radius*cos(angle), 12 + radius*sin(angle))
                if not cog.elementCount():
                    cog.moveTo(point)
                else:
                    cog.lineTo(point)
        cog.closeSubpath()
        p.drawPath(cog)
        p.drawEllipse(QPointF(12, 12), 3.25, 3.25)
    elif name in ("update", "resetBackground"):
        p.drawArc(3, 3, 18, 18, 202*16, 318*16)
        p.drawLine(3, 2, 3, 9)
        p.drawLine(3, 9, 10, 9)
    elif name == "defaults":
        star = QPainterPath()
        for i in range(10):
            radius = 10 if i % 2 == 0 else 4.7
            angle = radians(36*i - 90)
            point = QPointF(12 + radius*cos(angle), 12 + radius*sin(angle))
            if i == 0:
                star.moveTo(point)
            else:
                star.lineTo(point)
        star.closeSubpath()
        p.drawPath(star)
    elif name == "deactivate":
        p.drawArc(3, 4, 18, 18, 125*16, 290*16)
        p.drawLine(12, 2, 12, 12)
    elif name == "uninstall":
        p.drawLine(3, 6, 21, 6)
        p.drawLine(9, 3, 15, 3)
        p.drawRoundedRect(6, 6, 12, 15, 2, 2)
        for x in (10, 14):
            p.drawLine(x, 10, x, 17)


class ToolbarAction(QPushButton):
    """Keep native button behavior, with a vector symbol beside the caption."""

    def __init__(self, text, size, tint):
        super().__init__(text)
        self.symbol_size = size
        self.tint = tint

    def sizeHint(self):
        return super().sizeHint() + QSize(self.symbol_size + 5, 0)

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = ""
        p = QPainter(self)
        self.style().drawControl(QStyle.CE_PushButton, option, p, self)
        size = self.symbol_size
        width = self.fontMetrics().horizontalAdvance(self.text())
        x = (self.width() - width - size - (5 if width else 0)) // 2
        danger = self.objectName() == "uninstall"
        deck = widget_theme(self).deck
        ink = ("#e66b69" if deck else "#d59489") if danger else self.tint
        text = "#ffffff" if deck else "#d4d8db"
        if not self.isEnabled():
            ink = text = "#707672"
        elif danger and self.underMouse():
            text = "#ffcbc1"
        elif self.underMouse() or self.hasFocus():
            text = self.tint
        p.save()
        p.translate(x, (self.height() - size) / 2)
        p.scale(size / 24, size / 24)
        draw_toolbar_icon(p, self.objectName(), ink)
        p.restore()
        p.setPen(QColor(text))
        p.drawText(self.rect().adjusted(x + size + 5, 0, 0, 0),
                   Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine, self.text())
        p.end()


def column_divider():
    rule = QFrame()
    rule.setFixedWidth(1)
    rule.setStyleSheet("background:#3b4240;")
    return rule


class WorkspaceHeader(DragBar):
    SINGLE_ROW_WIDTH = 1080

    def __init__(self, workspace, win, ready, compact):
        super().__init__(workspace)
        self.setObjectName("workspaceHeader")
        self.setAttribute(Qt.WA_StyledBackground)
        narrow = win.width() < self.SINGLE_ROW_WIDTH
        self.setFixedHeight(76 if narrow else 56)
        self.actions_by_name = {}
        self.settings_button = ToolbarAction("", 19 if narrow else 21, "#ffffff")
        self.set_theme(win.theme)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 10, 0)
        lay.setSpacing(0)
        # The wordmark already has transparent margins on both sides.
        if narrow:
            self.banner = Banner(win._sidebar_width, padding=0)
            lay.addWidget(self.banner)
        else:
            # Paint across both panels while the slot keeps the header draggable.
            slot = QWidget()
            slot.setFixedSize(win._sidebar_width, self.height())
            lay.addWidget(slot)
            self.banner = WorkspaceWordmark(workspace, slot)
        self.divider = column_divider()
        lay.addWidget(self.divider)
        buttons = QGridLayout()
        buttons.setContentsMargins(8, 0, 8, 0)
        buttons.setHorizontalSpacing(2 if narrow else 6)
        buttons.setVerticalSpacing(0)
        lay.addLayout(buttons, 1)

        def button(name, text, tip, callback, *, symbol=False):
            b = ToolbarAction(text, 17 if narrow else 20, self.tint) if symbol else QPushButton(text)
            b.setObjectName(name)
            b.setFixedHeight(34 if narrow else 38)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(callback)
            return b

        actions = [
            ("Import", "Import aircraft settings from a backup folder.", win._do_import_settings),
            ("Export", "Export aircraft settings to a backup folder.", win._do_export_settings),
            ("Update", "Update DSR scripts and preserve compatible settings.", win._show_update_screen),
            ("Defaults", "Reset selected profiles to factory defaults.", win._do_reset_settings),
            ("Deactivate", "Pause DSR and keep the aircraft selection.", win._toggle_activation),
            ("Uninstall", "Back up and remove DSR.", win._confirm_uninstall),
        ]
        for i, (text, tip, slot) in enumerate(actions):
            name = text.lower()
            b = button(name, text, tip, slot, symbol=True)
            if compact or narrow:
                b.setStyleSheet("font-size:13px; padding:0 2px;")
            self.actions_by_name[name] = b
            if name == "deactivate":
                self.power_button = b
            b.setEnabled(ready or name not in ("import", "defaults"))
            buttons.addWidget(b, *divmod(i, 3 if narrow else 6))
            # A fallback font can be much wider than Segoe UI.
            b.ensurePolished()
            available = (win.width() - win._sidebar_width - 110) // 3 if narrow else (
                win.width() - win._sidebar_width - 154) // 6
            size = b.fontMetrics().horizontalAdvance(text)
            if size > available - 32:
                px = max(10, int(b.font().pixelSize() * (available - 32) / size))
                b.setStyleSheet(f"font-size:{px}px; padding:0 2px;")
            b.setMinimumWidth(b.fontMetrics().horizontalAdvance(text) + b.symbol_size + 7)
        self.settings_button.setObjectName("settings")
        self.settings_button.setAccessibleName("Settings")
        self.settings_button.setToolTip("Settings · Theme and background opacity")
        self.settings_button.setFixedSize(31 if narrow else 39, 34 if narrow else 38)
        self.settings_button.setCheckable(True)
        self.settings_button.setCursor(Qt.PointingHandCursor)
        lay.addWidget(self.settings_button)
        for name, text, tip, callback in [("minimize", "—", "Minimize", win.showMinimized),
                                          ("quit", "✕", "Close", win.close)]:
            b = button(name, text, tip, callback)
            b.setFixedWidth(31 if narrow else 39)
            lay.addWidget(b)


    def set_theme(self, theme):
        # Keep the branding strip dark even when the editing surface is light.
        base = "#000000" if theme.deck else "#171e25" if theme.light else theme.mix("#000000", .2)
        self.tint = "#ffffff" if theme.deck else theme.mix("#ffffff", .55, theme.accent) if theme.light else theme.accent
        self.setStyleSheet(f"""
            #workspaceHeader {{background:{base}; border-bottom:1px solid #343a39;}}
            QPushButton {{font:{'bold 14px' if theme.deck else '14px'} '{theme.family}'; color:{theme.text if theme.deck else '#d4d8db'}; background:transparent;
                         border:1px solid transparent; border-radius:6px; padding:0 5px;}}
            QPushButton:hover, QPushButton:focus {{color:{self.tint}; background:{theme.mix(self.tint, .12, base)};}}
            QPushButton#settings:checked {{border-color:{self.tint}; background:{theme.mix(self.tint, .14, base)};}}
            QPushButton:disabled {{color:#707672;}}
            QPushButton#quit:hover, QPushButton#uninstall:hover {{color:#ffcbc1; background:#522f2c;}}
        """)
        for button in self.actions_by_name.values():
            button.tint = self.tint
            button.update()


def draw_theme_swatch(painter, center, theme):
    """Paint directly at the target display scale, preserving the actual theme colors."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    for radius, color in ((7.25, theme.secondary), (6.25, theme.background), (4.5, theme.accent)):
        painter.setBrush(QColor(color))
        painter.drawEllipse(center, radius, radius)
    painter.restore()


class ThemeDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        center = QPointF(option.rect.left() + 14, QRectF(option.rect).center().y())
        draw_theme_swatch(painter, center, THEMES[index.data()])


class ThemePicker(ThemeCombo):
    """Show the theme list below the field, within the workspace."""

    text_inset = 29

    def __init__(self, workspace):
        super().__init__()
        self.menu = QListView(workspace)
        self.menu.hide()
        self.menu.setAccessibleName("Color themes")
        self.menu.setModel(self.model())
        self.menu.setItemDelegate(ThemeDelegate(self.menu))
        self.menu.setCursor(Qt.PointingHandCursor)
        self.menu.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.menu.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.menu.clicked.connect(self._choose)
        self.menu.activated.connect(self._choose)

    def paintEvent(self, event):
        super().paintEvent(event)
        theme = THEMES.get(self.currentText())
        if theme is not None:
            draw_theme_swatch(QPainter(self), QPointF(18, self.height() / 2), theme)

    def set_theme(self, theme):
        super().set_theme(theme)
        self.menu.setStyleSheet(f"""
            QListView {{background:{theme.field}; color:{theme.text}; border:1px solid {theme.line};
                        outline:none; padding:4px; font:14px '{theme.family}';}}
            QListView::item {{height:29px; padding:0 6px 0 25px; border-radius:4px;}}
            QListView::item:hover {{background:{theme.track};}}
            QListView::item:selected {{background:{theme.selected}; color:{theme.accent};}}
        """)

    def showPopup(self):
        if not self.isVisible() or self.menu.isVisible():
            return
        workspace = self.menu.parentWidget()
        origin = self.mapTo(workspace, QPoint(0, self.height() + 4))
        height = min(workspace.height() - origin.y() - 8, self.menu.sizeHintForRow(0) * self.count() + 10)
        self.menu.setGeometry(origin.x(), origin.y(), self.width(), height)
        self.menu.setCurrentIndex(self.model().index(self.currentIndex(), 0))
        self.menu.raise_()
        self.menu.show()
        self.menu.scrollTo(self.menu.currentIndex())
        self.menu.setFocus(Qt.PopupFocusReason)
        QApplication.instance().installEventFilter(self)

    def hidePopup(self):
        QApplication.instance().removeEventFilter(self)
        self.menu.hide()
        super().hidePopup()

    def _choose(self, index):
        if self.menu.isVisible() and index.isValid():
            self.hidePopup()
            self.setCurrentIndex(index.row())
            self.setFocus(Qt.PopupFocusReason)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress:
            if not self.menu.rect().contains(self.menu.mapFromGlobal(event.globalPos())):
                self.hidePopup()
                return obj is self
        elif obj is self.menu and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
                self._choose(self.menu.currentIndex())
                return True
            if event.key() == Qt.Key_Escape:
                self.hidePopup()
                self.setFocus(Qt.PopupFocusReason)
                return True
        # Qt sends mouse focus changes before the mouse press. Closing here
        # would re-open the list when the same click reaches the picker.
        elif ((obj is self.menu and event.type() == QEvent.FocusOut and
               event.reason() != Qt.MouseFocusReason) or
              (obj is self.menu and event.type() == QEvent.Hide) or
              (obj is self.window() and event.type() == QEvent.WindowDeactivate)):
            self.hidePopup()
        return False


class AppearancePanel(QFrame):
    """A child of the workspace so changing appearance never opens a second window."""

    def __init__(self, workspace, header):
        super().__init__(workspace)
        self.hide()
        self.setObjectName("appearance")
        self.setAccessibleName("Settings")
        self.setFixedWidth(320)
        self.button = header.settings_button
        self.button.clicked.connect(self.toggle)
        self.picker = ThemePicker(workspace)
        self.picker.setAccessibleName("Color theme")
        self.picker.setCursor(Qt.PointingHandCursor)
        self.picker.setFixedSize(176, 36)
        for name, theme in THEMES.items():
            self.picker.addItem(name)
            index = self.picker.count() - 1
            sample = QFont(theme.family)
            sample.setPixelSize(14)
            self.picker.setItemData(index, sample, Qt.FontRole)
            self.picker.setItemData(index, theme.family, Qt.ToolTipRole)
            if widget_theme(self) == theme:
                self.picker.setCurrentText(name)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 14)
        layout.setSpacing(12)
        title = QHBoxLayout()
        heading = QLabel("Settings")
        heading.setObjectName("settingsTitle")
        title.addWidget(heading, 1)
        self.close_button = QPushButton("×")
        self.close_button.setObjectName("closeSettings")
        self.close_button.setAccessibleName("Close settings")
        self.close_button.setToolTip("Close settings (Esc)")
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setFixedSize(28, 28)
        self.close_button.clicked.connect(self.dismiss)
        title.addWidget(self.close_button)
        layout.addLayout(title)
        rule = QFrame()
        rule.setObjectName("settingsRule")
        rule.setFixedHeight(1)
        layout.addWidget(rule)
        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("Theme"), 1)
        theme_row.addWidget(self.picker)
        layout.addLayout(theme_row)
        caption = QHBoxLayout()
        caption.addWidget(QLabel("Background opacity"), 1)
        self.value = QLabel()
        self.value.setObjectName("opacityValue")
        caption.addWidget(self.value)
        layout.addLayout(caption)
        track = QHBoxLayout()
        track.setSpacing(12)
        self.slider = PercentBar()
        self.slider.setAccessibleName("Cockpit background opacity")
        self.slider.setToolTip("Click or drag to adjust the background. Use the arrow keys for 1% steps.")
        track.addWidget(self.slider, 1)
        self.reset = ToolbarAction("", 17, widget_theme(self).accent)
        self.reset.setObjectName("resetBackground")
        self.reset.setFixedSize(28, 28)
        self.reset.setAccessibleName("Reset background opacity")
        self.reset.setToolTip("Restore this theme's default background opacity.")
        self.reset.setCursor(Qt.PointingHandCursor)
        self.reset.clicked.connect(lambda: self.slider.setValue(widget_theme(self).opacity_percent))
        track.addWidget(self.reset)
        layout.addLayout(track)
        default_opacity = THEMES[DEFAULT_THEME].opacity_percent
        self.restore = QPushButton(f"Restore {DEFAULT_THEME} · {default_opacity}%")
        self.restore.setObjectName("restoreAppearance")
        self.restore.setFixedHeight(33)
        self.restore.setCursor(Qt.PointingHandCursor)
        self.restore.setToolTip("Restore the default theme and its opacity. Other themes keep their settings.")
        self.restore.clicked.connect(self.restore_appearance)
        layout.addWidget(self.restore)

    def restore_appearance(self):
        self.picker.setCurrentText(DEFAULT_THEME)
        self.slider.setValue(THEMES[DEFAULT_THEME].opacity_percent)

    def set_theme(self, theme):
        self.picker.set_theme(theme)
        self.reset.tint = theme.accent
        self.setStyleSheet(f"""
            QFrame#appearance {{background:{theme.surface}; border:1px solid {theme.mix(theme.accent, .58)};
                               border-radius:8px;}}
            #settingsRule {{background:{theme.line};}}
            QLabel {{font:14px '{theme.family}'; color:{theme.text};}}
            #settingsTitle {{font:bold 19px '{theme.family}';}}
            #opacityValue {{font:bold 15px '{theme.family}'; color:{theme.accent};}}
            QPushButton {{color:{theme.secondary}; font:22px 'Segoe UI'; border:0; border-radius:5px;
                          padding:0; background:transparent;}}
            QPushButton:hover, QPushButton:focus {{background:{theme.selected}; border:1px solid {theme.line};}}
            #restoreAppearance {{font:bold 14px '{theme.family}'; color:{theme.text};
                                 border:1px solid {theme.line};}}
            #restoreAppearance:hover, #restoreAppearance:focus {{border-color:{theme.accent};}}
            #restoreAppearance:disabled {{color:{theme.mix(theme.text, .48)};}}
        """)
        self.adjustSize()

    def toggle(self, checked):
        if not checked:
            self.dismiss()
            return
        self.adjustSize()
        self.move(self.parentWidget().width() - self.width() - 12, self.button.parentWidget().height() + 8)
        self.raise_()
        self.show()
        self.picker.setFocus(Qt.PopupFocusReason)
        QApplication.instance().installEventFilter(self)

    def dismiss(self):
        self.hide()
        self.button.setFocus(Qt.OtherFocusReason)

    def hideEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        self.picker.hidePopup()
        self.button.setChecked(False)
        super().hideEvent(event)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress:
            if not any(widget.isVisible() and widget.rect().contains(widget.mapFromGlobal(event.globalPos()))
                       for widget in (self, self.button, self.picker.menu)):
                self.hide()
        elif event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.dismiss()
                return True
            if event.key() in (Qt.Key_Tab, Qt.Key_Backtab):
                # Stay inside the overlay instead of tabbing behind it into a cockpit control.
                if self.picker.menu.isVisible():
                    self.picker.hidePopup()
                controls = [self.picker, self.slider, self.reset, self.restore, self.close_button]
                controls = [control for control in controls if control.isEnabled()]
                index = controls.index(obj) if obj in controls else 0
                reverse = event.key() == Qt.Key_Backtab or event.modifiers() & Qt.ShiftModifier
                controls[(index + (-1 if reverse else 1)) % len(controls)].setFocus(Qt.TabFocusReason)
                return True
        elif obj is self.window() and event.type() == QEvent.WindowDeactivate:
            self.hide()
        return False


class WorkspaceFooter(DragBar):
    """Tint the shared cockpit image without fading the controls or status."""

    def paintEvent(self, event):
        theme = widget_theme(self)
        tint = theme.panel_color(self.window().background_percent, aircraft=True)
        if theme.deck:
            tint.setRgb(0, 0, 0, tint.alpha())
        painter = QPainter(self)
        painter.fillRect(self.rect().adjusted(0, 1, 0, 0), tint)
        painter.end()
        super().paintEvent(event)


class ActivationLabel(QLabel):
    """Use the Windows icon with a separate badge for each hook state."""

    def __init__(self, inset):
        super().__init__()
        self.setContentsMargins(inset, 0, inset, 0)
        self.icon = application_icon()
        self.setIndent(53)
        self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.set_status("inactive", THEMES[DEFAULT_THEME])

    def set_status(self, state, theme):
        self.state = state
        self.setText("DSR " + state)
        self.ink = QColor({
            "active": "#116a42" if theme.light else "#99ee99",
            "paused": "#8c5106" if theme.light else "#ffc364",
            "inactive": theme.secondary,
            "unknown": "#a02f32" if theme.light else "#ff9986",
        }[state])
        self.setStyleSheet(f"font:bold 20px '{theme.family}'; color:{self.ink.name()};")
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.translate(self.contentsRect().left(), self.height() / 2)
        side = round(34 * self.devicePixelRatioF())
        pix = self.icon.pixmap(side, side)
        p.drawPixmap(QRectF(0, -17, 34, 34), pix, QRectF(pix.rect()))
        p.translate(32, 10)
        surface = QColor(widget_theme(self).surface)
        p.setPen(QPen(surface, 2))
        p.setBrush(self.ink)
        p.drawEllipse(QPointF(), 10, 10)
        p.setPen(QPen(surface, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if self.state == "active":
            check = QPainterPath(QPointF(-5, 0))
            check.lineTo(-1.5, 3.5)
            check.lineTo(5.5, -4)
            p.strokePath(check, p.pen())
        elif self.state == "paused":
            p.setPen(QPen(surface, 2.5, Qt.SolidLine, Qt.RoundCap))
            for x in (-3, 3):
                p.drawLine(x, -4, x, 4)
        elif self.state == "inactive":
            p.drawLine(-4, 0, 4, 0)
        else:
            p.drawLine(0, -5, 0, 1)
            p.drawPoint(0, 5)


class ApplyButton(QPushButton):
    def set_pending(self, pending):
        if self.property("pending") == pending:
            return
        self.setProperty("pending", pending)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isEnabled() and not widget_theme(self).deck:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(7, 13, 16, 200), 1.4))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(3, 3, -3, -3), 5, 5)


# ── Main window ───────────────────────────────────────────────────────────────
class MainWindow(ActiveWindowFrame, QWidget):
    def __init__(self, *, notice_accepted_now=False):
        super().__init__()
        self._notice_accepted_now = notice_accepted_now
        self.setWindowTitle(APP_TITLE)
        self._preferences = appearance_preferences()
        self.theme = preferred_theme(self._preferences)
        self.background_percent = self.theme.opacity_percent
        self._settings = None
        self._paused = False
        self._sidebar_width = 0
        scr = QApplication.desktop().availableGeometry()
        self.setFixedSize(min(560, scr.width()), min(840, scr.height()))
        self.setObjectName("main")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.move(scr.center() - self.rect().center())
        self._panel_source = QPixmap(os.path.join(LUA_SRC_DIR, "cockpit-panel.png"))
        self._panel_scaled = QPixmap()
        self._panel_size = None

        self.scripts_dir = None
        self._rows = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._title_bar = TitleBar(self)
        root.addWidget(self._title_bar)

        # Swappable content area
        self.content = QVBoxLayout()
        self.content.setContentsMargins(20, 0, 20, 0)
        self.content.setSpacing(0)
        root.addLayout(self.content, 1)

        # Persistent bottom bar
        bottom = DragBar(); bottom.setObjectName("main")
        self._install_bottom = bottom
        bot_lay = QVBoxLayout(bottom)
        bot_lay.setContentsMargins(20, 8, 20, 16)
        bot_lay.setSpacing(6)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("status")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setMinimumHeight(20)

        bot_lay.addWidget(self.status_lbl)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("closebtn")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setToolTip("Close the application")
        btn_close.clicked.connect(self.close)
        btn_close.setMinimumWidth(130)
        crow = QHBoxLayout()
        crow.addStretch(); crow.addWidget(btn_close); crow.addStretch()
        bot_lay.addLayout(crow)
        root.addWidget(bottom)

        self._detect_and_route()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _draw_cockpit(self, painter, strength):
        """Anchor one aspect-correct panel to the window across all columns."""
        if not strength or self._panel_source.isNull():
            return
        ratio = self.devicePixelRatioF()
        size = self.size() * ratio
        if self._panel_size != size or self._panel_scaled.devicePixelRatioF() != ratio:
            self._panel_scaled = self._panel_source.scaled(
                size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self._panel_scaled.setDevicePixelRatio(ratio)
            self._panel_size = size
        x = (size.width() - self._panel_scaled.width()) // 2
        y = (size.height() - self._panel_scaled.height()) // 2
        painter.setOpacity(strength)
        painter.drawPixmap(QPointF(x / ratio, y / ratio), self._panel_scaled)

    def paintEvent(self, event):
        painter = QPainter(self)
        # Always erase the prior frame before blending the translucent cockpit.
        # Otherwise scrolled text accumulates on the window backing store.
        painter.fillRect(event.rect(), QColor(self.theme.background if self._sidebar_width else BG))
        if self._sidebar_width and self._settings is not None:
            strength = self.background_percent / 100
            if self.theme.light:
                # Soften the dark gaps between light panels.
                strength *= .55
            if self.theme.deck:
                painter.fillRect(0, 0, self._sidebar_width, self.height(), QColor(self.theme.surface))
                header = self._settings.editor_header
                painter.fillRect(header.mapTo(self, QPoint()).x(), 0, header.width(),
                                 self._settings.scroll.mapTo(self, QPoint()).y(), QColor(self.theme.surface))
            self._draw_cockpit(painter, strength)
            # The headings have no panel tint of their own.
            for side, limit in ((self.aircraft_scroll, .30), (self._settings.scroll, .56)):
                if self.theme.light:
                    limit = .28
                if strength > limit:
                    origin = side.mapTo(self, QPoint())
                    painter.setOpacity(1 - limit / strength)
                    painter.fillRect(origin.x(), 0, side.width(), origin.y(), QColor(self.theme.background))
        elif not self._sidebar_width:
            self._draw_cockpit(painter, .3)
        painter.setOpacity(1.0)
        self.draw_active_frame(painter)
        painter.end()
        super().paintEvent(event)

    def _clear_content(self):
        self.content.setContentsMargins(20, 0, 20, 0)
        while self.content.count():
            item = self.content.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def set_status(self, msg, color=MUTED, detail=None):
        self._status_color = color
        if self._sidebar_width:
            self._notice_timer.stop()
            theme = self.theme
            color = {GREEN: theme.accent, MUTED: theme.secondary,
                     "#e1bc73": "#84500a" if theme.light else "#e1bc73",
                     "#ff9986": "#a82d28" if theme.light else "#ff9986"}.get(color, color)
        self.status_lbl.setStyleSheet(f"color:{color}; font:14px '{self.theme.family}';")
        self.status_lbl.setText(msg)
        self.status_lbl.setToolTip(detail or msg)

    def _notify(self, message, color=GREEN, detail=None):
        self.set_status(message, color, detail)
        self._notice_timer.start(6500)

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_attribution()

    def _fit_attribution(self):
        # The footer width is only known after layout. Keep the full contact
        # in the tooltip when the selected font needs more space.
        label = self.status_lbl
        if label.toolTip() != CREATOR_LINE or not label.text().startswith(ED_NOTICE):
            return
        for byline in (CREATOR_LINE, CREATOR):
            label.setText(f"{ED_NOTICE}\n{byline}")
            if label.heightForWidth(label.width()) <= label.height():
                return
        label.setText(ED_NOTICE)

    def _action_height(self):
        # Installer captions use 13pt text with a padded border.
        return max(52, round(13 * self.logicalDpiX() / 72) + 32)

    def _place_dialog(self, dlg):
        screen = QApplication.desktop().availableGeometry(self)
        geo = self.frameGeometry()
        x = geo.center().x() - dlg.width() // 2
        y = geo.center().y() - dlg.height() // 2
        dlg.move(max(screen.left(), min(x, screen.right() - dlg.width())),
                 max(screen.top(), min(y, screen.bottom() - dlg.height())))

    def _ask(self, title, msg):
        return Prompt(self, title, msg, Prompt.CONFIRM).exec_() == QMessageBox.Yes

    def _err(self, title, msg):
        Prompt(self, title, msg, error=True).exec_()

    def _info(self, title, msg):
        # Uninstall closes the workspace, so its backup location needs a dialog.
        Prompt(self, title, msg).exec_()

    # ── Routing ───────────────────────────────────────────────────────────────

    def _detect_and_route(self):
        if not os.path.isdir(LUA_SRC_DIR) or not lua_files_in_src():
            self._show_no_source_screen()
            return
        candidates = find_dcs_scripts_dirs()
        if len(candidates) == 1:
            self.scripts_dir = candidates[0]
            self._route()
        elif len(candidates) > 1:
            self._show_pick_install_screen(candidates)
        else:
            self._show_browse_screen()

    def _route(self):
        try:
            check_destination(self.scripts_dir)
        except (OSError, ValueError) as e:
            self._err("Invalid installation folder", str(e))
            self._show_browse_screen()
            return
        if is_installed(self.scripts_dir):
            self._show_main_screen()
        else:
            self._show_install_screen()

    # ── Screen: no source ─────────────────────────────────────────────────────

    def _show_no_source_screen(self):
        self._clear_content()
        lbl = QLabel(
            "DSR folder not found.\n\n"
            "Make sure the exe is placed next to\n"
            "the DSR\\ folder\n"
            "containing the Lua scripts.")
        lbl.setObjectName("body")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setWordWrap(True)
        self.content.addStretch()
        self.content.addWidget(lbl)
        self.content.addStretch()
        self.set_status("Lua source folder missing.", color=HL)

    # ── Screen: browse ────────────────────────────────────────────────────────

    def _show_browse_screen(self):
        self._clear_content()
        lbl = QLabel(
            "DCS Scripts folder not found automatically.\n\n"
            "Please browse to your DCS Scripts folder\n"
            "(e.g. Saved Games\\DCS\\Scripts).")
        lbl.setObjectName("body"); lbl.setAlignment(Qt.AlignCenter)
        lbl.setWordWrap(True)
        self.content.addStretch()
        self.content.addWidget(lbl, alignment=Qt.AlignHCenter)
        self.content.addSpacing(16)
        btn = QPushButton("Browse...")
        btn.setObjectName("actbtn"); btn.setCursor(Qt.PointingHandCursor)
        btn.setMinimumHeight(self._action_height()); btn.clicked.connect(self._browse_scripts_dir)
        self.content.addWidget(btn)
        self.content.addStretch()

    def _browse_scripts_dir(self):
        chosen = QFileDialog.getExistingDirectory(
            self, "Select your DCS Scripts folder (Saved Games\\DCS\\Scripts)")
        if chosen:
            self._select_and_route(chosen)

    def _select_and_route(self, path):
        self.scripts_dir = path
        self._route()

    # ── Screen: pick install ──────────────────────────────────────────────────

    def _show_pick_install_screen(self, candidates):
        self._clear_content()
        lbl = QLabel("Multiple DCS installations found.\nChoose one:")
        lbl.setObjectName("body"); lbl.setAlignment(Qt.AlignCenter)
        self.content.addStretch()
        self.content.addWidget(lbl)
        self.content.addSpacing(12)
        for path in candidates:
            display = path.replace(os.environ.get("USERPROFILE", ""), "%USERPROFILE%")
            btn = QPushButton(Path(path).parent.name)
            btn.setToolTip(display)
            btn.setObjectName("actbtn"); btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(self._action_height())
            btn.clicked.connect(lambda _, p=path: self._select_and_route(p))
            self.content.addWidget(btn)
            self.content.addSpacing(4)
        self.content.addSpacing(8)
        btn_browse = QPushButton("Browse other location...")
        btn_browse.setObjectName("secbtn"); btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.setMinimumHeight(self._action_height()); btn_browse.clicked.connect(self._browse_scripts_dir)
        self.content.addWidget(btn_browse)
        self.content.addStretch()

    # ── Screen: install ───────────────────────────────────────────────────────

    def _show_install_screen(self):
        self._clear_content()
        scripts_display = self.scripts_dir.replace(
            os.environ.get("USERPROFILE", ""), "%USERPROFILE%")

        self.content.addStretch()

        logo = Banner(min(500, self.width() - 60), "dsrlogo1.png", padding=0)
        logo.setFixedHeight(53)
        self.content.addWidget(logo, alignment=Qt.AlignHCenter)
        self.content.addSpacing(24)

        # Versiyon
        lbl_ver = QLabel(f"v{APP_VERSION}")
        lbl_ver.setObjectName("ver")
        lbl_ver.setAlignment(Qt.AlignCenter)
        self.content.addWidget(lbl_ver)
        self.content.addSpacing(24)

        head = QLabel("Installation"); head.setObjectName("head"); head.setAlignment(Qt.AlignCenter)
        info = QLabel(f"DCS Switch Randomizer will be installed to:\n\n"
                      f"{scripts_display}\\DSR\\")
        info.setObjectName("body"); info.setAlignment(Qt.AlignCenter); info.setWordWrap(True)
        info.setMinimumWidth(0)
        info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.content.addWidget(head)
        self.content.addSpacing(10)
        self.content.addWidget(info)
        self.content.addSpacing(16)
        for text, obj, slot in [("Install", "actbtn", self._do_install),
                                 ("Change location...", "secbtn", self._browse_scripts_dir)]:
            btn = QPushButton(text); btn.setObjectName(obj)
            btn.setCursor(Qt.PointingHandCursor); btn.setMinimumHeight(self._action_height())
            btn.clicked.connect(slot)
            self.content.addWidget(btn)
            self.content.addSpacing(4)
        self.content.addStretch()

    def _do_install(self):
        scripts = self.scripts_dir
        try:
            # Only an acceptance in this session covers a fresh installation.
            if not self._notice_accepted_now and not acknowledge_notice(self):
                return
            self._notice_accepted_now = False
            copy_lua_files(scripts, install=True)
            # A fresh install resets the layout. Updates leave preferences intact.
            self.theme = THEMES[DEFAULT_THEME]
            if self._preferences is not None:
                self._preferences.remove("theme")
                self._preferences.remove("groups")
                self._preferences.remove("background")
                self._preferences.sync()
            self._show_main_screen()
            self.set_status("Choose aircraft, then click Save & Apply.", GREEN)
        except Exception as e:
            self._err("Install failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Screen: update ────────────────────────────────────────────────────────

    def _show_update_screen(self):
        if self._ask("Update DSR", "Update the DSR scripts? Compatible settings will be kept. "
                     "Renamed or removed positions may reset. Export a backup first."):
            self._do_update()

    def _do_update(self):
        panel = self._settings
        if panel is not None and not panel.confirm_leave():
            return
        try:
            selected = self._selected_keys() if self._rows else None
            current = panel._key if panel else None
            copy_lua_files(self.scripts_dir)
            self._show_main_screen(selected, current)
            self.set_status("Updated. Click Activate to resume." if self._paused else
                            "Updated. Choose aircraft and click Activate."
                            if self._activation_state == "inactive" else "Updated. Click Save & Apply.", GREEN)
        except Exception as e:
            self._err("Update failed", str(e))
            self.set_status(f"Error: {e}", HL)

    def _show_main_screen(self, selected=None, current=None):
        self._clear_content()
        self._title_bar.hide()
        self._install_bottom.hide()
        self._rows = []
        self.content.setContentsMargins(0, 0, 0, 0)
        screen = QApplication.desktop().availableGeometry(self)
        # 90% of the original workspace in logical pixels. Qt handles monitor DPI.
        width, height = min(1210, screen.width()), min(828, screen.height())
        if self.size() != QSize(width, height):
            self.setFixedSize(width, height)
            self.move(screen.center() - self.rect().center())
        compact = width < 990
        self._sidebar_width = 254 if compact else 359
        self._ready = installed_version(self.scripts_dir) == exe_version()
        config = load_config(self.scripts_dir)
        saved = set(config.get("selected", DEFAULT_KEYS))
        if "f14a" in saved:
            saved.add("f14b")
        self._saved_keys = saved.intersection(PROFILE_KEYS)
        self._paused = config.get("paused") is True and bool(self._saved_keys)
        if selected is None:
            selected = self._saved_keys

        workspace = QWidget()
        self.content.addWidget(workspace)
        main = QVBoxLayout(workspace)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        self._header = WorkspaceHeader(workspace, self, self._ready, compact)
        main.addWidget(self._header)
        columns = QHBoxLayout()
        columns.setSpacing(0)
        main.addLayout(columns, 1)
        sidebar = self.aircraft_sidebar = QWidget()
        sidebar.setObjectName("aircraftSidebar")
        sidebar.setFixedWidth(self._sidebar_width)
        columns.addWidget(sidebar)
        left = QVBoxLayout(sidebar)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        inset = 12 if compact else 23
        header = QVBoxLayout()
        header.setContentsMargins(inset, 9, inset, 11)
        header.setSpacing(8)
        self.aircraft_caption = QLabel("Aircraft")
        self.aircraft_count = QLabel()
        self.aircraft_heading = SectionHeading("aircraft", self.aircraft_caption, self.aircraft_count)
        header.addWidget(self.aircraft_heading)
        self.aircraft_search = SearchField("Find aircraft")
        header.addWidget(self.aircraft_search)
        left.addLayout(header)
        self.aircraft_search.textChanged.connect(self._filter_aircraft)

        scroll = self.aircraft_scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea {border:none; background:transparent;}")
        bar = scroll.verticalScrollBar()
        style = AircraftScrollStyle("Fusion")
        style.setParent(bar)
        bar.setStyle(style)
        inner = CockpitPanel()
        inner.setObjectName("aircraftList")
        items = QVBoxLayout(inner)
        items.setContentsMargins(inset-10, 0, inset-10-2 if compact else 7, 16)
        items.setSpacing(2)
        for label, key in AIRCRAFT:
            row = AircraftRow(label, key, selected, self, compact)
            row.setEnabled(self._ready)
            self._rows.append(row)
            items.addWidget(row)
        self.no_aircraft = QLabel("No matching aircraft")
        self.no_aircraft.setAlignment(Qt.AlignCenter)
        self.no_aircraft.hide()
        items.addWidget(self.no_aircraft)
        items.addStretch()
        scroll.setWidget(inner)
        inner.setAutoFillBackground(False)
        left.addWidget(scroll, 1)
        self._divider = column_divider()
        columns.addWidget(self._divider)
        self._settings = SettingsPanel(None, self.scripts_dir, width < 1134, theme=self.theme)
        groups_toggle = self._settings.groups_toggle
        groups_toggle.setVisible(self._ready)
        if self._ready:
            groups_toggle.setChecked(self._preferences is None or self._preferences.value("groups", True, type=bool))
            if self._preferences is not None:
                groups_toggle.toggled.connect(self._save_layout)
        columns.addWidget(self._settings, 1)
        self._settings.changed.connect(self._mark_pending)
        self._settings.error.connect(lambda msg: self.set_status(msg, "#ff9986"))
        self._build_footer(main, compact)
        self._header.banner.raise_()
        self.appearance = AppearancePanel(workspace, self._header)
        self.theme_picker = self.appearance.picker
        self.theme_picker.currentTextChanged.connect(self._apply_theme)
        self.opacity_slider = self.appearance.slider
        self.opacity_slider.valueChanged.connect(self._set_background)
        self._apply_theme(self.theme_picker.currentText())
        self._read_activation()
        self._mark_pending()
        if self._ready:
            first = next((row.key for row in self._rows if row._checked), None)
            self._choose_aircraft(current or first)
        else:
            self._settings.empty.setText("Update DSR to edit profiles.")
            self.set_status("Click Update to edit profiles.", "#e1bc73")
        # Start on the workspace so the first Tab, not window activation, selects Import.
        workspace.setFocus(Qt.OtherFocusReason)

    def _save_layout(self, visible):
        self._preferences.setValue("groups", visible)
        self._preferences.sync()

    def _build_footer(self, layout, compact):
        self._bottom = WorkspaceFooter()
        self._bottom.setAttribute(Qt.WA_StyledBackground)
        self._bottom.setObjectName("footer")
        self._bottom.setFixedHeight(56)
        footer = QHBoxLayout(self._bottom)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(0)
        inset = 11 if compact else 23
        self._activation = ActivationLabel(inset)
        self._activation.setFixedWidth(self._sidebar_width)
        footer.addWidget(self._activation)
        self._footer_divider = column_divider()
        footer.addWidget(self._footer_divider)
        right = QHBoxLayout()
        right.setContentsMargins(inset, 0, inset, 0)
        right.setSpacing(12)
        footer.addLayout(right, 1)
        self.status_lbl = QLabel()
        self._notice_timer = QTimer(self._bottom)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self._mark_pending)
        self.status_lbl.setTextFormat(Qt.PlainText)
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        right.addWidget(self.status_lbl, 1)
        discard = self._btn_discard = QPushButton("Discard")
        discard.setObjectName("discard")
        discard.setFixedSize(90 if compact else 108, 38)
        discard.setToolTip("Undo unsaved aircraft selections and control changes.")
        discard.clicked.connect(self._discard)
        self._btn_apply = ApplyButton("Save && Apply")
        self._btn_apply.setObjectName("saveAll")
        self._btn_apply.setFixedSize(140 if compact else 166, 38)
        self._btn_apply.setToolTip("Save this profile and apply the checked aircraft to Export.lua.")
        self._btn_apply.setEnabled(self._ready)
        self._btn_apply.clicked.connect(self._do_apply)
        for button in (discard, self._btn_apply):
            button.setCursor(Qt.PointingHandCursor)
            right.addWidget(button)
        layout.addWidget(self._bottom)

    def _set_background(self, percent, *, save=True):
        self.background_percent = percent
        self.appearance.value.setText(f"{percent}%")
        custom = percent != self.theme.opacity_percent
        self.appearance.reset.setEnabled(custom)
        self.appearance.restore.setEnabled(custom or self.theme_picker.currentText() != DEFAULT_THEME)
        if save and self._preferences is not None:
            key = "background/" + self.theme_picker.currentText()
            if custom:
                self._preferences.setValue(key, percent)
            else:
                self._preferences.remove(key)
        self.update()

    def _apply_theme(self, name):
        theme = THEMES[name]
        if theme != self.theme and self._preferences is not None:
            self._preferences.setValue("theme", name)
            self._preferences.sync()
        self.theme = theme
        percent = theme.opacity_percent
        if self._preferences is not None:
            try:
                saved = int(self._preferences.value("background/" + name, percent))
                if 0 <= saved <= 100:
                    percent = saved
            except (TypeError, ValueError):
                pass
        self.opacity_slider.blockSignals(True)
        self.opacity_slider.setValue(percent)
        self.opacity_slider.blockSignals(False)
        self._set_background(percent, save=False)
        self._settings.set_theme(theme)
        self._header.set_theme(theme)
        self.appearance.set_theme(theme)
        self.aircraft_search.set_theme(theme)
        self.no_aircraft.setStyleSheet(f"color:{theme.secondary};")
        size = 17 if self._settings.compact else 20 if theme.deck else 22
        self.aircraft_heading.set_theme(theme, size)
        for divider in (self._divider, self._footer_divider):
            divider.setStyleSheet(f"background:{theme.background if theme.deck else theme.line};")
        classic = name == "Classic"
        idle_fill = "#eeefeb" if classic else theme.field
        idle_text = "#141713" if classic else theme.text
        idle_border = idle_fill if classic else theme.mix(theme.text, .58)
        pending_fill = "#ffcf48" if classic else theme.accent
        self._bottom.setStyleSheet(f"""
            #footer {{background:transparent; border-top:1px solid {theme.line};}}
            QLabel {{font:14px '{theme.family}'; color:{theme.secondary};}}
            QPushButton {{font:16px '{theme.family}'; color:{theme.text}; border:1px solid {theme.line};
                         background:{theme.field}; border-radius:8px;}}
            QPushButton:hover, QPushButton:focus {{border-color:{theme.accent};}}
            QPushButton#discard:hover:enabled {{background:#522f2c; border-color:#d59489; color:#ffcbc1;}}
            QPushButton#discard:disabled {{color:{theme.mix(theme.text,.4)}; border-color:{theme.line};}}
            QPushButton#saveAll {{font:bold 16px '{theme.family}'; color:{idle_text};
                                 border:2px solid {idle_border}; background:{idle_fill};}}
            QPushButton#saveAll[pending="true"]:enabled {{background:{pending_fill};
                                 color:{theme.on_accent}; border-color:{pending_fill};}}
            QPushButton#saveAll:enabled:hover, QPushButton#saveAll:enabled:focus {{border-color:{theme.accent};}}
            QPushButton#saveAll[pending="true"]:enabled:hover,
            QPushButton#saveAll[pending="true"]:enabled:focus {{border-color:{theme.mix(theme.on_accent, .35, pending_fill)};}}
            QPushButton#saveAll:enabled:pressed {{padding:2px 0 0 0;}}
            QPushButton#saveAll:disabled {{background:{theme.track}; color:{theme.secondary}; border-color:{theme.line};}}
        """ + ("""
            #footer {border-top:1px solid #333333;}
            QPushButton {font:bold 14px 'Segoe UI'; text-transform:uppercase; border-radius:4px;}
            QPushButton#saveAll {font:700 14px 'Segoe UI'; border-radius:4px;}
        """ if theme.deck else ""))
        remaining = self._notice_timer.remainingTime()
        self.set_status(self.status_lbl.text(), getattr(self, "_status_color", MUTED),
                        self.status_lbl.toolTip())
        if remaining >= 0:
            self._notice_timer.start(remaining)
            self._fit_attribution()
        self._activation.set_status(self._activation.state, theme)
        for row in self._rows:
            row.highlight(row.current)
        self.update()

    def _filter_aircraft(self, text):
        query = search_key(text)
        matches = 0
        for row in self._rows:
            show = (query in search_key(row.label) or query in row.key or
                    (row.key == "c130j" and query in "c130j30"))
            row.setVisible(show)
            matches += int(show)
        self.no_aircraft.setVisible(not matches)
        self.aircraft_scroll.verticalScrollBar().setValue(0)

    def _choose_aircraft(self, key):
        panel = self._settings
        if key == panel._key or not self._ready or not panel.confirm_leave():
            return
        try:
            panel.load_aircraft(key)
        except (ValueError, KeyError, TypeError, OSError) as e:
            self._err("Unable to load profile", str(e))
            return
        for row in self._rows:
            if row.current != (row.key == key):
                row.highlight(row.key == key)

    def _refresh_settings(self, keys=None):
        panel = self._settings
        if panel and panel._key and (keys is None or panel._key in keys):
            panel.load_aircraft(panel._key)

    def _read_activation(self):
        path = Path(self.scripts_dir) / "Export.lua"
        try:
            check_path(path)
            raw = path.read_bytes() if path.exists() else b""
            if b"\0" in raw:
                raise ValueError("Unsupported Export.lua encoding")
            block = split_export(raw)[1]
            state = "active" if block else "inactive"
        except (ValueError, OSError):
            state = "unknown"
        self._activation_state = state
        if state == "active":
            self._paused = False
        self._activation.set_status("paused" if self._paused and state == "inactive" else state, self.theme)
        button = self._header.power_button
        button.setText({"active": "Deactivate", "inactive": "Activate", "unknown": "Unknown"}[state])
        self._sync_power_button(self._selected_keys())
        editable = self._ready and not self._paused
        self._settings.set_read_only(self._paused)
        for row in self._rows:
            row.check.setEnabled(editable)
            row.highlight(row.current)
        for action in ("import", "defaults"):
            self._header.actions_by_name[action].setEnabled(editable)
        self._btn_apply.setEnabled(editable)

    def _sync_power_button(self, selected):
        button = self._header.power_button
        state = self._activation_state
        if state == "unknown":
            tip = "Cannot determine DSR status. Check Export.lua."
        elif state == "active":
            tip = "Pause DSR and keep the aircraft selection."
        elif not self._ready:
            tip = "Update DSR before activating."
        elif not selected:
            tip = "Select at least one aircraft to activate DSR."
        else:
            tip = "Activate DSR for the selected aircraft."
        button.setEnabled(state == "active" or
                          (state == "inactive" and self._ready and bool(selected)))
        button.setToolTip(tip)

    def _selected_keys(self):
        return {row.key for row in self._rows if row._checked}

    def _mark_pending(self):
        selected = self._selected_keys()
        self.aircraft_count.setText(f"{len(selected)} of {len(self._rows)} selected")
        self._sync_power_button(selected)
        changes = len(selected ^ self._saved_keys) + self._settings.change_count()
        pending = bool(changes) and not self._paused
        self._btn_discard.setEnabled(pending)
        self._btn_apply.set_pending(pending)
        if self._paused:
            self.set_status("Read only · Click Activate to edit.", self.theme.secondary)
        else:
            self.set_status(f"{changes} unsaved change{'s' if changes > 1 else ''}" if changes else "",
                            "#e1bc73")

    def _discard(self):
        # Restore the saved snapshot in memory without writing files or changing activation.
        for row in self._rows:
            if row._checked != (row.key in self._saved_keys):
                row.check.blockSignals(True)
                row.set_checked(row.key in self._saved_keys)
                row.check.blockSignals(False)
                row.highlight(row.current)
        self._settings.discard_changes()
        self._mark_pending()

    def _clear_pending(self):
        self._saved_keys = self._selected_keys()
        self._read_activation()
        self._mark_pending()

    def closeEvent(self, event):
        if self._settings and (self._settings._dirty or self._selected_keys() != self._saved_keys):
            choice = Prompt(self, "Unsaved changes", "Save and apply changes before closing?",
                            Prompt.SAVE).exec_()
            if choice != QMessageBox.Discard and not (choice == QMessageBox.Save and self._do_apply()):
                event.ignore()
                return
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self._settings:
            focus = self.focusWidget()
            if isinstance(focus, SearchField) and focus.text():
                focus.clear()
            else:
                self.close()
            return
        super().keyPressEvent(event)

    def _do_apply(self, *, resume=False):
        if self._settings and self._paused and not resume:
            return False
        try:
            if self._settings and not self._ready:
                raise ValueError("Update DSR first.")
            selected = self._selected_keys()
            for key in ["core", *selected]:
                path = Path(self.scripts_dir) / "DSR" / f"{key}.lua"
                check_path(path.parent, directory=True)
                check_path(path)
                if not path.is_file():
                    raise FileNotFoundError(f"Missing {path.name}. Run Update first.")
            require_dsr_core(Path(self.scripts_dir) / "DSR" / "core.lua")
            panel = self._settings
            edits = {}
            if panel is not None and panel._dirty:
                panel.validate()
                edits[panel._key] = panel._meta
            update_export(self.scripts_dir, selected, persist=True, profiles=edits)
            if edits:
                panel.mark_saved()
            self._clear_pending()
            count = len(selected)
            active = f"{count} profile{'s' if count != 1 else ''}" if count else "No aircraft"
            self.set_status(f"Saved · {active} active", GREEN)
            return True
        except Exception as e:
            self._err("Save & Apply failed", str(e))
            self.set_status("Changes were not applied.", "#ff9986")
            return False

    def _toggle_activation(self):
        previous = self._activation_state
        self._read_activation()
        if previous != self._activation_state:
            self._notify("Export.lua changed. Check DSR status and try again.", "#e1bc73")
            return
        if previous == "active":
            if self._settings._dirty or self._selected_keys() != self._saved_keys:
                if not self._ask("Deactivate DSR", "Discard unsaved changes and pause DSR? "
                                 "Your last active aircraft selection will be kept."):
                    return
            self._deactivate()
        elif previous == "inactive" and self._ready and self._selected_keys():
            if self._settings._dirty or self._selected_keys() != self._saved_keys:
                if not self._ask("Activate DSR", "Save pending changes and activate the selected aircraft?"):
                    return
            self._do_apply(resume=True)

    def _deactivate(self):
        try:
            update_export(self.scripts_dir, set(), pause=True)
            config = load_config(self.scripts_dir)
            self._saved_keys = set(config["selected"]).intersection(PROFILE_KEYS)
            self._paused = config.get("paused") is True
            self._read_activation()
            self._discard()
        except Exception as e:
            self._read_activation()
            self._err("Deactivate failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Uninstall ─────────────────────────────────────────────────────────────

    def _confirm_uninstall(self):
        if self._ask("Uninstall", "Remove DSR and its settings? A backup will be kept in Scripts/DSR_Backups. Other Export.lua hooks will be kept."):
            self._do_uninstall()

    def _do_uninstall(self):
        try:
            scripts = self.scripts_dir
            dlg = self._settings
            if dlg is not None and not dlg.confirm_leave():
                return
            uninstall_files(scripts)
            if dlg is not None:
                self._notice_timer.stop()
                self._settings = None
            self._info("Uninstall complete", "DSR removed. Previous files are in Scripts/DSR_Backups.")
            self.close()
        except Exception as e:
            self._err("Uninstall failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Export / Import / Defaults ────────────────────────────────────────────

    def _do_reset_settings(self):
        if self._settings and self._paused:
            return
        available = set(PROFILE_KEYS)

        dlg = QDialog(self)
        dlg.setWindowTitle("Reset to Defaults")
        dlg.setWindowFlag(Qt.FramelessWindowHint)
        dlg.setMinimumWidth(380)
        theme = self.theme
        dlg.setStyleSheet(f"""
            QDialog {{background:{theme.surface}; border:1px solid {theme.accent};}}
            QLabel, QCheckBox {{color:{theme.text}; font:16px '{theme.family}'; background:transparent;}}
            QLabel#heading {{color:{theme.accent}; font:bold 18px '{theme.family}';}}
            QCheckBox {{spacing:8px; padding:3px;}}
            QCheckBox::indicator {{width:16px; height:16px; border:2px solid {theme.secondary};
                border-radius:3px; background:{theme.field};}}
            QCheckBox::indicator:checked {{background:{theme.accent}; border-color:{theme.accent};}}
            QPushButton {{background:{theme.field}; color:{theme.text}; border:1px solid {theme.line};
                border-radius:6px; padding:8px 14px; font:16px '{theme.family}';}}
            QPushButton:hover, QPushButton:focus {{border-color:{theme.accent};}}
            QPushButton#reset {{background:{theme.accent}; color:{theme.on_accent}; font-weight:bold;}}
        """)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)

        heading = QLabel(dlg.windowTitle())
        heading.setObjectName("heading")
        lay.addWidget(heading)
        lbl = QLabel("Select aircraft to restore to factory defaults.")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        lay.addSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(scroll_area_style(theme.background, theme.accent))
        scroll.setFixedHeight(min(500, QApplication.desktop().availableGeometry(self).height() // 2))
        choices = QWidget()
        choices.setStyleSheet(f"background:{theme.field};")
        items = QVBoxLayout(choices)
        scroll.setWidget(choices)
        lay.addWidget(scroll)
        checkboxes = {}
        for label, key in AIRCRAFT:
            if key in available:
                cb = QCheckBox(label)
                cb.setChecked(False)
                items.addWidget(cb)
                checkboxes[key] = cb

        lay.addSpacing(10)
        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("Cancel")
        btn_ok     = QPushButton("Reset Selected")
        btn_ok.setObjectName("reset")
        btn_cancel.setDefault(True)
        btn_cancel.setFocus()
        for btn in (btn_cancel, btn_ok):
            btn.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(dlg.reject)
        btn_ok.clicked.connect(dlg.accept)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_ok)
        lay.addLayout(btn_row)

        dlg.adjustSize()
        self._place_dialog(dlg)

        if dlg.exec_() != QDialog.Accepted:
            return

        selected_keys = [key for key, cb in checkboxes.items() if cb.isChecked()]
        if not selected_keys:
            return

        try:
            dlg = self._settings
            if dlg is not None and dlg._key in selected_keys and not dlg.confirm_leave():
                return
            profiles = {key: prepare_profile(key) for key in selected_keys}
            restore_profiles(self.scripts_dir, profiles, "defaults")
            count = len(profiles)
            self._refresh_settings(selected_keys)
            self._notify(f"Restored defaults for {count} aircraft.")
        except Exception as e:
            self._err("Reset failed", str(e))
            self.set_status(f"Reset error: {e}", color=HL)

    def _do_export_settings(self):
        chosen = QFileDialog.getExistingDirectory(
            self, "Select folder to export settings into")
        if not chosen:
            return
        try:
            from datetime import datetime
            dlg = self._settings
            if dlg is not None and not dlg.confirm_leave():
                return
            root = Path(self.scripts_dir) / "DSR"
            check_path(root, directory=True)
            check_path(root / "json_defaults", directory=True)
            collected = {p.name: p for key in PROFILE_KEYS
                         if (p := root / f"{key}.json").is_file()}
            if not collected:
                self._notify("No settings found to export.", "#e1bc73")
                return
            stamp = datetime.now().strftime("DSR_Backup_%Y-%m-%d_%H-%M-%S")
            with TemporaryDirectory(dir=chosen, prefix=".dsr-") as temp:
                staged = Path(temp) / "profiles"
                staged.mkdir()
                for fname, fpath in collected.items():
                    check_path(fpath)
                    shutil.copy2(fpath, staged / fname)
                    baseline = root / "json_defaults" / fname
                    check_path(baseline)
                    if baseline.is_file():
                        folder = staged / "json_defaults"
                        folder.mkdir(exist_ok=True)
                        shutil.copy2(baseline, folder / fname)
                for name in collected:
                    prepare_profile(Path(name).stem, staged / name, staged / "json_defaults" / name)
                suffix = 0
                while True:
                    backup_name = stamp if not suffix else f"{stamp}_{suffix}"
                    backup_dir = os.path.join(chosen, backup_name)
                    try:
                        if not os.path.lexists(backup_dir):
                            staged.rename(backup_dir)
                            break
                    except FileExistsError:
                        pass
                    suffix += 1
            count = len(collected)
            self._notify(f"Exported {count} profile{'s' if count != 1 else ''}.", detail=backup_dir)
        except Exception as e:
            self._err("Export failed", str(e))
            self.set_status(f"Export error: {e}", color=HL)

    def _do_import_settings(self):
        if self._settings and self._paused:
            return
        chosen = QFileDialog.getExistingDirectory(
            self, "Select backup folder to import settings from")
        if not chosen:
            return
        try:
            json_files = {key: p for key in PROFILE_KEYS
                          if (p := Path(chosen) / f"{key}.json").is_file()}
            tomcat = tomcat_source(Path(chosen))
            if tomcat.is_file():
                json_files["f14b"] = tomcat
            if not json_files:
                self._notify("No settings found in this folder.", "#e1bc73")
                return
            if not self._ask(
                "Import Settings",
                f"This will overwrite {len(json_files)} settings file(s) "
                "in your DSR installation.\n\nContinue?"
            ):
                return
            profiles = {key: prepare_profile(key, path, path.parent / "json_defaults" / path.name)
                        for key, path in json_files.items()}
            dlg = self._settings
            if dlg is not None and dlg._key in profiles and not dlg.confirm_leave():
                return
            restore_profiles(self.scripts_dir, profiles, "import")
            self._refresh_settings(profiles)
            count = len(json_files)
            self._notify(f"Imported {count} profile{'s' if count != 1 else ''}.")
        except Exception as e:
            self._err("Import failed", str(e))
            self.set_status(f"Import error: {e}", color=HL)


# ── Entry point ───────────────────────────────────────────────────────────────
def open_main_window():
    # A new or revised notice must be accepted before discovering DCS folders.
    show_notice = not notice_is_current()
    if show_notice and not acknowledge_notice():
        return None
    window = MainWindow(notice_accepted_now=show_notice)
    # Reuse the empty status area on return visits. Never replace a warning,
    # update prompt or pause instructions, or ask for consent again.
    if not show_notice and window._settings and not window.status_lbl.text():
        window._notify(f"{ED_NOTICE}\n{CREATOR_LINE}", MUTED, CREATOR_LINE)
    return window


def application_icon():
    # Use the same multi-resolution artwork as the Windows executable.
    icon = QIcon(os.path.join(LUA_SRC_DIR, "taskbar.ico"))
    if icon.availableSizes():
        return icon
    return QIcon(os.path.join(LUA_SRC_DIR, "dsricon.png"))


if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(application_icon())
    win = open_main_window()
    if win is None:
        sys.exit(0)
    win.show()
    sys.exit(app.exec_())
