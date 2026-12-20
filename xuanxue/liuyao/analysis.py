# -*- coding: utf-8 -*-
"""解卦材料包：把卦盘里能算死的东西全算出来，再按卦象去知识库取条文。

三条分工：
  1. 算 —— 取用神、旺衰合参（月建 → 日辰 → 旬空/月破 → 动爻 → 变爻 → 伏神 → 世应）、
     应期候选，全从盘面推，每条带方向和依据；
  2. 取 —— 引文按「卦里实际有没有这种情况」检索，原文与转述分两档，转述不得冒充原文；
  3. 对 —— 给一张核对清单，回答里出现的卦名、爻位、干支、用神必须与它一致。

本模块不依赖第三方库（历法和排盘已经在 board/calendar 里算完了），纯函数，可单独测试。
"""
from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

from .board import hexagram_type, shi_ying_tuple
from .tables import HEXAGRAM_NAME as GUA64
from .tables import PALACE_WUXING
from .tables import WUXING as XING5
from .tables import ZHI, ZHI_WUXING

ROOT = Path(__file__).resolve().parent.parent.parent
LORE_DIR = ROOT / 'lore'

GAN = '甲乙丙丁戊己庚辛壬癸'
POS_CN = ('初', '二', '三', '四', '五', '上')

# 五行生克
SHENG = {'木': '火', '火': '土', '土': '金', '金': '水', '水': '木'}
KE = {'木': '土', '土': '水', '水': '火', '火': '金', '金': '木'}

# 地支六冲 / 六合 / 三合局
CHONG = {'子': '午', '丑': '未', '寅': '申', '卯': '酉', '辰': '戌', '巳': '亥',
         '午': '子', '未': '丑', '申': '寅', '酉': '卯', '戌': '辰', '亥': '巳'}
HE = {'子': '丑', '丑': '子', '寅': '亥', '亥': '寅', '卯': '戌', '戌': '卯',
      '辰': '酉', '酉': '辰', '巳': '申', '申': '巳', '午': '未', '未': '午'}
SANHE = (('申', '子', '辰', '水'), ('亥', '卯', '未', '木'),
         ('寅', '午', '戌', '火'), ('巳', '酉', '丑', '金'))

LABEL_RE = re.compile(r'^[\s\u3000]*(初[六九]|[六九][二三四五]|上[六九])\s*[：:]\s*(.*)$')

# 六亲里可以作为「用神」的那几位（世爻、应爻也能当用神，但那是位置不是六亲）
LIUQIN_NAMES = ('父母', '兄弟', '子孙', '妻财', '官鬼')

# 五行墓库（木未、火戌、土戌、金丑、水辰）——用神入墓据此判
MUKU = {'木': '未', '火': '戌', '土': '戌', '金': '丑', '水': '辰'}
# 进神 / 退神（《增删卜易·进神退神章第二十九》原文的七组）
JINSHEN = {('亥', '子'), ('寅', '卯'), ('巳', '午'), ('申', '酉'),
           ('丑', '辰'), ('辰', '未'), ('未', '戌')}
TUISHEN = {('子', '亥'), ('卯', '寅'), ('午', '巳'), ('酉', '申'),
           ('辰', '丑'), ('未', '辰'), ('戌', '未')}
# 三刑（《增删卜易·三刑章第二十一》；自刑另算：辰午酉亥）
XING_PAIRS = {('子', '卯'), ('卯', '子'), ('寅', '巳'), ('巳', '申'), ('申', '寅'),
              ('丑', '戌'), ('戌', '未'), ('未', '丑')}
SELF_XING = ('辰', '午', '酉', '亥')


def _load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except Exception:
        return default


def zhi_wx(z):
    """地支 → 五行。"""
    return ZHI_WUXING.get(z, '')


def wx_relation(me, other):
    """从 me 的角度看 other 对我的作用：比和 / 生我 / 我生 / 克我 / 我克。"""
    if me == other:
        return '比和'
    if SHENG.get(other) == me:
        return '生我'
    if SHENG.get(me) == other:
        return '我生'
    if KE.get(other) == me:
        return '克我'
    return '我克'


def seasonal(yong_wx, month_wx):
    """四时旺相休囚死（《增删卜易·四时旺相章》）。

    令同者旺、令生者相、生令者休、克令者囚、令克者死。
    返回（名, 分）。
    """
    if yong_wx == month_wx:
        return '旺', 3
    if SHENG.get(month_wx) == yong_wx:
        return '相', 2
    if SHENG.get(yong_wx) == month_wx:
        return '休', -1
    if KE.get(yong_wx) == month_wx:
        return '囚', -2
    return '死', -3


def yao_label(pos, yinyang):
    """爻题：初九 / 六二 / 上六……"""
    yang = (yinyang == '阳')
    if pos == 1:
        return '初九' if yang else '初六'
    if pos == 6:
        return '上九' if yang else '上六'
    return ('九' if yang else '六') + POS_CN[pos - 1]


def _jiazi_index(gz):
    """干支在六十甲子里的序号（0–59）；认不出返回 None。"""
    for i in range(60):
        if GAN[i % 10] + ZHI[i % 12] == gz:
            return i
    return None


# ── 卦辞 / 爻辞解析 ──────────────────────────────────────────────────────────
def _label_pos(label):
    if label[0] == '初':
        return 1
    if label[0] == '上':
        return 6
    return {'二': 2, '三': 3, '四': 4, '五': 5}.get(label[1], 0)


def parse_guaci(raw):
    """把数据集里的一段（卦辞 + 彖/象 + 六爻）拆成结构化字段。"""
    out = {'guaci': '', 'tuan': '', 'xiang': '', 'yaos': {}, 'yong': ''}
    if not raw:
        return out
    cur = None
    for rawline in raw.splitlines():
        ln = rawline.replace('\u3000', '').strip()
        if not ln:
            continue
        if ln.startswith('《易经》') or ln.startswith('《易經》'):
            continue
        m = LABEL_RE.match(ln)
        if m:
            label, body = m.group(1), m.group(2)
            cur = {'label': label, 'text': body.strip(), 'xiang': ''}
            out['yaos'][_label_pos(label)] = cur
            continue
        if ln.startswith('用九') or ln.startswith('用六'):
            out['yong'] = ln.split('：', 1)[-1].strip()
            continue
        if ln.startswith('彖曰'):
            out['tuan'] = ln.split('：', 1)[-1].strip()
            continue
        if ln.startswith('象曰'):
            txt = ln.split('：', 1)[-1].strip()
            if cur is not None:
                cur['xiang'] = (cur['xiang'] + txt).strip()
            else:
                out['xiang'] = (out['xiang'] + txt).strip()
            continue
        if cur is None and not out['guaci'] and '：' in ln:
            out['guaci'] = ln.split('：', 1)[1].strip()
            continue
        if cur is None:
            out['guaci'] = (out['guaci'] + ln).strip()
        else:
            cur['text'] = (cur['text'] + ln).strip()
    return out


