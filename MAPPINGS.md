# Cockpit mappings for 3.1.0-beta.1

The app lists 44 profiles. Fifteen were checked against installed cockpit
definitions and 29 against published DCS-BIOS mappings. The release CSV covers
the 44 visible profiles. Four legacy lighting references are included in
the source for offline tests only. Empty arguments are unspecified.
No DCS session was run. The checks below cover the command data and DSR
execution path. They cannot establish how a particular DCS device responds.

## Test findings

The Lua 5.1 simulation covered 62 DCS unit names. The startup delay now
requires a stable registered name. A missing name, an unsupported unit or
a change of unit before the first draw restarts the timer. After one draw
the engine waits for a new export session.

The final simulation exercised 18,600 cold starts and 744 hot, threshold
or missing-RPM scenarios over installation, update and reset. All 1,622
enabled control distributions matched their profiles at each stage.
These tests verify emitted commands, not cockpit movement.

The F/A-18C audit matched 86 device/command pairs to installed definitions
and 86 argument numbers to the supplied Hornet spreadsheet. Direct input checks include the
combined press/release bindings for Hook Bypass and External Power.
HUD Symbology Reject (34/3001), HUD Video Control (34/3005) and IR Cooling
(23/3013) now use 0.2, 0.1 and 0 for their three positions, in profile order.
Generator NORM retains its previously tested override of 2 on both sides.
The Defog Handle samples still span 0 to 1 within a signed axis.

The stock F-16C Lua now uses the JSON distribution on all active controls.
There were 70 historical differences. Update
recognizes the original and Master Arm-only stock versions.

F-4E IFF Master Mode is now one five-position command 4/3005, argument 1521.
The installed pilot keyboard binding gives OFF, STBY, LOW, NORM, EMER.
When merging old settings, a single customized distribution takes priority.
If both were customized, the last enabled writer wins. The local Defog Handle
is 26/3019, argument 1359. The installed clickable definition explicitly
marks it as not simulated. The binding alone cannot confirm any effect.

## Reading the list

The Windows ZIP includes `controls.csv`. Each row gives a DCS unit name, control
ID, label, enabled flag, interface, device, command, draw argument, position,
input value, optional release value, weight and lock status. A knob lists its possible
inputs on one line. Aliases are repeated to support filtering by DCS name.

`performClickableAction` takes the command and value on the specified device.
The argument is a separate animation channel read through device 0. A command
can represent an absolute setting, a relative change, a button press or a
toggle. Its input range can differ from the animation range. Use the local
input definitions and startup macros to interpret the direction.

- `skip` sends nothing. Numeric zero is a real input.
- A release value sends a second call on the selected command immediately.
  A device that samples once per frame may miss a short press.
- A position can override the command for one side of a switch.
- A weight of 0 excludes a draw at factory settings. The enabled flag applies
  to the entire control. Counts below include controls disabled by default.
- Random draws from the listed samples using the corresponding percentages. Fixed interpolates between
  the first and last sample at the selected percentage, including reversed
  ranges. For example, 75% of a 0 to 0.8 range sends 0.6. Fixed and 100%
  switch weights each guarantee
  the selected input only. Power, interlocks, multicrew state and module
  logic can all affect the result.

## Protected controls and factory probabilities

The Windows ZIP includes a separate locked-controls.csv with 115 entries
across 11 profiles. Counts exclude aliases. The policy covers both A-10s
(27 each), MiG-21bis (38), Spitfire (5), F-5E (4), UH-1H, F-16C, F-4E
and F/A-18C (3 each), and both Tomcat profiles (1 each). It applies to
the named control and any additional command used for another position.
The settings panel omits the editors. Import ignores saved preferences
for these entries. The Lua registry filters protected device/command pairs,
including older stock scripts. DSR sends no command, even for a position
labelled OFF. Master Arm, CBs, warning volumes and canopy defog remain editable.
This list covers reviewed DSR bindings. Other mods and manual cockpit
actions are outside its scope.

The following are simulation presets chosen for variety during cold starts.
They are estimates without operational frequency data. User weights take
priority on unlocked controls. Master Arm remains adjustable.

| Selection | Default |
|---|---|
| A-10C and II Master Arm | SAFE 97%, TRAIN 2%, ARM 1% |
| F/A-18C Master Arm | SAFE 99%, ARM 1% |
| F-16C Master Arm | OFF 97%, SIMULATE 2%, MASTER ARM 1% |
| UH-1H armament | OFF 95%, SAFE 4%, ARMED 1% |
| Spitfire gun safety | SAFE 99%, FIRE 1% |
| Most audio, display and environmental knobs | 5%, 20%, 50%, 20%, 5% in input order |
| Selected lighting knobs | 60%, 20%, 10%, 5%, 5% |
| Selected trim wheels | 0%, 5%, 90%, 5%, 0% |

