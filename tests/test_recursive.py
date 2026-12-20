"""Recursive dataset entries ("NAME: -r" / "NAME: --recursive") and input robustness.

These tests run a real child process: a stateful fake ``zfs`` program placed
first on a short cron-like PATH inside a temporary folder whose path contains
spaces. The real ZFS tools are never on that PATH, so no pool is touched.
End-to-end runs also use closed stdin, no TTY and the C locale.
"""
import datetime as dt
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from test_app import app, ROOT
from modules import mqtt_report as mqtt

FAKE_ZFS = r'''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
state_path = os.path.join(here, "state.json")
with open(state_path, encoding="utf-8") as handle:
    state = json.load(handle)
try:
    os.fstat(0)
    stdin_open = True
except OSError:
    stdin_open = False
with open(os.path.join(here, "calls.jsonl"), "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"argv": sys.argv[1:], "stdin_open": stdin_open,
                             "path": os.environ.get("PATH", "")}) + "\n")
args = sys.argv[1:]
# Optional per-dataset delay (concurrency tests): sleep, then reload the state another
# process may have changed in the meantime.
delay = state.get("delays", {}).get(args[-1].split("@")[0] if args else "", 0)
if delay:
    import time
    time.sleep(delay)
    with open(state_path, encoding="utf-8") as handle:
        state = json.load(handle)

def save():
    with open(state_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle)

def fail(message, code=1):
    raw = state.get("stderr_bytes_hex")
    sys.stderr.buffer.write(bytes.fromhex(raw) if raw else message.encode())
    sys.stderr.flush()
    sys.exit(code)

datasets = state["datasets"]
if args[:1] == ["list"] and "-r" in args:
    target = args[-1]
    if target not in datasets:
        fail("cannot open '%s': dataset does not exist\n" % target)
    names = sorted(d for d in datasets if d == target or d.startswith(target + "/"))
    if state.get("reverse_order"):
        names.reverse()
    names += state.get("list_extra", [])
    sys.stdout.write("".join(name + "\n" for name in names))
elif args[:1] == ["list"] and "snapshot" in args:
    target = args[-1]
    if target not in datasets:
        fail("cannot open '%s': dataset does not exist\n" % target)
    sys.stdout.write("".join(s + "\n" for s in state["snapshots"] if s.split("@")[0] == target))
elif args[:1] == ["snapshot"]:
    dataset = args[1].split("@")[0]
    if dataset not in datasets:
        fail("cannot open '%s': dataset does not exist\n" % dataset)
    if args[1] in state["snapshots"]:
        fail("cannot create snapshot '%s': dataset already exists\n" % args[1])
    state["snapshots"].append(args[1])
    save()
elif args[:1] == ["destroy"]:
    if args[1] not in state["snapshots"]:
        fail("could not find any snapshots to destroy; check snapshot names.\n")
    state["snapshots"].remove(args[1])
    save()
else:
    fail("fake zfs: unsupported arguments %r\n" % (args,), 2)
'''

OLD = 'SnapBeforeWatchTower-Date-2000-01-01_00_00_00'
TREE = ['tank', 'tank/apps', 'tank/apps/db', 'tank/apps/web', 'tank/media', 'tank/zvol', 'other', 'other/x']


class FakeZFS:
    """A temporary folder with spaces holding the fake zfs program and its state."""

    def __init__(self, test, datasets=TREE, snapshots=(), **options):
        self._tmp = tempfile.TemporaryDirectory(prefix='snap recursive test ')
        test.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.bin = self.root / 'fake bin'
        self.bin.mkdir()
        shebang = sys.executable if ' ' not in sys.executable else '/usr/bin/env python3'
        program = self.bin / 'zfs'
        program.write_text(f'#!{shebang} -I\n' + FAKE_ZFS, encoding='utf-8')
        program.chmod(0o755)
        # A fake docker too, so the cron-like PATH can never reach the host's Docker daemon.
        docker = self.bin / 'docker'
        docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$(dirname "$0")/docker-calls.log"\n'
                          'printf "REPOSITORY TAG DIGEST IMAGE ID CREATED SIZE\\n"\n', encoding='utf-8')
        docker.chmod(0o755)
        state = dict(datasets=list(datasets), snapshots=list(snapshots), **options)
        (self.bin / 'state.json').write_text(json.dumps(state), encoding='utf-8')
        self.path = f'{self.bin}:/usr/bin:/bin'

    def calls(self):
        log = self.bin / 'calls.jsonl'
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]

    def argv(self, verb=None):
        return [c['argv'] for c in self.calls() if verb is None or c['argv'][:1] == [verb]]

    def snapshots(self):
        return json.loads((self.bin / 'state.json').read_text(encoding='utf-8'))['snapshots']

    def snapshotted(self):
        return [argv[1].split('@')[0] for argv in self.argv('snapshot')]


