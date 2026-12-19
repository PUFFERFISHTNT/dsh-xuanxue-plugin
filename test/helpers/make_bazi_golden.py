#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 tests/golden/bazi.json —— 八字排盘的防回归指纹。

指纹来自旧引擎（mingli vendor/bazi.py）逐盘对拍过的结果。
改排盘后跑 test/test_bazi_golden.py，对不上就是改坏了。
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from xuanxue import bazi  # noqa: E402

OUT = HERE / 'tests' / 'golden' / 'bazi.json'

SAMPLES = [
    (1995, 3, 23, 12, 0, 'male'),
    (1995, 3, 23, 0, 0, 'female'),
    (2000, 2, 4, 10, 30, 'male'),
    (2001, 2, 4, 6, 0, 'female'),
    (1984, 2, 4, 23, 0, 'male'),
    (2023, 3, 22, 15, 0, 'female'),
    (2020, 5, 23, 8, 0, 'male'),
    (1976, 8, 8, 16, 0, 'female'),
    (2024, 2, 10, 12, 0, 'male'),
    (1988, 11, 2, 7, 0, 'female'),
    (1950, 1, 1, 0, 0, 'male'),
    (2025, 12, 31, 22, 0, 'female'),
]


def record(y, m, d, h, mi, gender):
    c = bazi.build(y, m, d, h, mi, gender)
    return {
        'pillars': [p.gan + p.zhi for p in c.pillars],
        'gan_shens': [p.gan_ten_god for p in c.pillars],
        'zhi_shens': [p.zhi_ten_god for p in c.pillars],
        'hidden': [[g for g, _wx, _god, _w in p.hidden] for p in c.pillars],
        'nayin': [p.nayin for p in c.pillars],
        'di_shi': [p.di_shi for p in c.pillars],
        'xunkong': list(c.xunkong),
        'scores': c.wuxing_scores,
        'strength': c.strength['level'],
        'ratio': c.strength['ratio'],
        'pattern': c.pattern['name'],
        'dayun': [x['pillar'] for x in c.dayun['pillars']],
        'qiyun': c.dayun['qiyun']['solar'],
        'minggong': c.minggong,
        'taiyuan': c.taiyuan,
        'render': bazi.render(c),
    }


def digest(records):
    blob = json.dumps(records, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()


def main():
    records = [record(*s) for s in SAMPLES]
    payload = {
        'note': 'xuanxue.bazi 排盘指纹；由 test/helpers/make_bazi_golden.py 生成',
        'count': len(records),
        'samples': [list(s) for s in SAMPLES],
        'sha256': digest(records),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('wrote', OUT, payload['sha256'][:16], payload['count'])


if __name__ == '__main__':
    main()
