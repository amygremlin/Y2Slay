# Y2slay 0.12.13 | Pearl Settings

Cumulative source update based on 0.12.12 Pearl Recovery. The stock Linux 5.17 kernel and bootloader remain unchanged; this is not a newly built image.

## Interface

HOME > Settings opens six categories. D-pad Left/Right moves through categories in row-major order with wrap; Up/Down moves between rows. A opens a category. Inside a category Up/Down selects a row; Left/Right adjusts brightness or media volume, and A opens or toggles actions. B returns from subpages to the category, from the category to the grid, and from the grid to HOME. X retains the recovery shortcut throughout Settings. R2 remains HOME-only for the pet. Quick settings remain accessible from HOME and Display.

* Display: brightness through the existing validated nonzero backlight controls; motion, Themes, Comfort, Quick Settings.
* Sound: media volume, interface sounds and the existing music timer.
* Clock & power: manual display clock, read-only clock source and battery reading, Pocket / Watch Mode. No RTC trust changes, CPU writes or system suspend.
* Storage: existing media browser and actual indexed game/audio counts; not free-space measurement.
* USB: existing MTP page, with the existing explicit library refresh confirmation.
* Maintenance: native recovery, Developer Link, current launcher release number. Recovery still temporarily stops the worker and pet service.

The UI reuses the existing palette, cached panels and event/render loop. Settings navigation is added to redraw state; opening the settings grid does not probe USB or start new services. A new category is selected on each fresh entry from HOME, while backing out of a subpage retains the selected row. The previous raw and patched launcher hashes are recognized for migration. No save format changes.

## Build / verification

The GitHub workflow continues to default to `package_rootfs: true`. It requires `Y2slay-Core-v0.12.13.zip`, the original pinned `Y2slay-RG280V-experimental.zip`, and `Y2slay-Pet-RC1.5-install.zip` in the repository root. It assembles `Y2slay-RG280V-v0.12.13.img.gz` in the `Y2slay-RG280V-v0.12.13-flashable` artifact, following the existing native checks and M4B build. Do not flash the Core zip. Native compilation and physical behavior are not established by host tests.

Seven new settings tests cover all categories, validated brightness, volume/timer, read-only rows, recovery, idle redraw, and the full-image workflow. Existing navigation tests were updated for the new hierarchy. The final focused run passed 72 tests with the actual RC1.5 package present, including image packaging tests. `scripts/render-settings-preview.py` replays actual Lua drawing commands in a mock SDL environment; previews use simulated clock/brightness and recorded battery voltage, not a hardware screenshot.
