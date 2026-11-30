from ..core.geo import geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

# GADM 4.1 中国省级行政区（Level 1，含港澳）+ 台湾省（TWN Level 1，并入为省）。
# 边界画法为学术数据，公开使用前请对照自然资源部标准地图校核。
BASE = "https://geodata.ucdavis.edu/gadm/gadm4.1/json"

# 省级简称（拼音缩写），与 world.json states[].abbr 对应。
ABBR = {
    "Anhui": "AH", "Beijing": "BJ", "Chongqing": "CQ", "Fujian": "FJ", "Gansu": "GS", "Guangdong": "GD",
    "Guangxi": "GX", "Guizhou": "GZ", "Hainan": "HI", "Hebei": "HE", "Heilongjiang": "HL", "Henan": "HA",
    "Hong Kong": "HK", "Hubei": "HB", "Hunan": "HN", "Inner Mongolia": "NM", "Jiangsu": "JS", "Jiangxi": "JX",
    "Jilin": "JL", "Liaoning": "LN", "Macau": "MO", "Ningxia": "NX", "Qinghai": "QH", "Shaanxi": "SN",
    "Shandong": "SD", "Shanghai": "SH", "Shanxi": "SX", "Sichuan": "SC", "Tianjin": "TJ", "Tibet": "XZ",
    "Xinjiang": "XJ", "Yunnan": "YN", "Zhejiang": "ZJ", "Taiwan": "TW",
}
# 中文名（GADM 英文名 → 中文省名）。
CN = {
    "Anhui": "安徽", "Beijing": "北京", "Chongqing": "重庆", "Fujian": "福建", "Gansu": "甘肃", "Guangdong": "广东",
    "Guangxi": "广西", "Guizhou": "贵州", "Hainan": "海南", "Hebei": "河北", "Heilongjiang": "黑龙江", "Henan": "河南",
    "HongKong": "香港", "Hong Kong": "香港", "Hubei": "湖北", "Hunan": "湖南", "Inner Mongolia": "内蒙古",
    "NeiMongol": "内蒙古", "Jiangsu": "江苏", "Jiangxi": "江西",
    "Jilin": "吉林", "Liaoning": "辽宁", "Macau": "澳门", "Ningxia": "宁夏", "NingxiaHui": "宁夏", "Qinghai": "青海",
    "Shaanxi": "陕西", "Shandong": "山东", "Shanghai": "上海", "Shanxi": "山西", "Sichuan": "四川", "Tianjin": "天津",
    "Tibet": "西藏", "Xizang": "西藏", "Xinjiang": "新疆", "XinjiangUygur": "新疆", "Yunnan": "云南", "Zhejiang": "浙江",
    "Taiwan": "台湾", "Taipei": "台北", "NewTaipei": "新北", "Kaohsiung": "高雄", "Taichung": "台中", "Tainan": "台南",
}
# 拼音缩写补充（GADM 实际英文名）。
ABBR.update({
    "NeiMongol": "NM", "XinjiangUygur": "XJ", "NingxiaHui": "NX", "Xizang": "XZ",
    "HongKong": "HK", "Macau": "MO",
})


class GadmProvinces(Source):
    info = SourceInfo(
        id="gadm",
        title="GADM 4.1 中国省级行政区划",
        publisher="GADM（全球行政区划数据库）",
        homepage="https://gadm.org/",
        license="仅限非商业学术使用，需注明来源",
        description="34 个省级行政区（含港澳台）的边界多边形。注意：GADM 为学术数据，国界与省级边界画法"
                    "与自然资源部标准地图存在差异，本项目仅为示意性可视化，不作为标准地图使用。",
        used_for=["省级归属（地图分色）", "省界绘制", "投影包围盒"],
    )

    FILES = [("CHN", "gadm41_CHN_1.json"), ("TWN", "gadm41_TWN_1.json")]

    def fetch(self, force=False):
        for _iso, fn in self.FILES:
            self.download(f"{BASE}/{fn}", fn, force=force)

    def process(self):
        provinces: dict[str, dict] = {}
        tw_rings: list = []  # 台湾本岛各县市环 → 合并为一省
        for iso, fn in self.FILES:
            for f in load_geojson(self.raw_dir / fn):
                p = f["properties"]
                code = p.get("GID_1") or f"{iso}.?"
                if code.split(".")[0].startswith("Z"):
                    continue  # GADM 的争议边界副本（Z02/Z03/Z08），只保留 CHN 主版本
                en = p.get("NAME_1") or p.get("NAME_0") or "?"
                rings = geojson_rings(f["geometry"])
                if not rings:
                    continue
                rings = [[(round(x, 4), round(y, 4)) for x, y in r] for r in rings]
                if iso == "TWN":
                    if en == "Fujian":  # 金门、马祖等福建沿海岛屿 → 并入福建省
                        if "福建" in provinces:
                            provinces["福建"]["rings"].extend(rings)
                        else:
                            provinces["福建"] = {
                                "fips": "CHN.4_1", "abbr": "FJ", "name": "福建", "en": "Fujian", "rings": list(rings),
                            }
                    else:
                        tw_rings.extend(rings)
                    continue
                cn = CN.get(en, en)
                if cn in provinces:  # 同名合并（不应发生，保险）
                    provinces[cn]["rings"].extend(rings)
                else:
                    provinces[cn] = {
                        "fips": code, "abbr": ABBR.get(en, en[:2].upper()), "name": cn, "en": en, "rings": list(rings),
                    }
        # 台湾省：GADM TWN 的各县市合并为省级行政区
        provinces["台湾"] = {
            "fips": "TWN.1_1", "abbr": "TW", "name": "台湾", "en": "Taiwan", "rings": tw_rings,
        }
        out = sorted(provinces.values(), key=lambda s: s["name"])
        print(f"    {len(out)} provinces loaded")
        return {
            "vintage": "GADM 4.1（Level 1，2022）",
            "_files": [fn for _iso, fn in self.FILES],
            "states": out,
        }
