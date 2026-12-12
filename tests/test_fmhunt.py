import datetime as dt

import numpy as np

from meteorscatter import fmhunt


def write_scan(path, n=1200, seed=1, hop_gain=(0,), rolloff=0.0):
    """Synthetic rtl_power CSV, 88.0-96.0 MHz in eight 1 MHz hops of 10 kHz bins, one sweep per second.

    hop_gain is repeated over the hops; rolloff is the dB lost at the hop edges (RTL filter shape).
    """
    rng = np.random.default_rng(seed)
    t0 = dt.datetime(2026, 12, 13, 2, 0, 0)
    bursts = set()
    for start in range(30, n, 60):              # 20 meteor pings of 1-2 s on 90.5 MHz
        bursts.update(range(start, start + 1 + start % 2))
    x = np.linspace(-1, 1, 100)
    with open(path, "w") as fh:
        for k in range(n):
            t = t0 + dt.timedelta(seconds=k)
            for h, lo in enumerate(range(88_000_000, 96_000_000, 1_000_000)):
                f = lo + 10_000 * np.arange(100)
                db = -40 + hop_gain[h % len(hop_gain)] - rolloff * x ** 2 + rng.normal(0, 0.7, f.size)
                db[np.abs(f - 89_100_000) <= 60_000] += 30          # local station
                db[np.abs(f - 91_300_000) <= 60_000] += 5           # weak steady station
                if k in bursts:
                    db[np.abs(f - 90_500_000) <= 20_000] += 15      # meteor ping
                db[np.abs(f - 93_300_000) <= 4_000] += 10           # narrow spur (one bin)
                for sp in (94_060_000, 94_100_000, 94_130_000):     # a comb of strong spurs
                    db[np.abs(f - sp) <= 4_000] += 15
                if 600 <= k < 640:
                    db[np.abs(f - 88_300_000) <= 20_000] += 12      # 40 s aircraft/tropo lift
                cells = ", ".join(f"{v:.2f}" for v in db)
                fh.write(f"{t:%Y-%m-%d}, {t:%H:%M:%S}, {lo}, {lo + 1_000_000}, 10000, 100, {cells}\n")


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
    write_scan(p, hop_gain=(0, -7, 3))
    res = by_mhz(fmhunt.analyze(*fmhunt.read_channels(p)))
    quiet = [res[m] for m in (88.5, 88.9, 89.5, 90.1, 90.9, 91.5, 91.9, 93.3, 95.9)]
    assert all(r["kind"] == "vazio" for r in quiet)
    assert all(abs(r["occupancy_db"]) < 2 for r in quiet)
    assert res[90.5]["kind"] == "candidato" and res[91.3]["kind"] == "fraco"


def test_filter_rolloff_across_the_hop_is_not_a_station(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=300, hop_gain=(0, -4, 2), rolloff=6.0)
    res = by_mhz(fmhunt.analyze(*fmhunt.read_channels(p)))
    quiet = [m for m in res if m not in (89.1, 91.3, 90.5, 88.3)]
    assert all(res[m]["kind"] == "vazio" for m in quiet), [(m, res[m]["occupancy_db"]) for m in quiet]
    assert res[89.1]["kind"] == "local" and res[91.3]["kind"] == "fraco"


def test_truncated_last_line_is_skipped(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=20)
    with open(p, "a") as fh:
        fh.write("2026-12-13, 02:00:20, 88000000, 89000000, 10000, 100, -40.1, -")
    times, _ = fmhunt.read_channels(p)          # rtl_power killed mid-line: no crash
    assert len(times) == 20


def test_nan_rows_from_a_failing_dongle_are_skipped(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=20)
    with open(p, "a") as fh:
        for k in range(5):
            fh.write(f"2026-12-13, 02:01:0{k}, 88000000, 89000000, 10000, 100, " + ", ".join(["nan"] * 100) + "\n")
    times, power = fmhunt.read_channels(p)
    assert len(times) == 20
    assert "ATENÇÃO" in fmhunt.report(fmhunt.analyze(times, power), times)


def test_single_noise_blip_is_not_a_candidate(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=180)
    res = fmhunt.analyze(*fmhunt.read_channels(p))
    assert all(r["kind"] != "candidato" or r["bursts"] >= 2 for r in res)
    assert "Ecos falsos" in fmhunt.report(res, fmhunt.read_channels(p)[0])


def test_narrow_spur_is_not_a_station(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=120)
    res = by_mhz(fmhunt.analyze(*fmhunt.read_channels(p)))
    assert res[93.3]["kind"] == "vazio" and res[93.3]["occupancy_db"] < 3
    assert res[94.1]["kind"] == "vazio" and res[94.1]["occupancy_db"] < 3   # comb of 3 spurs


def test_detail_shows_wide_station_and_narrow_spur(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=60)
    station = [l.split() for l in fmhunt.detail(p, 89.1, 100).splitlines()[1:]]
    assert sum(float(r[1]) > 20 for r in station) >= 11      # ~120 kHz wide hump
    spur = fmhunt.detail(p, 93.3, 50)
    rows = [l.split() for l in spur.splitlines()[1:]]
    high = [float(r[1]) for r in rows if float(r[1]) > 5]
    assert len(high) == 1                                   # one bin only
    assert "não está" in fmhunt.detail(p, 105.1)


def test_only_covered_channels(tmp_path):
    p = tmp_path / "scan.csv"
    write_scan(p, n=50)
    _, power = fmhunt.read_channels(p)
    covered = fmhunt.CENTERS[~np.all(np.isnan(power), axis=0)] / 1e6
    assert covered.min() == 88.1 and covered.max() == 95.9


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
