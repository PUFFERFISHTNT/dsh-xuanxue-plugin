# -*- coding: utf-8 -*-
"""八字排盘 wrapper (self-contained)。

请求 JSON（--in）:
  {"year":1995,"month":3,"day":23,"hour":12,"minute":0,
   "gender":"male"|"female", "calendar":"solar"|"lunar", "leap":false,
   "matter":"所问之事（可空）", "question":"具体问题（可空）", "ref_year":2026}

结果 JSON（--out）: {"success": true, "text": "命盘", "brief": "解盘材料包",
                    "facts": {...}, "self_check": [...]}
"""
import argparse
import json
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from xuanxue import bazi  # noqa: E402


def compute(req):
    try:
        year = int(req['year'])
        month = int(req['month'])
        day = int(req['day'])
        hour = int(req.get('hour', 0))
        minute = int(req.get('minute', 0))
    except Exception:
        return {'success': False, 'error': '需要 year/month/day（hour/minute 可选，0-23 / 0-59）'}

    gender = req.get('gender') or 'male'
    if gender in ('男', 'm', 'M'):
        gender = 'male'
    if gender in ('女', 'f', 'F'):
        gender = 'female'
    calendar = req.get('calendar') or 'solar'
    if calendar in ('公历', 'gregorian', 'solar'):
        calendar = 'solar'
    if calendar in ('农历', 'lunar'):
        calendar = 'lunar'

    chart = bazi.build(year, month, day, hour, minute, gender,
                       calendar=calendar, leap=bool(req.get('leap')))
    text = bazi.render(chart)
    an = bazi.analysis.build(
        chart, rendered=text,
        matter=req.get('matter') or '', question=req.get('question') or '',
        year=req.get('ref_year'))
    return {
        'success': True,
        'text': text,
        'brief': an['brief'],
        'facts': an['facts'],
        'self_check': an['self_check'],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='infile', required=True)
    ap.add_argument('--out', dest='outfile', required=True)
    args = ap.parse_args()
    try:
        req = json.loads(Path(args.infile).read_text(encoding='utf-8-sig'))
        result = compute(req)
    except Exception as e:
        result = {'success': False, 'error': repr(e), 'traceback': traceback.format_exc()}
    Path(args.outfile).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
