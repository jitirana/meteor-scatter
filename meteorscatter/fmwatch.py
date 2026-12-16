"""Watch one FM channel continuously and log meteor echoes.

    python3 -m meteorscatter.fmwatch run --mhz 90.5            # needs rtl_sdr and the dongle
    python3 -m meteorscatter.fmwatch plot ~/meteor-data/20261214/20261214_034512_3.npz
    python3 -m meteorscatter.fmwatch report ~/meteor-data --day 2026-12-14 --png dia.png
    python3 -m meteorscatter.fmwatch audio ~/meteor-data/20261214/20261214_034512_3.npz
    python3 -m meteorscatter.fmwatch month 2026-12 --png dezembro.png

How it works (own code, ideas after the usual radio meteor detectors):
  * rtl_sdr streams IQ at 250 kS/s centred on the channel; the block mean is removed (DC spike).
  * Every 0.1 s the averaged spectrum is reduced to one number: the 75th percentile of the
    bins within +/-75 kHz, so the dongle's narrow spurs do not count, a wide FM echo does.
  * That value is compared with a running baseline (median of the last 60 s, frozen during an
    event). An echo starts above baseline + max(threshold, 5 sigma) and ends below half of it.
  * Each echo is logged (our CSV and the RMOB CSV) and its spectrogram saved as .npz, together
    meteors also keep their raw IQ (int8, from 0.5 s before) in a separate *_iq.npz, so the
    station can be FM-demodulated and heard ("audio"); IQ files older than iq_days are deleted.
  * The minutes actually observed per UTC hour go to logs/cobertura_*.csv, so the monthly map
    ("month") can tell "no meteors" from "not watching".
Everything is in UTC; reports can show local time.
"""
import argparse
import collections
import csv
import datetime as dt
import os
import subprocess
import sys
import threading
import tomllib
import wave
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from . import health, showers
from .store import Store, db_path

RATE = 250_000            # samples/s: covers one 200 kHz FM channel
NFFT = 512                # 488 Hz per bin
FRAME_S = 0.1             # one detector value every 0.1 s
HALF_BW = 75_000          # channel half width used for the detector
PCT = 75                  # percentile of the channel bins
PRE_S, POST_S = 2.0, 1.0  # spectrogram saved before/after each echo
MAX_SAVE_S = 20.0
IQ_PRE_S = 0.5            # raw IQ kept from this long before the echo (to its end + POST_S)
AUDIO_RATE = 25_000       # WAV sample rate (RATE / 10)
AUDIO_BW = 15_000         # mono FM audio band
DEEMPHASIS_S = 75e-6      # FM de-emphasis used in the Americas

DEFAULTS = {
    "station": {"name": "Cedro-CE", "latitude": -6.60, "longitude": -39.06, "elevation_m": 260,
                "timezone": "America/Fortaleza"},
    "watch": {"mhz": 0.0, "device": "00000100", "gain": 30.0, "threshold_db": 6.0,
              "baseline_s": 60.0, "max_meteor_s": 8.0, "data_dir": "~/meteor-data",
              "source": "FM", "save_iq": True, "iq_days": 14},
    "cms": {"enabled": True, "db": "", "health_every_s": 300},
}
KIND_EN = {"meteoro": "meteor", "longo": "long"}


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

    def __init__(self, start, duration, peak_db, offset_hz, kind, frames, f_axis, t0_frames, iq=None,
                 iq_t0=None):
        self.start = start                # datetime, UTC
        self.duration = duration          # s
        self.peak_db = peak_db            # dB above baseline (detector value)
        self.offset_hz = offset_hz        # strongest bin at the peak, Hz from the channel centre
        self.kind = kind                  # "meteoro" or "longo"
        self.frames = frames              # (n, NFFT) dB spectrogram around the echo
        self.f_axis = f_axis              # Hz relative to the channel centre
        self.t0_frames = t0_frames        # datetime of frames[0]
        self.iq = iq                      # raw complex64 IQ (or None)
        self.iq_t0 = iq_t0                # datetime of iq[0]


