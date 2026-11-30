// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "能源", mineral: "矿产", agri: "农业" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "关于本地图": () => `
      ${h2("pedia", "📖", "关于本地图")}
      <p>这是真实的中华人民共和国，被画成一幅策略游戏地图。没有任何东西是虚构的：每个地块、每座城市、每个数字都来自公开数据，出处逐条列在<i>数据来源</i>页。</p>
      <h4>它是怎么做的</h4>
      <p>中国疆域经等积圆锥投影（Albers，双标准纬线 25°N/47°N，中央经线 105°E）后切分为 ${data.world.grid.cols}×${data.world.grid.rows}
      个六边形格，每格对角约 ${data.world.grid.radius * 2} km。每个格归属于其中心点下方的省级行政区。地形来自格内的高程采样点。</p>
      <p><b>城市</b>是 2020 年第七次全国人口普查口径的地级行政区（leiii/census 整理），取市域边界质心落格。其人口为整个市域的常住人口，而非仅城区。
      经济字段（GDP、收入、行业就业）尚待接入统计年鉴，未接入的字段一律显示“–”，绝不以 0 代替未知。</p>
      <h4>南海诸岛</h4>
      <p>西沙、中沙、南沙群岛（海南省三沙市）及曾母暗沙（中国领土最南端）以 17 个示意格绘制：主要岛礁按公开地理坐标落格，
      归属海南省。受 25 km 格网所限，一格代表一组岛礁（如太平岛与其邻近沙洲）；岛礁海拔为近似值，周边海域以海岸色示意。
      九段线（南海断续线）未绘制，国界与省界画法以自然资源部标准地图为准。</p>
      <h4>操作</h4>
      <p>拖动或方向键 / WASD 平移 · 滚轮、+/– 或双击缩放 · 点击城市或省份打开面板 ·
      / 或 Ctrl+K 搜索 · L 切换视角 · R 显示或隐藏资源 · ? 查看全部快捷键 · Esc 关闭。</p>
      <p>地址栏始终保存着当前视图的链接（视角、选中和镜头）；用<i>分享</i>复制链接或下载图片。</p>
      <p class="muted">本图为示意性可视化，非标准地图。国界与省界画法以自然资源部标准地图为准（数据源为 GADM 学术数据，台湾省按省级行政区绘制）。</p>`,
    产出: () => `
      ${h2("y-production", "⚙️", "产出")}
      <p>《文明》式产出对映到真实统计。按就业计的产出统计的是<i>居民</i>中在某行业就业的人数（按居住地而非工作地）。<b>金币 = GDP</b>：全年产出，按工作发生地统计。</p>
      <p class="muted">货币口径：数据以美元存储；中文界面显示的人民币数值按 2025 年均汇率 7.1429 折算（2024 年城市数据原表汇率为 7.1217，折算差异 &lt;0.5%）；英文界面显示美元。</p>
      <p class="muted">产出数值体系（粮食/生产力/科技/文化）尚待接入分行业就业数据；金币 = GDP 已覆盖 312/378 城（2024）。</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}${y.key === "gold" ? " (GDP)" : ""}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>统计年鉴指标（2024）· 九维度</h4>
      <p>省份面板展示国家统计局《中国统计年鉴 2025》（Excel 版 18 张表）覆盖的<b>九个维度</b>，31 省大陆全覆盖：</p>
      <table>
        <tr><td>① 人口</td><td>2024 年末人口、2020→24 变化、总/老年抚养比</td><td>2-5 / 2-11</td></tr>
        <tr><td>② 经济</td><td>GDP（2025 初核 + 年鉴核实数）、分行业增加值九行业占比</td><td>3-9 / wiki_gdp</td></tr>
        <tr><td>③ 收入</td><td>人均可支配收入、来源构成（工资/经营/财产/转移）</td><td>6-18 / 6-19</td></tr>
        <tr><td>④ 就业</td><td>三产就业构成、城镇就业、失业保险参保</td><td>4-3 / 24-28</td></tr>
        <tr><td>⑤ 教育</td><td>受教育构成、本专科/高中/初中/小学在校生</td><td>2-13 / 21 章</td></tr>
        <tr><td>⑥ 医疗</td><td>病床使用率、平均住院日、年诊疗人次</td><td>22-8 / 22-9</td></tr>
        <tr><td>⑦ 房地产</td><td>开发投资 + 占 GDP 比、35 城均价/销售/施工</td><td>19-14 / 19-16</td></tr>
        <tr><td>⑧ 数字经济</td><td>网上零售额 + 增速</td><td>15-13</td></tr>
        <tr><td>⑨ 城市画像</td><td>36 城三产结构、财政、存款、社零、外贸、医疗、高校生</td><td>25-2</td></tr>
      </table>
      <p class="muted">港澳台不在省级表中，如实显示"年鉴未列"。城市级分行业就业待《中国城市统计年鉴》电子版接入。</p>`,
    省份: () => `
      ${h2("terrain", "🗺️", "省份")}
      <p>点击任意没有城市的陆地格即可打开其省份面板。省级 GDP（${esc(data.nation.gdp_vintage || "2025 初步核算")}）与统计年鉴指标（2024 年口径）已接入；收入为全省居民人均值，乡村同样计入。城市级收入/行业就业仍待城市统计年鉴。</p>
      <p><b>排名</b>（“第 3 / 共 34”）在图中 34 个省级行政区之间比较，1 为最大。澳门因面积不足一个六边形格（25 km）暂无归属格；香港在图中有 1 个陆地格。</p>
      ${data.states ? "" : `<p class="muted">当前数据版本没有 states.json，省面板只显示名称与城市列表。</p>`}`,
    地形: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "地形")}
      <p>每个格取其内部 ETOPO1 高程采样（约 9 km 间距）的均值。地形等级由这些采样点的平均高程与起伏度（标准差）决定；阴影来自与相邻格的高差，光源在左上（西北）。</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} 地表覆盖</h4>
      ${hasCover
        ? `<p>每个格的底色是其占优的地表覆盖类型。小符号表示构成比例。</p>
            <table>${t.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">当前数据版本尚未接入地表覆盖层（计划接入 ESA CCI 300 m 或 GlobeLand30），陆地暂按高程着色。</p>`}
      <h4>地形等级</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} 水域</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>边界之外</h4>
      <p class="muted">邻国陆地（俄罗斯、蒙古、中亚、南亚、东南亚各国）以浅雾显示：仅作地理语境，未详细绘制。</p>`;
    },
    视角: () => `
      ${h2("layers", "▤", "视角")}
      <p class="muted">县级视角层（收入、教育、贫困等涂色地图）尚待接入中国统计数据（lenses.json 未生成）。</p>
      <p>视角按单一指标为地图重新着色。图例显示每个取值区间内的格数，悬停或拖动图例可在地图上只显示该区间。</p>`,
    电力系统: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⚡", "电力系统")}<p class="muted">当前数据版本没有电力资源层（电厂、电网等，计划 P2 接入）。</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⚡", "电力系统")}
      <p>电力系统在其实际所在的地块上标记全国最大的电厂,并叠加特高压电网线路。只显示有意义的点位：每类的入选阈值见其描述。缩小视图时每格只显示其最高排名的资源,放大可看更多。按 <b>R</b> 显示或隐藏。</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>类型</th><th>入选标准</th><th>点位</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">数值单位 ${esc(t.unit)}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">数据来源：${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    数据来源: () => `
      ${h2("pedia", "📖", "数据来源")}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">主页</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>`).join("")}`,
  };

  const show = (name) => {
    if (!pages[name]) name = "关于本地图";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">年鉴</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "关于本地图") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
