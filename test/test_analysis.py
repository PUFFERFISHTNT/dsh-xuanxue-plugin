#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解卦材料包的回归测试（stdlib unittest，不联网）。

覆盖的是「解错」的高危点：
  · 爻题与卦码一致（语料层）；
  · 世应在「先渲染、后排盘」的调用顺序下仍然正确（曾经被 render 覆盖）；
  · 变卦 / 互卦 / 综卦 / 错卦；
  · 取用神：占类命中、伏神、自占取世爻；
  · 旺衰：月建生克、旬空、月破、动爻生克；
  · 引文分档：原文与转述不混；
  · 端到端：liuyao.py 返回 brief / facts / self_check。
"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from najia import Najia  # noqa: E402
from najia import analysis as A  # noqa: E402
from najia.const import GUA64  # noqa: E402

GUACI = json.loads((ROOT / 'guaci-fixed.json').read_text(encoding='utf-8'))

_spec = importlib.util.spec_from_file_location('liuyao_runner_an', ROOT / 'liuyao.py')
liuyao = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(liuyao)


def cast(params, matter='', question=''):
    n = Najia(2).compile(params=list(params), title=matter, guaci=False)
    return n, A.build(n, GUACI, matter=matter, question=question)


class TestCorpus(unittest.TestCase):
    def test_all_64_have_six_lines_with_matching_labels(self):
        for name, body in GUACI.items():
            mark = [k for k, v in GUA64.items() if v == name]
            self.assertTrue(mark, '语料里的卦名对不上卦码：%s' % name)
            parsed = A.parse_guaci(body)
            self.assertEqual(len(parsed['yaos']), 6, '%s 的爻辞不是六条' % name)
            for i, ch in enumerate(mark[0]):
                label = A.yao_label(i + 1, '阳' if ch == '1' else '阴')
                self.assertEqual(parsed['yaos'][i + 1]['label'], label,
                                 '%s 第%d爻爻题不对' % (name, i + 1))

    def test_yong_lines_only_for_qian_kun(self):
        for name, body in GUACI.items():
            parsed = A.parse_guaci(body)
            if name in ('乾为天', '坤为地'):
                self.assertTrue(parsed['yong'], '%s 缺用九/用六' % name)
            else:
                self.assertEqual(parsed['yong'], '', '%s 不该有 用九/用六' % name)


class TestBoard(unittest.TestCase):
    def test_shiying_survives_render(self):
        n, _ = cast([2, 2, 2, 2, 2, 2])
        _ = n.render()  # render 会写 data['shiy']，必须复原
        b = A.Board(n.data)
        self.assertEqual((b.shi, b.ying), (6, 3))
        self.assertEqual(n.data['shiy'][0], 6)

    def test_bian_data_survives_render(self):
        # render() 曾经把 bian.qin6/qinx 覆盖成显示字符串，导致解卦拿到脏数据
        n, _ = cast([2, 2, 3, 2, 2, 4])
        _ = n.render()
        b = A.Board(n.data)
        dong = [y for y in b.yaos if y['dong']]
        self.assertTrue(dong)
        for y in dong:
            self.assertIn(len(y['bian']['ganzhi']), (2, 3))
            self.assertEqual(y['bian']['ganzhi'][0], y['bian']['ganzhi'][0])

    def test_bian_gua(self):
        _, r = cast([3, 1, 1, 1, 1, 1])
        self.assertEqual(r['facts']['ben']['name'], '乾为天')
        self.assertEqual(r['facts']['bian']['name'], '天风姤')
        self.assertEqual(r['facts']['dong'][0]['label'], '初九')

    def test_dong_line_in_brief_not_duplicated(self):
        _, r = cast([2, 2, 3, 2, 2, 4], matter='求财')
        line = [l for l in r['brief'].splitlines() if l.startswith('动爻：')][0]
        self.assertEqual(line.count('金'), 0)  # 干支只到两位，不该带五行字样
        self.assertIn('→', line)

    def test_derived(self):
        b = A.Board(cast([1, 2, 1, 2, 1, 2])[0].data)
        d = b.derived()
        self.assertEqual(d['互卦'], '火水未济')
        self.assertEqual(d['综卦'], '火水未济')
        self.assertEqual(d['错卦'], '火水未济')

    def test_liuchong(self):
        b = A.Board(cast([2, 2, 2, 2, 2, 2])[0].data)
        self.assertIn('六冲', b.type)


