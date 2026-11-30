from ..core.geo import bbox_intersects, geojson_lines, load_geojson
from ..core.source import Source, SourceInfo

# Pinned to a release tag so the content (and sha256) cannot change under the same URL.
TAG = "v5.1.2"
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
BBOX = (60.0, 12.0, 142.0, 58.0)  # 中国地图窗及边距


class NaturalEarthRoads(Source):
    """Natural Earth 1:10m 公路与铁路（地图示意层）。与中国 1:50m 水陆源分离，避免 world 依赖这两个约 45 MB 文件。"""

    info = SourceInfo(
        id="natural_earth_roads",
        title="Natural Earth 1:10m 公路与铁路",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="公有领域",
        description="中国主要公路与干线铁路的 1:10m 线状数据，作为地图艺术绘制（公路/铁路画在格心连线之间），"
                    "不含交通量或归属数据；线路年代较旧，铁路覆盖约为实际路网的一半。"
                    f"文件固定于 natural-earth-vector 发布版 {TAG}。",
        used_for=["地图上的公路", "地图上的铁路"],
    )

    FILES = ["ne_10m_roads", "ne_10m_railroads"]

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def process(self):
        roads, rail, types = [], [], {}
        for f in load_geojson(self.raw_dir / self._path("ne_10m_roads")):
            p = f["properties"]
            # NE 只给美洲道路标 sov_a3（其余为 null）：不按国家过滤，靠 bbox + builder 落格裁剪到中国陆地
            if p.get("featurecla") == "Ferry":
                continue
            types[p.get("type")] = types.get(p.get("type"), 0) + 1
            if p.get("type") == "Ferry Route":
                continue
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if not lines:
                continue
            roads.append({
                "level": p.get("level") or None,          # 主要为 None（中国无 Interstate/Federal 分级）
                "type": p.get("type") or None,            # Major Highway, Secondary Highway, Beltway, ...
                "name": (str(p.get("name")).strip() or None) if p.get("name") not in (None, "") else None,
                "expressway": 1 if p.get("expressway") == 1 else 0,
                "scalerank": p.get("scalerank"),
                "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines],
            })
        for f in load_geojson(self.raw_dir / self._path("ne_10m_railroads")):
            p = f["properties"]
            # 无国家字段：bbox 保留邻国线路，builder 裁剪到中国陆地。
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if lines:
                rail.append({"scalerank": p.get("scalerank"), "category": p.get("category"),
                             "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines]})
        print(f"    {len(roads)} 条中国公路要素（{types}），{len(rail)} 条铁路要素在图窗内")
        return {
            "vintage": f"Natural Earth {TAG}（1:10m）",
            "_files": [self._path(n) for n in self.FILES],
            "roads": roads,
            "rail": rail,
        }
