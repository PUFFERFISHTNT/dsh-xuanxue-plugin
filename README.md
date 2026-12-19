# 玄学综合插件（DeepSeek Harness / DSH）

一个用于 **DeepSeek Harness（DSH）** 的本地工具插件：把**六爻纳甲筮法**、**八字排盘**、**阳宅风水勘验**三套能力装进同一个插件。

算死的数交给代码：排盘、历法、十神、旺衰、九宫几何都由本地 Python 引擎算；模型拿到的是工具返回的「材料包 + 知识库引文 + 核对清单」，只负责按写死的判断顺序解读，不另算、不编造。

> 命理与风水分析仅供传统文化研究与决策参考，不构成绝对结论。

---

## 三个工具

| 工具 | 做什么 | 关键参数 |
| --- | --- | --- |
| `liuyao_qigua` | 六爻起卦 + 纳甲排盘 + 解卦材料包。五种起卦法：`current`（当前时间，邵康节法）/ `datetime`（指定时间）/ `manual`（指定六爻）/ `dayan`（大衍筮法，真随机）/ `coin`（铜钱三枚六掷，真随机） | `method` 必填；`matter`（占测事项，取用神的关键）、`question`（原话里的具体问题）；`datetime` 带 `year/month/day[/hour/minute]`；`manual` 带 `yao_list`；`for_self` 走自占开关 |
| `bazi_chart` | 八字排盘 + 解盘材料包：四柱、十神、藏干、纳音、旬空、五行力量、旺衰、格局、喜用神、调候、十神/格局释义、刑冲合会、神煞、大运 | `year` `month` `day` `gender` 必填；`hour` `minute` `calendar`（solar/lunar）`leap` `matter` `question` `ref_year` 可选 |
| `fengshui_kanyu` | 户型图/落位图九宫实测（覆盖率、缺角、缺口尺寸）+ 八宅游年 / 奇门八门双体系勘验 + 标注 overlay 图 | `image` 必填；`sitting`（坐向，如「坐北朝南」「坎」）、`mm_width` `mm_height` `area_sum`（标定/校验）、`matter` `out_dir` 可选 |

每个工具都会返回：

- `raw_text`：卦盘 / 命盘 / 九宫实测表原文（模型须原样贴出，不得改写省略）；
- `brief`：材料包（取用神/旺衰/引文，或命盘旺衰/格局/喜用/调候，或九宫/八宅/奇门/可信度）；
- `self_check`：核对清单（回答前逐条对）；
- `facts_json`：盘面事实（JSON，便于程序化复核）。

插件加载时还会注册三套提示词：`liuyao:analysis`、`bazi:analysis`、`fengshui:analysis`（预设内完整规范），以及对应的标准模式一句话能力提示。

---

## 模块一：六爻（`xuanxue.liuyao`）

- **五种起卦法**：`current` / `datetime` 是时间起卦（同一时辰同卦）；`dayan` 按《周易·系辞上传》十八变、`coin` 三枚六掷，都用系统熵源，可传 `seed` 复现（正式占测不要传）。
- **完整卦盘**：公历、干支（含旬空）、得卦行、六爻排盘表（六神 / 伏神 / 六亲 / 纳甲 / 爻象 / 世应 / 动爻）、本卦卦辞与彖象、全部爻辞。
- **排盘代码自写并对拍**：`xuanxue/liuyao/`（`tables.py` / `calendar.py` / `board.py` / `qigua.py` / `render.py` / `analysis.py`），旧版 v0.4.0 当 oracle：

  | 对拍 | 盘数 | 比什么 | 差异 |
  | --- | --- | --- | --- |
  | A 64 卦 × 64 种动爻组合 | 4,096 | 全字段 + 渲染文本逐字 | 0 |
  | B 64 卦 × 60 日干支 | 3,840 | 六神 / 旬空 / 日干支 | 0 |
  | C 时间起卦 2025–2027 每天 12 时辰 | 13,140 | 全字段 + 文本 | 0 |
  | D 全格 64 × 64 × 60 | 245,760 | 全字段 | 0 |

  指纹存在 `tests/golden/paipan.json`，`test/test_golden.py` 不依赖旧版也能防回归。旧 `najia/` 只留兼容壳。

