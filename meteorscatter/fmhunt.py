"""Hunt for FM broadcast channels that are useful for meteor forward scatter.

A good channel is *empty* at our site most of the time (no local or regional station)
but shows short bursts (0.1-8 s) when a meteor trail reflects a distant transmitter.

    python3 -m meteorscatter.fmhunt scan --hours 8 hunt.csv     # wraps rtl_power
    python3 -m meteorscatter.fmhunt analyze hunt.csv            # ranks the channels
    python3 -m meteorscatter.fmhunt gain --mhz 95.3 --save carga.json   # gain / site-noise test

The analysis streams the rtl_power CSV and keeps only one value per FM channel per sweep,
so a whole night fits easily in a Raspberry Pi's memory.
"""
import argparse
import csv
import datetime as dt
import subprocess
import sys

import numpy as np

# Brazilian FM raster: odd tenths, 200 kHz apart. 76.1-87.9 MHz is the extended band (eFM).
CH_FIRST = 76_100_000
CH_LAST = 107_900_000
CH_STEP = 200_000
CH_HALF = 75_000          # half the width we look at around each channel centre
CENTERS = np.arange(CH_FIRST, CH_LAST + 1, CH_STEP)


def rtl_power_cmd(out, hours, interval=1, gain=49.6, device="00000100", lo="76M", hi="108M", bin_hz="10k"):
    """Build the rtl_power command line for a hunt.

    device is the dongle's serial number (or index); 00000100 is the FM dongle in this project.
    """
    return ["rtl_power", "-d", str(device), "-f", f"{lo}:{hi}:{bin_hz}", "-i", str(interval),
            "-g", str(gain), "-c", "0.2", "-e", f"{int(hours * 3600)}s", out]


def _rows(path):
    """Yield (timestamp, first_hz, step_hz, dB array) for each complete rtl_power line."""
    with open(path, newline="") as fh:
        for rec in csv.reader(fh):
            if len(rec) < 7:
                continue
            try:
                stamp = dt.datetime.strptime(f"{rec[0].strip()} {rec[1].strip()}", "%Y-%m-%d %H:%M:%S")
                db = np.array([float(v) for v in rec[6:]])
            except ValueError:
                continue                    # truncated last line
            if not np.isfinite(db).any():
                continue                    # rtl_power wrote nan: the dongle stopped answering
            yield stamp, float(rec[2]), float(rec[4]), db


def hop_response(path, max_rows=3000):
    """Receiver shape across one hop, in dB, keyed by the hop's bin count.

    Every rtl_power hop has the same layout, so the median of each bin position over many
    hops (minus each hop's median) is the RTL-SDR filter ripple and roll-off; stations
    sit at different positions in different hops and drop out of the median.
    """
    acc = {}
    for i, (_, _, _, db) in enumerate(_rows(path)):
        if i >= max_rows:
            break
        acc.setdefault(len(db), []).append(db - np.nanmedian(db))
    return {n: np.nanmedian(np.array(v), axis=0) for n, v in acc.items() if len(v) >= 5}


CH_PCT = 75   # percentile of the channel's bins used as its power


def _channel_values(bins):
    """Power of one channel from its bins (dB): the 75th percentile.

    An FM station fills most of the +/-75 kHz and lifts it; narrow spurs from the Pi or the
    dongles, even several of them, hit only a few bins and leave it at the noise level.
    """
    return float(np.percentile(bins, CH_PCT))


def read_channels(path):
    """Read an rtl_power CSV and return (times, power) with power[sweep, channel] in dB.

    Each bin is first corrected for the hop's own gain (hop median) and for the receiver's
    shape across the hop (hop_response). The channel power in one sweep is then
    _channel_values() of the bins within +/-75 kHz of its centre (hops of the same sweep
    are joined first). Channels never covered stay NaN.
    """
    resp = hop_response(path)
    times, out = [], []
    cur_stamp, cur = None, {}

    def flush():
        if cur_stamp is None or not cur:
            return
        row = np.full(len(CENTERS), np.nan)
        for ci, parts in cur.items():
            row[ci] = _channel_values(np.concatenate(parts))
        times.append(cur_stamp)
        out.append(row)

    for stamp, lo, step, db in _rows(path):
        if stamp != cur_stamp:
            flush()
            cur_stamp, cur = stamp, {}
        freqs = lo + step * np.arange(len(db))
        idx = np.rint((freqs - CH_FIRST) / CH_STEP).astype(int)
        ok = (idx >= 0) & (idx < len(CENTERS))
        ok &= np.abs(freqs - CENTERS[np.clip(idx, 0, len(CENTERS) - 1)]) <= CH_HALF
        ok &= np.isfinite(db)
        if not ok.any():
            continue
        db = db - np.nanmedian(db) - resp.get(len(db), 0.0)
        for ci in np.unique(idx[ok]):
            cur.setdefault(int(ci), []).append(db[ok & (idx == ci)])
    flush()
    order = np.argsort(times)
    times = [times[i] for i in order]
    power = np.array(out)[order] if out else np.empty((0, len(CENTERS)))
    return times, power


