// test/selfcast.test.mjs — 自占账本 settle 回填的回归测试（2026-12-19 修 bug 后补）
// 运行：node test/selfcast.test.mjs
// 做法：把 scripts/selfcast.mjs 拷进临时目录（它按脚本自身位置找 state/），
//       在临时 state/selfcast-log.jsonl 上跑 settle，确认真的写进去了、且没把 _line 写回文件。
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, mkdirSync, copyFileSync, readFileSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')

const tmp = mkdtempSync(path.join(tmpdir(), 'selfcast-test-'))
const scripts = path.join(tmp, 'scripts')
const state = path.join(tmp, 'state')
mkdirSync(scripts, { recursive: true })
mkdirSync(state, { recursive: true })
copyFileSync(path.join(ROOT, 'scripts', 'selfcast.mjs'), path.join(scripts, 'selfcast.mjs'))
const logFile = path.join(state, 'selfcast-log.jsonl')
writeFileSync(logFile, JSON.stringify({
  ts: '2026-12-17 05:04:33', day: '2026-12-17', question: '测试问句', ben: '风火家人', bian: '离为火',
  dong: ['六四', '九五'], yongshen: '妻财己丑', level: '用神有气', score: 3, judged: null,
}) + '\n', 'utf8')

const results = []
function check(name, fn) {
  try { fn(); results.push({ name, ok: true }) }
  catch (err) { results.push({ name, ok: false, err: err.message }) }
}
const run = (...args) => spawnSync(process.execPath, [path.join(scripts, 'selfcast.mjs'), ...args], { encoding: 'utf8' })
const readLog = () => readFileSync(logFile, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l))

try {
  check('settle 1 miss 真的写进文件（旧 bug：readLog 重读把改动丢了）', () => {
    const r = run('settle', '1', 'miss', '测试备注')
    assert.equal(r.status, 0, r.stderr)
    const rows = readLog()
    assert.equal(rows[0].judged, 'miss')
    assert.equal(rows[0].note, '测试备注')
    assert.ok(rows[0].settledAt, '缺 settledAt')
  })

  check('写回的文件不带 _line 临时字段', () => {
    assert.equal('_line' in readLog()[0], false)
  })

  check('log 显示 ✘不准；stats 算 0/1', () => {
    const l = run('log')
    assert.match(l.stdout, /✘不准/)
    const s = run('stats')
    assert.match(s.stdout, /命中 0 \/ 1/)
  })

  check('settle hit 能改成准', () => {
    const r = run('settle', '1', 'hit')
    assert.equal(r.status, 0, r.stderr)
    assert.equal(readLog()[0].judged, 'hit')
  })

  check('越界序号报错退出', () => {
    const r = run('settle', '9', 'hit')
    assert.notEqual(r.status, 0)
  })
} finally {
  rmSync(tmp, { recursive: true, force: true })
}

let bad = 0
for (const r of results) {
  console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.ok ? '' : ' — ' + r.err}`)
  if (!r.ok) bad++
}
console.log(`\n${results.length - bad}/${results.length} 通过`)
process.exit(bad ? 1 : 0)