# ── 盘面 ────────────────────────────────────────────────────────────────────
class Board(object):
    """把 Najia.data 读成好用的结构；派生卦名全部可复核。"""

    def __init__(self, data):
        self.data = data
        self.name = data['name']
        self.mark = data['mark']
        self.gong = data['gong']
        self.gong_wx = PALACE_WUXING[self.gong]
        self.god6 = data['god6']
        self.qin6 = data['qin6']
        self.qinx = data['qinx']
        self.dong = list(data['dong'])
        # 世应自己按卦码重算：render() 会往 data['shiy'] 里写显示用的字符串列表，
        # 读 data['shiy'] 会在「先渲染、后排盘」的顺序下拿到脏值。
        self.shi, self.ying, _ = shi_ying_tuple(self.mark)
        self.bian = data.get('bian')
        self.hide = data.get('hide')
        self.gz = data['lunar']['gz']
        self.xkong = data['lunar']['xkong']
        self.solar = data['solar']
        self.params = data['params']
        self.type = hexagram_type(self.mark) or ''
        self.yaos = self._build_yaos()

    def _build_yaos(self):
        out = []
        for i in range(6):
            gz = self.qinx[i]
            yinyang = '阳' if self.mark[i] == '1' else '阴'
            y = {
                'pos': i + 1,
                'label': yao_label(i + 1, yinyang),
                'yinyang': yinyang,
                'liuqin': self.qin6[i],
                'ganzhi': gz[:2],
                'zhi': gz[1],
                'wx': gz[2],
                'shen': self.god6[i],
                'shiying': '世' if self.shi == i + 1 else ('应' if self.ying == i + 1 else ''),
                'is_shi': self.shi == i + 1,
                'is_ying': self.ying == i + 1,
                'dong': i in self.dong,
                'kong': gz[1] in self.xkong,
            }
            if i in self.dong and self.bian:
                bgz = self.bian['qinx'][i]
                y['bian'] = {
                    'liuqin': self.bian['qin6'][i],
                    'ganzhi': bgz[:2],
                    'zhi': bgz[1],
                    'wx': bgz[2],
                }
            out.append(y)
        return out

    def derived(self):
        """互卦 / 综卦 / 错卦。"""
        hu = self.mark[1:4] + self.mark[2:5]
        zong = self.mark[::-1]
        cuo = ''.join('1' if c == '0' else '0' for c in self.mark)
        return {
            '互卦': GUA64.get(hu, ''),
            '综卦': GUA64.get(zong, ''),
            '错卦': GUA64.get(cuo, ''),
        }

    def bian_name(self):
        return (self.bian or {}).get('name', '') or ''

    def find_yao(self, pos):
        for y in self.yaos:
            if y['pos'] == pos:
                return y
        return None

    def all_dong(self):
        return [y for y in self.yaos if y['dong']]


# ── 取用神 ──────────────────────────────────────────────────────────────────
def pick_category(text):
    """按占问文字命中占类（关键词最多的那一类）。"""
    cats = _load_json(LORE_DIR / 'yongshen.json', {}).get('categories', [])
    best, hits = None, []
    for c in cats:
        h = [k for k in c.get('keywords', []) if k and k in text]
        if len(h) > len(hits):
            best, hits = c, h
    return best, hits


def pick_subject_liuqin(text):
    """占事里明说的所问之人（六亲）→（六亲名, 命中词）。

    《增删卜易·用神章第八》：占父母即以父母爻为用神，占兄弟即以兄弟爻为用神。
    规则：扫 subjects.words 里的称谓，取「最后出现的那个」——「弟占兄病」问的是兄，
    「母占子何日脱厄」问的是子；命中 subjects.self_words（如「梦」走世爻）。
    单字称谓（子/女/父/母/兄/弟/妻/夫/祖/孙/仆…）只在「占子/问子/妻母/有子」这类
    语境才算：字在开头，或前一字属于 subjects.single_prev_chars；「房子/车子/铺子/
    牌子/位子/麦子」这类词尾不算（2026-12-20 修：成都的房子曾是「子」→ 子孙）。
    没有命中返回 (None, None)，回落到占类。
    """
    conf = _load_json(LORE_DIR / 'yongshen.json', {}).get('subjects') or {}
    for w in conf.get('self_words') or []:
        if w and w in text:
            return '世爻', w
    prev_ok = set(conf.get('single_prev_chars') or '')
    words = conf.get('words') or {}
    best = None  # (end, len, qin, word)
    for qin, ws in words.items():
        for w in ws:
            if not w:
                continue
            i = text.find(w)
            while i >= 0:
                if len(w) > 1 or i == 0 or text[i - 1] in prev_ok:
                    key = (i + len(w), len(w))
                    if best is None or key > (best[0], best[1]):
                        best = (key[0], key[1], qin, w)
                i = text.find(w, i + 1)
    if best is None:
        return None, None
    return best[2], best[3]


def _rank_candidate(y):
    """同一六亲在卦里出现好几处时，谁优先：动 > 世 > 应 > 不空。"""
    s = 0
    if y['dong']:
        s += 4
    if y['is_shi']:
        s += 3
    if y['is_ying']:
        s += 2
    if not y['kong']:
        s += 1
    return s


def liuqin_of_wx(palace_wx, wx):
    """宫五行与某爻五行 → 六亲（生我父母、同我兄弟、我生子孙、我克妻财、克我官鬼）。"""
    if not palace_wx or not wx:
        return ''
    if wx == palace_wx:
        return '兄弟'
    if SHENG.get(wx) == palace_wx:
        return '父母'
    if SHENG.get(palace_wx) == wx:
        return '子孙'
    if KE.get(palace_wx) == wx:
        return '妻财'
    if KE.get(wx) == palace_wx:
        return '官鬼'
    return ''


def pick_yongyao(board, cat, subject=None, subject_word=None, gender=''):
    """返回（用神爻 或 None, 说明, 伏神 或 None）。

    subject 非空（占事明说的所问之人）时优先于占类。
    婚姻类按性别取用（男占妻财、女占官鬼）；未注明性别时主用先取妻财、官鬼参看。
    """
    if subject:
        key = subject
        if key == '世爻':
            cand = [y for y in board.yaos if y['is_shi']]
            note = '占事问自身（「%s」）→ 以世爻为用神' % (subject_word or '自占')
        elif key == '应爻':
            cand = [y for y in board.yaos if y['is_ying']]
            note = '占事明说所问之人「%s」→ 以应爻为用神' % (subject_word or '')
        else:
            cand = [y for y in board.yaos if y['liuqin'] == key]
            note = '占事明说所问之人「%s」→ 以%s为用神' % (subject_word or '', key)
    elif not cat:
        shi = [y for y in board.yaos if y['is_shi']]
        return (shi[0] if shi else board.yaos[0]), '无占类命中，按「自占以世爻为用神」取世爻', None
    else:
        primary = cat.get('primary', '世爻')
        g = str(gender or '').strip()
        gkey = '男' if g.lower() in ('男', 'male', 'm') else (
            '女' if g.lower() in ('女', 'female', 'f') else '')
        if cat.get('id') == 'ganqing':
            gr = ((cat.get('scene') or {}).get('gender_roles') or {})
            if gkey and gkey in gr:
                primary = gr[gkey].get('use', primary)
                note = '占类「%s」%s占 → 以%s为用神' % (cat.get('label', ''), gkey, primary)
            else:
                note = ('占类「%s」未注明性别：男占以妻财为用神、女占以官鬼为用神；'
                        '主用先取%s，另一爻参看') % (cat.get('label', ''), primary)
        elif primary == '世爻':
            note = '占类「%s」以世爻为用神' % cat.get('label', '')
        elif primary == '应爻':
            note = '占类「%s」以应爻为用神' % cat.get('label', '')
        else:
            note = '占类「%s」以%s为用神' % (cat.get('label', ''), primary)
        key = primary
        if key == '世爻':
            cand = [y for y in board.yaos if y['is_shi']]
        elif key == '应爻':
            cand = [y for y in board.yaos if y['is_ying']]
        else:
            cand = [y for y in board.yaos if y['liuqin'] == key]

    if cand:
        cand.sort(key=_rank_candidate, reverse=True)
        if len(cand) > 1:
            note += '；卦中现%d处，取%s' % (
                len(cand),
                '动爻' if cand[0]['dong'] else ('世爻' if cand[0]['is_shi'] else '旺者'),
            )
        return cand[0], note, None

    # 用神不上卦 → 到本宫首卦里找伏神
    if board.hide and key in LIUQIN_NAMES:
        for idx in board.hide.get('seat', []):
            if board.hide['qin6'][idx] == key:
                gz = board.hide['qinx'][idx]
                fu = {
                    'liuqin': key,
                    'ganzhi': gz[:2],
                    'zhi': gz[1],
                    'wx': gz[2],
                    'pos': idx + 1,
                    'fei': board.yaos[idx],
                    'name': board.hide.get('name', ''),
                }
                return None, note + '；用神不上卦，取伏神（伏于%s）' % board.yaos[idx]['label'], fu
    return None, note + '；用神不上卦且无伏神可取，此卦信息不足', None


