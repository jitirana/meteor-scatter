"""Watch one FM channel continuously and log meteor echoes.

    python3 -m meteorscatter.fmwatch run --mhz 90.5            # needs rtl_sdr and the dongle
    python3 -m meteorscatter.fmwatch plot ~/meteor-data/20261214/20261214_034512_3.npz
    python3 -m meteorscatter.fmwatch report ~/meteor-data --day 2026-12-14 --png dia.png

How it works (own code, ideas after the usual radio meteor detectors):
  * rtl_sdr streams IQ at 250 kS/s centred on the channel; the block mean is removed (DC spike).
  * Every 0.1 s the averaged spectrum is reduced to one number: the 75th percentile of the
    bins within +/-75 kHz, so the dongle's narrow spurs do not count, a wide FM echo does.
  * That value is compared with a running baseline (median of the last 60 s, frozen during an
    event). An echo starts above baseline + max(threshold, 5 sigma) and ends below half of it.
  * Each echo is logged (our CSV and the RMOB CSV) and its spectrogram saved as .npz.
Everything is in UTC; reports can show local time.
"""
import argparse
import collections
import csv
import datetime as dt
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

RATE = 250_000            # samples/s: covers one 200 kHz FM channel
NFFT = 512                # 488 Hz per bin
FRAME_S = 0.1             # one detector value every 0.1 s
HALF_BW = 75_000          # channel half width used for the detector
PCT = 75                  # percentile of the channel bins
PRE_S, POST_S = 2.0, 1.0  # spectrogram saved before/after each echo
MAX_SAVE_S = 20.0

DEFAULTS = {
    "station": {"name": "Cedro-CE", "latitude": -6.60, "longitude": -39.06, "elevation_m": 260,
                "timezone": "America/Fortaleza"},
    "watch": {"mhz": 0.0, "device": "00000100", "gain": 30.0, "threshold_db": 6.0,
              "baseline_s": 60.0, "max_meteor_s": 8.0, "data_dir": "~/meteor-data",
              "source": "FM"},
}


def load_config(path=None):
    """DEFAULTS updated with config.toml (next to the package, or the given path)."""
    cfg = {k: dict(v) for k, v in DEFAULTS.items()}
    if path is None:
        path = Path(__file__).resolve().parent.parent / "config.toml"
    path = Path(path)
    if path.exists():
        with open(path, "rb") as fh:
            for sec, vals in tomllib.load(fh).items():
                cfg.setdefault(sec, {}).update(vals)
    return cfg


class Echo:
    """One detected echo."""

    def __init__(self, start, duration, peak_db, offset_hz, kind, frames, f_axis, t0_frames):
        self.start = start                # datetime, UTC
        self.duration = duration          # s
        self.peak_db = peak_db            # dB above baseline (detector value)
        self.offset_hz = offset_hz        # strongest bin at the peak, Hz from the channel centre
        self.kind = kind                  # "meteoro" or "longo"
        self.frames = frames              # (n, NFFT) dB spectrogram around the echo
        self.f_axis = f_axis              # Hz relative to the channel centre
        self.t0_frames = t0_frames        # datetime of frames[0]


