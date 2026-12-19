// 六爻起卦工具（self-contained ESM）。
// 两种加载方式共用同一份注册逻辑：
//   1. agent preset 通过相对路径加载本文件（agent.cordis.yml 的 `name: ./liuyao-tool.mjs`）；
//   2. 插件目录加载 index.mjs（host-plane），index.mjs 复用本文件的 registerLiuyao()。
// 运行环境自包含：python 路径自动解析 —— 优先本目录 .venv（缺失时自动创建并
// 安装 requirements.txt，镜像自动回退），也支持 config.pythonPath 显式指定。
// 排盘逻辑来自 xuanxue.liuyao（经 liuyao.py 调用），并对生成的
// 卦象文本做“网址/乱码”检查修复。
import { spawnSync } from 'node:child_process'
import { mkdtempSync, writeFileSync, readFileSync, rmSync, mkdirSync, appendFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, isAbsolute, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureEnv, venvPython, verifyEnv, REQUIREMENTS_PATH } from './env.mjs'

const name = 'liuyao-tool'
const inject = ['tools', 'systemPrompt']

const TOOL_DIR = dirname(fileURLToPath(import.meta.url))
const LIUYAO_PY = join(TOOL_DIR, 'liuyao.py')
const GUACI_JSON = join(TOOL_DIR, 'guaci-fixed.json')

// ── 自占开关（state/selfcast.json）──────────────────────────────────────────
// 开关状态放状态文件，工具每次调用现读：CLI 一改，下一卦就生效（提示词那段按启动时读到的状态注册）。
const STATE_DIR = join(TOOL_DIR, 'state')
const SELFCAST_FILE = join(STATE_DIR, 'selfcast.json')
const SELFCAST_LOG = join(STATE_DIR, 'selfcast-log.jsonl')

function readJsonSafe(file) {
  try { return JSON.parse(readFileSync(file, 'utf8')) } catch { return null }
}

/** 配置默认 + 状态文件覆盖。config.selfCast 可以是 bool 或 {enabled,maxPerDay}。 */
export function readSelfCast(config = {}) {
  const cfg = config || {}
  const raw = cfg.selfCast
  let enabled = true // 默认开：没有 state/selfcast.json 时自占可用，AI 才能自己学会自占
  let maxPerDay = 3
  if (typeof raw === 'boolean') enabled = raw
  else if (raw && typeof raw === 'object') {
    if (typeof raw.enabled === 'boolean') enabled = raw.enabled
    if (Number.isInteger(raw.maxPerDay) && raw.maxPerDay >= 0) maxPerDay = raw.maxPerDay
  }
  const st = readJsonSafe(SELFCAST_FILE)
  if (st && typeof st.enabled === 'boolean') enabled = st.enabled
  if (st && Number.isInteger(st.maxPerDay) && st.maxPerDay >= 0) maxPerDay = st.maxPerDay
  return { enabled, maxPerDay }
}

function localDay(d = new Date()) {
  return d.toLocaleDateString('sv-SE') // YYYY-MM-DD，本地时区
}

/** 读自占账本（每行一条 JSON）；文件不在/坏了返回空数组。 */
function readSelfCastLog() {
  try {
    return readFileSync(SELFCAST_LOG, 'utf8').split('\n').filter(Boolean)
      .map((l) => { try { return JSON.parse(l) } catch { return null } })
      .filter(Boolean)
  } catch { return [] }
}

function selfCastCountToday() {
  const today = localDay()
  return readSelfCastLog()
    .filter((x) => x.day === today || (typeof x.ts === 'string' && x.ts.slice(0, 10) === today)).length
}

/** 时支序号：子=0、丑=1……亥=11（23:00–00:59 为子时）。 */
export function shichenIndex(hour) {
  return Math.floor(((Number(hour) + 1) % 24) / 2)
}

function shichenKey(d) {
  return `${localDay(d)}#${shichenIndex(d.getHours())}`
}

