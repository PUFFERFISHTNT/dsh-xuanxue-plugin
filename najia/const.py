# -*- coding: utf-8 -*-
"""兼容层：旧代码里那几个表名（GUA64 / GUAS / XING5 ...）。"""
from xuanxue.liuyao.tables import (  # noqa: F401
    GAN as GANS,
    HEXAGRAM_NAME as GUA64,
    LIUQIN as QING6,
    LIUHE_NAMES as LIUHE,
    PALACE_WUXING,
    SHEN6,
    TRIGRAMS as GUAS,
    TRIGRAM_BITS,
    WUXING as XING5,
    XUNKONG as KONG,
    ZHI as ZHIS,
    ZHI_WUXING,
)

ZHI5 = tuple(XING5.index(ZHI_WUXING[z]) for z in ZHIS)
GUA5 = tuple(XING5.index(PALACE_WUXING[g]) for g in GUAS)
YAOS = tuple(TRIGRAM_BITS[g] for g in GUAS)
