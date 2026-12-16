# 六爻起卦插件（DeepSeek Harness / DSH）

一个用于 **DeepSeek Harness（DSH）** 的**插件目录级**工具插件：把传统**六爻纳甲筮法**起卦排盘能力带给 AI agent。用户需要占测时，agent 会智能调用 `liuyao_qigua` 工具排出一个完整卦盘，然后在回答中完整展示卦盘，并依据六爻理论进行专业解卦分析。

> 命理分析仅供决策参考，不构成绝对结论。

---

## ✨ 本版核心改进（v0.2.0）

旧版只是一个 agent preset 目录，`agent.cordis.yml` 里**硬编码了本机绝对路径**的 `pythonPath`，换机器即失效，且需要手动 `pip install`。本版改为：

| 能力 | 旧版 | 新版 |
| --- | --- | --- |
| 安装位置 | 手工塞进 `.agent-presets/` | **标准插件目录** `<harness>/plugins/dsh-liuyao-plugin/`（profile overlay 挂载，无需 pnpm/改 package.json） |
| Python 环境 | 手动 `pip install` + 写死绝对路径 | **插件内部自包含**：自动在本目录创建 `.venv` + 安装依赖（官方 PyPI → 清华 → 阿里云 自动回退） |
| agent 预设 | 手工复制 preset.yml / agent.cordis.yml | 插件加载时**自动部署**到 `.agent-presets/liuyao`（幂等），也可一键脚本部署 |
| AI 自动配置 | 无 | **AI 读取本仓库后运行 `node setup.mjs` 即可**：环境 + 插件目录 + agent 预设全部自动就绪 |

---

## 🆕 v0.3.0：两种真随机起卦 + 断卦引文

- **起卦法从 3 种扩到 5 种**：新增 `dayan`（大衍筮法，十八变）与 `coin`（铜钱三枚六掷），都用系统熵源，是真随机；
  `current` / `datetime` 仍是时间起卦（邵康节法，同一时辰同卦），`manual` 不变。
- **每种起卦法都标出处**：大衍法引《周易·系辞上传》原文；卦盘里直接打印起卦法与六爻值（自下而上）。
- **解卦带引文**：取用神、世应、动爻、月建日辰、旺相、旬空、月破、六神，逐条注明《增删卜易》《黄金策》篇名并附原文；
  数据收在 `citations.json`，工具输出的「断卦提要」与解卦提示词共用同一份，避免两处写岔。
- **测试**：`npm test` 跑 17 项起卦/排盘/引文测试（含 2 万卦的大衍分布与理论值比对）。
- **不改契约**：`liuyao_qigua` 的参数名、返回结构、`1/2/3/4` 爻约定、既有 agent preset 全部不变（只增字段与枚举值）。

---

## 🆕 v0.8.0：知识库（六爻引文扩容 + 八字十神 / 格局 / 调候）

- **六爻引文两档一起扩**：`citations.json` 原文 11 → 35 条，`lore/rules-extra.json` 转述 8 → 23 条；
  新增条目逐句据中文维基文库《增删卜易》核对（2026-12-17）。收进用神元神忌神、元神衰旺、克处逢生、
  动静生克、动变作用范围、暗动、动散、卦变生克墓绝、反吟伏吟、生旺墓绝、飞伏神、进神退神、
  随鬼入墓、独发独静、用神两现、六合/三合/六冲、三刑、应期总注、归魂游魂、日辰冲爻等篇。
- **引文按卦况检索**：`when` 条件从 6 个扩到 25 个——原 always / dong / kong / po / fu / chonghe 之外，
  新增 jing（六爻安静）、dufa / dujing（独发 / 独静）、an / ripo（暗动 / 日破）、jinshen（化进神退神）、
  liangxian（用神两现）、mu（入墓）、fanfu（反吟伏吟）、sanhe（三合局）、xing（三刑）、
  liuhe / liuchong（六合 / 六冲卦）、youhun / guihun（游魂 / 归魂）、lin（用神临日月）、
  rihe / yuehe / richong（用神合日 / 合月 / 被日冲）。
  材料包「五、引文」前会列一行「卦况：…」，卦里没出现的情况不塞引文。
