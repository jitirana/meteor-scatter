"""Cross-check radio echoes with optical meteors of the Global Meteor Network (GMN).

GMN publishes the trajectories it solved each day as a ';'-separated text file with '#' header rows.
An echo counts as seen by GMN when a trajectory begins within a few seconds of it and within some
hundreds of km of the reflection region (midpoint between the station and the FM transmitter).
Optical coverage near Ceará is sparse and needs clear skies, so matches will be rare: they confirm
individual echoes, they do not measure the station's efficiency.

The columns are found by their header names, so small format changes do not break the parser;
when the expected columns are missing, the check is skipped with a message.
"""
import datetime as dt
import math
import urllib.request

DEFAULT_URL = "https://globalmeteornetwork.org/data/traj_summary_data/daily/traj_summary_yesterday.txt"


def _header_columns(lines):
    """Join the '#' header rows column by column: ['Unique trajectory (identifier)', ...]."""
    rows = [ln.lstrip("#").split(";") for ln in lines if ln.startswith("#") and ";" in ln]
    if not rows:
        return []
    n = max(len(r) for r in rows)
    return [" ".join(r[i].strip() for r in rows if i < len(r) and r[i].strip()) for i in range(n)]


def _find(cols, *words):
    for i, c in enumerate(cols):
        low = c.lower().replace(" ", "")
        if all(w.lower() in low for w in words):
            return i
    return None


def parse(text):
    """List of {id, ts, lat, lon, ht, shower} from a GMN trajectory summary file."""
    lines = text.splitlines()
    cols = _header_columns(lines)
    i_time = _find(cols, "beginning", "utc")
    i_lat, i_lon = _find(cols, "latbeg"), _find(cols, "lonbeg")
    i_ht, i_iau = _find(cols, "htbeg"), _find(cols, "iau", "code")
    if None in (i_time, i_lat, i_lon):
        raise ValueError("GMN file format not recognised (no beginning time / LatBeg / LonBeg columns)")
    out = []
    for ln in lines:
        if not ln.strip() or ln.startswith("#"):
            continue
        f = [x.strip() for x in ln.split(";")]
        try:
            t = dt.datetime.fromisoformat(f[i_time].replace(" ", "T")).replace(tzinfo=dt.timezone.utc)
            out.append({"id": f[0], "ts": t.timestamp(), "lat": float(f[i_lat]), "lon": float(f[i_lon]),
                        "ht": float(f[i_ht]) if i_ht is not None and f[i_ht] else None,
                        "shower": f[i_iau] if i_iau is not None else ""})
        except (ValueError, IndexError):
            continue
    return out


def fetch(url=DEFAULT_URL, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "cms-meteor-station"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def distance_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2 +
         math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def reflection_point(cfg):
    """Midpoint between the station and the transmitter (watch.tx_lat/tx_lon), else the station."""
    st, w = cfg["station"], cfg["watch"]
    if w.get("tx_lat") is not None and w.get("tx_lon") is not None:
        return (st["latitude"] + w["tx_lat"]) / 2, (st["longitude"] + w["tx_lon"]) / 2
    return st["latitude"], st["longitude"]


def match(echoes, trajs, lat, lon, radius_km=800.0, max_dt_s=3.0):
    """[(echo, trajectory)] for echoes with a GMN meteor close in time and space."""
    near = [t for t in trajs if distance_km(lat, lon, t["lat"], t["lon"]) <= radius_km]
    out = []
    for e in echoes:
        best = min(near, key=lambda t: abs(t["ts"] - e["ts"]), default=None)
        if best and abs(best["ts"] - e["ts"]) <= max_dt_s:
            out.append((e, best))
    return out
