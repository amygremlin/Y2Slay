# Latest checkpoint: v0.12.12 Pearl Recovery

See [PEARL-RECOVERY.md](PEARL-RECOVERY.md). Independent native recovery UI with Settings X, SAFE-MODE marker, retry, local log export, backed-up launcher repair and confirmed stock fallback. No automatic suspend, CPU writes or new startup services. Legacy emergency markers remain. Native build and hardware testing pending. Earlier checkpoints follow.

# Latest checkpoint: v0.12.11 Suspend Readiness

See [SUSPEND-READINESS.md](SUSPEND-READINESS.md). On-demand USB sleep/RTC/watchdog inventory and host-side readiness and same-boot suspend evidence checks. No new sleep execution path, alarms, clock trust, power writes or boot services. 71 focused tests passed with RC1.5. Actual RTC retention, awake IRQ and suspend remain hardware gates. Earlier checkpoints follow.

# Latest checkpoint: v0.12.10 Awake Alarm

See [RTC-AWAKE-ALARM.md](RTC-AWAKE-ALARM.md). One-shot supervised awake RTC IRQ test with cleanup and Mac evidence tools; no suspend, automatic alarms or pet RTC trust. 291 cumulative host tests and 68 focused tests passed with RC1.5. Hardware RTC retention and alarm evidence still pending.

# Latest checkpoint: v0.12.9 RTC Foundation

See [RTC-FOUNDATION.md](RTC-FOUNDATION.md). Explicit one-shot UTC initialization plus live USB retention evidence; no automatic pet trust, alarm programming or suspend. Launcher remains byte-identical to v0.12.8. Target and physical validation pending.

# Latest checkpoint: v0.12.8 Hardware Evidence

See [HARDWARE-EVIDENCE.md](HARDWARE-EVIDENCE.md). Physical boot/power reports reviewed. Catalog fast path, honest voltage fallback, isolated supervised CPU trial, no automatic CPU writes or suspend. 45 focused tests passed; native and hardware validation pending. Earlier notes follow.

# Latest checkpoint: v0.12.7 Quiet Standby

See [QUIET-STANDBY.md](QUIET-STANDBY.md). Awake Watch cadence and lease validation improved, no true suspend or CPU writes. 42 focused tests passed; cumulative run timed out in older resume suite. Hardware power report and kernel baseline evidence still pending. Earlier notes follow.

# Latest checkpoint: v0.12.6 CPU readiness

See [CPU-READINESS.md](CPU-READINESS.md). Read-only CPU inventory and opt-in workload screening; no governor/frequency changes. Actual hardware evidence and kernel baseline still pending. Earlier notes follow.

# Latest checkpoint: v0.12.5 Quiet Worker

See [QUIET-WORKER.md](QUIET-WORKER.md) for the audio IPC and hidden-playback efficiency pass. Kernel baseline and physical power measurements remain pending. Earlier notes follow.

# v0.11.4l — XBurst-aware build environment

GitHub v0.11.4k report: 188 host tests passed, both emulators cross-compiled, recursive ABI audit passed. The baseline dynamic executable audited successfully but terminated before main on QEMU 6.2/74Kf. The trace ends at `addciu s1,v0,10472` at 0x3ffebcb4, which may be a legacy disassembler interpretation of an MXU opcode. Generic 74Kf does not implement the Ingenic MXU extension. QEMU 8.2.2 defines XBurstR2 with ASE_MXU; its upstream introduction explicitly targets JZ4770 and later. This is a supported CPU-model hypothesis, not a demonstrated runtime fix.

Changes: GitHub runner Ubuntu 24.04 (QEMU 8.2 family), mandatory XBurstR2 model detection and selection, same model for optional AAC/ALAC decoder test. Both dynamic smoke probes and all target ABI and packaging checks remain mandatory. A baseline failure now runs a stock BusyBox control if present, for diagnostics only, preserving the original nonzero status. No target files, emulators, kernel, save paths, launcher, SSH, USB or pet changes.

14 focused host tests passed, including 3 new tests for missing XBurst support, stock control preserving failure, and matching workflow CPU. Bash syntax and workflow YAML checked. Real XBurst QEMU and SDK not available locally; the new Ubuntu runner/toolchain combination is unverified. Full suite not rerun locally; 188 passed on GitHub before these build-only changes. Do not install before review of target report and paired checksums.

