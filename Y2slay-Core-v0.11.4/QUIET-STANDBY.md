# v0.12.7 — Quiet Standby

## Scope
An awake screen-off efficiency and lease-safety pass, building on v0.12.6. No kernel, CPU governor, frequency, voltage, RTC, alarm, suspend, shutdown, battery driver or hardware policy writes are added. No new service. The power daemon, pet owner, pet runtime, audio worker, emulators, artwork and M4B requirements are unchanged. Watch remains Home-only, R2 returns into care, START held for 1.2 seconds returns to Home. No claim of true sleep or alarm wake.

## Implementation
- Stable locked Watch: SDL delay 250 ms instead of 150 ms (nominal 4 vs 6.67 event-loop checks per second, 40% fewer). Ordinary Pocket and pending lock keep 150 ms. While START is held, use 50 ms delays to track the hold and release more promptly. The initial button event may wait up to one nominal poll interval; actual scheduler delays may be longer. No drawing or catalog refresh while locked.
- Locked Watch power acknowledgement checks at a nominal 750 ms instead of 500 ms. Ordinary Pocket keeps 500 ms. The 2-second lease renewal threshold, 8-second daemon expiry, 4-second power heartbeat limit, 15-second audio heartbeat and 45-second pet heartbeat limits are unchanged. Renewals occur on the next eligible loop/check; no hard real-time guarantee. Pet/audio health checked at renewal before extending the lease. A lost or malformed locked acknowledgement releases the lease; the existing independent daemon restores backlight. No new privileged operations.
- Sample /proc/uptime once per validation/renewal path; reuse that monotonic time for service heartbeat, pet readiness and lease timestamp. Refuse entry if the uptime read fails. Preserve atomic request replacement, existing restoration and recovery fallback.
- Seed version 0.12.7, recognize raw and rootfs-patched v0.12.5/0.12.6 launcher hashes (v0.12.6 intentionally used the v0.12.5 launcher).

## Evidence
42 focused host tests passed including eight new tests: Watch cadence and R2, START hold cadence, ordinary Pocket, lost token, malformed acknowledgement, stale audio/power heartbeat, migration. Tests execute the embedded Lua with a simulated SDL service; existing Watch simulation tests use the supplied RC1.5 runtime. Shell syntax checks passed. Full cumulative run stopped at the timeout during test_failed_save_preserves_prior (older resume suite), with no failure reported before that point. See both logs. No native build or physical battery/wake latency measurements.

## Hardware acceptance
No extra flash is necessary solely to provide the existing Power-clock-report.txt. After compiling the next cumulative image, first verify audible attention calls with an expendable pet, R2 wake and START hold, ordinary Pocket and MP3/M4B playback, and normal brightness restoration. Do not leave an unverified device unattended. Use BENCHMARK.md to compare screen-off Watch recordings against the prior firmware under the same charge range, brightness, audio, and workload. A nominal reduction in loop wakeups is not a battery-life measurement. Restore prior firmware if wake or audio is unreliable. No true suspend or automatic shutdown until actual RTC and wake hardware evidence supports it.