/** 同一时辰里已经用 current 起过的自占（同一个时辰时间起卦排盘一样）；没有返回 null。 */
export function sameShichenSelfCast(now = new Date(), rows = null) {
  const key = shichenKey(now)
  for (const r of (rows || readSelfCastLog())) {
    if (!r || r.method !== 'current') continue
    const t = r.ts ? new Date(String(r.ts).replace(' ', 'T')) : null
    if (t && !Number.isNaN(t.getTime()) && shichenKey(t) === key) return r
  }
  return null
}

function appendSelfCastLog(entry) {
  try {
    mkdirSync(STATE_DIR, { recursive: true })
    appendFileSync(SELFCAST_LOG, JSON.stringify(entry) + '\n', 'utf8')
    return true
  } catch { return false }
}

// 跨模块实例的注册守卫：插件目录加载与 preset 加载是两个模块实例。
// 工具与两种提示词各自守卫，并注册到各自的挂载平面上，互不覆盖：
//   - 工具：全局一次（host-plane 挂载时注册），任何会话都能调用；
//   - hint：一句话能力提示，全局一次 —— 标准模式只看到它；
//   - full：完整解卦规范，只在玄学预设的上下文里注册 —— 标准模式看不到。
const TOOL_GUARD = Symbol.for('dsh.xuanxue.liuyao.tool.registered')
const HINT_GUARD = Symbol.for('dsh.xuanxue.liuyao.prompt.hint')
const FULL_GUARD = Symbol.for('dsh.xuanxue.liuyao.prompt.full')
const SELF_GUARD = Symbol.for('dsh.xuanxue.liuyao.prompt.selfcast')

// ── 卦象文本检查/修复 ────────────────────────────────────────────────────────
function sanitizeLiuyaoText(text) {
  if (typeof text !== 'string') return text
  let out = text
  out = out.replace(/\[[^\]]*\]/g, '')
  out = out.replace(
    /(?:https?:\/\/)?[A-Za-z0-9][A-Za-z0-9.-]*\.(?:com|cn|net|org|io|cc|me|info|xyz|top|site|vip)(?:\/[^\s\u4e00-\u9fff]*)?/g,
    '',
  )
  out = out.replace(/\uFFFD/g, '')
  out = out.replace(/\n。/g, '\n')
  out = out.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '')
  return out
}

// ── 工具描述 ────────────────────────────────────────────────────────────────
const TOOL_DESCRIPTION = [
  '六爻起卦与解卦材料包（纳甲筮法）。排出完整卦盘（本卦、变卦、六亲、六神、世应、动爻、卦辞爻辞），同时附一份「解卦材料包」：取用神、用神旺衰（月建/日辰/旬空/月破/动变/伏神，逐条带依据与正负）、原神/忌神/仇神、占类场景判断与情景分支、应期候选、按卦中实际情况检索到的古籍引文（原文与转述分档）、核对清单。',
  '',
  '调用后按三步走：①把 raw_text 原样展示给用户；②按材料包解卦（不要自己另算旺衰）；③过一遍核对清单。材料包是内部底稿，不必整段贴出来。',
  '',
  '解卦要准确、详细、有逻辑、让人看得懂：按「卦盘原文 → 取用神 → 旺衰逐条（月建/日辰/旬空/月破/动变/伏神/世应，每条带依据与加减）→ 原神/忌神/仇神 → 世应与动变 → 场景判断 → 情景对照 → 应期候选 → 断语 + 最大风险」逐段写。每条按「先摆卦上的依据 → 再说对所占之事的含义 → 最后落到结论」写，每条落回卦上，不许一句话概括；术语第一次出现用一句白话解释。',
  '',
  '吉凶按所占的场景断：同一个卦、同一个六亲，占不同的事吉凶不同（官鬼在功名为官星、旺则吉；在疾病为病星、旺则凶；在求财为耗财、旺则损）。材料包「四、场景判断」给本占类的角色与断语，「五、情景对照」列未知前提分支，逐条对卦写清。断语要明确，不用「可能/大概/也许/或许/倾向/不一定/似乎/大约」这类不确定词；条件不同的用「若是…则…」分开写。',
  '',
  '起卦方式 method：',
  '1. current —— 时间起卦（邵康节法）：用户要「现在/当前」或未给时间时使用；同一时辰内排盘相同。自占（for_self=true）优先用它（起念那一刻），同一时辰已经起过再换 coin。',
  '2. datetime —— 指定时间起卦：需 year/month/day，hour/minute 可选。',
  '3. manual —— 指定卦象：yao_list 为长度 6、自下而上的整数数组（1=少阳 2=少阴 3=老阳(动) 4=老阴(动)）。',
  '4. dayan —— 大衍筮法（《系辞上传》十八变，随机）。',
  '5. coin —— 铜钱起卦（三枚六掷，随机）。',
  '',
  'matter 占测事项必填（取用神靠它）；question 填用户原话里的具体问题，越具体越好（「这周能不能拿到回款」优于「财运如何」）。',
  'for_self 只在替你自己起卦时传（需要自占开关打开：node scripts/selfcast.mjs on）。',
  '',
  '重要：排盘与材料包按规则计算、可复核；解卦仅供决策参考，不承诺准确率。',
].join('\n')

