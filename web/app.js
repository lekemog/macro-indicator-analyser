const $ = (id) => document.getElementById(id);
const C = { text: "#E8ECF3", soft: "#9AA6BA", rule: "#34425E", gold: "#5BC0A4", refl: "#F2B84B", stag: "#E5675A", slow: "#6F9CEB" };
const REGIME_COLOR = { "Goldilocks": C.gold, "Reflation": C.refl, "Stagflation risk": C.stag, "Disinflationary slowdown": C.slow };
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
let staticMode = false, detailChart;

Chart.defaults.font.family = "Archivo, system-ui, sans-serif";
Chart.defaults.color = C.soft;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const monthLabel = (ym) => { const [y, m] = ym.split("-"); return new Date(+y, +m - 1).toLocaleString("en-IE", { month: "short", year: "numeric" }); };

function period(i) {
  const d = new Date(i.date + "T12:00:00");
  if (i.freq === "Q") return `Q${Math.floor(d.getMonth() / 3) + 1} ${d.getFullYear()}`;
  if (i.freq === "M") return d.toLocaleString("en-IE", { month: "short", year: "numeric" });
  return d.toLocaleString("en-IE", { day: "numeric", month: "short" });
}
function fmt(v, units) {
  if (v == null) return "–";
  if (units.startsWith("%") || units === "%") return `${v.toFixed(1)}%`;
  if (units === "pp") return `${v.toFixed(2)}`;
  if (units.startsWith("k")) return `${Math.round(v).toLocaleString()}k`;
  return v.toLocaleString(undefined, { maximumFractionDigits: 1 });
}
function chg(v, units) {
  if (v == null) return "–";
  const s = v > 0 ? "+" : v < 0 ? "−" : "";
  const a = Math.abs(v);
  if (units.includes("%") || units === "pp") return `${s}${a.toFixed(2)}pp`;
  if (units.startsWith("k")) return `${s}${Math.round(a).toLocaleString()}k`;
  return `${s}${a.toFixed(1)}`;
}

async function load() {
  try {
    const r = await fetch("/api/dashboard");
    if (!r.ok) throw new Error();
    return await r.json();
  } catch {
    // No server (e.g. GitHub Pages): fall back to the snapshot written by the scheduled workflow.
    staticMode = true;
    const r = await fetch("data/dashboard.json");
    if (!r.ok) throw new Error("No data available. Start the API (uvicorn macro.api:app) or run `python -m macro snapshot`.");
    return r.json();
  }
}

function drawQuadrant(reg) {
  const svg = $("quadrant"), S = 520, pad = 34, mid = S / 2;
  const xs = reg.trail.map((p) => p.growth), ys = reg.trail.map((p) => p.inflation);
  const mx = Math.max(0.2, ...xs.map(Math.abs)) * 1.18, my = Math.max(0.2, ...ys.map(Math.abs)) * 1.18;
  const X = (v) => mid + (v / mx) * (mid - pad), Y = (v) => mid - (v / my) * (mid - pad);
  const quads = [
    { x: 0, y: 0, c: C.stag, t: "Stagflation risk", tx: 16, ty: 28, a: "start" },
    { x: mid, y: 0, c: C.refl, t: "Reflation", tx: S - 16, ty: 28, a: "end" },
    { x: 0, y: mid, c: C.slow, t: "Disinflationary slowdown", tx: 16, ty: S - 16, a: "start" },
    { x: mid, y: mid, c: C.gold, t: "Goldilocks", tx: S - 16, ty: S - 16, a: "end" },
  ];
  const pts = reg.trail.map((p) => [X(p.growth), Y(p.inflation)]);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const last = pts[pts.length - 1], first = pts[0];
  const n = pts.length;
  svg.innerHTML += `
    ${quads.map((q) => `<rect x="${q.x}" y="${q.y}" width="${mid}" height="${mid}" fill="${q.c}" fill-opacity="${q.t === reg.name ? 0.24 : 0.09}"/>`).join("")}
    ${quads.map((q) => `<text class="q-label" x="${q.tx}" y="${q.ty}" text-anchor="${q.a}">${q.t}</text>`).join("")}
    <line x1="${mid}" y1="0" x2="${mid}" y2="${S}" stroke="${C.rule}" stroke-width="1.5"/>
    <line x1="0" y1="${mid}" x2="${S}" y2="${mid}" stroke="${C.rule}" stroke-width="1.5"/>
    <text class="q-axis" x="${S - 8}" y="${mid - 8}" text-anchor="end">growth accelerating</text>
    <text class="q-axis" x="8" y="${mid - 8}">growth slowing</text>
    <text class="q-axis" x="${mid + 8}" y="16" transform="rotate(90 ${mid + 8} 16)">inflation rising</text>
    <text class="q-axis" x="${mid + 8}" y="${S - 112}" transform="rotate(90 ${mid + 8} ${S - 112})">inflation falling</text>
    <path id="trail" d="${path}" fill="none" stroke="${C.text}" stroke-opacity=".55" stroke-width="1.6" stroke-linejoin="round"/>
    ${pts.slice(0, -1).map((p, i) => `<circle cx="${p[0]}" cy="${p[1]}" r="3.2" fill="${C.text}" fill-opacity="${0.2 + 0.6 * (i / n)}"><title>${monthLabel(reg.trail[i].date)}</title></circle>`).join("")}
    <text class="q-axis" x="${first[0] + 7}" y="${first[1] - 7}">${monthLabel(reg.trail[0].date)}</text>
    <circle cx="${last[0]}" cy="${last[1]}" r="16" fill="${REGIME_COLOR[reg.name]}" fill-opacity=".25"/>
    <circle cx="${last[0]}" cy="${last[1]}" r="8" fill="${REGIME_COLOR[reg.name]}" stroke="#fff" stroke-width="2"><title>${monthLabel(reg.date)}</title></circle>
    <text class="q-label" x="${last[0] + (last[0] > mid ? -16 : 16)}" y="${last[1] + 26}" text-anchor="${last[0] > mid ? "end" : "start"}">${monthLabel(reg.date)}</text>`;
  if (!reduced) {
    const t = $("trail"), len = t.getTotalLength();
    t.style.strokeDasharray = len; t.style.strokeDashoffset = len;
    t.getBoundingClientRect();
    t.style.transition = "stroke-dashoffset 1.4s ease-out"; t.style.strokeDashoffset = 0;
  }
}

