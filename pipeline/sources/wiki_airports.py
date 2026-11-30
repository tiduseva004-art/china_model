import re
import html as H

from ..core.source import Source, SourceInfo

# 中国最繁忙机场（2025 年终统计），爬取自英文维基百科表格。
URL = "https://en.wikipedia.org/wiki/List_of_the_busiest_airports_in_China"
FILE = "airports.html"


class WikiAirports(Source):
    info = SourceInfo(
        id="wiki_airports",
        title="中国机场吞吐量（2025 年终统计）",
        publisher="维基百科整理自中国民用航空局公开数据",
        homepage="https://en.wikipedia.org/wiki/List_of_the_busiest_airports_in_China",
        license="CC BY-SA（维基百科）；原始数据为民航局公开统计",
        description="约 100 个中国机场的 2025 年旅客吞吐量、起降架次与货邮吞吐量。"
                    "爬取网页表格解析；坐标由 OurAirports 数据集按 ICAO 配对。",
        used_for=["机场图层", "机场面板与图例"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        t = tables[0]  # 第一张表：2025 final statistics
        out = []
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c]
            if len(cells) < 6 or cells[0] in ("Rank", ""):
                continue
            try:
                passengers = float(cells[5].replace(",", ""))
            except ValueError:
                continue
            icao = iata = None
            codes = cells[4].split("/")
            if len(codes) == 2:
                iata, icao = codes[0], codes[1]
            elif len(codes) == 1:
                icao = codes[0]
            cargo = None
            if len(cells) >= 8:
                try:
                    cargo = float(cells[7].replace(",", ""))
                except ValueError:
                    pass
            out.append({
                "name": cells[1],
                "city": cells[2],
                "province": cells[3],
                "iata": iata,
                "icao": icao,
                "enplanements": round(passengers),
                "cargo_t": cargo,
            })
        print(f"    {len(out)} airports (2025 final)")
        return {
            "vintage": "2025 年终统计（维基百科整理，转引民航局）",
            "_files": [FILE],
            "airports": out,
        }
