"""The perfboard layout must match the beacon netlist (no shorts, every net joined)."""
import copy
import importlib.util
import pathlib
import subprocess
import sys

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"


def load():
    spec = importlib.util.spec_from_file_location("beacon_pcb", DOCS / "beacon_pcb.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_layout_matches_netlist():
    assert load().check() == []


def test_check_finds_short_and_open():
    pcb = load()
    pcb.TRACES = copy.deepcopy(pcb.TRACES)
    pcb.TRACES["KEY"][0].append((20, 10))            # runs into R5 (PTT side)
    assert any("touches" in e for e in pcb.check())
    pcb = load()
    pcb.TRACES = copy.deepcopy(pcb.TRACES)
    pcb.TRACES["GATE"] = [[(30, 5), (30, 12)]]       # C1 left open
    assert any("GATE" in e for e in pcb.check())


def test_drawings_render(tmp_path):
    for script in ("beacon_pcb.py", "beacon_filtro.py"):
        out = tmp_path / (script + ".svg")
        subprocess.run([sys.executable, str(DOCS / script), str(out)], check=True)
        assert out.read_text(encoding="utf-8").rstrip().endswith("</svg>")