- **解卦材料包**：`xuanxue/liuyao/analysis.py` 从盘面直接推出取用神、用神旺衰逐条（月建 / 日辰 / 旬空 / 月破 / 动变回头 / 伏神 / 世应，每条带方向与依据）、应期候选、按卦况检索的引文、核对清单。
- **引文两档**：`citations.json` 收录原文 35 条（可加引号，逐句据维基文库《增删卜易》核对，2026-12-17）；`lore/rules-extra.json` 收录转述 23 条（只能讲意思）。`lore/yongshen.json` 是占类关键词 → 用神/参看表。
- **按卦况检索**：`when` 条件 25 个（`always` / `dong` / `kong` / `po` / `fu` / `chonghe` + `jing` / `dufa` / `dujing` / `an` / `ripo` / `jinshen` / `liangxian` / `mu` / `fanfu` / `sanhe` / `xing` / `liuhe` / `liuchong` / `youhun` / `guihun` / `lin` / `rihe` / `yuehe` / `richong`）；卦里没出现的情况不塞引文。材料包「五、引文」前会列一行「卦况」。
- **自占开关**：`scripts/selfcast.mjs` 管开关、每日上限、记录与回填（详见下文）。

## 模块二：八字（`xuanxue.bazi`）

- 排盘引擎：`tables.py`（十神、藏干权重、纳音、旬空、十二长生、刑冲合会、神煞）、`chart.py`（四柱 → 十神/藏干/纳音/旬空/五行分/旺衰/格局/大运/起运）、`render.py`、`analysis.py`。
- **对拍旧引擎**（`tools/diff_bazi.py`，默认 90 盘、`--full` 380 盘，13 个字段 **0 差异**）：四柱、十神、藏干、纳音、五行分、强弱分、十二大运、命宫、胎元、上运时间；另用 `lunar_python` 核过纳音 / 旬空 / 十二长生 / 十神。指纹在 `tests/golden/bazi.json`。
- **知识库** `xuanxue/bazi/lore/`：
  - `tiaohou.json`：《穷通宝鉴》调候用神表 120 条（10 干 × 12 支），转自 mingli `datas.py` 的 `tiaohous`，解析成 1/2/3 档天干；原表两处非天干笔误（辛午「巳」、辛酉「申」）照录并写校记。
  - `shishen.json`：十神 10 条取象与通行喜忌；`geju.json`：13 个格局释义与宜忌。
  - `ziping.json`：《子平真诠》原文摘条 24 段（论用神、成败救应、变化、相神、配气候、六亲、行运、八格分论、星辰无关格局等）+ 13 个格局的取用顺逆 / 成 / 败 / 救应（据殆知阁《子平真诠评注》本录，逐句回核）。
  - `liuqin.json`：六亲取用表（宫位 + 十神，男女命分列）；`zangfu.json`：五行配脏腑取象。
  - 材料包：`【三、格局】`带《子平真诠》取用/成/败/救应，`【六】`十神释义带「取象」，新增 `【七、大运（十神）】`、`【九、流年表】`（出生年起 90 年，逐年干支、干十神/支十神、与四柱及大运的刑冲合会）、`【十、六亲取用】`、`【十一、五行脏腑】`；提示词补应期顺序（星/宫 → 流年表 → 选项）与六亲/格局成败的核对规矩；调候与扶抑两套口径仍不得混为一条。
- 口径说明：藏干权重（本气 5、中气 2、余气 1，子卯酉单气 8）与「月支再加算一次」沿用旧引擎；旬空按六十甲子自推（旧表曾把「巳」写成「己」，新代码不照抄）。

## 模块三：风水（`xuanxue.fengshui`）

- `tables.py`：九宫布局、八卦方位、**八宅大游年按《卜居秘髓·阳宅大游年》歌诀生成**（不用流传表）、奇门八门本宫、三档可信度。
- `analysis.py`：勘验材料包（九宫覆盖率表、缺角判定、八宅游年、奇门八门、可信度提醒、核对清单）。
- `jiugong.py`：由户型图位图算九宫覆盖率与缺口尺寸（障碍掩码 → 外轮廓 → 外接矩形三等分 → 逐宫覆盖率；可用尺寸链与面积和校验），输出 `jiugong.json`、`cells_ascii.txt`、`overlay.png`。
- 知识库：`kb/` 九篇（奇门八门、八宅游年、宅形古法、术语考据、文献总表、作业流程、案例泛海、现镜与警告、FAQ 速答）、`templates/report-outline.md`、`sources/*/MANIFEST.md`。
- 两处注记：`kb/02` 对照表里巽宅、艮宅两行与歌诀对不上，以歌诀为准（该 kb 自己也写了「流传表格偶有抄误」）；依赖新增 numpy + pillow。

