# -*- coding: utf-8 -*-
"""把一张卦盘渲染成文字（纯字符串拼接，不用模板引擎）。

版式沿用 v0.4.0 的卦盘：时间、干支旬空、得卦行、左右两栏（本卦 / 变卦），
六行自下而上，每行：六神 伏神 六亲 纳甲 爻象 世应 动爻 变卦六亲 变卦爻象。
"""
from .board import hexagram_type
from .tables import SYMBOL


def render(data, verbose=2, guaci=None):
    """data 是 board.build 的返回（外加 solar/lunar/title/gender/cast_line）。"""
    sym = SYMBOL[verbose if verbose in (0, 1, 2) else 2]
    mark = data['mark']
    params = data['params']
    bian = data.get('bian')
    hide = data.get('hide')
    solar = data['solar']
    lunar = data['lunar']

    dyao = [sym[p] if p in (3, 4) else '' for p in params]
    main_mark = [sym[int(c)] for c in mark]
    main_type = hexagram_type(mark)

    indent = '\u3000' * 2
    if hide:
        hide_qin = [
            ' %s%s ' % (hide['qin6'][i], hide['qinx'][i]) if i in hide['seat'] else '\u3000' * 6
            for i in range(6)
        ]
        indent += '\u3000' * 6
    else:
        hide_qin = ['  '] * 6
        indent += '\u3000'

    main_display = '{indent}{name} ({gong}-{type})'.format(
        indent=indent, name=data['name'], gong=data['gong'], type=main_type)

    if bian:
        bian_type = hexagram_type(bian['mark'])
        # 旧版这里取 (8, 19)[bool(rows['hide'])]，而 rows['hide'] 此时恒为真（没伏神也塞了占位），
        # 所以实际永远是 19。
        gap = 19 - len(main_display)
        bian_indent = '\u3000' * max(gap, 0)
        bian_qin = [
            '%s%s' % (bian['qin6'][i], bian['qinx'][i]) if i in data['dong']
            else '  %s%s' % (bian['qin6'][i], bian['qinx'][i])
            for i in range(6)
        ]
        bian_mark = [sym[int(c)] for c in bian['mark']]
    else:
        bian_type = ''
        bian_indent = ''
        bian_qin = [' '] * 6
        bian_mark = [' '] * 6

    shiy = []
    for i in range(6):
        if i == data['shiy'][0] - 1:
            shiy.append('世')
        elif i == data['shiy'][1] - 1:
            shiy.append('应')
        else:
            shiy.append('  ')

    head = '{gender}测：{title}'.format(gender=data.get('gender', ''), title=data.get('title', ''))
    when = '公历：{y}年 {m}月 {d}日 {h}时 {mi}分'.format(
        y=solar.year, m=solar.month, d=solar.day, h=solar.hour, mi=solar.minute)
    gz = lunar['gz']
    ganzhi = '干支：{y}年 {m}月 {d}日 {h}时 （旬空：{k}）'.format(
        y=gz['year'], m=gz['month'], d=gz['day'], h=gz['hour'], k=lunar['xkong'])
    cast_line = data.get('cast_line', '') or ''
    got = '{cast}得「{name}」{zh}卦'.format(
        cast=cast_line, name=data['name'],
        zh=('之「%s」' % bian['name']) if bian else '')
    header = '{indent}{gong}宫:{name}{type}{gap}{bgong}{bname}{btype}'.format(
        indent=indent, gong=data['gong'], name=data['name'],
        type=(' (%s)' % main_type) if main_type else '',
        gap=bian_indent,
        bgong=('%s宫:' % bian['gong']) if bian else '',
        bname=bian['name'] if bian else '',
        btype=(' (%s)' % bian_type) if (bian and bian_type) else '')

    rows = []
    for i in (5, 4, 3, 2, 1, 0):
        rows.append(
            '%s%s%s%s %s %s %s %s %s' % (
                data['god6'][i], hide_qin[i], data['qin6'][i], data['qinx'][i],
                main_mark[i], shiy[i], dyao[i], bian_qin[i], bian_mark[i]))

    lines = [head, '', when, ganzhi, '', got, '', header] + rows
    return '\n'.join(lines) + '\n\n' + (guaci or '')