class Detector:
    """Turns IQ blocks into Echo objects. Feed it with feed(iq, t_start)."""

    def __init__(self, rate=RATE, threshold_db=6.0, baseline_s=60.0, max_meteor_s=8.0, half_bw=HALF_BW,
                 keep_iq=True):
        self.rate = rate
        self.keep_iq = keep_iq
        self.thr = threshold_db
        self.max_meteor_s = max_meteor_s
        self.ffts_per_frame = max(1, int(round(rate * FRAME_S / NFFT)))
        self.frame_dt = self.ffts_per_frame * NFFT / rate
        self.f_axis = np.fft.fftshift(np.fft.fftfreq(NFFT, 1 / rate))
        self.chan = np.abs(self.f_axis) <= half_bw
        self.base = collections.deque(maxlen=max(10, int(baseline_s / self.frame_dt)))
        self.pre = collections.deque(maxlen=int(PRE_S / self.frame_dt))
        self.pre_iq = collections.deque(maxlen=self.pre.maxlen)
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
        return self._step(value, db, t, block if self.keep_iq else None)

    # ------------------------------------------------------------- detection
    def _limits(self):
        b = np.array(self.base)
        med = float(np.median(b))
        sigma = 1.4826 * float(np.median(np.abs(b - med)))
        return med, max(self.thr, 5 * sigma)

    def _step(self, value, db, t, iq=None):
        out = []
        post_n = int(POST_S / self.frame_dt)
        # closed echoes collect a little spectrogram after their end, then go out
        for ev in list(self.done):
            ev["frames"].append(db)
            ev["iq"].append(iq)
            ev["post"] += 1
            if ev["post"] >= post_n:
                self.done.remove(ev)
                out.append(self._echo(ev))
        if self.event is None and len(self.base) >= self.base.maxlen // 2:
            med, trig = self._limits()
            if value - med > trig:
                self.event = {"start": t, "med": med, "trig": trig, "peak": -1e9, "peak_db": db,
                              "frames": list(self.pre), "iq": list(self.pre_iq), "n": 0,
                              "t0": t - dt.timedelta(seconds=len(self.pre) * self.frame_dt)}
        if self.event is None:
            self.base.append(value)              # baseline frozen during an echo
        else:
            ev = self.event
            ev["frames"].append(db)
            ev["iq"].append(iq)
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
        self.pre_iq.append(iq)
        return out

    def _echo(self, ev):
        dur = (ev["end"] - ev["start"]).total_seconds()
        peak_bins = np.where(self.chan, ev["peak_db"], -np.inf)
        offset = float(self.f_axis[int(np.argmax(peak_bins))])
        kind = "meteoro" if dur <= self.max_meteor_s else "longo"
        iq = iq_t0 = None
        if self.keep_iq and ev["iq"] and all(b is not None for b in ev["iq"]):
            lead = (ev["start"] - ev["t0"]).total_seconds() - IQ_PRE_S
            skip = max(0, int(round(lead * self.rate)))
            iq = np.concatenate(ev["iq"])[skip:]
            iq_t0 = ev["t0"] + dt.timedelta(seconds=skip / self.rate)
        return Echo(ev["start"], round(dur, 2), round(ev["peak"], 1), round(offset), kind,
                    np.array(ev["frames"], dtype=np.float16), self.f_axis, ev["t0"], iq, iq_t0)


