"""Real-ZFS sandbox tests for recursive dataset entries (source and dist executable).

Skipped unless SBWT_SANDBOX=1, SBWT_SANDBOX_ENV names a ready state file from
setup.sh, the process runs as root and the sandbox pool exists. Run them only
through tests/sandbox/run-sandbox.sh in a disposable VM/container.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import unittest
import uuid

MANAGED = '@SnapBeforeWatchTower-Date-'
OLD = 'SnapBeforeWatchTower-Date-2000-01-01_00_00_00'
SHORT_PATH = '/usr/sbin:/usr/bin:/sbin:/bin'  # sudo secure_path-like; no user PATH entries


def load_state():
    """Return the parsed sandbox state, or None (with a reason) when the sandbox is not usable."""
    if os.environ.get('SBWT_SANDBOX') != '1':
        return None, 'set SBWT_SANDBOX=1 (use tests/sandbox/run-sandbox.sh)'
    path = os.environ.get('SBWT_SANDBOX_ENV', '')
    if not path or not Path(path).is_file():
        return None, 'SBWT_SANDBOX_ENV does not name a sandbox state file'
    if os.geteuid() != 0:
        return None, 'sandbox tests need root'
    state = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        key, _, value = line.partition('=')
        state[key] = value
    if state.get('SBWT_SANDBOX_READY') != '1':
        return None, 'sandbox setup did not finish'
    probe = subprocess.run(['zpool', 'list', '-H', '-o', 'name', state['SBWT_SANDBOX_POOL']], capture_output=True)
    if probe.returncode != 0:
        return None, 'sandbox pool is not imported'
    return state, ''


STATE, SKIP_REASON = load_state()


def zfs(*args, check=True):
    return subprocess.run(['zfs', *args], capture_output=True, text=True, errors='replace', check=check)


def snapshots(dataset):
    out = zfs('list', '-H', '-o', 'name', '-t', 'snapshot', '-d', '1', dataset).stdout
    return [line for line in out.splitlines() if line]


@unittest.skipIf(STATE is None, SKIP_REASON)
class SandboxRecursiveTests(unittest.TestCase):
    """Every scenario runs against the source and, when built, the dist executable."""

    def setUp(self):
        self.pool = STATE['SBWT_SANDBOX_POOL']
        self.project = Path(STATE['SBWT_SANDBOX_PROJECT'])
        self.sandbox = Path(STATE['SBWT_SANDBOX_DIR'])
        self.addCleanup(self.destroy_test_snapshots)

    def destroy_test_snapshots(self):
        """Remove every snapshot under the sandbox pool; cleanup failures are loud."""
        out = zfs('list', '-H', '-o', 'name', '-t', 'snapshot', '-r', self.pool).stdout
        failures = []
        for name in out.splitlines():
            if not name.startswith(self.pool + '/') and not name.startswith(self.pool + '@'):
                failures.append(f'refusing to destroy snapshot outside the sandbox: {name}')
                continue
            result = zfs('destroy', name, check=False)
            if result.returncode != 0:
                failures.append(f'{name}: {result.stderr.strip()}')
        for log in (self.project / 'logs').glob('*'):
            log.unlink()
        if failures:
            raise AssertionError('sandbox cleanup failed:\n' + '\n'.join(failures))

    def modes(self):
        yield 'source', ['python3', '-B', str(self.project / 'SnapBeforeWatchTower.py')]
        binary = self.project / 'dist' / 'SnapBeforeWatchTower'
        if binary.is_file():
            yield 'executable', [str(binary)]
        else:
            print('NOTE: dist executable not present in the sandbox copy; executable mode not tested')

    def run_app(self, command_prefix, lines, *, command='create', dry_run=False, retain_count=1, extra='',
                expected_exception=None):
        config_dir = self.project / 'my config dir'
        config_dir.mkdir(exist_ok=True)
        (config_dir / 'datasets list').write_text(lines, encoding='utf-8')
        config = config_dir / 'config.toml'
        config.write_text(
            '[application]\n'
            f'command = "{command}"\ndataset_file = "datasets list"\nolder_than = "7d"\n'
            f'retain_count = {retain_count}\ndry_run = {str(dry_run).lower()}\n' + extra, encoding='utf-8')
        env = {'PATH': f"{self.sandbox / 'stub-bin'}:{SHORT_PATH}", 'LC_ALL': 'C', 'LANG': 'C'}
        result = subprocess.run([*command_prefix, '-c', str(config)], cwd=str(self.sandbox), env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
        output = (result.stdout + result.stderr).decode('utf-8', 'replace')
        logs = '\n'.join(p.read_text(encoding='utf-8', errors='replace')
                         for p in sorted((self.project / 'logs').glob('*.log')))
        errs = '\n'.join(p.read_text(encoding='utf-8', errors='replace')
                         for p in sorted((self.project / 'logs').glob('*.err')))
        for text in (logs, errs):
            self.assertNotIn('Traceback', text)
        for text in (output, logs, errs):
            self.assertNotIn('--- Logging error ---', text)
        if expected_exception is None:
            self.assertNotIn('Traceback', output)
        else:
            # A failed run ends with Python's report of the uncaught exception (exit 1);
            # this is the application's existing failure behaviour since before 0.0.21.
            # Anything else, such as a second or a different traceback, is still an error.
            # The PyInstaller executable adds one "[PYI-...:ERROR] Failed to execute script" line.
            stderr = result.stderr.decode('utf-8', 'replace').strip().splitlines()
            if stderr and stderr[-1].startswith('[PYI-') and 'unhandled exception' in stderr[-1]:
                stderr = stderr[:-1]
            self.assertEqual(output.count('Traceback'), 1, output)
            self.assertTrue(stderr and stderr[-1].startswith(expected_exception + ':'), stderr[-3:])
        return result.returncode, output, logs, errs

    def test_create_snapshots_parent_and_every_nested_dataset_including_volumes(self):
        expected = ['apps', 'apps/db', 'apps/vol', 'apps/web', 'apps/web/static', 'media']
        payload = self.sandbox / 'mnt' / 'apps' / 'db' / 'payload.bin'
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                original = hashlib.sha256(payload.read_bytes()).hexdigest()
                code, output, logs, errs = self.run_app(prefix, f'{self.pool}/media\n{self.pool}/apps: -r\n')
                self.assertEqual(code, 0, output)
                for child in expected:
                    managed = [s for s in snapshots(f'{self.pool}/{child}') if MANAGED in s]
                    self.assertEqual(len(managed), 1, (child, managed))
                for untouched in ['my data', 'a:b']:
                    self.assertEqual(snapshots(f'{self.pool}/{untouched}'), [])
                self.assertEqual(snapshots(self.pool), [])
                message = f'Recursive entry {self.pool}/apps expanded to 5 dataset(s)'
                self.assertIn(message, output)  # terminal
                self.assertIn(message, logs)    # log file
                self.assertEqual(errs.strip(), '')
                # The snapshot holds the bytes that existed when it was taken.
                snap = [s for s in snapshots(f'{self.pool}/apps/db') if MANAGED in s][0].split('@', 1)[1]
                payload.write_bytes(os.urandom(4096))
                frozen = self.sandbox / 'mnt' / 'apps' / 'db' / '.zfs' / 'snapshot' / snap / 'payload.bin'
                self.assertEqual(hashlib.sha256(frozen.read_bytes()).hexdigest(), original)
                self.destroy_test_snapshots()

    def test_dry_run_lists_real_tree_and_creates_nothing(self):
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                code, output, logs, _ = self.run_app(prefix, f'{self.pool}/apps: --recursive\n', dry_run=True)
                self.assertEqual(code, 0, output)
                self.assertIn(f'[DRY-RUN] Would create snapshot: {self.pool}/apps/web/static@', logs)
                out = zfs('list', '-H', '-o', 'name', '-t', 'snapshot', '-r', self.pool).stdout
                self.assertEqual(out.strip(), '')

    def test_delete_retention_reaches_nested_datasets_and_keeps_unmanaged(self):
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                for child in ['apps/db', 'apps/web/static']:
                    zfs('snapshot', f'{self.pool}/{child}@{OLD}')
                    zfs('snapshot', f'{self.pool}/{child}@manual-keep')
                code, output, _, _ = self.run_app(prefix, f'{self.pool}/apps: -r\n', command='delete',
                                                  retain_count=0)
                self.assertEqual(code, 0, output)
                for child in ['apps/db', 'apps/web/static']:
                    self.assertEqual(snapshots(f'{self.pool}/{child}'), [f'{self.pool}/{child}@manual-keep'])
                self.destroy_test_snapshots()

    def test_overlapping_entries_snapshot_each_dataset_once(self):
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                code, output, logs, _ = self.run_app(
                    prefix, f'{self.pool}/apps/db\n{self.pool}/apps: -r\n{self.pool}/apps/web: -r\n')
                self.assertEqual(code, 0, output)
                self.assertEqual(len([s for s in snapshots(f'{self.pool}/apps/db') if MANAGED in s]), 1)
                self.assertEqual(len([s for s in snapshots(f'{self.pool}/apps/web') if MANAGED in s]), 1)
                self.assertIn('already listed elsewhere', logs)
                self.destroy_test_snapshots()

    def test_names_with_colon_and_space(self):
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                code, output, _, _ = self.run_app(prefix, f'{self.pool}/a:b: -r\n{self.pool}/my data\n')
                self.assertEqual(code, 0, output)
                for child in ['a:b', 'a:b/child', 'my data']:
                    self.assertEqual(len([s for s in snapshots(f'{self.pool}/{child}') if MANAGED in s]), 1, child)
                self.destroy_test_snapshots()

    def test_missing_recursive_parent_fails_run_but_continues(self):
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                code, output, _, errs = self.run_app(prefix, f'{self.pool}/absent: -r\n{self.pool}/media\n',
                                                     expected_exception='MissingDatasetsError')
                self.assertEqual(code, 1, output)
                self.assertIn('dataset does not exist', errs)
                self.assertEqual(len([s for s in snapshots(f'{self.pool}/media') if MANAGED in s]), 1)
                self.destroy_test_snapshots()

    def test_mqtt_password_never_appears_in_output_or_logs(self):
        secret = 'SANDBOX-SECRET-' + uuid.uuid4().hex
        extra = ('\n[mqtt]\nMQTT_JSON_Status = true\nbroker_address = "127.0.0.1"\nbroker_port = 9\n'
                 f'mqtt_username = "sandbox"\nmqtt_password = "{secret}"\ntimeout = 5\n')
        for mode, prefix in self.modes():
            with self.subTest(mode=mode):
                if mode == 'source' and shutil.which('python3') and subprocess.run(
                        ['python3', '-c', 'import paho.mqtt.publish'], capture_output=True).returncode != 0:
                    self.skipTest('paho-mqtt not installed for the system python3 (source mode)')
                code, output, logs, errs = self.run_app(prefix, f'{self.pool}/apps: -r\n', extra=extra)
                self.assertEqual(code, 0, output)  # broker failure never changes the job result
                self.assertIn('MQTT report', output + logs + errs)
                for text in (output, logs, errs):
                    self.assertNotIn(secret, text)
                self.destroy_test_snapshots()


if __name__ == '__main__':
    unittest.main()
