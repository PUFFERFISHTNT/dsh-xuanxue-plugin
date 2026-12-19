#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 tests/golden/paipan.json —— 不依赖旧版也能防回归的「指纹」。

指纹来自旧版 v0.4.0 逐盘对拍过的结果。
改动排盘后跑 .venv/bin/python -m unittest test.test_golden，指纹对不上就是改坏了。
"""
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from xuanxue.liuyao import Najia  # noqa: E402
from xuanxue.liuyao.tables import HEXAGRAM_NAME  # noqa: E402

OUT = HERE / 'tests' / 'golden' / 'paipan.json'
DAY_START = date(2026, 1, 1)


def params_of(mark, mask):
    out = []
    for i, ch in enumerate(mark):
        moving = (mask >> i) & 1
        out.append((3 if moving else 1) if ch == '1' else (4 if moving else 2))
    return out


def record(data):
    hide = data.get('hide')
    bian = data.get('bian')
    return {
        'mark': data['mark'], 'name': data['name'], 'gong': data['gong'],
        'shiy': list(data['shiy']), 'qin6': data['qin6'], 'qinx': data['qinx'],
        'god6': list(data['god6']), 'dong': data['dong'],
        'hide': None if not hide else {
            'name': hide['name'], 'mark': hide['mark'], 'qin6': hide['qin6'],
            'qinx': hide['qinx'], 'seat': sorted(hide['seat']),
        },
        'bian': None if not bian else {k: bian[k] for k in ('name', 'mark', 'qin6', 'qinx', 'gong')},
    }


def digest(boards):
    h = hashlib.sha256()
    for b in boards:
        h.update(json.dumps(record(b), ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
        h.update(b'\n')
    return h.hexdigest()


def main():
    marks = sorted(HEXAGRAM_NAME)

    grid_a = []
    when = (2026, 12, 17, 3, 0)
    for mark in marks:
        for mask in range(64):
            n = Najia(2).compile(params=params_of(mark, mask), date=when, guaci=False)
            grid_a.append(n.data)

    grid_b = []
    for k in range(60):
        d = DAY_START + timedelta(days=k)
        when = (d.year, d.month, d.day, 12, 0)
        for mark in marks:
            n = Najia(2).compile(params=params_of(mark, 0b001001), date=when, guaci=False)
            grid_b.append(n.data)

    time_sample = []
    for month in (1, 4, 7, 10):
        for day in range(1, 29, 3):
            for hour in (0, 8, 16):
                n = Najia(2).compile(date=(2026, month, day, hour, 30), guaci=False)
                time_sample.append(n.data)

    out = {
        'note': 'v0.4.0 逐盘对拍过的排盘指纹；重写后逐字段全等。',
        'grid_a': {'count': len(grid_a), 'sha256': digest(grid_a),
                   'what': '64 卦 × 64 动爻组合 @ 2026-12-17 03:00'},
        'grid_b': {'count': len(grid_b), 'sha256': digest(grid_b),
                   'what': '64 卦 × 60 日干支（固定动爻掩码 001001）'},
        'time_sample': {'count': len(time_sample), 'sha256': digest(time_sample),
                        'what': '时间起卦抽样：2026 年 1/4/7/10 月，每 3 天 × 3 时辰'},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
