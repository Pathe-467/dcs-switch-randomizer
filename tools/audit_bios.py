"""Check DSR beta profiles against a DCS-BIOS aircraft_modules directory without running Lua."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

from audit_profiles import DSR, HEADER, rows

# Accept only direct calls with literal arguments or simple numeric table fields.
DEFINITION = re.compile(
    r'^\w+:define(ToggleSwitch|Potentiometer)\("([^"]+)", ([\w.]+), ([\w.]+), '
    r'(\d+), (?:(nil|\{[^}]+\}), )?(?:"[^"]+"|\w+), "[^"]+"'
    r'(?:, \{ positions = \{ "NORM", "COVERT" \} \})?\)\s*$'
)


def definitions(text):
    numbers = dict(re.findall(r"^local (\w+) = (\d+)$", text, re.M))
    for table, body in re.findall(r'local (\w+)\s*=\s*\{(.*?)\n\}', text, re.S):
        for field, number in re.findall(r'^\s*(\w+)\s*=\s*(\d+)\s*,', body, re.M):
            numbers[table + "." + field] = number

    found = {}
    for line in text.splitlines():
        match = DEFINITION.match(line)
        if not match:
            continue
        kind, key, device, command, arg, limits = match.groups()
        device = numbers.get(device, device)
        command = numbers.get(command, command)
        if not device.isdigit() or not command.isdigit():
            continue
        if kind == "Potentiometer":
            if not limits:
                continue
            low, high = (0, 1) if limits == "nil" else map(float, limits[1:-1].split(","))
            values = [round(low + (high - low) * i / 4, 6) for i in range(5)]
            kind = "continuous"
        else:
            values = [0, 1]
            kind = "discrete"
        key = key.lower()
        found[key] = None if key in found else (int(device), int(command), int(arg), kind, values)
    return found


def audit(data, root):
    text = (root / (data["bios_module"] + ".lua")).read_text(encoding="utf8")
    registration = re.search(r'Module:new\("[^"]+", \w+, \{([^}]+)\}', text)
    declared = set(re.findall(r'"([^"]+)"', registration[1])) if registration else set()
    names = [data["aircraft"], *data.get("aliases", [])]
    if not set(names) <= declared:
        raise ValueError(f"Unknown units: {set(names) - declared}")
    bindings = definitions(text)
    for c in data["controls"]:
        key = c["id"]
        positions = c.get("positions", [])
        values = [p["delta"] for p in positions] or c.get("values", [0, .25, .5, .75, 1])
        actual = (c["dev"], c["cmd"], c["arg"], c["type"], values)
        if (actual != bindings.get(key) or "interface" in c or "release" in c
                or "fixed_percent" in c or any(
                    set(p) - {"label", "weight", "is_default", "delta"} for p in positions)):
            raise ValueError(f"{names[0]} {key}: {actual} vs {bindings.get(key)}")
    for name in names:
        for row in rows(data):
            yield [name, *row, "DCS-BIOS " + data["bios_module"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(HEADER)
    profiles = controls = units = 0
    for path in sorted(DSR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if "bios_module" in data:
            writer.writerows(audit(data, args.root))
            profiles += 1
            controls += len(data["controls"])
            units += 1 + len(data.get("aliases", []))
    if not profiles:
        parser.error("No beta profiles found")
    print(f"{profiles} profiles, {units} unit names, {controls} controls", file=sys.stderr)


if __name__ == "__main__":
    main()
