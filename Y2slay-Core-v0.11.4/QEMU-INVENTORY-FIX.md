# v0.11.4k — QEMU CPU inventory exit fix

The GitHub v0.11.4j log prints QEMU 6.2.0 and supported CPU models, then stops with exit 1 before the explicit CPU marker. Under `set -euo pipefail`, the standalone informational `qemu-mipsel -cpu help` command causes an early exit. Handle exit 1 from this command only; unexpected other statuses remain fatal. Both actual MIPS probes, ABI checks, failure traces and the final packaging gate are unchanged. The previous illegal-instruction issue has not yet been retested. No console runtime changes, no SSH or USB changes, and no pet update required.

Tests: added mocked CPU inventory status 0, 1 and 127 cases. On the previous script the updated fixture reproduces the early exit (4 of 6 runner tests fail); after the fix all 11 focused ABI/runner tests pass. Bash syntax checked. Real QEMU/SDK execution and full regression suite not rerun locally for this build-only revision.

Upload Y2slay-Core-v0.11.4k.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4k.yml. Retain Y2slay-Pet-RC1.5-install.zip. Start a new v0.11.4k workflow run; do not rerun an older run. Send target-smoke.log or the build-report artifact if it fails. Do not install until target checks and checksums are reviewed.
