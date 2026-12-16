"""CMS (Ceara Meteor Scatter) station services: dashboard, daily ntfy report, GMN check, cleanup.

    python3 -m meteorscatter.cms web                 # dashboard + JSON API on 127.0.0.1:8090
    python3 -m meteorscatter.cms notify              # daily report to ntfy (systemd timer, 08:30)
    python3 -m meteorscatter.cms crosscheck          # mark echoes also seen by GMN cameras
    python3 -m meteorscatter.cms cleanup             # monthly: old health rows, spectrogram/IQ files
    python3 -m meteorscatter.cms demo --days 14      # TEST DATA to try the dashboard (no antenna)
    python3 -m meteorscatter.cms demo --live         # ... and keep adding simulated echoes
    python3 -m meteorscatter.cms purge-test          # remove all TEST DATA

The dashboard is served by the Pi itself; a Cloudflare Tunnel (cloudflared) publishes it. Only
GET requests, only the files of meteorscatter/web, and no exact coordinates are exposed.
Everything the public sees is in English.
"""
import argparse
import datetime as dt
import io
import json
import math
import mimetypes
import os
import random
import sys
import time
import urllib.parse
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from . import fmwatch, gmn, health, showers
from .store import Store, db_path, hour_floor

WEB_DIR = Path(__file__).resolve().parent / "web"
CMS_DEFAULTS = {"enabled": True, "db": "", "health_every_s": 300, "place": "Cedro, Ceará, Brazil",
                "locator": "HI03", "public_url": "https://cms.jitirana.it.eu.org/", "host": "127.0.0.1",
                "port": 8090, "media_days": 30, "health_days": 90}
NTFY_DEFAULTS = {"server": "https://ntfy.sh", "topic": "", "token": ""}
GMN_DEFAULTS = {"enabled": True, "url": gmn.DEFAULT_URL, "radius_km": 800.0, "max_dt_s": 3.0}


def load_config(path=None):
    cfg = fmwatch.load_config(path)
    for sec, d in (("cms", CMS_DEFAULTS), ("ntfy", NTFY_DEFAULTS), ("gmn", GMN_DEFAULTS)):
        cfg[sec] = {**d, **cfg.get(sec, {})}
    return cfg


def open_store(cfg):
    return Store(db_path(cfg))


def _zone(cfg):
    return ZoneInfo(cfg["station"]["timezone"])


# ===================================================================== API (pure functions)
def api_status(store, cfg, now=None):
    now = time.time() if now is None else now
    st, w = cfg["station"], cfg["watch"]
    zone = _zone(cfg)
    local_midnight = dt.datetime.fromtimestamp(now, zone).replace(hour=0, minute=0, second=0,
                                                                  microsecond=0).timestamp()
    last = store.health(limit=1)
    h = last[-1] if last else None
    last_echo = store.echoes(limit=1, newest_first=True)
    first = store.first_ts()
    active = showers.active(now, st["latitude"], st["longitude"])
    return {
        "station": {"name": "CMS", "long_name": "Ceará Meteor Scatter", "place": cfg["cms"]["place"],
                    "locator": cfg["cms"]["locator"], "mhz": w.get("mhz") or None, "source": w.get("source"),
                    "timezone": st["timezone"]},
        "now": now,
        "test_data": store.has_test_data(),
        "since": first,
        "counts": {"last_hour": store.count(now - 3600, now + 1), "last_24h": store.count(now - 86400, now + 1),
                   "today": store.count(local_midnight, now + 1),
                   "total": store.count(0, now + 1), "long_24h": store.count(now - 86400, now + 1, "long")},
        "last_echo": last_echo[0]["ts"] if last_echo else None,
        "health": h,
        "online": bool(h) and now - h["ts"] < 900 and h.get("rx_running") != 0,
        "problems": health.problems(h, now),
        "showers_now": [{k: s[k] for k in ("code", "name", "radiant_alt", "activity", "zhr", "peak")}
                        for s in active],
        "gmn": {"last_check": store.get_meta("gmn_last_check"), "status": store.get_meta("gmn_status")},
    }


def api_hourly(store, cfg, hours=48, now=None):
    now = time.time() if now is None else now
    hours = max(1, min(int(hours), 24 * 31))
    end = hour_floor(now) + 3600
    start = end - hours * 3600
    rows = {h: {"hour": h, "meteors": 0, "long": 0, "observed_s": 0.0} for h in range(start, end, 3600)}
    for e in store.echoes(start, end):
        r = rows.get(hour_floor(e["ts"]))
        if r:
            r["meteors" if e["kind"] == "meteor" else "long"] += 1
    for h, s in store.coverage(start, end).items():
        if h in rows:
            rows[h]["observed_s"] = s
    return list(rows.values())


