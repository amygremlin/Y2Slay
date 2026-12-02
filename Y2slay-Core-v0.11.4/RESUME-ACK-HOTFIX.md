# v0.11.4i — GitHub resume acknowledgement hotfix

GitHub v0.11.4h host tests: 177 passed, 1 error, 0 skipped (178 total). Native compilation did not run. The failing test was `test_obsolete_game_pet_handoff_cannot_open_or_write_checkpoint`: `Adapter exited before quit acknowledgement`. The native peer writes its acknowledgement atomically before exit. The controller can read a stale acknowledgement, then observe the peer exit before its next read.

Fix: `quickresume.py` performs one final matching acknowledgement read after observing process exit during quit/abort. Session, sequence, operation, protocol and success checks remain mandatory. The exit code checks for normal quit and committed save are unchanged. Non-terminal unexpected exit, missing/stale/wrong-session/wrong-operation acknowledgements and explicit rejection still fail. No timeouts are extended, no retries of commands, no change to save format or native binaries, no disabled tests. No launcher reseed, SSH, USB or power policy changes. RC1.5 package unchanged.

Upload `Y2slay-Core-v0.11.4i.zip` to repository root, retain `Y2slay-Pet-RC1.5-install.zip`, and replace `.github/workflows/core.yml` with `Y2slay-core-build-v0.11.4i.yml`. Commit and push. Run **Y2slay Core v0.11.4i target build** with defaults. Send the `Y2slay-v0.11.4i-build-report` artifact even if unsuccessful. Do not install until the target build and checksums are reviewed. The inner source folder remains `Y2slay-Core-v0.11.4`.

Compiler warning about the temporary filename is separate from the reported error and is not the cause of this stopped build. The new revision has not been cross-compiled or physically verified.

Host verification: 182 tests passed, zero failures or skips, 51.286 seconds using the actual RC1.5 install archive. Four new deterministic tests cover native and reference acknowledgement handling; running those against the old source reproduces the race. See HOST-TESTS-RESUME-ACK.log and HOST-TESTS-RESUME-ACK-BASELINE.log.
