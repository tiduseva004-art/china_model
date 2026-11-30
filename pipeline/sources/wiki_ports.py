import re
import html as H

from ..core.source import Source, SourceInfo

# 全球最繁忙集装箱港口表中的中国港口（2025 年，千 TEU），爬取自英文维基百科。
# 坐标为人工整理的港区约略点位（PORTS 表）。
URL = "https://en.wikipedia.org/wiki/List_of_busiest_container_ports"
FILE = "container_ports.html"

# 港口英文名 → (中文名, lon, lat, 类型)。坐标为港区约略点位，人工整理。
PORTS = {
    "Shanghai": ("上海港", 121.68, 31.23, "coastal"),
    "Ningbo-Zhoushan": ("宁波舟山港", 121.95, 29.95, "coastal"),
    "Shenzhen": ("深圳港", 113.88, 22.48, "coastal"),
    "Qingdao": ("青岛港", 120.15, 36.05, "coastal"),
    "Guangzhou": ("广州港", 113.55, 22.85, "coastal"),
    "Tianjin": ("天津港", 117.78, 38.98, "coastal"),
    "Hong Kong": ("香港港", 114.12, 22.29, "coastal"),
    "Xiamen": ("厦门港", 118.07, 24.45, "coastal"),
    "Taicang / Suzhou": ("苏州（太仓）港", 121.10, 31.45, "inland"),
    "Rizhao": ("日照港", 119.55, 35.42, "coastal"),
    "Qinzhou": ("钦州港", 108.62, 21.95, "coastal"),
    "Lianyungang": ("连云港港", 119.47, 34.75, "coastal"),
    "Yingkou": ("营口港", 122.15, 40.65, "coastal"),
    "Dalian": ("大连港", 121.65, 38.92, "coastal"),
    "Yantai": ("烟台港", 121.40, 37.55, "coastal"),
    "Dongguan": ("东莞港", 113.70, 23.05, "inland"),
}


class WikiPorts(Source):
    info = SourceInfo(
        id="wiki_ports",
        title="中国主要港口集装箱吞吐量（2025）",
        publisher="维基百科整理自各港务局与交通运输部公开数据",
        homepage="https://en.wikipedia.org/wiki/List_of_busiest_container_ports",
        license="CC BY-SA（维基百科）；原始数据为官方公开统计",
        description="全球集装箱港口前 50 中属于中国的 16 个港口，2025 年吞吐量（千 TEU）。"
                    "口径为集装箱吞吐量而非总货物吨位；港区坐标为人工整理的约略点位。",
        used_for=["港口图层", "港口面板与图例"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        t = tables[1]  # 2025 表
        out = []
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c]
            if len(cells) < 6 or cells[2] != "China":
                continue
            name = cells[1].strip()
            if name not in PORTS:
                continue
            try:
                teu_k = float(cells[5].split("[")[0].replace(",", ""))
            except ValueError:
                continue
            cn, lon, lat, ptype = PORTS[name]
            try:
                rank = int(cells[0].replace(".", ""))
            except ValueError:
                rank = None
            out.append({"name": cn, "en": name, "lon": lon, "lat": lat, "type": ptype,
                        "rank": rank, "teu_k": teu_k})
        print(f"    {len(out)} Chinese ports (2025, 千 TEU)")
        return {
            "vintage": "2025 年集装箱吞吐量（维基百科整理，转引各港务局）",
            "_files": [FILE],
            "ports": out,
        }
