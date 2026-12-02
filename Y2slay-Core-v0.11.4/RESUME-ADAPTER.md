> Historical v0.9.3 reference JSON protocol. For the actual native pilot in v0.9.7 see NATIVE-RESUME.md; the simulator remains host-only.

# Quick-resume adapter API v1 (developer pilot)

This package contains a controller and a host-only reference process. Neither
ReGBA nor Gambatte-DMS has been patched or built against this API yet. No poweroff
call is present, and stock OpenDingux pwswd remains responsible for system power.
Do not enable the pilot on a handheld using stock OPKs.

## Launch and ownership

The broker selects one of two fixed future executable paths:
`/usr/share/y2slay/emulators/regba-resume` for GBA or `gambatte-resume` for GB/GBC.
It requires `Y2slay/ENABLE-RESUME-PILOT.txt`. Arguments are absolute ROM path,
private IPC directory, and a random session ID. The peer must initially load the
ROM in a paused state, not execute game frames before the run command. It must
use the existing SDL1 software rendering route and preserve its native LCD
settings. The adapter hash must identify all code relevant to the state format;
if dynamic dependencies affect compatibility, future adapters must incorporate
them into the identity or be rebuilt when those dependencies change.

The controller writes `request.json` with `protocol:1`, `session`, numeric
increasing `id`, `op`, and any operation-specific fields. The peer reads it at
safe points and writes `ack.json` via a temporary file and atomic rename, with
matching protocol, session, id and op, plus Boolean `ok`. Reject on failure.
Acknowledge at most once. Do not acknowledge a command until it has completed.

| Command | Peer obligation |
|---|---|
| hello | ROM loaded, execution paused, protocol ready |
| run | Resume execution and normal audio/input |
| pause | Stop emulation at a frame boundary, silence audio |
| save | Flush native battery-backed RAM; write fresh state.tmp; close/fsync; acknowledge byte length, SHA-256, state format and ram_flushed=true |
| load | Verify format; deserialize restore.bin while paused; acknowledge only on successful restoration |
| quit | Flush pending ordinary saves, close device resources, acknowledge and exit 0 |
| abort | Release resources safely after error; do not alter the committed state; exit |

Save acknowledgment example: `{"protocol":1,"session":"...","id":4,"op":"save","ok":true,"bytes":12345,"sha256":"...","format":"regba-build-state-v1","ram_flushed":true}`. State is a regular file, 1 byte minimum and 32 MiB maximum. Manual slot filenames must never be used for this transaction. The controller commits a fresh state only after the explicit acknowledgement and byte/hash checks. It retains the previous generation. The adapter should keep a dedicated autosave file separate from its manual slots; save RAM flushing is independent of save-state serialization.

The adapter sends `event.json` atomically with session, increasing numeric id and op:
`standby` (request pause and timer), `wake` (cancel pending standby), `save-exit`
(explicit save and exit), or `exit` (normal return without a new state).
An adapter must serialize events (wait for corresponding command before posting
another). During pause it must continue polling input and IPC. No Power handling
should be enabled on the real handheld until the stock daemon conflict has been
resolved. A future adapter needs to restore brightness when leaving standby.

If the timer expires, the controller requests a save and a clean exit. It only
arms boot.json after both have succeeded. It never shuts down the console.
If the peer crashes or rejects a save, boot intent stays disarmed. On protocol
failure it attempts abort and waits for the peer to relinquish the display;
there is no destructive forced shutdown. A production peer must exit safely if
its parent dies or private IPC disappears, with a bounded recovery watchdog.

## Boot

The session wrapper calls `game-session.py boot ROOT` before starting the UI
only when boot.json exists. It consumes that intent before loading, checks
catalog membership, ROM digest, adapter digest and state digest, then launches
the peer and requests load. A failed load must not retry automatically. A
`SKIP-RESUME.txt` marker bypasses the intent. Stock recovery flags bypass the
whole shell. Last Played can load the matching committed pilot checkpoint; a
stock game launch disarms any prior pilot boot intent. The reference implementation
is single-session; it retains the latest checkpoint and one previous generation,
not an unlimited per-game history. No RTC dependency.

## Testing and remaining work

`python3 -m unittest discover -s tests -v` exercises the controller against
`tests/reference-adapter.py`, a process that serializes a synthetic counter, not
emulated hardware. Never copy this fixture to the target adapter paths. It is not
part of the rootfs overlay. Next: acquire pinned emulator sources, implement safe
point hooks using their real save/load success values, cross-compile and verify
on target with disposable saves, then integrate the power daemon and backlight.
Gambatte upstream documents autosave/autoload; ReGBA's ordinary quick-save hotkey
uses a manual slot. Neither is treated as a transactional acknowledgment.
Sources: https://github.com/bardeci/gambatte-dms/releases and
https://github.com/Nebuleon/ReGBA .