Upload Y2slay-Core-v0.11.4l.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4l.yml (lowercase L). Retain Y2slay-Pet-RC1.5-install.zip. Start a new v0.11.4l workflow, not a rerun. Send build report and rootfs artifact if successful. If failure, the report includes the XBurst CPU list, actual probe stage and stock control where applicable.

References: https://raw.githubusercontent.com/qemu/qemu/v8.2.2/target/mips/cpu-defs.c.inc ; https://fuchsia.googlesource.com/third_party/qemu/+/1980fa0a58ec8deada197e399a1c3c3b78c39e09 ; https://packages.ubuntu.com/qemu-user

---

# v0.11.4j — MIPS probe investigation

GitHub v0.11.4i report: Gambatte, ReGBA and ABI passed. The target smoke executable compiled and its recursive stock-library ABI audit passed (16 libraries/loader). QEMU terminated with target SIGILL before a success message. The log does not identify the instruction or whether execution had reached main. This is not yet proof of a CPU-model mismatch or of a device runtime failure.

This build-only revision explicitly selects QEMU's 74Kf generic MIPS32r2 model instead of the QEMU 6.2 default 24Kf. It is a hypothesis, not exact JZ4770 hardware emulation. The optional FFmpeg check uses the same model. A separate minimal dynamically linked libc probe runs first, and the full probe prints flushed stage markers. Both are audited and must pass with eager binding. A failed run repeats with instruction/syscall tracing under a timeout, retaining the last 160 lines and the original nonzero exit status; a successful diagnostic rerun cannot pass the gate. QEMU version, supported CPU list and ELF attributes are recorded. No target code, emulator flags, launcher, saves, pet package, USB behavior, or boot policy changed.

Eight focused host tests passed (five existing ABI and three new mocked orchestration tests). Bash syntax and YAML parse passed. No target SDK/QEMU runtime locally available; the actual fix must be tested on GitHub. The full suite has not been rerun in this revision; v0.11.4i build reached the native compilation steps. No rootfs should be installed before the successful target report and checksum review.

Upload `Y2slay-Core-v0.11.4j.zip` to the existing GitHub repository and replace `.github/workflows/core.yml` with `Y2slay-core-build-v0.11.4j.yml`. Retain `Y2slay-Pet-RC1.5-install.zip`. Commit/push and run **Y2slay Core v0.11.4j target build**. Send the resulting build-report ZIP, even on failure. The inner archive folder stays `Y2slay-Core-v0.11.4`.

The USB inventory also confirms the stock USB script defaults to MTP when no mode is saved, uses FunctionFS and uMTPrd and persists the mode in `/usr/local/etc/usb.conf`. The inventory is offline evidence, not a successful transfer. USB switching and SSH listener changes are intentionally deferred while debugging the native gate.

---

# v0.11.4i — GitHub resume acknowledgement hotfix

GitHub v0.11.4h host tests: 177 passed, 1 error, 0 skipped (178 total). Native compilation did not run. The failing test was `test_obsolete_game_pet_handoff_cannot_open_or_write_checkpoint`: `Adapter exited before quit acknowledgement`. The native peer writes its acknowledgement atomically before exit. The controller can read a stale acknowledgement, then observe the peer exit before its next read.

Fix: `quickresume.py` performs one final matching acknowledgement read after observing process exit during quit/abort. Session, sequence, operation, protocol and success checks remain mandatory. The exit code checks for normal quit and committed save are unchanged. Non-terminal unexpected exit, missing/stale/wrong-session/wrong-operation acknowledgements and explicit rejection still fail. No timeouts are extended, no retries of commands, no change to save format or native binaries, no disabled tests. No launcher reseed, SSH, USB or power policy changes. RC1.5 package unchanged.

Upload `Y2slay-Core-v0.11.4i.zip` to repository root, retain `Y2slay-Pet-RC1.5-install.zip`, and replace `.github/workflows/core.yml` with `Y2slay-core-build-v0.11.4i.yml`. Commit and push. Run **Y2slay Core v0.11.4i target build** with defaults. Send the `Y2slay-v0.11.4i-build-report` artifact even if unsuccessful. Do not install until the target build and checksums are reviewed. The inner source folder remains `Y2slay-Core-v0.11.4`.

