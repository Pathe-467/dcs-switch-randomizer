# DCS Switch Randomizer

**DSR 3.1.0-beta.2 · Windows · Community beta for DCS World 2.9**

[What's new in this beta](release-notes/v3.1.0-beta.2.md) · [Report an issue](https://github.com/onur-karabiber/dcs-switch-randomizer/issues)

Start a cold mission and check the cockpit before you reach for the battery.
A light may still be on, a radio dial may need adjusting, or a switch may be
in a position you didn't expect. DSR lets you decide which controls can
change and how often.

There are **44 selectable profiles** covering **62 DCS unit names**.
Profiles vary in scope. Some cover most of a cockpit and others cover a few
verified bindings. The mapping checks and simulated starts are documented in
[MAPPINGS.md](MAPPINGS.md). Verification in a running cockpit is still pending
for this build. DCS-BIOS is not required.

## Disclaimer and limitation of liability

DCS Switch Randomizer (DSR) is an independent community utility offered
free of charge. The software is licensed under GNU GPL version 3 only.
DSR is unaffiliated with Eagle Dynamics and aircraft developers. They
do not endorse or support this utility.

DSR is provided “as is”, without express or implied warranties, to the
extent permitted by applicable law. Reliability, compatibility, performance
and uninterrupted operation are not guaranteed.

To the fullest extent permitted by applicable law, the author and
contributors disclaim liability for direct, indirect, incidental or
consequential damages arising from downloading, installing, using or
being unable to use DSR. These include data loss, file corruption,
configuration changes, software conflicts and system instability.
See sections 15–17 of the included LICENSE.

Download, install and use DSR at your own risk. **Back up your DCS
Saved Games folder, especially `Scripts` and `Export.lua`, before
installing or updating.**

## First flight

1. Close DCS. Extract the entire Windows ZIP into its own folder outside DCS
   and Saved Games. Keep the EXE, `version.txt` and `DSR` together. Leave
   `DSR-source.zip` compressed unless you want to build from source.
2. Run `dcs-switch-randomizer-v3.1.0-beta.2.exe`. On first launch, read
   **Before you continue**. **View License** opens the included license
   offline. Check the box and click **Continue**, or **Exit** to quit
   before DSR looks for DCS. DSR remembers this notice for your Windows
   account in `%LOCALAPPDATA%\DSR\notice.ini`. Select your DCS **Saved Games**
   installation. If prompted to browse, choose its `Scripts` folder.
   Never select the game's installation folder.
3. Choose **Install**. For an older installation, **Export** your settings
   first, then choose **Update now**.
4. Select only the aircraft you want. The first five profiles are preselected
   on a fresh installation. Click **Apply** to update the active list in
   `Export.lua`. You can close the app before flying.
5. Start a single-player cold mission. Wait a few seconds before touching the
   controls. Check the cockpit and run your normal startup checklist.

DSR waits for a stable aircraft identity and checks engine RPM. It skips a
start when an engine reports at least 10% RPM or no usable RPM is available.
It attempts one draw per export session. Server export restrictions, cockpit
power, interlocks, relative inputs and multicrew behavior may affect results.

## Set up a profile

Open the gear next to an aircraft. A checked control participates in the
draw. Uncheck a control to leave it alone. Hover over a name to see the
device, command, argument where known and the available inputs.

| Setting | What to do |
| --- | --- |
| Switch positions | Change the percentages with the arrows. The starred row automatically receives the remainder. To free up points when it reaches zero, decrease another row first. |
| One switch position every time | Set its probability to 100%. For the starred position, set every other row to zero. |
| Random knob | Select **Random**. Where weights are provided, hover over the button to see them. |
| Fixed knob | Select **Fixed**, hold the left mouse button on the dial and drag **up** to increase or **down** to decrease. Clicking alone preserves the value. Use the wheel on a focused dial or the arrow keys for fine adjustments. |
| Locked control | DSR omits its commands. The editor leaves the control visible for reference. |

A fixed percentage selects an input within the configured range. Check the
actual cockpit position, particularly for relative controls. The factory
probabilities are simulation presets. For example, the Hornet Master Arm
defaults to 99% SAFE and 1% ARM. Master Arm and circuit breakers are editable.
DSR protects 115 reviewed controls across 11 profiles.

**Save & Apply** saves the open aircraft's settings. **Apply** in the main
window saves the active aircraft list. When switching aircraft with unsaved
edits, choose **Save**, **Discard** or **Cancel**. Drag either window by its
title bar or an empty part of its bottom bar.

## Profiles

The first group was checked against local DCS 2.9.34.31370 definitions.
The second group is marked **DCS-BIOS / BETA** and uses published mappings.
Counts include disabled and locked controls. Open a profile name for its
editable JSON. The Windows download includes `controls.csv` for filtering
by DCS unit, control, device, command, position or probability.

### Local cockpit mappings

| Profile | Controls | Locked |
| --- | ---: | ---: |
| [F/A-18C Hornet](DSR/fa18c.json) | 86 | 3 |
| [F-16C Viper](DSR/f16c.json) | 109 | 3 |
| [F-5E (Remastered)](DSR/f5e.json) | 129 | 4 |
| [F-4E Phantom II](DSR/f4e.json) | 78 | 3 |
| [F-14A/B](DSR/f14b.json) | 41 | 1 |
| [F-14B(U)](DSR/f14bu.json) | 41 | 1 |
| [A-10C II](DSR/a10cii.json) | 203 | 27 |
| [UH-1H Huey](DSR/uh1h.json) | 136 | 3 |
| [MiG-21bis](DSR/mig21bis.json) | 181 | 38 |
| [Spitfire LF Mk. IX / CW](DSR/spitfirelfmkix.json) | 49 | 5 |
| [A-10C Warthog](DSR/a10c.json) | 203 | 27 |
| [AJS 37 Viggen](DSR/ajs37.json) | 26 | 0 |
| [MiG-29 Fulcrum](DSR/mig29.json) | 28 | 0 |
| [F-100D Super Sabre](DSR/f100d.json) | 20 | 0 |
| [TF-51D Mustang](DSR/tf51d.json) | 18 | 0 |

### DCS-BIOS beta profiles

| Profile | Controls | Locked |
| --- | ---: | ---: |
| [AH-64D Apache](DSR/ah64d.json) | 28 | 0 |
| [Bf 109 K-4](DSR/bf109k4.json) | 9 | 0 |
| [C-101CC / EB](DSR/c101.json) | 17 | 0 |
| [C-130J-30](DSR/c130j.json) | 23 | 0 |
| [CH-47F Chinook](DSR/ch47f.json) | 27 | 0 |
| [Christen Eagle II](DSR/ceii.json) | 7 | 0 |
| [F-15E Strike Eagle](DSR/f15e.json) | 23 | 0 |
| [F-86F Sabre](DSR/f86f.json) | 7 | 0 |
| [F4U-1D Corsair](DSR/f4u1d.json) | 10 | 0 |
| [Fw 190 A-8](DSR/fw190a8.json) | 5 | 0 |
| [Fw 190 D-9](DSR/fw190d9.json) | 8 | 0 |
| [I-16](DSR/i16.json) | 6 | 0 |
| [JF-17 Thunder](DSR/jf17.json) | 17 | 0 |
| [Ka-50 / Ka-50 III](DSR/ka50.json) | 20 | 0 |
| [L-39C / ZA](DSR/l39.json) | 13 | 0 |
| [La-7](DSR/la7.json) | 8 | 0 |
| [M-2000C](DSR/m2000c.json) | 18 | 0 |
| [MB-339A / PAN](DSR/mb339.json) | 16 | 0 |
| [Mi-24P Hind](DSR/mi24p.json) | 16 | 0 |
| [Mi-8MTV2](DSR/mi8mt.json) | 18 | 0 |
| [MiG-15bis](DSR/mig15bis.json) | 15 | 0 |
| [MiG-19P](DSR/mig19p.json) | 12 | 0 |
| [Mirage F1](DSR/miragef1.json) | 17 | 0 |
| [Mosquito FB Mk. VI](DSR/mosquito.json) | 17 | 0 |
| [OH-58D Kiowa Warrior](DSR/oh58d.json) | 21 | 0 |
| [P-47D Thunderbolt](DSR/p47d.json) | 9 | 0 |
| [P-51D Mustang](DSR/p51d.json) | 14 | 0 |
| [SA342 Gazelle](DSR/sa342.json) | 11 | 0 |
| [Yak-52](DSR/yak52.json) | 5 | 0 |

### Upgrading from an earlier build

- The three classic F-14A variants and F-14B share the same 41 controls.
  Either previous selection enables **F-14A/B**. If both were customized,
  the B settings take priority. The A settings are used when B is absent or
  the previous defaults establish that only A changed. **F-14B(U)** is separate.
- Stock F-16C settings now follow the JSON probabilities. The Hornet has
  corrected HUD Symbology Reject, HUD Video Control and IR Cooling inputs.
  The F-4E uses a single IFF Master Mode control. The module labels the
  Defog Handle as unsimulated.
- Update recognizes hand-edited F/A-18C, F-16C and F-4E Lua files. Back up
  manual Lua edits separately before saving, importing or resetting settings.
- Former lights-only profiles are hidden. After updating, click **Apply**
  to refresh the DSR block and remove outdated selections.

## Backups and removal

The usual destination is `%USERPROFILE%\Saved Games\DCS\Scripts`. Use the
matching installation name if you have more than one Saved Games folder.

| Action | Effect |
| --- | --- |
| Export | Creates a dated folder with profile JSON and available factory references. It excludes activation choices, manual Lua changes and other export hooks. |
| Import | Select the dated folder. DSR checks compatible preferences against current mappings and regenerates the profiles. Unknown or renamed positions may use new defaults. |
| Defaults | Restores only the profiles you select from the application package. |
| Deactivate | Clears the selection and removes the marked DSR block. Keeps installed profiles. |
| Uninstall | Removes recognized DSR files and the marked block. Leaves unrelated files, nonempty directories and backups in place. |

Before Update, Import, Defaults or Uninstall replaces existing files, DSR
keeps a snapshot of the affected files in `Scripts\DSR_Backups`. Use a
snapshot's `DSR` subfolder to import the saved preferences. Remove old
snapshots manually when you no longer need them.

Apply creates `Export.lua.stock_backup` when adding DSR to an existing
file without that backup. DSR preserves later additions outside its own
markers. If the block is incomplete, duplicated or contains unfamiliar
code, review the file before retrying. A stock copy can be outdated.
The installer rejects redirected managed paths and tries to roll back
failed writes. If rollback fails, the error includes the recovery location.
Power loss or a forced exit can still interrupt a multi-file operation.

## Troubleshooting and feedback

Search `Saved Games\DCS\Logs\dcs.log` for `DCS_SWITCH_RANDOMIZER`.
Look for the detected aircraft, RPM check, issued commands and any
`FAIL` lines. An `OBSERVE` line compares animation readings before and
after an input. It cannot confirm the underlying system state.

When [reporting an issue](https://github.com/onur-karabiber/dcs-switch-randomizer/issues),
include the DSR and DCS versions, aircraft variant, starting conditions,
control name, expected input and observed result. Remove personal paths
from log excerpts. Please exclude restricted material and module files.

## Build and test on Windows

Use the repository or extract `DSR-source.zip` separately. The development
build uses 64-bit Python 3.11.9. Run these PowerShell commands from the source
root. The test suite uses temporary Scripts directories, offscreen Qt and
mocked DCS functions in Lua 5.1.

```powershell
py -3.11 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-build.txt
& $python -B -m unittest discover -s tests
$version = (Get-Content -Raw version.txt).Trim()
$name = "dcs-switch-randomizer-v$version"
& $python -m PyInstaller --onefile --windowed --hidden-import PyQt5.sip --icon DSR\dsricon.ico --name $name dcs-switch-randomizer-qt.py
& $python -B tools\package_release.py "dist\$name.exe" "dist\$name.zip"
```

Use a fresh output name for repeat builds. To run from source, use
`python dcs-switch-randomizer-qt.py` in the configured environment.

## Credits and license

Copyright © 2026 Onur Karabiber. DSR software in this version is distributed
under [GNU GPL v3 only](LICENSE), without warranty. The artwork is separate.
See [third-party notices and dependency sources](THIRD_PARTY.md) for PyQt5,
Qt, DCS-BIOS contributors and other components.

[Project repository](https://github.com/onur-karabiber/dcs-switch-randomizer) · [Support development](https://www.patreon.com/16265834/join)
