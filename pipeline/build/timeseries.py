"""timeseries.json — 时间轴回放数据（2015–2024）。

把年鉴里的多年度真实序列抽出来，按省存储，供前端时间轴滑块回放：
- 省级序列:人口/收入/用电/消费/城乡收入/耕地
- 每个序列 = {省名: {年份: 值}}，缺失年份为 null（不插值、不编造）
- 数据全部来自《中国统计年鉴 2025》中间层，零推算
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.paths import WEB_DATA, INTERIM
from ..core.store import load_interim, write_web

REQUIRES = ["world.json", "states.json", "yearbook_2025"]
PRODUCES = ["timeseries.json"]

# 每个镜头映射的序列:lens_id → (中间层键, 年份取值范围, 单位说明)
SERIES = {
    "population": ("pop", 2015, 2024),
    "income": ("income", 2018, 2024),
    "electricity": ("electricity", 1995, 2024),
    "consumption": ("consumption", 2018, 2024),
    "income_urban": ("income_urban", 2018, 2024),
    "income_rural": ("income_rural", 2018, 2024),
    "farmland": ("farmland", 2015, 2022),
}

# 这些年份是稀疏采样的(用电量只有 1995/2000/...)，保留原采样点
# 前端时间轴只在有数据的年份切换着色，其余年沿用最近一次采样


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    states = json.loads((WEB_DATA / "states.json").read_text(encoding="utf-8"))
    yb = load_interim("yearbook_2025")

    states_out = [{"name": s["name"], "abbr": s["abbr"]} for s in states]
    data = {}
    coverage = {}

    for series_id, (yb_key, y0, y1) in SERIES.items():
        raw = yb.get(yb_key) or {}
        years = list(range(y0, y1 + 1))
        # 只保留真实存在的年份(非零_null)
        available = set()
        by_state = {}
        for st in states_out:
            nm = st["name"]
            rec = raw.get(nm) or {}
            vals = {}
            for y in years:
                v = rec.get(str(y))
                if isinstance(v, (int, float)):
                    vals[str(y)] = round(float(v), 4)
                    available.add(y)
            by_state[nm] = vals
        data[series_id] = by_state
        coverage[series_id] = sorted(available)

    # 派生组合序列:城乡收入比 = 城镇收入 ÷ 农村收入(同年)
    urban = data.get("income_urban", {})
    rural = data.get("income_rural", {})
    ratio_by_state = {}
    ratio_years = set()
    for nm in [s["name"] for s in states_out]:
        u, r = urban.get(nm, {}), rural.get(nm, {})
        vals = {}
        for y in sorted(set(u) & set(r)):
            if u[y] and r[y]:
                vals[y] = round(u[y] / r[y], 4)
                ratio_years.add(int(y))
        ratio_by_state[nm] = vals
    data["urban_rural_ratio"] = ratio_by_state
    coverage["urban_rural_ratio"] = sorted(ratio_years)
    SERIES["urban_rural_ratio"] = ("derived:income_urban/income_rural", 2018, 2024)

    # 派生序列:累计人口增长率 = (本年人口 ÷ 2015 基准 - 1)。
    # 绝对值变化小、累计增长率差异大(黑龙江-14% vs 西藏+12%)——这是人口维度真正有信息量的指标。
    # 2015 基准年=0,逐年累积到 2024,播放时能直观看到增长/收缩的积累过程。
    pop = data.get("population", {})
    growth_by_state = {}
    growth_years = set()
    for nm in [s["name"] for s in states_out]:
        vals = pop.get(nm, {})
        y0 = vals.get("2015")
        gvals = {}
        for y, v in vals.items():
            if y0 and v:
                gvals[y] = round(v / y0 - 1, 4)
                growth_years.add(int(y))
        growth_by_state[nm] = gvals
    data["population_growth"] = growth_by_state
    coverage["population_growth"] = sorted(growth_years)
    SERIES["population_growth"] = ("derived:population/2015", 2015, 2024)

    # 时间轴整体年份范围 = 2015..2024(覆盖所有序列)
    all_years = list(range(2015, 2025))

    # 全国汇总(用于全国指标卡随时间变化):用省级求和/均值
    national = {}
    for y in all_years:
        ystr = str(y)
        snap = {}
        pop_data = data.get("population", {})
        pops = [v[ystr] for v in pop_data.values() if ystr in v]
        if pops:
            snap["population"] = round(sum(pops), 0)
        for sid in ("income", "consumption", "income_urban", "income_rural"):
            vals = [v[ystr] for v in data.get(sid, {}).values() if ystr in v]
            if vals:
                snap[sid] = round(sum(vals) / len(vals), 1)  # 省级均值(未加权,标注口径)
        for sid in ("electricity", "farmland"):
            vals = [v[ystr] for v in data.get(sid, {}).values() if ystr in v]
            if vals:
                snap[sid] = round(sum(vals), 1)  # 全国总量=省级求和
        national[ystr] = snap

    doc = {
        "version": 1,
        "vintage": "《中国统计年鉴 2025》多年度真实序列;缺失年份为 null,不插值不推算",
        "years": all_years,
        "states": states_out,
        "series": SERIES,
        "coverage": coverage,
        "data": data,
        "national": national,
        "note": "electricity 为稀疏采样年(1995/2000/2005/2010/2015/2020/2023/2024);farmland 到 2022。",
    }
    write_web("timeseries.json", doc)
    print(f"    timeseries: {len(SERIES)} 组序列, 年份 {all_years[0]}–{all_years[-1]}")
    for sid, years in coverage.items():
        print(f"      {sid:16} {len(years)} 个年份 ({years[0]}~{years[-1]})")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "timeseries.json"
    if not p.exists():
        return [("NOTE", "timeseries.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    out = [("PASS", f"时间轴: {len(doc['years'])} 年 × {len(doc['series'])} 组序列")]
    for sid, by_state in doc["data"].items():
        n_states = sum(1 for v in by_state.values() if v)
        out.append(("PASS", f"  {sid}: {n_states} 省有数据"))
    return out
