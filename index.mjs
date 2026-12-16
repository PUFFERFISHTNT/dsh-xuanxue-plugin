// dsh-xuanxue-plugin —— 玄学综合插件入口（host-plane）：六爻 + 八字 + 风水。
// 装入插件目录后由 profile 的 cordis.patch.yml 挂载（与 dsh-vpn 同机制）：
//   - 注册全局 `liuyao_qigua` / `bazi_chart` / `fengshui_kanyu` 三个工具及对应提示词
//     （所有 agent 可见，通过各 register* 的全局守卫与 preset 加载去重）；
//   - 后台预热本目录 .venv（缺失自动创建并 pip 安装依赖，镜像自动回退）；
//   - 自动把内置 agent 预设部署到 harness/.agent-presets/xuanxue（幂等），
//     因此「AI 读取本仓库 / 插件一装上」环境与预设即自动就绪。
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { registerLiuyao } from './liuyao-tool.mjs'
import { registerBazi } from './bazi-tool.mjs'
import { registerFengshui } from './fengshui-tool.mjs'
import { ensureEnv, REQUIREMENTS_PATH } from './env.mjs'
import { deployPresetBestEffort } from './preset.mjs'

const PLUGIN_DIR = path.dirname(fileURLToPath(import.meta.url))

const name = 'dsh-xuanxue-plugin'
const inject = ['tools', 'systemPrompt']

function log(label, err) {
  try { console.error(`[dsh-xuanxue] ${label}:`, err && err.message ? err.message : String(err)) } catch { /* noop */ }
}

function apply(ctx, config = {}) {
  // 1) 注册工具 + 提示词（幂等）
  try {
    registerLiuyao(ctx, config)
  } catch (err) {
    log('工具注册失败', err)
  }
  // 1b) 八字工具（bazi_chart）+ 提示词（幂等）
  try {
    registerBazi(ctx, config)
  } catch (err) {
    log('八字工具注册失败', err)
  }
  // 1c) 风水工具（fengshui_kanyu）+ 提示词（幂等）
  try {
    registerFengshui(ctx, config)
  } catch (err) {
    log('风水工具注册失败', err)
  }

  // 2) 后台预热 Python 环境（不阻塞启动；工具首次调用前即可就绪）
  try {
    void ensureEnv({ envRoot: PLUGIN_DIR, requirements: REQUIREMENTS_PATH })
      .catch((err) => log('环境预热失败（工具首次调用时会重试）', err))
  } catch (err) {
    log('环境预热启动失败', err)
  }

  // 3) 自动部署 agent 预设（幂等；重启后 .agent-presets/xuanxue 生效）
  //    config.preset === false 时不部署（全局三工具照常注册；设 false 可防止下次加载又把预设写回去）。
  if (config.preset !== false) {
    try {
      void deployPresetBestEffort({ sourceDir: PLUGIN_DIR })
    } catch (err) {
      log('agent 预设部署启动失败', err)
    }
  }
}

export { name, inject, apply }
