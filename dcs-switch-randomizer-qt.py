# dcs-switch-randomizer-qt.py v3.1.0-beta.2
# PyQt5 port of DCS Switch Randomizer (DSR)
# Place this file next to the DSR\ folder.

import sys, os, shutil, json
from math import cos, radians, sin
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from installation_files import check_path, edit_files
from aircraft_settings import DragBar, SCROLL_AREA_STYLE, generate_lua, merge_preferences, stage_profile, style_msgbox
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QSizePolicy,
    QFileDialog, QMessageBox, QProgressBar, QToolButton,
    QDialog, QCheckBox, QScrollArea, QProxyStyle, QStyle, QPlainTextEdit
)
from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer, QSettings, QStandardPaths
from PyQt5.QtGui import QColor, QFont, QPainter, QPixmap, QIcon, QPainterPath

# ── DPI awareness ─────────────────────────────────────────────────────────────
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

# ── Constants ─────────────────────────────────────────────────────────────────
APP_TITLE            = "DCS Switch Randomizer"
APP_VERSION_FALLBACK = "3.1.0-beta.2"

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
    ("C-130J-30", "c130j"),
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
DEFAULT_KEYS = [key for _, key in AIRCRAFT[:5]]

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

# [10] Hover rengi — neon yeşil vurgu
HOVER_ROW = "#000000"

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


def update_export(scripts, selected, *, persist=False):
    if set(selected) - set(PROFILE_KEYS):
        raise ValueError("Unknown aircraft selection")
    with edit_files(scripts, [*EXPORT_FILES, *([CONFIG] if persist else [])]) as work:
        _stage_export(work, selected)
        if persist:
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
        if export.exists():
            split_export(export.read_bytes())
        _stage_install(work)
        if install and not (work / CONFIG).exists():
            save_config(work, DEFAULT_KEYS)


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
    return {"selected": DEFAULT_KEYS.copy()}

def save_config(scripts_dir, selected_keys):
    path = Path(config_path(scripts_dir))
    path.parent.mkdir(exist_ok=True)
    cfg = read_profile(path) if path.exists() else {}
    if not isinstance(cfg, dict) or (path.exists() and
            (not isinstance(cfg.get("selected"), list) or not all(isinstance(k, str) for k in cfg["selected"]))):
        raise ValueError("Invalid gui_config.json. Export.lua was not changed.")
    cfg["selected"] = sorted(selected_keys)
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

QPushButton#apply   {{ background:transparent; color:{ACC}; font-size:15pt; font-weight:bold; border:1px solid {ACC}; border-radius:8px; padding:10px; }}
QPushButton#apply:hover    {{ background:rgba(154,230,155,0.12); }}
QPushButton#apply:pressed  {{ background:rgba(154,230,155,0.25); }}

QPushButton#reset   {{ background:#1a1a1a; color:{FG}; font-size:15pt; font-weight:bold; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#reset:hover    {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#reset:pressed  {{ background:#0a0a0a; }}

QPushButton#update  {{ background:#1a1a1a; color:{FG}; font-size:15pt; font-weight:bold; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#update:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#update:pressed {{ background:#0a0a0a; }}

QPushButton#uninst  {{ background:#824f4a; color:white; font-size:15pt; font-weight:bold; border:none; border-radius:8px; padding:10px; }}
QPushButton#uninst:hover   {{ background:#e74c3c; }}
QPushButton#uninst:pressed {{ background:#922b21; }}

QPushButton#closebtn {{ background:transparent; color:{FG}; font-family:Consolas; font-size:12pt; border:1px solid #333333; border-radius:6px; padding:8px 24px; }}
QPushButton#closebtn:hover {{ background:rgba(34,34,34,0.5); border:1px solid {ACC}; }}

QPushButton#iconbtn_update,
QPushButton#iconbtn_deactivate,
QPushButton#iconbtn_import,
QPushButton#iconbtn_export,
QPushButton#iconbtn_defaults {{ background:rgba(34,34,34,0.55); color:{ACC}; border:1px solid #333333; border-radius:8px; font-family:'Segoe MDL2 Assets'; font-size:18pt; }}
QPushButton#iconbtn_update:hover,
QPushButton#iconbtn_deactivate:hover,
QPushButton#iconbtn_import:hover,
QPushButton#iconbtn_export:hover,
QPushButton#iconbtn_defaults:hover {{ background:rgba(34,34,34,0.75); border:1px solid {ACC}; }}
QPushButton#iconbtn_update:pressed,
QPushButton#iconbtn_deactivate:pressed,
QPushButton#iconbtn_import:pressed,
QPushButton#iconbtn_export:pressed,
QPushButton#iconbtn_defaults:pressed {{ background:rgba(10,10,10,0.85); }}

