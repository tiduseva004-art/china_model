import re

from ..core.source import Source, SourceInfo

# 全国 311 市 2024 年 GDP 榜单（截至 2025-02-24 已公布城市），数值整理自各市统计局公报，
# 经百度百家号转载（"杜哥的视界"，2025-02-24）。用于把城市金币（GDP）从维基头部 51 城
# 扩展到全部已公布的地级行政区（地级市/自治州/地区/盟）。台湾地区城市原表未列，保持 null。
URL = "https://baijiahao.baidu.com/s?id=1824935848109990283"
FILE = "city_gdp_2024.html"

# 榜单笔误 → 民政部标准名
ALIAS = {
    "黔西南布衣族苗族自治州": "黔西南布依族苗族自治州",
    "黔南布衣族苗族自治州": "黔南布依族苗族自治州",
    "怒江傈傈族自治州": "怒江傈僳族自治州",
}

# 行格式（原文全角/半角冒号逗号混用，个别缺"亿元"单位）：
#   "1.上海市。总量：53926.71亿元，增速：5%。"   "172.楚雄彝族自治州。总量：2018.95，增速：2.7%。"
#   "217.鹰潭市。总量：1384.34亿元,增速：7.3%。"
ROW = re.compile(r"(\d{1,3})\.([^。]+)。总量[:：]\s*([\d,.]+)(?:\s*亿元)?\s*[,，]\s*增速[:：]\s*(-?[\d.]+)\s*%")

# 2024 年人民币年均汇率（与 wiki_city_gdp 同口径）
FX = 7.1217


class GdpBulletins(Source):
    info = SourceInfo(
        id="gdp_bulletins",
        title="全国 311 市 GDP 榜单（2024）",
        publisher="各市统计局公报，百家号“杜哥的视界”整理（2025-02-24）",
        homepage=URL,
        license="原始数据为各市统计局公开公报；转载榜单仅供整理参考",
        description="截至 2025-02-24 已公布 2024 年 GDP 的 311 个地级行政区（地级市/自治州/地区/盟），"
                    "增速为实际增速。美元按 2024 年平均汇率 7.1217 折算；"
                    "台湾地区城市原表未列。作为维基头部 51 城之外的全量补充（两源重叠城市以维基为准）。",
        used_for=["城市 GDP（金币产出）——全量补充", "城市人均 GDP"],
    )

    def fetch(self, force=False):
        # 百家号对无 Referer 的脚本请求回"安全验证"页：需要浏览器头 + Referer
        self.download(URL, FILE, force=force, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/124.0 Safari/537.36",
            "Referer": "https://www.baidu.com/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        text = re.sub(r"<[^>]+>", " ", raw)
        out = {}
        for rank, name, cny, growth in ROW.findall(text):
            name = ALIAS.get(name.strip(), name.strip()).rstrip("市")
            cny = float(cny.replace(",", ""))
            out[name] = {
                "rank": int(rank),
                "gdp_cny": cny * 1e8,
                "gdp_usd": cny * 1e8 / FX,
                "real_growth": float(growth) / 100,
            }
        print(f"    {len(out)} 市公布 2024 年 GDP（榜单去重后）")
        return {
            "vintage": "2024 年各市统计局公报（百家号整理榜单，截至 2025-02-24；美元按年均汇率 7.1217）",
            "_files": [FILE],
            "cities": out,
        }
