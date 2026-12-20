#!/usr/bin/python3
from asyncio.log import logger
import os
import re
import datetime
import logging
import subprocess
import argparse
import glob
import sys
import time
from typing import List, NamedTuple, Tuple, Optional
import tempfile
import tomllib
from pathlib import Path
from modules.mqtt_report import RunReporter, validate_config as validate_mqtt_config, worker as mqtt_worker
from modules.mqtt_reporting import capture_command, run_worker_if_requested

__version__ = "0.0.23"

class CustomLogger(logging.Logger):
    def __init__(self, name, log_filename):
        super().__init__(name)

        # Set up formatter for log messages
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

        # Set up log file handler
        file_handler = logging.FileHandler(log_filename)
        file_handler.setLevel(logging.DEBUG)  # or INFO as desired
        file_handler.setFormatter(formatter)
        self.addHandler(file_handler)

        # Set up console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.addHandler(console_handler)
        
def setup_logger(log_folder: str, log_date: str, prefix: str = "SnapBeforeWatchTower") -> Tuple[logging.Logger, logging.Logger, str]:
    """
    Creates two loggers:
      - main logger: INFO to console, DEBUG to .log
      - error logger: ERROR to console and ERROR to .err

    Returns: (logger, error_logger, err_filepath)
    """
    os.makedirs(log_folder, exist_ok=True)

    log_filepath = os.path.join(log_folder, f"{prefix}-Date-{log_date}.log")
    err_filepath = os.path.join(log_folder, f"{prefix}-Date-{log_date}.err")

    fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    def _build_logger(name: str, level: int, handlers: List[logging.Handler]) -> logging.Logger:
        lg = logging.getLogger(name)
        lg.setLevel(level)
        lg.propagate = False  # do not double-log via root logger

        # Prevent duplicate handlers if the script is run multiple times in-process
        if lg.handlers:
            # If you *really* want to rebuild handlers each time, clear:
            lg.handlers.clear()

        for h in handlers:
            h.setFormatter(fmt)
            lg.addHandler(h)

        return lg

    # Main logger handlers
    file_h = logging.FileHandler(log_filepath)
    file_h.setLevel(logging.DEBUG)

    console_h = logging.StreamHandler()
    console_h.setLevel(logging.INFO)

    logger = _build_logger(
        name="SnapBeforeWatchTower",
        level=logging.DEBUG,
        handlers=[file_h, console_h],
    )

    # Error logger handlers (err file + console)
    err_file_h = logging.FileHandler(err_filepath)
    err_file_h.setLevel(logging.ERROR)

    err_console_h = logging.StreamHandler()
    err_console_h.setLevel(logging.ERROR)

    error_logger = _build_logger(
        name="SnapBeforeWatchTowerError",
        level=logging.ERROR,
        handlers=[err_file_h, err_console_h],
    )

    return logger, error_logger, err_filepath

def choose_log_folder(preferred_root_folder: str, fallback_folder: str | None = None) -> str:
    """
    If running as root, use preferred_root_folder.
    If not root, use fallback_folder or a temp directory.
    Ensures the returned folder exists and is writable.
    """
    is_root = (os.geteuid() == 0)

    if is_root:
        os.makedirs(preferred_root_folder, exist_ok=True)
        return preferred_root_folder

    # Not root: use fallback
    if fallback_folder is None:
        fallback_folder = os.path.join(tempfile.gettempdir(), "SnapBeforeWatchTower")

    os.makedirs(fallback_folder, exist_ok=True)
    return fallback_folder

def runtime_base_dir() -> str:
    """Return the persistent application directory for source and frozen execution.

    A frozen executable built into a conventional project ``dist/`` directory uses
    the project directory as its persistent base so runtime logs do not pollute
    ``dist/``. A frozen executable deployed elsewhere keeps using its executable
    directory, while source execution keeps using the source directory.
    """
    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent
        if executable_dir.name == "dist":
            return str(executable_dir.parent)
        return str(executable_dir)
    return os.path.dirname(os.path.abspath(__file__))


def pick_log_folder(script_log_folder: str, tmp_name: str = "SnapBeforeWatchTower") -> str:
    """Create the application-local log folder; propagate failure without fallback.

    tmp_name is retained for compatibility with existing callers but is unused.
    """
    os.makedirs(script_log_folder, exist_ok=True)
    return script_log_folder


def reserve_log_date(log_folder: str, prefix: str, attempts: int = 30) -> str:
    """Claim a run timestamp no other run with the same prefix uses; return it.

    Log files are named PREFIX-Date-YYYY-MM-DD_HH_MM_SS.{log,err,digest}. Two runs
    with the same prefix that start within the same second (for example two cron
    entries for different configurations at the same minute) used to share one
    group: each success mail then carried the other job's output, and a run that
    finished first could delete the shared .err while the other was still writing
    to it. The .log file is created with O_EXCL as the claim; when that second is
    already taken, wait for the next second and try again. File names, retention
    grouping and mail selection keep their existing format.
    """
    for _ in range(attempts):
        current = datetime.datetime.now()
        log_date = current.strftime('%Y-%m-%d_%H_%M_%S')
        group = [os.path.join(log_folder, f"{prefix}-Date-{log_date}.{ext}") for ext in ('log', 'err', 'digest')]
        if not any(os.path.lexists(path) for path in group[1:]):
            try:
                os.close(os.open(group[0], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666))
                return log_date
            except FileExistsError:
                pass
        time.sleep(max(0.0, 1.0 - current.microsecond / 1_000_000) + 0.01)
    raise RuntimeError(
        f"Could not claim a unique log file name in {log_folder} after {attempts} attempts; "
        "another run with the same [logging].prefix appears to be starting every second."
    )


class CommandError(RuntimeError):
    def __init__(self, cmd, returncode, stdout, stderr):
        super().__init__(f"Command failed ({returncode}): {' '.join(cmd)}")
        self.cmd = cmd
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class MissingDatasetsError(RuntimeError):
    """Final run failure raised for one or more configured datasets that do not exist."""

    def __init__(self, datasets):
        self.datasets = tuple(datasets)
        label = "dataset" if len(self.datasets) == 1 else "datasets"
        names = ", ".join(self.datasets)
        super().__init__(f"Missing ZFS {label} (dataset does not exist): {names}")


