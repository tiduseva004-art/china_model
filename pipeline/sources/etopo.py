import csv

from ..core.source import Source, SourceInfo

# ETOPO1 (1 arc-minute) via NOAA ERDDAP, sampled every 5th point (~9 km). The window covers the
# whole map rectangle (mainland China, Hainan and the margin into neighbouring countries and seas).
STRIDE = 5
LAT, LON = (15, 58), (65, 140)
URL = (
    "https://upwell.pfeg.noaa.gov/erddap/griddap/etopo180.csv"  # coastwatch.pfeg 在部分网络不可达，用其同源镜像
    f"?altitude%5B({LAT[0]}):{STRIDE}:({LAT[1]})%5D%5B({LON[0]}):{STRIDE}:({LON[1]})%5D"
)
FILE = f"etopo_lat{LAT[0]}_{LAT[1]}_lon{LON[0]}_{LON[1]}_stride{STRIDE}.csv"


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="ETOPO1 全球地形起伏模型",
        publisher="NOAA 国家环境信息中心（经 ERDDAP）",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="公有领域（美国政府作品）",
        description="陆地高程与海洋水深，约每 9 km 一个采样点。每个六边形格的地形等级（平原、丘陵、山地、雪山）"
                    "来自格内陆地采样点的均值与起伏度（标准差）。",
        used_for=["地形（丘陵、山地、雪山）", "地貌阴影", "海洋深度"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        lat, lon, alt = [], [], []
        with open(self.raw_dir / FILE, newline="") as f:
            rows = csv.reader(f)
            next(rows), next(rows)  # header + units
            for la, lo, al in rows:
                if al == "NaN":
                    continue
                lat.append(round(float(la), 4))
                lon.append(round(float(lo), 4))
                alt.append(int(float(al)))
        return {
            "vintage": "ETOPO1（1 弧分，约 9 km 采样一次）",
            "_files": [FILE],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
