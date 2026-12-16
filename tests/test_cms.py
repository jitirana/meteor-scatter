"""CMS: store, showers, health, GMN cross-check, dashboard API, daily report and web server."""
import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from meteorscatter import cms, gmn, health, showers
from meteorscatter.store import Store

LAT, LON = -6.60, -39.06
UTC = dt.timezone.utc


def ts(*a):
    return dt.datetime(*a, tzinfo=UTC).timestamp()


@pytest.fixture
def cfg(tmp_path):
    c = cms.load_config(tmp_path / "missing.toml")
    c["watch"]["data_dir"] = str(tmp_path / "data")
    c["watch"]["mhz"] = 90.5
    c["ntfy"]["topic"] = "cms-test"
    return c


@pytest.fixture
def store(cfg):
    s = cms.open_store(cfg)
    yield s
    s.close()


def echo(store, t, kind="meteor", test=0, **kw):
    e = dict(ts=t, duration=0.8 if kind == "meteor" else 20.0, peak_db=9.0, offset_hz=0.0, kind=kind,
             mhz=90.5, file=None, shower="SPO", shower_p=1.0, radiant_alt=None, test=test)
    e.update(kw)
    return store.add_echo(**e)


# ----------------------------------------------------------------- store
def test_store_counts_coverage_and_purge(store):
    t = ts(2026, 12, 10, 3, 20)
    echo(store, t)
    echo(store, t + 60, kind="long")
    echo(store, t + 120, test=1)
    store.add_coverage(ts(2026, 12, 10, 3), 3000)
    store.add_coverage(ts(2026, 12, 10, 3), 3000)            # capped at one hour
    assert store.count(t - 1, t + 999) == 2
    assert store.count(t - 1, t + 999, "long") == 1
    assert store.coverage(t - 7200, t + 7200) == {ts(2026, 12, 10, 3): 3600}
    assert store.has_test_data()
    assert store.purge_test() == 1
    assert not store.has_test_data()
    assert store.first_ts() == ts(2026, 12, 10, 3)


def test_store_cleanup_keeps_history(store, tmp_path):
    now = ts(2026, 12, 16)
    echo(store, now - 200 * 86400)
    store.add_health(ts=now - 100 * 86400, cpu_temp=50.0)
    store.add_health(ts=now - 86400, cpu_temp=50.0)
    d = tmp_path / "data" / "20260101"
    d.mkdir(parents=True)
    old, new = d / "a_iq.npz", d / "b.png"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    import os
    os.utime(old, (now - 40 * 86400,) * 2)
    os.utime(new, (now - 5 * 86400,) * 2)
    r = store.cleanup(tmp_path / "data", media_days=30, health_days=90, now=now)
    assert r == {"health_rows": 1, "files": 1}
    assert not old.exists() and new.exists()
    assert store.count(0, now) == 1                          # echo rows are never deleted


# ----------------------------------------------------------------- showers
def test_geminid_radiant_transit_altitude_from_cedro():
    day = ts(2026, 12, 14)
    best = max(showers.radiant_alt(112, 33, day + m * 60, LAT, LON) for m in range(1440))
    assert best == pytest.approx(90 - (33 - LAT), abs=0.5)    # ~50 deg at transit


def test_activity_window_and_year_wrap():
    gem = next(s for s in showers.SHOWERS if s[0] == "GEM")
    qua = next(s for s in showers.SHOWERS if s[0] == "QUA")
    assert showers.activity(gem, dt.datetime(2026, 12, 14, 12, tzinfo=UTC)) == pytest.approx(1.0)
    assert showers.activity(gem, dt.datetime(2026, 7, 1, 12, tzinfo=UTC)) == 0
    assert showers.activity(qua, dt.datetime(2026, 12, 31, 12, tzinfo=UTC)) > 0   # QUA starts in December
    assert showers.activity(qua, dt.datetime(2027, 1, 3, 12, tzinfo=UTC)) == pytest.approx(1.0)


def test_associate_returns_known_code():
    code, p, alt = showers.associate(ts(2026, 12, 14, 7), LAT, LON)    # 04 h local, GEM up
    assert code in showers.NAMES and 0 < p <= 1
    code, p, alt = showers.associate(ts(2026, 7, 1, 7), LAT, LON)
    assert code == "SPO"


