"""wonders.json — 奇观层（P2b）。

数据为人工整理（data/hand/wonders.csv，UNESCO 世界遗产 + 3 处精选工程），
坐标为约略点位，吸附到最近的中国陆地格。
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "hand_wonders"]
PRODUCES = ["wonders.json"]

KINDS = {
    "natural": "自然奇观",
    "landmark": "地标",
    "monument": "遗迹",
    "university": "学府",
    "coastal": "海岸",
    "recreation": "游憩",
}

RULES = [
    {
        "id": "world_heritage", "kind": "natural", "kinds": ["natural", "landmark", "monument"], "year": 2024,
        "text": "UNESCO 世界遗产名录（中国）。自然遗产与文化遗产分开按列入年份排名（早列入者名次靠前）。"
                "中国南方喀斯特、长城等系列遗产取其代表点位。名单人工整理自 whc.unesco.org，坐标为约略点位。",
    },
    {
        "id": "curated", "kind": "landmark", "curated": True,
        "text": "项目精选（非数据排名）：三峡大坝（装机 22,500 MW）、京杭大运河（约 1,794 km）、坎儿井（约 1,100 条），"
                "及台湾四处——台北故宫（馆藏约 70 万件）、日月潭（湖面海拔 748 m）、阿里山（大塔山 2,663 m）、"
                "太鲁阁峡谷（约 20 km）。台湾无 UNESCO 世界遗产，此四处为人工精选，数字为约略公开资料。",
    },
]


def build() -> None:
    w = load_interim("_world")
    hw = load_interim("hand_wonders")
    grid = HexGrid(w["grid"]["radius"], w["grid"]["cols"], w["grid"]["rows"])
    proj = MapProjection(**w["projection"])
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    abbrs = [s["abbr"] for s in world["states"]]

    land_cells = [i for i, o in enumerate(w["owner"]) if o >= 0]
    land_xy = [grid.center(*grid.col_row(i)) for i in land_cells]

    def snap(x, y, max_km=60.0):
        best, best_d = None, max_km
        for i, (gx, gy) in zip(land_cells, land_xy):
            d = math.hypot(gx - x, gy - y)
            if d < best_d:
                best, best_d = i, d
        return best

    out, dropped = [], []
    for x in hw["wonders"]:
        px, py = proj(x["lon"], x["lat"])
        cell = grid.cell_at(px, py)
        if cell < 0 or w["owner"][cell] < 0:
            cell = snap(px, py)
            if cell is None:
                dropped.append(x["short"])
                continue
        owner = w["owner"][cell]
        out.append({
            "id": x["id"],
            "name": x["name"],
            "short": x["short"],
            "kind": x["kind"],
            "rule": x["rule"],
            "rank": x["rank"],
            "metrics": x["metric"],
            "x": round(px, 1),
            "y": round(py, 1),
            "cell": cell,
            "state": abbrs[owner] if owner >= 0 else None,
            "cells": [cell],
            "curated": x["rule"] == "curated",
        })
    print(f"    {len(out)} wonders placed ({len(dropped)} dropped: {dropped})")
    write_web("wonders.json", {
        "version": 1,
        "vintage": "UNESCO 世界遗产名录（2024 年度），人工整理",
        "sources": ["hand_wonders"],
        "rules": RULES,
        "kinds": KINDS,
        "national": None,
        "wonders": out,
    })


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "wonders.json"
    if not p.exists():
        return [("NOTE", "wonders.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    out = [("PASS", f"奇观 {len(doc['wonders'])} 处")]
    by_kind = {}
    for x in doc["wonders"]:
        by_kind[x["kind"]] = by_kind.get(x["kind"], 0) + 1
    out.append(("PASS", "分类：" + "，".join(f"{KINDS.get(k, k)} {v}" for k, v in sorted(by_kind.items()))))
    wpath = web_dir / "world.json"
    if wpath.exists():
        world = json.loads(wpath.read_text(encoding="utf-8"))
        n = world["grid"]["cols"] * world["grid"]["rows"]
        bad = [x["id"] for x in doc["wonders"] if not (isinstance(x["cell"], int) and 0 <= x["cell"] < n)]
        out.append(("PASS" if not bad else "FAIL", f"落格{'全部有效' if not bad else f'异常 {bad[:3]}'}"))
    out.append(("NOTE", "奇观名单与坐标为人工整理（UNESCO 名录），非数据管道自动生成"))
    return out
