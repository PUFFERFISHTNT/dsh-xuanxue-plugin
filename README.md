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

## 功能特性

- **三种起卦方式**（由 agent 根据用户语言智能选择）：
  | method | 说明 | 必需参数 |
  | --- | --- | --- |
  | `current` | 当前时间起卦（“现在/当前/马上”起卦） | 无（`matter` 建议填） |
  | `datetime` | 指定时间起卦（给定公历年月日，可含时分） | `year` `month` `day`（`hour` `minute` 可选） |
  | `manual` | 指定卦象（已摇好/指定六爻） | `yao_list`（长度 6，自下而上） |

- **完整卦盘输出**：公历、干支（含旬空）、得卦行、六爻排盘表（六神 / 伏神 / 六亲 / 纳甲 / 爻象 / 世应 / 动爻）、本卦卦辞（彖曰、象曰）、全部六爻爻辞。
- **文本检查与修复**：对卦辞数据做了“网址 / BBCode / 乱码”清洗，并把原库缺失的两卦（恒、艮）补全为完整 64 卦。
- **专业解卦提示词**：插件同时向 agent 注入 `liuyao:analysis` 提示词章节，指导 agent 取用神、看世应、看动爻、断月建日辰旺衰、判吉凶。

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
├── liuyao.py          # 排盘封装脚本（被工具调用）
├── guaci-fixed.json   # 修复后的 64 卦卦辞数据
├── requirements.txt   # Python 依赖清单
├── najia/             # 捆绑的 najia 排盘模块（含排盘模板 standard.tpl）
├── agent-preset/      # 内置 agent 预设（preset.yml + agent.cordis.yml，无绝对路径）
├── test/              # 回归测试（node test/preset-block.test.mjs，零依赖）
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
2. agent 会调用 `liuyao_qigua` 排出卦盘，并在回答中以「一、卦盘原文」完整展示卦盘，再进行解卦分析。

### 手动卦（manual）的 `yao_list` 约定

- 长度 6，**自下而上**：`[初爻, 二爻, 三爻, 四爻, 五爻, 上爻]`。
- 每爻取值：`1=少阳`、`2=少阴`、`3=老阳(动)`、`4=老阴(动)`。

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
- 本项目仅供学习与传统文化研究使用，命理解读不构成任何决策依据。
