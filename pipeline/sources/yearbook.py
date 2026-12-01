"""yearbook — 国家统计局《中国统计年鉴 2025》Excel 版（6 张表）。

原始 xlsx 已拷入 data/raw/yearbook_2025/（清单见该目录 manifest.json，sha256 溯源）。
解析为 interim：省级就业构成 / 人均可支配收入 / 年龄构成 / 受教育程度 / 失业保险，
以及 36 个省会与计划单列市的城市主要指标。港澳台不在大陆省级表中，如实缺省。
"""
from __future__ import annotations

import hashlib
import json
import re
import time

from ..core.source import Source, SourceInfo
from ..core.xlsx import read_first_sheet

RAW_DIR_NAME = "yearbook_2025"

FILES = {
    "employment": "4-3_分地区就业人员构成(2024年底数).xlsx",
    "income": "6-18_分地区居民人均可支配收入.xlsx",
    "age": "2-11_分地区人口年龄构成和抚养比(2024年).xlsx",
    "education": "2-13_分地区按性别、受教育程度分的6岁及以上人口(2024年).xlsx",
    "ui": "24-28_分地区失业保险情况(2024年).xlsx",
    "city_stats": "25-2_省会城市和计划单列市主要指标(2024年).xlsx",
    "pop": "2-5_分地区年末人口数.xlsx",
    "income_sources": "6-19_分地区居民人均可支配收入来源(2024年).xlsx",
    "gdp_2024": "3-9_地区生产总值(2024年).xlsx",
    "housing_cities": "19-16_35个大中城市主要指标完成情况(2024年).xlsx",
    "housing": "19-14_分地区按项目规模分房地产开发完成投资(2024年).xlsx",
    "edu_college": "21-14_分地区普通、职业本专科学生情况(2024年).xlsx",
    "edu_senior": "21-16_分地区普通高中情况(2024年).xlsx",
    "edu_junior": "21-18_分地区初中情况(2024年).xlsx",
    "edu_primary": "21-19_分地区小学情况(2024年).xlsx",
    "beds": "22-8_分地区医院床位利用情况(2024年).xlsx",
    "outpatient": "22-9_分地区医疗卫生机构门诊服务情况(2024年).xlsx",
    "online_retail": "15-13_分地区网上零售额(2024年).xlsx",
    "temp": "8-4_主要城市平均气温(2024年).xlsx",
    "precip": "8-6_主要城市降水量(2024年).xlsx",
    "farmland": "8-19_分地区耕地面积.xlsx",
    "forest": "8-21_分地区森林资源情况.xlsx",
    "fiscal_in": "7-5_分地区一般公共预算收入(2024年).xlsx",
    "fiscal_out": "7-6_分地区一般公共预算支出(2024年).xlsx",
    "trade": "11-8_分地区货物进出口总额(2024年).xlsx",
    "electricity": "9-14_分地区用电量.xlsx",
    "consumption": "6-20_分地区居民人均消费支出.xlsx",
    "patents": "20-20_分地区国内三种专利申请数和授权数(2024年).xlsx",
    "freight": "16-13_分地区货运量(2024年).xlsx",
    "city_fac": "25-12_分地区城市设施水平(2024年).xlsx",
    "income_urban": "6-24_分地区城镇居民人均可支配收入.xlsx",
    "income_rural": "6-30_分地区农村居民人均可支配收入.xlsx",
}

# 年鉴行名含全角/半角空格（"北  京"），剥掉所有空白
def _name(v) -> str:
    return re.sub(r"[\s\u3000]+", "", str(v)) if v is not None else ""


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) else None


def _g(r, i):
    """安全取列：xlsx 行尾空单元格可能被省略。"""
    return r[i] if i < len(r) else None