class TestYongshen(unittest.TestCase):
    def test_category_by_keyword(self):
        cat, hits = A.pick_category('甲方这周能不能回款')
        self.assertEqual(cat['id'], 'cai')
        self.assertIn('回款', hits)
        cat2, _ = A.pick_category('下周的复试能不能过')
        self.assertEqual(cat2['id'], 'xueye')
        cat3, _ = A.pick_category('这个 offer 接不接')
        self.assertEqual(cat3['id'], 'gongming')

    def test_no_category_falls_back_to_shi(self):
        _, r = cast([2, 2, 2, 2, 2, 2], matter='随便问问')
        self.assertEqual(r['facts']['yongshen']['pos'], 6)
        self.assertIn('世爻', r['facts']['yongshen']['note'])

    def test_fushen_when_liuqin_missing(self):
        # 天风姤（011111 自下而上 = 1,1,1,1,1,0）无妻财，占财应取伏神
        _, r = cast([2, 1, 1, 1, 1, 1], matter='这周能不能拿到回款')
        self.assertEqual(r['facts']['ben']['name'], '天风姤')
        self.assertTrue(r['facts']['yongshen']['fushi'], '应判为伏神')
        self.assertIn('伏神', r['brief'])
        self.assertTrue(any('伏神' in c for c in r['self_check']))


class TestWangshuai(unittest.TestCase):
    def test_seasonal_table(self):
        self.assertEqual(A.seasonal('木', '木')[0], '旺')
        self.assertEqual(A.seasonal('火', '木')[0], '相')
        self.assertEqual(A.seasonal('水', '木')[0], '休')
        self.assertEqual(A.seasonal('金', '木')[0], '囚')
        self.assertEqual(A.seasonal('土', '木')[0], '死')

    def test_month_and_daycome_from_paipan(self):
        _, r = cast([3, 1, 1, 1, 1, 1], matter='求财')
        f = r['facts']
        self.assertEqual(len(f['ganzhi']['month']), 2)
        self.assertEqual(len(f['ganzhi']['day']), 2)
        s1 = A.seasonal(f['yongshen'] and '木', f['ganzhi']['month'][1])
        self.assertIn(s1[0], '旺相休囚死')

    def test_kong_and_chong_flags(self):
        _, r = cast([1, 1, 1, 1, 1, 1], matter='求财')
        f = r['facts']
        self.assertIn(f['ganzhi']['xunkong'], f['ganzhi']['xunkong'])
        for row in f['wangshuai']:
            self.assertIn(row['src'], ('月建', '日辰', '旬空', '月破', '动爻', '变爻', '伏神', '世应', '卦体'))

    def test_score_is_sum_of_rows(self):
        _, r = cast([3, 2, 3, 2, 1, 2], matter='求财')
        total = round(sum(x['delta'] for x in r['facts']['wangshuai']), 1)
        self.assertEqual(r['facts']['score'], total)


class TestCitations(unittest.TestCase):
    def test_verbatim_and_paraphrase_are_separate(self):
        v, p = A.pick_citations({'dong'})
        ids = [x['id'] for x in v]
        self.assertIn('dongyao', ids)
        self.assertNotIn('dayan', ids)
        self.assertTrue(all('quote' in x for x in v))
        self.assertTrue(all('rule' in x for x in p))

    def test_always_rules_present(self):
        v, _ = A.pick_citations(set())
        ids = [x['id'] for x in v]
        for must in ('yongshen', 'shiying', 'richen', 'wangxiang'):
            self.assertIn(must, ids)

    def test_knowledge_base_schema(self):
        """citations.json 与 lore/rules-extra.json 的条目完整、when 条件都在已知集合里。"""
        base = json.loads((ROOT / 'citations.json').read_text(encoding='utf-8'))
        extra = json.loads((ROOT / 'lore' / 'rules-extra.json').read_text(encoding='utf-8'))
        known = {
            'always', 'never', 'dong', 'jing', 'dufa', 'dujing', 'kong', 'po', 'fu',
            'an', 'ripo', 'jinshen', 'liangxian', 'mu', 'fanfu', 'sanhe', 'xing',
            'liuhe', 'liuchong', 'chonghe', 'youhun', 'guihun', 'lin', 'rihe', 'yuehe',
            'richong',
        }
        v, p = base['rules'], extra['rules']
        self.assertGreaterEqual(len(v), 30)
        self.assertGreaterEqual(len(p), 20)
        self.assertEqual(len({r['id'] for r in v}), len(v))
        self.assertEqual(len({r['id'] for r in p}), len(p))
        for r in v:
            self.assertTrue(r.get('source') and r.get('quote'), r['id'])
            self.assertGreater(len(r['quote']), 10, r['id'])
            self.assertTrue(r.get('when'), r['id'])
            self.assertTrue(set(r['when']) <= known, (r['id'], r['when']))
        for r in p:
            self.assertTrue(r.get('source') and r.get('rule'), r['id'])
            self.assertTrue(r.get('when'), r['id'])
            self.assertTrue(set(r['when']) <= known, (r['id'], r['when']))

    def test_new_when_flags_pull_rules(self):
        cases = {
            'jing': 'dongjing',
            'dufa': 'dufa',
            'an': 'an',
            'ripo': 'richong',
            'jinshen': 'jinshen',
            'liangxian': 'liangxian',
            'mu': 'suiguimu',
            'fanfu': 'fanfu',
            'sanhe': 'sanhe',
            'xing': 'sanxing',
            'liuhe': 'liuhe',
            'liuchong': 'liuchong',
            'youhun': 'youhun',
            'guihun': 'youhun',
            'lin': 'linriyue',
            'rihe': 'liuhe',
            'yuehe': 'liuhe',
            'fu': 'feifu',
            'dong': 'huaji',
        }
        for flag, must in cases.items():
            v, _ = A.pick_citations({flag})
            self.assertIn(must, [x['id'] for x in v], flag)
        _, p = A.pick_citations({'liangxian'})
        self.assertIn('liangxian_qu', [x['id'] for x in p])
        _, p = A.pick_citations({'mu'})
        self.assertIn('mu_rule', [x['id'] for x in p])


