# Y2slay Core integration handoff — Pet M11 / v0.11.0

Target: RG280V, JZ4770 MIPS, OpenDingux, Lua/LuaJIT, SDL 1.2 software rendering, effective 320×240. This is a firmware integration baseline, not a finished native port. Continue gameplay development separately. Do not fork the care engine or alter its balance in Core.

## Inputs
- `Y2slay-Pet-M11.zip` (complete cumulative source and assets).
- `Y2slay-Pet-Integration-v0.11.md` and earlier versioned integration specs included in the ZIP. v0.11 is additive; actual source is authoritative for implemented API.
- `pet/journey.lua` (single authoritative simulation), `pet/store.lua` (desktop save codec and store), `pet/ui.lua` (UI commands), `ui_host.lua` and `desktop_ui.py` (desktop reference only).
- `art/cries/<national species ID>.ogg` (species cries). Resolve symbolic `pokemon.<ID>` into that local asset; do not use arbitrary paths from requests.

## Integration order
1. Boot one headless Lua owner from Core. Resolve project module and asset paths independently of working directory. Verify LuaJIT compatibility on actual hardware. Do not run desktop_ui.py as a second save writer.
2. Supply an authenticated local transport or in-process serialized adapter. Proposed protocol: newline-delimited JSON over Unix socket, protocol version 1, request ID, method, params; max 64 KiB, bounded input, explicit error responses. Existing desktop line protocol is not this production API. Implement status, snapshot, action, events, clock sync and flush methods. Use stable operation IDs on retry; retained deduplication window is 128 operations.
3. Own persistent storage outside the replaceable firmware image. Use the existing Y2PET1 codec (`store.pack`/`store.unpack`); add same-filesystem temporary writes, validation, file and directory fsync, atomic rename and last-known-good backup. Never create a new save silently when an existing one is invalid. Keep backup and explicit recovery flow. Do not downgrade M11 saves.
4. Supply validated UTC and monotonic time. Treat the RTC as unverified until tested across cold boot, reboot, standby and power loss. Invalid or backward clocks and jumps over seven days must not be counted as neglect or silently split into trusted jumps. Surface a clock warning and require explicit confirmation before `confirm_clock` (which discards uncertain elapsed time and cancels timed sessions). Set timezone separately via `set_timezone`; advance under old offset before changes. Fixed offset only; historical DST reconstruction not implemented.
5. Schedule headless ticks using `status.next_due_utc`; idle by blocking until IPC or due deadline. Current living-pet schedule generally wakes at minute boundaries. Process due work before UI/status responses and mutations. On resume, catch up only validated elapsed time; suppress historical cries. On shutdown, advance and commit before Core powers down. True power-off cannot run the pet; deep sleep cries require proven wake-alarm support. Do not simulate extra elapsed time using both monotonic and RTC.
6. Map R2 in Core to show/hide the pet frontend, preserving the previous application's state. Port `pet.ui` draw commands and input mapping to SDL 1.2 software rendering. Render only when visible, cap frames, lazy-load sprites. No OpenGL dependency. Keep one simulation writer even with UI open. Foreground timing sessions need explicit lifecycle/cancellation handling; do not resume stale desktop sessions after a crash.
7. Wire attention audio and Home indicator. Core owns mixer, volume, temporary music ducking, audio arbitration during emulation and standby. Decode OGG with a proven local audio path. Do not launch an independent audio process assuming it can share an exclusive device. R2 or opening a notification must not clear a need. Only successful care resolves it.

## Actual M11 Lua interface
```
local J = require('pet.journey')
local S = require('pet.store')
-- one state owner; trusted derived by Core, not from client
candidate = J.tick(state, utc, trusted)
new, err, revision, duplicate, elapsed_candidate = J.action(state, action_id, operation_id, args, utc, trusted)
view = J.snapshot(state)
status = J.status(state)
events, err = J.events(state, after_seq)
```
Commit candidate before publishing state/events or acknowledging success. On rejected actions, commit a returned fifth candidate (elapsed progression) as well. Duplicate operations return prior revision and do not reapply action. For scheduler use `status.next_due_utc`; nil means no currently scheduled work. `status` includes active ID, stage, needs, active calls, clock validity, revision, personality, daycare and expedition flags. Use snapshot active species ID for hatched companions only; egg identities are hidden. `J.events` retains 128 entries and returns `RESYNC_REQUIRED` for stale cursors; resync current status and cursor, not replay history. Do not expose debug admission or accelerated time to production clients.

## Attention audio policy
Live `attention.started`, `attention.reminder`, `attention.resumed`: match call_id to current outstanding call and valid clock; check deadline, active pet identity and freshness. Suggested initial freshness window: 15 seconds, matching desktop host. Deduplicate by event seq, coalesce multiple simultaneous calls, and use a current status indicator for missed/historical calls. Never play an expired, resolved, dead or frozen pet's cry. Optional affection is nonpunitive and can be visual-only. Core can offer an independent notification-volume setting; restore music volume after playback or error. Calls start at need thresholds, repeat at +5/+10 minutes, expire +15 minutes and cause one care mistake, with 30-minute cooldown. Frozen pets preserve remaining timers; no alerts from them. Acknowledge that actual audio mixing, R2 interception and suspend wake support are not implemented by M11.

## Hardware acceptance gate
- Boot with trusted RTC, then deliberately invalid/rolled-back time; confirm no false aging or death.
- Close the UI, force a hunger threshold in an isolated test save, verify live initial cry, both reminders and exactly one mistake at expiry. Opening R2 alone must not clear the call.
- Repeat with music playing and GBA emulator active; verify volume restoration and no sound-device conflicts or lost emulator state.
- Check screen-off idle vs deep suspend separately; confirm supported wake behavior or document resume-only notifications.
- Freeze one companion with pending attention, wait, reactivate; verify remaining timer and no frozen alerts.
- Test offline expedition/daycare completion, persistent result, death and no duplicate rewards.
- Inject failures during save write/rename; verify recoverable old/new save, no silent reset. Update firmware without erasing save or backup.
- Measure headless idle CPU/RAM/battery and foreground SDL frame time on RG280V. No measured targets yet; record results before tuning.

## Known gaps and decisions
M11 is a desktop-tested simulation/UI baseline, not a flashable firmware image. No production IPC, native SDL frontend, RTC/monotonic validator, fsync-backed persistence, shared audio or suspend wake tests yet. Source code uses caller-provided time and standard Lua desktop store. The suggested transport, notification freshness/ducking and scheduler implementation are integration proposals. Core chooses actual hardware adapters after tests; keep versioned API changes coordinated with pet development. Do not block M12 campaign development on completing every hardware feature. 
