"""Health of the receiving Raspberry Pi (every value is optional: None when it cannot be read)."""
import os
import re
import shutil
import subprocess

# bits of `vcgencmd get_throttled`
UNDERVOLT_NOW, THROTTLED_NOW, UNDERVOLT_SINCE_BOOT = 0x1, 0x4, 0x10000


def _read(path):
    try:
        with open(path) as fh:
            return fh.read()
    except OSError:
        return None


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def cpu_temp():
    v = _read("/sys/class/thermal/thermal_zone0/temp")
    return round(int(v) / 1000, 1) if v and v.strip().lstrip("-").isdigit() else None


def throttled():
    out = _run(["vcgencmd", "get_throttled"])
    m = re.search(r"0x([0-9a-fA-F]+)", out or "")
    return int(m.group(1), 16) if m else None


def clock_offset_ms(text=None):
    """System clock offset from chronyc tracking (ms, positive = fast)."""
    text = text if text is not None else _run(["chronyc", "tracking"])
    m = re.search(r"System time\s*:\s*([0-9.]+) seconds (fast|slow)", text or "")
    if not m:
        return None
    v = float(m.group(1)) * 1000
    return round(v if m.group(2) == "fast" else -v, 3)


def mem_free_mb():
    m = re.search(r"MemAvailable:\s+(\d+) kB", _read("/proc/meminfo") or "")
    return round(int(m.group(1)) / 1024) if m else None


def sample(data_dir="~"):
    """Dict of the system values stored in the health table."""
    try:
        disk = round(shutil.disk_usage(os.path.expanduser(str(data_dir))).free / 1e9, 2)
    except OSError:
        disk = None
    up = _read("/proc/uptime")
    return {"cpu_temp": cpu_temp(), "throttled": throttled(), "disk_free_gb": disk,
            "load1": round(os.getloadavg()[0], 2), "mem_free_mb": mem_free_mb(),
            "clock_offset_ms": clock_offset_ms(), "uptime_s": float(up.split()[0]) if up else None}


def problems(h, now, max_age_s=900):
    """Short English warnings for a health row (empty list = all good)."""
    out = []
    if not h or now - h["ts"] > max_age_s:
        return ["no data from the station"]
    t = h.get("throttled")
    if t is not None and t & UNDERVOLT_NOW:
        out.append("under-voltage now")
    elif t is not None and t & UNDERVOLT_SINCE_BOOT:
        out.append("under-voltage since boot")
    if t is not None and t & THROTTLED_NOW:
        out.append("CPU throttled")
    if h.get("cpu_temp") is not None and h["cpu_temp"] >= 75:
        out.append(f"CPU hot ({h['cpu_temp']:.0f} °C)")
    if h.get("disk_free_gb") is not None and h["disk_free_gb"] < 1:
        out.append(f"disk almost full ({h['disk_free_gb']:.1f} GB free)")
    if h.get("clock_offset_ms") is not None and abs(h["clock_offset_ms"]) > 100:
        out.append(f"clock off by {h['clock_offset_ms']:.0f} ms")
    if h.get("rx_running") == 0:
        out.append("receiver stopped")
    return out
