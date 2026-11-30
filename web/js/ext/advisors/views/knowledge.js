// Knowledge advisor (中国版): 教育与科教——各省受教育构成（2-13）、四级在校生（21 章）、
// 36 城高校在校生（25-2）。美国 ACS 学位/宽带段已移除——缺数据不编数。
import { esc, fin } from "../core/util.js";
import { money, pct, int } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const { states, metros } = data.levels;

  const college = states.rows.map((r) => ({ r, v: r.v.edu_schools?.college ?? null })).filter((x) => fin(x.v));
  const collegeTotal = college.reduce((a, x) => a + x.v, 0);
  const univ = states.rows.filter((r) => fin(r.v.education?.university) || fin(r.v.education?.graduate));
  const univShare = (r) => (r.v.education?.university ?? 0) + (r.v.education?.graduate ?? 0);

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "高校本专科在校生（31 省）", value: collegeTotal ? `${(collegeTotal / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 0 })} 万` : "–", sub: "年鉴 21-14,2024" },
    { label: "大学及以上占比（全国）", value: "–", sub: "待 2-13 全国行接入" },
    { label: "有高校数据的城市", value: int(metros.rows.filter((r) => fin(r.v.yb?.college_students)).length), sub: "年鉴 25-2,36 城" },
  ]));

  // --- 各省高教规模 --------------------------------------------------------------------------------------------
  const cBody = section(el, { title: "各省高教规模", note: "普通本专科在校生（年鉴 21-14,2024）:高教资源的省际分布——省会城市集中全省高校,故省内对比时注意口径。悬停点亮地图,点击打开省份。" });
  barList(cBody, {
    rank: true, ariaLabel: "各省高校在校生排行", maxHeight: 300,
    rows: college.sort((a, b) => b.v - a.v).map((x) => ({
      key: x.r.key, label: x.r.name, sub: x.r.sub,
      value: x.v, text: `${(x.v / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万`, row: x.r,
    })),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });

  // --- 大学及以上占比排行（2-13 抽样构成） ----------------------------------------------------------------------
  const uBody = section(el, { title: "大学及以上占比排行", note: "6 岁及以上常住人口中大学专科及以上的占比（年鉴 2-13,2024 抽样）——人力资本存量;北京/上海领先,与高教户籍迁入相关。悬停点亮地图,点击打开省份。" });
  barList(uBody, {
    rank: true, ariaLabel: "大学及以上占比排行", maxHeight: 300,
    rows: univ.map((r) => ({ key: r.key, label: r.name, sub: r.sub, value: univShare(r), text: pct(univShare(r), 1), row: r }))
      .sort((a, b) => b.value - a.value),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });

  // --- 城市 36 城高校在校生 ------------------------------------------------------------------------------------
  const mBody = section(el, { title: "城市高校在校生排行（36 城）", note: "普通本专科在校生（年鉴 25-2,含市辖县）:大学生在哪上学,毕业后大概率在哪就业——人才first求职城市。点击打开城市。" });
  const mRows = metros.rows
    .map((r) => ({ r, v: r.v.yb?.college_students ?? null }))
    .filter((x) => fin(x.v))
    .sort((a, b) => b.v - a.v);
  const table = createTable(mBody, {
    caption: "城市高校在校生排行", rank: true, maxHeight: 320, rows: mRows.map((x) => x.r),
    columns: [
      { key: "name", label: "城市", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "students", label: "在校生", value: (r) => r.v.yb?.college_students, text: (r) => (r.v.yb?.college_students != null ? `${(r.v.yb.college_students / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万` : "–") },
      { key: "per", label: "每万人在校生", value: (r) => (r.v.yb?.college_students != null && r.v.population ? r.v.yb.college_students / r.v.population * 1e4 : null), text: (r) => (r.v.yb?.college_students != null && r.v.population ? `${(r.v.yb.college_students / r.v.population * 1e4).toFixed(0)}` : "–") },
      { key: "gdp", label: "GDP", value: (r) => r.v.gdp, text: (r) => (r.v.gdp != null ? money(r.v.gdp) : "–") },
    ],
    sort: { key: "students", dir: "desc" },
    onHover: (r) => link.hover(r ? rowsHighlight(metros, [r]) : null),
    onClick: (r) => metros.focus(r),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [], [
    "各省在校生:国家统计局《中国统计年鉴 2025》表 21-14(普通、职业本专科,2024,人)。",
    "受教育构成:表 2-13(6 岁及以上抽样,2024);城市高校在校生:表 25-2(36 城,含市辖县)。",
    "教育与收入的关系见「富足与住房」——所在省收入对照。",
  ]));

  return {
    onMapHover() {},
    onEscape() { return false; },
  };
}
