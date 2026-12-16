"""起卦引擎（纯函数，不依赖 najia / 排盘）。

三种「从无到有」的取爻方式，统一输出自下而上的 6/7/8/9：

* ``dayan`` —— 大衍筮法（十八变），《周易·系辞上传》所载蓍草法；
* ``coin``  —— 铜钱起卦（三枚六掷），明清以来六爻纳甲最常用的起卦法；
* ``time``  —— 时间起卦（邵康节法），实现在 ``najia.py`` 的 ``compile(params=None)``。

随机源默认 ``SystemRandom``（系统熵）；传 ``random.Random(seed)`` 可复现（测试用）。

用法::

    from najia.qigua import cast_dayan, cast_coin, to_params
    vals = cast_dayan()          # [9, 7, 8, 6, 7, 8]（自下而上）
    params = to_params(vals)     # [3, 1, 2, 4, 1, 2] 给 Najia.compile(params=...)

大衍法按《系辞上传》的次序做：
    大衍之数五十，其用四十有九。分而为二以象两，挂一以象三，
    揲之以四以象四时，归奇于扐以象闰；五岁再闰，故再扐而后挂。
三变成一爻，十有八变而成卦。第一变归奇 5 或 9，第二、三变归奇 4 或 8；
三变余策 24/28/32/36，除以四得 6/7/8/9（老阴/少阳/少阴/老阳）。
"""
import random

# 6 老阴（动）、7 少阳、8 少阴、9 老阳（动）
YAO_NAMES = {6: '老阴', 7: '少阳', 8: '少阴', 9: '老阳'}
# 本仓库既有约定：1=少阳 2=少阴 3=老阳(动) 4=老阴(动)
PARAM_OF = {9: 3, 8: 2, 7: 1, 6: 4}


def _rng(seed=None):
    """正式起卦用系统熵源；只有测试/复现才传 seed。"""
    if seed is None or seed == '':
        return random.SystemRandom()
    return random.Random(int(seed))


def to_params(values):
    """6/7/8/9 → 1/2/3/4（najia 的爻参数）。"""
    return [PARAM_OF[int(v)] for v in values]


def _one_change(n, rng):
    """一变：分二、挂一、揲四、归奇。返回（剩余策数, 归奇数）。"""
    # 两堆都要拿得出手：左堆至少 2 根，右堆留出挂一和 1 根
    left = rng.randint(2, n - 3)
    right = n - left
    right -= 1                      # 挂一以象三
    a = left % 4 or 4               # 揲之以四，余数为 0 时按 4 算
    b = right % 4 or 4
    set_aside = a + b + 1           # 归奇于扐（含挂起的那一根）
    return n - set_aside, set_aside


def _cast_yao(rng):
    """一爻：三变。返回（6/7/8/9, 三变归奇数, 三变后余策）。"""
    n = 49                          # 大衍之数五十，其用四十有九
    steps = []
    for _change in range(3):
        n, set_aside = _one_change(n, rng)
        steps.append(set_aside)
    return n // 4, steps, n         # 24/28/32/36 → 6/7/8/9


def cast_dayan(seed=None, with_trace=False):
    """大衍筮法：六爻，每爻三变，共十八变。返回 6/7/8/9 的列表（自下而上）。"""
    rng = _rng(seed)
    values, trace = [], []
    for _ in range(6):
        yao, steps, remain = _cast_yao(rng)
        values.append(yao)
        trace.append({'setAside': steps, 'remain': remain, 'yao': yao})
    if with_trace:
        return values, trace
    return values


def cast_coin(seed=None, with_trace=False):
    """铜钱起卦：三枚铜钱掷六次；字为阳（3）、背为阴（2），三枚之和 6/7/8/9。"""
    rng = _rng(seed)
    values, trace = [], []
    for _ in range(6):
        coins = [rng.choice((3, 2)) for _ in range(3)]
        values.append(sum(coins))
        trace.append({'coins': coins, 'yao': sum(coins)})
    if with_trace:
        return values, trace
    return values


def describe(values):
    """一行说明：六爻自下而上、老阳少阳各几爻、哪几爻动。"""
    shown = ' '.join(str(v) for v in values)
    counts = {9: 0, 8: 0, 7: 0, 6: 0}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    moving = [i + 1 for i, v in enumerate(values) if v in (6, 9)]
    tail = f"；动爻：{'、'.join(f'{i}爻' for i in moving)}" if moving else '；六爻安静'
    return (f"六爻（自下而上）：{shown}（老阳{counts[9]} 少阳{counts[7]} "
            f"少阴{counts[8]} 老阴{counts[6]}）{tail}")


def distribution(n=20000, seed=20261204):
    """自检用：跑 n 卦，返回 6/7/8/9 的频率。

    大衍法理论值（每爻）：6 占 1/16、7 占 5/16、8 占 7/16、9 占 3/16。
    """
    rng = random.Random(seed)
    counts = {6: 0, 7: 0, 8: 0, 9: 0}
    for _ in range(n * 6):
        counts[_cast_yao(rng)[0]] += 1
    total = sum(counts.values())
    return {k: v / total for k, v in counts.items()}
