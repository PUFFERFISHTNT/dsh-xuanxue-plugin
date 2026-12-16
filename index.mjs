// dsh-liuyao-plugin —— 六爻起卦插件入口（host-plane）。
// 装入插件目录后由 profile 的 cordis.patch.yml 挂载（与 dsh-vpn 同机制）：
//   - 注册全局 `liuyao_qigua` 工具 + `liuyao:analysis` 解卦提示词（所有 agent 可见，
//     通过 registerLiuyao 的全局守卫与 preset 加载去重）；
//   - 后台预热本目录 .venv（缺失自动创建并 pip 安装依赖，镜像自动回退）；
//   - 自动把内置 agent 预设部署到 harness/.agent-presets/liuyao（幂等），
//     因此「AI 读取本仓库 / 插件一装上」环境与预设即自动就绪。
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { registerLiuyao } from './liuyao-tool.mjs'
import { registerBazi } from './bazi-tool.mjs'
import { registerFengshui } from './fengshui-tool.mjs'
import { ensureEnv, REQUIREMENTS_PATH } from './env.mjs'
import { deployPresetBestEffort } from './preset.mjs'

const PLUGIN_DIR = path.dirname(fileURLToPath(import.meta.url))

const name = 'dsh-liuyao-plugin'
const inject = ['tools', 'systemPrompt']

function log(label, err) {
  try { console.error(`[dsh-liuyao] ${label}:`, err && err.message ? err.message : String(err)) } catch { /* noop */ }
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

  // 3) 自动部署 agent 预设（幂等；重启后 .agent-presets/liuyao 生效）
  //    config.preset === false 时不部署（2026-12-16：旧的「六爻起卦助手」预设已移除，
  //    全局 liuyao_qigua 工具照常注册；设 false 防止下次加载又把预设写回去）。
  if (config.preset !== false) {
    try {
      void deployPresetBestEffort({ sourceDir: PLUGIN_DIR })
    } catch (err) {
      log('agent 预设部署启动失败', err)
    }
  }
}

export { name, inject, apply }