Compiler warning about the temporary filename is separate from the reported error and is not the cause of this stopped build. The new revision has not been cross-compiled or physically verified.
Host verification: 182 tests passed, zero failures or skips, 51.286 seconds using the actual RC1.5 install archive. Four new deterministic tests cover native and reference acknowledgement handling; running those against the old source reproduces the race. See HOST-TESTS-RESUME-ACK.log and HOST-TESTS-RESUME-ACK-BASELINE.log.

# v0.11.4h — RC1.5 Expedition integration (latest)

Read PET-RC15.md. Native clipping, visible-only expedition cadence and RC clock/journal input. Use the new RC1.5 install ZIP and matching Core workflow. Source/gameplay and launcher unchanged. Older M11 installation instructions below are historical. Target and physical acceptance pending.

# v0.11.4g — Satin Feedback

Read SATIN-FEEDBACK.md. Cached original UI chirps, short button feedback, bounded artwork fade and one-shot game-return iris. Full host suite: 163 passed, 0 failed, 10 M11 skips. Native build and hardware acceptance still pending. No new services, SSH setup, MTP switching or power changes. Use matching v0.11.4g ZIP/workflow and unchanged M11 install archive.

# v0.11.4f — Silk Motion

Read SILK-MOTION.md. Elapsed-time launcher selection/scroll tweens, shorter pearl iris, rose heart iris, sliding modal entry and motion-off fallback. Full host suite: 157 passed, 0 failed, 10 M11 skips. Target build and hardware acceptance pending; no new services, SSH setup, MTP mode switch or power changes. Use matching v0.11.4f ZIP/workflow and unchanged M11 archive.

# v0.11.4e — Pearl Polish

Read PEARL-POLISH.md. Native Home idle card, status bar, quick settings, settings scrollbar, and USB/Developer Link polish. No new boot service, SSH setup, USB mode switching or power policy. Final full host suite: 152 passed, 0 failed, 10 M11 tests skipped. Target build and physical acceptance are the next gate. Use v0.11.4e ZIP and matching workflow with original M11 install archive.

# v0.11.4d checkpoint

Read USB-HOME.md first. New native transfer screen with no new USB service; rescan via display exit 44. 49 focused tests pass. Target build and physical MTP remain pending. Stock mode switch not yet integrated because exact upstream command is unknown. Preserve Home-only pet and no SSH setup.

# v0.11.4c checkpoint (supersedes older release instructions)

Read DEVELOPER-LINK.md and current README. No SSH; stock MTP preserved. Developer Link is an explicit temporary read-only diagnostics page and Mac client, not remote shell. Use matching v0.11.4c workflow and Core ZIP plus unchanged M11 package. First target build and hardware acceptance remain the next gate.

# v0.11.4b — USB audit / no SSH setup

Stock MTP remains unchanged. No new SSH or USB networking service. SSH host-key generation is unconditionally skipped. See USB-TRANSFER.md and the GitHub USB inventory. Native build and physical transfer still need verification. Use Y2slay-Core-v0.11.4b.zip and matching workflow; the internal source directory remains v0.11.4.

---

# Y2slay • development handoff
**Checkpoint: Core v0.11.4 (Measurement Edition, home-only companion) | 1 December 2026**

This is a continuation document for a new ChatGPT development conversation or a human contributor. The actual source ZIP is authoritative. Read the newest README and source before modifying the project; older version notes describe historical behaviour. Do not claim a feature is hardware-tested just because it passes host tests.

## Current v0.11.4 checkpoint (supersedes older notes below)

Read BENCHMARK.md. Optional recorder and boot-log analyser are implemented. No normal background profiling. The v0.11.3 launcher is intentionally byte-identical, including its cache version. No CPU frequency/power-policy changes. Seven new tests passed; initial 51-test run had a stale background-audio fixture fail both subcases, corrected and reran all 3 background-audio tests successfully. Final 11 benchmark/core checks passed. Full suite and MIPS build still pending. Next action is GitHub target build and hardware measurement, not more feature expansion. Send build-report first; use original M11 install package. Do not claim actual battery or boot gains yet.

