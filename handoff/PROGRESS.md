# Development progress — 2 December 2026

Branch: `codex/kernel-baseline-sourcefix`; draft PR: https://github.com/amygremlin/Y2Slay/pull/1

Read `HANDOFF.md` for release constraints. The supplied sourcefix archive has
been imported as 790 tracked files, with file bytes compared to the archive.
Executable permissions and all seven vendored documentation/license files
excluded by an inherited ignore rule were preserved. Current workflows build
the tracked tree. Historical archives and historical workflows remain available.

Current-instance validation:

- Full host regression suite: **351 tests passed in 43.278 seconds**, no failures or skips, with the hash-verified RC1.5 pet installation package. See `evidence/current-host-tests.log`. This includes the kernel tests and tracked-workflow guard.
- The pinned 2022-09-22 SDK downloaded and passed SHA-256 verification.
- The pinned Buildroot checkout recovered the SDK release configuration with
  zero kernel-setting differences from `od_gcw0_defconfig`.
- Real exact-commit Linux fetch and `git fsck --full --no-reflogs` succeeded.
  Source tree: `ccb6ba11bba45434d76f26bdc9fa9c40f26c1d28`.
- Generated Linux archive: 202067088 bytes, SHA-256
  `49a67b008e3d45c9c0de7662e94b0940323649f96a4d115f9a63779d71b4a2ba`.
  This is evidence for the generated archive, not a newly invented upstream pin.
- Local Buildroot source preflight stopped on missing cpio, rsync, bc and hg.
  Its temporary checksum-table edit was restored. No local compiler success
  is claimed. Mercurial was added explicitly to the CI dependencies.

Runs dispatched against initial import commit `f316c00`:

- Baseline: https://github.com/amygremlin/Y2Slay/actions/runs/46798046711
- Stock rescue image: https://github.com/amygremlin/Y2Slay/actions/runs/46798110117

Both runs were in progress when this note was written. The baseline had passed
stock inspection, source-reference collection and 32-bit compiler/runtime
probes. Inspect final results before claiming compilation or image success.
Subsequent commits preserve vendored documentation, add the development guard
and instructions, and declare Mercurial explicitly.

The environment draft saves startup instructions and the observed GitHub log
and artifact destination hosts. Draft saving does not apply or publish those
changes. Direct log/artifact downloads remained blocked by the active network
policy; Actions metadata and Git operations worked with existing authentication.

No runtime features, artwork, save ownership, power policy or kernel branding
were changed. No hardware qualification or flashable-image success is claimed.

## Stock rescue CI completed successfully

Run 46798110117 completed successfully. Emulator compilation, ABI audit, MIPS
library/shortcut smoke, required M4B checks, rootfs assembly, complete SD image
assembly and independent compressed-image verification all passed. Optional
EasyRPG and the separate kernel evidence job were skipped by design.

Flashable stock-kernel artifact:
https://github.com/amygremlin/Y2Slay/actions/runs/46798110117/artifacts/15565198856

The archive contains the complete image, checksum, verification output and
installation/acceptance documents. Artifact metadata reports 148286646 bytes.
Cloud download was attempted and remains policy-blocked at
productionresultssa32.blob.core.windows.net. No local readback of that artifact
or physical qualification is claimed. The custom-kernel baseline run remains
in progress and has not been integrated into the rescue image.

## Access restored on replacement Cloud instance

The replacement instance now has enforced public network access. GitHub job
logs, the rescue artifact and its build report downloaded successfully.
The rescue image passed local sha256sum verification and gzip integrity testing:
`ecd1b3ad5428e0059a50bbaccb267a87752bafde063ee1e585ff773b1c8cc8d3`.
The downloaded verification report confirms a 3355443200-byte raw image,
pinned boot chain and pet ownership/content checks, e2fsck PASS and fsck.fat
PASS. The CI host suite passed 350 tests at the initial import commit; the
later local 351-test run includes the additional workflow regression guard.
AAC and ALAC both passed playback and seeking under MIPS emulation.
The M4B log also emits a loader-cache corruption warning while its functional
checks succeed; this warning has not been diagnosed as a device regression.

Baseline job logs explicitly report `source_preflight_passed: true` at
02:59:06 UTC. The missing custom-source checksum blocker is cleared. The
last available log snapshot shows pinned host toolchain dependencies building;
complete Linux compilation and baseline export are still pending. No custom
kernel has been inserted into the rescue image.

## Baseline image-generation failure and correction

Run 46798046711 failed at 03:44 UTC after kernel/module compilation, when
Linux attempted `arch/mips/boot/vmlinux.gz.itb`: `mkimage command not found`.
The kernel/header source checks, initial GCC, uClibc and final GCC stages had
completed. This is a missing host image-generation tool, not a remaining
source checksum error. Baseline export did not run; this run is NOT a completed
baseline and its diagnostic artifact is not flashable.

The baseline builder now runs the pinned Buildroot `host-uboot-tools` target
before `linux`, with `BR2_PACKAGE_HOST_UBOOT_TOOLS_FIT_SUPPORT=y` for that host
target. This also selects pinned host-dtc through the existing upstream
package recipe. It changes neither the saved release configuration nor the
Linux source/configuration. Regression checks cover ordering, FIT support and
checksum-table restoration when the host-tools target fails.

Correction validation: 352 host tests passed in 31.919 seconds, zero failures/skips. Replacement baseline run: https://github.com/amygremlin/Y2Slay/actions/runs/46805167764 at commit 3047e28. It is in progress; the host-tool correction has not yet completed native CI validation.

## Experimental full-image path prepared

