# Y2slay Core v0.11.2 — Efficient Core Edition

Cumulative experimental RG280V firmware source, not a flashable image. Reuse the unchanged Y2slay-Pet-M11-install.zip. Build through matching GitHub workflow before installing. Read EFFICIENCY.md, WATCH-MODE.md and HANDOFF.md.

New policy: Pokémon UI opens only from Home (R2) or Home-origin Watch wake (R2); close returns Home. R2 is not an app-switch shortcut during games, libraries, music, or audiobooks. The old native pet checkpoint/relaunch path is removed at controller and native gate; any former opt-in marker is ignored. Old PetGameResume files are not touched. Background M11 owner, cries, manual clock, pet update API, Select+R2 save and Select+L2 load are retained. Simultaneous physical audio remains unverified.

Efficiency: reuse 11 generated Lua modules on matching Core release, regenerate when missing or explicitly requested, background boot diagnostic report, seed/index timing markers, idle media loop 250ms vs 50ms, pause artwork/index work while screen is off or while persistent worker is outside launcher, deduplicate unchanged media/session writes, throttle idle cry-file checks and locked power-service reads, hide pet shortcut hints outside Home. Stock kernel, power daemon, charging and clock-trust rules unchanged. No forced CPU frequency, true suspend, or auto poweroff. No measured battery life/boot gain until physical verification.

47 focused host tests passed (44 regression tests including replacement negative native pet test, plus 3 new efficiency tests); see HOST-TESTS-EFFICIENCY.log. Final target build and full cumulative suite remain pending. Exact emulator build identity changes on rebuilding; old quick states may not load, but files remain. Preserve ordinary in-game saves and backups.
