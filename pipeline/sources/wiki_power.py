import re
import html as H

from ..core.source import Source, SourceInfo

# 中国电厂列表（火电/核电/水电/光伏/风电），爬取自英文维基百科按类型分表。
# 火电取装机 ≥ 5,000 MW 的巨型电厂；核电/水电/光伏/风电全量（表本身即大设施列表）。
# 潮汐（3.2 MW）不入图。
URL = "https://en.wikipedia.org/wiki/List_of_power_stations_in_China"
FILE = "power_stations.html"

THERMAL_MIN_MW = 3000.0

# 风电表中无坐标的条目 → 按地名人工定位（约略点位）
WIND_FALLBACK = {
    "Ürümqi": (88.31, 43.63, "达坂城"),
    "Zhangbei": (114.71, 41.15, "张北"),
}

CNUM = re.compile(r"^[\d,]+(?:\.\d+)?(?:\[\d+\])?$")
COORD = re.compile(r"(\d+\.\d+)\s*°\s*N\s*(\d+\.\d+)\s*°\s*E")


def _clean(s: str) -> str:
    return re.sub(r"\[.*?\]", "", s).strip()


def _parse_table(t: str):
    """一行 → (名称, lon, lat, MW)。坐标取单元格里的十进制 N/E。"""
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        cells = [c for c in cells if c]
        if not cells or "mw-parser" in cells[0]:
            continue
        name = lon = lat = None
        en = None
        mw = None
        for c in cells:
            m = COORD.search(c)
            if m and lon is None:
                lat, lon = float(m.group(1)), float(m.group(2))
        # 中文名：含中文的短单元格；英文名：首个拉丁字母开头的短单元格
        cn = next((c for c in cells if re.search(r"[\u4e00-\u9fff]", c) and len(c) <= 40), None)
        en = next((c for c in cells if re.match(r"^[A-Za-z]", c) and len(c) <= 60), None)
        name = _clean(cn) if cn else _clean(en or "")
        # 容量：最大的纯数字格
        nums = []
        for c in cells:
            if CNUM.match(c):
                try:
                    nums.append(float(_clean(c).replace(",", "")))
                except ValueError:
                    pass
        if nums:
            mw = max(nums)
        if name and mw and mw > 0:
            out.append((name, _clean(en) if en else None, lon, lat, mw))  # lon 可为 None：由 Wikidata 匹配
    return out


class WikiPower(Source):
    info = SourceInfo(
        id="wiki_power",
        title="中国电厂（火/核/水/风/光）",
        publisher="维基百科整理自各发电企业与主管部门公开资料",
        homepage="https://en.wikipedia.org/wiki/List_of_power_stations_in_China",
        license="CC BY-SA（维基百科）",
        description="大型电厂装机容量（MW）与坐标：火电取装机 ≥ 3,000 MW（原表即最大火电列表）；核电、水电（含抽蓄）、"
                    "光伏与风电大基地全量（原表即大设施列表）；潮汐（3.2 MW）不入图。风电表无坐标的条目按地名人工定位或经 Wikidata 匹配。",
        used_for=["电力资源层（R 键）", "能源顾问", "省级装机汇总"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        items = []
        # 火电（表 1）
        for name, en, lon, lat, mw in _parse_table(tables[1]):
            if mw >= THERMAL_MIN_MW:
                items.append({"type": "thermal", "name": name, "en": en, "lon": lon, "lat": lat, "mw": mw})
        # 核电（表 3）
        for name, en, lon, lat, mw in _parse_table(tables[3]):
            items.append({"type": "nuclear", "name": name, "en": en, "lon": lon, "lat": lat, "mw": mw})
        # 水电（表 5，含抽蓄）
        for name, en, lon, lat, mw in _parse_table(tables[5]):
            items.append({"type": "hydro", "name": name, "en": en, "lon": lon, "lat": lat, "mw": mw})
        # 光伏（表 7）
        for name, en, lon, lat, mw in _parse_table(tables[7]):
            items.append({"type": "solar", "name": name, "en": en, "lon": lon, "lat": lat, "mw": mw})
        # 风电（表 11）：无坐标的按地名兜底
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tables[11], re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c and "mw-parser" not in c]
            if not cells:
                continue
            m = COORD.search(" ".join(cells))
            mw = None
            for c in cells:
                if CNUM.match(c):
                    mw = float(_clean(c).replace(",", ""))
            name = _clean(cells[0])
            if m:
                items.append({"type": "wind", "name": name, "lon": float(m.group(2)), "lat": float(m.group(1)), "mw": mw})
            else:
                loc = " ".join(cells[1:3])
                hit = None
                for k, (lon, lat, cnname) in WIND_FALLBACK.items():
                    if k in loc:
                        hit = (lon, lat)
                        break
                if hit:
                    items.append({"type": "wind", "name": name, "lon": hit[0], "lat": hit[1], "mw": mw})
                else:
                    items.append({"type": "wind", "name": name, "lon": None, "lat": None, "mw": mw})
        by = {}
        for it in items:
            by[it["type"]] = by.get(it["type"], 0) + 1
        print(f"    {len(items)} plants: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
        return {
            "vintage": "维基百科整理（各发电企业公开资料）；火电阈值 ≥ 5,000 MW",
            "_files": [FILE],
            "items": items,
        }