class DatasetCommandFailuresError(RuntimeError):
    """Final run failure after continuable per-dataset ZFS list/destroy errors were recorded."""

    def __init__(self, failures, missing_datasets=()):
        self.failures = tuple(failures)
        self.missing_datasets = tuple(missing_datasets)
        failed_names = ", ".join(dataset for dataset, _exc in self.failures)
        parts = [f"ZFS list/destroy failure on dataset(s): {failed_names}"]
        if self.missing_datasets:
            parts.append("missing dataset(s): " + ", ".join(self.missing_datasets))
        super().__init__("; ".join(parts))


def is_missing_dataset_error(exc):
    """Return True only for command failures whose ZFS stderr says the dataset is absent."""
    stderr = getattr(exc, "stderr", "") or ""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    lowered = stderr.lower()
    return "dataset does not exist" in lowered or "no such pool or dataset" in lowered


def remember_missing_dataset(error_logger, missing_datasets, dataset, exc):
    """Record a known missing-dataset failure once; continuation is decided by configuration."""
    if not is_missing_dataset_error(exc):
        return False
    if dataset not in missing_datasets:
        missing_datasets.append(dataset)
    error_logger.error(
        f"Missing ZFS dataset: {dataset}. ZFS reported that the dataset does not exist; "
        "recorded as a run failure."
    )
    return True


def is_checked_zfs_list_or_destroy_error(exc):
    """Return True only for checked ZFS list/destroy failures raised by run_cmd()."""
    if not isinstance(exc, CommandError):
        return False
    cmd = tuple(getattr(exc, 'cmd', ()) or ())
    return len(cmd) >= 2 and cmd[0] == 'zfs' and cmd[1] in {'list', 'destroy'}


def remember_dataset_command_failure(error_logger, failures, dataset, exc):
    """Record one continuable per-dataset ZFS list/destroy failure for final run failure."""
    failures.append((dataset, exc))
    command = ' '.join(getattr(exc, 'cmd', ()) or ())
    detail = (getattr(exc, 'stderr', '') or '').strip()
    suffix = f": {detail}" if detail else ''
    error_logger.error(
        f"ZFS command failure for dataset {dataset}: {command}{suffix}. Recorded as a run failure."
    )


def handle_dataset_command_failure(
    error_logger,
    dataset,
    exc,
    missing_datasets,
    other_failures,
    continue_on_missing_dataset,
    continue_on_other_failures,
):
    """Apply the two per-dataset continuation policies; return True when caller should continue."""
    if is_missing_dataset_error(exc):
        remember_missing_dataset(error_logger, missing_datasets, dataset, exc)
        if continue_on_missing_dataset:
            error_logger.error(
                f"continue_on_missing_dataset=true; continuing with the next configured dataset after {dataset}."
            )
            return True
        error_logger.error(
            f"continue_on_missing_dataset=false; stopping immediately after missing dataset {dataset}."
        )
        raise MissingDatasetsError([dataset]) from exc

    if is_checked_zfs_list_or_destroy_error(exc):
        if continue_on_other_failures:
            remember_dataset_command_failure(error_logger, other_failures, dataset, exc)
            error_logger.error(
                f"continue_on_other_failures=true; continuing with the next configured dataset after {dataset}."
            )
            return True
        error_logger.error(
            f"continue_on_other_failures=false; stopping immediately after ZFS command failure on {dataset}."
        )

    return False


def run_cmd(cmd, logger=None, error_logger=None, check=True, dry_run=False):
    """
    Runs a command with captured stdout/stderr so the terminal doesn't get spammed.
    If check=True, raises CommandError on failure.
    If dry_run=True, does NOT execute the command.
    """
    if dry_run:
        #if logger:
        #    logger.info(f"[DRY-RUN] Would run: {' '.join(cmd)}")
        # mimic a successful completed process
        capture_command(cmd, planned=True)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    
    # errors="replace": a child (or a translated ZFS message) may emit bytes that
    # are invalid in the current locale. Strict decoding raised UnicodeDecodeError
    # and bypassed CommandError and the per-dataset continuation policies.
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    capture_command(cmd, proc.stderr, proc.returncode)

    if proc.returncode != 0:
        if error_logger:
            error_logger.error(f"Command failed: {' '.join(cmd)} (rc={proc.returncode})")
            if proc.stderr.strip():
                error_logger.error(proc.stderr.strip())
        if check:
            raise CommandError(cmd, proc.returncode, proc.stdout, proc.stderr)

    return proc


RECURSIVE_DATASET_OPTIONS = frozenset({"-r", "--recursive"})


class DatasetFileError(ValueError):
    """Invalid dataset-list entry; raised before any Docker, snapshot or retention work."""


class DatasetEntry(NamedTuple):
    """One non-blank dataset-file line: the dataset name, its recursive flag and line number."""

    name: str
    recursive: bool
    line_number: int


def parse_dataset_line(line, line_number, logger=None):
    """Parse one dataset-file line; return None for a blank line.

    ``NAME`` is a literal dataset (unchanged behaviour). ``NAME: -r`` or
    ``NAME: --recursive`` selects NAME and all nested filesystems/volumes.
    ZFS names may contain ':' so only the text after the LAST ':' is examined,
    and only when every token there is a supported option. Anything else stays
    a literal dataset name exactly as in earlier releases; an option-like but
    unsupported suffix is warned about so a typo is visible in log and terminal.
    """
    text = line.strip()
    if not text:
        return None
    if ":" in text:
        name, _, suffix = text.rpartition(":")
        tokens = suffix.split()
        if tokens and all(token in RECURSIVE_DATASET_OPTIONS for token in tokens):
            name = name.strip()
            if not name:
                raise DatasetFileError(
                    f"dataset file line {line_number}: missing dataset name before '{suffix.strip()}'"
                )
            return DatasetEntry(name, True, line_number)
        if tokens and tokens[0].startswith("-") and logger is not None:
            logger.warning(
                "Dataset file line %d: '%s' is not a supported option (supported: -r, --recursive); "
                "the whole line is used as a literal dataset name: %s",
                line_number, suffix.strip(), text,
            )
    return DatasetEntry(text, False, line_number)


