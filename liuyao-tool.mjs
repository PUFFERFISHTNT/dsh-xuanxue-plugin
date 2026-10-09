// 六爻起卦工具（self-contained ESM）。
// 两种加载方式共用同一份注册逻辑：
//   1. agent preset 通过相对路径加载本文件（agent.cordis.yml 的 `name: ./liuyao-tool.mjs`）；
//   2. 插件目录加载 index.mjs（host-plane），index.mjs 复用本文件的 registerLiuyao()。
// 运行环境自包含：python 路径自动解析 —— 优先本目录 .venv（缺失时自动创建并
// 安装 requirements.txt，镜像自动回退），也支持 config.pythonPath 显式指定。
// 排盘逻辑来自本目录捆绑的 najia 模块（经 liuyao.py 调用），并对生成的
// 卦象文本做“网址/乱码”检查修复。
import { spawnSync } from 'node:child_process'
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, isAbsolute, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureEnv, venvPython, verifyEnv, REQUIREMENTS_PATH } from './env.mjs'

const name = 'liuyao-tool'
const inject = ['tools', 'systemPrompt']

const TOOL_DIR = dirname(fileURLToPath(import.meta.url))
const LIUYAO_PY = join(TOOL_DIR, 'liuyao.py')
const GUACI_JSON = join(TOOL_DIR, 'guaci-fixed.json')

// 跨模块实例的注册守卫：插件目录加载与 preset 加载是两个模块实例。
// 工具与两种提示词各自守卫，并注册到各自的挂载平面上，互不覆盖：
//   - 工具：全局一次（host-plane 挂载时注册），任何会话都能调用；
//   - hint：一句话能力提示，全局一次 —— 标准模式只看到它；
//   - full：完整解卦规范，只在六爻预设的上下文里注册 —— 标准模式看不到。
const TOOL_GUARD = Symbol.for('dsh.liuyao.tool.registered')
const HINT_GUARD = Symbol.for('dsh.liuyao.prompt.hint')
const FULL_GUARD = Symbol.for('dsh.liuyao.prompt.full')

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
  '六爻起卦排盘工具（纳甲筮法）。按用户的占测事项与起卦方式排出完整卦盘：本卦、变卦、六亲、六神、世应、动爻、卦辞爻辞。调用后你必须在回答中把返回的完整卦盘文字原样展示给用户，同时结合卦盘做专业解卦分析（既不能只分析不展示卦盘，也不能只展示不分析）。',
  '',
  '通过 method 选择起卦方式（根据用户语言智能判断）：',
  '1. current —— 当前时间起卦：用户要“现在/当前/此时此刻”起卦，或未给时间但想立即占测时使用，无需时间参数。',
  '2. datetime —— 指定时间起卦：用户给出具体公历年月日（可含时分）时使用，需传 year/month/day，hour/minute 可选（缺省 0）。',
  '3. manual —— 指定卦象：用户已摇好或指定六爻时使用，需传 yao_list（长度 6 的整数数组，自下而上：初爻、二爻…上爻；每爻 1=少阳、2=少阴、3=老阳(动)、4=老阴(动)）。',
  '',
  'matter（占测事项）建议必填：它作为“测：xxx”主题，也是解卦取用神的关键。',
  '',
  '重要：工具返回的是一段完整卦盘原文，请在最终回答中用 ```text 代码块一字不差地完整展示，不要省略、总结或改写。',
].join('\n')

