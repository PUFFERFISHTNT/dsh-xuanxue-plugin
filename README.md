# dsh-xuanxue-plugin

**玄学综合插件（六爻 · 八字 · 阳宅风水）for DeepSeek Harness (DSH)**

<p>
  <img alt="license" src="https://img.shields.io/badge/license-CC%20BY%204.0-blue.svg">
  <img alt="node" src="https://img.shields.io/badge/node-%3E%3D18-339933.svg">
  <img alt="dsh plugin" src="https://img.shields.io/badge/DSH-plugin-4D6BFE.svg">
  <img alt="version" src="https://img.shields.io/badge/version-0.9.7-brightgreen.svg">
</p>

把**六爻纳甲筮法**、**八字排盘**、**阳宅风水勘验**三套能力装进同一个 DSH 插件：注册 `liuyao_qigua`、`bazi_chart`、`fengshui_kanyu` 三个全局工具和三套解读提示词（`liuyao:analysis` / `bazi:analysis` / `fengshui:analysis`）。

**设计原则：能算死的交给代码，模型只负责按规矩读。**

- 排盘、历法、十神、藏干、纳音、旬空、旺衰、格局、大运、九宫几何、引文检索，全部由本地 Python 引擎按确定规则算出；
- 模型拿到的是 `raw_text`（盘面原文）+ `brief`（材料包）+ `self_check`（核对清单）+ 带出处的知识库引文；
- 材料包是机械底稿，不是答案：解读仍由模型按提示词里的判断顺序完成，但**不另算旺衰、不编造引文、不引入材料包之外的神煞**。

> ⚠️ 命理与风水分析仅供传统文化研究与决策参考，不构成绝对结论，也不构成任何形式的预测或决策依据。工具与评测数据不承诺准确率。

---

## 目录

