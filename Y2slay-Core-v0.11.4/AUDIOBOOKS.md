# Audiobook controls

Put an M4B in `Audiobooks/`, or put a multi-file MP3 book in its own folder under `Audiobooks/`. Existing automatic resume positions continue to work.

- **Music → Resume:** books already started, most recently listened first. A resumes directly. Finished books remain under Books and leave Resume after the end is reached.
- **Books:** shows saved progress. An M4B shows percentage of the book. A multi-file book shows part number and percentage of that part; unknown durations are not guessed.
- **Player:** A/Start pauses or plays; Left/Right seeks 30 seconds; Up/Down adjusts speed. L/R moves between M4B chapters or MP3 parts. Y toggles the end-of-chapter timer. X keeps its Pocket Mode function.
- **L2 in the audiobook player:** opens Audiobook Tools. Up/Down selects a row; A chooses; Left/Right adjusts speed or sleep timer. B returns. Start still pauses/plays.
- **Named bookmarks:** Add named bookmark opens an editor. Left/Right chooses one of 24 character positions, Up/Down changes its character, A saves and B cancels. The position is sampled when saving; pause first to label a precise point. Saved bookmarks supports A to jump, X to rename and Y followed by A to confirm deletion. A jump preserves whether playback was paused, including jumps across MP3 parts.
- **Chapters / parts:** choose a named M4B chapter or a file in a multi-part MP3 book, then A to jump. Chapter availability depends on the M4B's embedded chapter table. Missing chapters are not invented.
- **Speed:** 0.5×, 0.75×, 1×, 1.25×, 1.5×, 1.75×, 2× and 2.5×, applied only to audiobooks. This uses the existing playback-rate control and changes voice pitch; it is not pitch-preserving time stretching. Unsupported rates retain the current rate and show a message.
- **Sleep:** Off, 5/10/15/30/45/60/90/120 minutes, or end of chapter/part. This pauses playback and saves the position; it does not suspend or shut down the console. Timed pauses count real elapsed playback-session time, rather than scaled book position.
- **Quick jumps:** rewind 10 seconds, or jump forward/back one minute. The tools header shows remaining listening time for the current file at the applied rate.

Back up the entire Y2slay folder before flashing. Existing resume data lives in `audiobook-bookmarks.tsv`; new reading progress and named bookmarks use separate `audiobook-progress.tsv` and `audiobook-marks.tsv` files. The audio worker owns writes, checks completed writes before atomic replacement and refuses to replace malformed new data. Failed writes are reported; no claim of power-loss durability is made. New files each support up to 512 records and a 1 MiB read limit; existing legacy resume files are not converted or capped by these additions.

Screenshots in `previews/audiobooks/` are rendered from the real embedded Lua using a mock SDL draw capture, not photographed from an RG280V. Console controls, long playback and Mac transfers still need physical acceptance. The earlier hours-later interface exit remains under investigation; this feature update retains session-exit reporting without claiming to fix that crash.
