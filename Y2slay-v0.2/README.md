# Y2slay v0.2 | RG280V firmware integration

**Experimental source and build pipeline, not a flashable image.** Native music-first SDL2 launcher from v0.1, now with RG280V-specific image assembly. No MIPS binary or SD image was produced in the development sandbox; actual cross-build and hardware testing are pending.

## Build in GitHub Actions (recommended for Intel Mac)

1. Extract this archive. Create a private GitHub repository and upload the contents of this folder (including hidden `.github/workflows/firmware.yml`, not the ZIP itself). Use Git or GitHub Desktop to preserve the hidden workflow. The minimal `firmware/adam-subset.zip` is included; the original 213 MiB archive is not needed in GitHub.
2. In Actions, choose **Y2slay RG280V experimental image**, then Run workflow. It also runs on pushes to main.
3. If successful, download the `Y2slay-RG280V-experimental` artifact. It should contain `Y2slay-RG280V-v0.2.img.gz`, its SHA-256, the OPK and ELF reports. If a step fails, share its log; do not flash any partial file.
4. Verify the checksum, decompress the image, and flash the resulting `.img` to TF1 using a suitable image writer. Flashing erases the selected card; check the destination carefully. No manual kernel selection is intended. Format a separate TF2 FAT32 card and put MP3s in `Music/` and GBA ROMs in `roms/GBA/`. No ROMs, BIOS files or songs included.
5. First hardware test: boot, home rendering, buttons, music scan, playback, volume, exit to recovery menu. Time from power-on to usable home. Turn off safely before removing cards.

## Inputs and decisions

- Uploaded Adam snapshot: `0da278f3002a7a3003e0fb1463ec167c8b3222e7`. Its `build.sh` provides the 3200 MiB, 512-byte-sector layout, FAT32 at sector 32, ext4 at 819200, `ubiboot-rg350.bin` at sector 1, kernel + RG280V DTB and SHA-1 files. `select_kernel.sh` copies the selected kernel to the root of FAT32; Y2slay does this at build time instead.
- Default upstream release: https://github.com/OpenDingux/buildroot/releases/tag/od-2022.09.22 (matched update OPK and SDK). The fork's October 2022 release could not be verified. This substitution is experimental; the builder rejects missing RG280V files and checksum mismatches.
- `firmware/adam-subset.zip`: six files from the user's archive (ReGBA and Commander OPKs, three config files, and ReGBA menu settings). No RetroArch submodule, SimpleMenu, other emulator packs, bundled BIOS, copied SSH private keys, password database or pre-generated random seed. Review upstream licenses and corresponding source requirements before any public distribution. Keep this test repository private.
- Launch through `/media/data/local/home/.autostart`; exit/failure falls back to stock GMenu2X. Optional `.y2slay-recovery` marker skips launcher on future boots. Logs in `local/home/y2slay-last.log`. Not yet hardware-verified. Stock rootfs may still start its own services; no claims of measured boot savings.
- Media uses TF2 when mounted at launch; otherwise internal `local/home/Y2slay`. If TF2 mounts late, reboot with card inserted. FAT32 recommended for first test; the Adam exFAT/udev restart hook was deliberately omitted pending timing tests.
- GBA library still does not launch games directly; ReGBA is staged for stock recovery menu testing. Screen-off audio, metadata, album covers, battery reporting and persistence are pending.

## Desktop preview

macOS: `brew install cmake pkgconf sdl2 mpg123`; Linux: install g++, cmake, pkg-config, libsdl2-dev, libmpg123-dev and ffmpeg.

```
bash scripts/build-desktop.sh
./build/y2slay --root .
bash scripts/test.sh
python3 -m unittest discover -s tests -v
```

Arrows navigate; Z/Enter select, X home, Q/E previous/next, -/= volume, Space play/pause, Esc exit. RG280V button mappings remain candidates. The local runtime-only header fallback is only for x86-64 Linux smoke tests; normal builds use official headers.

## Linux manual image build

Extract the official matched SDK, run its `relocate-sdk.sh`, then `bash scripts/build-with-sdk.sh /path/to/sdk`. Install squashfs-tools, dosfstools, mtools, e2fsprogs, fdisk, binutils. Run:

```
sudo bash firmware/build-image.sh firmware/adam-subset.zip /path/to/od-update.opk dist/Y2slay-v0.2.opk
```

The builder only writes regular files; no attached disks, loop mounts or flashing commands. It checks direct ELF library names, required boot components, DTB magic, supplied checksums, partition geometry and filesystem signatures. These are not substitutes for a real boot. SDK fallback decoder download is SHA-256 checked. Full dependency and runtime compatibility remain unverified.

## Tests completed locally

Four staging unit tests (fixture boot components, actual selected Adam files), shell syntax checks, native Linux MP3 dummy-audio/navigation smoke test and five screenshot outputs. No end-to-end image build: sandbox has no network DNS access, matching SDK or filesystem creation tools. CI has not run. Cold boot target under 10 seconds is unmeasured.
