"""Check DSR beta profiles against a DCS-BIOS aircraft_modules directory without running Lua."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

if __package__:
    from .audit_profiles import DSR, HEADER, rows
else:
    from audit_profiles import DSR, HEADER, rows

# Accept only direct calls with literal arguments or simple numeric table fields.
NUMBER = r'-?\d+(?:\.\d+)?'
LABELS = r'\{ "[^"]+"(?:, "[^"]+")+ \}'
DEFINITION = re.compile(
    r'^\w+:define(ToggleSwitch|Potentiometer|Tumb|3PosTumb|MultipositionSwitch)'
    r'\("([^"]+)", ([\w.]+), ([\w.]+), (\d+), '
    rf'(?:(\d+), ({NUMBER}), |({NUMBER}), (\{{ {NUMBER}, {NUMBER} \}}), nil, false, |'
    rf'(nil|\{{ {NUMBER}, {NUMBER} \}}), )?(?:"[^"]+"|\w+), "[^"]+"'
    rf'(?:, \{{ positions = ({LABELS}|positions\.\w+) \}})?\)\s*$'
)


def definitions(text, position_names=None):
    numbers = dict(re.findall(r"^local (\w+) = (\d+)$", text, re.M))
    tables = {}
    for table, body in re.findall(r'local (\w+)\s*=\s*\{(.*?)\n\}', text, re.S):
        for field, number in re.findall(r'^\s*(\w+)\s*=\s*(\d+)\s*,', body, re.M):
            numbers[table + "." + field] = number
        for field, labels in re.findall(rf'^\s*(\w+)\s*=\s*({LABELS}),', body, re.M):
            tables[table + "." + field] = labels

    found = {}
    for line in text.splitlines():
        match = DEFINITION.match(line)
        if not match:
            continue
        kind, key, device, command, arg, count, increment, step, limits, axis, labels = match.groups()
        key = key.lower()
        device = numbers.get(device, device)
        command = numbers.get(command, command)
        if not device.isdigit() or not command.isdigit():
            continue
        names = re.findall(r'"([^"]+)"', tables.get(labels, labels or ""))
        if labels and not names:
            continue
        # Accept only the argument layout specific to this helper.
        if kind == "MultipositionSwitch":
            if not count or len(names) != int(count) or float(increment) <= 0:
                continue
            values = [round(i * float(increment), 6) for i in range(len(names))]
            kind = "discrete"
        elif kind == "Tumb":
            # Only fixed, non-cyclic selectors with a label for every detent.
            if not (step and names):
                continue
            low, high = map(float, limits[1:-1].split(","))
            values = [round(low + float(step) * i, 6) for i in range(len(names))]
            if float(step) <= 0 or values[-1] != high:
                continue
            kind = "discrete"
        elif kind == "Potentiometer":
            if not axis or labels:
                continue
            low, high = (0, 1) if axis == "nil" else map(float, axis[1:-1].split(","))
            values = [round(low + (high - low) * i / 4, 6) for i in range(5)]
            kind = "continuous"
        else:
            if axis or step or count:
                continue
            values = [-1, 0, 1] if kind == "3PosTumb" else [0, 1]
            if (names or kind == "3PosTumb") and len(names) != len(values):
                continue
            kind = "discrete"
        if names and position_names is not None:
            position_names[key] = names
        found[key] = None if key in found else (int(device), int(command), int(arg), kind, values)
    return found


def audit(data, root):
    text = (root / (data["bios_module"] + ".lua")).read_text(encoding="utf8")
    registration = re.search(r'Module:new\("[^"]+", \w+, \{([^}]+)\}', text)
    declared = set(re.findall(r'"([^"]+)"', registration[1])) if registration else set()
    names = [data["aircraft"], *data.get("aliases", [])]
    if not set(names) <= declared:
        raise ValueError(f"Unknown units: {set(names) - declared}")
    position_names = {}
    bindings = definitions(text, position_names)
    for c in data["controls"]:
        key = c["id"]
        positions = c.get("positions", [])
        if key in position_names and [p["label"] for p in positions] != position_names[key]:
            raise ValueError(f"{names[0]} {key}: expected positions {position_names[key]}")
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