---

## 自占开关与卦例账本

`scripts/selfcast.mjs` 让模型在「自己确实不确定、且结果能被将来验证」时用 `liuyao_qigua`（`for_self: true`）替自己起卦，并把这一卦记进账本：

```bash
node scripts/selfcast.mjs status      # 看开关与今日已占
node scripts/selfcast.mjs on|off      # 开 / 关（工具闸立刻生效；提示词那段要等宿主重启）
node scripts/selfcast.mjs max 3       # 每日上限（默认 3；0 = 不许占）
node scripts/selfcast.mjs log 5       # 最近几卦
node scripts/selfcast.mjs settle 3 hit|miss "回款周五到了"   # 事后回填
node scripts/selfcast.mjs stats       # 只统计回填过的（样本小别当真）
```

- 状态与记录落在 `state/selfcast.json` 与 `state/selfcast-log.jsonl`（已 gitignore，不进仓库）。
- 规矩写进了提示词：起卦前先写三句——**问句 / 为什么是现在 / 怎么验证**；解完补一句「我可能错在哪」；事后回填，不删记录。
- 目前 `selfcast-log.jsonl` 只记自占卦（问句、卦名、动爻、用神、旺衰分、回填状态）；面向所有人的卦例封存与古籍卦例回测尚未接进仓库。

## 精度与边界

- **排盘可核**：纳甲、六亲、世应、旬空、月建月破、十神、藏干、大运、九宫覆盖率都是确定规则，能逐项对书核对。
- **起卦可复现**：固定 `seed` 则卦固定，便于测试与对拍；正式占测走系统熵源。
- **八字有可复核的测准**：BaziQA v2.3.0（2010–2026 真题 555 题）考试制单轮：第一轮全量按年宏平均 33.6%（196/555 合计 35.3%），仅八字命例 290 题 36.5%，主榜 contest8 37.9%；按第一轮错题补了流年表/大运十神/六亲/五行脏腑/《子平真诠》条文和提示词顺序后的第二轮（555 题全走免费 WorkBuddy）：全量 32.9%（190/555 合计 34.2%）、仅八字 33.7%、contest8 39.2%——变化在单轮噪声（±7.5pp）内，看不出提升，照实记。排盘对拍 BaziQA stated 盘 116/116 一致（含子初换日 23:00 换日柱），详见 [`eval/baziqa/README.md`](eval/baziqa/README.md)。对照随机猜 25%、BaziQA 表里 GPT-6 八字厚盘全量 39.7%，两轮都低于对照。
- **六爻卦例回测（LiuyaoQA，234 例）**：拿 opencode-tianji 的 381 则《增删卜易》《卜筮正宗》占验卦例，筛出 234 则可还原卦盘的做 LiuyaoQA（`eval/liuyaoqa/`），三题是「用神 / 结局 / 应期」。
  - 材料包机械分（不调模型）：取用神 49.1%（107/218）→ 占事所问之人优先 + 疾病改世爻 + 关键词补全后 **81.2%**（177/218）；应期候选含金标准 43.2% → 46.2% → 按《增删卜易·应期章》重排后 **77.5%**（前 6 条）/ 84.6%（全量）；吉凶方向一致 51.9% → 52.8%。
  - 端到端选择题（V4.1-Flash，免费 WorkBuddy，233 例）：run2 Q1 81.2% / Q2 57.1% / Q3 22.3%；run3（考试规则加「M 也是正常选项」）Q3 **30.0%**（+7.7pp）、三题全对 13.7%；run4（按占类提示 M）Q1 82.1% / Q2 57.9% / Q3 29.6% / 三题全对 14.2%——按占类提示不提高 Q3。
  - run5（v0.9.5 材料包 + 提示词，OpenDesign 通道）：Q1 **83.5%**（182/218）/ Q2 57.9% / Q3 24.9% / 三题全对 13.7%——Q3 掉 4.7pp 全在「选 M」上（选 M 64→17 次），该通道 213 题只选过 8 次 M，**通道混杂**。同提示词全量 WorkBuddy 的 run6（干净对照）：Q1 83.5% / Q2 55.4% / Q3 27.9% / 三题全对 12.0%——Q1 的 +1.4pp 两条通道都复现，Q2 −2.5pp、Q3 −1.7pp 在单轮翻转噪声里；**v0.9.5 没抬高端到端总分**。
  - **照实记**：run4 时 Q2 的 53.6–57.9% 没超过「一律选吉」多数类基线 58.4%；Q3 的 30.0% 只略高于「一律选 M」27.5%；Q1 的 81.2–82.1% 与当时机械分 81.2% 持平。**v0.9.5（12-19）取用神修准后机械分 Q1 = 186/218 = 85.3%**（+4.1pp；补文书类、岁考/道考归考试父母、夫妇/女家/月令与姥爷等称谓）；run5/run6 端到端（v0.9.5）：Q1 83.5%（+1.4pp，两通道复现）、Q2 55.4–57.9%、Q3 24.9–27.9%，三题全对 12.0–13.7%——总分没抬起来。零成本评估已到顶（并集 M 代理 33.5%，未证），要再提得换题面或换信息源。详见 [`eval/liuyaoqa/README.md`](eval/liuyaoqa/README.md)。
