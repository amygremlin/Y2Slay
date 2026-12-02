# v0.11.4g — Satin Feedback

Presentation-only follow-up to Silk Motion v0.11.4f. Keeps four Home tiles, all existing USB paths, recovery, independent M11, saves, emulator code and power policy. No SSH setup or new boot daemon.

## Changes
- Original synthesized interface chirps, 40 ms navigation and 70 ms confirm/back, smooth attack/release and a small frequency sweep. Existing three cached sounds, existing .16 and .045 Comfort gains, existing 90 ms command throttle. Only one UI voice plays at a time; media and pet alerts remain independent. No new audio assets required on the device.
- 110 ms eased visual feedback for confirmation on Home and physical A/B/L2/R2 hints in ordinary pages, plus player transport buttons. Press feedback is cosmetic, not action acknowledgement; modal button routing, game launch and pet ownership unchanged. No new input queuing or launch delays.
- Valid newly changed 80x80 RGB artwork fades in over the existing record placeholder over 180 ms. Title is always matched to current path; no previous cover presented as current art. Existing palette interpolation remains. Initial valid artwork and identical artwork bytes skip the extra fade. At most one 19,200-byte previous raw fingerprint is retained; no additional full-screen buffers or decode per frame. SDL 1.2 per-surface alpha on the existing RGB24 surface, with opaque fallback if setup fails. Native 320x240 path; existing placeholder fallback at other scaling unchanged.
- After a game broker returns, the launcher receives a one-shot flag for a 180 ms opening pearl iris; both background-media and fresh-worker paths supported. No reveal at normal boot, after USB refresh or on ordinary application initialization. Immediate input cancels the return-only reveal and is processed normally; ordinary transition rules from Silk remain. Emulator/cartridge and native M11 rendering untouched.
- New animation only drives the existing finite draw-on-change loop. Motion-off and Comfort clear effects; screen-off path stays idle. Actual hardware pacing, audio loudness and power impact not measured.
- Migration recognizes raw and rootfs-patched v0.11.4f SHA-256 hashes and uses new launch.pre0114g-backup.sh. Custom scripts not automatically overwritten. Updated release marker causes one-time module reseed.

## Verification
Full host discovery: 173 tests, 163 passed, zero failures, 10 skipped because M11 archive was not supplied. Six new tests: changed cover partial-alpha and final opaque frame, motion-off, early input after game return, idle cadence after media press, launcher migration and synthesized sample envelope/caching/voice exclusivity. Existing host tests include mocked SDL and LOVE. See HOST-TESTS-SATIN.log. Both shell files pass sh -n.

preview-satin-feedback.gif is an actual launcher draw trace replay from 89 mocked SDL flips (77 encoded frames after coalescing), 320x240 enlarged to 640x480; simulated media and game return, no actual device. preview-satin-sounds.wav captures actual generated PCM from mocked LOVE worker and applies nominal .16 UI gain, with pauses inserted to distinguish move, accept and back. Not physical speaker output. Preview generators included in scripts/.

## Build gate
Use Y2slay-Core-v0.11.4g.zip and matching GitHub workflow plus unchanged Y2slay-Pet-M11-install.zip. Native MIPS compilation, actual USB/MTP transfers, automatic MTP mode switching, Mac USB client and hardware frame/audio performance remain unverified. Source ZIP is not flashable. Review build report and checksums before replacing the backed-up rootfs pair. No change to automatic shutdown or suspend policy.
