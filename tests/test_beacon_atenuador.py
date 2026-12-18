import importlib.util
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _load():
    spec = importlib.util.spec_from_file_location("beacon_atenuador", DOCS / "beacon_atenuador.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pi_pad_is_about_10_db_and_matched():
    mod = _load()
    att, swr = mod.pi_pad(mod.RS, mod.RP)
    assert 9.0 < att < 11.0
    assert swr < 1.1


def test_drawing_renders(tmp_path):
    out = tmp_path / "aten.svg"
    subprocess.run([sys.executable, str(DOCS / "beacon_atenuador.py"), str(out)], check=True)
    assert out.read_text(encoding="utf-8").rstrip().endswith("</svg>")
