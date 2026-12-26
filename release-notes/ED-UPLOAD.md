# DCS User Files · Yayın taslağı

Bu taslak v3.1.1 için hazırlandı. Göndermeden önce paket sürümünü ve
eğitim videosunun bağlantısını kontrol et.

| Alan | Değer |
| --- | --- |
| Name | DCS Switch Randomizer (DSR) – Cold Start Cockpit Checks |
| File type | Utility |
| Language | English |
| Game | DCS World 2.9 |
| License | Freeware - Free version, License file included |
| Unit | Other |
| Map | Any map |
| File | dcs-switch-randomizer-v3.1.1.zip |
| Picture | [picture.png](picture.png) · DSR uygulama simgesi |
| Screenshots | Aşağıdaki altı PNG dosyasını sırayla seç. |

ZIP dosyasını olduğu gibi seç. İçindeki kaynak arşivini ayrıca yüklemen gerekmiyor.

| Sıra | Dosya | Görüntü |
| --- | --- | --- |
| 1 | [01-aircraft.png](01-aircraft.png) | Classic · Videodaki Hornet örneğiyle Anti Skid OFF %10 ve AMPCD parlaklık girdisi %65 |
| 2 | [02-hornet.png](02-hornet.png) | Olive Classic · Hornet profilinde HUD araması ve Switches filtresi |
| 3 | [03-apache.png](03-apache.png) | Flight Deck · AH-64D aydınlatma ayarları, DSR paused ve Activate |
| 4 | [04-viper.png](04-viper.png) | Olive Flight Deck · F-16C profilinde Settings paneli ve %60 arka plan opaklığı |
| 5 | [05-notice.png](05-notice.png) | İlk açılıştaki yedekleme ve sorumluluk uyarısı |
| 6 | [06-tomcat.png](06-tomcat.png) | Mint · F-14A/B aydınlatma grubunda sabit ve rastgele düğme ayarları |

