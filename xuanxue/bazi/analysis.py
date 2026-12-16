# -*- coding: utf-8 -*-
"""解盘材料包：把命盘里能算死的全算出来，给读盘的人一条顺序和几条硬规矩。

三条分工（同六爻那套）：
  1. 算 —— 五行分、旺衰（扶抑比例 + 得令/得地/得势）、格局、喜用神、当前大运流年，
     全从盘面推，每条给依据；
  2. 对 —— 给一张核对清单，回答里的四柱、十神、大运必须与它一致；
  3. 不越界 —— 不引入命盘之外的东西，不承诺准确率。
"""
from __future__ import annotations

from datetime import date

from . import tables as T

# 五行「克我」的反查
_KE_BY = {v: k for k, v in T.KE.items()}

WUXING_GODS = {
    'same': '比劫', 'gen': '印枭', 'child': '食伤', 'wealth': '财', 'officer': '官杀',
}


def _wuxing_role(day_wx, other_wx):
    if other_wx == day_wx:
        return 'same'
    if T.SHENG[other_wx] == day_wx:
        return 'gen'
    if T.SHENG[day_wx] == other_wx:
        return 'child'
    if T.KE[day_wx] == other_wx:
        return 'wealth'
    if T.KE[other_wx] == day_wx:
        return 'officer'
    raise ValueError(other_wx)


def _yongshen(chart):
    st = chart.strength
    day_wx = st['day_wuxing']
    roles = {}
    for wx in T.WUXING:
        roles[wx] = _wuxing_role(day_wx, wx)

    def label(wx):
        return '%s（%s）' % (wx, WUXING_GODS[roles[wx]])

    if st['level'] == '身弱':
        favor = [wx for wx in T.WUXING if roles[wx] in ('gen', 'same')]
        avoid = [wx for wx in T.WUXING if roles[wx] in ('officer', 'wealth', 'child')]
        basis = '身弱喜生扶：印枭生我、比劫帮身'
    elif st['level'] == '身强':
        favor = [wx for wx in T.WUXING if roles[wx] in ('officer', 'child', 'wealth')]
        avoid = [wx for wx in T.WUXING if roles[wx] in ('gen', 'same')]
        basis = '身强喜克泄耗：官杀克我、食伤泄我、财耗我'
    else:
        # 中和：按格局给方向，扶抑只作参考
        month_main = chart.pattern['month_main_god']
        if month_main in ('比', '劫'):
            favor = [wx for wx in T.WUXING if roles[wx] in ('officer', 'child', 'wealth')]
            avoid = [wx for wx in T.WUXING if roles[wx] in ('gen', 'same')]
            basis = '中和但月令比劫，略喜克泄'
        else:
            favor = [wx for wx in T.WUXING if roles[wx] in ('gen', 'same')]
            avoid = [wx for wx in T.WUXING if roles[wx] in ('officer', 'wealth', 'child')]
            basis = '中和但月令非比劫，略喜生扶'

    return {
        'method': '扶抑',
        'favor': favor,
        'avoid': avoid,
        'basis': basis,
        'favor_text': '、'.join(label(w) for w in favor),
        'avoid_text': '、'.join(label(w) for w in avoid),
    }


def _ten_god_counts(chart):
    """十神权重统计（天干 5、藏干按权重；日主不算）。"""
    counts = {g: 0 for g in T.TEN_GOD_SHORT}
    for p in chart.pillars:
        if p.pos != '日':
            counts[p.gan_ten_god] += 5
        for _g, _wx, god, w in p.hidden:
            counts[god] += w
    return counts


def _current(chart, year):
    """按年份找当前大运和流年。"""
    items = chart.dayun['pillars']
    cur = None
    for x in items:
        if x['start_year'] <= year:
            cur = x
    liunian = T.JIAZI60[(year - 4) % 60]
    ln_god = T.ten_god(chart.day_master, liunian[0])
    return {'year': year, 'dayun': cur, 'liunian': liunian, 'liunian_god': ln_god}


