"""Read trusted local DCS module definitions and emit a DSR command list on stdout."""
import argparse
import csv
import json
from pathlib import Path
import sys

from lupa.lua51 import LuaRuntime

DSR = Path(__file__).resolve().parents[1] / "DSR"
sys.path.insert(0, str(DSR.parent))
from cockpit_policy import is_locked

HEADER = ["aircraft", "id", "control", "enabled", "interface", "device", "command",
          "argument", "position", "value", "release", "weight_pct", "locked", "check"]
MODULES = {
    "fa18c": "FA-18C", "f16c": "F-16C", "f4e": "F-4E",
    "a10cii": "A-10C_2", "a10c": "A-10C", "f5e": "F-5E 2024",
    "tf51d": "TF-51D", "spitfirelfmkix": "SpitfireLFMkIX", "uh1h": "Uh-1H",
    "mig21bis": "MIG-21bis", "f14b": "F14", "f14bu": "F14",
    "ajs37": "AJS37", "mig29": "MiG-29-Fulcrum", "f100d": "F-100D",
}
LIGHTS = ("a10a", "su33", "su25t", "f15ex")
# Explicit include list. Module code has no file loader, OS or Python API.
LOADER = """
local stub = setmetatable({}, {__index=function(t,k) return k end})
local env = {
    math=math, string=string, table=table, pairs=pairs, ipairs=ipairs, type=type,
    tonumber=tonumber, tostring=tostring, next=next, unpack=unpack, assert=assert,
    error=error, select=select, setmetatable=setmetatable, rawget=rawget, rawset=rawset,
    LockOn_Options={script_path='', common_script_path='', cockpit_language='english',
                    init_conditions={}},
    require=function() return {translate=function(s) return s end} end,
    base_script_path='', class_type=stub, sound=stub, sounds=stub, device_timer_dt=0.05,
    dofile=function() end, _=function(s) return s end, print=function() end
}
env._G = env
return function(name, arc210)
    env.get_aircraft_type = function() return name end
    env.ARC_210_ENABLED = arc210
    return env, function(code, file)
        local chunk = assert(loadstring(code, file))
        setfenv(chunk, env)
        chunk()
    end
end
"""


def cockpit_environment(root, key, aircraft):
    folder = root / "Mods" / "aircraft" / MODULES[key] / "Cockpit"
    if (folder / "Scripts" / "clickabledata.lua").is_file():
        folder /= "Scripts"
    lua = LuaRuntime(encoding="latin1", register_eval=False, register_builtins=False)
    env, load = lua.execute(LOADER)(aircraft, key == "a10cii")
    for file in ("draw_args.lua", "devices.lua", "command_defs.lua",
                 "clickable_defs.lua", "clickable_dsl.lua", "clickabledata.lua"):
        path = folder / file
        if path.is_file() or file == "clickabledata.lua":
            load(path.read_bytes().removeprefix(b"\xef\xbb\xbf"), file)
    return env


def bindings(root, key, aircraft):
    env = cockpit_environment(root, key, aircraft)
    result = set()
    for element in env.elements.values():
        if element.device is None or not element.arg:
            continue
        for actions in (element.action, element.stop_action):
            if actions:
                for i, cmd in actions.items():
                    arg = element.arg[i] if element.arg[i] is not None else element.arg[1]
                    if cmd:
                        result.add((element.device, cmd, arg))
    return result


def rows(profile):
    for c in profile["controls"]:
        locked = is_locked(profile["aircraft"], c)
        for pos in ([{}] if c["type"] == "continuous" else c.get("positions", [{}])):
            cmd = pos.get("cmd", c.get("cmd"))
            arg = pos.get("arg", c.get("arg"))
            release = pos.get("release", c.get("release", ""))
            if pos.get("skip_command"):
                value, release = "skip", ""
            elif c["type"] == "continuous":
                value = " | ".join(map(str, c.get("values", [0, .25, .5, .75, 1])))
            elif c.get("interface") == "LoSetCommand":
                value = "cycle" if cmd == 328 else "toggle"
            else:
                value = pos.get("delta", 1)
            weight = pos.get("weight", "")
            if c["type"] == "continuous":
                weight = " | ".join(map(str, c.get("sample_weights", [20] * 5)))
            yield (c["id"], c["label"], c["enabled"] and not locked, c.get("interface", "performClickableAction"),
                   c["dev"], cmd, arg, pos.get("label", ""), value, release, "" if locked else weight, locked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="DCS World installation directory")
    parser.add_argument("keys", nargs="*", help="DSR keys (default: all revised profiles)")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADER)
    errors = set()
    for key in args.keys or [*MODULES, *LIGHTS]:
        if key not in MODULES and key not in LIGHTS:
            parser.error(f"Unknown profile: {key}")
        data = json.loads((DSR / f"{key}.json").read_text(encoding="utf8"))
        for name in [data["aircraft"], *data.get("aliases", [])]:
            available = bindings(args.root, key, name) if key in MODULES else None
            for row in rows(data):
                interface, dev, cmd, arg = row[3:7]
                if available is not None and arg is None:
                    # Legacy JSON does not always store a draw argument. Only infer
                    # it when the installed definitions give one unique match.
                    matches = {a for d, c, a in available if (d, c) == (dev, cmd)}
                    valid = interface == "performClickableAction" and len(matches) == 1
                    if valid:
                        row = (*row[:6], matches.pop(), *row[7:])
                    check = "device/command; argument from DCS"
                elif available is None:
                    valid = interface == "LoSetCommand" and cmd in (175, 300, 328)
                    check = "lights allowlist"
                else:
                    valid = interface == "performClickableAction" and (dev, cmd, arg) in available
                    check = "device/command/argument"
                if not valid:
                    errors.add((name, row[0], dev, cmd, arg))
                writer.writerow([name, *row, check if valid else "MISMATCH"])
    for mismatch in sorted(errors):
        print("Mismatch:", *mismatch, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