- **八字知识库** `xuanxue/bazi/lore/`：
  - `tiaohou.json`：《穷通宝鉴》调候用神表 120 条（10 干 × 12 支），转自 mingli `datas.py` 的 `tiaohous`，
    解析成 1 / 2 / 3 档天干；原表两处非天干笔误（辛午「巳」、辛酉「申」）照录并写校记。
  - `shishen.json`：十神取象与通行喜忌；`geju.json`：13 个格局名（含建禄 / 阳刃 / 月劫 / 比肩 / 劫财格）的释义与宜忌。
  - 材料包新增「五、调候（《穷通宝鉴》）」、格局释义与十神释义（分量前四）；核对清单加两条：
    调候与扶抑是两套口径不可混为一条；十神 / 格局通说不覆盖本盘结论。
- **测试**：Python 83 条（+12）+ 四个 Node 契约测试全过。

---

## 🆕 v0.7.0：风水（xuanxue.fengshui）—— 九宫实测 + 八宅/奇门双体系

把 fengshui-kb 收进来：`xuanxue/fengshui/` 带 `kb/` 九篇知识库、`templates/report-outline.md`、
`sources/*/MANIFEST.md`（原文库清单）、`jiugong.py`（由户型图位图算九宫覆盖率与缺口）。

- `xuanxue/fengshui/tables.py`：九宫布局、八卦方位、**八宅大游年按歌诀生成**（不用流传表）、奇门八门本宫、三档可信度；
- `xuanxue/fengshui/analysis.py`：勘验材料包（九宫覆盖率表、缺角判定、八宅游年、奇门八门、可信度提醒、核对清单）；
- `fengshui.py` + `fengshui-tool.mjs`：注册 `fengshui_kanyu` 工具（输入图片路径 + 可选坐向/尺寸链/面积和），
  返回九宫实测表 + 材料包 + overlay 标注图路径。

两处注记：

- 八宅游年用《卜居秘髓·陽宅大游年》歌诀逐字排（自宅卦起顺时针）；`kb/02` 的对照表里巽宅、艮宅两行与歌诀对不上，
  以歌诀为准（该 kb 自己也写了「流传表格偶有抄误」）。
- 依赖新增 numpy + pillow（jiugong.py 用）；`env.mjs` 的必需模块也加上了。

---

## 🆕 v0.6.0：八字（xuanxue.bazi）—— 排盘 + 解盘材料包

把 mingli 的八字引擎（`vendor/bazi.py` 两千多行的打印脚本）收成一张能逐项对拍的排盘：

- `xuanxue/bazi/tables.py`：十神、藏干（带权重）、纳音、旬空、十二长生、刑冲合会、神煞；
- `xuanxue/bazi/chart.py`：四柱 → 十神 / 藏干 / 纳音 / 旬空 / 五行分 / 旺衰 / 格局 / 大运 / 起运；
- `xuanxue/bazi/render.py`：命盘文字（四柱表 + 五行力量 + 旺衰 + 格局 + 刑冲合会 + 神煞 + 大运）；
- `xuanxue/bazi/analysis.py`：解盘材料包（旺衰依据、格局与透干、喜用神、十神分量、当前大运流年、核对清单）；
- `bazi.py` + `bazi-tool.mjs`：注册 `bazi_chart` 工具 + 解盘规范提示词。

**对拍**（`tools/diff_bazi.py`，旧引擎当 oracle：默认 90 盘、`--full` 380 盘，13 个字段 **0 差异**）：
四柱、天干十神、地支主气十神、藏干（顺序 + 十神）、纳音、五行分数、八字强弱分、
十二大运、命宫、胎元、上运时间；另拿 lunar_python 的八字典核了纳音 / 旬空 / 十二长生 / 十神。

两处口径说明：

- 藏干权重（本气 5、中气 2、余气 1，子卯酉单气 8）和「月支再加算一次」沿用旧引擎，
  所以五行分、强弱分能逐项对上；
- 旬空按旬自己推（六十甲子推两支）。旧表 `('甲','午'): ('辰','己')` 把「巳」写成了「己」，
  这是旧表的笔误，新代码不照抄。

---

## 🆕 v0.5.0：排盘代码重写（xuanxue.liuyao）+ 逐卦对拍

