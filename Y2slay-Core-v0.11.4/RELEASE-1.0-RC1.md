# Y2slay 1.0.0-rc1

Feature freeze. Full flashable image build candidate, not a certified 1.0 release.

- Launcher version is now 1.0.0-rc1. Both known raw and rootfs-patched v0.12.14 launchers migrate; custom launcher scripts remain protected by the existing wrapper.
- Immutable RELEASE.json identifies the candidate and explicitly records that physical qualification is pending. Rootfs packaging compares the packed marker against source.
- The normal build validates the SDK digest already established by the kernel provenance milestone before extracting it. Optional kernel audit and EasyRPG are off by default, but can still be requested.
- The flashable artifact includes matching installation instructions, hardware acceptance checklist, release identity, checksums and verification report. The existing mandatory MIPS, AAC/ALAC and offline image gates remain.
- No new functionality in this freeze. Stock bootloader/kernel, power watchdog, emulator code, audio engine, pet simulation and save formats remain unchanged. True sleep, automatic CPU scaling, calibrated battery percentage and custom kernel remain post-qualification work. RTC and CPU engineering diagnostics are still explicit opt-in only.

The source directory keeps its historical name for workflow compatibility. Build and flash using INSTALL.txt. A successful CI build is necessary but not sufficient: qualify on the actual RG280V with a spare card. Do not call the candidate stable until all required acceptance items pass.

## Local validation

340 cumulative host tests passed (53.187 seconds), zero failures and zero skips, with the pinned RC1.5 package. 83 focused tests also passed. Shell syntax, workflow YAML and actual mock SDL Maintenance rendering checked. All 444 emulator source files match v0.12.15. Local cross-compiler, QEMU, squashfs and filesystem-check tooling are not available, so a fresh target build and final image verification must run in GitHub. No new flashable binary has been created locally. This is a release candidate, not stable 1.0.
