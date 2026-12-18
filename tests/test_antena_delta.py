import importlib.util
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _load():
    spec = importlib.util.spec_from_file_location("antena_delta", DOCS / "antena_delta.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_loop_is_about_one_wavelength():
    mod = _load()
    assert 5.9 < mod.PERIM < 6.3
    assert abs(mod.TOP + 2 * mod.SIDE - mod.PERIM) < 1e-9
    assert mod.TRI_H > 0


def test_dipole_pattern_broadside_max_and_null_on_axis():
    mod = _load()
    import math
    assert abs(mod.dipole_gain(math.pi / 2) - 1.0) < 1e-9
    assert mod.dipole_gain(0.0) == 0.0


def test_drawing_renders(tmp_path):
    out = tmp_path / "delta.svg"
    subprocess.run([sys.executable, str(DOCS / "antena_delta.py"), str(out)], check=True)
    assert out.read_text(encoding="utf-8").rstrip().endswith("</svg>")


def test_choke_on_50mm_mast_is_enough_and_below_self_resonance():
    mod = _load()
    l_uh, x_ohm, used = mod.choke(6, 50)
    assert 500 < x_ohm < 800
    assert used < 1.2
    # a thin 25 mm mast needs more cable for less reactance
    assert mod.choke(8, 25)[1] < 400