## Previous v0.11.3 checkpoint

Second efficiency pass consolidates library scans, removes watchdog/status read subprocesses and avoids empty-queue clock reads. 56 distinct focused tests passed; see HOST-TESTS-LEAN.log and EFFICIENCY.md. MIPS compilation and physical power/boot measurements remain the next gate. No feature expansion, automatic shutdown or frequency changes. Home-only pet UI and separately installable M11 remain unchanged.

User explicitly requires Home-only pet access to avoid save conflict and prioritises maximum battery life and minimum boot time over more features. Do not reintroduce emulator-to-pet checkpoint/relaunch or global R2. Home-origin Watch can wake directly into pet care; closing pet returns Home. M11 remains separately installable, one owner. See EFFICIENCY.md; 47 focused host tests passed. Native compile and actual hardware measurement are the next gate. Preserve all saves, recovery, stock kernel, original power daemon and RTC safeguards.

Read PET-INTEGRATION.md first; original supplied handoff/specification retained in M11-FIRMWARE-HANDOFF.md and M11-SPECIFICATION.md. M11 package is now available. All original modules and assets are preserved. Core includes pet-service.py, pet-engine.lua, pet-frontend.py, pet-audio.lua, pet-glyphs.json; session owns daemon; separate package and PetData saves. Historical v0.11.0 native R2 used separate verified checkpoint, exits emulator and restores after pet, only with pilot flags. Clock confirmation and offline RTC gate are deliberate. Host tests: 10/10 in HOST-TESTS-M11.log; actual M11, socket restart, synthetic C peer and mocked audio. No MIPS target build or physical audio/RTC/SDL validation. Do not claim global R2 for stock/RPG or deep wake. Next priority target build and hardware acceptance, not a simulation rewrite. Include both ZIPs in GitHub repo root so M11 tests run. See PET-INTEGRATION.md for exact update and recovery steps. No automatic shutdown.

## 1. Project identity and constraints
Y2slay is a custom personal OS for the Anbernic RG280V, based on the exact OpenDingux 2022-09-22 root filesystem used in the earlier Adam-based v0.2 image. It should feel like a coherent Nintendo-era handheld, not a Linux frontend with disconnected programs. The user wants an elegant 3DS HOME Menu / Y2K look: pearl-white beveled panels, rounded typography, soft pastel accents, antialiased artwork, subtle motion, no visible Linux or emulator branding, no ugly menus/popups. The four home icons are Games, Music, Last Played and Settings. Music widget colours follow album art. Themes and file tools remain inside Settings; L2 opens music, R2 is reserved for the pet. Use graphical button hints, short iris transitions (heart into Tama), responsive navigation and optional sounds/animation. Keep scope to GB, GBC, GBA, original RPG Maker 2000/2003 games (primarily Yume Nikki), music, audiobooks, and virtual pet. No extra console systems or clutter.

User works on an Intel Mac, uses browser GitHub Actions and OpenMTP, has ONE SD card, and prefers cumulative ZIP releases plus an individual YAML workflow; browser opens raw shell files instead of downloading them. Minimize reflashes and repetitive small hardware test requests. Send actual renderer previews when possible, clearly labeled as simulated, and distinguish plans, host-tested implementation, target compilation and physical tests. Pet gameplay is a separate development thread; retain a single authoritative pet simulation and integrate via Core hooks, not duplicate mechanics.

## 2. Files to carry to a new chat
Required: `Y2slay-Core-v0.11.4.zip`, `Y2slay-Pet-M11-install.zip` and `Y2slay-core-build-v0.11.4.yml` plus this HANDOFF.md. Source ZIP contains the modified Gambatte and ReGBA trees, shared C/C++ hooks, cartridge runtime assets, tests and workflow; no need to re-upload emulator originals unless comparing provenance. Preserve optional original uploads `RG280v_adam_image-master.zip` (Adam reference), `Y2slay-RG280V-experimental.zip` (early boot-tested firmware), `gambatte-dms-master.zip`, `regba-master.zip`, hardware reports, and six original console/cartridge JPEGs. The current archive has scaled artwork and generation tooling; high-resolution originals may be separate. Preserve the user's own game icons and backups outside firmware. EasyRPG source is not yet supplied. No ROMs/BIOS required for current development.