def read_dataset_entries(path, logger=None):
    """Read the UTF-8 dataset file (a leading byte-order mark is ignored; CRLF is accepted)."""
    with open(path, "r", encoding="utf-8-sig") as handle:
        lines = handle.read().splitlines()
    entries = []
    for line_number, line in enumerate(lines, start=1):
        entry = parse_dataset_line(line, line_number, logger)
        if entry is not None:
            entries.append(entry)
    return entries


def list_recursive_datasets(logger, error_logger, dataset):
    """Return DATASET and every nested filesystem/volume, parent first.

    Read-only ``zfs list``; it also runs in dry-run so the preview uses the real
    tree. Every returned name must be DATASET or below it, otherwise the output
    is rejected as a checked ``zfs list`` failure instead of being acted upon.
    """
    cmd = ["zfs", "list", "-H", "-o", "name", "-r", "-t", "filesystem,volume", dataset]
    proc = run_cmd(cmd, logger, error_logger, check=True)
    names = []
    for line in proc.stdout.splitlines():
        name = line.rstrip("\r")
        if name.strip() and name not in names:
            names.append(name)
    unexpected = [name for name in names if name != dataset and not name.startswith(dataset + "/")]
    if dataset not in names or unexpected:
        reason = (
            f"unexpected dataset name(s) in recursive zfs list output for {dataset}: {', '.join(unexpected)}"
            if unexpected else f"recursive zfs list output did not include {dataset}"
        )
        error_logger.error(reason)
        raise CommandError(cmd, proc.returncode, proc.stdout, reason)
    names.remove(dataset)
    return [dataset] + names


def expand_dataset_entries(logger, error_logger, entries):
    """Turn file entries into the ordered per-dataset work list.

    Literal lines are kept exactly as before (duplicates included). A recursive
    line is replaced, at its position, by the parent and its descendants. An
    expanded dataset is skipped when a literal line already names it or an
    earlier recursive line already added it, so no dataset is snapshotted twice
    because of overlapping recursive entries. A failed expansion keeps the
    parent at its position and returns the error in ``deferred_failures`` so the
    coordinator applies the normal continuation policies when it reaches it.
    """
    literal_names = {entry.name for entry in entries if not entry.recursive}
    datasets, deferred_failures, expanded = [], {}, set()
    for entry in entries:
        if not entry.recursive:
            datasets.append(entry.name)
            continue
        logger.info(f"Expanding recursive dataset entry (line {entry.line_number}): {entry.name}")
        try:
            found = list_recursive_datasets(logger, error_logger, entry.name)
        except CommandError as exc:
            error_logger.error(
                f"Could not expand recursive dataset entry {entry.name} (line {entry.line_number}); "
                "it will be recorded as a failed dataset when processing reaches it."
            )
            deferred_failures[len(datasets)] = exc
            datasets.append(entry.name)
            continue
        added, skipped = [], []
        for name in found:
            if name in literal_names or name in expanded:
                skipped.append(name)
            else:
                expanded.add(name)
                added.append(name)
        datasets.extend(added)
        logger.info(
            f"Recursive entry {entry.name} expanded to {len(added)} dataset(s): "
            + (", ".join(added) if added else "(none)")
        )
        if skipped:
            logger.info(
                f"Recursive entry {entry.name}: skipped {len(skipped)} dataset(s) already listed elsewhere "
                f"in the dataset file: {', '.join(skipped)}"
            )
    return datasets, deferred_failures


def get_newest_files(log_dir, prefix):
    files = glob.glob(os.path.join(log_dir, f"{glob.escape(prefix)}-Date-*"))
    # Use modification time (mtime) which is more portable than creation time
    files.sort(key=os.path.getmtime, reverse=True)
    
    newest_log = None
    newest_err = None

    for file in files:
        ext = os.path.splitext(file)[-1][1:]  # Get the file extension without the dot
        if ext == "log" and not newest_log:
            newest_log = file
        elif ext == "err" and not newest_err:
            newest_err = file
        
        if newest_log and newest_err:
            break

    return newest_log, newest_err

