# Y2slay Core v0.11.1 — Pokémon Watch Edition

Cumulative experimental RG280V firmware source update, not a flashable image. Reuse the same Y2slay-Pet-M11-install.zip. Upload both ZIPs and matching workflow to GitHub; review target build before installing. See INSTALL.txt and HANDOFF.md. No changes to M11 gameplay or save codec.

New: screen-off Pokémon Watch (X then Y, R2 wake to care, hold START to wake normally), service/audio heartbeat guards, manual UTC companion clock using elapsed time when the RTC is unverified, native on-device clock editor (Y on clock warning), optional one-shot MTP clock file, shared effective clock for cry freshness and launcher display, and read-only clock/suspend hardware report.

42 focused host tests passed, including seven new Watch tests; see HOST-TESTS-WATCH.log. Hardware power behavior and battery life unverified. True deep suspend, alarm wake, automatic shutdown and offline RTC trust remain disabled. The manual clock is not retained across service restart or full poweroff; unknown elapsed time is discarded only with explicit confirmation. Existing media, save, recovery, and pet-update paths are retained. See WATCH-MODE.md for controls and limitations. README-v0.11.0.md records the prior integration milestone.
