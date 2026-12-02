# v0.11.4b — USB / no SSH setup

No new network service, USB gadget, daemon or background loop. Stock MTP is retained unchanged. The exact stock SSH host-key init script is replaced by a no-op, including if an old opt-in marker exists. Stock binaries/configuration and existing keys are retained; this is not a claim that every upstream network listener has been disabled. Use MTP mode, not USB networking. The build report inventories stock USB/MTP and SSH-related files (`usb-stock.log`) and the patched inventory in `rootfs.log`. Neither proves USB enumeration or transfer on hardware.

## USB acceptance
1. Boot to Home, connect a known data-capable USB cable directly to the Mac. Open OpenMTP (close competing MTP clients). If the console doesn't appear, use Select/Home to enter stock GMenu2X; check the stock USB Mode setting and choose MTP, not Ethernet. The actual setting name/menu and port must be confirmed on this build. Try reconnecting after selecting it. No SSH setup required.
2. Copy a disposable text file into Y2slay, copy it back, and compare SHA-256 on the Mac. Then test a small MP3 and an audiobook. Finish all transfers before entering a game or pet. Restart the launcher/console to refresh the library; live import is not guaranteed.
3. If transfer fails, collect the GitHub `usb-stock.log`, `rootfs.log`, Mac System Information > USB listing and OpenMTP error. Note whether it works in stock recovery and whether it enumerates at all. Do not format or expose the mounted ext4 block device as mass storage.

## Codex workflow
Keep the extracted Core source on the Mac and open it in Codex. OpenMTP allows manual file copies (not a mounted filesystem or terminal); copy diagnostics back to the workspace. Editable launcher files can be backed up and changed via MTP while in recovery, and the launcher can be restarted. Do not edit active pet/game save files or overwrite live audio. Preserve custom launch.sh backups and use RESEED-LAUNCHER.txt only intentionally; generated Lua modules can be overwritten on reseed. Changes to immutable /usr, /etc and system executables require the usual matched rootfs rebuild and replacement. No direct on-console shell or remote command execution is included.

Native build and physical USB acceptance remain pending; no claim of a USB fix or improved boot duration yet. No launcher version change, save change or new power policy.
