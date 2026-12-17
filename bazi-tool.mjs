// 八字排盘工具（self-contained ESM）。
// 与 liuyao-tool.mjs 同一套路子：注册全局 `bazi_chart` 工具 + 解盘规范提示词；
// Python 走本目录 .venv（缺了自动建）；排盘在 xuanxue/bazi，对拍脚本在 tools/diff_bazi.py。
import { spawnSync } from 'node:child_process'
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, isAbsolute, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureEnv, venvPython, verifyEnv, REQUIREMENTS_PATH } from './env.mjs'

const name = 'bazi-tool'
const inject = ['tools', 'systemPrompt']

const TOOL_DIR = dirname(fileURLToPath(import.meta.url))
const BAZI_PY = join(TOOL_DIR, 'bazi.py')

const BAZI_TOOL_DESCRIPTION = [
  '八字排盘 + 解盘材料包（四柱十神、藏干、纳音、旬空、五行分、旺衰、格局、喜用神、调候、十神/格局释义、刑冲合会、神煞、大运）。',
  '用户要排八字 / 看命盘 / 问运势时调用：给出公历或农历出生年月日时与性别，返回命盘原文 raw_text 与解盘材料包 brief。',
].join('')

const BAZI_ANALYSIS_PROMPT = [
  '你在解一张八字命盘。目标只有一个：断得对。排盘和材料包是算死的，你的活是把它们读成一句落得回所问的话，不是把材料包复述一遍。',
  '',
  '【一、先把命盘原文摆出来】调用 `bazi_chart` 后，把工具结果里的 `raw_text` 一字不差贴进 ```text 代码块：公历、农历、节气、命宫胎元、四柱表（天干/地支/藏干/纳音/十二长生）、五行力量、旺衰、格局、刑冲合会、神煞、大运，一样不少。不许总结、不许删行、不许改字。',
  '',
  '【二、读盘的顺序（照这个走，不许跳）】',
  '1. 定日主：日干是什么、什么五行、阴阳；生在什么月令（月支）。',
  '2. 量旺衰：得令（月支）、得地（四支之根）、得势（天干比劫印枭），再用材料包给的扶抑比例。旺衰结论只认材料包那一个。',
  '3. 定格局：月令本气十神 → 格局；透干把格局坐实；材料包「格局」里的释义与宜忌是古法通义，只作参看，喜忌仍落回本盘。',
  '4. 取用神：按材料包「喜用神（扶抑）」给的方向，说清为什么喜、为什么忌；扶抑与格局打架时把取舍说明白。再看材料包「调候（《穷通宝鉴》）」——按日主 + 月令给的 1/2/3 位调候用神，是寒暖燥湿的另一套口径：两套并列写，不得混成一条，也不得拿调候替换扶抑结论。',
  '5. 看十神与刑冲合会：哪几个十神透干、成什么势（材料包「十神释义」只作通象）；刑冲合会动了哪两柱。',
  '6. 看大运：顺行/逆行、几岁起运、当前大运与流年——这步运帮用神还是坏用神；大运十神照材料包「大运（十神）」抄。',
  '7. 落回所问：先把所问之事落到「星」和「宫」——',
  '   · 六亲照材料包「六亲取用」（宫位 + 十神，两条一起看）；婚姻看日支（夫妻宫）与男财女官；事业看官杀、食伤与格局成败；财看财星；学业看印星与食伤；健康看五行脏腑与刑冲。',
  '   · 应期（何年、何时）：在材料包「流年表」里把选项给出的年份逐年对——流年干支有没有冲、合、刑、害所问的星/宫，有没有透出该星、填实空亡，有没有与大运成合冲；选「最直接动到该星该宫」的那一年，不选只有泛泛喜忌的一年。这是查表，不凭心算。',
  '   · 格局成败：照材料包引的《子平真诠》成 / 败 / 救应三条，逐条核本盘（成在哪、败在哪、有没有救应）。',
  '   · 类象（职业、学历、健康）照十神释义的「取象」与五行脏腑；写「取象」，不写「必然」。',
  '8. 一句判断 + 一句最大风险。',
  '',
  '【三、硬规矩（破一条就算解错）】',
  '1. 四柱、十神、藏干、纳音、旬空、大运干支、起运，一律照命盘与材料包，写错一个字就是错。',
  '2. 旺衰、喜用神以材料包为准，不得自己另算百分比或另立旺衰。',
  '3. 不引入材料包之外的神煞、星座、塔罗、血型、MBTI。',
  '4. 不承诺准确率，不用「必然」「一定」「包准」；说「倾向」「大概」并给依据。',
  '5. 大运只引用材料包列出的十二步；当前大运按材料包「当前」写。',
  '6. 一事一断；同一张盘反复问同一件事，先提醒再答。',
  '7. 调候与扶抑分两套说：引用《穷通宝鉴》的调候用神必须写明「调候」，不得把它说成材料包的「喜用神」；反过来也不行。',
  '8. 十神释义、格局宜忌是古法通说，可以引来说象；写喜忌落回材料包的旺衰与喜用神，不许拿通说覆盖材料包结论。',
  '9. 应期题先查材料包「流年表」的干支、十神、刑冲合会，不凭心算；一年里有多处动象时，只取最直接的一处。',
  '10. 六亲按「六亲取用」的宫位与十神两条一起看；格局成败照《子平真诠》条文逐条核，不凭印象。',
  '',
  '【四、输出】',
  '一、命盘原文：```text 代码块，raw_text 原样；',
  '二、解盘：',
  '   1. 日主与月令；',
  '   2. 旺衰（逐条：得令/得地/得势 + 比例）；',
  '   3. 格局与透干（附格局释义）；',
  '   4. 喜用神：喜什么、忌什么、为什么；调候另起一句并列说；',
  '   5. 十神与刑冲合会；',
  '   6. 大运与当前流年；',
  '   7. 结论：一句判断 + 一句最大风险；',
  '三、核对：把「核对清单」逐条对，写「已核」，或指出哪条对不上并改正；不许跳过。',
  '末尾一行：命理分析仅供决策参考。',
].join('\n')

