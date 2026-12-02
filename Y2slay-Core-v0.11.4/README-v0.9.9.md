# Y2slay Core v0.9.9 — Audiobook Edition

Cumulative RG280V source release based on v0.9.8. No runtime power-switch changes, no automatic shutdown. The target build gate is unchanged. Adds an independent audiobook collection to the shell.

## Browser-only build
1. Upload `Y2slay-Core-v0.9.9.zip` to the root of the GitHub repository used for the earlier firmware builds.
2. Replace the contents of `.github/workflows/core.yml` with the supplied `Y2slay-core-build-v0.9.9.yml` (or create that file). Commit both to the default branch. Use the new workflow named **Y2slay Core v0.9.9 target build** in Actions.
3. Click Run workflow. Leave `package_rootfs` checked to produce an installable replacement pair only if all checks pass. Uncheck it for a compile-only run.
4. Send back `Y2slay-v0.9.9-build-report` even if the workflow fails. If green with packaging enabled, also send `Y2slay-Core-v0.9.9-rootfs`. Do not install before reviewing the artifact and backing up the existing card.

The build uses the same 2022-09-22 release as the booted image. It checks the rootfs SHA-256 against the existing lock. It logs SDK compiler information, compiles Gambatte and ReGBA independently, checks both ELF files against the stock root filesystem (including recursive library names), and cross-compiles a small MIPS C++ probe exercising the SDL 1.2, image, mixer, PNG and zlib libraries and the native chord helper under QEMU. The QEMU probe is **not** an emulator gameplay test; nor does the static audit guarantee complete symbol resolution of the full emulators. ReGBA's old non-abicalls JIT flags are preserved and explicit non-PIE flags are added. Any failed required check blocks packaging. No host ldd on target programs.

The full target compiler and SDL headers are unavailable in the development container; the GitHub SDK download could not be performed here. Host tests, static checks against stock files and source review are not equivalent to a successful target build. The pilot remains opt-in. The stock Power daemon is unchanged. See `README-v0.9.7.md`, `NATIVE-RESUME.md`, and `INSTALL.txt` for prior behavior and the hardware test sequence.

## Audiobooks

Copy MP3 chapters into `Y2slay/Audiobooks/Book title/` and optionally `cover.jpg` or `cover.png` (up to 4 MiB). Embedded ID3 covers are also supported. A standalone MP3 directly in Audiobooks is one book. Chapters are sorted by full filename, so use 01, 02, 03 and so on. Books are excluded from the ordinary music categories and playlists. Use Y to cycle to Books, A to open a title, A to start a selected chapter, X to resume its saved chapter and position. Left/right in the player seek 30 seconds. Shoulder buttons navigate within the same book without wrapping; normal music skips exclude books. Natural end-of-chapter advance uses the audio engine's playing/position polling and still needs hardware testing. Bookmarks are written atomically at checkpoints, chapter switches, pause, seek and normal exit. Power-loss durability is not guaranteed. Pocket mode and sleep timer remain shared with music; the timer pauses rather than powering off. MP3 only for now, no M4B, DRM or speed control.
