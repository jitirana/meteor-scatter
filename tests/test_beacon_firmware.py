"""Runs the host test of the 6 m beacon sketch (beacon/tests) when g++ is available."""
import shutil
import subprocess
from pathlib import Path

import pytest

RUN = Path(__file__).resolve().parent.parent / "beacon" / "tests" / "run.sh"


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ not installed")
def test_beacon_host_test(tmp_path):
    out = subprocess.run(["sh", str(RUN)], capture_output=True, text=True, env={"TMPDIR": str(tmp_path),
                         "PATH": "/usr/local/bin:/usr/bin:/bin"})
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip().endswith("all tests passed")
