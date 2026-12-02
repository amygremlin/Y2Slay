# Y2slay Core v0.10.2 — Collection Polish Edition

Cumulative experimental RG280V source release. Adds launcher quick settings and custom game collections without changing kernel, emulator, or power-daemon code. Previous features and limitations are documented in README-v0.10.1.md and earlier release notes.

## Controls

- Home: Up opens quick settings. Settings also has a Quick settings entry. D-pad selects rows, Left/Right adjusts brightness/media volume or cycles the sleep timer; A toggles background motion or opens Pocket mode; B closes.
- Games: Start opens selected software options (previously global media play/pause; use Start elsewhere or L2 then A in the player). Add/remove favourite, move earlier/later in the current category, rename, or restore the original title. Y cycles categories including Faves. X still changes icon size. A launches, B returns. The same persisted order is shared across categories, not a separate order for each tab.
- Rename: D-pad navigates an on-screen ASCII keyboard, A appends or activates DEL/CLR/OK, X deletes the last byte, B cancels. OK saves the display alias; a blank alias restores the filename. Non-ASCII input/rendering is not supported by this editor. The actual ROM/folder and its icon and save paths are never renamed.
- Collection preferences live in Y2slay/game-collection.tsv. Each line contains the exact indexed relative game path, favourite flag (0/1), and optional title, separated by tabs. Line order is the custom global order. Only currently indexed games appear; missing entries are retained for later reappearance. New games append. Writes use a temporary file and rename; this is not a power-loss durability guarantee. Failed writes do not update the active UI.

## Quick settings scope and safeguards

This is a launcher overlay only; no in-game overlay, no game audio gain, no global shortcut, no change to stock power or volume handling. The brightness row reads the existing backlight sysfs brightness and max_brightness attributes, verifies bounded positive integers, never requests zero, checks for a pocket-mode snapshot, writes only if accessible, and verifies the readback. Missing or inaccessible values show unavailable/not confirmed. Physical brightness range, permissions, external races and actual media volume response require hardware testing. No automatic shutdown enabled. Sleep timer pauses and checkpoints media rather than powering off.

The current build also still requires the full MIPS target compilation and the optional EasyRPG compatibility audit. No actual target firmware build or hardware verification performed for this release. No software folders, per-game settings, screenshot gallery or save thumbnails yet.

Preview files are generated from the actual SDL drawing code using mocked SDL and demonstration artwork, not hardware screenshots. Brightness is unavailable in the host preview because the target sysfs device is not present.

Use core-build.yml and the source ZIP with the existing GitHub repository. Do not flash until the target build is verified.

Host regression suite: 90 passed (84 previous + 6 collection/quick settings tests). See HOST-TESTS.log.
