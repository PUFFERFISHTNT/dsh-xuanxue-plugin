# -*- coding: utf-8 -*-
"""兼容层：旧调用点还写着 `from najia import Najia`。

实现在 xuanxue.liuyao（board / calendar / qigua / render），这里只是转出口。
"""
from xuanxue.liuyao.najia import Najia

__all__ = ['Najia']
