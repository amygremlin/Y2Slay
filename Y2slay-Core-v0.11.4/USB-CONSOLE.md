# On-demand USB access for Codex

The Cloud computer cannot see a cable connected to your Mac. The host helper relays fixed Developer Link requests over your existing authenticated Codex Cloud SSH connection. No SSH server, network gadget or arbitrary command handler is added to the console.

1. On the console, open Settings → Maintenance → Developer Link and press A. B keeps it active while returning to the launcher; Y or Home on that page closes it. The session also ends with the launcher or after ten minutes/twelve requests. A U indicator on Home identifies an active session.
2. Close OpenMTP on the Mac so only one MTP client owns the device. Download/unzip USB-CONSOLE-HOST.zip. Install its build prerequisites once: `brew install libmtp pkgconf`, then run `sh build-y2dev.sh` inside the extracted folder. Python 3 is required. A local smoke request is `python3 y2dev.py self-test --output first-console-check.json` (use a new output filename each time).
3. With the Codex CLI available and logged in, start the relay using current Cloud connection details supplied in chat:

   `python3 usb-cloud-bridge.py --user CLOUD_USER --environment ENVIRONMENT_ID`

   Check the current Cloud SSH host fingerprint before accepting it. The helper uses `codex tcp-tunnel` and normal SSH host-key checking; it does not ask for or store GitHub tokens or passwords. Keep this terminal open. Cloud identity/fingerprint may change after a runtime replacement; do not guess them or disable checking.
4. Codex can then run `python3 tools/console-link.py power --output /tmp/console-power.json` from the Core directory. No repeated manual log exchange is needed while the link is connected. Ctrl+C stops the Mac relay. Normal OpenMTP transfers resume after closing the helper. Restart the console session explicitly when it expires.

Allowed actions: snapshot, system, USB, power, logs, self-test, media-test, display-test and screenshot. Requests contain no paths, scripts or command strings; identities and session tokens are checked. Media-test decodes only the currently selected M4B for half a second with a timeout; it does not prove the audio output works. Display-test briefly blanks/restores an awake display through the existing bounded lease, refuses an active lease and does not suspend. Screenshot returns reduced actual framebuffer RGB565 readback where supported. Reports can contain media filenames and screenshots of the current screen. Save only reports needed for debugging; do not commit personal media/log contents.

The relay listens on a same-user Unix socket in the Cloud workspace, not a public HTTP port. Console tests run as the existing unprivileged user. The Mac must remain physically connected, and this setup does not establish access until its helper is running. No hardware verification is claimed merely because the relay's mock protocol tests pass.
