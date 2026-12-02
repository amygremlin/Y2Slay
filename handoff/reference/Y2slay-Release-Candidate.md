# Y2slay v0.12.15 — Release Candidate Gate

This is the cumulative **source** candidate for the complete RG280V SD image, not a newly compiled or hardware-qualified firmware. No runtime overlay, emulator, pet simulation, kernel, bootloader or settings changes in this revision. The launcher still identifies itself as v0.12.14 intentionally. The stock OpenDingux boot chain remains pinned; the custom kernel is not included.

## What's new

`verify-image.py` reopens the actual compressed output after `build-image.py` finishes, before GitHub can publish the flashable artifact. It checks the compressed SHA-256 against both sidecar files, the declared raw image size and exact decompression length/CRC, the pinned base identity, prepartition bytes, FAT geometry/mirrors, full regular boot-file inventory and unchanged kernel/mininit/modules/checksum hashes against `BOOT-CHAIN-INVENTORY.json`. It checks the embedded rootfs SHA-256 against the independently supplied build digest and its SHA-1 sidecar. It verifies the pinned RC1.5 archive, reads back every expected staged pet file and ownership from the decompressed data partition using the existing read-only seed verifier, and requires both read-only filesystem check tools to pass for release builds. It uses only regular files and temporary directories; never a block device. Preview images and the known stock/old preview rootfs cannot pass the release gate. Other old rootfs hashes are not enumerated: the CI digest must come from the fresh build. This is a consistency gate, not a signature, an authenticity guarantee against malicious inputs, or proof of physical compatibility. It shares the FAT parser and ext file verifier with the assembler but reruns checks on the final compressed bytes.

## Build the flashable candidate

1. In the existing private GitHub repository, retain the exact original `Y2slay-RG280V-experimental.zip` and `Y2slay-Pet-RC1.5-install.zip`. Upload `Y2slay-Core-v0.12.15.zip` to the root. Replace the existing workflow with the matching `Y2slay-core-build-v0.12.15.yml` at `.github/workflows/core.yml` (avoid keeping duplicate old workflows). Commit and push.
2. Under Actions, choose **Y2slay 0.12.15 Release Candidate Gate image build** and run with defaults (`package_rootfs` true, `kernel_audit_only` false). Optional EasyRPG is not a release requirement. If kernel evidence fails, retain the separate logs; the normal image still uses the pinned stock kernel.
3. The build must pass host regression, MIPS emulator and ABI checks, XBurst smoke, required AAC/ALAC M4B tests, rootfs packaging, image assembly and the new final-image gate. Download `Y2slay-RG280V-v0.12.15-flashable` only after the build job succeeds. It should contain `Y2slay-RG280V-v0.12.15.img.gz`, `.sha256`, `.json` and `VERIFICATION.txt`. The separate rootfs artifact is not itself an SD-card image.
4. Unzip the GitHub artifact on your Mac. In its folder run `shasum -a 256 -c Y2slay-RG280V-v0.12.15.img.gz.sha256`. Check `VERIFICATION.txt` says `offline release checks passed` and both filesystem checks passed. If any check fails, do not flash; provide the build report. This does not certify the hardware.
5. Back up the entire working card, including PetData, ROM saves, bookmarks and media. Prefer a spare 8 GB or larger microSD. Flash the `.img.gz` with Etcher (decompress to `.img` if necessary), verify the write, eject and insert into the RG280V internal card slot. Flashing erases the target card. The image is 3,355,443,200 raw bytes; expansion on larger cards remains unverified.

## Acceptance checklist (on spare SD, disposable saves first)

Record PASS / FAIL / NOT TESTED, firmware artifact SHA-256 and boot report. A failure of any required item blocks declaring 1.0 ready. Do not enable experimental RTC/CPU/suspend functions during baseline testing.

| Test | Acceptance | Result |
|---|---|---|
| Cold boot, 3 trials | Branded startup and responsive Home; record first-flip and system boot timings separately | NOT TESTED |
| Home navigation | D-pad/buttons work, no unintended exits or white iris flashes | NOT TESTED |
| Display | Correct aspect ratio and alignment, brightness changes persist | NOT TESTED |
| Audio | MP3 plays, pause/seek/volume work, background music survives Home navigation | NOT TESTED |
| Audiobooks AAC and ALAC M4B | Both play, seek, bookmark and resume after reboot | NOT TESTED |
| GB/GBC and GBA | Launch real games, controls and sound work, normal save survives exit/reboot | NOT TESTED |
| Native resume | Disposable emulator state save and load; never overwrite a real save during testing | NOT TESTED |
| Pokémon | Home R2 only, one owner, care and save survive restart | NOT TESTED |
| Watch Mode | Awake standby, attention cry, R2 wake and START escape; display recovers | NOT TESTED |
| USB MTP | OpenMTP recognizes device, copy a disposable file both directions, verify contents, eject cleanly | NOT TESTED |
| Settings | Six categories and storage refresh; no fake battery percentage or clock | NOT TESTED |
| Recovery | Settings X opens recovery; return Home; export diagnostics; use repair only on spare card | NOT TESTED |
| Shutdown / reboot | Clean poweroff, repeat boot and confirm saves/media remain readable | NOT TESTED |
| Battery | Voltage is plausible; compare measured battery runtime with same workload on baseline card | NOT TESTED |

Optional engineering checks: RTC initialization/retention, awake alarm, read-only suspend probe and bounded CPU trial are separate procedures. True suspend, automatic CPU scaling, calibrated percentage, custom kernel/early branding and storage expansion remain unverified or not implemented. They are not silently enabled. Do not mark them working simply because a sysfs interface exists. A bad boot is grounds to return to the working card; do not repair or overwrite your only copy.

## Local evidence

97 focused tests passed with the RC1.5 package available (8 new release-gate tests). The new verifier reopened the actual earlier v0.12.0 preview, matched the pinned boot chain and exact rootfs, verified 6,141 staged files in 129 directories, and explicitly reported preview-only status. The local environment lacks e2fsck and fsck.fat, so neither filesystem check was run on that preview. The new CI gate requires both tools and does not pass `--allow-preview`. No fresh cross-compilation or full cumulative test run this revision. No new image is provided. Physical acceptance and CI execution remain pending.