class Detector:
    """Turns IQ blocks into Echo objects. Feed it with feed(iq, t_start)."""

    def __init__(self, rate=RATE, threshold_db=6.0, baseline_s=60.0, max_meteor_s=8.0, half_bw=HALF_BW):
        self.rate = rate
        self.thr = threshold_db
        self.max_meteor_s = max_meteor_s
        self.ffts_per_frame = max(1, int(round(rate * FRAME_S / NFFT)))
        self.frame_dt = self.ffts_per_frame * NFFT / rate
        self.f_axis = np.fft.fftshift(np.fft.fftfreq(NFFT, 1 / rate))
        self.chan = np.abs(self.f_axis) <= half_bw
        self.base = collections.deque(maxlen=max(10, int(baseline_s / self.frame_dt)))
        self.pre = collections.deque(maxlen=int(PRE_S / self.frame_dt))
        self.buf = np.empty(0, np.complex64)
        self.t_buf = None                  # time of buf[0]
        self.event = None                  # open event state
        self.done = []                     # closed events waiting for the post window

    # ---------------------------------------------------------------- frames
    def feed(self, iq, t_start):
        """Add IQ samples starting at t_start (UTC datetime); return finished echoes."""
        if self.t_buf is None or len(self.buf) == 0:
            self.t_buf = t_start
        self.buf = np.concatenate([self.buf, iq.astype(np.complex64)])
        out = []
        n = self.ffts_per_frame * NFFT
        while len(self.buf) >= n:
            block, self.buf = self.buf[:n], self.buf[n:]
            t = self.t_buf
            self.t_buf = t + dt.timedelta(seconds=n / self.rate)
            out += self._frame(block, t)
        return out

    def _frame(self, block, t):
        block = block - block.mean()
        x = block.reshape(self.ffts_per_frame, NFFT) * np.hanning(NFFT)
        spec = np.mean(np.abs(np.fft.fft(x, axis=1)) ** 2, axis=0)
        db = 10 * np.log10(np.fft.fftshift(spec) + 1e-20)
        value = float(np.percentile(db[self.chan], PCT))
        return self._step(value, db, t)

    # ------------------------------------------------------------- detection
    def _limits(self):
        b = np.array(self.base)
        med = float(np.median(b))
        sigma = 1.4826 * float(np.median(np.abs(b - med)))
        return med, max(self.thr, 5 * sigma)

    def _step(self, value, db, t):
        out = []
        post_n = int(POST_S / self.frame_dt)
        # closed echoes collect a little spectrogram after their end, then go out
        for ev in list(self.done):
            ev["frames"].append(db)
            ev["post"] += 1
            if ev["post"] >= post_n:
                self.done.remove(ev)
                out.append(self._echo(ev))
        if self.event is None and len(self.base) >= self.base.maxlen // 2:
            med, trig = self._limits()
            if value - med > trig:
                self.event = {"start": t, "med": med, "trig": trig, "peak": -1e9, "peak_db": db,
                              "frames": list(self.pre), "n": 0,
                              "t0": t - dt.timedelta(seconds=len(self.pre) * self.frame_dt)}
        if self.event is None:
            self.base.append(value)              # baseline frozen during an echo
        else:
            ev = self.event
            ev["frames"].append(db)
            ev["n"] += 1
            rel = value - ev["med"]
            if rel > ev["peak"]:
                ev["peak"], ev["peak_db"] = rel, db
            if rel < ev["trig"] / 2 or ev["n"] * self.frame_dt > MAX_SAVE_S:
                ev["end"] = t
                ev["post"] = 0
                self.event = None
                self.done.append(ev)
        self.pre.append(db)
        return out

    def _echo(self, ev):
        dur = (ev["end"] - ev["start"]).total_seconds()
        peak_bins = np.where(self.chan, ev["peak_db"], -np.inf)
        offset = float(self.f_axis[int(np.argmax(peak_bins))])
        kind = "meteoro" if dur <= self.max_meteor_s else "longo"
        return Echo(ev["start"], round(dur, 2), round(ev["peak"], 1), round(offset), kind,
                    np.array(ev["frames"], dtype=np.float16), self.f_axis, ev["t0"])