排盘那一套（纳甲、世应、六亲、六神、伏神、变卦）从头按自己的写法重写了一遍，
放在 `xuanxue/liuyao/`：`tables.py`（死表）、`calendar.py`（干支/旬空/农历，按时辰缓存）、
`board.py`（八宫卦序表生成 64 卦的世应宫位）、`qigua.py`（大衍/铜钱/时间起卦）、
`render.py`（纯字符串渲染，不再依赖 jinja2）。旧 `najia/` 只留一层兼容壳，旧测试原样能跑。

**结果和旧版逐盘一致**（对拍脚本 `tools/diff_paipan.py`，旧版 v0.4.0 当 oracle）：

| 对拍 | 盘数 | 比什么 | 差异 |
| --- | --- | --- | --- |
| A 64 卦 × 64 种动爻组合 | 4,096 | 全字段 + 渲染文本逐字 | 0 |
| B 64 卦 × 60 日干支 | 3,840 | 六神 / 旬空 / 日干支 | 0 |
| C 时间起卦 2025–2027 每天 12 时辰 | 13,140 | 全字段 + 文本 | 0 |
| D 全格 64 × 64 × 60 | 245,760 | 全字段 | 0 |

`tests/golden/paipan.json` 存了这份指纹，不依赖旧版也能防回归（`test/test_golden.py`）。
解卦提示词（`ANALYSIS_PROMPT`）也按「取用神 → 月建日辰 → 旬空月破 → 动变回头 → 伏神世应 → 落回所问」
的顺序重写了一遍。

---

## 🆕 v0.4.0：解卦材料包（少解错）+ 自占开关

这一版不加花哨断语，只做一件事：**把「解卦解错」的空间压下去**。

- **能算死的不让模型猜**：新增 `najia/analysis.py`，从排盘数据直接推出取用神、用神旺衰
  （月建旺相休囚死 → 日辰生克冲合 → 旬空 → 月破 → 动爻生克 → 变爻回头生克 → 伏神 → 世应），
  每条带方向（±）和依据，工具输出里附一份「解卦材料包」，模型按它解，不许自己另算。
- **引文分两档**：`citations.json` 里是**原文**（可加引号）；`lore/rules-extra.json` 里是**转述**
  （伏神、应期、进退神、多爻变占等，章名待核的已标明），转述不得冒充原文——这一条写进了提示词和核对清单。
- **按卦象检索，不是背书单**：引文带 `when` 条件（有动爻 / 用神旬空 / 月破 / 用神不上卦 / 六冲六合），
  卦里没有的情况不塞给它；爻辞只给动爻那几条，多爻动按朱熹《易学启蒙·考变占》的取法给规则。
- **核对清单**：工具同时返回 `self_check`（卦名、动爻、用神、干支、引文边界、两套体系不混），
  回答前逐条对，对不上就是解错。
- **修掉一个真 bug**：`najia.render()` 会把 `data['shiy']`（世应爻位）覆盖成显示用的字符串列表，
  之后任何按爻位取世应的代码都会拿到空值——表现是「世应算错、用神跟着错」。
  现在 render 结束会复原，`Board` 也改为由卦码重算世应，双保险。
- **自占开关**（`scripts/selfcast.mjs`）：打开后，模型可以在「自己确实不确定、且结果能被验证」时
  用 `for_self: true` 替自己起一卦，解完要写「我可能错在哪」，事后用 `selfcast.mjs log` 回填准不准。
  有每日上限（默认 3），记录落在 `state/selfcast-log.jsonl`。

```bash
node scripts/selfcast.mjs status      # 看开关与今日已占
node scripts/selfcast.mjs on|off      # 开关（工具闸立刻生效；提示词那段要等宿主重启）
node scripts/selfcast.mjs max 3       # 每日上限
node scripts/selfcast.mjs log 5       # 最近几卦
node scripts/selfcast.mjs settle 3 hit|miss "回款周五到了"
node scripts/selfcast.mjs stats       # 只统计回填过的，样本小别当真
```

---

## 功能特性

- **五种起卦方式**（由 agent 根据用户语言智能选择）：
  | method | 说明 | 必需参数 |
  | --- | --- | --- |
  | `current` | 当前时间起卦（邵康节法；同一时辰同卦） | 无（`matter` 建议填） |
  | `datetime` | 指定时间起卦（给定公历年月日，可含时分） | `year` `month` `day`（`hour` `minute` 可选） |
  | `manual` | 指定卦象（已摇好/指定六爻） | `yao_list`（长度 6，自下而上） |
  | `dayan` | 大衍筮法（十八变，真随机） | 无（可选 `seed` 复现） |
  | `coin` | 铜钱起卦（三枚六掷，真随机） | 无（可选 `seed` 复现） |

