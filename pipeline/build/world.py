"""中国的地图本体：六边形网格、水陆、地形起伏、省级归属、河流。

沿用 usaciv 的构建算法（7 采样点多数归属、潮汐湾修正、条形水域缝合、谷地缓降），
替换为：中国 Albers 投影、GADM 省级边界、中国地形分级阈值。
地表覆盖（cover）暂为 0（待接入 ESA CCI / GlobeLand30，见项目手册 §3.2）。

Also saves interim "_world" (grid + projection + per-cell province/water) so other
builders can drop their data onto the same hexes.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["gadm", "natural_earth", "etopo"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = 25.0
MARGIN_KM = 200.0

# 南海诸岛:GADM 省界(学术边界数据)不含南海,而三沙市(海南省)辖西沙、中沙、南沙群岛。
# 25 km 格网下岛礁面积远小于一格(最大太平岛约 0.5 km²),无法由高程采样自然成陆;
# 按主要岛礁手工补格,全部归属海南省。坐标为公开地理事实(标准地图口径);
# 海拔为近似值(自然岛 2-8 m,吹填岛约 5 m,曾母暗沙为水下暗沙以 0 m 示意)。
# ETOPO 未覆盖南海(15°N 以南),这些格的高程取手工值,邻近海格由 near_land 规则转为海岸色。
SOUTH_CHINA_SEA_ISLANDS = [
    # 西沙群岛(三沙市驻地)
    ("永兴岛", 112.342, 16.831, 8),   # 三沙市政府驻地
    ("七连屿", 112.318, 16.945, 5),
    ("中建岛", 111.637, 15.776, 3),
    ("珊瑚岛", 111.606, 16.523, 5),
    # 中沙群岛
    ("黄岩岛", 117.751, 15.146, 2),
    # 南沙群岛:主要自然岛与沙洲
    ("太平岛", 114.365, 10.378, 4),   # 南沙最大自然岛
    ("中业岛", 114.217, 11.033, 3),
    ("西月岛", 115.023, 11.057, 2),
    ("南威岛", 111.929, 8.639, 3),
    ("景宏岛", 114.253, 9.528, 3),
    ("马欢岛", 114.255, 10.745, 2),
    ("费信岛", 115.032, 10.745, 2),
    ("安波沙洲", 111.933, 7.875, 2),
    # 南沙群岛:大型礁(人工岛)
    ("永暑礁", 112.927, 9.549, 5),
    ("美济礁", 115.533, 9.867, 5),
    ("渚碧礁", 114.160, 10.920, 5),
    ("华阳礁", 112.833, 8.867, 4),
    ("赤瓜礁", 114.283, 9.717, 4),
    # 领土最南端(水下暗沙)
    ("曾母暗沙", 112.358, 3.975, 0),
]

# Cell owner codes (besides province index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanac read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
COAST_DEPTH_M = -200
WATER_TABLE = [
    {"id": LAND, "name": "陆地", "rule": "六边形的 7 个采样点（中心 + 6 邻域方向）中至少 4 个落在 GADM 省界或 Natural Earth 国家轮廓内，"
                "除非格中心是海且 ETOPO1 均值位于海平面及以下，或至少一半采样点低于海平面（潮汐滩涂保持水域）。"},
    {"id": OCEAN, "name": "海洋", "color": "#1b4266", "rule": "深于 200 m 且不与陆地相邻的海。"},
    {"id": COAST, "name": "海岸", "color": "#2d6d97", "rule": "与陆地格相邻的海，或水深浅于 200 m（ETOPO1 均值）。"},
    {"id": LAKE, "name": "湖泊", "color": "#3a80b0", "rule": "水域格（多数采样点在陆地轮廓之外），Natural Earth 湖泊点数多于海点，或高于海平面。"},
]

WATER_NOTE = (
    "GADM 省界与 Natural Earth 国家轮廓不完全重合。ETOPO1 均值高于海平面（且低于一半采样点低于海平面）的海格，"
    "在其 6 个邻格中至少 4 个是陆地、或同时与中国陆地和外国陆地相接时，转为陆地并取邻格多数归属。"
    "覆盖不足半个六边形的窄水库划为陆地，其河流从中穿过。当格中心是海且 ETOPO1 均值在海平面及以下、"
    "或至少一半采样点低于海平面时，潮汐滩涂（如江苏辐射沙洲）保持水域。海格的高程取其低于海平面的 "
    "ETOPO1 采样均值（即水深）。"
)

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -100  # ETOPO 采样低于此值的陆地格内样本视作海床（吐鲁番盆地下缘会被截断，属可接受的美学损失）
# 中国三级阶梯重标定阈值（详见《cn-civ 落地实施手册》§4）
RELIEF_TABLE = [
    {"id": FLAT, "name": "平原", "rule": "格内高程标准差 < 70 m。"},
    {"id": HILLS, "name": "丘陵", "rule": "格内高程标准差 ≥ 70 m。"},
    {"id": MOUNTAINS, "name": "山地", "rule": "格内高程标准差 ≥ 200 m，或平均高程 ≥ 1,800 m。"},
    {"id": PEAKS, "name": "雪山", "rule": "平均高程 ≥ 4,000 m（青藏高原、天山雪线以上）。"},
]
RELIEF_NOTE = (
    "基于 ETOPO1 采样（约 9 km 间距，每格约 20 个样本），仅统计高程 ≥ -100 m 的样本，海湾与海床不计入；"
    "无合格样本时使用全部样本。水域格一律为平原。"
)


def classify_relief(mean: float, std: float) -> int:
    if mean >= 4000:
        return PEAKS
    if std >= 200 or mean >= 1800:
        return MOUNTAINS
    if std >= 70:
        return HILLS
    return FLAT


def is_valley_floor(samples: list) -> bool:
    """True when the lower 60% of a hex's land samples is flat lowland (within 60 m, under 400 m): the hex is mostly
    valley floor even if a range at its edge makes the whole hex's spread look hilly or mountainous."""
    if len(samples) < 6:
        return False
    v = sorted(samples)
    lo = v[: max(3, int(len(samples) * 0.6))]
    return lo[-1] < 400 and lo[-1] - lo[0] < 60


