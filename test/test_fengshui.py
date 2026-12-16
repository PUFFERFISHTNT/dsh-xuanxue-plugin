#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""风水勘验（九宫实测 + 八宅游年 + 奇门八门）的回归测试（stdlib unittest + PIL）。

运行：
    .venv/bin/python -m unittest discover -s test -p 'test_*.py' -v
"""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xuanxue.fengshui import analysis, tables  # noqa: E402

_spec = importlib.util.spec_from_file_location('fengshui_runner', ROOT / 'fengshui.py')
fs_runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs_runner)

EAST4 = {'坎', '离', '震', '巽'}
WEST4 = {'乾', '坤', '艮', '兑'}


class TestBazhai(unittest.TestCase):
    def test_all_palaces_covered(self):
        for zhai in tables.GUA:
            t = tables.bazhai(zhai)
            self.assertEqual(set(t), set(tables.GUA), zhai)
            self.assertEqual(t[zhai], '伏位')
            self.assertEqual(sorted(t.values()),
                             sorted(['伏位', '生气', '延年', '天医', '绝命', '五鬼', '六煞', '祸害']))

    def test_kan_zhai_matches_rhyme(self):
        t = tables.bazhai('坎')
        self.assertEqual(t['艮'], '五鬼')
        self.assertEqual(t['震'], '天医')
        self.assertEqual(t['巽'], '生气')
        self.assertEqual(t['离'], '延年')
        self.assertEqual(t['坤'], '绝命')
        self.assertEqual(t['兑'], '祸害')
        self.assertEqual(t['乾'], '六煞')

    def test_four_auspicious_same_group(self):
        for zhai in tables.GUA:
            t = tables.bazhai(zhai)
            good = {g for g, s in t.items() if tables.STAR_LEVEL[s] in ('大吉', '次吉', '平吉')}
            group = EAST4 if zhai in EAST4 else WEST4
            self.assertEqual(good, group, zhai)

    def test_gua_of_sitting(self):
        self.assertEqual(tables.gua_of_sitting('坐北朝南'), '坎')
        self.assertEqual(tables.gua_of_sitting('北'), '坎')
        self.assertEqual(tables.gua_of_sitting('坎'), '坎')
        self.assertEqual(tables.gua_of_sitting('坐西南朝东北'), '坤')
        self.assertIsNone(tables.gua_of_sitting(''))
        self.assertIsNone(tables.gua_of_sitting('不知道'))

    def test_bamen(self):
        self.assertEqual(tables.BAMEN['坎'][0], '休门')
        self.assertEqual(tables.BAMEN['乾'][0], '开门')
        self.assertEqual(tables.BAMEN['艮'][0], '生门')
        self.assertEqual(set(tables.BAMEN), set(tables.GUA))


class TestJiugong(unittest.TestCase):
    def _make_plan(self, path):
        from PIL import Image, ImageDraw
        im = Image.new('RGB', (600, 600), 'white')
        d = ImageDraw.Draw(im)
        # L 形：矩形 (100,100)-(500,500)，右上角 200×200 切掉
        poly = [(100, 100), (300, 100), (300, 300), (500, 300), (500, 500), (100, 500)]
        d.line(poly + [poly[0]], fill='black', width=6)
        d.line([(100, 300), (300, 300)], fill='black', width=3)
        d.line([(300, 100), (300, 300)], fill='black', width=3)
        im.save(path)

    def test_compute_l_shape(self):
        with tempfile.TemporaryDirectory() as td:
            img = Path(td) / 'plan.png'
            self._make_plan(img)
            r = fs_runner.compute({'image': str(img), 'sitting': '坐北朝南', 'matter': '测试'})
            self.assertTrue(r['success'], r.get('error'))
            cells = {c['grid']: c for c in r['facts']['cells']}
            self.assertEqual(cells['艮 东北']['missing_pct'], 100.0)
            self.assertGreater(cells['坎 正北']['missing_pct'], 33.3)
            self.assertEqual(cells['乾 西北']['missing_pct'], 0.0)
            self.assertEqual(r['facts']['zhai_gua'], '坎')
            self.assertIn('缺角', r['text'])
            self.assertIn('八宅游年', r['brief'])
            self.assertIn('奇门八门', r['brief'])
            self.assertIn('五鬼', r['brief'])
            self.assertTrue(r['self_check'])
            self.assertTrue(Path(r['overlay']).exists())

    def test_no_sitting_no_zhai(self):
        with tempfile.TemporaryDirectory() as td:
            img = Path(td) / 'plan.png'
            self._make_plan(img)
            r = fs_runner.compute({'image': str(img)})
            self.assertTrue(r['success'])
            self.assertEqual(r['facts']['zhai_gua'], '')
            self.assertIn('未给坐向', r['brief'])

    def test_missing_image(self):
        r = fs_runner.compute({'image': '/nonexistent/x.png'})
        self.assertFalse(r['success'])


if __name__ == '__main__':
    unittest.main()