## 3. Hardware facts and evidence
- RG280V, MIPS, OpenDingux kernel 5.17.0, physical LCD 320 x 240. Earlier GPU/LOVE probes reported 320 x 480 and invisible rendering, even though API initialization succeeded. SDL 1.2 software screen plus LuaJIT FFI worked and physical inputs were detected. LOVE 11.3 headless audio worked with an actual MP3 in earlier tests. Do not revert to GPU-based UI without evidence.
- Earlier v0.2 booted on physical hardware; v0.3.3 visible SDL player and exit were tested. Later Core source releases have NOT been confirmed installed or run on the device. Kernel and bootloader remain stock.
- Actual v0.3.2 hardware report: backlight `/sys/class/backlight/backlight/brightness` was 6, `max_brightness` 12. RTC showed 1970; battery percent/time unknown. `/sys/power/state` exposed freeze and mem; mem_sleep exposed s2idle and deep. These capabilities do not prove suspend or reliable wake. Physical Power is already handled by stock pwswd; never race it. Physical volume event routing is unverified.
- Stock filesystem contains SDL 1.2, SDL_image, SDL_mixer, uClibc, Python 3, LuaJIT, LOVE; earlier stock ReGBA OPK metadata confirmed GCW0 entry. Exact MIPS SDK not available in the development container; GitHub download/build required.

## 4. Source architecture / where to work
| Path within Core | Responsibility |
|---|---|
| `overlay/usr/share/y2slay/shell.sh` | Primary shell source, embeds Lua modules as heredocs and writes them into the user directory. Modify this file, not a generated software.lua in isolation. SDL software renderer in software.lua; headless LOVE worker in main.lua; library.lua for catalogs and preferences; cover.lua and m4b.lua for tags/art; m4bstream.lua for bounded FFmpeg PCM; other modules for pet, visuals and font. |
| `overlay/usr/share/y2slay/game-session.py` | Validated catalog, fixed executable launch, last selected game, native pilot, boot-resume entry, RPG launching. |
| `overlay/usr/share/y2slay/quickresume.py` | Native and reference transaction protocol, state integrity, boot intent, standby controller. |
| `overlay/usr/sbin/y2slay-session` | Direct session startup, hash-based migration of old stock launch.sh, recovery fallback. Preserve custom user scripts. Each new release must add raw AND rootfs-patched prior shell SHA-256 hashes. |
| `overlay/usr/sbin/y2slay-power`, `y2slay-status` | Unprivileged heartbeat screen-off lease and read-only status; no deep suspend/poweroff. |
| `emulators/gambatte-dms-master`, `emulators/regba-master`, `emulators/shared` | Supplied sources patched at native save/input/frame boundaries; shared hooks and assets. Read EMULATOR-SOURCE.md and NATIVE-RESUME.md. |
| `scripts/patch-rootfs.py`, `scripts/build-rootfs.sh`, `upstream-lock.json` | Exact upstream hash verification, rootfs overlay and packing; no kernel/partition changes. |
| `scripts/build-emulators.py`, `verify-target.py`, `target-smoke.sh`, `build-m4b.sh`, `check-easyrpg.py` | Cross-build, MIPS ABI audit and optional candidates. |
| `tests/` | unittest host suite, Lua modules extracted from actual shell, simulated SDL/audio, native protocol peers and fixture rootfs. |
| `core-build.yml` | Same GitHub workflow as separately supplied YAML. |

Lua top-level local-variable limit is 200: avoid adding new top-level locals to software.lua; extend existing module/table fields or factor helpers. Preserve old regression anchors where possible. `scripts/render-polish-preview.py` renders UI via mock SDL; it is not a hardware screenshot. Use `python3 -m unittest discover -s tests -v` from source root; can also run selected modules with `PYTHONPATH=tests python3 -m unittest test_comfort test_collection_polish test_shell test_listening_polish -v`. Full suite previously timed out in native-resume tests; report exact results, don't invent totals. `sh -n` checks embedded shell but does not validate Lua itself. See tests/test_library.py for extraction and tests/test_shell.py for host Lua via lua5.4 or liblua5.4 ctypes. Do not distribute font files separately; preserve notices already included.

