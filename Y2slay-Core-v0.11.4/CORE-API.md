# Core service contract (v0.9, versioned)

## Implemented now
- `/run/y2slay/status` (atomic rename, key=value UTF-8, schema=1). Read-only to consumers; published by a single unprivileged status daemon.
- `uptime` (seconds, monotonic boot-relative), `clock_epoch` (Unix seconds), `clock_plausible` (0/1 heuristic, NOT proof of accurate time), `battery_percent` (0–100 or unknown), `battery_status` and `brightness` (sysfs raw values or unknown). Poll interval 15 s. Missing fields should be handled as unknown. No writes to hardware.
- Shell entrypoint: `/media/data/local/home/Y2slay/launch.sh`. Core invokes it as od via sh. Recovery flag: `/media/data/local/home/Y2slay/RECOVERY.txt`.

## Planned boundary, not implemented
- One authoritative Tama engine, with timestamp-based catch-up and durable atomic saves. No separate UI copy advancing the pet. Clock must be independently verified, not merely plausible.
- Tama emits stable IDs and deadlines for attention events. Core will schedule audio and notifications, avoid duplicate delivery, report delivery/acknowledgement, and duck music when appropriate. Tama records care mistakes. No notification command may execute arbitrary shell content.
- Core mediates sleep, wake, display, shutdown, and emulator session management; pet never writes sysfs or calls poweroff. Deep sleep timed wake capability must be physically verified. Fully powered off cannot emit sound without a supported wake mechanism.
- Save/resume protocol: emulator must acknowledge a successfully created save state before Core commits resume metadata or powers off. Preserve manual saves. Do not infer success from process exit alone.
- Retain existing OpenDingux pwswd until ownership of power events is validated; do not install a competing power listener.

## v0.8: Pocket display service (experimental, implemented in source)
- `/run/y2slay/power/` is a private, volatile od-owned directory. `heartbeat` contains integer monotonic uptime from `/proc/uptime`, refreshed once per second. Freshness threshold for the shell is four seconds. `request` is atomically renamed by the single active shell: `lock TOKEN UPTIME` where TOKEN is a decimal identifier and UPTIME integer seconds; refresh every two seconds. Remove the request to wake. Requests older than eight seconds, malformed or from the future are refused/released. No wall-clock dependency.
- `state` contains `locked TOKEN ok`, `awake TOKEN REASON` or `error TOKEN REASON`. Only a matching token acknowledges the request. `saved` is the previous nonzero brightness, written before blanking. The service preserves an external nonzero brightness change instead of forcing the screen dark again. This is an unprivileged display lease, not a privileged general command interface.
- The shell stops rendering and filters its own button events while a lease is active; hold Start 1.2 seconds to release. Select/Home exits. Stock OpenDingux pwswd is unchanged. Global input interception, emulator pauses, poweroff, and deep-suspend wake timers remain unimplemented. The service never writes `/sys/power/state`.
- No additional Tama behavior in this release. Future care service may run in screen-off mode, request audio through a notification broker, and query system status, but must not manipulate display/power leases directly. Actual power and audio coexistence must be verified on hardware.

## v0.9: Game handoff (implemented in source)
- The private per-shell `Y2SLAY_IPC/games` file contains one validated relative `.gba` path per line. The broker scans `Y2slay/roms/GBA` recursively; excludes symlinks, control characters and non-GBA files. ZIP support is not enabled. `launch` is an atomic one-line request containing a catalog entry. Exit code 42 plus a valid request is the only handoff trigger. The UI releases SDL and its audio worker before invoking the broker. A fresh shell starts after the runner returns, without automatic music playback or automatic retry.
- `/usr/share/y2slay/game-session.py` runs as `od`, uses Python 3, validates the selection again, rejects duplicate ROM stems within the catalog to reduce save collisions, and invokes the fixed installed ReGBA OPK with `default.gcw0.desktop` metadata and one absolute ROM argument (no shell interpolation).
- `Y2slay/last-game.txt` records the most recent validated launch selection, not a verified played game or save state. It is atomically written before the emulator invocation. `game-result.txt` records a human-readable result; native runner exit status may not reflect emulator success. The home tile launches the same ROM if present, or opens the library if no valid history exists. Existing `~/.gpsp` files are never written by the broker. ReGBA itself maintains its normal manual saves and states.
- Diagnostic report includes `GAME_REQUEST`, `GAME_LAUNCH`, `GAME_RESULT`, `GAME_BROKER_EXIT`. Full hardware validation is required, including normal return and actual in-game save persistence.

