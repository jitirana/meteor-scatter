"""Receiver gain and site-noise test for the RTL-SDR (used through `fmhunt gain`).

Rule of thumb from the UK meteor beacon receiver guide: raise the RF gain until the noise
floor starts to rise because of the antenna, then stop there; and compare the floor with
the antenna against a 50 ohm dummy load (2 x 100 ohm in parallel):
about +5 dB is a quiet site, much more than +10 dB means man-made noise.

    fmhunt gain --mhz 95.3 --save carga.json                 # 1) 50 ohm load on the input
    fmhunt gain --mhz 95.3 --save antena.json --load carga.json   # 2) antenna connected

For each tuner gain, rtl_sdr records ~0.5 s with the channel 400 kHz away from the centre
(away from the DC spike). We measure the noise floor in +-50 kHz around the channel
(median of the FFT bins, relative dB) and how many ADC samples hit 0 or 255 (overload).
"""
import json
import subprocess

import numpy as np

# Gains the R820T/R820T2 tuner accepts (rtl_sdr rounds to the nearest of these).
# 0 is left out on purpose: "rtl_sdr -g 0" switches the tuner to automatic gain (AGC).
R820T_GAINS = [0.9, 1.4, 2.7, 3.7, 7.7, 8.7, 12.5, 14.4, 15.7, 16.6, 19.7, 20.7, 22.9, 25.4,
               28.0, 29.7, 32.8, 33.8, 36.4, 37.2, 38.6, 40.2, 42.1, 43.4, 43.9, 44.5, 48.0, 49.6]
RATE = 2_048_000
OFFSET_HZ = 400_000           # channel sits this far below the tuned centre
HALF_HZ = 50_000              # floor measured in +-50 kHz around the channel
NFFT = 2048
SKIP = 262_144                # bytes dropped at the start (tuner settling)
CLIP_LIMIT = 1e-4             # above this fraction of samples at 0/255 the ADC is overloaded
QUIET_DB, NOISY_DB = 6.0, 10.0


def capture_cmd(mhz, gain, device, seconds=0.5):
    if gain <= 0:
        raise ValueError("gain 0 would switch rtl_sdr to automatic gain")
    n = SKIP // 2 + int(RATE * seconds)
    return ["rtl_sdr", "-d", str(device), "-f", str(int(round(mhz * 1e6 + OFFSET_HZ))), "-s", str(RATE),
            "-g", str(gain), "-n", str(n), "-"]


def measure(raw, rate=RATE, offset_hz=OFFSET_HZ, half_hz=HALF_HZ):
    """(floor_db, clip_fraction, peak_dbfs) of one capture of uint8 interleaved I/Q."""
    b = np.frombuffer(raw, dtype=np.uint8)
    b = b[SKIP:] if b.size > SKIP + 4 * NFFT else b
    b = b[: b.size // 2 * 2]
    clip = float(np.mean((b == 0) | (b == 255)))
    x = (b.astype(np.float32) - 127.5) / 127.5
    iq = x[0::2] + 1j * x[1::2]
    peak = 20 * np.log10(np.percentile(np.abs(iq), 99.99) + 1e-12)
    n = iq.size // NFFT
    blocks = iq[: n * NFFT].reshape(n, NFFT)
    blocks = blocks - blocks.mean(axis=1, keepdims=True)
    spec = np.mean(np.abs(np.fft.fftshift(np.fft.fft(blocks * np.hanning(NFFT), axis=1), axes=1)) ** 2, axis=0)
    f = np.fft.fftshift(np.fft.fftfreq(NFFT, 1 / rate))
    sel = np.abs(f + offset_hz) <= half_hz
    floor = 10 * np.log10(np.median(spec[sel]) + 1e-20)
    return round(float(floor), 2), clip, round(float(peak), 1)


def sweep(mhz, device="00000100", gains=R820T_GAINS, runner=None, seconds=0.5, log=print):
    """Measure every gain. runner(cmd) -> bytes (rtl_sdr by default)."""
    if runner is None:
        def runner(cmd):
            return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout
    rows = []
    for g in gains:
        floor, clip, peak = measure(runner(capture_cmd(mhz, g, device, seconds)))
        rows.append({"gain": g, "floor_db": floor, "clip": clip, "peak_dbfs": peak})
        if log:
            log(f"  ganho {g:4.1f} dB: fundo {floor:7.2f} dB  pico {peak:6.1f} dBFS  saturação {clip * 100:.3f}%")
    return {"mhz": mhz, "rows": rows}


def recommend(antenna, load=None):
    """(gain or None, text lines).

    With a load sweep: the lowest gain where the antenna noise is QUIET_DB above the receiver's
    own noise (or within 1 dB of the best difference) and the ADC is not overloaded.
    Without one: how much the floor rises over the low-gain plateau (the receiver's back end and
    the 8-bit ADC); a gain is suggested only if the floor clearly follows the gain."""
    rows = [r for r in antenna["rows"] if r["clip"] <= CLIP_LIMIT]
    lines = []
    over = [r["gain"] for r in antenna["rows"] if r["clip"] > CLIP_LIMIT]
    if over:
        lines.append(f"Saturação (sinais fortes) a partir de {min(over):.1f} dB: não use ganhos a partir daí.")
    if not rows:
        return None, lines + ["Satura em todos os ganhos: há um sinal forte demais; use um filtro ou atenuador."]
    if load:
        lf = {r["gain"]: r["floor_db"] for r in load["rows"]}
        diffs = [(r["gain"], r["floor_db"] - lf[r["gain"]]) for r in rows if r["gain"] in lf]
        if not diffs:
            return None, lines + ["As duas varreduras não têm ganhos em comum."]
        best = max(d for _, d in diffs)
        lines.append(f"Diferença para a medida de referência (carga 50 Ω), no maior ganho sem saturar: "
                     f"{diffs[-1][1]:+.1f} dB (máxima {best:+.1f} dB).")
        if best < 3:
            lines.append("As duas medidas são praticamente iguais: nada de fora entra no receptor. "
                         "Se esta era a antena, confira cabo e conectores; se era a carga de novo, está tudo certo.")
            return None, lines
        if best <= NOISY_DB:
            lines.append("Local silencioso (até ~10 dB): bom para meteoros.")
        else:
            lines.append("Mais de 10 dB: muito ruído de origem humana. Tente outra posição da antena "
                         "ou procure a fonte (fontes chaveadas, lâmpadas LED, inversores).")
        gain = min(g for g, d in diffs if d >= min(QUIET_DB, best - 1.0))
        lines.append(f"Ganho recomendado: {gain:.1f} dB (o menor em que o ruído da antena já domina).")
        return gain, lines
    plateau = float(np.median([r["floor_db"] for r in rows if r["gain"] < 10] or [rows[0]["floor_db"]]))
    top = max(r["floor_db"] for r in rows)
    rise = top - plateau
    lines.append(f"O fundo sobe {rise:.1f} dB do ganho mínimo ao máximo (sem saturar).")
    if rise < 3:
        lines.append("Quase não sobe: só o ruído do próprio receptor (normal com a carga de 50 Ω). "
                     "Guarde esta medida e compare depois com a antena (--load).")
        return None, lines
    gain = min(r["gain"] for r in rows if r["floor_db"] >= top - 2.0)
    lines.append(f"Ganho sugerido sem a referência: {gain:.1f} dB (perto do máximo do fundo). "
                 "Para o teste completo, meça também com a carga de 50 Ω e use --load.")
    return gain, lines


def save(result, path):
    with open(path, "w") as fh:
        json.dump(result, fh, indent=1)


def load_json(path):
    with open(path) as fh:
        return json.load(fh)