# ── 旺衰合参 ────────────────────────────────────────────────────────────────
def analyse_yongshen(board, yong, fu, month_zhi, day_zhi):
    """机械合参：逐条列出用神与月建 / 日辰 / 动爻 / 变爻 / 伏神 / 世应的关系。

    返回（rows, 小计）。每条 row：src / judge / detail / delta / ref。
    """
    rows = []
    if yong is None and fu is None:
        return rows, 0
    item = yong or {
        'pos': fu['pos'],
        'label': '伏神',
        'liuqin': fu['liuqin'],
        'ganzhi': fu['ganzhi'],
        'zhi': fu['zhi'],
        'wx': fu['wx'],
        'dong': False,
        'is_shi': False,
        'is_ying': False,
        'kong': fu['zhi'] in board.xkong,
    }
    wx = item['wx']
    zhi = item['zhi']
    title = '%s%s（%s）' % (item['liuqin'], item['ganzhi'], item.get('label', ''))

    # 1) 月建：四时旺相休囚死
    month_wx = zhi_wx(month_zhi)
    sx, delta = seasonal(wx, month_wx)
    rows.append({
        'src': '月建',
        'judge': sx,
        'detail': '用神%s属%s，月建%s属%s，%s' % (
            title, wx, month_zhi, month_wx,
            {'旺': '与月建同气，为「旺」', '相': '月建生用神，为「相」',
             '休': '用神生月建，为「休」', '囚': '用神克月建，为「囚」',
             '死': '月建克用神，为「死」'}.get(sx, sx)),
        'delta': delta,
        'ref': 'wangxiang',
    })

    # 2) 月破
    if CHONG.get(month_zhi) == zhi:
        rows.append({
            'src': '月破',
            'judge': '月破',
            'detail': '%s 的%s被月建%s所冲 —— 月破，逢破则无力，待出月或逢合' % (title, zhi, month_zhi),
            'delta': -3,
            'ref': 'yuepo',
        })

    # 3) 日辰生克
    day_wx = zhi_wx(day_zhi)
    if SHENG.get(day_wx) == wx:
        rows.append({'src': '日辰', 'judge': '得日生',
                     'detail': '日辰%s（%s）生用神%s，得日辰生扶' % (day_zhi, day_wx, wx),
                     'delta': 2, 'ref': 'richen'})
    elif KE.get(day_wx) == wx:
        rows.append({'src': '日辰', 'judge': '日克',
                     'detail': '日辰%s（%s）克用神%s —— 日辰克用，主受制' % (day_zhi, day_wx, wx),
                     'delta': -2, 'ref': 'richen'})
    elif day_wx == wx:
        rows.append({'src': '日辰', 'judge': '比和',
                     'detail': '日辰%s与用神同属%s，得日辰比和' % (day_zhi, wx),
                     'delta': 1.5, 'ref': 'richen'})

    # 4) 日冲 / 日合：旺相者冲为暗动，休囚者冲为日破
    if CHONG.get(day_zhi) == zhi:
        if delta >= 2:
            rows.append({'src': '日辰', 'judge': '暗动',
                         'detail': '日辰%s冲用神%s，用神旺相，作「暗动」看（旺相者冲则动）' % (day_zhi, zhi),
                         'delta': 1, 'ref': 'richen'})
        else:
            rows.append({'src': '日辰', 'judge': '日破',
                         'detail': '日辰%s冲用神%s，用神休囚，作「日破」看' % (day_zhi, zhi),
                         'delta': -2, 'ref': 'richen'})
    elif HE.get(day_zhi) == zhi:
        rows.append({'src': '日辰', 'judge': '日合',
                     'detail': '日辰%s与用神%s相合 —— 合则缓、主牵绊，也主事成于合' % (day_zhi, zhi),
                     'delta': 1, 'ref': 'richen'})

    # 5) 旬空：旺动不为空
    if item.get('kong'):
        if item.get('dong') or delta >= 2:
            rows.append({'src': '旬空', 'judge': '空而有力',
                         'detail': '用神%s旬空，但%s —— 旺动不为空，出空之期可用' % (
                             zhi, '已发动' if item.get('dong') else '月建旺相'),
                         'delta': 0, 'ref': 'xunkong'})
        else:
            rows.append({'src': '旬空', 'judge': '旬空',
                         'detail': '用神%s落旬空（旬空%s）—— 空则事不实，须待出空' % (zhi, board.xkong),
                         'delta': -2, 'ref': 'xunkong'})

    # 6) 动爻生克（用神自己那一爻不算）
    for d in board.all_dong():
        if yong is not None and d['pos'] == yong['pos']:
            continue
        r = wx_relation(wx, d['wx'])
        who = '%s爻%s%s（%s）' % (d['label'], d['liuqin'], d['ganzhi'], d['shen'])
        if r == '生我':
            rows.append({'src': '动爻', 'judge': '动来生用',
                         'detail': '%s发动，%s生用神%s' % (who, d['wx'], wx),
                         'delta': 1.5, 'ref': 'dongyao'})
        elif r == '克我':
            rows.append({'src': '动爻', 'judge': '动来克用',
                         'detail': '%s发动，%s克用神%s' % (who, d['wx'], wx),
                         'delta': -2, 'ref': 'dongyao'})
        elif r == '比和':
            rows.append({'src': '动爻', 'judge': '动而比和',
                         'detail': '%s发动，与用神同气，为扶' % who,
                         'delta': 1, 'ref': 'dongyao'})

    # 7) 用神自己发动 → 看变爻回头生克
    if yong is not None and yong.get('dong') and yong.get('bian'):
        b = yong['bian']
        r = wx_relation(wx, b['wx'])
        if r == '生我':
            rows.append({'src': '变爻', 'judge': '回头生',
                         'detail': '用神动化%s%s，%s回头生用神' % (b['liuqin'], b['ganzhi'], b['wx']),
                         'delta': 1.5, 'ref': 'dongbian'})
        elif r == '克我':
            rows.append({'src': '变爻', 'judge': '回头克',
                         'detail': '用神动化%s%s，%s回头克用神 —— 动不如不动' % (b['liuqin'], b['ganzhi'], b['wx']),
                         'delta': -2, 'ref': 'dongbian'})
        else:
            rows.append({'src': '变爻', 'judge': '化出',
                         'detail': '用神动化%s%s（%s），同气，看进退' % (b['liuqin'], b['ganzhi'], b['wx']),
                         'delta': 0, 'ref': 'dongbian'})

    # 7.5) 卦体：六冲 / 六合（只记，不加分）
    if '六冲' in (board.type or ''):
        rows.append({'src': '卦体', 'judge': '六冲',
                     'detail': '本卦六冲 —— 主散、主快、主变动；问久长之事嫌冲，问散事、急事喜冲',
                     'delta': 0, 'ref': 'liuhechong'})
    elif '六合' in (board.type or ''):
        rows.append({'src': '卦体', 'judge': '六合',
                     'detail': '本卦六合 —— 主成、主缓、主牵绊；问聚、问合喜合，问散事嫌合',
                     'delta': 0, 'ref': 'liuhechong'})

    # 8) 伏神：看飞神对伏神
    if fu is not None:
        fei = fu['fei']
        r = wx_relation(fu['wx'], fei['wx'])
        if r == '生我':
            d, txt = 1, '飞神%s（%s）生伏神，伏而易出' % (fei['liuqin'] + fei['ganzhi'], fei['wx'])
        elif r == '克我':
            d, txt = -1.5, '飞神%s（%s）克伏神 —— 伏而受压，须待飞神受制' % (fei['liuqin'] + fei['ganzhi'], fei['wx'])
        else:
            d, txt = 0, '飞神%s（%s）与伏神同气或相生，伏神可出' % (fei['liuqin'] + fei['ganzhi'], fei['wx'])
        rows.append({'src': '伏神', 'judge': '伏',
                     'detail': '用神不上卦，%s伏于%s之下；%s' % (fu['liuqin'] + fu['ganzhi'], fei['label'], txt),
                     'delta': d, 'ref': 'fushen'})

    # 8.5) 用神与世爻（我）的关系
    shi = next((y for y in board.yaos if y['is_shi']), None)
    if shi is not None and not (yong is not None and yong['is_shi']):
        r = wx_relation(shi['wx'], wx)  # 从世爻看用神
        if r == '生我':
            rows.append({'src': '世应', 'judge': '用神生世',
                         'detail': '用神%s生世爻%s —— 事来就我，得之顺' % (wx, shi['wx']),
                         'delta': 1, 'ref': 'shiying'})
        elif r == '克我':
            rows.append({'src': '世应', 'judge': '用神克世',
                         'detail': '用神%s克世爻%s —— 事成而费力，或反受其制' % (wx, shi['wx']),
                         'delta': 0, 'ref': 'shiying'})
        elif r == '我生':
            rows.append({'src': '世应', 'judge': '世生用神',
                         'detail': '世爻%s生用神%s —— 我耗力去求，主动在我' % (shi['wx'], wx),
                         'delta': 0, 'ref': 'shiying'})
        elif r == '我克':
            rows.append({'src': '世应', 'judge': '世克用神',
                         'detail': '世爻%s克用神%s —— 我能制事，但需强求' % (shi['wx'], wx),
                         'delta': 0, 'ref': 'shiying'})
        else:
            rows.append({'src': '世应', 'judge': '世用比和',
                         'detail': '世爻与用神同气，两相安', 'delta': 0, 'ref': 'shiying'})

    # 9) 世应
    if yong is not None:
        if yong['is_shi']:
            rows.append({'src': '世应', 'judge': '用神持世',
                         'detail': '用神临世爻 —— 事在己身，主动权在我',
                         'delta': 1, 'ref': 'shiying'})
        elif yong['is_ying']:
            rows.append({'src': '世应', 'judge': '用神临应',
                         'detail': '用神临应爻 —— 事在对方/环境，须看应爻',
                         'delta': 0, 'ref': 'shiying'})

    return rows, round(sum(r['delta'] for r in rows), 1)


