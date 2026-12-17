# -*- coding: utf-8 -*-
"""解盘材料包：把命盘里能算死的全算出来，给读盘的人一条顺序和几条硬规矩。

三条分工（同六爻那套）：
  1. 算 —— 五行分、旺衰（扶抑比例 + 得令/得地/得势）、格局、喜用神、当前大运流年，
     全从盘面推，每条给依据；
  2. 对 —— 给一张核对清单，回答里的四柱、十神、大运必须与它一致；
  3. 不越界 —— 不引入命盘之外的东西，不承诺准确率。
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from . import tables as T

LORE_DIR = Path(__file__).resolve().parent / 'lore'

# 五行「克我」的反查
_KE_BY = {v: k for k, v in T.KE.items()}

WUXING_GODS = {
    'same': '比劫', 'gen': '印枭', 'child': '食伤', 'wealth': '财', 'officer': '官杀',
}


def _load_json(name, default):
    try:
        return json.loads((LORE_DIR / name).read_text(encoding='utf-8'))
    except Exception:
        return default


def tiaohou(chart):
    """《穷通宝鉴》调候：按日主天干 + 月支取表。查不到就返回 None。"""
    book = _load_json('tiaohou.json', {})
    key = chart.day_master + chart.pillars[1].zhi
    entry = (book.get('entries') or {}).get(key)
    if not entry:
        return None
    parts = []
    for u in entry.get('uses', []):
        gans = u.get('gans') or []
        gs = '、'.join(gans) if gans else '（原表作「%s」，非天干）' % u.get('extra', '')
        if u.get('extra') and gans:
            gs += '（原表另有「%s」）' % u['extra']
        parts.append('%d %s' % (u['rank'], gs))
    return {
        'key': key,
        'raw': entry.get('raw', ''),
        'uses': entry.get('uses', []),
        'text': ' · '.join(parts),
        'note': entry.get('note', ''),
    }


def pattern_note(chart):
    """格局释义（古法通义与通行喜忌）；查不到返回 None。"""
    book = _load_json('geju.json', {})
    return (book.get('patterns') or {}).get(chart.pattern['name'])


def pattern_rule(chart):
    """《子平真诠》本条格局的 取用顺逆 / 成 / 败 / 救应；查不到返回 None。"""
    book = _load_json('ziping.json', {})
    return (book.get('pattern_rules') or {}).get(chart.pattern['name'])


def liuqin_table():
    """六亲取用表（宫位 + 十神）。"""
    return _load_json('liuqin.json', {})


def zangfu_table():
    """五行配脏腑（取象）。"""
    return _load_json('zangfu.json', {})


_POS = ('年', '月', '日', '时')


def _gan_rel(a, b):
    out = []
    if T.GAN_HE.get(a) == b:
        out.append('合')
    if T.GAN_CHONG.get(a) == b:
        out.append('冲')
    return out


def _zhi_rel(a, b):
    out = []
    if T.ZHI_LIUHE.get(a) == b:
        out.append('六合')
    if T.ZHI_CHONG.get(a) == b:
        out.append('六冲')
    if T.ZHI_HAI.get(a) == b:
        out.append('六害')
    if T.ZHI_PO.get(a) == b:
        out.append('相破')
    if T.ZHI_XING.get(a) == b or T.ZHI_XING.get(b) == a:
        out.append('相刑')
    return out


def liunian_table(chart, years=90):
    """流年表：从出生年起逐年算 干支、十神、与四柱及所在大运的刑冲合会。

    这些数全是死表能算的（六十甲子、十神、刑冲合会），不算命、不下判断。
    """
    birth = chart.solar['year']
    dm = chart.day_master
    natal_zhi = [p.zhi for p in chart.pillars]
    rows = []
    for y in range(birth, birth + years):
        gz = T.JIAZI60[(y - 4) % 60]
        gan, zhi = gz
        gan_god = T.TEN_GOD_FULL[T.ten_god(dm, gan)]
        zhi_god = T.TEN_GOD_FULL[T.ten_god(dm, T.HIDDEN_STEMS[zhi][0][0])]
        tags = []
        for i, p in enumerate(chart.pillars):
            for r in _zhi_rel(zhi, p.zhi):
                tags.append('%s%s支' % (r, _POS[i]))
            for r in _gan_rel(gan, p.gan):
                tags.append('%s%s干' % (r, _POS[i]))
        for a, b, c, wx in T.ZHI_SANHE:
            if zhi in (a, b, c):
                need = [x for x in (a, b, c) if x != zhi]
                if all(x in natal_zhi for x in need):
                    tags.append('三合%s局' % wx)
        for a, b, c, wx in T.ZHI_SANHUI:
            if zhi in (a, b, c):
                need = [x for x in (a, b, c) if x != zhi]
                if all(x in natal_zhi for x in need):
                    tags.append('三会%s方' % wx)
        dy = None
        for d in chart.dayun['pillars']:
            if d['start_year'] <= y:
                dy = d
        if dy:
            for r in _zhi_rel(zhi, dy['pillar'][1]):
                tags.append('%s大运' % r)
            for r in _gan_rel(gan, dy['pillar'][0]):
                tags.append('%s大运' % r)
        rows.append({'year': y, 'gz': gz, 'gan_god': gan_god, 'zhi_god': zhi_god,
                     'tags': tags, 'dayun': dy['pillar'] if dy else ''})
    return rows


def _dayun_gods(chart):
    """大运十二步的十神（干 / 支本气）。"""
    out = []
    for d in chart.dayun['pillars']:
        gan, zhi = d['pillar'][0], d['pillar'][1]
        gg = T.TEN_GOD_FULL[T.ten_god(chart.day_master, gan)]
        zg = T.TEN_GOD_FULL[T.ten_god(chart.day_master, T.HIDDEN_STEMS[zhi][0][0])]
        out.append('%d岁 %s %s/%s（%d–%d）' % (
            d['start_age'], d['pillar'], gg, zg, d['start_year'], d['start_year'] + 9))
    return out


def top_gods(counts, n=4):
    """十神分量前 n 位（只取分量 >0 的），附十神释义。"""
    book = _load_json('shishen.json', {})
    gods = book.get('gods') or {}
    order = sorted(T.TEN_GOD_SHORT, key=lambda g: -counts.get(g, 0))
    out = []
    for g in order:
        if counts.get(g, 0) <= 0:
            continue
        info = gods.get(g, {})
        out.append({
            'god': g,
            'full': info.get('full', T.TEN_GOD_FULL[g]),
            'count': counts[g],
            'xiang': info.get('xiang', ''),
            'note': info.get('note', ''),
            'leixiang': info.get('leixiang', []),
        })
        if len(out) >= n:
            break
    return out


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


def _brief(chart, rendered, ys, counts, cur, matter, th=None, pnote=None, gods=None, zrule=None):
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
    if pnote:
        lines.append('  释义：%s' % pnote.get('xiang', ''))
        lines.append('  宜忌：%s %s' % (pnote.get('xi', ''), pnote.get('ji', '')))
    if zrule:
        lines.append('  《子平真诠》取用：%s' % zrule.get('yong', ''))
        lines.append('  《子平真诠》成：%s' % zrule.get('cheng', ''))
        lines.append('  《子平真诠》败：%s' % zrule.get('bai', ''))
        lines.append('  《子平真诠》救应：%s' % zrule.get('jiuying', ''))
    lines.append('')

    lines.append('【四、喜用神（%s）】' % ys['method'])
    lines.append('  喜：%s' % ys['favor_text'])
    lines.append('  忌：%s' % ys['avoid_text'])
    lines.append('  依据：%s' % ys['basis'])
    lines.append('')

    lines.append('【五、调候（《穷通宝鉴》）】')
    if th:
        lines.append('  日主 %s 生 %s 月 → %s（原表 %s）' % (
            chart.day_master, chart.pillars[1].zhi, th['text'], th['raw']))
        if th.get('note'):
            lines.append('  校记：%s' % th['note'])
    else:
        lines.append('  （调候表里没有这一条）')
    lines.append('  注：调候按日主 + 月令的寒暖燥湿取用，不看旺衰；与「喜用神（扶抑）」是并列的两套口径，不可混为一条。')
    lines.append('')

    lines.append('【六、十神分量】（天干 5、藏干按权重；日主不计）')
    lines.append('  ' + ' · '.join('%s%d' % (T.TEN_GOD_FULL[g], counts[g])
                                   for g in T.TEN_GOD_SHORT))
    if gods:
        lines.append('  十神释义（分量前%d）：' % len(gods))
        for g in gods:
            lx = ('　取象：%s' % '、'.join(g['leixiang'])) if g.get('leixiang') else ''
            lines.append('  · %s %d：%s %s%s' % (g['full'], g['count'], g['xiang'], g['note'], lx))
    lines.append('')

    lines.append('【七、大运（十神）】')
    lines.append('  ' + ' · '.join(_dayun_gods(chart)))
    lines.append('')

    lines.append('【八、当前】')
    if cur['dayun']:
        lines.append('  %d年：大运 %s（%d–%d岁，%d–%d）' % (
            cur['year'], cur['dayun']['pillar'], cur['dayun']['start_age'],
            cur['dayun']['start_age'] + 9, cur['dayun']['start_year'],
            cur['dayun']['start_year'] + 9))
    lines.append('  流年 %d：%s（%s）' % (cur['year'], cur['liunian'], T.TEN_GOD_FULL[cur['liunian_god']]))
    lines.append('')

    lines.append('【九、流年表】（出生年起 90 年：年份 干支 干十神/支十神；后列与四柱、大运的刑冲合会）')
    cur_dy = None
    for r in liunian_table(chart):
        if r['dayun'] != cur_dy:
            cur_dy = r['dayun']
            if cur_dy:
                d = next(x for x in chart.dayun['pillars'] if x['pillar'] == cur_dy)
                lines.append('  大运 %s（%d–%d岁，%d–%d）：' % (
                    cur_dy, d['start_age'], d['start_age'] + 9, d['start_year'], d['start_year'] + 9))
            else:
                lines.append('  起运前：')
        tag = (' ' + ' '.join(r['tags'])) if r['tags'] else ''
        lines.append('  %d %s %s/%s%s' % (r['year'], r['gz'], r['gan_god'], r['zhi_god'], tag))
    lines.append('')

    lq = liuqin_table()
    if lq:
        lines.append('【十、六亲取用】（宫位 + 十神，两条一起看）')
        lines.append('  男命：' + '，'.join('%s=%s' % (k, v) for k, v in (lq.get('male') or {}).items()))
        lines.append('  女命：' + '，'.join('%s=%s' % (k, v) for k, v in (lq.get('female') or {}).items()))
        lines.append('  宫位：' + '，'.join('%s=%s' % (k, v) for k, v in (lq.get('gong') or {}).items()))
        lines.append('')

    zf = zangfu_table()
    if zf:
        lines.append('【十一、五行脏腑（取象）】')
        lines.append('  ' + '；'.join('%s=%s（%s）' % (k, v.get('zang', ''), v.get('ti', ''))
                                     for k, v in (zf.get('wuxing') or {}).items()))
        lines.append('')

    lines.append('【十二、所问】')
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
        '调候用神出自《穷通宝鉴》日主 + 月令表，是寒暖燥湿的另一套口径；与「喜用神（扶抑）」并列引用，不得混成一条，也不得拿调候替换扶抑结论。',
        '十神释义、格局宜忌是古法通说：写喜忌要落回本盘的旺衰与格局；「十神分量」的数字照材料包抄，不得改数。',
        '应期（何年）先在材料包「流年表」里查选项年份的干支、十神与刑冲合会，再选最直接动到所问星/宫的一年；不凭心算。',
        '六亲照材料包「六亲取用」的宫位与十神两条一起看；格局成败照《子平真诠》成/败/救应三条逐条核。',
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
    th = tiaohou(chart)
    pnote = pattern_note(chart)
    zrule = pattern_rule(chart)
    gods = top_gods(counts)
    brief = _brief(chart, rendered, ys, counts, cur, matter or question, th, pnote, gods, zrule)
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
        'tiaohou': {'key': th['key'], 'raw': th['raw'], 'text': th['text']} if th else None,
        'pattern_note': pnote,
        'pattern_rule': zrule,
        'top_gods': [{'god': g['god'], 'full': g['full'], 'count': g['count']} for g in gods],
    }
    return {'brief': brief, 'self_check': self_check(chart), 'facts': facts,
            'yongshen': ys, 'current': cur, 'ten_god_counts': counts,
            'tiaohou': th}
