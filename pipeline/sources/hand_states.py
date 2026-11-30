import csv

from ..core.source import Source, SourceInfo
from ..core.paths import ROOT

# 手工整理的省级人口（data/hand/states.csv）：大陆 31 省七普（2020）、
# 港澳 2021 年人口普查、台湾 2020 年户口普查。经济字段待统计年鉴接入。
FILE = ROOT / "data" / "hand" / "states.csv"


class HandStates(Source):
    info = SourceInfo(
        id="hand_states",
        title="省级人口（七普 + 港澳台普查）",
        publisher="国家统计局（七普）· 香港政府统计处 · 澳门统计暨普查局 · 台湾内政部门户口统计",
        homepage="https://www.stats.gov.cn/",
        license="公开数据；人工整理 CSV（data/hand/states.csv）",
        description="34 个省级行政区的 2020 年前后人口：大陆为第七次全国人口普查（2020.11），"
                    "香港/澳门为 2021 年人口普查，台湾为 2020 年底户口统计。其余经济字段待接入统计年鉴。",
        used_for=["省份面板人口", "省份排名"],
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
        m["states.csv"] = {
            "url": "data/hand/states.csv（人工整理自七普公报与港澳台普查）",
            "retrieved": "手工整理",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        man.write_text(json.dumps(m, indent=1), encoding="utf-8")
        return None

    def process(self):
        states = {}
        with open(FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                states[r["name"]] = {"population": int(r["population"]), "note": r["note"]}
        print(f"    {len(states)} provinces from hand CSV")
        return {
            "vintage": "大陆：第七次全国人口普查（2020）；港澳台：2020–2021 年普查/户口统计",
            "_files": ["states.csv"],
            "states": states,
        }