# This is is for the send mail part
def send_mail(subject, body, recipient, attachment_files=None):
    # Put all options before the recipient. This is more compatible with mail/mailx variants.
    mail_command = ['mail', '-s', subject]

    if attachment_files:
        for file in attachment_files:
            mail_command.extend(['--attach', file])

    mail_command.append(recipient)

    if not body:
        body = "No mail body was generated. Check attached logs.\n"

    process = subprocess.Popen(mail_command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr_output = process.communicate(input=body.encode())

    mail_exit_code = process.returncode
    capture_command(mail_command, stderr_output, mail_exit_code)

    return mail_exit_code, stderr_output.decode().strip()

# This is for the send mail function
# In case one needs to be notified of errors
def MailTo(
    logger,
    error_logger,
    recipient,
    log_folder,
    subject="SnapBeforeWatchTower report - logs attached",
    intro="",
    prefix="SnapBeforeWatchTower",
    title="",
    comment="",
    name="",
    log_date=None,
):
    """Put the run name and comment in the body; keep the caller's subject intact."""
    print_separator(logger)
    logger.info("Preparing email report...")

    newest_log, newest_err = get_newest_files(log_folder, prefix)
    if log_date:
        # Prefer this run's own files, so a concurrent run with the same prefix
        # cannot supply the report; fall back to the newest file only when the
        # current one is unavailable (the existing behaviour).
        current_log = os.path.join(log_folder, f"{prefix}-Date-{log_date}.log")
        current_err = os.path.join(log_folder, f"{prefix}-Date-{log_date}.err")
        if os.path.isfile(current_log):
            newest_log = current_log
        if os.path.isfile(current_err):
            newest_err = current_err

    attachment_files = []
    body = ""

    heading = name or title
    if heading:
        body += heading + "\n\n"
    if comment:
        body += comment + "\n\n"

    if intro:
        body += intro.strip() + "\n\n"

    # Attach latest .err first if it exists and is non-empty.
    if newest_err and os.path.isfile(newest_err):
        try:
            if os.path.getsize(newest_err) > 0:
                attachment_files.append(newest_err)
                with open(newest_err, "r", encoding="utf-8", errors="replace") as f:
                    body += "\n----------\n\n.err file\n" + f.read()
        except Exception as e:
            error_logger.error(f"Could not read err file for mail body: {e}")

    # Attach latest .log if present.
    if newest_log:
        attachment_files.append(newest_log)
        if os.path.isfile(newest_log):
            with open(newest_log, "r", encoding="utf-8", errors="replace") as f:
                body += "\n----------\n\n.log file\n" + f.read()

    if not body.strip():
        body = "No log content was found. Check the script output on the host.\n"

    mail_exit_code, stderr_output = send_mail(subject, body, recipient, attachment_files)

    if mail_exit_code == 0:
        return WasMailSent(logger, error_logger, 0, "")
    return WasMailSent(logger, error_logger, mail_exit_code, stderr_output)


def WasMailSent(logger, error_logger, MailExitCode, popenstderr):
    """Log mail transport outcome and return True only when the mail command succeeds."""
    if MailExitCode == 0:
        print_separator(logger)
        logger.info('Mail was sent successfully')
        return True

    print_separator(logger, error_logger)
    error_logger.error(f'There was an error sending the mail (exit code {MailExitCode})')
    error_logger.error('This is what popen said')
    error_logger.error('')
    error_logger.error(popenstderr or 'No stderr was returned by the mail command')
    error_logger.error('')
    error_logger.error('----------')
    return False

def parse_older_than(value):
    pattern = r'^(\d+)([dwm])$'
    match = re.match(pattern, value)
    if not match:
        raise argparse.ArgumentTypeError("Invalid retention age. Use format 'Nd', 'Nw', or 'Nm' (N=integer).")

    try:
        num = int(match.group(1))
        unit = match.group(2)
        if unit == 'd':
            duration = datetime.timedelta(days=num)
        elif unit == 'w':
            duration = datetime.timedelta(weeks=num)
        else:
            duration = datetime.timedelta(days=num * 30)  # 30 days per month
        # Reject an impossible cutoff before any snapshot or Docker work begins.
        datetime.datetime.now() - duration
        return duration
    except (OverflowError, ValueError) as exc:
        raise argparse.ArgumentTypeError(
            "Retention age is outside the supported range for a date cutoff."
        ) from exc


def create_snapshot(logger, error_logger, dataset, dry_run=False):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H_%M_%S")
    snapshot_name = f"SnapBeforeWatchTower-Date-{timestamp}"
    full_snapshot_name = f"{dataset}@{snapshot_name}"
    logger.info(f"Creating snapshot of: {dataset}")
    logger.debug(f"Full snapshot name: {full_snapshot_name}")

    if dry_run:
        logger.info("")
        logger.info(f"[DRY-RUN] Would create snapshot: {full_snapshot_name}")
        capture_command(["zfs", "snapshot", full_snapshot_name], planned=True)
        return

    try:
        proc = subprocess.run(["zfs", "snapshot", full_snapshot_name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, errors="replace", check=True)
        capture_command(proc.args, proc.stderr, proc.returncode)
    except subprocess.CalledProcessError as e:
        capture_command(e.cmd, e.stderr, e.returncode)
        print_separator(logger, error_logger)
        error_logger.error(f"Error creating snapshot of {dataset}. Command output: {e.stderr.strip()}")
        raise e

def extract_snapshot_date(snapshot_name):
    # Assuming the snapshot name has the format 'SnapBeforeWatchTower-Date2023-05-28_09_33_17'
    date_str = snapshot_name.split('Date', 1)[-1]
    return datetime.datetime.strptime(date_str, "%Y-%m-%d_%H_%M_%S")

def is_older_than(logger, error_logger, snapshot_date_str, older_than):
    try:
        snapshot_date = datetime.datetime.strptime(snapshot_date_str, "%Y-%m-%d_%H_%M_%S")
        return datetime.datetime.now() - snapshot_date > older_than
    except ValueError as e:
        error_logger.error(f"Date conversion error: {str(e)}")
        return False  # Assume not older to prevent accidental deletion

   
def delete_old_snapshots(
    logger: logging.Logger,
    error_logger: logging.Logger,
    dataset: str,
    older_than: datetime.timedelta,
    retain_count: int,
    dry_run=False
) -> None:
    """
    Correct retention behavior:
      - always keep the newest `retain_count` matching snapshots (by parsed timestamp)
      - for older snapshots beyond that, delete only those older than cutoff

    Snapshot name pattern expected:
      SnapBeforeWatchTower-Date-YYYY-MM-DD_HH_MM_SS
      (also accepts DateYYYY... or Date-YYYY... via regex)
    """
    snap_regex = re.compile(
        r"^(?P<full>.+)@SnapBeforeWatchTower-Date-?(?P<ts>\d{4}-\d{2}-\d{2}_\d{2}_\d{2}_\d{2})$"
    )

    # List snapshots (non-recursive, matching your current behavior)
    # If you want recursive, change to: ["zfs","list","-H","-t","snapshot","-o","name","-r",dataset]
    proc = run_cmd(["zfs", "list", "-H", "-t", "snapshot", "-o", "name", dataset], logger, error_logger, check=True)
    if proc.returncode != 0:
        error_logger.error(f"Error listing snapshots for {dataset}: {proc.stderr.strip()}")
        return

    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return

    snaps = []
    for s in lines:
        m = snap_regex.match(s)
        if not m:
            continue
        ts_str = m.group("ts")
        try:
            ts = datetime.datetime.strptime(ts_str, "%Y-%m-%d_%H_%M_%S")
        except ValueError as e:
            error_logger.error(f"Skipping snapshot with unparseable timestamp: {s} ({e})")
            continue
        snaps.append((ts, s))

    if not snaps:
        return

    # Newest first
    snaps.sort(key=lambda x: x[0], reverse=True)

    # Always keep newest retain_count
    keep_set = set(s for _, s in snaps[:max(retain_count, 0)])

    cutoff = datetime.datetime.now() - older_than

    # Only delete snapshots not in keep_set AND older than cutoff
    to_delete = [s for ts, s in snaps if (s not in keep_set and ts < cutoff)]

    logger.info(f"[{dataset}] Found {len(snaps)} matching snapshots (retain_count={retain_count}).")
    logger.info(f"[{dataset}] Cutoff time: {cutoff.strftime('%Y-%m-%d %H:%M:%S')}  (older_than={older_than})")
    logger.info(f"[{dataset}] Will delete {len(to_delete)} snapshot(s).")

    logger.info("")

    if not to_delete:
        logger.info(f"[{dataset}] Nothing to delete.")
        return

    for snap_name in to_delete:
        run_cmd(
            ["zfs", "destroy", snap_name],
            logger=logger,
            error_logger=error_logger,
            check=True,
            dry_run=dry_run,
        )
        if dry_run:
            logger.info(f"[DRY-RUN] Would delete snapshot: {snap_name}")
        else:
            logger.info(f"Deleted snapshot: {snap_name}")


def delete_old_files(
    logger: logging.Logger,
    error_logger: logging.Logger,
    log_folder: str,
    older_than: datetime.timedelta,
    retain_count: int,
    dry_run=False,
    prefix: str = "SnapBeforeWatchTower",
) -> None:
    """
    Deletes old log groups (.log/.err/.digest) based on embedded timestamp, while keeping
    at least `retain_count` newest timestamp groups overall.

    Fixes the edge case where `eligible_for_deletion[:-0]` would become empty.
    """
    os.makedirs(log_folder, exist_ok=True)

    # Matches:
    #   PREFIX-Date-YYYY-MM-DD_HH_MM_SS.log|err|digest
    # and some minor variations you already support
    date_pattern = re.compile(
        r"^" + re.escape(prefix) + r"[-_][Dd]ate[-_]?(?P<ts>\d{4}-\d{2}-\d{2}_\d{2}_\d{2}_\d{2})\.(?P<ext>log|err|digest)$"
    )

    files_by_ts: dict[datetime.datetime, List[str]] = {}

    for filename in os.listdir(log_folder):
        m = date_pattern.search(filename)
        if not m:
            continue
        ts_str = m.group("ts")
        try:
            ts = datetime.datetime.strptime(ts_str, "%Y-%m-%d_%H_%M_%S")
        except ValueError:
            continue
        files_by_ts.setdefault(ts, []).append(filename)

    if not files_by_ts:
        return

    # Oldest -> newest
    all_dates = sorted(files_by_ts.keys())

    cutoff = datetime.datetime.now() - older_than
    eligible = [d for d in all_dates if d < cutoff]

    # Ensure we keep at least `retain_count` newest groups overall
    keep_needed = max(retain_count, 0)
    currently_kept = len(all_dates) - len(eligible)

    if currently_kept < keep_needed:
        # We must retain some of the newest dates from the eligible list
        to_retain = keep_needed - currently_kept
        if to_retain > 0:
            eligible = eligible[:-to_retain]  # keep newest `to_retain` among eligible

    # Delete all files for the remaining eligible date groups
    for d in eligible:
        for filename in files_by_ts.get(d, []):
            path_to_file = os.path.join(log_folder, filename)
            if dry_run:
                logger.info(f"[DRY-RUN] Would delete file: {filename}")
            else:
                try:
                    os.remove(path_to_file)
                    logger.info(f"Deleted file: {filename}")
                except Exception as e:
                    error_logger.error(f"Failed to delete file: {filename}. Error: {e}")

def print_separator(logger, error_logger=None):
    separator_length = 20
    separator = "\n" + "\n" + "-" * separator_length + "\n"
    
    if error_logger:
        error_logger.error(separator)
    else:
        logger.info(separator)

def save_docker_image_digests(
    logger: logging.Logger,
    error_logger: logging.Logger,
    log_folder: str,
    log_date: str,
    dry_run=False,
    prefix: str = "SnapBeforeWatchTower",
) -> Optional[str]:
    """
    Save `docker images --digests` output to a .digest file that shares the same
    timestamp as the .log/.err group for this run.

    Returns the digest filepath on success, or None on failure.
    """

    if dry_run:
        logger.info("[DRY-RUN] Would collect docker image digests")
        return None

    os.makedirs(log_folder, exist_ok=True)

    filename = f"{prefix}-Date-{log_date}.digest"
    filepath = os.path.join(log_folder, filename)

    # Run docker and capture output
    proc = subprocess.run(
        ["docker", "images", "--digests"],
        capture_output=True,
        text=True,
        errors="replace",
    )

    capture_command(["docker", "images", "--digests"], proc.stderr, proc.returncode)
    if proc.returncode != 0:
        # Don’t leave behind an empty/partial file
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except Exception:
            pass

        error_logger.error("Failed to collect docker image digests.")
        if proc.stderr.strip():
            error_logger.error(proc.stderr.strip())
        else:
            error_logger.error("No stderr from docker. Is the Docker daemon running?")
        return None

    # Write output only on success
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(proc.stdout)
        logger.info(f"Wrote docker image digests: {filepath}")
        return filepath
    except Exception as e:
        error_logger.error(f"Failed to write digest file {filepath}: {e}")
        return None


def default_log_prefix() -> str:
    """Use the real source/executable basename, excluding its final extension."""
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().stem


def load_report_settings(document):
    """Validate optional logging/report tables; preserve TOML-decoded comment newlines."""
    values = {}
    for section, keys in [('logging', {'prefix'}), ('report', {'title', 'name', 'comment'})]:
        table = document.get(section, {})
        if not isinstance(table, dict):
            raise ValueError(f'[{section}] must be a TOML table')
        unknown = set(table) - keys
        if unknown:
            raise ValueError(f'[{section}] contains unsupported key(s): {", ".join(sorted(unknown))}')
        for key in keys:
            value = table.get(key, '')
            if not isinstance(value, str) or '\0' in value:
                raise ValueError(f'[{section}].{key} must be a string without NUL')
            if key != 'comment':
                if '\n' in value or '\r' in value:
                    raise ValueError(f'[{section}].{key} must be a single-line string')
                value = value.strip()
            values[key] = value
    prefix = values['prefix'] or default_log_prefix()
    # Keep the prefix within one filename and out of glob/regex syntax. This
    # prevents generated files and email lookup from escaping their log folder.
    if values['prefix'] and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', prefix):
        raise ValueError('[logging].prefix must start with a letter/digit and contain only letters, digits, dots, underscores or hyphens')
    return prefix, values['title'], values['name'], values['comment']


def load_app_config(path):
    """Load and validate the single TOML configuration file used by the application."""
    config_path = Path(path).expanduser().resolve()
    with config_path.open('rb') as handle:
        document = tomllib.load(handle)
    if not isinstance(document, dict):
        raise ValueError('configuration root must be a TOML table')

    supported_sections = {'application', 'mail', 'mqtt', 'logging', 'report'}
    unknown_sections = set(document) - supported_sections
    if unknown_sections:
        names = ', '.join(sorted(unknown_sections))
        raise ValueError(f'unsupported configuration section(s): {names}')

    log_prefix, report_title, report_name, report_comment = load_report_settings(document)

    application = document.get('application')
    if not isinstance(application, dict):
        raise ValueError('missing required [application] table')
    app_keys = {
        'command', 'dataset_file', 'older_than', 'retain_count', 'dry_run',
        'continue_on_missing_dataset', 'continue_on_other_failures',
    }
    required_app_keys = {'command', 'dataset_file', 'older_than', 'retain_count', 'dry_run'}
    unknown_app = set(application) - app_keys
    if unknown_app:
        names = ', '.join(sorted(unknown_app))
        raise ValueError(f'[application] contains unsupported key(s): {names}')
    missing_app = required_app_keys - set(application)
    if missing_app:
        names = ', '.join(sorted(missing_app))
        raise ValueError(f'[application] is missing required key(s): {names}')

    command = application['command']
    if not isinstance(command, str) or command not in {'create', 'delete'}:
        raise ValueError('[application].command must be "create" or "delete"')

    dataset_file = application['dataset_file']
    if not isinstance(dataset_file, str) or not dataset_file.strip() or '\0' in dataset_file:
        raise ValueError('[application].dataset_file must be a nonempty string without NUL')
    dataset_path = Path(dataset_file.strip()).expanduser()
    if not dataset_path.is_absolute():
        dataset_path = config_path.parent / dataset_path
    dataset_path = dataset_path.resolve()

    older_than_raw = application['older_than']
    if not isinstance(older_than_raw, str):
        raise ValueError('[application].older_than must be a string such as "7d", "2w", or "1m"')
    try:
        older_than = parse_older_than(older_than_raw.strip())
    except argparse.ArgumentTypeError as exc:
        raise ValueError(f'[application].older_than: {exc}') from exc

    retain_count = application['retain_count']
    if type(retain_count) is not int:
        raise ValueError('[application].retain_count must be an integer')
    dry_run = application['dry_run']
    if type(dry_run) is not bool:
        raise ValueError('[application].dry_run must be true or false')
    continue_on_missing_dataset = application.get('continue_on_missing_dataset', True)
    if type(continue_on_missing_dataset) is not bool:
        raise ValueError('[application].continue_on_missing_dataset must be true or false')
    continue_on_other_failures = application.get('continue_on_other_failures', True)
    if type(continue_on_other_failures) is not bool:
        raise ValueError('[application].continue_on_other_failures must be true or false')

    mail = document.get('mail', {})
    if not isinstance(mail, dict):
        raise ValueError('[mail] must be a TOML table')
    mail_keys = {'enabled', 'recipient', 'on_success'}
    unknown_mail = set(mail) - mail_keys
    if unknown_mail:
        names = ', '.join(sorted(unknown_mail))
        raise ValueError(f'[mail] contains unsupported key(s): {names}')
    mail_enabled = mail.get('enabled', False)
    if type(mail_enabled) is not bool:
        raise ValueError('[mail].enabled must be true or false')
    mail_on_success = mail.get('on_success', False)
    if type(mail_on_success) is not bool:
        raise ValueError('[mail].on_success must be true or false')
    recipient = mail.get('recipient', '')
    if not isinstance(recipient, str) or '\0' in recipient:
        raise ValueError('[mail].recipient must be a string without NUL')
    recipient = recipient.strip()
    if mail_enabled and not recipient:
        raise ValueError('[mail].recipient must be set when [mail].enabled=true')
    if not mail_enabled:
        recipient = None
        mail_on_success = False

    mqtt = document.get('mqtt', {})
    if not isinstance(mqtt, dict):
        raise ValueError('[mqtt] must be a TOML table')
    mqtt_config = validate_mqtt_config(
        mqtt,
        base_dir=config_path.parent,
        dry_run=dry_run,
        config_path=config_path,
    )

    if mqtt_config and report_title:
        mqtt_config['title'] = report_title

    args = argparse.Namespace(
        command=command,
        file=str(dataset_path),
        older_than=older_than,
        retain_count=retain_count,
        send_mail=recipient,
        mail_on_success=mail_on_success,
        dry_run=dry_run,
        continue_on_missing_dataset=continue_on_missing_dataset,
        continue_on_other_failures=continue_on_other_failures,
        config_path=str(config_path),
        log_prefix=log_prefix,
        report_title=report_title,
        report_name=report_name,
        report_comment=report_comment,
    )
    return args, mqtt_config


def main():
    run_worker_if_requested()  # Source/frozen live transport; no job/CLI work in worker.
    # Private entry point used only by the frozen PyInstaller executable for the
    # bounded MQTT publish worker. Keeping configuration JSON on stdin ensures
    # broker credentials never appear in the process command line.
    if getattr(sys, "frozen", False) and sys.argv[1:] == ["--mqtt-publish-worker"]:
        try:
            mqtt_worker()
        except Exception as exc:
            # Match mqtt_report.py's source-mode worker contract: expose only the
            # exception class, never exception text, credentials, or request JSON.
            sys.stderr.write(type(exc).__name__)
            raise SystemExit(1)
        return

    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description='Create ZFS snapshots or apply retention using one TOML configuration file.',
        epilog=(
            'Examples:\n'
            '  python3 SnapBeforeWatchTower.py --help\n'
            '  python3 SnapBeforeWatchTower.py --version\n'
            '  sudo python3 SnapBeforeWatchTower.py -c config.toml\n'
            '  sudo ./dist/SnapBeforeWatchTower -c config.toml\n\n'
            'Operational settings belong in TOML, not separate CLI flags:\n'
            '  [application] command="create" snapshots each dataset, then applies retention;\n'
            '                command="delete" only applies snapshot and log retention.\n'
            '  dataset_file, older_than, retain_count, dry_run, and continuation policies\n'
            '  are application settings. A dataset_file line "NAME: -r" or\n'
            '  "NAME: --recursive" also covers every dataset nested below NAME.\n'
            '  [mail] and [mqtt] configure notifications.\n'
            '  [logging].prefix names log files. [report].name sets the run name in MQTT\n'
            '  and the email body; comment follows the name. Neither changes mail subjects.\n'
            '  [report].title supplies the fallback friendly report name and email heading;\n'
            '  comment accepts TOML \\n escapes and multiline strings.\n\n'
            'Runtime requires Linux and root, including dry-run. Dry-run still lists ZFS\n'
            'snapshots, writes logs, and can send enabled mail/MQTT notifications.\n'
            'Logs use application-local logs/ with no fallback; a binary in dist/\n'
            'uses its parent project logs/ to keep dist/ clean.\n'
            'File paths inside TOML are relative to that configuration file.\n'
            'See configs/config-example.toml for every setting and README.md for full usage.'
        ),
    )
    parser.add_argument('-c', metavar='CONFIG', required=True, help='Required for operation: load all settings from this TOML file; relative CONFIG uses the current working directory')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}', help='Show the application version and exit')
    cli = parser.parse_args()
    try:
        args, mqtt_config = load_app_config(cli.c)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
        parser.error(f'Cannot load configuration: {exc}')
    with RunReporter(mqtt_config, args.command, __version__, dry_run=args.dry_run, comment=args.report_comment, name=args.report_name) as reporter:
        run(args, reporter)


