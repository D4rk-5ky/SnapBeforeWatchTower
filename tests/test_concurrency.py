"""Two runs with the same log prefix starting within the same second.

Regression for 0.0.22 and earlier: both runs used one PREFIX-Date-<second> group, so
each .log held both jobs' output, a success mail carried the other job's errors, and a
run that finished first could delete the shared .err while the other was still writing.
The end-to-end test uses real child processes, the fake ``zfs``/``docker`` from
test_recursive and a fake ``mail`` on a short PATH; nothing on the host is touched.
"""
import datetime as dt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import Mock, patch

from test_app import app, ROOT
from test_recursive import FakeZFS

FAKE_MAIL = ('#!/bin/sh\n'
             'out="$(dirname "$0")/mail.$$"\n'
             'printf "%s\\n" "$@" > "$out.args"\n'
             'cat > "$out.body"\n')

LAUNCHER = '''import os, runpy, sys, time
project, config, start = sys.argv[1], sys.argv[2], float(sys.argv[3])
time.sleep(max(0.0, start - time.time()))
sys.path.insert(0, project)
os.geteuid = lambda: 0  # only the root check is bypassed
sys.argv = [os.path.join(project, 'SnapBeforeWatchTower.py'), '-c', config]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


class SameSecondRunsEndToEndTests(unittest.TestCase):

    def test_two_jobs_in_the_same_second_get_separate_logs_and_mails(self):
        # job 1 is slow (its snapshot takes 2 s) so it mails after job 2 has failed.
        fake = FakeZFS(self, delays={'tank/media': 2})
        (fake.bin / 'mail').write_text(FAKE_MAIL, encoding='utf-8')
        (fake.bin / 'mail').chmod(0o755)
        project = fake.root / 'app copy with spaces'
        project.mkdir()
        shutil.copy2(ROOT / 'SnapBeforeWatchTower.py', project / 'SnapBeforeWatchTower.py')
        shutil.copytree(ROOT / 'modules', project / 'modules', ignore=shutil.ignore_patterns('__pycache__'))
        configs = []
        for job, lines in [(1, 'tank/media\n'), (2, 'tank/missing\ntank/apps: -r\n')]:
            (project / f'datasets {job}').write_text(lines, encoding='utf-8')
            config = project / f'job {job}.toml'
            config.write_text(
                f'[application]\ncommand = "create"\ndataset_file = "datasets {job}"\nolder_than = "7d"\n'
                'retain_count = 1\ndry_run = false\n'
                '[mail]\nenabled = true\nrecipient = "user@example.com"\non_success = true\n', encoding='utf-8')
            configs.append(config)
        launcher = fake.root / 'launcher.py'
        launcher.write_text(LAUNCHER, encoding='utf-8')
        start = int(time.time()) + 2 + 0.05  # both jobs begin 50 ms into the same second
        env = {'PATH': fake.path, 'LC_ALL': 'C', 'LANG': 'C'}
        procs = [subprocess.Popen([sys.executable, '-B', '-I', str(launcher), str(project), str(c), str(start)],
                                  cwd=str(fake.root), env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for c in configs]
        results = [(p.wait(timeout=120), p.stdout.read().decode('utf-8', 'replace'),
                    p.stderr.read().decode('utf-8', 'replace')) for p in procs]
        for p in procs:
            p.stdout.close()
            p.stderr.close()
        (code1, _, err1), (code2, _, err2) = results
        self.assertEqual(code1, 0, err1)
        self.assertNotIn('Traceback', err1)
        self.assertEqual(code2, 1, err2)
        self.assertEqual(err2.count('Traceback'), 1, err2)
        self.assertTrue(err2.strip().splitlines()[-1].startswith('MissingDatasetsError:'), err2[-500:])
        for text in (err1, err2):
            self.assertNotIn('Logging error', text)

        logs = sorted((project / 'logs').glob('*.log'))
        self.assertEqual(len(logs), 2, [p.name for p in logs])  # 0.0.22: one shared file
        by_job = {}
        for log in logs:
            text = log.read_text(encoding='utf-8')
            self.assertNotIn('Traceback', text)
            job = 1 if 'tank/media' in text else 2
            self.assertNotIn('tank/missing' if job == 1 else 'tank/media', text)
            by_job[job] = log
        self.assertEqual(sorted(by_job), [1, 2])
        errs = sorted((project / 'logs').glob('*.err'))
        self.assertEqual([p.stem for p in errs], [by_job[2].stem])  # job 1's empty .err was removed
        self.assertIn('tank/missing', errs[0].read_text(encoding='utf-8'))

        mails = {}
        for args_file in fake.bin.glob('mail.*.args'):
            argv = args_file.read_text(encoding='utf-8').splitlines()
            subject = argv[argv.index('-s') + 1]
            attachments = [argv[i + 1] for i, a in enumerate(argv) if a == '--attach']
            body = args_file.with_suffix('.body').read_text(encoding='utf-8')
            mails['success' if 'SUCCESS' in subject else 'failure'] = (attachments, body)
        self.assertEqual(sorted(mails), ['failure', 'success'])
        success_files, success_body = mails['success']
        self.assertIn('tank/media', success_body)
        self.assertNotIn('tank/missing', success_body)  # 0.0.22: job 2's errors were in job 1's report
        self.assertEqual({Path(f).stem for f in success_files}, {by_job[1].stem})
        failure_files, failure_body = mails['failure']
        self.assertIn('dataset does not exist', failure_body)
        self.assertNotIn('tank/media', failure_body)
        self.assertEqual({Path(f).stem for f in failure_files}, {by_job[2].stem})


class FakeClock:
    """Deterministic stand-in for datetime.datetime.now() and time.sleep()."""

    def __init__(self, start):
        self.now_value = start
        self.sleeps = []

    def now(self):
        return self.now_value

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now_value += dt.timedelta(seconds=seconds)


class ReserveLogDateTests(unittest.TestCase):

    def reserve(self, folder, clock, **kwargs):
        fake_datetime = types.SimpleNamespace(datetime=types.SimpleNamespace(now=clock.now))
        with patch.object(app, 'datetime', fake_datetime), patch.object(app.time, 'sleep', clock.sleep):
            return app.reserve_log_date(str(folder), 'Job', **kwargs)

    def test_free_second_is_claimed_without_waiting(self):
        with tempfile.TemporaryDirectory(prefix='snap reserve ') as folder:
            clock = FakeClock(dt.datetime(2030, 1, 1, 0, 0, 0, 400000))
            self.assertEqual(self.reserve(folder, clock), '2030-01-01_00_00_00')
            self.assertEqual(clock.sleeps, [])
            self.assertEqual(os.listdir(folder), ['Job-Date-2030-01-01_00_00_00.log'])

    def test_taken_seconds_are_skipped_and_existing_files_untouched(self):
        with tempfile.TemporaryDirectory(prefix='snap reserve ') as folder:
            taken_log = Path(folder, 'Job-Date-2030-01-01_00_00_00.log')
            taken_log.write_text('other run\n', encoding='utf-8')
            Path(folder, 'Job-Date-2030-01-01_00_00_01.err').write_text('older err\n', encoding='utf-8')
            Path(folder, 'Other-Date-2030-01-01_00_00_02.log').write_text('', encoding='utf-8')  # other prefix
            clock = FakeClock(dt.datetime(2030, 1, 1, 0, 0, 0, 400000))
            self.assertEqual(self.reserve(folder, clock), '2030-01-01_00_00_02')
            self.assertEqual(len(clock.sleeps), 2)
            self.assertTrue(all(0 < s <= 1.01 for s in clock.sleeps), clock.sleeps)
            self.assertEqual(taken_log.read_text(encoding='utf-8'), 'other run\n')
            self.assertTrue(Path(folder, 'Job-Date-2030-01-01_00_00_02.log').is_file())

    def test_gives_up_with_a_clear_error(self):
        with tempfile.TemporaryDirectory(prefix='snap reserve ') as folder:
            for second in range(3):
                Path(folder, f'Job-Date-2030-01-01_00_00_0{second}.log').write_text('', encoding='utf-8')
            clock = FakeClock(dt.datetime(2030, 1, 1, 0, 0, 0))
            with self.assertRaisesRegex(RuntimeError, 'unique log file name .* after 3 attempts'):
                self.reserve(folder, clock, attempts=3)


class MailUsesCurrentRunFilesTests(unittest.TestCase):

    def test_newer_files_of_another_run_are_not_attached(self):
        with tempfile.TemporaryDirectory(prefix='snap mail ') as folder:
            own = {ext: Path(folder, f'Job-Date-2030-01-01_00_00_00.{ext}') for ext in ('log', 'err')}
            other = {ext: Path(folder, f'Job-Date-2030-01-01_00_00_01.{ext}') for ext in ('log', 'err')}
            own['log'].write_text('own log line\n', encoding='utf-8')
            own['err'].write_text('', encoding='utf-8')
            other['log'].write_text('other job log\n', encoding='utf-8')
            other['err'].write_text('other job error\n', encoding='utf-8')
            for path in other.values():  # the other run wrote last
                os.utime(path, (time.time() + 60, time.time() + 60))
            with patch.object(app, 'send_mail', return_value=(0, '')) as send:
                app.MailTo(Mock(), Mock(), 'user@example.com', folder, prefix='Job',
                           log_date='2030-01-01_00_00_00')
            _subject, body, _recipient, attachments = send.call_args.args
            self.assertIn('own log line', body)
            self.assertNotIn('other job', body)
            self.assertEqual(attachments, [str(own['log'])])  # empty own .err is not attached

    def test_without_current_files_newest_files_are_still_used(self):
        """Guard test: the documented fallback to the newest files is unchanged."""
        with tempfile.TemporaryDirectory(prefix='snap mail ') as folder:
            Path(folder, 'Job-Date-2030-01-01_00_00_01.log').write_text('newest log\n', encoding='utf-8')
            Path(folder, 'Job-Date-2030-01-01_00_00_01.err').write_text('newest err\n', encoding='utf-8')
            with patch.object(app, 'send_mail', return_value=(0, '')) as send:
                app.MailTo(Mock(), Mock(), 'user@example.com', folder, prefix='Job',
                           log_date='2030-01-01_00_00_09')
            body = send.call_args.args[1]
            self.assertIn('newest log', body)
            self.assertIn('newest err', body)


if __name__ == '__main__':
    unittest.main()