# ----------------------------------------------------------------- health
def test_clock_offset_parse():
    assert health.clock_offset_ms("System time     : 0.000012345 seconds slow of NTP time") == pytest.approx(-0.012, abs=1e-3)
    assert health.clock_offset_ms("System time : 0.25 seconds fast of NTP time") == 250
    assert health.clock_offset_ms("garbage") is None


def test_health_problems():
    now = 1000.0
    assert health.problems(None, now) == ["no data from the station"]
    assert health.problems({"ts": now - 2000}, now) == ["no data from the station"]
    ok = {"ts": now, "throttled": 0, "cpu_temp": 50, "disk_free_gb": 10, "clock_offset_ms": 1, "rx_running": 1}
    assert health.problems(ok, now) == []
    bad = dict(ok, throttled=0x10005, cpu_temp=80, disk_free_gb=0.5, clock_offset_ms=500, rx_running=0)
    p = health.problems(bad, now)
    assert "under-voltage now" in p and "CPU throttled" in p and "receiver stopped" in p
    assert any(x.startswith("CPU hot") for x in p) and any(x.startswith("clock off") for x in p)


# ----------------------------------------------------------------- GMN
GMN_SAMPLE = """\
# Unique trajectory; Beginning      ; Beginning       ;  IAU ;  IAU ; LatBeg ; LonBeg ; HtBeg
#  (identifier)    ; Julian date    ; UTC Time        ;  (No);(code);  +N    ;  +E    ;  (km)
#------------------;----------------;-----------------;------;------;--------;--------;------
20261214031005_abc ; 2461388.6319   ; 2026-12-14 03:10:05.120 ;   4 ;  GEM ; -10.100 ; -38.500 ; 101.2
20261214050000_def ; 2461388.7083   ; 2026-12-14 05:00:00.000 ;   0 ;  ... ;  45.000 ;   7.000 ;  95.0
bad line
"""


def test_gmn_parse_and_match():
    trajs = gmn.parse(GMN_SAMPLE)
    assert [t["id"] for t in trajs] == ["20261214031005_abc", "20261214050000_def"]
    assert trajs[0]["shower"] == "GEM" and trajs[0]["lat"] == -10.1 and trajs[0]["ht"] == 101.2
    t = trajs[0]["ts"]
    echoes = [{"id": 1, "ts": t + 1.5}, {"id": 2, "ts": t + 30}, {"id": 3, "ts": trajs[1]["ts"]}]
    pairs = gmn.match(echoes, trajs, LAT, LON, radius_km=800, max_dt_s=3)
    assert [(e["id"], tr["id"]) for e, tr in pairs] == [(1, "20261214031005_abc")]   # #3 is in Europe
    with pytest.raises(ValueError):
        gmn.parse("# a; b\n1;2\n")


def test_crosscheck_marks_echoes(store, cfg):
    t = gmn.parse(GMN_SAMPLE)[0]["ts"]
    a = echo(store, t + 1)
    b = echo(store, t + 100)
    assert cms.crosscheck(store, cfg, text=GMN_SAMPLE) == 1
    assert store.echo(a)["gmn"] == "20261214031005_abc" and not store.echo(b)["gmn"]
    assert store.get_meta("gmn_status").startswith("ok: 2 trajectories, 1 matched")
    cms.crosscheck(store, cfg, text="no header")
    assert store.get_meta("gmn_status").startswith("failed")


