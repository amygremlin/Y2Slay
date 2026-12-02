# Y2slay engineering instructions for Codex

Read `handoff/HANDOFF.md` first. The target is a complete, independently flashable microSD firmware for Anbernic RG280V, not an OPK/theme or a rootfs-only update. The final 1.0 must have a hardware-qualified custom kernel; keep the original-kernel rescue build independently available.

## Working method
- Inspect the existing repository and CI results before changing anything. Work on a branch, make small commits, run relevant tests, and report exact failures and evidence. Do not replace the working implementation with a rewrite.
- The current ZIP-based workflows extract `Y2slay-Core-v1.0.0-rc1-kernel-sourcefix.zip` to `Y2slay-Core-v0.11.4/`. Initially that archive is authoritative. For normal development, migrate the extracted source to tracked files and remove/replace all corresponding workflow extraction steps in the same reviewed change; never edit a tree that CI then overwrites from an old ZIP. Preserve executable permissions, symlinks and pinned inputs. Keep the original archive offline or in Git history for rollback.
- The user's priority is implementation, compilation, test results and downloadable artifacts, not repeated planning. Use GitHub Actions and its logs/artifacts directly where authorized; do not repeatedly ask the user to download and re-upload logs if accessible. Do not claim a build or hardware test passed if it has not.
- Do not merge or publish a release without review. Never flash the only working SD card; the user performs physical tests on a spare card. Preserve saves, media, Pokémon data and stock recovery.
- No SSH server, unnecessary persistent services, automatic CPU frequency changes, fake battery percentages or fabricated time. Keep USB MTP/OpenMTP and on-demand Developer Link. No unsafe automatic suspend. Treat RTC retention, alarm and suspend as separate physical qualification gates.
- Maintain polished 3DS-inspired native 320x240 interface, responsive controls, fast boot, low power and consistent branding. Include actual rendered screenshots when UI changes.
- Mandatory functionality: MP3/background music; AAC AND ALAC M4B with bookmarks; GB/GBC and GBA emulators with native save/resume; RC1.5 Pokémon headless simulation and cries; Home-only R2 pet entry; Watch Mode; System Settings; independent recovery; verified full-card image. EasyRPG is optional, not a release blocker.

## First task
Finish the pinned unmodified kernel baseline build, starting with the latest source checksum hotfix. Compare real build artifacts to stock kernel/DTB/module inventory. Do not swap in an unwrapped raw uzImage.bin or mix kernels with incompatible modules. See handoff for exact errors, source pins, commands and acceptance gates. Keep the stock firmware path buildable throughout.