[GitHub releases](https://github.com/Pathe-467/dcs-switch-randomizer/releases)

## Summary · 654 / 1000

```text
Give your cold-start checklist a reason to exist. DCS Switch Randomizer can leave a light on, change a radio volume or put a switch somewhere you did not expect. Choose what can change, set the odds for each position and leave the rest alone.

DSR v3.1.1 includes 44 aircraft profiles covering 62 DCS unit names. Fifteen profiles were checked against local DCS definitions. The other 29 use published DCS-BIOS mappings and are marked BETA. Coverage varies by aircraft. In-cockpit feedback is welcome.

Free of charge. Includes a Windows app, readable Lua and JSON profiles, source code and build instructions. No separate DCS-BIOS installation is needed.
```

## Description

```text
DCS Switch Randomizer (DSR)

THIS MATERIAL IS NOT MADE OR SUPPORTED BY EAGLE DYNAMICS SA.
Created by Onur Karabiber
Contact the developer at dcsswitchrandomizer@gmail.com

Start with a cockpit you need to check. For example, give the Hornet Anti Skid switch a chance of being OFF while keeping the AMPCD brightness input at 65% on every cold start.

VIDEO TUTORIAL
Watch how to install DSR v3.1.1 and set up the F/A-18C Hornet profile.
https://youtu.be/xZsQWS-UKdg

DISCLAIMER AND LIMITATION OF LIABILITY
DCS Switch Randomizer (DSR) is an independent community utility offered free of charge. The software is licensed under GNU GPL version 3 only. DSR is unaffiliated with Eagle Dynamics and aircraft developers. They do not endorse or support this utility.

DSR is provided “as is”, without express or implied warranties, to the extent permitted by applicable law. Reliability, compatibility, performance and uninterrupted operation are not guaranteed.

To the fullest extent permitted by applicable law, the author and contributors disclaim liability for direct, indirect, incidental or consequential damages arising from downloading, installing, using or being unable to use DSR. These include data loss, file corruption, configuration changes, software conflicts and system instability. See sections 15–17 of the included LICENSE.

Download, install and use DSR at your own risk. Back up your DCS Saved Games folder, especially Scripts and Export.lua, before installing or updating.

HOW IT WORKS
DSR waits for a supported aircraft and checks engine RPM. It skips randomization when an engine reports 10% RPM or higher or there is no usable RPM reading. It runs once per export session.

• Choose aircraft and enable individual controls.
• Set switch probabilities. The starred position receives the remainder.
• Choose Random or Fixed for a knob. Hold the left mouse button and drag up or down to adjust a fixed value. You can also use the wheel on a focused dial or the arrow keys.
• Export and import settings or restore selected profiles to defaults.
• 115 reviewed controls are locked. Master Arm and circuit breakers remain adjustable. Check the cockpit before starting.

INSTALLATION
1. Close DCS. Back up any existing Export.lua and relevant DCS settings before installing or updating. Extract the whole ZIP outside your DCS and Saved Games folders. Keep the EXE, DSR folder and version.txt together.
2. Run the included EXE. Read the first-launch notice, check the box and click Continue. Choose the correct DCS Saved Games profile. If asked to browse, select its Scripts folder. Click Install. Existing users should export their settings before choosing Update.
3. A fresh installation starts with no aircraft checked. Click a row to edit its controls. Check the aircraft you want to enable, then click Save & Apply.
4. Try a single-player cold start. Wait a few seconds before moving the controls.

DSR updates a marked block in Saved Games\DCS\Scripts\Export.lua. Deactivate removes that block and remembers the selected aircraft. Click Activate to resume. Uninstall also removes recognized DSR files. Recovery snapshots stay in Scripts\DSR_Backups.

PROFILE COVERAGE
The 44 profiles include the F/A-18C, F-16C, F-4E, both Tomcat groups, both A-10C versions, the UH-1H and many more. See README.md for the complete list. Profiles are based on DCS 2.9.34.31370 definitions or published mappings. Testing used simulated DCS functions. Actual control movement, multicrew and multiplayer behavior can vary. A fixed input may not produce a fixed final position.

Please report the DCS version, aircraft variant, control name and what happened. Remove personal details from logs.
https://github.com/Pathe-467/dcs-switch-randomizer/issues

CREDITS AND SOURCE
Created by Onur Karabiber. Thanks to DCS-Skunkworks and the DCS-BIOS contributors for their public mappings. DSR software is licensed under GNU GPL v3 only. DSR-source.zip contains the matching source and build instructions. See LICENSE and THIRD_PARTY.md for dependency source links and separate artwork terms.
```

## Tags

```text
DCS Switch Randomizer, DSR, cold start, cockpit, checklist, switches, knobs, randomizer, immersion, utility, Lua, Export.lua
```

## ED kuralları için yükleme öncesi kontrol

- [ED'nin yükleme kuralları](https://forum.dcs.world/forum/184-utilityprogram-mods-for-dcs-world/) ve [EULA 4.1](https://www.digitalcombatsimulator.com/en/support/license/) kapsamında bağımsız uygulama, Lua ve profil verileri için ED'nin görüşünü kontrol et.
- Yeni sürümün açılış ekranını ve arayüzünü gösteren görselleri kullan.
- 3.2 kapsamında kısıtlı belge, modül kılavuzu veya kokpit kaynak dosyası ekleme.
- 3.3 ve 3.4 kapsamında özel izinle kullanılan materyaller için izin kanıtını ekle veya önce bir ED Community Manager ile iletişime geç. Özel yazışmaları izinsiz paylaşma.
- ZIP içindeki LICENSE, THIRD_PARTY.md, licenses klasörü ve DSR-source.zip dosyasını koru. Bunlar yazılım lisanslarını ve kaynakları belgeliyor. Görsel izinlerini ayrıca kontrol et.
- Dosya sınırı 300 MB. Kapak ve ekran görüntüleri için sınır dosya başına 1 MB.
