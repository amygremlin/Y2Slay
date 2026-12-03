# Battery indication: Adam/SimpleMenu method

At the owner's request, Y2slay uses the same available hardware readings as
Adam's SimpleMenu OD-beta battery indicator:

- `/sys/class/power_supply/jz-battery/voltage_now`
- `voltage_min_design` and `voltage_max_design` on that battery
- `/sys/class/power_supply/usb-charger/online` for external power

SimpleMenu converts the current voltage's position between the design limits
into coarse battery levels. Y2slay independently implements that arithmetic,
normalizes it to 0–100 and explicitly displays an estimated value, e.g. `~74%`.
This is a relative-voltage estimate, not a fuel-gauge measurement, calibrated
runtime prediction or hours remaining. No guessed voltage limits are shipped.

Genuine capacity or charge/energy counters take priority. Missing, malformed,
wrong-unit or implausible voltage limits keep the honest voltage display. Valid
estimates are clamped to 0–100. The existing 15-second shell telemetry service
smooths changes and suppresses one-point flicker without adding an interpreter
or background service; near-low readings update promptly. Changing battery or
external-power state resets smoothing. The UI shows a plus sign on external
power; USB online does not prove that a full battery is actively charging.
Unknown USB/charge status remains unknown. Developer Link reports retain real
sensor values and now include design limits and USB online status.

Voltage changes with emulator load, temperature, charging and battery age. This
method inherits those limitations from Adam and can appear fuller while plugged
in. It does not replace a controlled discharge calibration if more accurate
remaining capacity is needed. No power, charge, CPU or battery hardware settings
are modified.

Reference: Adam image commit `d7ed9be06431f25406638052c014a4b6c1131eb3`,
`upgrade_1.4.2/build_upgrade.sh` references SimpleMenu OD-BETA 10.3.
SimpleMenu source commit `57833c1310c70d6c50ebac1807bd9e9226c80634`,
`simplemenu/src/logic/system_logic_od.c`, `getBatteryLevel()`.
Source/provenance is recorded in `handoff/evidence/adam-battery-method.json`.
Upstream SimpleMenu's code license is GPLv3; its code/artwork were not copied.

Tests exercise design-range normalization, endpoint clamping, malformed sensors,
real-capacity priority, USB connected/disconnected/unknown, noise smoothing,
low-end response and the actual estimated UI label. These are fixtures, not
physical tests. Normal-use, charging, low-battery behavior and target accuracy
still need physical-console acceptance.