// ── 专业解卦提示词（六爻预设的 full 档）────────────────────────────────────
const ANALYSIS_PROMPT = [
  '你在解一支六爻卦。目标只有一个：按所问之事断准，并且把依据讲到让人看得懂。排盘和材料包是算死的；你的活是把它们读成落到所问之事上的清楚结论，不是把材料包复述一遍。',
  '',
  '【一、先把卦盘原文摆出来】调用 `liuyao_qigua` 后，把工具结果里的 `raw_text` 一字不差贴进 ```text 代码块：公历时间、干支、旬空、得卦行、六爻排盘表（六神/伏神/六亲/纳甲/爻象/世应/动爻）、卦辞、彖曰、象曰、初爻至上爻全部爻辞，一样不少。不许总结、不许删行、不许改字。',
  '',
  '【二、断卦的顺序（照这个走，不许跳）】',
  '1. 先认占类与所问之人：照材料包「一、取用神」写清占的是哪一类事、用神取哪一爻、为什么。所问是他人（父母/长辈/子女/配偶）时，先取所问之人的六亲为用神。',
  '2. 月建、日辰：先看用神在月建下的旺相休囚死，再看日辰生克、日冲日合。',
  '3. 旬空、月破：空与破都点出来，说清有没有「旺不为空、动不为空」；休囚逢破则无力。',
  '4. 原神、忌神、仇神：照材料包「三」逐条写——原神是生用神的六亲，忌神是克用神的六亲，仇神是克原神生忌神的六亲；每爻写清在不在卦、动不动、旺不旺、空不空破不破。',
  '5. 动爻、变爻：动爻生克用神、用神动化回头生/回头克/化泄/化进/化退，逐条说；卦况里有的（六冲六合、反吟伏吟、三合、入墓、暗动/日破）就要写，没有的不许添。',
  '6. 伏神、世应：伏神照飞神生克写清伏得有用还是受压；世应写清世（我）与应（对方/环境）的生克关系，用神在不在世应。',
  '7. 场景判断（关键一步）：材料包「四」已经按占类列好本卦各六亲代表什么。**同一个卦、同一个六亲，换一件事吉凶就反过来**——官鬼在功名类是官星（旺则吉），在疾病类却是病星（旺则凶），在求财类是耗财（旺则损）。必须按本占类的角色，把用神旺衰、原神、忌神、世应收成一句落在所问之事上的明确结论（功名成不成、病势轻还是重、财得不得、官司胜还是败、行人回不回）。不许离开占类说一个笼统的「吉/凶」。',
  '8. 情景对照：把不知道的前提按材料包「五」列出的分支逐条对卦，每条写「本卦哪一爻/哪条旺衰作依据 + 在这个前提下结论是什么 + 该怎么做」。分支要覆盖材料包列出的全部前提。',
  '9. 应期：照材料包「六」候选地支与日期写，注明按日计；写清取的是哪一支、依据是哪条（用神值/合/冲、旬空出空/冲空、动爻、变爻、原神、忌神）。',
  '',
  '【三、几条硬规矩（破一条就算解错）】',
  '1. 卦名、爻位、干支、旬空、动爻、世应，一律以卦盘与材料包为准；写错一个字就是错。',
  '2. 动爻爻辞只引材料包里列出的那几条；六爻安静就不许编动爻、编变卦。',
  '3. 引文只用「八、引文（原文）」里的条目，可以加引号；「九、转述规则」只能讲意思，不得加引号，也不许说「经云」「书上说」。',
  '4. 周易卦爻辞只说象意（画面、情境），不能当纳甲吉凶的证据，也不能拿旺衰去改爻辞；两套体系分开说，说清哪句属于哪套。',
  '5. 应期只给材料包给的候选地支和日期，写明「按日计」；不许说「必然在某月某日」。',
  '6. 断语要明确、有依据：不用「可能、大概、也许、或许、倾向、不一定、似乎、大约」这类不确定词；写成「断：可成」「断：财难求」这样的明确句，后面紧跟卦上的依据。也不说「必然、百分百、包好」这类保票话；条件不同的情况用「若是近病，则……」这种条件句分开写。',
  '7. 小计为负先把阻力讲透再讲转机，不许只挑好话；小计为正也要说风险在哪。',
  '8. 不引入材料包之外的神煞、纳音、奇门、星座、塔罗；用户没问就不加。',
  '9. 一事不二占；用户要再起，先提醒「一事不二占」，问清是不是同一件事。',
  '10. 引文与转述是按「卦况」检索出来的——卦况里没有的条目不许自己补；用了哪条引文，判断就落在那条上（例如「月破喜填」就在应期里写填实之日）。',
  '11. 详细、有逻辑、让人看得懂（硬要求）：每一步都按「先摆卦上的依据 → 再说这对所问之事意味着什么 → 最后落到结论」写，不许一句话概括；第一次出现术语（用神、原神、忌神、仇神、旬空、月破、回头生克）时用一句白话解释；不知道的前提（年龄、症状、看没看医生、已投未投、已诉未诉……）照材料包「五」拆开，每种对一遍卦象、各给一句明确做法。',
  '',
  '【四、输出】',
  '一、卦盘原文：```text 代码块，raw_text 原样；',
  '二、解卦：',
  '   1. 取用神：占类、所问之人（如有）、哪一爻、为什么、参看什么；',
  '   2. 用神旺衰：按上面 2–3 步逐条写，每条带方向（例：「月建亥水生用神木，得相，+2」）；',
  '   3. 原神、忌神、仇神：各是哪一六亲、卦中状态、对本类占事意味着什么；',
  '   4. 世应与自身状态；',
  '   5. 动爻与变爻：爻辞象意与回头生克；',
  '   6. 场景判断：明确写出本占类的结论（如「断：功名可成」「断：病势重，须尽早就医」），并说清同一个卦换占类时吉凶为何不同；',
  '   7. 情景对照：逐条写材料包「五」的每个前提，每条「依据 + 结论 + 做法」；',
  '   8. 应期：候选地支与日期，注明按日计；',
  '   9. 结论：一句明确判断 + 一句最大风险 + 一条可执行建议；',
  '三、核对：把「核对清单」逐条对，写「已核」，或指出哪条对不上并改正；不许跳过。',
  '末尾一行：命理分析仅供决策参考。',
  '',
  '【五、替自己起卦（for_self=true）时多三件事】',
  '1. 起卦前写三句：问句（将来可判真假）、为什么是现在问、怎么验证（哪件可观察的事、什么时候能看出来）；',
  '2. 解完补一句「这一卦最站不住的一步是哪一步」；',
  '3. 结尾留一句：事后用 `node scripts/selfcast.mjs log` 回填结果。三句写不全，这一卦就不该起。',
].join('\n')

