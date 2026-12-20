# Versioning and complete change log

`SnapBeforeWatchTower.py::__version__` is the application version embedded in release metadata and MQTT reports. The current release is 0.0.23. Normal operation remains TOML-driven with `-c CONFIG`; the public CLI also exposes informational `-h`/`--help` and `--version` flags.

Each new created release advances by one patch step. The patch component ranges from 0 through 99: `0.0.98 -> 0.0.99 -> 0.1.0 -> 0.1.1`. Never emit `0.0.100`. Do not invent releases for intermediate edits while preparing a single release. Update this file with every release and record every code change, documentation change, and added file. Keep README.md focused on current usage and keep configuration examples and commented_code_map.md synchronized.

## 0.0.23 — 2026-12-20

### Same-second runs, privacy clean-up, rebuilt executable

- Increment 0.0.22 to 0.0.23, exactly one patch step. Recursive dataset entries (`NAME: -r`, `NAME: --recursive`), commands, exit codes, retention rules, continuation policies, configuration keys, snapshot names, log file names, notification behaviour and MQTT topics/contract are unchanged.
- Fixed: two runs with the same log prefix that started within the same second (for example two cron entries for different configurations at the same minute, both using the default prefix) wrote into one shared `.log`/`.err`/`.digest` group. The success mail of one job then contained the other job's log and errors, and a job that finished first could delete the shared `.err` while the other was still writing to it, losing those errors from disk and from the failure mail. Each run now claims its timestamp by creating its `.log` exclusively (`reserve_log_date()`); if the second is taken it waits for the next one. Mail attaches the current run's own `.log`/`.err` and falls back to the newest file only when the current one is unavailable, as documented before.
- Checked and not changed: non-ASCII dataset names under a non-UTF-8 locale cannot occur, because OpenZFS accepts only ASCII letters, digits, `-`, `_`, `.`, `:` and space in names (`module/zcommon/zfs_namecheck.c`, `valid_char()`, OpenZFS 2.2.2). Non-UTF-8 bytes in ZFS error output were already handled in 0.0.21.
- Privacy: removed a host name and a host-specific file name from `.gitignore`, `README.md`, `commented_code_map.md` and the 0.0.19 entry of this file. `.gitignore` now uses generic patterns (`datasets*`, `*-[Ss]naplist`, `*-[Cc]leanup`) that still ignore those private files, and also ignores `.env*`, run logs, lock/PID files, release archives and editor backups. Git history still contains the earlier names; see the release notes.
- Tests: added `tests/test_concurrency.py` (6 tests). The end-to-end test starts two real child-process jobs in the same second with fake `zfs`, `docker` and `mail` on a short PATH and fails on 0.0.22 (one shared log group). The fake `zfs` in `tests/test_recursive.py` gained an optional per-dataset delay. `test_nonroot_refuses_before_dataset_or_external_commands` also mocks the new timestamp claim, like the log set-up it already mocked. Updated the exact `--version` assertion.
- Documentation: `README.md` (version, log naming for same-second runs, mail attachment selection, private-file wording), `commented_code_map.md`, `configs/config-example.toml` and `configs/config.example.md` (version headers), `dist/README.md`, `VERIFICATION.md`, `PACKAGE_MANIFEST.md`, `manifest.sha256`.
- Rebuilt `dist/SnapBeforeWatchTower` with the unchanged build script, spec and pinned PyInstaller 6.22.3 / Paho MQTT 2.1.0; it reports 0.0.23.
- Verified on real ZFS (documentation-only follow-up, same release and binary): the delivered ZIP passed the normal suite, the 7 sandbox tests and recursive create, retention and same-second runs on a pool on a blank virtual disk, for source and executable, in a throwaway Ubuntu 24.04.5 LTS VM (OpenZFS 2.2.2). Updated `VERIFICATION.md`, `dist/README.md`, `tests/sandbox/README.md`, `PACKAGE_MANIFEST.md` and `manifest.sha256`.

## Executable rebuild — 2026-12-20

- Rebuild 0.0.22 from Next commit `4b90c4c` using the unchanged build script, spec and
  dependency pins in a clean temporary project copy. Application source, recursive
  dataset behavior, tests and configuration examples are unchanged; no version bump.
- All 109 normal tests passed, with no skips, including the rebuilt executable and
  Home Assistant template tests. Five additional executable checks passed for both
  recursive flags, dry-run, retention and missing-parent continuation using fake ZFS
  and Docker in an unprivileged user namespace.
- Update `dist/SnapBeforeWatchTower`, `dist/README.md`, `VERIFICATION.md`,
  `PACKAGE_MANIFEST.md`, this build record and `manifest.sha256`. Preserve all 33 paths.
- Keep the December 17 real-ZFS and older-distribution results explicitly historical;
  those environments were not rerun for this binary. Refresh the executable checksum
  and record the current build environment and privacy checks.

## 0.0.22 — 2026-12-17

### Real-ZFS verification on the target releases

