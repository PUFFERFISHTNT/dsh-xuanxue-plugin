#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""八字排盘与解盘材料的回归测试（stdlib unittest，不联网）。

运行：
    .venv/bin/python -m unittest discover -s test -p 'test_*.py' -v

覆盖：
  · 死表：十神（10 日主 × 10 天干）、纳音 60 甲子、旬空 6 旬、十二长生；
  · 排盘：一个已知命例的四柱/十神/藏干/纳音/五行分/强弱/大运/起运/命宫胎元；
  · 边界：23 点子时、立春前后、农历输入 == 对应公历输入；
  · 大运：阳男阴女顺、阴男阳女逆；
  · 解盘材料包：旺衰、格局、喜用神、当前大运流年、核对清单；
  · 契约：bazi.py 的 JSON 接口（成功/报错）。
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xuanxue import bazi  # noqa: E402
from xuanxue.bazi import tables as T  # noqa: E402

_spec = importlib.util.spec_from_file_location('bazi_runner', ROOT / 'bazi.py')
bazi_runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bazi_runner)


class TestTables(unittest.TestCase):
    def test_ten_god_甲(self):
        expect = {'甲': '比', '乙': '劫', '丙': '食', '丁': '伤', '戊': '才',
                  '己': '财', '庚': '杀', '辛': '官', '壬': '枭', '癸': '印'}
        for g, god in expect.items():
            self.assertEqual(T.ten_god('甲', g), god, g)

    def test_ten_god_all_days(self):
        # 每个日主的十神表恰好是十个不同单字
        for day in T.GAN:
            gods = [T.ten_god(day, g) for g in T.GAN]
            self.assertEqual(sorted(gods), sorted(T.TEN_GOD_SHORT), day)
            self.assertEqual(gods[T.GAN.index(day)], '比')

    def test_nayin_60(self):
        self.assertEqual(T.nayin('甲', '子'), '海中金')
        self.assertEqual(T.nayin('乙', '丑'), '海中金')
        self.assertEqual(T.nayin('丙', '寅'), '炉中火')
        self.assertEqual(T.nayin('甲', '午'), '砂中金')
        self.assertEqual(T.nayin('壬', '寅'), '金泊金')
        self.assertEqual(T.nayin('壬', '戌'), '大海水')
        self.assertEqual(len({T.nayin(g, z) for g, z in
                              ((gz[0], gz[1]) for gz in T.JIAZI60)}), 30)

    def test_xun_kong(self):
        for gz, expect in {'甲子': ('戌', '亥'), '甲戌': ('申', '酉'), '甲申': ('午', '未'),
                           '甲午': ('辰', '巳'), '甲辰': ('寅', '卯'), '甲寅': ('子', '丑')}.items():
            self.assertEqual(T.xun_kong(gz[0], gz[1]), expect, gz)
        # 旬内每一柱空亡相同
        self.assertEqual(T.xun_kong('癸', '丑'), ('寅', '卯'))

    def test_chang_sheng(self):
        self.assertEqual(T.chang_sheng('甲', '亥'), '长生')
        self.assertEqual(T.chang_sheng('甲', '午'), '死')
        self.assertEqual(T.chang_sheng('癸', '卯'), '长生')
        self.assertEqual(T.chang_sheng('癸', '亥'), '帝旺')
        self.assertEqual(T.chang_sheng('癸', '午'), '绝')
        self.assertEqual(T.chang_sheng('庚', '巳'), '长生')


