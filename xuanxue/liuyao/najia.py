# -*- coding: utf-8 -*-
"""Najia：旧调用点（liuyao.py / 旧测试 / 外部脚本）认的那层壳。

真正的排盘在 board.py，历法在 calendar.py，起卦在 qigua.py。
这里只做「参数 + 时间 → data」和 render 的胶水，data 字段与 v0.4.0 一致。
"""
import json
from pathlib import Path

from . import board as _board
from .calendar import as_datetime, pillar_of
from .qigua import time_params
from .render import render as _render

PLUGIN_DIR = Path(__file__).resolve().parent.parent.parent
GUACI_PATH = PLUGIN_DIR / 'guaci-fixed.json'


def _guaci_text(name):
    """卦辞（guaci-fixed.json 里那版清洗过的）。读不到就当没有。"""
    try:
        data = json.loads(GUACI_PATH.read_text(encoding='utf-8'))
        return data.get(name)
    except Exception:
        return None


class Najia:
    """一张卦盘：compile 排盘，render 出文字。"""

    def __init__(self, verbose=None):
        self.verbose = 2 if verbose is None else max(0, min(int(verbose), 2))
        self.data = None

    def compile(self, params=None, gender=None, date=None, title=None, guaci=False, **kwargs):
        """排盘。

        params 为空走时间起卦；date 为 (年,月,日,时,分) 元组或 datetime，空则取现在。
        """
        when = as_datetime(date)
        cal = pillar_of(when)
        if params is None:
            params = time_params(cal)
        params = [int(p) for p in params]
        mark = ''.join('1' if p % 2 else '0' for p in params)

        data = _board.build(mark, params, cal['gz']['day'])
        data.update({
            'gender': gender or '',
            'title': title or '',
            'guaci': guaci,
            'solar': when,
            'lunar': {'xkong': cal['xkong'], 'gz': cal['gz']},
        })
        self.data = data
        return self

    def render(self):
        guaci = _guaci_text(self.data['name']) if self.data.get('guaci') else None
        return _render(self.data, verbose=self.verbose, guaci=guaci)
