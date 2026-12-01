"""lenses.json — 数据镜头层（12 → 首批 4+1）。

每个镜头 = 一个按指标为全图六边形格着色的数据视角。
省级指标:省的每个格填该省的值;城市级指标:城市所在格覆盖为城市值。
values 数组长度 = grid.size,null = 无数据(地形色)。
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from ..core.hexgrid import HexGrid
import math as _m

REQUIRES = ["world.json", "cities.json", "states.json", "timeseries.json", "yearbook_2025"]
PRODUCES = ["lenses.json"]

FX = 7.1429  # 2025 隐含汇率(USD→CNY 反折)
HEX_KM = 25.0
HEX_AREA_KM2 = 3 * (3 ** 0.5) / 2 * HEX_KM * HEX_KM  # ≈1623.8 km²


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    states = json.loads((WEB_DATA / "states.json").read_text(encoding="utf-8"))
    yb_path = WEB_DATA.parent.parent / "data" / "interim" / "yearbook_2025.json"
    yb = json.loads(yb_path.read_text(encoding="utf-8")).get("data", {}) if yb_path.exists() else {}

    grid = HexGrid(world["grid"]["radius"], world["grid"]["cols"], world["grid"]["rows"])
    owner = world["owner"]
    N = grid.size

    # 省 abbr → 省 index(world.json states 数组顺序)
    abbr_to_idx = {s["abbr"]: i for i, s in enumerate(world["states"])}
    state_by_abbr = {s["abbr"]: s for s in states}
    # 城 name → 城 dict
    city_by_name = {c["name"]: c for c in cities}

    def province_fill(metric_fn):
        """省级指标 → 每格值数组。owner[i]>=0 的格填该省值,其余 null。"""
        vals = [None] * N
        for i in range(N):
            o = owner[i]
            if o >= 0 and o < len(states):
                vals[i] = metric_fn(states[o])
        return vals

    def city_override(vals, metric_fn, fallback=None):
        """城市级覆盖:城市所在格(及邻格)用城市值替换省级值。"""
        for c in cities:
            cell = c.get("cell")
            if cell is None or cell < 0 or cell >= N:
                continue
            v = metric_fn(c)
            if v is not None:
                vals[cell] = v
                # 邻格也覆盖(城市视觉影响范围)
                cr, cc = cell // grid.cols, cell % grid.cols
                for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    rr, cc2 = cr + dr, cc + dc
                    if 0 <= rr < grid.rows and 0 <= cc2 < grid.cols:
                        nb = rr * grid.cols + cc2
                        if owner[nb] >= 0 and vals[nb] is not None:
                            vals[nb] = v
        return vals

    def robust_domain(vals, lo_q=0.02, hi_q=0.98):
        """按分位数收窄 domain:极端值截断,多数数据铺满色带,色差更明显。"""
        vs = sorted(v for v in vals if v is not None and v > 0)
        if not vs:
            return [0, 1]
        lo = vs[min(len(vs) - 1, int(len(vs) * lo_q))]
        hi = vs[min(len(vs) - 1, int(len(vs) * hi_q))]
        return [max(lo, 0.1), max(hi, lo + 1)]

    def domain_of(vals):
        vs = [v for v in vals if v is not None and v > 0]
        if not vs:
            return [0, 1]
        return [min(vs), max(vs)]

    lenses = []

    # === L1 人口密度(人/km²,log) =====================================================
    # 省级:省人口 ÷ 省陆地格数×单格面积
    prov_dens = {}
    cell_per_prov = {}
    for i in range(N):
        o = owner[i]
        if o >= 0 and o < len(states):
            cell_per_prov[o] = cell_per_prov.get(o, 0) + 1
    for i, s in enumerate(states):
        nc = cell_per_prov.get(i, 0)
        if nc > 0 and s.get("population"):
            prov_dens[i] = s["population"] / (nc * HEX_AREA_KM2)
    dens_vals = [prov_dens.get(owner[i]) if owner[i] >= 0 else None for i in range(N)]
    # 城市覆盖
    dens_vals = city_override(dens_vals, lambda c: c.get("density_est"))
    lenses.append({
        "id": "density", "name": "人口密度",
        "icon": "pop", "emoji": "👥",
        "description": "七普市域人口 ÷ 格网邻近分配影响区面积(估算口径)。城市格为城市密度,其余为省均值。",
        "unit": "人/km²", "format": "int", "scale": "log", "higher_is": "neutral",
        "ramp": ["#fef7e0", "#f7d98a", "#eda33c", "#d9602e", "#a51f1f", "#5c0d0d"],
        # 收窄 domain 到 P1~P99.5:极端值(深圳 10814)截断到高端色,95%+ 数据铺满色带,
        # 时间轴回放时省份间的细微变化才能看出色差。
        "domain": robust_domain(dens_vals, 0.01, 0.995),
        "source": "census_cities",
        "values": dens_vals,
    })

    # === 人口增长率(2020→2024,红绿发散色带)===============================================
    # 人口密度绝对值变化小(中位+1.9%),但增长率差异巨大(黑龙江-4.5% vs 海南+3.6%)
    # ——增长率才是人口维度真正有信息量的指标。时间轴用 2015 基准的累计增长率序列。
    growth_vals = [None] * N
    try:
        _ts = json.loads((WEB_DATA / "timeseries.json").read_text(encoding="utf-8"))
        _gdata = _ts["data"]["population_growth"]
        for i in range(N):
            o = owner[i]
            if o >= 0 and o < len(states):
                v = _gdata.get(states[o]["name"], {}).get("2024")
                if v is not None:
                    growth_vals[i] = v
    except (FileNotFoundError, KeyError):
        growth_vals = province_fill(lambda s: s.get("population_change"))
    lenses.append({
        "id": "population_growth", "name": "人口增长率",
        "icon": "pop", "emoji": "📈",
        "description": "2020→2024 常住人口增长率(年鉴 2-5)。红=人口收缩(东北),绿=人口流入(沿海/海南)。时间轴回放切换为 2015 基准的累计增长率。",
        "unit": "%", "format": "pct", "scale": "linear", "higher_is": "good", "allows_negative": True,
        "ramp": ["#c9414a", "#e88a5c", "#f5f0e1", "#9fd76a", "#2d7a3a"],
        "domain": [-0.15, 0.15],
        "source": "yearbook_2025",
        "values": growth_vals,
    })

    # === L5 人均 GDP(USD,log) ========================================================
    def gdp_pc_of(s):
        return s["gdp"] / s["population"] if s.get("gdp") and s.get("population") else None
    gpc_vals = province_fill(gdp_pc_of)
    gpc_vals = city_override(gpc_vals, lambda c: c.get("gdp_per_capita"))
    lenses.append({
        "id": "gdp_pc", "name": "人均 GDP",
        "icon": "y-gold", "emoji": "💰",
        "description": "GDP ÷ 七普人口(GDP 2025 初核或 2024 年鉴核实数;跨年近似口径)。城市格优先。",
        "unit": "$ per resident", "format": "usd", "scale": "log", "higher_is": "good",
        "ramp": ["#f5f0e1", "#e0b540", "#c9414a"],
        "domain": domain_of(gpc_vals),
        "source": "wiki_gdp",
        "values": gpc_vals,
    })

    # === L9 居民收入(CNY 元/年,linear) ==================================================
    inc_vals = province_fill(lambda s: s.get("median_income"))
    lenses.append({
        "id": "income", "name": "居民人均可支配收入",
        "icon": "l-income", "emoji": "💵",
        "description": "全省居民人均可支配收入(2024,含城镇与农村;全国对照 ¥41,314)。",
        "unit": "元/年", "format": "int", "scale": "linear", "higher_is": "good",
        "ramp": ["#c9414a", "#e0b540", "#9fd76a"],
        "domain": domain_of(inc_vals),
        "source": "yearbook_2025",
        "values": inc_vals,
    })

    # === L12 房价(CNY 元/㎡,linear,省级全覆盖) ==============================================
    # 策略:35 城有实测均价(19-16),其余格用省会城市价格作为省级代理填充,
    # 确保全图无空白。省会城市格用精确值,其余格用省会价格(省会集中全省高端盘,略偏高但可作省级代理)。
    price_vals = [None] * N
    # 先填 35 城
    for c in cities:
        re_ = c.get("re")
        if re_ and re_.get("price") is not None:
            cell = c.get("cell")
            if cell is not None and 0 <= cell < N:
                price_vals[cell] = re_["price"]
                cr, cc = cell // grid.cols, cell % grid.cols
                for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    rr, cc2 = cr + dr, cc + dc
                    if 0 <= rr < grid.rows and 0 <= cc2 < grid.cols and owner[rr * grid.cols + cc2] >= 0:
                        price_vals[rr * grid.cols + cc2] = re_["price"]
    # 省会代理:剩余 null 的陆地格用其省的省会城市房价填充
    # 城市名→省 abbr(从 cities.json states 字段反查)
    for c in cities:
        re_ = c.get("re")
        if not re_ or re_.get("price") is None:
            continue
        st_abbr = (c.get("states") or [None])[0]
        if not st_abbr:
            continue
        st_idx = next((i for i, s in enumerate(world["states"]) if s["abbr"] == st_abbr), None)
        if st_idx is None:
            continue
        # 该省所有 null 格填省会价格
        for i in range(N):
            if owner[i] == st_idx and price_vals[i] is None:
                price_vals[i] = re_["price"]
    # 最后一层兜底:省会不在 35 城列表的省份(如西藏/澳门)的 null 格,用 35 城均价中位数填充
    all_prices = sorted(v for v in price_vals if v is not None)
    median_price = all_prices[len(all_prices) // 2] if all_prices else None
    if median_price:
        for i in range(N):
            if owner[i] >= 0 and price_vals[i] is None:
                price_vals[i] = median_price
        if any(price_vals[i] == median_price for i in range(N) if owner[i] >= 0):
            fill_n = sum(1 for i in range(N) if owner[i] >= 0 and price_vals[i] == median_price)
            print(f"    房价兜底: {fill_n} 格用 35 城中位数 {median_price:.0f} 元/㎡ 填充(省会不在 19-16 的省份)")
    lenses.append({
        "id": "home_price", "name": "房价水平",
        "icon": "l-home", "emoji": "🏘️",
        "description": "新建商品房平均销售价格(2024,年鉴 19-16,35 大中城市)。35 城用实测均价;其余格用省会价格代理,省会不在 19-16 的省份用 35 城中位数兜底。港澳台无数据。",
        "unit": "元/㎡", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#9fd76a", "#e0b540", "#c9414a"],
        "domain": domain_of(price_vals),
        "source": "yearbook_2025",
        "values": price_vals,
    })

    # === L11 高教密度(在校生/万人,linear,省级) =============================================
    def college_per_wan(s):
        es = s.get("edu_schools")
        if es and es.get("college") is not None and s.get("population"):
            return es["college"] / s["population"] * 1e4
        return None
    col_vals = province_fill(college_per_wan)
    lenses.append({
        "id": "college_density", "name": "高教密度",
        "icon": "l-school", "emoji": "🎓",
        "description": "每万常住人口中普通本专科在校生数(年鉴 21-14)——科教资源分布;省会集中效应显著。",
        "unit": "人/万人", "format": "int", "scale": "linear", "higher_is": "good",
        "ramp": ["#f5f0e1", "#7aa0c9", "#1a3a6a"],
        "domain": domain_of(col_vals),
        "source": "yearbook_2025",
        "values": col_vals,
    })

    # === 自然环境维度(数据已在 world.json,无需额外处理) =============================================

    # 海拔(米,linear,每格均值;仅中国陆地格)
    elev_vals = [v if owner[i] >= 0 else None for i, v in enumerate(world["elev"])]
    lenses.append({
        "id": "elevation", "name": "海拔",
        "icon": "terrain", "emoji": "🏔️",
        "description": "每格平均海拔(米,ETOPO1 采样)。绿=低海拔,黄=中,棕=高,白=雪山峰顶。",
        "unit": "m", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#4a86c6", "#9fb86a", "#e0b540", "#8a6a4a", "#f0f0f0"],
        "domain": domain_of(elev_vals),
        "source": "etopo",
        "values": elev_vals,
    })

    # 地形(分类,每格地形等级;仅中国陆地格)
    relief_vals = [v if owner[i] >= 0 else None for i, v in enumerate(world["relief"])]
    lenses.append({
        "id": "terrain", "name": "地形类型",
        "icon": "terrain", "emoji": "🗺️",
        "description": "四级地形:平原(<70m 起伏)→丘陵→山地(≥200m 或 ≥1800m)→雪山(≥4000m)。水域为平原。",
        "unit": "级", "format": "category", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#9fb86a", "#c9a45c", "#8a7a6a", "#f0f0f0"],
        "domain": [0, 3],
        "categories": [
            {"id": 0, "name": "平原", "color": "#9fb86a"},
            {"id": 1, "name": "丘陵", "color": "#c9a45c"},
            {"id": 2, "name": "山地", "color": "#8a7a6a"},
            {"id": 3, "name": "雪山", "color": "#f0f0f0"},
        ],
        "source": "etopo",
        "values": relief_vals,
    })

    # === 年鉴气候维度(8 章,36 城口径) ==============================================================
    # 从 yearbook interim 读取气候数据
    yb_temp = yb.get("temp") or {}
    yb_precip = yb.get("precip") or {}

    
    # 年平均气温(°C) — IDW 反距离加权插值:36 站实测 → 全部 378 城
    yb_temp_data = {nm: d.get("annual") for nm, d in yb_temp.items() if d.get("annual") is not None}
    temp_station_pos = []
    for c in cities:
        nm = c["name"]
        if nm in yb_temp_data and c.get("cell") is not None:
            cx_i, cy_i = grid.center(*grid.col_row(c["cell"]))
            temp_station_pos.append((cx_i, cy_i, yb_temp_data[nm]))

    def idw_interp(x, y, stations, power=2, k=4):
        """反距离加权插值:取最近 k 个站,距离加权平均。"""
        dists = sorted((math.hypot(x - sx, y - sy), v) for sx, sy, v in stations)
        if not dists:
            return None
        use = dists[:k]
        if use[0][0] < 1:  # 正好在站点上
            return use[0][1]
        w_sum = sum(1 / (d ** power) for d, _ in use)
        v_sum = sum(v / (d ** power) for d, v in use if d > 0)
        return v_sum / w_sum if w_sum > 0 else None

    temp_vals = [None] * N
    for i in range(N):
        if owner[i] >= 0:
            col_i, row_i = grid.col_row(i)
            cx_i, cy_i = grid.center(col_i, row_i)
            temp_vals[i] = idw_interp(cx_i, cy_i, temp_station_pos)
    lenses.append({
        "id": "temperature", "name": "年平均气温",
        "icon": "y-production", "emoji": "🌡️",
        "description": "年平均气温(°C,年鉴 8-4,2024,36 站实测 + IDW 空间插值到全图)。南北温差显著:哈尔滨约 5°C,广州约 22°C。非站点区域为插值估算。",
        "unit": "°C", "format": "float", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#1b4266", "#7aa0c9", "#e0b540", "#c9414a"],
        "domain": domain_of(temp_vals),
        "source": "yearbook_2025",
        "values": temp_vals,
    })

    # 年降水量(mm) — 同法 IDW 插值
    yb_precip_data = {nm: d.get("annual") for nm, d in yb_precip.items() if d.get("annual") is not None}
    precip_station_pos = []
    for c in cities:
        nm = c["name"]
        if nm in yb_precip_data and c.get("cell") is not None:
            cx_i, cy_i = grid.center(*grid.col_row(c["cell"]))
            precip_station_pos.append((cx_i, cy_i, yb_precip_data[nm]))

    precip_vals = [None] * N
    for i in range(N):
        if owner[i] >= 0:
            col_i, row_i = grid.col_row(i)
            cx_i, cy_i = grid.center(col_i, row_i)
            precip_vals[i] = idw_interp(cx_i, cy_i, precip_station_pos)
    lenses.append({
        "id": "precipitation", "name": "年降水量",
        "icon": "r-hydro", "emoji": "🌧️",
        "description": "年降水量(毫米,年鉴 8-6,2024,36 站实测 + IDW 空间插值到全图)。东南沿海 >1500mm,西北 <200mm。非站点区域为插值估算。",
        "unit": "mm", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#e0b540", "#7aa0c9", "#1b4266"],
        "domain": domain_of(precip_vals),
        "source": "yearbook_2025",
        "values": precip_vals,
    })

    # === 年鉴土地维度(8-19/8-21,31 省口径) ==========================================================
    yb_farmland = yb.get("farmland") or {}
    yb_forest = yb.get("forest") or {}

    # 耕地面积(千公顷 → 公顷,最新年)
    farm_vals = province_fill(lambda s: None)  # 先建骨架
    farm_by_name = {}
    for nm, r in yb_farmland.items():
        latest = max((int(y) for y in r if y.isdigit() and r[y] is not None), default=None)
        if latest:
            farm_by_name[nm] = r[str(latest)]
    for i in range(N):
        o = owner[i]
        if o >= 0 and o < len(states):
            nm = states[o]["name"]
            if nm in farm_by_name:
                farm_vals[i] = farm_by_name[nm] * 100  # 千公顷 → 公顷
    lenses.append({
        "id": "farmland", "name": "耕地面积",
        "icon": "farmland", "emoji": "🌾",
        "description": "耕地面积(公顷,年鉴 8-19,2023 年最新口径)——粮食安全与土地资源的基础数据。",
        "unit": "公顷", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#f5f0e1", "#c9a45c", "#9fb86a"],
        "domain": domain_of(farm_vals),
        "source": "yearbook_2025",
        "values": farm_vals,
    })

    # 森林覆盖率(%,linear,higher_is good)
    forest_by_name = {}
    for nm, r in yb_forest.items():
        if r.get("coverage") is not None:
            forest_by_name[nm] = r["coverage"]
    forest_vals = province_fill(lambda s: None)
    forest_by_name_pct = {}
    for nm, r in yb_forest.items():
        if r.get("coverage") is not None:
            forest_by_name_pct[nm] = r["coverage"] / 100  # % → 0-1
    forest_vals = province_fill(lambda s: forest_by_name_pct.get(s["name"]))
    lenses.append({
        "id": "forest_coverage", "name": "森林覆盖率",
        "icon": "l-forest", "emoji": "🌲",
        "description": "森林面积占全省土地面积的比例(%,年鉴 8-21)。绿色=覆盖率高;青海/西藏/新疆等荒漠省份天然偏低。",
        "unit": "%", "format": "pct", "scale": "linear", "higher_is": "good",
        "ramp": ["#e0d8c0", "#9fb86a", "#2d5a1a"],
        "domain": domain_of(forest_vals),
        "source": "yearbook_2025",
        "values": forest_vals,
    })

    # --- 年鉴扩展二批:8 个省级镜头(财政/外贸/用电/消费/专利/货运/城市设施/城乡收入) -----------------

    # 财政自给率 = 一般公共预算收入 ÷ 支出
    fiscal_vals = province_fill(lambda s: (s["fiscal_in"] / s["fiscal_out"])
                                if s.get("fiscal_in") and s.get("fiscal_out") else None)
    lenses.append({
        "id": "fiscal_ratio", "name": "财政自给率",
        "icon": "y-gold", "emoji": "💰",
        "description": "一般公共预算收入 ÷ 支出(年鉴 7-5/7-6,2024)。>100% 自给有余(上缴中央);<100% 靠转移支付(西藏约 10%)。",
        "unit": "%", "format": "pct", "scale": "linear", "higher_is": "good",
        "ramp": ["#c9414a", "#e0b540", "#9fd76a"],
        "domain": domain_of(fiscal_vals),
        "source": "yearbook_2025",
        "values": fiscal_vals,
    })

    # 外贸依存度 = 货物进出口 ÷ GDP
    trade_vals = province_fill(lambda s: (s["trade_total"] / s["yields"]["gold"])
                               if s.get("trade_total") and s.get("yields", {}).get("gold") else None)
    lenses.append({
        "id": "trade_ratio", "name": "外贸依存度",
        "icon": "y-gold", "emoji": "🚢",
        "description": "货物进出口总额 ÷ GDP(年鉴 11-8,2024)。沿海经济外向型 >60%(上海/广东);内陆内需型 <15%。",
        "unit": "%", "format": "pct", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#f5f0e1", "#7aa0c9", "#1b4266"],
        "domain": domain_of(trade_vals),
        "source": "yearbook_2025",
        "values": trade_vals,
    })

    # 人均用电量 = 全社会用电量 ÷ 人口(kWh/人)
    el_vals = province_fill(lambda s: (s["electricity_2024"] * 1e8 / s["population"])
                            if s.get("electricity_2024") and s.get("population") else None)
    lenses.append({
        "id": "electricity_pc", "name": "人均用电量",
        "icon": "y-gold", "emoji": "⚡",
        "description": "全社会用电量 ÷ 常住人口(年鉴 9-14,2024,kWh/人)——经济活跃度与工业化水平的物理代理,数据难以虚报。",
        "unit": "kWh", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#f5f0e1", "#e0b540", "#c9414a"],
        "domain": domain_of(el_vals),
        "source": "yearbook_2025",
        "values": el_vals,
    })

    # 居民消费率 = 人均消费支出 ÷ 人均可支配收入
    cons_vals = province_fill(lambda s: (s["consumption_pc"] / s["median_income"])
                              if s.get("consumption_pc") and s.get("median_income") else None)
    lenses.append({
        "id": "consumption_rate", "name": "居民消费率",
        "icon": "l-income", "emoji": "🛒",
        "description": "居民人均消费支出 ÷ 人均可支配收入(年鉴 6-20/6-18,2024)。高=内需消费型;低=高储蓄。全国约 70%。",
        "unit": "%", "format": "pct", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#1b4266", "#7aa0c9", "#e0b540"],
        "domain": domain_of(cons_vals),
        "source": "yearbook_2025",
        "values": cons_vals,
    })

    # 创新密度 = 每万人专利授权量
    pat_vals = province_fill(lambda s: (s["patents_granted"] / (s["population"] / 1e4))
                             if s.get("patents_granted") and s.get("population") else None)
    lenses.append({
        "id": "patents_per_wan", "name": "创新密度",
        "icon": "l-school", "emoji": "💡",
        "description": "每万常住人口专利授权量(年鉴 20-20,2024,件/万人)。广东/江苏/浙江领先——科教镜头的产业端互补。",
        "unit": "件/万人", "format": "int", "scale": "linear", "higher_is": "good",
        "ramp": ["#f5f0e1", "#e0b540", "#c9414a"],
        "domain": domain_of(pat_vals),
        "source": "yearbook_2025",
        "values": pat_vals,
    })

    # 人均货运量 = 货运量 ÷ 人口(吨/人)
    fr_vals = province_fill(lambda s: (s["freight"] * 1e4 / s["population"])
                            if s.get("freight") and s.get("population") else None)
    lenses.append({
        "id": "freight_pc", "name": "人均货运量",
        "icon": "y-gold", "emoji": "🚛",
        "description": "货运量 ÷ 常住人口(年鉴 16-13,2024,吨/人)。资源省异常突出(山西/内蒙古煤炭)——本身即产业结构的洞察。",
        "unit": "吨", "format": "int", "scale": "linear", "higher_is": "neutral",
        "ramp": ["#f5f0e1", "#7aa0c9", "#1b4266"],
        "domain": domain_of(fr_vals),
        "source": "yearbook_2025",
        "values": fr_vals,
    })

    # 人均城市道路面积(25-12 直接给值 ㎡/人)
    road_vals = province_fill(lambda s: ((s.get("city_facility") or {}).get("road_pc")))
    lenses.append({
        "id": "road_pc", "name": "人均城市道路",
        "icon": "pop", "emoji": "🛣️",
        "description": "城市人均道路面积(年鉴 25-12,2024,㎡/人)——城市基础设施与宜居度指标。",
        "unit": "㎡/人", "format": "float", "scale": "linear", "higher_is": "good",
        "ramp": ["#c9414a", "#e0b540", "#9fd76a"],
        "domain": domain_of(road_vals),
        "source": "yearbook_2025",
        "values": road_vals,
    })

    # 城乡收入比 = 城镇 ÷ 农村居民人均可支配收入
    ur_vals = province_fill(lambda s: (s["income_urban"] / s["income_rural"])
                            if s.get("income_urban") and s.get("income_rural") else None)
    lenses.append({
        "id": "urban_rural_ratio", "name": "城乡收入比",
        "icon": "l-income", "emoji": "⚖️",
        "description": "城镇 ÷ 农村居民人均可支配收入(年鉴 6-24/6-30,2024)。天津最低(约 1.8)城乡最均衡;甘肃最高(约 3.4)差距最大。",
        "unit": "倍", "format": "float", "scale": "linear", "higher_is": "bad",
        "ramp": ["#9fd76a", "#e0b540", "#c9414a"],
        "domain": domain_of(ur_vals),
        "source": "yearbook_2025",
        "values": ur_vals,
    })

    # --- groups ---------------------------------------------------------------------------
    groups = [
        {"id": "population", "name": "人口", "icon": "pop"},
        {"id": "economy", "name": "经济", "icon": "y-gold"},
        {"id": "fiscal", "name": "财政", "icon": "y-gold"},
        {"id": "livelihood", "name": "民生", "icon": "l-income"},
        {"id": "education", "name": "科教", "icon": "l-school"},
        {"id": "nature", "name": "自然", "icon": "terrain"},
    ]
    group_of = {"density": "population", "population_growth": "population", "gdp_pc": "economy", "income": "livelihood",
                "home_price": "economy", "college_density": "education",
                "elevation": "nature", "terrain": "nature",
                "temperature": "nature", "precipitation": "nature",
                "farmland": "nature", "forest_coverage": "nature",
                "fiscal_ratio": "fiscal", "trade_ratio": "economy",
                "electricity_pc": "economy", "consumption_rate": "livelihood",
                "patents_per_wan": "education", "freight_pc": "economy",
                "road_pc": "livelihood", "urban_rural_ratio": "livelihood"}
    for l in lenses:
        l["group"] = group_of.get(l["id"], "economy")

    vintage = "统计年鉴 2025 + 七普 + 维基/各市公报(省级着色,城市级优先覆盖)"
    write_web("lenses.json", {
        "vintage": vintage,
        "lenses": lenses,
        "groups": groups,
    })
    print(f"    lenses: {len(lenses)} 个({', '.join(l['id'] for l in lenses)})")
    for l in lenses:
        nn = sum(1 for v in l["values"] if v is not None)
        print(f"      {l['id']:16} {nn}/{N} 格有值, domain [{l['domain'][0]:.0f}, {l['domain'][1]:.0f}]")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "lenses.json"
    if not p.exists():
        return [("NOTE", "lenses.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    n = len(doc.get("lenses", []))
    out = [("PASS", f"数据镜头 {n} 个")]
    w = json.loads((web_dir / "world.json").read_text(encoding="utf-8"))
    expected = w["grid"]["cols"] * w["grid"]["rows"]
    for l in doc["lenses"]:
        vals = l.get("values", [])
        if len(vals) != expected:
            out.append(("FAIL", f"lens {l['id']}: values {len(vals)} ≠ grid {expected}"))
        else:
            nn = sum(1 for v in vals if v is not None)
            out.append(("PASS", f"  {l['id']}: {nn}/{expected} 格有值"))
    return out
