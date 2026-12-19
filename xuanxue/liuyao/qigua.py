# -*- coding: utf-8 -*-
"""起卦：三种「从无到有」的取爻法。

· 大衍筮法 —— 《周易·系辞上传》的蓍草法：大衍之数五十，其用四十有九；
  分二、挂一、揲四、归奇，三变成一爻，十有八变而成卦。
  第一变归奇 5 或 9，第二、三变归奇 4 或 8；余策 24/28/32/36 → 6/7/8/9。
· 铜钱起卦 —— 三枚铜钱掷六次，字为阳（3）、背为阴（2），三枚之和即 6/7/8/9。
· 时间起卦 —— 邵康节法：年支数 + 农历月 + 农历日 取上卦，再加时支数取下卦与动爻。

结果统一成 6/7/8/9（老阴 / 少阳 / 少阴 / 老阳），自下而上。
正式起卦用系统随机（SystemRandom）；只有测试和复现才传 seed。
"""
import random

from .tables import TRIGRAM_BITS, TRIGRAMS, ZHI

# 先天卦数：乾一 兑二 离三 震四 巽五 坎六 艮七 坤八 → 三位卦码
NUM_TRIGRAM = {i + 1: TRIGRAM_BITS[name] for i, name in enumerate(TRIGRAMS)}

YAO_NAMES = {6: '老阴', 7: '少阳', 8: '少阴', 9: '老阳'}
PARAM_OF = {9: 3, 8: 2, 7: 1, 6: 4}   # 6/7/8/9 → 1=少阳 2=少阴 3=老阳 4=老阴


def _rng(seed=None):
    """正式起卦用系统随机；只有测试 / 复现才传 seed。"""
    if seed is None or seed == '':
        return random.SystemRandom()
    return random.Random(int(seed))


def to_params(values):
    """6/7/8/9 → 1/2/3/4（排盘用的爻参数）。"""
    return [PARAM_OF[int(v)] for v in values]


def _one_change(n, rng):
    """一变：分二、挂一、揲四、归奇。返回（剩余策数, 归奇数）。"""
    left = rng.randint(2, n - 3)     # 左堆至少两根，右堆要留出挂一和一根
    right = n - left - 1             # 挂一以象三
    a = left % 4 or 4                # 揲之以四，余 0 按 4 算
    b = right % 4 or 4
    set_aside = a + b + 1
    return n - set_aside, set_aside


def _one_yao(rng):
    """一爻：三变。返回（6/7/8/9, 三次归奇数, 三变后余策）。"""
    n = 49
    steps = []
    for _ in range(3):
        n, set_aside = _one_change(n, rng)
        steps.append(set_aside)
    return n // 4, steps, n


def cast_dayan(seed=None, with_trace=False):
    """大衍筮法：六爻，每爻三变，共十八变。返回 6/7/8/9 的列表（自下而上）。"""
    rng = _rng(seed)
    values, trace = [], []
    for _ in range(6):
        yao, steps, remain = _one_yao(rng)
        values.append(yao)
        trace.append({'setAside': steps, 'remain': remain, 'yao': yao})
    if with_trace:
        return values, trace
    return values


def cast_coin(seed=None, with_trace=False):
    """铜钱起卦：三枚铜钱掷六次，字阳（3）背阴（2），三枚之和 6/7/8/9。"""
    rng = _rng(seed)
    values, trace = [], []
    for _ in range(6):
        coins = [rng.choice((3, 2)) for _ in range(3)]
        total = sum(coins)
        values.append(total)
        trace.append({'coins': coins, 'yao': total})
    if with_trace:
        return values, trace
    return values


def time_params(cal):
    """时间起卦（邵康节法）→ 爻参数 1/2/3/4。

    cal 是 calendar.pillar_of 的返回：要用年支、时支、农历月、农历日。
    年支数 + 农历月 + 农历日，除 8 取余为上卦；再加时支数，除 8 为下卦、
    除 6 为动爻。余 0 都按满数（8 或 6）算。
    """
    year_num = ZHI.index(cal['gz']['year'][1]) + 1
    hour_num = ZHI.index(cal['gz']['hour'][1]) + 1
    month = cal['lunar_month']
    day = cal['lunar_day']

    upper = (year_num + month + day) % 8 or 8
    lower = (year_num + month + day + hour_num) % 8 or 8
    moving = (year_num + month + day + hour_num) % 6 or 6

    bits = NUM_TRIGRAM[lower] + NUM_TRIGRAM[upper]     # 自下而上
    params = []
    for i, bit in enumerate(bits):
        is_dong = (i == moving - 1)
        if bit == '1':
            params.append(3 if is_dong else 1)
        else:
            params.append(4 if is_dong else 2)
    return params


def describe(values):
    """一行说明：六爻自下而上、老阳少阳各几爻、哪几爻动。"""
    shown = ' '.join(str(v) for v in values)
    counts = {9: 0, 8: 0, 7: 0, 6: 0}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    moving = [i + 1 for i, v in enumerate(values) if v in (6, 9)]
    tail = '；动爻：' + '、'.join('%d爻' % i for i in moving) if moving else '；六爻安静'
    return ('六爻（自下而上）：%s（老阳%d 少阳%d 少阴%d 老阴%d）%s'
            % (shown, counts[9], counts[7], counts[8], counts[6], tail))


def distribution(n=20000, seed=20261204):
    """自检用：跑 n 爻，返回 6/7/8/9 的频率。

    大衍法理论值（每爻）：6 占 1/16、7 占 5/16、8 占 7/16、9 占 3/16。
    """
    rng = random.Random(seed)
    counts = {6: 0, 7: 0, 8: 0, 9: 0}
    for _ in range(n * 6):
        counts[_one_yao(rng)[0]] += 1
    total = sum(counts.values())
    return {k: v / total for k, v in counts.items()}