class TestChart(unittest.TestCase):
    def setUp(self):
        self.c = bazi.build(1995, 3, 23, 12, 0, 'male')

    def test_pillars(self):
        self.assertEqual([p.gan + p.zhi for p in self.c.pillars],
                         ['乙亥', '己卯', '癸丑', '戊午'])
        self.assertEqual(self.c.day_master, '癸')
        self.assertEqual(self.c.day_master_wuxing, '水')

    def test_ten_gods(self):
        self.assertEqual([p.gan_ten_god for p in self.c.pillars],
                         ['食', '杀', '日主', '官'])
        self.assertEqual([p.zhi_ten_god for p in self.c.pillars],
                         ['劫', '食', '杀', '才'])
        self.assertEqual([g for g, _wx, _god, _w in self.c.pillars[0].hidden], ['壬', '甲'])
        self.assertEqual([g for g, _wx, _god, _w in self.c.pillars[2].hidden], ['己', '癸', '辛'])

    def test_nayin_and_xunkong(self):
        self.assertEqual([p.nayin for p in self.c.pillars],
                         ['山头火', '城头土', '桑柘木', '天上火'])
        self.assertEqual(self.c.xunkong, ('寅', '卯'))
        self.assertFalse(self.c.pillars[0].xunkong)  # 亥不在空
        self.assertTrue(self.c.pillars[1].xunkong)   # 卯在空亡（寅卯）

    def test_scores_and_strength(self):
        self.assertEqual(self.c.wuxing_scores,
                         {'金': 1, '木': 24, '水': 12, '火': 5, '土': 18})
        self.assertEqual(sum(self.c.wuxing_scores.values()), 60)
        self.assertEqual(self.c.strength['support'], 13)
        self.assertEqual(self.c.strength['level'], '身弱')
        self.assertAlmostEqual(self.c.strength['ratio'], 13 / 60, places=3)
        self.assertEqual(self.c.strength['de_ling'], '失令（泄）')

    def test_pattern(self):
        self.assertEqual(self.c.pattern['name'], '食神格')
        self.assertEqual(self.c.pattern['month_main_gan'], '乙')
        self.assertTrue(any('乙' in t for t in self.c.pattern['tou_gan']))

    def test_dayun_and_qiyun(self):
        self.assertFalse(self.c.dayun['forward'])  # 乙年男 → 逆行
        self.assertEqual([x['pillar'] for x in self.c.dayun['pillars']][:4],
                         ['戊寅', '丁丑', '丙子', '乙亥'])
        self.assertEqual(self.c.dayun['qiyun']['solar'], '2000-12-03')
        self.assertEqual(self.c.dayun['pillars'][0]['start_age'], 6)
        self.assertEqual(self.c.minggong, '甲申')
        self.assertEqual(self.c.taiyuan, '庚午')

    def test_zi_hour_boundary(self):
        c22 = bazi.build(1995, 3, 23, 22, 0, 'male')
        c23 = bazi.build(1995, 3, 23, 23, 0, 'male')
        self.assertEqual(c22.pillars[3].gan + c22.pillars[3].zhi, '癸亥')
        # 23 点进子时：日柱一起换到次日（sect=1，子初换日），日主与时干不再错位
        self.assertEqual(c23.pillars[3].gan + c23.pillars[3].zhi, '甲子')
        self.assertEqual(c23.pillars[2].gan + c23.pillars[2].zhi, '甲寅')
        # BaziQA 2010-2026 stated 盘里的晚子时命例（1966-10-18 23:15）：日柱辛亥、时柱戊子
        c = bazi.build(1966, 10, 18, 23, 15, 'female')
        self.assertEqual(c.pillars[2].gan + c.pillars[2].zhi, '辛亥')
        self.assertEqual(c.pillars[3].gan + c.pillars[3].zhi, '戊子')

    def test_lunar_input_matches_solar(self):
        a = bazi.build(1995, 3, 23, 12, 0, 'male')
        b = bazi.build(1995, 2, 23, 12, 0, 'male', calendar='lunar')
        self.assertEqual([p.gan + p.zhi for p in a.pillars],
                         [p.gan + p.zhi for p in b.pillars])
        self.assertEqual(b.solar['month'], 3)
        self.assertEqual(b.solar['day'], 23)

    def test_dayun_direction_yang_male(self):
        c = bazi.build(1990, 6, 15, 12, 0, 'male')  # 庚午年，阳年男 → 顺行
        self.assertTrue(c.dayun['forward'])
        self.assertEqual(c.dayun['pillars'][0]['pillar'],
                         T.JIAZI60[(T.JIAZI_INDEX['%s%s' % (c.pillars[1].gan, c.pillars[1].zhi)] + 1) % 60])
        c2 = bazi.build(1990, 6, 15, 12, 0, 'female')  # 阳年女 → 逆行
        self.assertFalse(c2.dayun['forward'])

    def test_lichun_boundary(self):
        # 2001-02-04 立春当天：立春前属庚辰年，立春后属辛巳年
        before = bazi.build(2001, 2, 4, 0, 0, 'male')
        after = bazi.build(2001, 2, 4, 23, 0, 'male')
        self.assertEqual(before.pillars[0].gan + before.pillars[0].zhi, '庚辰')
        self.assertEqual(after.pillars[0].gan + after.pillars[0].zhi, '辛巳')