function renderHero(d) {
  const reg = d.regime;
  if (reg) {
    $("regime-name").textContent = reg.name;
    $("regime-name").style.color = REGIME_COLOR[reg.name];
    $("regime-desc").textContent = reg.description;
    $("regime-meta").textContent = `${reg.months_in_regime} month${reg.months_in_regime === 1 ? "" : "s"} in this quadrant as of ${monthLabel(reg.date)}. Core CPI ${reg.core_inflation.toFixed(1)}% y/y.`;
    $("regime-method").textContent = reg.method;
    drawQuadrant(reg);
  }
  const lvl = d.risk.level;
  $("risk-level").textContent = lvl;
  $("risk-level").style.color = lvl === "high" ? C.stag : lvl === "elevated" ? C.refl : C.gold;
  $("risk-pills").innerHTML = d.signals.map((s) => `<li class="${s.triggered ? "on" : s.watch ? "watch" : "clear"}">${esc(s.name.replace(/,.*$/, ""))}${s.triggered ? ": triggered" : s.watch ? ": watch" : ""}</li>`).join("");
}

function sigValue(s) {
  if (s.units === "%") return `${s.value}%`;
  if (s.units.startsWith("%")) return `${s.value}%`;
  return `${s.value.toFixed(2)}pp`;
}

function renderSignals(d) {
  $("signals").innerHTML = d.signals.map((s, i) => `
    <article class="signal ${s.triggered ? "on" : s.watch ? "watch" : ""}">
      <h3>${esc(s.name)}</h3>
      <p class="val">${sigValue(s)}</p>
      <span class="state">${s.triggered ? "Triggered" : s.watch ? "Worth watching" : "Clear"} · threshold ${s.threshold}${s.units.startsWith("%") ? "%" : "pp"}</span>
      <div class="mini"><canvas id="sig-${i}"></canvas></div>
      <p>${esc(s.detail)}</p>
    </article>`).join("");
  d.signals.forEach((s, i) => {
    const col = s.triggered ? C.stag : s.watch ? C.refl : C.slow;
    new Chart($(`sig-${i}`), {
      type: "line",
      data: { labels: s.history.dates, datasets: [
        { data: s.history.values, borderColor: col, borderWidth: 1.6, pointRadius: 0, tension: 0.2 },
        { data: s.history.dates.map(() => s.threshold), borderColor: C.soft, borderDash: [3, 3], borderWidth: 1, pointRadius: 0 },
      ] },
      options: { responsive: true, maintainAspectRatio: false, animation: false, events: [],
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: { x: { display: false }, y: { display: false } } },
    });
  });
}

