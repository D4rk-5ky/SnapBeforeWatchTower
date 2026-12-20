# Release verification — SnapBeforeWatchTower 0.0.23

## 0.0.23 — 2026-12-20

Starting point: Next commit `233bdc5` (0.0.22, 33 files). Change: same-second log fix,
privacy clean-up of `.gitignore`/docs, new `tests/test_concurrency.py`, rebuilt executable.

- Build host: Ubuntu 26.04.1 LTS, Linux x86_64, Python 3.14.4, glibc 2.43. Build
  dependencies: PyInstaller 6.22.3, Paho MQTT 2.1.0; resolved: pyinstaller-hooks-contrib
  2026.11, packaging 26.4, setuptools 84.2.1, altgraph 0.17.5.
- Normal suite: `python3 -B -m unittest discover -s tests -v`, **115 tests passed, none
  skipped**, with paho-mqtt 2.1.0 (the whole supported `>=2.1,<3` range today), the new
  executable in an unprivileged user namespace and the offline Home Assistant templates.
  No hidden traceback or logging error appeared in the output.
- Regression proof: the end-to-end same-second test fails on the 0.0.22 source (one shared
  log group) and passes on 0.0.23; five further runs passed (timing stability). The new
  unit tests fail on 0.0.22 because the API they test does not exist there; the
  newest-file mail fallback test is a labelled guard test.
- Four extra executable checks passed (recursive dry-run, recursive retention, missing
  recursive parent, two executables in the same second), using fake ZFS/Docker, short
  PATH, closed stdin, C locale and paths with spaces, as uid 0 in a user namespace.
- `--help`/`--version` of the source, executable and build script report 0.0.23; the
  executable without `-c` exits 2. `dist/` holds exactly the executable and README.
- Shell scripts: `bash -n` passed for all four; no unquoted variable is used as a command.
- Code map: every Python function/class and every shell function is named in
  `commented_code_map.md`.
- Privacy: text files, file names, and the executable plus all 482 decompressed
  PyInstaller archive members were searched for the build host's user, host, home path,
  working-folder names and a known private host name; no matches (positive control
  matched). Git history was audited separately; see the release notes.

Executable SHA-256: `7b5d5ee06d4829a5ba1bc884b6112c68006ac24ba67eff2671f97ee3b5d04074`.

### Real ZFS in a throwaway VM — 2026-12-20

The delivered 0.0.23 ZIP (SHA-256 checked inside the VM) was extracted into a folder whose
path contains spaces in a throwaway QEMU/KVM VM made from the official Ubuntu 24.04 cloud
image (signed checksum list and image checksum verified). The VM had an extra blank
2 GiB virtual disk and was deleted afterwards.

| Check | Ubuntu 24.04.5 LTS |
| --- | --- |
| glibc / Python / OpenZFS | 2.39 / 3.12.3 / 2.2.2 |
| `dist/SnapBeforeWatchTower --version` | 0.0.23 |
| Normal suite, 115 tests, as an unprivileged user (paho-mqtt 2.1.0) | pass, 1 skipped¹ |
| `tests/sandbox/run-sandbox.sh` as root, 7 tests, source and executable | 7/7 pass, none skipped; teardown complete |
| Recursive `create` on a pool on the blank disk² | pass (source and executable) |
| Recursive `delete`/retention on that pool² | pass (source and executable) |
| Two jobs started in the same second on that pool³ | pass (source and executable) |
| Pools or sandbox folders left afterwards | none |

1. The executable-in-user-namespace test: Ubuntu 24.04 does not permit unprivileged user
   namespaces by default. The sandbox ran the executable as real root instead.
2. Filesystems `data`, `data/a`, `data/a/deep`, `data/b`, `other` and an unlisted
   `skip`; dataset file `POOL/data: --recursive` and `POOL/other`. Each run used an empty
   environment with `PATH=<docker stub>:/usr/sbin:/usr/bin:/sbin:/bin`, `LC_ALL=C` and
   closed stdin: exit 0, exactly 5 managed snapshots on the 5 expected datasets, the
   expansion logged, no traceback, `skip` untouched. Delete mode with `retain_count = 0`
   removed an old managed snapshot on `data/a/deep` and kept a manual snapshot on `data/b`.
