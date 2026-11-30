import re
import html as H

from ..core.source import Source, SourceInfo

# 中国头部城市 GDP（2024 年，百万元/百万美元），爬取自英文维基百科表格。
# 覆盖约 50 个最大城市（含香港；不含台北等台湾城市，原表未列）。
URL = "https://en.wikipedia.org/wiki/List_of_Chinese_cities_by_GDP"
FILE = "city_gdp.html"

# 表内中文名 → 我们 cities.json 的 short 名（个别行政单位名不同）
ALIAS = {"香港": "香港特别行政区", "澳门": "澳门特别行政区"}


class WikiCityGdp(Source):
    info = SourceInfo(
        id="wiki_city_gdp",
        title="头部城市 GDP（2024）",
        publisher="维基百科整理自各市统计局公报",
        homepage="https://en.wikipedia.org/wiki/List_of_Chinese_cities_by_GDP",
        license="CC BY-SA（维基百科）；原始数据为各市统计局公开公报",
        description="约 50 个中国最大城市（含香港）的 2024 年地区生产总值（百万元人民币/百万美元，"
                    "按年均汇率折算），附 2023 年修订值。覆盖头部城市，非全量 377 城；"
                    "不含台湾城市（原表未列）。按 2024 年美元值与汇率 7.1217 折算。",
        used_for=["城市 GDP（金币产出）", "城市人均 GDP", "城市 GDP 排名"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        t = tables[0]
        out = {}
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c]
            # rank | en | 中文 | province | CNY2024 | USD2024 | CNY2023 | USD2023
            if len(cells) < 8 or not cells[0].isdigit():
                continue
            try:
                usd24 = float(cells[5].replace(",", ""))
                cny24 = float(cells[4].replace(",", ""))
                usd23 = float(cells[7].replace(",", ""))
            except ValueError:
                continue
            cn = re.sub(r"\[.*?\]", "", cells[2]).strip()
            name = ALIAS.get(cn, cn)
            out[name] = {
                "gdp_usd": usd24 * 1e6,
                "gdp_cny": cny24 * 1e6,
                "gdp_usd_prev": usd23 * 1e6,
                "province": cells[3],
            }
        print(f"    {len(out)} cities with 2024 GDP（头部城市，含香港）")
        return {
            "vintage": "2024 年各市统计局公报（维基百科整理，美元按年均汇率 7.1217）",
            "_files": [FILE],
            "cities": out,
        }