def close_app_loggers():
    for name in ['SnapBeforeWatchTower', 'SnapBeforeWatchTowerError']:
        logger = logging.getLogger(name)
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)


class DatasetLineParsingTests(unittest.TestCase):
    """New syntax plus preservation of every literal line from earlier releases."""

    def test_recursive_syntax_variants(self):
        for line in ['tank/apps: -r', 'tank/apps:-r', '  tank/apps :  --recursive  ', 'tank/apps:\t-r',
                     'tank/apps: -r --recursive', 'tank/apps: -r\r']:
            with self.subTest(line=line):
                self.assertEqual(app.parse_dataset_line(line, 3), app.DatasetEntry('tank/apps', True, 3))

    def test_literal_lines_keep_previous_meaning(self):
        # ZFS names may contain ':' and spaces; only a recognised option suffix is special.
        for line, name in [('tank/apps', 'tank/apps'), (' tank/apps ', 'tank/apps'), ('tank/a:b', 'tank/a:b'),
                           ('tank/a:', 'tank/a:'), ('tank/my data', 'tank/my data')]:
            with self.subTest(line=line):
                self.assertEqual(app.parse_dataset_line(line, 1), app.DatasetEntry(name, False, 1))
        self.assertEqual(app.parse_dataset_line('tank/a:b: -r', 1), app.DatasetEntry('tank/a:b', True, 1))
        self.assertIsNone(app.parse_dataset_line('   \t ', 1))

    def test_unsupported_option_stays_literal_and_is_warned(self):
        logger = Mock()
        for line in ['tank/apps: -R', 'tank/apps: --recurse', 'tank/apps: -r -x']:
            with self.subTest(line=line):
                logger.reset_mock()
                entry = app.parse_dataset_line(line, 7, logger)
                self.assertEqual(entry, app.DatasetEntry(line, False, 7))
                logger.warning.assert_called_once()
                self.assertIn('-r, --recursive', logger.warning.call_args.args[0])

    def test_missing_name_before_option_is_a_clear_error(self):
        with self.assertRaisesRegex(app.DatasetFileError, 'line 4: missing dataset name'):
            app.parse_dataset_line(' : -r', 4)

    def test_bom_and_crlf_dataset_file(self):
        """Regression: 0.0.20 kept the UTF-8 BOM inside the first dataset name."""
        with tempfile.TemporaryDirectory(prefix='snap bom ') as folder:
            path = Path(folder) / 'datasets'
            path.write_bytes(b'\xef\xbb\xbftank/media\r\n\r\ntank/apps: -r\r\n other \r\n')
            entries = app.read_dataset_entries(path)
        self.assertEqual(entries, [app.DatasetEntry('tank/media', False, 1),
                                   app.DatasetEntry('tank/apps', True, 3),
                                   app.DatasetEntry('other', False, 4)])


