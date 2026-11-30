"""占位数据文件：military.json / trade.json。

这两个图层按设计暂不构建（军事层为合规决策不做；贸易流待省际货运数据）。
生成空骨架文件可避免浏览器对缺失可选文件的 404 控制台噪音；前端守卫把空数据同样视为
"未构建"，显示原占位说明。数据形状遵循 docs/DATA_CONTRACTS.md。
lenses.json 已由 pipeline/build/lenses.py 真实构建(5 个数据镜头),不再由 stubs 生成。
"""

from __future__ import annotations

from pathlib import Path

from ..core.store import write_web

REQUIRES: list[str] = []
PRODUCES = ["military.json", "trade.json"]
RUN_LAST = True


def build() -> None:
    write_web("military.json", {
        "version": 1,
        "vintage": "未构建（合规决策：军事层不绘制）",
        "sources": [],
        "components": [],
        "installations": [],
        "ranges": [],
        "national": {},
        "note": "军事设施层按项目合规决策不做（见 README）。此文件为空骨架，避免浏览器 404。",
    })
    write_web("trade.json", {
        "version": 1,
        "vintage": "未构建（待省际货运数据）",
        "sources": [],
        "routes": [],
        "commodities": {},
        "national_musd": {},
        "zones": [],
        "year": None,
        "note": "省际贸易流（FAF5 的中国对应物）暂无公开数据源；此文件为空骨架，避免浏览器 404。",
    })
    print("    2 个占位文件（military/trade 空骨架）")


def check(web_dir: Path) -> list[tuple[str, str]]:
    return [("NOTE", "military/trade 为空骨架（未构建的图层，见各文件 note）")]
