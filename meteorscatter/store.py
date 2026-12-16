"""Local SQLite store of the CMS station: echoes, observed hours and receiver health.

Only what the detector identified is kept (one small row per echo) plus the minutes observed per
hour and a health sample every few minutes. Echo rows are kept forever (they are the history);
health rows and the bulky spectrogram/IQ files are removed by `cleanup()` (monthly timer).
"""
import contextlib
import datetime as dt
import os
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS echoes (
    id INTEGER PRIMARY KEY,
    ts REAL NOT NULL,              -- UTC epoch seconds of the echo start
    duration REAL NOT NULL,        -- s
    peak_db REAL NOT NULL,         -- dB above the baseline
    offset_hz REAL,
    kind TEXT NOT NULL,            -- 'meteor' or 'long'
    mhz REAL,
    file TEXT,                     -- spectrogram .npz relative to data_dir (may be cleaned up)
    shower TEXT,                   -- IAU code of the likely shower, 'SPO' = sporadic
    shower_p REAL,                 -- rough probability of that association
    radiant_alt REAL,              -- radiant altitude (deg) of that shower at the echo time
    gmn TEXT,                      -- GMN trajectory id seen at the same time, if any
    test INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS echoes_ts ON echoes(ts);
CREATE TABLE IF NOT EXISTS coverage (
    hour INTEGER PRIMARY KEY,      -- UTC epoch of the hour start
    seconds REAL NOT NULL,
    test INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS health (
    ts REAL PRIMARY KEY,
    cpu_temp REAL, throttled INTEGER, disk_free_gb REAL, load1 REAL, mem_free_mb REAL,
    clock_offset_ms REAL, uptime_s REAL,
    rx_running INTEGER, rx_noise_db REAL, rx_resyncs INTEGER, rx_last_echo REAL,
    test INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

HEALTH_FIELDS = ["cpu_temp", "throttled", "disk_free_gb", "load1", "mem_free_mb", "clock_offset_ms",
                 "uptime_s", "rx_running", "rx_noise_db", "rx_resyncs", "rx_last_echo"]
ECHO_FIELDS = ["ts", "duration", "peak_db", "offset_hz", "kind", "mhz", "file", "shower", "shower_p",
               "radiant_alt", "gmn", "test"]


def db_path(cfg):
    """cms.db, or cms.sqlite inside watch.data_dir."""
    p = cfg.get("cms", {}).get("db") or str(Path(cfg["watch"]["data_dir"]) / "cms.sqlite")
    return Path(os.path.expanduser(p))


class Store:
    def __init__(self, path):
        self.path = Path(os.path.expanduser(str(path)))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")      # web reads while fmwatch writes
        self.db.executescript(SCHEMA)
        self.db.commit()
        self._batch = 0

    def _commit(self):
        if not self._batch:
            self.db.commit()

    @contextlib.contextmanager
    def batch(self):
        """Group many writes in one transaction (one SD-card sync instead of one per row)."""
        self._batch += 1
        try:
            yield self
        finally:
            self._batch -= 1
            if not self._batch:
                self.db.commit()

    def close(self):
        self.db.close()

    # ------------------------------------------------------------------ writes
    def add_echo(self, **e):
        e.setdefault("test", 0)
        cols = [k for k in ECHO_FIELDS if k in e]
        cur = self.db.execute(f"INSERT INTO echoes ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                              [e[k] for k in cols])
        self._commit()
        if not self.get_meta("first_ts") or float(self.get_meta("first_ts")) > e["ts"]:
            self.set_meta("first_ts", str(e["ts"]))
        return cur.lastrowid

    def add_coverage(self, hour_ts, seconds, test=0):
        """Seconds observed in the UTC hour starting at hour_ts (adds up if logged twice)."""
        self.db.execute("INSERT INTO coverage (hour, seconds, test) VALUES (?, ?, ?) "
                        "ON CONFLICT(hour) DO UPDATE SET seconds = MIN(3600, seconds + excluded.seconds)",
                        (int(hour_ts), float(seconds), test))
        self._commit()
        if not self.get_meta("first_ts") or float(self.get_meta("first_ts")) > hour_ts:
            self.set_meta("first_ts", str(int(hour_ts)))

    def add_health(self, ts=None, test=0, **h):
        ts = time.time() if ts is None else ts
        cols = ["ts", "test"] + [k for k in HEALTH_FIELDS if k in h]
        vals = [ts, test] + [h[k] for k in HEALTH_FIELDS if k in h]
        self.db.execute(f"INSERT OR REPLACE INTO health ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        vals)
        self._commit()

    def set_meta(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, str(value)))
        self._commit()

    def get_meta(self, key, default=None):
        r = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return r[0] if r else default

    def set_gmn(self, echo_id, traj_id):
        self.db.execute("UPDATE echoes SET gmn = ? WHERE id = ?", (traj_id, echo_id))
        self._commit()

    # ------------------------------------------------------------------- reads
    def echoes(self, t0=None, t1=None, kind=None, limit=None, newest_first=False):
        q, args = "SELECT * FROM echoes WHERE 1=1", []
        if t0 is not None:
            q += " AND ts >= ?"
            args.append(t0)
        if t1 is not None:
            q += " AND ts < ?"
            args.append(t1)
        if kind:
            q += " AND kind = ?"
            args.append(kind)
        q += " ORDER BY ts DESC" if newest_first else " ORDER BY ts"
        if limit:
            q += " LIMIT ?"
            args.append(int(limit))
        return [dict(r) for r in self.db.execute(q, args)]

    def echo(self, echo_id):
        r = self.db.execute("SELECT * FROM echoes WHERE id = ?", (int(echo_id),)).fetchone()
        return dict(r) if r else None

    def count(self, t0, t1, kind="meteor"):
        return self.db.execute("SELECT COUNT(*) FROM echoes WHERE ts >= ? AND ts < ? AND kind = ?",
                               (t0, t1, kind)).fetchone()[0]

    def coverage(self, t0, t1):
        """{hour epoch: seconds observed} for hours in [t0, t1)."""
        rows = self.db.execute("SELECT hour, seconds FROM coverage WHERE hour >= ? AND hour < ?",
                               (int(t0) - 3599, t1))
        return {r[0]: r[1] for r in rows}

    def health(self, t0=None, limit=None):
        q, args = "SELECT * FROM health", []
        if t0 is not None:
            q += " WHERE ts >= ?"
            args.append(t0)
        q += " ORDER BY ts DESC"
        if limit:
            q += " LIMIT ?"
            args.append(int(limit))
        return [dict(r) for r in self.db.execute(q, args)][::-1]

    def first_ts(self):
        v = self.get_meta("first_ts")
        return float(v) if v else None

    def has_test_data(self):
        return any(self.db.execute(f"SELECT 1 FROM {t} WHERE test = 1 LIMIT 1").fetchone()
                   for t in ("echoes", "coverage", "health"))

    # ------------------------------------------------------------- maintenance
    def purge_test(self):
        n = 0
        for t in ("echoes", "coverage", "health"):
            n += self.db.execute(f"DELETE FROM {t} WHERE test = 1").rowcount
        self.db.execute("DELETE FROM meta WHERE key = 'first_ts'")
        firsts = [r[0] for r in self.db.execute("SELECT MIN(ts) FROM echoes UNION ALL "
                                                "SELECT MIN(hour) FROM coverage") if r[0] is not None]
        if firsts:
            self.db.execute("INSERT INTO meta (key, value) VALUES ('first_ts', ?)", (str(min(firsts)),))
        self._commit()
        return n

    def cleanup(self, data_dir, media_days=30, health_days=90, now=None):
        """Delete health rows older than health_days and spectrogram/IQ/WAV files older than
        media_days. Echo rows and coverage stay (they are the history). Returns counts."""
        now = time.time() if now is None else now
        h = self.db.execute("DELETE FROM health WHERE ts < ?", (now - health_days * 86400,)).rowcount
        self._commit()
        files = 0
        root = Path(os.path.expanduser(str(data_dir)))
        if media_days > 0 and root.exists():
            limit = now - media_days * 86400
            for pat in ("*/*.npz", "*/*.wav", "*/*.png"):
                for p in root.glob(pat):
                    if p.stat().st_mtime < limit:
                        p.unlink()
                        files += 1
            for d in root.iterdir():
                if d.is_dir() and d.name.isdigit() and not any(d.iterdir()):
                    d.rmdir()
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return {"health_rows": h, "files": files}


def hour_floor(ts):
    return int(ts // 3600 * 3600)


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc)
