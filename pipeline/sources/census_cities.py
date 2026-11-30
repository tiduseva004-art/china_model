import csv
import json
import math
import re
import urllib.request

from ..core.source import Source, SourceInfo

# 中国地级市人口面板（2010 六普 / 2020 七普），北京大学 Dong Lei 等整理发布（leiii/census）。
# 人口为市域常住人口；不含港澳台。coord 列为市域边界 WKT，取质心作为城市点位。
URL = "https://raw.githubusercontent.com/leiii/census/main/data/census/census_city_2010-2020_v1.csv"
FILE = "census_city_2010-2020_v1.csv"
BLOB = "360724579dd06bce8478966a1e378acc6d15669a"  # GitHub API 备用下载（raw 偶发被重置时）

# 直辖市与省会（city_code 前两位 = 省代码；直辖市 city_code==province_code）
MUNICIPALITIES = {"110000": "北京", "120000": "天津", "310000": "上海", "500000": "重庆"}
CAPITALS = {"110100": "北京", "130100": "石家庄", "140100": "太原", "150100": "呼和浩特", "210100": "沈阳",
            "220100": "长春", "230100": "哈尔滨", "320100": "南京", "330100": "杭州", "340100": "合肥",
            "350100": "福州", "360100": "南昌", "370100": "济南", "410100": "郑州", "420100": "武汉",
            "430100": "长沙", "440100": "广州", "450100": "南宁", "460100": "海口", "510100": "成都",
            "520100": "贵阳", "530100": "昆明", "610100": "西安", "620100": "兰州", "630100": "西宁",
            "640100": "银川", "650100": "乌鲁木齐", "120100": "天津", "310100": "上海", "500100": "重庆"}

_NUM = re.compile(r"(-?\d+\.?\d*) (-?\d+\.?\d*)")


def wkt_centroid(wkt: str):
    """多环多边形：取面积最大的环（主地块）的质心。群岛城市（舟山、汕尾）不能把所有环串成一个环算。"""
    ring = []
    rings = [ring]
    for x, y in ((float(a), float(b)) for a, b in re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", wkt)):
        ring.append((x, y))
    # 按环切分：上一个环结束时相邻点跳变大 → 新环。简化：以 WKT 的 ),( 分隔更可靠
    parts = re.split(r"\)\s*,\s*\(", wkt.strip())
    rings = []
    for part in parts:
        pts = [(float(a), float(b)) for a, b in re.findall(r"(-?\d+\.?\d*) (-?\d+\.?\d*)", part)]
        if len(pts) >= 3:
            rings.append(pts)
    if not rings:
        return None
    best, best_a = None, 0.0
    for pts in rings:
        a = 0.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + [pts[0]]):
            a += x0 * y1 - x1 * y0
        a = abs(a)
        if a > best_a:
            best, best_a = pts, a
    pts = best
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + [pts[0]]):
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(a) < 1e-9:
        return None
    return cx / (3 * a), cy / (3 * a)


class CensusCities(Source):
    info = SourceInfo(
        id="census_cities",
        title="中国地级市人口（六普/七普）",
        publisher="leiii/census（Dong Lei 等，北京大学）",
        homepage="https://github.com/leiii/census",
        license="公开数据集（引用：Mapping Evolving Population Geography in China, 2022）",
        description="369 个地级行政区 2010 与 2020 年常住人口，由 2,317 份地方公报人工整理并与普查年鉴合并；"
                    "附市域边界（coord 列），取质心作为城市点位。",
        used_for=["城市点位", "人口产出", "城市成长等级", "城市横幅"],
    )

    def fetch(self, force=False):
        try:
            self.download(URL, FILE, force=force)
            return
        except Exception as e:
            print(f"    raw.githubusercontent 下载失败（{e}），改走 GitHub blobs API")
        req = urllib.request.Request(
            f"https://api.github.com/repos/leiii/census/git/blobs/{BLOB}",
            headers={"User-Agent": "china_model-pipeline"},
        )
        import base64
        d = json.load(urllib.request.urlopen(req, timeout=180))
        data = base64.b64decode(d["content"])
        (self.raw_dir).mkdir(parents=True, exist_ok=True)
        (self.raw_dir / FILE).write_bytes(data)
        print(f"    经 blobs API 下载 {len(data) / 1e6:.1f} MB（未入溯源清单，sha256 需另行核对）")

    def process(self):
        rows = csv.DictReader(open(self.raw_dir / FILE, encoding="utf-8-sig"))
        cities = []
        for r in rows:
            try:
                pop20 = float(r["popu_2020"])
            except (KeyError, ValueError, TypeError):
                continue
            pop10 = None
            try:
                pop10 = float(r["popu_2010"])
            except (KeyError, ValueError, TypeError):
                pass
            code = r.get("city_code") or ""
            centroid = wkt_centroid(r.get("coord") or "")
            name = (r.get("city") or "?").replace("市", "", 1) if r.get("city") else "?"
            if name.endswith("自治州") or name.endswith("地区") or name.endswith("盟"):
                pass  # 保留完整地名
            cities.append({
                "id": code,
                "name": r.get("city") or "?",
                "short": name,
                "province": r.get("province") or "",
                "code": code,
                "lon": round(centroid[0], 4) if centroid else None,
                "lat": round(centroid[1], 4) if centroid else None,
                "capital": code in CAPITALS,
                "municipality": code[:2] + "0000" in MUNICIPALITIES and code.endswith("0100") or code[:6] in MUNICIPALITIES,
                "pop2020": round(pop20),
                "pop2010": round(pop10) if pop10 else None,
            })
        cities.sort(key=lambda c: -c["pop2020"])
        print(f"    {len(cities)} cities, {sum(1 for c in cities if c['lon'] is None)} without centroid")
        return {
            "vintage": "第七次全国人口普查（2020），经 leiii/census 整理",
            "_files": [FILE],
            "cities": cities,
        }