For UH-1H the installed startup and shutdown macros indicate Battery OFF
uses 1 and Main Fuel OFF uses 0. Each now draws OFF at 99%. Knobs with
no sample_weights retain their original uniform draw. Fixed bypasses
the distribution, including at 0% and 100%. The original three profiles
retain their existing knob distributions.

## Coverage

| Profile | Controls | Important checks |
|---|---:|---|
| F/A-18C | 86 | Two HUD selectors and IR Cooling use the direct command range |
| F-16C | 109 | Stock probabilities match the editor |
| F-4E | 78 | Consolidated IFF Master Mode and corrected Defog Handle binding |
| A-10C | 203 | VHF AM on 55, VHF FM on 56, legacy TISL on 57 |
| A-10C II | 203 | ARC-210 on 55, no legacy TISL wheels, Scorpion HMCS |
| F-5E-3 | 129 | Radar brightness 17/3008/70, persistence 17/3009/69, video 17/3010/68. DF/TACAN uses 0 and 0.1 |
| F-14A/B | 41 | 135-GR, 95-GR, 135-GR-Early and B share the same pilot controls and 3.1 s delay. VDI landing mode 3225, navigation steering buttons and radio volumes |
| F-14BU | 41 | HUD day/night and altimeter, DFCS, NVG flood. BU loads the shared F14 cockpit with its own submodel |
| MiG-21Bis | 181 | 13 discrete controls have more than one weighted outcome. Check radio, lights and ventilation |
| UH-1H | 136 | Pressure torque breaker 1/3095, UHF PRESET/MAN/GD XMIT at 0/0.1/0.2 |
| SpitfireLFMkIX | 49 | Includes CW. Oxygen valve, mixture and identification lamps |
| AJS37 | 26 | Lighting, radio, radar, TILS, navigation, transponder. Device 32 command 3100 uses 2 for IFF on and 1 for toggle |
| MiG-29 Fulcrum | 28 | Full-fidelity unit name includes the space. ADF, navigation, HUD, lighting, SPO-15 |
| F-100D | 20 | Console flood argument 443 and indirect lighting 444, RHAW, radio, environmental controls |
| TF-51D | 18 | Lighting, ventilation, oxygen, radio, IFF power and covers |

The 15 local profiles contain 1,348 controls, 1,205 enabled by default.
Their 1,397 distinct per-profile device/command/argument combinations match
the local definitions in DCS 2.9.34.31370. The audit checks each alias too.
It does not establish that the control label, direction, initial state or
timing is correct. In particular, verify A-10C electrically held switches,
CMSP, ARC-210 buttons and radio dials, F-14 navigation and display selections,
F-5E relative offsets and the UH-1H breaker in a cold cockpit.

**Reference only.** A-10A, Su-33, Su-25T and the F15EX V2.3 mod each have
three lighting inputs in the audit. These profiles are hidden and excluded
from Apply. Their local installations lack native
clickable tables. The DCS Export reference lists 175 for on-board lights,
300 for cockpit illumination and 328 for cycling the gear light. The audit
only checks this allowlist. The simulator may ignore a command. These
profiles have no feedback or absolute position guarantee. NS430 is an
accessory and has no independent unit profile.

## Additional profiles from DCS-BIOS

