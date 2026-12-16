// preset.mjs — 自动部署「玄学综合助手」agent 预设到 DSH。
//
// 支持两种 DSH 形态：
//   1) 社区桌面端（dataelement DSH Desktop）：部署到 <harness>/.agent-presets/xuanxue/
//      （目录式预设，社区壳启动时扫描该目录）。
//   2) 官方桌面端（@deepseek-ai/dsh-desktop 0.1.7+）：官方内核只认「预设行」——
//      把 preset-xuanxue 行（@deepseek-ai/dsh-agent-preset）追加到
//      <harness>/profiles/desktop/cordis.patch.yml，重启后出现在预设列表。
//
// 插件目录里的插件（index.mjs）在加载时会调用 deployPresetBestEffort()：
// 社区版把工具代码同步到 .agent-presets/xuanxue/（幂等标记 .dsh-deployed.json）；
// 官方版把预设声明写入 profile patch（幂等：patch 已含 preset-xuanxue 则跳过）。
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { isWin32 } from './env.mjs'

export const PRESET_ID = 'xuanxue'
const MARKER = '.dsh-deployed.json'
export const OFFICIAL_PRESET_ROW = 'preset-xuanxue'

/** 解析 DSH harness 主目录（与 dsh 约定的 DSH_HOME 优先级一致） */
export function resolveHarnessHome() {
  if (process.env.DSH_HOME && process.env.DSH_HOME.trim()) return process.env.DSH_HOME.trim()
  if (isWin32 && process.env.USERPROFILE) {
    return path.join(process.env.USERPROFILE, 'AppData', 'Roaming', 'dsh-desktop', 'harness')
  }
  return path.join(os.homedir(), '.dsh')
}

/** 读取插件包版本（package.json），读不到返回 'dev' */
export function pluginVersion(sourceDir) {
  try {
    const raw = JSON.parse(fs.readFileSync(path.join(sourceDir, 'package.json'), 'utf8'))
    return typeof raw.version === 'string' ? raw.version : 'dev'
  } catch {
    return 'dev'
  }
}

/**
 * 判断当前 DSH 形态。
 * 官方桌面端：$DSH_HOME/profiles/desktop/cordis.patch.yml 存在（Electron 独占的 desktop profile）。
 * 社区桌面端：其余情况按目录式预设处理。
 */
export function detectMode(home) {
  if (fs.existsSync(path.join(home, 'profiles', 'desktop', 'cordis.patch.yml'))) return 'official'
  if (fs.existsSync(path.join(home, 'profiles', 'desktop'))) return 'official'
  return 'community'
}

// 需要同步到预设目录的文件/目录（相对 sourceDir）；.venv 等隐藏项自动跳过。
const SYNC_ITEMS = [
  'env.mjs',
  'liuyao-tool.mjs',
  'liuyao.py',
  'bazi-tool.mjs',
  'bazi.py',
  'fengshui-tool.mjs',
  'fengshui.py',
  'xuanxue',
  'guaci-fixed.json',
  'citations.json',
  'lore',
  'scripts',
  'requirements.txt',
  'najia',
]

function copyInto(sourceDir, presetDir, items) {
  fs.mkdirSync(presetDir, { recursive: true })
  for (const item of items) {
    const src = path.join(sourceDir, item)
    if (!fs.existsSync(src)) continue
    const dst = path.join(presetDir, item)
    copyTree(src, dst)
  }
}

function copyTree(src, dst) {
  const st = fs.statSync(src)
  if (st.isDirectory()) {
    fs.mkdirSync(dst, { recursive: true })
    for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
      if (entry.name.startsWith('.') || entry.name === '__pycache__' || entry.name.endsWith('.pyc')) continue // 跳过 .venv/.git/缓存
      copyTree(path.join(src, entry.name), path.join(dst, entry.name))
    }
  } else {
    fs.mkdirSync(path.dirname(dst), { recursive: true })
    fs.copyFileSync(src, dst)
  }
}

/**
 * 构建官方 preset 行（追加到 profile cordis.patch.yml 的 YAML 块）。
 * plugins 取 agent-preset/agent.cordis.yml 的完整组合；其中三套工具行
 * （tool-liuyao / tool-bazi / tool-fengshui）的 name 改为包路径（官方 profile 从 node_modules 解析）。
 */
