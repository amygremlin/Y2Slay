# Y2slay Core v0.10.1 — Dream Library Edition

Cumulative experimental RG280V firmware source. Adds a fifth Games category (RPG), folder-based indexing, custom artwork, Last Played, a closing iris and an optional EasyRPG engine compatibility probe. See EASYRPG.md for exact installation, limitations and source references. The previous Game Boy, music, audiobooks and quick-resume feature sets are unchanged (README-v0.10.0.md).

Use core-build.yml with the source ZIP in your existing GitHub repository. No new SD flashing until the target build has succeeded. An optional EasyRPG audit failure does not block the Game Boy firmware. The actual legacy candidate is not available in the host environment and has not been run on the RG280V. No RPG automatic save, system-wide shortcuts, background playback, or forced shutdown. The project retains the stock power daemon.

Host regression tests: 84 passed (76 previous + eight RPG-specific). See HOST-TESTS.log. Preview uses simulated SDL rendering and placeholder game artwork.
