"""cities.json — 城市点位、人口与成长等级（P1）。

数据来自 census_cities（leiii/census，七普人口 + 市域边界质心），
落位到 _world 的六边形网格上；省份归属由格子的 owner 决定。
经济字段除 population 外全部为 null（待 P3 统计年鉴接入）——缺数据绝不填 0。
"""

from __future__ import annotations

from ..core.store import load_interim, save_interim, write_web
from ..core.hexgrid import HexGrid
from ..core.geo import MapProjection

REQUIRES = ["_world", "census_cities"]
PRODUCES = ["cities.json"]

# 成长分级阈值（人口）：县城级 < 50 万 < 地级 < 200 万 < 大城市 < 500 万 < 特大 < 1000 万 < 超大
BIG = 3_000_000  # “都会区”横幅样式（对应 usaciv 的 metro）


def build() -> None:
    w = load_interim("_world")
    cc = load_interim("census_cities")
    cities_in = list(cc["cities"])

    # 台湾地区城市（六都 + 省辖市 + 11 县 + 金门，data/hand/tw_cities.csv，2020 户口普查）——
    # leiii/census 仅覆盖大陆，台湾地区按省份补齐；县按大陆地级市口径计县人口。id 用项目自定 7101xx/7102xx。
    import csv as _csv
    from ..core.paths import ROOT as _ROOT
    tw_csv = _ROOT / "data" / "hand" / "tw_cities.csv"
    if tw_csv.exists():
        for k, r in enumerate(_csv.DictReader(open(tw_csv, encoding="utf-8-sig", newline="")), 1):
            cities_in.append({
                "id": f"71{k:04d}",
                "name": r["name"],
                "short": r["short"],
                "province": r.get("province") or "台湾省",
                "code": f"71{k:04d}",
                "lon": float(r["lon"]),
                "lat": float(r["lat"]),
                "capital": False,
                "municipality": False,
                "pop2020": int(r["pop2020"]),
                "pop2010": None,
            })
        print(f"    台湾地区 {k} 市县并入")

    grid = HexGrid(w["grid"]["radius"], w["grid"]["cols"], w["grid"]["rows"])
    proj = MapProjection(**w["projection"])
    states = w["states"]  # fips 列表（与 world.json states 同序）
    # world.json 的 states 有 abbr；_world 只有 fips → 从 world.json 读
    import json as _json
    from pathlib import Path
    from ..core.paths import WEB_DATA
    world = _json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    abbrs = [s["abbr"] for s in world["states"]]
    # 省名（去后缀）→ abbr，用于行政归属校验
    import re as _re
    PROV_ABBR = {s["name"]: s["abbr"] for s in world["states"]}
    fixed_state = []

    out = []
    miss = 0
    dropped = []
    land_cells = [i for i, o in enumerate(w["owner"]) if o >= 0]
    land_xy = [grid.center(*grid.col_row(i)) for i in land_cells]

    import math as _m

    def snap(x, y, max_km=60.0):
        """最近的中国陆地格（不超过 max_km），无则 None。"""
        best, best_d = None, max_km
        for i, (gx, gy) in zip(land_cells, land_xy):
            d = _m.hypot(gx - x, gy - y)
            if d < best_d:
                best, best_d = i, d
        return best

    for c in cities_in:
        # 三沙市:市域质心在南海中部,距任一格网陆地 >60 km(snap 会丢弃);
        # 市政府驻西沙永兴岛——坐标覆盖为永兴岛,使三沙市入图(南海岛礁格已由 world.py 补入)。
        if c["name"] == "三沙市" and c.get("lon") is not None:
            c = {**c, "lon": 112.342, "lat": 16.831}
        if c["lon"] is None:
            miss += 1
            continue
        x, y = proj(c["lon"], c["lat"])
        cell = grid.cell_at(x, y)
        # 城市质心落在水域或图外（群岛/袖珍城市）：吸附到 60 km 内最近的中国陆地格，否则丢弃
        if cell < 0 or w["owner"][cell] < 0:
            cell = snap(x, y)
            if cell is None:
                dropped.append(c["name"])
                continue
            x, y = grid.center(*grid.col_row(cell))
        owner = w["owner"][cell]
        prov = [abbrs[owner]] if 0 <= owner < len(abbrs) else []
        # 行政归属校验：census 的 province 字段（权威行政归属）与落格省不一致时以 census 为准。
        # 跨界质心个案：深圳市质心落在 GADM 香港格（深港边界 25 km 格网下），实际属广东。
        expect = PROV_ABBR.get(_re.sub(r"(省|市|维吾尔自治区|壮族自治区|回族自治区|自治区)$", "", c.get("province") or ""))
        if expect and prov and prov[0] != expect:
            prov = [expect]
            fixed_state.append(f"{c['short']}→{expect}")
        pop = c["pop2020"]
        out.append({
            "id": c["code"],
            "name": c["short"],
            "full": f"{c['name']}（{c['province']}）",
            "states": prov,
            "metro": pop >= BIG,
            "capital": bool(c["capital"]),
            "x": round(x, 1),
            "y": round(y, 1),
            "cell": cell,
            "population": float(pop),
            "yields": {"gold": None},
            "ranks": {},
        })
    out.sort(key=lambda c: -c["population"])

    # 估算人口密度（邻近分配法）：每个中国陆地格划归最近的中心城市，城市的"影响区面积"
    # = 分到的格数 × 单格面积（25 km 尖顶六边形 ≈ 1,623.8 km²）；密度 = 七普人口 ÷ 影响区面积。
    # 这是估算口径（真实建成区面积不在数据集内），供城市间横向对比，标签中注明。
    HEX_KM = w["grid"]["radius"]  # 25 km
    HEX_AREA_KM2 = 3 * (3 ** 0.5) / 2 * HEX_KM * HEX_KM
    city_cells = [c["cell"] for c in out]
    area = [0.0] * len(out)
    for i, o in enumerate(w["owner"]):
        if o < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        best, best_d = None, None
        for k, cell in enumerate(city_cells):
            px, py = grid.center(*grid.col_row(cell))
            d = (px - cx) ** 2 + (py - cy) ** 2
            if best_d is None or d < best_d:
                best, best_d = k, d
        area[best] += HEX_AREA_KM2
    for k, c in enumerate(out):
        if area[k] > 0 and c["population"]:
            c["area_est_km2"] = round(area[k], 1)
            c["density_est"] = round(c["population"] / area[k], 1)

    # 城市级 GDP：维基头部 51 城（含香港，优先）→ gdp_bulletins 榜单补全其余（311 市，台湾未列如实 null）。
    # 人均 = GDP ÷ 七普人口（2024 GDP ÷ 2020 人口，混合口径已在年鉴注明）。
    gdp = {}
    try:
        gdp = load_interim("wiki_city_gdp")["cities"]
    except FileNotFoundError:
        print("    （wiki_city_gdp 未处理，城市 GDP 为 null）")
    for c in out:
        g = gdp.get(c["name"])
        if g:
            c["gdp"] = g["gdp_usd"]
            c["gdp_year"] = 2024
            c["yields"] = {"gold": g["gdp_usd"]}
            c["gdp_per_capita"] = g["gdp_usd"] / c["population"] if c["population"] else None
        else:
            c["gdp"] = None
            c["gdp_year"] = None
            c["yields"] = {"gold": None}
            c["gdp_per_capita"] = None

    # gdp_bulletins（百家号整理的 311 市 2024 GDP 榜单）：只填维基没有的，重叠城市以维基为准
    try:
        more = load_interim("gdp_bulletins")["cities"]
    except FileNotFoundError:
        more = {}
        print("    （gdp_bulletins 未处理，GDP 仅头部城市）")
    filled = 0
    for c in out:
        if c["gdp"] is None and c["name"] in more:
            g = more[c["name"]]
            c["gdp"] = g["gdp_usd"]
            c["gdp_year"] = 2024
            c["yields"] = {"gold": g["gdp_usd"]}
            c["gdp_per_capita"] = g["gdp_usd"] / c["population"] if c["population"] else None
            filled += 1
    if more:
        names = {c["name"] for c in out}
        extra = sorted(set(more) - names)
        print(f"    榜单补全 {filled} 城；榜单 {len(extra)} 名未匹配本项目城市"
              f"（省直辖县级市等）: {extra[:10]}")
        # 两源重叠城市一致性抽查（维基 vs 榜单，>2% 报警）
        big = [(n, gdp[n]["gdp_usd"], more[n]["gdp_usd"]) for n in gdp if n in more]
        drift = [n for n, w, b in big if abs(w - b) / w > 0.02]
        if drift:
            print(f"    ! 两源差异 >2%: {drift[:8]}")

    # 年鉴 25-2 表（省会城市与计划单列市主要指标，36 城）：三产 GDP 结构、财政、存款、社零、
    # 进出口、高校在校生、医院、执业医师。单位亿元（人民币）→ 美元按 2024 年均汇率 7.1217；
    # 人口类为原始数。存入 c["yb"]，供城市视图展示（36 城之外如实无此字段）。
    FX2024 = 7.1217
    try:
        cs = load_interim("yearbook_2025").get("city_stats") or {}
    except FileNotFoundError:
        cs = {}
        print("    （yearbook_2025 未处理，城市无年鉴 25-2 指标）")
    yb_n = 0
    for c in out:
        s = cs.get(c["name"])
        if not s:
            continue
        usd = lambda v: v * 1e8 / FX2024 if v is not None else None
        c["yb"] = {
            "year": 2024,
            "gdp_primary": usd(s.get("gdp_primary")), "gdp_secondary": usd(s.get("gdp_secondary")),
            "gdp_tertiary": usd(s.get("gdp_tertiary")),
            "fiscal_revenue": usd(s.get("fiscal_revenue")), "fiscal_expenditure": usd(s.get("fiscal_expenditure")),
            "household_deposits": usd(s.get("household_deposits")), "retail_sales": usd(s.get("retail_sales")),
            "trade_total": usd(s.get("trade_total")),
            "college_students": s.get("college_students"), "hospitals": s.get("hospitals"),
            "physicians": s.get("physicians"),
        }
        yb_n += 1
    if cs:
        print(f"    年鉴 25-2 指标并入 {yb_n} 城（三产/财政/存款/社零/外贸/高校/医疗）")

    # 年鉴 19-16（35 个大中城市房地产，2024）：完成投资、销售面积、平均售价（元/m² 原始口径）。
    # 存入 c["re"]，城市画像"房地产"板块（35 城之外无此字段）。
    try:
        hsg = load_interim("yearbook_2025").get("housing_cities") or {}
    except FileNotFoundError:
        hsg = {}
    FX = 7.1429
    re_n = 0
    for c in out:
        h = hsg.get(c["name"])
        if not h:
            continue
        c["re"] = {
            "year": 2024,
            "invest": h["invest"] * 1e8 / FX if h.get("invest") else None,
            "invest_housing": h["invest_housing"] * 1e8 / FX if h.get("invest_housing") else None,
            "sales_area": h.get("sales_area"),       # 万 m²
            "construction_area": h.get("construction_area"),  # 万 m²
            "price": h.get("price"),                 # 元/m²（新建商品房平均销售价格）
            "price_housing": h.get("price_housing"),  # 元/m²（住宅）
        }
        re_n += 1
    if hsg:
        print(f"    年鉴 19-16 房地产并入 {re_n} 城（投资/销售/均价）")

    # 排名：人口全员有名次；GDP / 人均 / 金币（=GDP）只有有值的城参与
    with_gdp = [c for c in out if c["gdp"] is not None]
    gdp_rank = {c["id"]: r for r, c in enumerate(sorted(with_gdp, key=lambda x: -x["gdp"]), 1)}
    gpc_rank = {c["id"]: r for r, c in enumerate(
        sorted([c for c in out if c["gdp_per_capita"]], key=lambda x: -x["gdp_per_capita"]), 1)}
    for rank, c in enumerate(out, 1):
        c["ranks"] = {
            "population": rank,
            "gdp": gdp_rank.get(c["id"]),
            "gdp_per_capita": gpc_rank.get(c["id"]),
            "growth": None,
            "gold": gdp_rank.get(c["id"]),
        }
    print(f"    城市 GDP 覆盖 {len(with_gdp)}/{len(out)}（头部城市，含香港）")

    n_land = sum(1 for c in out if c["cell"] >= 0 and w["owner"][c["cell"]] >= 0)
    print(f"    {len(out)} cities, {n_land} on China land cells, {miss} without coords, "
          f"{sum(1 for c in out if not c['states'])} without province, dropped: {dropped}")
    if fixed_state:
        print(f"    行政归属修正 {len(fixed_state)} 城（census 权威口径）: {', '.join(fixed_state)}")
    write_web("cities.json", out)
    save_interim("_cities", {"cities": [{k: c[k] for k in ("id", "name", "cell", "population")} for c in out]})


def check(web_dir) -> list[tuple[str, str]]:
    import json

    p = web_dir / "cities.json"
    if not p.exists():
        return [("NOTE", "cities.json 尚未生成")]
    cities = json.loads(p.read_text(encoding="utf-8"))
    out = [("PASS", f"城市 {len(cities)} 个，按人口降序")]
    top = ", ".join(f"{c['name']} {c['population'] / 1e4:.0f}万" for c in cities[:5])
    out.append(("PASS", f"人口前五：{top}"))
    n_gdp = sum(1 for c in cities if c.get("gdp"))
    out.append(("PASS", f"城市 GDP 覆盖 {n_gdp}/{len(cities)}（2024：维基头部 51 城含香港 + 统计局公报榜单 311 市；"
                         f"台湾原表未列如实 null）"))
    no_state = sum(1 for c in cities if not c["states"])
    if no_state:
        out.append(("WARN", f"{no_state} 个城市未落在任何省份格（含边界城市）"))
    return out
