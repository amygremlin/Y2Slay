# 1.0.1 candidate: MTP transfer integrity

The reported corruption is a release blocker. Do not overwrite the only good
copy of games, saves, books or media while qualifying this candidate.

The stock uMTP Responder 1.6.2 receive handler was reproduced reporting success
(0x2001) for a declared 65,537-byte upload after writing only **2 bytes** when
the first USB read was short. It used USB read size to decide completion and
ignored disk-write errors. This proves a receiver defect; it does not prove
that every reported device corruption had that cause.

The tracked, pinned 1.6.2 responder now:

- Assembles complete command/metadata headers across fragmented reads and
  validates object-info lengths before parsing filenames or sizes.
- Receives the declared byte count across arbitrary short reads; retries EINTR.
- Handles partial disk writes and rejects EOF, disk-full, cancellation, size and
  synchronization failures without returning success.
- Stages whole-object data beside the destination, fsyncs it, atomically renames
  it and fsyncs the parent before acknowledgment. Failed whole uploads preserve
  a previous destination. Object-info reservation no longer truncates existing
  files. Temporary upload files do not have playable media extensions.
- Retries outgoing USB short writes/interrupted writes and propagates outgoing
  failures instead of pretending the full download completed.
- Keeps stock gadget identity, FunctionFS endpoints/service and the existing
  no-inotify workaround for macOS event-endpoint stalls.

The exact modified source and GPL license are tracked in `vendor/umtprd` with
upstream commit/provenance. The native responder is built with the pinned SDK,
ABI-checked, installed as `/usr/sbin/umtprd` and compared after packed-rootfs
readback. No source ZIP overwrites it.

Automated tests execute the real receive handler with fragmented USB input,
partial writes/EINTR, early EOF, disk-full, cancel and fsync faults; compare
byte hashes; and check preservation/temporary-file cleanup. A genuine
692,060,167-byte generated binary transfer is hash-verified on the host. Native
MIPS/QEMU tests execute receiver fault cases and outgoing USB write tests.
These are transport simulations, not a Mac/physical-console qualification.

## Installation and physical verification

This fix replaces the system MTP daemon, outside the existing Core-only updater.
Install the new **complete SD image on a spare card**. A Core `.y2u` alone
cannot replace the old daemon. Preserve the previous working/rescue card.

On the Mac, retain the original files. Transfer a disposable file with OpenMTP,
then copy it back under a different name and compare both with:

    shasum -a 256 original-file returned-copy

Repeat for a small image/game, a large book and a batch. Check OpenMTP reports
success; compare actual sizes/hashes, not filenames or thumbnails. Finish all
transfers before using the firmware's library refresh, disconnecting or powering
off. Reconnect after a reported transfer error. A USB interruption/power loss
can leave an explicitly temporary `.y2slay-mtp-*` file; it is not a completed
upload. SD-card/filesystem faults remain a separate possibility and should not
be declared fixed without physical evidence.

If the hashes differ on this candidate, retain the good originals and retrieve
console diagnostics. We still need to establish the precise Mac/OpenMTP failure
mode; no physical transfer success is claimed by these automated tests.


1.0.2 candidate: put a compatible pet `.tar.gz`, `.tgz` or ZIP in
`Y2slay/Updates`. Open Settings → Maintenance → Firmware updates / pet,
select the archive and confirm. Restart normally; the device unpacks and
validates it before the pet owner starts, preserving progress and backups.
No Mac-side unpacking is needed. Tar links, devices, traversal, duplicate paths,
oversized metadata and payloads are rejected. Existing compatibility/lifecycle
checks apply; arbitrary unrelated tar archives are not pet installations.
MTP now retains excess USB data between containers and uses packet-sized
endpoint reads. Physical Mac multi-file testing is still required.
