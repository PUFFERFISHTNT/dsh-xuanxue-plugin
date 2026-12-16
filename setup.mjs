#!/usr/bin/env node
// setup.mjs —— dsh-xuanxue-plugin 一键自举：环境 + 插件目录安装 + agent 预设部署。
//
// AI 读取本仓库后，一条命令即可把插件配置到 DSH 插件目录（而非工作区）：
//   node setup.mjs
//
// 它依次完成：
//   1. 把插件源码复制到 <harness>/plugins/dsh-xuanxue-plugin（标准插件目录，
//      跳过 .git/.venv/node_modules；已存在的 .venv 保留）；
//   2. 在插件目录内自动创建 .venv 并安装依赖（官方 PyPI → 清华 → 阿里云 回退）；
//   3. 在 profile 的 cordis.patch.yml 追加挂载行（../../plugins/... 相对路径，
//      anchorInsertedPluginNames 原生支持 ../，无需 pnpm / package.json 改动）；
//   4. 部署「玄学综合助手」agent 预设到 <harness>/.agent-presets/xuanxue 并预热其 .venv。
//
// 参数：
//   --harness <path>   指定 DSH harness 主目录（默认 DSH_HOME 或 %APPDATA%\dsh-desktop\harness）
//   --profile <name>   目标 profile（默认 web）
//   --no-env           跳过环境安装（只装文件）
//   --no-plugin        跳过插件目录安装
//   --no-preset        跳过 agent 预设部署
//   --force            强制重新部署预设 / 重建环境
//   --uninstall        卸载：移除 profile 挂载行，可选删除插件目录与预设
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ensureEnv, REQUIREMENTS_PATH } from './env.mjs'
import { deployPreset, resolveHarnessHome, PRESET_ID } from './preset.mjs'

const SOURCE_DIR = path.dirname(fileURLToPath(import.meta.url))
const PLUGIN_NAME = 'dsh-xuanxue-plugin'

const PATCH_HEADER = '# >>> dsh-xuanxue-plugin >>>'
const PATCH_FOOTER = '# <<< dsh-xuanxue-plugin <<<'
const PATCH_BLOCK = `${PATCH_HEADER}
# dsh-xuanxue-plugin: 玄学综合插件（六爻 + 八字 + 风水；host-plane 全局工具）。源码与自包含 .venv 位于
# <harness>/plugins/dsh-xuanxue-plugin；AI 读取仓库 / 运行 node setup.mjs 后自动就绪。
- insert:
    - id: dsh-xuanxue-plugin
      name: ../../plugins/dsh-xuanxue-plugin/index.mjs
      config: {}
${PATCH_FOOTER}`

function parseArgs(argv) {
  const opts = {
    harness: '', profile: 'web', env: true, plugin: true, preset: true,
    force: false, uninstall: false, help: false,
  }
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    if (a === '--harness') opts.harness = argv[++i] || ''
    else if (a === '--profile') opts.profile = argv[++i] || 'web'
    else if (a === '--no-env') opts.env = false
    else if (a === '--no-plugin') opts.plugin = false
    else if (a === '--no-preset') opts.preset = false
    else if (a === '--force') opts.force = true
    else if (a === '--uninstall') opts.uninstall = true
    else if (a === '--help' || a === '-h') opts.help = true
  }
  return opts
}

function info(msg) { console.log(`[setup] ${msg}`) }
function warn(msg) { console.warn(`[setup!] ${msg}`) }

/** 复制插件源码到目标目录（跳过 .git/.venv/node_modules/agent-preset 由目标保留策略决定） */
function copyPlugin(sourceDir, targetDir) {
  fs.mkdirSync(targetDir, { recursive: true })
  fs.cpSync(sourceDir, targetDir, {
    recursive: true,
    filter: (src) => {
      const base = path.basename(src)
      return !['.git', '.venv', 'node_modules', 'state', '__pycache__'].includes(base) && !base.endsWith('.pyc')
    },
  })
  info(`插件源码已复制: ${sourceDir} → ${targetDir}`)
}

/** 在 profile cordis.patch.yml 追加/移除挂载行（幂等） */
function patchProfile(profileDir, remove = false) {
  const patchFile = path.join(profileDir, 'cordis.patch.yml')
  if (!fs.existsSync(patchFile)) {
    if (remove) { warn(`未找到 ${patchFile}，跳过`); return false }
    fs.writeFileSync(patchFile, '# Your patch layer for this dsh profile.\n', 'utf8')
  }
  let raw = fs.readFileSync(patchFile, 'utf8')
  const hasBlock = raw.includes(PATCH_HEADER)

  if (remove) {
    if (!hasBlock) { info('profile 中未找到 dsh-xuanxue-plugin 挂载行，无需移除'); return false }
    const start = raw.indexOf(PATCH_HEADER)
    const end = raw.indexOf(PATCH_FOOTER)
    const removeEnd = end >= 0 ? end + PATCH_FOOTER.length : start + PATCH_HEADER.length
    const before = raw.slice(0, start).replace(/\n+$/, '\n')
    const after = raw.slice(removeEnd).replace(/^\n+/, '')
    raw = (before + after).replace(/\n{3,}/g, '\n\n')
    fs.writeFileSync(patchFile, raw, 'utf8')
    info(`已从 ${patchFile} 移除挂载行`)
    return true
  }

  if (hasBlock) { info(`profile 已挂载 dsh-xuanxue-plugin（${patchFile}），跳过追加`); return false }
  raw = raw.replace(/\s+$/, '') + '\n\n' + PATCH_BLOCK + '\n'
  fs.writeFileSync(patchFile, raw, 'utf8')
  info(`已追加挂载行到 ${patchFile}`)
  return true
}

