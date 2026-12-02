# Y2slay Core v0.10.4 — Listening Edition

Cumulative experimental RG280V source update. Adds audiobook playback-rate controls and an end-of-chapter sleep timer to the existing MP3/M4B worker and player. See README-v0.10.3.md for M4B backend and build details.

## Listening controls

Open Now Playing with L2. For audiobooks only, Up/Down adjusts the playback rate in steps of 0.75x, 1x, 1.25x, 1.5x, 1.75x and 2x. The selected rate is stored separately in `audiobook-speed.txt`; music remains at 1x. This uses the existing LOVE audio Source:setPitch API (including the queued M4B source), so pitch changes with speed. Pitch-preserving time stretching is not implemented. The rate is global for audiobooks, not per book. On an unsupported backend, the previous speed is retained or the default is used; a diagnostic is logged.

Press Y in the audiobook player to arm/cancel the chapter timer. It replaces any active minute timer. For M4B with recognized Nero chapter markers, the worker pauses at the next marker and seeks back to its original timeline position if polling overshoots. Without recognized markers the end of the file is the boundary. For an MP3 chapter folder, the next chapter is prepared paused and bookmarked at its beginning. At the end of a book, playback stops. Manual seeking, chapter skipping, switching tracks, or setting a minute timer cancels the chapter timer. A chapter timer is session-only and does not persist across a cold boot. It remains active while the background audio worker is running. No automatic poweroff is enabled. Polling and queued audio mean actual stopping may overshoot briefly; exact sample-level boundaries are not guaranteed. Music controls and fixed-minute timers remain available.

## Verification

Seven new tests passed (worker state and mocked audio, UI commands, M4B pitch preservation across seek). A regression run completed 78 tests without failures before timing out in the existing `test_failed_save_preserves_prior` resume test; a separate run of RPG, shell and target-checker tests passed all 14 tests. Full combined suite not completed. See HOST-TESTS.log and HOST-TESTS-TAIL.log. The MIPS build, actual LOVE output, rate quality, CPU/battery performance and hardware behavior remain unverified. No changes to emulator binaries, power daemon or decoder build configuration.

Use the supplied ZIP and workflow on GitHub. Do not install until the target build and compatibility report have been checked.
