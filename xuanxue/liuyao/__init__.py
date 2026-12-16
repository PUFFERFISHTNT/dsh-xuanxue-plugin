# -*- coding: utf-8 -*-
"""六爻纳甲：排盘、起卦、渲染、解卦材料包。

对外的入口是 ``Najia``（compile → render）和 ``analysis.build``。
"""
from .najia import Najia

__all__ = ['Najia']
