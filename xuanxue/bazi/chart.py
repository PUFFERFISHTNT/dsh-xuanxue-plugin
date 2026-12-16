# -*- coding: utf-8 -*-
"""八字排盘：公历/农历 → 四柱、十神、藏干、纳音、旬空、五行分、旺衰、格局、大运。

历法（立春换年、节气换月、子时、命宫、胎元、起运时刻）交给 lunar_python；
其余全在这张表里自己算：十神、藏干、纳音、旬空、十二长生、五行分、旺衰、
大运干支。算死的数逐项和旧引擎对拍（tools/diff_bazi.py）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from lunar_python import Lunar, Solar

from . import tables as T

POS = ('年', '月', '日', '时')


@dataclass(frozen=True)
class Pillar:
    pos: str
    gan: str
    zhi: str
    gan_wuxing: str
    zhi_wuxing: str
    gan_ten_god: str          # 日柱天干写「日主」
    zhi_ten_god: str          # 地支主气十神
    hidden: tuple             # ((gan, wuxing, ten_god, weight), ...)
    nayin: str
    di_shi: str               # 日主在此支的十二长生
    xunkong: bool             # 支落空亡

    def as_dict(self):
        return {
            'pos': self.pos, 'gan': self.gan, 'zhi': self.zhi,
            'gan_wuxing': self.gan_wuxing, 'zhi_wuxing': self.zhi_wuxing,
            'gan_ten_god': self.gan_ten_god, 'zhi_ten_god': self.zhi_ten_god,
            'hidden': [list(h) for h in self.hidden],
            'nayin': self.nayin, 'di_shi': self.di_shi, 'xunkong': self.xunkong,
        }


@dataclass
class BaziChart:
    gender: str
    solar: dict
    lunar_text: str
    pillars: tuple
    day_master: str
    day_master_wuxing: str
    xunkong: tuple
    wuxing_scores: dict
    strength: dict
    pattern: dict
    relations: list = field(default_factory=list)
    shensha: dict = field(default_factory=dict)
    dayun: dict = field(default_factory=dict)
    minggong: str = ''
    taiyuan: str = ''
    jieqi: dict = field(default_factory=dict)


def _make_pillar(pos, gan, zhi, day_gan, xunkong_pair):
    hidden = tuple(
        (g, T.GAN_WUXING[g], T.ten_god(day_gan, g), w)
        for g, w in T.HIDDEN_STEMS[zhi]
    )
    return Pillar(
        pos=pos,
        gan=gan, zhi=zhi,
        gan_wuxing=T.GAN_WUXING[gan], zhi_wuxing=T.ZHI_WUXING[zhi],
        gan_ten_god='日主' if pos == '日' else T.ten_god(day_gan, gan),
        zhi_ten_god=T.ten_god(day_gan, hidden[0][0]),
        hidden=hidden,
        nayin=T.nayin(gan, zhi),
        di_shi=T.chang_sheng(day_gan, zhi),
        xunkong=zhi in xunkong_pair,
    )


def _relations(pillars):
    """天干五合/相冲、地支六合/六冲/六害/相破/三合/三会/相刑（同类只记一次）。"""
    out = []
    gans = [p.gan for p in pillars]
    zhis = [p.zhi for p in pillars]

    seen = set()
    for i in range(4):
        for j in range(i + 1, 4):
            a, b = gans[i], gans[j]
            if T.GAN_HE.get(a) == b:
                key = ('天干合', frozenset((a, b)))
                if key not in seen:
                    seen.add(key)
                    out.append('天干合：%s%s（%s%s）' % (a, b, POS[i], POS[j]))
            if T.GAN_CHONG.get(a) == b:
                key = ('天干冲', frozenset((a, b)))
                if key not in seen:
                    seen.add(key)
                    out.append('天干冲：%s%s（%s%s）' % (a, b, POS[i], POS[j]))

    for i in range(4):
        for j in range(i + 1, 4):
            a, b = zhis[i], zhis[j]
            if T.ZHI_LIUHE.get(a) == b:
                out.append('支六合：%s%s（%s%s）' % (a, b, POS[i], POS[j]))
            if T.ZHI_CHONG.get(a) == b:
                out.append('支六冲：%s%s（%s%s）' % (a, b, POS[i], POS[j]))
            if T.ZHI_HAI.get(a) == b:
                out.append('支六害：%s%s（%s%s）' % (a, b, POS[i], POS[j]))
            if T.ZHI_PO.get(a) == b:
                out.append('支相破：%s%s（%s%s）' % (a, b, POS[i], POS[j]))
            if T.ZHI_XING.get(a) == b or T.ZHI_XING.get(b) == a:
                if a == b:
                    out.append('支自刑：%s（%s%s）' % (a, POS[i], POS[j]))
                else:
                    out.append('支相刑：%s%s（%s%s）' % (a, b, POS[i], POS[j]))

    for a, b, c, wx in T.ZHI_SANHE:
        hit = [POS[i] for i, z in enumerate(zhis) if z in (a, b, c)]
        if len(hit) == 3:
            out.append('三合局：%s%s%s → %s（%s）' % (a, b, c, wx, '/'.join(hit)))
    for a, b, c, wx in T.ZHI_SANHUI:
        hit = [POS[i] for i, z in enumerate(zhis) if z in (a, b, c)]
        if len(hit) == 3:
            out.append('三会局：%s%s%s → %s（%s）' % (a, b, c, wx, '/'.join(hit)))
    return out


def _shensha(pillars, day_gan, year_zhi, day_zhi):
    """神煞：日干系（天乙/文昌/禄/羊刃）、三合系（桃花/驿马/华盖/将星/劫煞/亡神）、
    年支系（孤辰/寡宿）、月支系（月德）。每条的查法写在注释里。"""
    hits = {}

    def add(name, pos):
        hits.setdefault(name, [])
        if pos not in hits[name]:
            hits[name].append(pos)

    for p in pillars:
        # 日干系
        if p.zhi in T.TIANYI[day_gan]:
            add('天乙贵人', p.pos)
        if p.zhi == T.WENCHANG[day_gan]:
            add('文昌', p.pos)
        if p.zhi == T.LUSHEN[day_gan]:
            add('禄神', p.pos)
        if p.zhi == T.YANGREN[day_gan]:
            add('羊刃', p.pos)
        # 三合系：年支或日支起
        for base in (year_zhi, day_zhi):
            if p.zhi == T.TAOHUA[base]:
                add('桃花', p.pos)
            if p.zhi == T.YIMA[base]:
                add('驿马', p.pos)
            if p.zhi == T.HUAGAI[base]:
                add('华盖', p.pos)
            if p.zhi == T.JIANGXING[base]:
                add('将星', p.pos)
            if p.zhi == T.JIESHA[base]:
                add('劫煞', p.pos)
            if p.zhi == T.WANGSHEN[base]:
                add('亡神', p.pos)
        # 年支系
        if p.zhi == T.GUCHEN[year_zhi]:
            add('孤辰', p.pos)
        if p.zhi == T.GUASU[year_zhi]:
            add('寡宿', p.pos)
    # 月德：月支 → 天干
    yuede_gan = T.YUEDE[pillars[1].zhi]
    for p in pillars:
        if p.gan == yuede_gan:
            add('月德', p.pos)
    return hits


def _strength(pillars, day_gan, scores):
    """旺衰：扶抑口径——同我（比劫）+ 生我（印枭）占总分的比例。
    再补三句看得见的依据：得令（月支主气）、得地（四支里的根）、得势（天干帮手）。"""
    day_wx = T.GAN_WUXING[day_gan]
    gen_wx = next(k for k, v in T.SHENG.items() if v == day_wx)  # 生我的五行
    support = scores[day_wx] + scores[gen_wx]
    total = sum(scores.values())
    ratio = round(support / total, 3) if total else 0.0

    month_main_wx = T.GAN_WUXING[pillars[1].hidden[0][0]]
    if month_main_wx == day_wx:
        de_ling = '得令'
    elif month_main_wx == gen_wx:
        de_ling = '得生'
    elif T.SHENG[day_wx] == month_main_wx:
        de_ling = '失令（泄）'
    elif T.KE[day_wx] == month_main_wx:
        de_ling = '失令（耗）'
    else:
        de_ling = '失令（克）'

    roots = []   # 地支藏干里的比劫
    helpers = []  # 天干里的比劫/印枭
    for p in pillars:
        for g, _wx, god, _w in p.hidden:
            if god in ('比', '劫'):
                roots.append('%s支%s藏%s' % (p.pos, p.zhi, g))
        if p.pos != '日' and p.gan_ten_god in ('比', '劫', '印', '枭'):
            helpers.append('%s干%s（%s）' % (p.pos, p.gan, T.TEN_GOD_FULL[p.gan_ten_god]))

    if ratio >= 0.5:
        level = '身强'
    elif ratio >= 0.45:
        level = '中和'
    else:
        level = '身弱'

    return {
        'support': support,
        'total': total,
        'ratio': ratio,
        'level': level,
        'de_ling': de_ling,
        'roots': roots,
        'helpers': helpers,
        'day_wuxing': day_wx,
        'generator_wuxing': gen_wx,
    }


def _pattern(pillars, day_gan):
    month = pillars[1]
    main_god = month.zhi_ten_god
    if month.di_shi == '临官':
        name = '建禄格'
    elif month.di_shi == '帝旺':
        # 羊刃只论阳干；阴干月令帝旺按劫财看（月劫格）
        name = '阳刃格' if T.GAN_YANG[day_gan] else '月劫格'
    else:
        name = T.TEN_GOD_FULL[main_god] + '格'
    tou = []
    for g, _wx, god, _w in month.hidden:
        for p in pillars:
            if p.pos != '日' and p.gan == g:
                tou.append('%s干%s（%s）' % (p.pos, g, T.TEN_GOD_FULL[god]))
    return {
        'month_zhi': month.zhi,
        'month_main_gan': month.hidden[0][0],
        'month_main_god': main_god,
        'name': name,
        'tou_gan': tou,
    }


def _dayun(ba, month_pillar, gender, birth_year):
    yun = ba.getYun(1 if gender == 'male' else 0)
    forward = bool(yun.isForward())
    start_solar = yun.getStartSolar()
    start_year = start_solar.getYear()
    start_age = start_year - birth_year + 1  # 虚岁，同 lunar_python 的 DaYun
    i = T.JIAZI_INDEX[month_pillar.gan + month_pillar.zhi]
    step = 1 if forward else -1
    items = []
    for k in range(1, 13):
        gz = T.JIAZI60[(i + step * k) % 60]
        items.append({
            'pillar': gz,
            'start_age': start_age + (k - 1) * 10,
            'start_year': start_year + (k - 1) * 10,
        })
    return {
        'forward': forward,
        'qiyun': {
            'years': yun.getStartYear(),
            'months': yun.getStartMonth(),
            'days': yun.getStartDay(),
            'solar': start_solar.toYmd(),
        },
        'start_age': start_age,
        'pillars': items,
    }


def build(year, month, day, hour=0, minute=0, gender='male', calendar='solar', leap=False):
    """排一张八字盘。calendar='solar' 公历 / 'lunar' 农历（leap=True 闰月）。"""
    if gender not in ('male', 'female'):
        raise ValueError("gender 只能是 'male' 或 'female'")
    if calendar == 'solar':
        solar = Solar.fromYmdHms(int(year), int(month), int(day), int(hour), int(minute), 0)
        lunar = solar.getLunar()
    elif calendar == 'lunar':
        m = -int(month) if leap else int(month)
        lunar = Lunar.fromYmdHms(int(year), m, int(day), int(hour), int(minute), 0)
        solar = lunar.getSolar()
    else:
        raise ValueError("calendar 只能是 'solar' 或 'lunar'")

    ba = lunar.getEightChar()
    # 子初换日（23:00 起算次日）：lunar_python 默认 sect=2 会把晚子时排成日柱当天、时干次日，
    # 拼出日主错位的盘；BaziQA / 出题老师口径都是 23 点换日，用 sect=1 让日柱与时柱一致。
    ba.setSect(1)
    gans = (ba.getYearGan(), ba.getMonthGan(), ba.getDayGan(), ba.getTimeGan())
    zhis = (ba.getYearZhi(), ba.getMonthZhi(), ba.getDayZhi(), ba.getTimeZhi())
    day_gan = gans[2]
    xk = T.xun_kong(gans[2], zhis[2])

    pillars = tuple(
        _make_pillar(POS[i], gans[i], zhis[i], day_gan, xk) for i in range(4)
    )

    # 五行分数：四干各 5；四支藏干按权重；月支再加一遍（得令加权）
    scores = {w: 0 for w in T.WUXING}
    for p in pillars:
        scores[p.gan_wuxing] += 5
    for p in pillars:
        for _g, wx, _god, w in p.hidden:
            scores[wx] += w
    for _g, wx, _god, w in pillars[1].hidden:
        scores[wx] += w

    prev_jq = lunar.getPrevJie()
    next_jq = lunar.getNextJie()
    jieqi = {
        'month_zhi': pillars[1].zhi,
        'prev': prev_jq.getName(),
        'prev_time': prev_jq.getSolar().toYmdHms(),
        'next': next_jq.getName(),
        'next_time': next_jq.getSolar().toYmdHms(),
    }

    chart = BaziChart(
        gender='男' if gender == 'male' else '女',
        solar={'year': solar.getYear(), 'month': solar.getMonth(), 'day': solar.getDay(),
               'hour': solar.getHour(), 'minute': solar.getMinute()},
        lunar_text='%s年%s月%s日' % (lunar.getYearInChinese(), lunar.getMonthInChinese(),
                                    lunar.getDayInChinese()),
        pillars=pillars,
        day_master=day_gan,
        day_master_wuxing=T.GAN_WUXING[day_gan],
        xunkong=xk,
        wuxing_scores=scores,
        strength=_strength(pillars, day_gan, scores),
        pattern=_pattern(pillars, day_gan),
        relations=_relations(pillars),
        shensha=_shensha(pillars, day_gan, zhis[0], zhis[2]),
        dayun=_dayun(ba, pillars[1], gender, solar.getYear()),
        minggong=ba.getMingGong(),
        taiyuan=ba.getTaiYuan(),
        jieqi=jieqi,
    )
    return chart


def to_dict(chart: BaziChart) -> dict:
    return {
        'gender': chart.gender,
        'solar': chart.solar,
        'lunar_text': chart.lunar_text,
        'pillars': [p.as_dict() for p in chart.pillars],
        'day_master': chart.day_master,
        'day_master_wuxing': chart.day_master_wuxing,
        'xunkong': list(chart.xunkong),
        'wuxing_scores': chart.wuxing_scores,
        'strength': chart.strength,
        'pattern': chart.pattern,
        'relations': chart.relations,
        'shensha': chart.shensha,
        'dayun': chart.dayun,
        'minggong': chart.minggong,
        'taiyuan': chart.taiyuan,
        'jieqi': chart.jieqi,
    }