const BAZI_HINT_PROMPT = [
  '本环境装有八字排盘工具 `bazi_chart`（四柱十神、藏干、纳音、旬空、五行分、旺衰、格局、喜用神、刑冲合会、神煞、大运 + 解盘材料包）。用户没有主动要求看八字、排命盘时，不要提及这项能力；用户明确要求时再调用，并完整呈现命盘、依据材料包解盘。',
].join('\n')

function resolveConfig(config) {
  const cfg = config || {}
  const level = cfg.prompt === 'none' ? 'none' : (cfg.prompt === 'full' ? 'full' : null)
  return {
    pythonPath: typeof cfg.pythonPath === 'string' && cfg.pythonPath.trim() ? cfg.pythonPath.trim() : '',
    prompt: level || (cfg.baziPrompt === 'none' ? 'none' : (cfg.baziPrompt === 'full' ? 'full' : 'hint')),
  }
}

function pythonReady(config) {
  const cfg = resolveConfig(config)
  if (cfg.pythonPath) {
    return Promise.resolve(isAbsolute(cfg.pythonPath) ? cfg.pythonPath : resolve(TOOL_DIR, cfg.pythonPath))
  }
  const localVenv = venvPython(TOOL_DIR)
  if (verifyEnv(localVenv)) return Promise.resolve(localVenv)
  return ensureEnv({ envRoot: TOOL_DIR, requirements: REQUIREMENTS_PATH })
}

function runPython(pythonPath, request) {
  const work = mkdtempSync(join(tmpdir(), 'bazi-'))
  const reqFile = join(work, 'req.json')
  const outFile = join(work, 'out.json')
  try {
    writeFileSync(reqFile, JSON.stringify(request), 'utf8')
    const result = spawnSync(pythonPath, [BAZI_PY, '--in', reqFile, '--out', outFile], {
      encoding: 'utf8',
      timeout: 60000,
      windowsHide: true,
      stdio: ['ignore', 'ignore', 'pipe'],
    })
    if (result.error) throw new Error(`无法启动 Python（${pythonPath}）：${result.error.message}`)
    if (result.status !== 0) {
      const stderr = (result.stderr || '').trim()
      throw new Error(`八字脚本退出码 ${result.status}${stderr ? `：${stderr}` : ''}`)
    }
    let parsed
    try {
      parsed = JSON.parse(readFileSync(outFile, 'utf8'))
    } catch {
      throw new Error('八字脚本未产出有效 JSON 结果')
    }
    if (!parsed || parsed.success !== true) {
      throw new Error(parsed && parsed.error ? parsed.error : '排盘失败')
    }
    return parsed
  } finally {
    try { rmSync(work, { recursive: true, force: true }) } catch { /* noop */ }
  }
}

function validateArgs(args) {
  if (!args || !Number.isInteger(args.year) || !Number.isInteger(args.month) || !Number.isInteger(args.day)) {
    throw new Error('需要整数 year / month / day（出生日期）')
  }
  if (args.hour !== undefined && (!Number.isInteger(args.hour) || args.hour < 0 || args.hour > 23)) {
    throw new Error('hour 必须是 0-23 的整数')
  }
  if (args.minute !== undefined && (!Number.isInteger(args.minute) || args.minute < 0 || args.minute > 59)) {
    throw new Error('minute 必须是 0-59 的整数')
  }
  if (args.gender !== undefined && !['male', 'female', '男', '女'].includes(args.gender)) {
    throw new Error("gender 只能是 'male' / 'female'")
  }
  if (args.calendar !== undefined && !['solar', 'lunar'].includes(args.calendar)) {
    throw new Error("calendar 只能是 'solar' / 'lunar'")
  }
}

