// preset.mjs — 自动部署「六爻起卦助手」agent 预设到 DSH harness 的 .agent-presets/。
//
// 插件目录里的插件（index.mjs）在加载时会调用 deployPresetBestEffort()，
// 把仓库内置的 agent-preset/（preset.yml + agent.cordis.yml）连同工具代码
// （liuyao-tool.mjs / liuyao.py / guaci-fixed.json / najia/ / requirements.txt）
// 同步到 <harness>/.agent-presets/liuyao/，并保留该目录已有的 .venv。
// 幂等：写入 .dsh-deployed.json 标记，版本未变时跳过，避免每次启动都覆盖。
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { isWin32 } from './env.mjs'

export const PRESET_ID = 'liuyao'
const MARKER = '.dsh-deployed.json'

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

// 需要同步到预设目录的文件/目录（相对 sourceDir）；.venv 等隐藏项自动跳过。
// agent-preset/ 里的 preset.yml / agent.cordis.yml 由 deployPreset 单独拷到预设根。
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
 * 部署 agent 预设。sourceDir 为插件/仓库根目录。
 * @param {{sourceDir: string, harness?: string, force?: boolean, log?: Function}} opts
 * @returns {{deployed: boolean, presetDir: string, reason: string}}
 */
export function deployPreset({ sourceDir, harness, force = false, log = defaultLog }) {
  const home = harness || resolveHarnessHome()
  const presetDir = path.join(home, '.agent-presets', PRESET_ID)
  const version = pluginVersion(sourceDir)

  // 幂等：版本一致且已标记 → 跳过
  if (!force) {
    try {
      const marker = JSON.parse(fs.readFileSync(path.join(presetDir, MARKER), 'utf8'))
      if (marker.version === version) {
        return { deployed: false, presetDir, reason: `already-deployed@${version}` }
      }
    } catch { /* 无标记则正常部署 */ }
  }

  // agent-preset/ 里的 preset.yml、agent.cordis.yml 落到预设根
  fs.mkdirSync(presetDir, { recursive: true })
  for (const f of ['preset.yml', 'agent.cordis.yml']) {
    const src = path.join(sourceDir, 'agent-preset', f)
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(presetDir, f))
  }
  // 工具代码同步过去（含 najia/）
  copyInto(sourceDir, presetDir, SYNC_ITEMS)

  // 标记
  try {
    fs.writeFileSync(path.join(presetDir, MARKER), JSON.stringify({
      version,
      deployedAt: new Date().toISOString(),
    }, null, 2), 'utf8')
  } catch { /* noop */ }

  log(`agent 预设已部署: ${presetDir} (v${version})`)
  return { deployed: true, presetDir, reason: 'deployed' }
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