# 地表覆盖表（中国 12 类）。cover 数据尚未接入（全部为 0），表先行定义以便前端渲染与后续 builder 对齐。
COVER = [
    (1, "forest_deciduous", "落叶阔叶林", "#4f7a35", "华北落叶阔叶林、东北温带混交。"),
    (2, "forest_evergreen", "常绿针叶林", "#2f5a3a", "大兴安岭落叶松、西南高山针叶。"),
    (3, "forest_mixed", "混交林", "#43703f", "长白山、秦巴山地。"),
    (4, "scrub", "荒漠灌丛", "#c9b07a", "戈壁、荒漠草原、柴达木。"),
    (5, "grassland", "草原", "#a9b35a", "内蒙古草甸草原、青藏高寒草甸。"),
    (6, "paddy", "水田", "#8fb04e", "江南、两湖、成都平原。"),
    (7, "dryland", "旱地", "#c2b84e", "华北平原、东北黑土。"),
    (8, "wetland", "湿地", "#4f8a6e", "三江平原、若尔盖、滨海滩涂。"),
    (9, "urban", "建成区", "#8a8378", "城镇开发边界占格内陆地 ≥ 30%。"),
    (10, "barren", "裸地", "#bfae95", "塔克拉玛干、裸岩、盐壳。"),
    (11, "ice", "冰雪", "#e8eef2", "青藏高原冰川积雪。"),
]
COVER_NOTE = (
    "地表覆盖数据尚未接入（当前全部为 0/无）。计划接入 ESA CCI 300 m（免注册）或 GlobeLand30 30 m（需申请），"
    "映射规则见项目手册 §2.3。"
)
PCT_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 2.0) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.5) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        for a in range(len(lines)):
            for b in range(len(lines)):
                if a == b or not lines[a] or not lines[b]:
                    continue
                la, lb = lines[a], lines[b]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]


