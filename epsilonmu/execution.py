"""Bounded subprocess execution. This is not a security sandbox."""

import json
from hashlib import sha256
import os
import subprocess
import sys
import tempfile
import time
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    stdout: str
    stderr: str
    exit_code: int | None
    runtime: float
    timed_out: bool
    trace: dict | None = None


def run_script(path: str | Path, timeout: float = 10, instrument: bool = False,
               *, forward_env: tuple[str, ...] = (), trace_plan=None) -> RunResult:
    path = Path(path).resolve()
    if timeout <= 0:
        raise ValueError('timeout must be positive')
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='epsilonmu-') as directory:
        allowed = ('SYSTEMROOT','WINDIR','TEMP','TMP','TMPDIR','LANG','LC_ALL','LC_CTYPE')
        env = {name: os.environ[name] for name in (*allowed,*forward_env) if name in os.environ}
        env['MPLBACKEND'] = 'Agg'
        copy = Path(directory) / path.name
        shutil.copy2(path, copy)
        command = [sys.executable, str(copy)]
        if instrument:
            command = [sys.executable, str(Path(__file__).with_name('_probe.py')), str(copy)]
        if trace_plan and instrument and sha256(copy.read_bytes()).hexdigest() == trace_plan['digest']:
            from uuid import uuid4
            config = Path(directory) / uuid4().hex
            output = Path(directory) / uuid4().hex
            config.write_text(json.dumps(trace_plan))
            command.extend((str(config), str(output)))
        else:
            output = None
        try:
            completed = subprocess.run(command, cwd=directory,
                                       env=env, capture_output=True, text=True,
                                       timeout=timeout, errors='replace')
            trace = None
            if output and output.is_file() and output.stat().st_size <= 1048576 and completed.returncode == 0:
                try:
                    candidate = json.loads(output.read_text())
                    if isinstance(candidate, dict) and candidate.get('run_id') == trace_plan['run_id']:
                        trace = candidate
                except (OSError, ValueError):
                    pass
            return RunResult(completed.stdout, completed.stderr, completed.returncode,
                             time.monotonic() - start, False, trace)
        except subprocess.TimeoutExpired as exc:
            def decode(value):
                return value.decode(errors='replace') if isinstance(value, bytes) else (value or '')
            return RunResult(decode(exc.stdout), decode(exc.stderr), None,
                             time.monotonic() - start, True)
