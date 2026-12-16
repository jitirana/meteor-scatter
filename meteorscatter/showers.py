"""Meteor shower association for radio echoes.

A forward-scatter station with one dipole cannot measure where a meteor came from. What it can do
(as other radio stations do) is say which showers were active on that date and had their radiant
above the horizon at that moment, and weigh them against the sporadic background. The result is a
*likely* association, not a measurement.

Shower data: the main showers of the IMO working list (dates, radiant at the peak, ZHR), rounded.
Radiant drift is ignored, so the altitude is good to a few degrees.
"""
import datetime as dt
import math

# code, name, start (M, D), peak (M, D), end (M, D), radiant RA deg, Dec deg, ZHR (radio ~ for daytime)
SHOWERS = [
    ("QUA", "Quadrantids", (12, 28), (1, 3), (1, 12), 230, 49, 80),
    ("ACE", "alpha Centaurids", (1, 31), (2, 8), (2, 20), 210, -59, 6),
    ("LYR", "Lyrids", (4, 14), (4, 22), (4, 30), 271, 34, 18),
    ("ETA", "eta Aquariids", (4, 19), (5, 6), (5, 28), 338, -1, 50),
    ("ARI", "Daytime Arietids", (5, 14), (6, 7), (6, 24), 44, 24, 30),
    ("ZPE", "Daytime zeta Perseids", (5, 20), (6, 9), (7, 5), 62, 23, 20),
    ("BTA", "Daytime beta Taurids", (6, 5), (6, 28), (7, 17), 86, 19, 10),
    ("CAP", "alpha Capricornids", (7, 3), (7, 31), (8, 15), 307, -10, 5),
    ("SDA", "Southern delta Aquariids", (7, 12), (7, 31), (8, 23), 340, -16, 25),
    ("PER", "Perseids", (7, 17), (8, 12), (8, 24), 48, 58, 100),
    ("DSX", "Daytime Sextantids", (9, 9), (9, 27), (10, 9), 152, 0, 5),
    ("STA", "Southern Taurids", (9, 10), (10, 10), (11, 20), 32, 9, 5),
    ("ORI", "Orionids", (10, 2), (10, 21), (11, 7), 95, 16, 20),
    ("NTA", "Northern Taurids", (10, 20), (11, 12), (12, 10), 58, 22, 5),
    ("LEO", "Leonids", (11, 6), (11, 17), (11, 30), 152, 22, 15),
    ("PUP", "Puppid-Velids", (12, 1), (12, 7), (12, 15), 123, -45, 10),
    ("GEM", "Geminids", (12, 4), (12, 14), (12, 20), 112, 33, 150),
    ("URS", "Ursids", (12, 17), (12, 22), (12, 26), 217, 76, 10),
]
NAMES = {s[0]: s[1] for s in SHOWERS}
NAMES["SPO"] = "Sporadic"
SPORADIC_W = 10.0          # sporadic background, in the same units as ZHR * activity * sin(alt)
MIN_P = 0.30               # below this the echo stays sporadic


def radiant_alt(ra, dec, ts, lat, lon):
    """Altitude (deg) of RA/Dec (deg) at UTC epoch ts seen from lat/lon (deg, east positive)."""
    jd = ts / 86400.0 + 2440587.5
    gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360
    h = math.radians((gmst + lon - ra) % 360)
    la, de = math.radians(lat), math.radians(dec)
    s = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h)
    return math.degrees(math.asin(max(-1.0, min(1.0, s))))


def _dates_around(when, start, peak, end):
    """start, peak, end as datetimes of the occurrence nearest to `when`."""
    best = None
    for y in (when.year - 1, when.year, when.year + 1):
        p = dt.datetime(y, *peak, 12, tzinfo=dt.timezone.utc)
        if best is None or abs((p - when).total_seconds()) < abs((best - when).total_seconds()):
            best = p
    s = best.replace(month=start[0], day=start[1], hour=0)
    if s > best:
        s = s.replace(year=s.year - 1)
    e = best.replace(month=end[0], day=end[1], hour=23, minute=59)
    if e < best:
        e = e.replace(year=e.year + 1)
    return s, best, e


def activity(shower, when):
    """0..1 activity of the shower at datetime `when` (1 at the peak, 0 outside its dates)."""
    s, p, e = _dates_around(when, shower[2], shower[3], shower[4])
    if not s <= when <= e:
        return 0.0
    if when <= p:
        x = (when - s).total_seconds() / max(1.0, (p - s).total_seconds())
    else:
        x = (e - when).total_seconds() / max(1.0, (e - p).total_seconds())
    return x * x                       # sharper near the peak, like real profiles


def active(ts, lat, lon):
    """Showers active at ts: list of dicts sorted by weight (highest first)."""
    when = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    out = []
    for sh in SHOWERS:
        a = activity(sh, when)
        if a <= 0:
            continue
        alt = radiant_alt(sh[5], sh[6], ts, lat, lon)
        w = sh[7] * a * max(0.0, math.sin(math.radians(alt)))
        out.append({"code": sh[0], "name": sh[1], "activity": round(a, 3), "zhr": sh[7],
                    "radiant_alt": round(alt, 1), "weight": w,
                    "peak": f"{sh[3][0]:02d}-{sh[3][1]:02d}"})
    return sorted(out, key=lambda d: -d["weight"])


def associate(ts, lat, lon):
    """(code, probability, radiant altitude) of the likely source of an echo at ts."""
    cands = active(ts, lat, lon)
    total = SPORADIC_W + sum(c["weight"] for c in cands)
    if cands and cands[0]["weight"] / total >= MIN_P:
        c = cands[0]
        return c["code"], round(c["weight"] / total, 2), c["radiant_alt"]
    return "SPO", round(SPORADIC_W / total, 2), None
