import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { venvPython } from '../env.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const python = process.env.LIUYAO_PYTHON || venvPython(ROOT)

if (!existsSync(python)) {
  console.log(`SKIP 起卦测试：没找到 Python 环境（${python}）。先跑 node setup.mjs，或第一次调用工具时会自动创建。`)
  process.exit(0)
}

const r = spawnSync(python, ['-m', 'unittest', 'discover', '-s', 'test', '-p', 'test_*.py', '-v'], {
  cwd: ROOT,
  stdio: 'inherit',
})
if (r.error) {
  console.error(`起卦测试跑不起来：${r.error.message}`)
  process.exit(1)
}
process.exit(r.status ?? 1)