def _brief(chart, rendered, ys, counts, cur, matter):
    lines = []
    lines.append('【一、命盘】')
    lines.append(rendered)
    lines.append('')

    st = chart.strength
    lines.append('【二、旺衰依据】')
    lines.append('  得令：%s（月支 %s，主气 %s，日主 %s%s）' % (
        st['de_ling'], chart.pillars[1].zhi, chart.pillars[1].hidden[0][0],
        chart.day_master, chart.day_master_wuxing))
    lines.append('  得地：%s' % ('、'.join(st['roots']) if st['roots'] else '四支无根'))
    lines.append('  得势：%s' % ('、'.join(st['helpers']) if st['helpers'] else '天干无比劫印枭'))
    lines.append('  扶抑比例：同我 %s %d + 生我 %s %d = %d / 总 %d = %.1f%% → %s' % (
        st['day_wuxing'], chart.wuxing_scores[st['day_wuxing']],
        st['generator_wuxing'], chart.wuxing_scores[st['generator_wuxing']],
        st['support'], st['total'], st['ratio'] * 100, st['level']))
    lines.append('')

    lines.append('【三、格局】')
    lines.append('  月令 %s，本气 %s（%s）→ %s' % (
        chart.pattern['month_zhi'], chart.pattern['month_main_gan'],
        T.TEN_GOD_FULL[chart.pattern['month_main_god']], chart.pattern['name']))
    lines.append('  透干：%s' % ('、'.join(chart.pattern['tou_gan']) or '无'))
    lines.append('')

    lines.append('【四、喜用神（%s）】' % ys['method'])
    lines.append('  喜：%s' % ys['favor_text'])
    lines.append('  忌：%s' % ys['avoid_text'])
    lines.append('  依据：%s' % ys['basis'])
    lines.append('')

    lines.append('【五、十神分量】（天干 5、藏干按权重；日主不计）')
    lines.append('  ' + ' · '.join('%s%d' % (T.TEN_GOD_FULL[g], counts[g])
                                   for g in T.TEN_GOD_SHORT))
    lines.append('')

    lines.append('【六、当前】')
    if cur['dayun']:
        lines.append('  %d年：大运 %s（%d–%d岁，%d–%d）' % (
            cur['year'], cur['dayun']['pillar'], cur['dayun']['start_age'],
            cur['dayun']['start_age'] + 9, cur['dayun']['start_year'],
            cur['dayun']['start_year'] + 9))
    lines.append('  流年 %d：%s（%s）' % (cur['year'], cur['liunian'], T.TEN_GOD_FULL[cur['liunian_god']]))
    lines.append('')

    lines.append('【七、所问】')
    lines.append('  %s' % (matter or '（未写所问之事：按命盘本身讲，不硬套具体事）'))
    return '\n'.join(lines)


def self_check(chart):
    return [
        '四柱干支、十神、藏干、纳音、旬空、大运干支与起运，一律照命盘抄，写错一个字算错。',
        '旺衰结论必须与材料包「旺衰」一致（%s，%.1f%%）；不得自造分数或另立旺衰。' % (
            chart.strength['level'], chart.strength['ratio'] * 100),
        '喜用神只能从材料包「喜用神」列出的五行里取，不得另引神煞、星座、塔罗、血型。',
        '当前大运与流年照材料包「当前」写（大运 %s），不得自己另排。' % (
            chart.dayun['pillars'][0]['pillar'] if chart.dayun['pillars'] else '—'),
        '结论要落回所问：一句判断 + 一句最大风险，不说「必然」「一定」，不承诺准确率。',
    ]


def build(chart, rendered=None, matter='', question='', year=None):
    if rendered is None:
        from .render import render
        rendered = render(chart)
    if year is None:
        year = date.today().year
    ys = _yongshen(chart)
    counts = _ten_god_counts(chart)
    cur = _current(chart, year)
    brief = _brief(chart, rendered, ys, counts, cur, matter or question)
    facts = {
        'day_master': chart.day_master,
        'day_master_wuxing': chart.day_master_wuxing,
        'pillars': [p.gan + p.zhi for p in chart.pillars],
        'wuxing_scores': chart.wuxing_scores,
        'strength': chart.strength['level'],
        'strength_ratio': chart.strength['ratio'],
        'pattern': chart.pattern['name'],
        'favor': ys['favor'],
        'avoid': ys['avoid'],
        'xunkong': list(chart.xunkong),
        'dayun': [x['pillar'] for x in chart.dayun['pillars']],
        'current_dayun': cur['dayun']['pillar'] if cur['dayun'] else '',
        'current_year': cur['year'],
        'liunian': cur['liunian'],
    }
    return {'brief': brief, 'self_check': self_check(chart), 'facts': facts,
            'yongshen': ys, 'current': cur, 'ten_god_counts': counts}
