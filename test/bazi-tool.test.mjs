// test/bazi-tool.test.mjs — 八字工具（bazi_chart）的契约测试
// 运行：node test/bazi-tool.test.mjs
import assert from 'node:assert/strict'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const mod = await import(path.join(ROOT, 'bazi-tool.mjs'))

const results = []
async function check(name, fn) {
  try { await fn(); results.push({ name, ok: true }) }
  catch (err) { results.push({ name, ok: false, err: err.message }) }
}

const tool = mod.buildBaziTool({})

await check('工具名是 bazi_chart，参数表齐全', () => {
  assert.equal(tool.name, 'bazi_chart')
  for (const k of ['year', 'month', 'day', 'hour', 'gender', 'calendar', 'matter']) {
    assert.ok(tool.parameters.properties[k], `缺参数 ${k}`)
  }
  assert.deepEqual(tool.parameters.required, ['year', 'month', 'day', 'gender'])
})

await check('缺少日期时明确报错', async () => {
  await assert.rejects(() => tool.execute({ gender: 'male' }), /year/)
})

await check('排一张盘：返回 raw_text / brief / self_check', async () => {
  const r = await tool.execute({ year: 1995, month: 3, day: 23, hour: 12, gender: 'male', matter: '测试' })
  assert.ok(r.raw_text.includes('乙 食神'), '命盘里应有十神')
  assert.ok(r.raw_text.includes('戊寅'), '命盘里应有大运')
  assert.ok(r.brief.includes('喜用神'), '材料包应有喜用神')
  assert.ok(Array.isArray(r.self_check) && r.self_check.length >= 3)
  const facts = JSON.parse(r.facts_json)
  assert.deepEqual(facts.pillars, ['乙亥', '己卯', '癸丑', '戊午'])
})

await check('解盘提示词带判断顺序与硬规矩', () => {
  assert.ok(mod.BAZI_ANALYSIS_PROMPT.includes('读盘的顺序'))
  assert.ok(mod.BAZI_ANALYSIS_PROMPT.includes('硬规矩'))
  assert.ok(mod.BAZI_HINT_PROMPT.includes('bazi_chart'))
})

let failed = 0
for (const r of results) {
  if (r.ok) console.log(`  ok  ${r.name}`)
  else { failed++; console.log(`FAIL  ${r.name}: ${r.err}`) }
}
console.log(`\n${results.length - failed}/${results.length} 通过`)
process.exit(failed ? 1 : 0)
