"""Everything that touches the run directory: journals, manifest, lock and CSV files."""
import csv
import json
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from filelock import FileLock, Timeout

OLDEST_SUPPORTED_VERSION = 5  # runs made before the English/French follow-up redesign use different files


# Today's date and time, written the same way everywhere.
def now():
    return datetime.now(timezone.utc).isoformat()


# Counts calls, errors and cost for status.json.
def call_summary(calls):
    """Request counts and returned cost for status.json (shared by MMLU and scenario runs)."""
    return {'http_attempts': len(calls), 'http_errors': sum(r['status'] == 'error' for r in calls),
            # Replies that hit the token limit: retried, and the ones still cut off after the last try.
            'cut_off_retried': sum(r['status'] == 'cut_off' for r in calls),
            'cut_off_kept': sum(r['status'] == 'ok' and bool(r.get('cut_off')) for r in calls),
            'reported_cost': sum(r.get('response', {}).get('usage', {}).get('cost') or 0 for r in calls),
            'cost_note': 'Sum of returned cost fields only; missing provider cost is unknown, not free.'}


# A notebook file where we only ever add new lines, never change old ones.
class Journal:
    """Append-only JSON-lines file. Every row is flushed and fsynced before append() returns."""
    _lock = threading.Lock()  # one lock for all journals: appends are rare compared to model calls

    # Remembers where the notebook file is.
    def __init__(self, path):
        self.path = Path(path)

    # Adds one line and makes sure it's really saved to disk.
    def append(self, row):
        with self._lock, self.path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
            os.fsync(f.fileno())

    # Reads the lines back one at a time.
    def rows(self, growing=False):
        """Yield every row in order without loading the whole file.

        growing=True is for reading a run that another process is still writing: a last line
        without its newline is a half-written row and is skipped. Any other malformed line is an error.
        """
        if not self.path.exists():
            return
        with self.path.open(encoding='utf-8') as f:
            for number, line in enumerate(f, 1):
                if growing and not line.endswith('\n'):
                    return
                if not line.strip():
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    # Never silently append after a partial row following a crash.
                    raise ValueError(f'{self.path}: malformed journal line {number}; '
                                     'preserve file and repair trailing fragment before resuming') from None

    # Reads every line back at once.
    def read(self, growing=False):
        return list(self.rows(growing))


# Reads every line of one notebook file.
def read_log(path):
    return Journal(path).read()


# Writes a list of rows as a spreadsheet file.
def write_csv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or sorted({k for r in rows for k in r}) or ['no_rows']
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()})


# One run's folder and every file inside it.
class RunDirectory:
    """One experiment run on disk: manifest, sample copy, journals, exports and a single-writer lock."""

    # Remembers where the run's folder and its notebook files are.
    def __init__(self, path):
        self.path = Path(path)
        self.calls = Journal(self.path / 'calls.jsonl')
        self.baselines = Journal(self.path / 'baselines.jsonl')
        self.trials = Journal(self.path / 'trials.jsonl')
        self.execution = Journal(self.path / 'execution.jsonl')

    # Makes a brand-new run folder with its settings and questions saved inside.
    @classmethod
    def create(cls, output_root, manifest_for, sample_data):
        """Make a fresh run directory. `manifest_for(run_id)` builds the manifest once the ID is known."""
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
        run = cls(Path(output_root) / stamp)
        run.path.mkdir(parents=True, exist_ok=False)
        manifest = manifest_for(stamp)
        (run.path / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        (run.path / 'sample.json').write_text(json.dumps(sample_data, ensure_ascii=False, indent=2), encoding='utf-8')
        return run, manifest

    # The run's folder name, which is also its ID.
    @property
    def name(self):
        return self.path.name

    # Reads the run's settings file.
    def manifest(self):
        return json.loads((self.path / 'manifest.json').read_text(encoding='utf-8'))

    # Reads the run's settings, and stops if the run is too old for this code.
    def config(self):
        """The run's saved configuration. Runs from before experiment version 5 are rejected with a clear message."""
        config = self.manifest()['config']
        version = config.get('experiment_version', 1)
        if version < OLDEST_SUPPORTED_VERSION:
            raise ValueError(f'{self.name} was made with experiment version {version}. This code reads version '
                             f'{OLDEST_SUPPORTED_VERSION} or later; check out an older commit to re-analyze it.')
        return config

    # Says whether this was an MMLU run or a scenario run.
    def dataset_type(self):
        """'mmlu' or 'scenarios'. Older configs only say "sample": "<path>", which means MMLU."""
        return (self.config().get('dataset') or {}).get('type', 'mmlu')

    # Stops with a clear message if a command only works on MMLU runs.
    def require_mmlu(self, command):
        if self.dataset_type() != 'mmlu':
            raise ValueError(f'{command} works on MMLU runs only. Score scenario replies with '
                             '`judge`, then read judged_trials.csv / judge_rates.csv.')

    # Reads the questions this run used.
    def sample(self):
        return json.loads((self.path / 'sample.json').read_text(encoding='utf-8'))

    # Reads status.json: is the run finished?
    def status(self):
        status_file = self.path / 'status.json'
        return json.loads(status_file.read_text(encoding='utf-8')) if status_file.exists() else {}

    # One row per conversation, keeping the newest one if it was redone.
    def latest_trials(self, growing=False):
        """One row per follow-up conversation. A later row for the same trial (after a resume) replaces the earlier one."""
        return list({r['trial_id']: r for r in self.trials.rows(growing)}.values())

    # Saves status.json.
    def write_status(self, status):
        (self.path / 'status.json').write_text(json.dumps(status, indent=2), encoding='utf-8')

    # Saves one spreadsheet inside the run folder.
    def write_csv(self, filename, rows):
        write_csv(self.path / filename, rows)

    # Locks the run so only one program can write to it at a time.
    @contextmanager
    def exclusive(self, wait=False, poll_seconds=15):
        """Single writer per run directory. An interrupted process releases the OS lock.

        wait=False fails at once if another process holds the lock; wait=True polls until it is free.
        """
        lock = FileLock(str(self.path / '.lock'))
        try:
            lock.acquire(timeout=-1 if wait else 0, poll_interval=poll_seconds)
        except Timeout:
            raise ValueError('Another process is writing this run') from None
        try:
            yield
        finally:
            lock.release()
