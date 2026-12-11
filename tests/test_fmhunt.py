import datetime as dt

import numpy as np

from meteorscatter import fmhunt


def write_scan(path, n=1200, seed=1, hop_gain=(0, 0)):
    """Synthetic rtl_power CSV, 88.0-92.0 MHz in two hops of 10 kHz bins, one sweep per second."""
    rng = np.random.default_rng(seed)
    t0 = dt.datetime(2026, 12, 13, 2, 0, 0)
    bursts = set()
    for start in range(30, n, 60):              # 20 meteor pings of 1-2 s on 90.5 MHz
        bursts.update(range(start, start + 1 + start % 2))
    with open(path, "w") as fh:
        for k in range(n):
            t = t0 + dt.timedelta(seconds=k)
            for lo, g in zip((88_000_000, 90_000_000), hop_gain):
                f = lo + 10_000 * np.arange(200)
                db = -40 + g + rng.normal(0, 0.7, f.size)
                db[np.abs(f - 89_100_000) <= 60_000] += 30          # local station
                db[np.abs(f - 91_300_000) <= 60_000] += 5           # weak steady station
                if k in bursts:
                    db[np.abs(f - 90_500_000) <= 20_000] += 15      # meteor ping
                if 600 <= k < 640:
                    db[np.abs(f - 88_300_000) <= 20_000] += 12      # 40 s aircraft/tropo lift
                cells = ", ".join(f"{v:.2f}" for v in db)
                fh.write(f"{t:%Y-%m-%d}, {t:%H:%M:%S}, {lo}, {lo + 2_000_000}, 10000, 100, {cells}\n")


def by_mhz(result):
    return {round(r["mhz"], 1): r for r in result}


def test_classifies_channels(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p)
    times, power = fmhunt.read_channels(p)
    assert len(times) == 1200
    res = fmhunt.analyze(times, power)
    ch = by_mhz(res)
    assert ch[89.1]["kind"] == "local"
    assert ch[91.3]["kind"] == "fraco"
    assert ch[90.5]["kind"] == "candidato"
    assert ch[90.5]["bursts"] == 20
    assert ch[88.3]["bursts"] == 0 and ch[88.3]["long"] == 1
    assert res[0]["mhz"] == 90.5
    assert sum(ch[90.5]["by_hour"]) == 20 and ch[90.5]["by_hour"][2] == 20


def test_hop_gain_difference_is_not_a_station(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, hop_gain=(0, -7))
    res = by_mhz(fmhunt.analyze(*fmhunt.read_channels(p)))
    quiet = [res[m] for m in (88.5, 88.9, 89.5, 90.1, 90.9, 91.5, 91.9)]
    assert all(r["kind"] == "vazio" for r in quiet)
    assert all(abs(r["occupancy_db"]) < 2 for r in quiet)
    assert res[90.5]["kind"] == "candidato" and res[91.3]["kind"] == "fraco"


def test_single_noise_blip_is_not_a_candidate(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=180)
    res = fmhunt.analyze(*fmhunt.read_channels(p))
    assert all(r["kind"] != "candidato" or r["bursts"] >= 2 for r in res)
    assert "Ecos falsos" in fmhunt.report(res, fmhunt.read_channels(p)[0])


def test_only_covered_channels(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=50)
    _, power = fmhunt.read_channels(p)
    covered = fmhunt.CENTERS[~np.all(np.isnan(power), axis=0)] / 1e6
    assert covered.min() == 88.1 and covered.max() == 91.9


def test_report_and_plot(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=300)
    times, power = fmhunt.read_channels(p)
    res = fmhunt.analyze(times, power)
    text = fmhunt.report(res, times)
    assert "90.5  candidato" in text
    fmhunt.plot(res, tmp_path / "hunt.png")
    assert (tmp_path / "hunt.png").stat().st_size > 1000


def test_rtl_power_cmd():
    cmd = fmhunt.rtl_power_cmd("x.csv", 8)
    assert cmd[:5] == ["rtl_power", "-d", "00000100", "-f", "76M:108M:10k"]
    assert fmhunt.rtl_power_cmd("x.csv", 1, device=1)[2] == "1"
    assert "28800s" in cmd and cmd[-1] == "x.csv"
