"""The soft-keying perfboard must match its netlist (no shorts, every net joined)."""
import copy
import importlib.util
import pathlib
import subprocess
import sys

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"


def load():
    spec = importlib.util.spec_from_file_location("beacon_chave", DOCS / "beacon_chave.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_layout_matches_netlist():
    assert load().check() == []


def test_check_finds_short_and_open():
    b = load()
    b.TRACES = copy.deepcopy(b.TRACES)
    b.TRACES["GATE"][0] = [(12, 0), (12, 5)]          # runs past Q2 gate into nothing, then into +VSW
    b.TRACES["GATE"].append([(12, 5), (12, 6)])
    assert any("touches" in e for e in b.check())
    b = load()
    b.TRACES = copy.deepcopy(b.TRACES)
    b.TRACES["+VSW"] = [[(13, 4), (13, 8)]]           # C1 and C6 left open
    assert any("+VSW" in e for e in b.check())


def test_drawing_renders(tmp_path):
    out = tmp_path / "chave.svg"
    subprocess.run([sys.executable, str(DOCS / "beacon_chave.py"), str(out)], check=True)
    assert out.read_text(encoding="utf-8").rstrip().endswith("</svg>")