QPushButton#iconbtn_uninst  {{ background:#824f4a; color:white; border:none; border-radius:8px; font-family:'Segoe MDL2 Assets'; font-size:18pt; }}
QPushButton#iconbtn_uninst:hover   {{ background:#e74c3c; }}
QPushButton#iconbtn_uninst:pressed {{ background:#922b21; }}

QPushButton#export {{ background:#1a1a1a; color:{FG}; font-size:15pt; font-weight:bold; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#export:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#export:pressed {{ background:#0a0a0a; }}

QPushButton#import {{ background:#1a1a1a; color:{FG}; font-size:15pt; font-weight:bold; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#import:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#import:pressed {{ background:#0a0a0a; }}

QPushButton#rdefault {{ background:#1a1a1a; color:{FG}; font-size:15pt; font-weight:bold; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#rdefault:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#rdefault:pressed {{ background:#0a0a0a; }}

QPushButton#actbtn  {{ background:{ACC}; color:#111111; font-size:13pt; font-weight:bold; border:none; border-radius:8px; padding:10px; }}
QPushButton#actbtn:hover   {{ background:#eae8eb; }}
QPushButton#actbtn:pressed {{ background:#22cc00; }}

QPushButton#secbtn  {{ background:#1a1a1a; color:{FG}; font-size:13pt; border:1px solid #333333; border-radius:8px; padding:10px; }}
QPushButton#secbtn:hover   {{ background:#222222; border:1px solid {ACC}; }}
QPushButton#secbtn:pressed {{ background:#0a0a0a; }}

QPushButton#tb_cls {{ background: transparent; color: {MUTED}; font-size: 13pt; border: none; }}
QPushButton#tb_cls:hover {{ background:#1a0000; color:#e74c3c; }}

