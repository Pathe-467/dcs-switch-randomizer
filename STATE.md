# Project State

> Last updated: 2026-12-26 — this file is a snapshot, not a history. Update it when work starts/ends on something; don't let it drift from reality. The append-only record of what shipped lives in `CHANGELOG.md` — this file should not duplicate that.

## What this project is

DCS Switch Randomizer (DSR) is a PyQt5 desktop application that randomizes DCS World cockpit switch and knob positions at mission start, forcing a real interior check on cold start instead of spawning in factory-default positions. Distributed as a single-file Windows executable, built via PyInstaller and GitHub Actions.

Repo: `github.com/Pathe-467/dcs-switch-randomizer`.

## Development status

The latest stable version is **3.1.1** with 1,987 controls. It retains the
beta 7 cockpit mappings. The maintainer has deferred distribution
through DCS User Files. Follow the [versioning policy](skills/release_process.md#choosing-a-version)
when preparing the next release.
The application displays an ED independence notice, Pathe and the project mailbox
<dcsswitchrandomizer@gmail.com>. Keep GitHub Issues for bug reports.
The acknowledgement terms are unchanged from beta.6.
Before submitting to User Files, check the contact requirement and artwork
evidence with ED. See `release-notes/ED-UPLOAD.md`.
The 222 additions across 29 profiles include 60 opt-in controls. A new or
revised notice appears before DCS discovery. Install requires fresh acceptance
unless the user already accepted at startup in the same session. Normal
launches and updates reuse the stored acknowledgement. Only Continue after
acknowledgement records NOTICE_REVISION
in the user's local DSR/notice.ini, outside the DCS tree. Keep the disclaimer
in README, release notes and the ED User Files draft in sync.
The release workflow checks the tag against version.txt before building.
The Windows build has read access only. The tag-only publishing job
checks the ZIP digest and attaches it before publishing. Workflow edits
on main test the build without a release. See skills/release_process.md.
Tags with a prerelease suffix do not replace the latest stable release.
Put English notes in release-notes/<tag>.md for both GitHub and the ZIP.
See [MAPPINGS.md](MAPPINGS.md) for the 15 locally checked and 29 DCS-BIOS profiles.
For F/A-18C, only HUD Symbology Reject, HUD Video Control and IR Cooling
changed. F-16C now uses the full stock JSON distribution. F-4E has a single
IFF 4/3005 and Defog Handle 26/3019. Install/Update recognizes the known
stock versions and generated settings, preserving hand-edited scripts.
No development mappings have been confirmed in a running sim.

File operations use installation_files.edit_files to stage an explicit set
of paths and roll back failed writes. Update, Defaults, Import and Uninstall
retain snapshots in Scripts/DSR_Backups when existing files change. Never
remove the installed DSR directory recursively. Run python -B -m unittest
discover -s tests with PyQt5 and Lupa against disposable Scripts trees.

The UH-1H pressure torque breaker uses 3095 in this build. Local command
arithmetic overrides the 30295 constant used in 3.0.1. A-10C II retains
intercom UHF volume on 58/3008. The classic A-10C has its own VHF AM panel.
The settings panel and generator use cockpit_policy.py. After binding changes,
regenerate the matching core.lua guard with python -B tools/build_guards.py.
Continuous controls default to Random with optional sample_weights. Fixed stores an integer fixed_percent
and generates a single input over the trusted factory range. See the two
offline audit tools and regression tests before distributing a test package.

The current software license is GPL-3.0-only. Artwork is covered separately.
Package Windows builds with tools/package_release.py to include matching
source, build instructions and third-party notices. PositionDial tracks
vertical mouse travel in 3-pixel steps. The local single-window build embeds
SettingsPanel in MainWindow. Save & Apply stages edited JSON/Lua together
with the selection and Export.lua. Changing aircraft saves only the profile
when requested. Discard restores both pending selections and profile edits
in memory. Deactivate removes the hook and records the active aircraft and
paused flag in gui_config.json together. Activate restores editing and the
hook. The Olive variants share a palette. Olive Classic defaults to 70%
background opacity, Olive and Olive Flight Deck to 60%, and Classic and Flight Deck to 100%.
Other themes default to 50%.
Fresh installs start with Classic, Groups
open, no checked aircraft and no paused flag. Reopening or updating
preserves the user's Groups choice. Each theme specifies a Windows font.
Groups and alphabetical sorting affect only the display. Preserve the original
profile order when saving, discarding edits or generating Lua.
The workspace caps its size at 1210 × 828 logical pixels. Leave native
monitor scaling enabled so the UI stays sharp across displays.

The list uses an opaque surface under the translucent rows to prevent
stale text on scroll. Apply, Deactivate and Uninstall edit the marked
block in the current Export.lua. Never replace newer third-party hooks
with a stale backup. The offscreen tests include a backing-store comparison.

## Active investigations

- F-4E Defog Handle is labelled not simulated in the local module. Confirm
  physical movement independently before claiming support.
- F/A-18C Defog Handle retains its positive input samples. The local axis
  also exposes negative values. Check travel in the cockpit before any change.

**F-14A/B Tomcat** (one shared profile, B(U) separate)
- HUD De-Clutter: confirmed uncontrollable via `performClickableAction` → should be `"enabled": false`.
- ANA/ARA-63 Power Switch: controllability still under investigation, not confirmed either way.
- Temperature knob: controllability still under investigation, not confirmed either way.
- VDI Landing Mode now targets 3225. Verify ACL/ILS in the cockpit.

**F-4E Phantom II**
- Control files in progress, following the alphabetical sort convention (see `skills/dcs_modding.md`).

## Architecture (quick reference — see `skills/dcs_modding.md` for the mechanics)

- `dcs-switch-randomizer-qt.py` — main PyQt5 window
- `aircraft_settings.py` — embedded profile editor and Lua generator
- Per-aircraft `<key>.json` (source of truth) + generated `<key>.lua`
- `DSR/core.lua` — runs `performClickableAction(cmd, delta)`, guarded by `if pick ~= false then`
- Install path: `Saved Games\DCS\Scripts\DSR\`
- Version check: plain string equality between the EXE-adjacent `version.txt` and the one in the DSR scripts folder — not semver-aware

## Rules that must not be re-derived from scratch

- F/A-18C Generator Switch NORM delta is `2`, not `1` — empirically confirmed; DCS-BIOS documentation is misleading for this specific control.
- Never add a `SPECIAL` tag or disable a switch's parameters without explicit permission.
- Do not make speculative edits to `aircraft_settings.py`.

Full detail and reasoning for all of these lives in `skills/dcs_modding.md` and `skills/lua_debugging.md` — this section is intentionally a duplicate of the highest-stakes items so they can't be missed by skimming this file alone.
