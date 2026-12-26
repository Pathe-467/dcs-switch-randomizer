# Changelog

All notable changes to DCS Switch Randomizer (DSR) are documented here.

---

## [v3.1.1] — 2026-12-26

### Changed

- **Groups** opens by default on fresh installs and reinstalls. Click an
  aircraft name to see its groups without enabling it. Updates preserve
  the saved layout.
- Olive Classic uses Consolas and Olive Flight Deck uses Segoe UI. Midnight
  now uses Arial.
- Classic and Flight Deck default to 100% background opacity, Olive Classic
  to 70%, and Olive and Olive Flight Deck to 60%. Each theme remembers its
  own setting.

## [v3.1.0] — 2026-12-25

### Added

- 44 selectable profiles covering 62 DCS unit names and 1,987 controls. The
  29 profiles based on published DCS-BIOS mappings retain their beta labels.
- A single workspace with aircraft search, control groups, alphabetical
  filters, editable probability bars and fixed or randomized knob positions.
- Eleven themes with individual cockpit background settings, a Windows icon
  and status badges. Classic starts at 50% opacity and Olive at 60%.

### Changed

- Fresh installs start with no aircraft selected. Deactivate pauses editing
  and Activate restores the saved selection. Discard reverts pending edits.
- Installation and updates preserve unrelated export hooks. Backup and
  rollback handling protects existing files during changes.
- Updated cockpit mappings, command guards and defaults. The final release
  keeps the profiles and commands from beta 7.
- The Windows ZIP includes the source, license information, build instructions
  and README screenshots. DSR software is licensed under GPL-3.0-only.

## [v3.0.1] — 2026-06-18

### Added

**Application icon**
`DSR/dsricon.ico` and `DSR/dsricon.png` added. The PyInstaller build now passes `--icon "DSR\dsricon.ico"` for the compiled executable, and `dcs-switch-randomizer-qt.py` sets the same image as the running window/taskbar icon via `QIcon`.

---

### Changed

**A-10C II Thunderbolt II — control set revised**
Defined controls grew from 120 to 212. Much of the change is relabeling existing entries to match exact in-sim control names (e.g. "CICU On/Off" → "Turn On/Off CICU", "Zeroize Cover" → "Zeroise Cover"); the remainder are new entries (radios, lighting, fire suppression, SAS, IFF, and others) not previously covered. Several existing controls also had their position weights retuned, e.g. APU On/Off: ON 20%→10%, OFF 80%→90%.

**MiG-21bis — control set revised**
Defined controls grew from 138 to 181, with the same pattern of relabeling toward in-sim terminology, new entries, and weight retuning (e.g. Flaps Landing: ON 15%→0%, now locked to OFF/cold-start).

---

### Fixed

**A-10C II — UHF Volume device/command corrected**
Was `dev=54, cmd=3011`. Corrected to `dev=58, cmd=3008`.

**MiG-21bis — Radio Channel rebuilt as a discrete control**
Was `type: "continuous"` with no `positions` array. Replaced with a 20-position `discrete` definition using `delta` steps of 0.05 per channel, matching the control's actual step size. Channels 2–20 are currently weighted 0; channel 1 (cold-start) is weighted 100.

**UH-1H — CB Pressure Torque(N/F) command corrected**
Was `cmd=3095`. Corrected to `cmd=30295`. `uh1h.lua` has been regenerated and no longer references the old value.

---

## [v3.0.0] — 2026-06-12

### Added

**GUI application (dcs-switch-randomizer-qt.py + aircraft_settings.py)**
A full PyQt5 desktop application replaces all manual file editing. The main window handles Install / Uninstall, per-aircraft Activate / Deactivate, and Export.lua hook chaining (DCS-BIOS, SRS, Tacview compatible). A persistent side-by-side settings window exposes per-switch probability sliders, weight editing, and defaults reset for each aircraft. All operations that previously required editing JSON or Lua files by hand are now accessible through the UI.