## 5. Data layout and current controls
Actual root is `/media/data/local/home/Y2slay` (visible through MTP). Media is user-owned and must not be overwritten during updates.
```
Y2slay/
  roms/GB/*.gb
  roms/GBC/*.gbc
  roms/GBA/*.gba
  roms/RPG/Yume Nikki/RPG_RT.ldb + RPG_RT.lmt + all resources
  icons/GB/, icons/GBC/, icons/GBA/, icons/RPG/
  Music/                 # tagged MP3s
  Audiobooks/Book name/01 - Chapter.mp3 + cover.jpg
  Audiobooks/Book.m4b    # DRM-free; one distinct book per file
  Playlists/*.m3u
  game-collection.tsv    # display names, order, favourites, stable path identity
  music-session.txt      # path, position, gain; restore paused
  audiobook-bookmarks.tsv, audiobook-speed.txt
  shell-prefs.txt, interface-sounds.txt
  QuickResume/           # automatic state generations, committed/previous/boot JSON
```
Game artwork matches ROM stem including relative nested directory, PNG/JPG/JPEG; RPG folder name matches icon stem. Never rename ROM files to implement a display alias; saves use original names. Duplicate ROM stems rejected where relevant (GB/GBC share basename namespace). Catalog excludes symlinks/control characters; ZIP ROMs not enabled. Last Played means most recent selected launch, not proof of successful play or state restore.

Home: D-pad L/R, A opens, Up quick settings, X pocket confirmation, L2 player, R2 pet, Start media play/pause. Shell Select/Home exits to recovery. Games grid: D-pad navigates, Y category (All/GB/GBC/GBA/RPG/Faves), X switches 10/4 visible icons, A launches, Start opens per-game favourites/order/rename. Music grid: Albums/Artists/Songs/Playlists/Faves/Books; A opens; X in album toggles favourite; X in book resumes bookmark. Player: A/Start toggle, L/R previous/next, Left/Right seek (5s music, 30s book), Up/Down audiobook speed 0.75–2x, Y chapter timer for books, X pocket mode. Pocket: hold Start 1.2s to unlock; strict lock currently. Comfort: Home Up then Up wraps to last row, A toggle; also Settings. Sounds: Settings > Interface sounds. Current comfort launcher-only; it restores on normal game handoff.

Native emulator pilot only: Select+R2 save dedicated manual state, Select+L2 load, Select+Start return, Select+X standby/wake (temporary), Select+Up/Down media gain (temporary). Desired final Select+physical Volume +/- media only, plain volume master; R2 pet exclusively from Home; L2 player system-wide is a future proposal. These final global controls are NOT implemented. RPG currently normal in-game saves and exclusive audio; stock emulator mappings differ.

