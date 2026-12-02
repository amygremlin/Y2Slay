# Y2slay 1.0.0-rc1 — feature freeze

Full SD-card firmware candidate for RG280V. Start with [INSTALL.txt](INSTALL.txt), [ACCEPTANCE.md](ACCEPTANCE.md) and [RELEASE-1.0-RC1.md](RELEASE-1.0-RC1.md). Older checkpoints below are historical, not current installation instructions.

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

# Latest checkpoint: v0.12.4 Lean Render

See [LEAN-RENDER.md](LEAN-RENDER.md) for baked geometry, tests and hardware limitations. Kernel baseline evidence still pending.

# Latest checkpoint: v0.12.3 Kernel baseline

See [KERNEL-BASELINE.md](KERNEL-BASELINE.md) for the pinned SDK config recovery and independent baseline build. No runtime or boot image changes. Earlier notes follow.

# Latest checkpoint: v0.12.2 Chrome Boot

See [CHROME-BOOT.md](CHROME-BOOT.md) for the new splash asset, kernel provenance, guarded candidate builder and independent GitHub evidence job. Earlier notes follow.

# Latest checkpoint: v0.12.1 Boot continuity

See [BOOT-CONTINUITY.md](BOOT-CONTINUITY.md) for the boot-chain audit, source changes, build and hardware gate. Earlier notes follow.

# Latest checkpoint: v0.11.4o Alignment Polish

See [ALIGNMENT-POLISH.md](ALIGNMENT-POLISH.md) for the two-module USB trial, hardware limitations and full-image roadmap. Earlier notes follow.

# Y2slay v0.11.4n — Hardware Polish

See HARDWARE-POLISH.md for the USB-only hotfix, controls, performance changes and hardware limitations. The existing v0.11.4m firmware does not require rebuilding to try the new Lua module.

---

# Y2slay v0.11.4m — M4B required

