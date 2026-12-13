import datetime as dt

import numpy as np

from meteorscatter import fmwatch

RATE = 50_000          # scaled-down test: 50 kS/s, channel +/-7.5 kHz
T0 = dt.datetime(2026, 12, 14, 6, 30, 0, tzinfo=dt.timezone.utc)


def band_noise(rng, n, half_bw, rate):
    x = rng.normal(size=n) + 1j * rng.normal(size=n)
    f = np.fft.fftfreq(n, 1 / rate)
    X = np.fft.fft(x)
    X[np.abs(f) > half_bw] = 0
    y = np.fft.ifft(X)
    return y / np.std(y)


def synthetic(seconds=75, seed=3):
    """Noise + strong narrow spurs + three meteor pings + one long lift."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    x = 0.05 * (rng.normal(size=n) + 1j * rng.normal(size=n))
    for f0 in (2_000, -3_100, 5_500):                       # dongle spurs inside the channel
        x += 0.6 * np.exp(2j * np.pi * f0 * t)
    for start, dur in ((25, 0.3), (33, 1.0), (41, 2.5), (50, 12.0)):
        a, b = int(start * RATE), int((start + dur) * RATE)
        x[a:b] += 0.35 * band_noise(rng, b - a, 6_000, RATE)  # wide FM-like echo, ~+14 dB
    return x.astype(np.complex64)


def detect(x, **kw):
    det = fmwatch.Detector(RATE, baseline_s=kw.pop("baseline_s", 20), half_bw=7_500, **kw)
    echoes, step = [], RATE // 10
    for i in range(0, len(x), step):
        echoes += det.feed(x[i:i + step], T0 + dt.timedelta(seconds=i / RATE))
    return echoes


def test_detects_pings_ignores_spurs_and_flags_long():
    echoes = detect(synthetic())
    kinds = [e.kind for e in echoes]
    assert kinds == ["meteoro", "meteoro", "meteoro", "longo"], [(e.start, e.duration) for e in echoes]
    starts = [(e.start - T0).total_seconds() for e in echoes]
    assert np.allclose(starts, [25, 33, 41, 50], atol=0.25)
    durs = [e.duration for e in echoes[:3]]
    assert np.allclose(durs, [0.3, 1.0, 2.5], atol=0.25)
    assert all(e.peak_db > 8 for e in echoes)
    e = echoes[1]
    assert e.frames.shape[1] == fmwatch.NFFT
    assert len(e.frames) >= (2.0 + 1.0 + 1.0) / 0.11          # pre + echo + post


def test_quiet_channel_gives_nothing():
    rng = np.random.default_rng(1)
    x = (0.05 * (rng.normal(size=40 * RATE) + 1j * rng.normal(size=40 * RATE))).astype(np.complex64)
    assert detect(x) == []


def test_recorder_logs_and_tools(tmp_path):
    cfg = fmwatch.load_config(tmp_path / "none.toml")
    cfg["watch"]["data_dir"] = str(tmp_path / "data")
    rec = fmwatch.Recorder(cfg)
    echoes = detect(synthetic())
    paths = [rec.save(e, 90.5) for e in echoes]
    logs = tmp_path / "data" / "logs"
    rows = fmwatch.read_logs(tmp_path / "data")
    assert [r["tipo"] for r in rows] == ["meteoro"] * 3 + ["longo"]
    rmob = (logs / "R20261214_Cedro-CE.csv").read_text().splitlines()
    assert rmob[0] == fmwatch.Recorder.RMOB_HEADER and len(rmob) == 4    # long echo not in RMOB
    png = fmwatch.plot(paths[1])
    assert (tmp_path / "data" / "20261214").exists() and png.endswith(".png")
    text = fmwatch.report(tmp_path / "data", "2026-12-14", "America/Fortaleza", tmp_path / "h.png")
    assert "  03 h     3" in text                    # 06:30 UTC = 03:30 in Fortaleza
    assert "3 meteoros, 1 ecos longos" in text
    assert (tmp_path / "h.png").exists()


def test_rmob_line_format():
    e = fmwatch.Echo(dt.datetime(2026, 12, 14, 6, 30, 5, 250000, tzinfo=dt.timezone.utc), 0.55, 12.3,
                     -40, "meteoro", None, None, None)
    st = fmwatch.DEFAULTS["station"]
    assert fmwatch.rmob_line(e, st) == "RMOB,2026,12,14,06,30,05.250,12.30,0.55,-40.00,Cedro-CE,-39.06,-6.60,260.0,0"


def test_rtl_sdr_cmd_and_config(tmp_path):
    assert fmwatch.rtl_sdr_cmd(90.5, "00000100", 30) == [
        "rtl_sdr", "-d", "00000100", "-f", "90500000", "-s", "250000", "-g", "30", "-"]
    p = tmp_path / "c.toml"
    p.write_text('[watch]\nmhz = 92.1\n[station]\nname = "X"\n')
    cfg = fmwatch.load_config(p)
    assert cfg["watch"]["mhz"] == 92.1 and cfg["watch"]["gain"] == 30.0 and cfg["station"]["name"] == "X"


def test_example_config_matches_defaults():
    from pathlib import Path
    cfg = fmwatch.load_config(Path(__file__).resolve().parent.parent / "config.example.toml")
    for sec, vals in fmwatch.DEFAULTS.items():
        assert set(vals) <= set(cfg[sec])
