# Y2slay 1.0.0-rc1 hardware acceptance

## Acceptance checklist (on spare SD, disposable saves first)

Record PASS / FAIL / NOT TESTED, firmware artifact SHA-256 and boot report. A failure of any required item blocks declaring 1.0 ready. Do not enable experimental RTC/CPU/suspend functions during baseline testing.

| Test | Acceptance | Result |
|---|---|---|
| Cold boot, 3 trials | Branded startup and responsive Home; record first-flip and system boot timings separately | NOT TESTED |
| Home navigation | D-pad/buttons work, no unintended exits or white iris flashes | NOT TESTED |
| Display | Correct aspect ratio and alignment, brightness changes persist | NOT TESTED |
| Audio | MP3 plays, pause/seek/volume work, background music survives Home navigation | NOT TESTED |
| Audiobooks AAC and ALAC M4B | Both play, seek, bookmark and resume after reboot | NOT TESTED |
| GB/GBC and GBA | Launch real games, controls and sound work, normal save survives exit/reboot | NOT TESTED |
| Native resume | Disposable emulator state save and load; never overwrite a real save during testing | NOT TESTED |
| Pokémon | Home R2 only, one owner, care and save survive restart | NOT TESTED |
| Watch Mode | Awake standby, attention cry, R2 wake and START escape; display recovers | NOT TESTED |
| USB MTP | OpenMTP recognizes device, copy a disposable file both directions, verify contents, eject cleanly | NOT TESTED |
| Settings | Six categories and storage refresh; no fake battery percentage or clock | NOT TESTED |
| Recovery | Settings X opens recovery; return Home; export diagnostics; use repair only on spare card | NOT TESTED |
| Shutdown / reboot | Clean poweroff, repeat boot and confirm saves/media remain readable | NOT TESTED |
| Battery | Voltage is plausible; compare measured battery runtime with same workload on baseline card | NOT TESTED |

Optional engineering checks: RTC initialization/retention, awake alarm, read-only suspend probe and bounded CPU trial are separate procedures. True suspend, automatic CPU scaling, calibrated percentage, custom kernel/early branding and storage expansion remain unverified or not implemented. They are not silently enabled. Do not mark them working simply because a sysfs interface exists. A bad boot is grounds to return to the working card; do not repair or overwrite your only copy.

