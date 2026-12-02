# v0.11.4l — XBurst-aware build environment

GitHub v0.11.4k report: 188 host tests passed, both emulators cross-compiled, recursive ABI audit passed. The baseline dynamic executable audited successfully but terminated before main on QEMU 6.2/74Kf. The trace ends at `addciu s1,v0,10472` at 0x3ffebcb4, which may be a legacy disassembler interpretation of an MXU opcode. Generic 74Kf does not implement the Ingenic MXU extension. QEMU 8.2.2 defines XBurstR2 with ASE_MXU; its upstream introduction explicitly targets JZ4770 and later. This is a supported CPU-model hypothesis, not a demonstrated runtime fix.

Changes: GitHub runner Ubuntu 24.04 (QEMU 8.2 family), mandatory XBurstR2 model detection and selection, same model for optional AAC/ALAC decoder test. Both dynamic smoke probes and all target ABI and packaging checks remain mandatory. A baseline failure now runs a stock BusyBox control if present, for diagnostics only, preserving the original nonzero status. No target files, emulators, kernel, save paths, launcher, SSH, USB or pet changes.

14 focused host tests passed, including 3 new tests for missing XBurst support, stock control preserving failure, and matching workflow CPU. Bash syntax and workflow YAML checked. Real XBurst QEMU and SDK not available locally; the new Ubuntu runner/toolchain combination is unverified. Full suite not rerun locally; 188 passed on GitHub before these build-only changes. Do not install before review of target report and paired checksums.

Upload Y2slay-Core-v0.11.4l.zip and replace .github/workflows/core.yml with Y2slay-core-build-v0.11.4l.yml (lowercase L). Retain Y2slay-Pet-RC1.5-install.zip. Start a new v0.11.4l workflow, not a rerun. Send build report and rootfs artifact if successful. If failure, the report includes the XBurst CPU list, actual probe stage and stock control where applicable.

References: https://raw.githubusercontent.com/qemu/qemu/v8.2.2/target/mips/cpu-defs.c.inc ; https://fuchsia.googlesource.com/third_party/qemu/+/1980fa0a58ec8deada197e399a1c3c3b78c39e09 ; https://packages.ubuntu.com/qemu-user