- Increment 0.0.21 to 0.0.22, exactly one patch step, because 0.0.21 had already been delivered. Application behaviour is unchanged: `SnapBeforeWatchTower.py` and `modules/` differ from 0.0.21 only in `__version__`. All earlier entries, commands, exit codes, retention rules, continuation policies, notification behaviour and MQTT topics/contract are preserved.
- Verified: the real-ZFS sandbox (`tests/sandbox/`), the normal suite and a recursive run on a pool built on a blank virtual disk were run in throwaway QEMU/KVM virtual machines on Ubuntu 24.04 (OpenZFS 2.2.2, glibc 2.39) and Debian 13 (OpenZFS 2.3.9, glibc 2.41). Source and executable passed everywhere; no pool or sandbox folder was left behind.
- Fixed (test only): `tests/sandbox/test_sandbox_recursive.py` rejected every traceback, including the uncaught-error report with which the application has always ended a failed run, so the missing-recursive-parent test could not pass on real ZFS. `run_app` now accepts, only for a run declared with `expected_exception`, exactly one such report on stderr ending in that exception (plus PyInstaller's one-line trailer for the executable). Log files must still contain none, and every other run still rejects any traceback.
- Corrected documentation: `dist/README.md` and `VERIFICATION.md` said the executable likely needs glibc 2.42 and had not been run on Ubuntu 24.04 or Debian 13. It runs there: the only bundled libraries needing more than glibc 2.39 (`termios`, `libtinfo`) are loaded only on import of `termios`/`tty`/`curses`/`readline`, which neither this program nor Paho MQTT does. The new "Tested targets" section records this and the condition under which it could change.
- Documentation: `tests/sandbox/README.md` (expected-failure rule; a container is not a safe place for the sandbox because it shares the host kernel's ZFS; Debian needs `zfs-dkms` from `contrib`), `commented_code_map.md` (`run_app`), version references in `README.md`, `configs/config-example.toml`, `configs/config.example.md`, `tests/test_app.py`; `PACKAGE_MANIFEST.md`, `VERIFICATION.md`, `manifest.sha256`.
- Rebuilt `dist/SnapBeforeWatchTower` with the unchanged spec and pinned PyInstaller 6.22.3 / Paho MQTT 2.1.0; it reports 0.0.22.

## 0.0.21 — 2026-12-17

### Recursive dataset entries

- Increment 0.0.20 to 0.0.21, exactly one patch step. All earlier entries, disclaimers, commands, exit codes, retention rules, continuation policies, notification behaviour and MQTT topics/contract are preserved.
- Added: a dataset-file line `NAME: -r` or `NAME: --recursive` covers NAME and every nested filesystem and volume. It is expanded with the read-only `zfs list -H -o name -r -t filesystem,volume NAME`, also in dry-run. Each expanded dataset is processed like a literal line: its own snapshot, non-recursive managed retention, log lines and MQTT planned/failed/skipped item (`item_id` = position in the expanded list). The expansion and any skipped overlaps are written to the terminal and the `.log` file.
- Added: an expanded dataset that is also a literal line, or was already added by an earlier recursive line, is skipped at the recursive position, so overlapping entries never snapshot a dataset twice. Literal duplicate lines keep their previous behaviour.
- Added: a missing or unlistable recursive parent is recorded as one failed dataset at its position and follows `continue_on_missing_dataset`/`continue_on_other_failures`, exactly like any other dataset. Safety: a listing that returns a name outside NAME is rejected and nothing from that entry is touched; the parent is always processed first regardless of ZFS output order.
- Compatibility: ZFS names may contain `:` and spaces, so only the text after the last colon is examined, and only when every word is `-r`/`--recursive`. All other lines keep their literal meaning. An option-like but unsupported suffix (for example `-R`) stays literal, with a warning naming the supported options. A recursive line without a name stops the run with a dataset-file error before Docker/ZFS work. No configuration key was added or changed.
- Fixed: a dataset file saved with a UTF-8 byte-order mark made the first dataset name start with an invisible character, so ZFS could not find it. The file is now read as `utf-8-sig`; CRLF line endings continue to work.
- Fixed: a failing `zfs` (or `docker`) child whose output is not valid in the current locale raised `UnicodeDecodeError`. That bypassed `CommandError`/`CalledProcessError`, so the missing-dataset and other-failure continuation policies never applied and the run ended as a generic fatal error. Child output is now decoded with replacement characters.
- Tests: added `tests/test_recursive.py` (19 tests). It uses a stateful fake `zfs` and `docker` as real child processes on a short PATH in folders with spaces, with closed stdin and the C locale, and runs the built executable as uid 0 in an unprivileged user namespace where available. 18 of the 19 tests fail on 0.0.20; the explicit-duplicate test is a labelled guard test. Updated the exact `--version` assertion.
- Added `tests/sandbox/` (no `__init__.py`, skipped unless explicitly enabled): `setup.sh`, `teardown.sh`, `run-sandbox.sh`, `test_sandbox_recursive.py` and `README.md`, for real file-backed ZFS pools in disposable VMs. Teardown verifies the pool GUID, verifies that every vdev is a sandbox image file, retries when busy and reports leftovers.
- Documentation: README (recursive entries, external commands, test description, PATH note for root crontabs), `configs/config-example.toml` and `configs/config.example.md` comments, `configs/datasets.example.txt` (adds a `tank/vm: -r` example line), `commented_code_map.md`, help epilog, `dist/README.md`, `PACKAGE_MANIFEST.md`, `VERIFICATION.md`, `manifest.sha256`.
- Rebuilt `dist/SnapBeforeWatchTower` with the unchanged spec and pinned PyInstaller 6.22.3 / Paho MQTT 2.1.0.

## Branch history alignment — 2026-12-04

- Merge main into SnapBeforeWatchTower-Next to reconnect their histories. Main already contains the same files as the parent of the latest Next build update; preserve the newer venv instructions, shared dependencies.txt pins, ignore rules and verified executable when resolving conflicts.
- Regenerate checksums and rerun the regression and CLI checks. Application source, binary and version 0.0.20 remain unchanged; this merge creates no new application release or tag.

## Unreleased build workflow — 2026-12-02

- Add `dependencies.txt` with pinned PyInstaller and Paho MQTT dependencies. Keep `requirements-build.txt` as a compatibility include and make the existing build helper install from the shared dependency list.
- Document a complete manual Python 3 venv build, including activation, dependency installation, isolated PyInstaller work/cache paths, executable checks, deactivation and optional temporary-file cleanup. Preserve the automated helper and its cleanup/output checks.
- Ignore `.venv/` and `venv/` alongside the existing temporary build directories. Explicitly allow the deliverable `dist/SnapBeforeWatchTower` while excluding other generated dist files.
- Rebuild and verify the Linux x86_64 executable from the latest Next source. Application code and its 0.0.20 version are unchanged; no new application release or tag is created by this build-workflow commit.
- Update the code map, executable build notes, verification and file checksum/manifest records. This Git checkout uses canonical `VERSIONING.md`; historical entries describing a lowercase compatibility copy describe earlier ZIP contents, not a second file in the current Git tree.

## 0.0.20 — 2026-10-27

### One JSON completion channel and an independent shared-credential live channel

- Increment 0.0.19 to 0.0.20, exactly one patch step. Preserve prior history, file layout, private-file ignore rules, disclaimers, commands, scheduling, job exit codes, storage/safety logic and HA topics.
- Make MQTT_JSON_Status the sole completion-report enable; LiveMQTTEnabled independently enables live sensors/events. Both use one canonical broker_address/broker_port/mqtt_username/mqtt_password/MQTTTLS/certificate configuration. SendMQTTOnSuccess controls only successful completion messages; failures report whenever completion is enabled. Omitted channel enables default false and success reporting defaults true when completion is enabled.
- Remove duplicate public MQTT enabled/on_success/host/port/topic/username/password/tls/title options. Reject old names, even while disabled, with explicit canonical replacement guidance before job work. Keep private normalized worker fields internally so existing bounded transports can be reused, not duplicated. [mail] switches and every other config section remain unchanged.
- Pass the single [mqtt] table directly into validation, keep [report].title as an independent mail/friendly fallback, and label startup policy logs with the actual canonical switches. Preserve literal shared credentials, verified TLS/certificate paths, completion topic/QoS/timeouts and live transport semantics.
- Reuse one RunReporter.completion_payload builder for finalization and completion. Each sent message is one standalone typed success/failure object; never copy the demonstration wrapper, Syncerate job ID, destination pairs or exit code. Keep actual app exit codes and distinct failing child codes.
- Add this dataset-based app's planned_datasets/failed_datasets/skipped_datasets extensions from actual configured entries and observed outcomes, independently of live preview. Preserve duplicate entries using item_id. Use captured command stderr/real exception reasons and no invented destination. Generic build_payload/MQTTReporter stay free of dataset-specific sections. Move current-item failure finalization outside the live-only branch so completion-only interrupted/fatal jobs remain accurate.
- Replace config/example comments with the single canonical 22-key MQTT table (36 keys across all sections), preserving the prior canonical topic and every retained setting/non-MQTT value. Update module usage, README, optional dependency comment, code map and binary docs; preserve the existing HA automation/card schema and behavior.
- Update existing test fixtures to use canonical settings without removing regression cases; add duplicate-key migration rejection, all-four-mode shared-credential checks, and completion-only actual dataset diagnostics tests. Rebuild the standalone executable with the same dependency pins, and refresh clean ZIP/checksum/manifest/verification deliverables.

## 0.0.19 — 2026-10-27

### Requested private-file removal and folder layout

- Increment 0.0.18 to 0.0.19, exactly one patch step. Preserve all prior release entries and both disclaimer sections unchanged.
- Remove distributed config.toml and two host-specific dataset-list files (names redacted in 0.0.23) as explicitly requested. The private datasets file was already absent; keep it absent. Ignore config.toml, datasets, both original host-list names and their lowercase spellings. Earlier release archives are preserved.
- Move config-example.toml, config.example.md and datasets.example.txt into configs/. Add .gitignore exceptions for the directory and these examples so the broad config* privacy rule does not hide them. Keep every one of the 45 TOML setting values and all MQTT topics unchanged.
- Move mqtt_report.py and mqtt_reporting.py into modules/, add the minimal modules/__init__.py package marker, and update the root CLI/tests to qualified package imports. Preserve SnapBeforeWatchTower.py as the root command entry point, with the same source log location, CLI flags and config path resolution.
- Adapt the completion adapter's sibling import for both package/frozen execution and direct absolute-path source worker execution. Preserve source/frozen worker commands, credentials-on-stdin, bounded transport, completion/live independence, payloads and job logic.
- Update existing tests to load configs/config-example.toml and patch the qualified module imports; no existing regression case is removed. Update README, configuration comments/reference, code map and binary documentation for the current layout and private-file setup. Keep usage instructions in modules/mqtt_reporting.py.
- Rebuild the standalone executable at its existing dist path using the unchanged spec and pinned dependency versions. Refresh package/verification/hash manifests; explicitly record approved removals and five moves, and retain all other original necessary files. No cache, bytecode, build state, private runtime file or temporary material is packaged.

## 0.0.18 — 2026-10-27

### MQTT template integration

- Increment 0.0.17 to 0.0.18, exactly one patch step. Preserve prior history, disclaimers, original files and all storage/job commands, retention/continuation policies, root requirement, application exit behavior and external scheduling.
- Add the supplied `mqtt_reporting.py`, adapted to generic `record_item` outcomes and explicit job_type/item_unit. Keep its usage instructions in the module and settings/install notes in config/YAML comments. Do not copy the template's two sample JSON files; no JSON config/state/cache/log files are introduced.
- Keep `mqtt_report.py` as the existing app adapter and bounded completion publisher. Normalize supplied option names into the validated legacy broker/TLS/auth/topic settings; explicit new aliases override matching legacy settings. Old-only configs keep their previous topic/enables/success policy. Completion and live enables are independent, including dry-run live previews. Preserve verified TLS, certificate paths, QoS, completion timeout, credential-safe stdin workers and non-masking reporting failures.
- Upgrade final JSON to matching friendly name/title, stable job=SnapBeforeWatchTower, status=success/failure, real boolean success/warning/dry_run, integer process exit_code, error/stderr strings, run_id/timestamp/host. Preserve version/command/comment/finished_at extensions. Keep warning log text in warning_detail; use actual captured child stderr only (latest 4000 characters). Preserve the latest failing child's return code/command separately; uncaught job exceptions still produce the original process code 1. SystemExit codes and KeyboardInterrupt 130 stay meaningful.
- Add a ContextVar observer and small hooks after existing child commands, plus coordinator hooks around existing dataset processing. No child command or retention selector is duplicated. Track real/planned snapshot actions and attempted dataset entries; preserve duplicate lines with distinct item IDs. Keep generic successful_items/failed_items/skipped_items and counts separate from completed/total. Mark unattempted entries skipped on abort; unknown totals/bytes/rates/percentages remain null and finish never forces 100%.
- Keep live discovery identities unique by host/job/config path or a unique explicit override, configurable manufacturer and stable status/last_result role markers. Heartbeats expire; live state/events are non-retained, last_result/discovery retained. Stop/cancel background sends before a bounded final result send, avoiding lost final packets on short runs. Interrupts/incomplete runs/lost heartbeats do not fabricate success.
- Add the supplied Markdown `homeassistant/live-preview-card.yaml` with generic labels, ZFS snapshot counters, item outcome reasons/stderr/runtime/heartbeat/retained history, manufacturer discovery and role-based renamed sensor handling. Hide unmeasured transfer sections and distinguish a stale newer run from historical results.
- Add the supplied `homeassistant/success-failure-automation.yaml`, preserve this project's existing completion topic, validate typed status/success/exit agreement, bound Pushover title/message lengths and include warnings, errors and stderr. Ignore dry-runs before any real notification/sequencing action. Keep the original HA filename with the same bounded, typed, dry-run-guarded completion logic; no installation or notification is performed here.
- Add safe full `config.toml` because the input has only config examples; merge [mqtt] options while preserving every non-MQTT setting and original legacy topic. Update both existing config references with all options and placeholder credentials. Keep private-config gitignore protection.
- Update README for current behavior, extend the code map, keep both version histories identical, rebuild the existing standalone executable with pinned dependencies, and refresh verification/manifests/checksums. Add regression coverage for schema types, aliases, independent modes, real harmless child stderr, dataset and generic item behavior, failure/abort/continuation/interrupt/dry-run progress, bounded broker failure workers, TLS, discovery roles/identity, heartbeat/events, and offline YAML/card/Pushover behavior.

## 0.0.17 — 2026-10-27

### Code and validation

- Advance 0.0.16 to 0.0.17, exactly one patch step; keep the 99-to-next-minor rollover policy.
- Require `[application].command` to be a string before set membership, so TOML arrays/inline tables produce the existing controlled validation error instead of an unhandled TypeError. Valid commands and their behavior stay the same.
- Reuse `parse_older_than()` for duration and cutoff-range validation. Catch integer-conversion/duration overflow and reject a cutoff earlier than Python year 1 as `argparse.ArgumentTypeError`; the loader converts this into a configuration error and CLI exit 2 before any Docker/snapshot work, logging or reporting. Keep days/weeks/30-day months and all ordinary retention rules unchanged.
- Add `-h`/`--help` and `--version` to `build-pyinstaller.sh` before any cleanup or installation. Require informational options to be used alone; unknown/combined arguments exit 2. Read the source version with Python AST, without importing the app or duplicating the version number. Preserve the no-argument build recipe and output checks unchanged.
- Add two configuration-boundary regression tests, update the exact CLI version assertion, and use `app.__version__` in existing MQTT fixtures instead of stale release literals. No dependency/schema/payload changes.

### Documentation and delivery

- Keep README about current usage: identify current release, explain every build option and its no-work behavior, describe range/type errors and configuration-report limits, and clarify that the preserved Home Assistant example uses Pushover actions despite its filename.
- Update all configuration examples for the validated age range and string command; preserve every setting and dry-run/disabled-notification defaults.
- Update `commented_code_map.md` for the parser/loader/build interface and both tests; correct Docker failure distinctions and explain Home Assistant action requirements.
- Preserve both supplied disclaimer sections verbatim, `SAFETY.md`, original dataset lists, `.gitignore`, dependency pins, PyInstaller spec, Home Assistant YAML, and all original project paths. Preserve the entire prior history and keep `versioning.md` byte-identical to `VERSIONING.md`.
- Rebuild the existing standalone executable from the current source using the pinned PyInstaller/Paho versions; document build platform and test limits in `dist/README.md` and `VERIFICATION.md`.
- Refresh `PACKAGE_MANIFEST.md`, `manifest.sha256`, and `VERIFICATION.md` against the actual supplied 25-file 0.0.16 archive. Deliver a clean full-project ZIP, checksum, and verification report; exclude all runtime/build/cache/bytecode/temp files. No project file is added or removed in this release.

## 0.0.16 — 2026-10-26

### Run name in report metadata and email body

- Increment 0.0.15 to 0.0.16, exactly one patch step.
- Add optional `[report].name` using the existing lowercase report table. Names must be single-line strings without NUL; strip surrounding whitespace. Empty/omitted names preserve the prior mail/MQTT fallbacks. Comment content remains unmodified after TOML decoding.
- Extend `load_report_settings()` to validate `name` using the existing report-field validation and return `(prefix, title, name, comment)`. Extend `load_app_config()` with `args.report_name` independently of title/comment and without requiring MQTT.
- Pass the name from `main()` into `RunReporter`, and from `run()` into every existing mail call: success, non-root refusal, missing datasets, aggregate list/destroy failures, and fatal errors.
- Append optional `name` parameters to `MailTo()`, `build_payload()`, and `RunReporter.__init__()` so existing positional parameters retain their meaning.
- `MailTo()` puts the name at the beginning of the email body, followed by the existing comment and then outcome/logs. A missing name uses the existing title/basename heading. Preserve the success/failure email subject; neither name nor comment is added to it.
- `RunReporter` stores and forwards the name; `build_payload()` uses it for MQTT `name` and `job`, falling back to MQTT title if empty. MQTT `title` remains independently controlled by `[report].title`/`[mqtt].title`; comment remains its own JSON field.
- Extend `--help` to describe `[report].name`, comment placement, title fallback, and unchanged email subjects. Public flags remain `-c`, `-h`/`--help`, and `--version`.
- Update the Home Assistant example to display payload `name` before comment, with legacy `title`/`job` fallbacks. Keep MQTT topic, success/failure branching, dry-run display, and notification actions intact.
- Preserve all snapshot naming, retention, dataset processing, root enforcement, dry-run safety, failure continuation, notification-selection rules, worker credential isolation, timeout, TLS and transport behavior. No new operational commands are added.

### Tests, documentation and delivery

- Add four tests: optional/trimmed/Unicode name loading with MQTT disabled; actual email-body order with unchanged subjects and attachments; name/title independence and MQTT legacy fallback; reporter name propagation for live/dry-run success/failure.
- Extend the existing combined coordinator test to cover all five mail outcomes with distinct title/name/comment. Extend invalid-field tests to reject name type/newline/CR/NUL errors before operations, shipped-example coverage to include `name`, CLI-help assertions, JSON/worker name round-trip checks, and legacy empty-name defaults.
- Update CLI and MQTT version fixtures to 0.0.16. All 67 offline tests pass. Run Python/spec compile checks, shell syntax checks, and source/frozen CLI/private-worker smoke checks.
- Complete loadable/readable configuration examples and README usage with all 28 options, email layout, independent MQTT title, fallbacks and lowercase TOML spelling. Keep README focused on current usage and preserve the requested disclaimer verbatim.
- Update `commented_code_map.md` for every changed function signature, return shape, metadata path, new/expanded test, and Home Assistant name fallback.
- Keep this file and lowercase `versioning.md` identical. Update `VERIFICATION.md`, `dist/README.md`, `PACKAGE_MANIFEST.md`, and the per-file checksum manifest.
- Rebuild the existing Linux x86_64 executable with the unchanged pinned build script/spec; `--version` reports 0.0.16. Preserve all 25 previous-release paths and all 23 original-archive paths. No project file is added or removed in this release.
- Deliver a clean full-project ZIP, excluding build environments/work/cache, logs, Python bytecode, and temporary files. Verify CRC, exact paths, executable modes, hashes and tests again from fresh extraction. Live ZFS/Docker/mail/MQTT/Home Assistant integration and cross-platform binary compatibility remain untested.

## 0.0.15 — 2026-10-26

### Code and test changes

- Advance the application from 0.0.14 to 0.0.15 (one patch step, with the existing 99-to-next-minor rollover rule retained).
- Fix the aggregate `DatasetCommandFailuresError` failure-mail branch in `run()` to forward `log_prefix`, `report_title`, and `report_comment` to the existing `MailTo()` helper. This selects the configured job's attachments and preserves its heading/multiline comment on that failure path.
- Align the existing mail-call keyword indentation without changing other mail behavior.
- Remove only the incomplete `pick_log_folder()` definition immediately overwritten by the active definition. Retain the active fixed-directory helper, its compatibility parameter, and every original active function/class. Correct the stale run comment about a temporary fallback.
- Correct CLI help to describe the existing frozen `dist/` parent-project log location and no-fallback policy. Keep `-c`, `-h`/`--help`, and `--version` as the public interface.
- Repair the existing test `write_config()` helper by declaring optional `logging_settings` and `report` parameters; previously its undefined variables/unrecognized keywords caused 13 baseline errors across 62 discovered tests.
- Update all MQTT test version samples (including inconsistent 0.0.16 samples) and CLI version assertions to 0.0.15.
- Add `test_shipped_example_covers_every_supported_setting_and_safe_defaults()` and its `tomllib` import. The full 63-test offline suite passes, including the existing combined success/failure/root-refusal metadata regression.
- Preserve snapshot naming/selection, age/count retention, dry-run mutation suppression, root enforcement, continuation/final-failure rules, and notification selection. `mqtt_report.py` remains byte-for-byte unchanged.

### Documentation and release files

- Complete `config-example.toml` and `config.example.md` with `[logging].prefix`, `[report].title`, and `[report].comment`; document all 27 options across five sections, fallback/precedence, validation, and TOML newline rules.
- Update README usage for these settings, actual log locations, all commands, config permissions, MQTT comment payload, email selection, Docker launch failures, and retained host-specific dataset lists. Keep release history out of README.
- Expand `commented_code_map.md` to cover every application/test function and method, private/frozen workers, build/shell/spec commands, all supporting files, and their purpose. Remove descriptions of nonexistent fallback/probe logic.
- Preserve the requested disclaimer block verbatim in README and the unchanged `SAFETY.md`.
- Keep this complete uppercase history and add an identical lowercase `versioning.md` compatibility copy, satisfying both requested spellings without removing the original file. Verify the copies remain identical.
- Rebuild `dist/SnapBeforeWatchTower` with the unchanged pinned PyInstaller/Paho recipe; the executable now reports 0.0.15. Build host: Linux x86_64, Python 3.14.4, glibc 2.43. Compatibility with other hosts is not certified.
- Update `dist/README.md` with binary version/platform and target-build guidance; replace stale `VERIFICATION.md` with measured results and limits.
- Add `PACKAGE_MANIFEST.md`, comparing every original path/content against the final project; regenerate `manifest.sha256` from actual delivered files because the supplied manifest was stale.
- Preserve all 23 original file paths, including both host-specific dataset lists and the rebuilt executable. Add only `PACKAGE_MANIFEST.md` and `versioning.md` (25 delivered files total).
- Package the complete project into a clean ZIP with executable permissions; exclude Python bytecode, caches, generated build work, virtual environments, logs, and temporary files. Verify CRCs, exact file paths, hashes, original-path preservation, and a fresh extraction.

## 0.0.14 — 2026-10-02

### Isolate all generated PyInstaller build state

- Bump the application version from 0.0.13 to 0.0.14 so source/frozen `--version` and MQTT release metadata identify this packaging release.
- Keep the final `dist/` contract unchanged: exactly `dist/README.md` and `dist/SnapBeforeWatchTower` are permitted after a successful build; every other normal or hidden entry remains a build error.
- Replace the generated project-level `.venv-build/` and `build/` locations with one fixed `.build-pyinstaller/` workspace. Its `venv/`, `pip-cache/`, PyInstaller `work/`, and PyInstaller `config/` subdirectories contain all generated build state.
- Pass explicit PyInstaller `--workpath` and `--distpath` values and `PYINSTALLER_CONFIG_DIR`, keeping PyInstaller intermediates/cache/config outside `dist/` and outside the project root.
- Make the build script remove old `.build-pyinstaller/`, legacy `build/`, and legacy `.venv-build/` state before each build, then recreate the isolated workspace from scratch.
- Add `.build-pyinstaller/` to `.gitignore`; retain the legacy `build/` and `.venv-build/` ignore rules so stale artifacts from older versions are never accidentally committed.
- Preserve runtime logs outside project `dist/` and preserve all ZFS, retention, dry-run, continuation, Docker, mail, MQTT, Home Assistant, and safety behavior unchanged.

### Tests, documentation, and packaging

- Keep the 50-test offline application regression suite and update version fixtures to 0.0.14.
- Re-run shell syntax, Python compile, public CLI help/version, TOML/config documentation, manifest, and controlled build-layout checks.
- Update README.md, `config.example.md`, `commented_code_map.md`, `dist/README.md`, and `VERIFICATION.md` to document the isolated gitignored build workspace and strict two-file `dist/` output.
- Keep the source release free of `.build-pyinstaller/`, legacy build output, bytecode, caches, backups, and temporary files.

## 0.0.13 — 2026-10-02

### Allow the tracked dist README beside the executable

- Bump the application version from 0.0.12 to 0.0.13 so source/frozen `--version` and MQTT release metadata identify this packaging release.
- Restore `dist/README.md` as the one permitted non-executable file in the final `dist/` directory. It documents the standalone executable path and bundled-vs-external requirements.
- Change `build-pyinstaller.sh` so each build removes the previous PyInstaller `build/` directory and cleans every normal/hidden `dist/` entry except the tracked `README.md` before building.
- Change the post-build assertion so `dist/` must contain **exactly two entries**: `SnapBeforeWatchTower` and `README.md`. Any other normal or hidden file/directory causes the build to fail.
- Restore the `.gitignore` exception for `dist/README.md` while keeping all other `dist/*` output ignored.
- Keep runtime logs outside project `dist/`, so normal execution does not add a third entry.
- Preserve all ZFS, retention, dry-run, continuation, Docker, mail, MQTT, Home Assistant, and safety behavior unchanged.

### Tests, documentation, and packaging

- Keep the 50-test offline application suite and update version fixtures to 0.0.13.
- Re-run shell syntax, Python compile, public CLI help/version, TOML/config documentation, and controlled build-layout checks.
- Update README.md, `config.example.md`, `commented_code_map.md`, and `VERIFICATION.md` to describe the two-entry `dist/` contract.
- Final source package restores the 0.0.11 `dist/README.md` path while preserving every 0.0.12 project file.

## 0.0.12 — 2026-10-02

### Clean single-artifact PyInstaller output

- Bump the application version from 0.0.11 to 0.0.12 so source/frozen `--version` and MQTT release metadata identify this packaging release.
- Change `build-pyinstaller.sh` so every build deletes both `build/` and `dist/`, recreates an empty `dist/`, builds the one-file executable, smoke-tests it, and then fails unless `dist/SnapBeforeWatchTower` is the **only** entry in `dist/`. Hidden files and directories are included in this check.
- Remove the 0.0.11-generated `dist/README.md`; no documentation, dependencies, logs, helper files, or other artifacts are intentionally placed in `dist/`.
- Remove the `.gitignore` exception for `dist/README.md`; all `dist/*` content is now generated build output.
- Adjust `runtime_base_dir()` so a frozen executable launched from a directory literally named `dist` writes persistent root-run logs to the project-level `logs/` directory instead of creating `dist/logs/`. A frozen executable deployed elsewhere continues to use its executable directory as the persistent base; source behavior and the non-root `/tmp/SnapBeforeWatchTower` fallback are unchanged.
- Preserve the one-file PyInstaller spec, bundled Paho MQTT worker design, TOML interface, ZFS safety/retention behavior, dry-run behavior, continuation policies, and mail/MQTT reporting rules.

### Tests, documentation, and packaging

- Add regression coverage for the new frozen `dist/` log-base rule and retain coverage for frozen execution outside `dist`; the offline suite is now 50 tests.
- Update README.md, `config.example.md`, `commented_code_map.md`, and `VERIFICATION.md` so the current build contract explicitly states that `dist/` must contain only `SnapBeforeWatchTower`.
- Keep the final source ZIP free of generated `dist/` content, `.venv-build`, PyInstaller `build/`, bytecode, caches, backups, and temporary files. The build script creates `dist/` locally when run.
- The hosted verification environment still lacks a locally installable PyInstaller/Paho toolchain, so an actual ELF build is not claimed. The build-layout contract is instead checked statically and with a controlled stub-build harness in addition to the application regression suite.

## 0.0.11 — 2026-10-02

### PyInstaller standalone build

- Bump the application version from 0.0.10 to 0.0.11 so source and frozen `--version`/MQTT metadata identify this build-support release.
- Add `SnapBeforeWatchTower.spec` as a one-file PyInstaller recipe and explicitly collect every `paho` submodule so the optional MQTT implementation is present in frozen builds even though Paho is imported dynamically.
- Add `requirements-build.txt` with pinned `pyinstaller==6.22.3` and `paho-mqtt==2.1.0` build dependencies. The source-only MQTT requirement remains separately documented in `requirements-mqtt.txt`.
- Add `build-pyinstaller.sh`. It creates/uses `.venv-build`, installs the build requirements, removes stale `build/` and `dist/` output, builds `dist/SnapBeforeWatchTower`, then smoke-tests the frozen executable with `--help` and `--version`.
- Add `dist/README.md` to document the required final output path. Update `.gitignore` so generated `dist/*` artifacts remain ignored while that documentation file stays trackable.
- Add `runtime_base_dir()` so a PyInstaller one-file executable stores persistent root-run logs beside the executable instead of inside PyInstaller's temporary extraction directory. Source execution keeps the existing script-directory log location; non-root execution keeps the `/tmp/SnapBeforeWatchTower` fallback.
- Make frozen MQTT publishing re-execute the same standalone binary with a private `--mqtt-publish-worker` switch. The private worker is accepted only when `sys.frozen` is set; normal source/public CLI behavior remains unchanged. MQTT configuration, payload, and credentials remain on stdin rather than argv.
- Keep the source-mode MQTT worker unchanged: source runs continue to launch `mqtt_report.py --publish` with the same bounded timeout and secret-safe exception-class diagnostics.
- Preserve all ZFS snapshot/retention, dry-run, continuation, mail/MQTT success/failure selection, root-enforcement, and configuration behavior.

### Tests, documentation, and packaging

- Add regression coverage for frozen runtime-directory selection, the frozen private MQTT-worker entry point, and frozen MQTT child-process argv/stdin behavior.
- Update the existing test fixtures/version assertions to 0.0.11; the offline regression suite is now 49 tests.
- Update README.md and `config.example.md` with source-vs-standalone dependency guidance, build instructions, the `dist/SnapBeforeWatchTower` path, frozen log location, and frozen MQTT worker behavior. README remains current-usage documentation only.
- Update `commented_code_map.md` for every new function/test/build file and explain why the frozen worker/log-directory changes are required.
- Keep build caches, `.venv-build`, bytecode, and generated PyInstaller `build/` output out of the final source/release archive.
- The hosted build sandbox used for this release could not resolve/reach PyPI and did not have PyInstaller/Paho preinstalled, so the actual Linux binary could not be generated here. The release contains the complete pinned build recipe and required `dist/` target layout; this limitation is recorded in `VERIFICATION.md` rather than claiming an unperformed binary test.

## 0.0.10 — 2026-10-02

### Application code and notification delivery diagnostics

- Bump the application version from 0.0.9 to 0.0.10 so `--version` and MQTT release metadata identify this notification-diagnostics release.
- Preserve the 0.0.9 notification selection rules: a successful live or dry-run execution sends mail/MQTT only when that channel is enabled and its own `on_success=true`; failures still report whenever the channel is enabled regardless of `on_success`.
- Add a startup notification-policy log line showing `dry_run`, whether mail/MQTT are enabled, and the two `on_success` values without logging recipients, broker credentials, or MQTT passwords. This makes it immediately visible whether success reporting was actually enabled in the loaded TOML.
- Make `MailTo()` and `WasMailSent()` return a boolean transport result. A successful local `mail` exit returns `True`; a nonzero exit returns `False`, records the exit code/stderr, and lets the caller state explicitly that the success-mail attempt failed. Notification transport failure still does not replace the underlying ZFS/dry-run result.
- Add explicit success-mail attempt logging before invoking the local mail command and explicit suppression logging when mail is enabled but `[mail].on_success=false`.
- Add explicit MQTT publish-attempt logging before the bounded worker is launched and preserve the existing published confirmation message on success.
- Add `MQTTPublishError`, a parent-side error that carries only a sanitized MQTT worker exception-class reason. The child process now writes only `type(exc).__name__` on failure, never exception text, credentials, or request JSON. The parent can therefore distinguish failures such as `ConnectionRefusedError` while keeping secrets out of logs.
- Keep MQTT report failures and timeouts non-masking: they are logged, but they do not alter the original snapshot/dry-run exit outcome.
- Correct the stale `requirements-mqtt.txt` comment: Paho is required whenever `[mqtt].enabled=true`, including dry-run reporting.
- No ZFS snapshot creation/destruction, retention selection, continuation policy, Docker behavior, root enforcement, TOML setting, MQTT payload contract, QoS/retain/TLS/auth behavior, or Home Assistant automation behavior was changed.

### Tests, documentation, and packaging

- Add a full `main()` regression proving that one successful `dry_run=true` execution with both mail and MQTT enabled and both `on_success=true` attempts both success reports in the same run. This closes the coverage gap where 0.0.9 tested those channels only in separate unit paths.
- Add regression coverage for mail helper delivery-result propagation, sanitized MQTT worker failure reasons, and credential-safe MQTT failure logging.
- Update README.md with current notification delivery diagnostics and troubleshooting behavior; keep it free of release history.
- Update `config.example.md`, `commented_code_map.md`, `requirements-mqtt.txt`, and `VERIFICATION.md` so documentation matches the actual dry-run notification behavior and diagnostics.
- Package the complete project with the same 15 project paths as 0.0.9 and exclude caches, bytecode, backups, build artifacts, and temporary files.

## 0.0.9 — 2026-10-02

### Application code and failure-continuation behavior

- Bump the application version from 0.0.8 to 0.0.9 so `--version` and MQTT release metadata identify this behavior release.
- Add `[application].continue_on_missing_dataset` as a boolean continuation policy. `true` records an explicitly nonexistent configured ZFS dataset and continues with the next configured dataset; `false` stops immediately. Both paths remain overall failures and therefore use enabled mail/MQTT failure reporting.
- Add `[application].continue_on_other_failures` as a separate boolean policy for any other checked per-dataset `zfs list` or `zfs destroy` `CommandError`. `true` records the failure and continues with the next configured dataset; `false` stops immediately.
- Default both new settings to `true` when omitted so existing 0.0.8-style TOML files retain the previous missing-dataset continuation behavior and adopt the requested per-dataset list/destroy continuation behavior without becoming invalid.
- Add `DatasetCommandFailuresError` to preserve an overall failure result after one or more `continue_on_other_failures=true` continuations. It records affected datasets and can include missing datasets already seen in the same run.
- Add `is_checked_zfs_list_or_destroy_error()`, `remember_dataset_command_failure()`, and shared `handle_dataset_command_failure()` so create/delete loops use one classification/policy implementation rather than duplicating continuation logic.
- Keep missing-dataset detection deliberately narrow: only ZFS stderr containing `dataset does not exist` or `no such pool or dataset` enters the missing-dataset policy.
- Keep `continue_on_other_failures` deliberately narrow: it applies only to checked `zfs list`/`zfs destroy` failures raised through `run_cmd()`. Non-missing `zfs snapshot` failures remain immediately fatal, as do configuration, root, dataset-file/input, and other global failures.
- Preserve end-of-run failure semantics for all recorded continuations. Remaining configured datasets and normal log cleanup run when continuation is enabled, then the process still raises a failure so MQTT reports `status=failure` and enabled mail sends failure mail.
- Add dedicated failure-mail wording/subject for continued list/destroy failures and correct missing-dataset mail wording so `continue_on_missing_dataset=false` says the run stopped immediately instead of claiming later datasets were processed.
- Keep dry-run notification behavior unchanged from 0.0.8: failures report when mail/MQTT is enabled regardless of `on_success`, while success reports still require the channel's `on_success=true`.
- No snapshot naming, managed-snapshot selection, retain-count/age calculation, actual `zfs destroy` target selection, Docker digest policy, MQTT QoS/retain/TLS/auth/timeout behavior, mail command construction, or root enforcement was changed.

### Configuration, documentation, tests, and packaging

- Add both continuation settings to `config-example.toml` with the requested explanatory comments and explicit `true` values.
- Update `README.md` and `config.example.md` for current 0.0.9 behavior, including defaults, exact continuation boundaries, final failure/report behavior, and the distinction between missing-dataset, list/destroy, snapshot-create, and global failures.
- Update `commented_code_map.md` for every new class/function/policy path and the expanded regression suite.
- Update MQTT test fixture version strings from 0.0.8 to 0.0.9.
- Extend tests for both boolean settings, backward-compatible omitted-key defaults, invalid types, missing-dataset continue/stop behavior, `zfs list`/`zfs destroy` continue/stop behavior, failure mail, and proof that unrelated snapshot-create failures remain immediately fatal.
- Refresh `VERIFICATION.md` and package the complete project as a clean ZIP with no Python bytecode/cache/build/temp artifacts.

## 0.0.8 — 2026-10-02

### Application code and notification behavior

- Bump the application version from 0.0.7 to 0.0.8 so `--version` and MQTT release metadata identify this behavior release.
- Add `[mqtt].on_success` with default `false`, mirroring `[mail].on_success`. When MQTT is enabled, `on_success=true` publishes successful run reports; `on_success=false` suppresses only successful reports.
- Keep failure reporting independent from success reporting: when mail or MQTT is enabled, failures are reported regardless of that channel's `on_success` value. Mail and MQTT keep separate switches, so either channel can be success-enabled independently.
- Apply the same notification policy during `dry_run=true`. Successful dry-runs are reported only when the corresponding channel's `on_success=true`; failed dry-runs still report when the channel is enabled. MQTT is no longer globally suppressed during dry-run.
- Add `dry_run` boolean to every published MQTT payload so Home Assistant/other consumers can distinguish preview and live reports without changing the existing `success`/`failure` status contract.
- Mark dry-run mail subjects and success/failure introductory text explicitly as `DRY-RUN`.
- Require the Paho MQTT dependency whenever MQTT is enabled, including dry-run, because a failed dry-run must still be able to publish a failure report.
- Preserve ZFS snapshot naming, snapshot/list/destroy safety, retention selection, count/age rules, Docker dry-run suppression, root enforcement, missing-dataset continuation/final-failure behavior, mail transport, MQTT QoS/retain/TLS/auth/timeout behavior, and report-failure non-masking behavior.

### Configuration, documentation, tests, integration, and packaging

- Add `[mqtt].on_success = false` to `config-example.toml` and `config.example.md`, and document the identical real/dry-run success/failure policy for mail and MQTT.
- Update README.md with the current notification rules, a compact result matrix, the new MQTT payload `dry_run` field, Paho requirements for dry-run MQTT, and explicit dry-run mail behavior.
- Update `commented_code_map.md` for the MQTT success gate, dry-run reporting, payload field, dependency behavior, and new regression tests.
- Update the supplied Home Assistant automation to read `dry_run` from the MQTT payload and show `Mode: DRY-RUN` or `Mode: LIVE` in success/failure Pushover messages.
- Extend tests for mail success/failure behavior in dry-run, MQTT success gating in real and dry-run runs, MQTT failure reporting despite `on_success=false`, dry-run payload metadata, and Paho dependency validation for both real and dry-run MQTT.
- Refresh `VERIFICATION.md` and package the complete project as a clean ZIP with no cache, bytecode, build, or temporary artifacts.

## 0.0.7 — 2026-10-02

### Application code and behavior

- Bump the application version from 0.0.6 to 0.0.7 so `--version` and MQTT release metadata identify this maintenance release.
- Restore standard `-h`/`--help` through `argparse` and add public `--version`. Both informational flags exit before TOML loading, root checks, logging setup, ZFS/Docker/mail work, or MQTT reporting.
- Keep `-c CONFIG` as the only operational CLI input. Create/delete mode, dataset file, retention, dry-run, mail, and MQTT settings remain TOML-only; retired operational flags are not restored.
- Add CLI help epilog text that explicitly tells users operational settings belong in TOML.
- Preserve snapshot naming, retention selection, managed-name filtering, missing-dataset continuation/final-failure behavior, Docker digest semantics, root enforcement, mail behavior, MQTT payload/publish behavior, and dry-run safety boundaries unchanged.

### Documentation, tests, safety, and packaging

- Update README.md for current behavior only with the complete public CLI (`-c`, `-h`/`--help`, `--version`), examples, and the requested disclaimer/liability text.
- Replace the older `SAFETY.md` disclaimer wording with the requested disclaimer/liability text while retaining a SnapBeforeWatchTower-specific warning about destructive snapshot/log deletion and the no-license notice.
- Update `config-example.toml` comments and `config.example.md` so the loadable example/reference mention help/version and continue to document every TOML setting.
- Update `commented_code_map.md` for the public help/version behavior, new CLI regression tests, disclaimer file role, and `.gitignore` behavior.
- Update CLI regression coverage: help must describe every public flag; version must report 0.0.7 without configuration; missing config and retired operational flags must still fail cleanly.
- Update MQTT regression fixture version strings from 0.0.6 to 0.0.7.
- Correct `.gitignore` so the broad private `config*` rule explicitly unignores the shipped `config-example.toml` and `config.example.md` files, and fix the malformed `datasets.example.txt` negation rule, matching the documented intent and keeping all shipped examples trackable.
- Refresh `VERIFICATION.md` after compile, regression, CLI, config-example, documentation, manifest, and clean-package checks.
- Preserve every project path from the supplied 0.0.6 archive and add no new project path.

## 0.0.6 — 2026-09-25

### Application code and behavior

- Bump the application version from 0.0.5 to 0.0.6 so MQTT release metadata identifies this behavior release.
- Add `MissingDatasetsError` as an aggregate final failure used only after the script has processed all remaining configured datasets and normal log cleanup following one or more missing-dataset errors.
- Add `is_missing_dataset_error()` to classify captured ZFS stderr conservatively. It recognizes `dataset does not exist` and `no such pool or dataset`; unrelated ZFS errors are not continuable.
- Add `remember_missing_dataset()` to record each missing dataset once and log that processing will continue with later datasets.
- In `create` mode, catch missing-dataset failures from both `zfs snapshot` (`subprocess.CalledProcessError`) and retention `zfs list` (`CommandError`) around each dataset. Skip only that dataset, continue later datasets, then run normal log cleanup.
- In `delete` mode, catch the same missing-dataset condition from the per-dataset snapshot listing, continue later datasets, then run normal log cleanup.
- After remaining work finishes, raise `MissingDatasetsError` so the process still has a failure outcome. Failure mail is sent when mail is enabled, with a dedicated `SnapBeforeWatchTower FAILED - missing dataset` subject and introductory text naming the reason. `on_success=true` does not cause an additional success mail for this run.
- Preserve the MQTT schema and Home Assistant contract: no new status/event is introduced. Missing-dataset runs publish `status: "failure"`, `exit_code: 1`, and keep `warning: false`; the existing `error` field now names the missing dataset(s) and says `dataset does not exist`, while `stderr` retains bounded current-run error detail.
- Preserve the immediate-abort safety behavior for every non-missing ZFS error such as permission failures. No retention selection, snapshot naming, destroy safety, Docker behavior, root enforcement, TOML schema, MQTT publish/QoS/retain/TLS behavior, or dry-run mutation boundary is changed.

### Documentation, tests, integration, and packaging

- Update README.md for current behavior only: missing-dataset continuation, final failure/mail behavior, unchanged MQTT success/failure contract, and the distinction between continuable missing datasets and immediately fatal unrelated ZFS errors.
- Update `config-example.toml` and `config.example.md` to describe the missing-dataset behavior without adding any new configuration setting. All existing settings and the single public `-c CONFIG` option remain unchanged.
- Update `commented_code_map.md` for the new exception/helpers, run coordination, and regression tests.
- Add regression coverage for exact missing-dataset stderr classification, create-mode continuation plus failure mail, delete-mode continuation, unrelated-error immediate abort, and the unchanged MQTT failure schema/reason.
- Update MQTT regression fixture version strings to 0.0.6.
- Keep the supplied Home Assistant automation control flow unchanged because it already branches on `status == "success"` and `status == "failure"` and displays the existing `error`/`stderr` fields.
- Keep `SAFETY.md` and its disclaimer/liability/data-loss notices unchanged.
- Refresh `VERIFICATION.md` and package a clean release ZIP with all original project paths and no Python/cache/build/temp artifacts.

## 0.0.5 — 2026-09-25

### Application code and behavior

- Bump the application version from 0.0.4 to 0.0.5 so MQTT release metadata identifies this maintenance release.
- Update MQTT regression-test sample version strings from 0.0.4 to 0.0.5 so test fixtures match the current release metadata.
- No ZFS snapshot creation/deletion logic, retention selection, Docker digest behavior, root enforcement, mail behavior, MQTT validation/publish behavior, dry-run semantics, operation order, or destructive-operation safety boundaries changed.

### Configuration, documentation, integration, and packaging

- Repair the stale `config.example.md` that was present in the supplied 0.0.4 archive even though the 0.0.4 history/verification described it as removed. Preserve the path rather than deleting it and rewrite it as a current supplemental TOML reference.
- Document the single public `-c CONFIG` option and every supported `[application]`, `[mail]`, and `[mqtt]` setting in `config.example.md`; remove obsolete multi-flag and `mqtt.json` instructions from that file.
- Keep `config-example.toml` as the loadable fully commented example; add README/setup guidance to copy `datasets.example.txt` to the configured dataset filename before first use.
- Correct README current-use text that incorrectly claimed `datasets`, `snaplist`, and `full-snaplist` were included in the supplied archive. The release only ships `datasets.example.txt`; no missing historical files were invented or reconstructed.
- Fix `.gitignore` so broad private `config*` exclusion still protects operational configs while explicitly keeping `config-example.toml` and `config.example.md` trackable, alongside the existing `datasets.example.txt` exception.
- Fix copied Home Assistant naming remnants: replace `Syncerate`/`syncerate` descriptions, fallback names, trigger ID, and unknown-status title with `SnapBeforeWatchTower`/`snapbeforewatchtower`. The MQTT topic and notification logic are unchanged.
- Extend `commented_code_map.md` with the current configuration, safety, dependency, `.gitignore`, dataset-example, and Home Assistant integration files while retaining complete Python function/class/command explanations.
- Keep `SAFETY.md` and its disclaimer/liability/data-loss notices unchanged.
- Refresh `VERIFICATION.md` with post-change compile, regression, CLI-boundary, documentation/config-coverage, naming, manifest, and clean-package checks.
- Preserve every path present in the supplied 0.0.4 archive. No source/project file is removed and no runtime/cache material is added to the release ZIP.

## 0.0.4 — 2026-09-15

### Application code changes (complete)

- Bump the application version from 0.0.3 to 0.0.4.
- Replace the multi-flag runtime interface with one TOML configuration file. The only public application CLI option is now `-c CONFIG`.
- Remove public `--version`, `--mqtt-config`, `--command`, `--file`, `--older-than`, `--retain-count`, `--send-mail`, `--mail-on-success`, `--dry-run`, and the automatic `-h/--help` option so operational settings cannot be split between CLI and TOML.
- Add `load_app_config()` using Python 3.11+ standard-library `tomllib`. It validates the exact `[application]`, optional `[mail]`, and optional `[mqtt]` tables and rejects unsupported/legacy keys.
- Map TOML application values into the existing runtime attributes so the original ZFS snapshot creation/deletion, retention, Docker digest, logging, mail, root-check, and operation-order code can be reused unchanged.
- Reuse the existing `parse_older_than()` function for TOML `older_than` validation instead of creating a second retention-duration parser.
- Resolve `dataset_file` relative to the TOML file, making scheduled execution independent of the process working directory.
- Move mail settings into optional `[mail]` with explicit `enabled`, `recipient`, and `on_success`. Disabled mail maps to the original no-recipient behavior.
- Change `mqtt_report.load_config()` into `validate_config()` for TOML-sourced values. MQTT retains direct plain-string `password`, QoS, verified TLS, certificate, timeout, non-retained publish, sanitized error, and child-process behavior.
- Add explicit `[mqtt].enabled`. Disabled MQTT requires no broker fields/Paho dependency, while unsupported MQTT keys are still rejected.
- Normalize TOML empty strings for optional MQTT username/password/certificate fields to `None`, because TOML has no JSON-style `null` literal.
- Resolve MQTT CA/client certificate/key paths relative to the TOML file.
- Preserve dry-run MQTT suppression and validate enabled MQTT settings without requiring Paho during dry-run.
- Update the private `mqtt_report.py --publish` worker error text to point users to `SnapBeforeWatchTower.py -c CONFIG`; `--publish` remains internal-only and is not a public app flag.
- No ZFS retention selection rules, snapshot naming, Docker failure semantics, mail command behavior, root enforcement, MQTT payload schema, MQTT retain/QoS semantics, or destructive-operation safety behavior changed.

### Configuration, documentation, tests, and packaging

- Add `config-example.toml` as the single complete configuration example. Every setting has inline comments explaining purpose, valid values, defaults/behavior, relative-path rules, and security implications.
- Include all former `mqtt.json` settings directly in `[mqtt]`, including the requested plain `password = "<String>"`, and include mail as an optional TOML feature.
- Set the example to `dry_run = true`, `[mail].enabled = false`, and `[mqtt].enabled = false` for a safer first run.
- Remove obsolete `config.example.md`, `mqtt.example.json`, and operational `mqtt.json`, because the application no longer reads those formats/files.
- Update `.gitignore` to ignore `config.toml`, the expected private operational TOML that may contain an MQTT password.
- Rewrite README.md for current TOML-only usage, the single `-c CONFIG` invocation, every TOML setting, dataset format, retention behavior, external commands, optional mail/MQTT, logging, and safety. No old-version history is kept in README.
- Rewrite `commented_code_map.md` to cover every application/test function/class and every external/private command, including why each exists and which original helpers remain preserved but unused.
- Update regression tests for TOML loading, relative paths, optional section defaults, legacy-key rejection, direct MQTT password handling, TLS paths, and the single-public-flag parser boundary while retaining the original retention/dry-run/root/order/mail tests.
- Refresh VERIFICATION.md after compile, TOML parse, CLI-boundary, documentation-coverage, regression, manifest, clean-package, and fresh-ZIP checks.

## 0.0.3 — 2026-09-15

### Application code changes (complete)

- Bump the application version from 0.0.2 to 0.0.3.
- Replace the MQTT `password_env` environment-variable credential model with the requested direct JSON field `"password": "<String>"`.
- `mqtt_report.load_config()` now accepts `password` as an optional nonempty string, requires `username` when a password is supplied, and rejects the old `password_env` key as unsupported.
- `mqtt_report.worker()` now passes the configured JSON password directly to Paho authentication instead of looking up an environment variable.
- Remove now-unused `os` and `re` imports from `mqtt_report.py`.
- Update `--mqtt-config` CLI help to state that username/password are read directly from JSON.
- Preserve the existing MQTT child-worker boundary: broker credentials remain off the process command line, publish failures remain sanitized, timeout/QoS/TLS/retain behavior is unchanged, and MQTT failure still cannot replace the underlying snapshot job outcome.
- No ZFS snapshot creation/deletion, retention calculation, Docker capture, logging, mail, root enforcement, MQTT payload schema, TLS behavior, publish QoS/retain behavior, or operation ordering changed.

### Configuration, documentation, tests, and packaging

- Migrate the supplied operational `mqtt.json` from `password_env` to `password`, preserving the user's existing configured broker password under the requested key.
- Update `mqtt.example.json` and `config.example.md` to show `"password": "<String>"` directly and remove environment-variable/sudo-preservation setup.
- Update README.md for current 0.0.3 behavior only: direct JSON password configuration, ordinary `sudo` invocation, current payload version, file-permission warning, and unchanged sanitized child-worker behavior.
- Update `commented_code_map.md` for version 0.0.3 and the direct-password validation/publish/test paths.
- Update CLI and MQTT tests to expect 0.0.3, direct JSON password authentication, username/password validation, and rejection of the retired `password_env` key.
- Refresh VERIFICATION.md after release checks and rebuild a clean ZIP excluding `.git`, runtime logs, Python caches/bytecode, test/build caches, and temporary files.

## 0.0.2 — 2026-09-15

### Application code changes (complete)

- Bump the application version from 0.0.1 to 0.0.2.
- Keep the existing safe MQTT credential model: `password_env` still names an environment variable and the password is still never accepted as a JSON password field.
- Add explicit validation that `password_env` is a conventional environment-variable name (`[A-Za-z_][A-Za-z0-9_]*`). This catches the exact misconfiguration where a literal broker password was placed in `password_env` instead of a variable name.
- Replace the ambiguous missing-password error with actionable `sudo --preserve-env=<password_env-name>` guidance while deliberately not echoing the configured value, because a mistaken value could itself be a password.
- Expand the `--mqtt-config` CLI help so the environment-variable requirement and dry-run behavior are visible directly in `--help`.
- No ZFS snapshot creation/deletion, retention calculation, Docker capture, logging, mail, root enforcement, MQTT payload schema, TLS behavior, publish QoS/retain behavior, or operation ordering changed.

### Configuration, documentation, tests, and packaging

- Correct the supplied operational `mqtt.json` so `password_env` contains `SNAP_MQTT_PASSWORD` instead of a literal secret; no broker password is retained in the release copy.
- Update `mqtt.example.json` to demonstrate a username plus `SNAP_MQTT_PASSWORD` variable reference rather than leaving the credential relationship implicit.
- Update README.md and config.example.md with the exact export plus `sudo --preserve-env=SNAP_MQTT_PASSWORD` invocation, service-manager guidance, variable-name rules, and current 0.0.2 payload example. README remains current-usage documentation only.
- Update `commented_code_map.md` for version 0.0.2, the stricter `load_config()` behavior, the MQTT regression test, and `.gitignore`.
- Extend CLI tests so `--mqtt-config` must appear in `--help`, and update version expectations to 0.0.2.
- Extend MQTT tests to cover malformed environment-variable names, the literal-password mistake, missing/empty variables with sudo guidance, and continued secret redaction.
- Fix `.gitignore` typo `__pycachhe__/` to `__pycache__/` and add common Python bytecode, pytest, build, dist, and egg-info exclusions required by the clean-package policy.
- Refresh VERIFICATION.md after the release checks and package only clean project files, excluding `.git`, runtime logs, Python caches/bytecode, test/build caches, and temporary files.

## 0.0.1 — 2026-09-15

The supplied `SnapBeforeWatchTower-main.zip` contained four files and no explicit version or version history. This is its first recorded release; the unversioned input is treated as the 0.0.0 baseline for this initial increment, not claimed as an earlier published release.

### Application code changes (complete)

- Add the module constant `__version__ = "0.0.1"`.
- Register `--version` on the existing parser. It exits before logging, privilege checks, or external commands.
- Add optional `--mqtt-config PATH` final reporting using `mqtt_report.py` and optional `paho-mqtt` dependency.
- Validate MQTT JSON, dependency availability, credentials by environment-variable reference, publish topics, QoS, timeout, and verified TLS/certificate settings before dataset operations.
- Publish one non-retained JSON report matching the supplied Home Assistant fields: `status`, `title`, `name`, `job`, `exit_code`, `warning`, `error`, and `stderr`, plus command/version/run metadata.
- Suppress MQTT delivery during dry-run so a preview cannot advance automation; preserve the underlying process result when MQTT delivery fails.
- Bound MQTT work in a child process and enforce a 1–120 second total timeout. Keep secrets and broker parameters off the child command line and sanitize publish errors.
- Split the original `main()` operation body into `run(args, reporter)` so the reporter can observe final success, exceptions, and non-root exits without duplicating operation logic.
- Clarify existing `--retain-count` help: it applies to snapshot and log retention, and nonpositive values disable the count floor.
- Clarify existing `--mail-on-success` help: it adds success mail without disabling failure mail.
- Clarify existing `--dry-run` help: ZFS listing, logging, and requested mail still occur.
- No snapshot creation/deletion, retention, ZFS/Docker command execution, logging, email, or privilege-check behavior changed. All original functions and classes, including unused helpers, are retained.

### Documentation and project files

- Rewrite README.md for current setup, every command/flag, dataset format, retention rules, logging, notifications, exit behavior, and existing operational limitations. Correct the Python minimum from 3.9 to 3.10 and remove unsupported guarantees.
- Preserve the original README disclaimers and license statement in SAFETY.md.
- Add commented_code_map.md explaining every application and test function, nested helper, class, and command, including why it exists and whether the CLI uses it.
- Add config.example.md with all available flags and aliases, both command modes, defaults, and email/dry-run behavior; add datasets.example.txt.
- Add mqtt.example.json and requirements-mqtt.txt with every MQTT setting and the optional dependency range.
- Add tests/test_app.py and tests/test_mqtt.py with standard-library tests of retention, dry-run boundaries, non-root refusal, errors, command order, CLI parsing/version behavior, MQTT JSON/schema compatibility, config validation, redaction, TLS/auth arguments, timeouts, and final-report lifecycle. External operations are mocked.
- Add this VERSIONING.md as the single version history file (no duplicate differing only by filename case).
- Preserve `snaplist` and `full-snaplist` byte for byte; retain all four original paths.

### Verification and packaging

Check Python compilation, CLI help/version and invalid arguments, mocked behavior tests, unchanged operational source structure, documentation coverage, original-file preservation, and ZIP extraction/content equality. Exclude Python bytecode, caches, temporary files, and runtime logs. Exact results and per-file SHA-256 manifests accompany the release ZIP in the verification report. Live Linux/ZFS/Docker/mail integration requires a suitable test host and is not certified by these checks.
