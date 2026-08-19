# 六爻起卦插件（DeepSeek Harness / DSH）

一个用于 **DeepSeek Harness（DSH）** 的 agent 工具插件：把传统**六爻纳甲筮法**起卦排盘能力带给 AI agent。用户需要占测时，agent 会智能调用 `liuyao_qigua` 工具排出一个完整卦盘，然后在回答中完整展示卦盘，并依据六爻理论进行专业解卦分析。

> 命理分析仅供决策参考，不构成绝对结论。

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

## 目录结构

```
dsh-liuyao-plugin/
├── liuyao-tool.mjs       # DSH 工具插件（注册 liuyao_qigua 工具 + 解卦提示词）
├── liuyao.py             # 排盘封装脚本（被插件调用）
├── guaci-fixed.json      # 修复后的 64 卦卦辞数据
├── najia/                # 捆绑的 najia 排盘模块（含排盘模板 standard.tpl）
│   ├── __init__.py
│   ├── const.py
│   ├── utils.py
│   ├── najia.py
│   └── data/standard.tpl
└── README.md
```

---

## 环境要求

1. **DeepSeek Harness（DSH）**，且能创建/编辑 agent preset。
2. **Python 3.10+**（建议 3.11/3.12），并安装依赖：

   ```bash
   pip install lunar-python lunarcalendar arrow jinja2
   ```

   本插件已经**捆绑**了 najia 排盘模块，**不需要**额外的 `Deepseek-Web 9` 源码目录。

---

## 安装与配置

### 1. 安装 Python 依赖

```bash
pip install lunar-python lunarcalendar arrow jinja2
```

### 2. 把插件放进一个 agent preset 目录

DSH 的用户 preset 位于 `${DSH_HOME:-$HOME/.dsh}/.agent-presets/<id>/`（Windows 桌面版通常为 `%APPDATA%\dsh-desktop\harness\.agent-presets\`）。

把本仓库整个目录复制进去，例如：

```
<DSH_HOME>/.agent-presets/liuyao/
├── liuyao-tool.mjs
├── liuyao.py
├── guaci-fixed.json
└── najia/...
```

### 3. 在 `agent.cordis.yml` 中加入工具行

在该 preset 的 `agent.cordis.yml` 里加一行（`name` 用相对路径指向插件文件，相对本目录解析）：

```yaml
- id: tool-liuyao
  name: ./liuyao-tool.mjs
  config:
    pythonPath: python
```

- `pythonPath`：Python 可执行文件。默认 `python`（走 PATH）；如你的环境用别的解释器，改成绝对路径，例如 `D:\Anaconda\python.exe` 或 `/usr/bin/python3`。
- 该行**不发布任何服务**，只消费主机的 `tools` 与 `systemPrompt` 注册表，因此无需放进 `isolate` 域，放在根层级即可。

如果你还没有这个 preset，最快的做法是从 DSH 内置的 `standard`（标准模式）preset 复制一份，再在上面的 identity 区附近加入上面的 `tool-liuyao` 行。

### 4. （可选）写 `preset.yml`

```yaml
name: 六爻起卦助手
description: 在标准编码 Agent 能力之上，增加六爻起卦排盘与专业解卦能力。
```

---

## 使用

1. 新建/切换会话，选择上面配置的 preset（例如「六爻起卦助手」）。
2. 直接对 agent 说，例如：
   - 「帮我测一下最近工作运势」（→ `current` 当前时间起卦）
   - 「用 2025 年 6 月 18 日 10 点起一卦，看这件事能不能成」（→ `datetime` 指定时间起卦）
   - 「我摇了六个爻：初爻老阳、二爻少阴……」（→ `manual` 指定卦象）
3. agent 会调用 `liuyao_qigua` 排出卦盘，并在回答中以「一、卦盘原文」完整展示卦盘，再进行解卦分析。

### 手动卦（manual）的 `yao_list` 约定

- 长度 6，**自下而上**：`[初爻, 二爻, 三爻, 四爻, 五爻, 上爻]`。
- 每爻取值：`1=少阳`、`2=少阴`、`3=老阳(动)`、`4=老阴(动)`。

---

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 工具调用报「无法启动 Python」 | 检查 `pythonPath`：`python` 是否在 PATH；或改成绝对路径 |
| 报「ModuleNotFoundError: lunar_python / lunarcalendar / arrow / jinja2」 | 重新执行 `pip install lunar-python lunarcalendar arrow jinja2` |
| 排盘正常但无卦辞 | 确认 `guaci-fixed.json` 与 `liuyao.py` 在同一目录，且未被改名 |
| agent 回答没有完整卦盘 | 确认使用的是带 `liuyao:analysis` 提示词的插件版本；必要时让 agent「把卦盘原文原样贴出来」 |

---

## 说明与致谢

- 排盘算法基于 `najia`（作者 bopowang，v2.0.1，经改造支持时间起卦），捆绑于本仓库 `najia/` 目录，仅用于起卦排盘。
- 卦辞文本为公有领域的《周易》卦爻辞整理，已做乱码/网址清洗与 64 卦补全。
- 本项目仅供学习与传统文化研究使用，命理解读不构成任何决策依据。
