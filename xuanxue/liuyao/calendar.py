# -*- coding: utf-8 -*-
"""历法：公历 → 四柱干支、旬空、农历月日。

干支历取自 lunar_python（寿星天文历的 Python 版），和旧版同一个源，
所以逐日对拍应当一致。农历月日也取它：闰月 getMonth() 是负数，
这里取绝对值——旧版 lunarcalendar 的 month 也是同一个数。
"""
from datetime import datetime
from functools import lru_cache

from lunar_python import Solar

from .tables import GAN, XUNKONG, ZHI


def xunkong_of(day_gz):
    """由日干支推旬空。

    甲子旬空戌亥、甲戌旬空申酉…… 先找回本旬的旬首（天干为甲那一柱），
    看它的地支落在哪一旬。
    """
    gan_idx = GAN.index(day_gz[0])
    zhi_idx = ZHI.index(day_gz[1])
    head_zhi = (zhi_idx - gan_idx) % 12          # 旬首的地支
    return XUNKONG[((head_zhi - 2) % 12) // 2]


@lru_cache(maxsize=512)
def _pillar_cached(year, month, day, hour):
    """按「到时辰」缓存：lunar_python 一次要 ~15ms，同一时辰连着起卦不该重复算。"""
    lunar = Solar.fromYmdHms(year, month, day, hour, 0, 0).getLunar()
    bazi = lunar.getBaZi()
    return (
        bazi[0], bazi[1], bazi[2], bazi[3],
        lunar.getDayXunKong(),
        abs(lunar.getMonth()),
        lunar.getDay(),
    )


def pillar_of(when):
    """公历时刻 → 四柱干支 + 旬空 + 农历月日。

    时间起卦只要到「时」，分秒不参与，所以这里和旧版一样把分秒归零。
    """
    year_gz, month_gz, day_gz, hour_gz, xkong, lunar_month, lunar_day = _pillar_cached(
        when.year, when.month, when.day, when.hour)
    return {
        'gz': {
            'year': year_gz,
            'month': month_gz,
            'day': day_gz,
            'hour': hour_gz,
        },
        'xkong': xkong,
        'lunar_month': lunar_month,
        'lunar_day': lunar_day,
    }


def as_datetime(date):
    """把 (年,月,日,时,分) 元组或 datetime 统一成 datetime；None 取现在。"""
    if date is None:
        return datetime.now()
    if isinstance(date, datetime):
        return date
    parts = list(date) + [0] * (5 - len(date))
    return datetime(int(parts[0]), int(parts[1]), int(parts[2]),
                    int(parts[3]), int(parts[4]))