def verdict_of(score):
    """小计 → （等级, 一句话）。"""
    if score >= 4:
        return '用神有力', '用神旺相得生：主体条件强，事可成。'
    if score >= 1:
        return '用神有气', '用神有生扶：事有根，得时即成。'
    if score > -1:
        return '用神平', '用神无大生大克：吉凶取决于原神与忌神的取舍，按占类定。'
    if score > -4:
        return '用神偏弱', '用神休囚受制：阻力大于助力，事难成。'
    return '用神受制', '用神休囚受克：事难成，宜退守待时。'


# ── 原神 / 忌神 / 仇神 + 占类场景 ───────────────────────────────────────────
def _yao_relation_text(y, month_zhi, day_zhi, board):
    """一爻的状态：动/旺相休囚/旬空/月破/日辰生克/临世应。"""
    parts = []
    if y.get('dong'):
        parts.append('发动')
    sx, _ = seasonal(y['wx'], zhi_wx(month_zhi))
    parts.append('月建为「%s」' % sx)
    if y['zhi'] in board.xkong:
        parts.append('旬空')
    if CHONG.get(month_zhi) == y['zhi']:
        parts.append('月破')
    r = wx_relation(y['wx'], zhi_wx(day_zhi))
    day_map = {'生我': '得日辰生', '克我': '受日辰克', '比和': '得日辰比和',
               '我生': '生日辰而泄', '我克': '克日辰而耗'}
    if r in day_map:
        parts.append(day_map[r])
    if y.get('is_shi'):
        parts.append('临世')
    if y.get('is_ying'):
        parts.append('临应')
    return '，'.join(parts)


def analyse_yuanji(board, item, month_zhi, day_zhi):
    """按用神五行定原神/忌神/仇神六亲，并逐爻看它们在卦中的状态。

    生用神者为原神，克用神者为忌神，克原神（生忌神）者为仇神（《增删卜易·用神元神忌神仇神章第九》）。
    """
    if not item or not item.get('wx'):
        return None
    wx = item['wx']
    palace_wx = board.gong_wx
    yuan_wx = next((k for k, v in SHENG.items() if v == wx), '')
    ji_wx = next((k for k, v in KE.items() if v == wx), '')
    chou_wx = KE.get(yuan_wx, '')

    def one(target_wx, label):
        qin = liuqin_of_wx(palace_wx, target_wx)
        yas = [y for y in board.yaos if y['liuqin'] == qin]
        info = {'label': label, 'liuqin': qin, 'wx': target_wx, 'present': bool(yas),
                'active': False, 'yaos': [], 'summary': ''}
        if not yas:
            hid = ''
            if board.hide and board.hide.get('qinx'):
                for idx in board.hide.get('seat', []):
                    if board.hide.get('qin6', [])[idx] == qin:
                        gz = board.hide['qinx'][idx]
                        hid = '；伏神为%s%s（伏于第%d爻之下）' % (qin, gz[:2], idx + 1)
                        break
            info['summary'] = '%s%s（%s）不上卦%s：在卦中无根，生克之力落空' % (
                label, qin, target_wx, hid)
            return info
        active = False
        for y in yas:
            sx, _ = seasonal(y['wx'], zhi_wx(month_zhi))
            if y['dong'] or sx in ('旺', '相'):
                active = True
            det = '%s%s%s（%s）%s' % (
                y['label'], y['liuqin'], y['ganzhi'], y['shen'],
                _yao_relation_text(y, month_zhi, day_zhi, board))
            info['yaos'].append({
                'pos': y['pos'], 'label': y['label'], 'ganzhi': y['ganzhi'],
                'shen': y['shen'], 'dong': y['dong'], 'kong': y['zhi'] in board.xkong,
                'po': CHONG.get(month_zhi) == y['zhi'], 'sx': sx, 'detail': det,
            })
        info['active'] = active
        info['summary'] = '；'.join(d['detail'] for d in info['yaos']) + (
            '——%s在卦中有力' % label if active else '——%s在卦中无力' % label)
        return info

    return {
        'yuan': one(yuan_wx, '原神'),
        'ji': one(ji_wx, '忌神'),
        'chou': one(chou_wx, '仇神'),
    }


def _role_eval(board, scene_meta, month_zhi, day_zhi, gender=''):
    """按占类角色逐六亲看卦中状态：有利 / 不利 / 中性。"""
    roles = scene_meta.get('roles') or {}
    g = str(gender or '').strip()
    gkey = '男' if g.lower() in ('男', 'male', 'm') else (
        '女' if g.lower() in ('女', 'female', 'f') else '')
    gr = (scene_meta.get('gender_roles') or {}).get(gkey) if gkey else None
    if gr and (gr.get('favorable') is not None or gr.get('unfavorable') is not None):
        fav = set(gr.get('favorable') or [])
        unfav = set(gr.get('unfavorable') or [])
    else:
        fav = set(scene_meta.get('favorable') or [])
        unfav = set(scene_meta.get('unfavorable') or [])
    out = []
    for qin, meaning in roles.items():
        if qin in ('世爻', '应爻'):
            y = next((y for y in board.yaos if (
                y['is_shi'] if qin == '世爻' else y['is_ying'])), None)
            if y:
                out.append({
                    'liuqin': qin, 'meaning': meaning, 'polarity': '中性',
                    'detail': '%s%s%s（%s）%s' % (
                        y['label'], y['liuqin'], y['ganzhi'], y['shen'],
                        _yao_relation_text(y, month_zhi, day_zhi, board)),
                    'present': True, 'active': bool(
                        y['dong'] or seasonal(y['wx'], zhi_wx(month_zhi))[0] in ('旺', '相')),
                    'effect': '',
                })
            continue
        if qin in fav:
            pol = '有利'
        elif qin in unfav:
            pol = '不利'
        else:
            pol = '中性'
        yas = [y for y in board.yaos if y['liuqin'] == qin]
        detail = '不上卦' if not yas else '；'.join(
            '%s%s%s（%s）%s' % (
                y['label'], y['liuqin'], y['ganzhi'], y['shen'],
                _yao_relation_text(y, month_zhi, day_zhi, board)) for y in yas)
        active = bool(yas) and any(
            y['dong'] or seasonal(y['wx'], zhi_wx(month_zhi))[0] in ('旺', '相') for y in yas)
        effect = ''
        if pol == '有利':
            effect = '有力，是助力' if active else '无力，助益不足'
        elif pol == '不利':
            effect = '有力，压力明显' if active else '无力，压力不大'
        out.append({
            'liuqin': qin, 'meaning': meaning, 'polarity': pol, 'detail': detail,
            'present': bool(yas), 'active': active, 'effect': effect,
        })
    return out