3. Job 1 `POOL/data: -r`, job 2 `POOL/other` plus a missing dataset, default log prefix,
   started 50 ms into the same second: exit 0 and 1, two log groups in adjacent seconds,
   two digest files, each `.log` containing only its own job, the only `.err` belonging
   to the failing job, and the expected 5 managed snapshots.

Docker was a stub that prints one line; real Docker digest capture was not exercised.

Limits: Debian 13 and Ubuntu 26.04 real ZFS were not run for 0.0.23. No real Docker
daemon, mail delivery or MQTT broker was used (MQTT only against a closed local port in
the sandbox). ShellCheck was not available. Python 3.11 and 3.13 were not tested; 3.12
(VM) and 3.14 (build host) were.

## Earlier 0.0.22 rebuild — 2026-12-20 (historical)

Rebuilt from Next commit `4b90c4c924369752d6e1d983d6f0aa2dbbaffd8e` in a clean temporary
project copy using the unchanged `./build-pyinstaller.sh` and `dependencies.txt`.
Application source, configuration examples, tests, build script and spec are unchanged;
this is a rebuild of 0.0.22, not a new numbered application release. Both dataset-file
forms (`NAME: -r` and `NAME: --recursive`) are preserved.

- Build host: Ubuntu 26.04.1 LTS, Linux x86_64, Python 3.14.4, glibc 2.43.
- Build dependencies: PyInstaller 6.22.3, Paho MQTT 2.1.0; resolved dependencies:
  pyinstaller-hooks-contrib 2026.11, packaging 26.4, setuptools 84.2.1, altgraph 0.17.5.
- Normal suite: `python3 -B -m unittest discover -s tests -v`, **109 tests passed,
  none skipped**, including the rebuilt executable in an unprivileged user namespace
  and the offline Home Assistant templates (PyYAML 6.0.3 / Jinja2 3.1.6).
- Five additional executable checks passed: `: -r` creation, `: --recursive` creation
  with BOM/CRLF input, recursive dry-run without mutations, recursive delete/retention
  preserving the unselected dataset, and missing-parent failure with continuation to
  the following dataset. These used the existing fake-ZFS fixture, fake Docker,
  temporary paths containing spaces, closed stdin, C locale, and a short PATH in an
  unprivileged user namespace. No host datasets were modified.
- The build script's `--help`/`--version` checks passed; the executable reports 0.0.22.
  `dist/` contains exactly the executable and README, with build state kept separately.
- Shell syntax checks passed for the build script and all three sandbox scripts.
- Privacy scan passed for the executable and decompressed PyInstaller/PYZ/ZIP members:
  no build-host username, hostname, home path, or original project-folder label was
  found; positive controls matched. Both application MQTT modules and Paho are bundled.

Current executable SHA-256: `67bb744a3daa77b8f73d184573418d92064c37e83165b689a6194744ee8e6017`.

Limits: this rebuild was not rerun against real ZFS, a real Docker daemon, mail, an MQTT
broker, or the Ubuntu 24.04/Debian 13 virtual machines. The following results belong to
the previous December 17 binary and are retained as historical evidence only.

## Previous build verification — 2026-12-17

Date: 2026-12-17. Starting point: the delivered 0.0.21 tree (33 files).
Change: real-ZFS verification on the target releases. One sandbox test check was
corrected, and the documentation about which glibc the executable needs was corrected.
The application code (`SnapBeforeWatchTower.py`, `modules/`) differs from 0.0.21 only
in `__version__`. The recursive dataset-file entries and the two input fixes are
described in the 0.0.21 entry of `VERSIONING.md`.

## Real ZFS in throwaway virtual machines