- **解卦/风水不承诺准确率**：六爻断卦与风水判断目前没有公开带答案的评测集；能保证的是：盘按规则排、引文有出处、步骤有核对清单、材料包之外不塞东西。
- **回测怎么复现 / 加入**：`eval/liuyaoqa/README.md` 的「复现」节有全套命令（建题面 → 抽金标准 → 机械分 → 端到端 → 批卷；免费 WorkBuddy 档 234 题约 1–1.5 小时）。要加题就把可还原卦盘的卦例按 `cases.jsonl` 的字段补进去、金标准单独放 `gold.jsonl`，预测按 `runN` 存一份，别覆盖旧 run。

---

## 安装

### 一键自举（推荐）

在仓库根目录运行：

```bash
node setup.mjs
```

脚本依次完成（默认目标：Windows 桌面版 `%APPDATA%\dsh-desktop\harness`，可用 `--harness` 指定）：

1. 复制插件源码 → `<harness>/plugins/dsh-xuanxue-plugin/`（跳过 `.git/.venv/node_modules`）；
2. 在插件目录内创建 `.venv` 并安装依赖（`requirements.txt`：lunar-python / lunarcalendar / arrow / jinja2 / colorama / bidict / numpy / pillow；官方 PyPI → 清华 → 阿里云 自动回退）；
3. 在 `<harness>/profiles/web/cordis.patch.yml` 追加挂载行（`../../plugins/dsh-xuanxue-plugin/index.mjs`，`../` 相对路径为 DSH 原生支持，无需 pnpm）；
4. 部署「玄学综合助手」agent 预设到 `<harness>/.agent-presets/xuanxue/`（或官方桌面端写 preset 行）并预热 `.venv`。

**然后完全退出并重启 DSH Desktop**。之后任意会话都能直接调用三个全局工具，也可以在新建/切换会话时选择「玄学综合助手」预设。

其他参数：`--harness <path>` `--profile <name>` `--no-env` `--no-plugin` `--no-preset` `--force`；卸载：`node setup.mjs --uninstall`。

### 手动安装（等价操作）

**A. 插件目录方式（推荐）**

1. 把本仓库复制到 `<harness>/plugins/dsh-xuanxue-plugin/`（`harness` 即 `%APPDATA%\dsh-desktop\harness`）；
2. 在 `<harness>/profiles/web/cordis.patch.yml`（顶层 YAML 数组）末尾追加：

   ```yaml
   - insert:
       - id: dsh-xuanxue-plugin
         name: ../../plugins/dsh-xuanxue-plugin/index.mjs
         config: {}
   ```

3. 插件首次加载会自动预热 `.venv`，重启 DSH 生效。

**B. bundle 方式**

