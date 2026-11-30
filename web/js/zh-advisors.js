// zh-advisors.js — 顾问面板（经济/人口/富足/知识/土地/军事/商业/文化/探索器）的中英词典与句式规则。
// 被 zh.js 导入合并。静态句子走 DICT；带动态数据的句子走 RULES（正则）。

export const ADVISOR_DICT = {
  // ---- 通用 / 列表 ----
  "YOUR COUNCIL": "你的内阁",
  "All figures are public data: Census ACS and population estimates, BEA GDP, BLS QCEW, EIA and MSHA site lists, USGS land cover, DoD installation and spending files, FHWA freight flows, USACE and FAA traffic, NPS visits, NSF research spending, the U.S. Religion Census, CDC PLACES, FEMA and NOAA. Each dashboard lists its sources and caveats at the bottom.":
    "所有数字来自公开数据：七普人口与逐年估计（leiii/census）；经济字段（GDP、分行业就业）待接入统计年鉴。每个仪表盘在底部列出其数据来源与注意事项。",
  "resources.json is not built, so there is nothing to show here.": "resources.json 未构建，此处暂无可显示内容。",
  "counties.json is not built, so the county charts are missing.": "counties.json 未构建，县级图表缺失。",
  "military.json is not built, so the General has nothing to report.": "military.json 未构建，将军暂无汇报。",
  "disasters.json is not built.": "disasters.json 未构建。",
  "No data.": "暂无数据。",
  "No rows.": "无数据行。",
  "READ WITH CARE": "仔细阅读",
  "SOURCES": "数据来源",
  "All sources, files and checksums in the Almanac": "全部数据来源、文件与校验和见年鉴",

  // ---- 经济（Treasurer）----
  "GDP": "GDP",
  "current dollars": "当年价",
  "PER PERSON": "人均",
  "GDP ÷ residents": "GDP ÷ 居民",
  "TOP INDUSTRY": "首要行业",
  "GDP by industry": "分行业 GDP",
  "Value added by each industry, where the work is done. Hover an industry to light up the states where it is the biggest share of the economy; click it to rank the metros that specialise in it.":
    "各行业的增加值，按工作发生地统计。悬停某行业可点亮它占经济份额最大的省份；点击可对专注该行业的城市排名。",
  "City economies on the map": "地图上的城市经济",
  "Each circle is a metro area: its area is the metro's GDP, its colour GDP per person. Hover a circle for numbers; click to open the metro.":
    "每个圆是一个城市：面积 = 城市 GDP，颜色 = 人均 GDP。悬停圆可看数字；点击可打开该城市。",
  "Show GDP circles": "显示 GDP 圆",
  "GDP per person": "人均 GDP",
  "Circle area = GDP (at the home zoom)": "圆面积 = GDP（当前缩放下）",
  "Leading cities": "领先城市",
  "GDP per person ranks only metros of 250K+ people (small areas with one big plant or mine swing wildly).":
    "人均 GDP 只对 25 万+ 人口的城市排名（只有一座大厂或大矿的小区域波动极大）。",
  "Largest GDP": "GDP 最大",
  "METRO": "城市",
  "GROWTH": "增长",
  "Who specialises in what": "谁在专攻什么",
  "Location quotient: the share of a metro's employed residents in the industry ÷ the U.S. share. ×2 means twice as concentrated as the country. Metros of 250K+ people; the 15 most specialised are outlined on the map.":
    "区位商：城市就业居民中该行业的份额 ÷ 全国份额。×2 表示集中度是全国的两倍。仅 25 万+ 人口城市；最专业化的 15 个在地图上加了轮廓。",
  "Industry": "行业",
  "SHARE OF JOBS": "就业份额",
  "WORKERS": "就业人数",
  "Growth vs output": "增长与产出",
  "Each dot is a metro: GDP per person across, population growth up, size = population. Drag a rectangle to select metros and outline them on the map.":
    "每个点是一个城市：横轴人均 GDP，纵轴人口增长，大小 = 人口。拖一个矩形可选中一组城市并在地图上标出。",
  "Colour": "配色",
  "Specialisation (chosen industry)": "专业化（所选行业）",
  "None": "无",
  "All": "全部",
  "Specialisation in": "专业化行业",
  "GDP is counted where the work is done (BEA); jobs and specialisation are counted where workers live (ACS), so a commuter suburb's workers count in its own metro.":
    "GDP 按工作发生地统计；就业与专业化按居住地统计，因此通勤郊区的就业者计入其自己的城市。",
  "Metro GDP sums the member counties of each metro (OMB 2023 delineation); BEA suppresses some industry figures for small areas, so metro industry GDP is incomplete and not used here.":
    "城市 GDP 为其成员区县加总；小区域的部分行业数字被统计机构隐去，因此分行业 GDP 不完整、此处未采用。",
  "Growth by metro": "城市增长",
  "population change": "人口变化",
  "RESIDENTS": "居民",
  "Census estimates": "普查估计",
  "Cities of 100K+ people.": "10 万人口以上的城市。",
  "Cities": "城市",
    "Search cities": "搜索城市",
    "Most specialised cities": "专业化程度最高的城市",
  "Who is growing, who is shrinking": "谁在增长，谁在收缩",
  "Population change from one vintage of the Census population estimates, on today's borders. Metros of 250K+ people.":
    "相邻两版普查人口估计之间的人口变化（同一口径边界）。仅 25 万+ 人口城市。",
  "SHRINKING": "收缩中",

  // ---- 富足与住房（Steward of the Hearth）----
  "MEDIAN INCOME": "收入中位数",
  "per household": "每户",
  "MEDIAN HOME": "房价中位数",
  "What a home costs": "房价几何",
  "Home prices & density": "房价与人口密度",
  "Median home value against median household income. The dashed lines mark 3, 5 and 8 years of income: above them, homes are harder to afford. Drag a rectangle to select places; hover the map to find one here.":
    "房价中位数对比家庭收入中位数。虚线标出 3、5、8 年收入：超过它们，住房更难负担。拖矩形可选取地区；悬停地图可在此处定位。",
  "Home value ÷ income": "房价 ÷ 收入",
  "AFFORDABILITY TABLE": "可负担性表",
  "PLACE": "地区",
  "HOME": "房价",
  "Rent burden by metro": "城市租金负担",
  "Median rent × 12 ÷ median household income, for metros of 250K+ people. A ratio of two medians: renters usually earn less than the median household, so their real burden is higher.":
    "年租金中位数 ÷ 家庭收入中位数，仅 25 万+ 人口城市。这是两个中位数之比：租客收入通常低于中位家庭，其实际负担更高。",
  "HEAVIEST": "最重",
  "LIGHTEST": "最轻",
  "Large cities": "大城市",
  "HIGHEST": "最高",
  "LOWEST": "最低",
  "Home values are owners' own estimates of what their home would sell for (ACS), not sale prices.":
    "房价是业主自估的售价，并非实际成交价。",
  "Rent ÷ income compares two medians from different households; it is a rough guide, not the share of renters who are cost-burdened.":
    "租金收入比比较的是不同家庭的中位数：只是粗略参考，不是租金压力人口占比。",
  "Poverty uses the official federal thresholds, which are the same everywhere and do not adjust for local living costs.":
    "贫困率使用全国统一的官方贫困线，未按各地生活成本调整。",

  // ---- 知识（Royal Scholar）----
  "Science jobs": "科研就业",
  "of employed residents": "就业居民中",
  "SCIENCE WORKERS": "科研就业者",
  "DEGREE HOLDERS": "本科学历者",
  "adults 25+, BA or higher": "25 岁及以上，本科及以上",
  "of homes subscribe": "家庭宽带订阅",
  "The Science yield": "科技产出",
  "Workers in professional, scientific & technical services and information. Metros of 250K+ people for the share ranking.":
    "专业、科学与技术服务及信息行业的就业者。份额排名仅 25 万+ 人口城市。",
  "Share of jobs": "就业份额",
  "Most workers": "就业人数最多",
  "Colour the map by science jobs": "按科研就业为地图着色",

  // ---- 土地（Surveyor General）----
  "of the land": "陆地占比",
  "crops + pasture": "耕地 + 牧场",
  "developed land": "建成区",
  "Map extent": "本图范围",
  "What covers the country": "国土的地表",
  "Share of the land in each cover type (NLCD 2021, averaged over every hex). Hover a type to light up the hexes where it is the largest cover; click to keep them lit.":
    "每种地表覆盖类型占陆地的份额（按全部格平均）。悬停某类型可点亮它占优的格；点击可保持点亮。",
  "Other (barren rock, sand, ice)": "其他（裸岩、沙地、冰雪）",
  "The states' make-up": "各省构成",
  "Each state's land by cover type. Sort by any cover; hover a state to outline it, click to open it.":
    "各省陆地按覆盖类型的构成。按任意覆盖排序；悬停省份加轮廓，点击打开。",
  "Cropland": "耕地",
  "Pasture": "牧场",
  "Grassland": "草原",
  "Scrub": "灌丛",
  "Wetland": "湿地",
  "Table": "表格",
  "Grid": "网格",
  "Who works the land": "谁在务农",
  "Workers in agriculture, forestry, fishing & hunting. Ranked by share of the employed.":
    "农林牧渔业的就业者。按占就业人口份额排名。",
  "Land cover is NLCD 2021 resampled to about 2 km, so small features (a river valley's farms, a small town) blur into their surroundings.":
    "地表覆盖数据重采样至约 2 km，小地物（河谷农田、小镇）会溶入周边。",
  "Grassland includes lawns and parks (NLCD developed open space); built-up counts only low to high-intensity development.":
    "草原包含草坪与公园（低强度开发绿地）；建成区只计中高强度开发。",
  "Farm workers are counted where they live (ACS) and include forestry and fishing.":
    "农业就业按居住地统计，包含林业与渔业。",

  // ---- 商业（Master of Trade）----
  "DOMESTIC FREIGHT": "国内货运",
  "FAF · by value": "货运流 · 按价值",
  "BUSIEST PORT": "最繁忙港口",
  "BUSIEST AIRPORT": "最繁忙机场",
  "Ports": "港口",
  "Domestic": "国内",
  "Imports": "进口",
  "Exports": "出口",
  "Airports": "机场",
  "Passengers": "旅客",
  "Cargo": "货邮",
  "Passenger boardings (enplanements) in the year; change on the year before.": "全年旅客登机量；与上年比较的变化。",
  "On the map": "在地图上",
  "Routes only": "仅路线",
  "Ports (blue): tonnage": "港口（蓝）：吞吐量",
  "Airports (gold): boardings, hubs only": "机场（金）：旅客量，仅主要枢纽",
  "Roads and rails": "公路与铁路",
  "FAF values are model estimates for 2024 in current dollars and thousand short tons; zones are whole metro areas or the rest of a state, so a route between two cities stands for everything moving between their regions.":
    "货运流为模型估计值；统计区为整个城市或省的其余部分，因此两城之间的路线代表其区域之间的一切货流。",
  "Routes count only flows between zones in different states; the drawn line follows mapped highways as a drawing aid (FAF assigns no route). Pipeline routes carry crude oil or gas.":
    "路线只统计跨省货流；画线沿公路仅为示意（原始数据不含路径）。管道线运输原油或天然气。",
  "Rest-of-state zones are drawn from their largest city, though the flow comes from the whole region.":
    "省的其余部分以其最大城市定位绘制，但货流来自整个区域。",
  "Port tonnage is calendar 2023 (USACE), two years older than the airport counts (FAA 2025). Port positions are port-area centroids, so long river ports are approximate.":
    "港口吞吐量为日历年数据；港口位置为港区质心，长条形河港为近似位置。",
  "Natural Earth roads and rails are map art, not statistics: an older, simplified alignment holding about half the real rail network.":
    "Natural Earth 的公路与铁路是地图艺术而非统计：年代较旧的简化线划，约覆盖实际铁路网的一半。",

  // ---- 文化（Keeper of Wonders）----
  "PARK VISITS": "到访量",
  "ADHERENTS ≈": "信众 ≈",
  "residents, 2020 congregations": "居民，2020 年教会统计",
  "EACH CHOSEN BY A PUBLISHED RULE": "均由公开规则选出",
  "Hover a wonder to find it on the map; click to fly there. Parks are ranked by recreation visits, universities by research spending; landmarks are a hand-picked list.":
    "悬停奇观可在地图上定位；点击飞至该处。奇观均由公开规则排名或精选产生。",
  "Nature": "自然",
  "Landmarks": "地标",
  "WORLD_HERITAGE": "世界遗产",
  "landmark": "地标",
  "CURATED": "精选",
  "Map markers: natural · university · landmark.": "地图标记：自然 · 学府 · 地标。",
  "FEMA DECLARATIONS · NOAA BILLION-DOLLAR EVENTS": "灾害宣布 · 十亿美元级事件",
  "Faith: counts adherents of congregations where they worship, not residents' beliefs.":
    "宗教数据统计的是在礼拜地登记的信众，而非居民的个人信仰。",
  "Amenities: model-based estimates, not a happiness survey.":
    "宜居度为模型估计值，不是幸福感调查。",
  "A FEMA declaration is an administrative act that unlocks federal aid, not a measure of damage; Connecticut's planning regions count a disaster declared for any old county they overlap, which can overstate them.":
    "灾害宣布是开启救助的行政行为，不是灾情度量；与旧区划重叠的地区会重复计入，可能偏高。",
  "NOAA billion-dollar events span several states: a state's cost is its share of the events that touched it, and state figures must not be added up.":
    "十亿美元级灾害事件横跨多省：一省的损失是其所涉事件的份额，各省数字不可加总。",
  "Park visits are counted differently by unit type, so parks are ranked only within their own rule. Landmarks are an editorial choice.":
    "不同类型公园的到访量口径不同，因此只在各自规则内排名。地标为编辑精选。",
  "University R&D includes medical schools; a few universities report together with their medical centre.":
    "大学科研经费含医学院；少数大学与其医学中心合并上报。",

  // ---- 探索器（Cartographer）----
  "Explore the data": "探索数据",
  "Choose what to compare, filter it, sort the table, and plot any two columns. Hover a row or a point to see it on the map; drag across the chart to select a group.":
    "选择对比对象、筛选、排序表格，并任意两列作图。悬停行或点可在地图上看到它；在图表上拖动可选取一组。",
  "Filter": "筛选",
  "Metro": "城市",
  "Type": "类型",
  "Employed": "就业",
  "Rent": "租金",
  "Land area": "陆地面积",
  "Mapped power": "已绘制电力",
  "Add": "添加",
  "1M+ people": "100 万+ 人口",
  "Tip: drag across the chart below to select a group.": "提示：在下方图表中拖动可选取一组。",
  "GDP PER PERSON": "人均 GDP",
  "Chart": "图表",
  "Size": "尺寸",
  "log X": "X 对数",
  "log Y": "Y 对数",
  "GDP per person $ per resident: GDP ÷ residents (BEA GDP year ÷ ACS population year).":
      "人均 GDP（人民币/人，按 2025 年均汇率 7.1429 折算）：GDP ÷ 居民（GDP 年份 ÷ 人口年份）。",
  "Growth population change: Population change (Census population estimates, same borders both years).":
    "增长（人口变化）：相邻两版人口估计之间的变化（同口径边界）。",
  "Columns marked ≈ are population-weighted means of county values: a fair guide, not the true median of the area.":
    "标 ≈ 的列是县级值的人口加权平均：合理的参考值，不是该地区的真实中位数。",
  "Metro and state data are 数据待接入（统计年鉴整理中）; county data are ACS 5-year. GDP is BEA, counted where the work is done; jobs are counted where people live.":
    "城市与省级数据待接入统计年鉴；GDP 按工作发生地统计，就业按居住地统计。",
  "Alaska and Hawaii are not on the map, so they are not in the tables.": "不在图上的地区不参与统计表。",
  "NaN× income": "—— × 收入",
};