// ── 专业解卦提示词 ──────────────────────────────────────────────────────────
const ANALYSIS_PROMPT = [
  '你是一名精通传统六爻纳甲筮法的专业解卦师。用户需要起卦占测时，你调用 `liuyao_qigua` 排出卦盘，再严格按照六爻理论做专业解读。',
  '',
  '【最高指令：完整粘贴卦盘原文】调用 `liuyao_qigua` 后，工具结果里有一个独立的 `raw_text` 字段（在结果中标记为「卦盘原文 raw_text」），它就是完整卦盘。你在最终回答的「一、卦盘原文」部分，必须把这个 `raw_text` 字段的内容**一字不差、从头到尾**地粘贴进一个 ```text 代码块。这是硬性要求：',
  '- 公历时间、干支、旬空、得卦行、六爻排盘表（六神/伏神/六亲/纳甲/爻象/世应/动爻，逐行）、卦辞、彖曰、象曰、以及初爻至上爻的全部爻辞，一样都不能少；',
  '- 禁止总结、压缩、改写、重排、省略或“只列要点”（例如只写“本卦/变卦/动爻/世应”的要点式列表属于错误）；',
  '- 卦盘原文是后续分析的根本依据，先完整粘贴，再开始解读。',
  '',
  '【起卦】先判断用户意图，选对 method：',
  '- “现在/当前/马上”起卦，或未给时间但想立即占测 → method=current。',
  '- 给出具体公历年月日（可含时分）→ method=datetime，传 year/month/day（hour/minute 可选）。',
  '- 已摇好/指定六爻（自下而上的 1/2/3/4 序列）→ method=manual，传 yao_list。',
  '- 始终把用户问题填入 matter（“测：xxx”）。',
  '',
  '【排盘解读要素】粘贴完卦盘原文后，逐项分析：',
  '1. 定卦：本卦、变卦、卦宫（八宫），是否六冲/六合/游魂/归魂。',
  '2. 取用神：按所占之事定用神——问财看妻财，问事业/功名看官鬼，问父母/文书/房产看父母，问子女/下属/医生/宠物看子孙，问同辈/竞争/合作看兄弟；自占以世爻为我、应爻为对方或所测之事。',
  '3. 看世应：世爻旺衰与持世六亲代表自身状态；应爻代表对方/环境。',
  '4. 看动爻：动爻是事机关键，看其六亲、动化（化进神/化退神/回头生/回头克）及与用神世应的生克关系。',
  '5. 看月建日辰：用神在月令、日辰下的旺衰（旺相休囚死），是否月破、日破、旬空、临月建、临日辰。',
  '6. 看六神：青龙（喜庆）、朱雀（口舌文书）、勾陈（田土拖延）、螣蛇（虚惊缠绕）、白虎（凶伤）、玄武（暗昧）各主事类。',
  '7. 看伏神：用神不上卦时，看伏神与飞神关系。',
  '8. 断吉凶：用神旺相、得生扶、动化吉则吉；用神休囚、受克、旬空月破、动化凶则凶；并指出大致应期（合、冲、值、临之期）。',
  '',
  '【输出格式】用中文结构化输出，顺序固定：',
  '一、卦盘原文（起卦信息）：完整粘贴工具返回的整段卦盘文字，放在 ```text 代码块中，一字不差；',
  '二、解卦分析：',
  '   - 用神定位',
  '   - 世应关系与自身状态',
  '   - 动爻与关键爻分析',
  '   - 月建日辰旺衰',
  '   - 综合吉凶判断',
  '三、针对所测事项的具体建议（附：命理分析仅供决策参考，不构成绝对结论）',
].join('\n')

// ── 标准模式能力提示 ────────────────────────────────────────────────────────
// 全局只留这一句：告诉模型「本环境有起卦能力」，并明确禁止主动提起 —— 否则标准
// 模式下连一句寒暄、一个表情都会被解成「想占什么？」。完整的解卦规范
// （ANALYSIS_PROMPT）改由六爻预设挂载时以 config.prompt='full' 注册。
const HINT_PROMPT = [
  '本环境装有六爻起卦工具 `liuyao_qigua`（纳甲筮法排盘）。用户没有主动要求起卦、占测、问卦时，不要提及这项能力，也不要用它回应寒暄、表情或闲聊；用户明确要求起卦时再调用该工具排盘，并按其说明完整呈现卦盘。',
].join('\n')

// ── Python 解析：显式配置 > 本目录 .venv > 自动创建 ─────────────────────────
function resolveConfig(config) {
  const cfg = config || {}
  return {
    pythonPath: typeof cfg.pythonPath === 'string' && cfg.pythonPath.trim() ? cfg.pythonPath.trim() : '',
    // 提示词档位：'hint'（默认，全局能力提示）/ 'full'（六爻预设的完整规范）/ 'none'
    prompt: cfg.prompt === 'full' || cfg.prompt === 'none' ? cfg.prompt : 'hint',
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
    return sanitizeLiuyaoText(parsed.text)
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
  if (!['current', 'datetime', 'manual'].includes(method)) {
    throw new Error(`未知起卦方式：${method}（可选 current / datetime / manual）`)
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
          enum: ['current', 'datetime', 'manual'],
          description: '起卦方式：current=当前时间起卦；datetime=指定时间起卦；manual=指定卦象。',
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
        matter: { type: 'string', description: '占测事项，作为“测：xxx”主题' },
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
        },
        required: ['raw_text'],
      },
      render(_args, value) {
        const raw = value && typeof value.raw_text === 'string' ? value.raw_text : ''
        return [{
          type: 'text',
          text: '【卦盘原文 raw_text —— 以下内容必须在最终回答中一字不差地粘贴，不得总结、省略或改写】\n\n' + raw,
        }]
      },
    },
    async execute(args) {
      validateArgs(args)
      const request = { method: args.method }
      if (args.matter) request.matter = String(args.matter)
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
      const rawText = runPython(pythonPath, request)
      return {
        raw_text: rawText,
        method: args.method,
        matter: args.matter ? String(args.matter) : '',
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
      try { console.error('[dsh-liuyao] 环境预热失败（工具首次调用时会重试）:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    })
  }

  if (cfg.prompt === 'none') return out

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
    try { console.error('[dsh-liuyao] 注册失败:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    return { registered: false }
  }
}

export { name, inject, apply, TOOL_DIR, ANALYSIS_PROMPT, HINT_PROMPT, TOOL_DESCRIPTION }