export function buildOfficialPresetBlock(sourceDir) {
  const tplPath = path.join(sourceDir, 'agent-preset', 'standard-official.patch.yml')
  const compPath = path.join(sourceDir, 'agent-preset', 'agent.cordis.yml')
  const metaPath = path.join(sourceDir, 'agent-preset', 'preset.yml')
  // 官方预设以「官方 standard 模板」为底（0.1.7 结构：workflow-ptc / command-goal / present / tool-plugin-manager …），
  // 只叠加玄学三套工具：persona prefix 换成玄学提示词、插入三行工具。
  let tpl = fs.readFileSync(tplPath, 'utf8').replace(/\r\n/g, '\n')
  // 从社区 agent.cordis.yml 提取六爻 persona 提示词（text 折叠块 → 官方 prefix 单行）
  let personaText = ''
  if (fs.existsSync(compPath)) {
    const comp = fs.readFileSync(compPath, 'utf8').replace(/\r\n/g, '\n')
    const m = comp.match(/id: persona[\s\S]*?text: >-\n((?:\s+.+\n?)*)/)
    if (m) personaText = m[1].split('\n').map(l => l.replace(/^ {6}/, '')).join('\n').trim()
    // SINGLE-LINE-PREFIX-FIX: 上述正则贪婪，会把 persona 折叠块之后的所有 YAML 行
    // （agent-instructions / tool-* 行及其注释）一并吞下 —— 在第一个「列 0 的列表项
    // 或顶层键」处截断，只留真正的 persona 正文。
    {
      const lines = personaText.split('\n')
      const cut = lines.findIndex(l => /^- /.test(l) || /^[A-Za-z_][\w]*:/.test(l))
      if (cut > 0) personaText = lines.slice(0, cut).join('\n').trim()
    }
  }
  let name = '玄学综合助手'
  let desc = '在标准编码 Agent 全部能力之上，增加六爻起卦（纳甲筮法）、八字排盘、阳宅风水勘验三套本地工具与专业解卦/解盘/勘验提示词。'
  if (fs.existsSync(metaPath)) {
    const meta = fs.readFileSync(metaPath, 'utf8').replace(/\r\n/g, '\n')
    const mName = meta.match(/^name:\s*(.+?)\s*$/m)
    const mDesc = meta.match(/^description:\s*(.+?)\s*$/m)
    if (mName) name = mName[1]
    if (mDesc) desc = mDesc[1]
  }
  // 重命名 preset 行 + 元数据
  tpl = tpl
    .replace('- id: preset-standard', `- id: ${OFFICIAL_PRESET_ROW}`)
    .replace(/\n        id: standard/, `\n        id: ${PRESET_ID}`)
    .replace(/\n        order: 1/, '\n        order: 5')
    .replace('      config:\n', `      config:\n        name: ${name}\n        description: ${desc}\n`)
  // persona：prefix 换六爻提示词（单行），suffix 保留 cwd 提示
  // SINGLE-LINE-PREFIX-FIX: prefix 必须单行。写成跨行折叠块（`prefix: >-`）时，正文行
  // 缩进 16 空格，与紧随其后的插件行（`- id: agent-instructions`，10 空格）只差一级，
  // YAML 解析器会把结构行当标量内容吸进去，或直接报 bad indentation of a mapping entry，
  // 整段预设声明残缺。完整解卦规范改由 tool-liuyao 行 config.prompt='full' 注册。
  const OLD_PREFIX = "              prefix: You are a coding agent powered by the {{model}} model."
  const prefixText = (personaText || '你同时是「玄学综合助手」：用户要求起卦占测、排八字或看户型风水时，先调用对应工具（liuyao_qigua / bazi_chart / fengshui_kanyu）排出盘面或实测表，再严格按对应规范解读。')
    .split('\n')
    .map(l => l.trim())
    .filter(l => l && !l.startsWith('#'))
    .join(' ')
  tpl = tpl.replace(OLD_PREFIX, '              prefix: ' + prefixText)
  // 插入三套工具行（包路径；已有则跳过）
  const AGENT_INST = "          - id: agent-instructions\n            name: '@deepseek-ai/dsh-agent-instructions'\n            config:\n              maxBytes: 65536"
  const PACKAGE_NAME = 'dsh-xuanxue-plugin'
  const TOOL_ROWS = [
    ['tool-liuyao', 'liuyao-tool.mjs'],
    ['tool-bazi', 'bazi-tool.mjs'],
    ['tool-fengshui', 'fengshui-tool.mjs'],
  ]
  const TOOL = TOOL_ROWS
    .filter(([id]) => !tpl.includes(`id: ${id}`))
    .map(([id, file]) => `\n          - id: ${id}\n            name: '${PACKAGE_NAME}/${file}'\n            config:\n              prompt: full`)
    .join('')
  if (TOOL) tpl = tpl.replace(AGENT_INST, AGENT_INST + TOOL)
  // 注释头
  tpl = tpl.replace(/^# Agent preset standard:[\s\S]*?\n- insert:/, `# 玄学综合助手（dsh-xuanxue-plugin）— 基于官方 standard 模板 + 六爻/八字/风水 tools/persona\n- insert:`)
  return tpl
}

/** 官方模式部署：把 preset 行追加到 $DSH_HOME/profiles/desktop/cordis.patch.yml（幂等） */
export function deployOfficialPreset({ sourceDir, harness, log = defaultLog }) {
  const home = harness || resolveHarnessHome()
  const patchPath = path.join(home, 'profiles', 'desktop', 'cordis.patch.yml')
  if (!fs.existsSync(patchPath)) {
    throw new Error(`官方桌面 profile patch 不存在: ${patchPath}`)
  }
  const txt = fs.readFileSync(patchPath, 'utf8')
  if (txt.includes(`- id: ${OFFICIAL_PRESET_ROW}`)) {
    return { deployed: false, presetDir: patchPath, reason: 'already-in-patch' }
  }
  let block = buildOfficialPresetBlock(sourceDir)
  if (txt.includes('\r\n')) block = block.replace(/\n/g, '\r\n')
  fs.appendFileSync(patchPath, block, 'utf8')
  log(`官方预设行已注册: ${patchPath}（重启官方桌面端后在「模式/预设」中可见）`)
  return { deployed: true, presetDir: patchPath, reason: 'official-preset-registered' }
}

/** 社区模式部署：同步到 .agent-presets/xuanxue/（幂等标记） */
export function deployCommunityPreset({ sourceDir, harness, force = false, log = defaultLog }) {
  const home = harness || resolveHarnessHome()
  const presetDir = path.join(home, '.agent-presets', PRESET_ID)
  const version = pluginVersion(sourceDir)
  if (!force) {
    try {
      const marker = JSON.parse(fs.readFileSync(path.join(presetDir, MARKER), 'utf8'))
      if (marker.version === version) {
        return { deployed: false, presetDir, reason: `already-deployed@${version}` }
      }
    } catch { /* 无标记则正常部署 */ }
  }
  fs.mkdirSync(presetDir, { recursive: true })
  for (const f of ['preset.yml', 'agent.cordis.yml']) {
    const src = path.join(sourceDir, 'agent-preset', f)
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(presetDir, f))
  }
  copyInto(sourceDir, presetDir, SYNC_ITEMS)
  try {
    fs.writeFileSync(path.join(presetDir, MARKER), JSON.stringify({
      version,
      deployedAt: new Date().toISOString(),
    }, null, 2), 'utf8')
  } catch { /* noop */ }
  log(`agent 预设已部署: ${presetDir} (v${version})`)
  return { deployed: true, presetDir, reason: 'deployed' }
}