- **完整卦盘输出**：公历、干支（含旬空）、得卦行、六爻排盘表（六神 / 伏神 / 六亲 / 纳甲 / 爻象 / 世应 / 动爻）、本卦卦辞（彖曰、象曰）、全部六爻爻辞。
- **文本检查与修复**：对卦辞数据做了“网址 / BBCode / 乱码”清洗，并把原库缺失的两卦（恒、艮）补全为完整 64 卦。
- **专业解卦提示词**：插件同时向 agent 注入 `liuyao:analysis` 提示词章节，指导 agent 取用神、看世应、看动爻、断月建日辰旺衰、判吉凶。

---

### 现在的链路（起卦 → 排盘 → 解卦）

1. `liuyao-tool.mjs` 收参数（method/matter/seed…）→ 写临时 JSON → 调 `liuyao.py`；
2. `liuyao.py` 定爻：`dayan`/`coin` 走 `najia/qigua.py` 现掷；`current`/`datetime` 走 `najia/najia.py` 的
   时间起卦（年支 + 农历月 + 农历日 + 时支，模 8 / 模 6）；`manual` 直接用用户报的 1/2/3/4；
3. `najia/najia.py` 排盘：卦码 → 八宫 / 世应 / 六亲 / 纳甲 / 六神 / 伏神 / 变卦，`data/standard.tpl` 出六爻表；
4. `liuyao.py` 把 `guaci-fixed.json` 的卦辞爻辞接在表后，再接 `citations.json` 的「断卦提要」；
5. `najia/analysis.py` 再生成「解卦材料包」：取用神、逐条旺衰、应期候选、按卦中情况检索的引文、核对清单；
6. 工具把卦盘作为 `raw_text`、材料包作为 `brief`/`facts_json`/`self_check` 交回，agent 原样粘贴卦盘，按材料包解卦。

## 起卦方法：真随机还是按时间

v0.2.x 只有一种「从无到有」的起卦方式——`current` / `datetime` 的**时间起卦**：用年支、农历月、农历日、时支按模 8 / 模 6 取卦
（邵康节法，见 `najia/najia.py` 的 `compile(params=None)`）。它不掷任何东西，**同一时辰内起卦必然同卦**，这是算法决定的。

v0.3.0 补上两种真随机：

| method | 起卦法 | 随机源 | 同一分钟再起 | 依傍 |
| --- | --- | --- | --- | --- |
| `dayan` | 大衍筮法（五十蓍草、十八变） | `random.SystemRandom`（系统熵） | 不同 | 《周易·系辞上传》 |
| `coin` | 铜钱三枚、六掷 | 同上 | 不同 | 明清六爻通行法 |
| `current` / `datetime` | 时间起卦（年支+农历月日+时支） | 无随机 | 同卦 | 邵康节法 |
| `manual` | 用户报六爻 | 无 | — | — |

大衍法按《系辞》次序逐步走：分二、挂一、揲四、归奇；三变成爻、十八变成卦。第一变归奇 5/9，第二、三变归奇 4/8，
余策 24/28/32/36 除以四得 6/7/8/9。测试里用 2 万卦实测分布与经典理论值比对（6:7:8:9 ≈ 1:5:7:3；
实测 0.0618 / 0.3121 / 0.4397 / 0.1863），不是拍脑袋写的概率。

需要复现某一卦（测试、对拍）时传 `seed`（整数）；正式占测不要传。

---

## 断卦引文（《增删卜易》《黄金策》《周易》）

`citations.json` 收录原文 35 条（可加引号），`lore/rules-extra.json` 收录转述 23 条（只能讲意思）；
每条都带 `when` 条件，解卦材料包按卦中实际情况检索（见 v0.8.0 节的卦况清单）。
原有 11 条：

| 规则 | 出处 |
| --- | --- |
| 取用神 | 《增删卜易·用神章第八》 |
| 世应 | 《黄金策·总断千金赋》（《卜筮正宗》卷四收录） |
| 动爻 / 动变回头生克 | 《增删卜易·月破章第二十七》、《增删卜易》卷二 |
| 月建日辰 | 《黄金策·总断千金赋》 |
| 月将（月建） | 《增删卜易·月将章第十六》 |
| 四时旺相 | 《增删卜易·四时旺相章第十五》 |
| 旬空 | 《增删卜易·旬空章第二十六》 |
| 月破 | 《增删卜易·月破章第二十七》 |
| 六神 | 《增删卜易·六神章第十八》 |
| 大衍起卦 | 《周易·系辞上传》 |