async function main() {
  const opts = parseArgs(process.argv.slice(2))
  if (opts.help) {
    console.log(`dsh-xuanxue-plugin setup

用法: node setup.mjs [--harness <path>] [--profile web] [--no-env] [--no-plugin] [--no-preset] [--force] [--uninstall]

默认行为（一键自举）:
  1. 复制插件源码 → <harness>/plugins/dsh-xuanxue-plugin
  2. 插件目录内自动创建 .venv + 安装依赖
  3. profile cordis.patch.yml 追加挂载行
  4. 部署 agent 预设 → <harness>/.agent-presets/xuanxue + 预热其 .venv

--uninstall 移除挂载行与可选目录，反向操作。`)
    return
  }

  const harness = opts.harness || resolveHarnessHome()
  if (!fs.existsSync(harness)) {
    warn(`harness 目录不存在: ${harness}（可用 --harness 指定）`)
    process.exitCode = 1
    return
  }
  info(`DSH harness: ${harness}`)

  const pluginDir = path.join(harness, 'plugins', PLUGIN_NAME)
  const profileDir = path.join(harness, 'profiles', opts.profile)
  const presetDir = path.join(harness, '.agent-presets', PRESET_ID)

  // ── 卸载 ────────────────────────────────────────────────────────────────
  if (opts.uninstall) {
    if (fs.existsSync(profileDir)) patchProfile(profileDir, true)
    if (opts.plugin && fs.existsSync(pluginDir)) {
      fs.rmSync(pluginDir, { recursive: true, force: true })
      info(`已删除插件目录: ${pluginDir}`)
    }
    if (opts.preset && fs.existsSync(presetDir)) {
      fs.rmSync(presetDir, { recursive: true, force: true })
      info(`已删除 agent 预设: ${presetDir}`)
    }
    info('卸载完成。重启 DSH Desktop 生效。')
    return
  }

  // ── 1) 插件目录安装 ────────────────────────────────────────────────────
  if (opts.plugin) {
    copyPlugin(SOURCE_DIR, pluginDir)
  } else {
    info('跳过插件目录安装（--no-plugin）')
  }

  // ── 2) 插件环境（venv 在插件目录内，不在工作区）────────────────────────
  if (opts.env) {
    info('正在准备插件 Python 环境（首次需下载依赖，请稍候）...')
    try {
      const py = await ensureEnv({ envRoot: pluginDir, requirements: REQUIREMENTS_PATH, force: opts.force })
      info(`插件 Python 就绪: ${py}`)
    } catch (err) {
      warn(`插件环境安装失败: ${err.message}`)
      warn('不影响插件文件安装；工具首次调用时会自动重试。')
    }
  }

  // ── 3) profile 挂载 ────────────────────────────────────────────────────
  if (opts.plugin) {
    if (!fs.existsSync(profileDir)) {
      warn(`profile 目录不存在: ${profileDir}（跳过挂载，可稍后手动在 cordis.patch.yml 追加）`)
    } else {
      patchProfile(profileDir)
    }
  }

  // ── 4) agent 预设部署 + 预热 ───────────────────────────────────────────
  if (opts.preset) {
    const src = fs.existsSync(path.join(pluginDir, 'agent-preset')) ? pluginDir : SOURCE_DIR
    try {
      const r = deployPreset({ sourceDir: src, harness, force: opts.force })
      info(`agent 预设: ${r.presetDir}（${r.reason}）`)
    } catch (err) {
      warn(`agent 预设部署失败: ${err.message}`)
    }
    if (opts.env) {
      try {
        const py = await ensureEnv({ envRoot: presetDir, requirements: REQUIREMENTS_PATH })
        info(`预设 Python 就绪: ${py}`)
      } catch (err) {
        warn(`预设环境安装失败: ${err.message}`)
      }
    }
  }

  info('')
  info('✔ 完成。请【完全退出并重启 DSH Desktop】使插件与预设生效：')
  info('  1. 插件 liuyao_qigua / bazi_chart / fengshui_kanyu 工具将对所有 agent 会话可见（全局工具）；')
  info('  2. 新建/切换会话时可选择「玄学综合助手」预设（含三套工具的完整规范）。')
  info(`  卸载: node ${path.join(SOURCE_DIR, 'setup.mjs')} --uninstall`)
}

main().catch((err) => {
  console.error('[setup] 失败:', err)
  process.exitCode = 1
})