## 6. Current feature maturity
- Launcher: 3DS-style shared game/music grids, compact/large, custom art, favourites, manual order, display aliases, Latin keyboard, album art, metadata, representative artist/playlist icons, dynamic music widget, animated wallpaper and iris transitions. Host-tested. Playlist editing, album-specific queues, software folders and per-game preferences unfinished.
- GB/GBC: Gambatte-DMS palette/colour correction/ghosting and optional compatible grid scaler, fallback; GB olive LCD, GBC muted colour LCD, GBA ReGBA correction/blending. Actual visual fidelity not verified. Native frontend modifications not cross-compiled. Manual state file separate from stock slots and automatic state; atomic replacement, CRC, exact ROM/build identity. Existing state files remain but binary rebuild changes compatibility; don't silently migrate.
- Cartridge animation: user supplied pearl grey DMG and translucent purple GBC/GBA rear photos + matching cartridges. 20 indexed BMP 320x240 frames/console, nominal 0.8s 25 fps, slot occlusion, synthetic click, closing iris. Skip/mute available; custom label art and iris opening over live game remain pending.
- Power: native pilot pause/ack, screen-off lease, default 60s standby (10–600s config), battery RAM/RTC checked writes, atomic automatic state, CRC/length verified then Core SHA-256; prior generation retained. Failed save tries resume, unresponsive peer may be terminated. Boot consumes one-shot intent before loading and checks exact identities. Timer expiry returns to launcher; manually shut down. Automatic poweroff, global physical Power handling, low-battery autosave, deep sleep and power estimates disabled/pending. Music must never auto-shutdown merely because screen is off.
- Music: position and gain saved every 10s and on normal exit, restored paused; fixed sleep timers pause not power off. Background audio worker pilot survives GB/GBC/GBA launch; concurrent SDL/OpenAL output unverified. Select+Up/Down temporary gain adjustment. Music queue currently indexed order not full album/shuffle resume; physical master/media mixer pending. RPG handoff pauses media even when background marker enabled.
- Books: folder MP3s and individual DRM-free M4B, cover/title/author, per-book bookmarks, 30s seek, supported Nero chpl markers, chapter advance, speed and chapter sleep timer. Optional FFmpeg AAC/ALAC stream (six quarter-second 32kHz stereo buffers, about 192KB PCM excluding overhead). Real AAC metadata/PCM tested on host, output queue simulated. QuickTime-only chapters, DRM, pitch-preserving speed not supported. Current rate changes pitch, global for books. Timer stops approximately at boundary, cancels on seek/skip, session-only. No poweroff.
- EasyRPG: library/launch broker host-tested; optional old official GCW Zero 0.6.1 candidate audited during build. May fail ABI/resource/control checks; source build with Player/liblcf may be needed. No RPG state resume or global hooks yet. Yume Nikki original, not 3D remake.
- 0.10.5: launcher-only temporary Comfort Mode (motion off, positive brightness <=20% where supported, quieter clicks, no change to media or pet alert gain), independent persistent toggle for synthesized UI sounds. Normal exit restores brightness best-effort. Crash/active lease can leave dim, recover manually. No automatic timer or persistence of Comfort. 5 new tests + 14 focused regressions passed; 37 tests completed in partial broad run, not a full combined pass. No actual target build.

- Historical 0.10.6: Core pet bridge only. R2 heart handoff, default install-required screen, optional trusted adapter, legacy save untouched and legacy simulation disabled by default. Exclusive audio stops and launcher reopens Home. Actual Pokémon pet source not accessible; upload latest source and assets from separate pet chat. Six new and 16 prior focused tests pass. No Pokémon gameplay, offline/background simulation, attention broker, in-game R2 or target build verified. See PET-INTEGRATION.md.

## 7. Build and recovery instructions (highest priority)
1. Upload matching ZIP to existing GitHub repo root; put supplied YAML in `.github/workflows/core.yml` (replace prior workflow). Actions > Y2slay Core v0.11.4 target build > Run workflow. `package_rootfs`, `build_m4b`, `check_easyrpg` default true. First run can set package_rootfs false if only debugging compilation. Browser is sufficient. Do not flash yet.
2. GitHub fetches exact OpenDingux release `od-2022.09.22`, relocates SDK, checks stock rootfs hash, cross-compiles Gambatte/ReGBA independently, audits target dependencies, uses QEMU for library/shortcut probe. Optional EasyRPG and M4B are packaged only if successful. Required failures block rootfs. Always send `Y2slay-v0.11.4-build-report` artifact, especially sdk.log, gambatte.log, regba.log, ABI/probe, easyrpg.log and m4b.log. QEMU probe is not gameplay. SDK downloads were blocked locally; no target success claimed. Review source/license obligations before redistribution.
3. After successful report review: back up entire SD and user saves/media/settings via Mac/OpenMTP. Shut down, remove TF1; identify small FAT partition containing uzImage.bin, mininit-syspart, rootfs.squashfs. Never initialize Linux partition or format. Back up matched rootfs.squashfs and rootfs.squashfs.sha1. Exact ORIGINAL SHA-256 `4ace023b9ea566e025e926e5a1106bcb60d38f8c1251acea84e9d5d16eee2173`, SHA-1 `06310b8568b36fff13784add393f18021b613269`. If different, review before proceeding (earlier Core may be installed). Verify new checksums from artifact; replace ONLY these two files together. Eject safely. Not a full image, no second SD, no Etcher.
4. If boot fails restore BOTH backed-up rootfs files; `Y2slay/RECOVERY.txt` forces GMenu2X independent of shell, `SKIP-RESUME.txt` bypasses auto resume. Keep backup. Never remove SD while running. Get `Y2slay-boot-report.txt`, `Y2slay-diagnostic.txt`, `y2slay-session.log` and `Y2slay/game-result.txt` via MTP. Check plain launcher, brightness, MP3, pocket lock/wake, stock games with disposable saves, actual save persistence, recovery, then pilots one at a time. See INSTALL.txt and NATIVE-RESUME.md for sequence; older INSTALL paragraphs may predate newer controls.

