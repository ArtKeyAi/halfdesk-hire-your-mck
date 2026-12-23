"""The suite's private Python: its packages live in ~/.hire-your-mck, made on first use, so nothing is added to yours."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

WIN = os.name == 'nt'
HOME = Path.home() / '.hire-your-mck'
VENV = HOME / 'venv'
VENV_PY = VENV / ('Scripts/python.exe' if WIN else 'bin/python')
# Every one has a permissive licence (MIT, BSD, HPND). pypdf reads PDFs; the skill also knows pymupdf, which is AGPL.
PACKAGES = ['python-pptx>=1.0,<2', 'openpyxl>=3.1,<4', 'jsonschema>=4.0,<5', 'pillow>=9', 'pypdf>=4']
READY = VENV / 'ready-1'  # raise the number when PACKAGES change
QUIET = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}


def ready() -> bool:
    return READY.exists() and VENV_PY.exists()


def _run(*cmd: str) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, **QUIET)
    if done.returncode:
        raise RuntimeError((done.stderr or done.stdout).strip()[-600:] or f'{cmd[0]} stopped with code {done.returncode}')


def make() -> None:
    """Makes the private Python once. Two callers at the same time: the second waits for the first."""
    HOME.mkdir(parents=True, exist_ok=True)
    lock = HOME / 'making'
    until = time.time() + 900
    while not ready():
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 600 or time.time() > until:
                lock.unlink(missing_ok=True)  # left behind by a run that was stopped
            time.sleep(1)
            continue
        try:
            uv = shutil.which('uv')
            if uv:
                if not VENV_PY.exists():
                    _run(uv, 'venv', '-q', '--python', '>=3.10', str(VENV))
                _run(uv, 'pip', 'install', '-q', '--python', str(VENV_PY), *PACKAGES)
            else:
                if not VENV_PY.exists():
                    _run(sys.executable, '-m', 'venv', str(VENV))
                _run(str(VENV_PY), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', *PACKAGES)
            READY.write_text('ok', encoding='utf-8')
        finally:
            lock.unlink(missing_ok=True)


def rerun_inside() -> None:
    """Runs this same command again with the private Python, unless this is it already."""
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if sys.version_info < (3, 10):
        raise RuntimeError(f'This needs Python 3.10 or newer. The one here is {sys.version.split()[0]}: get a newer one at python.org.')
    make()
    env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'}
    # stdin carries arguments too long for a command line
    done = subprocess.run([str(VENV_PY), sys.argv[0], '--args-from-stdin'], input='\0'.join(sys.argv[1:]), text=True, encoding='utf-8', env=env,
                          stdout=sys.stdout, stderr=sys.stderr, **QUIET)
    sys.exit(done.returncode)
