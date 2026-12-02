# Development

The authoritative source is `Y2slay-Core-v0.11.4/`, imported from the
kernel-sourcefix handoff. Edit and commit those files directly. The original
archives remain available for rollback; do not extract them over this tree.
Historical versioned workflows other than the host32 entry point still build
their historical archives and are not the current development workflow.

Use the existing checkout in each isolated Cloud task; do not create a worktree
unless requested. Start by reading `AGENTS.md` and `handoff/HANDOFF.md`.

From `Y2slay-Core-v0.11.4/`, run focused checks with:

```sh
python3 -m unittest discover -s tests -p 'test_kernel*.py' -v
python3 -m unittest discover -s tests -p 'test_tracked_workflows.py' -v
```

For the complete host suite, install the packages listed in `core.yml`, verify
the pinned pet install archive hash, extract it outside the checkout and set
`Y2PET_TEST_PACKAGE` to its `PokemonPet` directory. Run
`python3 -m unittest discover -s tests -v` from the source directory.

This Cloud instance lacks sudo and the managed system-package installer.
Use Ubuntu 24.04 GitHub Actions for the full native toolchain and firmware
builds. Push a development branch and dispatch against that branch:

```sh
gh workflow run Y2slay-kernel-baseline-1.0-host32.yml --ref BRANCH
gh workflow run core.yml --ref BRANCH -f package_rootfs=true -f build_m4b=true -f check_easyrpg=false
```

The host32 workflow is the existing default-branch dispatch entry point for the
tracked baseline job; `kernel-baseline.yml` is its canonical equivalent. Both
retain failure evidence. Baseline products are **not flashable**. The separate
core workflow builds the stock-kernel rescue full-card image after native,
media and filesystem gates pass. Never promote either build to hardware
qualification based only on CI.

After a baseline run succeeds and its DTB/module comparison is reviewed, build
the separate experimental full-card image using its exported products:

```sh
gh workflow run Y2slay-kernel-baseline-1.0-host32.yml --ref BRANCH -f package_candidate=true -f baseline_run_id=SUCCESSFUL_RUN
```

This path pins the verified stock rescue image, replaces only the kernel and
matching module filesystem plus their boot checksums, and independently reads
back the finished image. It checks the unchanged bootloader, rootfs and data
partition, kernel header/DTB, module inventory/vermagic/dependencies, pet
ownership/content and both filesystems. It produces an **experimental** full
image with physical acceptance still required, separately from the stock
rescue. Failed or incomplete baseline exports cannot be packaged.

Actions metadata is accessible with the supplied GitHub authentication. Log and
artifact redirects also require the domains saved in the environment network
draft. No personal access token is required for the verified operations.
