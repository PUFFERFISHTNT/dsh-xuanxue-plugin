#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""起卦引擎与排盘的回归测试（stdlib unittest，不联网）。

运行：
    .venv/bin/python -m unittest discover -s test -p 'test_*.py' -v
或：
    npm test          # 先跑 node 的预设测试，再跑这里的

覆盖：
  · 大衍筮法：取值域、十八变的三次归奇、老阴/少阳/少阴/老阳的分布；
  · 铜钱起卦：三枚六掷、取值与映射；
  · seed：同种子可复现；
  · 切面：dayan / coin / current / datetime / manual 都能出完整卦盘；
  · 契约：manual 的 1/2/3/4 约定不变，未知 method 明确报错；
  · 引用：解卦材料包带《增删卜易》《黄金策》的出处（v0.4.0 起引文不再堆在卦盘里）；
  · 清洗：输出里没有网址、没有 U+FFFD。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from najia.qigua import (  # noqa: E402
    cast_coin,
    cast_dayan,
    describe,
    distribution,
    to_params,
)
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('liuyao_runner', ROOT / 'liuyao.py')
liuyao = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(liuyao)

GUACI = str(ROOT / 'guaci-fixed.json')


class TestDayan(unittest.TestCase):
    def test_values_in_range(self):
        for _ in range(200):
            vals = cast_dayan()
            self.assertEqual(len(vals), 6)
            self.assertTrue(all(v in (6, 7, 8, 9) for v in vals), vals)

    def test_three_changes(self):
        vals, trace = cast_dayan(seed=7, with_trace=True)
        self.assertEqual(len(trace), 6)
        for t in trace:
            self.assertEqual(len(t['setAside']), 3)
            self.assertIn(t['setAside'][0], (5, 9))
            self.assertIn(t['setAside'][1], (4, 8))
            self.assertIn(t['setAside'][2], (4, 8))
            self.assertIn(t['remain'], (24, 28, 32, 36))

    def test_seed_reproducible(self):
        self.assertEqual(cast_dayan(seed=42), cast_dayan(seed=42))
        self.assertNotEqual(cast_dayan(seed=1), cast_dayan(seed=2))

    def test_distribution_matches_classic(self):
        # 大衍法理论值：6=1/16, 7=5/16, 8=7/16, 9=3/16
        got = distribution(20000)
        theory = {6: 1 / 16, 7: 5 / 16, 8: 7 / 16, 9: 3 / 16}
        for yao, p in theory.items():
            self.assertAlmostEqual(got[yao], p, delta=0.02,
                                   msg=f'{yao} 爻实测 {got[yao]:.4f}，理论 {p:.4f}')


class TestCoin(unittest.TestCase):
    def test_values_and_mapping(self):
        for _ in range(100):
            vals = cast_coin()
            self.assertTrue(all(v in (6, 7, 8, 9) for v in vals))
        self.assertEqual(to_params([9, 8, 7, 6]), [3, 2, 1, 4])

    def test_seed_reproducible(self):
        self.assertEqual(cast_coin(seed=9), cast_coin(seed=9))


class TestCastLine(unittest.TestCase):
    def test_describe(self):
        line = describe([9, 8, 7, 6, 7, 8])
        self.assertIn('自下而上', line)
        self.assertIn('动爻', line)


class TestCompute(unittest.TestCase):
    def test_manual_fixed_hexagram(self):
        res = liuyao.compute({'method': 'manual', 'yao_list': [1, 1, 1, 1, 1, 1]}, GUACI)
        self.assertTrue(res['success'], res)
        self.assertIn('乾为天', res['text'])
        self.assertIn('六爻安静', res['text'])

    def test_manual_moving(self):
        res = liuyao.compute({'method': 'manual', 'yao_list': [3, 1, 1, 1, 1, 1]}, GUACI)
        self.assertTrue(res['success'], res)
        self.assertIn('动爻', res['text'])

    def test_manual_bad_input(self):
        res = liuyao.compute({'method': 'manual', 'yao_list': [1, 2]}, GUACI)
        self.assertFalse(res['success'])
        res = liuyao.compute({'method': 'manual', 'yao_list': [1, 2, 3, 4, 5, 1]}, GUACI)
        self.assertFalse(res['success'])

    def test_dayan_full_board(self):
        res = liuyao.compute({'method': 'dayan', 'matter': '测试', 'seed': 20261204}, GUACI)
        self.assertTrue(res['success'], res)
        self.assertIn('大衍筮法', res['text'])
        self.assertIn('得「', res['text'])
        self.assertIn('解卦材料包', res['brief'])

    def test_coin_full_board(self):
        res = liuyao.compute({'method': 'coin', 'matter': '测试', 'seed': 1}, GUACI)
        self.assertTrue(res['success'], res)
        self.assertIn('铜钱起卦', res['text'])

    def test_time_methods_deterministic(self):
        req = {'method': 'datetime', 'matter': '时间', 'year': 2026, 'month': 12, 'day': 4,
               'hour': 1, 'minute': 30}
        a = liuyao.compute(dict(req), GUACI)
        b = liuyao.compute(dict(req), GUACI)
        self.assertTrue(a['success'], a)
        self.assertEqual(a['text'], b['text'])
        self.assertIn('时间起卦', a['text'])

    def test_current_method(self):
        res = liuyao.compute({'method': 'current', 'matter': '现在'}, GUACI)
        self.assertTrue(res['success'], res)
        self.assertIn('时间起卦', res['text'])

    def test_unknown_method(self):
        res = liuyao.compute({'method': 'nope'}, GUACI)
        self.assertFalse(res['success'])

    def test_citations(self):
        # v0.4.0：引文从卦盘挪进「解卦材料包」，按卦中情况挑选，不在 raw_text 里堆全量。
        res = liuyao.compute({'method': 'manual', 'yao_list': [1, 2, 1, 2, 1, 2],
                              'matter': '求财'}, GUACI)
        text = res['text']
        self.assertNotIn('断卦提要', text)
        brief = res['brief']
        for needle in ('《增删卜易·用神章第八》', '《黄金策·总断千金赋》',
                       '《增删卜易·六神章第十八》'):
            self.assertIn(needle, brief)

    def test_clean_text(self):
        res = liuyao.compute({'method': 'dayan', 'seed': 3}, GUACI)
        text = res['text']
        self.assertNotIn('http', text)
        self.assertNotIn('\ufffd', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