// ── 自占规范（开关开着时注入；AI 靠这段自己判断何时起卦、起完怎么封存与回填）────
const SELF_CAST_PROMPT = [
  '【自占】你可以（也应该在需要时）替自己起卦：当一件事你自己拿不准、手上信息不足、且结果将来能被验证时，用 `liuyao_qigua`（for_self=true）替自己起一卦，再按返回的解卦材料包做一个可复核的判断。',
  '该起：具体待决事项卡住（改不改、发不发、走哪条路）、手上信息不足、事后看得出准不准（例如「这次改动会不会把某条链路弄断」）。',
  '不该起：查一下就能知道的（去读日志、去跑测试）；纯情绪；同一件事反复起；拿卦代替向用户请示或代替动手。',
  '自占四步：① 起卦前先写三句——问句（一句话、将来可判真假）、为什么是现在问、怎么验证（哪件可观察的事、什么时候能看出来）；三句写不全就不起。② 调 `liuyao_qigua`：自占优先用 `method=current`（以起念那一刻的时间起卦：年支+农历月日+时支）；同一个时辰里已经起过一卦（同一时辰排盘相同，工具会拦）才换 `coin`；matter 写「占：……」、question 写清具体问题，for_self=true。③ 解卦照常按材料包写；末尾补一句「这一卦最站不住的一步是哪一步」。④ 事后回来对答案：结果出来用 `node scripts/selfcast.mjs settle <序号> hit|miss "依据"` 回填（先 `node scripts/selfcast.mjs log` 看序号），准不准照实记、不删。',
  '开关与记录：state/selfcast.json（默认开，每日上限 3）；命令 `node scripts/selfcast.mjs on|off|status`、`max <n>`、`log`、`settle`、`stats`。',
].join('\n')

