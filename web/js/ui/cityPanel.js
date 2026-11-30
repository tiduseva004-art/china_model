import { css } from "../color.js";
import { esc } from "../format.js";
import { isCapital } from "../world.js";
import { yieldGrid, gdpRow, popLine, growthSpan, showPanel, hidePanel } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's states as links to their state panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="Open ${esc(w.raw.states[i].name)}">${esc(abbr)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  const growth = growthSpan(city, n);

  // 快速面板补充:密度估算 + 省人均收入对照
  const extraRows = [];
  if (city.density_est != null) {
    extraRows.push(`<div class="stat-row"><span class="sl">📍 估算人口密度</span><span><b>${Math.round(city.density_est).toLocaleString("zh-CN")} 人/km²</b></span></div>`);
  }
  // 省人均收入对照
  const stAbbr = (city.states || [])[0];
  const stData = (ctx.states || []).find((s) => s.abbr === stAbbr);
  if (stData?.median_income != null) {
    extraRows.push(`<div class="stat-row"><span class="sl">💵 所在省人均收入（2024）</span><span><b>¥${Math.round(stData.median_income).toLocaleString("zh-CN")}</b></span></div>`);
  }

  showPanel({
    kind: "city",
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="National capital">★</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growth),
    sections: [
      { title: "Yields", html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: "GDP", html: gdpRow(city) },
      ...(extraRows.length ? [{ title: "参考", html: extraRows.join("") }] : []),
    ],
    foot: `数据来源：${esc(nation.vintage)}${nation.gdp_vintage ? `；GDP：${esc(nation.gdp_vintage)}` : ""}。`
      + ` 打开城市视图可查看完整八板块画像;省级九维度见省份面板。`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