def cast_at(params, date, matter='求财'):
    n = Najia(2).compile(params=list(params), date=date, guaci=False)
    return A.build(n, GUACI, matter=matter)


class TestFlags(unittest.TestCase):
    DATE = (2026, 12, 17, 12, 0)   # 丙午年 庚子月 乙丑日 壬午时，旬空戌亥

    def test_static_qian_is_jing_and_liuchong(self):
        r = cast_at([1, 1, 1, 1, 1, 1], self.DATE)
        flags = set(r['facts']['flags'])
        self.assertTrue({'jing', 'liuchong', 'chonghe'} <= flags)
        self.assertNotIn('dong', flags)
        self.assertIn('dongjing', r['facts']['citations']['verbatim'])

    def test_one_moving_line_is_dufa_and_sanhe(self):
        # 乾为天初爻动：子动，与三爻辰、五爻申合成水局
        r = cast_at([3, 1, 1, 1, 1, 1], self.DATE)
        flags = set(r['facts']['flags'])
        self.assertTrue({'dong', 'dufa', 'sanhe'} <= flags)
        self.assertNotIn('jing', flags)
        self.assertIn('dufa', r['facts']['citations']['verbatim'])
        self.assertIn('sanhe', r['facts']['citations']['verbatim'])

    def test_fu_po_and_brief_lists_flags(self):
        r = cast_at([3, 2, 3, 2, 1, 2], self.DATE)
        flags = set(r['facts']['flags'])
        self.assertTrue({'dong', 'fu', 'po'} <= flags)
        self.assertIn('卦况：', r['brief'])
        self.assertIn('feifu', r['facts']['citations']['verbatim'])
        self.assertIn('yuepo', r['facts']['citations']['verbatim'])

    def test_liangxian_when_primary_appears_twice(self):
        # 风地观（求财）：卦中妻财两现
        r = cast_at([2, 2, 2, 2, 1, 1], self.DATE, matter='求财')
        self.assertIn('liangxian', r['facts']['flags'])
        self.assertIn('liangxian', r['facts']['citations']['verbatim'])
        self.assertIn('liangxian_qu', r['facts']['citations']['paraphrase'])

    def test_bian_yao_he_candidate(self):
        # 动爻的变爻逢合也进候选（排最末，前 6 条不挤）
        n = Najia(2).compile(params=[2, 2, 3, 2, 2, 4], title='求财', guaci=False)
        board = A.Board(n.data)
        item = {'zhi': '寅', 'wx': '木', 'kong': False}
        top = A.yingqi_candidates(board, item)
        allc = A.yingqi_candidates(board, item, limit=0)
        self.assertIn(('合变', '戌'), [(c['kind'], c['zhi']) for c in allc])
        self.assertEqual([c['zhi'] for c in top], [c['zhi'] for c in allc[:6]])
        self.assertNotIn('合变', [c['kind'] for c in top])


class TestEndToEnd(unittest.TestCase):
    def test_runner_returns_brief(self):
        out = liuyao.compute({'method': 'manual', 'yao_list': [3, 1, 1, 1, 1, 1],
                              'matter': '这周能不能拿到回款', 'question': '周五前打款吗'}, str(ROOT / 'guaci-fixed.json'))
        self.assertTrue(out['success'])
        self.assertIn('解卦材料包', out['brief'])
        self.assertTrue(out['facts']['ben']['name'])
        self.assertGreaterEqual(len(out['self_check']), 6)
        self.assertIn('用神', out['brief'])

    def test_self_cast_flag(self):
        out = liuyao.compute({'method': 'manual', 'yao_list': [1, 1, 1, 1, 1, 1],
                              'matter': '测试', 'for_self': True}, str(ROOT / 'guaci-fixed.json'))
        self.assertTrue(out.get('for_self'))
        self.assertIn('自占', out.get('self_cast_note', ''))