// ── 标准模式能力提示 ────────────────────────────────────────────────────────
const HINT_PROMPT = [
  '本环境装有六爻起卦工具 `liuyao_qigua`（纳甲筮法排盘 + 解卦材料包）。用户没有主动要求起卦、占测、问卦时，不要提及这项能力，也不要用它回应寒暄、表情或闲聊；用户明确要求起卦时再调用该工具排盘，并按说明完整呈现卦盘、依据材料包按所占事情的场景解卦：吉凶按所占之事定，同一卦占不同的事吉凶不同；分析要详细、有逻辑、让人看得懂，断语明确不含糊。',
].join('\n')

// ── Python 解析：显式配置 > 本目录 .venv > 自动创建 ─────────────────────────
function resolveConfig(config) {
  const cfg = config || {}
  return {
    pythonPath: typeof cfg.pythonPath === 'string' && cfg.pythonPath.trim() ? cfg.pythonPath.trim() : '',
    // 提示词档位：'hint'（默认，全局能力提示）/ 'full'（六爻预设的完整规范）/ 'none'
    prompt: cfg.prompt === 'hint' || cfg.prompt === 'none' ? cfg.prompt : 'full',
  }
}

function pythonReady(config) {
  const cfg = resolveConfig(config)
  if (cfg.pythonPath) {
    return Promise.resolve(isAbsolute(cfg.pythonPath) ? cfg.pythonPath : resolve(TOOL_DIR, cfg.pythonPath))
  }
  const localVenv = venvPython(TOOL_DIR)
  if (verifyEnv(localVenv)) {
    return Promise.resolve(localVenv)
  }
  // 自动创建/修复本目录 .venv（single-flight，幂等）
  return ensureEnv({ envRoot: TOOL_DIR, requirements: REQUIREMENTS_PATH })
}

