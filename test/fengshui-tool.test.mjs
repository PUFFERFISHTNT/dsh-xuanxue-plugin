// test/fengshui-tool.test.mjs — 风水工具（fengshui_kanyu）的契约测试
// 运行：node test/fengshui-tool.test.mjs
import assert from 'node:assert/strict'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const mod = await import(path.join(ROOT, 'fengshui-tool.mjs'))

const results = []
async function check(name, fn) {
  try { await fn(); results.push({ name, ok: true }) }
  catch (err) { results.push({ name, ok: false, err: err.message }) }
}

const tool = mod.buildFengshuiTool({})

await check('工具名是 fengshui_kanyu，参数表齐全', () => {
  assert.equal(tool.name, 'fengshui_kanyu')
  for (const k of ['image', 'sitting', 'mm_width', 'mm_height', 'area_sum', 'matter']) {
    assert.ok(tool.parameters.properties[k], `缺参数 ${k}`)
  }
  assert.deepEqual(tool.parameters.required, ['image'])
})

await check('没有 image 时明确报错', async () => {
  await assert.rejects(() => tool.execute({}), /image/)
})

await check('提示词带三条铁律与输出要求', () => {
  assert.ok(mod.FENGSHUI_ANALYSIS_PROMPT.includes('三条铁律'))
  assert.ok(mod.FENGSHUI_ANALYSIS_PROMPT.includes('可信度'))
  assert.ok(mod.FENGSHUI_HINT_PROMPT.includes('fengshui_kanyu'))
})

let failed = 0
for (const r of results) {
  if (r.ok) console.log(`  ok  ${r.name}`)
  else { failed++; console.log(`FAIL  ${r.name}: ${r.err}`) }
}
console.log(`\n${results.length - failed}/${results.length} 通过`)
process.exit(failed ? 1 : 0)