QProgressBar {{ background:#222222; border:none; border-radius:5px; height:10px; }}
QProgressBar::chunk {{ background:{GREEN}; border-radius:5px; }}

QMessageBox {{ background-color: #222222; }}
QMessageBox QLabel {{ color: {FG}; font-size: 11pt; font-family: Consolas; }}
QMessageBox QPushButton {{
    background: #1a1a1a; color: {FG};
    font-size: 11pt; font-family: Consolas;
    border: 1px solid #333333; border-radius: 6px;
    padding: 6px 20px; min-width: 70px;
}}
QMessageBox QPushButton:hover {{ background: #222222; border: 1px solid {ACC}; }}
QMessageBox QPushButton:default {{ background: {ACC}; color: #111111; border: none; }}
QMessageBox QPushButton:default:hover {{ background: #eae8eb; }}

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


NOTICE_REVISION = "1"  # Change only when the substance of the notice changes.


class StartupNotice(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Before you continue")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setObjectName("notice")
        self.setStyleSheet(f"""
            QDialog#notice {{ background: {BG}; border: 1px solid #383838; }}
            QLabel#noticeHeading {{ font-size: 24px; color: {ACC}; font-weight: bold; }}
            QLabel#noticeText, QCheckBox {{ font-size: 16px; color: #dedede; }}
            QCheckBox {{ spacing: 10px; }}
            QCheckBox::indicator {{ width: 18px; height: 18px; }}
            QPushButton {{ padding: 9px 17px; font-size: 16px; border-radius: 6px;
                           border: 1px solid #444; color: {FG}; background: #1a1a1a; }}
            QPushButton:hover, QPushButton:focus {{ border-color: {ACC}; }}
            QPushButton#tb_cls {{ padding: 0; border: none; background: transparent; color: #aaa; }}
            QPushButton#tb_cls:hover {{ color: #e74c3c; }}
            QPushButton#proceed {{ background: {ACC}; color: #111; font-weight: bold; }}
            QPushButton#proceed:disabled {{ background: #292929; color: #999; }}
        """)
        screen = QApplication.desktop().availableGeometry()
        self.setFixedWidth(min(610, screen.width()))
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        root.addWidget(TitleBar(self))
        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 22)
        body.setSpacing(16)
        root.addLayout(body)
        heading = QLabel("Before you continue")
        heading.setObjectName("noticeHeading")
        body.addWidget(heading)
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
        leave = QPushButton("Exit")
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
        self.confirm.setFocus()

    def view_license(self):
        try:
            text = (Path(THIS_DIR) / "LICENSE").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            QMessageBox.warning(self, "License unavailable",
                                "Extract the LICENSE file from the DSR ZIP next to the application.")
            return
        reader = QDialog(self)
        reader.setWindowTitle("GNU General Public License v3")
        reader.setStyleSheet("QDialog, QPlainTextEdit { background: #111; color: #eee; }")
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


def acknowledge_notice():
    # Keep this per user, independent of DCS installs and profile exports.
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    settings = QSettings(str(Path(base) / "DSR" / "notice.ini"), QSettings.IniFormat) if base else None
    if settings is not None and settings.value("acknowledged") == NOTICE_REVISION:
        return True
    notice = StartupNotice()
    if notice.exec_() != QDialog.Accepted or not notice.confirm.isChecked():
        return False
    if settings is not None:
        settings.setValue("acknowledged", NOTICE_REVISION)
        settings.sync()
    if settings is None or settings.status() != QSettings.NoError:
        QMessageBox.warning(None, APP_TITLE, "Could not save your acknowledgement. "
                            "You may see this notice again next time.")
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
        color = QColor(ACC)
        painter.fillRect(option.rect, QColor("#111111"))
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(thumb, 4, 4)
        painter.restore()


# ── Aircraft row ──────────────────────────────────────────────────────────────
class SettingsButton(QToolButton):
    """Use a vector gear so the system emoji font cannot tint the icon."""

    def __init__(self):
        super().__init__()
        self._gear = QPainterPath()
        self._gear.setFillRule(Qt.OddEvenFill)
        self._gear.moveTo(8 * cos(radians(-22.5)), 8 * sin(radians(-22.5)))
        for tooth in range(8):
            for offset, radius in [(-13, 8), (-8, 11), (8, 11), (13, 8), (22.5, 8)]:
                angle = radians(45 * tooth + offset)
                self._gear.lineTo(radius * cos(angle), radius * sin(angle))
        self._gear.closeSubpath()
        self._gear.addEllipse(-4, -4, 8, 8)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = ACC if self.underMouse() or self.hasFocus() else "#adadad"
        if not self.isEnabled():
            color = "#525252"
        painter.translate(self.width() / 2, self.height() / 2 + int(self.isDown()))
        painter.fillPath(self._gear, QColor(color))


class AircraftRow(QWidget):
    def __init__(self, label, key, saved, scripts_dir=None, parent_win=None):
        super().__init__()
        self.key          = key
        self.label        = label
        self._scripts_dir = scripts_dir
        self._parent_win  = parent_win
        self.setFixedHeight(52)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 8, 0)
        lay.setSpacing(0)

        # [12] Modern tik: ✔ / boş daire ○ — seçili daha koyu, pasif daha silik
        self.lbl = QLabel()
        font = QFont("Consolas", 13)
        font.setBold(True)
        if self.logicalDpiX() > 144:
            font.setPixelSize(26)
        self.lbl.setFont(font)
        self.lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.set_checked(key in saved)
        self.lbl.setCursor(Qt.PointingHandCursor)
        self.lbl.mousePressEvent = self.mousePressEvent
        lay.addWidget(self.lbl, 1)

        # Çark (settings) butonu
        self._gear_btn = SettingsButton()
        self._gear_btn.setFixedSize(36, 36)
        self._gear_btn.setCursor(Qt.PointingHandCursor)
        self._gear_btn.setAccessibleName(f"Configure {label}")
        self._gear_btn.setToolTip(f"Configure {label}")
        self._gear_btn.setFocusPolicy(Qt.TabFocus)
        self._gear_btn.clicked.connect(lambda: self._open_settings(key))
        lay.addWidget(self._gear_btn)

        self._refresh_bg(False)

    def _text(self):
        return f"{'✔' if self._checked else '○'}  {self.label}"

    def _label_style(self):
        # [11] Seçili: tam parlak renk; pasif: soluk
        if self._checked:
            return f"color: {FG}; background: transparent;"
        else:
            return f"color: {MUTED}; background: transparent;"

    def _refresh_bg(self, hover):
        p = self.palette()
        if hover:
            c = QColor(HOVER_ROW)
            c.setAlpha(200)
        else:
            c = QColor(PANEL)
            c.setAlpha(77)  # 30% opak = 70% transparan
        p.setColor(self.backgroundRole(), c)
        self.setAutoFillBackground(True)
        self.setPalette(p)

    def enterEvent(self, e): self._refresh_bg(True)
    def leaveEvent(self, e): self._refresh_bg(False)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._toggle()

    def _toggle(self):
        self.set_checked(not self._checked)
        # Bekleyen değişiklik uyarısını göster
        if self._parent_win is not None:
            self._parent_win._mark_pending()

    def _open_settings(self, key):
        try:
            from aircraft_settings import AircraftSettingsDialog
        except ImportError:
            QMessageBox.warning(
                self, "Settings unavailable",
                "aircraft_settings.py not found next to this executable.\n"
                "Place aircraft_settings.py and the metadata JSON files\n"
                "in the same folder as this application."
            )
            return

        # Mevcut kalıcı dialog varsa içini yenile, yoksa modal aç
        pw = self._parent_win
        if hasattr(pw, "_persistent_settings_dlg") and pw._persistent_settings_dlg is not None:
            dlg = pw._persistent_settings_dlg
            if key != dlg._key:
                if not dlg.confirm_leave():
                    return
                dlg.load_aircraft(key, self._scripts_dir)
            dlg.raise_()
            dlg.activateWindow()
        else:
            dlg = AircraftSettingsDialog(
                aircraft_key=key,
                scripts_dir=self._scripts_dir,
                parent=pw,
            )
            dlg.setWindowModality(Qt.ApplicationModal)
            dlg.show()
            pw._place_dialog(dlg)
            dlg.exec_()

    def set_checked(self, val):
        self._checked = val
        self.lbl.setText(self._text())
        self.lbl.setStyleSheet(self._label_style())

# ── Main window ───────────────────────────────────────────────────────────────
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        # [7] Ana arayüz yüksekliği aircraft_settings.py ile uyumlu (856→1080)
        scr = QApplication.desktop().availableGeometry()
        self.setFixedSize(min(560, scr.width()), min(1280, scr.height()))
        self.setObjectName("main")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)

        group_width = 560 + 10 + 800
        width = group_width if scr.width() >= group_width else self.width()
        self.move(scr.left() + (scr.width() - width) // 2,
                  scr.top() + (scr.height() - self.height()) // 2)

        # Arka plan görseli
        bg_path = os.path.join(THIS_DIR, "DSR", "left-side-bg.png")
        self._bg_pixmap = QPixmap(bg_path) if os.path.isfile(bg_path) else None

        self.scripts_dir = None
        self._rows = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(TitleBar(self))

        div = QFrame(); div.setObjectName("div"); div.setFixedHeight(1)
        root.addWidget(div)

        # Fixed header (top margin only — content per screen)
        hdr = QWidget(); hdr.setObjectName("main")
        hdr_lay = QVBoxLayout(hdr)
        hdr_lay.setContentsMargins(20, 20, 20, 0)
        hdr_lay.setSpacing(0)
        root.addWidget(hdr)

        # Swappable content area
        self.content = QVBoxLayout()
        self.content.setContentsMargins(20, 0, 20, 0)
        self.content.setSpacing(0)
        root.addLayout(self.content, 1)

        # Persistent bottom bar
        bottom = DragBar(); bottom.setObjectName("main")
        self._bottom = bottom
        bot_lay = QVBoxLayout(bottom)
        bot_lay.setContentsMargins(20, 8, 20, 16)
        bot_lay.setSpacing(6)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("status")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setMinimumHeight(20)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(10)
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.hide()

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

        # Fade-in
        self.setWindowOpacity(0.0)
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(300)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.InOutQuad)
        anim.start()
        self._anim = anim

        self._detect_and_route()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        # Always erase the prior frame before blending the translucent cockpit.
        # Otherwise scrolled text accumulates on the window backing store.
        painter.fillRect(event.rect(), QColor(BG))
        if self._bg_pixmap and not self._bg_pixmap.isNull():
            scaled = self._bg_pixmap.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = (scaled.width()  - self.width())  // 2
            y = (scaled.height() - self.height()) // 2
            painter.setOpacity(0.3)
            painter.drawPixmap(-x, -y, scaled)
            painter.setOpacity(1.0)
        super().paintEvent(event)

    def _clear_content(self):
        self.content.setContentsMargins(20, 0, 20, 0)
        protected = {self.status_lbl, self.progress}
        while self.content.count():
            item = self.content.takeAt(0)
            if item.widget():
                if item.widget() not in protected:
                    item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                if item.widget() not in (self.status_lbl, self.progress):
                    item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def set_status(self, msg, color=MUTED):
        self.status_lbl.setStyleSheet(
            f"color: {color}; font-family: Consolas; font-size: 10pt;")
        self.status_lbl.setText(msg)

    def _action_height(self):
        # Installer captions use 13pt text with a padded border.
        return max(52, round(13 * self.logicalDpiX() / 72) + 32)

    def _make_btn(self, text, obj, slot):
        btn = QPushButton(text)
        btn.setObjectName(obj)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(104)
        btn.clicked.connect(slot)
        return btn

    # [1] _ask, _err, _info — style_msgbox ile tutarlı stil, "Defaults" QDialog gibi görünür
    def _style_msgbox(self, dlg: QMessageBox):
        style_msgbox(dlg)

    def _place_dialog(self, dlg):
        screen = QApplication.desktop().availableGeometry(self)
        geo = self.frameGeometry()
        x = geo.right() + 16
        if x + dlg.width() > screen.right():
            x = geo.center().x() - dlg.width() // 2
        y = geo.center().y() - dlg.height() // 2
        dlg.move(max(screen.left(), min(x, screen.right() - dlg.width())),
                 max(screen.top(), min(y, screen.bottom() - dlg.height())))

    def _ask(self, title, msg, icon=QMessageBox.Warning):
        dlg = QMessageBox(self)
        dlg.setWindowTitle(title)
        dlg.setText(msg)
        dlg.setIcon(icon)
        dlg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        dlg.setDefaultButton(QMessageBox.No)
        self._style_msgbox(dlg)  # [1] tutarlı stil
        dlg.show()
        dlg.adjustSize()
        self._place_dialog(dlg)
        return dlg.exec_() == QMessageBox.Yes

    def _err(self, title, msg):
        dlg = QMessageBox(QMessageBox.Critical, title, msg, QMessageBox.Ok, self)
        self._style_msgbox(dlg)  # [1] tutarlı stil
        dlg.show(); dlg.adjustSize()
        self._place_dialog(dlg)
        dlg.exec_()

    def _info(self, title, msg):
        dlg = QMessageBox(QMessageBox.Information, title, msg, QMessageBox.Ok, self)
        self._style_msgbox(dlg)  # [1] tutarlı stil
        dlg.show(); dlg.adjustSize()
        self._place_dialog(dlg)
        dlg.exec_()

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

        # Logo
        logo_path = os.path.join(THIS_DIR, "DSR", "dsrlogo1.png")
        lbl_logo = QLabel()
        lbl_logo.setAlignment(Qt.AlignCenter)
        if os.path.isfile(logo_path):
            pix = QPixmap(logo_path)
            pix = pix.scaled(500, self.height() // 4, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            lbl_logo.setPixmap(pix)
        self.content.addWidget(lbl_logo)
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
            copy_lua_files(scripts, install=True)
            self._show_main_screen()
            self.set_status("Initialization complete. Check the aircraft whose switch and knob positions you want randomized during cold starts, and uncheck those you want excluded. Then click Apply to activate the Randomizer.", color=GREEN)
            self._mark_pending(update_status=False)
        except Exception as e:
            self._err("Install failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Screen: update ────────────────────────────────────────────────────────

    def _show_update_screen(self):
        self._clear_content()
        head = QLabel("Update"); head.setObjectName("head"); head.setAlignment(Qt.AlignCenter)
        info = QLabel("Update Lua scripts in your DCS installation.\n\n"
                      "Compatible custom settings will be preserved. "
                      "Renamed or removed positions may reset. Export a backup first.")
        info.setObjectName("body"); info.setAlignment(Qt.AlignCenter); info.setWordWrap(True)
        self.content.addSpacing(6)
        self.content.addWidget(head)
        self.content.addSpacing(10)
        self.content.addWidget(info)
        self.content.addSpacing(16)
        for text, obj, slot in [("Update now", "actbtn", self._do_update),
                                 ("Back", "secbtn", self._show_main_screen)]:
            btn = QPushButton(text); btn.setObjectName(obj)
            btn.setCursor(Qt.PointingHandCursor); btn.setMinimumHeight(self._action_height())
            btn.clicked.connect(slot)
            self.content.addWidget(btn)
            self.content.addSpacing(4)
        self.content.addStretch()

    def _do_update(self):
        dlg = getattr(self, "_persistent_settings_dlg", None)
        if dlg is not None and not dlg.confirm_leave():
            return
        try:
            selected = self._selected_keys() if self._rows else None
            copy_lua_files(self.scripts_dir)
            self._refresh_settings()
            self._show_main_screen()
            if selected is not None:
                for row in self._rows:
                    row.set_checked(row.key in selected)
            self.set_status("Update complete. Press Apply to refresh Export.lua.", color=GREEN)
            self._mark_pending(update_status=False)
        except Exception as e:
            self._err("Update failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Screen: main ──────────────────────────────────────────────────────────

    def _show_main_screen(self):
        self._clear_content()
        self._rows = []

        cfg = load_config(self.scripts_dir)
        saved = set(cfg.get("selected", DEFAULT_KEYS))
        if "f14a" in saved:
            saved.add("f14b")

        # Keep the scrollbar flush with the window, independently of panel padding.
        self.content.setContentsMargins(0, 0, 0, 0)
        header = QVBoxLayout()
        header.setContentsMargins(20, 0, 20, 0)
        header.setSpacing(0)
        self.content.addLayout(header)
        # Banner
        banner_path = os.path.join(THIS_DIR, "DSR", "dsrbanner4.png")
        lbl_banner = QLabel()
        lbl_banner.setAlignment(Qt.AlignCenter)
        if os.path.isfile(banner_path):
            pix = QPixmap(banner_path)
            pix = pix.scaledToWidth(480, Qt.SmoothTransformation)
            lbl_banner.setPixmap(pix)
        else:
            lbl_banner.setText("DCS SWITCH RANDOMIZER")
            lbl_banner.setObjectName("title")
        header.addSpacing(12)
        header.addWidget(lbl_banner)
        lbl_ver2 = QLabel(f"v{APP_VERSION}")
        lbl_ver2.setObjectName("ver")
        lbl_ver2.setAlignment(Qt.AlignCenter)
        header.addWidget(lbl_ver2)
        header.addSpacing(12)

        inst_ver = installed_version(self.scripts_dir)
        exe_ver = exe_version()
        # Aircraft panel
        panel = QFrame(); panel.setObjectName("panel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(0, 4, 0, 4)
        pl.setSpacing(2)
        for label, key in AIRCRAFT:
            row = AircraftRow(label, key, saved,
                              scripts_dir=self.scripts_dir, parent_win=self)
            row._gear_btn.setEnabled(inst_ver == exe_ver)
            self._rows.append(row)
            pl.addWidget(row)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        bar = scroll.verticalScrollBar()
        style = AircraftScrollStyle("Fusion")
        style.setParent(bar)
        bar.setStyle(style)
        # Qt scrolls the existing viewport pixels. Paint an opaque surface
        # behind the translucent rows so exposed strips cannot retain old text.
        inner = QWidget()
        inner.setObjectName("aircraftList")
        inner.setStyleSheet("QWidget#aircraftList { background-color: #101010; }")
        inset = QVBoxLayout(inner)
        inset.setContentsMargins(20, 0, 16, 0)
        inset.addWidget(panel)
        scroll.setWidget(inner)
        self.content.addWidget(scroll, 1)

        footer = QVBoxLayout()
        footer.setContentsMargins(20, 0, 20, 0)
        footer.setSpacing(0)
        self.content.addLayout(footer)
        # Update banner
        if inst_ver != exe_ver:
            banner = QFrame(); banner.setStyleSheet("background:#2a1a0e; border-radius:6px;")
            bl = QHBoxLayout(banner); bl.setContentsMargins(10, 6, 10, 6)
            message = QLabel(f"Update to v{exe_ver} before applying profiles. "
                             f"Installed: {inst_ver or 'unknown'}")
            message.setWordWrap(True)
            bl.addWidget(message, 1)
            upd = QPushButton("Update now")
            upd.setObjectName("secbtn"); upd.setCursor(Qt.PointingHandCursor)
            upd.clicked.connect(self._do_update)
            bl.addWidget(upd)
            footer.addSpacing(8)
            footer.addWidget(banner)

        # Status + progress
        footer.addSpacing(8)
        footer.addWidget(self.status_lbl)
        footer.addSpacing(4)
        footer.addWidget(self.progress)

        # Apply — tam genişlik, büyük
        btn_apply = self._make_btn("Apply", "apply", self._do_apply)
        btn_apply.setMinimumHeight(72)
        btn_apply.setToolTip("Write selected aircraft to Export.lua and activate the randomizer.")
        btn_apply.setEnabled(inst_ver == exe_ver)
        footer.addWidget(btn_apply)
        footer.addSpacing(6)
        self._btn_apply = btn_apply

        # 6 ikon butonu — tek satır
        _ICON_BTNS = [
            ("\uE72C", "iconbtn_update",   self._show_update_screen, "Update: copy updated Lua scripts to DCS."),
            ("\uE7A7", "iconbtn_deactivate", self._do_reset, "Deactivate DSR and keep other Export.lua hooks."),
            ("\uE896", "iconbtn_import",   self._do_import_settings, "Import Settings from a backup folder."),
            ("\uE898", "iconbtn_export",   self._do_export_settings, "Export Settings to a backup folder."),
            ("\uE734", "iconbtn_defaults", self._do_reset_settings,  "Defaults: reset switches to factory defaults."),
            ("\uE107", "iconbtn_uninst",   self._confirm_uninstall,  "Uninstall: remove DSR completely."),
        ]
        mdl2_font = QFont("Segoe MDL2 Assets", 18)
        icon_row = QHBoxLayout()
        icon_row.setSpacing(4)
        for icon, obj, slot, tip in _ICON_BTNS:
            btn = QPushButton(icon)
            btn.setFont(mdl2_font)
            btn.setObjectName(obj)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tip)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(56)
            if obj in ("iconbtn_import", "iconbtn_defaults"):
                btn.setEnabled(inst_ver == exe_ver)
            btn.clicked.connect(slot)
            icon_row.addWidget(btn)
        footer.addLayout(icon_row)
        footer.addSpacing(8)

        # Kalıcı settings dialog — ilk açılışta placeholder, çark'a tıklanınca dolar
        if QApplication.desktop().availableGeometry(self).width() >= self.width() + 810:
            self._open_persistent_settings_dialog()

    def _refresh_settings(self, keys=None):
        dlg = getattr(self, "_persistent_settings_dlg", None)
        if dlg is not None and dlg._key and (keys is None or dlg._key in keys):
            dlg.load_aircraft(dlg._key, self.scripts_dir)

    def _open_persistent_settings_dialog(self):
        """Ana pencereyle birlikte sağında duran, kalıcı settings dialog'unu aç."""
        try:
            from aircraft_settings import AircraftSettingsDialog
        except ImportError:
            return

        # Zaten açıksa tekrar açma
        if hasattr(self, "_persistent_settings_dlg") and self._persistent_settings_dlg is not None:
            return

        dlg = AircraftSettingsDialog(aircraft_key=None, scripts_dir=self.scripts_dir, parent=self)
        dlg.setWindowModality(Qt.NonModal)
        self._persistent_settings_dlg = dlg

        dlg.show()
        self._reposition_settings_dialog()

    def _reposition_settings_dialog(self):
        dlg = getattr(self, "_persistent_settings_dlg", None)
        if dlg is None:
            return
        geo = self.frameGeometry()
        screen = QApplication.desktop().availableGeometry()
        x = geo.right() + 10
        y = geo.top() + (geo.height() - dlg.height()) // 2
        if x + dlg.width() > screen.right():
            x = geo.left() - dlg.width() - 10
        y = max(screen.top(), min(y, screen.bottom() - dlg.height()))
        dlg.move(max(screen.left(), x), y)

    def closeEvent(self, e):
        dlg = getattr(self, "_persistent_settings_dlg", None)
        if dlg is not None:
            if not dlg.confirm_leave():
                e.ignore()
                return
            dlg.close()
        super().closeEvent(e)
        QApplication.quit()

    def moveEvent(self, e):
        if not getattr(self, "_moving_pair", False):
            self._reposition_settings_dialog()
        super().moveEvent(e)

    def _mark_pending(self, update_status=True):
        """Uçak seçimi değişti — Apply butonu ve status ile kullanıcıyı uyar."""
        btn = getattr(self, "_btn_apply", None)
        if btn is not None:
            btn.setStyleSheet(
                "background: #ebd805; color: #111111;"
                "font-size:15pt; font-weight:bold;"
                "border: none; border-radius: 8px; padding: 10px;"
            )
        if update_status:
            self.set_status("Press Apply to apply changes to Export.lua.", color="#f0c040")

    def _clear_pending(self):
        """Apply tamamlandı — butonu normal stiline döndür."""
        btn = getattr(self, "_btn_apply", None)
        if btn is not None:
            btn.setStyleSheet("")  # QSS'den #apply stilini yeniden uygular

    def _selected_keys(self):
        return {row.key for row in self._rows if row._checked}

    # ── Apply ─────────────────────────────────────────────────────────────────

    def _do_apply(self):
        try:
            selected = self._selected_keys()
            for key in ["core", *selected]:
                path = Path(self.scripts_dir) / "DSR" / f"{key}.lua"
                check_path(path.parent, directory=True)
                check_path(path)
                if not path.is_file():
                    raise FileNotFoundError(f"Missing {path.name}. Run Update first.")
            require_dsr_core(Path(self.scripts_dir) / "DSR" / "core.lua")
            update_export(self.scripts_dir, selected, persist=True)
            self._clear_pending()
            if not selected:
                self.set_status("No aircraft selected.", color=MUTED)
                return
            self.progress.show()
            self.progress.setValue(0)
            self._progress_step(0, f"Export.lua updated — {len(selected)} profiles active.", GREEN)

        except Exception as e:
            self._err("Apply failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    def _progress_step(self, val, done_msg, done_color=GREEN):
        val += 10
        self.progress.setValue(min(val, 100))
        if val < 100:
            QTimer.singleShot(30, lambda: self._progress_step(val, done_msg, done_color))
        else:
            self.set_status(done_msg, color=done_color)
            QTimer.singleShot(1500, self.progress.hide)

    # ── Reset ─────────────────────────────────────────────────────────────────

    def _do_reset(self):
        if not self._ask("Deactivate",
                         "Clear aircraft selections and remove only DSR from Export.lua?"):
            return
        try:
            update_export(self.scripts_dir, set(), persist=True)
            for row in self._rows:
                row.set_checked(False)
            self._clear_pending()
            self.set_status("Randomizer deactivated.", color=GREEN)
        except Exception as e:
            self._err("Error", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Uninstall ─────────────────────────────────────────────────────────────

    def _confirm_uninstall(self):
        if self._ask("Uninstall", "Remove DSR and its settings? A backup will be kept in Scripts/DSR_Backups. Other Export.lua hooks will be kept."):
            self._do_uninstall()

    def _do_uninstall(self):
        try:
            scripts = self.scripts_dir
            dlg = getattr(self, "_persistent_settings_dlg", None)
            if dlg is not None and not dlg.confirm_leave():
                return
            uninstall_files(scripts)
            if dlg is not None:
                dlg.load_aircraft(None)
            self._info("Uninstall complete", "DSR removed. Previous files are in Scripts/DSR_Backups.")
            self.close()
        except Exception as e:
            self._err("Uninstall failed", str(e))
            self.set_status(f"Error: {e}", color=HL)

    # ── Export / Import / Defaults ────────────────────────────────────────────

    def _do_reset_settings(self):
        available = set(PROFILE_KEYS)

        # [1] Aircraft seçim dialogu — Uninstall (_ask) penceresi ile aynı stil
        dlg = QDialog(self)
        dlg.setWindowTitle("Reset to Defaults")
        dlg.setMinimumWidth(340)
        dlg.setStyleSheet(f"""
            QDialog {{
                background-color: #222222;
            }}
            QLabel {{
                color: {FG};
                font-family: Consolas;
                font-size: 11pt;
                background: transparent;
            }}
            QCheckBox {{
                color: {FG};
                font-family: Consolas;
                font-size: 11pt;
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 16px; height: 16px;
                border: 2px solid {MUTED};
                border-radius: 3px;
                background: #111111;
            }}
            QCheckBox::indicator:checked {{
                background: {ACC};
                border: 2px solid {ACC};
            }}
        """)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)

        lbl = QLabel("Select aircraft to reset to factory defaults:")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        lay.addSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(SCROLL_AREA_STYLE)
        scroll.setFixedHeight(min(500, QApplication.desktop().availableGeometry(self).height() // 2))
        choices = QWidget()
        choices.setStyleSheet(f"background:{PANEL};")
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
        for btn, style in [
            (btn_cancel, f"background:#1e2a3a; color:{FG}; border:none; border-radius:6px; padding:6px 10px; font-family:Consolas; font-size:11pt;"),
            (btn_ok,     f"background:{HL}; color:white; border:none; border-radius:6px; padding:6px 10px; font-family:Consolas; font-size:11pt; font-weight:bold;"),
        ]:
            btn.setStyleSheet(style)
            btn.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(dlg.reject)
        btn_ok.clicked.connect(dlg.accept)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_ok)
        lay.addLayout(btn_row)

        # [1] Uninstall (_ask) ile aynı açılma konumu: ana pencerenin sağında
        dlg.show()
        dlg.adjustSize()
        self._place_dialog(dlg)

        if dlg.exec_() != QDialog.Accepted:
            return

        selected_keys = [key for key, cb in checkboxes.items() if cb.isChecked()]
        if not selected_keys:
            return

        try:
            dlg = getattr(self, "_persistent_settings_dlg", None)
            if dlg is not None and dlg._key in selected_keys and not dlg.confirm_leave():
                return
            profiles = {key: prepare_profile(key) for key in selected_keys}
            restore_profiles(self.scripts_dir, profiles, "defaults")
            count = len(profiles)
            self._refresh_settings(selected_keys)
            self.set_status(f"Reset to defaults — {count} aircraft restored.", color=GREEN)
            self._info("Reset complete",
                       f"{count} aircraft settings restored to factory defaults.")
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
            dlg = getattr(self, "_persistent_settings_dlg", None)
            if dlg is not None and not dlg.confirm_leave():
                return
            root = Path(self.scripts_dir) / "DSR"
            check_path(root, directory=True)
            check_path(root / "json_defaults", directory=True)
            collected = {p.name: p for key in PROFILE_KEYS
                         if (p := root / f"{key}.json").is_file()}
            if not collected:
                self._info("Export", "No JSON settings files found to export.")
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
            self.set_status(f"Exported {len(collected)} file(s) to {backup_name}.", color=GREEN)
            self._info("Export complete",
                       "Settings exported to:\n" + backup_dir)
        except Exception as e:
            self._err("Export failed", str(e))
            self.set_status(f"Export error: {e}", color=HL)

    def _do_import_settings(self):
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
                self._info("Import", "No JSON settings files found in selected folder.")
                return
            if not self._ask(
                "Import Settings",
                f"This will overwrite {len(json_files)} settings file(s) "
                "in your DSR installation.\n\nContinue?"
            ):
                return
            profiles = {key: prepare_profile(key, path, path.parent / "json_defaults" / path.name)
                        for key, path in json_files.items()}
            dlg = getattr(self, "_persistent_settings_dlg", None)
            if dlg is not None and dlg._key in profiles and not dlg.confirm_leave():
                return
            restore_profiles(self.scripts_dir, profiles, "import")
            self._refresh_settings(profiles)
            self.set_status(f"Imported {len(json_files)} file(s).", color=GREEN)
            self._info("Import complete",
                       f"{len(json_files)} settings file(s) imported successfully.")
        except Exception as e:
            self._err("Import failed", str(e))
            self.set_status(f"Import error: {e}", color=HL)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    icon_path = os.path.join(THIS_DIR, "DSR", "dsricon.png")
    if os.path.isfile(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    if not acknowledge_notice():
        sys.exit(0)
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())
