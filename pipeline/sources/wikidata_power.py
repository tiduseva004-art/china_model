import json
import urllib.parse
import urllib.request

from ..core.source import Source, SourceInfo

# Wikidata SPARQL：中国电厂（火/核/水/风/光等 P31 子类）坐标与中英文标签。
# 用作坐标主干：与 wiki_power 的装机表按规范化名称匹配。
SPARQL = """
SELECT ?item ?en ?zh ?coord WHERE {
  ?item wdt:P17 wd:Q148 .
  { ?item wdt:P31/wdt:P279* wd:Q159719 } UNION { ?item wdt:P31/wdt:P279* wd:Q15853650 } .
  OPTIONAL { ?item wdt:P625 ?coord }
  OPTIONAL { ?item rdfs:label ?en . FILTER(LANG(?en)="en") }
  OPTIONAL { ?item rdfs:label ?zh . FILTER(LANG(?zh)="zh") }
}
"""
URL = "https://query.wikidata.org/sparql?query=" + urllib.parse.quote(SPARQL) + "&format=json"
FILE = "wikidata_power.json"


class WikidataPower(Source):
    info = SourceInfo(
        id="wikidata_power",
        title="Wikidata 中国电厂坐标",
        publisher="Wikidata（众包知识库，数据源自公开资料）",
        homepage="https://www.wikidata.org/",
        license="CC0（公有领域）",
        description="SPARQL 查询获得的中国电厂条目（约 1,500 条，其中约 1,100 条带坐标），"
                    "含中英文标签。用作电厂坐标主干，与 wiki_power 装机表按规范化名称匹配。",
        used_for=["电厂点位坐标"],
    )

    def fetch(self, force=False):
        import pathlib
        req = urllib.request.Request(URL, headers={"User-Agent": "china_model-pipeline/0.1",
                                                   "Accept": "application/sparql-results+json"})
        try:
            data = urllib.request.urlopen(req, timeout=300).read()
        except Exception as e:
            raise RuntimeError(f"Wikidata SPARQL 失败：{e}") from e
        (self.raw_dir).mkdir(parents=True, exist_ok=True)
        (self.raw_dir / FILE).write_bytes(data)
        print(f"    SPARQL 下载 {len(data) / 1e6:.1f} MB")

    def process(self):
        doc = json.load(open(self.raw_dir / FILE, encoding="utf-8"))
        rows = doc["results"]["bindings"] if isinstance(doc, dict) else doc  # 兼容完整信封/裸列表
        out, seen = [], set()
        for r in rows:
            qid = r["item"]["value"].rsplit("/", 1)[-1]
            if qid in seen:
                continue
            seen.add(qid)
            coord = r.get("coord", {}).get("value", "")
            if not coord.startswith("Point("):
                continue
            try:
                lon, lat = (float(v) for v in coord[6:-1].split(" "))
            except ValueError:
                continue
            out.append({
                "qid": qid,
                "en": r.get("en", {}).get("value"),
                "zh": r.get("zh", {}).get("value"),
                "lon": lon, "lat": lat,
            })
        print(f"    {len(out)} plants with coordinates（去重后）")
        return {
            "vintage": "Wikidata SPARQL 快照（下载日期）",
            "_files": [FILE],
            "plants": out,
        }