# ------------------------------------------------------------------- output
class Recorder:
    """Writes the daily logs and the spectrogram files."""

    HEADER = ["data_utc", "hora_utc", "duracao_s", "pico_db", "desvio_hz", "tipo", "mhz", "arquivo"]
    RMOB_HEADER = "Ver,Y,M,D,h,m,s,Bri,Dur,freq,ID,Long,Lat,Alt,Tz"

    def __init__(self, cfg):
        self.st, self.w = cfg["station"], cfg["watch"]
        self.root = Path(os.path.expanduser(self.w["data_dir"]))
        (self.root / "logs").mkdir(parents=True, exist_ok=True)

    def save(self, echo, mhz):
        day = echo.start.strftime("%Y%m%d")
        d = self.root / day
        d.mkdir(parents=True, exist_ok=True)
        name = f"{echo.start:%Y%m%d_%H%M%S}_{echo.start.microsecond // 100000}.npz"
        np.savez_compressed(d / name, frames=echo.frames, f_axis=echo.f_axis.astype(np.float32),
                            frame_dt=FRAME_S, t0=echo.t0_frames.isoformat(),
                            start=echo.start.isoformat(), duration=echo.duration,
                            peak_db=echo.peak_db, mhz=mhz)
        ours = self.root / "logs" / f"fmwatch_{day}.csv"
        new = not ours.exists()
        with open(ours, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(self.HEADER)
            w.writerow([f"{echo.start:%Y-%m-%d}", f"{echo.start:%H:%M:%S.%f}"[:-3], echo.duration,
                        echo.peak_db, echo.offset_hz, echo.kind, mhz, f"{day}/{name}"])
        if echo.kind == "meteoro":
            rmob = self.root / "logs" / f"R{day}_{self.st['name']}.csv"
            new = not rmob.exists()
            with open(rmob, "a") as fh:
                if new:
                    fh.write(self.RMOB_HEADER + "\n")
                fh.write(rmob_line(echo, self.st) + "\n")
        return d / name


def rmob_line(echo, st):
    """One line of the RMOB daily CSV (times in UTC)."""
    t = echo.start
    sec = t.second + t.microsecond / 1e6
    return (f"RMOB,{t:%Y},{t:%m},{t:%d},{t:%H},{t:%M},{sec:06.3f},{echo.peak_db:.2f},"
            f"{echo.duration:.2f},{echo.offset_hz:.2f},{st['name']},{st['longitude']:.2f},"
            f"{st['latitude']:.2f},{float(st['elevation_m']):.1f},0")


# ------------------------------------------------------------------- radio
def rtl_sdr_cmd(mhz, device, gain, rate=RATE):
    return ["rtl_sdr", "-d", str(device), "-f", str(int(round(mhz * 1e6))), "-s", str(rate),
            "-g", str(gain), "-"]


def run(cfg):
    w = cfg["watch"]
    if not w["mhz"]:
        sys.exit("informe o canal: --mhz 90.5 (ou watch.mhz no config.toml)")
    det = Detector(RATE, w["threshold_db"], w["baseline_s"], w["max_meteor_s"])
    rec = Recorder(cfg)
    cmd = rtl_sdr_cmd(w["mhz"], w["device"], w["gain"])
    print(" ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    chunk = int(RATE * FRAME_S) * 2                       # bytes: 0.1 s of uint8 I/Q
    t = None
    count = 0
    try:
        while True:
            raw = proc.stdout.read(chunk)
            if not raw:
                break
            u = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
            iq = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5
            if t is None:                                 # time of the first sample read
                t = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=len(iq) / RATE)
            for echo in det.feed(iq.astype(np.complex64), t):
                path = rec.save(echo, w["mhz"])
                count += echo.kind == "meteoro"
                print(f"{echo.start:%H:%M:%S} UTC  {echo.kind:<7} {echo.duration:5.2f} s  "
                      f"{echo.peak_db:5.1f} dB  {echo.offset_hz:+7.0f} Hz  ({count} meteoros)  {path.name}",
                      flush=True)
            t = t + dt.timedelta(seconds=len(iq) / RATE)
            now = dt.datetime.now(dt.timezone.utc)
            if abs((now - t).total_seconds()) > 2:        # dropped samples: resync the clock
                print(f"{now:%H:%M:%S} UTC  relógio ressincronizado ({(now - t).total_seconds():+.1f} s)",
                      flush=True)
                t = now
    except KeyboardInterrupt:
        pass
    finally:
        proc.terminate()
        proc.wait()
    return 0


# ------------------------------------------------------------------- tools
def plot(npz_path, png_path=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z = np.load(npz_path)
    fr = z["frames"].astype(np.float32)
    f = z["f_axis"] / 1e3
    t0 = dt.datetime.fromisoformat(str(z["t0"]))
    start = dt.datetime.fromisoformat(str(z["start"]))
    rel0 = (start - t0).total_seconds()
    tt = np.arange(len(fr)) * float(z["frame_dt"]) - rel0
    fr -= np.median(fr)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.pcolormesh(f, tt, fr, shading="auto", cmap="viridis", vmin=-3, vmax=max(10, float(fr.max())))
    ax.set_xlabel("kHz do centro do canal")
    ax.set_ylabel("s desde o início do eco")
    ax.invert_yaxis()
    for x in (-HALF_BW / 1e3, HALF_BW / 1e3):
        ax.axvline(x, color="w", lw=0.6, ls="--")
    ax.set_title(f"{float(z['mhz']):.1f} MHz  {start:%Y-%m-%d %H:%M:%S} UTC  "
                 f"{float(z['duration']):.2f} s  {float(z['peak_db']):.1f} dB")
    fig.tight_layout()
    png_path = png_path or str(Path(npz_path).with_suffix(".png"))
    fig.savefig(png_path, dpi=110)
    plt.close(fig)
    return png_path


def read_logs(root, day=None):
    """Rows of our CSV logs (all days, or one 'YYYY-MM-DD')."""
    rows = []
    for p in sorted(Path(os.path.expanduser(str(root))).glob("**/fmwatch_*.csv")):
        if day and p.stem != "fmwatch_" + day.replace("-", ""):
            continue
        with open(p, newline="") as fh:
            rows += list(csv.DictReader(fh))
    return rows


def hourly(rows, tz):
    """Meteor counts per local hour of the day."""
    counts = [0] * 24
    zone = ZoneInfo(tz)
    for r in rows:
        if r["tipo"] != "meteoro":
            continue
        t = dt.datetime.fromisoformat(f"{r['data_utc']}T{r['hora_utc']}+00:00")
        counts[t.astimezone(zone).hour] += 1
    return counts


def report(root, day, tz, png=None):
    rows = read_logs(root, day)
    counts = hourly(rows, tz)
    n_long = sum(r["tipo"] == "longo" for r in rows)
    lines = [f"Ecos de meteoros por hora local ({tz}){' em ' + day + ' (UTC)' if day else ''}:"]
    for h in range(24):
        lines.append(f"  {h:02d} h  {counts[h]:4d}  " + "#" * min(60, counts[h]))
    lines.append(f"Total: {sum(counts)} meteoros, {n_long} ecos longos (aviões/troposfera)")
    if png:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 3.5))
        ax.bar(range(24), counts, color="#2f7d4f")
        ax.set_xlabel("hora local")
        ax.set_ylabel("meteoros")
        ax.set_xticks(range(0, 24, 2))
        fig.tight_layout()
        fig.savefig(png, dpi=110)
        plt.close(fig)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="config.toml (default: the one in the repository)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="watch the channel (Ctrl+C stops)")
    r.add_argument("--mhz", type=float)
    r.add_argument("--device")
    r.add_argument("--gain", type=float)
    r.add_argument("--threshold", type=float, help="dB above the baseline")
    p = sub.add_parser("plot", help="PNG of one saved echo")
    p.add_argument("npz")
    p.add_argument("--png")
    rp = sub.add_parser("report", help="meteors per hour")
    rp.add_argument("data_dir", nargs="?")
    rp.add_argument("--day", help="YYYY-MM-DD (UTC day of the log file)")
    rp.add_argument("--png")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.cmd == "run":
        for k, v in (("mhz", args.mhz), ("device", args.device), ("gain", args.gain),
                     ("threshold_db", args.threshold)):
            if v is not None:
                cfg["watch"][k] = v
        return run(cfg)
    if args.cmd == "plot":
        print(plot(args.npz, args.png))
        return 0
    root = args.data_dir or cfg["watch"]["data_dir"]
    print(report(root, args.day, cfg["station"]["timezone"], args.png))
    return 0


if __name__ == "__main__":
    sys.exit(main())
