# 更新日志（CHANGELOG）

本文件记录 dsh-xuanxue-plugin 的版本变化。日期为北京时间。

## v0.9.7（2026-12-20）六爻取用神规则补全（占类 + 婢仆 + 古窖 + 功名优先）

- `lore/yongshen.json`（v3）补 3 个占类，各带 `scene`（焦点 / 六亲角色 / 有利不利 / 情景分支 / 五档断语 / 应期提示）：
  - **六畜 / 牲畜买卖**（用神子孙，《增删卜易·买卖六畜章》）——关键词：六畜 / 买马 / 卖马 / 贩马 / 马匹 / 牛马 / 牲畜 / 牲口 / 禽畜；
  - **趋避 / 防患**（用神子孙，福神解厄，《增删卜易·趋避章》）——关键词：防患 / 趋避 / 防流兵 / 流兵；
  - **孝服 / 尊长凶危**（用神父母）——关键词：孝服 / 丁艰 / 丁忧。
- 所问之人 `subjects`：婢仆归妻财（《用神章第八》占妻妾婢仆以妻财为用神）——仆人 / 仆从 / 婢女 / 奴婢 / 丫鬟 / 丫头 / 婢 / 仆。
- 占类关键词：古窖（地下窖藏）由家宅改归求财（《增删卜易》「财伏而空」）；求财去掉过宽的单字「买 / 卖」（「买豆」仍命中豆）。
- 分类次序：功名提到求财之前——「占财福(又占功名)」这类同命中 1 个关键词的占事走官鬼（《终身财福章》「财生官旺，竟可问名」）。
- LiuyaoQA 机械分（零成本）：取用神 **186/218 = 85.3% → 194/218 = 89.0%**（+8 例：tjy084/155/156/173/176/204/220/230；无一例变错）；应期 130/169 = 76.9% / 全量 141/169 = 83.4%、方向一致 113/214 = 52.8% 不变。Python 单测 86 → 87 条（`test_v3_categories_and_subjects`），全过。

## v0.9.6（2026-12-20）仓库公开、打包整理与提示词注入默认开

- **许可协议改为 CC BY 4.0（署名 4.0 国际）**：`LICENSE` 换为 CC BY 4.0 全文，`package.json` 的 `license` 改 `CC-BY-4.0`，README 徽章与许可段落同步。
- **提示词注入默认开**：`cordis.patch.yml` 与三套工具的 `resolveConfig` 默认 `prompt: full`（未配置时注入三套完整解读规范）；`liuyao:selfcast` 自占规范改为**默认注入**（`state/selfcast.json` 缺省视为开）并重写为「自占四步」（先写三句 → `for_self=true` 起卦 → 解卦补「最站不住的一步」→ `settle hit|miss` 回填），让 AI 自己学会自占。
- 重写 README（目录、功能概览、提示词注入表、三种安装方式、配置项、工具参考、引擎与知识库、评测、开发与测试、故障排查、致谢与许可）；版本记录拆到 `CHANGELOG.md`。
- 打包：`package.json` 的 `files` 改为显式白名单（排除 `__pycache__` / `*.pyc`），新增 `.npmignore`；补 `bugs` 字段，去掉 `private`。
- 安装验证：`dsh plugin --profile <name> add <tarball|github:...>` 可安装，装完自动进入 `dsh.profile.bundles` 并在 `--dump-config` 中挂载 `- id: dsh-xuanxue-plugin`；插件加载后注册 `liuyao_qigua` / `bazi_chart` / `fengshui_kanyu` 三工具与 `liuyao:analysis` / `liuyao:selfcast` / `bazi:analysis` / `fengshui:analysis` 四段提示词，首次加载自动建 `.venv`。
- 清理文档里的个人路径与评测通道名（统一为通用占位 / 通道 A–D）。

## v0.9.5（2026-12-19）六爻按场景断 + 取用神再修准 + 统一提示词

- 占类新增 `scene`（焦点、六亲角色、有利/不利六亲、情景分支、五档断语、应期提示）；新增「文书 / 证照 / 批文」占类。
- `analysis.py` 新增原神/忌神/仇神逐爻分析、场景判断、情景对照、同卦异事对照；婚姻按性别取用神；疾病近病/久病分支提示。
- 取用神关键词修准：岁考/道考归考试（父母）、文书类（父母）、姥爷/姥姥等长辈称谓归父母、夫妇取妇归妻财、女家归官鬼、月令走世爻。
- 解卦提示词改为按占事场景断吉凶（同一官鬼在功名是官星、在疾病是病星、在求财是耗财），按「依据→含义→结论」详写，断语不用不确定词。
- 回测机械分：取用神 186/218 = 85.3%（+4.1pp）；应期 130/169 = 76.9%（前 6 条）/ 141/169 = 83.4%（全量）；方向一致 113/214 = 52.8%。
- 仓名从 dsh-liuyao-plugin 改为 dsh-xuanxue-plugin。

## v0.9.4（2026-12-17）六爻应期候选补全（动爻/变爻/元神/忌神/冲空）

- `xuanxue/liuyao/analysis.py` 的 `yingqi_candidates()` 重写：旧版只给「用神值/合/冲 + 旬空出空」4 条；现按《增删卜易·应期章》的轻重排先后、去重取前 6 条：① 用神值/合/冲 → ② 旬空出空/冲空 → ③ 动爻值/变爻值 → ④ 元神值/冲元、忌神值/冲忌。新增 `limit` 参数（默认 6，`limit=0` 全量）。
- 机械分：应期候选含金标准 46.2% → **77.5%**（前 6 条）/ 84.6%（全量），169 例；取用神与方向一致不动。`tools/liuyaoqa_material_score.py` 增「应期_全量」诊断列；83 条单测全过。