These 29 opt-in profiles cover 43 DCS unit names and 417 controls (319 knobs
and 98 two-position switches). Each uses a subset of the published controls.
The release CSV check column identifies the mapping source. The lowercase control ID maps to
the original identifier in the [DCS-BIOS catalog at 23d07a4](https://github.com/DCS-Skunkworks/dcs-bios/tree/23d07a46764a5ec481c17eb3238414c4d342dfe4/Scripts/DCS-BIOS/lib/modules/aircraft_modules).
The audit reads direct potentiometer and toggle declarations as text and checks
unit names, IDs, device, command, argument, type and inputs. DSR supplies the
weights, labels, sampling and timing. This is a consistency check against the
source used for the profiles. It cannot confirm the installed module version
or actual feedback. No DCS-BIOS installation is required to use the profiles.

| Profile | Controls | Knobs | Switches |
|---|---:|---:|---:|
| AH-64D Apache | 28 | 27 | 1 |
| Bf 109 K-4 | 9 | 3 | 6 |
| C-101CC / EB | 17 | 14 | 3 |
| C-130J-30 | 23 | 21 | 2 |
| CH-47F Chinook | 27 | 26 | 1 |
| Christen Eagle II | 7 | 2 | 5 |
| F-15E Strike Eagle | 23 | 20 | 3 |
| F-86F Sabre | 7 | 7 | 0 |
| F4U-1D Corsair | 10 | 9 | 1 |
| Fw 190 A-8 | 5 | 2 | 3 |
| Fw 190 D-9 | 8 | 5 | 3 |
| I-16 | 6 | 2 | 4 |
| JF-17 Thunder | 17 | 17 | 0 |
| Ka-50 / Ka-50 III | 20 | 12 | 8 |
| L-39C / ZA | 13 | 11 | 2 |
| La-7 | 8 | 3 | 5 |
| M-2000C | 18 | 16 | 2 |
| MB-339A / PAN | 16 | 14 | 2 |
| Mi-24P Hind | 16 | 11 | 5 |
| Mi-8MTV2 | 18 | 15 | 3 |
| MiG-15bis | 15 | 8 | 7 |
| MiG-19P | 12 | 7 | 5 |
| Mirage F1 | 17 | 15 | 2 |
| Mosquito FB Mk. VI | 17 | 12 | 5 |
| OH-58D Kiowa Warrior | 21 | 15 | 6 |
| P-47D Thunderbolt | 9 | 5 | 4 |
| P-51D Mustang | 14 | 10 | 4 |
| SA342 Gazelle | 11 | 7 | 4 |
| Yak-52 | 5 | 3 | 2 |

The supplied cockpit lists also supported the selected argument numbers for
AH-64D (28), CH-47F (27), F4U-1D (10), MB-339 (16), Mosquito (17), SA342 (11)
and P-47D (9). AV-8B is omitted because the two sources associate the same
argument numbers with different controls.

## Evidence and conflicts

- The installed module's `entry.lua`, cockpit scripts, joystick and keyboard
  bindings and `Macro_sequencies.lua` take priority for this build. In
  particular, the A-10C startup sequence sets CMSP switches 3010, 3012,
  3014 and 3016 on device 4 to 0.1 for ON. The two retained stable states
  are OFF and ON. MENU requires a separate momentary command. See the
  [A-10C processor](https://github.com/dcs-bios/module-a-10c/blob/master/A-10C.lua)
  and the [CMSP forum discussion](https://forum.dcs.world/topic/317164-a-10c-cmsp-switches-acting-weird/).
- Compare the [DCS-BIOS module catalog](https://github.com/DCS-Skunkworks/dcs-bios/tree/main/Scripts/DCS-BIOS/lib/modules/aircraft_modules)
  and [Tomcat mappings](https://github.com/dcs-bios/module-f-14b/blob/master/F-14B.lua).
  The local UH-1H counter gives 3021 + 74 = 3095. This supersedes the 30295
  value from 3.0.1 for this test build.
- The [ARC-210 discussion](https://forum.dcs.world/topic/351376-how-to-control-arc-210-function-dial-using-performclickableaction/)
  and [direct command reports](https://forum.dcs.world/topic/386372-device-functionality-when-using-direct-commands/)
  illustrate why a matching ID cannot guarantee a working setting.
  The [Stream Deck ID lookup](https://github.com/enertial/streamdeck-dcs-interface/blob/master/Sources/com.ctytler.dcs.sdPlugin/helpDocs/helpContents.md)
  offers another way to inspect IDs.
- [CLICKABLE-FC3](https://github.com/RedK0d/CLICKABLE-FC3) is a separate mod.
  This build assumes no additional cockpit mod. See also the
  [F-15EX discussion](https://forum.dcs.world/topic/387372-f-15ex-eagle-ii-standalone-mod-by-spino-virhed/).
- User-provided lists matched 71/129 F-5E, 19/20 F-100D, 43/49 Spitfire
  and 170/203 classic A-10C argument numbers after normalizing leading zeros.
  The A-10C comparison uses column C of the first two sheets. These are
  number matches only. The F-100D list repeats a lighting label, and
  Su-25T indicator numbers alone provide no input commands.

## Reproducing the checks

After editing cockpit_policy.py or a protected binding, run
`python -B tools/build_guards.py` to refresh the table in DSR/core.lua.
The tests check its contents against the source profiles.

Use Python 3.10+ with PyQt5 and Lupa (tested with 2.9). Run from the repository
root. The audit reads trusted local modules through a restricted Lua 5.1
environment. It does not run the sim or write to either DCS directory.
Pass profile keys after the installation path to check a subset.

```powershell
python -B -m unittest discover -s tests -v
python -B tools/audit_profiles.py 'P:\DCS World' | Set-Content -Encoding UTF8 local.csv
python -B tools/audit_bios.py '.\dcs-bios\Scripts\DCS-BIOS\lib\modules\aircraft_modules' | Set-Content -Encoding UTF8 bios.csv
```

Use a checkout of the linked DCS-BIOS revision for the last command. The release ZIP derives its CSV directly from the shipped profiles.

Each audit exits nonzero for missing bindings. The tests use an offscreen Qt
application, temporary Scripts tree and mocked Lua export functions. They
exercise every configured position including zero-weight options, aliases,
hot and cold RPM guards, hook chaining, update, save, import, reset, Tomcat migration and fixed dial values.

When reviewing a future authorized cockpit run, compare the logged command
with the later `OBSERVE` sample from the same cold start. A change means the
animation moved. A matching before/after reading may indicate an already
selected position, a blocked command or a transient movement. The sample
is taken at the first export callback at least one second later. There is
no sample for skipped actions, momentary releases, missing feedback or
lighting-only commands. Confirm the actual system response separately.
