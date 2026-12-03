# Y2slay 1.0.0 candidate validation

**Experimental, not hardware-qualified stable 1.0.** Runtime source: fe75bb0;
baseline image packaging: ecb9b31. Original pinned Linux baseline:
757263488386fda8f0c9846cc35a08df693b0964. No branding/power kernel changes are
claimed qualified.

| Check | Evidence/result |
|---|---|
| Host regression suite | 441 passed in CI, zero skips; local 441 with one unavailable-host-LuaJIT skip |
| Native build/ABI | Gambatte, ReGBA, power observer, M4B and LibreSSL update verifier passed |
| Native GBA | Actual translated ARM/BIOS/video frontend ran 8 seconds under QEMU dummy drivers; executable/rewritten JIT passed |
| Genuine large M4B | AAC 695,947,181 and 1,165,305,653 bytes; ALAC 757,370,923 bytes; native start/middle/end PCM decode passed, no sparse padding |
| Streaming/seek | Bounded sample-table reader/window remux; >1 GB offsets and small AAC/ALAC cross-window regressions passed |
| Icon cache | 64-icon host benchmark: 445.6 ms cold / 19.5 ms warm; bounded caches and changed/corrupted-source tests passed |
| Wallpaper | Actual physical-control Lua UI tests, common-format conversion, crop, persistence and deleted/default fallback passed |
| Adam battery | Voltage/design-range normalization, clamping, native-counter priority, external USB power, noise smoothing, low response and estimated label passed |
| Core updates | Final signed 1.0.1 package built from extracted verified rootfs installed over 1.0.0; actual Core Lua UI launched from verified slot under mock SDL and asserted version 1.0.1 |
| Update preservation/rollback | Personal save/media/icon/wallpaper/preferences fixtures stayed byte-identical; confirmed version/high-water and explicit rollback to 1.0.0 passed |
| Integrity/fault cases | Native valid/tampered/truncated/corrupt signature tests; payload/path/link/version/space rejection; interrupted staging/swap and failed-mount unwinding passed |
| Pet lifecycle installer | Pinned RC1.5 with synthetic future version metadata passed hatch/time/save/reopen and progress-preservation/transaction tests; not RC1.11 source validation |
| Full stock rescue | CI full compressed-image readback and e2fsck/fsck.fat passed; local SHA/gzip/boot/rootfs readback passed |
| Rebuilt-baseline image | CI exact kernel/stock-DTB CRC, matching modules/dependencies/vermagic, unchanged bootloader/rootfs/data, pet contents and e2fsck/fsck.fat passed |
| Local candidate readback | Compressed hash/CRC, exact 3,355,443,200-byte raw length, expected wrapped baseline kernel, rootfs and identical rescue data partition passed |

CI: https://github.com/amygremlin/Y2Slay/actions/runs/47006782975

Baseline full image: https://github.com/amygremlin/Y2Slay/actions/runs/47007388679

Final candidate SHA-256:
`c91f7208ea65fdcf9914094f4a6fa61e4da7c39f0b77001e0840d72425389bfd`

Separate stock rescue SHA-256:
`339f790dea8373da9e05107d326cfb1142add8e00f57513b1dd4d3671045402f`

Shared rootfs SHA-256:
`c3253fac99dc3b465fa7db6c205547ada715603572417fb100889d45c1bea39d`

Signed Core packages: 1.0.0 candidate
`a45886c5851a315faf9a9c7da4345538a4ee4453fd652432dd3ae8372da3b398`;
1.0.1 test
`5e491264da02eebc171bdcbc19b4f0f9e76425e3628245f6572422a82960b84d`.

## Physical acceptance still required

Use a spare card and preserve the working card/rescue. Cold boot, display,
controls, audio, storage, real games/saves, long audiobook listening/resume,
wallpaper reboot persistence, icon-folder imports, Mac OpenMTP, short-power
awake display-off/wake, battery charging/low-level accuracy and multi-hour
stability have not been verified on the new candidate. The earlier hours-later
exit remains unresolved by hardware evidence. New diagnostics retain the last
session report.

Actual writable-slot boot/read-only mounts, first-frame/liveness acknowledgment,
restart confirmation, physical interrupted-update recovery and rollback need
console testing. Host tests model mount projections; they are not a physical
boot claim. Pet RC1.11 is still unavailable and not integrated; pinned RC1.5 is
included, with a checked post-flash installer for compatible supplied packages.
RTC retention/offline elapsed time cannot be guaranteed without a reliable
clock. Watch Mode is awake display-off, not qualified suspend. Custom kernel
branding/power-management qualification remains a final stable-1.0 gate.
