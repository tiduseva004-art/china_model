"""中国奇观层：hand_wonders 源（UNESCO 名录手工 CSV）与 wonders 构建器的 check()。"""

import json
import tempfile
import unittest
from pathlib import Path

from pipeline.build import wonders
from pipeline.sources.hand_wonders import FILE, HandWonders

N = 42  # 35 处 UNESCO 世界遗产（自然 16 + 文化 19）+ 7 处精选（大陆 3 + 台湾 4）
TW = {"cur-taipei-palace", "cur-sun-moon-lake", "cur-alishan", "cur-taroko"}


class HandWondersSourceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = HandWonders().process()

    def test_file_exists(self):
        self.assertTrue(FILE.exists(), f"手工数据缺失：{FILE}")

    def test_42_wonders_with_4_in_taiwan(self):
        ws = self.doc["wonders"]
        self.assertEqual(len(ws), N)
        self.assertEqual({w["id"] for w in ws if w["lon"] < 121.7 and w["lat"] < 25.2} & TW, TW)

    def test_ids_unique_and_kinds_rules_known(self):
        ws = self.doc["wonders"]
        self.assertEqual(len({w["id"] for w in ws}), N)
        for w in ws:
            self.assertIn(w["kind"], wonders.KINDS, w["id"])
            self.assertIn(w["rule"], {"world_heritage", "curated"}, w["id"])
            self.assertIsInstance(w["rank"], int)
            self.assertGreater(w["rank"], 0)

    def test_rules_split_35_heritage_7_curated(self):
        by_rule = {}
        for w in self.doc["wonders"]:
            by_rule[w["rule"]] = by_rule.get(w["rule"], 0) + 1
        self.assertEqual(by_rule, {"world_heritage": 35, "curated": 7})

    def test_metric_shape(self):
        for w in self.doc["wonders"]:
            m = w["metric"]
            self.assertIn("label", m)
            self.assertTrue(m["value"] is None or isinstance(m["value"], (int, float)), w["id"])
            self.assertTrue(m["year"] is None or isinstance(m["year"], int), w["id"])


def good_doc():
    return {
        "version": 1, "vintage": "v", "sources": ["hand_wonders"],
        "rules": wonders.RULES, "kinds": wonders.KINDS, "national": None,
        "wonders": [
            {"id": "whs-great-wall", "name": "长城", "short": "长城", "kind": "landmark", "rule": "world_heritage",
             "rank": 1, "metrics": {"label": "列入年份", "value": 1987, "year": 1987},
             "x": 1.0, "y": 1.0, "cell": 0, "state": "BJ", "cells": [0], "curated": False},
            {"id": "cur-three-gorges", "name": "三峡大坝", "short": "三峡大坝", "kind": "landmark", "rule": "curated",
             "rank": 1, "metrics": {"label": "装机容量 MW", "value": 22500, "year": None},
             "x": 2.0, "y": 2.0, "cell": 1, "state": "CQ", "cells": [1], "curated": True},
            {"id": "whs-taishan", "name": "泰山", "short": "泰山", "kind": "natural", "rule": "world_heritage",
             "rank": 1, "metrics": {"label": "列入年份", "value": 1987, "year": 1987},
             "x": 3.0, "y": 3.0, "cell": 4, "state": "SD", "cells": [4], "curated": False},
        ],
    }


def world():
    return {"grid": {"radius": 25.0, "cols": 3, "rows": 2}}  # n = 6


class WondersCheckTest(unittest.TestCase):
    def run_check(self, doc, world_doc=world()):
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            (web / "world.json").write_text(json.dumps(world_doc), encoding="utf-8")
            if doc is not None:
                (web / "wonders.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            return wonders.check(web)

    def levels(self, lines):
        return {lv for lv, _ in lines}

    def test_missing_file_is_a_note(self):
        self.assertEqual(self.levels(self.run_check(None)), {"NOTE"})

    def test_valid_file_passes(self):
        lines = self.run_check(good_doc())
        self.assertNotIn("FAIL", self.levels(lines), lines)
        self.assertIn("PASS", self.levels(lines))
        self.assertTrue(any("3 处" in m for _, m in lines))

    def test_cell_out_of_range_fails(self):
        doc = good_doc()
        doc["wonders"][0]["cell"] = 99  # 超出网格
        lines = self.run_check(doc)
        self.assertIn("FAIL", self.levels(lines))
        self.assertTrue(any("落格异常" in m for _, m in lines))

    def test_counts_match_kinds(self):
        doc = good_doc()
        doc["wonders"].append({**doc["wonders"][2], "id": "x", "kind": "natural"})
        lines = self.run_check(doc)
        self.assertTrue(any("自然奇观 2" in m for _, m in lines))


if __name__ == "__main__":
    unittest.main()