def run(args, reporter):
    """Execute the original operation flow with an attached final-outcome observer."""
    global err_filepath
    
    dry_run = args.dry_run
    log_prefix = getattr(args, "log_prefix", default_log_prefix())
    report_title = getattr(args, "report_title", "") or default_log_prefix()
    report_name = getattr(args, "report_name", "")
    report_comment = getattr(args, "report_comment", "")
    report_prefix = "SnapBeforeWatchTower DRY-RUN" if dry_run else "SnapBeforeWatchTower"

    # Use the fixed application-local log folder; propagate failure without fallback.
    # In a PyInstaller one-file build, __file__ points into the temporary bundle
    # extraction directory. runtime_base_dir() keeps build output clean by using
    # the project root when the frozen executable lives in dist/, while preserving
    # the existing source-mode location and sensible deployed-binary behavior.
    preferred_log_folder = os.path.join(runtime_base_dir(), "logs")
    log_folder = pick_log_folder(preferred_log_folder)
    # A unique timestamp per run, even when another run with the same prefix
    # starts in the same second; see reserve_log_date().
    log_date = reserve_log_date(log_folder, log_prefix)

    # Create separate loggers for main logs and error logs
    logger, error_logger, err_filepath = setup_logger(log_folder, log_date, prefix=log_prefix)
    reporter.attach(error_logger)

    mqtt_config = getattr(reporter, 'config', None)
    mqtt_enabled = bool(mqtt_config and mqtt_config.get('_completion_enabled', False))
    mqtt_live_enabled = bool(mqtt_config and mqtt_config.get('LiveMQTTEnabled', False))
    mqtt_on_success = bool(mqtt_config.get('on_success', False)) if mqtt_config else False
    logger.info(
        "Notification policy: dry_run=%s; mail_enabled=%s; mail_on_success=%s; "
        "MQTT_JSON_Status=%s; SendMQTTOnSuccess=%s; LiveMQTTEnabled=%s",
        dry_run, bool(args.send_mail), bool(args.mail_on_success), mqtt_enabled, mqtt_on_success, mqtt_live_enabled,
    )

    if dry_run:
        logger.info("========== DRY-RUN MODE ENABLED ==========")

    # If not root: log once, optionally mail, and exit BEFORE running zfs/docker/etc.
    if os.geteuid() != 0:
        msg = (
            ("SnapBeforeWatchTower dry-run must be run as root (sudo). " if dry_run else "This script must be run as root (sudo). ")
            + f"Logs were written to: {log_folder}."
        )
        error_logger.error(msg)

        if args.send_mail:
            try:
                MailTo(
                    logger,
                    error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=log_prefix, title=report_title, comment=report_comment, name=report_name, log_date=log_date,
                    subject=f"{report_prefix} FAILED - not run as root",
                    intro=msg,
                )
            except Exception as mail_e:
                error_logger.error(f"Additionally failed to send mail: {mail_e}")

        sys.exit(1)

    had_error = False
    missing_datasets = []
    other_dataset_failures = []
    continue_on_missing_dataset = getattr(args, 'continue_on_missing_dataset', True)
    continue_on_other_failures = getattr(args, 'continue_on_other_failures', True)

    try:
        reporter.update(phase='read_dataset_list')
        # Read the dataset file inside the try block, so bad paths also trigger error mail.
        entries = read_dataset_entries(args.file, logger)
        if any(entry.recursive for entry in entries):
            reporter.update(phase='expand_recursive_datasets')
        datasets, deferred_failures = expand_dataset_entries(logger, error_logger, entries)

        reporter.plan(datasets)
        if args.command == 'create':
            reporter.update(phase='docker_digest_inventory')
            save_docker_image_digests(logger, error_logger, log_folder, log_date, dry_run=dry_run, prefix=log_prefix)

            print_separator(logger)
            logger.info("Starting snapshot creation..." + (" [DRY-RUN]" if dry_run else ""))

            for index, dataset in enumerate(datasets):
                reporter.begin_item(index, dataset)

                print_separator(logger)

                try:
                    if index in deferred_failures:
                        raise deferred_failures[index]
                    create_snapshot(logger, error_logger, dataset, dry_run=dry_run)

                    # 🔹 NEW: spacing between create and stats
                    logger.info("")

                    reporter.update(phase='snapshot_retention')
                    delete_old_snapshots(logger, error_logger, dataset, args.older_than, args.retain_count, dry_run=dry_run)
                    reporter.end_item(index, dataset)
                except (subprocess.CalledProcessError, CommandError) as exc:
                    reporter.end_item(index, dataset, exc)
                    if handle_dataset_command_failure(
                        error_logger,
                        dataset,
                        exc,
                        missing_datasets,
                        other_dataset_failures,
                        continue_on_missing_dataset,
                        continue_on_other_failures,
                    ):
                        continue
                    raise

            print_separator(logger)
            if missing_datasets or other_dataset_failures:
                logger.info(
                    "Snapshot creation processing completed; one or more per-dataset failures were "
                    "recorded and the final run result will be failure."
                )
            else:
                logger.info("Snapshot creation completed.")

            reporter.update(phase='log_retention', current_item='')
            delete_old_files(logger, error_logger, log_folder, args.older_than, args.retain_count, dry_run=dry_run, prefix=log_prefix)

        elif args.command == 'delete':
            print_separator(logger)
            logger.info("Starting snapshot deletion..." + (" [DRY-RUN]" if dry_run else ""))

            print_separator(logger)

            for index, dataset in enumerate(datasets):
                reporter.begin_item(index, dataset)
                try:
                    if index in deferred_failures:
                        raise deferred_failures[index]
                    delete_old_snapshots(logger, error_logger, dataset, args.older_than, args.retain_count, dry_run=dry_run)
                    reporter.end_item(index, dataset)
                except CommandError as exc:
                    reporter.end_item(index, dataset, exc)
                    if handle_dataset_command_failure(
                        error_logger,
                        dataset,
                        exc,
                        missing_datasets,
                        other_dataset_failures,
                        continue_on_missing_dataset,
                        continue_on_other_failures,
                    ):
                        print_separator(logger)
                        continue
                    raise
                # 🔹 NEW: spacing between create and stats
                print_separator(logger)


            if missing_datasets or other_dataset_failures:
                logger.info(
                    "Snapshot deletion processing completed; one or more per-dataset failures were "
                    "recorded and the final run result will be failure."
                )
            else:
                logger.info("Snapshot deletion completed.")

            print_separator(logger)

            reporter.update(phase='log_retention', current_item='')
            delete_old_files(logger, error_logger, log_folder, args.older_than, args.retain_count, dry_run=dry_run, prefix=log_prefix)

        if other_dataset_failures:
            raise DatasetCommandFailuresError(other_dataset_failures, missing_datasets)
        if missing_datasets:
            raise MissingDatasetsError(missing_datasets)

    except DatasetCommandFailuresError as e:
        had_error = True
        error_logger.error(f"Run failed after continuing past one or more per-dataset ZFS command failures: {e}")

        if args.send_mail:
            try:
                MailTo(
                    logger,
                    error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=log_prefix, title=report_title, comment=report_comment, name=report_name, log_date=log_date,
                    subject=f"{report_prefix} FAILED - dataset command failure",
                    intro=(
                        ("SnapBeforeWatchTower dry-run continued past configured per-dataset ZFS command failures, but the run " if dry_run
                         else "SnapBeforeWatchTower continued past configured per-dataset ZFS command failures, but the run ")
                        + f"still failed. {e}"
                    ),
                )
            except Exception as mail_e:
                error_logger.error(f"Additionally failed to send mail: {mail_e}")
        raise

    except MissingDatasetsError as e:
        had_error = True
        error_logger.error(f"Run failed because one or more configured datasets are missing: {e}")

        if args.send_mail:
            try:
                MailTo(
                    logger,
                    error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=log_prefix, title=report_title, comment=report_comment, name=report_name, log_date=log_date,
                    subject=f"{report_prefix} FAILED - missing dataset",
                    intro=(
                        (
                            ("SnapBeforeWatchTower dry-run processed the remaining configured datasets, but the run " if dry_run
                             else "SnapBeforeWatchTower processed the remaining configured datasets, but the run ")
                            if continue_on_missing_dataset
                            else
                            ("SnapBeforeWatchTower dry-run stopped immediately because a configured ZFS dataset does not exist. " if dry_run
                             else "SnapBeforeWatchTower stopped immediately because a configured ZFS dataset does not exist. ")
                        )
                        + f"The run failed. {e}"
                    ),
                )
            except Exception as mail_e:
                error_logger.error(f"Additionally failed to send mail: {mail_e}")
        raise

    except Exception as e:
        had_error = True
        error_logger.error(f"Fatal error: {e}")

        # Send error mail when mail is enabled.
        if args.send_mail:
            try:
                MailTo(
                    logger,
                    error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=log_prefix, title=report_title, comment=report_comment, name=report_name, log_date=log_date,
                    subject=f"{report_prefix} FAILED - logs attached",
                    intro=("SnapBeforeWatchTower dry-run failed. See attached logs." if dry_run else "SnapBeforeWatchTower failed. See attached logs."),
                )
            except Exception as mail_e:
                error_logger.error(f"Additionally failed to send mail: {mail_e}")
        raise

    finally:
        # If run was successful and user asked for mail on success
        if (not had_error) and args.send_mail and args.mail_on_success:
            logger.info(
                "Success mail report enabled; attempting %s success mail delivery.",
                "DRY-RUN" if dry_run else "LIVE",
            )
            try:
                delivered = MailTo(
                    logger,
                    error_logger,
                    recipient=args.send_mail,
                    log_folder=log_folder,
                    prefix=log_prefix, title=report_title, comment=report_comment, name=report_name, log_date=log_date,
                    subject=f"{report_prefix} SUCCESS - logs attached",
                    intro=("SnapBeforeWatchTower dry-run completed successfully. Logs attached." if dry_run else "SnapBeforeWatchTower completed successfully. Logs attached."),
                )
                if delivered is False:
                    error_logger.error(
                        "Success mail report was attempted but the local mail command reported delivery failure."
                    )
            except Exception as mail_e:
                error_logger.error(f"Failed to send success mail: {mail_e}")
        elif (not had_error) and args.send_mail:
            logger.info(
                "Success mail report suppressed because [mail].on_success=false%s.",
                " (DRY-RUN)" if dry_run else "",
            )

        # Check if the .err file is empty, and remove it if it is
        if os.path.exists(err_filepath) and os.path.getsize(err_filepath) == 0:
            os.remove(err_filepath)

if __name__ == "__main__":
    main()
