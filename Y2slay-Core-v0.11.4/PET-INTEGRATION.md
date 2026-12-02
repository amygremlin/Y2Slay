# v0.11.4h — RC1.5 Expedition integration (latest)

Read PET-RC15.md. Native clipping, visible-only expedition cadence and RC clock/journal input. Use the new RC1.5 install ZIP and matching Core workflow. Source/gameplay and launcher unchanged. Older M11 installation instructions below are historical. Target and physical acceptance pending.

# M11 integration — Core 0.11.0 (experimental)

M11's original Journey, store, UI and assets are supplied separately, unmodified. Core owns the runtime, clock and persistence. See M11-FIRMWARE-HANDOFF.md and M11-SPECIFICATION.md for the upstream contract. Do not change gameplay balance in this firmware.

## Install and update
First build Core through GitHub and review the build report. Back up the SD and saves; follow INSTALL.txt for the matched rootfs pair. Extract the separate M11 install archive. Copy `PokemonPet/` and `ENABLE-POKEMON-PET.txt` into the existing `Y2slay/` data directory using OpenMTP; reboot. No package contents belong on the FAT boot partition. R2 opens the pet only from Home, R2 again closes it and returns to Home. Do not run desktop_ui.py or ui_host.lua separately. The save is `Y2slay/PetData/journey.save` with a `.bak` sibling, outside the package; do not delete this directory.

For future integration_api=1 updates: stop the service by removing ENABLE-POKEMON-PET.txt and rebooting. Back up PetData and the previous package. Replace the entire PokemonPet directory with the compatible newer package, not a merge, restore the enable marker and reboot. The highest installed milestone marker prevents older packages from loading newer saves. Firmware rebuild is unnecessary if the original API, UI commands, codec and assets remain compatible. Never downgrade a migrated save. Package installation is trusted local code, not a sandbox for arbitrary downloads.

## Owner and IPC
`pet-service.py` embeds LuaJIT via ctypes on target; `pet-engine.lua` invokes unmodified M11. Private Unix socket `/tmp/y2slay-pet-UID/service.sock`, 0600, same UID peer credentials where available, per-owner lock, newline JSON version 1, 64KiB cap, serialized requests. Methods status, snapshot, action, events, clock_sync, timezone, flush, ui_open, ui_frame, ui_close. UI session token and timeout prevent stale foreground sessions. Action IDs retained by M11; commit before response, including rejected actions' elapsed candidate. Scheduler wakes for next_due_utc, bounded to a 30s clock check. SDL UI frame polling only when open. Save uses original Y2PET1 codec, temporary write, fsync, validation, atomic rename and directory fsync; previous valid generation retained. Corrupt primary is not reset. Explicit recovery with owner stopped: `/usr/bin/python3 /usr/share/y2slay/pet-service.py <Y2slay-data-directory> --recover-backup`. Back up both files first. Restore is refused if the primary is valid. Host fault injection is not proof of SD power-loss durability.

## Clock
UTC plausibility (2020–2037), monotonic/boottime comparison with 5s tolerance, backward or discontinuous wall time invalidates trust. M11 rejects elapsed intervals over seven days. First boot/offline aging is conservative unless RTC-VERIFIED.txt is present, which must only be created AFTER cold boot, reboot, standby and power-loss RTC testing. With a plausible clock, explicit A twice in pet clock-warning UI confirms/rebases, discards uncertain elapsed time and resumes trusted awake simulation. No automatic confirmation. Optional PetTimezone.txt fixed offset in minutes, e.g. 60 for CET, 120 for CEST; no DST reconstruction. True power-off cannot run the service. Deep suspend wake alarms unimplemented.

## UI and attention
`pet-frontend.py` uses SDL 1.2 software surface, SDL_image and SDL_gfx, with existing bitmap glyphs, bounded sprite caches, original draw commands, 13fps cap. Input mapped to M11 UI; R2 closes. Native SDL frontend not run on hardware. The shell heart indicator shows attention (!), clock/service warning (?), ready/egg (heart). Opening the UI never dismisses a care call. On launch, R2 preserves basic previous launcher page/selection; album detail returns to Music, grid scroll/size and Comfort state not fully preserved. Legacy Tama remains separately disabled by default.

Only live valid, outstanding current-pet attention events within 15s are eligible for OGG cry, resolved by numeric species ID under art/cries. Coalesce, deduplicate, suppress historical/expired/frozen calls. LOVE media worker owns audio, uses 55% cry volume and ducks media to 35% of the current gain, restoring on completion/error/timeout. Optional affection visual only. Notification gain currently fixed, not a settings slider. Screen-off awake mode retains owner and worker. No separate audio process. Game sound is not ducked by this policy. Audio device sharing is not proven.

Core 0.11.2 removes the native GB/GBC/GBA R2 checkpoint/relaunch pilot. The former ENABLE-PET-GAME-HANDOFF.txt marker is ignored; do not delete old PetGameResume files. Select+R2 save and Select+L2 load remain. Background attention is independent of foreground access. ENABLE-BACKGROUND-AUDIO.txt retains the media worker during opted-in native games; otherwise, or on boot-resumed games before media worker starts, attention is visual-only/may be missed. No global pet UI access. Concurrent physical audio remains unverified.

## Evidence / acceptance
HOST-TESTS-M11.log: 10 passing tests on host using actual M11 and host Lua 5.4, including real Unix socket and restart, rejected actions and idempotency, closed UI hunger start/reminders/expiry, rollback/long jump, historical suppression, save failure, original UI commands, real cry file/host decode and mock LOVE audio in music, GBA-worker and screen-off contexts, compiled C protocol peer checkpoint/relaunch. No real GBA game execution or simultaneous physical audio test. No target build yet. Remaining M11 hardware acceptance: real RTC across power cycles, SDL rendering/input, native MIPS LuaJIT/ctypes and emulator compilation, real OGG output/ducking/music/GBA/awake screen-off, frozen companion timer, offline daycare/expedition/death rewards, physical save fault recovery, idle CPU/RAM and battery measurement. Automatic shutdown remains disabled.

## Core 0.11.1 addendum
See WATCH-MODE.md for the new manual UTC editor, one-shot MTP clock input, shared effective clock, runtime heartbeat files, watch mode and hardware diagnostic report. This supersedes the old requirement to set Linux system time before confirming. `clock_set` requires active UI token, integer UTC and explicit confirmation; no external RTC adjustment. Watch is awake standby only.

## Core 0.11.2
Home-only foreground access and battery-first scheduling supersede older global R2 proposals. See EFFICIENCY.md.
