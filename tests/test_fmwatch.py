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
    paths = [rec.save(e, 90.5, RATE) for e in echoes]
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


def fm_station_echo(seconds=40, at=25.0, dur=1.0, tone=1_000, seed=5):
    """Noise + an FM 'station' (1 kHz tone, 5 kHz deviation) heard only during a meteor."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    x = 0.05 * (rng.normal(size=n) + 1j * rng.normal(size=n))
    a, b = int(at * RATE), int((at + dur) * RATE)
    phase = 5_000 / tone * np.sin(2 * np.pi * tone * t[a:b])
    x[a:b] += 0.5 * np.exp(1j * phase)
    return x.astype(np.complex64)


def test_echo_iq_gives_audio_of_the_station(tmp_path):
    import wave
    echoes = detect(fm_station_echo())
    assert len(echoes) == 1
    e = echoes[0]
    assert e.iq is not None and abs(len(e.iq) / RATE - (0.5 + 1.0 + 1.0)) < 0.3
    cfg = fmwatch.load_config(tmp_path / "none.toml")
    cfg["watch"]["data_dir"] = str(tmp_path / "data")
    npz = fmwatch.Recorder(cfg).save(e, 90.5, RATE)
    iqf = fmwatch.iq_name(npz)
    assert np.load(iqf)["iq"].dtype == np.int8 and "iq" not in np.load(npz)
    wav = fmwatch.audio(npz)
    assert wav == iqf.replace("_iq.npz", ".wav")
    with wave.open(wav) as w:
        rate = w.getframerate()
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
    start = (e.start - e.iq_t0).total_seconds()
    seg = y[int((start + 0.2) * rate): int((start + 0.8) * rate)]
    f = np.fft.rfftfreq(len(seg), 1 / rate)
    peak = f[np.argmax(np.abs(np.fft.rfft(seg * np.hanning(len(seg)))))]
    assert abs(peak - 1_000) < 20, peak


def test_no_iq_when_disabled(tmp_path):
    det = fmwatch.Detector(RATE, baseline_s=20, half_bw=7_500, keep_iq=False)
    x, echoes = fm_station_echo(), []
    for i in range(0, len(x), RATE // 10):
        echoes += det.feed(x[i:i + RATE // 10], T0 + dt.timedelta(seconds=i / RATE))
    assert len(echoes) == 1 and echoes[0].iq is None


def test_monthly_map_with_coverage(tmp_path):
    cfg = fmwatch.load_config(tmp_path / "none.toml")
    cfg["watch"]["data_dir"] = str(tmp_path / "data")
    rec = fmwatch.Recorder(cfg)
    for e in detect(synthetic()):
        rec.save(e, 90.5, RATE)
    for h in (5, 6, 7):                                      # watched 02-04 h local on the 14th
        rec.coverage(dt.datetime(2026, 12, 14, h, tzinfo=dt.timezone.utc), 3600)
    rec.coverage(dt.datetime(2026, 12, 14, 8, tzinfo=dt.timezone.utc), 600)   # 05 h: too little
    grid = fmwatch.monthly(tmp_path / "data", "2026-12", "America/Fortaleza")
    assert grid.shape == (31, 24)
    assert grid[13, 3] == 3 and grid[13, 2] == 0 and grid[13, 4] == 0
    assert np.isnan(grid[13, 5]) and np.isnan(grid[0, 0])
    text = fmwatch.month_report(tmp_path / "data", "2026-12", "America/Fortaleza", tmp_path / "m.png")
    assert "dez/2026" in text and "Total no mês: 3 meteoros" in text
    assert " 14 " in text and " 01 " not in text            # days never watched are left out
    assert (tmp_path / "m.png").exists()
    empty = fmwatch.monthly(tmp_path / "data", "2027-02", "America/Fortaleza")
    assert empty.shape == (28, 24)


def test_iq_only_for_meteors_and_pruned(tmp_path):
    import os
    cfg = fmwatch.load_config(tmp_path / "none.toml")
    cfg["watch"]["data_dir"] = str(tmp_path / "data")
    rec = fmwatch.Recorder(cfg)
    paths = [rec.save(e, 90.5, RATE) for e in detect(synthetic())]
    iq = sorted((tmp_path / "data").glob("*/*_iq.npz"))
    assert len(iq) == 3                                       # the long echo keeps no IQ
    old = (dt.datetime.now() - dt.timedelta(days=20)).timestamp()
    os.utime(iq[0], (old, old))
    assert rec.prune_iq() == 1 and len(list((tmp_path / "data").glob("*/*_iq.npz"))) == 2
    assert all(p.exists() for p in paths)                     # spectrograms are never deleted


# ----------------------------------------------------------------- clock and health
def test_clock_check_ignores_a_stall_and_its_backlog():
    # the Pi seen on 2026-12-16: the loop stalls 4 s, then reads the buffered samples quickly
    behind = None
    for now, lag in [(0, 0.1), (100, 4.0), (101, 2.5), (102, 0.6), (103, 0.0)]:
        resync, behind = fmwatch.clock_check(lag, behind, now)
        assert not resync
    assert behind is None


def test_clock_check_resyncs_on_real_loss_and_clock_step():
    resync, behind = fmwatch.clock_check(5.0, None, 100)
    assert not resync and behind == 100
    resync, behind = fmwatch.clock_check(5.1, behind, 110)
    assert not resync
    resync, behind = fmwatch.clock_check(5.1, behind, 121)        # still behind after 21 s: lost
    assert resync and behind is None
    assert fmwatch.clock_check(-3.0, None, 200) == (True, None)    # sample clock ahead of the system


def test_health_runs_in_background(tmp_path, monkeypatch):
    import time as _time
    from meteorscatter import health
    from meteorscatter.store import Store
    cfg = fmwatch.load_config(tmp_path / "none.toml")
    cfg["watch"]["data_dir"] = str(tmp_path / "data")
    rec = fmwatch.Recorder(cfg)

    def slow_sample(root):
        _time.sleep(0.5)
        return {"cpu_temp": 50.0}
    monkeypatch.setattr(health, "sample", slow_sample)
    t0 = _time.monotonic()
    rec.health(None, 1, 0, None)
    rec.health(None, 1, 0, None)                  # skipped: the first one is still running
    assert _time.monotonic() - t0 < 0.3           # the sample loop is not blocked
    rec.health(None, 0, 3, None, wait=True)       # at exit: waits and writes
    rows = Store(rec.db).health()
    assert len(rows) == 2 and rows[-1]["rx_running"] == 0 and rows[-1]["rx_resyncs"] == 3