引文核校日期 2026-12-04（原 11 条）、2026-12-17（新增 24 条，逐句对维基文库《增删卜易》）；
《黄金策》「月建乃万卦之提纲」一作「万卜」，异文写在条目 `note` 里。

---

## 精度声明（别吹）

- **排盘可核**：纳甲、六亲、世应、旬空、月建月破都是确定规则，能逐项对书核对；错就是错，可以查。
- **起卦可复现**：`seed` 固定则卦固定，便于测试与对拍；正式占测用系统熵源。
- **解卦不承诺准确率**：六爻断卦没有可重复的统计验证，本插件也不做「更准」的宣称。它能保证的是：
  卦盘按传统规则排、引文有出处、解卦步骤不乱。准不准是另一回事，别拿它当决策依据。

---

## 快速开始（AI / 用户通用，一条命令）

在**本仓库根目录**运行：

```bash
node setup.mjs
```

脚本自动完成（默认目标：Windows 桌面版 `%APPDATA%\dsh-desktop\harness`，可用 `--harness` 指定）：

1. 复制插件源码 → **插件目录** `<harness>/plugins/dsh-liuyao-plugin/`（非工作区；`.git/.venv/node_modules` 不复制）；
2. 在插件目录内自动创建 `.venv` 并安装依赖（`requirements.txt`：lunar-python / lunarcalendar / arrow / jinja2，国内镜像自动回退）；
3. 在 `<harness>/profiles/web/cordis.patch.yml` 追加挂载行（`../../plugins/dsh-liuyao-plugin/index.mjs`，`../` 相对路径为 DSH 原生支持，无需 pnpm）；
4. 部署「六爻起卦助手」agent 预设到 `<harness>/.agent-presets/liuyao/` 并预热其 `.venv`。

**然后完全退出并重启 DSH Desktop**，即可：

- 任意会话直接说「帮我起一卦」——`liuyao_qigua` 是**全局工具**，所有 agent 可见；
- 新建/切换会话时选择 **「六爻起卦助手」** 预设（带六爻 persona + 专业解卦指令）。

其他参数：`--harness <path>` `--profile <name>` `--no-env` `--no-plugin` `--no-preset` `--force`；卸载：`node setup.mjs --uninstall`。

### 插件加载后的自愈行为

即使不运行 setup.mjs，只要插件被挂载（profile overlay / bundle 任一方式），`index.mjs` 加载时会自动：

- 注册全局 `liuyao_qigua` 工具与 `liuyao:analysis` 提示词（全局守卫去重，与预设同时加载不冲突）；
- 后台预热本目录 `.venv`（首次调用工具前自动建好）；
- 幂等部署 agent 预设到 `.agent-presets/liuyao`。

---

## 目录结构

