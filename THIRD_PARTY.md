# DSR distribution and source access

Copyright © 2026 Onur Karabiber. The DSR software in this version is
licensed under **GNU GPL version 3 only** (SPDX `GPL-3.0-only`).
The full terms are in [LICENSE](LICENSE). Earlier releases retain their
own terms. There is no warranty, to the extent permitted by law.

## DSR source and artwork

The Windows archive contains `DSR-source.zip` alongside the executable.
It includes the Python entry point, installer, safety policy, Lua engine,
editable profile data, build scripts, tools and tests. Extract it into a
separate directory and follow the README. The outer DSR directory also
contains the shipped human-readable Lua and JSON files.

The maintainer confirms that the artwork distributed with DSR is original
or used with permission. The following files also appear in the source ZIP.

| Artwork | Files in `DSR/` | Use |
| --- | --- | --- |
| DSR wordmark | `dsrlogo1.png`, `dsrbanner4.png` | Application header and project branding |
| DSR icon | `dsricon.png` | Original artwork and window icon fallback |
| Windows icon | `taskbar.ico`, `taskbar.svg` (editable source) | Window, taskbar and Windows executable |
| Cockpit panel | `cockpit-panel.png` | Installer and workspace background |

The README screenshots in `docs/screenshots/` show the DSR interface and are
included in both the Windows and source archives.

The software license does not grant additional rights to these images or
project branding. Existing permissions remain in place. For questions about
reuse, contact Onur Karabiber at <dcsswitchrandomizer@gmail.com>.
The software can run without the images. Omit the icon argument when building
without artwork.

## Third-party components

The following links identify the corresponding source for the unmodified
components in the Windows build. The `licenses` directory in the Windows
archive contains additional license texts and notices.

| Component | Terms and corresponding source |
| --- | --- |
| Python 3.11.9 | Python Software Foundation and contributors. [Source and license](https://www.python.org/downloads/release/python-3119/). See also licenses/Python.txt. |
| PyQt5 5.15.11 | Riverbank Computing Limited. GNU GPL v3. [Download PyQt5-5.15.11.tar.gz under Source Distribution](https://pypi.org/project/PyQt5/5.15.11/#files). The GPL text is in LICENSE. |
| PyQt5-sip 12.18.0 | Riverbank Computing Limited. BSD 2-Clause. [Download pyqt5_sip-12.18.0.tar.gz](https://pypi.org/project/PyQt5-sip/12.18.0/#files). |
| Qt 5.15.2 | The Qt Company Ltd and contributors. Distributed through the PyQt5-Qt5 wheel. See licenses/Qt.txt for the LGPL v3 and GPL v3 texts. [Qt 5.15.2 source archives](https://download.qt.io/archive/qt/5.15/5.15.2/submodules/) include qtbase, qtdeclarative, qtimageformats, qttranslations, qtsvg and qtwebsockets. See the modules' third-party notices. |
| PyInstaller 6.22.3 | PyInstaller development team. GPL v2 or later with the bootloader exception. [Source](https://pypi.org/project/pyinstaller/6.22.3/#files). |
| DCS-BIOS mappings | [DCS-Skunkworks and contributors, revision 23d07a4](https://github.com/DCS-Skunkworks/dcs-bios/tree/23d07a46764a5ec481c17eb3238414c4d342dfe4). GPL v3. DSR extracts selected identifiers and numeric mappings for 29 beta profiles and adds its own presets. See MAPPINGS.md and tools/audit_bios.py. |

To use a modified compatible Qt library, run the supplied source in a
virtual environment with that library installed or rebuild the application
with it. You may debug changes to the libraries. Keep the source and notices
available when redistributing. Verify availability of upstream sources at
distribution time and maintain equivalent access if a link moves.

DCS World and its modules are separate products. This package contains no
DCS installer, manuals, exported cockpit scripts or DCS-BIOS runtime.
Lupa is used for local testing and generating the reference CSV only.