把本包放入 profile 的 `node_modules`（`pnpm add dsh-xuanxue-plugin@link:<path>` 或手动 link），加入 `package.json` 的 `dsh.profile.bundles`，本包自带的 `cordis.patch.yml` 会挂载插件行。

**C. 只用 agent 预设（不带全局插件）**

把 `agent-preset/preset.yml`、`agent-preset/agent.cordis.yml` 与运行所需文件（`env.mjs`、`liuyao-tool.mjs`、`bazi-tool.mjs`、`fengshui-tool.mjs`、`liuyao.py`、`bazi.py`、`fengshui.py`、`guaci-fixed.json`、`citations.json`、`lore/`、`xuanxue/`、`scripts/`、`requirements.txt`）放进 `<harness>/.agent-presets/xuanxue/`；工具行的 `pythonPath` 留空会自动解析本目录 `.venv`。

**D. 官方桌面端预设块：persona.prefix 必须单行**

官方桌面端（0.1.7+）只认「预设行」，由 `buildOfficialPresetBlock()` 以 `agent-preset/standard-official.patch.yml` 为底生成后追加到 `<harness>/profiles/desktop/cordis.patch.yml`，行 id 为 `preset-xuanxue`，并插入三行工具（`tool-liuyao` / `tool-bazi` / `tool-fengshui`，均传 `prompt: full`）。生成时有一条硬约束：

- **`persona.prefix` 必须写成单行标量**。写成跨行折叠块（`prefix: >-`）会让 YAML 解析器把后续插件行吸进标量或报 `bad indentation of a mapping entry`，整段预设声明残缺。回归测试：`node test/preset-block.test.mjs`。

### 从旧版 `dsh-liuyao-plugin` 迁移

v0.9.0 起包名、插件 id、预设名统一为 `dsh-xuanxue-plugin` / `玄学综合助手`（预设目录 `.agent-presets/xuanxue`，官方预设行 `preset-xuanxue`）：

- 若 harness 里还挂着旧 `dsh-liuyao-plugin` 行（`profiles/web/cordis.patch.yml` 里的 `../../plugins/dsh-liuyao-plugin/index.mjs` 或旧的 bundle 行），先删掉旧挂载行与旧插件目录再装新版，避免两个插件同时注册同名工具；
- 工具名不变：`liuyao_qigua` / `bazi_chart` / `fengshui_kanyu`；
- 旧计划里的 `.agent-presets/liuyao` 与 `preset-liuyao` 预设行请用新版替换。

---

## 目录结构

```
dsh-xuanxue-plugin/
├── index.mjs          # 插件入口（host-plane）：注册三工具+提示词、预热环境、自动部署预设
├── liuyao-tool.mjs    # 六爻工具模块：liuyao_qigua + 解卦规范提示词
├── bazi-tool.mjs      # 八字工具模块：bazi_chart + 解盘规范提示词
├── fengshui-tool.mjs  # 风水工具模块：fengshui_kanyu + 勘验规范提示词
├── env.mjs            # 自包含 Python 环境：找系统 Python → 建 .venv → 装依赖（镜像回退）
├── preset.mjs         # agent 预设部署（幂等，社区版目录 / 官方版 preset 行）
├── setup.mjs          # 一键自举：环境 + 插件目录安装 + profile 挂载 + 预设部署
├── liuyao.py          # 六爻封装脚本（JSON 进 / JSON 出）
├── bazi.py            # 八字封装脚本
├── fengshui.py        # 风水封装脚本（调 jiugong.py，出九宫表 + 材料包 + overlay）
├── xuanxue/           # 引擎
│   ├── liuyao/        #   tables / calendar / board / qigua / render / analysis / najia(兼容壳)
│   ├── bazi/          #   tables / chart / render / analysis + lore/{tiaohou,shishen,geju}.json
│   └── fengshui/      #   tables / analysis / jiugong.py / kb/ / templates/ / sources/
├── tools/             # diff_paipan.py / diff_bazi.py / diff_baziqa.py（对拍）、baziqa_eval.py（考试制评测）、make_*_golden.py（指纹）
├── eval/baziqa/       # BaziQA 测准：口径、预测 JSONL、score.py 分数与说明
├── tests/golden/      # paipan.json（六爻指纹）、bazi.json（八字指纹）
├── citations.json     # 六爻断卦原文引文（可加引号，带 when 条件）
├── lore/              # 占类→用神（yongshen.json）、转述规则（rules-extra.json，不可当原文引）
├── scripts/selfcast.mjs  # 自占开关与卦例账本
├── state/             # 运行期状态（自占开关与记录；已 gitignore）
├── guaci-fixed.json   # 修复后的 64 卦卦辞数据
├── najia/             # 旧调用点兼容壳（najia → xuanxue.liuyao）
├── agent-preset/      # 内置 agent 预设（preset.yml + agent.cordis.yml + 官方模板）
├── test/              # 回归测试（Node 契约 + Python 单测）
├── requirements.txt   # Python 依赖清单
├── cordis.patch.yml   # bundle 安装方式的挂载 patch
├── package.json       # 插件清单（dsh.bundle.patch → cordis.patch.yml）
└── README.md
```