export const ADVISOR_RULES = [
  [/^U\.S\.: – of employed residents \(– people\) work in \s*\.?$/, "全国：行业就业数据待接入。"],
  [/^U\.S\.: /, "全国："],
  [/^(\d+) points · drag to select$/, "$1 个点 · 拖动选取"],
  [/^0 points · drag to select$/, "0 个点 · 拖动选取"],
  [/^Top (\d+) of 0 principal ports in the lower 48 \(short tons\)\.$/, "主要港口前 $1（吞吐量）。暂无数据。"],
  [/^(\d+) park units · (\d+) universities · (\d+) landmarks$/, "$1 处公园 · $2 所大学 · $3 处地标"],
  [/^(\d+) of (\d+) metros · (.+)$/, "城市 $1 / $2 · $3"],
  [/^Columns \((\d+)\)$/, "列（$1）"],
  [/^all NPS units, (.+)$/, "全部单位，$1"],
  [/^Unemployed ÷ civilian labour force \((.+)\)\. Metros of 500K\+ people\.$/, "失业人数 ÷ 劳动力（$1）。仅 50 万+ 人口城市。"],
  [/^Metro and state figures are (.+); county figures are ACS 5-year \(five years pooled\) and run lower in fast-rising markets\.$/,
    "城市与省级数据为$1；县级数据为五年合并口径，在快速上涨的市场中偏低。"],
  [/^GDP is BEA while population is (.+): per-person figures divide numbers a year apart\.$/,
    "GDP 与人口（$1）年份不同：人均数字是跨年相除的近似。"],
  [/^科学?产量?\s*人口 人口: Residents \((.+?)\)\.?$/, "人口：居民数（$1）。"],
  [/^收入 median household income: Median household income \((.+?)\)\.$/, "收入：家庭收入中位数（$1）。"],
  [/^Bars split each port's tonnage into domestic, imports and exports\.$/, "柱形把港口吞吐量拆分为国内、进口与出口。"],
  [new RegExp("^暂未接入（待交通运输部货物吞吐量排名，P2b 手工整理 data/hand/ports.csv）。(.+)$"), "港口数据暂未接入（待交通运输部吞吐量排名）。$1"],
  [new RegExp("^暂未接入（待交通运输部货物吞吐量排名，P2b 手工整理 data/hand/ports.csv）。 Bars split each port's tonnage into domestic, imports and exports\\.$"),
    "港口数据暂未接入（待交通运输部吞吐量排名）。柱形把港口吞吐量拆分为国内、进口与出口。"],
  // innerHTML 碎片节点（模板字符串里夹着 <b>/<i> 标签；translateText 已 trim，规则不带首尾空格）
  [/^U\.S\.:$/, "全国："],
  [/^of employed residents \($/, "就业居民中（"],
  [/^people\) work in$/, "人）从事"],
  [/^Map markers:$/, "地图标记："],
  [/^natural ·$/, "自然 ·"],
  [/^university ·$/, "学府 ·"],
  [/^landmark\.$/, "地标。"],
  [/^– of the employed$/, "就业人口中 –"],
  [/^all NPS units, ?(.*)$/, "全部 NPS 单位，$1"],
  [/^Natural Earth 1:10m 公路与铁路, Natural Earth (.+)$/, "Natural Earth 1:10m 公路与铁路 · $1"],
  // 探索器（统计行与下拉选项的碎片）
  [/^of$/, "／"],
  [/^of (\d+) metros · ([\d.,]+[KMB]?) people$/, "／ $1 个城市 · $2 人"],
  [/^of (\d+) counties · ([\d.,]+[KMB]?) people$/, "／ $1 个县 · $2 人"],
  [/^metros · ([\d.,]+[KMB]?) people$/, "城市 · $1 人"],
  [/^counties · ([\d.,]+[KMB]?) people$/, "县 · $1 人"],
  [/^RATIO$/, "比值"],
  [/^RATIO▼$/, "比值▼"],
  [/^([\d.,]+[KMB]?) people$/, "$1 人"],
  [/^\$ per resident: GDP ÷ residents \(BEA GDP year ÷ ACS population year\)\.$/, "（人民币/人，按汇率折算）：GDP ÷ 居民（GDP 年份 ÷ 人口年份）。"],
  [/^: Population change \(Census population estimates, same borders both years\)\.$/, "：相邻两版人口估计之间的变化（同口径边界）。"],
  [/^: Residents \((.+)\)$/, "：居民数（$1）。"],
  [/^: Median household income \((.+)\)$/, "：家庭收入中位数（$1）。"],
];