def _scene_contrast(all_cats, cat, yong_qin):
    """同一六亲在不同占类里的吉凶方向对照。"""
    if not yong_qin:
        return ''
    good, bad = [], []
    for c in all_cats:
        sc = c.get('scene') or {}
        label = c.get('label', '')
        if yong_qin in (sc.get('unfavorable') or []):
            bad.append(label)
        elif c.get('primary') == yong_qin or yong_qin in (sc.get('favorable') or []):
            good.append(label)
    if not bad:
        return ''
    good_txt = '、'.join(good[:3]) if good else '其他类'
    bad_txt = '、'.join(bad[:3])
    return ('同一个%s，在%s类作用神或助力（有力则吉），在%s类却是不利（有力则凶）'
            '——同一卦换占事，吉凶就反过来。本卦占的是「%s」，以下都按本类角色断。' % (
                yong_qin, good_txt, bad_txt,
                (cat or {}).get('label', '未命中占类')))


def _scenario_branches(board, cat, scene_meta, yong, fu, text, gender, subj_qin, subj_word,
                       month_zhi, day_zhi):
    """占类的前提分支 + 本卦能算出来的针对性提示。"""
    branches = list(scene_meta.get('scenarios') or [])
    if not branches:
        branches = ['按所问之事列前提：是问结果、问时间，还是问平安；把未知条件写出来分别对卦。']
    yy = yong or fu or {}
    yzhi = yy.get('zhi', '')
    ywx = yy.get('wx', '')
    ykong = bool(yzhi) and yzhi in board.xkong
    ypo = bool(yzhi) and CHONG.get(month_zhi) == yzhi
    ychong = bool(yzhi) and CHONG.get(day_zhi) == yzhi
    g = str(gender or '').strip()
    gkey = '男' if g.lower() in ('男', 'male', 'm') else (
        '女' if g.lower() in ('女', 'female', 'f') else '')
    cid = (cat or {}).get('id')
    yong_qin = yy.get('liuqin')
    gui = next((y for y in board.yaos if y['liuqin'] == '官鬼'), None)
    zi = next((y for y in board.yaos if y['liuqin'] == '子孙'), None)

    def ybrief(y):
        if not y:
            return '不上卦'
        return '%s%s%s%s' % (
            y['label'], y['liuqin'], y['ganzhi'],
            '发动' if y['dong'] else '静')

    lines = []
    for b in branches:
        hint = ''
        if cid == 'jibing' and ('近病' in b or '久病' in b):
            if yzhi and (ykong or ypo or ychong):
                hit = '、'.join(x for x, ok in (('旬空', ykong), ('月破', ypo), ('日冲', ychong)) if ok)
                hint = ('本卦用神%s：古法「近病逢冲逢空主速愈，久病逢冲逢空主反复危重」'
                        '——近病按速愈断，久病按危重断。' % hit)
            else:
                hint = '本卦用神不逢冲空破：近病与久病都按用神旺衰断（旺则愈、衰则重）。'
        elif cid == 'jibing' and ('自占' in b or '他人' in b):
            if subj_qin and subj_qin not in ('世爻', '应爻'):
                hint = '占事明说所问之人「%s」→ 用神取%s（%s）。' % (
                    subj_word, subj_qin, yy.get('ganzhi', ''))
            else:
                hint = '本卦未明说所问之人，按自占病取世爻；若实为占他人，改取所问之人的六亲再断。'
        elif cid == 'jibing':
            hint = '本卦官鬼（病星）%s；子孙（医药）%s。' % (ybrief(gui), ybrief(zi))
        elif cid == 'ganqing' and ('男占' in b or '女占' in b):
            if not gkey:
                hint = '本卦未注明性别：男占以妻财为用神、女占以官鬼为用神，两分支分别断。'
            else:
                hint = '本卦已注明「%s」：用神取%s。' % (gkey, yong_qin)
        elif cid == 'gongming' and '考试' in b:
            fu_yas = [y for y in board.yaos if y['liuqin'] == '父母']
            hint = '功名看官鬼，考试看父母；本卦父母%s。' % (
                '、'.join('%s%s' % (y['label'], y['ganzhi']) for y in fu_yas) if fu_yas else '不上卦')
        elif cid == 'guansi' and ('胜诉' in b or '和解' in b or '赔偿' in b):
            shi = next((y for y in board.yaos if y['is_shi']), None)
            ying = next((y for y in board.yaos if y['is_ying']), None)
            if shi and ying:
                r = wx_relation(shi['wx'], ying['wx'])
                rel = {'生我': '应生世（对方助我）', '克我': '应克世（对方制我）',
                       '我生': '世生应（我耗力）', '我克': '世克应（我制对方）',
                       '比和': '世应比和（两相安）'}.get(r, '')
                hint = '世应关系：%s。' % rel
            hint += '本卦官鬼%s；子孙（解神）%s。' % (ybrief(gui), ybrief(zi))
        if hint:
            lines.append('%s → %s' % (b, hint))
        else:
            lines.append(b)
    return lines


def analyse_scene(board, cat, yong, fu, rows, level, text, gender, subj_qin, subj_word,
                  month_zhi, day_zhi):
    """占类场景：本类六亲角色、角色强弱、断语、情景分支、同卦异事对照。"""
    yong_qin = (yong or {}).get('liuqin') if yong else (fu or {}).get('liuqin')
    scene_meta = (cat or {}).get('scene') or {}
    all_cats = _load_json(LORE_DIR / 'yongshen.json', {}).get('categories', [])
    role_eval = _role_eval(board, scene_meta, month_zhi, day_zhi, gender) if scene_meta else []
    outcomes = scene_meta.get('outcomes') or {}
    default_outcomes = {
        '用神有力': '用神旺相得生：所问之事可成。',
        '用神有气': '用神有生扶：所问之事有根，得时即成。',
        '用神平': '用神无大生大克：吉凶取决于原神与忌神，按具体所问定。',
        '用神偏弱': '用神休囚受制：所问之事难成。',
        '用神受制': '用神受克：所问之事难成，宜退守。',
    }
    outcome = outcomes.get(level) or default_outcomes.get(level, '')
    pos = sorted([r for r in rows if r['delta'] > 0], key=lambda r: -r['delta'])[:3]
    neg = sorted([r for r in rows if r['delta'] < 0], key=lambda r: r['delta'])[:3]
    focus = scene_meta.get('focus') or '未命中占类：先按所问之人/世爻定用神，再按具体所问定六亲角色。'
    return {
        'category_id': (cat or {}).get('id', ''),
        'category_label': (cat or {}).get('label', ''),
        'focus': focus,
        'roles': scene_meta.get('roles') or {},
        'favorable': scene_meta.get('favorable') or [],
        'unfavorable': scene_meta.get('unfavorable') or [],
        'role_eval': role_eval,
        'outcome': outcome,
        'level': level,
        'timing_note': scene_meta.get('timing') or '',
        'scenario_branches': _scenario_branches(
            board, cat, scene_meta, yong, fu, text, gender, subj_qin, subj_word,
            month_zhi, day_zhi),
        'contrast': _scene_contrast(all_cats, cat, yong_qin),
        'key_factors': {
            'positive': ['%s：%s（%+g）' % (r['src'], r['detail'], r['delta']) for r in pos],
            'negative': ['%s：%s（%+g）' % (r['src'], r['detail'], r['delta']) for r in neg],
        },
    }


