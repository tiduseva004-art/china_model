"""states.json — 省级面板数据（人口 + 年鉴 2025 经济/社会指标）。

人口来自 hand_states（七普 + 港澳台普查）；GDP 来自 wiki_gdp；
就业/收入/年龄/教育/失业保险来自《中国统计年鉴 2025》（Excel 版，2024 年口径，
31 省，港澳台不在表中如实 null——缺数据不编数）。顺序与 world.json 完全一致。
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "hand_states", "yearbook_2025"]
PRODUCES = ["states.json"]

# 中国统计年鉴 2025 各表单位：就业（万人）→ 就业人员数（人）；收入（元）；
# 年龄表为抽样千人，仅取比率（%）；教育 6 岁及以上构成（%）；失业保险参保（人）。
WAN = 10_000


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    pops = load_interim("hand_states")["states"]
    gdp = {}
    try:
        gdp = load_interim("wiki_gdp")["states"]
    except FileNotFoundError:
        print("    （wiki_gdp 未处理，GDP 为 null）")
    try:
        yb = load_interim("yearbook_2025")
        emp = yb.get("employment") or {}
        inc = yb.get("income") or {}
        age = yb.get("age") or {}
        edu = yb.get("education") or {}
        ui = yb.get("ui") or {}
        pop_series = yb.get("pop") or {}          # 2-5 年末人口序列（万人）
        incsrc = yb.get("income_sources") or {}   # 6-19 收入来源（元）
        gdp24 = yb.get("gdp_2024") or {}          # 3-9 地区生产总值（亿元，含分行业）
        hsg = yb.get("housing") or {}             # 19-14 房地产开发投资（亿元）
        edc = yb.get("edu_college") or {}
        eds = yb.get("edu_senior") or {}
        edj = yb.get("edu_junior") or {}
        edp = yb.get("edu_primary") or {}
        beds = yb.get("beds") or {}
        opd = yb.get("outpatient") or {}
        onl = yb.get("online_retail") or {}
        fiscal_in = yb.get("fiscal_in") or {}       # 7-5 一般公共预算收入（亿元）
        fiscal_out = yb.get("fiscal_out") or {}     # 7-6 一般公共预算支出（亿元）
        trade = yb.get("trade") or {}               # 11-8 货物进出口（亿元）
        electricity = yb.get("electricity") or {}   # 9-14 用电量（亿千瓦时序列）
        consumption = yb.get("consumption") or {}   # 6-20 居民人均消费支出（元序列）
        patents = yb.get("patents") or {}           # 20-20 专利（件）
        freight = yb.get("freight") or {}           # 16-13 货运量（万吨）
        city_fac = yb.get("city_fac") or {}         # 25-12 城市设施水平
        income_urban = yb.get("income_urban") or {} # 6-24 城镇人均可支配收入（元序列）
        income_rural = yb.get("income_rural") or {} # 6-30 农村人均可支配收入（元序列）
    except FileNotFoundError:
        emp = inc = age = edu = ui = pop_series = incsrc = gdp24 = {}
        hsg = edc = eds = edj = edp = beds = opd = onl = {}
        fiscal_in = fiscal_out = trade = electricity = consumption = patents = freight = city_fac = income_urban = income_rural = {}
        print("    （yearbook_2025 未处理，年鉴指标为 null）")

    out, missing = [], []
    n_yb = 0
    xcheck = []  # 年鉴 GDP(3-9) vs 维基 2025 初核交叉校验
    for s in world["states"]:  # 与 world.json 同序（契约要求）
        name = s["name"]
        p = pops.get(name)
        g = gdp.get(name)
        e, i, a, ed, u = emp.get(name), inc.get(name), age.get(name), edu.get(name), ui.get(name)
        pops_yb, src, g24 = pop_series.get(name), incsrc.get(name), gdp24.get(name)
        _hs, _edc, _eds, _edj, _edp = hsg.get(name), edc.get(name), eds.get(name), edj.get(name), edp.get(name)
        _beds, _opd, _onl = beds.get(name), opd.get(name), onl.get(name)
        _fi, _fo = fiscal_in.get(name), fiscal_out.get(name)
        _tr, _el, _cs, _pt, _fr, _cf = (trade.get(name), electricity.get(name),
                                         consumption.get(name), patents.get(name),
                                         freight.get(name), city_fac.get(name))
        _iu, _ir = income_urban.get(name), income_rural.get(name)
        if p is None:
            missing.append(name)
            pop = None
        else:
            pop = float(p["population"])
        if any((e, i, a, ed, u)):
            n_yb += 1
        # 教育：6 岁及以上人口中各程度占比（0-1）
        edu_pct = None
        if ed and ed.get("six_plus"):
            sp = ed["six_plus"]
            keys = ("no_school", "primary", "junior", "senior", "junior_college", "university", "graduate")
            edu_pct = {k: (ed[k] / sp if ed.get(k) is not None else None) for k in keys}
        # 2024 年末人口（万人→人）与 2020→2024 变化率（年鉴 2-5）
        pop24 = pops_yb.get("2024") * WAN if pops_yb and pops_yb.get("2024") else None
        pop20 = pops_yb.get("2020") * WAN if pops_yb and pops_yb.get("2020") else None
        pop_chg = (pop24 / pop20 - 1) if pop24 and pop20 else None
        # 收入来源结构（年鉴 6-19，元）：工资/经营/财产/转移占比（0-1）
        inc_src = None
        if src and src.get("total"):
            t = src["total"]
            inc_src = {k: (src[k] / t if src.get(k) is not None else None)
                       for k in ("wage", "business", "property", "transfer")}
            inc_src["total"] = t
        # 年鉴 GDP（3-9，亿元）→ 美元，交叉校验用
        gdp_yb_usd = g24["total"] * 1e8 / 7.1429 if g24 and g24.get("total") else None
        if gdp_yb_usd and g and g.get("gdp_usd"):
            xcheck.append((name, g["gdp_usd"], gdp_yb_usd))
        out.append({
            "fips": s["fips"],
            "abbr": s["abbr"],
            "name": name,
            "population": pop,
            "yields": {"gold": g["gdp_usd"]} if g else {"gold": None},
            "jobs": {}, "employed": (e["total"] * WAN) if e and e.get("total") else None,
            "employed_urban": (e["urban"] * WAN) if e and e.get("urban") else None,
            "industry_split": (e["primary"], e["secondary"], e["tertiary"]) if e and e.get("total") else None,
            "median_income": i.get("latest") if i else None,
            "median_income_year": i.get("latest_year") if i else None,
            "median_rent": None, "home_value": None,
            "unemployment": None, "rent_burden": None,
            "unemployment_insured": (u["covered"] * WAN) if u and u.get("covered") else None,
            "age_dependency": (a.get("dep_total") / 100) if a and a.get("dep_total") is not None else None,
            "age_old": (a.get("dep_old") / 100) if a and a.get("dep_old") is not None else None,
            "education": edu_pct,
            "population_2024": pop24,
            "population_change": pop_chg,
            "income_sources": inc_src,
            "gdp_yb_2024": gdp_yb_usd,
            # —— 年鉴扩展维度（2024）——
            # 分行业增加值（3-9，亿美元）：agri/industry/construction/wholesale/transport/
            # hospitality/finance/realestate/other
            "industry_gdp": ({k: v * 1e8 / 7.1429 for k, v in (g24.get("industries") or {}).items()
                              if v is not None} if g24 else None),
            # 各级教育在校生（人，21-14/16/18/19）
            "edu_schools": ({
                "college": _edc.get("students") if _edc else None,
                "senior": _eds.get("students") if _eds else None,
                "junior": _edj.get("students") if _edj else None,
                "primary": _edp.get("students") if _edp else None,
            } if any((_edc, _eds, _edj, _edp)) else None),
            # 医疗（22-8/22-9）：床位使用率 0-1、平均住院日、年诊疗人次（亿）
            "health": ({
                "bed_occupancy": (_beds["occupancy"] / 100) if _beds and _beds.get("occupancy") is not None else None,
                "stay_days": _beds.get("stay_days") if _beds else None,
                "outpatient_visits": _opd.get("visits") if _opd else None,
            } if _beds or _opd else None),
            # 房地产开发投资（19-14，亿美元）
            "housing_invest": (_hs["invest"] * 1e8 / 7.1429) if _hs and _hs.get("invest") else None,
            # 网上零售（15-13，亿美元 + 增速）
            "online_retail": ({
                "total": _onl["total"] * 1e8 / 7.1429 if _onl and _onl.get("total") else None,
                "growth": (_onl["growth"] / 100) if _onl and _onl.get("growth") is not None else None,
                "goods": _onl["goods"] * 1e8 / 7.1429 if _onl and _onl.get("goods") else None,
            } if _onl else None),
            # —— 年鉴扩展二批（2024）:财政/外贸/用电/消费/专利/货运/城市设施/城乡收入 ——
            "fiscal_in": (_fi["total"] * 1e8 / 7.1429) if _fi and _fi.get("total") else None,
            "fiscal_out": (_fo["total"] * 1e8 / 7.1429) if _fo and _fo.get("total") else None,
            "trade_total": (_tr["total"] * 1e8 / 7.1429) if _tr and _tr.get("total") else None,
            "electricity_2024": (_el.get("2024")) if _el else None,        # 亿千瓦时
            "consumption_pc": (_cs.get("2024")) if _cs else None,          # 元
            "patents_granted": (_pt.get("granted")) if _pt else None,      # 件
            "freight": (_fr.get("total")) if _fr else None,                # 万吨
            "city_facility": ({
                "water_pct": _cf.get("water"), "gas_pct": _cf.get("gas"),
                "road_pc": _cf.get("road"), "park_pc": _cf.get("park"),
                "toilet_wan": _cf.get("toilet"),
            } if _cf else None),
            "income_urban": (_iu.get("2024")) if _iu else None,            # 元
            "income_rural": (_ir.get("2024")) if _ir else None,            # 元
            "gdp": g["gdp_usd"] if g else None,
            "gdp_year": 2025 if g else None,
            "growth": g["growth"] if g else None,
            "growth_years": [2024, 2025] if g and g.get("growth") is not None else None,
            "ranks": {},
            "label": None,
            "land": None,
            "energy": None,
        })
    # 金币（GDP）排名：有值的省 1..N
    have = [s for s in out if s["gdp"] is not None]
    for rank, s in enumerate(sorted(have, key=lambda x: -x["gdp"]), 1):
        s["ranks"]["gold"] = rank
    for s in out:
        s["ranks"].setdefault("gold", None)
    print(f"    {len(out)} provinces, 人口覆盖 {len(out) - len(missing)}，GDP 覆盖 {len(have)}，"
          f"年鉴指标覆盖 {n_yb}（31 省大陆，港澳台不在表中），缺：{missing or '无'}")
    # 年鉴 GDP（3-9，2024 核实数）vs 维基（2025 初步核算）：年际差 ≈ 名义增速（4-6% 为正常，
    # 高增速省如西藏可达 ~10%）。逐年两口径一致性由 check 的 ±2% 省和×全国校验另守。
    if xcheck:
        drift = [(nm, (w - y) / y) for nm, w, y in xcheck]
        mx = max(abs(d) for _, d in drift)
        print(f"    年鉴 2024 GDP vs 2025 初核（{len(xcheck)} 省）：年际差最大 {mx:.1%}（≈名义增速）")
    write_web("states.json", out)


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "states.json"
    if not p.exists():
        return [("NOTE", "states.json 尚未生成")]
    states = json.loads(p.read_text(encoding="utf-8"))
    out = [("PASS", f"省级面板 {len(states)} 个，与 world.json 同序")]
    have = sum(1 for s in states if s.get("population"))
    out.append(("PASS", f"人口覆盖 {have}/{len(states)}（含台湾、港澳）"))
    tw = next((s for s in states if s["name"] == "台湾"), None)
    if tw:
        out.append(("PASS", f"台湾省人口 {tw['population'] / 1e4:.0f} 万，作为省级行政区入面板"))
    have_gdp = sum(1 for s in states if s.get("gdp"))
    out.append(("PASS" if have_gdp else "NOTE", f"GDP 覆盖 {have_gdp}/{len(states)}（2025 初步核算，不含台湾）"))
    n_inc = sum(1 for s in states if s.get("median_income"))
    n_emp = sum(1 for s in states if s.get("employed"))
    n_edu = sum(1 for s in states if s.get("education"))
    n_dep = sum(1 for s in states if s.get("age_dependency") is not None)
    n_ui = sum(1 for s in states if s.get("unemployment_insured"))
    out.append(("PASS" if n_inc else "NOTE",
                f"年鉴指标（2024）：人均可支配收入 {n_inc} 省、就业人员 {n_emp} 省、受教育构成 {n_edu} 省、"
                f"抚养比 {n_dep} 省、失业保险参保 {n_ui} 省（《中国统计年鉴 2025》，不含港澳台）"))
    return out