---

## 环境要求

1. **DeepSeek Harness（DSH）** 桌面版（web profile）。
2. **系统装有 Python 3.10+**。插件会在插件目录内建独立 `.venv`，不污染系统环境；也可在插件 config 里用 `pythonPath` 显式指定解释器。

---

## 使用示例

重启 DSH 后直接对 agent 说：

- 六爻：「帮我测一下最近工作运势」→ `current`；「用 2025 年 6 月 18 日 10 点起一卦，看这件事能不能成」→ `datetime`；「我摇了六个爻：初爻老阳、二爻少阴……」→ `manual`；「认真摇一卦 / 用蓍草起一卦」→ `dayan`；「用铜钱摇一卦」→ `coin`。
- 八字：「排一下 1995 年 3 月 23 日 12 点男命的八字，看事业」→ `bazi_chart`。
- 风水：「这张户型图坐北朝南，帮我看看缺角和八宅游年」→ `fengshui_kanyu`（传图片路径与 `sitting`）。

### 手动卦（manual）的 `yao_list` 约定

- 长度 6，**自下而上**：`[初爻, 二爻, 三爻, 四爻, 五爻, 上爻]`；
- 每爻取值：`1=少阳`、`2=少阴`、`3=老阳(动)`、`4=老阴(动)`。

---

## 测试

```bash
npm test
```

- `test/preset-block.test.mjs`：官方预设块 YAML 结构回归（三工具行、单行 prefix、幂等部署）。
- `test/qigua.test.mjs`：用插件 `.venv` 调起 Python 测试套件（没装环境时跳过并提示）。
- Python 83 条（`.venv/bin/python -m unittest discover -s test -p 'test_*.py' -v`）：
  - `test_qigua.py`：大衍取值域/归奇数、2 万卦分布与理论值、种子复现、五种起卦法、`manual` 契约、引文、文本无网址乱码；
  - `test_analysis.py`：语料、世应/变卦、取用神、旺衰、引文 schema 与 `when` 条件、卦况 flags、材料包端到端；
  - `test_golden.py`：六爻排盘指纹（64×64 动爻、64×60 日干支、时间起卦抽样）；
  - `test_bazi.py` / `test_bazi_golden.py`：十神/纳音/旬空/十二长生、命例全字段、子时与立春边界、农历输入、大运顺逆、解盘材料包、调候表 120 条、十神/格局、CLI 往返、排盘指纹；
  - `test_fengshui.py`：大游年歌、坐向认卦、L 形合成户型图九宫实测、未给坐向不出宅卦。
- `test/bazi-tool.test.mjs` / `test/fengshui-tool.test.mjs`：工具契约（参数表、报错、返回结构、提示词）。

---

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 工具首次调用较慢（几十秒到几分钟） | 正常：首次自动建 `.venv` 并下载依赖，之后秒级；网络差自动切清华/阿里云镜像 |
| 报「未找到可用的系统 Python」 | 安装 Python 3.10+，或在挂载行 `config.pythonPath` 指定解释器绝对路径 |
| 重启后工具不可用 | 确认 `cordis.patch.yml` 挂载行存在、插件目录完整；重跑 `node setup.mjs` |
| 排盘正常但无卦辞 | 确认 `guaci-fixed.json` 与 `liuyao.py` 在同一目录 |
| 风水工具报缺 numpy/PIL | 删除插件目录 `.venv` 后重跑 `node setup.mjs`（或让工具首次调用时重装） |
| agent 回答没有完整盘面 | 确认会话使用新版插件；让 agent「把 raw_text 原样贴出来」 |