The separate build-kernel-image.py and verify-kernel-image.py path is now
implemented. It requires a completed baseline export and the pinned verified
stock rescue image, preserves the bootloader/rootfs/data, validates kernel
header CRC and appended board DTB, checks module digests/ELF architecture/
vermagic/dependencies, and performs independent final image readback with both
filesystem checks. It does not relax the existing stock-image verifier.
The new workflow mode packages only after both source runs succeeded.

361 host tests passed in 31.481 seconds with the verified RC1.5 package.
Image assembly against real baseline products remains pending run 46805167764.
Do not claim the experimental image is built or validated until that workflow
succeeds, and do not claim physical operation without console evidence.

## First rebuilt-kernel full image completed

Baseline run 46805167764 succeeded. The DTB is byte-identical to stock. All
52 stock module paths are present, with no stock-only or baseline-only paths.
All 52 rebuilt and all 52 stock modules were checked for ELF32 little-endian
MIPS identity and matching release vermagic; both sets have exactly
`5.17.0-opendingux mod_unload MIPS32_R2 32BIT `.
Stock module extraction used unsquashfs and host codec libraries from the
SHA-256-verified original release SDK, without disabling verification.

Experimental image run 46810482182 succeeded, including 9 image-specific tests,
parent image verification, module dependency checks, full image assembly,
independent readback, unchanged bootloader/rootfs/data, pet content/ownership
and both e2fsck and fsck.fat checks. The downloaded image also passed SHA-256
and gzip integrity checks locally.

Artifact: https://github.com/amygremlin/Y2Slay/actions/runs/46810482182/artifacts/15571027485
Image: Y2slay-RG280V-unmodified-kernel-EXPERIMENTAL.img.gz
SHA-256: b8aae3418ebb52a8615cc8c133470ce8fc342074b33733c0fc1cee587671f155
Raw size: 3355443200 bytes.

This is a complete experimental SD image with the unmodified rebuilt pinned
baseline and its own matching modules. It is not hardware-qualified and has
not been promoted to stable Y2slay 1.0. Next required evidence is spare-card
cold boot, display/buttons, audio, storage, USB, recovery and application
acceptance on the RG280V. Preserve the working card and separate stock rescue.
Kernel branding and power changes remain behind baseline hardware validation.

## User-reported clock / battery / macOS MTP issues

User reported a companion clock frozen at its initially set time, a question
mark for battery/voltage, and OpenMTP crashing on their Mac while other devices
work. Exact prior image identity and macOS version were not confirmed.

Confirmed clock defect: presentation used the simulation's last durable UTC,
which intentionally advances only on scheduled events. The UI adapter now
uses validated live UTC for day/night/time presentation without changing save
cadence or simulation state. The regression fails against the previous engine
and passes against the corrected one.

Battery reader and on-demand diagnostics now discover known untyped/Unknown
and suffixed battery backends, skip empty candidates and reject USB/mains
supplies and invalid voltage units. Diagnostic reports include supply names,
types and available readings. Real device availability still needs retesting;
capacity is not fabricated from voltage.

MTP: pinned responder 1.6.2 supports no_inotify. Activate no_inotify 0x1 to
avoid the documented macOS event-endpoint stall; all other active config
settings and the USB service lifecycle remain unchanged. The stock config is
newly hash-pinned before patching. Upstream evidence:
https://github.com/viveris/uMTP-Responder/issues/90#issuecomment-1804794715
This is a supported mitigation, not proof of the Mac application's crash cause.
Refresh/reconnect after files change on the console. If crashes continue,
request OpenMTP/macOS versions and the relevant Mac crash report.

Run 46830910383 was intentionally superseded/cancelled before packaging.
Final stock-kernel userspace run 46832067753 passed 368 host tests, native
emulator/ABI/MIPS/AAC/ALAC gates and full-image checks. Downloaded rootfs files
were checked against the source and confirmed to contain all fixes; the
bundled responder binary contains the no_inotify option.

Replacement rebuilt-kernel run 46834937395 passed independent full-image
readback, both filesystems and preserved its verified updated userspace/data.
Downloaded SHA-256 and gzip checks passed locally.
Artifact: https://github.com/amygremlin/Y2Slay/actions/runs/46834937395/artifacts/15580909635
Filename: Y2slay-RG280V-clock-battery-mtp-fix-EXPERIMENTAL.img.gz
SHA-256: 3460ab38beef675f742e1da7dd0f2d7336fe2e82a1738bbcf73027afebc84e47
Kernel remains the successful unmodified baseline from run 46805167764.

Next: user retests clock advancing, actual battery telemetry and OpenMTP
transfer stability. These device/Mac outcomes are not hardware-verified here.
Back up saves/PetData and media; use a spare card. No stable release promotion.

## Long-running session exit investigation (2026-12-02)

User reports that an **earlier image, before the clock/battery/MTP update**, returned to OpenDingux after several hours. Foreground activity and the device's crash logs are not yet known. No physical reproduction or root cause established. The existing image builder already patches the launcher to preserve its real exit status; the source template's `exit 0` is not evidence that the packaged image masks failures.

Added a one-shot `session-report.py` after existing session cleanup and before independent recovery. It atomically stores bounded diagnostic/session/pet log tails, the shell exit status, boot ID, uptime, memory and selected VM counters in `Y2slay/Last-session-report.txt`. It does not monitor, restart, change power policy or copy saves/media. Memory is explicitly labeled as sampled after cleanup; exit statuses >=128 are only possible signals, not proof of an OOM kill. Recovery's existing allowlisted export includes the report. Rootfs readback compares the installed reporting script. Read/write failures cannot block recovery.

