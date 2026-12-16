// env.mjs — 玄学综合插件自包含 Python 环境供给（self-contained environment provisioning）。
//
// 插件/预设加载后不需要用户手动 pip install：本模块负责
//   1. 探测系统 Python（>= 3.10）；
//   2. 在插件目录内创建 .venv（venv 与源码同目录，随插件走，不污染系统环境）；
//   3. pip 安装 requirements.txt（lunar-python lunarcalendar arrow jinja2 numpy pillow），
//      默认官方 PyPI，失败自动回退清华 / 阿里云镜像（国内网络友好）；
//   4. 校验依赖可导入并写入 ready 标记，之后每次调用走秒级快路径。
// 同一目录的并发 ensure 只执行一次（single-flight）。
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const isWin32 = process.platform === 'win32'
export const PYTHON_MIN = [3, 10]
const MODULE_DIR = path.dirname(fileURLToPath(import.meta.url))
export const REQUIREMENTS_PATH = path.join(MODULE_DIR, 'requirements.txt')

const MARKER = '.dsh-xuanxue-ready.json'
const REQUIRED_MODULES = ['lunar_python', 'lunarcalendar', 'arrow', 'jinja2', 'numpy', 'PIL']

/** venv 内 python 可执行文件路径（.venv 位于 envRoot 下） */
export function venvPython(envRoot) {
  return isWin32
    ? path.join(envRoot, '.venv', 'Scripts', 'python.exe')
    : path.join(envRoot, '.venv', 'bin', 'python')
}

function markerPath(envRoot) {
  return path.join(envRoot, '.venv', MARKER)
}

/** 候选系统 Python 命令（带参数的用数组表示，如 ['py', '-3.12']） */
function systemPythonCandidates() {
  const list = [
    ['python3.12'], ['python3.11'], ['python3.10'], ['python3'], ['python'],
  ]
  if (isWin32) {
    list.unshift(['py', '-3.12'], ['py', '-3.11'], ['py', '-3.10'])
  }
  return list
}

function runSync(argv, opts = {}) {
  return spawnSync(argv[0], argv.slice(1), {
    encoding: 'utf8',
    windowsHide: true,
    maxBuffer: 32 * 1024 * 1024,
    timeout: opts.timeout ?? 120000,
    stdio: ['ignore', 'pipe', 'pipe'],
    cwd: opts.cwd,
  })
}

function parseVersion(text) {
  const m = /(\d+)\.(\d+)/.exec(text || '')
  if (!m) return null
  return [Number(m[1]), Number(m[2])]
}

function versionOk(v) {
  if (!v) return false
  const [a, b] = v
  const [minA, minB] = PYTHON_MIN
  return a > minA || (a === minA && b >= minB)
}

const VERSION_PROBE = 'import sys;print("%d.%d"%sys.version_info[:2])'

/** 探测一个可用的系统 Python（>= 3.10），找不到返回 null */
export function findSystemPython() {
  for (const cand of systemPythonCandidates()) {
    try {
      const r = runSync([...cand, '-c', VERSION_PROBE], { timeout: 20000 })
      if (r.status === 0 && versionOk(parseVersion(r.stdout))) {
        return { cmd: cand, version: parseVersion(r.stdout) }
      }
    } catch { /* 下一个候选 */ }
  }
  return null
}

/** 校验 venv python 是否可导入全部依赖 */
export function verifyEnv(pythonPath) {
  if (!pythonPath || !fs.existsSync(pythonPath)) return false
  const r = runSync([pythonPath, '-c', `import ${REQUIRED_MODULES.join(',')}`], { timeout: 30000 })
  return r.status === 0
}

function writeMarker(envRoot, pythonPath) {
  try {
    fs.mkdirSync(path.dirname(markerPath(envRoot)), { recursive: true })
    fs.writeFileSync(markerPath(envRoot), JSON.stringify({
      python: pythonPath,
      modules: REQUIRED_MODULES,
      readyAt: new Date().toISOString(),
    }, null, 2), 'utf8')
  } catch { /* 标记失败不致命 */ }
}

