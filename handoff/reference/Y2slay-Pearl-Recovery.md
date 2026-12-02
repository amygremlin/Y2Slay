# Y2slay v0.12.12 — Pearl Recovery

Independent, immutable SDL 1.2 recovery frontend. On a normal boot there is no new service, audio client, network listener or sleep action; only a marker check. The Python recovery program and its pre-rendered screens are launched on demand, after the session has stopped the pet owner and released its screen-off lease. The frontend has no dependencies on generated launcher Lua, the media catalog, pet scripts or the game broker. It uses existing stock Python/SDL/SDL_image, with 320×240 and 320×480 assets. It redraws only on a changed screen; the app waits on SDL events. Native SDL rendering and input still require hardware verification.

## Entering and leaving recovery

- From Home open Settings and press X (Recovery is shown in the footer). This is not the global Select or Start shortcut. The normal audio worker/session cleanup runs first. Music stops; pet owner stops during recovery. Restarting Home starts the normal services again. Existing independent clock and save rules still apply.
- If the launcher exits unexpectedly or the initial launcher copy cannot be completed, open branded recovery instead of the old stock menu.
- To enter recovery without running the main launcher, use OpenMTP to create an empty `Y2slay/SAFE-MODE.txt` and reboot. The marker remains present; selecting Return to Home bypasses it for that one session. Remove it over USB when finished. Recovery retries also skip the automatic game-resume attempt for that session. A pending boot intent is not erased by recovery; use the existing SKIP-RESUME.txt if needed before a normal boot.
- Existing `Y2slay/RECOVERY.txt` and home `.y2slay-recovery` retain their deliberate direct GMenu2X escape hatch. They take priority over SAFE-MODE. A failure to initialize or run the native recovery UI still falls back to GMenu2X; there is no automatic launcher retry loop.

## Recovery actions

1. Return to Home: retry once on explicit A. No automatic retry; if it exits again, recovery returns.
2. USB file transfer: instructions for the existing stock MTP backend. No USB mode switching or new service. Complete transfers before leaving. Works only if the stock backend is available.
3. Export diagnostics: create a unique `Y2slay/Recovery-report-*` directory containing the last 256 KiB of each available allowlisted log, plus a local README. Symlink and nonregular inputs are rejected. Logs may contain media or game names; review before sharing. No saves or pet data are copied.
4. Repair launcher: a separate confirmation screen. Save existing generated launcher code, launch.sh and the code-version marker to a unique `Launcher-backup-*` directory, then atomically stage the immutable launcher and explicit RESEED-LAUNCHER marker. On the next launch the existing seed mechanism regenerates code modules. No factory reset, formatting, save deletion, or settings reset. A custom launch.sh is replaced only after explicit confirmation and a backup. Backup or staging failure leaves a visible error; retained backups are never automatically removed. Refuses symlinks, nonregular files, hardlinks and oversized code files. Do not transfer launcher files concurrently while repairing. A power interruption may leave a staged reseed marker; rerun repair if required.
5. Emergency fallback: opens GMenu2X after a separate confirmation. Holding A cannot confirm twice (key-repeat disabled and key release tracked). If the stock emergency markers are set, they intentionally bypass this menu.

## Build and testing

The cumulative source uses launcher version 0.12.12, with raw and patched v0.12.8 launcher hashes recognized for migration. New recovery assets and program are verified on readback in the rootfs packaging script. Build the matching workflow with the existing RC1.5 install ZIP and original experimental base ZIP; all existing M4B and native emulator gates remain. No changes to kernel, bootloader, emulator code, RTC or CPU policy.

Hardware acceptance: first boot ordinary Home; test X in Settings and no accidental exit from Select/Start; verify Return to Home and MTP; export logs; test repair with disposable custom launcher code and backed-up data; test SAFE-MODE and legacy fallback; confirm display and audio after restart. Use disposable pet/game saves for initial tests. No live device testing has been done for this revision. No new flashable binary is supplied.
