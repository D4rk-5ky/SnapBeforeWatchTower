# PyInstaller output

The standalone Linux executable produced by `build-pyinstaller.sh` is
`dist/SnapBeforeWatchTower`. After a successful build, `dist/` contains exactly:

```text
dist/SnapBeforeWatchTower
dist/README.md
```

The executable bundles Python and Paho MQTT. ZFS, Docker, and the local `mail` command
remain external host requirements. Runtime logs are kept outside `dist/` when run
from the project build directory. Generated build state is isolated under the
ignored `.build-pyinstaller/` directory.

## Current executable — 0.0.23, built 2026-12-20

The included executable reports **0.0.23**. It was built from the 0.0.23 source with the
unchanged `./build-pyinstaller.sh`, spec and `dependencies.txt`, on Ubuntu 26.04.1 LTS /
Linux x86_64 with Python 3.14.4, glibc 2.43, PyInstaller 6.22.3 and Paho MQTT 2.1.0.
It includes `NAME: -r` / `NAME: --recursive` dataset-file entries and the 0.0.23
same-second log fix.

SHA-256:

```text
7b5d5ee06d4829a5ba1bc884b6112c68006ac24ba67eff2671f97ee3b5d04074
```

The normal suite (115 tests) passed with no skips, including this executable running a
recursive job as uid 0 in an unprivileged user namespace. Four additional executable
checks passed: recursive dry-run without mutations, recursive delete/retention that
keeps unmanaged and unselected snapshots, a missing recursive parent with continuation
to the next entry, and two executables started in the same second (separate log and
digest groups). All storage commands in these checks used temporary fake ZFS/Docker
fixtures, with a short PATH, closed stdin, the C locale and paths containing spaces.
See `VERIFICATION.md` for exact coverage and limits.

**Real ZFS:** this exact binary passed the real-ZFS sandbox (7/7), recursive create,
delete/retention and same-second runs on a pool on a blank virtual disk in a throwaway
Ubuntu 24.04.5 LTS VM (glibc 2.39 / OpenZFS 2.2.2). Debian 13 was not rerun for this
binary; rerun `tests/sandbox/` in a disposable VM before relying on it there.

## Previous target verification — December 17 0.0.22 binary only

The earlier 0.0.22 executable, SHA-256
`d590f79b3d5f8466847a511db130c5ec4379fbf66b8eed56452b8d2b94f84a2c`,
passed real-ZFS sandbox and recursive dataset runs in throwaway virtual machines on
Ubuntu 24.04.5 LTS (glibc 2.39 / OpenZFS 2.2.2) and Debian 13 (glibc 2.41 / OpenZFS
2.3.9). **Those VM checks have not been repeated for the current rebuilt binary.**

The previous binary's compatibility investigation found that its bootloader needed
only glibc 2.14, while bundled `termios` and `libtinfo` could need up to 2.42. The app
and Paho did not import the modules that load those libraries. This is historical
evidence, not a guarantee for this rebuild or future dependency changes. Build on
the oldest target release and rerun `tests/sandbox/` in a disposable VM before
relying on a new binary on that release.

The earlier Ubuntu 26.04 real-ZFS run used 0.0.21: six of seven checks passed, and the
seventh stopped at the test's over-strict traceback check, corrected in 0.0.22.
No real-ZFS sandbox was run on the host for the December 20 rebuild.

Use `./build-pyinstaller.sh --help` to inspect build requirements and cleanup policy,
and `./build-pyinstaller.sh --version` to read the source version. Both exit before
build work. Run the script without arguments to rebuild on your target system.

The executable includes completion and live MQTT modules. Both private workers read
configuration from stdin; broker credentials do not appear on argv.