function spark(values, color) {
  const v = values.filter((x) => x != null);
  if (v.length < 2) return "";
  const w = 120, h = 30, min = Math.min(...v), max = Math.max(...v), span = max - min || 1;
  const pts = v.map((x, i) => `${((i / (v.length - 1)) * w).toFixed(1)},${(h - 3 - ((x - min) / span) * (h - 6)).toFixed(1)}`).join(" ");
  return `<svg class="spark" width="${w}" height="${h}" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="1.5" points="${pts}"/></svg>`;
}

function renderIndicators(d) {
  const groups = {};
  d.indicators.forEach((i) => (groups[i.group] ||= []).push(i));
  $("groups").innerHTML = Object.entries(groups).map(([g, items]) => `
    <div class="group"><h3>${esc(g)}</h3>
    <div style="overflow-x:auto"><table class="rows"><thead><tr>
      <th>Indicator</th><th class="num">Latest</th><th class="hide-sm">Period</th><th class="num">3m change</th><th class="num hide-sm">12m change</th><th>vs 10 years</th><th class="hide-sm">Last 3 years</th>
    </tr></thead><tbody>
    ${items.map((i) => {
      const dir = i.better && i.change_3m ? (Math.sign(i.change_3m) === i.better ? "good" : "bad") : "";
      const zl = i.z == null ? null : Math.max(-2, Math.min(2, i.z));
      return `<tr class="row" tabindex="0" data-id="${i.id}">
        <td class="name">${esc(i.name)}<span class="units">${esc(i.units)}</span></td>
        <td class="num val">${fmt(i.value, i.units)}</td>
        <td class="hide-sm">${period(i)}</td>
        <td class="num ${dir}">${chg(i.change_3m, i.units)}</td>
        <td class="num hide-sm">${chg(i.change_12m, i.units)}</td>
        <td>${zl == null ? "–" : `<div class="zbar" title="z-score ${i.z.toFixed(2)}, ${Math.round(i.percentile * 100)}th percentile"><i style="left:${50 + zl * 25}%"></i></div>`}</td>
        <td class="hide-sm">${spark(i.spark.values, dir === "bad" ? C.stag : dir === "good" ? C.gold : C.slow)}</td>
      </tr>`;
    }).join("")}
    </tbody></table></div></div>`).join("");
  const byId = Object.fromEntries(d.indicators.map((i) => [i.id, i]));
  document.querySelectorAll("tr.row").forEach((tr) => {
    const open = () => openDetail(byId[tr.dataset.id]);
    tr.addEventListener("click", open);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
  });
}

async function openDetail(i) {
  $("detail-title").textContent = `${i.name} (${i.units})`;
  $("detail-about").textContent = i.about;
  $("detail-src").href = i.source;
  $("detail").showModal();
  let dates = i.spark.dates, values = i.spark.values, span = "last 3 years";
  if (!staticMode) {
    try {
      const r = await fetch(`/api/series/${i.id}?years=15`);
      if (r.ok) { const s = await r.json(); dates = s.dates; values = s.values; span = "last 15 years"; }
    } catch { /* fall back to the sparkline data */ }
  }
  $("detail-about").textContent = `${i.about} Showing the ${span}.`;
  const data = { labels: dates, datasets: [{ data: values, borderColor: C.slow, backgroundColor: "rgba(111,156,235,.12)", fill: true, borderWidth: 1.6, pointRadius: 0, tension: 0.1 }] };
  const options = { responsive: true, maintainAspectRatio: false, animation: false, interaction: { mode: "index", intersect: false },
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${fmt(c.parsed.y, i.units)}` } } },
    scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8, maxRotation: 0, callback(v) { return this.getLabelForValue(v).slice(0, 4); } } },
              y: { grid: { color: C.rule } } } };
  if (detailChart) detailChart.destroy();
  detailChart = new Chart($("detail-canvas"), { type: "line", data, options });
}

(async () => {
  try {
    const d = await load();
    const gen = d.generated ? ` · snapshot taken ${new Date(d.generated).toLocaleString("en-IE", { dateStyle: "medium", timeStyle: "short" })}` : "";
    $("asof").textContent = `Latest data ${new Date(d.as_of + "T12:00:00").toLocaleDateString("en-IE", { day: "numeric", month: "long", year: "numeric" })}${gen}`;
    if (staticMode) { $("report-link").href = "https://github.com/lekemog/macro-indicator-analyser/blob/main/reports/latest.md"; $("report-link").removeAttribute("download"); $("report-link").textContent = "Read latest report"; }
    renderHero(d);
    renderSignals(d);
    renderIndicators(d);
  } catch (e) {
    document.querySelector(".page").innerHTML = `<p class="error">${esc(e.message || "Couldn't load data from FRED. Check your connection and reload.")}</p>`;
  }
})();