/**
 * 部署 agent 预设（自动识别官方/社区形态）。
 * @param {{sourceDir: string, harness?: string, force?: boolean, log?: Function}} opts
 * @returns {{deployed: boolean, presetDir: string, reason: string, mode?: string}}
 */
export function deployPreset(opts) {
  const home = opts.harness || resolveHarnessHome()
  const mode = detectMode(home)
  if (mode === 'official') {
    const r = deployOfficialPreset({ sourceDir: opts.sourceDir, harness: home, log: opts.log || defaultLog })
    return { ...r, mode: 'official' }
  }
  const r = deployCommunityPreset({ sourceDir: opts.sourceDir, harness: home, force: opts.force, log: opts.log || defaultLog })
  return { ...r, mode: 'community' }
}

function defaultLog(msg) {
  try { console.error(`[dsh-xuanxue] ${msg}`) } catch { /* noop */ }
}

/** 供插件 apply 调用的容错版本：任何失败只记日志，不影响插件启动 */
export async function deployPresetBestEffort(opts) {
  try {
    return await deployPreset(opts)
  } catch (err) {
    try { console.error('[dsh-xuanxue] agent preset 自动部署失败（可稍后运行 node setup.mjs 手动部署）:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    return { deployed: false, presetDir: '', reason: 'error' }
  }
}
