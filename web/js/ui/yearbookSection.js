// 省级年鉴指标段(2024 年口径,国家统计局《中国统计年鉴 2025》)——替代原"宜居度与住房"死指标。
// 数据链:pipeline/sources/yearbook.py(Excel 解析)→ build/states.py → states.json。
// 港澳台不在年鉴省级表中:字段 null,面板如实显示"年鉴未列"。
import { esc, pct } from "../format.js";
import { icon } from "./icon.js";
import { statRow } from "./infoPanel.js";
import { gdpRow } from "./infoPanel.js";

const YB_SRC = "国家统计局《中国统计年鉴 2025》";

const wan = (v) => (v == null ? "–" : `${Math.round(v / 1e4).toLocaleString("zh-CN")} 万`);
const renminbi = (usd) => (usd == null ? "–" : `¥${(usd * 7.1429 / 1e8).toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 亿`);
const persons = (v) => (v == null ? "–" : `${(v / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万人`);

export { gdpRow };

// 三次产业就业构成条(万人)
function industrySplitHtml(st) {
  const [p, s, t] = st.industry_split || [];
  if (p == null && s == null && t == null) return "";
  const total = (p || 0) + (s || 0) + (t || 0);
  if (!total) return "";
  const row = (label, v, color) => `
    <div class="ind"><span aria-hidden="true">${icon(null, "•", { size: 12 })}</span>
      <span>${esc(label)}</span><span class="n">${v != null ? `${v.toFixed(0)} 万 · ${pct(v / total, 0)}` : "–"}</span>
      <div class="bar"><i style="width:${((v || 0) / total) * 100}%;background:${color}"></i></div></div>`;
  return `
    <h4 class="sp-h4"${h4id("emp")}>按三次产业分就业人员（万人，2024 年底）</h4>
    ${row("第一产业", p, "#9fb86a")}${row("第二产业", s, "#c9a45c")}${row("第三产业", t, "#4a86c6")}`;
}

// 分行业 GDP 结构（3-9 表,九行业增加值占 GDP 比重）
const INDUSTRY_META = [
  ["agri", "农林牧渔", "#9fb86a", "第一产业（含服务业化的农林牧渔）——土地与资源禀赋。"],
  ["industry", "工业", "#c9a45c", "制造业+采掘+能源——产值、税收与出口的发动机。"],
  ["construction", "建筑业", "#b0925c", "基建与房屋建设——投资周期的直接载体。"],
  ["wholesale", "批发和零售业", "#d4b483", "商品流通——市场半径与商业枢纽地位。"],
  ["transport", "交通运输仓储邮政", "#7aa0c9", "物流与通道——区位优势的兑现。"],
  ["hospitality", "住宿和餐饮业", "#c9a45c", "文旅与消费服务——旅游/商务流量的代理。"],
  ["finance", "金融业", "#4a86c6", "银行/证券/保险——资本配置能力;高占比=金融中心。"],
  ["realestate", "房地产业", "#c96a6a", "开发与经营——占比过高提示对地产依赖。"],
  ["other", "其他服务业", "#8fa6bd", "信息、科研、教育卫生、公共管理等现代服务业合计。"],
];
function industryGdpHtml(st) {
  const ig = st.industry_gdp;
  if (!ig) return "";
  const tot = Object.values(ig).reduce((a, b) => a + (b || 0), 0);
  if (!tot) return "";
  const rows = INDUSTRY_META.filter(([k]) => ig[k] != null)
    .map(([k, label, color, tip]) => `
      <div class="ind" title="${esc(tip)}"><span aria-hidden="true">${icon(null, "•", { size: 12 })}</span>
        <span>${esc(label)}</span><span class="n">${pct(ig[k] / tot, 1)}</span>
        <div class="bar"><i style="width:${(ig[k] / tot * 100).toFixed(1)}%;background:${color}"></i></div></div>`).join("");
  return `
    <h4 class="sp-h4"${h4id("econ")}>分行业增加值占 GDP 比重（2024，年鉴核实数）</h4>
    ${rows}`;
}