# ── 应期 ────────────────────────────────────────────────────────────────────
def yingqi_candidates(board, item, limit=6):
    """按日计给候选应期，按「值/合/冲」的轻重排先后，只给地支与最近日期，不承诺。

    来源依《增删卜易·应期章》一路的取法，排先后：
      1) 用神本身：临值、相合、被冲（静而旺待值，合住待冲，被冲待合）
      2) 用神旬空：出空、冲空（冲空则实）
      3) 动爻 / 变爻：动爻临值、变爻临值（动而应，变爻为事之归处）
      4) 元神 / 忌神：临值、被冲（生用者值日得力，克用者值日见凶）
      5) 变爻逢合：补在最末（不挤前面几条，只在全量候选里出现）
    """
    out = []
    if not item:
        return out
    zhi = item['zhi']
    wx = item.get('wx', '')
    idx = _jiazi_index(board.gz.get('day', ''))

    raw = [
        ('值', zhi, '用神%s临值之日' % zhi),
        ('合', HE.get(zhi, ''), '与用神%s相合之日' % zhi),
        ('冲', CHONG.get(zhi, ''), '冲用神%s之日（冲则动、动则应）' % zhi),
    ]
    if item.get('kong'):
        for z in board.xkong:
            raw.append(('出空', z, '旬空%s出空之日' % board.xkong))
            raw.append(('冲空', CHONG.get(z, ''), '冲旬空%s之日（冲空则实）' % z))

    dongs = [y for y in board.yaos if y.get('dong')]
    for y in dongs:
        raw.append(('动爻', y['zhi'], '动爻%s临值之日' % y['zhi']))
        b = y.get('bian') or {}
        if b.get('zhi'):
            raw.append(('变爻', b['zhi'], '变爻%s临值之日' % b['zhi']))

    sheng_me = {v: k for k, v in SHENG.items()}   # 生我者（元神）
    ke_me = {v: k for k, v in KE.items()}         # 克我者（忌神）
    if wx in sheng_me:
        ys_wx, js_wx = sheng_me[wx], ke_me[wx]
        for y in board.yaos:
            if y['wx'] == ys_wx:
                raw.append(('元神', y['zhi'], '元神%s临值之日' % y['zhi']))
                raw.append(('冲元', CHONG.get(y['zhi'], ''), '冲元神%s之日' % y['zhi']))
            elif y['wx'] == js_wx:
                raw.append(('忌神', y['zhi'], '忌神%s临值之日' % y['zhi']))
                raw.append(('冲忌', CHONG.get(y['zhi'], ''), '冲忌神%s之日' % y['zhi']))
    # 变爻逢合排最后：不挤占元神/忌神位，只看全量候选时补一个归处
    for y in dongs:
        b = y.get('bian') or {}
        if b.get('zhi'):
            raw.append(('合变', HE.get(b['zhi'], ''), '与变爻%s相合之日' % b['zhi']))

    # 去重（同支只留排在最前的那条）
    seen = set()
    for kind, z, why in raw:
        if not z or z in seen:
            continue
        seen.add(z)
        row = {'kind': kind, 'zhi': z, 'why': why, 'date': ''}
        if idx is not None:
            target = ZHI.index(z)
            offset = (target - idx % 12) % 12 or 12
            try:
                row['date'] = (board.solar + timedelta(days=offset)).strftime('%Y-%m-%d')
            except Exception:
                row['date'] = ''
        out.append(row)

    return out[:limit] if limit else out


# ── 引文检索 ────────────────────────────────────────────────────────────────
def pick_citations(flags):
    """按卦中实际出现的情况挑引文：原文一档、转述一档，分开给。"""
    base = _load_json(ROOT / 'citations.json', {})
    verbatim, para = [], []
    for r in base.get('rules', []):
        when = r.get('when') or ['always']
        if 'always' in when or (set(when) & set(flags)):
            verbatim.append(r)
    extra = _load_json(LORE_DIR / 'rules-extra.json', {})
    for r in extra.get('rules', []):
        when = r.get('when') or []
        if 'always' in when or (set(when) & set(flags)):
            para.append(r)
    return verbatim, para


# ── 多爻动取法（周易变占，转述） ────────────────────────────────────────────
def bianzhan_rule(n):
    rules = {
        0: '六爻安静：以本卦卦辞（彖、大象）为断。',
        1: '一爻动：以本卦这一动爻的爻辞为断。',
        2: '二爻动：以本卦两条动爻的爻辞为断，以上爻为主。',
        3: '三爻动：以本卦与之卦的卦辞为断，本卦为贞、之卦为悔。',
        4: '四爻动：以之卦两条静爻的爻辞为断，以下爻为主。',
        5: '五爻动：以之卦那条静爻的爻辞为断。',
        6: '六爻全动：乾坤以「用九」「用六」为断，其余卦以之卦卦辞为断。',
    }
    return rules.get(n, '')


# ── 卦况标记（引文检索的 when 条件都从这里来）────────────────────────────────
def _wangxiang(wx, month_wx):
    """月令旺相（旺/相）才有力；休囚死不作旺论。"""
    return seasonal(wx, month_wx)[0] in ('旺', '相')


def _has_sanhe(board):
    """卦中（含动爻变出的支）是否成三合局，且三支里至少有一支是动爻/变爻。"""
    pairs = []
    for y in board.yaos:
        pairs.append((y['zhi'], bool(y['dong'])))
        if y['dong'] and y.get('bian'):
            pairs.append((y['bian']['zhi'], True))
    have = {z for z, _ in pairs}
    moving = {z for z, m in pairs if m}
    return any({a, b, c} <= have and ({a, b, c} & moving) for a, b, c, _wx in SANHE)


def _has_xing(item, month_zhi, day_zhi):
    z = (item or {}).get('zhi', '')
    if not z:
        return False
    for other in (month_zhi, day_zhi):
        if (z, other) in XING_PAIRS:
            return True
        if z == other and z in SELF_XING:
            return True
    return False


def compute_flags(board, item, fu, month_zhi, day_zhi, cat=None):
    """把「卦里实际出现了哪些情况」算成一组条件，pick_citations 按它检索。

    条件清单见 citations.json 的 note；引文里没有对应条目的 flag 不出现。
    """
    flags = set()
    dongs = board.all_dong()
    if dongs:
        flags.add('dong')
    else:
        flags.add('jing')
    if len(dongs) == 1:
        flags.add('dufa')
    if len(dongs) == 5:
        flags.add('dujing')

    month_wx = zhi_wx(month_zhi)
    zhi = (item or {}).get('zhi', '')
    wx = (item or {}).get('wx', '')
    if item:
        if item.get('kong'):
            flags.add('kong')
        if zhi and CHONG.get(month_zhi) == zhi:
            flags.add('po')
        if zhi and zhi in (month_zhi, day_zhi):
            flags.add('lin')
        if zhi and HE.get(month_zhi) == zhi:
            flags.add('yuehe')
        if zhi and HE.get(day_zhi) == zhi:
            flags.add('rihe')
        if zhi and CHONG.get(day_zhi) == zhi:
            flags.add('richong')
        mu = MUKU.get(wx, '')
        if mu and (month_zhi == mu or day_zhi == mu):
            flags.add('mu')
        if mu and item.get('dong') and (item.get('bian') or {}).get('zhi') == mu:
            flags.add('mu')
        if _has_xing(item, month_zhi, day_zhi):
            flags.add('xing')
    if fu is not None:
        flags.add('fu')

    # 暗动 / 日破：看全卦静爻被日辰冲
    for y in board.yaos:
        if y['dong'] or CHONG.get(day_zhi) != y['zhi']:
            continue
        if _wangxiang(y['wx'], month_wx):
            flags.add('an')
        else:
            flags.add('ripo')

    # 进神 / 退神，反吟 / 伏吟
    for d in dongs:
        b = d.get('bian') or {}
        bz = b.get('zhi', '')
        if (d['zhi'], bz) in JINSHEN or (d['zhi'], bz) in TUISHEN:
            flags.add('jinshen')
        if bz and (bz == d['zhi'] or CHONG.get(d['zhi']) == bz):
            flags.add('fanfu')
    if board.bian:
        qxs = [gz[1] for gz in board.qinx]
        bxs = [gz[1] for gz in board.bian.get('qinx', [])]
        if len(bxs) == 6:
            if all(a == b for a, b in zip(qxs, bxs)):
                flags.add('fanfu')          # 卦伏吟
            if all(CHONG.get(a) == b for a, b in zip(qxs, bxs)):
                flags.add('fanfu')          # 卦反吟

    if _has_sanhe(board):
        flags.add('sanhe')

    # 用神两现：按占类取六亲用神时，同一六亲在卦中出现两爻以上
    if cat and cat.get('primary') in LIUQIN_NAMES and item and fu is None:
        if sum(1 for y in board.yaos if y['liuqin'] == cat['primary']) >= 2:
            flags.add('liangxian')

    t = board.type or ''
    if '六冲' in t:
        flags.add('liuchong')
        flags.add('chonghe')
    if '六合' in t:
        flags.add('liuhe')
        flags.add('chonghe')
    if '游魂' in t:
        flags.add('youhun')
    if '归魂' in t:
        flags.add('guihun')
    return flags