The v0.11.4l GitHub report passed 191 host tests, emulator compilation, ABI and XBurst probes, and rootfs packaging. Optional FFmpeg 7.1.5 configuration failed with `Compiler lacks support for C11 static assertions`. GCC is 11.1.0; older uClibc-ng headers lack the C11 `static_assert` convenience macro. This matches the upstream Buildroot fix (https://lists.buildroot.org/pipermail/buildroot/2026-November/816433.html). Apply `--extra-cflags=-Dstatic_assert=_Static_assert` rather than disabling assertions or changing libc. Preserve configure logs on failure.

The new workflow requires M4B for every rootfs artifact, even when the build_m4b checkbox is unchecked. It audits the actual decoder and requires XBurstR2 QEMU decode tests for AAC and ALAC at 0 and 0.5 seconds, using the player command options. All four outputs must be non-silent, frame-aligned PCM with expected approximate length. The packaged decoder is compared byte-for-byte to the tested decoder by the existing rootfs build script. EasyRPG remains optional and unresolved. No changes to console runtime files, emulators, pet, SSH or power policy.

28 focused host tests passed, including real host FFmpeg AAC/ALAC output and rejection of empty output, using a mock QEMU wrapper. The actual cross-build with SDK and MIPS decode must still pass in GitHub; device playback, audio performance and M4B metadata compatibility are not physically tested. No rootfs is issued in this revision locally. Keep the previous successful rootfs as a fallback, not as an M4B-capable release.

Upload Y2slay-Core-v0.11.4m.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4m.yml. Retain Y2slay-Pet-RC1.5-install.zip. Run a new v0.11.4m target build with defaults, not a rerun. Send build report and rootfs ZIP after success. On failure the report now contains m4b-config.log when generated.

---

# v0.11.4l — XBurst-aware build environment

GitHub v0.11.4k report: 188 host tests passed, both emulators cross-compiled, recursive ABI audit passed. The baseline dynamic executable audited successfully but terminated before main on QEMU 6.2/74Kf. The trace ends at `addciu s1,v0,10472` at 0x3ffebcb4, which may be a legacy disassembler interpretation of an MXU opcode. Generic 74Kf does not implement the Ingenic MXU extension. QEMU 8.2.2 defines XBurstR2 with ASE_MXU; its upstream introduction explicitly targets JZ4770 and later. This is a supported CPU-model hypothesis, not a demonstrated runtime fix.

Changes: GitHub runner Ubuntu 24.04 (QEMU 8.2 family), mandatory XBurstR2 model detection and selection, same model for optional AAC/ALAC decoder test. Both dynamic smoke probes and all target ABI and packaging checks remain mandatory. A baseline failure now runs a stock BusyBox control if present, for diagnostics only, preserving the original nonzero status. No target files, emulators, kernel, save paths, launcher, SSH, USB or pet changes.

14 focused host tests passed, including 3 new tests for missing XBurst support, stock control preserving failure, and matching workflow CPU. Bash syntax and workflow YAML checked. Real XBurst QEMU and SDK not available locally; the new Ubuntu runner/toolchain combination is unverified. Full suite not rerun locally; 188 passed on GitHub before these build-only changes. Do not install before review of target report and paired checksums.

Upload Y2slay-Core-v0.11.4l.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4l.yml (lowercase L). Retain Y2slay-Pet-RC1.5-install.zip. Start a new v0.11.4l workflow, not a rerun. Send build report and rootfs artifact if successful. If failure, the report includes the XBurst CPU list, actual probe stage and stock control where applicable.

References: https://raw.githubusercontent.com/qemu/qemu/v8.2.2/target/mips/cpu-defs.c.inc ; https://fuchsia.googlesource.com/third_party/qemu/+/1980fa0a58ec8deada197e399a1c3c3b78c39e09 ; https://packages.ubuntu.com/qemu-user

---

# v0.11.4k — QEMU CPU inventory exit fix

The GitHub v0.11.4j log prints QEMU 6.2.0 and supported CPU models, then stops with exit 1 before the explicit CPU marker. Under `set -euo pipefail`, the standalone informational `qemu-mipsel -cpu help` command causes an early exit. Handle exit 1 from this command only; unexpected other statuses remain fatal. Both actual MIPS probes, ABI checks, failure traces and the final packaging gate are unchanged. The previous illegal-instruction issue has not yet been retested. No console runtime changes, no SSH or USB changes, and no pet update required.

Tests: added mocked CPU inventory status 0, 1 and 127 cases. On the previous script the updated fixture reproduces the early exit (4 of 6 runner tests fail); after the fix all 11 focused ABI/runner tests pass. Bash syntax checked. Real QEMU/SDK execution and full regression suite not rerun locally for this build-only revision.

Upload Y2slay-Core-v0.11.4k.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4k.yml. Retain Y2slay-Pet-RC1.5-install.zip. Start a new v0.11.4k workflow run; do not rerun an older run. Send target-smoke.log or the build-report artifact if it fails. Do not install until target checks and checksums are reviewed.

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

# v0.11.4d — USB Transfer UI

Native 3DS-style Home quick settings / Settings USB transfer page, read-only on-demand gadget check, explicit two-step finish and refresh without reboot. Stock MTP unchanged; no SSH setup, new daemon or mode switch. 49 focused host tests passed. Exact mode activation and physical USB transfer still unverified. See USB-HOME.md and HOST-TESTS-USB-UI.log. Use v0.11.4d ZIP and matching workflow with original M11.

# v0.11.4c — Developer Link pilot

Opt-in Settings page and read-only USB/MTP diagnostic request bridge, with Mac-side libmtp client. See DEVELOPER-LINK.md. No SSH setup, new boot daemon or arbitrary commands. Known launchers migrate and reseed once. Final 40 focused host tests passed (including nine Developer Link tests); initial simulated UI test used an event during the 360 ms transition, corrected its timing and reran. See HOST-TESTS-DEVELOPER.log and HOST-TESTS-DEVELOPER-INITIAL.log. Full cumulative suite, libmtp C compilation, native build, Mac compilation and physical USB validation remain pending. Use matching v0.11.4c ZIP and workflow; original M11 ZIP unchanged.

---

# v0.11.4b — USB audit / no SSH setup

Stock MTP remains unchanged. No new SSH or USB networking service. SSH host-key generation is unconditionally skipped. See USB-TRANSFER.md and the GitHub USB inventory. Native build and physical transfer still need verification. Use Y2slay-Core-v0.11.4b.zip and matching workflow; the internal source directory remains v0.11.4.

---

# Build-readiness revision v0.11.4a (1 December 2026)

This revision fixes a stale test fixture in `tests/test_pet_bridge.py`: `session-index` now creates the three catalog files and records catalog work separately from actual game launches. The regression still verifies exclusive worker cleanup, exactly one pet launch, two UI sessions, and no game launch. All runtime, emulator, overlay, and build-script bytes are unchanged from v0.11.4. No new power policy or save changes.

Host rerun: 143 tests, 133 passed, 10 skipped because the original M11 install archive was not available in this session; zero failures (44.659 seconds). See `HOST-TESTS-BUILD-BASELINE.log` (original failure) and `HOST-TESTS-BUILD-READINESS.log` (corrected run). MIPS build, actual M11 tests and hardware acceptance remain pending.

Upload `Y2slay-Core-v0.11.4a.zip` and unchanged `Y2slay-Pet-M11-install.zip` to the existing repository root. Use the matching `Y2slay-core-build-v0.11.4a.yml` as `.github/workflows/core.yml`. Run **Y2slay Core v0.11.4a target build**. Send **Y2slay-v0.11.4a-build-report** before replacing rootfs. The internal source directory deliberately retains its original v0.11.4 name; historical references below and in other documents are unchanged. No package is ready to flash yet.

---

# Y2slay Core v0.11.4 — Measurement Edition

Cumulative experimental RG280V firmware source, not a flashable image. This release prepares real boot and battery profiling after v0.11.3's efficiency work. Use the unchanged M11 install ZIP, matching GitHub workflow, and BENCHMARK.md.

The source-level changes add a bounded, opt-in read-only recorder (60-second cadence) and host boot-log analyser. No recorder runs during normal use. Missing sensors are blank. Raw sensor values are not assumed calibrated; CPU busy is not battery life. Existing launcher code and its v0.11.3 code cache remain unchanged, so no forced reseed. Home-only Pokémon access, Watch Mode, manual clock and save protections remain. No kernel, CPU governor, emulator, audio, M11, suspend or automatic shutdown policy changes.

Seven new benchmark tests passed. Initial 51-test run had one stale background-audio fixture failure in two subcases; corrected fixture and reran all three background-audio tests successfully. Final 11 benchmark/core checks passed. Full combined suite, MIPS target compilation and physical boot/battery measurements remain pending. Actual performance gains cannot be claimed from this release. Run GitHub first and send the build report before any rootfs replacement.
