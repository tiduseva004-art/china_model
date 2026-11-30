import csv

from ..core.source import Source, SourceInfo
from ..core.paths import ROOT

# 手工整理的全国口径数（data/hand/nation.csv）：
# - 人口：第七次全国人口普查（2020.11）全国人口 1,411,778,724（国家统计局七普公报）
# - 面积：陆地约 960 万 km²、主张管辖海域约 300 万 km²（公开常用口径）
# 其余全国数（GDP 等）来自 wiki_gdp 等已溯源数据源，不在此 CSV 内。
FILE = ROOT / "data" / "hand" / "nation.csv"


class HandNation(Source):
    info = SourceInfo(
        id="hand_nation",
        title="全国口径数（人口七普 + 国土面积）",
        publisher="国家统计局（七普公报）· 自然资源部公开口径",
        homepage="https://www.stats.gov.cn/",
        license="公开数据；人工整理 CSV（data/hand/nation.csv）",
        description="nation.json 顶栏的全国口径数：人口为第七次全国人口普查（2020.11）全国人口"
                    "（大陆口径，不含港澳台）；面积与主张管辖海域为公开常用口径。人工整理 CSV，逐值附来源注释。",
        used_for=["nation.json 全国面板（顶栏金币/人口）"],
    )

    def fetch(self, force=False):
        if not FILE.exists():
            raise FileNotFoundError(f"手工数据缺失：{FILE}")
        # 本地手工文件：登记进溯源清单（sha256 + 大小），使年鉴可核对
        import hashlib
        import json
        data = FILE.read_bytes()
        (self.raw_dir).mkdir(parents=True, exist_ok=True)
        man = self.raw_dir / "manifest.json"
        m = json.loads(man.read_text(encoding="utf-8")) if man.exists() else {}
        m["nation.csv"] = {
            "url": "data/hand/nation.csv（人工整理自国家统计局七普公报与公开口径）",
            "retrieved": "手工整理",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        man.write_text(json.dumps(m, indent=1), encoding="utf-8")
        return None

    def process(self):
        nation = {}
        with open(FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                nation[r["key"]] = float(r["value"]) if "." in r["value"] else int(r["value"])
        print(f"    {len(nation)} national figures from hand CSV "
              f"(population {nation.get('population', 0):,})")
        return {
            "vintage": "第七次全国人口普查（2020）与自然资源部公开口径",
            "_files": ["nation.csv"],
            "nation": nation,
        }
