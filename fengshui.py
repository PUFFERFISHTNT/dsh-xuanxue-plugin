# -*- coding: utf-8 -*-
"""风水勘验 wrapper (self-contained)。

请求 JSON（--in）:
  {"image": "户型图.png", "sitting": "坐北朝南" | "坎" | "北",
   "mm_width": 15751, "mm_height": 16805, "area_sum": 226.6,
   "matter": "所问之事（可空）", "out_dir": "（可空，缺省临时目录）"}

结果 JSON（--out）: {"success": true, "text": "九宫实测表", "brief": "勘验材料包",
                    "self_check": [...], "facts": {...}, "overlay": "..."}
"""
import argparse
import json
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from xuanxue.fengshui import analysis, tables  # noqa: E402

JIUGONG = HERE / 'xuanxue' / 'fengshui' / 'jiugong.py'


def _render_text(result, image, out_dir):
    cells = result.get('cells', [])
    lines = ['风水勘验 · 九宫实测（上北下南）',
             '图：%s' % image,
             '输出：%s' % out_dir,
             '']
    lines.append('宫位　　　　覆盖　　缺　　　判定')
    for c in cells:
        verdict = analysis._judge_missing(c['missing_pct'])
        lines.append('%-10s %6.1f%% %6.1f%%　%s' % (c['grid'], c['coverage_pct'],
                                                    c['missing_pct'], verdict))
    lines.append('')
    lines.append('太极点：外接矩形中心，落 %s' % result.get('taiji_center_in_cell', '—'))
    lines.append('门槛：缺失 ≥%.1f%% 判缺角（当代通行说法，非古法）' % tables.MISSING_THRESHOLD)
    lines.append('标注图：%s' % (Path(out_dir) / 'overlay.png'))
    return '\n'.join(lines)


def compute(req):
    image = req.get('image')
    if not image:
        return {'success': False, 'error': '需要 image（户型图 / 落位图路径）'}
    p = Path(image).expanduser()
    if not p.exists():
        return {'success': False, 'error': '图片不存在：%s' % image}

    out_dir = req.get('out_dir') or tempfile.mkdtemp(prefix='fengshui-')
    cmd = [sys.executable, str(JIUGONG), str(p), '--out', str(out_dir)]
    for k, flag in (('mm_width', '--mm-width'), ('mm_height', '--mm-height'),
                    ('area_sum', '--area-sum')):
        if req.get(k) not in (None, ''):
            cmd += [flag, str(req[k])]
    if req.get('dark') is not None:
        cmd += ['--dark', str(req['dark'])]
    if req.get('sat') is not None:
        cmd += ['--sat', str(req['sat'])]

    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return {'success': False,
                'error': 'jiugong 失败：%s' % ((r.stderr or r.stdout or '').strip()[:400])}

    result = json.loads((Path(out_dir) / 'jiugong.json').read_text(encoding='utf-8'))
    ascii_txt = ''
    ascii_path = Path(out_dir) / 'cells_ascii.txt'
    if ascii_path.exists():
        ascii_txt = ascii_path.read_text(encoding='utf-8')

    zhai_gua = tables.gua_of_sitting(req.get('sitting') or req.get('facing') or '')
    an = analysis.build(result, zhai_gua=zhai_gua, matter=req.get('matter') or '',
                        overlay=str(Path(out_dir) / 'overlay.png'), ascii_txt=ascii_txt)
    return {
        'success': True,
        'text': _render_text(result, str(p), out_dir),
        'brief': an['brief'],
        'self_check': an['self_check'],
        'facts': an['facts'],
        'overlay': str(Path(out_dir) / 'overlay.png'),
        'ascii_file': str(ascii_path),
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
