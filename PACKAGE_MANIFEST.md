# Current package manifest — SnapBeforeWatchTower 0.0.23

Release 0.0.23 keeps all 33 paths of 0.0.22 and adds `tests/test_concurrency.py`, for
**34 regular files**. Nothing was removed. Temporary build directories, virtual
environments, caches, bytecode, runtime inputs, logs and Git metadata are excluded.
`tests/sandbox/` intentionally has no `__init__.py`, so the normal test discovery does
not enter it.

| Project path | Change from 0.0.22 |
| --- | --- |
| `.gitignore` | Updated: generic private-file patterns (no host name); more runtime/temp patterns |
| `PACKAGE_MANIFEST.md` | Updated current file inventory |
| `README.md` | Updated: version, same-second log naming, mail attachment selection, private-file wording |
| `SAFETY.md` | Unchanged |
| `SnapBeforeWatchTower.py` | Fixed: `reserve_log_date()`, `MailTo(log_date=...)`; `__version__` 0.0.23 |
| `SnapBeforeWatchTower.spec` | Unchanged |
| `VERIFICATION.md` | Updated: 0.0.23 section with real-ZFS VM results; earlier sections kept as history |
| `VERSIONING.md` | Updated: 0.0.23 entry; host name redacted from the 0.0.19 entry |
| `build-pyinstaller.sh` | Unchanged |
| `commented_code_map.md` | Updated: new function, parameter and tests; private names removed |
| `configs/config-example.toml` | Updated: version header only |
| `configs/config.example.md` | Updated: version header only |
| `configs/datasets.example.txt` | Unchanged |
| `dependencies.txt` | Unchanged |
| `dist/README.md` | Updated: 0.0.23 build, checksum, checks, real-ZFS VM result |
| `dist/SnapBeforeWatchTower` | Rebuilt (0.0.23) |
| `homeassistant/SnapBeforeWatchtower-mqtt-persistent-notification.yaml` | Unchanged |
| `homeassistant/live-preview-card.yaml` | Unchanged |
| `homeassistant/success-failure-automation.yaml` | Unchanged |
| `manifest.sha256` | Regenerated |
| `modules/__init__.py` | Unchanged |
| `modules/mqtt_report.py` | Unchanged |
| `modules/mqtt_reporting.py` | Unchanged |
| `requirements-build.txt` | Unchanged |
| `requirements-mqtt.txt` | Unchanged |
| `tests/sandbox/README.md` | Updated: 0.0.23 real-ZFS VM result |
| `tests/sandbox/run-sandbox.sh` | Unchanged |
| `tests/sandbox/setup.sh` | Unchanged |
| `tests/sandbox/teardown.sh` | Unchanged |
| `tests/sandbox/test_sandbox_recursive.py` | Unchanged |
| `tests/test_app.py` | Updated: version assertion; non-root test also mocks the timestamp claim |
| `tests/test_concurrency.py` | **Added**: same-second run regression tests (6) |
| `tests/test_mqtt.py` | Unchanged |
| `tests/test_recursive.py` | Updated: optional per-dataset delay in the fake `zfs` |

`manifest.sha256` contains SHA-256 checksums for the other 33 files, excluding only itself.
File modes are preserved: `build-pyinstaller.sh`, the three sandbox scripts and the
executable are executable.