export function buildBaziTool(config) {
  const cfg = resolveConfig(config)
  return {
    name: 'bazi_chart',
    description: BAZI_TOOL_DESCRIPTION,
    parameters: {
      type: 'object',
      additionalProperties: false,
      properties: {
        year: { type: 'integer', description: '出生年（公历或农历，看 calendar）' },
        month: { type: 'integer', description: '出生月 1-12' },
        day: { type: 'integer', description: '出生日 1-31' },
        hour: { type: 'integer', description: '出生小时 0-23（缺省 0）' },
        minute: { type: 'integer', description: '出生分钟 0-59（缺省 0）' },
        gender: { type: 'string', enum: ['male', 'female'], description: '性别（大运顺逆靠它）' },
        calendar: { type: 'string', enum: ['solar', 'lunar'], description: '历法：solar 公历（默认）/ lunar 农历' },
        leap: { type: 'boolean', description: '农历闰月时传 true（calendar=lunar 才用）' },
        matter: { type: 'string', description: '所问之事（一句话，可空）' },
        question: { type: 'string', description: '用户原话里的具体问题（可空）' },
        ref_year: { type: 'integer', description: '按哪一年看当前大运/流年（缺省今年）' },
      },
      required: ['year', 'month', 'day', 'gender'],
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          raw_text: { type: 'string', description: '命盘原文（四柱表、五行力量、旺衰、格局、刑冲合会、神煞、大运）。必须在最终回答中一字不差展示。' },
          brief: { type: 'string', description: '解盘材料包：旺衰依据、格局、喜用神、十神分量、当前大运流年。内部底稿，不必整段粘贴。' },
          self_check: { type: 'array', items: { type: 'string' }, description: '核对清单：四柱、十神、旺衰、喜用神、大运，逐条对。' },
          facts_json: { type: 'string', description: '命盘事实（JSON 字符串），供程序化核对。' },
        },
        required: ['raw_text'],
      },
      render(_args, value) {
        const parts = []
        const raw = value && typeof value.raw_text === 'string' ? value.raw_text : ''
        parts.push({
          type: 'text',
          text: '【命盘原文 raw_text —— 以下内容必须在最终回答中一字不差地粘贴，不得总结、省略或改写】\n\n' + raw,
        })
        if (value && typeof value.brief === 'string' && value.brief.trim()) {
          parts.push({
            type: 'text',
            text: '【解盘材料包 —— 内部底稿：旺衰、格局、喜用神、大运以它为准，不要自己另算；不必整段贴进回答】\n\n' + value.brief,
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
      const request = {
        year: args.year, month: args.month, day: args.day,
        hour: args.hour ?? 0, minute: args.minute ?? 0,
        gender: args.gender || 'male',
        calendar: args.calendar || 'solar',
        leap: !!args.leap,
      }
      if (args.matter) request.matter = String(args.matter)
      if (args.question) request.question = String(args.question)
      if (Number.isInteger(args.ref_year)) request.ref_year = args.ref_year
      const pythonPath = await pythonReady(cfg)
      const res = runPython(pythonPath, request)
      return {
        raw_text: res.text || '',
        brief: res.brief || '',
        self_check: Array.isArray(res.self_check) ? res.self_check : [],
        facts_json: res.facts ? JSON.stringify(res.facts) : '',
      }
    },
    presentCall(args) {
      return { card: 'generic', title: '八字排盘', kind: 'execute', rawInput: args ? `${args.year}-${args.month}-${args.day}` : '' }
    },
  }
}

const TOOL_GUARD = Symbol.for('dsh.xuanxue.bazi.tool')
const FULL_GUARD = Symbol.for('dsh.xuanxue.bazi.prompt.full')
const HINT_GUARD = Symbol.for('dsh.xuanxue.bazi.prompt.hint')

export function registerBazi(ctx, config) {
  const cfg = resolveConfig(config)
  const out = { registered: false, prompt: 'none' }
  if (!globalThis[TOOL_GUARD]) {
    ctx.tools.register(buildBaziTool(cfg))
    globalThis[TOOL_GUARD] = true
    out.registered = true
    void pythonReady(cfg).catch((err) => {
      try { console.error('[dsh-xuanxue] 八字环境预热失败:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    })
  }
  if (cfg.prompt === 'none') return out
  if (cfg.prompt === 'full') {
    if (!globalThis[FULL_GUARD]) {
      ctx.systemPrompt.section({ name: 'bazi:analysis', order: 210, text: BAZI_ANALYSIS_PROMPT })
      globalThis[FULL_GUARD] = true
    }
    out.prompt = 'full'
    return out
  }
  if (!globalThis[HINT_GUARD]) {
    ctx.systemPrompt.section({ name: 'bazi:capability', order: 211, text: BAZI_HINT_PROMPT })
    globalThis[HINT_GUARD] = true
  }
  out.prompt = 'hint'
  return out
}

export { BAZI_ANALYSIS_PROMPT, BAZI_HINT_PROMPT, BAZI_TOOL_DESCRIPTION, TOOL_DIR }
