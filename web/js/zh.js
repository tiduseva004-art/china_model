// zh.js — 运行时中英双语切换层（core UI）。
// 原理：不改任何原有模块；开启时把 DOM 里的固定英文界面文案替换为中文（记录原文），
// 用 MutationObserver 跟踪动态生成的面板/弹窗/菜单/提示；关闭时整体还原英文。
// 数据本身（省名、城市名、产业名、数值）不受影响。
// 顶栏“中/EN”按钮切换；?lang=en 强制英文；localStorage(china_model-lang) 记住选择（旧键 usaciv-lang 自动迁移）。

const params = new URLSearchParams(location.search);
// 旧键 usaciv-lang → china_model-lang 迁移：旧键有值就搬到新键。
if (!localStorage.getItem("china_model-lang") && localStorage.getItem("usaciv-lang")) {
  localStorage.setItem("china_model-lang", localStorage.getItem("usaciv-lang"));
}
let LANG_ON = params.get("lang") !== "en" && localStorage.getItem("china_model-lang") !== "en";
const TITLE_ZH = "china_model —— 策略游戏视角下的中国";
const TITLE_EN = "china_model — China as a strategy game";
if (document.title === TITLE_EN) document.title = TITLE_ZH;

import { ADVISOR_DICT, ADVISOR_RULES } from "./zh-advisors.js";

  // ---------- 词典（精确匹配，翻译文本节点与 title/placeholder/aria-label/alt 属性） ----------
  const DICT = {
    // 顶栏与通用
    "United States": "全国",
    "Turn": "回合",
    "Food": "粮食",
    "Production": "生产力",
    "Gold": "金币",
    "Gross domestic product per year, counted where the work is done (2025 preliminary). Excludes Taiwan (not in the source table). CNY figures (Chinese UI) are converted at the 2025 average rate 7.1429; the 2024 city data used 7.1217 (<0.5% difference).":
      "全年地区生产总值，按工作发生地统计（2025 年初步核算）。不含台湾（原表未列）。中文界面的人民币数值按 2025 年均汇率 7.1429 折算；2024 年城市数据原表汇率为 7.1217（差异 <0.5%）。",
    "Gold (GDP)": "金币（GDP）",
    "Science": "科技",
    "Culture": "文化",
    "Population": "人口",
    "Unemployment": "失业",
    "Unemployment rate": "失业率",
    "Advisors": "顾问",
    "Almanac": "年鉴",
    "Explorer": "探索器",
    "Province": "省",
    "City": "城市",
    "Close": "关闭",
    "Close (Esc)": "关闭（Esc）",
    "Close panel (Esc)": "关闭面板（Esc）",
    "Close the Almanac": "关闭年鉴",
    "Close help": "关闭帮助",
    "Share this view": "分享当前视图",
    "Copy link": "复制链接",
    "Link copied": "链接已复制",
    "Link copied to the clipboard": "链接已复制到剪贴板",
    "Copy this link:": "复制此链接：",
    "Download image": "下载图片",
    "Drawing the map…": "正在绘制地图…",
    "Could not create the image in this browser.": "此浏览器无法生成图片。",
    "Search cities & states": "搜索城市与省份",
    "Search cities and states (/ or Ctrl K)": "搜索城市与省份（/ 或 Ctrl K）",
    "Search": "搜索",
    "Press / or Ctrl K to search": "按 / 或 Ctrl K 进行搜索",
    "Link to this view": "指向当前视图的链接",
    "Map layers": "地图图层",
    "Map layers: roads, rail, military and more": "地图图层：公路、铁路、军事等",
    "All advisors": "全部顾问",
    "Close the advisors (Esc)": "关闭顾问（Esc）",
    "Close report (Esc)": "关闭报告（Esc）",
    "Ranking": "排名",
    "Close lens picker": "关闭视角选择器",
    "Base map": "基础地图",
    "Show the full legend": "显示完整图例",
    "Turn the lens off (back to terrain)": "关闭视角（回到地形）",
    "Back to terrain": "回到地形",
    "Click a category to show only it": "点击类别可仅显示该类",
    "Surveying the land…": "正在勘测国土…",
    "Keyboard and mouse help": "键鼠操作帮助",
    "Help (?)": "帮助（?）",
    "What every number means and where it comes from": "每个数字的含义与出处",
    "National yields": "全国产出",
    "Minimap: click to jump": "小地图：点击跳转",
    "Show the minimap": "显示小地图",
    "Show or hide resources": "显示或隐藏资源",
    "Show or hide resources on tiles (R)": "显示或隐藏电力系统（R 键）",
    "Share: copy a link or download an image": "分享：复制链接或下载图片",
    "Details": "详情",
    "Choose a lens": "选择视角",
    "Lens legend": "视角图例",
    "Map lenses": "地图视角",
    "Map": "地图",
    "Controls": "操作指南",
    "Lens": "视角",
    "Lenses": "视角",
    "Share": "分享",
    "YOUR COUNCIL": "你的内阁",
    "Each advisor opens a dashboard on one part of the real economy. Hover anything to see it on the map; hover the map to find it in the charts; click to drill in.": "每位顾问打开真实经济某一侧面的仪表盘。悬停任意内容可在地图上定位；悬停地图可在图表中找到；点击可逐层下钻。",
    "Resources": "电力系统",
    "Overview": "概览",
    "Industry": "产业",
    "Budget & livelihood": "财政民生",
    "Public services": "公共服务",
    "Compare": "对比",
    "Power plants and the UHV grid (R key)": "电厂与特高压电网（R 键）",
    "Terrain": "地形",

    // 帮助对话框
    "Move": "移动",
    "Explore": "探索",
    "Panels": "面板",
    "Drag": "拖动",
    "Scroll": "滚轮",
    "Double-click": "双击",
    "Two fingers": "双指",
    "Minimap": "小地图",
    "Click city": "点击城市",
    "Click land": "点击陆地",
    "Legend": "图例",
    "Pan the map": "拖动平移地图",
    "Zoom in and out": "放大与缩小",
    "Zoom in on a spot": "放大到某处",
    "Pinch to zoom, drag to pan (touch)": "双指缩放、拖动平移（触屏）",
    "Click or drag to jump": "点击或拖动以跳转",
    "Open the city screen": "打开城市界面",
    "Open that state": "打开该省",
    "Search cities and states": "搜索城市与省份",
    "Next / previous lens": "下一个 / 上一个视角",
    "Hover or drag the scale to show only that range": "悬停或拖动刻度，仅显示该区间",
    "This help": "本帮助",
    "Close help, search, Almanac, then the panel": "依次关闭帮助、搜索、年鉴，再关闭面板",

    // 城市面板 / 省面板
    "Yields": "产出",
    "Yields · rank among provinces": "产出 · 省内排名",
    "Amenities & Housing": "宜居度与住房",
    "Districts · where people work": "分区 · 就业分布",
    "Top industries · where people work": "主要产业 · 就业分布",
    "Biggest cities": "最大城市",
    "No cities in this province's data.": "该省数据中暂无城市。",
    "Province statistics are not in this data build (states.json is missing).": "此数据构建版本不含省级统计（缺少 states.json）。",
    "National capital": "首都",
    "Median household income": "家庭收入中位数",
    "Median home value": "房价中位数",
    "Median gross rent / mo": "月租金中位数",
    "Rent ÷ income": "租金收入比",
    "No industry data.": "暂无行业数据。",
    "These are residents' industries (ACS). The metro's specialised districts, from jobs counted at employers (BLS QCEW), are in the City View. DISTRICTS ›":
    "以上为居民就业行业（普查口径）。城市的专业化分区（按就业单位的行业统计）见城市视图。分区 ›",
    "people": "人口",
    "employed": "就业",

    // 地图图层开关（Map 菜单）
    "Roads": "公路",
    "Railroads": "铁路",
    "Ports & airports": "港口与机场",
    "Military": "军事",
    "Wonders": "奇观",
    "Trade routes": "贸易路线",
    "Freeways and trunk highways (Natural Earth, as map art)": "高速公路与干线公路（Natural Earth，示意画法）",
    "Main and secondary rail lines (Natural Earth, as map art)": "主线与次级铁路（Natural Earth，示意画法）",
    "China's busiest container ports (2025) and airports (2025)": "中国最繁忙的集装箱港口与机场（2025 年）",
    "DoD installations as forts, the largest ranges as restricted ground": "国防部设施绘制为要塞，最大训练场绘制为禁区",
    "Most-visited parks, top research universities and curated landmarks": "到访最多的国家公园、顶尖研究型大学与精选地标",
    "The 40 largest freight flows between states (FAF5 estimates)": "省际间最大的 40 条货运流（FAF5 估算）",

    // 视角（lens）名称
    "Income": "收入",
    "Home value": "房价",
    "Poverty": "贫困率",
    "Median age": "年龄中位数",
    "Born abroad": "外国出生",
    "Degrees": "本科学历",
    "Broadband": "宽带",
    "Commute": "通勤",
    "Homeowners": "自有住房",
    "Uninsured": "无医保",
    "Forest": "森林",
    "Farmland": "农田",
    "Built-up": "建成区",
    "Faith": "宗教",
    "Largest tradition": "最大教派",
    "Wellbeing": "健康",
    "Disasters": "灾害",
    "Veterans": "退役军人",

    // 顾问
    "Energy & Resources": "能源与资源",
    "Minister of Power": "能源大臣",
    "Where the power comes from, and what lies underground.": "电力从何而来，地下蕴藏什么。",
    "Economy": "经济",
    "Treasurer": "财政大臣",
    "Who makes what: GDP by industry and the metros that lead it.": "谁在生产什么：分行业 GDP 与领跑的城市。",
    "People": "人口",
    "Keeper of the Census": "户籍大臣",
    "Where people live, where they are moving, how old and how new.": "人们住在哪、迁往哪，年龄结构与移民来源。",
    "Prosperity & Housing": "富足与住房",
    "Incomes, home prices, population density and the province context.": "收入、房价、人口密度与所在省背景。",
    "Each province's share of the map and who works the land.": "各省在地图上的陆地份额，与谁在务农。",
    "Steward of the Hearth": "民生大臣",
    "Incomes, home prices, rents and who is being left behind.": "收入、房价、租金，以及谁被落在后面。",
    "Knowledge": "知识",
    "Royal Scholar": "皇家学士",
    "Degrees, broadband and the science workforce.": "学历、宽带与科研劳动力。",
    "Land": "土地",
    "Surveyor General": "勘测总长",
    "Forest, farmland, desert and city: what covers the country.": "森林、农田、荒漠与城市：国土的地表覆盖。",
    "General": "将军",
    "Bases and ranges, troops and defense dollars by state, and where veterans live.": "基地与训练场、各省驻军与国防开支，以及退役军人的分布。",
    "Commerce": "商业",
    "Master of Trade": "贸易大臣",
    "The great freight routes between metros, and the busiest ports and airports.": "城市之间的货运干道，以及最繁忙的港口与机场。",
    "Keeper of Wonders": "奇观守护者",
    "Wonders of the land, faith and wellbeing, and the disasters places endure.": "大地奇观、信仰与健康，以及各地经受的灾害。",
    "Cartographer": "制图师",
    "Slice and dice every number: any level, any columns, any chart.": "任意切分每个数字：任意层级、任意列、任意图表。",
    "Advisors: explore the data behind the map": "顾问：探索地图背后的数据",
    "Wealth and work": "财富与工作",
    "People and land": "人口与土地",
    "Defense": "国防",
    "Your own questions": "自助探索",
    "Provinces": "省级行政区",
    "Cities": "城市",
    "Areas": "区域",
    "Counties": "县",

    // ---- 省面板 / 城市面板补充 ----
    "Data": "数据",
    "Ranks are among the 34 mapped provinces (1 = largest). Almanac ›": "排名为图中 34 个省级行政区之间（1 = 最大）。年鉴 ›",
    "Almanac ›": "年鉴 ›",
    "DISTRICTS ›": "分区 ›",

    // ---- City View（城市视图）----
    "CITY VIEW · METROPOLITAN AREA": "城市视图 · 市域",
    "CITIZENS": "市民",
    "DISTRICTS": "分区",
    "WORKFORCE": "劳动力",
    "COMPARE": "对比",
    "GDP": "GDP",
    "METRO": "城市",
    "GDP PER PERSON": "人均 GDP",
    "GROWTH": "增长",
    "The citizen mix is not available.": "市民构成数据暂缺。",
    "No yearly estimates for this metro.": "该城市暂无逐年估计。",
    "Census population estimates (July 1, today's metro borders). They differ slightly from the ACS count above.":
      "人口为第七次全国人口普查（2020）口径的市域常住人口，即市域边界下的全部人口。",
    "Employed residents": "就业居民",
    "Median rent / month": "月租金中位数",
    "Rent burden (rent ÷ income)": "租金负担（租金 ÷ 收入）",
    "This metro fits inside one map hex (about 1.6K km²), shown with its city.": "该市域不足一个地图格（约 1,600 km²），与其城市合并显示。",
    "County table not available.": "县表数据暂缺。",
    "District data is not available.": "分区数据暂缺。",
    "SHARE OF U.S. GDP": "占全国 GDP 比重",
    "No industry breakdown for this metro.": "该城市暂无行业细分数据。",
    "BEA GDP by county, current dollars, counted where the work is done; shares are of the metro's total GDP. ×N = the industry's share of GDP compared with its share of U.S. GDP.":
      "GDP 按工作发生地统计（分行业口径待接入统计年鉴）；占比为该城市 GDP 总额中的份额。",
    "No mapped resource sites in this metro. Only large sites are mapped (each type has a size threshold).":
      "该城市暂无已绘制的资源点位（每类资源仅有大中型点位入图）。",
    "The 0 metros closest in population. Click one to open it.": "人口最接近的 0 个城市。点击可打开。",
    "Size & wealth": "规模与财富",
    "Housing & jobs": "住房与就业",
    "Sources: 数据待接入（统计年鉴整理中）; Census population estimates; ACS 5-year county estimates; EIA, MSHA and USGS sites. Ranks are among all 358 metro and micro areas on the map. Almanac ›":
      "数据来源：七普人口（leiii/census）；经济字段待接入统计年鉴。排名为图中全部 358 个地级行政区之间。年鉴 ›",

    // ---- 全国产出报告（顶栏）----
    "National report": "全国报告",
    "NATIONAL REPORT": "全国报告",
    "Leaderboards": "排行榜",
    "Residents (ACS B01003).": "常住人口（2020 年第七次全国人口普查）。",
    "Residents (2020 census).": "常住人口（2020 年第七次全国人口普查）。",
    "LEADERBOARDS": "排行榜",
    "Largest": "最大",
    "Fastest growing": "增长最快",
    "Land area": "国土面积",
    "National land area": "国土面积",
    "About 9.6 million km² of land (including Taiwan, Hong Kong and Macau; MNR figure). Territorial waters are not included.":
      "陆地国土面积约 960 万平方公里（含台湾、香港、澳门；自然资源部口径）。不含内海与领海。",
    "Territorial waters": "海域面积",
    "Claimed internal waters and territorial sea, about 3 million km² (not drawn as territory on this map).":
      "主张的内海与领海约 300 万平方公里（本图未作为领土绘制，渤海等近海以海色显示）。",
    "Provinces": "省级行政区",
    "Province-level divisions on the map (34, including Taiwan, Hong Kong and Macau).":
      "图中 34 个省级行政区（含台湾、香港、澳门）。",
    "Cities": "地级市",
    "Prefecture-level divisions with 2020 census population (leiii/census).":
      "358 个有七普人口的地级行政区（leiii/census 整理）。",
  };
  Object.assign(DICT, ADVISOR_DICT);
  // 大小写不敏感索引（供 CSS 大写标题兜底）
  const DICT_CI = new Map();
  for (const k of Object.keys(DICT)) {
    const lk = k.toLowerCase();
    if (!DICT_CI.has(lk)) DICT_CI.set(lk, DICT[k]);
  }

  // ---------- 句式规则（处理带动态内容的句子） ----------
  const RULES = [
    ...ADVISOR_RULES,
    [/Click for the report\.$/, "点击查看报告。"],
    [/Open the report$/, "打开报告"],
    [/^Source:\s*/, "数据来源："],
    [/^Open\s+(.+)$/, "打开 $1"],
    [/^(.+) lens$/i, "$1视角"],
    // tooltip 前缀里的产出/统计名
    [/^Population:/, "人口："],
    [/^Open\s+CITY VIEW$/i, "打开城市视图"],
    [/^打开\s+city\s+view$/i, "打开城市视图"],
    [/^打开 CITY VIEW$/, "打开城市视图"],
    [/^Open advisor:\s*(.+)$/, "打开顾问：$1"],
    [/^打开 advisor:\s*(.+)$/, (m, g) => "打开顾问：" + (DICT[g] || g)],
    // 面板脚注的中段英文（前缀规则已译，剩余尾巴；不锚定，句中替换）
    [/Ranks are among the (\d+) mapped provinces \(1 = largest\)\./, "排名为图中 $1 个省级行政区之间（1 = 最大）。"],
    [/\(tables C24030[^)]*\)/, "（普查数据表，待中国统计口径接入）"],
    // 顶栏信息型指标的 tooltip（aria-label/title 为整串，需要前缀+句中规则）
    [/^National land area: /, "国土面积："],
    [/^Territorial waters: /, "海域面积："],
    [/^Provinces: /, "省级行政区："],
    [/^Cities: /, "地级市："],
    [/About 9\.6 million km² of land \(including Taiwan, Hong Kong and Macau; MNR figure\)\. Territorial waters are not included\./,
      "陆地国土面积约 960 万平方公里（含台湾、香港、澳门；自然资源部口径）。不含内海与领海。"],
    [/Claimed internal waters and territorial sea, about 3 million km² \(not drawn as territory on this map\)\./,
      "主张的内海与领海约 300 万平方公里（本图未作为领土绘制，渤海等近海以海色显示）。"],
    [/Province-level divisions on the map \(34, including Taiwan, Hong Kong and Macau\)\./,
      "图中 34 个省级行政区（含台湾、香港、澳门）。"],
    [/Prefecture-level divisions with 2020 census population \(leiii\/census\)\./,
      "358 个有七普人口的地级行政区（leiii/census 整理）。"],
    [/Residents \(2020 census\)\./, "常住人口（2020 年第七次全国人口普查）。"],
    [/Unemployed ÷ civilian labour force \(ACS B23025\)\./, "失业人数 ÷ 劳动力（待接入统计口径）。"],
    // money() 的英文大数词（中文模式）
    [/^\$([\d.,]+) trillion$/, "$1 万亿"],
    [/^\$([\d.,]+) billion$/, "$1 十亿"],
    [/^\$([\d.,]+) million$/, "$1 百万"],
    [/\$([\d.,]+) trillion/, "$1 万亿"],
    [/\$([\d.,]+) billion/, "$1 十亿"],
    // GDP 面板碎片
    [/^people · – employed ·$/, "人口 · 就业 –"],
    [/^▲ ([\d.]+)% since (20\d\d)$/, "▲ $1%（自 $2 年）"],
    [/since (20\d\d)$/, "（自 $1 年）"],
    [/GDP: /, "GDP："],
    [/^GDP \((20\d\d)\)$/, "GDP（$1）"],
    [/per person$/, "／人均"],
    [/^(\w{2}) · GADM (.+)$/, "$1 · 行政区划码 $2"],
    [/^MEMBER COUNTIES \((\d+)\)$/i, "所辖区县（$1）"],
    [/^selected\. (.+)$/, "已选中。$1"],
    [/^(.+)\s+selected\.$/, "$1 已选中。"],
    [/^Selection closed\.$/, "已取消选择。"],
    [/^(.+)\s+selected\.\s+$/, "$1（已选中）"],
    [/^(.+)\s+selected\.\s+(.+)$/, "$1（已选中）$2"],
    [/^Infinity% of people$/, "——"],
    [/^No city or state matches (.+)$/, "没有匹配“$1”的城市或省份"],
    [/^产出 rank among metros$/, "产出在城市中的排名"],
    [/^GDP BY INDUSTRY tick = U\.S\. share$/, "分行业 GDP（刻度 = 全国份额）"],
    [/^(.+)\s+rank among metros$/, "$1在城市中的排名"],
    [/^(\d+) cities? closest in population\. Click one to open it\.$/, "人口最接近的 $1 个城市。点击可打开。"],
    [/^· 1 hex$/, "· 1 格"],
    [/^SOURCES?:\s*/i, "数据来源："],
    [/Source: 数据待接入（统计年鉴整理中）/i, "数据待接入（统计年鉴整理中）"],
    [/^people · (.+) employed$/, "人口 · $1 就业"],
    [/^Fastest-growing (.+)$/, (m, g) => "增长最快的" + ({ states: "省份", metros: "城市", counties: "县" }[g] || g)],
    [/^Slowest-growing (.+)$/, (m, g) => "增长最慢的" + ({ states: "省份", metros: "城市", counties: "县" }[g] || g)],
    [/^Shrinking (.+)$/, (m, g) => "收缩中的" + ({ states: "省份", metros: "城市", counties: "县" }[g] || g)],
    [/^Shrinking$/, "收缩中"],
    [/^Slowest growing$/, "增长最慢"],
    [/^These are residents' industries \(ACS\)\. The metro's specialised districts, from jobs counted at employers \(BLS QCEW\), are in the City View\.\s*$/,
      "以上为居民就业行业（普查口径）。城市的专业化分区（按就业单位行业统计）见城市视图。"],
    [/Green ×N = this industry's share of jobs is N× the U\.S\. share\.$/, "绿色 ×N = 该行业就业占比为全国占比的 N 倍。"],
    [/^\(tables [^)]*\)/, "（数据表待中国统计口径接入）"],
    [/^Food:/, "粮食："],
    [/^Production:/, "生产力："],
    [/^Gold \(GDP\):/, "金币（GDP）："],
    [/^Gold:/, "金币："],
    [/^Science:/, "科技："],
    [/^Culture:/, "文化："],
    [/^Unemployment rate:/, "失业率："],
    [/^Unemployment:/, "失业："],
    // 动态拼串的属性与句式（infoPanel 面板 aria-label、图例、地图图层按钮、报告页等）
    [/^State: (.+)$/, "省份：$1"],
    [/^City: (.+)$/, "城市：$1"],
    [/^▲ Higher is better$/, "▲ 越高越好"],
    [/^▲ Higher is worse$/, "▲ 越高越差"],
    [/^Showing only (.+)$/, (m, g) => `仅显示${DICT[g] || g}`],
    [/^(.+) categories: click one to show only it$/, (m, g) => `${DICT[g] || g} 类别：点击可仅显示该类`],
    [/^Highlight a range of (.+) values\. Hover or drag; arrow keys move the highlight, Escape clears it\.$/,
      (m, g) => `高亮${DICT[g] || g}的取值区间。悬停或拖动；方向键移动高亮，Esc 清除。`],
    [/^Map layers \((\d+) of (\d+) on\)$/, "地图图层（已开 $1/$2）"],
    [/^Large cities \((.+)\)$/, "大城市（$1）"],
    [/^Related measure, not this total: /, "相关指标（非此总量）："],
    [/^Related map: (.+) lens$/, (m, g) => `相关地图：${DICT[g] || g}视角`],
    [/^(Energy & Resources|Economy|People|Prosperity & Housing|Knowledge|Land|Military|Commerce|Culture|Explorer): (.+)$/,
      (m, a, r) => `${DICT[a] || a}：${DICT[r] || r}`],
  ];

  const SKIP = { SCRIPT: 1, STYLE: 1, CODE: 1, NOSCRIPT: 1, TEXTAREA: 1, KBD: 1 };
  const ATTRS = ["title", "placeholder", "aria-label", "alt"];

  function tr(s) {
    const norm = s.replace(/\u00a0/g, " ").replace(/\s+/g, " ");  // nbsp 与连续空白归一化
    const hit = DICT[norm];
    if (hit) return hit;
    // 大小写不敏感兜底（CSS text-transform:uppercase 的标题，源串是混合大小写）
    const ci = DICT_CI.get(norm.toLowerCase());
    if (ci) return ci;
    let out = norm;
    for (const [re, rep] of RULES) {
      if (re.test(out)) { out = out.replace(re, rep); }
    }
    return out === norm ? null : out;
  }

  let applying = false;

  // 翻译记录：文本节点 / 属性 → 原文，供整体还原
  const origTexts = new Map();  // TextNode → 原始 nodeValue
  const origAttrs = new Map();  // Element → { attr: 原值 }

  function translateText(node) {
    const raw = node.nodeValue;
    if (!raw || !/[A-Za-z]/.test(raw)) return;
    const lead = raw.slice(0, raw.length - raw.trimStart().length);
    const trail = raw.slice(raw.trimEnd().length);
    const t = tr(raw.trim());
    if (t != null && t !== raw.trim()) {
      if (!origTexts.has(node)) origTexts.set(node, raw);
      node.nodeValue = lead + t + trail;
    }
  }

  function setAttrTranslated(el, attr, t) {
    let rec = origAttrs.get(el);
    if (!rec) { rec = {}; origAttrs.set(el, rec); }
    if (!(attr in rec)) rec[attr] = el.getAttribute(attr);
    el.setAttribute(attr, t);
  }

  function translateEl(el) {
    if (!el || el.nodeType !== 1) return;
    if (SKIP[el.tagName] || el.id === "btn-lang") return;
    for (const a of ATTRS) {
      const v = el.getAttribute && el.getAttribute(a);
      if (v && /[A-Za-z]/.test(v)) {
        const t = tr(v.trim());
        if (t != null && t !== v.trim()) setAttrTranslated(el, a, t);
      }
    }
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        if (!n.nodeValue || !/[A-Za-z]/.test(n.nodeValue)) return NodeFilter.FILTER_REJECT;
        const p = n.parentElement;
        return p && SKIP[p.tagName] ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      },
    });
    for (let n = walker.nextNode(); n; n = walker.nextNode()) translateText(n);
  }

  function translateRoot(root) {
    applying = true;
    try {
      translateEl(root);
      if (root.nodeType === 1 && !SKIP[root.tagName] && root.id !== "btn-lang") {
        for (const a of ATTRS) {
          const v = root.getAttribute && root.getAttribute(a);
          if (v) { const t = tr(v.trim()); if (t != null && t !== v.trim()) setAttrTranslated(root, a, t); }
        }
      }
    } finally { applying = false; }
  }

  // 属性变化（tooltip 的 title 等）与新增节点
  const mo = new MutationObserver((muts) => {
    if (applying || !LANG_ON) return;
    for (const m of muts) {
      if (m.type === "attributes") {
        const v = m.target.getAttribute(m.attributeName);
        if (v && /[A-Za-z]/.test(v)) {
          const t = tr(v.trim());
          if (t != null && t !== v.trim()) setAttrTranslated(m.target, m.attributeName, t);
        }
      } else {
        for (const n of m.addedNodes) {
          if (n.nodeType === 1) translateRoot(n);
          else if (n.nodeType === 3) translateText(n);
        }
      }
    }
  });

  // ---------- 整体还原英文 ----------
  function restoreAll() {
    applying = true;
    try {
      for (const [node, orig] of origTexts) {
        if (node.isConnected) node.nodeValue = orig;
      }
      origTexts.clear();
      for (const [el, rec] of origAttrs) {
        if (!el.isConnected) continue;
        for (const a in rec) el.setAttribute(a, rec[a]);
      }
      origAttrs.clear();
    } finally { applying = false; }
  }

  // ---------- 顶栏切换按钮 ----------
  let btnLang = null;
  function makeButton() {
    const host = document.querySelector("#topbar .tb-buttons");
    if (!host) return null;
    const b = document.createElement("button");
    b.id = "btn-lang";
    b.className = "btn btn-icon";
    b.type = "button";
    b.addEventListener("click", () => setLang(!LANG_ON));
    host.insertBefore(b, host.firstChild);
    return b;
  }

  function refreshButton() {
    if (!btnLang) return;
    btnLang.textContent = LANG_ON ? "EN" : "中";
    btnLang.title = LANG_ON ? "Switch to English" : "切换为中文";
    btnLang.setAttribute("aria-label", btnLang.title);
  }

  function setLang(on) {
    LANG_ON = on;
    localStorage.setItem("china_model-lang", on ? "zh" : "en");
    if (on) {
      document.documentElement.lang = "zh-CN";
      document.title = TITLE_ZH;
      translateRoot(document.body);
      mo.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
      swapNative(true);
    } else {
      mo.disconnect();
      restoreAll();
      document.documentElement.lang = "en";
      document.title = TITLE_EN;
      swapNative(false);
    }
    refreshButton();
    // 通知应用层重渲染依赖 money() 的静态部件（顶栏金币芯片等）
    document.dispatchEvent(new CustomEvent("china_model:lang", { detail: on }));
  }

  // index.html 里原生就是中文的固定文案（英文模式需要换回英文；这些不走 DICT）
  const NATIVE_TEXT = [".brand-text", "中华人民共和国", "CHINA"];
  const NATIVE_ATTR = ["#search-input", "placeholder", "搜索城市与省份", "Search cities & provinces"];
  function swapNative(zh) {
    const [sel, zhT, enT] = NATIVE_TEXT;
    const el = document.querySelector(sel);
    if (el) el.textContent = zh ? zhT : enT;
    const [selA, attr, zhA, enA] = NATIVE_ATTR;
    const elA = document.querySelector(selA);
    if (elA) elA.setAttribute(attr, zh ? zhA : enA);
    const brand = document.querySelector(".brand");
    if (brand) brand.title = zh ? "中华人民共和国（示意性可视化，非标准地图）" : "China (map art, not a standard map)";
    // 常显免责声明角标（中文为源；英文模式换回英文）
    const disc = document.querySelector("#map-disclaimer");
    if (disc) {
      disc.textContent = zh ? "示意性可视化 · 非标准地图" : "Schematic visualization · not a standard map";
      disc.title = zh
        ? "国界与省界画法以自然资源部标准地图为准，数据源 GADM 为学术数据；本图不构成任何边界主张"
        : "Border and province lines follow the PRC Ministry of Natural Resources standard map; the data source GADM is academic data. This map makes no territorial claim.";
    }
  }

  const boot = () => {
    btnLang = makeButton();
    if (LANG_ON) {
      document.documentElement.lang = "zh-CN";
      document.title = TITLE_ZH;
      translateRoot(document.body);
      mo.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
    } else {
      document.documentElement.lang = "en";
      document.title = TITLE_EN;
    }
    refreshButton();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
