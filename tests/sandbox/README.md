# Real-ZFS sandbox tests

**Disposable VMs only.** These scripts create and destroy a real ZFS pool. Never run
them on a machine whose pools or data you care about. A container is not a substitute:
it shares the host kernel, so a pool created inside a container is a pool on the host.

The normal suite (`python3 -m unittest discover -s tests`) does not enter this
folder: it has no `__init__.py`. Even when collected by another runner, every
sandbox test skips itself unless `SBWT_SANDBOX=1` is set, `SBWT_SANDBOX_ENV`
names a finished setup, the process runs as root, and the sandbox pool is imported.

## Requirements

- Linux with the OpenZFS kernel module and `zfsutils-linux`. On Debian, ZFS is in
  `contrib` and needs `zfs-dkms` plus the matching `linux-headers-$(uname -r)`.
  Passed 7/7 for 0.0.23 in a throwaway Ubuntu 24.04 VM (OpenZFS 2.2.2), and for 0.0.22
  on Ubuntu 24.04 and Debian 13 (2.3.9); Ubuntu 26.04 (2.4.1) was covered only by a 0.0.21
  run (see `VERIFICATION.md`).
- Root, Python 3.11+, `truncate`, `mktemp`, `sha256sum`, `awk`, `mountpoint`.
- Optional: `paho-mqtt` for the system `python3` (source-mode MQTT secret test; skipped
  without it). The dist executable bundles Paho.
- Optional: build `dist/SnapBeforeWatchTower` first (`./build-pyinstaller.sh`) so the
  executable is tested as well as the source.

## One command

```bash
sudo SBWT_SANDBOX_CONFIRM=I-UNDERSTAND-THIS-CREATES-A-ZFS-POOL tests/sandbox/run-sandbox.sh
```

`run-sandbox.sh` runs `setup.sh`, then the sandbox tests, then `teardown.sh`.
Teardown always runs, even when setup or a test fails. The exit status is non-zero
when a test fails or teardown leaves anything behind.

## What setup.sh creates

All of it lives in one new directory, `SBWT_SANDBOX_BASE/sbwt-sandbox.XXXXXXXX`
(default base `/var/tmp`), outside the repository:

- `images/vdev0.img`: a 256 MiB sparse image file, the pool's only vdev.
- Pool `sbwtsbx_<random>`, created with `cachefile=none` so it is never auto-imported
  after a reboot. It is mounted below `mnt/`. Datasets: `apps`, `apps/db`, `apps/web`,
  `apps/web/static`, the sparse volume `apps/vol`, `media`, `my data` (space), `a:b` and
  `a:b/child` (colon). `apps/db/payload.bin` holds 1 MiB of random data.
- `project copy with spaces/`: a copy of the application source, its `modules/`, and
  the dist executable when it exists. The app writes logs beside itself, so the runs
  never write into your checkout.
- `stub-bin/docker`: only when no Docker CLI is installed. It is a clearly labelled stub,
  because a real `create` run records `docker images --digests`.
- `sandbox.env`: plain `KEY=VALUE` state, read by teardown without executing it.
  `.sbwt-sandbox-marker`: proves the directory belongs to the sandbox.

`setup.sh` refuses to run unless `SBWT_SANDBOX_CONFIRM` has the exact value above and
it runs as root. It refuses if a pool with the generated name already exists.

## What teardown.sh removes, and how it checks

`teardown.sh STATE_FILE` destroys only the recorded pool, and only after checking that:

- the name has the `sbwtsbx_` prefix;
- its GUID matches the one recorded at setup;
- every vdev is an image file inside this sandbox's `images/` folder.

Before destroying the pool, it waits up to 15 seconds for processes still using the
sandbox. It retries `zpool destroy` five times when the pool is busy. It deletes the
directory only when the marker is present and nothing is mounted there. Every step
runs even if an earlier one failed. Anything left behind (a pool or the directory) is
printed as `LEFT BEHIND` and makes the exit status 1.

## What the tests cover

Each scenario runs against the source (`python3 SnapBeforeWatchTower.py`) and the
dist executable. Every run uses a sudo-like short `PATH`, stdin closed, no TTY, the
C locale, and a config folder with spaces:

- `NAME: -r` snapshots the parent and every nested filesystem and volume, and nothing
  else. The expansion is visible on the terminal and in the `.log` file. The `.err`
  file stays empty.
- Byte-for-byte check: the SHA-256 of `payload.bin` read from `.zfs/snapshot/` equals
  the original after the live file is overwritten.
- `NAME: --recursive` in dry-run lists the real tree and creates nothing.
- Delete mode applies retention to nested datasets. Unmanaged snapshots survive.
- Overlapping literal and recursive lines snapshot each dataset exactly once.
- Dataset names with a colon and with a space work.
- A missing recursive parent fails the run (exit 1), and the later datasets still run.
- An MQTT password pointed at a closed local port (`127.0.0.1:9`) never appears in
  the output or logs, and the broker failure does not change the job result.
- Every run is checked for `Traceback` and `--- Logging error ---`, whatever its exit
  code. The one exception is a run that is meant to fail (missing recursive parent): the
  application has always ended a failed run with Python's report of the uncaught error, so
  that test accepts exactly one traceback on stderr, which must end with
  `MissingDatasetsError` (plus PyInstaller's one-line trailer for the executable). The
  log files must still contain none. Each test destroys its own snapshots and fails
  loudly if it can't.

## Limits

- The kernel ZFS module is required; there is no zfs-fuse fallback.
- Real Docker digest capture is exercised only when a Docker CLI and daemon exist.
- MQTT is tested only against a closed port (delivery failure); no real broker is started.
- Mail is not enabled in these runs.
