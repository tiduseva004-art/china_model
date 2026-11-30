"""nation.json — 全国面板（顶栏金币/人口等）。

全国数全部可溯源：
- 人口/面积：hand_nation（data/hand/nation.csv，七普公报 + 公开口径，逐值附来源注释）
- GDP 与增速：wiki_gdp（维基百科转引国家统计局，2025 年初步核算全国数，与省级同表同口径年份）
- 省级数（34）与城市数（cities.json 条数）：来自 world.json / cities.json

GDP 口径说明：states.json 的省级 GDP 为地方初步核算（含港澳、不含台湾），合计比国家统一核算数
（本文件的全国数）高约 1.9% —— 地区汇总与国家核算的系统性口径差，pipeline check 的
quality_gdp 交叉校验超过 2% 才告警。
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["hand_nation", "wiki_gdp", "world.json", "cities.json"]
PRODUCES = ["nation.json"]

GDP_YEAR = 2025  # wiki_gdp 表的全国 GDP 口径年（2025 年初步核算）

# 金币产出（GDP）的图例元数据；描述中的口径与来源见 wiki_gdp 的 SourceInfo
GOLD = {
    "key": "gold", "icon": "y-gold", "emoji": "💰", "label": "金币", "color": "#f2c94c", "unit": "usd",
    "description": "地区生产总值（GDP）：一年内该地生产的全部最终产品与服务的市场价值，按生产发生地统计。"
                   "中文界面显示人民币（按表内隐含汇率 7.1429 折算），英文界面显示美元。"
                   "口径为 2025 年初步核算（省级汇总，不含台湾——原表未列）；2024 年城市数据按 7.1217 折算（差异 <0.5%）。",
}


def build() -> None:
    hn = load_interim("hand_nation")["nation"]
    wg = load_interim("wiki_gdp")
    nation_gdp = wg["nation"]  # {gdp_cny, gdp_usd, growth}：与省级同表（含“全国”行）
    gdp_vintage = load_interim_payload("wiki_gdp")["vintage"]

    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))

    fx = round(nation_gdp["gdp_cny"] / nation_gdp["gdp_usd"], 4)  # 表内隐含汇率（CNY/USD）
    gdp_usd = nation_gdp["gdp_usd"]
    growth = nation_gdp.get("growth")
    # 全国人均可支配收入（2024，年鉴 6-19 全国行）→ 省面板收入对照基准
    try:
        yb = load_interim("yearbook_2025")
        nat_income = (yb.get("income_sources") or {}).get("全国", {}).get("total")
        nat_pop24 = (yb.get("pop") or {}).get("全国", {}).get("2024")
        nat_pop24 = nat_pop24 * 1e4 if nat_pop24 else None  # 万人 → 人
    except FileNotFoundError:
        nat_income = nat_pop24 = None
    nation = {
        "population": float(hn["population"]),  # 七普全国人口（大陆口径，不含港澳台）
        "population_2024": nat_pop24,  # 年鉴 2-5 全国 2024 年末人口（万人→人）
        "area_km2": float(hn["area_km2"]),
        "waters_km2": float(hn["waters_km2"]),
        "provinces": len(world["states"]),
        "cities": len(cities),
        "yields": {"gold": gdp_usd},
        "jobs": {},
        "employed": None,
        "median_income": nat_income,  # 全国人均可支配收入（年鉴 6-19，2024）
        "gdp": gdp_usd,
        "gdp_year": GDP_YEAR,
        "gdp_by_industry": {},  # 待统计年鉴（分行业 GDP）
        "growth": growth,
        "growth_years": [GDP_YEAR - 1, GDP_YEAR] if growth is not None else None,
        "gdp_fx": fx,
    }
    write_web("nation.json", {
        "vintage": "第七次全国人口普查（2020）与自然资源部公开口径",
        "year": GDP_YEAR,
        "gdp_vintage": gdp_vintage,
        "nation": nation,
        "yields": [GOLD],
        "industries": {},
        "gdp_industries": {},
    })
    print(f"    全国面板：人口 {nation['population'] / 1e8:.2f} 亿（七普），GDP ${gdp_usd / 1e12:.3f}T"
          f"（{GDP_YEAR} 初步核算，fx {fx}），{nation['provinces']} 省级 / {nation['cities']} 城")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "nation.json"
    if not p.exists():
        return [("NOTE", "nation.json 尚未生成")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    n = doc.get("nation") or {}
    out = [("PASS", f"全国面板：人口 {n.get('population', 0) / 1e8:.2f} 亿（七普 2020）、"
                    f"GDP ${n.get('gdp', 0) / 1e12:.3f}T（{doc.get('gdp_vintage')}）")]
    if n.get("growth") is None:
        out.append(("NOTE", "全国增速缺失（wiki_gdp 全国行无增速）"))
    return out
