import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
DATA = Path(__file__).resolve().parent / "data"
for sub in ("part", "fixture", "assembly", "prep"):
    p = str(TOOLS / sub)
    if p not in sys.path:
        sys.path.insert(0, p)


def run_tool(script, *args, cwd=None):
    """Run a tool CLI with the current interpreter; return CompletedProcess (text)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg")
    return subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env)


@pytest.fixture
def data_dir():
    return DATA