def _rows(raw, *, name_col=0, skip=()):
    """→ [(name, cells)]，跳过空行、skip 行名与不含数值的行（表头/表尾注）。
    保留"全国"行（nation builder 取全国对照值用）。
    额外排除表头行：首列规范化后为"地区/地 区/地区名"等，且其后的数值列恰为年份数字
    （多年度序列表会把表头年份当数值，导致 name='地区'、{'2018':2018.0} 的假记录）。"""
    HEADER_NAMES = {"地区", "地区名", "地 区", "省市", "省 份"}
    out = []
    for row in raw:
        if name_col >= len(row) or row[name_col] is None:
            continue
        nm = _name(row[name_col])
        if not nm or nm in skip:
            continue
        if nm in HEADER_NAMES:
            continue
        if not any(isinstance(v, (int, float)) for v in row[name_col + 1:]):
            continue  # 表头行 / “单位：万人” / 表尾注
        out.append((nm, row))
    return out


class Yearbook(Source):
    info = SourceInfo(
        id="yearbook_2025",
        title="中国统计年鉴 2025（Excel 版，6 表）",
        publisher="国家统计局（stats.gov.cn 年鉴在线版官方 Excel）",
        homepage="https://www.stats.gov.cn/sj/ndsj/2025/indexch.htm",
        license="公开统计数据（国家统计局发布，注明来源可自由使用）",
        description="分地区就业人员构成（4-3）、居民人均可支配收入（6-18）、人口年龄构成与抚养比（2-11）、"
                    "受教育程度（2-13）、失业保险（24-28）、省会城市和计划单列市主要指标（25-2）。"
                    "就业单位万人、收入单位元、人口单位千人、城市表单位亿元/人/个。",
        used_for=["省级就业与三次产业构成", "省级人均可支配收入", "省级人口年龄与抚养比",
                  "省级受教育程度", "省级失业保险", "36 城三产 GDP 与财政/存款/社零/医疗"],
    )

    def fetch(self, force=False):
        # 原始 xlsx 为离线拷贝（项目外手工归档）。这里校验存在性并写 manifest（sha256 溯源，
        # 供 sources.json 年鉴条目引用；与正常下载源同格式）。
        import json as _json
        import time as _time
        raw = self.raw_dir
        missing = [fn for fn in FILES.values() if not (raw / fn).exists()]
        if missing:
            raise FileNotFoundError(
                f"yearbook_2025 缺少 {missing}；请将《中国统计年鉴2025》Excel 版相应表拷入 {raw}")
        from pathlib import Path as _P
        manifest = {}
        mp = raw / "manifest.json"
        if mp.exists():
            manifest = _json.loads(mp.read_text(encoding="utf-8"))
        changed = False
        for fn in FILES.values():
            data = (raw / fn).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            if fn not in manifest or manifest[fn]["sha256"] != sha:
                manifest[fn] = {
                    "url": "https://www.stats.gov.cn/sj/ndsj/2025/indexch.htm (在线版表格;Excel 为本地归档拷贝)",
                    "sha256": sha, "bytes": len(data),
                    "retrieved": _time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                changed = True
        if changed:
            mp.write_text(_json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"    yearbook manifest 已更新（{len(manifest)} 文件 sha256）")

    def process(self):
        rd = self.raw_dir
        data: dict = {}

        # 4-3 就业（万人）: c1 名, c2 合计, c3 城镇, c4 乡村, c5 一产, c6 二产, c7 三产
        raw = read_first_sheet(rd / FILES["employment"])
        data["employment"] = {nm: {
            "total": _num(_g(r, 1)), "urban": _num(_g(r, 2)), "rural": _num(_g(r, 3)),
            "primary": _num(_g(r, 4)), "secondary": _num(_g(r, 5)), "tertiary": _num(_g(r, 6)),
        } for nm, r in _rows(raw)}

        # 6-18 收入（元）: c1 名, c2.. 年度序列（取表头年份，最新一列为主）
        raw = read_first_sheet(rd / FILES["income"])
        hdr_row = next(r for r in raw if _name(r[0]) == "地区") if raw else []
        years = [int(float(y)) for y in hdr_row[1:] if isinstance(y, (int, float))]
        series = {}
        for nm, r in _rows(raw):
            vals = [_num(v) for v in r[1:1 + len(years)]]
            series[nm] = dict(zip(map(str, years), vals))
        data["income"] = {nm: {**s, "latest_year": max(years), "latest": s[str(max(years))]}
                          for nm, s in series.items()}

        # 2-11 年龄（千人 + %）: c1 名, c2 总人口, c3 0-14, c4 15-64, c5 65+, c6 总抚养比, c7 少儿, c8 老年
        raw = read_first_sheet(rd / FILES["age"])
        data["age"] = {nm: {
            "total": _num(_g(r, 1)), "child": _num(_g(r, 2)), "working": _num(_g(r, 3)), "elderly": _num(_g(r, 4)),
            "dep_total": _num(_g(r, 5)), "dep_child": _num(_g(r, 6)), "dep_old": _num(_g(r, 7)),
        } for nm, r in _rows(raw)}

        # 2-13 教育（千人，6 岁及以上）: c1 名; c2 6岁+; c5 未上过学 c8 小学 c11 初中 c14 高中 c17 大专 c20 本科 c23 研究生
        raw = read_first_sheet(rd / FILES["education"])
        data["education"] = {nm: {
            "six_plus": _num(_g(r, 1)), "no_school": _num(_g(r, 4)), "primary": _num(_g(r, 7)),
            "junior": _num(_g(r, 10)), "senior": _num(_g(r, 13)), "junior_college": _num(_g(r, 16)),
            "university": _num(_g(r, 19)), "graduate": _num(_g(r, 22)),
        } for nm, r in _rows(raw)}

        # 24-28 失业保险: c1 名, c2 参保(万人), c3 领取(万人), c4 收入 c5 支出 c6 结余(亿元)
        raw = read_first_sheet(rd / FILES["ui"])
        data["ui"] = {nm: {
            "covered": _num(_g(r, 1)), "claimants": _num(_g(r, 2)),
            "fund_in": _num(_g(r, 3)), "fund_out": _num(_g(r, 4)), "fund_balance": _num(_g(r, 5)),
        } for nm, r in _rows(raw)}

        # 25-2 城市（亿元/人/个）: c1 名, c2 GDP, c3 一产, c4 二产, c5 三产, c6 财政收入, c7 财政支出,
        # c8 住户存款, c9 社零, c10 进出口, c11 高校在校生(人), c12 医院(个), c13 执业医师(人)
        raw = read_first_sheet(rd / FILES["city_stats"])
        data["city_stats"] = {nm: {
            "gdp": _num(_g(r, 1)), "gdp_primary": _num(_g(r, 2)), "gdp_secondary": _num(_g(r, 3)),
            "gdp_tertiary": _num(_g(r, 4)), "fiscal_revenue": _num(_g(r, 5)), "fiscal_expenditure": _num(_g(r, 6)),
            "household_deposits": _num(_g(r, 7)), "retail_sales": _num(_g(r, 8)), "trade_total": _num(_g(r, 9)),
            "college_students": _num(_g(r, 10)), "hospitals": _num(_g(r, 11)), "physicians": _num(_g(r, 12)),
        } for nm, r in _rows(raw)}

        # 2-5 年末人口（万人）: c1 名, c2..c11 = 2015..2024 年序列（含全国行）
        raw = read_first_sheet(rd / FILES["pop"])
        years15 = list(range(2015, 2025))
        data["pop"] = {nm: {str(y): _num(_g(r, k + 1)) for k, y in enumerate(years15) if _g(r, k + 1) is not None}
                       for nm, r in _rows(raw)}

        # 6-19 收入来源（元，2024）: c2 可支配, c3 工资性, c4 经营净, c5 财产净, c6 转移净（含全国行）
        raw = read_first_sheet(rd / FILES["income_sources"])
        data["income_sources"] = {nm: {
            "total": _num(_g(r, 1)), "wage": _num(_g(r, 2)), "business": _num(_g(r, 3)),
            "property": _num(_g(r, 4)), "transfer": _num(_g(r, 5)),
        } for nm, r in _rows(raw)}

        # 3-9 地区生产总值（亿元，2024）: c2 总值, c3-5 三次产业, c6-c14 分行业增加值, c15 人均（31 省，无全国行）
        raw = read_first_sheet(rd / FILES["gdp_2024"])
        INDUSTRY_KEYS = ("agri", "industry", "construction", "wholesale", "transport",
                         "hospitality", "finance", "realestate", "other")
        data["gdp_2024"] = {nm: {
            "total": _num(_g(r, 1)), "primary": _num(_g(r, 2)), "secondary": _num(_g(r, 3)),
            "tertiary": _num(_g(r, 4)), "per_capita": _num(_g(r, 14)),
            "industries": {k: _num(_g(r, 5 + j)) for j, k in enumerate(INDUSTRY_KEYS)},
        } for nm, r in _rows(raw)}

        # 19-16 35 个大中城市房地产（2024）: c2 完成投资(亿), c3 #住宅, c6 施工面积(万m²),
        # c9 销售面积(万m²), c11 平均销售价格(元/m²), c12 #住宅均价（含总计行，城市取非总计）
        raw = read_first_sheet(rd / FILES["housing_cities"])
        data["housing_cities"] = {nm: {
            "invest": _num(_g(r, 1)), "invest_housing": _num(_g(r, 2)),
            "construction_area": _num(_g(r, 5)), "sales_area": _num(_g(r, 8)),
            "price": _num(_g(r, 10)), "price_housing": _num(_g(r, 11)),
        } for nm, r in _rows(raw) if nm != "总计"}

        # 19-14 分地区房地产开发完成投资（按项目规模，亿元）: 各规模段求和 = 总完成投资
        raw = read_first_sheet(rd / FILES["housing"])
        data["housing"] = {nm: {"invest": sum(v for v in (_num(_g(r, j)) for j in range(1, 9)) if v is not None)}
                           for nm, r in _rows(raw)}

        # 21-14/16/18/19 分地区各级教育在校生（人）: 本专科 c6, 高中 c7, 初中 c7, 小学 c7
        raw = read_first_sheet(rd / FILES["edu_college"])
        data["edu_college"] = {nm: {"students": _num(_g(r, 5))} for nm, r in _rows(raw)}
        for key, fn, col in (("edu_senior", "edu_senior", 6), ("edu_junior", "edu_junior", 6), ("edu_primary", "edu_primary", 6)):
            raw = read_first_sheet(rd / FILES[fn])
            data[key] = {nm: {"students": _num(_g(r, col))} for nm, r in _rows(raw)}

        # 22-8 医院床位利用: c5 病床使用率(%), c8 出院者平均住院日(日)
        raw = read_first_sheet(rd / FILES["beds"])
        data["beds"] = {nm: {"occupancy": _num(_g(r, 4)), "stay_days": _num(_g(r, 7))} for nm, r in _rows(raw)}

        # 22-9 门诊服务: c2 诊疗人次数(亿人次)
        raw = read_first_sheet(rd / FILES["outpatient"])
        data["outpatient"] = {nm: {"visits": _num(_g(r, 1))} for nm, r in _rows(raw)}

        # 15-13 网上零售额（2024）: c2 绝对值(亿), c3 增速(%), c4 #实物商品(亿)
        raw = read_first_sheet(rd / FILES["online_retail"])
        data["online_retail"] = {nm: {
            "total": _num(_g(r, 1)), "growth": _num(_g(r, 2)), "goods": _num(_g(r, 3)),
        } for nm, r in _rows(raw)}

        # 8-4 年平均气温（°C,36 城）: c14 = 年平均
        raw = read_first_sheet(rd / FILES["temp"])
        data["temp"] = {nm: {"annual": _num(_g(r, 13))} for nm, r in _rows(raw)}

        # 8-6 年降水量（mm,36 城）: c14 = 全年
        raw = read_first_sheet(rd / FILES["precip"])
        data["precip"] = {nm: {"annual": _num(_g(r, 13))} for nm, r in _rows(raw)}

        # 8-19 耕地面积（千公顷,2023 最新）: c2-c9 = 2015-2023 序列
        raw = read_first_sheet(rd / FILES["farmland"])
        data["farmland"] = {nm: {
            str(y): _num(_g(r, k + 1))
            for k, y in enumerate(range(2015, 2024))
            if _g(r, k + 1) is not None
        } for nm, r in _rows(raw, skip=("全国",))}

        # 8-21 森林资源: c1 名, c2 林业用地(万公顷), c3 森林面积(万公顷), c5 森林覆盖率(%)
        raw = read_first_sheet(rd / FILES["forest"])
        data["forest"] = {nm: {
            "forest_land": _num(_g(r, 1)), "forest_area": _num(_g(r, 2)),
            "coverage": _num(_g(r, 4)),
        } for nm, r in _rows(raw, skip=("全国",))}

        # 7-5/7-6 一般公共预算收入/支出（亿元,2024）: c2(index1) = 地方合计,c1 是地区名
        raw = read_first_sheet(rd / FILES["fiscal_in"])
        data["fiscal_in"] = {nm: {"total": _num(_g(r, 1))} for nm, r in _rows(raw, skip=("全国", "地方合计"))}
        raw = read_first_sheet(rd / FILES["fiscal_out"])
        data["fiscal_out"] = {nm: {"total": _num(_g(r, 1))} for nm, r in _rows(raw, skip=("全国", "地方合计"))}

        # 11-8 货物进出口总额（亿元,按收发货人所在地）: index1=进出口, index2=出口
        raw = read_first_sheet(rd / FILES["trade"])
        data["trade"] = {nm: {
            "total": _num(_g(r, 1)), "export": _num(_g(r, 2)),
        } for nm, r in _rows(raw, skip=("全国", "地方合计"))}

        # 9-14 用电量（亿千瓦时）: c2-c9 = 1995-2024 序列
        raw = read_first_sheet(rd / FILES["electricity"])
        data["electricity"] = {nm: {
            str(y): _num(_g(r, k + 1))
            for k, y in enumerate((1995, 2000, 2005, 2010, 2015, 2020, 2023, 2024))
        } for nm, r in _rows(raw, skip=("全国",))}

        # 6-20 居民人均消费支出（元）: c2-c8 = 2018-2024
        raw = read_first_sheet(rd / FILES["consumption"])
        data["consumption"] = {nm: {
            str(y): _num(_g(r, k + 1)) for k, y in enumerate(range(2018, 2025))
        } for nm, r in _rows(raw, skip=("全国",))}

        # 20-20 专利（件,2024）: index1=申请合计, index5=授权合计
        raw = read_first_sheet(rd / FILES["patents"])
        data["patents"] = {nm: {
            "applied": _num(_g(r, 1)), "granted": _num(_g(r, 5)),
        } for nm, r in _rows(raw, skip=("全国", "地方合计"))}

        # 16-13 货运量（万吨,2024）: index1=合计
        raw = read_first_sheet(rd / FILES["freight"])
        data["freight"] = {nm: {"total": _num(_g(r, 1))} for nm, r in _rows(raw, skip=("全国", "地方合计"))}

        # 25-12 城市设施水平（2024）: index1=供水%, 2=燃气%, 3=人均道路㎡, 4=人均公园绿地㎡, 5=每万人公厕座
        raw = read_first_sheet(rd / FILES["city_fac"])
        data["city_fac"] = {nm: {
            "water": _num(_g(r, 1)), "gas": _num(_g(r, 2)), "road": _num(_g(r, 3)),
            "park": _num(_g(r, 4)), "toilet": _num(_g(r, 5)),
        } for nm, r in _rows(raw, skip=("全国", "地方合计"))}

        # 6-24/6-30 城镇/农村居民人均可支配收入（元）: c2-c8 = 2018-2024
        raw = read_first_sheet(rd / FILES["income_urban"])
        data["income_urban"] = {nm: {
            str(y): _num(_g(r, k + 1)) for k, y in enumerate(range(2018, 2025))
        } for nm, r in _rows(raw, skip=("全国",))}
        raw = read_first_sheet(rd / FILES["income_rural"])
        data["income_rural"] = {nm: {
            str(y): _num(_g(r, k + 1)) for k, y in enumerate(range(2018, 2025))
        } for nm, r in _rows(raw, skip=("全国",))}

        sizes = {k: len(v) for k, v in data.items()}
        print(f"    yearbook 解析: {sizes}")
        # payload 顶层 = 各表（save_interim 单独抽走 vintage/_files）
        data["vintage"] = ("国家统计局《中国统计年鉴 2025》Excel 版"
                           "（就业/收入/年龄/教育/失业保险为 2024 年口径；省级 31 省，不含港澳台）")
        data["_files"] = list(FILES.values())
        return data
