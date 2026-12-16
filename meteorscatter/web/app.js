/* CMS dashboard: plain JavaScript, no external libraries. All data from the station's /api. */
"use strict";
const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
let TZ = "America/Fortaleza";
let monthShown = null;
let audio = null;
let NOW = Date.now() / 1000;

async function get(path) {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(path + " " + r.status);
  return r.json();
}

function fmt(ts, opts) {
  return new Intl.DateTimeFormat("en-GB", Object.assign({ timeZone: TZ }, opts)).format(new Date(ts * 1000));
}
const fmtTime = (ts) => fmt(ts, { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
const fmtDate = (ts) => fmt(ts, { day: "2-digit", month: "short", year: "numeric" });
const fmtUTC = (ts) => new Date(ts * 1000).toISOString().slice(11, 19);
const localDay = (ts) => fmt(ts, { year: "numeric", month: "2-digit", day: "2-digit" }).split("/").reverse().join("-");
function ago(s) {
  if (s < 90) return Math.round(s) + " s ago";
  if (s < 5400) return Math.round(s / 60) + " min ago";
  if (s < 172800) return Math.round(s / 3600) + " h ago";
  return Math.round(s / 86400) + " days ago";
}
function el(tag, attrs, text) {
  const e = tag.startsWith("svg:") ? document.createElementNS(NS, tag.slice(4)) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

/* ---------------------------------------------------------------- bar chart (SVG) */
function barChart(box, items, opt) {
  // items: [{label, value (null = no data), tip}]
  const W = Math.max(320, box.clientWidth || 1000), H = opt.height || 220, L = 36, B = 26, T = 10;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opt.aria || "chart" });
  const vals = items.map((d) => d.value).filter((v) => v !== null);
  const max = Math.max(1, ...vals);
  const step = niceStep(max);
  const top = Math.ceil(max / step) * step;
  const n = items.length, bw = (W - L - 4) / n;
  for (let v = 0; v <= top; v += step) {
    const y = T + (H - T - B) * (1 - v / top);
    svg.append(el("svg:line", { x1: L, x2: W, y1: y, y2: y, stroke: "#1d2750" }));
    svg.append(el("svg:text", { x: L - 6, y: y + 4, "text-anchor": "end" }, String(v)));
  }
  items.forEach((d, i) => {
    const x = L + i * bw;
    if (d.value === null) {
      svg.append(el("svg:rect", { x: x + 0.5, y: T, width: Math.max(1, bw - 1), height: H - T - B, fill: "#1b2348" }));
    } else if (d.value > 0) {
      const h = (H - T - B) * d.value / top;
      const r = el("svg:rect", { x: x + bw * 0.12, y: H - B - h, width: Math.max(1, bw * 0.76), height: h,
        fill: d.color || "#7fd3ff", rx: 1.5 });
      r.append(el("svg:title", {}, d.tip || `${d.label}: ${d.value}`));
      svg.append(r);
    }
    if (d.tick) svg.append(el("svg:text", { x: x + bw / 2, y: H - 8, "text-anchor": "middle" }, d.tick));
  });
  box.replaceChildren(svg);
}
function niceStep(max) {
  const raw = max / 4, p = Math.pow(10, Math.floor(Math.log10(raw)));
  return [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw) || p * 10;
}
function lineChart(box, pts, opt) {
  const W = Math.max(300, box.clientWidth || 1000), H = 130, L = 40, B = 20, T = 8;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}`, "font-size": 11 });
  const ys = pts.map((p) => p[1]).filter((v) => v !== null && v !== undefined);
  if (pts.length < 2 || !ys.length) { box.replaceChildren(el("p", { class: "note" }, "no data yet")); return; }
  let lo = Math.min(...ys), hi = Math.max(...ys);
  if (hi - lo < (opt.minSpan || 1)) { const m = (hi + lo) / 2; lo = m - (opt.minSpan || 1) / 2; hi = m + (opt.minSpan || 1) / 2; }
  const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
  const X = (t) => L + (W - L - 4) * (t - t0) / Math.max(1, t1 - t0);
  const Y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  [lo, (lo + hi) / 2, hi].forEach((v) => {
    svg.append(el("svg:line", { x1: L, x2: W, y1: Y(v), y2: Y(v), stroke: "#1d2750" }));
    svg.append(el("svg:text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end" }, v.toFixed(opt.dec || 0)));
  });
  let d = "";
  pts.forEach(([t, v], i) => { if (v !== null && v !== undefined) d += (d && pts[i - 1] && pts[i - 1][1] !== null ? "L" : "M") + X(t).toFixed(1) + " " + Y(v).toFixed(1); });
  svg.append(el("svg:path", { d, fill: "none", stroke: opt.color || "#7fd3ff", "stroke-width": 2 }));
  svg.append(el("svg:text", { x: L, y: H - 4 }, fmtTime(t0).slice(0, 5)));
  svg.append(el("svg:text", { x: W - 4, y: H - 4, "text-anchor": "end" }, fmtTime(t1).slice(0, 5)));
  box.replaceChildren(svg);
}

/* ---------------------------------------------------------------- sections */
async function loadStatus() {
  const s = await get("api/status");
  TZ = s.station.timezone;
  $("test-banner").hidden = !s.test_data;
  const pill = $("status-pill");
  pill.textContent = s.online ? "● Online" : "● Offline";
  NOW = s.now;
  pill.className = "pill " + (s.online ? "ok" : "bad");
  $("k-hour").textContent = s.counts.last_hour;
  $("k-24h").textContent = s.counts.last_24h;
  $("k-long").textContent = s.counts.long_24h + " long echoes (not meteors)";
  $("k-today").textContent = s.counts.today;
  $("k-tz").textContent = "since local midnight (UTC−3)";
  $("k-total").textContent = s.counts.total.toLocaleString("en");
  $("k-since").textContent = s.since ? "since " + fmtDate(s.since) : "no data yet";
  $("k-last").textContent = s.last_echo ? ago(s.now - s.last_echo) : "–";
  $("k-freq").textContent = s.station.mhz ? `FM ${s.station.mhz.toFixed(1)} MHz` : "channel not chosen yet";
  $("f-place").textContent = s.station.place;
  $("f-loc").textContent = "locator " + s.station.locator;
  $("f-upd").textContent = fmtTime(s.now);
  const tb = $("showers-now").tBodies[0];
  tb.replaceChildren();
  if (!s.showers_now.length) tb.append(rowOf(["No major shower active: sporadic meteors only", "", "", ""]));
  s.showers_now.forEach((x) => tb.append(rowOf([`${x.name} (${x.code})`,
    x.radiant_alt > 0 ? `${x.radiant_alt.toFixed(0)}° above horizon` : `below horizon (${x.radiant_alt.toFixed(0)}°)`,
    `${Math.round(x.activity * 100)}% of peak`, x.peak.split("-").reverse().join("/")])));
  healthTiles(s);
  const g = s.gmn || {};
  $("gmn-note").textContent = g.last_check ? `GMN cross-check ${ago(s.now - Number(g.last_check))}: ${g.status}` : "GMN cross-check: not run yet (daily).";
  if (!$("hist-since").value && s.since) $("hist-since").value = localDay(s.since);
  if (!$("src-since").value) $("src-since").value = localDay(s.now - 30 * 86400);
  return s;
}
function rowOf(cells, cls) {
  const tr = el("tr", cls ? { class: cls } : {});
  cells.forEach((c) => { const td = el("td"); if (c instanceof Node) td.append(c); else td.textContent = c; tr.append(td); });
  return tr;
}
function healthTiles(s) {
  const h = s.health || {}, box = $("health-tiles");
  const t = h.throttled;
  const tiles = [
    ["Status", s.online ? "online" : "offline", s.online ? (s.problems.length ? "warn" : "ok") : "bad"],
    ["Receiver", h.rx_running === 1 ? "running" : (h.rx_running === 0 ? "stopped" : "–"), h.rx_running === 1 ? "ok" : "bad"],
    ["Last data", h.ts ? ago(s.now - h.ts) : "–", h.ts && s.now - h.ts < 900 ? "ok" : "bad"],
    ["CPU temperature", h.cpu_temp != null ? h.cpu_temp.toFixed(1) + " °C" : "–", h.cpu_temp >= 75 ? "bad" : h.cpu_temp >= 65 ? "warn" : "ok"],
    ["Power supply", t == null ? "–" : (t & 1 ? "under-voltage!" : (t & 0x10000 ? "dipped since boot" : "OK")), t == null ? "" : (t & 1 ? "bad" : (t & 0x10000 ? "warn" : "ok"))],
    ["Disk free", h.disk_free_gb != null ? h.disk_free_gb.toFixed(1) + " GB" : "–", h.disk_free_gb < 1 ? "bad" : h.disk_free_gb < 3 ? "warn" : "ok"],
    ["Clock (NTP)", h.clock_offset_ms != null ? (h.clock_offset_ms >= 0 ? "+" : "") + h.clock_offset_ms.toFixed(1) + " ms" : "–", Math.abs(h.clock_offset_ms) > 100 ? "bad" : Math.abs(h.clock_offset_ms) > 20 ? "warn" : "ok"],
    ["Uptime", h.uptime_s != null ? (h.uptime_s / 86400).toFixed(1) + " days" : "–", "ok"],
  ];
  box.replaceChildren(...tiles.map(([l, v, c]) => {
    const d = el("div", { class: "htile " + (c || "") });
    d.append(el("div", { class: "label" }, l), el("div", { class: "value" }, v));
    return d;
  }));
}
async function loadHourly() {
  const hours = $("hours-sel").value;
  const rows = await get("api/hourly?hours=" + hours);
  const narrow = $("hourly-chart").clientWidth < 600;
  const every = hours > 48 ? 24 : (hours > 24 ? (narrow ? 12 : 6) : (narrow ? 6 : 3));
  barChart($("hourly-chart"), rows.map((r) => {
    const hh = Number(fmt(r.hour, { hour: "2-digit", hour12: false })) % 24;
    const lab = fmt(r.hour, { day: "2-digit", month: "short" }) + " " + String(hh).padStart(2, "0") + "h";
    return { value: r.observed_s < 1 && !r.meteors ? null : r.meteors, label: lab,
      tip: `${lab}: ${r.meteors} meteors, ${r.long} long echoes, observed ${Math.round(r.observed_s / 60)} min`,
      tick: hh % every === 0 ? (hh === 0 || every === 24 ? fmt(r.hour, { day: "2-digit", month: "short" }) : String(hh).padStart(2, "0") + "h") : "" };
  }), { aria: "meteor echoes per hour" });
}
async function loadEchoes() {
  const rows = await get("api/echoes?limit=60");
  const tb = $("echoes").tBodies[0];
  tb.replaceChildren();
  if (!rows.length) { tb.append(rowOf(["No echoes recorded yet", "", "", "", "", "", "", ""])); return; }
  rows.forEach((e) => {
    const src = e.kind === "meteor" ? `${e.shower_name || "–"}${e.shower && e.shower !== "SPO" && e.shower_p ? ` (${Math.round(e.shower_p * 100)}%)` : ""}` : "–";
    let listen = "";
    if (e.audio) {
      listen = el("button", { class: "play", title: "play the FM station heard in this echo" }, "▶");
      listen.onclick = () => { if (audio) audio.pause(); audio = new Audio(`api/audio/${e.id}.wav`); audio.play(); };
    }
    tb.append(rowOf([fmt(e.ts, { day: "2-digit", month: "short" }) + " " + fmtTime(e.ts), fmtUTC(e.ts),
      el("span", { class: "tag " + e.kind }, e.kind), e.duration.toFixed(2) + " s", e.peak_db.toFixed(1) + " dB",
      src, e.gmn ? "✓" : "", listen], e.test ? "test" : ""));
  });
}
async function loadHealthCharts() {
  const rows = await get("api/health?hours=24");
  lineChart($("h-temp"), rows.map((r) => [r.ts, r.cpu_temp]), { color: "#f2a33a", minSpan: 5 });
  lineChart($("h-noise"), rows.map((r) => [r.ts, r.rx_noise_db]), { color: "#7fd3ff", minSpan: 2, dec: 1 });
}
async function loadDaily() {
  const q = new URLSearchParams();
  if ($("hist-since").value) q.set("since", $("hist-since").value);
  if ($("hist-until").value) q.set("until", $("hist-until").value);
  const rows = await get("api/daily?" + q);
  const every = Math.max(1, Math.ceil(rows.length / Math.max(4, Math.floor($("daily-chart").clientWidth / 70))));
  barChart($("daily-chart"), rows.map((r, i) => ({ value: r.observed_h < 0.5 && !r.meteors ? null : r.meteors,
    tip: `${r.date}: ${r.meteors} meteors in ${r.observed_h} h observed`,
    tick: i % every === 0 ? r.date.slice(8) + "/" + r.date.slice(5, 7) : "" })), { aria: "meteors per day" });
  const tot = rows.reduce((a, r) => a + r.meteors, 0), hrs = rows.reduce((a, r) => a + r.observed_h, 0);
  $("daily-note").textContent = rows.length ? `${tot.toLocaleString("en")} meteor echoes from ${rows[0].date} to ${rows[rows.length - 1].date}, ` +
    `${Math.round(hrs)} hours observed (${hrs ? (tot / hrs).toFixed(1) : 0} per hour on average). Grey: no observation.` : "";
}
async function loadSources() {
  const since = $("src-since").value;
  const rows = await get("api/showers" + (since ? "?since=" + since : ""));
  const box = $("sources"), max = Math.max(1, ...rows.map((r) => r.meteors));
  if (!rows.length) { box.replaceChildren(el("p", { class: "note" }, "no meteors in this period")); return; }
  box.replaceChildren(...rows.map((r) => {
    const d = el("div", { class: "bar-row" });
    d.append(el("span", { class: "name" }, `${r.name}${r.code !== "SPO" ? " (" + r.code + ")" : ""}`),
      el("span", { class: "bar" + (r.code === "SPO" ? " spo" : ""), style: `width:${Math.max(2, 60 * r.meteors / max)}%` }),
      el("span", { class: "n" }, String(r.meteors)));
    return d;
  }));
}
async function loadMonth() {
  const m = await get("api/month" + (monthShown ? "?month=" + monthShown : ""));
  monthShown = m.month;
  const [y, mo] = m.month.split("-").map(Number);
  $("m-label").textContent = new Date(Date.UTC(y, mo - 1, 15)).toLocaleString("en", { month: "long", year: "numeric", timeZone: "UTC" });
  const box = $("month-chart"), W = Math.max(340, box.clientWidth || 1000), rowH = 16, L = 34, T = 6, B = 22, n = m.grid.length, H = T + n * rowH + B, cw = (W - L - 70) / 24;
  const svg = el("svg:svg", { viewBox: `0 0 ${W} ${H}` });
  const defs = el("svg:defs");
  const pat = el("svg:pattern", { id: "hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  pat.append(el("svg:rect", { width: 6, height: 6, fill: "#151d3c" }), el("svg:line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: "#263160", "stroke-width": 2 }));
  defs.append(pat); svg.append(defs);
  const max = Math.max(1, ...m.grid.flat().filter((v) => v !== null));
  const today = localDay(NOW), hourNow = Number(fmt(NOW, { hour: "2-digit", hour12: false })) % 24;
  m.grid.forEach((row, d) => {
    const y = T + d * rowH;
    const day = `${m.month}-${String(d + 1).padStart(2, "0")}`;
    if ((d + 1) % 2 === 1) svg.append(el("svg:text", { x: L - 6, y: y + rowH - 4, "text-anchor": "end" }, String(d + 1)));
    row.forEach((v, h) => {
      if (day > today || (day === today && h > hourNow)) return;    // future: leave empty
      const r = el("svg:rect", { x: L + h * cw, y, width: cw - 1, height: rowH - 1,
        fill: v === null ? "url(#hatch)" : heat(v / max) });
      r.append(el("svg:title", {}, `${String(d + 1).padStart(2, "0")}, ${String(h).padStart(2, "0")}h: ${v === null ? "not observed" : v + " meteors"}`));
      svg.append(r);
    });
    const tot = row.reduce((a, v) => a + (v || 0), 0);
    svg.append(el("svg:text", { x: L + 24 * cw + 8, y: y + rowH - 4 }, tot ? String(tot) : ""));
  });
  for (let h = 0; h < 24; h += 2) svg.append(el("svg:text", { x: L + h * cw + cw / 2, y: H - 6, "text-anchor": "middle" }, String(h).padStart(2, "0")));
  box.replaceChildren(svg);
}
function heat(x) {   // 0..1 -> dark blue .. cyan .. warm white
  const stops = [[0, [20, 33, 74]], [0.35, [31, 95, 168]], [0.7, [127, 211, 255]], [1, [255, 236, 190]]];
  for (let i = 1; i < stops.length; i++) if (x <= stops[i][0]) {
    const [a, ca] = stops[i - 1], [b, cb] = stops[i], f = (x - a) / (b - a);
    return `rgb(${ca.map((c, k) => Math.round(c + (cb[k] - c) * f)).join(",")})`;
  }
  return "rgb(255,236,190)";
}
function shiftMonth(k) {
  const [y, m] = monthShown.split("-").map(Number);
  const d = new Date(Date.UTC(y, m - 1 + k, 1));
  monthShown = d.toISOString().slice(0, 7);
  loadMonth().catch(console.error);
}

/* ---------------------------------------------------------------- wiring */
async function refresh() {
  try {
    await loadStatus();
    await Promise.all([loadHourly(), loadEchoes()]);
  } catch (e) {
    $("status-pill").textContent = "● no connection to the station";
    $("status-pill").className = "pill bad";
  }
}
async function refreshSlow() {
  try { await Promise.all([loadDaily(), loadSources(), loadMonth(), loadHealthCharts()]); } catch (e) { console.error(e); }
}
$("hours-sel").onchange = () => loadHourly().catch(console.error);
$("hist-since").onchange = $("hist-until").onchange = () => loadDaily().catch(console.error);
$("src-since").onchange = () => loadSources().catch(console.error);
$("m-prev").onclick = () => shiftMonth(-1);
$("m-next").onclick = () => shiftMonth(1);
refresh().then(refreshSlow);
setInterval(refresh, 30000);
setInterval(refreshSlow, 300000);
let resizeT = null;   // charts are drawn at the real width, so redraw when it changes
let lastW = window.innerWidth;   // phones fire "resize" when the address bar hides: redraw only on a width change
window.addEventListener("resize", () => {
  if (window.innerWidth === lastW) return;
  lastW = window.innerWidth;
  clearTimeout(resizeT);
  resizeT = setTimeout(() => { loadHourly().catch(console.error); refreshSlow(); }, 400);
});