Regression coverage executes the actual packaged dispatch against representative exit codes, checks report bounds/unsafe-file rejection and persistence across log overwrite, and runs the real embedded Home UI through 24 simulated hours with changing clock and bounded/released mock SDL surfaces. This is accelerated host coverage, not a physical 24-hour soak or native driver/RAM qualification. Console diagnostics remain required to identify the reported crash. Existing clock/battery/MTP fixes remain included.

Validation: 372 local tests passed with the real pinned pet package, zero skips. CI run 46845354538 was deliberately cancelled after its legacy RC1 workflow unpacked the old ZIP over tracked source and stalled the new battery one-shot test against the old daemon. No firmware was produced by that run. Migrated that still-visible RC1 workflow entry point to an exact copy of canonical `core.yml`, with regression coverage for equality and removal of Core extraction. Historical versioned pre-RC1 archive workflows remain historical; active RC1 now builds the edited source whichever RC1 entry point is selected.

Final validation: tracked-source stock rescue run **46846211643 succeeded** (source `e209763`), **373 host tests passed, zero skips** in 29.931 seconds, native emulator/ABI/MIPS/AAC+ALAC gates and full image/filesystem verification passed. Stock rescue SHA-256 `2f68d5b817ed4f6eed1d8af58b9a764971277c746032c8bcb3853e98a04dac4c`, rootfs `f50fabb098175390e4bd3434e50bd95aad0c2df77eea61625af0622bc3108b80`. Locally extracted actual rootfs report/wrapper/recovery files match source; SquashFS metadata gives the report script readable mode 0644 (non-root extraction's local umask is not image metadata).

Baseline-kernel full-image run **46846901472 succeeded**, artifact **15587331881**. Filename `Y2slay-RG280V-session-report-EXPERIMENTAL.img.gz`, SHA-256 `381504772db1b09eeca8fa8145b909b0d55ddbf6957161f4604d68bb803579fa`. Downloaded checksum and gzip integrity passed. Independent readback confirms raw 3,355,443,200 bytes, unchanged bootloader, updated verified rescue rootfs/data, pinned baseline Linux with matching modules, mandatory ext4/FAT checks. See `handoff/evidence/session-report-image-verification.txt`.

**Crash cause remains unknown.** No physical console soak or current Mac retest was performed. Ask for old card's `/media/data/local/home/Y2slay-diagnostic.txt` and `y2slay-session.log` before relaunch/reflash overwrites them. On the new build, collect `Y2slay/Last-session-report.txt` after an exit; it survives startup log truncation until the next session ends. Do not describe the new report or accelerated mock test as fixing/reproducing the hardware crash. Spare-card flashing still requires backing up saves/PetData/media. No release promotion or merge.

## Audiobook feature expansion (2026-12-02)

User requested all three offered groups: Continue Listening/progress, named bookmarks/quick jumps, and better speed/sleep controls. Implemented on the existing worker/UI without replacing legacy resume data. Added Resume shelf (recency sequence does not require a working RTC), honest single-file/per-part progress and completion handling, named bookmarks with 24-character editor/rename/confirmed delete and paused cross-part jumps, explicit M4B chapter/MP3 part list, quick -10/-60/+60 second jumps, 0.5–2.5× playback-rate options, 5–120 minute/end-chapter timers and per-file remaining listening time. Playback-rate changes voice pitch; no pitch-preserving feature is claimed.

L2 in the audiobook player opens tools. Existing X Pocket Mode, Home-only pet entry, music controls, legacy resume format and background worker ownership remain. New metadata is separate, bounded, verified before atomic rename; malformed files are preserved and failed writes reported. Fixed completion persistence when pausing at the final saved position immediately before EOF. Exact prior RC1 source and packaged launcher hashes are migrated with a backup; new generated module participates in reseeding and independent recovery repair. See Core `AUDIOBOOKS.md` for controls, bounds and limitations.

Tests execute actual worker/UI with mocked audio/SDL. Full local suite passed 381 tests with pinned pet and zero skips before the final completion regression; final focused 38 tests passed afterward. Actual Lua draw-capture screenshots were generated and visually inspected for all six new/revised screens under Core `previews/audiobooks/`. These are not target screenshots. CI/native/media/full-image checks pending this commit; physical audiobook acceptance and the earlier console/Mac issues remain unverified.

Audiobook validation complete: final native userspace run **46860986254 succeeded**, source `c55afbe`, **383 tests passed, zero skips**, 32.427 seconds. Native emulator/ABI/MIPS/AAC+ALAC and all stock full-image gates passed. Stock rescue artifact **15594690774**, image SHA-256 `32ad31d6791e51a583fad620b75933a22816b1bde82905324122425258aebd48`, rootfs `84d5ff1ecfd101be63a0b59074ad03d45568693f09ce7478b250db502fc47b1f`. Actual rootfs readback matches edited shell (including the deliberate packaging exit fix), recovery and session wrapper. The earlier feature run 46860802467 was cancelled/superseded to add the empty-file and size-bound corrections; it is not final validation.

Baseline-kernel full-image run **46861687531 succeeded**, artifact **15593561814**. Filename `Y2slay-RG280V-audiobook-upgrade-EXPERIMENTAL.img.gz`, SHA-256 `cd11149c263dd2c4b9646a083e539ebed4af5934e6a60a096546d6718a401afb`. Independent readback passed with raw 3,355,443,200 bytes, unchanged bootloader, rootfs/data identical to the updated verified stock rescue, original pinned baseline Linux/matching modules, ext4/FAT checks. Local downloaded checksum/gzip passed and bundled AUDIOBOOKS.md matches source. Verification preserved in `handoff/evidence/audiobook-image-verification.txt`.

Physical acceptance still required: AAC and ALAC long playback; multi-file MP3 resume/progress/completion; named bookmark save/rename/delete and paused jumps across parts; chapters; rate controls and timer pauses; Pocket Mode/background audio and recovery. Existing console hours-later exit, battery sensor and Mac transfer retests remain unresolved. Features retain the previous clock/MTP/battery hardening and session report. No kernel branding/power change, target hardware qualification, merge or release promotion.

## Device polish and USB testing entry point (2026-12-02)

User confirms testing the audiobook-upgrade image, asks for native menu-free emulators, exact four shortcuts (held R2 fast-forward; Select+L2 load; Select+R2 one-shot save; Start+Select exit), lightweight per-system LCD effect, automatic artwork conversion, L2 music controls, dark mode, M4B repair, faster/shell-wide Pokémon entry and actual power-button behavior. These explicit requests supersede the previous Home-only pet restriction. User also requests an on-demand USB entry point for direct testing.

Uploaded diagnostic data confirms stock ReGBA OPK launch, ALSA/OpenAL `mmap commit error: Broken pipe` during M4B activity, theme redraw stalls, and booting `5.17.0-opendingux #2` with a 320x240 SDL surface. First flip is logged at uptime 14.30 s with initial seed/index work; this is not a power-button stopwatch test or qualification of later images. Personal media filenames are omitted from repository evidence. Exact upstream Buildroot recipe pins OpenAL Soft 1.21.1; its documented `[alsa] mmap=false` setting and moderate buffering now apply only to the Y2slay worker. No claim that every M4B has been physically fixed.

Implemented normal native emulator launch after existing build/ABI gates, no stock OPK menus during normal launches, exact shortcuts (removed extra media and checkpoint chords), no launch animation, aspect-aware bounded RGB565 LCD pass and matching state notifications. Original OPKs/recovery remain. Added read-only real capacity/counter discovery; voltage is never mapped into an invented percentage. Added automatic case-insensitive icon discovery, original-preserving bounded background conversion/cache, persisted dark mode and expanded L2 music panel. M4B errors include a reason and retry; book selection resumes directly.

Found and fixed the missing simulation cadence for an unwarmed egg with no next event deadline. A real manual-clock/Owner test checks durable UTC/age advancement without UI actions. Live age/cooldown display is distinct from simulation commits. Precomputed pinned sprite bounds are checked against asset hashes before use, with fallback for custom art and real first-frame timing logs. Avoided duplicate UI publication.

Power short presses are observed using KEY_POWER bitmap polling, without input grabs and without replacing pwswd long-hold/combination behavior. Existing unprivileged power service owns display leases; native games wait while button-controlled display is off. Reader loss, lease release and heartbeat-loss recovery are covered in software tests. This remains awake screen-off idle; true suspend/wake and battery efficiency are NOT hardware-qualified.

Extended explicit ten-minute/twelve-request Developer Link with fixed self-test, decoder test, bounded display blank/readback/restore and framebuffer capture. Mac helper relays over authenticated Cloud SSH to a same-user Unix socket; no console SSH server or arbitrary request commands. B can keep an explicitly opened session active across launcher handoffs; Y/Home closes it. Cloud cannot reach the Mac USB cable until the host helper is running. See USB-CONSOLE.md. No physical USB relay access, button test, audio output retest or battery-life measurement is claimed yet.

392 full local tests passed before the final background cache regression; final local suite and native CI results follow below. Screenshots under Core previews/device-polish are actual Lua/mock-SDL renders, not target captures. First intermediate failures reflected changed L2/R2 navigation, a corrected atlas generator binding and a background-import logger scope bug caught by its new regression. No integrity checks were disabled.


### Final device-polish build evidence (2026-12-02)

Final userspace source `ec584d9`, stock-rescue CI **46885176321**: **395 tests passed, zero skips** (28.434 s), native GB/GBC/GBA builds, ABI/MIPS and AAC+ALAC gates passed. The new power observer also executed its actual MIPS `--selfcheck` under the CI target probe (`KEY_POWER=116`, 25–799 ms, no grab); this is not a physical button test. Final fixes clear expired emulator notifications from letterboxes, reserve L2/R2 even with old custom game mappings, report failed power exports truthfully under LuaJIT and continue battery discovery past incomplete counters. Actual extracted rescue rootfs power service, pet engine/service, console tests and OpenAL configuration match source; MIPS helper and native-default marker are present.

Separate stock rescue: https://github.com/amygremlin/Y2Slay/actions/runs/46885176321/artifacts/15606725714
Rescue image SHA-256: `fd57639053cf582ada8c7a641479ab53ed80c09067f5f636ef6cc0b49025de30`.
Rootfs SHA-256: `36470cbfabc2bf7b6677aa0f92e7a23298f089115287884d85425c8cf56dda25`.

Final rebuilt-baseline full SD image: **46886194950**, packaging source `08b1a99`, artifact **15607490467**:
https://github.com/amygremlin/Y2Slay/actions/runs/46886194950/artifacts/15607490467
Filename: `Y2slay-RG280V-device-polish-EXPERIMENTAL.img.gz`.
SHA-256: `fb2fd364941178df233d2b2ebc2a1a49801d170d5a7064ad851c023323b921e1`.
Independent final readback passed: raw 3,355,443,200 bytes, unchanged bootloader, rootfs/data preserved from the verified rescue, exact pinned original baseline kernel with matching modules, mandatory ext4/FAT checks. Downloaded SHA-256 and gzip integrity passed locally. Bundled DEVICE-POLISH.md and USB-CONSOLE.md match tracked source. Full readback evidence is retained at `handoff/evidence/device-polish-image-verification.txt`. Earlier device-polish candidates are superseded by this artifact.

Physical acceptance remains pending: short-power screen blank/wake and original long-hold behavior, actual LCD performance/chords, real capacity/counter availability, M4B long playback/speaker output, pet durable time/startup, Mac MTP stability and the hours-later launcher exit. Screen-off is awake idle, not kernel suspend; voltage alone cannot produce a truthful percentage. No automatic CPU/voltage/suspend changes or final 1.0 qualification. The opt-in Mac-to-Cloud USB helper is bundled; no relay socket was connected at final verification, so no live console tests were performed. Use a spare >=8 GB card and preserve saves, PetData, media and the working rescue. No merge or release promotion.


## Device regression investigation (2026-12-02)

User reports missing battery percentage/icons/wallpapers, GBA launch crashes, an audiobook-tab stall, struggles with a ~660 MB M4B, requests more detailed playback pages and a Poké Ball in place of the pet entry heart. New uploaded diagnostics are evidence, not executed instructions. They show two native ReGBA exits -11 after launches, no corresponding artwork-import errors and power-button handler screen-off/wake events. The physical Power-details snapshot reports jz-battery around 4.16 V with no capacity, counters, current or charging status; no truthful percentage can be synthesized. Personal media paths/raw user logs are not committed.

Implemented case-insensitive Icon/Icons/Artwork discovery, unique normalized ROM-title matching when release/patch tags are omitted, arbitrary image names under singular/plural wallpaper folders, import-result logs and retained/dimmed built-in wallpapers in dark mode. Detailed players expose state, progress, remaining listening time, sleep, volume and audiobook speed/chapter information. Pet entry/status affordances now use a Poké Ball. Exact previous delivered launcher hashes migrate with backup; custom launchers remain untouched.

M4B child cancellation no longer calls blocking pclose. It closes the pipe, terminates only its decoder child on cancellation and reaps children without waiting; fixed chapter parsing remains in the bounded metadata reader. FFmpeg skips redundant chapter-track scans. Tests construct valid sparse AAC and ALAC fixtures with metadata beyond 700 MiB and unchanged sample offsets. They test large addressing/seek behavior, not long real playback or the user's exact book.

Intermediate CI 46894479905 (source 0bb5add) passed 400 tests, zero skips, including actual LuaJIT FFI cancellation, native JIT-buffer execution/rewrite and eight AAC/ALAC small/large seek/decode cases. Its stronger frontend gate had not yet been added; do not deliver this intermediate image. Run 46894950764 was superseded/cancelled for the dark-wallpaper and actual frontend test.

Run 46895302865 (source 1492905) correctly **failed** the new actual GBA frontend test with a generated ARM-loop ROM. Video, BIOS and ROM initialization completed, then execution jumped to zero with SIGSEGV. Packaging stopped. Reproduced locally with the exact SHA-verified OpenDingux SDK and QEMU 10.0.13 (XBurstR2 model). GDB/disassembly identified a C callee's legal argument spill overwriting the assembly bridge's saved return address at stack offset zero. Corrected all bridge stack frames to reserve the O32 16-byte argument area, save registers above it and retain eight-byte alignment. Also aligned executable JIT arenas, used kernel cache maintenance for XBurst, fixed overlapping BIOS-path formatting and made failed SDL allocations exit with a reason. The corrected actual frontend/BIOS/ARM-translation/video-cadence test passed locally for eight seconds with dummy drivers. These are CPU/userspace tests, not hardware display/audio qualification. Final CI and image evidence follow below.


Final source CI **46896853146**, source `86e9ba2`, passed **401 tests with zero skips** (33.426 s), both native emulator builds/ABI probes, executable/rewrite JIT probe, the real GBA frontend/BIOS/ARM/video-cadence test and eight native AAC/ALAC small/700-MiB metadata/seek cases. The stock full image and independent compressed-image/FAT/ext4 checks passed. Downloaded stock rescue checksum and gzip integrity passed locally. QEMU's loader cache warning is from this host-prefixed test environment; all runtime gates passed. No actual console game, long M4B or battery-life acceptance claim.

Stock rescue: https://github.com/amygremlin/Y2Slay/actions/runs/46896853146/artifacts/15614645560
Image SHA-256 `e006f5eea1f009b9f6197cf1109d8f12617bececbeefff7776161d1bb1c383a2`.
Rootfs SHA-256 `1d975db8779adbee1c5346083ba92460772720980924cc9fe82eb28333cd8377`.
The existing independently verified baseline from 46805167764 remains the kernel input; no kernel branding/CPU/suspend changes were introduced. Final baseline full-image packaging follows.


Final baseline-kernel full SD image **46898020873**, packaging source `5946b41`, artifact **15612692006**:
https://github.com/amygremlin/Y2Slay/actions/runs/46898020873/artifacts/15612692006
Filename `Y2slay-RG280V-device-regressions-EXPERIMENTAL.img.gz`.
SHA-256 `08409e88cbda5aee0a6f9223c46e63db723946aec340af706b76b6c561899627`.
Independent readback passed: raw 3,355,443,200 bytes, unchanged bootloader, exact pinned baseline kernel/matching modules, updated rescue rootfs/data preserved, mandatory ext4/FAT checks. Downloaded checksum and gzip integrity passed locally; bundled device/USB guides match source. Actual rootfs launcher/artwork/battery/session bytes match tracked source (including the deliberate packaged shell exit-status fix). Installed ReGBA SHA `1b0978122961fb6780c5e02acb4ef72f9fb3711d97ba450508503006a047c061` equals the binary that passed the native frontend/JIT tests. Full evidence: `handoff/evidence/device-regressions-image-verification.txt`.

Still needs physical acceptance on a spare >=8 GB card: the user's GBA game and four chords/LCD rendering; custom PNG and wallpaper import/refresh; real ~660 MB audiobook startup/seek/long playback and UI responsiveness; persistent pet time; Mac MTP; power button/display/wake and long-session behavior. The earlier hours-later launcher exit remains unresolved. No live relay socket was connected at final verification. Battery percentage requires real driver/counter support or qualified calibration; pinned driver source confirms only health and voltage properties. See redacted driver evidence and GBA ABI reproduction notes. Preserve saves, SRAM, PetData/media and stock rescue; no automatic CPU/voltage/suspend changes, merge or stable 1.0 promotion.


## Stable-release brief implementation: cache, wallpaper and genuine large books (2026-12-02)

The user's pasted `Stable Release Implementation Brief` is the active request. Attached pet integration notes are reference data. RC1.11 ZIP exceeds the 32 MiB tool transfer limit and is not present on GitHub main a92edd2; the owner confirmed upload is not visible and accepted installing the pet separately after firmware compilation. No RC1.11 validation or source integration is claimed.

Implemented persistent bounded icon thumbnails, a real Wallpaper selector directly below Theme with persistent choice/default and no audio restart, and a new bounded-window M4B stream path. See Core V1-FOUNDATION.md. Actual dense AAC 695 MB / 1.16 GB and ALAC 755 MB tests reproduced the old empty-PCM failure and validate the replacement at start/middle/end. Native 32-bit Python exported a real packet beyond 1 GiB and native FFmpeg decoded it. Existing 32 MiB codec allocation guard remains. Old direct 1.16 GB decoding needed 128 MiB allocations and ~170 MiB QEMU RSS; that was rejected as a fix. New components measured ~13–14 MiB reader plus ~19–22 MiB decoder peaks, with bounded temporary-window storage. These are component/QEMU tests, not physical long playback.

410 host tests passed (one local skip for missing actual host LuaJIT; CI installs it). New wallpaper controls/persistence/default and cache invalidation/bounds tests passed. Rendering caught and fixed a Lua lexical-scope bug in the wallpaper status callback; regression now supplies an active status file. Real AAC+ALAC tests cross the 20-second boundary and exercise seek/resume. The dense native test first failed for a missing local native Python interpreter, then an invalid native FFmpeg CLI test literal `.5`; both test setup issues were corrected without bypassing production checks. Final native dense report passes all nine cases and actual 32-bit window decode. Host icon benchmark: 64 PNGs, 445.608 ms cold versus 19.476 ms warm, zero warm decodes; target timing unmeasured.

Firmware updater, checked post-flash pet installer, validated calibration-profile support and final source/native/full-image tests are continuing. No stable promotion, hardware claim or merge.

### Offline Core/pet updates — implementation under validation

Continued from 5aae908. Added immutable `/usr/lib/y2slay` update bootstrap,
RSA-3072/SHA-256 verification with the pinned LibreSSL ABI, bounded signed Core
slots, version/high-water protection, fsync/atomic selection, trial UI health and
rollback. Recovery code/art/launcher now have immutable rootfs copies independent
of Core bind mounts. Settings → Maintenance exposes asynchronous package checks,
explicit confirmation, cancellation and rollback. Generated Lua cache identity
now follows the actual launcher SHA rather than a hard-coded release string.

Pet installation is a separate unprivileged, single-owner transaction, with
private save validation, lifecycle/hatch/time/reopen fixtures, backups, bounded
extraction and interrupted-swap recovery. RC1.11 source is still unavailable;
installer tests use pinned RC1.5 code with clearly synthetic future metadata.
The image continues to embed pinned RC1.5; no claim of RC1.11 integration.

Native MIPS/LibreSSL verifier passed valid signature, manifest modification,
truncated and corrupt signature tests using an ephemeral test key under QEMU.
Host tests launched the actual Core Lua UI from a signed/verified 1.0.1 test
slot over 1.0.0 with mock SDL and preserved personal-file fixtures. These model
mount projections; physical boot/mounts, abrupt power cuts and long uptime are
not qualified. See Core UPDATES.md and rendered Updates previews.

Version metadata is 1.0.0, channel candidate, explicitly hardware_qualified=false.
This is not stable promotion. Battery calibration, latest pet source, custom
kernel and device acceptance remain release gates. Private signing key stays
outside source control and CI; only the public key is installed in firmware.

### Adam battery method — user-requested follow-up

User asked to use Adam's approach. Inspected Adam image commit d7ed9be and its
SimpleMenu OD-BETA 10.3 source (57833c1). It normalizes `voltage_now` between
`voltage_min_design`/`voltage_max_design` and uses `usb-charger/online`; it is a
coarse voltage estimate, not a fuel gauge. Implemented the same input/method in
independent bounded shell arithmetic with explicitly `~`-labelled percentages,
smoothing, low-end responsiveness, external-power indication and real
capacity/counter priority. No guessed design limits or hardware writes.

441 host tests passed, one local skip (host LuaJIT unavailable); actual UI
render reviewed. Fixture tests cover endpoint clamps, invalid ranges, priority,
USB transitions, noisy readings and low response. See BATTERY-CALIBRATION.md,
CHANGELOG-1.0-CANDIDATE.md and evidence/adam-battery-method.json. Device accuracy,
charge/low-battery behavior still require physical acceptance. Prior updater
build 47005515574 succeeded; the battery revision needs its own image build.

### Final candidate artifacts and exact readback

- Runtime source fe75bb0: stock rescue CI 47006782975 passed, **441 host tests,
  zero skips**, native emulators/JIT/8-second frontend, dense AAC/ALAC large-book
  PCM and signature gates. Rescue image SHA-256
  339f790dea8373da9e05107d326cfb1142add8e00f57513b1dd4d3671045402f.
- Baseline packaging ecb9b31: CI 47007388679 passed. Complete candidate
  Y2slay-RG280V-1.0.0-candidate-EXPERIMENTAL.img.gz, SHA-256
  c91f7208ea65fdcf9914094f4a6fa61e4da7c39f0b77001e0840d72425389bfd.
  Raw 3,355,443,200 bytes; rebuilt original pinned baseline + matching modules;
  original stock DTB/bootloader. Shared rootfs
  c3253fac99dc3b465fa7db6c205547ada715603572417fb100889d45c1bea39d.
  CI e2fsck/fsck.fat and independent readback passed. Local hash/gzip CRC/raw
  length/kernel/rootfs/readback and identical rescue data partition passed.
- Built final signed Core 1.0.0 candidate and 1.0.1 test packages from the actual
  verified extracted rootfs (138 files, about 4.9 MB compressed each). Actual
  1.0.1 package installed over 1.0.0 under host mount projection, launched actual
  Core Lua under mock SDL with asserted 1.0.1 display, preserved personal file
  fixtures, confirmed highwater and rolled back to 1.0.0. Native MIPS verifier
  accepted the actual final signed manifest. See evidence/final-signed-core-update.json.
- Artifacts locally under /workspace/y2-v1-final/{candidate,rescue,updates};
  standalone updates bundle excludes private signing key. Source/trust public key
  tracked; owner signing key remains outside repository and CI.
- See TEST-REPORT-1.0-CANDIDATE.md for exact scope and unresolved physical gates.
  Latest RC1.11 source is still unavailable/not integrated. No stable release,
  merge or physical hardware qualification is claimed.

### MTP corruption report and reproduced receive defect

User reports OpenMTP corrupting all file types. Inspected the stock pinned
uMTP Responder 1.6.2 source (73287dfd9d6ec187538d76c062a09d6757efea9d).
The actual original SendObject handler reproduced response 0x2001 (success) for
a declared 65,537-byte file after writing only 2 bytes on a short initial USB
read. Write failures were ignored. This proves a receiver defect, not the exact
cause of every reported physical corruption.

Tracked GPL source under Core vendor/umtprd now receives exactly declared
length across short/EINTR reads, completes partial writes, rejects incomplete,
ENOSPC, cancellation and fsync failures, stages/fsyncs/atomically publishes whole
uploads and fsyncs their directory before success. SendObjectInfo no longer
truncates previous files. Outgoing USB writes retry partial/EINTR/EAGAIN and
propagate failure. Stock identity/endpoints/no-inotify workaround preserved.
Native daemon is built by CI from tracked source, ABI checked and compared after
packed-rootfs readback. Runtime/base version 1.0.1 candidate.

450 local host tests passed with one missing-host-LuaJIT skip. Actual receive
operation passed fragmented/failed I/O native MIPS/QEMU tests; outgoing write
helper passed native tests. A generated 692,060,167-byte upload was hash-identical
on the host (not sparse padding). Full native daemon compiled and ABI passed.
Physical Mac/OpenMTP transfer, SD/filesystem behavior and checksum roundtrip
remain untested. See USB-TRANSFER-FIX.md. This replaces a system daemon outside
the existing Core-only updater and requires a complete spare-card image.

MTP follow-up: extended framing checks to assemble complete command/object-info
containers across fragmented USB reads, check metadata bounds/transaction IDs,
and bound large-file delegation to the streamed receive handler. Native packet
framing harness passed. Obsolete intermediate CI 47079520402 was cancelled so
only the final framing revision is packaged for delivery.

### MTP-integrity 1.0.1 candidate build evidence

Runtime source 8e50cad; CI 47080101489 passed **451 host tests with zero skips**,
native packet/receive/write fault tests, all prior emulator/audio gates, native
daemon ABI checks, packed rootfs comparison and full rescue-image checks.
Extracted packed daemon identifies v1.6.2-y2slay-transfer1. Stock FunctionFS
service continues running it as od:users; identity/endpoints/lifecycle retained.
Rescue compressed SHA-256
91fd9bfebfb3cbbe5a14ade1314ac4f3af482ae63e33050ac0f66b42c3a30f65.
Rootfs SHA-256
cda657115ad6f199ac4858a875821f5b5a6ea7410951162e70e997870d672ccc.

Baseline candidate CI 47081740272 passed all independent kernel/module, pet,
unchanged rootfs/data, e2fsck and fsck.fat checks. Packaging source 76173bf.
Y2slay-RG280V-1.0.1-mtp-integrity-EXPERIMENTAL.img.gz SHA-256
a6659681c282f948a50d67ee30693467a4972809d42ca55dbbb58e29d603adbc.
Earlier 47081356840 passed image verification but failed a generated-document
shell continuation; fixed, manually executed the document command and reran.
No integrity checks bypassed. Full image required because this system MTP daemon
is outside the earlier Core-only update whitelist. Mac/physical USB roundtrip
and SD-card behavior remain unverified; retain originals and test one disposable
copy/return/hash before bulk transfers. See evidence/mtp-integrity-1.0.1.json.

### 1.0.2: repeated MTP transfers and pet tar.gz

User confirms corruption resolved but OpenMTP disconnects after a file. Added
8 KiB per-connection receive buffering: FunctionFS reads remain packet-sized,
while logical header/tail reads consume only their own bytes and retain excess
for subsequent containers. Packet framing starts with exactly the 12-byte header.
The prior direct reads could discard/overflow a following packet or reject a
coalesced next container. A 30-container coalesced stream passes on host and
native MIPS/QEMU. Physical Mac confirmation remains pending.

Added bounded ZIP/tar.gz/tgz adapter to the existing pet installer and catalog.
No extractall; rejects unsafe paths, duplicate canonical paths, special/link/
sparse entries and oversized payload/metadata; consumes gzip trailer for CRC.
Existing quiescent lifecycle/save validation and atomic code/save backups remain.
Compatible tar.gz fixture installed and preserved progress. Genuine RC1.11 is
still not claimed validated. Runtime/base candidate version 1.0.2; native daemon
v1.6.2-y2slay-transfer2. Full image needed for native transport/bootstrap changes.

1.0.2 completion: runtime 5d76f17, successful rescue CI 47269605634 passed
454 tests, zero skips, native sequence/receive/framing/write tests and all prior
native emulator/audio gates. Runner 47268802673 stalled installing dependencies
and was cancelled after the fresh runner progressed successfully. Native Python
3.9 tar reading and manual 1,000-container packet-boundary test also passed.
Tar installation fixture preserved actual pinned-pet save bytes; genuine RC1.11
source remains unvalidated. Gzip CRC corruption was rejected.

Baseline packaging bf897a7, CI 47270206812 passed kernel/module, rootfs/data,
filesystem and pet checks. Candidate:
Y2slay-RG280V-1.0.2-usb-pet-tar-EXPERIMENTAL.img.gz SHA-256
129d00523efc5dbfc52624f55b4b312e32ca2dc1a93fc4b65b3782919ba9aa93.
Stock rescue SHA a873bd33f6248968004891ce1ed06c9fd6fd89d4d0bf1ae5e9fe81ebc658f432;
rootfs SHA b2cf91fb2ae8d369233f92a2ec7916438a6ba739859bdf79818bcf3fb84aac6f.
Local compressed/raw/kernel/rootfs/data readback passed. Actual Mac batch
transfers still need testing; do not claim physical disconnects resolved.
Tar usage: copy a compatible .tar.gz/.tgz to Y2slay/Updates, select under
Maintenance > Firmware updates / pet, confirm, restart for checked extraction.
No Mac unpacking needed; progress/backups retained. Full image required for
native buffered transport and immutable installer helper changes.

### 1.0.3 PlayStation work in progress

Tracked PCSX4All + pinned libchdr source imported; no prebuilt emulator OPK,
Sony BIOS or games added. Native L2/R2 retained, no PSX fast-forward binding;
Select+R2 save once, Select+L2 load, Start+Select exit. Native menu suppression,
LCD pass and matching notifications; launcher PSX tab, cue-track grouping,
content/engine/BIOS bound states and separate memory cards. See PLAYSTATION.md
for BIOS, folders, limitations and physical acceptance still required.

Local native MIPS/QEMU EXE and generated CUE/ISO boot both pass 60-VBlank RAM
state restoration and both 128 KiB card creation. Fixed a reproduced SIGBUS in
upstream mmssdd's unaligned ISO extent read (gdb PC 0x403740); MIPS now uses
byte-safe reads. Initial CI 48930717872 cancelled for this confirmed fix before
candidate delivery. Runtime 4066c3c; final CI 48931144901 running. Local 460-test
suite passed with one missing-host-LuaJIT skip; added PSX tab/favourites test
also passed. CI native PSX build/ABI/control/EXE+CUE-state checks passed.

Runtime 4066c3c, CI 48931144901 passed 461 host tests with zero skips, native
PSX EXE/CUE/ISO state/control/card gates, prior GB/GBA/audio/MTP/update checks,
packed file readback and full rescue e2fsck/fsck.fat checks. Stock rescue SHA
 d7f0788a9ef279214f41215e26cdf822af37658d3b9a9e9c90766f37bce0a7e4
and rootfs SHA
 b2ff4c7a8e73975361e86103eb65b62e1fbb2d9d348a0185d11e10155290862a.
Downloaded rootfs readback matches CI PSX binary
3de9b934243a0f21d1d035d621cda7f5bad4d17e646dad9a0a3ac5944d0c5f05,
launcher module, all three PSX notification assets and unchanged update key.
Packaging now pins this rescue/rootfs and the original successful baseline.

1.0.3 complete offline build: packaging 5cc8457, baseline full-image CI
48931708473 passed independent input, kernel/module, rootfs/data, pet, e2fsck
and fsck.fat checks. Candidate SHA-256
c256e05e83c90d74b03d20fac475cfa20655879f1d8eebede5e398a94d831c23.
Downloaded full-image readback passed compressed CRC/raw length 3,355,443,200,
bootloader/partition hash, exact original baseline + stock DTB wrapper, boot
SHA-1 files, packed rootfs and data partition equality to the checked rescue.
See evidence/playstation-1.0.3.json and artifact docs. Physical boot, PSX game
speed/audio/cards, Mac stability, battery and uptime remain unqualified.
No merge or stable release. In-game multi-disc swapping is not implemented.
