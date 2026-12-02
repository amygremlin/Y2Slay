# Y2slay 0.12.9 · RTC Foundation

This is a cumulative source release, not a newly compiled flashable image. Use the matching GitHub workflow, retaining the original experimental base ZIP and RC1.5 install ZIP. The stock kernel remains unchanged; the existing emulator, required M4B and image verification gates remain mandatory. The launcher code is intentionally byte-identical to v0.12.8 (including its version marker and migration behavior), so it need not be reseeded. No SSH, new daemon, CPU tuning or sleep-policy change.

## Hardware evidence
The RG280V report identifies `jz4740-rtc 10003000.rtc`, an epoch of 76730 (1970), an empty wakealarm, and enabled RTC device wakeup. `/dev/rtc0` is root-owned mode 0600. `/sys/power/state` advertises freeze and mem, and `/sys/power/mem_sleep` advertises s2idle and deep. This establishes capability, not battery-backed retention or working wake. See HARDWARE-EVIDENCE.md.

## One-shot UTC initialization
This deliberately separate, explicitly activated engineering procedure requires the freshly built 0.12.9 rootfs and a backed-up, disposable pet save or no enabled pet. Do not try it during normal play or on a cherished save. Normal boots do not launch the new Python helper. There is no privileged command mailbox or change to device permissions. The existing root startup script checks for a file called `SET-RTC-ONCE.txt`, after filesystem/device setup and before the status service and pet owner. It invokes only the immutable helper with isolated Python. The file is bounded and parsed as a single UTC timestamp, never shell code. Directory traversal, symbolic links, nonregular files and hardlinks are refused; the valid request is unlinked and directory-fsynced before any clock change. The helper refuses recovery, existing RTC-VERIFIED markers, unexpected hardware, a plausible or unreadable clock, an existing/unreadable alarm, or unavailable RTC access/BusyBox hwclock. Remove a malformed/refused marker manually before a later reboot; a valid consumed request must be generated again if preflight or initialization fails. No automatic replay of consumed requests; rejected markers that remain on disk will be checked again on subsequent boots until removed.

Use the Mac's correctly synchronized time. In the extracted Core source folder, Codex can run:

```
python3 tools/rtc-check.py prepare SET-RTC-ONCE.txt --boot-delay 60
```

The file contains `SET-RTC YYYY-MM-DDTHH:MM:SSZ` (UTC, not local time). Copy it using OpenMTP into the console's Y2slay folder, disconnect, then do a normal shutdown and boot close to the requested UTC time. The 60-second lead time is adjustable, not a delay imposed by the firmware. Do not reuse an old request or leave it for another day. This is approximate initialization, not synchronization to the second. It refuses to reset a plausible clock; further clock correction is not supported by this tool. Do not create RTC-VERIFIED.txt. Normal pet clock confirmation remains necessary; the display clock behavior and fixed PetTimezone offset remain as before.

On request only: validate the actual device tree, driver, char device and applet; set Linux UTC using `clock_settime`; use fixed BusyBox `hwclock -w -u -f /dev/rtc0`; read back both clocks. On failure attempt to restore the original wall clock plus elapsed monotonic time. RTC hardware may have been partially written, rollback can fail, and power loss/hard kill cannot be covered. Result is root-owned runtime JSON, included in the existing exported Power-clock-report and Developer Link power/snapshot reports. A successful initialization does NOT establish retention. If the installed BusyBox lacks hwclock or the target Python API is unavailable, the tool refuses/fails without granting additional privileges. CI now inventories the stock applet read-only under XBurst QEMU; this is not an RTC device test.

## Controlled retention verification (Mac + Developer Link)
Build the existing USB client according to DEVELOPER-LINK.md. Close OpenMTP before using the client. On the console activate Settings > Developer Link. On the Mac run (or let Codex run):

```
python3 tools/y2dev.py power --output rtc-before.json
```

Close Developer Link. Shut down normally and leave the console completely powered off for at least 60 seconds (preferably several minutes), then boot normally. Do not create another setup request. Reopen Developer Link and capture:

```
python3 tools/y2dev.py power --output rtc-after.json
python3 tools/rtc-check.py compare rtc-before.json rtc-after.json --confirmed-power-off
```

Each report includes the live RTC epoch, wall epoch, boot ID, uptime, driver, hctosys, wake capability, setup result if present and Mac-side capture-time bounds. A comparison requires distinct boot IDs, a confirmed off interval, no second setup, both clocks aligned and near the independent Mac clock, and elapsed RTC time consistent with the capture interval. It is an evidence check, not a trust mechanism, and cannot independently prove actual power-off. Repeat with longer intervals and verify reboot, standby and power-loss behavior before considering persistent pet trust. Export logs and preserve the test saves; no real save should rely on unverified RTC. If Developer Link is unavailable use the existing Power-clock-report from both boots and record actual times separately. No new background polling or alarm programming.

## Next gate
Successful target build and actual clock initialization first, then cold-boot retention, then a separate supervised RTC alarm test while awake. Only after reliable alarm behavior and save/audio recovery are demonstrated should any real suspend test be considered. Screen-off Watch remains awake; no automatic suspend, wakealarm writes or changes to Pokémon simulation, saves, attention expiry, USB or audio. True sleep must remain gated.

## Host validation
277 cumulative host tests passed with the actual RC1.5 package. After the final comparison-result label and build packaging/inventory changes, 55 focused tests passed, including RTC, Developer Link, pet, boot, image packaging and M4B build checks. Shell syntax and workflow YAML parsed locally. Hardware writes and RTC retention are simulated; no new native build or actual RTC read/write trial performed.