```
dsh-liuyao-plugin/
├── index.mjs          # 插件入口（host-plane）：注册工具+提示词、预热环境、自动部署预设
├── liuyao-tool.mjs    # 工具模块（preset 与插件共用；python 路径自动解析）
├── env.mjs            # 自包含 Python 环境：找系统 Python → 建 .venv → 装依赖（镜像回退）
├── preset.mjs         # agent 预设部署（幂等，保留已有 .venv）
├── setup.mjs          # 一键自举：环境 + 插件目录安装 + profile 挂载 + 预设部署
├── liuyao.py          # 六爻排盘封装脚本（被工具调用；五种起卦法 + 引文附录）
├── bazi-tool.mjs      # 八字工具模块：注册 bazi_chart + 解盘规范提示词
├── bazi.py            # 八字排盘封装脚本（JSON 进 / JSON 出）
├── fengshui-tool.mjs  # 风水工具模块：注册 fengshui_kanyu + 勘验规范提示词
├── fengshui.py        # 风水勘验封装脚本（调 jiugong.py，出九宫表 + 材料包）
├── xuanxue/liuyao/    # 六爻引擎：tables / calendar / board / qigua / render / analysis
├── xuanxue/bazi/      # 八字引擎：tables / chart / render / analysis
├── xuanxue/fengshui/  # 风水引擎：tables / analysis / jiugong.py / kb/ / templates/ / sources/
├── tools/             # diff_paipan.py / diff_bazi.py（对拍旧版）、make_golden.py / make_bazi_golden.py（指纹）
├── tests/golden/      # paipan.json（六爻指纹）、bazi.json（八字指纹）
├── citations.json     # 断卦规则的引文出处（原文档，可加引号）
├── lore/              # 解卦用的数据：占类→用神、转述规则（不可当原文引）
│   ├── yongshen.json  #   占类关键词 → 用神/参看
│   └── rules-extra.json #  伏神/应期/进退神/多爻变占等转述规则
├── scripts/
│   └── selfcast.mjs   # 自占开关：on/off/max/log/settle/stats
├── state/             # 运行期状态（自占开关与记录，已 gitignore）
├── guaci-fixed.json   # 修复后的 64 卦卦辞数据
├── requirements.txt   # Python 依赖清单
├── najia/             # 兼容壳：旧调用点还写 from najia import Najia → 转到 xuanxue.liuyao
├── agent-preset/      # 内置 agent 预设（preset.yml + agent.cordis.yml，无绝对路径）
├── test/              # 回归测试（preset-block.test.mjs + test_qigua.py + qigua.test.mjs）
├── cordis.patch.yml   # bundle 安装方式的挂载 patch
├── package.json       # 插件清单（dsh.bundle.patch → cordis.patch.yml）
└── README.md
```

---

## 环境要求

1. **DeepSeek Harness（DSH）** 桌面版（web profile）。
2. **系统装有 Python 3.10+**（本插件会自动探测 `py -3.12/-3.11/-3.10`、`python3.x`、`python`，并在插件目录内建独立 `.venv`，**不污染系统环境**；找不到时可用插件 config 的 `pythonPath` 显式指定）。

---

## 手动安装（不跑脚本时的等价操作）

### A. 插件目录方式（推荐）

1. 把本仓库复制到 `<harness>/plugins/dsh-liuyao-plugin/`（`harness` 即 `%APPDATA%\dsh-desktop\harness`）；
2. 在 `<harness>/profiles/web/cordis.patch.yml`（顶层 YAML 数组）末尾追加：

   ```yaml
   - insert:
       - id: dsh-liuyao-plugin
         name: ../../plugins/dsh-liuyao-plugin/index.mjs
         config: {}
   ```

3. 插件首次调用工具时自动建好 `.venv`；重启 DSH 生效。

### B. bundle 方式

把本包放入 profile 的 `node_modules`（`pnpm add dsh-liuyao-plugin@link:<path>` 或手动 link），加入 `package.json` 的 `dsh.profile.bundles`，本包自带的 `cordis.patch.yml` 会挂载插件行。

### C. 只想要 agent 预设（不带全局工具）

把 `agent-preset/preset.yml`、`agent-preset/agent.cordis.yml` 与工具文件（`liuyao-tool.mjs` / `liuyao.py` / `guaci-fixed.json` / `najia/` / `requirements.txt`）放进 `<harness>/.agent-presets/liuyao/`，工具行配置留空（python 自动解析）：

```yaml
- id: tool-liuyao
  name: ./liuyao-tool.mjs
  config: {}
```

### D. 官方桌面端预设块：persona.prefix 必须单行

官方桌面端（0.1.7+）只认「预设行」，由 `buildOfficialPresetBlock()` 以
`agent-preset/standard-official.patch.yml` 为底生成后追加到
`<harness>/profiles/desktop/cordis.patch.yml`。生成时有一条硬约束：

- **`persona.prefix` 必须写成单行标量**。一旦写成跨行折叠块（`prefix: >-`），
  正文行缩进（16 空格）与紧随其后的插件行（`- id: agent-instructions`，10 空格）
  只差一级——YAML 解析器会把结构行当成标量内容吸进去，或直接报
  `bad indentation of a mapping entry`，整段预设声明残缺。
  回归测试：`node test/preset-block.test.mjs`（零依赖，仓库内 `pnpm test`）。

