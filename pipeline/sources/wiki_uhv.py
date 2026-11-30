import re
import html as H

from ..core.source import Source, SourceInfo

# 中国特高压线路（已建成），爬取自英文维基百科表格。
# 中英文名均含起讫点（如 晋东南-南阳-荆门 / Wudongde-Guangxi-Guangdong），坐标由 builder 的地名词典解析。
URL = "https://en.wikipedia.org/wiki/Ultra-high-voltage_electricity_transmission_in_China"
FILE = "uhv.html"


class WikiUhv(Source):
    info = SourceInfo(
        id="wiki_uhv",
        title="特高压输电线路（已建成）",
        publisher="维基百科整理自国家电网/南方电网公开资料",
        homepage="https://en.wikipedia.org/wiki/Ultra-high-voltage_electricity_transmission_in_China",
        license="CC BY-SA（维基百科）；原始数据为电网公司公开资料",
        description="约 50 条已建成特高压线路（±800/±1100 kV 直流与 1000 kV 交流）：类型、电压、长度、"
                    "输送功率与投运年份。起讫点取自线路名称，坐标为词典解析的约略点位（换流站/落点），非精确路径。",
        used_for=["特高压线路（电网图层）", "换流站点位"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        raw = open(self.raw_dir / FILE, encoding="utf-8").read()
        tables = re.findall(r"<table.*?</table>", raw, re.S)
        t = tables[0]  # 已建成线路
        out = []
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
            cells = [c for c in cells if c]
            # Name | Type | Voltage | Length | Power | Year
            if len(cells) < 4 or cells[0] in ("Name (Chinese)", "") or cells[1] not in ("AC", "HVDC"):
                continue
            name_cell = cells[0]
            cn = re.search(r"[（(]([^（）()]+)[）)]", name_cell)
            cn_name = cn.group(1).strip() if cn else name_cell
            en_name = re.sub(r"\s*[（(].*$", "", name_cell).strip()
            try:
                kv = float(re.sub(r"[^\d.]", "", cells[2]))
            except ValueError:
                kv = None
            gw = length = year = None
            for c in cells[3:]:
                c2 = re.sub(r"\[.*?\]", "", c).strip()
                m = re.match(r"^[\d.,×x]+ ?\d*(?: km)?$", c2) or re.match(r"^\d+[\d.]*$", c2)
                if gw is None and re.match(r"^\d+(?:\.\d+)?$", c2):
                    val = float(c2)
                    if val <= 20:
                        gw = val
                    elif length is None and val > 20:
                        length = val
                elif length is None and "×" in c2 or "x" in c2:
                    try:
                        length = float(re.sub(r"[^\d.×x]", "", c2).split("×")[0].split("x")[0])
                    except ValueError:
                        pass
                m2 = re.match(r"^(\d{4})$", c2)
                if m2 and year is None:
                    year = int(m2.group(1))
            out.append({
                "cn": cn_name, "en": en_name, "type": "dc" if cells[1] == "HVDC" else "ac",
                "kv": kv, "gw": gw, "km": length, "year": year,
            })
        print(f"    {len(out)} UHV lines（已建成）")
        return {
            "vintage": "维基百科整理（国家电网/南方电网公开资料）",
            "_files": [FILE],
            "lines": out,
        }
