# Console controls and device update

This build addresses the uploaded console log and the latest requested controls.

## Emulators

Normal GB/GBC/GBA launches use the compiled native frontends, not stock OPK menus. R2 fast-forwards **while held**. Select+L2 loads the manual state, Select+R2 saves once per press, and Start+Select exits. Conflicting chords do nothing. There are no other in-game hotkeys, no cartridge launch animation and no emulator menu entry. Original stock OPKs remain accessible from independent recovery. States remain bound to ROM and emulator bytes, so changing a compiled emulator does not silently load incompatible old states; battery-backed game saves are preserved.

A bounded RGB565 software LCD effect uses separate GB, GBC and GBA profiles. GBA uses aspect-preserving scaling; GB/GBC retain their aspect ratio. Only the existing matching state result notification overlays gameplay. Target frame rate, appearance and the four physical chords require console acceptance.

## Power button and battery

Short press/release (<0.8 s) toggles the display off/on. Native emulation waits while the button-controlled display is off; background music can continue. Long holds and power+button combinations remain with the original pwswd daemon. The observer does not grab input. Lost input/restoration and expired service heartbeat have fail-safe paths. This is **awake screen-off idle, not kernel suspend**. No unqualified suspend or automatic CPU policy is enabled.

Settings → Clock & power → Power details gives real sensor information and an export. Charge percentage uses a capacity reading or valid same-unit charge/energy counters. Voltage alone stays voltage; the neutral V icon is not a fabricated percentage. If this kernel exposes only voltage, physical calibration/kernel work remains necessary before reporting an estimate. USB display tests record sysfs blank/restore, not proof that the panel physically switched off or a battery-life measurement.

## Artwork and appearance

Copy PNG, JPEG, BMP or TGA images using the same game name into `Y2slay/icons/GBA`, `icons/GB`, `icons/GBC`, or flat `icons`. Folder/extension case is ignored. Both `Game.png` and `Game.gba.png` are supported. Images alongside ROMs remain supported. Use USB Transfer's refresh after finishing copies. Icons convert automatically to the runtime thumbnail format; originals are not changed.

For a background, add `Y2slay/wallpaper.png` (or wallpaper.jpg, background.png, etc.). `Backgrounds/current.png` and `Wallpapers/current.jpg` also work. Conversion fills the 320×240 display with centered cropping and caches the result, with at most 16 generated background caches. Common formats are accepted up to 8 MiB and 4096 pixels per side / 4 megapixels. Unsupported or damaged images keep their originals and log an import failure. Dark mode is under Settings → Display (scroll to the last row); it preserves image colors while changing the interface surfaces and text.

## Music, audiobooks and Pokémon

L2 opens full music controls from launcher pages: playback, volume, previous/next track, timer, library and player. In an audiobook's player L2 opens its named bookmark/chapter/speed tools. Selecting a book now resumes directly. See AUDIOBOOKS.md. The observed ALSA mmap commit EPIPE is addressed with the pinned OpenAL Soft 1.21.1 non-mmap backend setting and moderate buffering, applied only to the audio worker. M4B failures show a reason and A can recreate playback at the current position. Actual M4B/speaker playback still needs retesting.

R2 opens Pokémon from launcher pages and overlays, including Watch Mode; it never opens the pet from an emulator. Unwarmed eggs now advance their durable simulation clock at a bounded minute cadence, with live age/cooldown display between commits. Manual-clock simulation advancement is tested, not just the clock label. Sprite bounds are precomputed from the pinned art at build time and used only after source hashes match; custom sprites retain fallback processing. PET_FIRST_FRAME logs record actual device entry time for later comparisons.

## USB console access

See USB-CONSOLE.md and the bundled host helpers. This is an opt-in ten-minute MTP session and an authenticated host-to-Cloud relay, not a console SSH server or arbitrary remote shell. Power, USB, audio output, MTP stability and long-session behavior still require physical evidence. The earlier hours-later launcher exit is not declared fixed by this update.
