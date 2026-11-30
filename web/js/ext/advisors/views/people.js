// People advisor (中国版): 人口增长（2024→2025 初核）、2020→2024 人口变化（年鉴 2-5）、
// 各省抚养比（2-11）、城市估算人口密度排行。美国 ACS/PEP/县级段已移除——缺数据不编数。
import { fin } from "../core/util.js";
import { pct, int, signedPct, count3 } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { section, tiles, segmented, mapPicker, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { growthLens } from "../core/lenses.js";

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros } = data.levels;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "全国人口（七普 2020）", value: count3(n.population), sub: "大陆口径,不含港澳台" },
    { label: "全国年末人口（2024）", value: n.population_2024 != null ? count3(n.population_2024) : "–", sub: "年鉴 2-5" },
    { label: "地级行政区", value: int(metros.rows.length), sub: "378 城入图" },
  ]));

  // --- 地图:默认按省人口变化着色 ---------------------------------------------------------------------------------
  let gLevel = "chg";
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: "chg",
    options: [
      { value: "chg", label: "人口变化 2020→24", lens: () => chgLens() },
      { value: "growth", label: "GDP 增速 2024→25", lens: () => growthLens(data, "states") },
      { value: "terrain", label: "Terrain", lens: () => null },
    ],
  });
  function chgLens() {
    const lens = app.lensById?.get("age");
    return null; // 人口变化无现成 lens:省级以排行表呈现,地图保持地形
  }

  // --- 人口增长（2024→2025 初核,省级） --------------------------------------------------------------------------
  const gBody = section(el, { title: "GDP 增速（2024→2025 初核）", note: "各省 2025 年初步核算的名义增速（维基整理自统计局公报）。台湾原表未列。悬停点亮地图,点击打开省份。" });
  const gHost = document.createElement("div");
  gBody.appendChild(gHost);
  barList(gHost, {
    rank: true, ariaLabel: "各省 GDP 增速", maxHeight: 300,
    rows: states.rows.filter((r) => fin(r.v.growth))
      .sort((a, b) => b.v.growth - a.v.growth)
      .map((r) => ({ key: r.key, label: r.name, sub: r.sub, value: r.v.growth, text: signedPct(r.v.growth), tone: r.v.growth >= 0 ? "good" : "bad", row: r })),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });

  // --- 2020→2024 人口变化（年鉴 2-5） --------------------------------------------------------------------------
  const cBody = section(el, { title: "谁在增长,谁在收缩（2020→2024）", note: "各省年末常住人口四年变化（年鉴 2-5,万人口径）。正 = 人口流入省（广东/浙江等）;负 = 人口流出省（东北三省最典型）。城市选址与楼市长期需求跟人走——这张表就是「人往哪去」的直接答案。悬停点亮地图,点击打开省份。" });
  const cHost = document.createElement("div");
  segmented(cBody, { label: "范围", value: "chg", options: [{ value: "chg", label: "省级（31 省）" }], onChange: () => {} });
  cBody.appendChild(cHost);
  const chgRows = states.rows
    .filter((r) => fin(r.v.population_change))
    .sort((a, b) => b.v.population_change - a.v.population_change);
  barList(cHost, {
    rank: true, diverging: true, ariaLabel: "2020→2024 人口变化排行", maxHeight: 360,
    rows: chgRows.map((r) => ({
      key: r.key, label: r.name, sub: r.sub,
      value: r.v.population_change, text: signedPct(r.v.population_change),
      tone: r.v.population_change >= 0 ? "good" : "bad", row: r,
    })),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });
  cHost.insertAdjacentHTML("beforeend", `<p class="adv-note">城市级行政边界四年不变,但人口每年抽样口径不同;人口变化按省列出更可靠。城市间流动见「对比」与 GDP 气泡图。</p>`);

  // --- 各省抚养比（年鉴 2-11） ----------------------------------------------------------------------------------
  const aBody = section(el, { title: "抚养比与老龄化", note: "总抚养比 =（少儿+老人）÷ 劳动年龄人口;老年抚养比单列。越高说明抚养压力越大——东北与川渝湘高,广东最低（年轻移民流入）。悬停点亮地图,点击打开省份。" });
  const aHost = document.createElement("div");
  aBody.appendChild(aHost);
  barList(aHost, {
    rank: true, ariaLabel: "各省总抚养比排行", maxHeight: 320,
    rows: states.rows.filter((r) => fin(r.v.age_dependency))
      .sort((a, b) => b.v.age_dependency - a.v.age_dependency)
      .map((r) => ({
        key: r.key, label: r.name, sub: r.v.age_old != null ? `老年 ${pct(r.v.age_old, 1)}` : r.sub,
        value: r.v.age_dependency, text: pct(r.v.age_dependency, 1), row: r,
      })),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });

  // --- 城市人口密度（估算,全部城市） ----------------------------------------------------------------------------
  const dBody = section(el, { title: "城市有多挤（估算人口密度）", note: "七普市域人口 ÷ 格网邻近分配影响区面积（单格约 1,624 km²,估算口径）。密度是紧凑度的代理:越高说明建成区相对行政边界越满。深圳/上海/东莞为全国前列。悬停点亮地图,点击打开城市。" });
  const dHost = document.createElement("div");
  segmented(dBody, { label: "范围", value: "hi", options: [{ value: "hi", label: "最挤 12 城" }, { value: "lo", label: "最疏 12 城" }], onChange: (v) => { drawD(v); } });
  dBody.appendChild(dHost);
  const dRows = metros.rows.filter((r) => fin(r.v.density_est));
  function drawD(mode) {
    dHost.innerHTML = "";
    const asc = mode === "lo";
    const list = topBy(dRows, (r) => r.v.density_est, { n: 12, asc });
    barList(dHost, {
      rank: true, ariaLabel: "城市人口密度排行",
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: x.r.sub, value: x.v.density_est, text: `${int(x.v.density_est)} /km²`, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
      onClick: (r) => metros.focus(r.row),
    });
  }
  drawD("hi");

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [], [
    "全国年末人口与省级变化:国家统计局《中国统计年鉴 2025》表 2-5(万人,2024);抚养比:表 2-11(抽样,%)。",
    "GDP 增速:2025 年初步核算(维基整理自统计局公报,省级)。",
    "城市人口密度:估算口径——七普市域人口 ÷ 格网邻近分配影响区面积;非官方建成区密度。",
  ]));

  return {
    onMapHover() {},
    onEscape() { return false; },
  };
}
