// preset.mjs — 自动部署「六爻起卦助手」agent 预设到 DSH。
//
// 支持两种 DSH 形态：
//   1) 社区桌面端（dataelement DSH Desktop）：部署到 <harness>/.agent-presets/liuyao/
//      （目录式预设，社区壳启动时扫描该目录）。
//   2) 官方桌面端（@deepseek-ai/dsh-desktop 0.1.7+）：官方内核只认「预设行」——
//      把 preset-liuyao 行（@deepseek-ai/dsh-agent-preset）追加到
//      <harness>/profiles/desktop/cordis.patch.yml，重启后出现在预设列表。
//
// 插件目录里的插件（index.mjs）在加载时会调用 deployPresetBestEffort()：
// 社区版把工具代码同步到 .agent-presets/liuyao/（幂等标记 .dsh-deployed.json）；
// 官方版把预设声明写入 profile patch（幂等：patch 已含 preset-liuyao 则跳过）。
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { isWin32 } from './env.mjs'

export const PRESET_ID = 'liuyao'
const MARKER = '.dsh-deployed.json'
const OFFICIAL_PRESET_ROW = 'preset-liuyao'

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
  'liuyao-tool.mjs',
  'liuyao.py',
  'guaci-fixed.json',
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
      if (entry.name.startsWith('.')) continue // 跳过 .venv/.git 等隐藏项
      copyTree(path.join(src, entry.name), path.join(dst, entry.name))
    }
  } else {
    fs.mkdirSync(path.dirname(dst), { recursive: true })
    fs.copyFileSync(src, dst)
  }
}

/**
 * 构建官方 preset 行（追加到 profile cordis.patch.yml 的 YAML 块）。
 * plugins 取 agent-preset/agent.cordis.yml 的完整组合；其中 tool-liuyao 的
 * 相对路径 name 改为包路径（官方 profile 从 node_modules 解析）。
 */
export function buildOfficialPresetBlock(sourceDir) {
  const compPath = path.join(sourceDir, 'agent-preset', 'agent.cordis.yml')
  const metaPath = path.join(sourceDir, 'agent-preset', 'preset.yml')
  let comp = ''
  if (fs.existsSync(compPath)) {
    comp = fs.readFileSync(compPath, 'utf8')
    // 官方 dsh-persona 用 prefix（必填）+ suffix（可选），社区 agent.cordis.yml 用 text
    comp = comp.replace(/(\n\s*-\s*id:\s*persona\b[\s\S]*?\n\s{4})text:\s*>\-/, '$1prefix: >-')
    comp = comp.replace(/^(\s*name:\s*)\.\/liuyao-tool\.mjs\s*$/gm, '$1dsh-liuyao-plugin/liuyao-tool.mjs')
  }
  let name = '六爻起卦助手'
  let desc = '在标准编码 Agent 全部能力之上，增加六爻起卦（纳甲筮法）排盘工具与专业解卦提示词，支持当前时间 / 指定时间 / 指定卦象三种起卦方式。'
  if (fs.existsSync(metaPath)) {
    const meta = fs.readFileSync(metaPath, 'utf8')
    const mName = meta.match(/^name:\s*(.+?)\s*$/m)
    const mDesc = meta.match(/^description:\s*(.+?)\s*$/m)
    if (mName) name = mName[1]
    if (mDesc) desc = mDesc[1]
  }
  const block = [
    '',
    '# 六爻起卦助手（dsh-liuyao-plugin）— 自动注册的 agent 预设行',
    '- insert:',
    `    - id: ${OFFICIAL_PRESET_ROW}`,
    '      name: "@deepseek-ai/dsh-agent-preset"',
    '      config:',
    `        id: ${PRESET_ID}`,
    `        name: ${name}`,
    `        description: ${desc}`,
    '        order: 5',
    '        plugins:',
  ]
  for (const line of comp.split('\n')) {
    block.push(line.trim() === '' ? '' : '          ' + line)
  }
  return block.join('\n') + '\n'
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
  const block = buildOfficialPresetBlock(sourceDir)
  fs.appendFileSync(patchPath, block, 'utf8')
  log(`官方预设行已注册: ${patchPath}（重启官方桌面端后在「模式/预设」中可见）`)
  return { deployed: true, presetDir: patchPath, reason: 'official-preset-registered' }
}

/** 社区模式部署：同步到 .agent-presets/liuyao/（幂等标记） */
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
  try { console.error(`[dsh-liuyao] ${msg}`) } catch { /* noop */ }
}

/** 供插件 apply 调用的容错版本：任何失败只记日志，不影响插件启动 */
export async function deployPresetBestEffort(opts) {
  try {
    return await deployPreset(opts)
  } catch (err) {
    try { console.error('[dsh-liuyao] agent preset 自动部署失败（可稍后运行 node setup.mjs 手动部署）:', err && err.message ? err.message : String(err)) } catch { /* noop */ }
    return { deployed: false, presetDir: '', reason: 'error' }
  }
}