class RecursiveRunTests(unittest.TestCase):
    """In-process coordinator with a real fake-zfs child process on a short PATH."""

    def run_job(self, fake, lines, *, command='create', dry_run=False, continue_missing=True,
                continue_other=True, reporter=None, retain_count=1):
        folder = fake.root / 'project dir'
        (folder / 'logs').mkdir(parents=True, exist_ok=True)
        dataset_file = folder / 'datasets'
        dataset_file.write_text(lines, encoding='utf-8')
        args = types.SimpleNamespace(
            command=command, file=str(dataset_file), older_than=dt.timedelta(days=7), retain_count=retain_count,
            send_mail=None, mail_on_success=False, dry_run=dry_run, log_prefix='SnapTest',
            continue_on_missing_dataset=continue_missing, continue_on_other_failures=continue_other,
        )
        reporter = reporter or Mock()
        error = None
        with patch.dict(os.environ, {'PATH': fake.path}), \
             patch.object(app.os, 'geteuid', return_value=0), \
             patch.object(app, 'runtime_base_dir', return_value=str(folder)), \
             patch.object(app, 'save_docker_image_digests') as docker:
            try:
                app.run(args, reporter)
            except BaseException as exc:  # inspected by callers
                error = exc
            finally:
                close_app_loggers()
        logs = '\n'.join(p.read_text(encoding='utf-8') for p in sorted((folder / 'logs').glob('*.log')))
        errs = '\n'.join(p.read_text(encoding='utf-8') for p in sorted((folder / 'logs').glob('*.err')))
        return error, logs, errs, docker

    def test_recursive_entry_snapshots_parent_and_every_nested_dataset(self):
        fake = FakeZFS(self, snapshots=[f'tank/apps/db@{OLD}', f'tank/apps/db@{OLD.replace("2000", "2001")}'])
        error, logs, errs, _ = self.run_job(fake, 'tank/media\ntank/apps: -r\n')
        self.assertIsNone(error)
        self.assertEqual(fake.snapshotted(), ['tank/media', 'tank/apps', 'tank/apps/db', 'tank/apps/web'])
        self.assertIn(['list', '-H', '-o', 'name', '-r', '-t', 'filesystem,volume', 'tank/apps'], fake.argv('list'))
        # Retention ran per expanded dataset, non-recursively, exactly as for literal lines.
        retention = [a[-1] for a in fake.argv('list') if 'snapshot' in a]
        self.assertEqual(retention, ['tank/media', 'tank/apps', 'tank/apps/db', 'tank/apps/web'])
        # retain_count=1 keeps only the snapshot just created; both old managed ones go.
        self.assertEqual(fake.argv('destroy'), [['destroy', f'tank/apps/db@{OLD.replace("2000", "2001")}'],
                                                ['destroy', f'tank/apps/db@{OLD}']])
        self.assertIn('Recursive entry tank/apps expanded to 3 dataset(s): tank/apps, tank/apps/db, tank/apps/web', logs)
        self.assertIn('Creating snapshot of: tank/apps/web', logs)
        self.assertEqual(errs.strip(), '')

    def test_delete_mode_and_dry_run_expand_with_read_only_list(self):
        fake = FakeZFS(self, snapshots=[f'tank/apps/web@{OLD}'])
        error, logs, _, docker = self.run_job(fake, 'tank/apps: --recursive\n', command='delete', dry_run=True,
                                              retain_count=0)
        self.assertIsNone(error)
        self.assertEqual(fake.argv('snapshot'), [])
        self.assertEqual(fake.argv('destroy'), [])
        self.assertEqual(fake.snapshots(), [f'tank/apps/web@{OLD}'])
        self.assertIn(f'[DRY-RUN] Would delete snapshot: tank/apps/web@{OLD}', logs)
        docker.assert_not_called()

    def test_parent_is_first_even_if_zfs_lists_it_last(self):
        fake = FakeZFS(self, reverse_order=True)
        error, _, _, _ = self.run_job(fake, 'tank/apps: -r\n')
        self.assertIsNone(error)
        self.assertEqual(fake.snapshotted()[0], 'tank/apps')
        self.assertEqual(sorted(fake.snapshotted()), ['tank/apps', 'tank/apps/db', 'tank/apps/web'])

    def test_overlaps_with_literal_and_recursive_lines_are_not_snapshotted_twice(self):
        fake = FakeZFS(self)
        error, logs, _, _ = self.run_job(fake, 'tank/apps/db\ntank: -r\ntank/apps: -r\n')
        self.assertIsNone(error)
        self.assertEqual(fake.snapshotted(),
                         ['tank/apps/db', 'tank', 'tank/apps', 'tank/apps/web', 'tank/media', 'tank/zvol'])
        self.assertIn('skipped 1 dataset(s) already listed elsewhere in the dataset file: tank/apps/db', logs)
        self.assertIn('Recursive entry tank/apps expanded to 0 dataset(s): (none)', logs)

    def test_literal_duplicate_lines_keep_previous_behaviour(self):
        """Guard test: explicit duplicate lines are still processed twice (unchanged from 0.0.20)."""
        fake = FakeZFS(self)
        with patch.object(app, 'create_snapshot') as create, patch.object(app, 'delete_old_snapshots'):
            error, _, _, _ = self.run_job(fake, 'tank/media\ntank/media\n')
        self.assertIsNone(error)
        self.assertEqual([c.args[2] for c in create.call_args_list], ['tank/media', 'tank/media'])

    def test_missing_recursive_parent_follows_continue_on_missing_dataset(self):
        for continue_missing, expected in [(True, ['tank/media', 'other', 'other/x']), (False, ['tank/media'])]:
            with self.subTest(continue_missing=continue_missing):
                fake = FakeZFS(self)
                error, logs, errs, _ = self.run_job(fake, 'tank/media\ngone: -r\nother: -r\n',
                                                    continue_missing=continue_missing)
                self.assertIsInstance(error, app.MissingDatasetsError)
                self.assertEqual(error.datasets, ('gone',))
                self.assertEqual(fake.snapshotted(), expected)
                self.assertIn("cannot open 'gone': dataset does not exist", errs)
                self.assertIn('Could not expand recursive dataset entry gone (line 2)', errs)

    def test_unexpected_listing_is_rejected_and_nothing_outside_the_parent_is_touched(self):
        fake = FakeZFS(self, list_extra=['other/x'])
        error, _, errs, _ = self.run_job(fake, 'tank/apps: -r\ntank/media\n')
        self.assertIsInstance(error, app.DatasetCommandFailuresError)
        self.assertEqual(fake.snapshotted(), ['tank/media'])
        self.assertIn('unexpected dataset name(s) in recursive zfs list output for tank/apps: other/x', errs)

    def test_unexpected_listing_stops_when_continue_on_other_failures_false(self):
        fake = FakeZFS(self, list_extra=['other/x'])
        error, _, _, _ = self.run_job(fake, 'tank/apps: -r\ntank/media\n', continue_other=False)
        self.assertIsInstance(error, app.CommandError)
        self.assertEqual(fake.snapshotted(), [])

    def test_invalid_entry_fails_before_docker_or_zfs(self):
        fake = FakeZFS(self)
        error, _, errs, docker = self.run_job(fake, 'tank/media\n: --recursive\n')
        self.assertIsInstance(error, app.DatasetFileError)
        self.assertEqual(fake.calls(), [])
        docker.assert_not_called()
        self.assertIn('line 2: missing dataset name', errs)

    def test_mqtt_planned_failed_and_skipped_datasets_use_expanded_items(self):
        config = dict(mqtt.DEFAULTS, host='broker.example', topic='test/snap/status',
                      _completion_enabled=True, on_success=True)
        fake = FakeZFS(self)
        reporter = mqtt.RunReporter(config, 'create', app.__version__)
        error = None
        with patch.object(mqtt, 'publish_report') as publish:
            try:
                with reporter:  # the reporter must observe the real exception
                    error, _, _, _ = self.run_job(fake, 'tank/apps: -r\ngone: -r\nother\n', reporter=reporter,
                                                  continue_missing=False)
                    raise error
            except app.MissingDatasetsError:
                pass
        self.assertIsInstance(error, app.MissingDatasetsError)
        payload = publish.call_args.args[1]
        self.assertEqual(payload['planned_datasets'], [
            dict(source='tank/apps', item_id='0'), dict(source='tank/apps/db', item_id='1'),
            dict(source='tank/apps/web', item_id='2'), dict(source='gone', item_id='3'),
            dict(source='other', item_id='4')])
        self.assertEqual([(r['source'], r['item_id']) for r in payload['failed_datasets']], [('gone', '3')])
        self.assertIn('dataset does not exist', payload['failed_datasets'][0]['reason'])
        self.assertEqual([(r['source'], r['item_id']) for r in payload['skipped_datasets']], [('other', '4')])
        self.assertEqual(payload['status'], 'failure')


