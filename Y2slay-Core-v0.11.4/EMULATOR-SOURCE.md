# Source provenance

Supplied archives, SHA-256:

faa50ebf5557f9398a8b65f93a6f58e644fba73a8c9955228ad62b70058e4a60  gambatte-dms-master.zip
9bd37fb991064c2a976bba26fd893dbd983fa3d2b821b97e6fd1433abf4d5d0f  regba-master.zip

Gambatte-DMS identifies itself as an r572-based handheld emulator; ReGBA source includes OpenDingux GCW0 Makefile, input code and a bundled open replacement BIOS (see uploaded README). These are the supplied master archives, not verified release tags or exact copies of the previous stock binary builds. Source notices retained. Changes are in the corresponding source trees. Both sources carry GPL notices; preserve source and license notices if distributing binaries. The source ZIP is sufficient for our changes, but review original third-party license notices before public distribution.

Native hooks:
- Gambatte: gambatte_sdl/src/gambatte_sdl.cpp, sdlblitter.cpp, libgambatte/src/statesaver.cpp; use explicit-path GB::saveState / GB::loadState instead of slot APIs.
- ReGBA: source/opendingux/od-input.c, draw.c, main.c, source/memory.c; explicit path wrappers around native save/load implementation, fix load filename failure return status, check write close errors on GCW0.
- Shared helpers in emulators/shared, copied into each frontend. Host test uses the same code.
- Core broker chooses pilots only with the explicit marker; default is unchanged.