## Proposed emulator quick-resume handshake (not implemented)
The next stage requires an emulator-side safe-point adapter, preferably a native patch to a verified compatible ReGBA source revision or a different verified GBA backend. Core must not emulate keypresses blindly, overwrite slot #1, stop a process during a save, or treat an exit code as a save acknowledgment.
1. Core owns the game session and requests pause at a frame boundary. The emulator returns an explicit paused acknowledgment with a unique session and request ID. A second Power press cancels standby only after the emulator acknowledges resume.
2. Use a dedicated automatic slot outside manual state files. On expiry of the standby timer, request a save to a temporary file. The emulator flushes in-game save RAM and writes the state; check serialization success, file size and digest, fsync and atomically commit. Keep previous committed generation intact.
3. Only a matching successful acknowledgment permits Core to commit a resume record including ROM content digest, emulator build/state format version, state digest and generation. No save acknowledgment, no automatic poweroff. Cancel on timeout or show a visible error. Never force shutdown from this protocol.
4. Boot checks the ROM/emulator/state identities; resumes only a compatible committed record, with a recovery bypass. Clear a one-shot resume request before attempting load; fail safely to the shell if load is rejected. Do not delete the last good state or overwrite manual saves. A successful load needs an explicit emulator acknowledgment.
5. Keep stock power daemon until the replacement input and shutdown path are tested; standby/deep sleep, timed wake, global R2 and background Tama calls remain future work. No fake resume marker is generated by v0.9.

## v0.9.1 Game Boy extension
Catalog extends to `roms/GB/*.gb` and `roms/GBC/*.gbc`, recursively. GBA remains unchanged. The broker chooses fixed ReGBA or Gambatte-DMS OPK paths by validated extension and invokes the GCW0 metadata. GB/GBC share a save basename namespace. The shell offers All, GB, GBC and GBA tabs. LCD profiles seed only absent Gambatte default config; user defaults/per-game settings are not replaced except explicit safe marker on the unchanged generated grid config. No automatic shutdown or save acknowledgments added.

## v0.9.2 shared libraries
- Game broker and power service contracts are unchanged. The shell creates `icons/GB`, `icons/GBC`, `icons/GBA`, `Playlists` inside the user media root. Game icons are PNG/JPEG files matching relative ROM stems.
- The audio worker publishes an atomic private `metadata` TSV: numeric track index, title, artist, album, album artist, track number, embedded-art flag. `thumb game INDEX` and `thumb music INDEX` are bounded requests against the private session catalogs; responses in `thumbs/` are exactly 48x48 RGBA bytes or an empty file for absent art. This is shell-private, not a public Tama API.

## v0.9.3 resume pilot (implemented controller, no real emulator adapter)
- `quickresume.py` is invoked by the game broker only if `ENABLE-RESUME-PILOT.txt` exists and a fixed, installed executable adapter is available. Stock emulators cannot acknowledge these requests. No automatic poweroff or hardware writes.
- Private per-session JSON IPC, version 1; see RESUME-ADAPTER.md for complete message contract. The adapter alone owns the emulation safe point. A matching positive save acknowledgment with byte count, SHA-256, format and flushed save RAM is required for commit. No positive acknowledgment means no boot intent.
- `Y2slay/QuickResume/` holds unique state generations, `committed.json`, `previous.json` and one-shot `boot.json`. Boot attempts validate identities and consume the intent before loading. `SKIP-RESUME.txt` bypasses the next boot attempt (leave the marker in place to continue bypassing). Manual states are not modified.
- A 60-second standby timer is implemented at the protocol level; no deep sleep or game-side screen blanking yet. Current adapter abort contract relies on a responsive peer or its own channel-loss timeout. The controller does not kill a peer in the middle of saving.

## Music session v1 (0.9.4)
The audio worker owns `Y2slay/music-session.txt`: five newline-separated fields `Y2M1`, indexed relative MP3 path, position seconds, volume 0..1, last playing/paused flag. Restore is always paused. The UI can send `timer SECONDS` (0 cancels, up to 7200); IPC status has an optional sixth line containing seconds remaining. On expiry the worker pauses and checkpoints, without requesting shutdown. No game-resume intent is created.

## v0.9.5 manual emulator pilot
ENABLE-EMULATOR-PILOT.txt opts into separate native binaries under /usr/share/y2slay/emulators/pilot. The broker supplies absolute Y2SLAY_MANUAL_STATE, Y2SLAY_ART and Y2SLAY_CONSOLE. These are manual quick states, NOT the automatic resume IPC API. Native state payloads are wrapped in a CRC32 envelope and committed by atomic rename. No automatic shutdown or global Power interception is enabled. See README.md.

## v0.9.6 cartridge artwork
See CARTRIDGE-ASSETS.md. The broker now forwards Y2SLAY_MUTE_ANIMATION from MUTE-CARTRIDGE-ANIMATION.txt; the existing skip marker is unchanged. The emulator pilots use 20 indexed BMP frames and a temporary optional SDL audio callback. No power or resume protocol changes.

