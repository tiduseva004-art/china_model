// The city screen: a docked dashboard (a bottom sheet on phones). Sections follow what the project can honestly
// show for a Chinese prefecture city: 概览 (population/GDP), 产业 (三产结构 + 所在省就业), 财政民生 (财政/存款/
// 社零/外贸, 年鉴 25-2 表的 36 城), 公共服务 (医院/医师/高校), 资源 (电厂等地图落点), 对比 (同人口量级城市)。
// US-ACS 段（市民/分区/劳动力）已移除：那些数据源（ACS/BLS）在中国没有对应公开数据，"缺数据不编数"。
import { esc, int, pct } from "../../format.js";
import { compact, money, popShort } from "./fmt.js";
import { icon, glyph } from "../../ui/icon.js";
import { css } from "../../color.js";
import { isCapital } from "../../world.js";
import { sparkline, bar } from "./charts.js";
import { rankCount, resourceValue } from "./model.js";

const TABS = [
  ["overview", "概览", "pop"],
  ["industry", "产业", "y-production"],
  ["livelihood", "财政民生", "l-income"],
  ["realestate", "房地产", "l-home"],
  ["services", "公共服务", "l-school"],
  ["province", "所在省", "terrain"],
  ["resources", "电力系统", "resources"],
  ["compare", "对比", "layers"],
];

const signed = (g, d = 1) => (g == null ? "–" : `${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toFixed(d)}%`);
const rankCache = new WeakMap();
function countOf(cities, key) {
  let m = rankCache.get(cities);
  if (!m) rankCache.set(cities, (m = new Map()));
  if (!m.has(key)) m.set(key, rankCount(cities, key));
  return m.get(key);
}

function rankBadge(rank, of, label, tip) {
  if (rank == null) return "";
  const tier = rank <= 10 ? "gold" : rank <= 50 ? "silver" : "bronze";
  return `<div class="cv-rank ${tier}" title="${esc(tip || `${label}: #${rank} of ${of} cities (1 = highest)`)}">
    <span class="cv-medal">#${rank}</span><span class="cv-rank-l">${esc(label)}</span></div>`;
}

const wan = (v) => (v == null ? "–" : `${Math.round(v / 1e4).toLocaleString("zh-CN")} 万`);
const renminbi = (usd) => (usd == null ? "–" : `¥${(usd * 7.1429 / 1e8).toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 亿`);
// 人数（人）→ 万人
const persons = (v) => (v == null ? "–" : `${(v / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万人`);

// 本市 GDP 占所在省的比重（省会/经济大市通常显著高于人口占比 → 集中度信号）
function shareOfState(m) {
  const st = m.stateData;
  return st?.gdp && m.city.gdp != null ? pct(m.city.gdp / st.gdp, 1) : null;
}

// C 级城市（GDP 未公布）概览的省预览卡:以省经济体量给参照,避免"两卡空荡"
function statePreviewCard(m) {
  const st = m.stateData;
  if (!st || st.gdp == null) return "";
  const popShare = st.population ? pct(m.city.population / st.population, 1) : null;
  return `
    <div class="cv-card">
      <div class="cv-card-h"><span>所在省参照 · ${esc(m.states[0]?.name || "")}</span></div>
      <p class="cv-note">${esc(m.states[0]?.name || "所在省")}经济体量 <b>${money(st.gdp)}</b>（2025 初步核算）、
      年末常住人口 <b>${(st.population_2024 / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 万</b>（2024）${
        popShare ? `，本市人口约占全省 <b>${popShare}</b>` : ""}。
      全省九维度指标（收入/就业/教育/医疗/房地产等）见<b>「所在省」</b>一节。</p>
    </div>`;
}

