import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { isCapital } from "../world.js";
import { yieldGrid, popLine, growthSpan, showPanel } from "./infoPanel.js";
import { yearbookSection, wireAnchors, YEARBOOK_SOURCE } from "./yearbookSection.js";

/**
 * Opens the panel for state `idx` (index into world.json states / states.json).
 * ctx: {w, nation, states (states.json or null), cities, onClose, onPedia, onCity(city)}
 */
export function openStatePanel(idx, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const geo = w.raw.states[idx] || {};
  // states.json is in the same order as world.json states; fall back to matching by fips.
  let st = ctx.states?.[idx];
  if (st && geo.fips && st.fips && st.fips !== geo.fips) st = ctx.states.find((s) => s.fips === geo.fips);
  st = st || { ...geo };
  const name = st.name || geo.name || "Province";
  const abbr = st.abbr || geo.abbr || "";
  const count = ctx.states?.length || w.raw.states.length;

  const cities = (ctx.cities || []).filter((c) => (c.states || []).includes(abbr))
    .sort((a, b) => (b.population || 0) - (a.population || 0));
  const cityCount = cities.length;
  const cityRows = cities.length
    ? `<div class="city-list">${cities.slice(0, 12)
        .map((c) => {
          const multi = (c.states || []).length > 1 ? `<span class="muted"> · ${esc(c.states.join("–"))}</span>` : "";
          return `<button class="city-row" data-city="${esc(c.id)}" title="${esc(c.full || c.name)}">
            <span class="cr-name">${isCapital(c) ? "★ " : ""}${esc(c.name)}${multi}</span>
            <span class="cr-pop">${popShort(c.population)}</span><span class="cr-go" aria-hidden="true">›</span></button>`;
        }).join("")}</div>
        ${cityCount > 12 ? `<p class="muted" style="font-size:11px;padding:4px 12px">另有 ${cityCount - 12} 城,打开城市视图可见全部。</p>` : ""}`
    : `<p class="muted">No cities in this province's data.</p>`;

  const hasEcon = st.population != null || st.yields;
  showPanel({
    kind: "state",
    stripe: css(w.stateColor[idx] || [190, 190, 190]),
    title: name,
    sub: `${esc(abbr)}${geo.fips ? ` · GADM ${esc(geo.fips)}` : ""}`,
    headExtra: hasEcon ? popLine(st, growthSpan(st, n)) : "",
    sections: [
      st.yields && { title: "Yields · rank among provinces", html: `<div class="yield-grid">${yieldGrid(nation, st.yields, st.ranks, count)}</div>` },
      { title: "统计年鉴指标（2024）", html: yearbookSection(st, n, { stateSeries: ctx.stateSeries, sparklineSVG: ctx.sparklineSVG, stateName: name }) },
      { title: "Biggest cities", html: cityRows },
      !hasEcon && { title: "Data", html: `<p class="muted">Province statistics are not in this data build (states.json is missing).</p>` },
    ],
    foot: `数据来源：${esc(nation.vintage)}${nation.gdp_vintage ? `；GDP：${esc(nation.gdp_vintage)}` : ""}；`
      + `就业/收入/年龄/教育/失业保险：${esc(YEARBOOK_SOURCE)}（Excel 版，2024 年口径，31 省大陆）。`
      + ` 排名在图中 ${count} 个省级行政区之间（1 为最大）。`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      wireAnchors(panel);
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities.find((x) => x.id === b.dataset.city);
          if (c) ctx.onCity(c);
        };
      });
    },
  });
}