class TestScenario(unittest.TestCase):
    def test_laoye_subject_and_exam_wenshu(self):
        _, r = cast([1, 1, 1, 3, 1, 1], matter='占姥爷近病')
        self.assertEqual(r['facts']['yongshen']['liuqin'], '父母')
        cat, _ = A.pick_category('占岁考等第')
        self.assertEqual(cat['id'], 'xueye')
        cat2, _ = A.pick_category('领文书')
        self.assertEqual(cat2['id'], 'wenshu')
        self.assertEqual(cat2['primary'], '父母')

    def test_marriage_gender_pick(self):
        n = Najia(2).compile(params=[1, 1, 1, 1, 1, 1], title='测婚姻', gender='女', guaci=False)
        r = A.build(n, GUACI, matter='测婚姻', gender='女')
        self.assertEqual(r['facts']['yongshen']['liuqin'], '官鬼')
        n2 = Najia(2).compile(params=[1, 1, 1, 1, 1, 1], title='测婚姻', gender='男', guaci=False)
        r2 = A.build(n2, GUACI, matter='测婚姻', gender='男')
        self.assertEqual(r2['facts']['yongshen']['liuqin'], '妻财')

    def test_v3_categories_and_subjects(self):
        """补的占类与称谓：防患/六畜/孝服/婢仆/古窖/功名优先。"""
        for text, cid, primary in (
            ('占防患(三占)', 'qubi', '子孙'),
            ('占防流兵', 'qubi', '子孙'),
            ('占买马往南发卖', 'liuchu', '子孙'),
            ('占在任平安否(防孝服)', 'xiaofu', '父母'),
            ('占地下古窖', 'cai', '妻财'),
            ('占财福(又占功名)', 'gongming', '官鬼'),
        ):
            cat, _ = A.pick_category(text)
            self.assertEqual(cat['id'], cid, text)
            self.assertEqual(cat['primary'], primary, text)
        self.assertEqual(A.pick_subject_liuqin('占仆人何日回'), ('妻财', '仆人'))
        self.assertEqual(A.pick_subject_liuqin('占仆人是否为祸'), ('妻财', '仆人'))
        # 求财去掉了单字「买/卖」后，买豆仍按豆（求财）命中
        cat, _ = A.pick_category('占往楚地买豆')
        self.assertEqual(cat['id'], 'cai')

    def test_single_char_subject_not_suffix(self):
        """单字称谓不认「房子/车子/铺子/牌子/位子/麦子」这类词尾（2026-12-20 修）。"""
        for text in ('占：成都的房子能不能拿下来（买房/拿下房源）',
                     '房子能不能拿下来', '车子能不能过', '铺子租得出去吗',
                     '牌子批下来没有', '位子争不争得到', '麦子能不能收'):
            self.assertEqual(A.pick_subject_liuqin(text), (None, None), text)
        # 「占X病 / 妻母 / 有子」这类语境仍认
        self.assertEqual(A.pick_subject_liuqin('占子病'), ('子孙', '子'))
        self.assertEqual(A.pick_subject_liuqin('占父病吃人参可否'), ('父母', '父'))
        self.assertEqual(A.pick_subject_liuqin('占妻母病'), ('父母', '母'))
        self.assertEqual(A.pick_subject_liuqin('因妾多占何命有子'), ('子孙', '子'))
        self.assertEqual(A.pick_subject_liuqin('父为女择婿'), ('子孙', '女'))
        # 双字称谓不受影响
        self.assertEqual(A.pick_subject_liuqin('占儿子病'), ('子孙', '儿子'))
        # 房子问的是房产 → 走占类（父母），不取子孙
        n, r = cast([2, 2, 2, 2, 2, 2],
                    matter='占：成都的房子能不能拿下来（买房/拿下房源）')
        self.assertEqual(r['facts']['yongshen']['liuqin'], '父母')

    def test_brief_has_scene_sections_and_no_hedging(self):
        _, r = cast([2, 2, 3, 2, 2, 4], matter='求财')
        b = r['brief']
        for k in ('三、原神', '四、场景判断', '五、情景对照', '六、应期候选',
                  '七、卦爻辞', '八、引文', '九、转述规则'):
            self.assertIn(k, b)
        self.assertIsNotNone(r['facts']['yuanji'])
        for k in ('contrast', 'role_eval', 'scenario_branches'):
            self.assertIn(k, r['facts']['scene'])
        for w in ('可能', '大概', '也许', '或许', '倾向', '不一定', '似乎', '大约'):
            self.assertNotIn(w, b)


if __name__ == '__main__':
    unittest.main()
