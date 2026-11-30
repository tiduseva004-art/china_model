import csv

from ..core.source import Source, SourceInfo
from ..core.paths import ROOT

# 手工整理的中国奇观名单（data/hand/wonders.csv）：
# - UNESCO 世界遗产（自然 16 处 + 文化 19 处，按列入年份排名）
# - 3 处精选现代工程（三峡大坝、京杭大运河、坎儿井，项目自选）
# 坐标为约略点位（人工核对），缺数据不编数。
FILE = ROOT / "data" / "hand" / "wonders.csv"


class HandWonders(Source):
    info = SourceInfo(
        id="hand_wonders",
        title="中国奇观名单（世界遗产 + 精选工程）",
        publisher="UNESCO 世界遗产名录 + 本项目精选",
        homepage="https://whc.unesco.org/zh/statesparties/cn",
        license="名录公开；坐标为人工整理的约略点位",
        description="38 处奇观：UNESCO 世界遗产按列入年份排名（自然/文化分开），外加 3 处项目精选的现代与古代工程。"
                    "人工整理 CSV（data/hand/wonders.csv），坐标为约略点位，非测绘精度。",
        used_for=["地图上的奇观标志", "奇观面板与图例"],
    )

    def fetch(self, force=False):
        if not FILE.exists():
            raise FileNotFoundError(f"手工数据缺失：{FILE}")
        import hashlib
        import json
        data = FILE.read_bytes()
        (self.raw_dir).mkdir(parents=True, exist_ok=True)
        man = self.raw_dir / "manifest.json"
        m = json.loads(man.read_text(encoding="utf-8")) if man.exists() else {}
        m["wonders.csv"] = {
            "url": "data/hand/wonders.csv（人工整理自 UNESCO 世界遗产名录）",
            "retrieved": "手工整理",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        man.write_text(json.dumps(m, indent=1), encoding="utf-8")
        return None  # 本地手工数据，无需下载

    def process(self):
        wonders = []
        with open(FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                wonders.append({
                    "id": r["id"],
                    "name": r["name"],
                    "short": r["short"],
                    "kind": r["kind"],
                    "rule": r["rule"],
                    "rank": int(r["rank"]),
                    "lon": float(r["lon"]),
                    "lat": float(r["lat"]),
                    "metric": {"label": r["metric_label"],
                               "value": float(r["metric_value"]) if "." in r["metric_value"] else int(r["metric_value"]),
                               "year": int(r["metric_year"]) or None},
                })
        print(f"    {len(wonders)} wonders from hand CSV "
              f"({sum(1 for w in wonders if w['kind'] == 'natural')} natural, {sum(1 for w in wonders if w['rule'] == 'curated')} curated)")
        return {
            "vintage": "UNESCO 世界遗产名录（2024 年度），人工整理",
            "_files": ["wonders.csv"],
            "wonders": wonders,
        }
