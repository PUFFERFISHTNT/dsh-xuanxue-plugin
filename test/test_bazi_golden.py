#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""八字排盘指纹测试：不依赖旧引擎，也能挡住改坏。

指纹来自旧引擎逐盘对拍（tools/diff_bazi.py：90 盘 13 个字段全等）。
改排盘后这个测试对不上，就是改坏了。
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('make_bazi_golden', ROOT / 'tools' / 'make_bazi_golden.py')
mg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mg)

GOLDEN = ROOT / 'tests' / 'golden' / 'bazi.json'


class TestBaziGolden(unittest.TestCase):
    def test_digest(self):
        golden = json.loads(GOLDEN.read_text(encoding='utf-8'))
        records = [mg.record(*s) for s in golden['samples']]
        self.assertEqual(len(records), golden['count'])
        self.assertEqual(mg.digest(records), golden['sha256'])


if __name__ == '__main__':
    unittest.main()
