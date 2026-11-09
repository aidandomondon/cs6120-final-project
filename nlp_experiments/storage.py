"""Everything that touches the run directory: journals, manifest, lock and CSV files."""
import csv
import fcntl
import json
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


class Journal:
    """Append-only JSON-lines file. Every row is flushed and fsynced before append() returns."""
    _lock = threading.Lock()  # one lock for all journals: appends are rare compared to model calls

    def __init__(self, path):
        self.path = Path(path)

    def append(self, row):
        with self._lock, self.path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
            os.fsync(f.fileno())

    def read(self):
        if not self.path.exists():
            return []
        rows = []
        for index, line in enumerate(self.path.read_text(encoding='utf-8').splitlines()):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                # Never silently append after a partial row following a crash.
                raise ValueError(f'{self.path}: malformed journal line {index + 1}; '
                                 'preserve file and repair trailing fragment before resuming') from None
        return rows


def read_log(path):
    return Journal(path).read()


def write_csv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or sorted({k for r in rows for k in r}) or ['no_rows']
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()})


class RunDirectory:
    """One experiment run on disk: manifest, sample copy, journals, exports and a single-writer lock."""

    def __init__(self, path):
        self.path = Path(path)
        self.calls = Journal(self.path / 'calls.jsonl')
        self.baselines = Journal(self.path / 'baselines.jsonl')
        self.trials = Journal(self.path / 'trials.jsonl')
        self.execution = Journal(self.path / 'execution.jsonl')

    @classmethod
    def create(cls, output_root, manifest_for, sample_data):
        """Make a fresh run directory. `manifest_for(run_id)` builds the manifest once the ID is known."""
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
        run = cls(Path(output_root) / stamp)
        run.path.mkdir(parents=True, exist_ok=False)
        manifest = manifest_for(stamp)
        (run.path / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
        (run.path / 'sample.json').write_text(json.dumps(sample_data, ensure_ascii=False, indent=2))
        return run, manifest

    @property
    def name(self):
        return self.path.name

    def manifest(self):
        return json.loads((self.path / 'manifest.json').read_text())

    def sample(self):
        return json.loads((self.path / 'sample.json').read_text())

    def status(self):
        status_file = self.path / 'status.json'
        return json.loads(status_file.read_text()) if status_file.exists() else {}

    def write_status(self, status):
        (self.path / 'status.json').write_text(json.dumps(status, indent=2))

    def write_csv(self, filename, rows):
        write_csv(self.path / filename, rows)

    @contextmanager
    def exclusive(self):
        """Single writer per run directory. An interrupted process releases the OS lock."""
        handle = (self.path / '.lock').open('a')
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.close()
            raise ValueError('Another process is writing this run') from None
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
            handle.close()
