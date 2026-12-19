// test/time-method.test.mjs — 自占优先时间起卦（method=current）的回归测试
// 运行：node test/time-method.test.mjs
// 守护的规则：自占用起念那一刻的时间起卦（current）；同一时辰已经起过一卦
// （同一时辰排盘相同）才换 coin。提示词与工具描述里都要写清楚，工具侧要拦得住。
import assert from 'node:assert/strict'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const mod = await import(path.join(ROOT, 'liuyao-tool.mjs'))
const { shichenIndex, sameShichenSelfCast, SELF_CAST_PROMPT, TOOL_DESCRIPTION } = mod

const results = []
function check(name, fn) {
  try { fn(); results.push({ name, ok: true }) }
  catch (err) { results.push({ name, ok: false, err: err.message }) }
}

check('时支序号：23 点是子时，凌晨 1 点是丑时，午时 11–12 点', () => {
  assert.equal(shichenIndex(23), 0)
  assert.equal(shichenIndex(0), 0)
  assert.equal(shichenIndex(1), 1)
  assert.equal(shichenIndex(2), 1)
  assert.equal(shichenIndex(3), 2)
  assert.equal(shichenIndex(11), 6)
  assert.equal(shichenIndex(12), 6)
  assert.equal(shichenIndex(13), 7)
  assert.equal(shichenIndex(21), 11)
  assert.equal(shichenIndex(22), 11)
})

const now = new Date(2026, 11, 20, 4, 30) // 2026-12-20 04:30 → 寅时
check('同一时辰已用 current 起过 → 拦下（返回那条记录）', () => {
  const rows = [
    { ts: '2026-12-20 04:10:00', method: 'current', question: '问句一' },
    { ts: '2026-12-20 03:50:00', method: 'coin', question: '问句零' },
  ]
  const hit = sameShichenSelfCast(now, rows)
  assert.ok(hit && hit.question === '问句一', '应返回同一条 current 记录')
})

check('coin 起的、别的时辰起的、别的日子的、没记 method 的旧记录，都不拦', () => {
  assert.equal(sameShichenSelfCast(now, [{ ts: '2026-12-20 04:10:00', method: 'coin' }]), null)
  assert.equal(sameShichenSelfCast(now, [{ ts: '2026-12-20 05:10:00', method: 'current' }]), null)
  assert.equal(sameShichenSelfCast(now, [{ ts: '2026-12-19 04:10:00', method: 'current' }]), null)
  assert.equal(sameShichenSelfCast(now, [{ ts: '2026-12-20 04:10:00' }]), null)
  assert.equal(sameShichenSelfCast(now, []), null)
})

check('提示词写明：自占优先 method=current（起念那一刻），同一时辰已起过才换 coin', () => {
  assert.match(SELF_CAST_PROMPT, /method=current/)
  assert.match(SELF_CAST_PROMPT, /起念那一刻/)
  assert.match(SELF_CAST_PROMPT, /同一时辰/)
  assert.match(SELF_CAST_PROMPT, /coin/)
  assert.match(TOOL_DESCRIPTION, /自占（for_self=true）优先用它/)
})

let bad = 0
for (const r of results) {
  console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.ok ? '' : ' — ' + r.err}`)
  if (!r.ok) bad++
}
console.log(`\n${results.length - bad}/${results.length} 通过`)
process.exit(bad ? 1 : 0)
