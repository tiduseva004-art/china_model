"""resources.json — 电力资源层（R 键）。

装机容量来自 wiki_power（维基按类型分表，火电 ≥ 5,000 MW）；
坐标来自表内坐标或 Wikidata 主干（规范化名称匹配：去 水电站/坝/发电厂/电厂 等后缀）。
两处都没有坐标的条目丢弃并打印。
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "wiki_power", "wikidata_power"]
PRODUCES = ["resources.json"]

SUFFIX = re.compile(r"(水电站|发电站|发电厂|电站|电厂|电厂站|大坝|坝|站|Power Station|Power Plant|Dam|Station|Plant|Farm)$")

TYPES = [
    {"id": "hydro", "name": "水电站", "icon": "r-hydro", "emoji": "💧", "color": "#4a86c6", "unit": "MW",
     "category": "energy", "source": "wiki_power",
     "description": "维基『中国电厂列表』水电表全量（含抽水蓄能）。"},
    {"id": "nuclear", "name": "核电站", "icon": "r-nuclear", "emoji": "⚛️", "color": "#e8d44c", "unit": "MW",
     "category": "energy", "source": "wiki_power",
     "description": "核电表全量（在运与在建）。"},
    {"id": "thermal", "name": "火电厂", "icon": "r-coal_plant", "emoji": "🔥", "color": "#c96542", "unit": "MW",
     "category": "energy", "source": "wiki_power",
     "description": "火电表中装机 ≥ 3,000 MW 的电厂（原表即全国最大火电列表，多为 2,000–4,000 MW 单厂；较小的火电不画）。"},
    {"id": "wind", "name": "风电基地", "icon": "r-wind", "emoji": "🌬️", "color": "#9ad0e8", "unit": "MW",
     "category": "energy", "source": "wiki_power",
     "description": "风电大基地（原表即国家级大基地列表；无坐标条目按地名人工定位或从 Wikidata 匹配）。"},
    {"id": "solar", "name": "光伏基地", "icon": "r-solar", "emoji": "☀️", "color": "#f0c060", "unit": "MW",
     "category": "energy", "source": "wiki_power",
     "description": "光伏大基地（原表即国家级大基地列表）。"},
]

NOTE = ("电厂与装机容量来自维基百科『List of power stations in China』（整理自各发电企业与主管部门公开资料）："
        "火电取装机 ≥ 3,000 MW（原表即最大火电列表），核电/水电/光伏/风电为原表大设施列表；潮汐（3.2 MW）不入图。"
        "坐标取自表内或 Wikidata（CC0，按中英文名称匹配）；两者皆无则丢弃。缺口：风电表部分条目仅按地名约略定位。")


def norm(name: str) -> str:
    n = re.sub(r"\[.*?\]|\s|（.*?）|\(.*?\)", "", str(name or ""))
    prev = None
    while prev != n:
        prev = n
        n = SUFFIX.sub("", n)
    return n


def build() -> None:
    w = load_interim("_world")
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    abbrs = [s["abbr"] for s in world["states"]]
    grid = HexGrid(w["grid"]["radius"], w["grid"]["cols"], w["grid"]["rows"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]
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

    wd = {}
    for p in load_interim("wikidata_power")["plants"]:
        for k in (p.get("zh"), p.get("en")):
            if k:
                wd.setdefault(norm(k), (p["lon"], p["lat"]))

    items, dropped, no_coord = [], [], 0
    for it in load_interim("wiki_power")["items"]:
        lon, lat = it["lon"], it["lat"]
        if lon is None:
            hit = wd.get(norm(it["name"])) or (wd.get(norm(it.get("en"))) if it.get("en") else None)
            if hit is None:
                no_coord += 1
                continue
            lon, lat = hit
        x, y = proj(lon, lat)
        cell = grid.cell_at(x, y)
        if cell < 0 or owner[cell] < 0:
            cell = snap(x, y)
            if cell is None:
                dropped.append(it["name"])
                continue
        items.append({
            "type": it["type"],
            "name": it["name"],
            "x": round(x, 1), "y": round(y, 1), "cell": cell,
            "value": it["mw"],
            "detail": f"装机 {it['mw']:,.0f} MW",
            "state": abbrs[owner[cell]] if owner[cell] >= 0 else None,
            "cbsa": None,
        })

    # 2) Wikidata 中的风电场/光伏电站（无装机字段，value=null 如实标注），按名称去重
    have = {norm(i["name"]) for i in items}
    added = 0
    for p in load_interim("wikidata_power")["plants"]:
        nm = str(p.get("zh") or p.get("en") or "")
        en = str(p.get("en") or "")
        is_wind = re.search(r"风电|风场|[Ww]ind [Ff]arm", nm + " " + en)
        is_solar = re.search(r"光伏|太阳能|[Ss]olar|[Pp]hotovoltaic", nm + " " + en)
        if not (is_wind or is_solar):
            continue
        name = p.get("zh") or p.get("en")
        if norm(name) in have:
            continue
        have.add(norm(name))
        x, y = proj(p["lon"], p["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0 or owner[cell] < 0:
            cell = snap(x, y)
            if cell is None:
                continue
        items.append({
            "type": "wind" if is_wind else "solar",
            "name": name, "x": round(x, 1), "y": round(y, 1), "cell": cell,
            "value": None, "detail": "容量未录（Wikidata 无装机字段）",
            "state": abbrs[owner[cell]] if owner[cell] >= 0 else None, "cbsa": None,
        })
        added += 1
    if added:
        print(f"    Wikidata 补充风/光 {added} 处（value=null）")

    # 汇总（契约：{类型 id: {count, value, unit}}，与 items 重算一致）
    type_ids = [t["id"] for t in TYPES]
    unit_of = {t["id"]: t["unit"] for t in TYPES}
    national, states_sum = {}, {}
    for it in items:
        tid = it["type"]
        row = national.setdefault(tid, {"count": 0, "value": 0.0, "unit": unit_of[tid]})
        row["count"] += 1
        if it["value"]:
            row["value"] += it["value"]
        if it["state"]:
            s = states_sum.setdefault(it["state"], {})
            srow = s.setdefault(tid, {"count": 0, "value": 0.0, "unit": unit_of[tid]})
            srow["count"] += 1
            if it["value"]:
                srow["value"] += it["value"]

    write_web("resources.json", {
        "version": 1,
        "vintage": "维基整理 + Wikidata 坐标（下载日期）",
        "sources": ["wiki_power", "wikidata_power"],
        "types": TYPES,
        "items": items,
        "summary": {"note": NOTE, "national": national, "states": states_sum},
    })
    print(f"    {len(items)} plants placed（{no_coord} 无坐标丢弃，{len(dropped)} 落格失败丢弃: {dropped[:6]}）")
    print("    分类: " + ", ".join(
        f"{t['name']} {national[t['id']]['count']} 处 {national[t['id']]['value'] / 1000:,.0f} GW"
        for t in TYPES if t["id"] in national))


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "resources.json"
    if not p.exists():
        return [("NOTE", "resources.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    out = []
    out.append(("PASS", f"电力资源 {len(doc['items'])} 处"))
    for t in doc["types"]:
        n = sum(1 for i in doc["items"] if i["type"] == t["id"])
        gw = sum(i["value"] or 0 for i in doc["items"] if i["type"] == t["id"]) / 1000
        out.append(("PASS", f"{t['name']}: {n} 处，合计 {gw:,.0f} GW（无装机者不计）"))

    # 点位-格心几何一致性：吸附上限 60 km（+2 km 容差）；state 与锚定格归属一致。
    # 防止吸附回归（如错省错格：曾把辽宁红沿河核电站错归海南）。
    wpath = web_dir / "world.json"
    if wpath.exists():
        world = json.loads(wpath.read_text(encoding="utf-8"))
        grid = HexGrid(world["grid"]["radius"], world["grid"]["cols"], world["grid"]["rows"])
        owner, abbrs = world.get("owner") or [], [s.get("abbr") for s in world.get("states", [])]
        n = grid.size
        far, wrong = [], []
        for it in doc["items"]:
            cx, cy = grid.center(*grid.col_row(it["cell"]))
            if math.hypot(it["x"] - cx, it["y"] - cy) > 62:
                far.append(it.get("name"))
            if abbrs and len(owner) == n and owner[it["cell"]] >= 0 \
                    and it.get("state") and it["state"] != abbrs[owner[it["cell"]]]:
                wrong.append(f"{it.get('name')}({it['state']})")
        if far:
            out.append(("FAIL", f"resources.json: {len(far)} 处点位距锚定格心 >60 km（例 {far[:3]}）——吸附可能回归"))
        else:
            out.append(("PASS", f"resources.json: {len(doc['items'])} 处点位距锚定格心 ≤60 km"))
        if wrong:
            out.append(("FAIL", f"resources.json: {len(wrong)} 处 state 与锚定格归属不符（例 {wrong[:3]}）"))

    out.append(("NOTE", "火电 ≥3,000 MW 阈值；坐标为表内或 Wikidata 匹配；风电部分按地名定位（见 summary.note）"))
    return out