# ----------------------------------------------------------------- API and report
def test_api_status_hourly_month(store, cfg):
    now = ts(2026, 12, 16, 12, 30)
    store.add_coverage(ts(2026, 12, 16, 11), 3600)
    echo(store, now - 600)
    echo(store, now - 900, kind="long")
    store.add_health(ts=now - 60, cpu_temp=50.0, throttled=0, rx_running=1)
    s = cms.api_status(store, cfg, now)
    assert s["online"] and s["counts"]["last_hour"] == 1 and s["counts"]["long_24h"] == 1
    assert s["station"]["place"] == "Cedro, Ceará, Brazil" and s["station"]["locator"] == "HI03"
    assert "latitude" not in json.dumps(s) and "-6.6" not in json.dumps(s)   # no exact position
    h = cms.api_hourly(store, cfg, 24, now)
    assert len(h) == 24 and sum(r["meteors"] for r in h) == 1 and h[-2]["observed_s"] == 3600
    m = cms.api_month(store, cfg, "2026-12", now)
    assert len(m["grid"]) == 31 and len(m["grid"][0]) == 24
    assert m["grid"][15][9] == 1          # 09:20 local on the 16th
    assert m["grid"][0][0] is None        # never observed


def test_api_echoes_and_showers(store, cfg):
    now = ts(2026, 12, 14, 8)
    echo(store, now - 100, shower="GEM", shower_p=0.6)
    echo(store, now - 50)
    e = cms.api_echoes(store, cfg, 10, now=now)
    assert [x["shower"] for x in e] == ["SPO", "GEM"] and e[1]["shower_name"] == "Geminids"
    assert e[0]["audio"] is False
    sh = cms.api_showers(store, cfg, "2026-12-01", now)
    assert {r["code"]: r["meteors"] for r in sh} == {"GEM": 1, "SPO": 1}


def test_daily_report_and_ntfy(store, cfg):
    now = ts(2026, 12, 16, 11, 30)
    store.add_coverage(ts(2026, 12, 16, 8), 3600)
    for k in range(5):
        echo(store, ts(2026, 12, 16, 8, 10 + k), shower="GEM" if k < 3 else "SPO")
    store.add_health(ts=now - 30, cpu_temp=50.0, throttled=0, rx_running=1)
    title, msg, prio = cms.daily_report(store, cfg, now)
    assert title == "CMS daily report 2026-12-16" and prio == 3
    assert "Meteors (last 24 h): 5" in msg and "Geminids 3" in msg
    sent = {}

    class Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req, timeout):
        sent.update(url=req.full_url, headers=dict(req.header_items()), body=req.data)
        return Resp()

    assert cms.send_ntfy(cfg, "CMS daily report – Ceará", msg, prio, opener) == 200
    assert sent["url"] == "https://ntfy.sh/cms-test"
    assert sent["headers"]["Title"] == "CMS daily report ? Cear?"    # HTTP headers are ASCII
    assert sent["headers"]["Click"] == "https://cms.jitirana.it.eu.org/"
    assert sent["body"].decode() == msg


def test_demo_and_purge(store, cfg):
    now = ts(2026, 12, 16, 12)
    n = cms.demo(store, cfg, days=2, now=now)
    assert n > 50 and store.has_test_data()
    assert cms.api_status(store, cfg, now)["online"]
    store.purge_test()
    assert store.count(0, now + 1) == 0 and store.first_ts() is None


# ----------------------------------------------------------------- web server
def test_web_server(store, cfg):
    echo(store, time.time() - 30)
    cms.Handler.store, cms.Handler.cfg = store, cfg
    srv = ThreadingHTTPServer(("127.0.0.1", 0), cms.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/") as r:
            assert r.status == 200 and b"Ceara" in r.read().replace("á".encode(), b"a")
        with urllib.request.urlopen(base + "/api/status") as r:
            assert json.load(r)["counts"]["total"] == 1
        with urllib.request.urlopen(base + "/static/cms-icon.svg") as r:
            assert r.headers["Content-Type"].startswith("image/svg+xml")
        for bad in ("/../cms.py", "/%2e%2e/cms.py", "/api/audio/1.wav", "/api/hourly?hours=x"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + bad)
            assert e.value.code in (400, 404)
        req = urllib.request.Request(base + "/api/status", data=b"x", method="POST")
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        assert e.value.code == 501
    finally:
        srv.shutdown()
        srv.server_close()


def test_batch_commits_once(store, cfg):
    other = Store(store.path)                     # a second connection only sees committed rows
    with store.batch():
        echo(store, 1000.0)
        echo(store, 2000.0)
        assert other.count(0, 3000) == 0
    assert other.count(0, 3000) == 2
    other.close()
