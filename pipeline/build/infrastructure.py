"""地图改良物：公路与铁路栅格化到六边形连线（P2a）。

沿用 usaciv 的连线算法（4 km 采样 → 落格 → 去抖动 → 六边形连线），中国化：
- 公路 0 级 = 高速（expressway 或 Major Highway/Beltway 类型），1 级 = scalerank ≤ 6 的干线
- 铁路 0 级（干线）= scalerank ≤ 5，1 级 = ≤ 7；邻国线路按外轮廓裁剪
- 港口/机场暂为空数组（待交通运输部公开名单手工 CSV，P2b），契约形状保持完整
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["_world", "natural_earth_roads", "natural_earth"]
PRODUCES = ["infrastructure.json"]

SAMPLE_KM = 4.0
MAJOR_MAX_SCALERANK = 6
MAJOR_TYPES = {"Major Highway", "Beltway"}
RAIL_MAX_SCALERANK = 7
RAIL_MAIN_SCALERANK = 5
ROAD_CLASSES = [{"id": "expressway", "name": "高速公路"}, {"id": "major", "name": "干线公路"}]
RAIL_TIERS = [{"id": "main", "name": "铁路干线"}, {"id": "secondary", "name": "支线铁路"}]
HUBS = {"L": "大型枢纽（2000 万+ 旅客）", "M": "中型枢纽（1000 万+）", "S": "小型枢纽（200 万+）", "N": "其他百万级机场"}

# 港口 state 行政修正个案：锚定格几何最近邻跨了行政边界时，按港区行政归属修正 state（点位不变）。
# 珠江口：深圳港距香港格心 28 km、最近广东格 38 km。
PORT_STATE_FIX = {"深圳港": "GD"}

RULES = {
    "roads": "Natural Earth 1:10m 中国公路，每 4 km 采样并吸附到格心连线。0 级：所有高速公路（Natural Earth 标记的 "
             "expressway 或 Major Highway/Beltway 类型）。1 级：scale rank ≤ 6 的其余干线公路（且同两格间无更高级公路时保留）。",
    "rail": "Natural Earth 1:10m 铁路（scale rank ≤ 7），每 4 km 采样并吸附到格心连线；0 级干线为 scale rank ≤ 5。"
            "邻国线路被裁剪。Natural Earth 约覆盖中国实际铁路网的一半，且不含运量或归属数据。",
    "ports": "全球集装箱港口前 50 中的 16 个中国港口（2025 年，维基百科整理自各港务局/交通运输部）。"
             "数值口径为集装箱吞吐量（TEU），非总货物吨位；港区坐标为人工整理的约略点位，吸附到最近陆地格。",
    "airports": "2025 年旅客吞吐量前约 100 位的中国机场（维基百科整理自民航局公开数据）。"
                "坐标按 ICAO 配对 OurAirports 公有领域数据集，吸附到最近的中国陆地格。"
                "枢纽分级按旅客量：L ≥ 2000 万，M ≥ 1000 万，S ≥ 200 万，N 其余。",
}


# ------------------------------------------------------------------ hex helpers（与 usaciv 相同）

def _axial(grid: HexGrid, cell: int) -> tuple[int, int]:
    col, row = grid.col_row(cell)
    return col - (row - (row & 1)) // 2, row


def _from_axial(grid: HexGrid, q: int, r: int) -> int:
    col = q + (r - (r & 1)) // 2
    if 0 <= col < grid.cols and 0 <= r < grid.rows:
        return grid.index(col, r)
    return -1


def hex_distance(grid: HexGrid, a: int, b: int) -> int:
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    return (abs(q1 - q2) + abs(r1 - r2) + abs((q1 + r1) - (q2 + r2))) // 2


def hex_walk(grid: HexGrid, a: int, b: int) -> list[int]:
    n = hex_distance(grid, a, b)
    if n <= 1:
        return [a, b] if a != b else [a]
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    out = []
    for i in range(n + 1):
        t = i / n
        x = q1 + (q2 - q1) * t + 1e-6
        z = r1 + (r2 - r1) * t + 1e-6
        y = -x - z
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy <= dz:
            rz = -rx - ry
        c = _from_axial(grid, rx, rz)
        if c >= 0 and (not out or out[-1] != c):
            out.append(c)
    return out


def sample_cells(grid: HexGrid, pts: list[tuple[float, float]], keep=None) -> list[list[int]]:
    runs, run = [], []

    def add(x, y):
        nonlocal run
        if keep is not None and not keep(x, y):
            if len(run) > 1:
                runs.append(run)
            run = []
            return
        c = grid.cell_at(x, y)
        if c < 0:
            return
        if not run or run[-1] != c:
            run.append(c)

    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / SAMPLE_KM))
        for i in range(steps):
            t = i / steps
            add(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    if pts:
        add(*pts[-1])
    if len(run) > 1:
        runs.append(run)
    return runs


def straighten(grid: HexGrid, run: list[int]) -> list[int]:
    out = []
    for c in run:
        while len(out) >= 2 and c in grid.neighbours(out[-2]):
            out.pop()
        if not out or out[-1] != c:
            out.append(c)
    return out


def links_of(grid: HexGrid, run: list[int]) -> list[tuple[int, int]]:
    out = []
    run = straighten(grid, [c for path in ([run[0]], *(hex_walk(grid, a, b)[1:] for a, b in zip(run, run[1:])))
                            for c in path])
    for a, b in zip(run, run[1:]):
        path = hex_walk(grid, a, b)
        for u, v in zip(path, path[1:]):
            if u != v:
                out.append((u, v) if u < v else (v, u))
    return out


# ------------------------------------------------------------------ roads and rail

def build_roads(grid, proj, owner, ne):
    cls_of = defaultdict(lambda: 9)
    names = defaultdict(Counter)
    for f in ne["roads"]:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        express = f["expressway"] == 1 or (f["type"] in MAJOR_TYPES and f.get("level") is None)
        major = sr <= MAJOR_MAX_SCALERANK or (f["expressway"] and f["type"] in MAJOR_TYPES)
        if not (express or major):
            continue
        cls = 0 if (f["expressway"] or f["type"] in MAJOR_TYPES and sr <= 3) else 1
        name = f["name"]
        for line in f["lines"]:
            pts = [proj(lon, lat) for lon, lat in line]
            for run in sample_cells(grid, pts):
                for a, b in links_of(grid, run):
                    if owner[a] < 0 and owner[b] < 0:
                        continue
                    if owner[a] == -2 or owner[b] == -2:
                        continue  # 进入邻国
                    if cls < cls_of[(a, b)]:
                        cls_of[(a, b)] = cls
                        names[(a, b)].clear()
                    if cls == cls_of[(a, b)] and name:
                        names[(a, b)][name] += 1
    roads = []
    for (a, b), cls in sorted(cls_of.items()):
        nm = names[(a, b)].most_common(1)[0][0] if names[(a, b)] else None
        roads.append([a, b, cls, nm])
    return roads


def build_rail(grid, proj, owner, ne, foreign_idx):
    tier_of = {}

    def keep(x, y):
        return foreign_idx.locate(x, y) < 0

    for f in ne["rail"]:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        if sr > RAIL_MAX_SCALERANK:
            continue
        tier = 0 if sr <= RAIL_MAIN_SCALERANK else 1
        for line in f["lines"]:
            pts = [proj(lon, lat) for lon, lat in line]
            for run in sample_cells(grid, pts, keep):
                for a, b in links_of(grid, run):
                    if owner[a] == -2 or owner[b] == -2 or (owner[a] < 0 and owner[b] < 0):
                        continue
                    tier_of[(a, b)] = min(tier, tier_of.get((a, b), 9))
    return [[a, b, t] for (a, b), t in sorted(tier_of.items())]


def build() -> None:
    world = load_interim("_world")
    grid, proj, owner = HexGrid(**world["grid"]), MapProjection(**world["projection"]), world["owner"]
    ne = load_interim("natural_earth_roads")
    foreign = load_interim("natural_earth")["countries"]
    foreign_idx = ShapeIndex([Shape([[proj(lon, lat) for lon, lat in r] for r in c["rings"]]) for c in foreign],
                             cell_km=100)
    roads = build_roads(grid, proj, owner, ne)
    rail = build_rail(grid, proj, owner, ne, foreign_idx)

    # --- 通用：落格吸附（港口与机场共用） ---
    import json as _json
    from ..core.paths import WEB_DATA as _WEB
    world_doc = _json.loads((_WEB / "world.json").read_text(encoding="utf-8"))
    abbrs = [s["abbr"] for s in world_doc["states"]]
    land_cells = [i for i, o in enumerate(owner) if o >= 0]
    land_xy = [grid.center(*grid.col_row(i)) for i in land_cells]

    def snap(x, y, max_km=60.0):
        # 平方距离比较：best_d 存平方值，阈值也用平方值（km²）。
        best, best_d = None, max_km * max_km
        for i, (gx, gy) in zip(land_cells, land_xy):
            d = (gx - x) ** 2 + (gy - y) ** 2
            if d < best_d:
                best, best_d = i, d
        return best

    # --- 港口（wiki_ports 集装箱吞吐量 × 人工港区坐标） ---
    ports = []
    try:
        wp = load_interim("wiki_ports")["ports"]
        for p in wp:
            x, y = proj(p["lon"], p["lat"])
            cell = grid.cell_at(x, y)
            if cell < 0 or owner[cell] < 0:
                cell = snap(x, y)
                if cell is None:
                    continue
            ports.append({
                "id": p["en"].replace(" / ", "-").replace(" ", "-"),
                "name": p["name"],
                "type": p["type"],
                "rank": p["rank"] if p["rank"] and p["rank"] <= 50 else 99,
                "tons": p["teu_k"] * 1000,  # 千 TEU → TEU（口径为集装箱吞吐量，见 rules）
                "domestic": None, "foreign": None, "imports": None, "exports": None,
                "year": 2025,
                "x": round(x, 1), "y": round(y, 1), "cell": cell,
                "county": None, "cbsa": None,
                "state": PORT_STATE_FIX.get(p["name"]) or
                         (abbrs[owner[cell]] if owner[cell] >= 0 else None),
            })
        ports.sort(key=lambda p: p["rank"])
        print(f"    ports: {len(ports)} placed")
    except FileNotFoundError:
        print("    （wiki_ports 未处理，港口为空）")

    # --- 机场（wiki_airports 吞吐量 × ourairports 坐标） ---
    airports = []
    try:
        wa = load_interim("wiki_airports")["airports"]
        oa = {a["icao"]: a for a in load_interim("ourairports")["airports"]}
        no_coord = 0
        for a in wa:
            ge = oa.get(a["icao"]) or (oa.get("Z" + a["icao"]) if a["icao"] and not a["icao"].startswith("Z") else None)
            if not ge:
                no_coord += 1
                continue
            x, y = proj(ge["lon"], ge["lat"])
            cell = grid.cell_at(x, y)
            if cell < 0 or owner[cell] < 0:
                cell = snap(x, y)
                if cell is None:
                    continue
            p = a["enplanements"]
            hub = "L" if p >= 20e6 else "M" if p >= 10e6 else "S" if p >= 2e6 else "N"
            airports.append({
                "id": a["iata"] or a["icao"],
                "name": a["name"],
                "city": a["city"],
                "hub": hub,
                "enplanements": a["enplanements"],
                "enplanements_prev": None,
                "cargo_lbs": round(a["cargo_t"] * 2204.62) if a.get("cargo_t") else None,
                "year": 2025,
                "x": round(x, 1), "y": round(y, 1), "cell": cell,
                "county": None, "cbsa": None,
                "state": abbrs[owner[cell]] if owner[cell] >= 0 else None,
            })
        airports.sort(key=lambda a: -(a["enplanements"] or 0))
        print(f"    airports: {len(airports)} placed, {no_coord} without coordinates")
    except FileNotFoundError as e:
        print(f"    （机场源未处理：{e.filename}）")

    ne_vintage = load_interim_payload("natural_earth_roads")["vintage"]
    # --- 断头路闭合(必须在 write_web 之前执行,否则闭合结果不落 JSON) -------------------------------------
    # 采样断接造成的假断头:端点格度=1,但邻格度≥2(说明路网从那里经过,只是采样没连上)。
    # 补一条连线闭合。真末梢(邻格全无路或度全=1)保持不连(如实呈现偏远末端)。
    def close_dead_ends(links, label):
        deg = defaultdict(int)
        for l in links:
            deg[l[0]] += 1
            deg[l[1]] += 1
        existing = {(min(l[0], l[1]), max(l[0], l[1])) for l in links}
        added = 0
        max_rounds = 3
        for _round in range(max_rounds):
            ends = [c for c, d in deg.items() if d == 1 and owner[c] >= 0]
            if not ends:
                break
            closed = 0
            for cell in ends:
                # 只在六边形格的 6 个真实邻格中找(非 8 方向)
                best_nb, best_d = None, 1
                for nb in grid.neighbours(cell):
                    if owner[nb] < 0:
                        continue
                    nd = deg.get(nb, 0)
                    if nd > best_d:
                        best_nb, best_d = nb, nd
                if best_nb is not None:
                    a, b = min(cell, best_nb), max(cell, best_nb)
                    if (a, b) not in existing:
                        tier = links[0][2] if links else 0
                        links.append([a, b, tier])
                        existing.add((a, b))
                        deg[cell] += 1
                        deg[best_nb] += 1
                        closed += 1
            if closed == 0:
                break
            added += closed
        remaining = sum(1 for c, d in deg.items() if d == 1 and owner[c] >= 0)
        print(f"    {label} 断头闭合: 补 {added} 条连线,剩余真末梢 {remaining} 个")

    n_close_road = close_dead_ends(roads, "公路")
    n_close_rail = close_dead_ends(rail, "铁路")

    doc = {
        "version": 1,
        "vintage": {"roads": ne_vintage, "rail": ne_vintage, "ports": "2025 年集装箱吞吐量（维基百科整理）",
                    "airports": "2025 年终统计（维基百科整理，转引民航局）"},
        "sources": ["natural_earth_roads"] + (["wiki_airports", "ourairports"] if airports else [])
                   + (["wiki_ports"] if ports else []),
        "rules": RULES,
        "road_classes": ROAD_CLASSES,
        "rail_tiers": RAIL_TIERS,
        "hubs": HUBS,
        "roads": roads,
        "rail": rail,
        "ports": ports,
        "airports": airports,
    }
    write_web("infrastructure.json", doc)
    road_cells = {c for a, b, *_ in roads for c in (a, b) if owner[c] >= 0}
    rail_cells = {c for a, b, _ in rail for c in (a, b) if owner[c] >= 0}
    land = sum(1 for o in owner if o >= 0)
    n0 = sum(1 for r in roads if r[2] == 0)
    print(f"    roads: {n0} 高速 + {len(roads) - n0} 干线连线，覆盖 {len(road_cells)}/{land} 陆地格；"
          f"rail: {len(rail)} 连线覆盖 {len(rail_cells)} 格；airports: {len(airports)}")


def check(web_dir: Path) -> list[tuple[str, str]]:
    path = Path(web_dir) / "infrastructure.json"
    if not path.exists():
        return [("NOTE", "infrastructure.json 尚未生成")]
    out = []
    doc = json.loads(path.read_text())
    for k in ("version", "vintage", "sources", "road_classes", "roads", "rail", "ports", "airports"):
        if k not in doc:
            out.append(("FAIL", f"infrastructure.json 缺少 '{k}'"))
    if any(lv == "FAIL" for lv, _ in out):
        return out
    wpath = Path(web_dir) / "world.json"
    world = json.loads(wpath.read_text()) if wpath.exists() else None
    if not world or "grid" not in world:
        return out + [("NOTE", "infrastructure.json: world.json 不可用，跳过格子校验")]
    grid = HexGrid(world["grid"]["radius"], world["grid"]["cols"], world["grid"]["rows"])
    owner = world.get("owner") or []
    n = grid.size

    def bad_link(link, ncls):
        if not isinstance(link, list) or len(link) < 3:
            return "shape"
        a, b, c = link[:3]
        if not all(isinstance(v, int) for v in (a, b, c)):
            return "types"
        if not (0 <= a < b < n):
            return "order/range"
        if b not in grid.neighbours(a):
            return "not neighbours"
        if len(owner) == n and owner[a] < 0 and owner[b] < 0:
            return "no China land end"
        if not 0 <= c < ncls:
            return "class"
        return None

    for key, ncls in (("roads", len(doc["road_classes"])), ("rail", len(doc.get("rail_tiers") or [0, 1]))):
        links = doc[key]
        bad = [(l, why) for l in links if (why := bad_link(l, ncls))]
        pairs = [tuple(l[:2]) for l in links if isinstance(l, list)]
        dup = len(pairs) - len(set(pairs))
        if bad or dup:
            out.append(("FAIL", f"infrastructure.json {key}: {len(bad)} 条坏连线（例 {bad[:2]}），{dup} 条重复"))
        else:
            cells = {c for l in links for c in l[:2]}
            out.append(("PASS", f"infrastructure.json {key}: {len(links)} 条邻格连线，覆盖 {len(cells)} 格"))
    if not doc["ports"]:
        out.append(("NOTE", "infrastructure.json ports: 待 P2b 接入"))
    if not doc["airports"]:
        out.append(("NOTE", "infrastructure.json airports: 待 P2b 接入"))

    # 点位-格心几何一致性：吸附上限 60 km（+2 km 容差），state 与锚定格归属一致
    # （PORT_STATE_FIX 登记的行政修正个案除外）。防止吸附回归（如错省错格）。
    abbrs = [s.get("abbr") for s in world.get("states", [])]
    for key in ("ports", "airports"):
        far, wrong = [], []
        for it in doc.get(key) or []:
            cx, cy = grid.center(*grid.col_row(it["cell"]))
            if math.hypot(it["x"] - cx, it["y"] - cy) > 62:
                far.append(it.get("name"))
            if abbrs and len(owner) == n and owner[it["cell"]] >= 0 \
                    and it.get("state") and it["state"] != abbrs[owner[it["cell"]]] \
                    and not (key == "ports" and it.get("name") in PORT_STATE_FIX):
                wrong.append(f"{it.get('name')}({it['state']})")
        if far:
            out.append(("FAIL", f"infrastructure.json {key}: {len(far)} 处点位距锚定格心 >60 km"
                                f"（例 {far[:3]}）——吸附可能回归"))
        elif doc.get(key):
            out.append(("PASS", f"infrastructure.json {key}: {len(doc[key])} 处点位距锚定格心 ≤60 km"))
        if wrong:
            out.append(("FAIL", f"infrastructure.json {key}: {len(wrong)} 处 state 与锚定格归属不符"
                                f"（例 {wrong[:3]}）"))

    size = path.stat().st_size
    if size > 300_000:
        out.append(("WARN", f"infrastructure.json 达 {size / 1e3:.0f} kB（eager 文件建议 <300 kB）"))
    return out