def build() -> None:
    gadm = load_interim("gadm")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")

    states = gadm["states"]

    # Projection: fit China's provinces with a margin. 南海诸岛点纳入范围,
    # 使网格覆盖至曾母暗沙(中国领土最南端)。
    probe = MapProjection(0, 0, 0)
    xs, ys = [], []
    for s in states:
        for ring in s["rings"]:
            for lon, lat in ring:
                x, y = probe._albers(lon, lat)
                xs.append(x)
                ys.append(y)
    for _, lon, lat, _ in SOUTH_CHINA_SEA_ISLANDS:
        x, y = probe._albers(lon, lat)
        xs.append(x)
        ys.append(y)
    proj = MapProjection(min(xs), max(ys), MARGIN_KM)
    width = max(xs) - min(xs) + 2 * MARGIN_KM
    height = max(ys) - min(ys) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    grid {grid.cols}×{grid.rows} = {grid.size} hexes of {HEX_RADIUS_KM:g} km")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states])
    foreign_idx = ShapeIndex([shape(c["rings"]) for c in ne["countries"]], cell_km=200)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]])

    # --- elevation statistics per hex (land samples and all samples) -----------------------------
    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    samples_land = [[] for _ in range(grid.size)]  # land altitudes, for the peak height and the valley-floor test
    below_sea = [0] * grid.size  # ETOPO samples below 0 m ...
    below_sum = [0.0] * grid.size  # ... and their altitude sum
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M:
            samples_land[i].append(alt)

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    # --- ownership: majority of 7 sample points --------------------------------------------------
    offsets = [(0.0, 0.0)] + [
        (0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)), 0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        # 潮汐滩涂（如江苏辐射沙洲）不足半个格：格中心是海且 ETOPO 均值不高于海平面时保持水域。
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            us = [k for k in land if k >= 0]
            n_foreign = len(land) - len(us)
            if len(us) > n_foreign or (len(us) == n_foreign and kinds[0] != FOREIGN):
                owner[i] = majority(us, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            above_sea = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above_sea or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN

    # Sliver fix: GADM 与 Natural Earth 轮廓不重合处在陆地上留下水格（如边境线两侧）。
    # ETOPO 均值高于海平面的非湖水格，若至少 4 个邻格是陆地、或同时与中国和外国陆地相接，则转为陆地。
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} sliver water hexes turned into land")

    # --- 南海诸岛手工补格(西沙/中沙/南沙,归海南省三沙市) --------------------------------
    # 同格岛礁只留第一个(名字记录在 build 日志);邻海格在下方 water 分类中由
    # near_land 规则自动转 COAST,形成环礁海岸色。
    hi_idx = next((k for k, s in enumerate(states) if s["name"] == "海南"), None)
    scs_cells = {}
    if hi_idx is not None:
        for name, lon, lat, alt in SOUTH_CHINA_SEA_ISLANDS:
            i = grid.cell_at(*proj(lon, lat))
            if i < 0:
                print(f"    ! 南海诸岛 {name} 落在网格外")
                continue
            scs_cells.setdefault(i, (name, alt))
        for i in scs_cells:
            owner[i] = hi_idx
            water[i] = LAND
        print(f"    南海诸岛 {len(scs_cells)} 格: "
              + "、".join(n for n, _ in scs_cells.values()))
    else:
        print("    ! 未找到海南省(GADM states),南海诸岛未补格")

    # --- elevation, water depth classes and relief -------------------------------------------------
    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size
    valley_floor = 0
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = mean_std(stats_land[i])
            if m is None:
                m, sd = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue  # elev 0, flat
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i]):
                relief[i] -= 1  # mostly flat lowland with a range at one edge (四川盆地边缘)
                valley_floor += 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000  # outside the elevation window: assume deep ocean
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > COAST_DEPTH_M else OCEAN

    # 南海诸岛格:ETOPO 无南海样本(15°N 以南),elev 为 0;改为手工近似海拔。
    for i, (_, alt) in scs_cells.items():
        elev[i] = alt
    print(f"    {no_elev} hexes without elevation samples; {valley_floor} valley-floor hexes eased one relief class")

    # --- land cover: 待接入（全 0） ---------------------------------------------------------------
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in PCT_KEYS}

    # --- rivers ----------------------------------------------------------------------------------
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river: dict[tuple, list] = {}
    for r in ne["rivers"]:
        if r["rank"] > 8:
            continue
        line = [proj(lon, lat) for lon, lat in r["line"]]
        if (r.get("featurecla") or "").startswith("Lake Centerline"):
            parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        else:
            parts = clip_polyline(line, width, height)
        by_river.setdefault((r["name"], r["rank"]), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue
            pts = simplify(piece, 4.0)
            if len(pts) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 1) for p in pts for v in p]})

    # --- 南海九段线(9 段短线,参考标准画法) ---------------------------------------------------------
    # 9 条短弧段,每段约 120 km,段间大间隔(约 300 km),形成 U 形围绕南海诸岛。
    # 开口朝东北(台湾方向)。位置通过 SCS 岛礁格 map km 坐标锚定。
    scs_islands = []
    for i in range(grid.size):
        o = owner[i]
        if o >= 0:
            col_i, row_i = grid.col_row(i)
            cx_i, cy_i = grid.center(col_i, row_i)
            if cy_i > 3800:
                scs_islands.append((cx_i, cy_i))

    if scs_islands:
        _xs = [x for x, _ in scs_islands]
        _ys = [y for _, y in scs_islands]
        _wmin, _wmax = min(_xs), max(_xs)
        _nmin, _nmax = min(_ys), max(_ys)
        _cx = (_wmin + _wmax) / 2 + 80   # 中心略偏东南(九段线在岛礁外围)
        _cy = (_nmin + _nmax) / 2 - 60   # 中心略偏南(弧线包络南部)
        _rx = (_wmax - _wmin) / 2 + 280  # 椭圆水平半轴
        _ry = (_nmax - _nmin) / 2 + 280  # 椭圆垂直半轴

        # 9 个角度(度):从东北开口顺时针到西南再到南再上东岸
        # 参考图:1(东北台湾南) 2(菲律宾西) 3(中东沙) 4(东南) 5(南) 6(南偏西) 7(西南) 8(西) 9(西北)
        # 地图 y 向下,标准数学角度取负。U 形开口在东北 ≈ 45° 方向,缺口约 40°。
        # 从 200°(西南偏西)顺时针减到 -20°(东北偏东),跳过开口区(-20°~20°)
        _angles = [200, 178, 156, 134, 112, 90, 68, 46, 24]

        scs_lines = []
        for ang in _angles:
            ar = math.radians(ang)
            # 圆弧上的中心点
            px = _cx + _rx * math.cos(ar)
            py = _cy - _ry * math.sin(ar)
            # 段方向 = 切线方向(垂直于半径,短线段)
            dx = -_ry * math.sin(ar) / math.hypot(_rx * math.cos(ar), _ry * math.sin(ar))
            dy = _rx * math.cos(ar) / math.hypot(_rx * math.cos(ar), _ry * math.sin(ar))
            half = 60  # 每段半长 60 km → 全长 120 km
            scs_lines.append([
                round(px - dx * half, 1), round(py - dy * half, 1),
                round(px + dx * half, 1), round(py + dy * half, 1),
            ])

        print(f"    南海九段线: {len(scs_lines)} 段(围绕 {len(scs_islands)} 格岛礁)")
        # 校验不穿岛
        violations = 0
        for line in scs_lines:
            mx, my = (line[0] + line[2]) / 2, (line[1] + line[3]) / 2
            for ix, iy in scs_islands:
                if math.hypot(mx - ix, my - iy) < HEX_RADIUS_KM * 1.5:
                    violations += 1
        print(f"    穿岛校验(1.5R): {violations} 处 {'✅' if violations == 0 else '⚠️'}")
        for k, l in enumerate(scs_lines):
            print(f"      段{k+1}: ({l[0]:.0f},{l[1]:.0f})→({l[2]:.0f},{l[3]:.0f})")
    else:
        scs_lines = []
        print("    南海九段线: 无岛礁格")

    cover_table = [{"id": 0, "key": "none", "name": "无", "rule": "水域、外国陆地，或尚未接入地表覆盖数据。"}] + [
        {"id": cid, "key": key, "name": name, "color": color, "rule": rule}
        for cid, key, name, color, rule in COVER
    ]
    tables = {
        "water": WATER_TABLE,
        "relief": RELIEF_TABLE,
        "cover": cover_table,
        "notes": {"water": WATER_NOTE, "relief": RELIEF_NOTE, "cover": COVER_NOTE},
    }
    states_out = [{"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]} for s in states]
    county = [-1] * grid.size
    write_web(
        "world.json",
        {
            "version": 2,
            "grid": grid.to_dict(),
            "width": round(width, 1),
            "height": round(height, 1),
            "margin": MARGIN_KM,
            "owner": owner,
            "county": county,
            "elev": elev,
            "elev_max": elev_max,
            "water": water,
            "relief": relief,
            "cover": cover,
            "pct": pct,
            "tables": tables,
            "states": states_out,
            "counties": [],
            "rivers": rivers,
            "scs_lines": scs_lines,
        },
    )
    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "county_samples": [[] for _ in range(grid.size)],
            "states": [s["fips"] for s in states],
            "counties": [],
            "water": water,
            "cover": cover,
            "pct": pct,
        },
    )
    land_cn = sum(1 for i in range(grid.size) if owner[i] >= 0)
    print(f"    {land_cn} China land hexes, {sum(1 for o in owner if o == FOREIGN)} foreign, "
          f"{sum(1 for o in owner if o == WATER)} water; {len(rivers)} river lines")