def _local_days(store, cfg, d0, d1):
    """{date: {'meteors', 'observed_s', 'hours': [24 counts], 'seen': [24 s]}} for local dates."""
    zone = _zone(cfg)
    t0 = dt.datetime.combine(d0, dt.time(), zone).timestamp()
    t1 = dt.datetime.combine(d1 + dt.timedelta(days=1), dt.time(), zone).timestamp()
    days = {}
    d = d0
    while d <= d1:
        days[d] = {"meteors": 0, "observed_s": 0.0, "hours": [0] * 24, "seen": [0.0] * 24}
        d += dt.timedelta(days=1)
    for e in store.echoes(t0, t1, "meteor"):
        lt = dt.datetime.fromtimestamp(e["ts"], zone)
        if lt.date() in days:
            days[lt.date()]["meteors"] += 1
            days[lt.date()]["hours"][lt.hour] += 1
    for hts, s in store.coverage(t0, t1).items():
        lt = dt.datetime.fromtimestamp(hts, zone)
        if lt.date() in days:
            days[lt.date()]["observed_s"] += s
            days[lt.date()]["seen"][lt.hour] += s
    return days


def api_daily(store, cfg, since=None, until=None, now=None):
    now = time.time() if now is None else now
    zone = _zone(cfg)
    today = dt.datetime.fromtimestamp(now, zone).date()
    first = store.first_ts()
    d1 = dt.date.fromisoformat(until) if until else today
    if since:
        d0 = dt.date.fromisoformat(since)
    else:
        d0 = dt.datetime.fromtimestamp(first, zone).date() if first else today
    d0 = max(d0, d1 - dt.timedelta(days=3660))
    days = _local_days(store, cfg, d0, d1)
    return [{"date": d.isoformat(), "meteors": v["meteors"], "observed_h": round(v["observed_s"] / 3600, 2)}
            for d, v in days.items()]