Pilot markers in Y2slay root, empty files: `ENABLE-EMULATOR-PILOT.txt` manual patched binaries; `ENABLE-RESUME-PILOT.txt` native resume; remove both for stock. `ENABLE-BACKGROUND-AUDIO.txt` requires one native marker; remove if sound conflicts. `standby-seconds.txt` integer 10–600. `SKIP-CARTRIDGE-ANIMATION.txt`, `MUTE-CARTRIDGE-ANIMATION.txt`, `SKIP-RESUME.txt`, `RECOVERY.txt`. Read broker source and current docs before enabling. No automatic shutdown in any mode.

## 8. Ordered next milestones
1. STOP adding unverified major features until GitHub target compilation is attempted; fix actual build logs (especially full emulators and optional M4B/EasyRPG). Run full host suite with sufficient timeout, inspect any hangs and test failure cases. Do not discard working stock path.
2. Hardware batch: verify launcher render/input/art, actual sounds, music/MP3/M4B, pocket brightness lease, recovery, baseline GB/GBC/GBA saves, native state shortcuts and exact resume. Check concurrent audio with disposable sessions. Confirm power and physical volume event routes and stock daemon behaviour before global interception. Verify optional RPG candidate with Yume Nikki and controls/RTP.
3. Native power management: arbitrate pwswd safely, distinguish game standby from music pocket mode, save ack required before poweroff, low battery save only with reliable status, safe recovery. Deep suspend and battery measurements later. Keep music playback exempt; optional sleep timer poweroff only after verified media checkpoint/shutdown path.
4. System-wide Y2slay quick overlay only if needed. Keep R2 pet Home-only; L2 player, Select+Volume media gain, master normal volume, game gain and mute. Pause game at safe point, avoid framebuffer contention. Pet audio attention and background progression via one authority; coordinate separate project. No ugly stock menus. Add pretty volume/state indicators and optional load safeguard without overriding requested chords.
5. Quality-of-life: per-game LCD/brightness/game gain, software folders, screenshot gallery, thumbnails/multiple slots, low-battery backups, clock/storage, OpenMTP, music queues/shuffle persistence, pitch-preserving audiobook speed, end-of-album timer, EQ, visualiser. Themes, sound customization, charging animation, activity scrapbook and unlockables later. Keep four-tile home and no more consoles.

## 9. Restart prompt for a new chat
“Continue Y2slay from the attached Core v0.11.2 ZIP and M11 install ZIP and HANDOFF.md. Read the actual source and current docs first. The next priority is target build verification, not another speculative firmware release. Preserve the 3DS/Y2K style, GB/GBC/GBA + EasyRPG scope, independent background media and audiobook bookmarks, one-card rootfs-pair update, and stock fallback. Do not claim target/hardware success without evidence. Produce cumulative ZIPs, matching GitHub workflows, actual test logs and clearly labelled previews. Keep automatic shutdown disabled until verified save and power integration.”

## v0.11.1 watch and manual-clock addendum (supersedes previous clock UI descriptions)
Read WATCH-MODE.md. X then Y enables awake screen-off watch with heartbeat checks; R2 wakes into pet, START hold returns normally. Y on the native pet clock warning opens a UTC editor; explicit double-A rebases the original Journey state using a boot-local monotonic UTC anchor. The M11 install package is unchanged. Never assume offline time or deep suspend alarm wake. Runtime anchor is lost on service restart; confirm again. The new read-only Power-clock-report.txt helps verify the actual RTC and sleep capabilities. 42 focused host tests passed, no MIPS or hardware verification. Do not enable RTC-VERIFIED.txt until cold boot, standby and power-loss tests pass. Keep automatic shutdown disabled.
