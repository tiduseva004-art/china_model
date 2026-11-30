// Prosperity & Housing advisor: income vs home values, poverty, rents and unemployment.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

const METRO_MIN = 250000;
const BIG_METRO = 500000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "人均可支配收入（全国 2024）", value: money(n.median_income), sub: "年鉴 6-19,省面板收入以此为对照基线" },
    { label: "年末人口（全国 2024）", value: int(n.population_2024 ?? n.population), sub: "万人口径见省面板" },
    { label: "GDP（现价）", value: money(n.gdp), sub: n.gdp_year ? `${n.gdp_year} 年初步核算` : "" },
  ]));

  // --- 房价 × 人口密度（中国版：年鉴 19-16 均价 × 格网邻近分配估算密度） ------------------------------------------
  const aBody = section(el, { title: "Home prices & density", note: "新建商品房平均销售价格（2024，年鉴 19-16，35 个大中城市）对照估算人口密度（七普市域人口 ÷ 格网邻近分配影响区面积，估算口径）。横轴越右人口越稠密；越靠上房价越贵。颜色 = 房价相当于多少年人均 GDP：越高说明房价相对本地收入水平越贵。拖矩形可选城市；悬停地图可定位。" });
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  for (const [id, label] of [["income", "Income lens"], ["home", "Home value lens"]]) {
    const b = lensButton(app, id, label);
    if (b) aCtl.appendChild(b);
  }
  const yearsDomain = [3, 15];
  const yearsColor = colorScale({ type: "seq", domain: yearsDomain, ramp: RAMPS.heat });
  const dens = (r) => r.v.density_est;
  const price = (r) => r.v.re_price;
  const yearsOf = (r) => (fin(price(r)) && fin(r.v.gdp_pc) && r.v.gdp_pc > 0 ? price(r) / r.v.gdp_pc : null);
  const scatter = createScatter(aBody, {
    height: 310, points: [],
    x: { label: "人口密度（人/km²，估算）", fmt: (v) => `${int(v)} /km²`, log: true },
    y: { label: "新建商品房均价（元/㎡）", fmt: (v) => `¥${int(v)}`, log: true },
    size: { label: "Population", fmt: count3, max: 14, min: 1.4 },
    refLines: [{ k: 3, label: "3年" }, { k: 6, label: "6年" }, { k: 10, label: "10年" }],
    color: (c) => yearsColor(c), colorLabel: "房价 ÷ 人均GDP（年）", colorFmt: (v) => `${(+v).toFixed(1)} 年`,
    onHover: (p) => { link.hover(p ? rowsHighlight(metros, [p.row]) : null); affTable.setHot(p ? p.key : null, false); },
    onClick: (p) => metros.focus(p.row),
    onBrush: (set) => {
      const sel = set ? metros.rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(metros, sel, { dim: true }) : null, { frame: sel.length > 1 });
      affTable.setSelected(set);
      selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> 城已选 · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} 人 ${frameBtn()}<button type="button" class="adv-mini" data-clear>清除</button>` : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: yearsDomain, fmt: (v) => `${v} 年`, label: "房价 ÷ 人均GDP（年）" }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); affTable.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  aBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">房价与密度排行</h4>`);
  const affTable = createTable(aBody, {
    caption: "Home prices & density", rank: true, maxHeight: 260, rows: [], search: "搜索城市",
    columns: [
      { key: "name", label: "城市", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "dens", label: "人口密度", value: dens, text: (r) => (dens(r) != null ? `${int(dens(r))} /km²` : "–") },
      { key: "price", label: "均价", value: price, text: (r) => (price(r) != null ? `¥${int(price(r))}/㎡` : "–") },
      { key: "years", label: "房价/人均GDP", value: yearsOf, html: (r) => fin(yearsOf(r)) ? `<span class="dot" style="background:${yearsColor(yearsOf(r))}"></span>${yearsOf(r).toFixed(1)} 年` : "–" },
    ],
    sort: { key: "price", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => metros.focus(r),
  });
  function drawAfford() {
    clearSel();
    const rows = metros.rows.filter((r) => fin(price(r)) && fin(dens(r)));
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: dens(r), y: price(r), s: r.v.population, c: yearsOf(r), label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
    affTable.setRows(rows);
  }
  drawAfford();

  // --- poverty --------------------------------------------------------------------------------------------------
  let povHist = null;
  if (counties) {
    const pBody = section(el, { title: "Poverty", note: "Counties by the share of people below the official poverty line. Hover a bar to outline those counties; the table lists them all." });
    const pCtl = document.createElement("div");
    pCtl.className = "adv-row";
    pBody.appendChild(pCtl);
    const lb = lensButton(app, "poverty", "Poverty lens");
    if (lb) pCtl.appendChild(lb);
    const pHost = document.createElement("div");
    pBody.appendChild(pHost);
    const usPov = (() => {
      let a = 0, w = 0;
      for (const r of counties.rows) if (fin(r.v.poverty) && fin(r.v.population)) { a += r.v.poverty * r.v.population; w += r.v.population; }
      return w ? a / w : null;
    })();
    povHist = histogram(pHost, {
      values: counties.rows.map((r) => ({ key: r.key, v: r.v.poverty, w: r.v.population })), bins: 30, domain: [0, 0.45], height: 120,
      fmt: (v) => fmtShort("pct", v), unitLabel: "counties", label: "Histogram of county poverty rates",
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(t),
      markers: fin(usPov) ? [{ v: usPov, label: `Lower 48 ${pct(usPov)}` }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const povTable = createTable(pBody, {
      caption: "County poverty rates", rank: true, maxHeight: 240, rows: counties.rows.filter((r) => fin(r.v.poverty)), search: "Search counties",
      columns: [
        { key: "name", label: "County", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "population", label: "People", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
        { key: "poverty", label: "Poverty", value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 0.5, color: "rgba(232,119,74,.4)" } },
        { key: "income", label: "Income", value: (r) => r.v.income, text: (r) => money(r.v.income) },
      ],
      sort: { key: "poverty", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    ctx.cleanup(() => povTable.destroy());
  }

  // --- 租金负担 / 失业率：中国无对应公开数据（美国 ACS 口径），整段移除（缺数据不编数） -----------------------------
  void METRO_MIN; void BIG_METRO;

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [], [
    "房价:国家统计局《中国统计年鉴 2025》表 19-16(35 个大中城市新建商品房均价,含市辖县)。",
    "人口密度:估算口径——七普市域常住人口 ÷ 格网邻近分配影响区面积(单格约 1,624 km²),供城市间横向对比。",
    "收入对照:全国居民人均可支配收入(年鉴 6-18/6-19,2024)。房价 ÷ 人均GDP 是负担的粗略代理,非房价收入比。",
  ]));

  return {
    onMapHover(h) {
      const l = lv();
      const r = h.cell >= 0 ? l.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      affTable.setHot(r ? r.key : null);
      if (povHist && counties) {
        const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
        povHist.setHot(c ? povHist.binOf(c.v.poverty)?.i ?? null : null);
      }
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
