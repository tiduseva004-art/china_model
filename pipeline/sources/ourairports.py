import csv
import ssl

from ..core.source import Source, SourceInfo

# OurAirports 全球机场数据（公有领域），取中国机场的经纬度，
# 为 wiki_airports 的吞吐量表配对坐标。站点证书过期，跳过校验但记录 sha256。
URL = "https://ourairports.com/data/airports.csv"
FILE = "airports.csv"


class OurAirports(Source):
    info = SourceInfo(
        id="ourairports",
        title="OurAirports 中国机场坐标",
        publisher="OurAirports（David Megginson）",
        homepage="https://ourairports.com/data/",
        license="Public domain",
        description="全球机场数据库中的中国机场（约 800 个）经纬度与 ICAO/IATA 代码。"
                    "站点 HTTPS 证书过期，下载时跳过证书校验，文件哈希入溯源清单。",
        used_for=["机场点位坐标"],
    )

    def fetch(self, force=False):
        import urllib.request
        try:
            self.download(URL, FILE, force=force)
            return
        except Exception as e:
            print(f"    常规下载失败（{e}），跳过证书校验重试")
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request(URL, headers={"User-Agent": "china_model-pipeline/0.1"})
        data = urllib.request.urlopen(req, timeout=300, context=ctx).read()
        (self.raw_dir).mkdir(parents=True, exist_ok=True)
        (self.raw_dir / FILE).write_bytes(data)
        print(f"    经跳过校验通道下载 {len(data) / 1e6:.1f} MB（sha256 见 manifest）")

    def process(self):
        rows = csv.DictReader(open(self.raw_dir / FILE, encoding="utf-8-sig", newline=""))
        cn = []
        for r in rows:
            if r["iso_country"] != "CN":
                continue
            try:
                lat, lon = float(r["latitude_deg"]), float(r["longitude_deg"])
            except ValueError:
                continue
            cn.append({
                "icao": r["ident"], "iata": r["iata_code"] or None,
                "name": r["name"], "lat": lat, "lon": lon,
                "type": r["type"],
            })
        print(f"    {len(cn)} CN airports with coordinates")
        return {
            "vintage": "OurAirports 数据快照（下载日期）",
            "_files": [FILE],
            "airports": cn,
        }
