# Y2slay Core v0.9.6 — Photo Cartridge Edition

Cumulative from Core v0.9.5. This release includes both supplied emulator source trees, modifications to their OpenDingux frontends and a matched-SDK build workflow. **This is source, not a verified firmware image.** No MIPS compiler was available during development; actual frontend compilation and on-device play/save/load remain unverified. Do not flash until the artifact is inspected. Keep backups of your SD card and use disposable ROM saves for initial testing.

## Build (browser GitHub workflow)
1. Upload Y2slay-Core-v0.9.6.zip, without extracting.
2. Replace .github/workflows/core.yml with the accompanying v0.9.6 workflow, commit and run the Core rootfs update.
3. Send the artifact or build error back for inspection. Existing rootfs update instructions still apply once verified. No need to install interim builds separately.

## Pilot controls
After the built rootfs is verified and installed, put an empty ENABLE-EMULATOR-PILOT.txt in the Y2slay media folder over MTP to select the modified binaries. Remove it to return to the stock OPKs. Do not use ENABLE-RESUME-PILOT.txt: this release does not implement that earlier experimental protocol in the real emulators.

- Select + R2: save a dedicated manual quick state.
- Select + L2: load that state (instant on the chord, no confirmation).
- Select + Start: return to Y2slay via normal emulator quit.
- In pilot mode normal stock menu shortcuts are bypassed. Regular error screens remain available for diagnosing a failed ROM/BIOS load.
- Twenty native-resolution 40-ms indexed BMP frames per system use the supplied photos, a seated cartridge click and an iris close (not a live game reveal). SKIP-CARTRIDGE-ANIMATION.txt disables the sequence; MUTE-CARTRIDGE-ANIMATION.txt disables the sound. See CARTRIDGE-ASSETS.md for artwork, runtime details and limitations.
- A short pearl notification is drawn on the game surface after a manual save or load, including a failure banner. For now it uses software color-key transparency and does not use a GPU. Native LCD scaler/ghosting options are retained. The pilot has not been tested with every scaler or display mode.

## Safety and remaining limitations
Native saves use a temporary file, flush/fsync and rename. A small CRC32 envelope checks accidental corruption before extracting a native save for load. QuickStates filenames bind the ROM digest and executable digest; a new emulator build or changed ROM uses a new file. This does not delete earlier files, but does not migrate them automatically. Existing numbered slots and auto-resume files are not used. Battery-backed RAM uses the emulator's existing save/exit paths; the pilot does not guarantee transactional SRAM persistence. The chord suppresses its game inputs once recognized, but an initial Select press before the shoulder key can reach gameplay. Do not use untrusted state files.

Automatic save-on-poweroff, standby, boot-resume, global power button arbitration and Tama access/attention during emulation are not enabled. Core v0.9.3's transaction controller remains available for subsequent real adapters. Stock power service remains in control. This is not a hardware-verified upgrade, and older upstream source versions may have differences from the previously packaged releases.

## Host test coverage
57 host tests passed: all 54 previous tests, plus native frame pack validation, header consistency and C/C++ mocked SDL playback/click tests. These do NOT compile or exercise the emulator cores. See EMULATOR-SOURCE.md for source provenance and source-tree differences. Artwork previews are rendered assets/composites, not emulator screenshots. See README-v0.9.4.md for the existing music, shell and Core features.