class NonUTF8ChildOutputTests(unittest.TestCase):
    """Regression: 0.0.20 raised UnicodeDecodeError and skipped the continuation policies."""

    def test_run_cmd_failure_with_invalid_utf8_stderr_is_a_command_error(self):
        fake = FakeZFS(self, stderr_bytes_hex=(b"cannot open '\xff\xfe': dataset does not exist\n").hex())
        with patch.dict(os.environ, {'PATH': fake.path}):
            with self.assertRaises(app.CommandError) as failure:
                app.run_cmd(['zfs', 'list', '-H', '-t', 'snapshot', '-o', 'name', 'gone'], Mock(), Mock())
        self.assertTrue(app.is_missing_dataset_error(failure.exception))
        self.assertIn('�', failure.exception.stderr)

    def test_snapshot_failure_with_invalid_utf8_stderr_keeps_called_process_error(self):
        fake = FakeZFS(self, stderr_bytes_hex=(b"cannot open 'gone': dataset does not exist \xff\n").hex())
        with patch.dict(os.environ, {'PATH': fake.path}):
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                app.create_snapshot(Mock(), Mock(), 'gone')
        self.assertTrue(app.is_missing_dataset_error(failure.exception))


class EndToEndProcessTests(unittest.TestCase):
    """Whole application as a child process: cron-like environment, project path with spaces."""

    def make_project(self, fake, lines, dry_run=False):
        project = fake.root / 'app copy with spaces'
        project.mkdir()
        shutil.copy2(ROOT / 'SnapBeforeWatchTower.py', project / 'SnapBeforeWatchTower.py')
        shutil.copytree(ROOT / 'modules', project / 'modules', ignore=shutil.ignore_patterns('__pycache__'))
        config_dir = project / 'my config dir'
        config_dir.mkdir()
        (config_dir / 'datasets list').write_bytes(lines)
        config = config_dir / 'config.toml'
        config.write_text(
            '[application]\ncommand = "create"\ndataset_file = "datasets list"\nolder_than = "7d"\n'
            f'retain_count = 1\ndry_run = {str(dry_run).lower()}\n', encoding='utf-8')
        return project, config

    def run_child(self, command, fake, cwd):
        env = {'PATH': fake.path, 'LC_ALL': 'C', 'LANG': 'C'}
        return subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=120,
                              preexec_fn=lambda: os.close(0))

    def check_run(self, fake, project, result):
        stderr = result.stderr.decode('utf-8', 'replace')
        self.assertEqual(result.returncode, 0, stderr)
        self.assertNotIn('Traceback', stderr)
        self.assertNotIn('Logging error', stderr)
        self.assertEqual(fake.snapshotted(), ['tank/media', 'tank/apps', 'tank/apps/db', 'tank/apps/web'])
        # Expansion is visible on the terminal (console handler) and in the .log file.
        message = 'Recursive entry tank/apps expanded to 3 dataset(s): tank/apps, tank/apps/db, tank/apps/web'
        self.assertIn(message, stderr)
        logs = list((project / 'logs').glob('*.log'))
        self.assertEqual(len(logs), 1)
        self.assertIn(message, logs[0].read_text(encoding='utf-8'))
        errs = [p.read_text(encoding='utf-8') for p in (project / 'logs').glob('*.err')]
        self.assertEqual(errs, [])  # empty .err removed
        self.assertTrue(all(not call['stdin_open'] for call in fake.calls()))
        self.assertTrue(all(call['path'] == fake.path for call in fake.calls()))
        self.assertEqual((fake.bin / 'docker-calls.log').read_text(), 'images --digests\n')

    def test_source_run_from_cron_like_environment(self):
        fake = FakeZFS(self)
        project, config = self.make_project(fake, b'\xef\xbb\xbftank/media\r\ntank/apps: -r\r\n')
        launcher = fake.root / 'launcher.py'
        # Only the root check is bypassed; everything else is the real application code.
        launcher.write_text(
            'import os, runpy, sys\n'
            'project, config = sys.argv[1], sys.argv[2]\n'
            'sys.path.insert(0, project)\n'
            'os.geteuid = lambda: 0\n'
            "sys.argv = [os.path.join(project, 'SnapBeforeWatchTower.py'), '-c', config]\n"
            "runpy.run_path(sys.argv[0], run_name='__main__')\n", encoding='utf-8')
        with patch.dict(os.environ, {'PATH': fake.path}):
            result = self.run_child([sys.executable, '-B', '-I', str(launcher), str(project), str(config)],
                                    fake, cwd=str(fake.root))
        self.check_run(fake, project, result)

    def test_built_executable_in_user_namespace(self):
        """The dist/ executable runs as uid 0 inside an unprivileged user namespace (no real root)."""
        binary = ROOT / 'dist' / 'SnapBeforeWatchTower'
        unshare = shutil.which('unshare')
        if not binary.is_file() or not unshare:
            self.skipTest('dist executable or unshare is not available')
        probe = subprocess.run([unshare, '--user', '--map-root-user', 'true'], capture_output=True)
        if probe.returncode != 0:
            self.skipTest('unprivileged user namespaces are not permitted on this host')
        fake = FakeZFS(self)
        project, config = self.make_project(fake, b'tank/media\r\ntank/apps: -r\r\n')
        (project / 'dist').mkdir()
        shutil.copy2(binary, project / 'dist' / 'SnapBeforeWatchTower')
        result = self.run_child([unshare, '--user', '--map-root-user',
                                 str(project / 'dist' / 'SnapBeforeWatchTower'), '-c', str(config)],
                                fake, cwd=str(fake.root))
        self.check_run(fake, project, result)
        self.assertFalse((project / 'dist' / 'logs').exists())


if __name__ == '__main__':
    unittest.main()