# ── 主入口 ──────────────────────────────────────────────────────────────────
def build_board(data, guaci_map=None):
    board = Board(data)
    guaci_map = guaci_map or {}
    return board, parse_guaci(guaci_map.get(board.name, ''))


def build(najia, guaci_map=None, matter='', question='', gender=''):
    """排完盘以后调用：产出 facts / brief / self_check / category。"""
    board = Board(najia.data)
    guaci_map = guaci_map or {}
    ben_ci = parse_guaci(guaci_map.get(board.name, ''))
    bian_ci = parse_guaci(guaci_map.get(board.bian_name(), '')) if board.bian_name() else {}
    der = board.derived()

    text = ('%s %s' % (matter or '', question or '')).strip()
    cat, hits = pick_category(text)
    subj_qin, subj_word = pick_subject_liuqin(text)
    yong, note, fu = pick_yongyao(board, cat, subj_qin, subj_word, gender=gender)

    month_zhi = board.gz.get('month', '')[1] if board.gz.get('month') else ''
    day_zhi = board.gz.get('day', '')[1] if board.gz.get('day') else ''
    rows, score = analyse_yongshen(board, yong, fu, month_zhi, day_zhi)
    level, level_text = verdict_of(score)

    item = yong or ({
        'zhi': fu['zhi'], 'wx': fu['wx'], 'kong': fu['zhi'] in board.xkong,
        'pos': fu['pos'], 'label': '伏神',
    } if fu else None)
    yq = yingqi_candidates(board, item)
    yuanji = analyse_yuanji(board, item, month_zhi, day_zhi)
    scene = analyse_scene(board, cat, yong, fu, rows, level, text, gender,
                          subj_qin, subj_word, month_zhi, day_zhi)

    # 引文按卦中实际情况选（安静/动/独发/空/破/伏/暗动/日破/进神/两现/入墓/
    # 反吟伏吟/三合/三刑/六合六冲/游魂归魂/临日月/合日合月/日冲）
    flags = compute_flags(board, item, fu, month_zhi, day_zhi, cat)
    verbatim, para = pick_citations(flags)

    # 动爻爻辞（本卦）与之卦对应爻辞
    dong_ci = []
    for d in board.all_dong():
        yc = ben_ci['yaos'].get(d['pos'])
        row = {'pos': d['pos'], 'label': d['label'],
               'yu': (yc or {}).get('text', ''), 'xiang': (yc or {}).get('xiang', '')}
        if d.get('bian'):
            bci = bian_ci.get('yaos', {}).get(d['pos']) if isinstance(bian_ci, dict) else None
            row['bian_name'] = board.bian_name()
            row['bian_liuqin'] = d['bian']['liuqin'] + d['bian']['ganzhi']
            row['bian_yu'] = (bci or {}).get('text', '')
        dong_ci.append(row)

    facts = {
        'matter': matter,
        'question': question,
        'gender': gender,
        'ganzhi': dict(board.gz, xunkong=board.xkong),
        'ben': {'name': board.name, 'gong': board.gong + '宫', 'gong_wx': board.gong_wx,
                'type': board.type, 'shi': board.shi, 'ying': board.ying, 'mark': board.mark},
        'bian': {'name': board.bian_name()} if board.bian_name() else {},
        'derived': der,
        'dong': [{'pos': d['pos'], 'label': d['label'], 'liuqin': d['liuqin'], 'ganzhi': d['ganzhi']}
                 for d in board.all_dong()],
        'yaos': board.yaos,
        'category': ({'id': cat['id'], 'label': cat['label'], 'primary': cat['primary'],
                      'assist': cat.get('assist', []), 'note': cat.get('note', ''),
                      'matched': hits} if cat else None),
        'subject': {'liuqin': subj_qin, 'word': subj_word},
        'yongshen': {
            'liuqin': (yong or {}).get('liuqin') if yong else (fu or {}).get('liuqin'),
            'ganzhi': (yong or {}).get('ganzhi') if yong else (fu or {}).get('ganzhi'),
            'pos': (yong or {}).get('pos') if yong else (fu or {}).get('pos'),
            'note': note,
            'fushi': bool(fu),
        },
        'wangshuai': rows,
        'score': score,
        'level': level,
        'yuanji': yuanji,
        'scene': scene,
        'yingqi': yq,
        'citations': {'verbatim': [r['id'] for r in verbatim], 'paraphrase': [r['id'] for r in para]},
        'flags': sorted(flags),
    }

    if cat is not None:
        cat = dict(cat, matched=hits)
    brief = _render_brief(board, ben_ci, bian_ci, der, cat, yong, fu, note, rows, score,
                          level, level_text, yq, verbatim, para, dong_ci, month_zhi, day_zhi,
                          flags, subj_qin, subj_word, yuanji=yuanji, scene=scene)
    checks = _self_check(board, yong, fu, der, dong_ci, cat, verbatim, subj_qin, subj_word)
    return {'facts': facts, 'brief': brief, 'self_check': checks, 'category': cat}


