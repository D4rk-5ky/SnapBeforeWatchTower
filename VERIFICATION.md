# Build verification — SnapBeforeWatchTower 0.0.20

Date: 2026-12-02. Based on latest SnapBeforeWatchTower-Next commit `117fab5424114ca08f5ec86ba997ec8e907f2916`.
This changes the build instructions and dependency-file entry point. Application
source, modules, tests, spec, supported options and version 0.0.20 are unchanged.
No new release/tag is created.

## Merge verification — 2026-12-04

Main tip `a2d56275ec6a09d819d5490a4a043ace55f24ed5` and the parent of Next build commit `08bc80bd28c90df2b9aa26b61e8eb03446123e20` have identical Git trees. All eight merge conflicts are resolved by preserving the newer Next build contents. Before adding this verification/changelog record and regenerating checksums, the resolved tree is byte-for-byte identical to the tested Next tip.

The 90-test offline suite, source/frozen CLI checks, source/spec compilation, helper syntax and ignore-rule checks are rerun for this merge. The executable SHA-256 remains unchanged. All 27 project paths remain; no build directory or virtual environment is tracked.

## Checks completed

- Created a fresh Python 3 venv and installed dependencies.txt, using the existing pinned PyInstaller 6.22.3 and Paho MQTT 2.1.0 wheels with their transitive dependencies.
- Executed the documented manual PyInstaller commands with separate temporary work and config/cache directories. Built successfully on Linux x86_64, Python 3.14.4, glibc 2.43. dist/ contains only the executable and README.
- All **90 existing regression tests passed, with no failures, errors or skips**. Storage, Docker, mail and MQTT are mocked. An audit guard rejects unexpected subprocesses and socket connections; the existing stderr fixture runs a harmless Python child.
- Six Python source/test files and the PyInstaller spec compile in memory. Bash syntax and helper help/version/invalid-argument checks pass without creating build state. requirements-build.txt successfully resolves the shared dependencies.txt pins.
- Frozen help/version pass, including from another working directory; invalid arguments and a nonexistent config exit 2. Both source and frozen MQTT workers import and reject empty JSON requests before publishing. The completion workers report KeyError, confirming that Paho import succeeded before request validation.
- Static binary inspection covered 52 PyInstaller members, the bundled standard-library ZIP and 425 PYZ streams. No known exposed credential or identified private username/email/host marker was found. Third-party attribution and fictional library path examples remain. Static scanning cannot prove absence of arbitrary encoded data.
- Git ignores `.venv/`, `venv/`, `.venv-build/`, `.build-pyinstaller/`, `build/` and Python caches. The intended executable and dependencies.txt remain trackable. None of those temporary/environment directories is included in the commit.
- PACKAGE_MANIFEST.md enumerates the 27 delivered Git paths: the original 26 plus dependencies.txt. manifest.sha256 covers the other 26 files. The absent lowercase versioning.md is no longer incorrectly listed in the current manifest; canonical VERSIONING.md retains the full history. Both disclaimer blocks remain unchanged.

Executable SHA-256: `00f62ec0c13d8d946eafd9d5ca1126c14d8725c1cd4f49da4a9258e9c4048ef0`.

## Limits

No real ZFS snapshot/list/destroy, Docker capture, mail delivery, broker connection,
credential test, TLS exchange, Home Assistant operation or production deployment
was performed. Other architectures/distributions and older glibc remain untested.
The executable bundles Python and Paho; ZFS, Docker and mail remain external host
tools. This forward build-workflow commit does not rewrite existing Git history
or publish a release. Earlier privacy-audit findings in history remain separate.
