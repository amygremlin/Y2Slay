# Y2slay 0.12.1 — Boot continuity

## Scope
This is the next source milestone after 0.12.0 standalone image. It changes the real userspace boot pipeline, not the launcher. The existing boot artwork is retained. It does not remove any screen drawn before userspace, rebuild the kernel or modify the bootloader, mininit, DTB, modules or partition layout. The known-good 0.12.0 preview is not superseded by a newly compiled image locally.

## Evidence from the original image
The pinned experimental ZIP passes SHA-256 verification, exact FAT geometry and boot file SHA-1 pairs, and the Linux uImage header and payload CRCs. Its appended device tree identifies `Anbernic RG-280V`, `ylm,rg280v`, `ingenic,jz4770`, stdout `serial2:57600n8`. The uImage is Linux-5.17.0-opendingux. The raw prepartition area contains literal `splash`, `logo.nologo`, `console=tty0`, `console=ttyS2,57600`, `earlycon` and `init=/mininit-syspart` strings; these do NOT prove which arguments are active. The JSON inventory pins exact boot components including the DTB for later kernel work. No binary modifications have been made.

## Implemented
- Exact upstream hash check covers the stock fbsplash script before patching it. A skipped splash or failed fbv now returns nonzero; the existing stock VT detach, framebuffer clear and fbv flags remain. Debug mode avoids splash. No new framebuffer program or driver.
- rcS and rcK keep stock service order; a failed draw is retried at most once after actual framebuffer availability. Successful helper exits are timestamped in the boot log; they are not proof of physical pixels.
- First normal frontend invocation retains the splash rather than clearing/redrawing it only if rcS successfully drew it, VT is detached, no custom splash or recovery marker is present, and debug is not requested. Otherwise the existing console reset and conditional redraw remain. Subsequent invocations retain stock reset behavior. No artificial sleeps, new daemon, SSH setup, or new power policy.
- Boot log records the handoff mode; the existing asynchronous power/clock diagnostic includes actual kernel arguments, kernel version, VT binding and framebuffer geometry. Existing boot analyser reports splash helper timings and handoff separately from first successful launcher flip.
- GitHub verifies the pinned boot chain before compiling, checks the updated helper syntax and compares its packed bytes. Required native emulator, ABI, XBurst and AAC/ALAC tests and filesystem consistency gates remain unchanged. EasyRPG remains optional.

## Build
Keep `Y2slay-RG280V-experimental.zip` and `Y2slay-Pet-RC1.5-install.zip` in the private repository. Upload `Y2slay-Core-v0.12.1.zip`; replace `.github/workflows/core.yml` with the supplied matching YAML. Run a new **Y2slay 0.12.1 boot continuity image build** with default inputs. Download the report and full-image artifact if successful. Do not flash your only working card without a verified backup of the whole card and recovery path. A rootfs-only artifact is also emitted for an already compatible card. Read STANDALONE-IMAGE.md for the original image methodology; its v0.12.0 preview details are historical.

## Validation and next gate
29 focused host tests passed, including six new tests, simulated framebuffer helper success/failure and first-boot handoff conditions, CRC rejection, diagnostics and packaging checks. The actual base ZIP was independently audited. Full cumulative suite, target build, physical boot and physical splash behavior have not been tested in this revision. Local squashfs tools and target SDK are unavailable; no new rootfs or flashable image is supplied. Existing launcher, emulator and pet simulation code unchanged.

After a successful build, capture one continuous power-on-to-responsive-Home video, and retrieve `Y2slay-boot-report.txt`, `y2slay-session.log` (home directory), and `Y2slay/Power-clock-report.txt`. These reveal actual kernel arguments and where the visible Linux screen occurs. Preserve debug output and recovery. Next: pin exact upstream kernel commit/config and reproduce the stock kernel plus matched modules before enabling a quiet LCD console/custom kernel logo. Do not patch raw bootloader strings or change DTB/console arguments blindly. Measure boot latency before and after; no speed or battery gain is claimed.
