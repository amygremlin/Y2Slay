# v0.12.6 CPU readiness addendum

See CPU-READINESS.md. Existing opt-in runs now include CPU policy inventory and advisory `cpu-advice.json`. These are read-only, not applied settings. Use current release workflow rather than old build filenames below.

# v0.11.4 — measured efficiency gate

This release adds opt-in diagnostic recording, not new power policy. The launcher, native emulator sources, M11 simulation and power/clock safeguards are unchanged. The launcher deliberately retains its v0.11.3 code marker to avoid reseeding the same modules. No kernel, governor, LCD-controller, audio-device, suspend or shutdown writes are introduced.

## 1. Build first
Upload `Y2slay-Core-v0.11.4.zip`, the existing `Y2slay-Pet-M11-install.zip`, and the matching YAML workflow in `.github/workflows/core.yml` to the existing GitHub repository. Run **Y2slay Core v0.11.4 target build** with default inputs. Send the build-report artifact, even if unsuccessful. Do not replace rootfs until the build report and matched rootfs checksums have been checked. Follow INSTALL.txt and back up the original pair and persistent saves. No full SD reflash is required for an accepted build on the matching original firmware.

## 2. Boot measurements (recorder OFF)
Do not create BENCHMARK.txt yet. Boot normally, then time power-on to responsive Home with a phone stopwatch or video. Copy these files from Home via OpenMTP immediately after boot and before starting a game or exiting the launcher:
- Y2slay-boot-report.txt
- Y2slay-diagnostic.txt
- y2slay-session.log
- Y2slay/Power-clock-report.txt

Keep first boot separate from three subsequent boots; save each set into a different Mac folder. Same SD, same library and battery/charging conditions. The first successful SDL flip is kernel uptime, not power-on or proof of responsiveness. `scripts/analyze-boot.py BOOT_LOG SHELL_LOG` extracts per-service duration, seed/catalog time, cache hit and first successful flip. The user need not run this script: send the logs. Some stock services may start asynchronously; service script duration is not total downstream work.

## 3. Optional power/load recorder
Using OpenMTP copy a plain text file named `BENCHMARK.txt` into `Y2slay/` containing exactly a label and number of minutes, e.g. `watch 60`. Reboot to activate. Accepted labels: `home`, `watch`, `pocket-mp3`, `pocket-m4b`, `gba`, `gb`, `gbc`, `rpg`, `mixed`. Duration 5–240 minutes. The label describes the intended test; it does NOT automatically detect the activity. Enter the named mode promptly after reboot and note the actual start/end time. Exclude setup/wake intervals from comparisons. In Watch Mode confirm the manual clock and use a disposable test save, not your cherished pet; do not leave an unverified device unattended. Verify battery, sound and wake first. Stop before low battery and use normal shutdown. Do not intentionally discharge to zero. Disconnect charger/MTP during the measurement. Keep volume, brightness, media, ambient conditions and battery starting range comparable. For gaming use ordinary in-game saves before experiments. No automatic suspend or poweroff is enabled.

The recorder samples once per minute, max 241 samples per run, including an initial sample, and creates a new `Y2slay/Benchmarks/<label>-<unique-id>/` with `info.json`, `samples.csv`, and `finished.json`. Copy the entire folder after completion. Deleting BENCHMARK.txt prevents future starts and stops an active recording at its next check (up to approximately one minute while awake). Leaving it present starts another bounded run at a new launcher session. Exiting to recovery invalidates a private session control directory, so recording stops at its next check without delaying exit; owner process exit is also detected. Normal sessions with no marker launch no recorder or profiling loop. Raw benchmark files are disposable diagnostic output; no fsync is done for these samples, and unexpected shutdown can leave an incomplete final sample. Persistent saves use their existing separate policies.

Suggested order, after basic hardware checks: 5–10 min Home pilot to check sensor availability; 60 min Watch; 60 min screen-off MP3; 30–60 min GBA with same game; optional M4B and GB/GBC. Battery duration cannot be predicted from CPU busy or instantaneous current alone. If telemetry is unavailable, use controlled timed discharge with a known-good battery indicator or external measurement, not guessed units. Never use charging input power alone as a direct battery discharge measurement. `info.json` lists governor/frequency and idle/suspend capabilities when available. The CSV records kernel uptime, aggregate CPU jiffies and interval busy percentage, interrupt/context-switch counters, memory, frequency/governor, raw battery capacity/current/voltage/charge/energy/temp/status, backlight and lease status. Missing sensors are blank rather than zero. CPU busy is a share of accounted ticks, not power draw or suspend duty cycle. No game/media titles or pet save contents are collected.

## 4. Tuning after measurements
First use the exact build report and real logs. If catalog or seed work dominates, optimise that. If a service dominates, audit its dependencies and defer only if safe. If supported CPU governors/frequencies are present, test conservative per-mode settings with rollback and frame/audio/attention acceptance before enabling anything by default. Validate true suspend/wake alarms separately; watch mode remains awake. Keep stock recovery, MTP, save durability, audio alerts and safe manual clock fallback. No claim of measured boot or battery gain in this release.

## Test results
Seven new benchmark tests passed. Initial 51-test focused run passed the other 50 test methods but one background-audio fixture failed both subcases: it mistakenly logged the combined catalog command as a launch. Fixed fixture only (not runtime launcher), all three background-audio tests then passed on rerun. Final benchmark/core rerun passed all 11. See HOST-TESTS-BENCHMARK.log including the initial failures. Full cumulative suite, MIPS build, and hardware data pending.