**JSON control definition system**
Each aircraft is now defined by a canonical `<key>.json` file. Lua files are generated from JSON via `generate_lua()` and are treated as derivative artifacts. User-modified settings live in `Saved Games\DCS\Scripts\DSR\<key>.json`; factory defaults are backed up to a `json_defaults\` subfolder on first install.

**Four new aircraft modules**
A-10C II Thunderbolt II (`a10cii`), UH-1H Huey (`uh1h`), MiG-21bis (`mig21bis`), and Spitfire LF Mk. IX (`spitfirelfmkix`) added, bringing the total to nine supported modules.

**Pending-changes indicator**
Both the main window and the settings dialog show an amber indicator whenever there are unsaved changes, preventing accidental loss of edits.

**Export / Import Settings**
Settings can be exported to a dated backup folder and restored from a previous export, without touching the factory defaults.

**Reset to Defaults**
Per-aircraft factory reset dialog resets only the selected aircraft, leaving others untouched.

**`select_one` control type**
Radio-group buttons (e.g., F-14B HUD Mode) where selecting one position deactivates the others are now modelled as `select_one`. UI renders identically to `discrete`.

**`skip_command` flag**
Cockpit covers that behave as toggles (e.g., Arm Ground Safety Override Cover, Zeroize Cover) are marked `skip_command: true`. The engine skips `performClickableAction` for these entries and relies on the cover's natural toggle behaviour.

---

### Changed

**Project renamed to DCS Switch Randomizer (DSR)**
Repository moved from `dcs-cockpit-randomizer` to `dcs-switch-randomizer`. All internal paths, log tags, block markers, and folder names updated accordingly (`CockpitRandomizer\` → `DSR\`, `COCKPIT_RANDOMIZER` → `DCS_SWITCH_RANDOMIZER`, `[CR:begin/end]` → `[DSR:begin/end]`).

**Distribution format**
Release artifact is now `dcs-switch-randomizer-<tag>.zip` containing `dcs-switch-randomizer-<tag>.exe` and the `DSR\` folder. No Python installation required.

**Weight-based randomization**
Control positions now carry explicit integer weights. The engine expands weights into a `vals` array at load time. Weight=0 removes a position from the pool entirely; the default (cold-start) position auto-adjusts to keep the total at 100 when other weights are edited through the UI.

---

### Known Limitations

**F-16C — FUEL MASTER Switch**
Switch state is controlled by the simulation engine and overrides any Export Lua command. Only the cover is randomized.

**F-14B — TACAN Mode Selector / UHF ARC-159 Freq Mode / UHF ARC-159 Function**
`multiposition_switch_limited` controls do not respond to `performClickableAction` via Export Lua regardless of command ID. Not randomized.

**F-14B — Temperature knob**
Device/command mapping unconfirmed. Not randomized pending verification.

**F/A-18C — LST/NFLR Switch and FLIR Switch**
TGP_INTERFACE is a C++ DLL device. Export Lua cannot reach it via `performClickableAction`. Neither switch is randomizable through this mechanism.

**F/A-18C — Right-console CBs (standard command IDs)**
CB FCS CHAN 3/4, CB HOOK, and CB LG are accessible only via `_EXT` trigger-based command IDs. `_EXT` commands fire unconditionally — the delta model does not apply.

---

## [v0.2.0] — 2026-05-31

### Added

**core.lua — `run()` dispatch path**
Switch table entries now support a `run` field containing a custom function. When present, the engine calls `run(device)` instead of the standard `performClickableAction(cmd, val)` path. This allows a single entry to issue multiple device calls, implement conditional logic, or handle trigger-based controls that are incompatible with the delta model. Log output for `run`-type entries reports `cmd=multi` and `val=<custom>`.

**F-4E Phantom II — additional circuit breakers**
Seven circuit breakers added: Landing Gear CB, Speed Brake CB, STAB Feel-Trim CB, AIL Feel-Trim CB, Rudder Trim CB, Trim Controls CB, Flaps CB. Each has a ~10% chance of being found pulled.

**F-4E Phantom II — DCU arm station selectors**
Five weapon station arm selectors added (Left Outer, Left Inner, Center, Right Inner, Right Outer), each with a ~10% chance of being found ARMED.

**F/A-18C Hornet — right-console circuit breakers**
CB FCS CHAN 3, CB FCS CHAN 4, CB HOOK, and CB LG added. These controls sit on the right console sub-panel and require `_EXT` command IDs because Export Lua cannot reach them via the main panel object. Each is implemented via `run()` and fires at ~5% probability.

**F/A-18C Hornet — additional systems**
External Power Switch, Selective Jettison Knob, Throttles Friction Adjusting Lever, ILS Channel Selector Switch, ILS UFC/MAN Switch, IFF Master Switch, IFF Mode 4 Switch, Hydraulic Isolate Override Switch, External Wing Tanks Fuel Control Switch, External Centerline Tank Fuel Control Switch, Suit Temperature Knob, Cabin Temperature Knob, and Shoulder Harness Control Handle added. Volume knobs expanded to include RWR, MIDS A, MIDS B, ICS, VOX, and AUX.

**F-16C Viper — new controls**
TRIM/AP DISC Switch, GND JETT ENABLE Switch, External Fuel Transfer Switch, and EPU System added. The EPU entry uses `run()` to model six distinct cover/switch state combinations with correct mechanical interlock behavior.

---

### Changed

**core.lua — randomization loop**
The loop now checks for `sw.run` before selecting from `sw.vals`. When `sw.run` is present, custom logic executes directly and `sw.vals`/`sw.cmd` are ignored for that entry. Log format adapts accordingly.

**F-16C Viper — command IDs corrected across most entries**
Command IDs for the majority of F-16C switches were incorrect in v0.1.0 due to a misread of `command_defs.lua`. Affected switches include PROBE HEAT, MANUAL TF FLYUP, DIGITAL BACKUP, ALT FLAPS, ENGINE FEED, FUEL QTY SEL, AIR REFUEL, ANTI-SKID, and several MMC/SMS entries. All corrected to match the actual device tables.

**F-16C Viper — STORES CONFIG Switch cold-start logic corrected**
v0.1.0 incorrectly assumed cold-start default is CAT I. Actual cold-start position is CAT III. Dominant outcome is now CAT I (+1 delta, 60%).

**F-16C Viper — ANTI-SKID Switch cold-start logic corrected**
v0.1.0 treated the switch as cold-starting at ANTI-SKID. Actual cold-start position is PARKING BRAKE. Dominant outcome is now ANTI-SKID (+1 delta, 90%).

**F-16C Viper — RDR ALT Switch dominant state changed**
Dominant outcome is now OFF (−1 delta, 90%) rather than stay-at-STBY.

**F-16C Viper — FCR Switch probability revised**
Probability of FCR being found OFF increased from 15% to 30%.

**F-16C Viper — AIR SOURCE Knob distribution revised**
OFF weighted at 60% (up from ~5%), NORM at 30%, reflecting that ECS is typically shut down between sorties.

**F-16C Viper — LASER ARM Switch probability revised**
Split changed to 70% OFF / 30% ARM, reflecting the possibility of the laser having been left armed after a previous sortie.

**F-14B Tomcat — AFCS Stability Augmentation probability revised**
Dominant outcome changed to ON (67%), reflecting that SAS is normally left engaged between sorties.

**F-14B Tomcat — Autopilot submode switches corrected**
Altitude Hold, Heading/Ground Track, and Vector/ACL entries were debug-mode stubs in v0.1.0 (always nonzero). Replaced with proper weighted delta entries.

**F-5E Tiger II — Left/Right Fuel Shutoff Switches commented out**
Both switches are defined but inactive. Covers remain randomized.

**F-5E Tiger II — Pitot Anti-Ice and Left Boost Pump probability tightened**
Default stay probability increased from 90% to 95% for both.

**F-5E Tiger II — External Stores Selector distribution revised**
SAFE (stay) probability reduced from 88% to 60%; BOMB, RKT DISP, and RIPL each take ~10%, reflecting that this selector is mission-dependent.

---

### Fixed

**F-14B Tomcat — TACAN Mode Selector removed**
`multiposition_switch_limited` controls on dev=47 do not respond to `performClickableAction` via Export Lua and were silently ignored by DCS. Entry removed.

**F-14B Tomcat — UHF ARC-159 Freq Mode and Function selectors removed**
Both `multiposition_switch_limited` selectors produced no physical movement when called via Export Lua, confirmed across multiple command ID variants including `dev=0`. Both entries removed.

**F-14B Tomcat — Temperature knob removed**
Device/command mapping for the cockpit temperature knob (dev=12, cmd=3651) could not be confirmed to produce visible movement. Entry removed pending verification.

**F/A-18C Hornet — TACAN Volume Knob command corrected**
v0.1.0 used cmd=3032 (`TCN_Volume_AXIS`). Correct command for Export Lua is cmd=3008 (`TCN_Volume`).

**F/A-18C Hornet — LST/NFLR Switch removed**
TGP_INTERFACE (dev=62) is a C++ DLL device and is not accessible from Export Lua via `performClickableAction`. Entry removed.

**F-16C Viper — LANDING TAXI LIGHTS Switch command corrected**
v0.1.0 used cmd=3006, which overlaps with the MASTER Switch. Correct command is cmd=3008.

**F-16C Viper — CMDS switch ordering corrected**
RWR Source and Jammer Source command IDs were swapped in v0.1.0. Corrected to match `command_defs.lua`: RWR Source=3001, Jammer Source=3002, MWS Source=3003.

**F-16C Viper — Expendable Category Switch labels corrected**
Labels read "Expandable" in v0.1.0. Corrected to "Expendable" throughout.

---

### Known Limitations

**F-16C — FUEL MASTER Switch**
The switch state is controlled by the simulation engine and overrides any Export Lua command. Only the cover is randomized.

**F-14B — TACAN Mode Selector / UHF ARC-159 Freq Mode / UHF ARC-159 Function**
These `multiposition_switch_limited` controls do not respond to `performClickableAction` via Export Lua regardless of command ID. Confirmed through in-sim testing. Not randomized.

**F-14B — Temperature knob**
Device/command mapping unconfirmed. Not randomized pending verification.

**F/A-18C — LST/NFLR Switch and FLIR Switch**
TGP_INTERFACE is a C++ DLL device. Export Lua cannot reach it via `performClickableAction`. Neither switch is randomizable through this mechanism.

**F/A-18C — Right-console CBs (standard command IDs)**
CB FCS CHAN 3/4, CB HOOK, and CB LG cannot be reached using standard command IDs because Export Lua only dispatches to clickables on `ccF18MainPanel`. Accessible only via `_EXT` trigger-based variants, which this release uses. `_EXT` commands fire unconditionally — the delta model does not apply.

---

## [v0.1.0] — initial release

- F-4E Phantom II support
- F/A-18C Hornet support
- F-14B Tomcat support
- F-16C Viper support
- F-5E Tiger II support
- Cold-start RPM guard
- Weighted randomization engine
- Export.lua hook chaining (DCS-BIOS, SRS, Tacview compatible)
- Per-aircraft configurable delay
- Full activity logging under `DCS_SWITCH_RANDOMIZER` tag
