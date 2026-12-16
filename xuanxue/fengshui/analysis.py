# -*- coding: utf-8 -*-
"""风水勘验材料包：九宫实测结果 → 双体系判读底稿 + 核对清单。

三条铁律（来自 fengshui-kb）：
  1. 每条判语必须标三档可信度；
  2. 门派冲突并列，不裁定；
  3. 几何要算不要看。
"""
from __future__ import annotations

from . import tables as T


def _cell_short(grid_label: str) -> str:
    """'乾 西北' → '乾'；'中宫' → '中'。"""
    return grid_label.split()[0][0] if grid_label != '中宫' else '中'


def _judge_missing(missing_pct: float) -> str:
    if missing_pct >= T.MISSING_THRESHOLD:
        return '缺角'
    if missing_pct >= 12:
        return '内收'
    return '无'


def build(result: dict, zhai_gua: str | None = None, matter: str = '',
          overlay: str = '', ascii_txt: str = '') -> dict:
    cells = result.get('cells', [])
    lines = []

    lines.append('【一、九宫实测】（jiugong.py 按户型轮廓最小外接矩形三等分，上北下南）')
    for r in range(3):
        row = cells[r * 3:(r + 1) * 3]
        parts = []
        for c in row:
            g = c['grid']
            parts.append('%s 覆盖%4.1f%% 缺%4.1f%%' % (g, c['coverage_pct'], c['missing_pct']))
        lines.append('  ' + ' ｜ '.join(parts))
    lines.append('')

    lines.append('  缺角判定（当代通行门槛：缺失 ≥%.1f%% 判缺角，<%.1f%% 判内收；非古法）：' % (
        T.MISSING_THRESHOLD, T.MISSING_THRESHOLD))
    flagged = []
    for c in cells:
        g = _cell_short(c['grid'])
        verdict = _judge_missing(c['missing_pct'])
        if verdict != '无':
            flagged.append((g, verdict, c['missing_pct']))
            extra = ''
            if c.get('missing_m2') is not None:
                extra = '，缺 %.2f㎡' % c['missing_m2']
                notches = c.get('notches') or []
                if notches:
                    extra += '（最大缺口 %s）' % '；'.join(
                        '%.2f×%.2fm %.2f㎡' % (n['size_m'][0], n['size_m'][1], n['area_m2'])
                        for n in notches[:2])
            lines.append('    %s：缺 %.1f%% → %s%s' % (g, c['missing_pct'], verdict, extra))
    if not flagged:
        lines.append('    九宫缺失均低于 12%：无缺角、无明显内收。')
    lines.append('')

    diag = result.get('diagnostics', {})
    lines.append('  太极点：外接矩形中心（%s），落 %s' % (
        result.get('taiji_center_px'), result.get('taiji_center_in_cell', '—')))
    if diag.get('implied_width_m'):
        lines.append('  尺度：外接矩形约 %.2f×%.2f m，轮廓面积 %.2f ㎡' % (
            diag.get('implied_width_m', 0), diag.get('implied_depth_m', 0),
            diag.get('footprint_area_m2', 0)))
    if diag.get('vert_chain_dev_pct') is not None:
        lines.append('  交叉验证：垂直尺寸链偏差 %.2f%%' % diag['vert_chain_dev_pct'])
    if diag.get('area_sum_check'):
        lines.append('  交叉验证：面积和偏差 %.2f%%' % diag['area_sum_check']['dev_pct'])
    if overlay:
        lines.append('  标注图 overlay：%s' % overlay)
    lines.append('')

    # 八宅 / 奇门
    if zhai_gua:
        table = T.bazhai(zhai_gua)
        lines.append('【二、八宅游年】（宅卦 %s，按大游年歌自宅卦起顺时针排）' % zhai_gua)
        for g in ('乾', '坎', '艮', '震', '巽', '离', '坤', '兑'):
            star = table[g]
            lines.append('  %s %s：%s（%s）' % (g, T.GUA_DIRECTION[g], star, T.STAR_LEVEL[star]))
        lines.append('  四吉：' + '、'.join('%s(%s)' % (g, T.GUA_DIRECTION[g])
                                           for g in table if T.STAR_LEVEL[table[g]] in ('大吉', '次吉', '平吉')))
        lines.append('  四凶：' + '、'.join('%s(%s)' % (g, T.GUA_DIRECTION[g])
                                           for g in table if T.STAR_LEVEL[table[g]] in ('凶', '大凶')))
    else:
        lines.append('【二、八宅游年】未给坐向 → 不出宅卦（坐向须现场罗盘实测，不得凭图假定）。')
    lines.append('')

    lines.append('【三、奇门八门本宫】（《御定奇門寶鑑·釋門》，固定本宫；中五不配门）')
    for g in ('乾', '坎', '艮', '震', '巽', '离', '坤', '兑'):
        door, note = T.BAMEN[g]
        lines.append('  %s %s：%s（%s）' % (g, T.GUA_DIRECTION[g], door, note))
    lines.append('')

    lines.append('【四、可信度三档（每条判语都要标）】')
    lines.append('  【古籍原文可考】/【术数流派通行说法】/【网络泛说·无出处】；查不到出处的不作判据。')
    lines.append('  冲突并列不裁定：如东北艮宫，奇门生门（吉） vs 八宅五鬼（大凶）。')
    lines.append('  缺角 ≥33.3% 的门槛是当代通行说法，不是古法。')
    lines.append('')

    lines.append('【五、所问】')
    lines.append('  %s' % (matter or '（未写所问：按九宫实测 + 双体系出勘验底稿）'))
    return {'brief': '\n'.join(lines), 'self_check': _self_check(zhai_gua),
            'facts': _facts(cells, zhai_gua, result), 'ascii': ascii_txt}


def _self_check(zhai_gua):
    return [
        '每条判语必须标三档之一（【古籍原文可考】/【术数流派通行说法】/【网络泛说·无出处】）；无出处的只写「有此一说」，不作判据。',
        '九宫覆盖率、缺口尺寸一律照材料包，不得目测估算。',
        '门派冲突并列不裁定（例：艮宫 奇门生门吉 / 八宅五鬼凶）。',
        ('宅卦按坐向：%s；坐向未现场罗盘实测前须写明「待核」。' % zhai_gua) if zhai_gua
        else '未给坐向：不得假定宅卦，八宅游年不出，写「坐向待现场罗盘实测」。',
        '末尾列四条待现场复核项：实际坐向、卫生间与卧室门向、灶口朝向、组团大门位置。',
        '不承诺准确率；不构成对健康、财富、命运的预测。',
    ]


def _facts(cells, zhai_gua, result):
    return {
        'zhai_gua': zhai_gua or '',
        'cells': [{'grid': c['grid'], 'coverage_pct': c['coverage_pct'],
                   'missing_pct': c['missing_pct']} for c in cells],
        'missing': [c['grid'] for c in cells if c['missing_pct'] >= T.MISSING_THRESHOLD],
        'taiji_in': result.get('taiji_center_in_cell', ''),
    }
