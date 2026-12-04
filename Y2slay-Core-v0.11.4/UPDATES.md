# Offline updates (experimental candidate)

Flash a complete candidate image to a spare card for the first installation.
The Core version number is 1.0.0; **this is an experimental candidate, not a
hardware-qualified stable release**. Settings → Maintenance shows the installed
version and opens Firmware updates / pet.

Copy a signed `.y2u` or a compatible Pokémon pet ZIP into `Y2slay/Updates` using
MTP. Open the update page, select the package, press A, then A again to confirm.
Restart normally after preparation completes. B cancels the confirmation;
Cancel prepared updates removes requests that have not been installed yet.
Keep the console charged and retain a separate stock-kernel rescue card.

Core packages are verified against the image's fixed public key, device, ABI,
version, file inventory and SHA-256 hashes. The installer extracts a new slot
without changing the current one, synchronizes it to storage and switches the
boot selection atomically. A trial needs a successful UI frame followed by at
least 15 seconds of a live UI loop. The following boot confirms that trial;
an unacknowledged trial restores the previous Core. Settings offers an explicit
rollback. Normal installation rejects the same version and downgrades against
the highest confirmed version. Recovery repair disables writable Core slots and
restores the independent launcher bundled in the read-only root filesystem.

These packages update Core applications only. Kernel, modules, bootloader,
bootstrap, trust key and system libraries require a separately verified full
card image. This preserves a recovery path independent of writable update slots.
Core updates do not replace ROMs, saves, books, music, preferences, backgrounds,
icons, pet code or pet progress. Pet code has its own installer below.

## Adding the newer pet after flashing

The image still embeds the pinned RC1.5 installation package. RC1.11 source
was unavailable during this implementation and is **not claimed as integrated**.
The offline installer accepts Core-compatible packages with `core-package.json`
(API 1, milestone 11 or newer, a newer numeric `pet_version`), or RC1.11 source
containing its v0.13.12 integration note. Do not overwrite live pet files by hand.
The runtime compatibility tests must pass before installation.

Pet ZIPs are owner-supplied code, not signed firmware. Only pet Lua, catalog,
runtime artwork, cries and starter assets are selected; archive launch scripts
are replaced with the fixed frontend. ZIP path/size/integrity checks run before
staging. At the next launcher startup, while the pet owner is stopped, a private
copy of the save is tested for loading, hatching, elapsed time, serialization and
reopening. Successful installation backs up code and PetData and swaps only the
code directory. Ordinary failures restore previous code and consume the failed
request. Power-loss journals recover incomplete directory swaps on startup.
`Pet-install-report.json` and `y2slay-pet.log` record the outcome.

A rejected package stays rejected; the old pet continues. Keep an external save
backup. Actual RC1.11 rendering and console behavior still require testing with
the genuine archive and physical device.

## Signing and validation

`scripts/package-update.py VERIFIED_EXTRACTED_ROOT OUTPUT.y2u --version 1.0.1
--channel test --key /PRIVATE/PATH/private.pem` produces a signed package and
checksum. Keep the RSA-3072 private key offline, outside source control and CI.
The console contains only `update-public.pem`. Losing the key means future Core
updates need a replacement full image/trust-key migration.

The 1.0.0 initial package records the candidate payload; same-version install
is intentionally refused on a 1.0.0 image. A separately labelled 1.0.1 test
package exercises the update flow without claiming a stable release.

Host tests cover real signatures, payload corruption, unsafe paths/links,
version protection, space failure, interrupted staging, mount-failure unwinding,
user-data preservation, trial confirmation and rollback. The actual Core Lua UI
is launched from a verified 1.0.1 slot under mocked SDL. Native MIPS/LibreSSL
signature tests run under QEMU. File projections model mounts in host tests;
physical boot, read-only bind mounts, sudden power loss and long-term stability
remain separate device acceptance gates.


1.0.2 candidate: put a compatible pet `.tar.gz`, `.tgz` or ZIP in
`Y2slay/Updates`. Open Settings → Maintenance → Firmware updates / pet,
select the archive and confirm. Restart normally; the device unpacks and
validates it before the pet owner starts, preserving progress and backups.
No Mac-side unpacking is needed. Tar links, devices, traversal, duplicate paths,
oversized metadata and payloads are rejected. Existing compatibility/lifecycle
checks apply; arbitrary unrelated tar archives are not pet installations.
MTP now retains excess USB data between containers and uses packet-sized
endpoint reads. Physical Mac multi-file testing is still required.
