# Current Git package manifest — SnapBeforeWatchTower 0.0.20

The 2026-12-02 build-workflow update retains all 26 original Next-branch paths and adds dependencies.txt, for **27 regular files**. No application source, module, test or spec file changes. The executable is rebuilt from that source. Temporary build directories, virtual environments, caches, bytecode, runtime inputs and Git metadata are excluded from this file inventory.

VERSIONING.md is the canonical changelog. Earlier package manifests listed a lowercase compatibility file absent from the Git snapshot; this inventory and its checksums now describe the actual Git tree. No tracked changelog file has been removed. This is a branch build update, not a new numbered application release.

| Project path | Change from the starting Next commit |
| --- | --- |
| `.gitignore` | Updated |
| `PACKAGE_MANIFEST.md` | Updated current file inventory |
| `README.md` | Updated |
| `SAFETY.md` | Unchanged |
| `SnapBeforeWatchTower.py` | Unchanged |
| `SnapBeforeWatchTower.spec` | Unchanged |
| `VERIFICATION.md` | Updated |
| `VERSIONING.md` | Updated |
| `build-pyinstaller.sh` | Updated |
| `commented_code_map.md` | Updated |
| `configs/config-example.toml` | Unchanged |
| `configs/config.example.md` | Unchanged |
| `configs/datasets.example.txt` | Unchanged |
| `dependencies.txt` | Added: shared build dependency pins |
| `dist/README.md` | Updated |
| `dist/SnapBeforeWatchTower` | Updated |
| `homeassistant/SnapBeforeWatchtower-mqtt-persistent-notification.yaml` | Unchanged |
| `homeassistant/live-preview-card.yaml` | Unchanged |
| `homeassistant/success-failure-automation.yaml` | Unchanged |
| `manifest.sha256` | Regenerated current checksums |
| `modules/__init__.py` | Unchanged |
| `modules/mqtt_report.py` | Unchanged |
| `modules/mqtt_reporting.py` | Unchanged |
| `requirements-build.txt` | Updated |
| `requirements-mqtt.txt` | Unchanged |
| `tests/test_app.py` | Unchanged |
| `tests/test_mqtt.py` | Unchanged |

manifest.sha256 contains SHA-256 checksums for all other 26 files, excluding only itself. dist/ contains the executable and README. File modes are preserved.

The 2026-12-04 main-to-Next merge retains this same 27-path set and the verified executable unchanged. Only the merge verification, changelog, this package note and checksums differ from the preceding Next build commit. The merge reconnects history without introducing a numbered application release.