def events(series, threshold_db):
    """Return (start, length) of runs where series rises above its median.

    The threshold is threshold_db or 5 robust standard deviations of the channel,
    whichever is larger, so noisy channels do not count their own flicker as echoes.
    """
    med = np.nanmedian(series)
    sigma = 1.4826 * np.nanmedian(np.abs(series - med))
    above = np.nan_to_num(series - med, nan=-1e9) > max(threshold_db, 5 * sigma)
    out, start = [], None
    for i, a in enumerate(above):
        if a and start is None:
            start = i
        elif not a and start is not None:
            out.append((start, i - start))
            start = None
    if start is not None:
        out.append((start, len(above) - start))
    return out


def analyze(times, power, threshold_db=6.0, max_burst_s=8.0):
    """Return a list of dicts, one per covered channel, ranked best candidate first."""
    if len(times) < 2:
        raise ValueError("need at least two sweeps")
    dt_s = float(np.median(np.diff([t.timestamp() for t in times])))
    hours = len(times) * dt_s / 3600
    covered = ~np.all(np.isnan(power), axis=0)
    medians = np.nanmedian(power[:, covered], axis=0)
    floor = float(np.percentile(medians, 25))
    result = []
    for ci in np.flatnonzero(covered):
        series = power[:, ci]
        med = float(np.nanmedian(series))
        occ = med - floor
        ev = events(series, threshold_db)
        short = [e for e in ev if e[1] * dt_s <= max_burst_s]
        long_ = len(ev) - len(short)
        by_hour = [0] * 24
        for s, _ in short:
            by_hour[times[s].hour] += 1
        result.append({
            "mhz": CENTERS[ci] / 1e6, "occupancy_db": round(occ, 1), "bursts": len(short),
            "per_hour": round(len(short) / hours, 1), "long": long_,
            "peak_db": round(float(np.nanmax(series)) - med, 1), "by_hour": by_hour,
        })
    # False-echo rate: what noise alone produces, measured on the quiet channels.
    quiet = [r["per_hour"] for r in result if r["occupancy_db"] < 3]
    baseline = float(np.median(quiet)) if quiet else 0.0
    for r in result:
        r["baseline"] = baseline
        if r["occupancy_db"] >= 10:
            r["kind"] = "local"
        elif r["occupancy_db"] >= 3:
            r["kind"] = "fraco"
        elif r["bursts"] >= 2 and r["per_hour"] > 2 * baseline:
            r["kind"] = "candidato"
        else:
            r["kind"] = "vazio"
    order = {"candidato": 0, "fraco": 1, "vazio": 2, "local": 3}
    result.sort(key=lambda r: (order[r["kind"]], -r["per_hour"], r["occupancy_db"]))
    return result


def report(result, times, top=15):
    """Plain-text report in Portuguese."""
    lines = [f"Varredura: {times[0]:%Y-%m-%d %H:%M} a {times[-1]:%H:%M} ({len(times)} varreduras)"]
    if len(times) < 60:
        lines.append("ATENÇÃO: poucas varreduras válidas; o dongle pode ter falhado (veja os erros do rtl_power).")
    lines += ["",
             "  MHz    tipo        ocup.dB  ecos  ecos/h  longos  pico dB",
             "  -----  ----------  -------  ----  ------  ------  -------"]
    for r in result[:top]:
        lines.append(f"  {r['mhz']:5.1f}  {r['kind']:<10}  {r['occupancy_db']:7.1f}  {r['bursts']:4d}"
                     f"  {r['per_hour']:6.1f}  {r['long']:6d}  {r['peak_db']:7.1f}")
    counts = {k: sum(r["kind"] == k for r in result) for k in ("candidato", "fraco", "vazio", "local")}
    lines += ["", "Canais: " + ", ".join(f"{v} {k}" for k, v in counts.items())]
    if result:
        lines.append(f"Ecos falsos (ruído, canais vazios): {result[0]['baseline']:.1f} por hora. "
                     "Candidato precisa de pelo menos o dobro.")
    best = [r for r in result if r["kind"] == "candidato"][:3]
    if best:
        lines += ["", "Ecos por hora do dia (hora local do arquivo), melhores candidatos:"]
        for r in best:
            lines.append(f"  {r['mhz']:5.1f}  " + " ".join(f"{n:2d}" for n in r["by_hour"]))
        lines.append("         " + " ".join(f"{h:2d}" for h in range(24)))
        lines.append("Meteoros de verdade aumentam de madrugada (pico perto das 6 h).")
    return "\n".join(lines)


