# -*- coding: utf-8 -*-
"""把八字命盘渲染成文字（纯字符串拼接）。"""
from __future__ import annotations

from . import tables as T

FULL = '\u3000'
LABEL_W = 10  # 行首标签占的显示宽度
COL_W = 16    # 每柱一列的显示宽度


def _width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def _pad(s: str, width: int) -> str:
    w = _width(s)
    return s + ' ' * max(width - w, 0)


def _label(text: str) -> str:
    return _pad(text, LABEL_W)


def _col(text: str) -> str:
    return _pad(text, COL_W)


def render(chart) -> str:
    p = chart.pillars
    lines = []
    lines.append('八字命盘 · %s命' % chart.gender)
    lines.append('公历：%d年%d月%d日 %02d:%02d　农历：%s' % (
        chart.solar['year'], chart.solar['month'], chart.solar['day'],
        chart.solar['hour'], chart.solar['minute'], chart.lunar_text))
    lines.append('节气：%s %s → %s %s（月令 %s）' % (
        chart.jieqi['prev'], chart.jieqi['prev_time'],
        chart.jieqi['next'], chart.jieqi['next_time'], chart.jieqi['month_zhi']))
    lines.append('命宫：%s　胎元：%s　旬空：%s%s（日柱）' % (
        chart.minggong, chart.taiyuan, chart.xunkong[0], chart.xunkong[1]))
    lines.append('')

    lines.append(FULL * 5 + ''.join(_col('%s柱' % p[i].pos) for i in range(4)).rstrip())

    def row(label, cells):
        return FULL * 3 + _label(label) + ''.join(_col(c) for c in cells)

    lines.append(row('天干', ['%s %s' % (p[i].gan, T.TEN_GOD_FULL[p[i].gan_ten_god])
                             if p[i].gan_ten_god != '日主' else '%s 日主' % p[i].gan
                             for i in range(4)]).rstrip())
    lines.append(row('地支', [p[i].zhi for i in range(4)]).rstrip())

    depth = max(len(x.hidden) for x in p)
    for k in range(depth):
        cells = []
        for i in range(4):
            if k < len(p[i].hidden):
                g, _wx, god, _w = p[i].hidden[k]
                cells.append('%s%s' % (g, T.TEN_GOD_FULL[god]))
            else:
                cells.append('')
        lines.append(row('藏干' if k == 0 else '', cells).rstrip())

    lines.append(row('纳音', [x.nayin for x in p]).rstrip())
    lines.append(row('十二长生', [x.di_shi for x in p]).rstrip())
    lines.append('')

    scores = chart.wuxing_scores
    lines.append('【五行力量】' + ' · '.join('%s %d' % (w, scores[w]) for w in T.WUXING)
                 + '（合 %d）' % sum(scores.values()))

    st = chart.strength
    lines.append('【旺衰】%s —— 同我 %s %d + 生我 %s %d = %d，占 %.1f%%' % (
        st['level'], st['day_wuxing'], scores[st['day_wuxing']],
        st['generator_wuxing'], scores[st['generator_wuxing']],
        st['support'], st['ratio'] * 100))
    lines.append('　得令：%s（月支 %s 主气 %s）' % (
        st['de_ling'], p[1].zhi, p[1].hidden[0][0]))
    lines.append('　得地：%s' % ('、'.join(st['roots']) if st['roots'] else '四支无根'))
    lines.append('　得势：%s' % ('、'.join(st['helpers']) if st['helpers'] else '天干无比劫印枭'))

    pat = chart.pattern
    lines.append('【格局】%s（月令 %s，本气 %s 为%s）' % (
        pat['name'], pat['month_zhi'], pat['month_main_gan'], T.TEN_GOD_FULL[pat['month_main_god']]))
    if pat['tou_gan']:
        lines.append('　透干：' + '、'.join(pat['tou_gan']))
    else:
        lines.append('　透干：无（月令藏干未透）')

    lines.append('【刑冲合会】' + ('；'.join(chart.relations) if chart.relations else '无'))

    if chart.shensha:
        parts = ['%s（%s）' % (k, '、'.join(v)) for k, v in chart.shensha.items()]
        lines.append('【神煞】' + '；'.join(parts))
    else:
        lines.append('【神煞】无')

    dy = chart.dayun
    q = dy['qiyun']
    lines.append('【大运】%s · %d年%d月%d天起运（%s）' % (
        '顺行' if dy['forward'] else '逆行', q['years'], q['months'], q['days'], q['solar']))
    items = dy['pillars']
    for i in range(0, len(items), 4):
        chunk = items[i:i + 4]
        lines.append('　' + '　'.join('%d岁 %s（%d）' % (x['start_age'], x['pillar'], x['start_year'])
                                     for x in chunk))
    return '\n'.join(lines)
