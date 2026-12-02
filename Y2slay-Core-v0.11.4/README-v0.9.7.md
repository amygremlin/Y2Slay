# Y2slay Core v0.9.7 — Native Resume Pilot

Cumulative source update, including the 3DS-style shell, Game Boy family library, supplied cartridge art, music session and both supplied emulator source trees. **Not a compiled or hardware-verified firmware image.** Stock OPKs and the stock power daemon remain the default. Build with `core-build.yml` in GitHub Actions and inspect the result before installing. Keep a full SD backup and disposable game saves for initial tests.

## Build and enable
1. Upload Y2slay-Core-v0.9.7.zip and use the accompanying workflow in `.github/workflows/core.yml`.
2. Run the workflow, send back the build artifact or errors before replacing the rootfs.
3. After the new image is verified and installed, put an empty `ENABLE-RESUME-PILOT.txt` in Y2slay (over MTP). This selects the patched native executable and transactional broker, including manual quick states. Remove it to disable the native resume mode. `ENABLE-EMULATOR-PILOT.txt` by itself selects the prior manual-only mode. Remove both to restore stock OPKs. Do not enable both when troubleshooting.

## Native resume pilot controls
- Select + R2 / Select + L2: dedicated manual save/load, unchanged.
- Select + Start: normal return, no new automatic checkpoint.
- Select + X: temporary standby/wake test chord, not the final physical Power binding. SDL SPACE is the shell's physical X mapping. Release both keys before repeating. Initial Select presses may still reach gameplay.
- Standby pauses emulation/audio at a frontend frame boundary and requests the existing watchdog-backed screen-off lease. If screen-off is unavailable, the display may stay lit. A second chord cancels the timer. Default timeout 60 seconds; optional `standby-seconds.txt` contains a single integer 10–600 (no Settings UI yet).
- On timeout, the emulator checks battery RAM/RTC writes, serializes a separate native automatic state, checks file length/CRC, and acknowledges. Core independently checks length/CRC and computes SHA-256, retains the previous generation, then waits for verified quit/exit. A failed save attempts to resume the live game if possible. If an emulator is unresponsive, the broker can terminate that process, not the device; unsaved progress may be lost. Prior committed and manual quick states are not overwritten on a rejected save.
- Once the timeout save succeeds, Y2slay returns to the launcher with a boot intent. **Manually shut down using the normal system method.** On next boot, the controller consumes the intent, verifies exact ROM and emulator hashes and state integrity, restores before executing game frames, and skips the cartridge animation. A new game launch disarms any pending intent; regular library launches start fresh. `SKIP-RESUME.txt` bypasses boot resume (remove it afterward); recovery mode remains independent.

## Safety / boundaries
No automatic system poweroff, physical Power-switch interception or kernel suspend yet. Stock pwswd remains in control; the temporary chord avoids its unresolved conflict. Music pocket mode and sleep-timer behaviour from v0.9.4 are unchanged; the game controller only exists while a game is running, and music is never subject to this timer. Audio buffer behaviour, timing, display lease, true native save/restore and MIPS compilation still require target verification. Checked atomic ordinary save writes are now used in the modified frontends; GB RAM and RTC files are individually atomic, not a combined transaction. Native CRC is accidental-corruption detection and the stored SHA is computed by the broker, not independently by the peer. Rebuilding an emulator changes compatibility hashes, so older states remain on disk but are not automatically migrated. No new UI overlay for automatic save confirmation; existing manual state notifications remain.

Host tests compile the shared native protocol as C and C++, use synthetic serialization callbacks, and test the existing Core regression suite. Gambatte's changed library compilation units were also syntax checked on the host. Neither full emulator frontend has been cross-compiled or played in this environment. See NATIVE-RESUME.md and earlier release notes for details.
