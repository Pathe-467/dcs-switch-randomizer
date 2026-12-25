"""Build a Windows distribution with matching source and license notices."""
import csv
import importlib
from importlib.metadata import distribution
from io import BytesIO, StringIO
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from audit_profiles import DSR, HEADER, rows
from cockpit_policy import is_locked

ROOT = DSR.parent
DOCS = ["LICENSE", "THIRD_PARTY.md", "README.md", "MAPPINGS.md", "version.txt"]
DOCS.extend("docs/screenshots/" + image for image in
            ("hornet-classic.png", "tomcat-lighting.png", "olive-settings.png", "huey-paused.png"))
notes = "release-notes/v" + (ROOT / "version.txt").read_text(encoding="utf8").strip() + ".md"
if (ROOT / notes).is_file():
    DOCS.append(notes)
MODULES = ["dcs-switch-randomizer-qt.py", "aircraft_settings.py",
           "cockpit_policy.py", "installation_files.py"]
ART = ["taskbar.ico", "dsricon.png", "dsrbanner4.png", "dsrlogo1.png",
       "cockpit-panel.png"]


def notices():
    yield "Python", Path(sys.base_prefix, "LICENSE.txt")
    for label, pkg, name in [("Qt", "PyQt5-Qt5", "LICENSE"),
                             ("SIP", "PyQt5-sip", "LICENSE"),
                             ("PyInstaller", "pyinstaller", "COPYING.txt")]:
        dist = distribution(pkg)
        yield label, next(dist.locate_file(f) for f in dist.files if f.name == name)


def source_archive(keys):
    paths = [ROOT / name for name in DOCS + MODULES + ["requirements-build.txt", ".github/workflows/build.yml"]]
    paths.extend(ROOT / "tools" / name for name in
                 ("package_release.py", "audit_profiles.py", "audit_bios.py", "build_guards.py", "build_icon.py"))
    paths.extend(ROOT / "tests" / name for name in
                 ("test_controls.py", "test_installation.py", "test_profiles.py"))
    paths.extend(DSR / name for name in [*ART, "taskbar.svg", "core.lua"])
    paths.extend(DSR / (k + ext) for k in keys for ext in (".json", ".lua"))
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for path in paths:
            z.write(path, path.relative_to(ROOT))
    return buf.getvalue()


def package(exe, output):
    gui = importlib.import_module("dcs-switch-randomizer-qt")
    if exe.stem != "dcs-switch-randomizer-v" + gui.exe_version():
        raise ValueError("The executable name must match version.txt")
    controls, locked = StringIO(), StringIO()
    table, protected = csv.writer(controls), csv.writer(locked)
    table.writerow(HEADER)
    protected.writerow(["profile", "unit", "aliases", "id", "control", "device", "command", "argument"])
    with ZipFile(output, "x", ZIP_DEFLATED) as archive:
        archive.write(exe, exe.name)
        archive.writestr("DSR-source.zip", source_archive([*gui.PROFILE_KEYS, "a10a", "su33", "su25t", "f15ex"]))
        for name in DOCS:
            archive.write(ROOT / name, name)
        for name, path in notices():
            archive.write(path, "licenses/" + name + ".txt")
        for name in [*ART, "core.lua"]:
            archive.write(DSR / name, "DSR/" + name)
        for label, key in gui.AIRCRAFT:
            for ext in (".json", ".lua"):
                name = key + ext
                archive.write(DSR / name, "DSR/" + name)
            data = gui.prepare_profile(key)
            unit, aliases = data["aircraft"], data.get("aliases", [])
            for ac in [unit, *aliases]:
                for row in rows(data):
                    table.writerow([ac, *row, data.get("bios_module", "local definitions")])
            for c in data["controls"]:
                if is_locked(unit, c):
                    commands = {c["cmd"]} | {p["cmd"] for p in c.get("positions", []) if "cmd" in p}
                    protected.writerow([label, unit, " | ".join(aliases), c["id"], c["label"],
                                        c["dev"], " | ".join(map(str, sorted(commands))), c.get("arg", "")])
        for name, data in [("controls", controls), ("locked-controls", locked)]:
            archive.writestr(name + ".csv", data.getvalue().encode("utf-8-sig"))
    with ZipFile(output) as z:
        if z.testzip() or output.stat().st_size >= 300_000_000:
            raise ValueError("Invalid or oversized distribution")
        with ZipFile(BytesIO(z.read("DSR-source.zip"))) as src:
            if src.testzip() or any(src.read(f) != z.read(f) for f in z.namelist()
                                    if f.startswith("DSR/") or f in DOCS):
                raise ValueError("Source mismatch")
    print(output, output.stat().st_size, "bytes")


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]))
