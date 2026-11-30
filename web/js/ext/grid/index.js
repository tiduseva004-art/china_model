// 特高压电网图层：线路（直流实线/交流虚线）+ 换流站，挂在资源开关（R 键）下。
// 数据 web/data/grid.json（pipeline/build/grid.py）。画法为起讫点直线，非真实路径。
const DC_COLOR = "#7ec8ff";
const AC_COLOR = "#ffd27f";
const ST_COLOR = "#a8e0ff";

let data = null;

// 资源开关（R 键）：经 app.ui.mapToggles()（list 函数）读 resources toggle 状态；
// 兼容旧路径 document#btn-res（aria-pressed）。
const resOn = (app) => {
  try {
    const list = typeof app.ui?.mapToggles === "function" ? app.ui.mapToggles() : [];
    const t = list.find((x) => x.id === "resources");
    if (t) return !!t.on;
  } catch { /* fall through */ }
  return document.getElementById("btn-res")?.getAttribute("aria-pressed") !== "false";
};

// 点到线段的距离（世界 km）
function segDist(px, py, x0, y0, x1, y1) {
  const dx = x1 - x0, dy = y1 - y0;
  const len2 = dx * dx + dy * dy;
  const t = len2 ? Math.max(0, Math.min(1, ((px - x0) * dx + (py - y0) * dy) / len2)) : 0;
  const gx = x0 + t * dx - px, gy = y0 + t * dy - py;
  return Math.hypot(gx, gy);
}

function lineAt(x, y, maxD) {
  if (!data) return null;
  let best = null, bestD = maxD;
  for (const l of data.lines) {
    const p = l.pts;
    for (let k = 0; k + 3 < p.length; k += 2) {
      const d = segDist(x, y, p[k], p[k + 1], p[k + 2], p[k + 3]);
      if (d < bestD) { bestD = d; best = l; }
    }
  }
  return best;
}

function stationAt(x, y, maxD) {
  if (!data) return null;
  let best = null, bestD = maxD;
  for (const s of data.stations) {
    const d = Math.hypot(s.x - x, s.y - y);
    if (d < bestD) { bestD = d; best = s; }
  }
  return best;
}

const km = (px, s) => px / s;  // css px → 世界 km

function drawGrid(ctx, vp, o) {
  if (!data) return;
  const s = o.s || vp.s;
  const lensDim = o.lens ? 0.55 : 1;
  ctx.globalAlpha = lensDim;
  // 线路
  for (const l of data.lines) {
    const p = l.pts;
    if (p[0] < vp.x0 - 300 && p[p.length - 2] < vp.x0 - 300) continue;
    if (p[0] > vp.x1 + 300 && p[p.length - 2] > vp.x1 + 300) continue;
    if (p[1] < vp.y0 - 300 && p[p.length - 1] < vp.y0 - 300) continue;
    if (p[1] > vp.y1 + 300 && p[p.length - 1] > vp.y1 + 300) continue;
    const dc = l.type === "dc";
    const w = km(dc ? (l.gw >= 8 ? 3.4 : 2.4) : 1.8, s);
    ctx.beginPath();
    ctx.moveTo(p[0], p[1]);
    for (let k = 2; k < p.length; k += 2) ctx.lineTo(p[k], p[k + 1]);
    ctx.strokeStyle = dc ? DC_COLOR : AC_COLOR;
    ctx.lineWidth = w;
    if (!dc) ctx.setLineDash([km(6, s), km(4, s)]);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  // 换流站 / 落点（小方块）
  const r = km(4.5, s);
  for (const st of data.stations) {
    if (st.x < vp.x0 - 50 || st.x > vp.x1 + 50 || st.y < vp.y0 - 50 || st.y > vp.y1 + 50) continue;
    ctx.fillStyle = st.kind === "换流站" ? ST_COLOR : AC_COLOR;
    ctx.strokeStyle = "#1b2b3a";
    ctx.lineWidth = km(1, s);
    ctx.beginPath();
    ctx.rect(st.x - r, st.y - r, 2 * r, 2 * r);
    ctx.fill();
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function gridTooltip(it) {
  if (it.kind === "line") {
    const l = it.data;
    const parts = [`<b>${esc(l.name)}</b>`, `${l.type === "dc" ? "直流" : "交流"} ${l.kv ?? "?"} kV · <b>${l.gw ?? "?"} GW</b>`];
    if (l.km) parts.push(`${l.km} km`);
    if (l.year) parts.push(`${l.year} 年投运`);
    parts.push(`<span class="muted">画法为起讫点直线（约略点位），非真实路径。维基整理自国家电网/南方电网公开资料。</span>`);
    return parts.join("<br>");
  }
  const st = it.data;
  return [
    `<b>${esc(st.name)}</b> ${esc(st.kind)}`,
    `接入 ${st.n} 条特高压线路`,
    `<span class="muted">${st.lines.slice(0, 3).map(esc).join("；")}${st.lines.length > 3 ? " 等" : ""}</span>`,
  ].join("<br>");
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

export function install(app) {
  const layer = {
    id: "grid", z: 84, minRpx: 3,
    visible: () => resOn(app) && !!data && data.lines.length > 0,
    sig: () => (data ? `g${data.lines.length}` : ""),
    draw(ctx, vp, w, o) { drawGrid(ctx, vp, o); },
    hit(x, y, Rpx) {
      const s = Rpx / (app.w.grid.R || 25);
      const st = stationAt(x, y, 10 / s);
      if (st) return { kind: "station", data: st };
      const l = lineAt(x, y, 8 / s);
      return l ? { kind: "line", data: l } : null;
    },
    tooltip: (it) => gridTooltip(it),
  };
  app.registerStaticLayer(layer);
  app.loadData("grid").then((d) => {
    data = d;
    app.requestDraw();
  }, () => console.info("grid: grid.json 未加载"));
}