The VMs were made from the official cloud images (checksums verified; the Ubuntu
checksum file's signature verified), with each distribution's own ZFS packages, and
deleted afterwards. Each VM had an extra blank 2 GiB virtual disk. The project was
copied into a folder whose path contains a space.

| Check | Ubuntu 24.04.5 LTS | Debian 13 (trixie) |
| --- | --- | --- |
| glibc / Python / OpenZFS | 2.39 / 3.12.3 / 2.2.2 | 2.41 / 3.13.5 / 2.3.9 (DKMS) |
| `dist/SnapBeforeWatchTower --version` | 0.0.22 | 0.0.22 |
| Normal suite, 109 tests (paho-mqtt 2.1.0 venv) | pass, 4 skipped¹ | pass, 3 skipped² |
| `tests/sandbox/run-sandbox.sh` as root, 7 tests, source and executable | 7/7 pass, none skipped | 7/7 pass, none skipped |
| Recursive run on a pool on the blank disk³ | pass (source and executable) | pass (source and executable) |
| Pools or sandbox folders left afterwards | none | none |

1. The 3 optional Home Assistant template tests (PyYAML/Jinja2 absent) and the
   unprivileged-namespace executable test: Ubuntu 24.04 does not permit unprivileged
   user namespaces by default. The executable ran as real root in the sandbox instead.
2. The 3 optional Home Assistant template tests.
3. A pool was created on the blank virtual disk with filesystems `data`, `data/a`,
   `data/a/deep`, `data/b` and `other`. The dataset file held `POOL/data: --recursive`
   and `POOL/other`. Each run used an empty environment with
   `PATH=<docker stub>:/usr/sbin:/usr/bin:/sbin:/bin`, `LC_ALL=C` and closed stdin, and
   gave exit 0 with exactly 5 managed snapshots on the 5 expected datasets. The
   expansion was logged and no traceback appeared. Docker was a stub that prints one
   digest line; real Docker digest capture was not exercised.

The sandbox also ran once on the Ubuntu 26.04 build host (OpenZFS 2.4.1) with the 0.0.21
build. 6 of 7 tests passed; the 7th stopped at the over-strict check described below.

## Sandbox test correction

On real ZFS, `test_missing_recursive_parent_fails_run_but_continues` failed for both
source and executable, because every run was checked for the word `Traceback`. A failed
run has always ended with Python's report of the uncaught error on stderr: 0.0.20 does
the same for a plain missing dataset (reproduced). Exit code 1 is still correct, and the
logs are clean. `run_app` now accepts this only for a run declared with
`expected_exception`, and only as exactly one report ending in that exception (plus
PyInstaller's one-line trailer). Log files must still contain none, and every other run
still rejects any traceback. The application's failure output was not changed.

## Checks on the build host (Ubuntu 26.04, Python 3.14.4)

- **Normal suite: 109 tests, all passing** with paho-mqtt 2.1.0.
- **Executable:** rebuilt with `./build-pyinstaller.sh` (spec unchanged; PyInstaller
  6.22.3, paho-mqtt 2.1.0); `--version` gives 0.0.22 and `dist/` holds exactly two files.
- **Code map:** every Python function and class, and every shell function, is named in
  `commented_code_map.md`.
- **Privacy:** text files, file names, binary strings and all 636 PyInstaller archive
  members were searched for the build host's user, host, home path and folder names; no
  matches (the scanner's positive controls matched). Only reserved example addresses
  (`example.com`) and `127.0.0.1` appear.

Executable SHA-256: `d590f79b3d5f8466847a511db130c5ec4379fbf66b8eed56452b8d2b94f84a2c`.

## Limits

- Ubuntu 26.04 real-ZFS coverage is the one sandbox run with the 0.0.21 build on the
  build host; no 26.04 VM was used.
- No real Docker daemon, mail delivery or MQTT broker was used. MQTT was tested only
  against a closed local port.
- ShellCheck was not available and was not installed.
- Python 3.11 was not tested; 3.12 (Ubuntu 24.04), 3.13 (Debian 13) and 3.14 (build
  host) were.
- The executable works on glibc 2.39/2.41 because it never imports `termios`, `tty`,
  `curses` or `readline` (see `dist/README.md`). A future change that does could break it
  on older releases.