# ------------------------------------------------------------------- output
class Recorder:
    """Writes the daily logs and the spectrogram files."""

    HEADER = ["data_utc", "hora_utc", "duracao_s", "pico_db", "desvio_hz", "tipo", "mhz", "arquivo"]
    RMOB_HEADER = "Ver,Y,M,D,h,m,s,Bri,Dur,freq,ID,Long,Lat,Alt,Tz"

    def __init__(self, cfg):
        self.st, self.w = cfg["station"], cfg["watch"]
        self.root = Path(os.path.expanduser(self.w["data_dir"]))
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        self.store = Store(db_path(cfg)) if cfg.get("cms", {}).get("enabled", True) else None
        self.db = db_path(cfg) if self.store else None
        self._health = None                                   # background health thread

    def save(self, echo, mhz, rate=RATE, frame_dt=FRAME_S):
        day = echo.start.strftime("%Y%m%d")
        d = self.root / day
        d.mkdir(parents=True, exist_ok=True)
        name = f"{echo.start:%Y%m%d_%H%M%S}_{echo.start.microsecond // 100000}.npz"
        np.savez_compressed(d / name, frames=echo.frames, f_axis=echo.f_axis.astype(np.float32),
                            frame_dt=frame_dt, t0=echo.t0_frames.isoformat(),
                            start=echo.start.isoformat(), duration=echo.duration,
                            peak_db=echo.peak_db, mhz=mhz)
        if echo.iq is not None and echo.kind == "meteoro" and self.w.get("save_iq", True):
            # noise does not compress: plain savez is as small and much faster on the Pi
            np.savez(d / iq_name(name), iq=iq_to_int8(echo.iq), iq_rate=rate,
                     iq_t0=echo.iq_t0.isoformat(), start=echo.start.isoformat(), mhz=mhz)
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
        if self.store:
            ts = echo.start.timestamp()
            code, p, alt = showers.associate(ts, self.st["latitude"], self.st["longitude"])
            self.store.add_echo(ts=ts, duration=echo.duration, peak_db=echo.peak_db,
                                offset_hz=echo.offset_hz, kind=KIND_EN.get(echo.kind, echo.kind),
                                mhz=mhz, file=f"{day}/{name}", shower=code if echo.kind == "meteoro" else None,
                                shower_p=p if echo.kind == "meteoro" else None,
                                radiant_alt=alt if echo.kind == "meteoro" else None)
        return d / name

    def prune_iq(self, now=None):
        """Delete *_iq.npz files older than watch.iq_days days (0 = keep them all)."""
        days = float(self.w.get("iq_days", 14))
        if days <= 0:
            return 0
        limit = (now or dt.datetime.now(dt.timezone.utc)).timestamp() - days * 86400
        n = 0
        for p in self.root.glob("*/*_iq.npz"):
            if p.stat().st_mtime < limit:
                p.unlink()
                n += 1
        return n

    def coverage(self, hour_utc, seconds):
        """Log how many seconds of hour_utc (UTC datetime, minute 0) were observed."""
        day = hour_utc.strftime("%Y%m%d")
        p = self.root / "logs" / f"cobertura_{day}.csv"
        new = not p.exists()
        with open(p, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["data_utc", "hora_utc", "segundos"])
            w.writerow([f"{hour_utc:%Y-%m-%d}", f"{hour_utc:%H}", round(seconds)])
        if self.store:
            self.store.add_coverage(hour_utc.timestamp(), seconds)

    def health(self, det=None, running=1, resyncs=0, last_echo=None, wait=False):
        """Store one health sample of the Pi and the receiver.

        Runs in a background thread with its own database connection: vcgencmd, chronyc and an
        SD-card commit can take seconds on a Pi 3B, and the sample loop must not stall."""
        if not self.store:
            return
        noise = round(float(np.median(det.base)), 2) if det is not None and len(det.base) else None

        def work():
            st = Store(self.db)
            try:
                st.add_health(**health.sample(self.root), rx_running=running, rx_noise_db=noise,
                              rx_resyncs=resyncs, rx_last_echo=last_echo)
            finally:
                st.close()

        if self._health is not None and self._health.is_alive():
            if not wait:
                return                                        # the previous one is still busy
            self._health.join()
        if wait:
            work()
            return
        self._health = threading.Thread(target=work, name="health", daemon=True)
        self._health.start()


def iq_name(npz_name):
    return str(npz_name)[:-4] + "_iq.npz"


def iq_to_int8(iq):
    """Complex IQ (about -1..1, as read from the dongle) -> (n, 2) int8."""
    a = np.empty((len(iq), 2), np.float32)
    a[:, 0], a[:, 1] = iq.real, iq.imag
    return np.clip(np.round(a * 127), -127, 127).astype(np.int8)


def rmob_line(echo, st):
    """One line of the RMOB daily CSV (times in UTC)."""
    t = echo.start
    sec = t.second + t.microsecond / 1e6
    return (f"RMOB,{t:%Y},{t:%m},{t:%d},{t:%H},{t:%M},{sec:06.3f},{echo.peak_db:.2f},"
            f"{echo.duration:.2f},{echo.offset_hz:.2f},{st['name']},{st['longitude']:.2f},"
            f"{st['latitude']:.2f},{float(st['elevation_m']):.1f},0")


# ------------------------------------------------------------------- radio
MAX_LAG_S = 2.0          # sample clock vs system clock
LOST_AFTER_S = 20.0      # behind for this long = samples were really lost


def clock_check(lag_s, behind_since, now_ts, max_lag=MAX_LAG_S, lost_after=LOST_AFTER_S):
    """Decide whether the sample clock must be reset to the system clock.

    lag_s = system time - sample time. A short stall of the loop (an SD-card write) makes the
    lag grow while rtl_sdr's buffers keep the samples; reading the backlog brings it back to
    zero, and the sample count stays right. Only a lag that lasts (samples really lost) or a
    sample clock ahead of the system clock (clock stepped back) resets it.
    Returns (resync, behind_since)."""
    if lag_s < -max_lag:
        return True, None
    if lag_s <= max_lag:
        return False, None
    if behind_since is None:
        return False, now_ts
    if now_ts - behind_since >= lost_after:
        return True, None
    return False, behind_since


def rtl_sdr_cmd(mhz, device, gain, rate=RATE):
    return ["rtl_sdr", "-d", str(device), "-f", str(int(round(mhz * 1e6))), "-s", str(rate),
            "-g", str(gain), "-"]