## v0.9.7 native resume integration
- Native binaries are the exact identity being hashed; marker selects native protocol gate before first game frame and at subsequent frame/input boundaries. See NATIVE-RESUME.md.
- Native acknowledgements use private line-based messages with CRC/length; broker checks and converts to existing transaction record with SHA-256.
- Dedicated manual and automatic states remain separate; checked battery writes, scoped screen-off lease, one-shot boot restore. No physical Power arbitration, kernel suspend or poweroff.

## v0.10.1 RPG projects
The catalog contains directory entries under `roms/RPG/` with two RPG_RT database files; the existing line protocol stays intact. These entries never enter the native ROM state controller. An optional audited EasyRPG executable is installed at `/usr/share/y2slay/emulators/easyrpg/easyrpg-player`. RPG launch uses argv `--project-path` with project cwd and exclusive audio. The previous GB/GBC/GBA state namespaces are unchanged.

## Collection polish (v0.10.2)

`game-collection.tsv` is launcher-owned, relative to Y2slay. The indexed game path is the stable identity; the file stores order, favourite flag and display alias only. Existing broker, emulator and artwork indices are unchanged. Quick settings uses existing worker volume/timer commands and the existing pocket service. Direct positive brightness changes are launcher-only, bounded and verified by readback; no root escalation or shutdown is introduced.

## M4B (v0.10.3)

The audio-worker command `chapter -1` / `chapter 1` seeks in a single M4B using Nero chapter markers, or 30-second fallback. Status lines 7 and 8 optionally contain a sanitized playback error and current chapter title. Legacy six-line readers remain compatible. The optional decoder path is `/usr/share/y2slay/media/ffmpeg`; missing binary does not affect MP3. M4B bookmarks key on the full indexed path, rather than the top-level MP3 chapter folder. Original M4B files are read-only. 

## v0.10.4 audiobook listening controls

Audio worker accepts `speed 1` and `speed -1` (book-only rate steps) and `timer chapter` (arm end-of-current-chapter, book-only). `timer 0` cancels it. Status lines 9 and 10 contain applied rate and `chapter` or blank, respectively; existing first eight lines retain their format. Speed preferences use the atomic `audiobook-speed.txt` file; bookmarks use media timeline seconds rather than wall-clock listening duration. Pitch changes with rate. No poweroff command is added.

## Comfort and UI sound (v0.10.5)
`ui_sound KIND GAIN` is a private worker command. KIND is move, accept or back; GAIN is exactly 0.16 or 0.045. Cached generated static sources are independent of the media source. Errors are logged and do not stop media. `interface-sounds.txt` stores on/off. Comfort is launcher-local: snapshots motion and positive brightness, dims with readback and restores on normal exit where possible. No new public API, hardware privilege, game settings, automatic timer or shutdown.

## v0.10.6 pet handoff
See PET-INTEGRATION.md. The actual Pokémon project remains the authority; the Core starts only an explicitly installed adapter, with exclusive display/audio handoff and separate lock. No background service or attention API is active yet. The old Tama save is untouched by default.

### v0.11.1 manual clock and watch
`clock_set {token, utc, confirm:true}` is a local authenticated active-UI-only explicit rebase. UI frames include `clock_valid`, `clock_utc`, `saved_utc`. `clock.txt` is ephemeral effective UTC and /proc/uptime sample (manual mode only), `heartbeat.txt` and `audio-heartbeat.txt` use uptime, not wall time. No authoritative state is accepted from frontend. Core watch uses the existing screen-off lease; no kernel suspend. See WATCH-MODE.md.

### v0.11.2 efficiency and home-only companion
- Only Home can open the Pokémon UI; Home-origin Watch is a Home submode and may wake straight to care. No in-game or music-library foreground pet access. The old native `pet` event is ignored and the peer does not emit it. Existing saves/checkpoints are not removed.
- Private media command `display_idle on|off` pauses metadata and thumbnail work, not playback, timers, bookmarks, or cry checks. Worker requests 250ms sleep when idle and 50ms when streaming, decoding pending audio, playing cries or doing foreground indexing.
- `.launcher-code-version` records completion of generation of all embedded modules. Missing/nonregular code or `RESEED-LAUNCHER.txt` triggers regeneration; not a save file. Normal recovery remains independent of this cache.
- No change to M11 gameplay/codec/IPC or RTC safety.

## v0.11.3: Disposable session index and lean watchdog
`game-session.py session-index ROOT IPC_DIR` publishes `games`, `tracks`, `playlists` into the newly created private IPC directory before the worker or launcher starts. No fsync for these regenerable lists; game launch revalidates paths and persistent save fsync is unchanged. On scan failure shell clears all three lists. Existing `index` command remains supported. Watchdog cadence/lease unchanged, read operations use shell builtins; empty pet attention records skip clock reads. No public API or pet package changes.

## v0.11.4 optional diagnostics
`BENCHMARK.txt` in Y2slay root starts a bounded read-only sampler at session startup. See BENCHMARK.md. No pet or emulator API changes.
