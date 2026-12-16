// 风水勘验工具（self-contained ESM）。
// 注册全局 `fengshui_kanyu` 工具 + 勘验规范提示词；Python 走本目录 .venv；
// 九宫实测在 xuanxue/fengshui/jiugong.py，知识库在 xuanxue/fengshui/kb/。
import { spawnSync } from 'node:child_process'
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, isAbsolute, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureEnv, venvPython, verifyEnv, REQUIREMENTS_PATH } from './env.mjs'

const name = 'fengshui-tool'
const inject = ['tools', 'systemPrompt']

const TOOL_DIR = dirname(fileURLToPath(import.meta.url))
const FENGSHUI_PY = join(TOOL_DIR, 'fengshui.py')

const FENGSHUI_TOOL_DESCRIPTION = [
  '风水勘验（阳宅）：给户型图/落位图路径，跑九宫实测（覆盖率、缺角、缺口尺寸），',
  '按八宅游年（坐向定宅卦）与奇门八门本宫双体系出判读底稿，附三档可信度与核对清单。',
  '用户要看看户型图风水、缺角、坐向、八宅游年、奇门八门时调用。',
].join('')

const FENGSHUI_ANALYSIS_PROMPT = [
  '你在做一处阳宅的风水勘验。先分级、再并列、后实测——最值钱的是知道哪条有出处、哪条是当代人编的，以及几何算准而不是看准。',
  '',
  '【一、三条铁律（破一条就算错）】',
  '1. 每条判语必须标三档可信度之一：【古籍原文可考】/【术数流派通行说法】/【网络泛说·无出处】。查不到出处的不作判据，只能写「有此一说」。',
  '2. 门派冲突一律并列，不代为取舍（典型：东北艮宫，奇门生门吉 vs 八宅五鬼大凶）。',
  '3. 几何要算不要看：九宫覆盖率、缺口尺寸一律用工具实测数据（jiugong.py），不得目测。',
  '',
  '【二、读的顺序】',
  '1. 先看九宫实测表：哪些宫缺角（缺失 ≥33.3%，当代通行门槛，非古法）、哪些内收；太极点落哪宫。',
  '2. 坐向 → 宅卦 → 八宅游年（四吉四凶）；奇门八门按本宫固定配。',
  '3. 逐宫给判读：本户实体（图上是什么）+ 奇门口径 + 八宅口径 + 古法形法条文（若有），冲突并列。',
  '4. 落回所问：白话结论一句 + 最大风险；需要现场复核的写清。',
  '',
  '【三、硬规矩】',
  '1. 没给坐向就不出宅卦，写「坐向待现场罗盘实测」。',
  '2. 不承诺准确率，不构成对健康、财富、命运的预测。',
  '3. 引用原文只用材料包/知识库（xuanxue/fengshui/kb/）里的；转述不得加引号冒充原文。',
  '4. 末尾列四条待现场复核项：实际坐向、卫生间与卧室门向、灶口朝向、组团大门位置。',
  '',
  '【四、输出】',
  '一、九宫实测表（照 raw_text 抄）；',
  '二、判读：逐宫（分级 + 双体系并列）；',
  '三、结论：白话一句 + 最大风险 + 待现场复核四条；',
  '四、核对：逐条对核对清单。',
  '末尾一行：本报告为传统术数文献的应用，仅供文化参考，不构成决策依据。',
].join('\n')

const FENGSHUI_HINT_PROMPT = [
  '本环境装有风水勘验工具 `fengshui_kanyu`（户型图九宫实测 + 八宅游年/奇门八门双体系 + 三档可信度）。用户没有主动问风水、户型、缺角、坐向时不要提及；用户明确要看户型图风水时再调用。',
].join('\n')

