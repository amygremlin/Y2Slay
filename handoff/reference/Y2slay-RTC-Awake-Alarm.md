# Y2slay v0.12.10 · Awake Alarm

Cumulative source update. The default firmware behavior, stock kernel, launcher, CPU settings, USB, required M4B, emulator and pet simulation remain unchanged. No SSH, background daemon, automatic suspension, automatic alarm or RTC trust change. This is not a compiled flashable image.

## Why this milestone
The RG280V hardware report exposes `jz4740-rtc`, an empty wakealarm and enabled wake capability, but the date was 1970. First complete the real RTC initialization and cold-boot retention tests in RTC-FOUNDATION.md. A sysfs alarm timestamp alone does not prove an interrupt, and an awake interrupt does not prove suspend wake. Linux RTC character-device reads report interrupt flags and count in an unsigned long (native ABI). See https://man7.org/linux/man-pages/man4/rtc.4.html and the Linux RTC interface source. The new test checks both RTC_AF and RTC_IRQF with a nonzero count, matching clock and monotonic timing, and a confirmed empty alarm afterward.

## Build and run (only when ready for hardware testing)
Use the matching workflow with the existing original experimental base ZIP and RC1.5 install ZIP. Review the build report before flashing or using the matching rootfs pair. Back up all saves first. Use a disposable test save, or disable the pet by temporarily removing the ENABLE-POKEMON-PET.txt marker. Leave PetData untouched. Do not create RTC-VERIFIED.txt. Complete RTC setup and at least one controlled cold-boot comparison using live Developer Link reports before preparing the alarm request. Keep the device attended and powered on; do not combine with a setup request or recovery mode. If no clock retention, stop here and retain awake Watch Mode.

From the extracted source on the Mac, after collecting `rtc-before.json` and `rtc-after.json` as in RTC-FOUNDATION.md:

```
python3 tools/rtc-check.py prepare-alarm rtc-before.json rtc-after.json TEST-RTC-ALARM-ONCE.txt --confirmed-power-off
```

Copy the generated file into Y2slay via OpenMTP, disconnect, and boot normally. The request is a fixed `TEST-AWAKE-ALARM` line, not a shell command. No privileged Developer Link actions are added. The existing root status startup checks for this marker; only on the diagnostic boot does it launch the immutable helper. The helper requires the RG280V device tree and RTC driver, plausible aligned RTC/system clocks, a separate boot without RTC setup, no active alarm, accessible RTC character device, no recovery, and no enabled/trusted pet. It consumes the valid marker durably before touching the alarm. Malformed/refused markers may remain; remove them manually to prevent repeated checks. The Mac tool validates supplied retention evidence, but the fixed marker itself is not proof of retention. Do not create it by hand to bypass the procedure.

The helper opens `/dev/rtc0` nonblocking, rejects a queued event, schedules an alarm eight seconds ahead, verifies the sysfs readback, then waits up to a nominal 14 seconds for a matching event. It never writes power state or changes either clock. Cleanup attempts to clear its own alarm and checks it is empty; an unexpected different alarm is left alone and reported as failure. Kernel I/O stalls, abrupt power loss, SIGKILL, external concurrent alarm writers and failed cleanup cannot be fully covered. If cleanup is unverified, do not attempt suspend; retrieve the report and remove any remaining request. No alarm is installed on ordinary boots. This diagnostic can delay that one boot by the test duration; no decorative delays or persistent polling are added.

After Home appears, collect the report via Developer Link (close OpenMTP first):

```
python3 tools/y2dev.py power --output rtc-alarm.json
python3 tools/rtc-check.py inspect-alarm rtc-alarm.json
```

Alternatively copy `Y2slay/Power-clock-report.txt` and the boot report via OpenMTP. Both expose the result. A passing awake-alarm result is not an automatic trust decision; restore the pet marker only after reviewing cleanup and leave its existing manual clock safeguards enabled. A real suspend test needs separate supervision, verified retention and interrupt evidence, save/audio recovery, a reliable physical wake path, and a rollback plan.

## Validation
68 focused tests passed with actual RC1.5 runtime, including 14 new alarm/host evidence tests. Initial focused invocation named a nonexistent test module (`test_m4b_required`); corrected to `test_m4b_build`, no runtime change for that correction. Tests use simulated RTC I/O and verify valid/stale/missing/early events, interruption, existing alarm, changed ownership, failed cleanup, marker validation, retention gate and report identity. Real hardware alarm behavior, timing, clock retention and native compilation remain unverified. Shell syntax and workflow YAML checked locally.

Final cumulative run: all 291 host tests passed with RC1.5, no skips, in 52.692 seconds. See HOST-TESTS-RTC-ALARM-FULL.log. This does not verify the physical RTC.