def run(cfg):
    w = cfg["watch"]
    if not w["mhz"]:
        sys.exit("informe o canal: --mhz 90.5 (ou watch.mhz no config.toml)")
    det = Detector(RATE, w["threshold_db"], w["baseline_s"], w["max_meteor_s"],
                   keep_iq=bool(w.get("save_iq", True)))
    rec = Recorder(cfg)
    cmd = rtl_sdr_cmd(w["mhz"], w["device"], w["gain"])
    print(" ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    chunk = int(RATE * FRAME_S) * 2                       # bytes: 0.1 s of uint8 I/Q
    t = None
    count = 0
    hour, observed = None, 0.0                            # coverage of the current UTC hour
    every = float(cfg.get("cms", {}).get("health_every_s", 300))
    next_health, resyncs, last_echo, behind = 0.0, 0, None, None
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
                path = rec.save(echo, w["mhz"], RATE, det.frame_dt)
                count += echo.kind == "meteoro"
                last_echo = echo.start.timestamp()
                print(f"{echo.start:%H:%M:%S} UTC  {echo.kind:<7} {echo.duration:5.2f} s  "
                      f"{echo.peak_db:5.1f} dB  {echo.offset_hz:+7.0f} Hz  ({count} meteoros)  {path.name}",
                      flush=True)
            h = t.replace(minute=0, second=0, microsecond=0)
            if hour is not None and h != hour:
                rec.coverage(hour, min(observed, 3600))
                rec.prune_iq()
                observed = 0.0
            hour = h
            observed += len(iq) / RATE
            t = t + dt.timedelta(seconds=len(iq) / RATE)
            now = dt.datetime.now(dt.timezone.utc)
            lag = (now - t).total_seconds()
            resync, behind = clock_check(lag, behind, now.timestamp())
            if resync:                                    # samples lost (or clock stepped): resync
                print(f"{now:%H:%M:%S} UTC  relógio ressincronizado ({lag:+.1f} s)", flush=True)
                t = now
                resyncs += 1
            if now.timestamp() >= next_health:
                rec.health(det, 1, resyncs, last_echo)
                next_health = now.timestamp() + every
    except KeyboardInterrupt:
        pass
    finally:
        proc.terminate()
        proc.wait()
        if hour is not None and observed > 0:
            rec.coverage(hour, min(observed, 3600))
        rec.health(det, 0, resyncs, last_echo, wait=True)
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


def fm_audio(iq, rate, audio_rate=AUDIO_RATE):
    """FM-demodulate complex IQ to mono audio (float, peak about 1) at about audio_rate."""
    iq = np.asarray(iq, np.complex64)
    if len(iq) < 4:
        return np.zeros(0, np.float32), audio_rate
    d = np.angle(iq[1:] * np.conj(iq[:-1])).astype(np.float64)   # instantaneous frequency
    d -= d.mean()
    n = len(d)
    factor = max(1, int(round(rate / audio_rate)))
    out_rate = rate / factor
    X = np.fft.rfft(d)
    f = np.fft.rfftfreq(n, 1 / rate)
    X /= 1 + 2j * np.pi * f * DEEMPHASIS_S                     # de-emphasis
    X[f > min(AUDIO_BW, 0.45 * out_rate)] = 0                  # keep the mono audio band only
    n_out = n // factor
    y = np.fft.irfft(X[: n_out // 2 + 1], n_out) * (n_out / n) # band-limited resample
    peak = float(np.percentile(np.abs(y), 99.9)) or 1.0
    return np.clip(y / peak * 0.8, -1, 1).astype(np.float32), out_rate


def write_wav(path, audio, rate):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(round(rate)))
        w.writeframes((audio * 32767).astype("<i2").tobytes())


def audio(npz_path, wav_path=None):
    """WAV of the FM station heard in one saved echo (needs the IQ saved with it)."""
    npz_path = str(npz_path)
    src = npz_path if npz_path.endswith("_iq.npz") else iq_name(npz_path)
    if not Path(src).exists():
        raise SystemExit(f"{src} não existe (eco longo, save_iq = false, ou apagado após iq_days)")
    z = np.load(src)
    a = z["iq"].astype(np.float32) / 127
    y, r = fm_audio(a[:, 0] + 1j * a[:, 1], float(z["iq_rate"]))
    wav_path = wav_path or src.replace("_iq.npz", ".wav")
    write_wav(wav_path, y, r)
    return wav_path


def read_coverage(root):
    """{UTC hour datetime: seconds observed} from logs/cobertura_*.csv."""
    cov = {}
    for p in sorted(Path(os.path.expanduser(str(root))).glob("**/cobertura_*.csv")):
        with open(p, newline="") as fh:
            for r in csv.DictReader(fh):
                h = dt.datetime.fromisoformat(f"{r['data_utc']}T{r['hora_utc']}:00+00:00")
                cov[h] = cov.get(h, 0) + float(r["segundos"])
    return cov


def monthly(root, month, tz):
    """Meteor counts as (days x 24) for 'YYYY-MM' in local time; NaN where we were not watching.

    Hours count as watched when at least half of them was observed. Without any coverage
    file (older data) every hour counts as watched."""
    zone = ZoneInfo(tz)
    y, m = (int(v) for v in month.split("-"))
    first = dt.date(y, m, 1)
    days = ((first.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - first).days
    grid = np.zeros((days, 24))
    for r in read_logs(root):
        if r["tipo"] != "meteoro":
            continue
        t = dt.datetime.fromisoformat(f"{r['data_utc']}T{r['hora_utc']}+00:00").astimezone(zone)
        if (t.year, t.month) == (y, m):
            grid[t.day - 1, t.hour] += 1
    cov = read_coverage(root)
    if cov:
        seen = np.zeros_like(grid)
        for h, s in cov.items():
            lt = h.astimezone(zone)
            if (lt.year, lt.month) == (y, m):
                seen[lt.day - 1, lt.hour] += s
        grid[(seen < 1800) & (grid == 0)] = np.nan
    return grid


MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def month_report(root, month, tz, png=None):
    grid = monthly(root, month, tz)
    y, m = (int(v) for v in month.split("-"))
    lines = [f"Meteoros por dia e hora local ({tz}), {MONTHS[m - 1]}/{y}   ( . = sem observação)",
             "dia " + "".join(f"{h:>4d}" for h in range(24)) + "  total"]
    for d, row in enumerate(grid, 1):
        if np.all(np.isnan(row)):
            continue
        cells = "".join("   ." if np.isnan(v) else f"{int(v):4d}" for v in row)
        lines.append(f" {d:02d} {cells}  {int(np.nansum(row)):5d}")
    lines.append(f"Total no mês: {int(np.nansum(grid))} meteoros")
    if png:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LinearSegmentedColormap
        from matplotlib.patches import Patch
        blues = LinearSegmentedColormap.from_list(
            "blues", ["#f4f8fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
        fig, ax = plt.subplots(figsize=(10, 0.22 * len(grid) + 1.6))
        ax.set_facecolor("#e4e4e4")                            # not watching: gray, hatched
        ax.add_patch(plt.Rectangle((-0.5, -0.5), 24, len(grid), fill=False, hatch="////",
                                   edgecolor="#c4c4c4", lw=0, zorder=0))
        im = ax.imshow(np.ma.masked_invalid(grid), cmap=blues, aspect="auto", vmin=0,
                       vmax=max(1, float(np.nanmax(grid)) if np.isfinite(grid).any() else 1),
                       extent=(-0.5, 23.5, len(grid) + 0.5, 0.5), interpolation="nearest", zorder=1)
        ax.set_xticks(range(0, 24, 2))
        ax.set_yticks(range(1, len(grid) + 1, 2))
        ax.set_xlabel("hora local")
        ax.set_ylabel("dia")
        ax.set_title(f"Meteoros por hora - {MONTHS[m - 1]}/{y}", loc="left")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        fig.colorbar(im, ax=ax, label="meteoros", fraction=0.03, pad=0.02)
        fig.tight_layout(rect=(0, 0.05, 1, 1))
        fig.legend(handles=[Patch(facecolor="#e4e4e4", hatch="////", edgecolor="#c4c4c4",
                                  label="sem observação")],
                   loc="lower left", frameon=False, fontsize=8)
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
    au = sub.add_parser("audio", help="WAV of the station heard in one saved echo")
    au.add_argument("npz")
    au.add_argument("--wav")
    mo = sub.add_parser("month", help="meteors per day and hour (colorgramme)")
    mo.add_argument("month", help="YYYY-MM")
    mo.add_argument("data_dir", nargs="?")
    mo.add_argument("--png")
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
    if args.cmd == "audio":
        print(audio(args.npz, args.wav))
        return 0
    root = args.data_dir or cfg["watch"]["data_dir"]
    if args.cmd == "month":
        print(month_report(root, args.month, cfg["station"]["timezone"], args.png))
        return 0
    print(report(root, args.day, cfg["station"]["timezone"], args.png))
    return 0


if __name__ == "__main__":
    sys.exit(main())
