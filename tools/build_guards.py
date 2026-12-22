"""Regenerate the Lua command guard after editing cockpit_policy.py or bindings."""
import json
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cockpit_policy import LOCKED

START = "-- BEGIN GENERATED COCKPIT GUARDS"
END = "-- END GENERATED COCKPIT GUARDS"


def guards():
    # Include every alternate command and alias, even for disabled entries.
    units = {}
    for file in (ROOT / "DSR").glob("*.json"):
        data = json.loads(file.read_text(encoding="utf-8-sig"))
        for name in [data["aircraft"], *data.get("aliases", [])]:
            units[name] = {c["id"]: c for c in data["controls"]}
    lines = [START, "local protected = {}"]
    previous = {}
    for unit, ids in sorted(LOCKED.items()):
        by_device = defaultdict(set)
        for key in ids:
            c = units[unit][key]
            by_device[c["dev"]].add(c["cmd"])
            for p in c.get("positions", []):
                if "cmd" in p:
                    by_device[c["dev"]].add(p["cmd"])
        binding = []
        for dev, commands in sorted(by_device.items()):
            fields = ", ".join(f"[{cmd}]=true" for cmd in sorted(commands))
            binding.append(f"    [{dev}] = {{{fields}}},")
        target = f'protected["{unit}"]'
        signature = tuple(binding)
        if signature in previous:
            lines.append(f"{target} = {previous[signature]}")
        else:
            previous[signature] = target
            lines.extend([target + " = {", *binding, "}"])
    return "\n".join([*lines, END])


if __name__ == "__main__":
    path = ROOT / "DSR" / "core.lua"
    text = path.read_text(encoding="utf8")
    left = text.index(START)
    right = text.index(END, left) + len(END)
    path.write_text(text[:left] + guards() + text[right:], encoding="utf8", newline="\n")