// 6 岁及以上受教育构成(%)
function educationHtml(st) {
  const e = st.education;
  if (!e) return "";
  const rows = [
    ["大学及以上", (e.university || 0) + (e.graduate || 0), "#4a86c6"],
    ["高中（含中专）", e.senior, "#7aa0c9"],
    ["初中", e.junior, "#c9a45c"],
    ["小学及以下", (e.primary || 0) + (e.no_school || 0), "#9b8a6a"],
  ].filter((r) => r[1] != null && r[1] > 0);
  if (!rows.length) return "";
  return `
    <h4 class="sp-h4"${h4id("edu")}>6 岁及以上人口受教育构成（2024）</h4>
    ${rows.map(([label, v, color]) => `
      <div class="ind"><span aria-hidden="true">${icon("l-school", "🎓", { size: 12 })}</span>
        <span>${esc(label)}</span><span class="n">${pct(v, 0)}</span>
        <div class="bar"><i style="width:${Math.min(100, v * 100).toFixed(0)}%;background:${color}"></i></div></div>`).join("")}`;
}

// 各级学校在校生（21 章,万人）
function eduSchoolsHtml(st) {
  const es = st.edu_schools;
  if (!es) return "";
  const rows = [
    ["普通本专科在校生", es.college, "🎓", "本专科在校生 = 高教规模与人才蓄水池;省会/高教大省显著偏高。"],
    ["普通高中在校生", es.senior, "🏫", "高中在校生反映基础教育规模与中考普职分流结构。"],
    ["初中在校生", es.junior, "📖", "初中在校生 = 十几年后的劳动力供给预告(12-15 岁队列)。"],
    ["小学在校生", es.primary, "✏️", "小学在校生是人口结构的先行指标——出生人口的镜子。"],
  ].filter((r) => r[1] != null);
  if (!rows.length) return "";
  return `
    <h4 class="sp-h4"${h4id("school")}>各级学校在校生（2024，万人）</h4>
    ${rows.map(([label, v, emoji, tip]) => `
      <div class="ind" title="${esc(tip)}"><span aria-hidden="true">${icon(null, emoji, { size: 12 })}</span>
        <span>${esc(label)}</span><span class="n">${(v / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万人</span>
        <div class="bar" aria-hidden="true"></div></div>`).join("")}`;
}

// 医疗（22-8/22-9）
function healthHtml(st) {
  const h = st.health;
  if (!h) return "";
  const parts = [];
  if (h.bed_occupancy != null) {
    parts.push(`<div class="stat-row" title="医院病床使用率:住院需求与医疗资源供给的匹配度。全国约 79%。"><span class="sl">${icon("l-home", "🏥", { size: 14 })}医院病床使用率（2024）</span><span><b>${pct(h.bed_occupancy, 1)}</b></span></div>`);
  }
  if (h.stay_days != null) {
    parts.push(`<div class="stat-row" title="出院者平均住院日:住院效率——越短通常说明周转越快、分级诊疗越成熟。"><span class="sl">${icon(null, "🛏️", { size: 14 })}平均住院日（2024）</span><span><b>${h.stay_days.toFixed(1)} 天</b></span></div>`);
  }
  if (h.outpatient_visits != null) {
    parts.push(`<div class="stat-row" title="年诊疗人次数:全省医疗服务的总需求量;人均值反映就医强度。"><span class="sl">${icon("l-school", "🩺", { size: 14 })}年诊疗人次（2024）</span><span><b>${h.outpatient_visits.toFixed(1)} 亿人次</b></span></div>`);
  }
  return parts.length ? `<h4 class="sp-h4"${h4id("health")}>医疗卫生（22-8/22-9 表）</h4>${parts.join("")}` : "";
}

// 收入来源结构(年鉴 6-19):工资性/经营净/财产净/转移净占可支配收入比重
function incomeSourceHtml(st) {
  const s = st.income_sources;
  if (!s || s.total == null) return "";
  const rows = [
    ["工资性收入", s.wage, "#4a86c6", "工薪占比高 = 雇佣经济为主(长三角/珠三角特征)。"],
    ["经营净收入", s.business, "#9fb86a", "个体工商与农业经营——民营活跃或农业省偏高。"],
    ["财产净收入", s.property, "#c9a45c", "利息、租金、分红等资产回报——富裕省份更高。"],
    ["转移净收入", s.transfer, "#c96a6a", "养老金、补贴等净转移——占比高说明收入依赖再分配(东北特征)。"],
  ].filter((r) => r[1] != null);
  if (!rows.length) return "";
  return `
    <h4 class="sp-h4"${h4id("income")}>可支配收入来源构成（2024）</h4>
    ${rows.map(([label, v, color, tip]) => `
      <div class="ind" title="${esc(tip)}"><span aria-hidden="true">${icon(null, "•", { size: 12 })}</span>
        <span>${esc(label)}</span><span class="n">${pct(v, 0)}</span>
        <div class="bar"><i style="width:${(v * 100).toFixed(0)}%;background:${color}"></i></div></div>`).join("")}`;
}

// 财政与对外(7-5/7-6/11-8)
function fiscalTradeHtml(st) {
  if (st.fiscal_in == null && st.trade_total == null) return "";
  const rows = [];
  if (st.fiscal_in != null && st.fiscal_out != null) {
    const r = st.fiscal_in / st.fiscal_out;
    rows.push(`<div class="stat-row" title="一般公共预算收入 ÷ 支出(7-5/7-6 表):>100% 自给有余、上缴中央;<100% 靠中央转移支付。西藏约 10%,上海/广东/浙江领先。">
      <span class="sl">${icon("y-gold", "💰", { size: 14 })}财政自给率（2024）</span>
      <span><b>${pct(r, 1)}</b>${r >= 1 ? '<span class="cmp good">自给有余</span>' : '<span class="cmp bad">需转移支付</span>'}</span></div>`);
    rows.push(`<div class="stat-row"><span class="sl">${icon(null, "🧾", { size: 14 })}预算收入 / 支出</span>
      <span><b>${renminbi(st.fiscal_in)}</b><span class="cmp">支出 ${renminbi(st.fiscal_out)}</span></span></div>`);
  }
  if (st.trade_total != null && st.gdp) {
    const dep = st.trade_total / st.gdp;
    rows.push(`<div class="stat-row" title="货物进出口总额 ÷ GDP(11-8 表):沿海经济外向型 >60%(上海/广东);内陆内需型 <15%。">
      <span class="sl">${icon(null, "🚢", { size: 14 })}外贸依存度（2024）</span>
      <span><b>${pct(dep, 1)}</b><span class="cmp">进出口 ${renminbi(st.trade_total)}</span></span></div>`);
  }
  return `<h4 class="sp-h4"${h4id("fiscal")}>财政与对外（2024）</h4>${rows.join("")}`;
}

// 产业活力(9-14 用电 / 16-13 货运 / 20-20 专利)
function vitalityHtml(st, n) {
  const rows = [];
  if (st.electricity_2024 != null && st.population != null) {
    const pc = st.electricity_2024 * 1e8 / st.population;
    const npc = n.population ? (n.electricity_2024 || 0) * 1e8 / n.population : null;
    rows.push(`<div class="stat-row" title="全社会用电量 ÷ 常住人口(9-14 表):经济活跃度与工业化水平的物理代理,数据难以虚报。">
      <span class="sl">${icon(null, "⚡", { size: 14 })}人均用电量（2024）</span>
      <span><b>${Math.round(pc).toLocaleString("zh-CN")} kWh</b>${npc ? statRowCmp(pc, npc, null) : ""}</span></div>`);
    rows.push(`<div class="stat-row"><span class="sl">${icon(null, "🔌", { size: 14 })}全社会用电量</span><span><b>${st.electricity_2024.toFixed(0)} 亿千瓦时</b></span></div>`);
  }
  if (st.freight != null) {
    const pc = st.population ? st.freight * 1e4 / st.population : null;
    rows.push(`<div class="stat-row" title="货运量(16-13 表):资源省异常突出(山西/内蒙古煤炭)——本身即产业结构的洞察。">
      <span class="sl">${icon(null, "🚛", { size: 14 })}货运量（2024）</span>
      <span><b>${st.freight.toLocaleString("zh-CN")} 万吨</b>${pc != null ? `<span class="cmp">人均 ${pc.toFixed(0)} 吨</span>` : ""}</span></div>`);
  }
  if (st.patents_granted != null && st.population != null) {
    const perWan = st.patents_granted / (st.population / 1e4);
    rows.push(`<div class="stat-row" title="专利授权量(20-20 表):广东/江苏/浙江领先——科教资源向产业创新的转化。">
      <span class="sl">${icon("l-school", "💡", { size: 14 })}专利授权（2024）</span>
      <span><b>${st.patents_granted.toLocaleString("zh-CN")} 件</b><span class="cmp">每万人 ${perWan.toFixed(1)} 件</span></span></div>`);
  }
  return rows.length ? `<h4 class="sp-h4"${h4id("vital")}>产业活力（2024）</h4>${rows.join("")}` : "";
}

// 消费与城乡(6-20/6-24/6-30)
function consumptionHtml(st, n) {
  const rows = [];
  if (st.consumption_pc != null) {
    const rate = st.median_income ? st.consumption_pc / st.median_income : null;
    rows.push(`<div class="stat-row" title="居民人均消费支出(6-20 表);消费率 = 支出 ÷ 可支配收入:高=内需消费型,低=高储蓄。全国约 70%。">
      <span class="sl">${icon("l-income", "🛒", { size: 14 })}居民人均消费支出（2024）</span>
      <span><b>¥${Math.round(st.consumption_pc).toLocaleString("zh-CN")}</b>${rate != null ? `<span class="cmp">消费率 ${pct(rate, 0)}</span>` : ""}</span></div>`);
  }
  if (st.income_urban != null && st.income_rural != null) {
    const r = st.income_urban / st.income_rural;
    const cls = r <= 2.2 ? "good" : r >= 2.8 ? "bad" : "";
    rows.push(`<div class="stat-row" title="城镇 ÷ 农村居民人均可支配收入(6-24/6-30 表):天津最低(约 1.8)城乡最均衡;甘肃最高(约 3.4)。">
      <span class="sl">${icon(null, "⚖️", { size: 14 })}城乡收入比（2024）</span>
      <span><b>${r.toFixed(2)} : 1</b><span class="cmp ${cls}">城镇 ¥${Math.round(st.income_urban / 1e4 * 10) / 10}K · 农村 ¥${Math.round(st.income_rural / 1e4 * 10) / 10}K</span></span></div>`);
  }
  return rows.length ? `<h4 class="sp-h4"${h4id("cons")}>消费与城乡（2024）</h4>${rows.join("")}` : "";
}

// 城市设施(25-12)
function cityFacilityHtml(st) {
  const cf = st.city_facility;
  if (!cf) return "";
  const rows = [];
  if (cf.road_pc != null) {
    rows.push(`<div class="stat-row" title="城市人均道路面积(25-12 表):城市基础设施与宜居度指标。">
      <span class="sl">${icon(null, "🛣️", { size: 14 })}人均城市道路（2024）</span><span><b>${cf.road_pc.toFixed(1)} ㎡</b></span></div>`);
  }
  if (cf.park_pc != null) {
    rows.push(`<div class="stat-row" title="城市人均公园绿地面积(25-12 表)。">
      <span class="sl">${icon("l-forest", "🌳", { size: 14 })}人均公园绿地（2024）</span><span><b>${cf.park_pc.toFixed(1)} ㎡</b></span></div>`);
  }
  if (cf.water_pct != null || cf.gas_pct != null) {
    rows.push(`<div class="stat-row"><span class="sl">${icon(null, "🚰", { size: 14 })}供水 / 燃气普及率</span>
      <span><b>${cf.water_pct != null ? pct(cf.water_pct / 100, 0) : "–"}</b><span class="cmp">燃气 ${cf.gas_pct != null ? pct(cf.gas_pct / 100, 0) : "–"}</span></span></div>`);
  }
  return rows.length ? `<h4 class="sp-h4"${h4id("urban")}>城市设施（2024）</h4>${rows.join("")}` : "";
}

// statRow 式对照小块(供 vitalityHtml 用)
function statRowCmp(v, nv, fmt) {
  if (nv == null || !nv) return "";
  const ratio = v / nv;
  const cls = Math.abs(ratio - 1) < 0.03 ? "" : ratio > 1 ? "good" : "bad";
  const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
  return `<span class="cmp ${cls}">${arrow} 全国 ${fmt ? fmt(nv) : Math.round(nv).toLocaleString("zh-CN")}</span>`;
}

// 小节锚点:h4 生成 id,顶部 chips 点击滚动(h4 id 前缀)
const SEC_PREFIX = "yb-sec-";
function anchorChips(defs) {
  return `<div class="sp-nav" role="tablist" aria-label="年鉴指标小节">${defs.map(([id, label]) =>
    `<button type="button" role="tab" data-goto="${SEC_PREFIX}${id}">${esc(label)}</button>`).join("")}</div>`;
}
function wireAnchors(host) {
  host?.querySelectorAll("[data-goto]").forEach((b) => {
    b.onclick = () => {
      const t = host?.querySelector(`#${b.dataset.goto}`);
      t?.scrollIntoView({ block: "start", behavior: "smooth" });
      host?.querySelectorAll("[data-goto]").forEach((x) => x.classList.toggle("on", x === b));
    };
  });
}
const h4id = (id) => ` id="${SEC_PREFIX}${id}"`;

// 十年走势(年鉴真实序列)
function trendHtml(st, ctx) {
  if (!ctx?.stateSeries || !ctx?.sparklineSVG) return "";
  const name = ctx.stateName || st.name;
  const defs = [
    ["population", "人口", "pop", "#c9a45c"],
    ["income", "居民收入", "income", "#9fd76a"],
    ["electricity", "用电量", "electricity", "#7aa0c9"],
    ["consumption", "消费支出", "consumption", "#c96a6a"],
  ];
  const rows = defs.map(([sid, label, ic, color]) => {
    const vals = ctx.stateSeries(name, sid);
    const spark = ctx.sparklineSVG(vals, { color });
    if (!spark) return "";
    const ys = Object.keys(vals).sort();
    // 复合增长率 CAGR = (末年/首年)^(1/年数) - 1(跳过空年份,按实际跨度算)
    const pairs = ys.map((y) => [y, vals[y]]).filter(([, v]) => v != null && Number.isFinite(v) && v > 0);
    let cagrTxt = "";
    if (pairs.length >= 2) {
      const [y0, v0] = pairs[0];
      const [y1, v1] = pairs[pairs.length - 1];
      const span = Number(y1) - Number(y0);
      if (span > 0 && v0 > 0) {
        const cagr = Math.pow(v1 / v0, 1 / span) - 1;
        const cls = cagr >= 0 ? "good" : "bad";
        cagrTxt = `<span class="cmp ${cls}">${cagr >= 0 ? "▲" : "▼"}${Math.abs(cagr * 100).toFixed(1)}%/年</span>`;
      }
    }
    return `<div class="yb-trend-row"><span>${icon(ic, "•", { size: 12 })}${esc(label)}</span>${spark}<span class="muted">${ys[0]}–${ys[ys.length - 1]}</span>${cagrTxt}</div>`;
  }).filter(Boolean);
  if (!rows.length) return "";
  return `<h4 class="sp-h4"${h4id("trend")}>十年走势（年鉴真实序列）</h4><div class="yb-trend">${rows.join("")}
    <p class="cv-note" style="font-size:11px">序列来自《中国统计年鉴 2025》多年份表；未收录年份不连线、不推算。▲%/年 = 复合增长率(CAGR)。</p></div>`;
}

export function yearbookSection(st, n, ctx) {
  const any = st.median_income != null || st.employed != null ||
    st.age_dependency != null || st.education || st.unemployment_insured != null ||
    st.population_2024 != null || st.industry_gdp || st.edu_schools || st.health ||
    st.housing_invest != null || st.online_retail || st.fiscal_in != null ||
    st.trade_total != null || st.electricity_2024 != null || st.consumption_pc != null ||
    st.patents_granted != null || st.city_facility;
  if (!any) {
    return `<p class="muted">本省不在《中国统计年鉴 2025》省级表中（港澳台），相关指标未列。</p>${gdpRow(st)}`;
  }
  const parts = [];
  if (st.median_income != null) {
    parts.push(statRow("l-income", "💵", "居民人均可支配收入（2024）",
      st.median_income, n.median_income, (x) => `¥${Math.round(x).toLocaleString("zh-CN")}`, true));
  }
  if (st.population_2024 != null) {
    const chg = st.population_change;
    const chgTxt = chg == null ? "" : `<span class="cmp ${chg >= 0 ? "good" : "bad"}">${
      chg >= 0 ? "▲" : "▼"} ${Math.abs(chg * 100).toFixed(1)}% <small>2020→2024</small></span>`;
    parts.push(`<div class="stat-row"><span class="sl">${icon("pop", "👥", { size: 14 })}年末常住人口（2024）</span>`
      + `<span><b>${wan(st.population_2024)}</b>${chgTxt}</span></div>`);
  }
  if (st.employed != null) {
    parts.push(`<div class="stat-row"><span class="sl">${icon("pop", "👥", { size: 14 })}就业人员（2024 年底）</span><span><b>${wan(st.employed)}</b>${
      st.employed_urban != null ? `<span class="cmp">城镇 ${wan(st.employed_urban)}</span>` : ""}</span></div>`);
  }
  if (st.housing_invest != null) {
    parts.push(`<div class="stat-row" title="房地产开发企业完成投资(19-14 表,各规模项目求和):城镇化的资本开支;与 GDP 之比过高提示对地产依赖。"><span class="sl">${icon("l-home", "🏘️", { size: 14 })}房地产开发投资（2024）</span>`
      + `<span><b>${renminbi(st.housing_invest)}</b>${st.gdp ? `<span class="cmp">占 GDP ${pct(st.housing_invest / st.gdp, 1)}</span>` : ""}</span></div>`);
  }
  if (st.unemployment_insured != null) {
    parts.push(`<div class="stat-row"><span class="sl">${icon("shield", "🛡️", { size: 14 })}失业保险参保（2024 年底）</span><span><b>${wan(st.unemployment_insured)}</b></span></div>`);
  }
  if (st.online_retail && st.online_retail.total != null) {
    const g = st.online_retail.growth;
    parts.push(`<div class="stat-row" title="网上零售额(15-13 表):电商与数字消费规模;实物商品口径更纯。全国 15.2 万亿元。"><span class="sl">${icon(null, "🛒", { size: 14 })}网上零售额（2024）</span>`
      + `<span><b>${renminbi(st.online_retail.total)}</b>${
        g != null ? `<span class="cmp ${g >= 0 ? "good" : "bad"}">${g >= 0 ? "▲" : "▼"} ${Math.abs(g * 100).toFixed(1)}%</span>` : ""}`
      + `${st.online_retail.goods != null ? `<span class="cmp">实物 ${renminbi(st.online_retail.goods)}</span>` : ""}</span></div>`);
  }
  if (st.age_dependency != null) {
    parts.push(`<div class="stat-row"><span class="sl">${icon("old", "👵", { size: 14 })}总抚养比（2024）</span><span><b>${(st.age_dependency * 100).toFixed(1)}%</b>${
      st.age_old != null ? `<span class="cmp">老年抚养 ${pct(st.age_old, 1)}</span>` : ""}</span></div>`);
  }
  const NAV = [
    ["econ", "经济与行业"], ["emp", "就业"], ["income", "收入来源"],
    ["fiscal", "财政对外"], ["vital", "产业活力"], ["cons", "消费城乡"],
    ["edu", "教育构成"], ["school", "在校生"], ["health", "医疗"], ["urban", "城市设施"], ["trend", "十年走势"],
  ];
  return `${anchorChips(NAV)}${parts.join("")}${industryGdpHtml(st)}${fiscalTradeHtml(st)}${vitalityHtml(st, n)}${industrySplitHtml(st)}${incomeSourceHtml(st)}${consumptionHtml(st, n)}${educationHtml(st)}${eduSchoolsHtml(st)}${healthHtml(st)}${cityFacilityHtml(st)}${trendHtml(st, ctx)}${gdpRow(st)}`;
}

export { wireAnchors };

export const YEARBOOK_SOURCE = YB_SRC;