## v0.9.3（2026-12-17）六爻 LiuyaoQA 回测 + 取用神修准

- 新增 `eval/liuyaoqa/`：234 例卦例题面（`cases.jsonl`）、金标准（`gold.jsonl`）、批卷脚本与 README；`tools/liuyaoqa_{build,gold,eval,score,material_score}.py`。
- 取用神（`lore/yongshen.json` + `xuanxue/liuyao/analysis.py`）：新增 `subjects`「占事先认所问之人」（《增删卜易·用神章第八》，取最后出现的六亲；「梦」走世爻）；疾病类主用神改世爻；占类关键词补全 + 新增天时（求雨父母 / 求晴子孙）。brief 增「所问之人」一行，核对清单加一条。
- 机械分：取用神 49.1% → 81.2%、应期候选 43.2% → 46.2%、方向一致 51.9% → 52.8%（233 例；`eval/liuyaoqa/material_score_v1.json` / `_v2.json`）。83 条单测全过。

## v0.9.2（2026-12-17）BaziQA 第二轮：按错题补材料包与知识库

- 按 `eval/baziqa/error_analysis_run1.md` 的三层错因改 `xuanxue/bazi/analysis.py`：新增【七、大运（十神）】【九、流年表】（出生年起 90 年：干支、干/支十神、与四柱及大运的刑冲合会）【十、六亲取用】【十一、五行脏腑（取象）】；【三、格局】带《子平真诠》取用/成/败/救应；十神释义带取象（brief 约 2.9k → 5.8k 字）。
- 知识库 `xuanxue/bazi/lore/` 新增 `ziping.json`（《子平真诠》原文 24 段 + 13 格局成败救应，逐句回核殆知阁本）、`liuqin.json`、`zangfu.json`；`BAZI_ANALYSIS_PROMPT` 补「所问 → 星/宫 → 流年表 → 选项」应期顺序与 2 条硬规矩。
- BaziQA 第二轮（run=2，555 题全走免费第三方通道 B）：full 32.9%、bazi-only 33.7%、contest8 39.2%——与 run1 的 33.6% / 36.5% / 37.9% 差在单轮噪声内，未见提升（详见 `eval/baziqa/README.md`）。

## v0.9.1（2026-12-17）BaziQA 测准 + 子初换日

- 八字排盘改 `setSect(1)` 子初换日：晚子时（23:00–23:59）日柱随次日、时干一致；对拍 BaziQA 官方 stated 盘 116/116 一致。
- 新增 `tools/baziqa_eval.py`（`bazi_chart` 材料 + `BAZI_ANALYSIS_PROMPT` 考试制跑分，含分批/单题重试/resume）与 `tools/diff_baziqa.py`；结果与口径见 `eval/baziqa/`。

## v0.9.0（2026-12-17）仓库统一整理

- 包名 / 插件 id / 挂载标识 / 日志前缀统一为 `dsh-xuanxue-plugin`；README 标题与内容改为玄学综合插件（六爻 + 八字 + 风水）；agent 预设改名「玄学综合助手」。
- 预设补齐三套工具（`tool-liuyao` / `tool-bazi` / `tool-fengshui`，统一 `prompt: full`）；社区预设同步清单补全 `env.mjs` / `xuanxue/` / `citations.json` / `lore/` / 八字风水模块等运行文件；预设 id 改为 `xuanxue` / `preset-xuanxue`。
- 补 MIT LICENSE；清理旧名残留与文档过时数字。

## v0.8.0（2026-12-17）知识库

- 六爻引文原文 11 → 35 条、转述 8 → 23 条；`when` 条件 6 → 25 个；材料包多「卦况」行。
- 八字 `lore/{tiaohou,shishen,geju}.json`：调候表 120 条（含两处笔误校记）、十神 10 条、格局 13 条；材料包多调候/格局/十神释义，提示词硬规矩 +2。
- 测试：Python 83 条 + 四个 Node 契约测试全过。

## v0.7.0（2026-12-17）风水

- 收进 `xuanxue/fengshui`：九宫实测 + 八宅游年（歌诀生成）/ 奇门八门双体系 + 三档可信度；`fengshui_kanyu` 工具与 overlay 标注图。

## v0.6.0（2026-12-17）八字

- 收进 `xuanxue/bazi`：四柱/十神/藏干/纳音/旬空/五行分/旺衰/格局/喜用神/大运；对拍旧引擎 380 盘 13 字段 0 差异；`bazi_chart` 工具。

## v0.5.0（2026-12-17）六爻排盘重写

- `xuanxue/liuyao/` 重写并按上表四组对拍 0 差异；解卦提示词按判断顺序重写；旧 `najia/` 变兼容壳。

## v0.4.0（2026-12-04）解卦材料包 + 自占开关

- `analysis.py` 生成取用神/旺衰/引文/核对清单；引文分原文/转述两档；修掉 render 覆盖世应数据的 bug；`scripts/selfcast.mjs` 自占开关。

## v0.3.0 真随机起卦 + 引文

- 新增 `dayan` / `coin` 真随机起卦；卦盘打印起卦法与六爻值；断卦引文带出处。

## v0.2.0 插件化

- 从 agent preset 目录升级为插件目录：自包含 `.venv`、自动部署预设、`node setup.mjs` 一键自举。

---
