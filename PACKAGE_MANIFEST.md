# Current package manifest — SnapBeforeWatchTower 0.0.22

Release 0.0.22 keeps all 33 paths of 0.0.21; nothing was added or removed, for **33 regular files**.
Temporary build directories, virtual environments, caches, bytecode, runtime inputs, logs
and Git metadata are excluded. `tests/sandbox/` intentionally has no `__init__.py`, so the
normal test discovery does not enter it.

| Project path | Change from 0.0.21 |
| --- | --- |
| `.gitignore` | Unchanged |
| `PACKAGE_MANIFEST.md` | Updated current file inventory |
| `README.md` | Updated: version reference |
| `SAFETY.md` | Unchanged |
| `SnapBeforeWatchTower.py` | Updated: `__version__` 0.0.22 only |
| `SnapBeforeWatchTower.spec` | Unchanged |
| `VERIFICATION.md` | Rewritten: real-ZFS VM results |
| `VERSIONING.md` | Updated: 0.0.22 entry |
| `build-pyinstaller.sh` | Unchanged |
| `commented_code_map.md` | Updated: `run_app` entry |
| `configs/config-example.toml` | Updated: version header only |
| `configs/config.example.md` | Updated: version header only |
| `configs/datasets.example.txt` | Unchanged |
| `dependencies.txt` | Unchanged |
| `dist/README.md` | Updated: version, checksum, "Tested targets", glibc correction |
| `dist/SnapBeforeWatchTower` | Rebuilt (0.0.22) |
| `homeassistant/SnapBeforeWatchtower-mqtt-persistent-notification.yaml` | Unchanged |
| `homeassistant/live-preview-card.yaml` | Unchanged |
| `homeassistant/success-failure-automation.yaml` | Unchanged |
| `manifest.sha256` | Regenerated |
| `modules/__init__.py` | Unchanged |
| `modules/mqtt_report.py` | Unchanged |
| `modules/mqtt_reporting.py` | Unchanged |
| `requirements-build.txt` | Unchanged |
| `requirements-mqtt.txt` | Unchanged |
| `tests/sandbox/README.md` | Updated: expected-failure rule |
| `tests/sandbox/run-sandbox.sh` | Unchanged |
| `tests/sandbox/setup.sh` | Unchanged |
| `tests/sandbox/teardown.sh` | Unchanged |
| `tests/sandbox/test_sandbox_recursive.py` | Fixed: precise traceback check for runs meant to fail |
| `tests/test_app.py` | Updated: exact version assertion |
| `tests/test_mqtt.py` | Unchanged |
| `tests/test_recursive.py` | Unchanged |

`manifest.sha256` contains SHA-256 checksums for the other 32 files, excluding only itself.
File modes are preserved: `build-pyinstaller.sh`, the three sandbox scripts and the
executable are executable.

## Rebuild maintenance — 2026-12-20

All 33 paths and file modes are retained. The application version remains 0.0.22;
source, configuration examples, tests, build script and spec are unchanged. Rebuilt
`dist/SnapBeforeWatchTower` and updated its README, `VERIFICATION.md`, `VERSIONING.md`,
this package note and `manifest.sha256`. Temporary build environments and test logs
are excluded. The verification document separates the current executable's checks
from the previous binary's real-ZFS VM results.
