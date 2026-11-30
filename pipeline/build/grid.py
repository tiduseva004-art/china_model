"""grid.json — 特高压电网一张图（线路 + 换流站/落点）。

线路来自 wiki_uhv（已建成 48 条）；起讫点坐标由地名词典（人工整理的约略点位，含中英文键）
与 cities.json 城市坐标共同解析；解析不到两端点的线路丢弃并打印。
换流站 = 直流线路的端点（同名合并，统计其汇聚的线路数）。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "wiki_uhv"]
PRODUCES = ["grid.json"]

# 地名 → 约略坐标（lon, lat）。水坝、换流站、片区等非城市点位人工整理；
# 城市名（南阳/郑州…）由 builder 自动查 cities.json，无需列在这里。
PLACE = {
    # 水电站 / 能源基地
    "向家坝": (104.40, 28.60), "锦屏": (101.60, 28.20), "溪洛渡": (103.65, 28.25),
    "糯扎渡": (100.40, 22.60), "乌东德": (102.60, 26.10), "白鹤滩": (103.00, 27.30),
    "雅中": (102.30, 27.90), "金上": (99.00, 29.00), "攀西": (101.70, 26.60),
    "哈密": (93.50, 42.80), "准东": (89.20, 44.50), "扎鲁特": (120.90, 44.60),
    "上海庙": (107.50, 38.20), "蒙西": (107.50, 39.60), "锡盟": (116.00, 44.00),
    "酒泉": (98.50, 39.70), "格尔木": (94.90, 36.40), "陇东": (107.60, 35.70),
    "晋北": (113.30, 40.10), "晋东南": (113.10, 36.20), "陕北": (109.70, 38.30),
    "榆横": (109.70, 38.30), "滇西": (100.20, 25.60), "藏东南": (95.30, 29.20),
    # 片区 / 落点
    "苏南": (120.60, 31.30), "浙北": (120.10, 30.90), "浙西": (119.60, 29.10),
    "皖南": (118.40, 31.30), "川南": (104.60, 28.80), "天府南": (104.30, 30.30),
    "成都东": (104.20, 30.70), "雄安": (116.00, 39.00), "张北": (114.70, 41.20),
    "胜利": (118.70, 37.40), "青州": (118.50, 36.70), "怀来": (115.50, 40.40),
    "天津南": (117.20, 38.90), "京津冀": (116.40, 39.90), "粤港澳": (113.50, 22.90),
    "大湾区": (113.50, 22.90), "青海": (100.60, 36.30), "达拉特": (110.00, 40.40),
    # 省级名（线路起讫用省名时，取省会或主要落点）
    "广东": (113.30, 23.10), "湖南": (113.00, 28.20), "江苏": (118.80, 32.00), "山东": (117.00, 36.70),
    "河南": (113.60, 34.70), "湖北": (114.30, 30.60), "江西": (115.90, 28.70), "浙江": (120.20, 30.30),
    "安徽": (117.30, 31.90), "四川": (104.10, 30.70), "广西": (108.30, 22.80), "宁夏": (105.20, 37.50),
    "甘肃": (103.80, 36.10), "福建": (119.30, 26.10), "贵州": (106.60, 26.60), "灵州": (106.30, 38.10),
    "晋中": (112.80, 37.70), "武汉": (114.30, 30.60), "上海": (121.47, 31.23), "重庆": (106.55, 29.56),
    # 英文名兜底（昆柳龙等工程的英文名端点）
    "Wudongde": (102.60, 26.10), "Guangxi": (108.30, 22.80), "Guangdong": (113.30, 23.10),
    "Yunnan": (100.00, 25.50), "Southern Jiangsu": (120.60, 31.30), "Zhejiang West": (119.60, 29.10),
    "Zhejiang North": (120.10, 30.90), "South Anhui": (118.40, 31.30), "Shengli": (118.70, 37.40),
    "Xilingol League": (116.00, 44.00), "SE Tibet": (95.30, 29.20),
}

RULES = {
    "lines": "已建成特高压线路（维基整理自国家电网/南方电网公开资料）：±800/±1100 kV 直流与 1000 kV 交流。"
             "画法为起讫点间的直线（词典解析的约略点位），非真实路径；交流虚线、直流实线。",
    "stations": "直流线路端点为换流站，交流端点为变电站/落点（同名合并）。坐标为约略点位。",
    "note": "配电站（配电网络节点）无公开全国名录，不入图；线路不表示真实走廊，仅连接起讫点。",
}


def build() -> None:
    w = load_interim("_world")
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    abbrs = [s["abbr"] for s in world["states"]]
    grid = HexGrid(w["grid"]["radius"], w["grid"]["cols"], w["grid"]["rows"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]

    # 城市坐标表（中文名 → lon/lat）
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    city_xy = {}
    for c in cities:
        if c["population"] and c["name"] not in city_xy:
            inv = proj.inverse(c["x"], c["y"]) if hasattr(proj, "inverse") else None
            if inv:
                city_xy[c["name"]] = inv  # (lon, lat)

    def locate(token: str):
        token = token.strip()
        if token in PLACE:
            return PLACE[token]
        if token in city_xy:
            return city_xy[token]
        # 城市全名（XX市）含 token
        for k in city_xy:
            if token and (k.startswith(token) or k.endswith(token)) and len(k) <= len(token) + 2:
                return city_xy[k]
        return None

    lines, dropped, stations = [], [], {}
    for i, ln in enumerate(load_interim("wiki_uhv")["lines"]):
        # 起讫点：优先中文名拆分，不足两端则用英文名
        toks = [t for t in re.split(r"[-—－]", ln["cn"]) if t.strip()]
        pts = []
        for t in toks:
            p = locate(t)
            if p:
                pts.append(p)
        if len(pts) < 2:
            toks_en = [t.strip() for t in re.split(r"[-–—]", ln["en"]) if t.strip()]
            pts = []
            for t in toks_en:
                p = locate(t)
                if p:
                    pts.append(p)
        if len(pts) < 2:
            dropped.append(ln["cn"])
            continue
        xy = []
        for lon, lat in pts:
            x, y = proj(lon, lat)
            xy += [round(x, 1), round(y, 1)]
        cell = grid.cell_at(xy[0], xy[1])
        lines.append({
            "id": f"uhv{i+1}", "name": ln["cn"] or ln["en"], "type": ln["type"],
            "kv": ln["kv"], "gw": ln["gw"], "km": ln["km"], "year": ln["year"],
            "pts": xy, "state": abbrs[owner[cell]] if cell >= 0 and owner[cell] >= 0 else None,
            "from": toks[0] if toks else "", "to": toks[-1] if len(toks) > 1 else "",
        })
        # 换流站/落点登记（直流才叫换流站）
        for t, (lon, lat) in zip(toks, pts):
            key = t.strip()
            x, y = proj(lon, lat)
            c = grid.cell_at(x, y)
            st = stations.setdefault(key, {
                "name": key, "x": round(x, 1), "y": round(y, 1), "cell": c, "dc": 0, "ac": 0, "lines": [],
            })
            st["dc" if ln["type"] == "dc" else "ac"] += 1
            st["lines"].append(ln["cn"] or ln["en"])

    stations = [s for s in stations.values() if s["dc"] > 0 or s["ac"] > 0]
    for s in stations:
        s["kind"] = "换流站" if s["dc"] > 0 else "变电站"
        s["n"] = len(s["lines"])
        s["state"] = abbrs[owner[s["cell"]]] if s["cell"] >= 0 and owner[s["cell"]] >= 0 else None

    write_web("grid.json", {
        "version": 1,
        "vintage": "维基百科整理（国家电网/南方电网公开资料）",
        "sources": ["wiki_uhv"],
        "rules": RULES,
        "lines": lines,
        "stations": stations,
    })
    n_dc = sum(1 for l in lines if l["type"] == "dc")
    print(f"    {len(lines)} lines（直流 {n_dc}，交流 {len(lines) - n_dc}），{len(stations)} 个换流站/落点；"
          f"丢弃 {len(dropped)}: {dropped[:8]}")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "grid.json"
    if not p.exists():
        return [("NOTE", "grid.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    out = [("PASS", f"特高压线路 {len(doc['lines'])} 条（直流 {sum(1 for l in doc['lines'] if l['type'] == 'dc')}）")]
    out.append(("PASS", f"换流站/落点 {len(doc['stations'])} 个"))
    gw = sum(l.get("gw") or 0 for l in doc["lines"])
    out.append(("NOTE", f"合计输送功率约 {gw:,.0f} GW；线路为起讫点直线（约略点位），非真实路径（见 rules）"))
    return out
