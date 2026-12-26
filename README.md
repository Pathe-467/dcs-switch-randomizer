# DCS Switch Randomizer

**DSR 3.1.1 · Windows · Community utility for DCS World 2.9**

**THIS MATERIAL IS NOT MADE OR SUPPORTED BY EAGLE DYNAMICS SA.**

Created by Onur Karabiber · <dcsswitchrandomizer@gmail.com> · [Report a bug](https://github.com/Pathe-467/dcs-switch-randomizer/issues)

[Download the Windows ZIP](https://github.com/Pathe-467/dcs-switch-randomizer/releases/download/v3.1.1/dcs-switch-randomizer-v3.1.1.zip) · [What's new in 3.1.1](release-notes/v3.1.1.md)

Start a cold mission and check the cockpit before you reach for the battery.
A light may still be on, a radio dial may need adjusting, or a switch may be
in a position you didn't expect. DSR lets you decide which controls can
change and how often.

## Video tutorial

[![Watch the DCS Switch Randomizer v3.1.1 tutorial on YouTube](https://i.ytimg.com/vi/xZsQWS-UKdg/mqdefault.jpg)](https://youtu.be/xZsQWS-UKdg)

[Watch the installation and setup guide on YouTube](https://youtu.be/xZsQWS-UKdg).
Follow along in the F/A-18C Hornet to give Anti Skid a 10% chance of starting
OFF and set the AMPCD brightness input to a fixed 65%.

## Screenshots

[![F/A-18C Hornet in Classic with six aircraft selected, control groups open and switch probabilities visible](docs/screenshots/hornet-classic.png)](docs/screenshots/hornet-classic.png)

**F/A-18C Hornet · Classic** — The anti-skid switch has a 32% chance of starting
OFF. The starred ON position gets the remaining 68%. Select any screenshot
to view it at full size.

| F-14A/B · Mint | F-16C · Olive | UH-1H · Flight Deck |
| :--- | :--- | :--- |
| [![Tomcat lighting controls with console intensity fixed at 65%](docs/screenshots/tomcat-lighting.png)](docs/screenshots/tomcat-lighting.png) | [![Viper with the Settings panel open at 60% background opacity](docs/screenshots/olive-settings.png)](docs/screenshots/olive-settings.png) | [![Paused Huey profile with a search for light and the Activate button visible](docs/screenshots/huey-paused.png)](docs/screenshots/huey-paused.png) |
| Fix console lighting at 65% and randomize formation lights. | Choose a theme and adjust the cockpit background in **Settings**. | Search controls while paused. **Activate** restores the selection. |

## Aircraft coverage

There are **44 selectable profiles** covering **62 DCS unit names**.
Use **All Controls (A-Z)** to browse an aircraft alphabetically or open
**Groups** to focus on one system. You can pause and resume DSR without
reselecting aircraft.
The profiles contain **1,987 controls** in total, including optional and locked controls.
To try the C-130J pull switches or F-100D breakers, choose the **Disabled**
filter and enable the controls you want. Update keeps your aircraft selection.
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
2. Run `dcs-switch-randomizer-v3.1.1.exe`. On first launch, read
   **Before you continue**. **View License** opens the included license
   offline. Check the box and click **Continue**, or **Exit** to quit
   before DSR looks for DCS. DSR remembers this notice for your Windows
   account in `%LOCALAPPDATA%\DSR\notice.ini`. Normal launches and updates
   reuse the acknowledgement unless the notice changes. Select your DCS **Saved Games**
   installation. If prompted to browse, choose its `Scripts` folder.
   Never select the game's installation folder.
3. Choose **Install**. A reinstall asks for confirmation before writing files
   unless you just accepted the notice at startup. **Cancel** returns to the
   installer. For an older installation, **Export** your settings
   first, then choose **Update**.
4. A fresh installation starts with all aircraft unchecked. Check an aircraft
   to open its controls. Click **Save & Apply** to update the active list in
   `Export.lua`. You can close the app before flying.
5. Start a single-player cold mission. Wait a few seconds before touching the
   controls. Check the cockpit and run your normal startup checklist.

DSR waits for a stable aircraft identity and checks engine RPM. It skips a
start when an engine reports at least 10% RPM or no usable RPM is available.
It attempts one draw per export session. Server export restrictions, cockpit
power, interlocks, relative inputs and multicrew behavior may affect results.

## Set up a profile

Use **Find aircraft** to narrow the list. Click an aircraft row to edit its
profile on the right. You can also tab to the row and press **Enter** or
**Space**. The highlighted row shows the open profile.
The checkbox on the left controls whether DSR runs for that aircraft.

**Groups** opens by default on installation and reinstallation. The column
lists the control groups when you click an aircraft name.
Click **Groups** to show or hide the middle column. DSR remembers your
choice when you reopen or update the app.
Choose a group such as **Lighting** to narrow the list. Counts beside group
names show totals before search and filtering. Groups are inferred from
control names and can vary by aircraft. Try **All groups** if you cannot
find a control. Hiding the column clears the group filter.

Use **Find a switch or knob** to search names and positions. **All Controls (A-Z)**
lists controls alphabetically without changing the order of cockpit commands.
The menu filters by control type, enabled state or lock status. Filtering preserves
hidden edits and aircraft selections. Click a control name or its checkbox to
include it or leave it alone. Hover over the name to see the device, command,
argument where known and the available inputs.

| Setting | What to do |
| --- | --- |
| Switch positions | Click or drag a bar to set its percentage. Use the arrows for 1% steps. The starred row receives the remainder automatically. When it reaches zero, decrease another row first. |
| One switch position every time | Set its probability to 100%. For the starred position, set every other row to zero. |
| Random knob | Select **Random**. Where weights are provided, hover over the button to see them. |
| Fixed knob | Select **Fixed**, hold the left mouse button on the dial and drag **up** to increase or **down** to decrease. Clicking alone preserves the value. Use the wheel on a focused dial or the arrow keys for fine adjustments. |
| Locked control | DSR omits its commands. The editor leaves the control visible for reference. |

A fixed percentage selects an input within the configured range. Check the
actual cockpit position, particularly for relative controls. The factory
probabilities are simulation presets. For example, the Hornet Master Arm
defaults to 99% SAFE and 1% ARM. Master Arm and circuit breakers are editable.
DSR protects 115 reviewed controls across 11 profiles.

**Save & Apply** saves the edited profile and updates the active aircraft list
together. You can save settings for an unchecked aircraft without activating it.
When switching aircraft, **Save** stores just the current profile. The aircraft
selection stays pending until you apply it. When closing the window, **Save**
applies both. **Cancel** keeps editing. In **Classic**, the button changes from
off-white to yellow while edits are pending. Other themes highlight it in
their accent color. Saving or discarding all edits clears the highlight.

Click **Discard** in the bottom bar to undo all unsaved aircraft selections
and control edits in place. This returns to your last saved settings and keeps
the current aircraft, search and filters. **Defaults** restores factory values.
Use the window **×** or **Esc** to close DSR. Esc dismisses an open menu
or panel first, then clears a focused search if it has text.
Drag the window by an empty area of the top or bottom bar.
The workspace uses up to 1210 × 828 logical pixels and follows Windows
display scaling. On smaller screens, hide **Groups** to give the controls
more room.

### Appearance

Click the **Settings** gear beside **Minimize** in the upper right. Changes
appear immediately and save automatically, even while aircraft edits are
pending. Click the gear again, click outside the panel or use its **×** to
close it.

Choose **Theme** to preview each theme's typeface in the list.
**Olive Classic** and **Olive Flight Deck** keep Olive's colors and layout
and use the fonts from Classic and Flight Deck respectively.
**Porcelain** and **Mint** have light backgrounds.

Click or drag **Background opacity** to adjust the cockpit panel
behind the aircraft list, **Groups**, control cards and the bottom bar. The image stays in place
when you toggle **Groups**. Use the arrow keys for 1% steps. At 0% the image
disappears. Text stays on a tinted surface even at 100%.
DSR remembers each theme's setting automatically. Click **↺** to restore the
current theme's default opacity. Classic and Flight Deck use **100%**.
Olive Classic uses **70%**, Olive and Olive Flight Deck use **60%**,
and the remaining themes use **50%**.
**Restore Classic · 100%** switches back to Classic at full opacity and keeps
other themes' settings and pending aircraft edits.

A fresh **Install** starts with **Classic** at **100%** background opacity.
Reopening DSR or choosing **Update** keeps your saved theme and aircraft.

| Theme | Windows font |
| --- | --- |
| Flight Deck | Segoe UI |
| Dim | Calibri |
| Classic | Consolas |
| Midnight | Arial |
| Ocean | Trebuchet MS |
| Ember | Georgia |
| Olive | Bahnschrift |
| Olive Classic | Consolas |
| Olive Flight Deck | Segoe UI |
| Amethyst | Candara |
| Graphite | Tahoma |
| Porcelain | Cambria |
| Mint | Corbel |

Windows can substitute a missing font. No font files are bundled.
Changing themes preserves pending edits. Hover over a starred position to see
how DSR assigns the remaining probability.

Import, export and reset results briefly appear in the bottom bar. Hover over
the export message to see the backup path. The unsaved change count returns
when the message clears. Confirmations and errors use the selected theme.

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
| [F-14A/B](DSR/f14b.json) | 49 | 1 |
| [F-14B(U)](DSR/f14bu.json) | 46 | 1 |
| [A-10C II](DSR/a10cii.json) | 203 | 27 |
| [UH-1H Huey](DSR/uh1h.json) | 139 | 3 |
| [MiG-21bis](DSR/mig21bis.json) | 181 | 38 |
| [Spitfire LF Mk. IX / CW](DSR/spitfirelfmkix.json) | 49 | 5 |
| [A-10C Warthog](DSR/a10c.json) | 203 | 27 |
| [AJS 37 Viggen](DSR/ajs37.json) | 31 | 0 |
| [MiG-29 Fulcrum](DSR/mig29.json) | 40 | 0 |
| [F-100D Super Sabre](DSR/f100d.json) | 47 | 0 |
| [TF-51D Mustang](DSR/tf51d.json) | 21 | 0 |

### DCS-BIOS beta profiles

| Profile | Controls | Locked |
| --- | ---: | ---: |
| [AH-64D Apache](DSR/ah64d.json) | 42 | 0 |
| [Bf 109 K-4](DSR/bf109k4.json) | 13 | 0 |
| [C-101CC / EB](DSR/c101.json) | 26 | 0 |
| [C-130J](DSR/c130j.json) | 62 | 0 |
| [CH-47F Chinook](DSR/ch47f.json) | 38 | 0 |
| [Christen Eagle II](DSR/ceii.json) | 8 | 0 |
| [F-15E Strike Eagle](DSR/f15e.json) | 28 | 0 |
| [F-86F Sabre](DSR/f86f.json) | 10 | 0 |
| [F4U-1D Corsair](DSR/f4u1d.json) | 22 | 0 |
| [Fw 190 A-8](DSR/fw190a8.json) | 5 | 0 |
| [Fw 190 D-9](DSR/fw190d9.json) | 8 | 0 |
| [I-16](DSR/i16.json) | 6 | 0 |
| [JF-17 Thunder](DSR/jf17.json) | 24 | 0 |
| [Ka-50 / Ka-50 III](DSR/ka50.json) | 25 | 0 |
| [L-39C / ZA](DSR/l39.json) | 17 | 0 |
| [La-7](DSR/la7.json) | 8 | 0 |
| [M-2000C](DSR/m2000c.json) | 23 | 0 |
| [MB-339A / PAN](DSR/mb339.json) | 25 | 0 |
| [Mi-24P Hind](DSR/mi24p.json) | 23 | 0 |
| [Mi-8MTV2](DSR/mi8mt.json) | 29 | 0 |
| [MiG-15bis](DSR/mig15bis.json) | 15 | 0 |
| [MiG-19P](DSR/mig19p.json) | 13 | 0 |
| [Mirage F1](DSR/miragef1.json) | 20 | 0 |
| [Mosquito FB Mk. VI](DSR/mosquito.json) | 19 | 0 |
| [OH-58D Kiowa Warrior](DSR/oh58d.json) | 21 | 0 |
| [P-47D Thunderbolt](DSR/p47d.json) | 10 | 0 |
| [P-51D Mustang](DSR/p51d.json) | 15 | 0 |
| [SA342 Gazelle](DSR/sa342.json) | 16 | 0 |
| [Yak-52](DSR/yak52.json) | 5 | 0 |

### Upgrading from an earlier build

- The three classic F-14A variants and F-14B share the same 49 controls.
  Either previous selection enables **F-14A/B**. If both were customized,
  the B settings take priority. The A settings are used when B is absent or
  the previous defaults establish that only A changed. **F-14B(U)** is separate.
- Stock F-16C settings now follow the JSON probabilities. The Hornet has
  corrected HUD Symbology Reject, HUD Video Control and IR Cooling inputs.
  The F-4E uses a single IFF Master Mode control. The module labels the
  Defog Handle as unsimulated.
- Update recognizes hand-edited F/A-18C, F-16C and F-4E Lua files. Back up
  manual Lua edits separately before saving, importing or resetting settings.
- Former lights-only profiles are hidden. After updating, click **Save & Apply**
  to refresh the DSR block and remove outdated selections.

## Backups and removal

The usual destination is `%USERPROFILE%\Saved Games\DCS\Scripts`. Use the
matching installation name if you have more than one Saved Games folder.
The top bar contains **Import**, **Export**, **Update**, **Defaults**,
**Deactivate / Activate** and **Uninstall**. They occupy two rows on narrower screens.

| Action | Effect |
| --- | --- |
| Export | Creates a dated folder with profile JSON and available factory references. It excludes activation choices, manual Lua changes and other export hooks. |
| Import | Select the dated folder. DSR checks compatible preferences against current mappings and regenerates the profiles. Unknown or renamed positions may use new defaults. |
| Defaults | Restores only the profiles you select from the application package. |
| Deactivate | Removes the marked DSR block from `Export.lua` and remembers the active aircraft. If you have unsaved edits, confirm discarding them or cancel to keep editing. |
| Activate | The same button restores DSR for the checked aircraft. If you have pending edits, it asks before saving and activating them. |
| Uninstall | Removes recognized DSR files and the marked block. Leaves unrelated files, nonempty directories and backups in place. |

The aircraft count shows your selection. The footer shows a green check for
**DSR active** and an amber pause symbol for **DSR paused**.
While **DSR paused** is visible, you can browse, filter and export profiles.
Aircraft checkboxes, control edits, Import, Defaults and Save & Apply stay
disabled across restarts and updates. Click **Activate** to resume editing.
Fresh installs and older inactive configurations without a pause flag remain
editable. Applying an empty list intentionally clears your saved selection.
If an earlier version already cleared the list, select your aircraft once.

Before Update, Import, Defaults or Uninstall replaces existing files, DSR
keeps a snapshot of the affected files in `Scripts\DSR_Backups`. Use a
snapshot's `DSR` subfolder to import the saved preferences. Remove old
snapshots manually when you no longer need them.

**Save & Apply** creates `Export.lua.stock_backup` when adding DSR to an existing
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

When [reporting an issue](https://github.com/Pathe-467/dcs-switch-randomizer/issues),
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
$env:QT_QPA_FONTDIR = Join-Path $env:WINDIR 'Fonts'
& $python -B -m unittest discover -s tests
$version = (Get-Content -Raw version.txt).Trim()
$name = "dcs-switch-randomizer-v$version"
& $python -m PyInstaller --onefile --windowed --hidden-import PyQt5.sip --icon DSR\taskbar.ico --name $name dcs-switch-randomizer-qt.py
& $python -B tools\package_release.py "dist\$name.exe" "dist\$name.zip"
```

Use a fresh output name for repeat builds. To run from source, use
`python dcs-switch-randomizer-qt.py` in the configured environment.
If you edit `DSR/taskbar.svg`, run `python tools/build_icon.py` before
building to refresh the Windows icon at each size.

## Credits and license

Copyright © 2026 Onur Karabiber. DSR software in this version is distributed
under [GNU GPL v3 only](LICENSE), without warranty. The artwork is separate.
See [third-party notices and dependency sources](THIRD_PARTY.md) for PyQt5,
Qt, DCS-BIOS contributors and other components.

[Project repository](https://github.com/Pathe-467/dcs-switch-randomizer)
