# -*- coding: utf-8 -*-
"""六爻起卦 wrapper (self-contained).

请求 JSON（--in）: {"method": "current"|"datetime"|"manual"|"dayan"|"coin", ...}
  current : {}  时间起卦，当前时刻
  datetime: {"year":2025,"month":3,"day":23,"hour":17,"minute":23}
  manual  : {"yao_list":[1,2,3,4,1,2]}  (6 个，自下而上，1=少阳 2=少阴 3=老阳 4=老阴)
  dayan   : {}  大衍筮法（十八变，系统熵源）；可选 seed（复现用）
  coin    : {}  铜钱起卦（三枚六掷）；可选 seed

结果 JSON（--out）: {"success": true, "text": "...", "method": "...", "cast": "...",
                    "brief": "解卦材料包", "facts": {...}, "self_check": [...]}
"""
import argparse
import json
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from xuanxue.liuyao import Najia  # noqa: E402
from xuanxue.liuyao import analysis  # noqa: E402
from xuanxue.liuyao.qigua import cast_coin, cast_dayan, describe, to_params  # noqa: E402
from xuanxue.liuyao.tables import YAO_OF_PARAM  # noqa: E402

SELF_CAST_NOTE = (
    '自占模式（开关已开）：这一卦是替我自己起的，不是替人占。写解读前先把三件事写清楚——'
    '①问句：一句话，必须能被将来的事实判真假；②为什么是现在问：是什么事卡住、信息缺在哪；'
    '③怎么验证：哪件可观察的事、到什么时候能看出来。三条写不全，就不该起这一卦。'
    '解完照常给结论，但结论要留出「这一卦最站不住的一步是哪一步」这一句；事后用 selfcast.mjs log 回填结果。'
)

METHOD_LABEL = {
    'dayan': '大衍筮法（《周易·系辞上传》十八变）',
    'coin': '铜钱起卦（三枚六掷，字阳背阴）',
    'current': '时间起卦（年支+农历月日+时支；邵康节法）',
    'datetime': '时间起卦（年支+农历月日+时支；邵康节法）',
    'manual': '指定卦象（manual，自下而上）',
}


def _load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def _cast_line(method, values):
    label = METHOD_LABEL.get(method, method)
    return '%s｜%s' % (label, describe(values))


def _with_guaci(text, guaci):
    if guaci:
        return text.rstrip() + '\n\n' + guaci
    return text


def compute(req, guaci_path):
    """起卦 → 排盘 → 解卦材料包。返回可直接写 JSON 的 dict。"""
    guaci_map = _load_json(guaci_path, {})
    method = req.get('method', 'current')
    title = req.get('matter') or req.get('title') or ''
    question = req.get('question') or ''
    gender = req.get('gender') or ''
    seed = req.get('seed')
    for_self = bool(req.get('for_self'))

    if method == 'manual':
        params = req.get('yao_list')
        if not isinstance(params, list) or len(params) != 6:
            return {'success': False, 'error': 'manual 需要 yao_list，长度为 6（每爻取值 1-4）'}
        try:
            params = [int(x) for x in params]
        except Exception:
            return {'success': False, 'error': 'manual 每爻必须是整数'}
        params = [4 if x == 0 else x for x in params]
        if any(x not in (1, 2, 3, 4) for x in params):
            return {'success': False, 'error': 'manual 每爻必须是 1/2/3/4（0 视为 4 老阴）'}
        najia = Najia(2).compile(params=params, title=title, gender=gender, guaci=False)
    elif method == 'dayan':
        values = cast_dayan(seed=seed)
        najia = Najia(2).compile(params=to_params(values), title=title, gender=gender, guaci=False)
    elif method == 'coin':
        values = cast_coin(seed=seed)
        najia = Najia(2).compile(params=to_params(values), title=title, gender=gender, guaci=False)
    elif method == 'datetime':
        try:
            year = int(req['year'])
            month = int(req['month'])
            day = int(req['day'])
            hour = int(req.get('hour', 0))
            minute = int(req.get('minute', 0))
        except Exception:
            return {'success': False, 'error': 'datetime 需要 year/month/day（hour/minute 可选）'}
        najia = Najia(2).compile(title=title, gender=gender,
                                 date=(year, month, day, hour, minute), guaci=False)
    elif method == 'current':
        najia = Najia(2).compile(title=title, gender=gender, guaci=False)
    else:
        return {'success': False, 'error': '未知起卦方式：%s（current / datetime / manual / dayan / coin）' % method}

    values = [YAO_OF_PARAM[int(p)] for p in najia.data['params']]
    cast_line = _cast_line(method, values)
    najia.data['cast_line'] = cast_line + '\n'
    text = _with_guaci(najia.render(), guaci_map.get(najia.data['name']))

    # 解卦材料包：能算死的全算出来，附引文与核对清单。解析失败不影响排盘本身。
    brief, facts, checks = '', None, []
    try:
        an = analysis.build(najia, guaci_map, matter=title, question=question, gender=gender)
        brief = an.get('brief', '')
        facts = an.get('facts')
        checks = an.get('self_check', [])
    except Exception as e:  # pragma: no cover - 兜底
        brief = '（解卦材料包生成失败：%r）' % (e,)

    result = {'success': True, 'text': text, 'method': method, 'matter': title, 'cast': cast_line,
              'brief': brief, 'facts': facts, 'self_check': checks}
    if for_self:
        result['for_self'] = True
        result['self_cast_note'] = SELF_CAST_NOTE
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='infile', required=True)
    ap.add_argument('--out', dest='outfile', required=True)
    ap.add_argument('--guaci', dest='guaci', default=None)
    args = ap.parse_args()

    guaci_path = args.guaci or str(HERE / 'guaci-fixed.json')

    try:
        req = json.loads(Path(args.infile).read_text(encoding='utf-8-sig'))
        result = compute(req, guaci_path)
    except Exception as e:
        result = {'success': False, 'error': repr(e), 'traceback': traceback.format_exc()}

    Path(args.outfile).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