def _render_brief(board, ben_ci, bian_ci, der, cat, yong, fu, note, rows, score,
                  level, level_text, yq, verbatim, para, dong_ci, month_zhi, day_zhi,
                  flags=None, subj_qin=None, subj_word=None, yuanji=None, scene=None):
    L = []
    A = L.append
    A('【解卦材料包 · 由排盘直接推出，不是模型猜的】')
    A('月建 %s（%s） · 日辰 %s（%s） · 旬空 %s' % (
        month_zhi, zhi_wx(month_zhi), day_zhi, zhi_wx(day_zhi), board.xkong))
    A('本卦：%s（%s宫，%s）%s' % (
        board.name, board.gong, board.gong_wx,
        ('，' + board.type) if board.type else ''))
    if board.bian_name():
        A('变卦：%s' % board.bian_name())
    A('互卦：%s　综卦：%s　错卦：%s' % (der['互卦'], der['综卦'], der['错卦']))
    shi_y = board.find_yao(board.shi) or {}
    A('世爻：%s（%s%s%s）　应爻：%s（%s%s）' % (
        shi_y.get('label', ''), shi_y.get('liuqin', ''), shi_y.get('ganzhi', ''), shi_y.get('shen', ''),
        (board.find_yao(board.ying) or {}).get('label', ''),
        (board.find_yao(board.ying) or {}).get('liuqin', ''),
        (board.find_yao(board.ying) or {}).get('ganzhi', '')))
    if board.all_dong():
        A('动爻：%s' % '、'.join(
            '%s（%s%s%s）' % (d['label'], d['liuqin'], d['ganzhi'],
                              '→' + d['bian']['liuqin'] + d['bian']['ganzhi'] if d.get('bian') else '')
            for d in board.all_dong()))
    else:
        A('动爻：无（六爻安静）')
    A('')
    A('一、取用神')
    if subj_qin and subj_qin not in ('世爻', '应爻'):
        A('所问之人：%s（占事里明说「%s」）——《增删卜易·用神章第八》：占%s即以%s为用神' % (
            subj_qin, subj_word, subj_qin, subj_qin))
    elif subj_qin == '世爻':
        A('所问之人：自身（占事里的「%s」）→ 以世爻为用神' % (subj_word or ''))
    if cat:
        A('占类：%s（命中关键词：%s）' % (cat['label'], '、'.join(cat.get('matched') or []) or '—'))
        A('主用神：%s；参看：%s' % (cat['primary'], '、'.join(cat.get('assist') or []) or '无'))
        if cat.get('note'):
            A('%s' % cat['note'])
    else:
        A('占类：未命中分类%s' % ('（按占事所问之人取用神）' if subj_qin else '（占问写得太宽），按自占以世爻为用神。'))
    A('取法：%s' % note)
    if yong:
        A('用神：%s%s（第%d爻，%s）' % (yong['liuqin'], yong['ganzhi'], yong['pos'], yong['label']))
    elif fu:
        A('用神：%s%s（不上卦，伏于第%d爻 %s%s 之下）' % (
            fu['liuqin'], fu['ganzhi'], fu['pos'], fu['fei']['liuqin'], fu['fei']['ganzhi']))
    A('')
    A('二、用神旺衰（机械合参，逐条有据）')
    for r in rows:
        A('· [%s] %s（%+g）' % (r['src'], r['detail'], r['delta']))
    A('小计：%+g → %s。%s' % (score, level, level_text))
    A('')
    A('三、原神 / 忌神 / 仇神（按用神五行推：生用神者原神、克用神者忌神、克原神者仇神）')
    if yuanji:
        for key, label in (('yuan', '原神'), ('ji', '忌神'), ('chou', '仇神')):
            info = yuanji.get(key) or {}
            A('· %s%s（%s）：%s' % (
                label, info.get('liuqin', ''), info.get('wx', ''), info.get('summary', '')))
    else:
        A('· 用神未定，原神 / 忌神 / 仇神无从推。')
    A('')
    A('四、场景判断（同一卦，占不同的事，吉凶不同）')
    if scene:
        A('本占类：%s' % (scene.get('category_label') or '未命中占类'))
        A('本类焦点：%s' % scene.get('focus', ''))
        if scene.get('role_eval'):
            A('本类六亲角色（卦中状态 + 对本案的作用）：')
            for re in scene['role_eval']:
                pol = ('〔%s〕' % re['polarity']) if re.get('polarity') and re['polarity'] != '中性' else ''
                eff = (' → ' + re['effect']) if re.get('effect') else ''
                A('· %s%s：%s' % (re['liuqin'], pol, re.get('meaning', '')))
                A('    %s%s' % (re.get('detail', ''), eff))
        kf = scene.get('key_factors') or {}
        if kf.get('positive'):
            A('加分项（按用神五行生克，落到占类还要按上面角色判断）：%s' % '；'.join(kf['positive']))
        if kf.get('negative'):
            A('减分项（同上）：%s' % '；'.join(kf['negative']))
        A('断语：%s' % scene.get('outcome', ''))
        if scene.get('contrast'):
            A('同卦异事：%s' % scene['contrast'])
    else:
        A('断语：%s' % level_text)
    A('')
    A('五、情景对照（按未知前提逐条对卦，每条写「依据 + 结论 + 做法」）')
    if scene:
        for i, b in enumerate(scene.get('scenario_branches') or [], 1):
            A('%d. %s' % (i, b))
    else:
        A('1. 按所问之事列出未知前提，分别对卦。')
    A('')
    A('六、应期候选（按日计，列最有依据的几支）')
    if yq:
        for r in yq:
            A('· %s：%s%s' % (r['kind'], r['zhi'], ('，最近 ' + r['date']) if r['date'] else ''))
    else:
        A('· 无')
    if scene and scene.get('timing_note'):
        A('本类应期取法：%s' % scene['timing_note'])
    A('')
    A('七、卦爻辞（周易体系，供引象意；是否取用见下）')
    if ben_ci.get('guaci'):
        A('本卦卦辞：%s' % ben_ci['guaci'])
    if ben_ci.get('xiang'):
        A('大象：%s' % ben_ci['xiang'])
    for d in dong_ci:
        if d.get('yu'):
            A('%s：%s' % (d['label'], d['yu']))
        if d.get('xiang'):
            A('　小象：%s' % d['xiang'])
    if not dong_ci:
        A('（六爻安静，无动爻爻辞；按变占取本卦卦辞）')
    if board.bian_name() and bian_ci.get('guaci'):
        A('之卦卦辞：%s' % bian_ci['guaci'])
    A('多爻变占取法（转述，非原文）：%s' % bianzhan_rule(len(board.all_dong())))
    A('')
    if flags:
        A('卦况：%s（引文按这些条件检索，没命中的情况不塞）' % '、'.join(sorted(flags)))
        A('')
    A('八、引文（原文，可加引号）')
    for r in verbatim:
        A('· %s：%s（%s）' % (r.get('topic', ''), r.get('quote', ''), r.get('source', '')))
    A('')
    A('九、转述规则（非原文，只能讲意思，不得加引号称「原文」）')
    for r in para:
        A('· %s：%s（%s）' % (r.get('topic', ''), r.get('rule', ''), r.get('source', '')))
    return '\n'.join(L)


def _self_check(board, yong, fu, der, dong_ci, cat, verbatim, subj_qin=None, subj_word=None):
    """核对清单：写解读时逐条对，任何一条对不上就是解错。"""
    names = [board.name] + ([board.bian_name()] if board.bian_name() else []) + [der['互卦'], der['综卦'], der['错卦']]
    uniq = list(dict.fromkeys([n for n in names if n]))
    checks = [
        '卦名只用这几个：%s（别自己加别的卦名）' % '、'.join(uniq),
        '本卦%s%s' % (board.name, ('之' + board.bian_name()) if board.bian_name() else '（无变卦，六爻安静）'),
        '动爻：%s' % ('、'.join(d['label'] for d in board.all_dong()) if board.all_dong() else '无'),
        '用神：%s' % (
            ('%s%s（第%d爻）' % (yong['liuqin'], yong['ganzhi'], yong['pos'])) if yong
            else (('%s%s（伏神）' % (fu['liuqin'], fu['ganzhi'])) if fu else '未定')),
        '月建%s、日辰%s、旬空%s（引用干支必须与之一致）' % (
            board.gz.get('month', ''), board.gz.get('day', ''), board.xkong),
        '引文只能用「八、引文（原文）」里的条目；「九」里的是转述，不得加引号',
        '六爻纳甲（用神旺衰）与周易卦爻辞（象意）是两套断法：可以用爻辞说象，但不能把爻辞当纳甲吉凶的证据，也不能反过来',
        '断语必须按占类落到所问之事上（材料包「四、场景判断」）：同一卦换占类，六亲角色与吉凶相反，不许脱开占类说笼统的吉凶',
        '必须写原神、忌神、仇神（材料包「三」），并逐条写情景对照（材料包「五」）',
        '断语明确：不得用「可能 / 大概 / 也许 / 或许 / 倾向 / 不一定 / 似乎 / 大约」这类不确定词；条件不同的情况用「若是…则…」分开写',
    ]
    if cat:
        checks.append('占类按「%s」取%s；若要改用神，必须写明理由' % (cat['label'], cat['primary']))
    if subj_qin and subj_qin not in ('世爻', '应爻'):
        checks.append('占事明说所问之人「%s」→ 用神取%s；若要改用神，必须写明理由' % (subj_word, subj_qin))
    if fu:
        checks.append('用神不上卦，必须说明是伏神、伏在第几爻谁之下，不得直接当作用神在卦中')
    return checks