const MIRRORS = [
  null, // 官方 PyPI
  'https://pypi.tuna.tsinghua.edu.cn/simple',
  'https://mirrors.aliyun.com/pypi/simple/',
]

/**
 * 确保 envRoot/.venv 存在且依赖齐全；返回 venv python 路径。
 * 幂等：已就绪直接秒回；并发调用共享同一个 promise。
 * @param {{envRoot: string, requirements?: string, force?: boolean, log?: Function}} opts
 */
export function ensureEnv(opts) {
  const { envRoot, requirements = REQUIREMENTS_PATH, force = false, log = defaultLog } = opts
  const key = path.resolve(envRoot)
  if (!pending.get(key)) {
    pending.set(key, doEnsure({ envRoot: key, requirements, force, log }).finally(() => {
      pending.delete(key)
    }))
  }
  return pending.get(key)
}

const pending = new Map()
function defaultLog(msg) {
  try { console.error(`[dsh-xuanxue] ${msg}`) } catch { /* noop */ }
}

async function doEnsure({ envRoot, requirements, force, log }) {
  const venvPy = venvPython(envRoot)
  const marker = markerPath(envRoot)

  // 快路径：venv 存在、依赖可导入 → 直接返回
  if (!force && fs.existsSync(venvPy) && verifyEnv(venvPy)) {
    writeMarker(envRoot, venvPy)
    log(`Python 环境已就绪: ${venvPy}`)
    return venvPy
  }

  // 慢路径：建 venv + 装依赖
  const sys = findSystemPython()
  if (!sys) {
    throw new Error(
      `未找到可用的系统 Python（需要 >= 3.10）。请先安装 Python 3.10+，` +
      `或在插件 config 里指定 pythonPath 指向现有解释器。`
    )
  }
  log(`使用系统 Python ${sys.version.join('.')} 创建环境: ${sys.cmd.join(' ')}`)

  fs.mkdirSync(envRoot, { recursive: true })

  // 1) 创建 venv（已存在但损坏/缺依赖时重建）
  if (!fs.existsSync(venvPy) || force) {
    if (force && fs.existsSync(venvPy)) {
      const clean = runSync([venvPy, '-c', 'import sys;sys.exit(0)'])
      if (clean.status !== 0) fs.rmSync(path.join(envRoot, '.venv'), { recursive: true, force: true })
    }
    if (!fs.existsSync(venvPy)) {
      const v = runSync([...sys.cmd, '-m', 'venv', '.venv'], { cwd: envRoot, timeout: 300000 })
      if (v.status !== 0) {
        throw new Error(`创建 .venv 失败：${(v.stderr || v.stdout || '').trim().slice(-800)}`)
      }
      log('.venv 创建完成')
    }
  }

  if (!fs.existsSync(venvPy)) {
    throw new Error(`.venv 创建后仍找不到 python：${venvPy}`)
  }

  // 2) pip 安装依赖（官方 → 清华 → 阿里云 依次回退）
  const pipBase = [venvPy, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', '-r', requirements]
  let lastErr = ''
  let installed = false
  for (const mirror of MIRRORS) {
    const argv = mirror ? [...pipBase, '-i', mirror] : pipBase
    const label = mirror ? mirror : '官方 PyPI'
    log(`pip 安装依赖（${label}）...`)
    const r = runSync(argv, { timeout: 900000 })
    if (r.status === 0) { installed = true; break }
    lastErr = (r.stderr || r.stdout || '').trim().slice(-800)
    log(`pip 失败（${label}）：${lastErr}，尝试下一个镜像...`)
  }

  if (!installed) {
    throw new Error(`Python 依赖安装失败：${lastErr || '未知错误'}。可手动执行：${pipBase.join(' ')}`)
  }

  // 3) 校验 + 标记
  if (!verifyEnv(venvPy)) {
    throw new Error(`依赖安装完成但导入校验失败：${venvPy}`)
  }
  writeMarker(envRoot, venvPy)
  log(`Python 环境就绪: ${venvPy}`)
  return venvPy
}
