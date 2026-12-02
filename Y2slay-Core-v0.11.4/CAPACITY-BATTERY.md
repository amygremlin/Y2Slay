# Y2slay 0.12.14 | Capacity & Battery Evidence

Cumulative source update from 0.12.13. No kernel, bootloader, emulator, pet, power service or audio-worker changes. No extra boot processes. This is not a compiled image.

## Storage
HOME > Settings > Storage > Free space > A measures the filesystem containing the Y2slay media root using Python `os.statvfs('.')` (the existing launcher runs in that directory). Free space is the unprivileged user's available blocks, not reserved blocks. Total capacity is the filesystem block count, not the entire SD card. Units are binary GiB/MiB, rounded to one decimal GiB or whole MiB. Refresh with A; leaving and reentering Storage clears the old result. Failed queries show Unavailable/Unknown. No writes, scanning, extra daemon or periodic subprocess. The query is synchronous on explicit activation; target latency remains to be measured.

## Battery calibration evidence
The supplied RG280V report has 4,161,000 microvolts, but no capacity or charging status. It cannot establish a voltage-to-state-of-charge relationship. The existing UI still prefers valid driver capacity and otherwise reports voltage. No estimated percentage is enabled.

Developer Link `power` and `snapshot` responses now include a `battery_sample` object with boot ID, uptime, driver name, voltage, capacity, charging status, current, charge counters, CPU frequency and brightness. Missing or invalid readings are null. Collect reports manually at intervals during ordinary use and charging, avoiding intentional deep discharge. The tool has no polling daemon. Do not defeat the stock low-voltage protection. A voltage-versus-runtime trace alone is not an absolute charge calibration. Reliable reference measurements and load/charging context are required before fitting a percentage estimate.

On the Mac, gather `power` reports using the existing Developer Link procedure (each output must use a distinct name). Then run:

```
python3 tools/battery-samples.py report1.json report2.json -o battery-samples.csv
```

The collector requires valid voltage and uptime, separates sessions by boot ID, sorts by uptime within each boot, deduplicates identical samples, rejects contradictory duplicates, and never overwrites the output. Unknown data remains blank. This CSV is evidence, not a calibration table.

## Hardware acceptance checklist (not yet performed)
1. Build using the matching `core-build.yml` and pinned base image and RC1.5 package, check host regression and native smoke/M4B results. Save the resulting build report and `.img.gz` checksum. Flash a spare microSD, not the only copy of saves. Verify boot and recovery; retain stock card.
2. Compare several clean boot reports and first-flip timestamps; compare Home responsiveness, cover aspect and alignment against previous physical build. Do not attribute changes to a single service without measurements.
3. Check Storage free and total against Developer Link `system` response (`storage`), and verify after adding/removing a test file via MTP. Confirm no changes to user content from the check itself.
4. Check battery voltage and native capacity if present, compare unplugged and charging conditions. Collect sample reports without draining below stock shutdown threshold.
5. Test MP3 and AAC/ALAC M4B playback, bookmarks, screen-off controls, pet attention, recovery and save persistence. Confirm R2 pet entry from HOME only.
6. Run the previously documented RTC setup, retention and awake alarm checks separately when ready. Do not run suspend or frequency changes automatically. Use the isolated CPU trial only with explicit supervision and sufficient battery.

## Build and tests
Expected GitHub artifact `Y2slay-RG280V-v0.12.14-flashable`, containing `Y2slay-RG280V-v0.12.14.img.gz`. Source archive alone is not flashable. Existing package_rootfs default, stock boot chain and M4B gates retained. The focused host suite exercises the actual embedded Lua, storage validation, voltage-only sensor behavior, report collection, RC1.5 companion and image packaging. Storage screenshot is mock SDL rendering with simulated 16 GiB total and 8 GiB available, not a device capture.