def check(web_dir) -> list[tuple[str, str]]:
    """数据质量检查（供 pipeline check 调用）。"""
    import json

    out = []
    p = web_dir / "world.json"
    if not p.exists():
        return [("NOTE", "world.json 尚未生成")]
    w = json.loads(p.read_text(encoding="utf-8"))
    n = w["grid"]["cols"] * w["grid"]["rows"]
    out.append(("PASS", f"网格 {w['grid']['cols']}×{w['grid']['rows']} = {n} 格，半径 {w['grid']['radius']} km"))
    land = sum(1 for o in w["owner"] if o >= 0)
    share = land / n if n else 0.0
    # 中国陆地约占全图 4 成（生产网格 122×120 中 5,772/14,640 ≈ 39%）；按占比校验以适配任意网格尺寸，
    # 主要捕捉投影/归属整体回归（全水或几乎全陆地）。
    out.append(("PASS" if 0.2 <= share <= 0.8 else "WARN", f"中国陆地格 {land}（{share:.0%}，预期约 40%）"))
    out.append(("PASS" if w["states"] else "FAIL", f"省级区划 {len(w['states'])} 个（预期 34）"))
    peaks = sum(1 for r in w["relief"] if r == 3)
    out.append(("NOTE", f"雪山格 {peaks}、河流 {len(w['rivers'])} 条"))
    # 南海诸岛:最南中国陆地格应在网格底部附近(曾母暗沙 ≈ 4.0°N,底部 margin 200 km ≈ 5 行)
    rows = w["grid"]["rows"]
    south = max((i // w["grid"]["cols"] for i, o in enumerate(w["owner"]) if o >= 0), default=-1)
    out.append(("PASS" if south >= rows - 8 else "FAIL",
                f"南海诸岛:最南陆地格行 {south + 1}/{rows}(曾母暗沙一带)"))
    out.append(("NOTE", "地表覆盖未接入：cover 全 0（见 COVER_NOTE）"))
    return out
