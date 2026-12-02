# Y2slay Core v0.11.3 — Lean Core Edition

Cumulative experimental RG280V firmware source, not a flashable image. Use the existing unchanged Y2slay-Pet-M11-install.zip with the matching GitHub workflow. Read EFFICIENCY.md, WATCH-MODE.md and HANDOFF.md.

This release continues v0.11.2's Home-only Pokémon access and feature freeze. No changes to emulator sources, M11 gameplay, save formats, RTC trust, stock power daemon or kernel. The same Watch Mode and save/load shortcuts remain. No forced CPU clocks, automatic shutdown or true deep suspend.

Changes: one Python session catalog invocation replaces the prior find/sort pipelines and separate game index call. Audiobooks are scanned once. Private disposable indices use atomic rename without fsync; persistent save transactions are unchanged. Media scanning excludes symlinks, nonregular files and unsafe filenames. Library is scanned fresh at each new IPC session; no persistent stale index. Power watchdog uses shell builtins for reads rather than command substitutions, and skips duplicate same-second heartbeat writes. Status daemon avoids cat subprocesses for sysfs reads. Pet audio reads the clock anchor/uptime only if an attention event is pending; heartbeat and attention cadence unchanged.

Host results: 56 distinct focused tests passed (4 new, 52 regression; 59 total executions due to repeated tests). See HOST-TESTS-LEAN.log. Actual boot latency, current draw, audio device sharing, MIPS compilation and full cumulative suite remain unverified. Do not infer a battery-life percentage from process/read reductions. Next gate: run matching GitHub build, then benchmark safely on physical RG280V before frequency or service tuning.