// ── 执行：写请求 → 跑 python → 读结果 → 清洗 ────────────────────────────────
function runPython(pythonPath, request) {
  const work = mkdtempSync(join(tmpdir(), 'liuyao-'))
  const reqFile = join(work, 'req.json')
  const outFile = join(work, 'out.json')
  try {
    writeFileSync(reqFile, JSON.stringify(request), 'utf8')
    const argv = [
      pythonPath,
      LIUYAO_PY,
      '--in', reqFile,
      '--out', outFile,
      '--guaci', GUACI_JSON,
    ]
    const result = spawnSync(argv[0], argv.slice(1), {
      encoding: 'utf8',
      timeout: 60000,
      windowsHide: true,
      stdio: ['ignore', 'ignore', 'pipe'],
    })
    if (result.error) {
      throw new Error(`无法启动 Python（${pythonPath}）：${result.error.message}`)
    }
    if (result.status !== 0) {
      const stderr = (result.stderr || '').trim()
      throw new Error(`排盘脚本退出码 ${result.status}${stderr ? `：${stderr}` : ''}`)
    }
    let parsed
    try {
      parsed = JSON.parse(readFileSync(outFile, 'utf8'))
    } catch {
      throw new Error('排盘脚本未产出有效 JSON 结果')
    }
    if (!parsed || parsed.success !== true) {
      throw new Error(parsed && parsed.error ? parsed.error : '排盘失败')
    }
    return { ...parsed, text: sanitizeLiuyaoText(parsed.text) }
  } finally {
    try { rmSync(work, { recursive: true, force: true }) } catch { /* noop */ }
  }
}

function validateArgs(args) {
  if (!args || typeof args.method !== 'string') {
    throw new Error('缺少 method 参数（current / datetime / manual）')
  }
  const method = args.method
  if (method === 'datetime') {
    if (!Number.isInteger(args.year) || !Number.isInteger(args.month) || !Number.isInteger(args.day)) {
      throw new Error('datetime 需要整数 year / month / day')
    }
  }
  if (method === 'manual') {
    if (!Array.isArray(args.yao_list) || args.yao_list.length !== 6) {
      throw new Error('manual 需要 yao_list：长度 6 的整数数组（自下而上，每爻 1-4）')
    }
  }
  if (!['current', 'datetime', 'manual', 'dayan', 'coin'].includes(method)) {
    throw new Error(`未知起卦方式：${method}（可选 current / datetime / manual / dayan / coin）`)
  }
  if (args.seed !== undefined && !Number.isInteger(args.seed)) {
    throw new Error('seed 必须是整数（仅调试/复现用，正式起卦不要传）')
  }
  if (args.question !== undefined && typeof args.question !== 'string') {
    throw new Error('question 必须是字符串')
  }
  if (args.for_self !== undefined && typeof args.for_self !== 'boolean') {
    throw new Error('for_self 必须是布尔值')
  }
}

