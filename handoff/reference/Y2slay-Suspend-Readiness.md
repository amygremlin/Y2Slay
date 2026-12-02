# Y2slay v0.12.11 · Suspend Readiness

Cumulative source release, following v0.12.10 Awake Alarm. This is a read-only engineering milestone, not an active suspend implementation. The new code has no sysfs write, sleep trigger, alarm write, activation marker, privileged USB request, boot hook or new service. Existing explicit RTC setup and awake alarm procedures remain unchanged. No automatic power policy, CPU scaling, pet RTC trust, SSH or gameplay changes. Normal Watch Mode stays awake with its display off.

## Why
The supplied hardware report advertised `freeze mem`, `s2idle [deep]`, and an enabled RTC wake capability, but the clock was in 1970. The actual RTC retention and awake IRQ trials have not yet been performed. A successful RTC IRQ while awake does not demonstrate wake from suspend. Linux defines `freeze` as suspend-to-idle; the first eventual physical experiment should use that mode, not `mem` (the device defaults to deep). Kernel docs: https://docs.kernel.org/admin-guide/pm/sleep-states.html . The stock watchdog must also be considered: a hardware watchdog can reset the system if its driver does not handle suspend correctly.

## Implementation
Developer Link's existing `power` and `snapshot` responses now include `suspend_probe` (schema 1): board and boot ID, advertised states and PM test setting, watchdog device names/state/timeout, bounded wake-source inventory, suspend success/failure counters and last-failure fields, last wake IRQ if available, and closely paired CLOCK_MONOTONIC/CLOCK_BOOTTIME readings. Missing values are null. It checks the presence of `wakeup_count` but intentionally never reads it (a read may wait for pending events). Access flags refer to the current unprivileged session user. No privilege escalation or debugfs mount is attempted. A missing driver attribute is not evidence of absence, especially for watchdog and wake-source capabilities. The rootfs builder reads back the installed module to ensure inclusion.

The new host tool `tools/suspend-check.py` provides two read-only commands. `readiness` first validates the previous cold-boot retention and awake IRQ reports using the existing RTC evidence tool. It rejects missing interfaces, reported active/unknown watchdogs, non-default PM test state, missing timing/counters or missing wake inventory. A good result is `candidate-for-engineering-review`, NOT authorization. Physical wake/reset recovery and stock watchdog/daemon behavior need independent review. Reports can be stale or manually altered; the checker does not authenticate a device or create an execution token. An active watchdog is a blocker for the proposed trial, not a suggestion to disable it.

After building and installing this release, follow RTC-FOUNDATION.md and RTC-AWAKE-ALARM.md first, with the companion disabled and backups made, before any future sleep experiment. Capture the alarm report with Developer Link:

```
python3 tools/y2dev.py power --output rtc-alarm.json
python3 tools/suspend-check.py readiness rtc-before.json rtc-after.json rtc-alarm.json --confirmed-power-off
```

Use `--confirmed-power-off` only for the actual controlled power-off specified in RTC-FOUNDATION.md. The new `suspend_probe` field must be present in the alarm report. No additional hardware action is performed. Close OpenMTP before using the Mac transport. Send reports for review, even if the checker refuses. Do not attempt manual sysfs writes, disable the watchdog or enable RTC-VERIFIED.txt to bypass a blocker.

`compare` is intended for future controlled before/after captures of a separately supervised suspend trial, not an instruction to initiate one now:

```
python3 tools/suspend-check.py compare suspend-before.json suspend-after.json
```

It requires the same boot ID, ordered host capture windows, sensible monotonic/boottime pairs, exactly one new successful suspend counter and no new failures to report `one-suspend-observed`. It estimates suspended time from the change in BOOTTIME minus MONOTONIC, with a sampling uncertainty interval. A reboot, early return, missing counters, ambiguous sequence or inconsistent clock data cannot pass. This observation cannot establish which sleep state was used or whether the RTC was the wake source. The wake IRQ is included as an investigation hint only. It never grants pet RTC trust or authorizes deep sleep.

## Remaining hardware gate
Collect verified retention and awake IRQ evidence plus this inventory. Review watchdog behavior, recovery options, battery condition, USB disconnect, and safe isolation of active pet/media sessions before implementing the first supervised freeze trial. Later execution must consume its request durably before programming an alarm, refuse concurrent owners and use the kernel wakeup-count handshake, record an attempt before suspension, validate resume on the same boot, clean up its own alarm, and avoid automatic retries. No one-shot suspend runner is shipped in this revision. The stock recovery path and known-working kernel remain intact. Normal startup is unchanged.

## Verification
71 focused host tests passed with the actual RC1.5 package, including 11 new suspend inventory/evidence tests. The initial run without the package skipped two companion checks; the final run loaded RC1.5 and had no skips. Native compilation and all physical sleep/RTC tests are pending. This is source, not a newly compiled flashable image.
