import json
import logging
import os
from pathlib import Path
from lunarcalendar import Converter

import arrow
from jinja2 import Template

from .const import GANS
from .const import GUA5
from .const import GUA64
from .const import GUAS
from .const import SYMBOL
from .const import XING5
from .const import YAOS
from .const import ZHI5
from .const import ZHIS
from .utils import get_god6
from .utils import get_guaci
from .utils import get_najia
from .utils import get_qin6
from .utils import get_type
from .utils import GZ5X
from .utils import palace
from .utils import set_shi_yao

logging.basicConfig(level='INFO')
logger = logging.getLogger(__name__)


class Najia(object):

    def __init__(self, verbose=None):
        self.verbose = (verbose, 2)[verbose > 2] or 0
        self.bian = None  # 变卦
        self.hide = None  # 伏神
        self.data = None

    @staticmethod
    def _gz(cal):
        """
        获取干支
        :param cal:
        :return:
        """
        return GANS[cal.tg] + ZHIS[cal.dz]

    @staticmethod
    def _cn(cal):
        """
        转换中文干支
        :param cal:
        :return:
        """
        return GANS[cal.tg] + ZHIS[cal.dz]

    @staticmethod
    def _daily(date=None):
        """
        计算日期
        :param date:
        :return:
        """
        # lunar = sxtwl.Lunar()
        # daily = lunar.getDayBySolar(date.year, date.month, date.day)
        # hour = lunar.getShiGz(daily.Lday2.tg, date.hour)

        from lunar_python import Solar

        solar = Solar.fromYmdHms(date.year, date.month, date.day, date.hour, 0, 0)
        lunar = solar.getLunar()

        ganzi = lunar.getBaZi()

        result = {
            # 'xkong': xkong(''.join([GANS[daily.Lday2.tg], ZHIS[daily.Lday2.dz]])),
            'xkong': lunar.getDayXunKong(),
            # 'month': daily.Lmonth2,
            # 'year' : daily.Lyear2,
            # 'day'  : daily.Lday2,
            # 'hour' : hour,
            # 'cn'   : {
            #     'month': self._gz(daily.Lmonth2),
            #     'year' : self._gz(daily.Lyear2),
            #     'day'  : self._gz(daily.Lday2),
            #     'hour' : self._gz(hour),
            # },
            'gz': {
                'month': ganzi[1],
                'year': ganzi[0],
                'day': ganzi[2],
                'hour': ganzi[3],
            }
        }
        # pprint(result)
        return result

    @staticmethod
    def _hidden(gong=None, qins=None):
        """
        计算伏神卦

        :param gong:
        :param qins:
        :return:
        """
        if gong is None:
            raise Exception('')

        if qins is None:
            raise Exception('')

        if len(set(qins)) < 5:
            mark = YAOS[gong] * 2

            logger.debug(mark)

            # 六亲
            qin6 = [(get_qin6(XING5[int(GUA5[gong])], ZHI5[ZHIS.index(x[1])])) for x in get_najia(mark)]

            # 干支五行
            qinx = [GZ5X(x) for x in get_najia(mark)]
            seat = [qin6.index(x) for x in list(set(qin6).difference(set(qins)))]

            return {
                'name': GUA64.get(mark),
                'mark': mark,
                'qin6': qin6,
                'qinx': qinx,
                'seat': seat,
            }

        return None

    @staticmethod
    def _transform(params=None, gong=None):
        """
        计算变卦

        :param params:
        :return:
        """

        if params is None:
            raise Exception('')

        if type(params) == str:
            params = [x for x in params]

        if len(params) < 6:
            raise Exception('')

        if 3 in params or 4 in params:
            mark = ''.join(['1' if v in [1, 4] else '0' for v in params])
            qin6 = [(get_qin6(XING5[int(GUA5[gong])], ZHI5[ZHIS.index(x[1])])) for x in get_najia(mark)]
            qinx = [GZ5X(x) for x in get_najia(mark)]

            return {
                'name': GUA64.get(mark),
                'mark': mark,
                'qin6': qin6,
                'qinx': qinx,
                'gong': GUAS[palace(mark, set_shi_yao(mark)[0])],
            }

        return None

    # def origin_compile(self, params=None, gender=None, date=None, title=None, guaci=False, **kwargs):
    #     """
    #     根据参数编译卦

    #     :param guaci:
    #     :param title:
    #     :param gender:
    #     :param params:
    #     :param date:
    #     :return:
    #     """

    #     title = (title, '')[not title]
    #     solar = arrow.now() if date is None else arrow.get(date)
    #     lunar = self._daily(solar)

    #     # gender = '男' if gender == 1 else '女'
    #     gender = ('', gender)[bool(gender)]

    #     # 卦码
    #     mark = ''.join([str(int(p) % 2) for p in params])

    #     shiy = set_shi_yao(mark)  # 世应爻

    #     # 卦宫
    #     gong = palace(mark, shiy[0])  # 卦宫

    #     # 卦名
    #     name = GUA64[mark]

    #     # 六亲
    #     qin6 = [(get_qin6(XING5[int(GUA5[gong])], ZHI5[ZHIS.index(x[1])])) for x in get_najia(mark)]
    #     qinx = [GZ5X(x) for x in get_najia(mark)]

    #     # logger.debug(qin6)

    #     # 六神
    #     # god6 = God6(''.join([GANS[lunar['day'].tg], ZHIS[lunar['day'].dz]]))
    #     god6 = get_god6(lunar['gz']['day'])

    #     # 动爻位置
    #     dong = [i for i, x in enumerate(params) if x > 2]
    #     # logger.debug(dong)

    #     # 伏神
    #     hide = self._hidden(gong, qin6)

    #     # 变卦
    #     bian = self._transform(params=params, gong=gong)

    #     self.data = {
    #         'params': params,
    #         'gender': gender,
    #         'title': title,
    #         'guaci': guaci,
    #         'solar': solar,
    #         'lunar': lunar,
    #         'god6': god6,
    #         'dong': dong,
    #         'name': name,
    #         'mark': mark,
    #         'gong': GUAS[gong],
    #         'shiy': shiy,
    #         'qin6': qin6,
    #         'qinx': qinx,
    #         'bian': bian,
    #         'hide': hide,
    #     }

    #     # logger.debug(self.data)

    #     return self
    def compile(self, params=None, gender=None, date=None, title=None, guaci=False, **kwargs):
        """
        根据参数编译卦

        :param guaci:
        :param title:
        :param gender:
        :param params: 手动卦爻参数（时间起卦时留空）
        :param date: 日期时间元组，格式为(年,月,日,时,分)，例如(2025,3,23,12,56)
        :return:
        """

        title = (title, '')[not title]
        
        # 处理日期输入
        if date is None:
            solar = arrow.now()  # 默认当前时间
        else:
            # 解析元组为公历时间
            year, month, day, hour, minute = date
            solar = arrow.get(year, month, day, hour, minute)
        gz = self._daily(solar)  # 获取农历信息

        lunar = Converter.Solar2Lunar(solar)

        # 时间起卦逻辑（当params为空时触发）
        if params is None:
            year_dz = gz['gz']['year'][1]    # 年支（如"子"）
            month = lunar.month           # 农历月
            day = lunar.day             # 农历日
            hour_dz = gz['gz']['hour'][1]     # 时支（如"午"）

            # 地支到数字的映射
            dz_map = {'子':1, '丑':2, '寅':3, '卯':4, '辰':5, '巳':6, 
                    '午':7, '未':8, '申':9, '酉':10, '戌':11, '亥':12}
            year_num = dz_map.get(year_dz, 1)
            hour_num = dz_map.get(hour_dz, 1)

            # 计算卦数
            sum_upper = year_num + month + day
            upper_num = sum_upper % 8 or 8         # 上卦（模8，余0取8）
            sum_lower = sum_upper + hour_num
            lower_num = sum_lower % 8 or 8         # 下卦
            dong_yao = sum_lower % 6 or 6         # 动爻（模6，余0取6）

            # 卦数转二进制爻（乾[1]=111，坤[8]=000）
            gua_yao = {
                1:[1,1,1], 2:[1,1,0], 3:[1,0,1], 4:[1,0,0],
                5:[0,1,1], 6:[0,1,0], 7:[0,0,1], 8:[0,0,0]
            }
            six_yao = gua_yao[lower_num] + gua_yao[upper_num]  # 下卦+上卦

            # 生成params数组（动爻标记为2/3）
            params = []
            for i, y in enumerate(six_yao):
                is_dong = (i == dong_yao - 1)
                if is_dong:
                    params.append(3 if y == 1 else 4)  # 动爻：3=老阳，4=老阴
                else:
                    params.append(1 if y == 1 else 2)  # 静爻：1=少阳，2=少阴
        
        # 后续原有逻辑保持不变
        gender = ('', gender)[bool(gender)]
        mark = ''.join([str(int(p)%2) for p in params])
        shiy = set_shi_yao(mark)
        gong = palace(mark, shiy[0])
        name = GUA64[mark]
        qin6 = [get_qin6(XING5[int(GUA5[gong])], ZHI5[ZHIS.index(x[1])]) for x in get_najia(mark)]
        qinx = [GZ5X(x) for x in get_najia(mark)]
        god6 = get_god6(gz['gz']['day'])
        dong = [i for i, x in enumerate(params) if x > 2]
        hide = self._hidden(gong, qin6)
        bian = self._transform(params=params, gong=gong)

        self.data = {
            'params': params,
            'gender': gender,
            'title': title,
            'guaci': guaci,
            'solar': solar,
            'lunar': gz,
            'god6': god6,
            'dong': dong,
            'name': name,
            'mark': mark,
            'gong': GUAS[gong],
            'shiy': shiy,
            'qin6': qin6,
            'qinx': qinx,
            'bian': bian,
            'hide': hide,
        }
        return self

    def gua_type(self, i):
        return

    def render(self):
        """

        :return:
        """
        tpl = Path(__file__).parent / 'data' / 'standard.tpl'
        tpl = tpl.read_text(encoding='utf-8')

        empty = '\u3000' * 6
        # 模板用的是「显示用」的结构体，不能直接拿 self.data 来改：
        # 旧代码把 self.data 当行容器，render 一次就把 bian.qin6 / bian.mark / shiy
        # 覆盖成字符串，后面的解卦再读就全是脏数据（2026-12-04 世应用神因此算错）。
        rows = dict(self.data)
        if isinstance(rows.get('bian'), dict):
            rows['bian'] = dict(rows['bian'])
        if isinstance(rows.get('hide'), dict):
            rows['hide'] = dict(rows['hide'])

        # symbal = ['━　━', '━━━━', '━　━', '○→', '×→']
        # yaos = ['▅▅  ▅▅', '▅▅▅▅▅▅', '▅▅  ▅▅', '○→', '×→']
        symbal = SYMBOL[self.verbose]

        rows['dyao'] = [symbal[x] if x in (3, 4) else '' for x in self.data['params']]

        rows['main'] = {}
        rows['main']['mark'] = [symbal[int(x)] for x in self.data['mark']]
        rows['main']['type'] = get_type(self.data['mark'])

        rows['main']['gong'] = rows['gong']
        rows['main']['name'] = rows['name']
        rows['main']['indent'] = '\u3000' * 2

        if rows.get('hide'):
            rows['hide']['qin6'] = [' %s%s ' % (rows['hide']['qin6'][x], rows['hide']['qinx'][x]) if x in rows['hide']['seat'] else empty for x in range(0, 6)]
            rows['main']['indent'] += empty
        else:
            rows['main']['indent'] += '\u3000' * 1
            rows['hide'] = {'qin6': ['  ' for _ in range(0, 6)]}

        rows['main']['display'] = '{indent}{name} ({gong}-{type})'.format(**rows['main'])

        if rows.get('bian'):
            hide = (8, 19)[bool(rows.get('hide'))]
            rows['bian']['type'] = get_type(rows['bian']['mark'])
            rows['bian']['indent'] = (hide - len(rows['main']['display'])) * '\u3000'

            if rows['bian']['qin6']:
                # 变卦六亲问题
                rows['bian']['qin6'] = [f'{rows["bian"]["qin6"][x]}{rows["bian"]["qinx"][x]}' if x in self.data['dong'] else f'  {rows["bian"]["qin6"][x]}{rows["bian"]["qinx"][x]}'
                                        for x in range(0, 6)]

            if rows['bian']['mark']:
                rows['bian']['mark'] = [x for x in rows['bian']['mark']]
                rows['bian']['mark'] = [symbal[int(rows['bian']['mark'][x])] for x in range(0, 6)]
        else:
            rows['bian'] = {'qin6': [' ' for _ in range(0, 6)], 'mark': [' ' for _ in range(0, 6)]}

        shiy = []

        # 显示世应字
        for x in range(0, 6):
            if x == self.data['shiy'][0] - 1:
                shiy.append('世')
            elif x == self.data['shiy'][1] - 1:
                shiy.append('应')
            else:
                shiy.append('  ')

        # 注意：rows 就是 self.data，直接写 'shiy' 会把「世应元组」覆盖成显示用列表，
        # 之后任何要拿 data['shiy'][0] 当爻位用的代码都会拿到字符串。渲染完复原。
        _shiy_raw = self.data.get('shiy')
        rows['shiy'] = shiy

        if self.data['guaci']:
            rows['guaci'] = get_guaci(rows['name'])
            # rows['guaci'] = json.load(open(os.path.join(os.path.dirname(__file__), 'data/dd.json'))).get(rows['name'])
            # rows['guaci'] = rows.get('guaci', '').replace('********************', '').replace('　象曰：', '象曰：')

        template = Template(tpl)
        try:
            return template.render(**rows)
        finally:
            if _shiy_raw is not None:
                self.data['shiy'] = _shiy_raw

    def export(self):
        solar, params = self.data
        return solar, params

    def predict(self):
        return
    
    def export_origin(self):
        return self.data