完整的解卦规范不放在 persona 里，而由 `tool-liuyao` 行的 `config.prompt: full`
注册（见 `liuyao-tool.mjs` 的提示词分档：`hint` = 全局一句能力提示 / `full` = 仅六爻
预设内 / `none` = 只注册工具）。这样 persona 只剩一句角色说明，标量长度可控，
标准模式也不会被塞进解卦人格。

---

## 使用

1. 重启 DSH 后，直接对 agent 说，例如：
   - 「帮我测一下最近工作运势」（→ `current` 当前时间起卦）
   - 「用 2025 年 6 月 18 日 10 点起一卦，看这件事能不能成」（→ `datetime` 指定时间起卦）
   - 「我摇了六个爻：初爻老阳、二爻少阴……」（→ `manual` 指定卦象）
   - 「认真摇一卦 / 用蓍草起一卦」（→ `dayan` 大衍筮法，十八变）
   - 「用铜钱摇一卦」（→ `coin` 铜钱三枚六掷）
2. agent 会调用 `liuyao_qigua` 排出卦盘，并在回答中以「一、卦盘原文」完整展示卦盘，再进行解卦分析。

### 手动卦（manual）的 `yao_list` 约定

- 长度 6，**自下而上**：`[初爻, 二爻, 三爻, 四爻, 五爻, 上爻]`。
- 每爻取值：`1=少阳`、`2=少阴`、`3=老阳(动)`、`4=老阴(动)`。

---

## 测试

```bash
npm test
```

- `test/preset-block.test.mjs`：官方预设块 YAML 结构回归（零依赖）。
- `test/test_qigua.py`：17 项起卦/排盘/引文测试——大衍取值域与十八变的归奇数、2 万卦分布与理论值、
  种子复现、五种起卦法都能出完整卦盘、`manual` 的 1/2/3/4 契约、引文存在、输出无网址/无乱码。
- `test/test_golden.py`：六爻排盘指纹（64×64 动爻组合、64×60 日干支、时间起卦抽样），挡住重写回归。
- `test/test_bazi.py`：23 项八字测试——十神/纳音/旬空/十二长生死表、命例全字段、23 点子时、立春边界、农历输入、大运顺逆、解盘材料包、CLI 往返。
- `test/test_bazi_golden.py`：八字排盘指纹（`tests/golden/bazi.json`）。
- `test/bazi-tool.test.mjs`：`bazi_chart` 工具契约（参数表、报错、返回结构、提示词）。
- `test/test_fengshui.py`：8 项风水测试——大游年歌（四吉必同东西四宅）、坐向认卦、L 形合成户型图的九宫实测、未给坐向不出宅卦。
- `test/fengshui-tool.test.mjs`：`fengshui_kanyu` 工具契约。
- `test/qigua.test.mjs`：用插件 `.venv` 调起上面这组 Python 测试（没装环境时跳过并提示）。

只跑 Python 部分：`.venv/bin/python -m unittest discover -s test -p 'test_*.py' -v`
（Windows：`.venv\Scripts\python.exe -m unittest discover -s test -p "test_*.py" -v`）。

---

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 工具首次调用较慢（几十秒到几分钟） | 正常：首次自动建 `.venv` 并下载依赖，之后秒级；网络差会自动切清华/阿里云镜像 |
| 报「未找到可用的系统 Python」 | 安装 Python 3.10+，或在挂载行 `config.pythonPath` 指定解释器绝对路径 |
| 重启后工具不可用 | 确认 `cordis.patch.yml` 挂载行存在、插件目录完整；重跑 `node setup.mjs` |
| 排盘正常但无卦辞 | 确认 `guaci-fixed.json` 与 `liuyao.py` 在同一目录，且未被改名 |
| agent 回答没有完整卦盘 | 确认会话使用的是新版本插件；必要时让 agent「把卦盘原文原样贴出来」 |

---

## 说明与致谢

- 排盘算法基于 `najia`（作者 bopowang，v2.0.1，经改造支持时间起卦），捆绑于本仓库 `najia/` 目录，仅用于起卦排盘。
- 卦辞文本为公有领域的《周易》卦爻辞整理，已做乱码/网址清洗与 64 卦补全。
- 断卦引文出自《增删卜易》（清·野鹤老人撰，李文辉增删）、《黄金策》（题明·刘基）、《周易·系辞上传》，
  均为公有领域；引文为节录，原文以原书为准。
- 本项目仅供学习与传统文化研究使用，命理解读不构成任何决策依据。