def plot(result, out_png):
    """Bar chart of occupancy and burst rate per channel."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    res = sorted(result, key=lambda r: r["mhz"])
    mhz = [r["mhz"] for r in res]
    colors = {"candidato": "#2f7d4f", "fraco": "#c98a00", "vazio": "#9aa3ad", "local": "#d62728"}
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
    a1.bar(mhz, [r["occupancy_db"] for r in res], width=0.15, color=[colors[r["kind"]] for r in res])
    a1.set_ylabel("ocupação (dB acima do piso)")
    a1.axhline(3, color="#888", lw=0.8, ls="--")
    a2.bar(mhz, [r["per_hour"] for r in res], width=0.15, color=[colors[r["kind"]] for r in res])
    a2.set_ylabel("ecos curtos por hora")
    a2.set_xlabel("MHz")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors.values()]
    a1.legend(handles, colors.keys(), loc="upper right", ncol=4, fontsize=9)
    fig.tight_layout()
    fig.savefig(out_png, dpi=110)
    plt.close(fig)


def detail(path, mhz, span_khz=250):
    """Median spectrum around one frequency, as text bars (dB above the hop noise).

    A broadcast station is a wide hump (~150-200 kHz); a spur is one or two bins.
    """
    resp = hop_response(path)
    centre = mhz * 1e6
    acc = {}
    for _, lo, step, db in _rows(path):
        freqs = lo + step * np.arange(len(db))
        near = np.abs(freqs - centre) <= span_khz * 1e3
        if not near.any():
            continue
        db = db - np.nanmedian(db) - resp.get(len(db), 0.0)
        for f, v in zip(freqs[near], db[near]):
            acc.setdefault(round(f / 1e3), []).append(v)
    if not acc:
        return f"{mhz} MHz não está na varredura."
    lines = [f"Espectro mediano em volta de {mhz:.1f} MHz (dB acima do ruído do salto):"]
    for k in sorted(acc):
        v = float(np.median(acc[k]))
        mark = " <" if abs(k - centre / 1e3) < 3 else ""
        lines.append(f"  {k / 1e3:8.3f}  {v:5.1f}  " + "#" * max(0, int(round(v * 2))) + mark)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="run rtl_power over the FM band")
    s.add_argument("out")
    s.add_argument("--hours", type=float, default=8)
    s.add_argument("--gain", type=float, default=49.6)
    s.add_argument("--device", default="00000100", help="RTL-SDR serial number or index")
    s.add_argument("--interval", type=int, default=1)
    a = sub.add_parser("analyze", help="rank the channels of a finished scan")
    a.add_argument("csv")
    a.add_argument("--threshold", type=float, default=6.0, help="dB above the channel median")
    a.add_argument("--max-burst", type=float, default=8.0, help="longest burst counted, seconds")
    a.add_argument("--top", type=int, default=15)
    a.add_argument("--png", help="also write a bar chart")
    d = sub.add_parser("detail", help="median spectrum around one channel (station or spur?)")
    d.add_argument("csv")
    d.add_argument("mhz", type=float)
    d.add_argument("--span", type=float, default=250, help="kHz each side")
    g = sub.add_parser("gain", help="gain sweep and site-noise test (antenna vs 50 ohm load)")
    g.add_argument("--mhz", type=float, required=True, help="an empty channel (no station)")
    g.add_argument("--device", default="00000100", help="RTL-SDR serial number or index")
    g.add_argument("--save", help="write the sweep to this JSON file")
    g.add_argument("--load", help="JSON of a sweep made with the 50 ohm load, to compare with")
    g.add_argument("--gains", help="comma-separated gains (default: all R820T gains)")
    args = ap.parse_args(argv)
    if args.cmd == "gain":
        from . import gaintest
        gains = [float(x) for x in args.gains.split(",")] if args.gains else gaintest.R820T_GAINS
        print(f"medindo {len(gains)} ganhos em {args.mhz} MHz (pare o fmwatch antes: o dongle precisa estar livre)",
              flush=True)
        res = gaintest.sweep(args.mhz, args.device, gains, log=lambda m: print(m, flush=True))
        if args.save:
            gaintest.save(res, args.save)
        _, lines = gaintest.recommend(res, gaintest.load_json(args.load) if args.load else None)
        print("\n".join(lines))
        return 0
    if args.cmd == "scan":
        cmd = rtl_power_cmd(args.out, args.hours, args.interval, args.gain, args.device)
        print(" ".join(cmd), flush=True)
        proc = subprocess.Popen(cmd)
        try:
            return proc.wait()
        except KeyboardInterrupt:          # Ctrl+C: rtl_power finishes its pass and closes the file
            proc.wait()
            print("varredura interrompida; o CSV até aqui pode ser analisado", flush=True)
            return 0
    if args.cmd == "detail":
        print(detail(args.csv, args.mhz, args.span))
        return 0
    times, power = read_channels(args.csv)
    result = analyze(times, power, args.threshold, args.max_burst)
    print(report(result, times, args.top))
    if args.png:
        plot(result, args.png)
    return 0


if __name__ == "__main__":
    sys.exit(main())