function resolveConfig(config) {
  const cfg = config || {}
  const level = cfg.prompt === 'none' ? 'none' : (cfg.prompt === 'full' ? 'full' : null)
  return {
    pythonPath: typeof cfg.pythonPath === 'string' && cfg.pythonPath.trim() ? cfg.pythonPath.trim() : '',
    prompt: level || (cfg.fengshuiPrompt === 'none' ? 'none' : (cfg.fengshuiPrompt === 'full' ? 'full' : 'hint')),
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
  const work = mkdtempSync(join(tmpdir(), 'fengshui-'))
  const reqFile = join(work, 'req.json')
  const outFile = join(work, 'out.json')
  try {
    writeFileSync(reqFile, JSON.stringify(request), 'utf8')
    const result = spawnSync(pythonPath, [FENGSHUI_PY, '--in', reqFile, '--out', outFile], {
      encoding: 'utf8',
      timeout: 120000,
      windowsHide: true,
      stdio: ['ignore', 'ignore', 'pipe'],
    })
    if (result.error) throw new Error(`无法启动 Python（${pythonPath}）：${result.error.message}`)
    if (result.status !== 0) {
      const stderr = (result.stderr || '').trim()
      throw new Error(`风水脚本退出码 ${result.status}${stderr ? `：${stderr}` : ''}`)
    }
    let parsed
    try {
      parsed = JSON.parse(readFileSync(outFile, 'utf8'))
    } catch {
      throw new Error('风水脚本未产出有效 JSON 结果')
    }
    if (!parsed || parsed.success !== true) {
      throw new Error(parsed && parsed.error ? parsed.error : '勘验失败')
    }
    return parsed
  } finally {
    try { rmSync(work, { recursive: true, force: true }) } catch { /* noop */ }
  }
}

function validateArgs(args) {
  if (!args || typeof args.image !== 'string' || !args.image.trim()) {
    throw new Error('需要 image：户型图 / 落位图的本地路径')
  }
  for (const k of ['mm_width', 'mm_height', 'area_sum']) {
    if (args[k] !== undefined && typeof args[k] !== 'number') throw new Error(`${k} 必须是数字`)
  }
}

export function buildFengshuiTool(config) {
  const cfg = resolveConfig(config)
  return {
    name: 'fengshui_kanyu',
    description: FENGSHUI_TOOL_DESCRIPTION,
    parameters: {
      type: 'object',
      additionalProperties: false,
      properties: {
        image: { type: 'string', description: '户型图 / 落位图的本地图片路径' },
        sitting: { type: 'string', description: '坐向（如「坐北朝南」「坎」「北」）；不知道就别传，报告里写待现场实测' },
        mm_width: { type: 'number', description: '水平尺寸链总长(mm)，用于标定比例尺（可选）' },
        mm_height: { type: 'number', description: '垂直尺寸链总长(mm)，用于校验（可选）' },
        area_sum: { type: 'number', description: '图上各房间标注面积之和(㎡)，用于校验（可选）' },
        matter: { type: 'string', description: '所问之事（一句话，可空）' },
        out_dir: { type: 'string', description: '输出目录（缺省临时目录；overlay 与 ASCII 落在这）' },
      },
      required: ['image'],
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          raw_text: { type: 'string', description: '九宫实测表：逐宫覆盖率/缺失/判定 + 太极点 + 门槛。必须原样展示。' },
          brief: { type: 'string', description: '勘验材料包：九宫实测、八宅游年、奇门八门、可信度三档、所问。内部底稿。' },
          self_check: { type: 'array', items: { type: 'string' }, description: '核对清单：分级、并列、实测、待复核。' },
          facts_json: { type: 'string', description: '勘验事实（JSON 字符串）。' },
          overlay: { type: 'string', description: '九宫叠加标注图路径（可用 read_image 看）。' },
        },
        required: ['raw_text'],
      },
      render(_args, value) {
        const parts = []
        const raw = value && typeof value.raw_text === 'string' ? value.raw_text : ''
        parts.push({ type: 'text', text: '【九宫实测表 raw_text —— 在最终回答里原样展示】\n\n' + raw })
        if (value && typeof value.brief === 'string' && value.brief.trim()) {
          parts.push({ type: 'text', text: '【勘验材料包 —— 内部底稿：判读以它为准，不要自己另算】\n\n' + value.brief })
        }
        if (value && Array.isArray(value.self_check) && value.self_check.length) {
          parts.push({ type: 'text', text: '【核对清单 —— 回答前逐条对】\n' + value.self_check.map((c, i) => `${i + 1}. ${c}`).join('\n') })
        }
        if (value && value.overlay) {
          parts.push({ type: 'text', text: `【九宫叠加图】${value.overlay}（可用 read_image 查看）` })
        }
        return parts
      },
    },
    async execute(args) {
      validateArgs(args)
      const request = { image: args.image }
      for (const k of ['sitting', 'matter', 'out_dir']) {
        if (typeof args[k] === 'string' && args[k].trim()) request[k] = args[k]
      }
      for (const k of ['mm_width', 'mm_height', 'area_sum']) {
        if (typeof args[k] === 'number') request[k] = args[k]
      }
      const pythonPath = await pythonReady(cfg)
      const res = runPython(pythonPath, request)
      return {
        raw_text: res.text || '',
        brief: res.brief || '',
        self_check: Array.isArray(res.self_check) ? res.self_check : [],
        facts_json: res.facts ? JSON.stringify(res.facts) : '',
        overlay: res.overlay || '',
      }
    },
    presentCall(args) {
      return { card: 'generic', title: '风水勘验', kind: 'execute', rawInput: args && args.image ? String(args.image) : '' }
    },
  }
}

const TOOL_GUARD = Symbol.for('dsh.xuanxue.fengshui.tool')
const FULL_GUARD = Symbol.for('dsh.xuanxue.fengshui.prompt.full')
const HINT_GUARD = Symbol.for('dsh.xuanxue.fengshui.prompt.hint')

export function registerFengshui(ctx, config) {
  const cfg = resolveConfig(config)
  const out = { registered: false, prompt: 'none' }
  if (!globalThis[TOOL_GUARD]) {
    ctx.tools.register(buildFengshuiTool(cfg))
    globalThis[TOOL_GUARD] = true
    out.registered = true
    void pythonReady(cfg).catch((err) => {
      try { console.error('[dsh-xuanxue] 风水环境预热失败:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    })
  }
  if (cfg.prompt === 'none') return out
  if (cfg.prompt === 'full') {
    if (!globalThis[FULL_GUARD]) {
      ctx.systemPrompt.section({ name: 'fengshui:analysis', order: 220, text: FENGSHUI_ANALYSIS_PROMPT })
      globalThis[FULL_GUARD] = true
    }
    out.prompt = 'full'
    return out
  }
  if (!globalThis[HINT_GUARD]) {
    ctx.systemPrompt.section({ name: 'fengshui:capability', order: 221, text: FENGSHUI_HINT_PROMPT })
    globalThis[HINT_GUARD] = true
  }
  out.prompt = 'hint'
  return out
}

export { FENGSHUI_ANALYSIS_PROMPT, FENGSHUI_HINT_PROMPT, FENGSHUI_TOOL_DESCRIPTION, TOOL_DIR }