def api_month(store, cfg, month=None, now=None):
    """Colorgramme: rows = days, 24 local hours; None where the station was not watching."""
    now = time.time() if now is None else now
    zone = _zone(cfg)
    if not month:
        month = dt.datetime.fromtimestamp(now, zone).strftime("%Y-%m")
    y, m = (int(v) for v in month.split("-"))
    d0 = dt.date(y, m, 1)
    d1 = (d0.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
    days = _local_days(store, cfg, d0, d1)
    any_cov = bool(store.coverage(dt.datetime.combine(d0, dt.time(), zone).timestamp(),
                                  dt.datetime.combine(d1 + dt.timedelta(days=1), dt.time(), zone).timestamp()))
    grid = []
    for d, v in days.items():
        row = []
        for hh in range(24):
            c, s = v["hours"][hh], v["seen"][hh]
            row.append(c if c or s >= 1800 or not any_cov else None)
        grid.append(row)
    return {"month": month, "first_day": d0.isoformat(), "grid": grid}


def api_showers(store, cfg, since=None, now=None):
    """Meteor counts per likely shower since a date (default: last 30 days)."""
    now = time.time() if now is None else now
    zone = _zone(cfg)
    t0 = (dt.datetime.combine(dt.date.fromisoformat(since), dt.time(), zone).timestamp() if since
          else now - 30 * 86400)
    counts = {}
    for e in store.echoes(t0, now + 1, "meteor"):
        k = e["shower"] or "SPO"
        counts[k] = counts.get(k, 0) + 1
    return [{"code": k, "name": showers.NAMES.get(k, k), "meteors": n}
            for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]


def _iq_path(cfg, e):
    if not e.get("file"):
        return None
    root = Path(os.path.expanduser(cfg["watch"]["data_dir"])).resolve()
    p = (root / fmwatch.iq_name(e["file"])).resolve()
    return p if root in p.parents and p.exists() else None


def api_echoes(store, cfg, limit=50, before=None, now=None):
    limit = max(1, min(int(limit), 500))
    rows = store.echoes(t1=float(before) if before else None, limit=limit, newest_first=True)
    out = []
    for e in rows:
        out.append({"id": e["id"], "ts": e["ts"], "duration": e["duration"], "peak_db": e["peak_db"],
                    "offset_hz": e["offset_hz"], "kind": e["kind"], "shower": e["shower"],
                    "shower_name": showers.NAMES.get(e["shower"] or "", None), "shower_p": e["shower_p"],
                    "radiant_alt": e["radiant_alt"], "gmn": e["gmn"], "test": bool(e["test"]),
                    "audio": _iq_path(cfg, e) is not None})
    return out


def api_health(store, cfg, hours=24, now=None):
    now = time.time() if now is None else now
    hours = max(1, min(float(hours), 24 * 90))
    keys = ["ts", "cpu_temp", "throttled", "disk_free_gb", "load1", "clock_offset_ms", "rx_noise_db",
            "rx_running", "mem_free_mb"]
    return [{k: r.get(k) for k in keys} for r in store.health(now - hours * 3600)]


def echo_wav(store, cfg, echo_id):
    """WAV bytes of the FM station heard during one echo (None when the IQ is gone)."""
    e = store.echo(echo_id)
    p = _iq_path(cfg, e) if e else None
    if not p:
        return None
    z = np.load(p)
    a = z["iq"].astype(np.float32) / 127
    y, r = fmwatch.fm_audio(a[:, 0] + 1j * a[:, 1], float(z["iq_rate"]))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wv:
        wv.setnchannels(1)
        wv.setsampwidth(2)
        wv.setframerate(int(round(r)))
        wv.writeframes((y * 32767).astype("<i2").tobytes())
    return buf.getvalue()


# ===================================================================== web server
class Handler(BaseHTTPRequestHandler):
    store = None
    cfg = None
    server_version = "CMS"

    def log_message(self, fmt, *args):            # quiet: systemd journal only gets errors
        pass

    def _send(self, code, body, ctype, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj):
        self._send(200, json.dumps(obj, separators=(",", ":")).encode(), "application/json")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        s, c = self.store, self.cfg
        try:
            if url.path == "/api/status":
                return self._json(api_status(s, c))
            if url.path == "/api/hourly":
                return self._json(api_hourly(s, c, q.get("hours", 48)))
            if url.path == "/api/daily":
                return self._json(api_daily(s, c, q.get("since"), q.get("until")))
            if url.path == "/api/month":
                return self._json(api_month(s, c, q.get("month")))
            if url.path == "/api/showers":
                return self._json(api_showers(s, c, q.get("since")))
            if url.path == "/api/echoes":
                return self._json(api_echoes(s, c, q.get("limit", 50), q.get("before")))
            if url.path == "/api/health":
                return self._json(api_health(s, c, q.get("hours", 24)))
            if url.path.startswith("/api/audio/") and url.path.endswith(".wav"):
                wav = echo_wav(s, c, int(url.path[len("/api/audio/"):-4]))
                if wav is None:
                    return self._send(404, b"audio not available", "text/plain")
                return self._send(200, wav, "audio/wav", "public, max-age=86400")
        except (ValueError, TypeError):
            return self._send(400, b"bad request", "text/plain")
        name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        p = (WEB_DIR / name).resolve()
        if WEB_DIR.resolve() not in p.parents or not p.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self._send(200, p.read_bytes(), ctype, "public, max-age=300")


def serve(cfg, host=None, port=None):
    Handler.store = open_store(cfg)
    Handler.cfg = cfg
    host = host or cfg["cms"]["host"]
    port = int(port or cfg["cms"]["port"])
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"CMS dashboard on http://{host}:{port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# ===================================================================== daily report
def daily_report(store, cfg, now=None):
    """(title, message, priority) of the daily report covering the last 24 hours."""
    now = time.time() if now is None else now
    zone = _zone(cfg)
    t0 = now - 86400
    ev = store.echoes(t0, now, "meteor")
    n_long = store.count(t0, now, "long")
    seen = sum(store.coverage(t0, now).values())
    by_hour = [0] * 24
    by_shower = {}
    for e in ev:
        by_hour[dt.datetime.fromtimestamp(e["ts"], zone).hour] += 1
        k = e["shower"] or "SPO"
        by_shower[k] = by_shower.get(k, 0) + 1
    gmn_n = sum(1 for e in ev if e["gmn"])
    last = store.health(limit=1)
    probs = health.problems(last[-1] if last else None, now)
    day = dt.datetime.fromtimestamp(now, zone).date().isoformat()
    lines = [f"Meteors (last 24 h): {len(ev)}  (long echoes: {n_long})"]
    if ev:
        ph = max(range(24), key=lambda h: by_hour[h])
        lines.append(f"Peak hour: {ph:02d}h local ({by_hour[ph]} meteors)")
        lines.append("Likely source: " + ", ".join(
            f"{showers.NAMES.get(k, k)} {n}" for k, n in sorted(by_shower.items(), key=lambda kv: -kv[1])))
    if gmn_n:
        lines.append(f"Also seen by GMN cameras: {gmn_n}")
    lines.append(f"Observed: {seen / 3600:.1f} h of 24")
    act = [s for s in showers.active(now, cfg["station"]["latitude"], cfg["station"]["longitude"])
           if s["activity"] >= 0.3]
    if act:
        lines.append("Active showers: " + ", ".join(f"{s['name']} (peak {s['peak']})" for s in act[:3]))
    if probs:
        lines.append("Station: " + "; ".join(probs))
    else:
        h = last[-1]
        bits = ["OK"]
        if h.get("cpu_temp") is not None:
            bits.append(f"CPU {h['cpu_temp']:.0f} C")
        if h.get("disk_free_gb") is not None:
            bits.append(f"disk {h['disk_free_gb']:.0f} GB free")
        lines.append("Station: " + ", ".join(bits))
    if store.has_test_data():
        lines.append("NOTE: the database still holds TEST DATA.")
    return f"CMS daily report {day}", "\n".join(lines), (4 if probs else 3)


def send_ntfy(cfg, title, message, priority=3, opener=urllib.request.urlopen):
    n = cfg["ntfy"]
    if not n.get("topic"):
        raise SystemExit("set ntfy.topic in config.toml")
    url = n["server"].rstrip("/") + "/" + urllib.parse.quote(n["topic"])
    headers = {"Title": title.encode("ascii", "replace").decode(), "Tags": "comet",
               "Priority": str(priority), "Click": cfg["cms"]["public_url"]}
    if n.get("token"):
        headers["Authorization"] = "Bearer " + n["token"]
    req = urllib.request.Request(url, data=message.encode("utf-8"), headers=headers, method="POST")
    with opener(req, timeout=30) as r:
        return r.status


# ===================================================================== GMN cross-check
def crosscheck(store, cfg, text=None, now=None):
    """Fetch the GMN daily file (or use text) and mark matching echoes. Returns the number marked."""
    now = time.time() if now is None else now
    g = cfg["gmn"]
    try:
        trajs = gmn.parse(text if text is not None else gmn.fetch(g["url"]))
    except (OSError, ValueError) as exc:
        store.set_meta("gmn_last_check", str(now))
        store.set_meta("gmn_status", f"failed: {exc}")
        return 0
    lat, lon = gmn.reflection_point(cfg)
    if not trajs:
        n = 0
    else:
        t0, t1 = min(t["ts"] for t in trajs) - 10, max(t["ts"] for t in trajs) + 10
        echoes = [e for e in store.echoes(t0, t1, "meteor") if not e["gmn"]]
        pairs = gmn.match(echoes, trajs, lat, lon, float(g["radius_km"]), float(g["max_dt_s"]))
        for e, t in pairs:
            store.set_gmn(e["id"], t["id"])
        n = len(pairs)
    store.set_meta("gmn_last_check", str(now))
    store.set_meta("gmn_status", f"ok: {len(trajs)} trajectories, {n} matched")
    return n


# ===================================================================== demo data
def _demo_echo(store, cfg, ts, rng):
    st = cfg["station"]
    long_ = rng.random() < 0.03
    dur = round(rng.uniform(9, 30) if long_ else min(8.0, rng.expovariate(1 / 0.6) + 0.1), 2)
    code, p, alt = showers.associate(ts, st["latitude"], st["longitude"])
    return store.add_echo(ts=ts, duration=dur, peak_db=round(6 + rng.expovariate(1 / 5), 1),
                          offset_hz=round(rng.gauss(0, 3000)), kind="long" if long_ else "meteor",
                          mhz=cfg["watch"].get("mhz") or 0.0, file=None,
                          shower=None if long_ else code, shower_p=None if long_ else p,
                          radiant_alt=None if long_ else alt, test=1)


def _demo_rate(ts, cfg):
    """Simulated meteors per hour: peak near 06 h local, minimum near 18 h, plus active showers."""
    h = dt.datetime.fromtimestamp(ts, _zone(cfg)).hour
    base = 8 * (1 + 0.75 * math.cos(2 * math.pi * (h - 6) / 24))
    boost = sum(s["weight"] for s in showers.active(ts, cfg["station"]["latitude"],
                                                     cfg["station"]["longitude"])) * 0.15
    return base + boost


def demo(store, cfg, days=14, now=None, seed=1):
    """Fill the store with `days` of TEST DATA (echoes, coverage with a few gaps, health)."""
    now = time.time() if now is None else now
    rng = random.Random(seed)
    start = hour_floor(now) - days * 86400
    n = 0
    with store.batch():
        n = _demo_fill(store, cfg, start, now, rng)
    return n


def _demo_fill(store, cfg, start, now, rng):
    n = 0
    for hts in range(start, hour_floor(now), 3600):
        if (hts - start) % 86400 == 0:                             # one SD-card sync per simulated day
            store.db.commit()
        if rng.random() < 0.03:                                    # station off for this hour
            continue
        store.add_coverage(hts, 3600, test=1)
        k = np.random.default_rng(hts).poisson(_demo_rate(hts + 1800, cfg))
        for ts in sorted(hts + rng.random() * 3600 for _ in range(k)):
            _demo_echo(store, cfg, ts, rng)
            n += 1
        for m in range(0, 3600, 900):
            t = hts + m
            store.add_health(ts=t, test=1, cpu_temp=round(48 + 6 * math.sin(t / 9000) + rng.random(), 1),
                             throttled=0, disk_free_gb=round(20 - (t - start) / 86400 * 0.05, 2),
                             load1=round(0.4 + rng.random() * 0.3, 2), mem_free_mb=600,
                             clock_offset_ms=round(rng.gauss(0, 0.3), 3), uptime_s=t - start,
                             rx_running=1, rx_noise_db=round(-62 + rng.gauss(0, 0.4), 2), rx_resyncs=0)
    store.add_health(ts=now, test=1, cpu_temp=50.0, throttled=0, disk_free_gb=18.0, load1=0.5,  # "online" now
                     mem_free_mb=600, clock_offset_ms=0.1, uptime_s=now - start, rx_running=1,
                     rx_noise_db=-62.0, rx_resyncs=0)
    return n


def demo_live(store, cfg, seed=None):
    rng = random.Random(seed)
    print("adding simulated echoes (TEST DATA); Ctrl+C stops", flush=True)
    hour, next_h = None, 0
    try:
        while True:
            now = time.time()
            if rng.random() < _demo_rate(now, cfg) / 3600 * 5:
                _demo_echo(store, cfg, now, rng)
            h = hour_floor(now)
            if h != hour:
                store.add_coverage(h, 0, test=1)
                hour = h
            store.add_coverage(h, 5, test=1)
            if now >= next_h:
                store.add_health(ts=now, test=1, **health.sample(cfg["watch"]["data_dir"]),
                                 rx_running=1, rx_noise_db=-62.0, rx_resyncs=0)
                next_h = now + 60
            time.sleep(5)
    except KeyboardInterrupt:
        return 0


# ===================================================================== CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="config.toml (default: the one in the repository)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("web", help="dashboard and JSON API")
    w.add_argument("--host")
    w.add_argument("--port", type=int)
    n = sub.add_parser("notify", help="send the daily report to ntfy")
    n.add_argument("--dry-run", action="store_true", help="print it, do not send")
    sub.add_parser("crosscheck", help="mark echoes also seen by GMN cameras")
    sub.add_parser("cleanup", help="delete old health rows and spectrogram/IQ files")
    d = sub.add_parser("demo", help="add TEST DATA")
    d.add_argument("--days", type=int, default=14)
    d.add_argument("--live", action="store_true", help="keep adding simulated echoes in real time")
    sub.add_parser("purge-test", help="delete all TEST DATA")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.cmd == "web":
        return serve(cfg, args.host, args.port)
    store = open_store(cfg)
    if args.cmd == "notify":
        title, msg, prio = daily_report(store, cfg)
        print(title + "\n" + msg)
        if not args.dry_run:
            print("ntfy:", send_ntfy(cfg, title, msg, prio))
    elif args.cmd == "crosscheck":
        n = crosscheck(store, cfg)
        print(store.get_meta("gmn_status"), f"({n} new)")
    elif args.cmd == "cleanup":
        c = cfg["cms"]
        print(store.cleanup(cfg["watch"]["data_dir"], float(c["media_days"]), float(c["health_days"])))
    elif args.cmd == "demo":
        if args.days:
            print(f"{demo(store, cfg, args.days)} simulated echoes added (TEST DATA)")
        if args.live:
            return demo_live(store, cfg)
    elif args.cmd == "purge-test":
        print(f"{store.purge_test()} TEST DATA rows deleted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
