#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""排盘指纹测试：不依赖旧版 oracle，也能挡住重写后的回归。

指纹来自 v0.4.0 逐盘对拍（tools/diff_paipan.py 全等：64×64×60 全格 + 三年时间起卦）。
改排盘后这个测试对不上，就是改坏了。
"""
import importlib.util
import json
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / 'tests' / 'golden' / 'paipan.json'

_spec = importlib.util.spec_from_file_location('make_golden', ROOT / 'tools' / 'make_golden.py')
mg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mg)


class TestGolden(unittest.TestCase):
    def setUp(self):
        self.golden = json.loads(GOLDEN.read_text(encoding='utf-8'))

    def test_grid_a(self):
        marks = sorted(mg.HEXAGRAM_NAME)
        boards = []
        for mark in marks:
            for mask in range(64):
                n = mg.Najia(2).compile(params=mg.params_of(mark, mask),
                                        date=(2026, 12, 17, 3, 0), guaci=False)
                boards.append(n.data)
        self.assertEqual(len(boards), self.golden['grid_a']['count'])
        self.assertEqual(mg.digest(boards), self.golden['grid_a']['sha256'])

    def test_grid_b(self):
        marks = sorted(mg.HEXAGRAM_NAME)
        boards = []
        for k in range(60):
            d = date(2026, 1, 1) + timedelta(days=k)
            for mark in marks:
                n = mg.Najia(2).compile(params=mg.params_of(mark, 0b001001),
                                        date=(d.year, d.month, d.day, 12, 0), guaci=False)
                boards.append(n.data)
        self.assertEqual(mg.digest(boards), self.golden['grid_b']['sha256'])

    def test_time_sample(self):
        boards = []
        for month in (1, 4, 7, 10):
            for day in range(1, 29, 3):
                for hour in (0, 8, 16):
                    n = mg.Najia(2).compile(date=(2026, month, day, hour, 30), guaci=False)
                    boards.append(n.data)
        self.assertEqual(mg.digest(boards), self.golden['time_sample']['sha256'])


if __name__ == '__main__':
    unittest.main()