// --- header --------------------------------------------------------------------------------------------------------
function header(m) {
  const c = m.city;
  const cities = m.cityList;
  const col = css(m.stateRGB);
  const chips = m.states.map((s) => (s.index >= 0
    ? `<button class="chip" data-state="${s.index}" title="打开${esc(s.name)}面板">${esc(s.abbr)}</button>`
    : `<span class="chip">${esc(s.abbr)}</span>`)).join("");
  const perCap = c.gdp != null && c.population ? c.gdp / c.population : null;
  const r = c.ranks || {};
  const N = (k) => countOf(cities, k);
  return `
  <div class="sheet-grip cv-grip" aria-hidden="true"></div>
  <header class="cv-head" style="--sc:${col}">
    <div class="cv-ribbon" aria-hidden="true"></div>
    <button class="icon-btn cv-close" data-close aria-label="关闭城市视图（Esc）" title="回到地图（Esc）">${icon("close", "✕", { size: 13 })}</button>
    <div class="cv-kind">城市视图 · 地级行政区</div>
    <div class="cv-title">
      <div class="cv-crest" aria-hidden="true"><span>${esc(popShort(c.population))}</span></div>
      <div class="cv-tt">
        <h2 class="cv-name" tabindex="-1">${isCapital(c) ? `<span class="cv-cap" title="国家首都">★</span> ` : ""}${esc(c.name)}</h2>
        <div class="cv-full">${esc(c.full || "")}</div>
        ${chips ? `<div class="chips">${chips}</div>` : ""}
      </div>
    </div>
    <div class="cv-headline">
      <div class="cv-big"><span class="lbl">${icon("pop", "👥", { size: 13 })} 常住人口（七普 2020）</span><b>${int(c.population)}</b></div>
      <div class="cv-big"><span class="lbl">${icon("y-gold", "💰", { size: 13 })} GDP${c.gdp_year ? ` ${c.gdp_year}` : ""}</span><b>${money(c.gdp)}</b>${
        perCap != null ? `<span class="cv-sub">${money(perCap)} 人均</span>` : ""}</div>
    </div>
    <div class="cv-ranks" aria-label="全国排名">
      ${rankBadge(r.population, N("population"), "人口", `人口：#${r.population} / ${N("population")} 城（1 = 最多）`)}
      ${rankBadge(r.gdp, N("gdp"), "GDP")}
      ${rankBadge(r.gdp_per_capita, N("gdp_per_capita"), "人均")}
    </div>
  </header>
  <nav class="cv-tabs" aria-label="城市视图各节">
    ${TABS.map(([id, label, ic]) => `<button type="button" data-tab="${id}">${icon(ic, "•", { size: 14 })}<span>${label}</span></button>`).join("")}
  </nav>`;
}

// --- 概览 -----------------------------------------------------------------------------------------------------------
function overview(m) {
  const c = m.city, n = m.nation.nation;
  const multi = m.tiles.length > 1;
  const tilesNote = multi
    ? `地图上每个格的居民数与主要用地为估算；${m.residentsSum > 0 ? `本图 ${m.tiles.length} 格按此估算合计约 ${compact(m.residentsSum)} 人` : ""}。`
    : `本市域在一个地图格以内（约 ${compact(m.hexArea)} km²），与所在省合并显示。`;
  return `
  <section class="cv-sec" id="cv-overview" data-sec="overview" aria-labelledby="cv-h-overview">
    <h3 id="cv-h-overview">${icon("pop", "👥", { size: 15 })}概览</h3>
    <div class="cv-card">
      <div class="cv-card-h"><span>人口口径</span></div>
      <p class="cv-note"><b>${int(c.population)}</b> 人 —— 第七次全国人口普查（2020）口径的<b>市域常住人口</b>：
      即市级行政边界下的全部人口，含下辖区县，而非仅城区。它决定城市的地图体量与横幅大小。</p>
    </div>
    <div class="cv-card">
      <div class="cv-card-h"><span>GDP 口径${c.gdp_year ? `（${c.gdp_year}）` : ""}</span></div>
      ${c.gdp != null ? `<p class="cv-note"><b>${money(c.gdp)}</b>（约 ${renminbi(c.gdp)}）—— 当年地区生产总值初步核算，
      美元按年均汇率折算。人均 <b>${money(c.gdp / c.population)}</b> 衡量发展水平
      （注意：分子 2024 年、分母 2020 年七普人口，为跨年近似口径）。本市 GDP 约占全国
      <b>${c.gdp != null && n.gdp ? pct(c.gdp / n.gdp, 2) : "–"}</b>${shareOfState(m) ? `、占${esc(m.states[0]?.name || "所在省")} <b>${shareOfState(m)}</b>` : ""}。</p>`
        : `<p class="cv-note">本市 2024 年 GDP 尚未公布（截至榜单口径 2025-02），如实留空。</p>`}
    </div>
    ${c.gdp == null ? statePreviewCard(m) : ""}
    <div class="cv-legend-tiles">${tileLegend(m)}<p>${tilesNote}</p></div>
  </section>`;
}

function tileLegend(m) {
  const counts = new Map();
  for (const t of m.tiles) if (t.land) counts.set(t.land.key, (counts.get(t.land.key) || 0) + 1);
  return `<div class="cv-tl">${(m.landGroups || []).filter((g) => counts.has(g.key)).map((g) =>
    `<span class="cv-tl-i"><i style="background:${esc(m.landColor(g.key))}"></i>${esc(g.label)} <small>${counts.get(g.key)}</small></span>`).join("")}</div>`;
}

// --- 产业 -----------------------------------------------------------------------------------------------------------
// 省内排名:同省城市按 GDP/人口排序的位置
function provinceRank(m) {
  const abbr = (m.city.states || [])[0];
  if (!abbr) return null;
  const sameState = (m.cityList || []).filter((c) => (c.states || []).includes(abbr) && c.gdp != null);
  const gdpSorted = sameState.sort((a, b) => (b.gdp || 0) - (a.gdp || 0));
  const gdpIdx = gdpSorted.findIndex((c) => c.id === m.city.id);
  const popSorted = sameState.sort((a, b) => (b.population || 0) - (a.population || 0));
  const popIdx = popSorted.findIndex((c) => c.id === m.city.id);
  const st = m.stateData;
  return {
    provinceName: m.states[0]?.name || "",
    total: sameState.length,
    gdpRank: gdpIdx >= 0 ? gdpIdx + 1 : null,
    popRank: popIdx >= 0 ? popIdx + 1 : null,
    stateGdp: st?.gdp ?? null,
    topGdpCity: gdpSorted[0] || null,
    topGdpVal: gdpSorted[0]?.gdp ?? null,
  };
}

function industry(m) {
  const c = m.city, yb = c.yb;
  const pr = provinceRank(m);
  let struct = "";
  if (yb && yb.gdp_primary != null) {
    const p = yb.gdp_primary, s = yb.gdp_secondary, t = yb.gdp_tertiary;
    const tot = (p || 0) + (s || 0) + (t || 0);
    const row = (label, v, color, tip) => `
      <div class="cv-ind" title="${esc(tip)}">
        <span class="cv-ind-ic" style="--bg:${color}">${icon("•", "•", { size: 12 })}</span>
        <span class="cv-ind-n">${esc(label)}</span>
        <span class="cv-ind-v">${renminbi(v)} <small>${tot ? pct(v / tot, 0) : "–"}</small></span>
        ${bar(tot ? v / tot : 0, color, 0)}
      </div>`;
    struct = `
      <h4 class="cv-h4">三次产业结构（2024，GDP 口径）</h4>
      <div class="cv-inds">
        ${row("第一产业（农林牧渔）", p, "#9fb86a", "第一产业：农业与采掘的天然禀赋部分；占比高说明经济依赖土地与资源。")}
        ${row("第二产业（工业+建筑）", s, "#c9a45c", "第二产业：制造业与建筑业——工业产值、就业乘数与出口能力的主要来源。")}
        ${row("第三产业（服务业）", t, "#4a86c6", "第三产业：金融、信息、商贸等服务业——占比越高通常是越成熟的消费/服务型经济。")}
      </div>
      <p class="cv-note">三次产业占 GDP 比重刻画经济结构与发展阶段：二三产占比高 = 工业化/服务化程度高。
      数据为国家统计局《中国统计年鉴 2025》表 25-2（省会与计划单列市，含市辖县口径）。所在省口径见「所在省」一节。</p>`;
  } else {
    // C/B 级城市:补省内经济定位(GDP、人口、密度在省内的位置)
    let rankHtml = "";
    if (pr && pr.total > 1) {
      const rankRow = (label, rank, total, tip) => (rank != null
        ? `<div class="cv-stat" title="${esc(tip)}"><div class="cv-stat-top"><span class="sl">${icon("terrain", "📍", { size: 14 })}${esc(label)}</span><span class="sv"><b>第 ${rank} / ${total}</b></span></div></div>`
        : "");
      const dens = c.density_est;
      rankHtml = `
        <h4 class="cv-h4">省内经济定位（${esc(pr.provinceName)}）</h4>
        <div class="cv-stats">
          ${c.gdp != null ? rankRow("GDP 省内排名", pr.gdpRank, pr.total, `本市 GDP 在${esc(pr.provinceName)}已公布城市中排第 ${pr.gdpRank} 位(共 ${pr.total} 城)`) : ""}
          ${rankRow("人口省内排名", pr.popRank, pr.total, `本市七普人口在${esc(pr.provinceName)}地级行政区中排第 ${pr.popRank} 位`)}
          ${dens != null ? rankRow("估算人口密度", null, null, "七普人口 ÷ 格网邻近分配影响区面积(估算口径)") : ""}
        </div>
        ${dens != null ? `<p class="cv-note">估算人口密度 <b>${int(dens)} 人/km²</b>(七普市域人口 ÷ 影响区面积)。</p>` : ""}
        ${pr.topGdpCity && pr.topGdpCity.id !== c.id && pr.topGdpVal ? `<p class="cv-note">省内 GDP 最高城市:${esc(pr.topGdpCity.name)} ${moneyShort(pr.topGdpVal)}${c.gdp != null ? `(本市为其 ${(c.gdp / pr.topGdpVal * 100).toFixed(0)}%)` : ""}。</p>` : ""}`;
    }
    struct = rankHtml + `<p class="cv-note">本市不在年鉴 25-2 表（仅覆盖省会城市与计划单列市），市域三次产业结构暂缺；所在省的产业与就业结构见「所在省」一节（31 省全覆盖）。</p>`;
  }
  return `
  <section class="cv-sec" id="cv-industry" data-sec="industry" aria-labelledby="cv-h-industry">
    <h3 id="cv-h-industry">${icon("y-production", "⚙️", { size: 15 })}产业</h3>
    ${struct}
  </section>`;
}

// --- 房地产（35 个大中城市，19-16 表） ------------------------------------------------------------------
function realestate(m) {
  const c = m.city, re = c.re;
  if (!re || re.price == null) {
    return `
    <section class="cv-sec" id="cv-realestate" data-sec="realestate" aria-labelledby="cv-h-realestate">
      <h3 id="cv-h-realestate">${icon("l-home", "🏘️", { size: 15 })}房地产</h3>
      <p class="cv-note">本市不在年鉴 19-16 表（仅覆盖 35 个大中城市），房地产指标暂缺；所在省的房地产开发投资见「所在省」一节。</p>
    </section>`;
  }
  const stat = (ic, fb, label, v, fmt, meaning, sub = "", max = 0, color = "#c96a6a") => `
    <div class="cv-stat" title="${esc(meaning)}">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
      ${barHtml(max ? v : null, max, color)}
    </div>`;
  const pop = m.city.population || 0;
  const perPerson = re.sales_area && pop ? (re.sales_area * 1e4 / pop).toFixed(1) : null;
  // 35 城相对 max(价格/投资/销售)
  let mPr = 0, mInv = 0, mSa = 0, mCa = 0;
  for (const x of m.cityList || []) {
    if (x?.re?.price > mPr) mPr = x.re.price;
    if ((x?.re?.invest || 0) > mInv) mInv = x.re.invest;
    if ((x?.re?.sales_area || 0) > mSa) mSa = x.re.sales_area;
    if ((x?.re?.construction_area || 0) > mCa) mCa = x.re.construction_area;
  }
  return `
  <section class="cv-sec" id="cv-realestate" data-sec="realestate" aria-labelledby="cv-h-realestate">
    <h3 id="cv-h-realestate">${icon("l-home", "🏘️", { size: 15 })}房地产 <span class="muted" style="font-size:12px">2024 · 年鉴 19-16（35 大中城市）· 条形 = 35 城相对位</span></h3>
    <div class="cv-stats">
      ${stat(null, "🏷️", "新建商品房平均售价", re.price, (v) => `${v.toLocaleString("zh-CN")} 元/㎡`,
        "本年销售金额 ÷ 销售面积 = 新建商品房均价——城市房价最直接的年度口径。",
        re.price_housing ? `住宅 ${re.price_housing.toLocaleString("zh-CN")} 元/㎡` : "", mPr, "#c96a6a")}
      ${stat("l-home", "🏘️", "房地产开发投资", re.invest, renminbi,
        "房企本年完成投资——城市资本开支规模;住宅部分是住宅供给的投入端。",
        re.invest_housing ? `住宅 ${renminbi(re.invest_housing)}` : "", mInv, "#c9a45c")}
      ${stat(null, "📐", "商品房销售面积", re.sales_area, (v) => `${v.toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 万㎡`,
        "本年实际成交的新建商品房面积——需求端冷暖的直接刻度。",
        perPerson ? `人均 ${perPerson} ㎡` : "", mSa, "#4a86c6")}
      ${stat(null, "🏗️", "房屋施工面积", re.construction_area, (v) => `${v.toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 万㎡`,
        "在建总量——未来 2-3 年供给的蓄水池;施工 ÷ 销售倍数高提示去化压力。",
        re.sales_area ? `施工 ÷ 销售 = ${(re.construction_area / re.sales_area).toFixed(1)} 倍` : "", mCa, "#7aa0c9")}
    </div>
    <p class="cv-note">口径含市辖县;价格为当年销售均价(年度成交结构影响大,高端盘集中成交会推高)。
    来源:国家统计局《中国统计年鉴 2025》表 19-16。</p>
  </section>`;
}

// --- 所在省（每个城市都有：年鉴省级表覆盖 31 省） -----------------------------------------------------
function province(m) {
  const st = m.stateData;
  const pName = m.states?.[0]?.name || "所在省";
  const head = `<h3 id="cv-h-province">${icon("terrain", "🗺️", { size: 15 })}所在省 · ${esc(pName)} <span class="muted" style="font-size:12px">2024 · 年鉴省级表</span></h3>`;
  const intro = `<p class="cv-lead">城市嵌在省的发展结构里——以下为${esc(pName)}全省口径（《中国统计年鉴 2025》，31 省覆盖，
    每个城市都可查看）。港澳台城市不在省级表中。</p>`;
  if (!st || st.median_income == null) {
    return `
    <section class="cv-sec" id="cv-province" data-sec="province" aria-labelledby="cv-h-province">
      ${head}<p class="cv-note">本城所在省级行政区（港澳台）不在年鉴省级表中。</p>
    </section>`;
  }
  const stat = (ic, fb, label, v, fmt, meaning, sub = "") => `
    <div class="cv-stat" title="${esc(meaning)}">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${v == null ? "–" : fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
    </div>`;
  const edu = st.education;
  const eduRows = edu ? [
    ["大学及以上", (edu.university || 0) + (edu.graduate || 0), "#4a86c6"],
    ["高中", edu.senior, "#7aa0c9"],
    ["初中", edu.junior, "#c9a45c"],
    ["小学及以下", (edu.primary || 0) + (edu.no_school || 0), "#9b8a6a"],
  ].filter((r) => r[1] != null && r[1] > 0) : [];
  const emp = st.industry_split;
  return `
  <section class="cv-sec" id="cv-province" data-sec="province" aria-labelledby="cv-h-province">
    ${head}${intro}
    <div class="cv-stats">
      ${stat("l-income", "💵", "居民人均可支配收入（全省）", st.median_income, (x) => `¥${Math.round(x).toLocaleString("zh-CN")}`,
        "全省居民（含城镇与农村）税后可自由支配的平均收入——衡量本地市场的购买力基线；城市值通常高于省均值。")}
      ${stat("pop", "👥", "就业人员（年底数）", st.employed, wan,
        "全省就业总量；与人口相比即就业率，反映经济对劳动力的吸纳能力。")}
      ${stat("shield", "🛡️", "失业保险参保", st.unemployment_insured, wan,
        "参保人数≈正规就业的代理指标——占比越高，正规部门（签合同缴社保）比重越大。",
        st.population ? `占常住人口 ${pct(st.unemployment_insured / st.population, 0)}` : "")}
      ${stat("old", "👵", "总抚养比", st.age_dependency != null ? pct(st.age_dependency, 1) : null, (x) => x,
        "（少儿+老人）÷ 劳动年龄人口：抚养越重，本地消费与财政压力越大。", 
        st.age_old != null ? `其中老年抚养 ${pct(st.age_old, 1)}` : "")}
    </div>
    ${(st.fiscal_in != null || st.trade_total != null || st.electricity_2024 != null || st.consumption_pc != null) ? `
    <h4 class="cv-h4">财政 · 外贸 · 产业活力（2024，年鉴扩展）</h4>
    <div class="cv-stats">
      ${st.fiscal_in != null && st.fiscal_out != null ? stat("y-gold", "💰", "财政自给率",
        pct(st.fiscal_in / st.fiscal_out, 1), (x) => x,
        "一般公共预算收入 ÷ 支出（7-5/7-6 表）：>100% 自给有余上缴中央；<100% 靠中央转移支付。",
        `收入 ${renminbi(st.fiscal_in)}`) : ""}
      ${st.trade_total != null && st.gdp ? stat(null, "🚢", "外贸依存度",
        pct(st.trade_total / st.gdp, 1), (x) => x,
        "货物进出口总额 ÷ GDP（11-8 表）：沿海 >60%，内陆 <15%。",
        `进出口 ${renminbi(st.trade_total)}`) : ""}
      ${st.electricity_2024 != null && st.population ? stat(null, "⚡", "人均用电量",
        `${Math.round(st.electricity_2024 * 1e8 / st.population).toLocaleString("zh-CN")} kWh`, (x) => x,
        "全社会用电量 ÷ 常住人口（9-14 表）：经济活跃度的物理代理，数据难以虚报。",
        `全省 ${st.electricity_2024.toFixed(0)} 亿千瓦时`) : ""}
      ${st.consumption_pc != null ? stat("l-income", "🛒", "居民人均消费支出",
        `¥${Math.round(st.consumption_pc).toLocaleString("zh-CN")}`, (x) => x,
        "居民人均消费支出（6-20 表）；÷ 可支配收入即消费率：高=内需消费型，低=高储蓄。",
        st.median_income ? `消费率 ${pct(st.consumption_pc / st.median_income, 0)}` : "") : ""}
      ${st.patents_granted != null && st.population ? stat("l-school", "💡", "专利授权",
        `${st.patents_granted.toLocaleString("zh-CN")} 件`, (x) => x,
        "专利授权量（20-20 表）：科教资源向产业创新的转化。",
        `每万人 ${(st.patents_granted / (st.population / 1e4)).toFixed(1)} 件`) : ""}
      ${st.income_urban != null && st.income_rural != null ? stat(null, "⚖️", "城乡收入比",
        `${(st.income_urban / st.income_rural).toFixed(2)} : 1`, (x) => x,
        "城镇 ÷ 农村居民人均可支配收入（6-24/6-30 表）：越接近 1 城乡越均衡。天津约 1.8 最低，甘肃约 3.4 最高。",
        `城镇 ¥${Math.round(st.income_urban / 1e3) / 10}K · 农村 ¥${Math.round(st.income_rural / 1e3) / 10}K`) : ""}
      ${st.city_facility && st.city_facility.road_pc != null ? stat("pop", "🛣️", "人均城市道路",
        `${st.city_facility.road_pc.toFixed(1)} ㎡`, (x) => x,
        "城市人均道路面积（25-12 表）：城市基础设施与宜居度。",
        st.city_facility.park_pc != null ? `人均公园绿地 ${st.city_facility.park_pc.toFixed(1)} ㎡` : "") : ""}
    </div>` : ""}
    ${emp && emp[0] != null ? `
      <h4 class="cv-h4">全省就业三次产业（万人）</h4>
      <div class="cv-inds">
        ${[["第一产业", emp[0], "#9fb86a", "农业就业占比高说明全省仍有大量农村劳动力。"],
           ["第二产业", emp[1], "#c9a45c", "工业建筑业就业——制造业大省的基本盘。"],
           ["第三产业", emp[2], "#4a86c6", "服务业就业——商贸与公共服务的容量。"]]
          .map(([l, v, col, tip]) => `<div class="cv-ind" title="${esc(tip)}">
            <span class="cv-ind-ic" style="--bg:${col}">${icon("•", "•", { size: 12 })}</span>
            <span class="cv-ind-n">${esc(l)}</span>
            <span class="cv-ind-v">${v.toFixed(0)} 万人 <small>${pct(v / (emp[0] + emp[1] + emp[2]), 0)}</small></span>
            ${bar(v / (emp[0] + emp[1] + emp[2]), col, 0)}</div>`).join("")}
      </div>` : ""}
    ${eduRows.length ? `
      <h4 class="cv-h4">全省 6 岁及以上受教育构成</h4>
      <div class="cv-inds">
        ${eduRows.map(([l, v, col]) => `<div class="cv-ind" title="受过该阶段及以上教育的人口占比（6 岁及以上抽样口径）——大学占比是人力资本存量的核心。">
          <span class="cv-ind-ic" style="--bg:${col}">${icon("•", "•", { size: 12 })}</span>
          <span class="cv-ind-n">${esc(l)}</span>
          <span class="cv-ind-v">${pct(v, 0)}</span>
          ${bar(Math.min(1, v), col, 0)}</div>`).join("")}
      </div>` : ""}
    <p class="cv-note">来源：国家统计局《中国统计年鉴 2025》表 6-18（收入）、4-3（就业）、2-11（抚养比）、
    2-13（受教育程度）、24-28（失业保险）。点击顶部省份缩写可打开省级面板查看全部口径。</p>
  </section>`;
}
// 36 城相对条形:该指标在全部 yb 城中的最大值(本城占比 → bar)
function ybMax(m, key) {
  let mx = 0;
  for (const c of m.cityList || []) {
    const v = c?.yb?.[key];
    if (v != null && v > mx) mx = v;
  }
  return mx;
}
const barHtml = (v, max, color = "#c9a45c") => (v == null || !max ? ""
  : `<div class="cv-bar" aria-hidden="true"><i style="width:${Math.min(100, v / max * 100).toFixed(1)}%;background:${color}"></i></div>`);
function livelihood(m) {
  const c = m.city, yb = c.yb;
  if (!yb || yb.fiscal_revenue == null) {
    return `
    <section class="cv-sec" id="cv-livelihood" data-sec="livelihood" aria-labelledby="cv-h-livelihood">
      <h3 id="cv-h-livelihood">${icon("l-income", "💵", { size: 15 })}财政民生</h3>
      <p class="cv-note">本市不在年鉴 25-2 表（仅覆盖省会城市与计划单列市），财政与民生总量暂缺。</p>
    </section>`;
  }
  const selfRatio = yb.fiscal_revenue != null && yb.fiscal_expenditure != null && yb.fiscal_expenditure
    ? yb.fiscal_revenue / yb.fiscal_expenditure : null;
  const pop = m.city.population || 0;
  const mF = ybMax(m, "fiscal_revenue"), mX = ybMax(m, "fiscal_expenditure"),
        mD = ybMax(m, "household_deposits"), mR = ybMax(m, "retail_sales"), mT = ybMax(m, "trade_total");
  const row = (ic, fb, label, v, fmt, meaning, sub, max = 0, color = "#c9a45c") => `
    <div class="cv-stat" title="${esc(meaning)}">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${v == null ? "–" : fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
      ${barHtml(v, max, color)}
    </div>`;
  return `
  <section class="cv-sec" id="cv-livelihood" data-sec="livelihood" aria-labelledby="cv-h-livelihood">
    <h3 id="cv-h-livelihood">${icon("l-income", "💵", { size: 15 })}财政民生 <span class="muted" style="font-size:12px">2024 · 年鉴 25-2 · 条形 = 36 城相对位</span></h3>
    <div class="cv-stats">
      ${row("l-income", "💵", "一般公共预算收入", yb.fiscal_revenue, renminbi,
        "地方政府本级税收与非税收入——政府手里能直接支配、用于公共服务与投资的钱。",
        selfRatio != null ? `财政自给率 ${pct(selfRatio, 0)}` : "", mF, "#4a86c6")}
      ${row("l-homeownership", "🔑", "一般公共预算支出", yb.fiscal_expenditure, renminbi,
        "地方政府实际花掉的钱（教育、医疗、基建等）。支出远大于收入的部分靠转移支付补贴。",
        "", mX, "#c9a45c")}
      ${row(null, "⚖️", "财政自给率（收入 ÷ 支出）", selfRatio, (v) => (v == null ? "–" : pct(v, 0)),
        "自己挣的钱覆盖自己开支的比例：越接近 100% 越不需要中央/省级转移支付，是财政健康度的核心信号。",
        "100% 为收支平衡线", 1, selfRatio != null && selfRatio >= 1 ? "#9fd76a" : "#c96a6a")}
      ${row(null, "🏦", "住户存款余额", yb.household_deposits, renminbi,
        "全市居民在银行的储蓄存量——本地居民财富的沉淀，也是潜在消费与购房能力。",
        pop ? `人均 ${renminbi(yb.household_deposits / pop)}` : "", mD, "#d4b483")}
      ${row(null, "🛍️", "社会消费品零售总额", yb.retail_sales, renminbi,
        "全年实物商品与餐饮消费总量——城市消费市场规模与商业活力的直接刻度。",
        pop ? `人均 ${renminbi(yb.retail_sales / pop)}` : "", mR, "#c9a45c")}
      ${row(null, "🚢", "货物进出口总额", yb.trade_total, renminbi,
        "外贸依存度 = 进出口 ÷ GDP：占比高说明经济嵌入全球供应链深，也更容易受外部需求波动影响。",
        yb.trade_total != null && c.gdp != null ? `外贸依存度 ${pct(yb.trade_total / c.gdp, 0)}` : "", mT, "#7aa0c9")}
    </div>
    <p class="cv-note">金额为人民币口径（原文亿元）。含市辖县口径。条形以 36 城中该指标最大城市为满格。</p>
  </section>`;
}

// --- 公共服务 --------------------------------------------------------------------------------------------------------
function services(m) {
  const c = m.city, yb = c.yb;
  if (!yb || yb.hospitals == null) {
    return `
    <section class="cv-sec" id="cv-services" data-sec="services" aria-labelledby="cv-h-services">
      <h3 id="cv-h-services">${icon("l-school", "🎓", { size: 15 })}公共服务</h3>
      <p class="cv-note">本市不在年鉴 25-2 表，公共服务指标暂缺。</p>
    </section>`;
  }
  const pop = m.city.population || 0;
  const perWan = (v) => (v != null && pop ? `${(v / pop * 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} /万人` : "");
  const mH = ybMax(m, "hospitals"), mP = ybMax(m, "physicians"), mC = ybMax(m, "college_students");
  const srow = (ic, emoji, label, v, max, meaning) => `
    <div class="cv-stat" title="${esc(meaning)}">
      <div class="cv-stat-top"><span class="sl">${icon(ic, emoji, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${int(v)}</b><small>${perWan(v)}（每万人）</small></span></div>
      ${barHtml(v, max)}
    </div>`;
  return `
  <section class="cv-sec" id="cv-services" data-sec="services" aria-labelledby="cv-h-services">
    <h3 id="cv-h-services">${icon("l-school", "🎓", { size: 15 })}公共服务 <span class="muted" style="font-size:12px">2024 · 年鉴 25-2 · 条形 = 36 城相对位</span></h3>
    <div class="cv-stats">
      ${srow("l-home", "🏥", "医院数", yb.hospitals, mH,
        "医院数量：医疗硬件设施的规模；配合每万人医师数看医疗资源密度。")}
      ${srow("l-school", "🩺", "执业（助理）医师", yb.physicians, mP,
        "执业（助理）医师数：能挂号看病的医生总量；每万人医师数是世卫组织衡量医疗资源的基础指标。")}
      ${srow("l-school", "🎓", "高校本专科在校生", yb.college_students, mC,
        "普通高校与职业本专科在校生数：城市科教与人才储备的代理指标——大学生在哪上学，毕业后大概率在哪就业。")}
    </div>
    <p class="cv-note">万人均值按七普市域常住人口计算（含市辖县）。省会城市集中全省医疗与高教资源，数值天然偏高——
    与同省其他城市对比时应记住这一点。</p>
  </section>`;
}

// --- 电力系统 -------------------------------------------------------------------------------------------------------
function resources(m) {
  const list = m.sites.map((s, k) => {
    const t = s.type;
    const val = resourceValue(s.item, t, compact);
    return `<button type="button" class="cv-site" data-site="${k}" title="飞到 ${esc(s.item.name)}">
      <span class="cv-med" style="--bg:${esc(t?.color || "#3a4a5e")}">${glyph(t, 16)}</span>
      <span class="cv-site-t"><b>${esc(s.item.name)}</b><small>${esc(t?.name || s.item.type)}${s.item.state ? ` · ${esc(s.item.state)}` : ""}</small>
        ${s.item.detail ? `<small class="cv-site-d">${esc(s.item.detail)}</small>` : ""}</span>
      <span class="cv-site-v">${esc(val)}<i aria-hidden="true">›</i></span>
    </button>`;
  }).join("");
  const mw = m.sites.filter((s) => s.type?.unit === "MW").reduce((a, s) => a + (s.item.value || 0), 0);
  const summary = m.sites.length
    ? `<p class="cv-lead">图上落点 ${m.sites.length} 处${mw ? ` · 装机 ${mw >= 1000 ? `${(mw / 1000).toFixed(1)} GW` : `${Math.round(mw)} MW`}` : ""}。点击可飞到该处。</p>`
    : `<p class="cv-note">本市域内没有上图的电力设施（每类资源有规模门槛，只画大型设施）。</p>`;
  return `
  <section class="cv-sec" id="cv-resources" data-sec="resources" aria-labelledby="cv-h-resources">
    <h3 id="cv-h-resources">${icon("resources", "⚡", { size: 15 })}电力系统</h3>
    ${summary}
    <div class="cv-sites">${list}</div>
    ${m.sites.length ? `<p class="cv-note">格心落在本市域格内的电厂等大型设施（维基整理装机，非全量）。</p>` : ""}  </section>`;
}

// --- 对比 -----------------------------------------------------------------------------------------------------------
const COMPARE = {
  size: [
    ["人口（七普）", (c) => c.population, popShort],
    ["GDP（2024）", (c) => c.gdp, money],
    ["人均 GDP", (c) => (c.gdp != null && c.population ? c.gdp / c.population : null), money],
    ["密度（估算）", (c) => c.density_est, (v) => `${int(v)} /km²`],
  ],
  structure: [
    ["二产占比（36 城）", (c) => (c.yb?.gdp_secondary != null && c.gdp ? c.yb.gdp_secondary / (c.yb.gdp_primary + c.yb.gdp_secondary + c.yb.gdp_tertiary) : null), (v) => pct(v, 0)],
    ["三产占比（36 城）", (c) => (c.yb?.gdp_tertiary != null && c.gdp ? c.yb.gdp_tertiary / (c.yb.gdp_primary + c.yb.gdp_secondary + c.yb.gdp_tertiary) : null), (v) => pct(v, 0)],
    ["人均存款（36 城）", (c) => (c.yb?.household_deposits != null && c.population ? c.yb.household_deposits / c.population : null), money],
    ["房价（35 城）", (c) => (c.re?.price != null ? c.re.price : null), (v) => `¥${int(v)}/㎡`],
  ],
};

export function compareTable(m, set = "size") {
  const rows = [m.city, ...m.peers];
  const cols = COMPARE[set] || COMPARE.size;
  const max = cols.map(([, f]) => Math.max(...rows.map((c) => Math.abs(f(c) ?? 0))) || 1);
  return `<div class="cv-cmp" role="table" aria-label="${esc(m.city.name)} 与同量级城市对比">
    <div class="cv-cmp-r cv-cmp-h" role="row"><span role="columnheader">城市</span>${cols.map(([l]) => `<span role="columnheader">${esc(l)}</span>`).join("")}</div>
    ${rows.map((c, k) => `<div class="cv-cmp-r${k === 0 ? " me" : ""}" role="row">
      <span role="cell">${k === 0 ? `<b class="cv-cmp-n">${esc(c.name)}</b>` : `<button type="button" class="cv-cmp-n" data-peer="${esc(c.id)}" title="打开 ${esc(c.full || c.name)} 的城市视图">${esc(c.name)}</button>`}<small>${esc((c.states || []).join("–"))}</small></span>
      ${cols.map(([, f, fmt], j) => {
        const v = f(c);
        const col = v != null && v < 0 ? "#f08a6a" : k === 0 ? "#ecd08e" : "#8fa6bd";
        return `<span role="cell"><em>${v == null ? "–" : esc(fmt(v))}</em>${bar(v == null ? 0 : Math.abs(v) / max[j], col)}</span>`;
      }).join("")}
    </div>`).join("")}
  </div>`;
}

function compare(m) {
  return `
  <section class="cv-sec" id="cv-compare" data-sec="compare" aria-labelledby="cv-h-compare">
    <h3 id="cv-h-compare">${icon("layers", "⚖️", { size: 15 })}对比</h3>
    <p class="cv-lead">与本城人口最接近的 ${m.peers.length} 个城市。点击可打开它的城市视图。</p>
    <div class="cv-seg" role="group" aria-label="对比指标">
      <button type="button" data-set="size" aria-pressed="true">规模</button>
      <button type="button" data-set="structure" aria-pressed="false">结构与民生（36 城口径）</button>
    </div>
    <div data-compare>${compareTable(m, "size")}</div>
  </section>`;
}

function footer(m) {
  const nat = m.nation;
  return `<div class="cv-foot">数据来源：${esc(nat.vintage)}${nat.gdp_vintage ? `；GDP：${esc(nat.gdp_vintage)}` : ""}；
    财政/存款/社零/外贸/三产/医疗/高校：国家统计局《中国统计年鉴 2025》表 25-2（36 城）；就业结构：年鉴表 4-3。
    排名在全部 ${m.cityList.length} 个地级行政区中计算。<a href="#" data-pedia>年鉴 ›</a></div>`;
}

/**
 * Fill the dock. handlers: {onClose, onState(idx), onPeer(id), onSite(site), onSiteHover(site|null), onPedia}
 */
export function goToSection(el, id) {
  const sec = el?.querySelector(`[data-sec="${id}"]`);
  if (!sec) return false;
  const align = () => {
    const nav = el.querySelector(".cv-tabs");
    el.scrollTop = Math.max(0, sec.offsetTop - (nav?.offsetHeight || 0) - 4);
    el.onscroll?.();
  };
  align();
  let ro = null;
  const stop = () => {
    ro?.disconnect();
    ro = null;
    for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.removeEventListener(t, stop);
  };
  for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.addEventListener(t, stop, { passive: true });
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => { if (sec.isConnected) align(); else stop(); });
    for (const c of el.children) ro.observe(c);
  }
  setTimeout(stop, 4000);
  return true;
}

export function render(el, m, h) {
  el.classList.add("cv-dock");
  el.style.setProperty("--sc", css(m.stateRGB));
  el.innerHTML = header(m) + overview(m) + industry(m) + livelihood(m) + realestate(m) + services(m) + province(m) + resources(m) + compare(m) + footer(m);
  el.scrollTop = 0;

  el.querySelector("[data-close]").onclick = () => h.onClose();
  el.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => h.onState(+b.dataset.state)));
  el.querySelector("[data-pedia]").onclick = (e) => { e.preventDefault(); h.onPedia(); };

  // Sites: hover lights the hex on the map, click flies there.
  el.querySelectorAll("[data-site]").forEach((b) => {
    const s = m.sites[+b.dataset.site];
    b.onclick = () => h.onSite(s);
    b.onmouseenter = b.onfocus = () => h.onSiteHover(s);
    b.onmouseleave = b.onblur = () => h.onSiteHover(null);
  });

  // Compare: metric sets and peer links (delegated, the table is re-rendered).
  const cmp = el.querySelector("[data-compare]");
  el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-set]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cmp.innerHTML = compareTable(m, b.dataset.set);
  }));
  cmp.addEventListener("click", (e) => {
    const b = e.target.closest("[data-peer]");
    if (b) h.onPeer(b.dataset.peer);
  });

  // Tabs scroll to their section; the active tab follows the scroll position.
  const nav = el.querySelector(".cv-tabs");
  const tabs = [...el.querySelectorAll("[data-tab]")];
  const secs = tabs.map((t) => el.querySelector(`[data-sec="${t.dataset.tab}"]`));
  tabs.forEach((t, k) => (t.onclick = () => {
    const top = secs[k].offsetTop - nav.offsetHeight - 4;
    el.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const spy = () => {
    const y = el.scrollTop + nav.offsetHeight + 24;
    let k = 0;
    secs.forEach((s, j) => { if (s.offsetTop <= y) k = j; });
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) k = secs.length - 1;
    tabs.forEach((t, j) => t.classList.toggle("on", j === k));
  };
  el.onscroll = spy;
  spy();
}