- [功能概览](#功能概览)
- [安装](#安装)
- [配置项](#配置项)
- [快速开始](#快速开始)
- [工具参考](#工具参考)
- [引擎与知识库](#引擎与知识库)
- [自占开关与卦例账本](#自占开关与卦例账本)
- [评测与准确度](#评测与准确度)
- [开发与测试](#开发与测试)
- [故障排查](#故障排查)
- [版本记录](#版本记录)
- [致谢与许可](#致谢与许可)

---

## 功能概览

| 能力 | 工具 | 输入 | 返回 |
| --- | --- | --- | --- |
| 六爻排盘 + 解卦材料包 | `liuyao_qigua` | 时间（邵康节法）/ 指定时间 / 手工六爻 / 大衍筮法 / 铜钱三枚六掷 | 卦盘原文、材料包（取用神、旺衰逐条、原神/忌神/仇神、场景判断、情景对照、应期候选、引文两档）、核对清单、`facts_json` |
| 八字排盘 + 解盘材料包 | `bazi_chart` | 公历/农历出生年月日时、性别 | 四柱十神、藏干、纳音、旬空、五行力量、旺衰、格局、喜用神、调候、释义、刑冲合会、神煞、大运、流年表、核对清单 |
| 阳宅风水勘验 | `fengshui_kanyu` | 户型图/落位图、坐向、尺寸/面积（可选） | 九宫实测表（覆盖率、缺角、缺口尺寸）、八宅游年 / 奇门八门双体系判读、三档可信度标注、核对清单、overlay 标注图 |

每个工具统一返回：

| 字段 | 含义 |
| --- | --- |
| `raw_text` | 盘面/实测表原文。模型须原样贴出，不得改写、总结或省略 |
| `brief` | 解卦/解盘/勘验材料包（内部底稿，不要求整段贴给用户） |
| `self_check` | 核对清单；回答前逐条核对 |
| `facts_json` | 盘面事实（JSON），便于程序化复核 |

### 提示词注入（Prompt Injection）

插件加载时会通过 `ctx.systemPrompt.section()` 把解读规范注入系统提示词（`config.prompt: full`，默认）：

| 注入名 | order | 内容 |
| --- | ---: | --- |
| `liuyao:analysis` | 200 | 六爻解卦完整规范：先贴 `raw_text` → 取用神 → 旺衰逐条 → 原神/忌神/仇神 → 世应 → 动变 → 场景判断 → 情景对照 → 应期 → 核对清单 |
| `liuyao:selfcast` | 202 | **自占规范**：AI 何时该替自己起卦、不该起、起卦前先写三句、`for_self=true` 的用法、事后 `settle hit/miss` 回填（开关默认开） |
| `bazi:analysis` | 210 | 八字解盘完整规范：日主月令 → 旺衰比例 → 格局成败 → 喜用神与调候分列 → 十神刑冲 → 大运流年 → 星宫取用 |
| `fengshui:analysis` | 220 | 阳宅勘验规范：三档可信度 / 门派并列 / 几何实测 / 四条待现场复核 |

- `prompt: hint` 时改注 `liuyao:capability`（201）/ `bazi:capability`（211）/ `fengshui:capability`（221）三句能力提示（不主动提能力，用户明说才调）；
- `prompt: none` 时只注册工具、不注入提示词；
- 自占规范默认注入（`state/selfcast.json` 缺省视为开）；显式 `node scripts/selfcast.mjs off` 后不再注入。

---

## 安装

### 方式一：DSH 插件管理器（推荐）

```bash
# 从 GitHub 安装（仓库公开）
dsh plugin --profile web add github:PUFFERFISHTNT/dsh-xuanxue-plugin

# 或从本地路径/打包文件安装
dsh plugin --profile web add /path/to/dsh-xuanxue-plugin
dsh plugin --profile web add ./dsh-xuanxue-plugin-0.9.5.tgz
```

装完**重启 DSH**（`dsh web` 或重启 DSH Desktop）。重启后：

- 插件会出现在 profile 的 `dsh.profile.bundles` 中（插件管理器自动加入）；
- 首次加载时自动在插件目录内创建 `.venv` 并安装 Python 依赖（几十秒到几分钟）；
- 任意会话都能直接调用三个全局工具，或按需使用「玄学综合助手」预设。

> 也可以把插件装进别的 profile（如 `desktop`）：把 `--profile web` 换成目标 profile 名即可。**装完必须重启一次 DSH**，新工具才会注册进会话。

### 方式二：源码一键部署（`setup.mjs`）

在仓库根目录运行：

```bash
git clone https://github.com/PUFFERFISHTNT/dsh-xuanxue-plugin.git
cd dsh-xuanxue-plugin
node setup.mjs
```

脚本依次完成（默认目标：Windows `%APPDATA%\dsh-desktop\harness` 或 macOS/Linux `~/.dsh`，可用 `--harness` 指定）：

1. 复制插件源码 → `<harness>/plugins/dsh-xuanxue-plugin/`（跳过 `.git/.venv/node_modules`）；
2. 在插件目录内创建 `.venv` 并安装依赖（`requirements.txt`：lunar-python / lunarcalendar / arrow / jinja2 / colorama / bidict / numpy / pillow；官方 PyPI → 清华 → 阿里云 自动回退）；
3. 在 `<harness>/profiles/<profile>/cordis.patch.yml` 追加挂载行（`../../plugins/dsh-xuanxue-plugin/index.mjs`，`../` 相对路径为 DSH 原生支持，无需 pnpm）；
4. 部署「玄学综合助手」agent 预设到 `<harness>/.agent-presets/xuanxue/`（或官方桌面端写 preset 行）并预热 `.venv`。

**然后完全退出并重启 DSH Desktop**。

| 参数 | 说明 |
| --- | --- |
| `--harness <path>` | 指定 DSH harness 主目录（默认 `$DSH_HOME` 或 `~/.dsh`） |
| `--profile <name>` | 目标 profile（默认 `web`） |
| `--no-env` / `--no-plugin` / `--no-preset` | 跳过对应步骤 |
| `--force` | 强制重新部署预设 / 重建环境 |
| `--uninstall` | 移除挂载行（可选删除插件目录与预设） |

### 方式三：手动安装

**A. 插件目录方式（等价 `setup.mjs` 前两步）**

1. 把本仓库复制到 `<harness>/plugins/dsh-xuanxue-plugin/`；
2. 在 `<harness>/profiles/<profile>/cordis.patch.yml`（顶层 YAML 数组）末尾追加：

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

**D. 官方桌面端预设块：`persona.prefix` 必须单行**

官方桌面端（0.1.7+）只认「预设行」，由 `buildOfficialPresetBlock()` 以 `agent-preset/standard-official.patch.yml` 为底生成后追加到 `<harness>/profiles/desktop/cordis.patch.yml`，行 id 为 `preset-xuanxue`，并插入三行工具（`tool-liuyao` / `tool-bazi` / `tool-fengshui`，均传 `prompt: full`）。生成时有一条硬约束：

- **`persona.prefix` 必须写成单行标量**。写成跨行折叠块（`prefix: >-`）会让 YAML 解析器把后续插件行吸进标量或报 `bad indentation of a mapping entry`，整段预设声明残缺。回归测试：`node test/preset-block.test.mjs`。

### 环境要求

1. **DeepSeek Harness（DSH）** 桌面版 / Web profile；
2. **Node.js >= 18**；
3. **系统装有 Python 3.10+**。插件会在插件目录内建独立 `.venv`，不污染系统环境；也可在插件 config 里用 `pythonPath` 显式指定解释器。

### 从旧版 `dsh-liuyao-plugin` 迁移

v0.9.0 起包名、插件 id、预设名统一为 `dsh-xuanxue-plugin` / `玄学综合助手`（预设目录 `.agent-presets/xuanxue`，官方预设行 `preset-xuanxue`）：

- 若 harness 里还挂着旧 `dsh-liuyao-plugin` 行（`profiles/web/cordis.patch.yml` 里的 `../../plugins/dsh-liuyao-plugin/index.mjs` 或旧的 bundle 行），先删掉旧挂载行与旧插件目录再装新版，避免两个插件同时注册同名工具；
- 工具名不变：`liuyao_qigua` / `bazi_chart` / `fengshui_kanyu`；
- 旧计划里的 `.agent-presets/liuyao` 与 `preset-liuyao` 预设行请用新版替换。

---

## 配置项

在挂载行或 profile 的 `cordis.patch.yml` 里配置：

```yaml
- id: dsh-xuanxue-plugin
  name: dsh-xuanxue-plugin
  config:
    prompt: full        # full（默认，三套完整解读规范 + 自占规范）/ hint（一句话能力提示）/ none
    preset: false       # 设为 false 时不自动部署「玄学综合助手」预设
    pythonPath: /usr/bin/python3   # 可选：指定已装好依赖的 Python 解释器
```

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `prompt` | `full` | `full`：注入三套完整解读规范（`liuyao:analysis` / `liuyao:selfcast` / `bazi:analysis` / `fengshui:analysis`，约 2600 tokens）；`hint`：只注入一句能力提示（省 token）；`none`：不注入提示词 |
| `preset` | `true` | 是否在加载时自动部署 agent 预设（幂等）。设为 `false` 可阻止下次加载再写回预设行 |
| `pythonPath` | 空 | 空：自动用插件目录 `.venv`（缺失则自动创建）；非空：直接用指定解释器 |

---

## 快速开始

重启 DSH 后直接对 agent 说：

- **六爻**
  - 「帮我测一下最近工作运势」→ `current`（当前时间起卦，同一时辰同卦）
  - 「用 2025 年 6 月 18 日 10 点起一卦，看这件事能不能成」→ `datetime`
  - 「我摇了六个爻：初爻老阳、二爻少阴……」→ `manual`
  - 「认真摇一卦 / 用蓍草起一卦」→ `dayan`（大衍筮法，真随机）
  - 「用铜钱摇一卦」→ `coin`（三枚六掷，真随机）
- **八字**
  - 「排一下 1995 年 3 月 23 日 12 点男命的八字，看事业」→ `bazi_chart`
- **风水**
  - 「这张户型图坐北朝南，帮我看看缺角和八宅游年」→ `fengshui_kanyu`（传图片路径与 `sitting`）

### 手动卦（`manual`）的 `yao_list` 约定

- 长度 6，**自下而上**：`[初爻, 二爻, 三爻, 四爻, 五爻, 上爻]`；
- 每爻取值：`1=少阳`、`2=少阴`、`3=老阳(动)`、`4=老阴(动)`。

---

## 工具参考

### `liuyao_qigua` —— 六爻起卦与解卦材料包

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `method` | 是 | `current`（当前时间，邵康节法）/ `datetime`（指定时间）/ `manual`（指定六爻）/ `dayan`（大衍筮法）/ `coin`（铜钱三枚六掷） |
| `matter` | 是 | 占测事项（一句话）。**取用神靠它**，例如「占：下周五前能不能拿到回款」 |
| `question` | 否 | 用户原话里的具体问题，越具体取用神越准 |
| `year` `month` `day` | `datetime` 必填 | 公历年月日 |
| `hour` `minute` | 否 | 公历时分（缺省 0） |
| `yao_list` | `manual` 必填 | 长度 6 的整数数组，自下而上，1/2/3/4 见表 |
| `seed` | 否 | 固定随机种子（仅测试/复现；正式占测不要传） |
| `for_self` | 否 | 替自己起卦时传 `true`（需自占开关打开，见下文） |

返回的 `raw_text` 包含：公历时间、干支（含旬空）、得卦行、六爻排盘表（六神 / 伏神 / 六亲 / 纳甲 / 爻象 / 世应 / 动爻）、本卦卦辞与彖象、全部爻辞。

`brief` 材料包包含：占类与取用神、用神旺衰（月建 / 日辰 / 旬空 / 月破 / 动变 / 伏神 / 世应逐条带加减）、原神/忌神/仇神逐爻状态、卦况（六冲六合 / 反吟伏吟 / 三合 / 入墓 / 暗动 / 日破等）、动爻变爻、场景判断（同卦异事吉凶对照）、情景对照（未知前提分支）、应期候选（按日计）、两档引文（原文可引 / 转述不可加引号）、核对清单。

### `bazi_chart` —— 八字排盘与解盘材料包

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `year` `month` `day` | 是 | 出生年月日（公历或农历，看 `calendar`） |
| `gender` | 是 | `male` / `female`（大运顺逆靠它） |
| `hour` `minute` | 否 | 出生时分（缺省 0） |
| `calendar` | 否 | `solar`（默认）/ `lunar` |
| `leap` | 否 | 农历闰月时传 `true` |
| `matter` `question` | 否 | 所问之事 / 具体问题 |
| `ref_year` | 否 | 按哪一年看当前大运/流年（缺省今年） |

`raw_text` 包含：公历、农历、节气、命宫胎元、四柱表（天干 / 地支 / 藏干 / 纳音 / 十二长生）、五行力量、旺衰、格局、刑冲合会、神煞、大运。

`brief` 材料包包含：日主与月令、旺衰比例、格局与透干及释义、喜用神（扶抑）、调候（《穷通宝鉴》，与扶抑并列不混）、十神释义与取象、刑冲合会、大运（十神）、流年表（出生年起 90 年）、六亲取用（宫位 + 十神）、五行脏腑、核对清单。

### `fengshui_kanyu` —— 阳宅风水勘验

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `image` | 是 | 户型图 / 落位图的本地图片路径 |
| `sitting` | 否 | 坐向（如「坐北朝南」「坎」「北」）；**不知道就别传**，报告里写「坐向待现场罗盘实测」 |
| `mm_width` `mm_height` | 否 | 水平/垂直尺寸链总长（mm），用于标定与校验比例尺 |
| `area_sum` | 否 | 图上各房间标注面积之和（㎡），用于校验 |
| `matter` | 否 | 所问之事 |
| `out_dir` | 否 | 输出目录（overlay 与 ASCII 落在这里） |

返回九宫实测表（覆盖率、缺角/内收、太极点）、八宅大游年 / 奇门八门双体系判读、三档可信度标注（【古籍原文可考】/【术数流派通行说法】/【网络泛说·无出处】）、待现场复核项。**门派冲突一律并列，不代为取舍；几何用实测数据，不目测。**

---

## 引擎与知识库

### 模块一：六爻（`xuanxue.liuyao`）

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

- **解卦材料包**：`xuanxue/liuyao/analysis.py` 从盘面直接推出取用神、用神旺衰逐条（月建 / 日辰 / 旬空 / 月破 / 动变回头 / 伏神 / 世应，每条带方向与依据）、原神/忌神/仇神、场景判断、情景对照、应期候选、按卦况检索的引文、核对清单。
- **引文两档**：`citations.json` 收录原文 35 条（可加引号，逐句据维基文库《增删卜易》核对）；`lore/rules-extra.json` 收录转述 23 条（只能讲意思，不得加引号）。`lore/yongshen.json` 是占类关键词 → 用神/参看表（17 类占类 + 称谓补充）。
- **按卦况检索**：`when` 条件 25 个（`always` / `dong` / `kong` / `po` / `fu` / `chonghe` + `jing` / `dufa` / `dujing` / `an` / `ripo` / `jinshen` / `liangxian` / `mu` / `fanfu` / `sanhe` / `xing` / `liuhe` / `liuchong` / `youhun` / `guihun` / `lin` / `rihe` / `yuehe` / `richong`）；卦里没出现的情况不塞引文。材料包「五、引文」前会列一行「卦况」。

### 模块二：八字（`xuanxue.bazi`）

- 排盘引擎：`tables.py`（十神、藏干权重、纳音、旬空、十二长生、刑冲合会、神煞）、`chart.py`（四柱 → 十神/藏干/纳音/旬空/五行分/旺衰/格局/大运/起运）、`render.py`、`analysis.py`。
- **对拍旧引擎**（`tools/diff_bazi.py`，默认 90 盘、`--full` 380 盘，13 个字段 **0 差异**）：四柱、十神、藏干、纳音、五行分、强弱分、十二大运、命宫、胎元、上运时间；另用 `lunar_python` 核过纳音 / 旬空 / 十二长生 / 十神。指纹在 `tests/golden/bazi.json`。
- **知识库** `xuanxue/bazi/lore/`：
  - `tiaohou.json`：《穷通宝鉴》调候用神表 120 条（10 干 × 12 支），转自 mingli `datas.py` 的 `tiaohous`，解析成 1/2/3 档天干；原表两处非天干笔误（辛午「巳」、辛酉「申」）照录并写校记。
  - `shishen.json`：十神 10 条取象与通行喜忌；`geju.json`：13 个格局释义与宜忌。
  - `ziping.json`：《子平真诠》原文摘条 24 段（论用神、成败救应、变化、相神、配气候、六亲、行运、八格分论、星辰无关格局等）+ 13 个格局的取用顺逆 / 成 / 败 / 救应（据殆知阁《子平真诠评注》本录，逐句回核）。
  - `liuqin.json`：六亲取用表（宫位 + 十神，男女命分列）；`zangfu.json`：五行配脏腑取象。
  - 材料包：`【三、格局】`带《子平真诠》取用/成/败/救应，`【六】`十神释义带「取象」，`【七、大运（十神）】`、`【九、流年表】`（出生年起 90 年，逐年干支、干十神/支十神、与四柱及大运的刑冲合会）、`【十、六亲取用】`、`【十一、五行脏腑】`；提示词补应期顺序（星/宫 → 流年表 → 选项）与六亲/格局成败的核对规矩；调候与扶抑两套口径仍不得混为一条。
- 口径说明：藏干权重（本气 5、中气 2、余气 1，子卯酉单气 8）与「月支再加算一次」沿用旧引擎；旬空按六十甲子自推（旧表曾把「巳」写成「己」，新代码不照抄）。
- 子初换日：`setSect(1)`，晚子时（23:00–23:59）日柱随次日、时干一致；对拍 BaziQA 官方 stated 盘 116/116 一致。

### 模块三：风水（`xuanxue.fengshui`）

- `tables.py`：九宫布局、八卦方位、**八宅大游年按《卜居秘髓·阳宅大游年》歌诀生成**（不用流传表）、奇门八门本宫、三档可信度。
- `analysis.py`：勘验材料包（九宫覆盖率表、缺角判定、八宅游年、奇门八门、可信度提醒、核对清单）。
- `jiugong.py`：由户型图位图算九宫覆盖率与缺口尺寸（障碍掩码 → 外轮廓 → 外接矩形三等分 → 逐宫覆盖率；可用尺寸链与面积和校验），输出 `jiugong.json`、`cells_ascii.txt`、`overlay.png`。
- 知识库：`kb/` 九篇（奇门八门、八宅游年、宅形古法、术语考据、文献总表、作业流程、案例泛海、现镜与警告、FAQ 速答）、`templates/report-outline.md`、`sources/*/MANIFEST.md`。
- 两处注记：`kb/02` 对照表里巽宅、艮宅两行与歌诀对不上，以歌诀为准（该 kb 自己也写了「流传表格偶有抄误」）；依赖新增 numpy + pillow。

### 目录结构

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
│   ├── bazi/          #   tables / chart / render / analysis + lore/{tiaohou,shishen,geju,ziping,liuqin,zangfu}.json
│   └── fengshui/      #   tables / analysis / jiugong.py / kb/ / templates/ / sources/
├── tools/             # 对拍、评测与指纹工具（diff_* / liuyaoqa_* / baziqa_eval ...）
├── eval/              # 评测数据与报告（BaziQA / LiuyaoQA）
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
├── CHANGELOG.md       # 版本记录
└── README.md
```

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
- **默认开**：没有 `state/selfcast.json` 时按开处理（每日上限 3），`liuyao:selfcast` 规范随插件注入，AI 自己学会何时起卦；`node scripts/selfcast.mjs off` 才关闭。
- 规矩写进了提示词：起卦前先写三句——**问句 / 为什么是现在 / 怎么验证**；解完补一句「我可能错在哪」；事后回填，不删记录。
- 回填看的是「卦象预测和实际是否一致」，不是「想做的事成没成」；记 `hit` / `miss` 时把口径写清楚。
- 目前 `selfcast-log.jsonl` 只记自占卦（问句、卦名、动爻、用神、旺衰分、回填状态）；面向所有人的卦例封存与古籍卦例回测尚未接进仓库。

---

## 评测与准确度

**原则：只报可复现的测量，不承诺准确率。** 评测数据、预测与批卷脚本都在 `eval/` 下，可重跑。

### 八字：BaziQA（555 题）

[BaziQA](https://github.com/ChenJiangxi/BaziQA) v2.3.0（2010–2026 真题 555 题），用本插件排盘 + 材料包 + 提示词按考试选择题口径跑分，BaziQA 自带 `eval/score.py` 批卷。

| 赛道 | run1 全部答案合计 | run1 按年宏平均 | run2 全部答案合计 | run2 按年宏平均 |
| --- | ---: | ---: | ---: | ---: |
| `full` 2010–2026（555 题） | 196/555 = 35.3% | 33.6% | 190/555 = 34.2% | 32.9% |
| `full --bazi-only`（290 题） | 105/290 = 36.2% | 36.5% | 97/290 = 33.4% | 33.7% |
| `contest8` 2021–2026（240 题） | 91/240 = 37.9% | 37.9% | 94/240 = 39.2% | 39.2% |
| `contest8 --bazi-only`（105 题） | 36/105 = 34.3% | 36.2% | 41/105 = 39.0% | 38.6% |

- 对照：随机猜约 25%；BaziQA v2.3.0 表里 GPT-6「八字厚盘」全量按年宏平均 39.7%、主榜 45.6%。本插件两轮都低于对照。
- run2 改了材料包/知识库/提示词（加流年表、大运十神、六亲、五行脏腑、《子平真诠》成败救应），但全量 −0.6pp、bazi-only −2.8pp、contest8 +1.3pp，都在单轮噪声（±7.5pp）内——**看不出提升，照实记**。
- 口径与局限（单轮、未投票、题目公开可能污染、两轮所用第三方通道不同）详见 [`eval/baziqa/README.md`](eval/baziqa/README.md)。

### 六爻：LiuyaoQA（234 例）

取 opencode-tianji 整理的《增删卜易》《卜筮正宗》占验卦例 381 则，筛出 234 则可还原卦盘的做 LiuyaoQA（[`eval/liuyaoqa/`](eval/liuyaoqa/README.md)），三题：取用神（Q1）/ 结局（Q2）/ 应期（Q3）。

- **材料包机械分（不调模型）**：取用神 49.1%（107/218）→ 占事所问之人优先 + 疾病改世爻 + 关键词补全后 81.2%（177/218）→ v0.9.5 修准后 85.3%（186/218）→ v0.9.7 补占类（六畜 / 趋避 / 孝服）+ 婢仆归妻财 + 古窖改归求财后 **89.0%**（194/218）；应期候选含金标准 43.2% → 46.2% → 按《增删卜易·应期章》重排后 **77.5%**（前 6 条）/ 84.6%（全量）；吉凶方向一致 51.9% → 52.8%。
- **端到端选择题（V4.1-Flash，233 例）**：run4 Q1 82.1% / Q2 57.9% / Q3 29.6% / 三题全对 14.2%；v0.9.5 的 run5（通道混杂）Q1 83.5% / Q2 57.9% / Q3 24.9%，干净对照 run6（同提示词全量走同一通道）Q1 83.5% / Q2 55.4% / Q3 27.9% / 三题全对 12.0%。
- **照实记**：Q2 的 55.4–57.9% 没超过「一律选吉」多数类基线 58.4%；Q3 的 27.9–30.0% 只略高于「一律选 M」27.5%；Q1 的 81.2–83.5% 低于机械分（85.3% → v0.9.7 89.0%），说明模型没完全照材料包选，端到端还没跑 v0.9.7 的材料包。v0.9.5 端到端总分（12.0–13.7%）没抬起来；要再提得换题面或换信息源。详见 [`eval/liuyaoqa/README.md`](eval/liuyaoqa/README.md)。

### 能保证与不能保证

- **排盘可核**：纳甲、六亲、世应、旬空、月建月破、十神、藏干、大运、九宫覆盖率都是确定规则，能逐项对书核对；
- **起卦可复现**：固定 `seed` 则卦固定，便于测试与对拍；正式占测走系统熵源；
- **解卦/风水不承诺准确率**：六爻断卦与风水判断目前没有公开带答案的评测集；能保证的是：盘按规则排、引文有出处、步骤有核对清单、材料包之外不塞东西。

---

## 开发与测试

```bash
# 全部测试（Node 契约测试 + Python 单测；需要插件目录 .venv 已就绪）
npm test

# 只跑 Python
.venv/bin/python -m unittest discover -s test -p 'test_*.py' -v

# 单跑 Node 测试
node test/preset-block.test.mjs
node test/qigua.test.mjs
node test/bazi-tool.test.mjs
node test/fengshui-tool.test.mjs
node test/selfcast.test.mjs
```

当前基线：**86 条 Python 单测** + 5 个 Node 测试文件（preset-block 7 / qigua 契约 / bazi-tool 4/4 / fengshui-tool 3/3 / selfcast 5/5）。

- `test/preset-block.test.mjs`：官方预设块 YAML 结构回归（三工具行、单行 prefix、幂等部署）。
- `test/qigua.test.mjs`：用插件 `.venv` 调起 Python 测试套件（没装环境时跳过并提示）。
- Python 单测：
  - `test_qigua.py`：大衍取值域/归奇数、2 万卦分布与理论值、种子复现、五种起卦法、`manual` 契约、引文、文本无网址乱码；
  - `test_analysis.py`：语料、世应/变卦、取用神、旺衰、引文 schema 与 `when` 条件、卦况 flags、材料包端到端；
  - `test_golden.py`：六爻排盘指纹（64×64 动爻、64×60 日干支、时间起卦抽样）；
  - `test_bazi.py` / `test_bazi_golden.py`：十神/纳音/旬空/十二长生、命例全字段、子时与立春边界、农历输入、大运顺逆、解盘材料包、调候表 120 条、十神/格局、CLI 往返、排盘指纹；
  - `test_fengshui.py`：大游年歌、坐向认卦、L 形合成户型图九宫实测、未给坐向不出宅卦。
- `test/bazi-tool.test.mjs` / `test/fengshui-tool.test.mjs`：工具契约（参数表、报错、返回结构、提示词）。

开发用脚本：

| 脚本 | 用途 |
| --- | --- |
| `tools/make_golden.py` / `tools/make_bazi_golden.py` | 重新生成 `tests/golden/*.json` 指纹 |
| `tools/diff_paipan.py` / `tools/diff_bazi.py` | 与旧引擎对拍（六爻四组 / 八字 380 盘） |
| `tools/liuyaoqa_build.py` / `liuyaoqa_gold.py` / `liuyaoqa_material_score.py` / `liuyaoqa_eval.py` / `liuyaoqa_score.py` | 建 LiuyaoQA 题面 / 抽金标准 / 机械分 / 端到端 / 批卷（详见 `eval/liuyaoqa/README.md`） |
| `tools/baziqa_eval.py` | BaziQA 考试制评测（分批、resume、流式） |
| `scripts/selfcast.mjs` | 自占开关与卦例账本 |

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
| `dsh plugin add` 失败在 `prepare` / build 审批 | 本包无构建步骤；确认 Node/pnpm 可用，或改用本地路径 / tarball 安装 |

---

## 版本记录

完整版本变化见 [`CHANGELOG.md`](CHANGELOG.md)。当前版本 **v0.9.7**（2026-12-20）：

- 六爻取用神规则补全（v0.9.7）：新增「六畜 / 趋避防患 / 孝服」三类（各带场景），婢仆归妻财，古窖改归求财，「功名」与「财」同命中时功名优先；机械取用神 85.3% → **89.0%**（194/218）；
- 仓库公开与打包整理：重写 README、拆分 `CHANGELOG.md`、清理 npm 包内容（不含 `__pycache__`）、补 `.npmignore`；
- 安装路径统一与验证：`dsh plugin --profile <name> add github:PUFFERFISHTNT/dsh-xuanxue-plugin`（或本地路径 / tarball）+ `node setup.mjs`；
- 六爻按场景断吉凶与取用神修准（v0.9.5 起）：占类场景 `scene`、原神/忌神/仇神逐爻分析、情景对照、同卦异事对照、文书类占类、婚姻按性别取用神；
- 包名/插件 id/预设统一为 `dsh-xuanxue-plugin` / 玄学综合助手。

---

## 致谢与许可

- 六爻排盘最初参考 `najia`（作者 bopowang，v2.0.1，经改造支持时间起卦），v0.5.0 起已按本项目风格重写为 `xuanxue.liuyao`，`najia/` 只留兼容壳。
- 八字引擎参考旧项目 mingli 的排盘结果做对拍；`tiaohou.json` 转自其《穷通宝鉴》调候表并加校记。
- 风水知识库源自 `fengshui-kb`（九宫实测、八宅游年、奇门八门、三档可信度、古籍原文库与作业流程）。
- 卦辞文本为公有领域《周易》卦爻辞整理；断卦引文出自《增删卜易》（清·野鹤老人撰，李文辉增删）、《黄金策》（题明·刘基）、《周易·系辞上传》，均为公有领域，引文为节录，原文以原书为准。
- 评测集：BaziQA（MIT；见 `eval/baziqa/README.md`）、LiuyaoQA 数据来自 opencode-tianji 整理的古籍卦例（许可与来源见 `eval/liuyaoqa/`）。

**License**：[CC BY 4.0（署名 4.0 国际）](https://creativecommons.org/licenses/by/4.0/)，见 [`LICENSE`](LICENSE)。

**免责声明**：本项目仅供学习与传统文化研究使用；命理与风水解读不代表任何事实判断，不构成医疗、法律、投资或其他决策依据。