class TestAnalysis(unittest.TestCase):
    def setUp(self):
        self.c = bazi.build(1995, 3, 23, 12, 0, 'male')
        self.r = bazi.analysis.build(self.c, matter='今年换工作')

    def test_yongshen(self):
        self.assertEqual(self.r['yongshen']['favor'], ['金', '水'])
        self.assertEqual(set(self.r['yongshen']['avoid']), {'木', '火', '土'})

    def test_current(self):
        self.assertEqual(self.r['current']['dayun']['pillar'], '丙子')
        self.assertEqual(self.r['current']['liunian'], '丙午')

    def test_brief_and_checks(self):
        brief = self.r['brief']
        for s in ('旺衰', '格局', '喜用神', '大运', '今年换工作'):
            self.assertIn(s, brief)
        self.assertTrue(self.r['self_check'])
        self.assertIn('身弱', self.r['brief'])

    def test_facts(self):
        f = self.r['facts']
        self.assertEqual(f['pillars'], ['乙亥', '己卯', '癸丑', '戊午'])
        self.assertEqual(f['strength'], '身弱')
        self.assertEqual(f['current_dayun'], '丙子')

    def test_render_has_all(self):
        text = bazi.render(self.c)
        for s in ('乙 食神', '己 七杀', '癸 日主', '戊 正官', '山头火', '食神格',
                  '戊寅', '2000-12-03', '甲申', '庚午'):
            self.assertIn(s, text)