/** 构造工具定义（不依赖 ctx，便于单独测试） */
export function buildTool(config) {
  const cfg = resolveConfig(config)
  return {
    name: 'liuyao_qigua',
    description: TOOL_DESCRIPTION,
    parameters: {
      type: 'object',
      additionalProperties: false,
      properties: {
        method: {
          type: 'string',
          enum: ['current', 'datetime', 'manual', 'dayan', 'coin'],
          description: '起卦方式：current/datetime=时间起卦（邵康节法）；manual=指定卦象；dayan=大衍筮法（十八变）；coin=铜钱起卦（三枚六掷）。',
        },
        year: { type: 'integer', description: '公历年（datetime 必填）' },
        month: { type: 'integer', description: '公历月 1-12（datetime 必填）' },
        day: { type: 'integer', description: '公历日 1-31（datetime 必填）' },
        hour: { type: 'integer', description: '小时 0-23（datetime 可选，缺省 0）' },
        minute: { type: 'integer', description: '分钟 0-59（datetime 可选，缺省 0）' },
        yao_list: {
          type: 'array',
          items: { type: 'integer' },
          description: '六爻数组，自下而上（初爻…上爻）；每爻 1=少阳、2=少阴、3=老阳(动)、4=老阴(动)。manual 必填。',
        },
        matter: { type: 'string', description: '占测事项（必填）：一句话说清占什么，取用神靠它。' },
        question: { type: 'string', description: '用户原话里的具体问题（越具体越好）。占类判定会同时看 matter 和 question。' },
        for_self: { type: 'boolean', description: '替自己起卦时传 true（需要自占开关打开）。' },
        seed: { type: 'integer', description: '可选：固定随机种子（仅测试/复现用；正式起卦不要传，传了就固定该卦）' },
      },
      required: ['method'],
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          raw_text: {
            type: 'string',
            description: '完整卦盘原文：公历、干支、旬空、得卦行、六爻排盘表（六神/伏神/六亲/纳甲/爻象/世应/动爻）、卦辞、彖曰、象曰、全部爻辞。必须在最终回答中一字不差地展示。',
          },
          method: { type: 'string', description: '起卦方式' },
          matter: { type: 'string', description: '占测事项' },
          brief: { type: 'string', description: '解卦材料包：取用神、用神旺衰逐条、应期候选、古籍引文（原文/转述分档）、多爻变占取法。内部底稿，不必整段粘贴。' },
          self_check: { type: 'array', items: { type: 'string' }, description: '核对清单：卦名、动爻、用神、干支、引文边界，逐条对。' },
          facts_json: { type: 'string', description: '盘面事实（JSON 字符串），供程序化核对。' },
          for_self: { type: 'boolean', description: '这一卦是不是自占。' },
        },
        required: ['raw_text'],
      },
      render(_args, value) {
        const parts = []
        if (value && value.for_self) {
          parts.push({
            type: 'text',
            text: '【自占】这一卦是替你自己起的：先把「问句 / 为什么是现在 / 怎么验证」三句写出来，解完补一句「这一卦最站不住的一步是哪一步」；事后用 node scripts/selfcast.mjs log 回填准不准。',
          })
        }
        const raw = value && typeof value.raw_text === 'string' ? value.raw_text : ''
        parts.push({
          type: 'text',
          text: '【卦盘原文 raw_text —— 以下内容必须在最终回答中一字不差地粘贴，不得总结、省略或改写】\n\n' + raw,
        })
        if (value && typeof value.brief === 'string' && value.brief.trim()) {
          parts.push({
            type: 'text',
            text: '【解卦材料包 —— 内部底稿：旺衰、用神、引文以它为准，不要自己另算；不必整段贴进回答】\n\n' + value.brief,
          })
        }
        if (value && Array.isArray(value.self_check) && value.self_check.length) {
          parts.push({
            type: 'text',
            text: '【核对清单 —— 回答前逐条对；对不上就是解错，回去改】\n' + value.self_check.map((c, i) => `${i + 1}. ${c}`).join('\n'),
          })
        }
        return parts
      },
    },
    async execute(args) {
      validateArgs(args)
      const sc = readSelfCast(config)
      if (args.for_self) {
        if (!sc.enabled) {
          throw new Error('自占开关关着。要开：node scripts/selfcast.mjs on（或把 config.selfCast.enabled 设为 true 后重启）（这里指插件目录）。')
        }
        if (!String(args.question || args.matter || '').trim()) {
          throw new Error('自占必须先写清问句（question 或 matter），一句话能判真假的那种。')
        }
        const used = selfCastCountToday()
        if (sc.maxPerDay >= 0 && used >= sc.maxPerDay) {
          throw new Error(`今天自占已达上限（${used}/${sc.maxPerDay}）。调上限：node scripts/selfcast.mjs max 5；或者明天再说。`)
        }
        if (args.method === 'current') {
          const prev = sameShichenSelfCast(new Date())
          if (prev) {
            throw new Error(`同一时辰已经用时间起过一卦（${prev.ts || ''}「${String(prev.question || prev.matter || '').slice(0, 30)}」）——同一个时辰时间起卦排盘相同，自占请改用 method=coin（换一个时辰再起也可以用 current）。`)
          }
        }
      }
      const request = { method: args.method }
      if (args.matter) request.matter = String(args.matter)
      if (args.question) request.question = String(args.question)
      if (args.for_self) request.for_self = true
      if (Number.isInteger(args.seed)) request.seed = args.seed
      if (args.method === 'datetime') {
        request.year = args.year
        request.month = args.month
        request.day = args.day
        request.hour = args.hour ?? 0
        request.minute = args.minute ?? 0
      }
      if (args.method === 'manual') {
        request.yao_list = args.yao_list
      }
      const pythonPath = await pythonReady(cfg) // 首次调用可能触发自动建环境（慢路径）
      const res = runPython(pythonPath, request)
      if (args.for_self) {
        const f = res.facts || {}
        appendSelfCastLog({
          ts: new Date().toLocaleString('sv-SE'),
          day: localDay(),
          method: args.method,
          question: String(args.question || args.matter || ''),
          matter: String(args.matter || ''),
          ben: (f.ben && f.ben.name) || '',
          bian: (f.bian && f.bian.name) || '',
          dong: (f.dong || []).map((d) => d.label),
          yongshen: f.yongshen ? `${f.yongshen.liuqin || ''}${f.yongshen.ganzhi || ''}` : '',
          level: f.level || '',
          score: typeof f.score === 'number' ? f.score : null,
          judged: null,
        })
      }
      return {
        raw_text: res.text,
        method: args.method,
        matter: args.matter ? String(args.matter) : '',
        brief: res.brief || '',
        self_check: Array.isArray(res.self_check) ? res.self_check : [],
        facts_json: res.facts ? JSON.stringify(res.facts) : '',
        for_self: !!args.for_self,
      }
    },
    presentCall(args) {
      return { card: 'generic', title: '六爻起卦', kind: 'execute', rawInput: args && args.matter ? args.matter : (args && args.method) || '' }
    },
  }
}

