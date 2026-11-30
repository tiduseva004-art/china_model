import re
import html as H
import urllib.request

from ..core.source import Source, SourceInfo

# 省级 GDP（2025 年初步核算），爬取自英文维基百科表格
# （List of Chinese administrative divisions by GDP，转引自国家统计局与地方政府公报）。
# 含香港、澳门；不含台湾（该表未列）。
URL = "https://en.wikipedia.org/wiki/List_of_Chinese_administrative_divisions_by_GDP"
FILE = "gdp_by_province.html"

# 表内英文名 → world.json 省级中文名
NAME = {
    "China (mainland)": "全国", "Guangdong": "广东", "Jiangsu": "江苏", "Shandong": "山东",
    "Zhejiang": "浙江", "Sichuan": "四川", "Henan": "河南", "Hubei": "湖北", "Fujian": "福建",
    "Shanghai": "上海", "Hunan": "湖南", "Anhui": "安徽", "Beijing": "北京", "Hebei": "河北",
    "Shaanxi": "陕西", "Jiangxi": "江西", "Chongqing": "重庆", "Liaoning": "辽宁", "Yunnan": "云南",
    "Hong Kong": "香港", "Guangxi": "广西", "Inner Mongolia": "内蒙古", "Shanxi": "山西",
    "Guizhou": "贵州", "Xinjiang": "新疆", "Tianjin": "天津", "Heilongjiang": "黑龙江",
    "Jilin": "吉林", "Gansu": "甘肃", "Hainan": "海南", "Ningxia": "宁夏", "Qinghai": "青海",
    "Macau": "澳门", "Tibet": "西藏",
}


class WikiGdp(Source):
    info = SourceInfo(
        id="wiki_gdp",
        title="省级 GDP（2025 年初步核算）",
        publisher="维基百科整理自国家统计局及各地方公报",
        homepage="https://en.wikipedia.org/wiki/List_of_Chinese_administrative_divisions_by_GDP",
        license="CC BY-SA（维基百科）；原始数据为官方公开统计",
        description="31 个省级行政区与港澳的 2025 年地区生产总值（初步核算），单位百万美元与百万元人民币。"
                    "不含台湾（原表未列，置 null）。爬取网页表格解析。",
        used_for=["金币产出（GDP）", "省级 GDP 与排名", "全国 GDP"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        # 第 3 张表：nominal GDP in 2025（表头 region / CN¥ mil. / US$ mil. / share / real growth / nominal growth）
        t = tables[2]
        out = {}
        nation = None
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c]
            if len(cells) < 3:
                continue
            region = re.sub(r"\[.*?\]", "", cells[0]).strip()  # 去脚注 [3]
            cn = NAME.get(region)
            if cn is None:
                continue
            try:
                cny_m = float(cells[1].replace(",", ""))
                usd_m = float(cells[2].replace(",", ""))
                growth = None
                if len(cells) >= 5:
                    growth = float(cells[4].replace(",", "")) / 100.0  # real growth %
            except ValueError:
                continue
            rec = {"gdp_cny": cny_m * 1e6, "gdp_usd": usd_m * 1e6, "growth": growth}
            if cn == "全国":
                nation = rec
            else:
                out[cn] = rec
        print(f"    {len(out)} provinces + 全国 GDP（2025 初步核算，不含台湾）")
        return {
            "vintage": "2025 年初步核算（维基百科整理，转引国家统计局）",
            "_files": [FILE],
            "nation": nation,
            "states": out,
        }