class TestKnowledge(unittest.TestCase):
    """八字知识库：十神释义、格局释义、穷通宝鉴调候（120 条）。"""

    def setUp(self):
        self.c = bazi.build(1995, 3, 23, 12, 0, 'male')
        self.r = bazi.analysis.build(self.c, matter='今年换工作')
        self.lore = ROOT / 'xuanxue' / 'bazi' / 'lore'

    def test_tiaohou_table_is_complete(self):
        data = json.loads((self.lore / 'tiaohou.json').read_text(encoding='utf-8'))
        entries = data['entries']
        self.assertEqual(len(entries), 120)
        for g in T.GAN:
            for z in T.ZHI:
                self.assertIn(g + z, entries)
        for key, entry in entries.items():
            self.assertTrue(entry.get('raw'), key)
            self.assertTrue(entry.get('uses'), key)
            for u in entry['uses']:
                for g in u.get('gans', []):
                    self.assertIn(g, T.GAN, key)

    def test_tiaohou_spot_checks(self):
        data = json.loads((self.lore / 'tiaohou.json').read_text(encoding='utf-8'))
        e = data['entries']
        self.assertEqual([u['gans'] for u in e['甲寅']['uses']], [['丙'], ['癸']])
        self.assertEqual([u['gans'] for u in e['庚寅']['uses']], [['戊'], ['丙', '甲'], ['丁', '壬']])
        # 原表的非天干笔误照录 + 校记
        self.assertIn('note', e['辛午'])
        self.assertIn('巳', e['辛午']['raw'])
        self.assertIn('note', e['辛酉'])
        self.assertEqual(e['癸丑']['uses'][1]['extra'], '夜生贵')

    def test_tiaohou_lookup_on_chart(self):
        th = bazi.analysis.tiaohou(self.c)
        self.assertEqual(th['key'], '癸卯')
        self.assertEqual(th['raw'], '1庚2_辛')
        self.assertIn('庚', th['text'])
        self.assertIn('辛', th['text'])
        self.assertEqual(self.r['facts']['tiaohou']['key'], '癸卯')

    def test_pattern_notes_cover_all_names(self):
        geju = json.loads((self.lore / 'geju.json').read_text(encoding='utf-8'))['patterns']
        names = set()
        for day in T.GAN:
            for z in T.ZHI:
                god = T.ten_god(day, T.HIDDEN_STEMS[z][0][0])
                cs = T.chang_sheng(day, z)
                if cs == '临官':
                    names.add('建禄格')
                elif cs == '帝旺':
                    names.add('阳刃格' if T.GAN_YANG[day] else '月劫格')
                else:
                    names.add(T.TEN_GOD_FULL[god] + '格')
        self.assertTrue(names <= set(geju), names - set(geju))
        pnote = bazi.analysis.pattern_note(self.c)
        self.assertEqual(self.c.pattern['name'], '食神格')
        self.assertTrue(pnote['xiang'] and pnote['xi'] and pnote['ji'])

    def test_shishen_notes(self):
        shishen = json.loads((self.lore / 'shishen.json').read_text(encoding='utf-8'))['gods']
        self.assertEqual(set(shishen), set(T.TEN_GOD_SHORT))
        for g, info in shishen.items():
            self.assertEqual(info['full'], T.TEN_GOD_FULL[g])
            self.assertTrue(info['xiang'], g)
        gods = bazi.analysis.top_gods(self.r['ten_god_counts'])
        self.assertLessEqual(len(gods), 4)
        counts = [g['count'] for g in gods]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertTrue(all(g['count'] > 0 for g in gods))

    def test_brief_has_knowledge_sections(self):
        brief = self.r['brief']
        for s in ('【五、调候（《穷通宝鉴》）】', '十神释义', '释义：月令食神', '宜忌：',
                  '丁偏财', '【十二、所问】'):
            self.assertIn(s, brief)
        self.assertIn('不可混为一条', brief)
        self.assertIn('【七、大运（十神）】', brief)
        self.assertIn('【九、流年表】', brief)
        self.assertIn('【十、六亲取用】', brief)
        self.assertIn('《子平真诠》成：', brief)
        self.assertIn('【十一、五行脏腑（取象）】', brief)
        # 流年表按出生年起 90 年：第一年和最后一年都在
        self.assertIn('1995 乙亥', brief)
        self.assertIn('2084 甲辰', brief)
        # 流年表要标出与四柱/大运的刑冲合会
        self.assertIn('六冲', brief)
        self.assertIn('大运', brief)
        checks = '\n'.join(self.r['self_check'])
        self.assertIn('调候', checks)
        self.assertIn('十神释义', checks)
        self.assertIn('流年表', checks)
        self.assertIn('六亲取用', checks)


class TestRunner(unittest.TestCase):
    def test_compute_ok(self):
        r = bazi_runner.compute({'year': 1995, 'month': 3, 'day': 23, 'hour': 12,
                                 'gender': 'male', 'matter': '测试'})
        self.assertTrue(r['success'])
        self.assertIn('八字命盘', r['text'])
        self.assertIn('【一、命盘】', r['brief'])
        self.assertIn('旺衰', r['brief'])
        self.assertTrue(r['self_check'])

    def test_compute_bad_date(self):
        r = bazi_runner.compute({'month': 3, 'day': 23})
        self.assertFalse(r['success'])

    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / 'in.json'
            out = Path(td) / 'out.json'
            inp.write_text(json.dumps({'year': 2000, 'month': 2, 'day': 4, 'hour': 10,
                                       'gender': 'female'}), encoding='utf-8')
            import subprocess
            subprocess.run([sys.executable, str(ROOT / 'bazi.py'), '--in', str(inp),
                            '--out', str(out)], check=True)
            data = json.loads(out.read_text(encoding='utf-8'))
            self.assertTrue(data['success'])
            self.assertIn('raw_text' if 'raw_text' in data else 'text', data)


if __name__ == '__main__':
    unittest.main()
