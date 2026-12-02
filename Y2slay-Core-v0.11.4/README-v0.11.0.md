# Y2slay Core v0.11.0 — Pokémon Companion Edition

Experimental RG280V source update. This is not a flashable image. The cumulative Core includes M11 runtime integration; the original pet code/assets are distributed separately as Y2slay-Pet-M11-install.zip. Upload both archives and matching workflow to GitHub before attempting installation. See INSTALL.txt, PET-INTEGRATION.md, HANDOFF.md and the supplied M11 specification. The previous README is retained as README-v0.10.6.md.

One headless Journey owner, private local IPC, original UI commands rendered through SDL 1.2, validated clock, durable Y2PET1 persistence, separate game checkpoint handoff, home status and attention cries in the existing media worker. Compatible future pet updates do not require a firmware rebuild. All gameplay modules remain unchanged.

Ten new host integration tests pass; see HOST-TESTS-M11.log. Full target build and real handheld acceptance are pending; the real M11 simulation tests are not hardware tests. In-game R2 requires opt-in native resume and handoff markers. Concurrent audio needs hardware verification; historical calls are suppressed. No automatic shutdown. RTC trust must not be enabled without physical verification. Stock recovery and prior legacy pet saves are preserved.
