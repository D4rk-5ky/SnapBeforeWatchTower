# PyInstaller output

The standalone Linux executable produced by `build-pyinstaller.sh` is:

```text
dist/SnapBeforeWatchTower
```

`dist/` is intentionally limited to these two files after a successful build:

```text
dist/SnapBeforeWatchTower
dist/README.md
```

The executable bundles Python and Paho MQTT. ZFS, Docker, and the local `mail` command remain external host requirements. Runtime logs are kept outside `dist/` when the executable is run from the project build directory. All generated PyInstaller build state is kept separately under the gitignored project directory `.build-pyinstaller/`, so no build work/cache/virtual-environment files belong in `dist/`.

The included executable reports **0.0.22** and was built on Linux x86_64
with Python 3.14.4, glibc 2.43, PyInstaller 6.22.3, and Paho MQTT 2.1.0.
It was rebuilt on **2026-12-17** with `./build-pyinstaller.sh` and `dependencies.txt`.
Its SHA-256 is:

```text
d590f79b3d5f8466847a511db130c5ec4379fbf66b8eed56452b8d2b94f84a2c
```

It passed the informational CLI checks on the build host. It also passed an end-to-end recursive-dataset run as uid 0 in an unprivileged user namespace, against a fake `zfs` on a short PATH with stdin closed (`tests/test_recursive.py`). It was then run in throwaway virtual machines against real ZFS (see "Tested targets" below).

### Tested targets

This exact executable was run in throwaway QEMU/KVM virtual machines made from the
official cloud images, with the distributions' own ZFS packages and a real ZFS pool:

| Target | glibc | OpenZFS | Result |
| --- | --- | --- | --- |
| Ubuntu 24.04.5 LTS | 2.39 | 2.2.2 | `--version`, real-ZFS sandbox (`tests/sandbox/`), and a recursive run on a pool built on a blank virtual disk: all passed |
| Debian 13 (trixie) | 2.41 | 2.3.9 (DKMS) | Same checks, all passed; also the unprivileged-namespace end-to-end test |

It runs there although it was built on glibc 2.43. The bootloader needs only glibc
2.14. The only bundled libraries that need a newer glibc than 2.39 are `termios` and
`libtinfo` (up to 2.42). They are loaded only when `termios`, `tty`, `curses` or
`readline` is imported, and neither this program nor Paho MQTT imports them. A future
change that imports them (for example `getpass`) could break the executable on older
releases. Re-run `tests/sandbox/` on the oldest target after such a change, or build with
`./build-pyinstaller.sh` on the oldest release you deploy to.

Ubuntu 26.04 (glibc 2.43, OpenZFS 2.4.1) is the build host. The real-ZFS sandbox ran
there once with the 0.0.21 build, whose application code differs only in its version
number: 6 of 7 tests passed, and the 7th stopped at an over-strict check in the test
itself (fixed in 0.0.22). The 0.0.22 executable was checked there with the fake-`zfs` tests only. Other
distributions and architectures were not tested.

Use `./build-pyinstaller.sh --help` to inspect the build requirements/cleanup policy and
`./build-pyinstaller.sh --version` to read the source version. Both exit before build work.
Run `./build-pyinstaller.sh` without arguments to rebuild on your target system.

The current executable includes the integrated completion/live MQTT module. Both
private workers read configuration on stdin; no broker credentials appear on argv.
