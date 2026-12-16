"""Gain / site-noise test: measurement on synthetic captures and the recommendation."""
import numpy as np

from meteorscatter import fmhunt, gaintest


def fake_capture(noise_rms, tone=0.0, n=200_000, seed=0):
    """uint8 I/Q like rtl_sdr: complex noise (+ an optional strong tone) around 127.5, clipped."""
    rng = np.random.default_rng(seed)
    z = (rng.normal(0, noise_rms, n) + 1j * rng.normal(0, noise_rms, n)) + tone * np.exp(2j * np.pi * 0.11 * np.arange(n))
    out = np.empty(2 * n)
    out[0::2], out[1::2] = z.real, z.imag
    return np.clip(np.round(out * 127.5 + 127.5), 0, 255).astype(np.uint8).tobytes()


def test_measure_floor_and_clipping():
    quiet = gaintest.measure(fake_capture(0.02))
    loud = gaintest.measure(fake_capture(0.04))
    assert loud[0] - quiet[0] == __import__("pytest").approx(6.0, abs=0.7)    # twice the rms = +6 dB
    assert quiet[1] == 0
    assert gaintest.measure(fake_capture(0.05, tone=1.2))[1] > 0.01           # strong signal clips


def sweep_with(model):
    """Run sweep() with a fake rtl_sdr whose output depends on the -g value."""
    def runner(cmd):
        g = float(cmd[cmd.index("-g") + 1])
        rms, tone = model(g)
        return fake_capture(rms, tone, seed=int(g * 10))
    return gaintest.sweep(95.3, gains=[0.9, 7.7, 14.4, 19.7, 25.4, 29.7, 33.8, 37.2, 40.2, 43.4, 49.6],
                          runner=runner, log=None)


def db(x):
    return 10 ** (x / 20)


def test_recommend_with_load_quiet_site():
    # receiver noise rises with gain up to the ADC; the antenna adds 8 dB of noise once the gain is enough
    rx = lambda g: 0.003 * db(g * 0.5)                         # internal noise grows slower than the gain
    ant = lambda g: 0.0012 * db(g)                              # external noise follows the gain
    load = sweep_with(lambda g: (rx(g), 0.0))
    antenna = sweep_with(lambda g: (float(np.hypot(rx(g), ant(g))), 0.0))
    gain, lines = gaintest.recommend(antenna, load)
    assert 25 <= gain <= 40
    assert any("Ganho recomendado" in x for x in lines)


def test_recommend_flags_overload_and_noise():
    load = sweep_with(lambda g: (0.002 * db(g * 0.3), 0.0))
    antenna = sweep_with(lambda g: (0.02 * db(g * 0.3), 1.1 if g >= 40 else 0.0))   # +20 dB noise, clips at 40
    gain, lines = gaintest.recommend(antenna, load)
    assert gain < 40
    assert any("Saturação" in x and "40.2" in x for x in lines)
    assert any("Mais de 10 dB" in x for x in lines)


def test_recommend_without_load():
    antenna = sweep_with(lambda g: (0.003 * db(min(g, 30)), 0.0))   # floor stops rising above 30 dB
    gain, lines = gaintest.recommend(antenna)
    assert 25 <= gain <= 33 and "carga de 50" in lines[-1]


def rows(floors):
    return {"mhz": 95.3, "rows": [{"gain": g, "floor_db": f, "clip": 0.0, "peak_dbfs": -30} for g, f in floors]}


# The Pi's first real sweep, 50 ohm load at 95.3 MHz (a few points): flat, then +7 dB at the top.
PI_LOAD = [(0.9, -15.63), (7.7, -15.54), (19.7, -15.40), (29.7, -14.55), (37.2, -12.76), (43.4, -10.55),
           (48.0, -8.35), (49.6, -9.01)]
PI_LOAD_LED = [(0.9, -15.65), (7.7, -15.62), (19.7, -15.33), (29.7, -14.59), (37.2, -12.72), (43.4, -10.49),
               (48.0, -8.29), (49.6, -9.07)]


def test_two_load_sweeps_give_no_gain():
    gain, lines = gaintest.recommend(rows(PI_LOAD_LED), rows(PI_LOAD))
    assert gain is None and any("praticamente iguais" in x for x in lines)


def test_load_alone_gives_no_gain():
    gain, lines = gaintest.recommend(rows([(g, f) for g, f in PI_LOAD if g < 30]))
    assert gain is None and any("Quase não sobe" in x for x in lines)
    gain, lines = gaintest.recommend(rows(PI_LOAD))            # +6.6 dB at the top: back-end noise
    assert gain == 48.0


def test_capture_command_and_cli(monkeypatch, tmp_path, capsys):
    cmd = gaintest.capture_cmd(95.3, 29.7, "00000100")
    assert cmd[:3] == ["rtl_sdr", "-d", "00000100"] and cmd[cmd.index("-f") + 1] == "95700000"
    monkeypatch.setattr(gaintest, "sweep", lambda mhz, dev, gains, log: {"mhz": mhz, "rows": [
        {"gain": g, "floor_db": -60 + g, "clip": 0.0, "peak_dbfs": -20} for g in gains]})
    out = tmp_path / "carga.json"
    assert fmhunt.main(["gain", "--mhz", "95.3", "--gains", "1,10,20,30", "--save", str(out)]) == 0
    assert gaintest.load_json(out)["rows"][3]["gain"] == 30
    assert "Ganho sugerido" in capsys.readouterr().out


def test_gain_zero_refused():
    assert 0.0 not in gaintest.R820T_GAINS
    with __import__("pytest").raises(ValueError):
        gaintest.capture_cmd(95.3, 0, "0")