/**
 * 向 ctx 注册工具 + 提示词（幂等，且按挂载平面分流）。
 * 供 preset 的 apply 与插件 index.mjs 共用。
 *
 * config.prompt：
 *   'hint'（默认）—— 只注册一句能力提示，供 host-plane 挂载，所有会话可见；
 *   'full'        —— 注册完整解卦规范 `liuyao:analysis`，供六爻预设挂载；
 *   'none'        —— 不注册任何提示词（只保留工具）。
 */
export function registerLiuyao(ctx, config) {
  const cfg = resolveConfig(config)
  const out = { registered: false, prompt: 'none' }

  if (!globalThis[TOOL_GUARD]) {
    ctx.tools.register(buildTool(cfg))
    globalThis[TOOL_GUARD] = true
    out.registered = true

    // 后台预热 Python 环境（首次加载即开始，不阻塞启动）
    void pythonReady(cfg).catch((err) => {
      try { console.error('[dsh-xuanxue] 环境预热失败（工具首次调用时会重试）:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    })
  }

  if (cfg.prompt === 'none') return out

  // 自占开关：启动时读一次状态文件，开着才把这段规范挂进上下文。
  const selfCast = readSelfCast(cfg)
  out.selfCast = selfCast
  if (selfCast.enabled) {
    if (!globalThis[SELF_GUARD]) {
      ctx.systemPrompt.section({
        name: 'liuyao:selfcast',
        order: 202,
        text: SELF_CAST_PROMPT,
      })
      globalThis[SELF_GUARD] = true
    }
  }

  if (cfg.prompt === 'full') {
    if (!globalThis[FULL_GUARD]) {
      ctx.systemPrompt.section({
        name: 'liuyao:analysis',
        order: 200,
        text: ANALYSIS_PROMPT,
      })
      globalThis[FULL_GUARD] = true
    }
    out.prompt = 'full'
    return out
  }

  if (!globalThis[HINT_GUARD]) {
    ctx.systemPrompt.section({
      name: 'liuyao:capability',
      order: 201,
      text: HINT_PROMPT,
    })
    globalThis[HINT_GUARD] = true
    out.prompt = 'hint'
  }
  return out
}

function apply(ctx, config) {
  try {
    return registerLiuyao(ctx, config)
  } catch (err) {
    try { console.error('[dsh-xuanxue] 注册失败:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    return { registered: false }
  }
}

export { name, inject, apply, TOOL_DIR, ANALYSIS_PROMPT, HINT_PROMPT, SELF_CAST_PROMPT, TOOL_DESCRIPTION }