---

## 版本记录

### v0.9.4（2026-12-17）六爻应期候选补全（动爻/变爻/元神/忌神/冲空）

- `xuanxue/liuyao/analysis.py` 的 `yingqi_candidates()` 重写：旧版只给「用神值/合/冲 + 旬空出空」4 条；现按《增删卜易·应期章》的轻重排先后、去重取前 6 条：① 用神值/合/冲 → ② 旬空出空/冲空 → ③ 动爻值/变爻值 → ④ 元神值/冲元、忌神值/冲忌。新增 `limit` 参数（默认 6，`limit=0` 全量）。
- 机械分：应期候选含金标准 46.2% → **77.5%**（前 6 条）/ 84.6%（全量），169 例；取用神与方向一致不动。`tools/liuyaoqa_material_score.py` 增「应期_全量」诊断列；83 条单测全过。

### v0.9.5（2026-12-19）六爻按场景断 + 取用神再修准 + 统一提示词

- 占类新增 `scene`（焦点、六亲角色、有利/不利六亲、情景分支、五档断语、应期提示）；新增「文书 / 证照 / 批文」占类。
- `analysis.py` 新增原神/忌神/仇神逐爻分析、场景判断、情景对照、同卦异事对照；婚姻按性别取用神；疾病近病/久病分支提示。
- 取用神关键词修准：岁考/道考归考试（父母）、文书类（父母）、姥爷/姥姥等长辈称谓归父母、夫妇取妇归妻财、女家归官鬼、月令走世爻。
- 解卦提示词改为按占事场景断吉凶（同一官鬼在功名是官星、在疾病是病星、在求财是耗财），按「依据→含义→结论」详写，断语不用不确定词。
- 回测机械分：取用神 186/218 = 85.3%（+4.1pp）；应期 130/169 = 76.9%（前 6 条）/ 141/169 = 83.4%（全量）；方向一致 113/214 = 52.8%。
- 仓名从 dsh-liuyao-plugin 改为 dsh-xuanxue-plugin。

### v0.9.3（2026-12-17）六爻 LiuyaoQA 回测 + 取用神修准

- 新增 `eval/liuyaoqa/`：234 例卦例题面（`cases.jsonl`）、金标准（`gold.jsonl`）、批卷脚本与 README；`tools/liuyaoqa_{build,gold,eval,score,material_score}.py`。
- 取用神（`lore/yongshen.json` + `xuanxue/liuyao/analysis.py`）：新增 `subjects`「占事先认所问之人」（《增删卜易·用神章第八》，取最后出现的六亲；「梦」走世爻）；疾病类主用神改世爻；占类关键词补全 + 新增天时（求雨父母 / 求晴子孙）。brief 增「所问之人」一行，核对清单加一条。
- 机械分：取用神 49.1% → 81.2%、应期候选 43.2% → 46.2%、方向一致 51.9% → 52.8%（233 例；`eval/liuyaoqa/material_score_v1.json` / `_v2.json`）。83 条单测全过。

### v0.9.2（2026-12-17）BaziQA 第二轮：按错题补材料包与知识库

- 按 `eval/baziqa/error_analysis_run1.md` 的三层错因改 `xuanxue/bazi/analysis.py`：新增【七、大运（十神）】【九、流年表】（出生年起 90 年：干支、干/支十神、与四柱及大运的刑冲合会）【十、六亲取用】【十一、五行脏腑（取象）】；【三、格局】带《子平真诠》取用/成/败/救应；十神释义带取象（brief 约 2.9k → 5.8k 字）。
- 知识库 `xuanxue/bazi/lore/` 新增 `ziping.json`（《子平真诠》原文 24 段 + 13 格局成败救应，逐句回核殆知阁本）、`liuqin.json`、`zangfu.json`；`BAZI_ANALYSIS_PROMPT` 补「所问 → 星/宫 → 流年表 → 选项」应期顺序与 2 条硬规矩。
- BaziQA 第二轮（run=2，555 题全走免费 WorkBuddy）：full 32.9%、bazi-only 33.7%、contest8 39.2%——与 run1 的 33.6% / 36.5% / 37.9% 差在单轮噪声内，未见提升（详见 `eval/baziqa/README.md`）。

