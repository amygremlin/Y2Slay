# v0.11.4 — measurement gate

See BENCHMARK.md for opt-in profiling and the next hardware acceptance gate. No new tuning or normal background workload. Launcher source remains unchanged from v0.11.3.

---

# v0.11.3 — second efficiency pass

- Replaced two shell find/sort pipelines (three find invocations) plus separate game indexing with one Python invocation for all three disposable indices. Scan Audiobooks once, retain sorted names, reject control characters and symlinked/nonregular media. No persistent cache; fresh on each IPC session. Atomic rename for publication, no fsync for these regenerable files. This does not change persistent save durability or game launch revalidation. Python traversal may not beat native find for every library size; measure on target.
- Backlight watchdog now reads state and brightness using shell builtins in the existing process, preserving one-second heartbeat cadence and eight-second lease expiration. Avoid duplicate same-second heartbeat publication. No changes to the actual hardware policy or wake thresholds.
- Read-only status telemetry uses builtin reads rather than cat subprocesses. Same 15-second sampling period.
- Empty attention queue no longer causes manual clock anchor/uptime reads on every poll; the clock is checked before any actual cry, and an invalid/missing attention record cancels an active cry. Retain five-second audio heartbeat, 250ms idle attention checks and active playback policy.
- Log CATALOG games/tracks/playlists counts alongside existing INDEX_START/INDEX_END and FIRST_FLIP. Host tests validate output, deletion, filtering, watchdog recovery and actual M11 event logic with mocked audio, not boot latency or battery discharge.
- 56 distinct focused tests passed, 59 executions across three runs. Full cumulative suite and MIPS build not completed. Source unchanged for M11 and emulators. No automatic shutdown, underclocking, service disabling or deep suspend enabled. Follow the hardware benchmark procedure below before attempting CPU profile tuning.

---

# v0.11.2 — battery and boot priority

## Locked design decision
The Pokémon UI may only be opened from Home with R2. Home-origin Watch is an extension of Home; R2 wakes to pet care. No foreground access from games, music player, audiobook player or other library screens. The old native event, environment opt-in and checkpoint/relaunch code are disabled/removed, even with the old marker. Existing files are left alone. Manual Select+R2 and Select+L2 remain. M11 daemon and separate save stay independent; background progression and attention are not turned off by this change. Physical simultaneous audio only where verified later, not assumed. No new applications or consoles.

## Implemented workload reductions
- Avoid rewriting eleven generated Lua files after first boot of matching release; marker committed after complete generation. Missing, empty or symlinked module triggers rebuild; RESEED-LAUNCHER.txt forces refresh. Code cache is not a cryptographic integrity check; use recovery on corruption. SD user data and custom launch scripts are not overwritten by version migration unless known exact stock prior hashes match.
- Move read-only power/clock diagnostic report off the sequential startup path. Record seed and catalog scan timestamps alongside FIRST_FLIP. Still enumerate ROM and media folders at launch to avoid stale entries. Full cold boot time remains unmeasured.
- Idle audio worker requested sleep interval 250ms instead of 50ms (up to 4 vs 20 updates/sec in idle; actual cadence depends on LOVE). Keep active streaming, cries and pending loads at 50ms. Slow idle pet attention file polling to 250ms. Suspend thumbnail/metadata work in screen-off, pet UI, and opted-in persistent game worker contexts; restore it on exit. No forced audio device suspend.
- Avoid publishing identical media status and rewriting unchanged session/bookmark snapshots. If bookmark or media write fails, don't mark signature saved. Retain periodic checkpoints of changed positions and explicit saves. M11 durable writes are unchanged.
- Locked screen input poll 150ms (was 100ms), service/lease check at 500ms intervals while locked (pending still promptly checked); preserve 2s lease renew, 8s watchdog, held START 1.2s checks and watch health guard. Motion-disabled launcher idle loop 100ms; transitions and grid movement 33ms. Read power values using shell builtins instead of repeatedly spawning cat.

## Hardware benchmarking protocol (not performed)
1. Build matching ZIP/workflow in GitHub. Review required compile, ABI, QEMU probes and full host suite before installing. Back up rootfs pair and data; stock recovery stays available.
2. Copy Y2slay-boot-report.txt, Y2slay-diagnostic.txt (SEED_START/END, CACHE_HIT, INDEX_START/END, FIRST_FLIP uptime) and Y2slay/Power-clock-report.txt via MTP. Compare first boot and at least three subsequent boots, same SD and media library; note time from power-on to responsive Home with stopwatch/video to include bootloader. Compare like-for-like with prior release. Report median and range. Catalog scans remain synchronous; if they dominate, implement safe async catalog loading with consistent versioned indices rather than bypass checks.
3. Measure idle Watch and pocket MP3 at same brightness, volume, battery state, pet configuration, temperature and playback format. Use a known-good external meter if available or timed discharge over a meaningful interval; do not interpret kernel capacity/current values without verifying units and reliability. Log any missed calls or audio artifacts. Compare GBA play and M4B separately. Extended watch must retain a trusted manual clock, working speaker and battery; use disposable test save, do not leave unverified pet unattended.
4. Inspect read-only diagnostic cpufreq governors/frequencies and battery readings, if present. Only after baseline testing consider conservative governor tuning and disabling genuinely unused services, with measured audio underrun and emulator FPS gates and rollback. No forced undervolt, fixed clock or aggressive frequency cuts now. Preserve USB/MTP, recovery, power daemon and safe writes. True suspend/wake alarm and low-battery automatic shutdown remain hardware-dependent and disabled.

## Evidence
HOST-TESTS-EFFICIENCY.log: 44 focused regression tests and 3 new efficiency tests. The previous native pet roundtrip test is replaced by a compiled peer emitting a legacy pet event with obsolete opt-in present; broker must not open pet or write a checkpoint. Test Home-only UI, versioned reseed and idle scheduling/dedupe. Host tests do not measure boot speed or current on RG280V. Complete cumulative suite and MIPS build pending. Rebuilt emulator identity may invalidate old quick states; keep files and use normal game saves before upgrade. No change to M11 package or save codec.
