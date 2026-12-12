# PlayStation candidate integration

Copy single-disc CHD, CUE/BIN, ISO, IMG or PBP games to `Y2slay/roms/PSX`.
Put each CUE and its referenced BIN tracks together in a game subfolder. The
library shows the CUE once and hides its tracks. Icons go in `icons/PSX` and
use the same game title as on the other systems. No Sony BIOS or games included.

Controls use the four face buttons and native L1/R1/L2/R2. R2 never fast-forwards.
Select+R2 saves once per press; Select+L2 loads; Start+Select exits. Chord buttons
are suppressed from the game while held. The emulator settings/file menus are
suppressed. Save/load/failure notices use the matching Y2slay artwork; a bounded
software LCD pass runs on the native 320x240 surface. Background music stops for
PlayStation so it has sole ownership of the audio device.

Optional owner-supplied `BIOS/PSX/scph1001.bin` must be a regular 512 KiB file.
Without it the emulator uses HLE; some games need the real BIOS. HLE is not a
compatibility guarantee. This profile is digital, without analog sticks. In-game
disc swapping is not implemented; multi-disc PBP starts disc 1. Separate discs
in the same subfolder share memory cards and can be selected from the launcher.
Games demanding an in-game swap may not be completable yet.

Two native memory cards live under `saves/PSX/<game bank>/.pcsx4all/memcards`.
Each subfolder shares a bank; flat game files have individual banks. Back up
these cards along with saves. Manual quick states live in `QuickStates`, separate
from GB/GBA checkpoints, with integrity and binary/BIOS/disc identity checks.
Changing a game, engine or BIOS changes its state identity; cards are retained.
Selecting PSX disarms an older GB/GBA automatic boot-resume intent.

The tracked engine is PCSX4All, upstream commit recorded in
`emulators/pcsx4all/UPSTREAM.json`, with its pinned libchdr sources and licenses.
CI builds those actual sources with the pinned OpenDingux SDK. The MIPS recompiler
uses an explicitly executable, aligned, bounded cache within the same MIPS jump
region as native code. No frequency, voltage or suspend changes are made.

Validation includes stock-rootfs ABI audit, actual MIPS guest execution through EXE and CUE/ISO boot for 60
VBlanks each, checked RAM restoration through the production state envelope and
native shoulder/chord checks. The original generated guest contains no game or
BIOS assets. Rendered launcher evidence is in `previews/playstation`; native
notification evidence is captured by the target test. These tests do not prove
physical frame rate, audio quality, commercial-game compatibility or SD saves.
Use a spare card for physical testing; the separate stock-kernel rescue remains.