### v0.9.1（2026-12-17）BaziQA 测准 + 子初换日

- 八字排盘改 `setSect(1)` 子初换日：晚子时（23:00–23:59）日柱随次日、时干一致；对拍 BaziQA 官方 stated 盘 116/116 一致。
- 新增 `tools/baziqa_eval.py`（`bazi_chart` 材料 + `BAZI_ANALYSIS_PROMPT` 考试制跑分，含分批/单题重试/resume）与 `tools/diff_baziqa.py`；结果与口径见 `eval/baziqa/`。

### v0.9.0（2026-12-17）仓库统一整理

- 包名 / 插件 id / 挂载标识 / 日志前缀统一为 `dsh-xuanxue-plugin`；README 标题与内容改为玄学综合插件（六爻 + 八字 + 风水）；agent 预设改名「玄学综合助手」。
- 预设补齐三套工具（`tool-liuyao` / `tool-bazi` / `tool-fengshui`，统一 `prompt: full`）；社区预设同步清单补全 `env.mjs` / `xuanxue/` / `citations.json` / `lore/` / 八字风水模块等运行文件；预设 id 改为 `xuanxue` / `preset-xuanxue`。
- 补 MIT LICENSE；清理旧名残留与文档过时数字。

### v0.8.0（2026-12-17）知识库

- 六爻引文原文 11 → 35 条、转述 8 → 23 条；`when` 条件 6 → 25 个；材料包多「卦况」行。
- 八字 `lore/{tiaohou,shishen,geju}.json`：调候表 120 条（含两处笔误校记）、十神 10 条、格局 13 条；材料包多调候/格局/十神释义，提示词硬规矩 +2。
- 测试：Python 83 条 + 四个 Node 契约测试全过。

### v0.7.0（2026-12-17）风水

- 收进 `xuanxue/fengshui`：九宫实测 + 八宅游年（歌诀生成）/ 奇门八门双体系 + 三档可信度；`fengshui_kanyu` 工具与 overlay 标注图。

### v0.6.0（2026-12-17）八字

- 收进 `xuanxue/bazi`：四柱/十神/藏干/纳音/旬空/五行分/旺衰/格局/喜用神/大运；对拍旧引擎 380 盘 13 字段 0 差异；`bazi_chart` 工具。

### v0.5.0（2026-12-17）六爻排盘重写

- `xuanxue/liuyao/` 重写并按上表四组对拍 0 差异；解卦提示词按判断顺序重写；旧 `najia/` 变兼容壳。

### v0.4.0（2026-12-04）解卦材料包 + 自占开关

- `analysis.py` 生成取用神/旺衰/引文/核对清单；引文分原文/转述两档；修掉 render 覆盖世应数据的 bug；`scripts/selfcast.mjs` 自占开关。

### v0.3.0 真随机起卦 + 引文

- 新增 `dayan` / `coin` 真随机起卦；卦盘打印起卦法与六爻值；断卦引文带出处。

### v0.2.0 插件化

- 从 agent preset 目录升级为插件目录：自包含 `.venv`、自动部署预设、`node setup.mjs` 一键自举。

---

## 说明与致谢

- 六爻排盘最初参考 `najia`（作者 bopowang，v2.0.1，经改造支持时间起卦），v0.5.0 起已按本项目风格重写为 `xuanxue.liuyao`，`najia/` 只留兼容壳。
- 八字引擎参考旧项目 mingli 的排盘结果做对拍；`tiaohou.json` 转自其《穷通宝鉴》调候表并加校记。
- 风水知识库源自 `fengshui-kb`（九宫实测、八宅游年、奇门八门、三档可信度、古籍原文库与作业流程）。
- 卦辞文本为公有领域《周易》卦爻辞整理；断卦引文出自《增删卜易》（清·野鹤老人撰，李文辉增删）、《黄金策》（题明·刘基）、《周易·系辞上传》，均为公有领域，引文为节录，原文以原书为准。
- 本项目仅供学习与传统文化研究使用，命理解读不构成任何决策依据。
