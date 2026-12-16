# -*- coding: utf-8 -*-
"""排盘：卦码 + 动爻 + 日干支 → 一张完整的六爻卦盘。

这里只做「能算死」的事，不算吉凶：

  · 八宫、世应 —— 按八宫卦序生成，64 卦一张表，不靠寻世诀绕口令；
  · 纳甲 —— 京房纳甲，内卦、外卦各配一个天干三个地支；
  · 六亲 —— 以本宫五行为「我」，对每爻地支五行取；
  · 六神 —— 按日干起，自初爻向上排；
  · 伏神 —— 六亲缺哪一位，到本宫首卦里找它伏在第几爻；
  · 变卦 —— 动爻阳变阴、阴变阳，六亲仍以本宫五行为准。

卦码 mark 是 6 位字符串，第 0 位是初爻，1 为阳爻、0 为阴爻。
"""
from .tables import (
    BITS_TRIGRAM,
    HEXAGRAM_NAME,
    LIUHE_NAMES,
    LIUQIN,
    NAJIA,
    PALACE_WUXING,
    SHEN6,
    SHEN6_START,
    TRIGRAM_BITS,
    TRIGRAMS,
    WUXING,
    ZHI_WUXING,
)

# 六冲卦除八纯卦外，还有天雷无妄、雷天大壮：内外卦一个乾一个震
_CHONG_PAIR = frozenset(('111', '100'))

# 八宫卦序：本宫（世六）→ 初爻变（世一）→ 二爻变（世二）→ 三爻变（世三）
# → 四爻变（世四）→ 五爻变（世五）→ 游魂（四爻复变，世四）→ 归魂（内卦还本，世三）。
_SLOTS = ('本宫', '一世', '二世', '三世', '四世', '五世', '游魂', '归魂')
_SHI_POS = (6, 1, 2, 3, 4, 5, 4, 3)


def flip_line(mark, i):
    """把第 i 爻翻面（0↔1）。"""
    return mark[:i] + ('0' if mark[i] == '1' else '1') + mark[i + 1:]


def _build_palace_table():
    table = {}
    for palace in TRIGRAMS:
        pure = TRIGRAM_BITS[palace] * 2
        chain = [pure]
        cur = pure
        for i in range(5):                 # 初爻到五爻依次变
            cur = flip_line(cur, i)
            chain.append(cur)
        youhun = flip_line(chain[5], 3)    # 五爻变卦再把四爻变回去
        guihun = TRIGRAM_BITS[palace] + youhun[3:]   # 游魂内卦还本
        chain += [youhun, guihun]
        for mark, slot, shi in zip(chain, _SLOTS, _SHI_POS):
            ying = shi + 3 if shi <= 3 else shi - 3
            table[mark] = {
                'palace': palace,
                'slot': slot,
                'shi': shi,
                'ying': ying,
            }
    return table


PALACE_TABLE = _build_palace_table()


def palace_of(mark):
    """卦码 → 卦宫名（乾兑离震巽坎艮坤）。"""
    return PALACE_TABLE[mark]['palace']


def shi_ying(mark):
    """卦码 → (世爻位, 应爻位)，爻位 1..6 自下而上。"""
    info = PALACE_TABLE[mark]
    return info['shi'], info['ying']


def shi_ying_tuple(mark):
    """旧接口的 (世, 应, index) 三元组，第三位只为兼容旧调用点。"""
    info = PALACE_TABLE[mark]
    idx = 6 if info['slot'] in ('游魂', '归魂') else info['shi']
    return info['shi'], info['ying'], idx


def hexagram_type(mark):
    """卦体：游魂 / 归魂 / 六冲 / 六合 / ''。"""
    slot = PALACE_TABLE[mark]['slot']
    if slot == '游魂':
        return '游魂'
    if slot == '归魂':
        return '归魂'
    lower, upper = mark[:3], mark[3:]
    if lower == upper:
        return '六冲'
    if lower in _CHONG_PAIR and upper in _CHONG_PAIR:
        return '六冲'
    if HEXAGRAM_NAME[mark] in LIUHE_NAMES:
        return '六合'
    return ''


def najia_lines(mark):
    """纳甲：返回六条干支（自下而上），如 ['甲子', '甲寅', ...]。"""
    lower = BITS_TRIGRAM[mark[:3]]
    upper = BITS_TRIGRAM[mark[3:]]
    gan_low, zhi_low = NAJIA[lower][0]     # 内卦用纳甲的前三爻
    gan_up, zhi_up = NAJIA[upper][1]       # 外卦用纳甲的后三爻
    return [gan_low + z for z in zhi_low] + [gan_up + z for z in zhi_up]


def liuqin_of(palace, zhi):
    """六亲：以本宫五行为我，看这一爻地支五行跟我什么关系。"""
    me = WUXING.index(PALACE_WUXING[palace])
    it = WUXING.index(ZHI_WUXING[zhi])
    return LIUQIN[(me - it) % 5]


def ganzhi_wuxing(gz):
    """'甲子' → '甲子水'（带地支五行的显示串）。"""
    return gz + ZHI_WUXING[gz[1]]


def god6_of(day_gan):
    """六神：按日干起，初爻在上位（列表第 0 位是初爻）。"""
    start = SHEN6_START[day_gan]
    return tuple(SHEN6[(start + i) % 6] for i in range(6))


def fushen(mark, palace, qin6):
    """伏神：六亲缺哪一位，就到本宫首卦里找它伏在第几爻。"""
    if len(set(qin6)) >= 5:
        return None
    pure = TRIGRAM_BITS[palace] * 2
    pure_lines = najia_lines(pure)
    pure_qin = [liuqin_of(palace, gz[1]) for gz in pure_lines]
    seat = []
    for name in LIUQIN:
        if name not in qin6:
            seat.append(pure_qin.index(name))
    return {
        'name': HEXAGRAM_NAME[pure],
        'mark': pure,
        'qin6': pure_qin,
        'qinx': [ganzhi_wuxing(gz) for gz in pure_lines],
        'seat': seat,
    }


def bian_of(params, palace):
    """变卦：动爻翻面；没有动爻就没有变卦。六亲仍以本宫五行为准。"""
    if not any(p in (3, 4) for p in params):
        return None
    mark = ''.join('1' if p in (1, 4) else '0' for p in params)
    lines = najia_lines(mark)
    return {
        'name': HEXAGRAM_NAME[mark],
        'mark': mark,
        'qin6': [liuqin_of(palace, gz[1]) for gz in lines],
        'qinx': [ganzhi_wuxing(gz) for gz in lines],
        'gong': palace_of(mark),
    }


def build(mark, params, day_gz):
    """排一张卦盘。返回的 dict 字段与旧版 data 一一对应。"""
    info = PALACE_TABLE[mark]
    palace = info['palace']
    lines = najia_lines(mark)
    qin6 = [liuqin_of(palace, gz[1]) for gz in lines]
    return {
        'params': list(params),
        'mark': mark,
        'name': HEXAGRAM_NAME[mark],
        'gong': palace,
        'shiy': shi_ying_tuple(mark),
        'qin6': qin6,
        'qinx': [ganzhi_wuxing(gz) for gz in lines],
        'god6': god6_of(day_gz[0]),
        'dong': [i for i, p in enumerate(params) if p in (3, 4)],
        'hide': fushen(mark, palace, qin6),
        'bian': bian_of(params, palace),
    }
