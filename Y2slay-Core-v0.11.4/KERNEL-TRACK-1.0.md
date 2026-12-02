# Y2slay 1.0 custom kernel track — baseline build

The final stable 1.0 now targets a hardware-qualified custom kernel. RC1 retains the known-good original kernel and modules as the rescue image. This update does not yet change any kernel configuration or runtime files.

## Run the separate kernel workflow

1. Upload `Y2slay-Core-v1.0.0-rc1-kernel-track.zip` to the repository root beside the existing `Y2slay-RG280V-experimental.zip` and `Y2slay-Pet-RC1.5-install.zip`.
2. Save the supplied `Y2slay-kernel-baseline-1.0.yml` as `.github/workflows/kernel-baseline.yml` on the default branch. Do not replace the normal image workflow with it.
3. In Actions select **Y2slay 1.0 kernel baseline (not flashable)**, then Run workflow. No checkboxes are required. It always requests the isolated baseline build.
4. Download `Y2slay-1.0-kernel-baseline-NOT-FLASHABLE` whether the run succeeds or fails. Send the artifact and first failing step log if applicable.
5. The optional supplied matching normal image workflow may replace `.github/workflows/core.yml`. Its only change is the source archive name. Alternatively retain the previous normal image workflow and its previous source ZIP.

The workflow replays the exact release Buildroot config, validates the SDK hash and source commit, and invokes the pinned Buildroot Linux build. On success, a separate export step requires the full config, raw uzImage.bin, RG280V DTB, Module.symvers, and installed module tree. It extracts the stock module filesystem from the pinned base and compares normalized module paths, hashes and board identity. The exported kernel is raw, NOT the stock uImage wrapper with appended board DTB. Do not flash or manually swap these files.

## Acceptance sequence

- Successful baseline cross-compilation and complete export; review missing/extra modules, DTB and configuration.
- Review upstream image packaging, kernel/module ABI, bootloader handoff and module filesystem layout; construct a separate test image with the rebuilt kernel and its matching modules.
- Physical boot and regression test on a spare SD card. Preserve the RC1 rescue card.
- Make a minimal logo-only candidate, verify configuration diff and matching modules, test hardware again.
- Add adaptive CPU governor support only after the baseline and branding variant are stable. Actual boot/power measurements and RTC/suspend tests are required; no claims of savings or reliable suspend before hardware evidence.
- Promote final 1.0 only after native build, image verification and hardware acceptance.

## Verification and limitations

19 focused host tests passed, including the new export and comparison fixtures. Actual stock extraction verified DTB SHA-256 `ab0185b46071fe8354fb9bb9eb4d5c096bdbb5a9c03b6ccadbe6a6b6a1bed6d4` and module filesystem SHA-256 `a26b0e653e195e1757faa6bef6723a74ff1f8279a2eb6f96e4c25dba50f33af0`. Kernel compilation, real rebuilt module comparison and `unsquashfs` extraction of the stock modules have not been run locally. Buildroot may hit host/toolchain compatibility issues. Byte-identical DTB or identical module paths alone do not establish ABI compatibility. The exported module tree is not the final boot module SquashFS. No changes to runtime, image builder or normal image gates. No new flashable image.
