// test/preset-block.test.mjs — 官方预设块生成的回归测试（零依赖）
//
// 背景（本测试守护的 bug）：
//   buildOfficialPresetBlock() 曾把 persona.prefix 写成跨行折叠块（`prefix: >-`），
//   正文行缩进 16 空格，而紧随其后的插件行（`- id: agent-instructions`，10 空格）
//   只差一级 —— YAML 解析器把该行判为 `bad indentation of a mapping entry`，
//   整段预设声明残缺；更早的版本甚至把后续插件行吸进 prefix 标量，
//   连同注释一起变成没人看得见的长字符串。
//
// 运行：node test/preset-block.test.mjs
// 说明：仓库不依赖 js-yaml。检测到 js-yaml（本目录 node_modules 或 DSH profile）时
//       额外做一次真实解析；否则只做等价的结构断言。
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..')
const { buildOfficialPresetBlock, deployOfficialPreset, PRESET_ID, OFFICIAL_PRESET_ROW } =
  await import(path.join(ROOT, 'preset.mjs'))

const results = []
async function check(name, fn) {
  try { await fn(); results.push({ name, ok: true }) }
  catch (err) { results.push({ name, ok: false, err: err.message }) }
}

// 尽力加载 js-yaml（可选，用于真实解析验证）
function loadYaml() {
  const req = createRequire(import.meta.url)
  const candidates = [
    'js-yaml',
    path.join(ROOT, 'node_modules', 'js-yaml'),
    path.join(process.env.HOME || '', '.dsh', 'profiles', 'desktop', 'node_modules', 'js-yaml'),
  ].filter((c) => c && !c.startsWith(path.join('node_modules')))
  for (const c of candidates) {
    try { return req(c) } catch { /* 试下一个 */ }
  }
  return null
}
const yaml = loadYaml()

const BLOCK = buildOfficialPresetBlock(ROOT)

// ── 1) persona.prefix 必须是单行且不含 YAML 结构残留 ─────────────────────────
await check('persona.prefix 是单行，且不含插件行/注释等 YAML 残留', () => {
  const m = BLOCK.match(/^ {14}prefix: (.+)$/m)
  assert.ok(m, '预设块里应有缩进 14 空格的 prefix: 行')
  const prefix = m[1]
  assert.ok(!prefix.includes('\n'), 'prefix 不得跨行（跨行折叠块会与后续插件行缩进打架）')
  for (const bad of ['- id:', 'name:', 'maxBytes', 'agent-instructions', 'dsh-tool-', '# ──']) {
    assert.ok(!prefix.includes(bad), `prefix 不得吞进后续行文本，命中: ${bad}`)
  }
  assert.ok(prefix.includes('{{model}}'), 'prefix 应保留官方模板的模型变量')
})

// ── 2) 三套工具行必须传 config.prompt=full ───────────────────────────────────
await check('预设的 tool-liuyao / tool-bazi / tool-fengshui 行传 config.prompt=full', () => {
  for (const [id, file] of [
    ['tool-liuyao', 'liuyao-tool.mjs'],
    ['tool-bazi', 'bazi-tool.mjs'],
    ['tool-fengshui', 'fengshui-tool.mjs'],
  ]) {
    const re = new RegExp(
      `- id: ${id}\\n {12}name: 'dsh-xuanxue-plugin\\/${file.replace('.', '\\.')}'\\n {12}config:\\n {14}prompt: full`,
    )
    assert.match(BLOCK, re, `${id} 行应带 config.prompt=full 且指向 dsh-xuanxue-plugin/${file}`)
  }
})

// ── 3) 结构完整性：列出零下的插件行都不得被吸进标量 ──────────────────────────
await check('所有列 0 的插件行都在标量之外（无结构塌陷）', () => {
  const lines = BLOCK.split('\n')
  const prefixIdx = lines.findIndex((l) => /^ {14}prefix: /.test(l))
  assert.ok(prefixIdx > 0, '应定位到 prefix 行')
  const nextRow = lines.findIndex((l, i) => i > prefixIdx && /^ {10}- id: /.test(l))
  assert.ok(nextRow > prefixIdx, 'prefix 之后应紧跟缩进 10 空格的插件行')
  // 两者之间不允许存在「看起来像 YAML 行」的内容（缩进 ≥14 的 - id/name/config 行）
  for (const l of lines.slice(prefixIdx + 1, nextRow)) {
    assert.ok(!/^ {14,}(- id:|name:|config:)/.test(l), `prefix 与下一个插件行之间混入了结构行: ${l}`)
  }
})

// ── 4) 与官方模板对齐：插件数量一致，无重复 id（只多三个玄学工具）──────────
await check('插件集合与官方 standard 模板一致，只多三个玄学工具，无重复 id', () => {
  const tpl = fs.readFileSync(path.join(ROOT, 'agent-preset', 'standard-official.patch.yml'), 'utf8')
  // 模板自身的预设行（`- id: preset-standard`）不是插件行，从 plugins: 之后开始取
  const pluginPart = (text) => text.slice(text.indexOf('\n        plugins:\n'))
  const idOf = (text) => [...text.matchAll(/^\s*- id: ([\w-]+)$/gm)].map((m) => m[1])
  const blockIds = idOf(pluginPart(BLOCK))
  const tplIds = idOf(pluginPart(tpl))
  assert.equal(blockIds.length, tplIds.length + 3, `插件行数应为模板 +3，实际 模板${tplIds.length} / 块${blockIds.length}`)
  for (const id of ['tool-liuyao', 'tool-bazi', 'tool-fengshui']) {
    assert.ok(blockIds.includes(id), `块内应有 ${id}`)
  }
  const once = (arr) => arr.filter((v, i) => arr.indexOf(v) === i)
  assert.deepEqual(once(blockIds), blockIds, '插件 id 不得重复')
  // 模板里的每一项都必须在块里
  const missing = tplIds.filter((id) => !blockIds.includes(id))
  assert.deepEqual(missing, [], `块缺少模板中的插件: ${missing.join(', ')}`)
})

// ── 5) 预设元数据 ────────────────────────────────────────────────────────────
await check('预设行 id/order 正确（preset-xuanxue / id: xuanxue / order: 5）+ 名称为玄学综合助手', () => {
  assert.match(BLOCK, new RegExp(`- id: ${OFFICIAL_PRESET_ROW}\\n`))
  assert.match(BLOCK, new RegExp(`\\n {8}id: ${PRESET_ID}\\n`))
  assert.match(BLOCK, /\n {8}order: 5\n/)
  assert.match(BLOCK, /\n {8}name: 玄学综合助手\n/)
})

// ── 6) 部署幂等 + CRLF 归一化（在临时目录里跑真实 deploy 路径）───────────────
await check('部署：干净档 append 后结构完好，复跑返回 already-in-patch', () => {
  const tmp = fs.mkdtempSync(path.join(process.env.TMPDIR || '/tmp', 'xuanxue-preset-'))
  const dir = path.join(tmp, 'profiles', 'desktop')
  fs.mkdirSync(dir, { recursive: true })
  const target = path.join(dir, 'cordis.patch.yml')
  fs.writeFileSync(target, '# 空 profile\n[]\n', 'utf8')
  const r1 = deployOfficialPreset({ sourceDir: ROOT, harness: tmp, log: () => {} })
  assert.equal(r1.deployed, true, '首次部署应写入')
  const written = fs.readFileSync(target, 'utf8')
  assert.ok(written.includes('tool-liuyao'), '写入内容应含 tool-liuyao')
  assert.ok(written.includes('tool-bazi'), '写入内容应含 tool-bazi')
  assert.ok(written.includes('tool-fengshui'), '写入内容应含 tool-fengshui')
  // 写出的块必须干净：prefix 单行、插件行在标量之外
  const lines = written.split('\n')
  const pIdx = lines.findIndex((l) => /^ {14}prefix: /.test(l))
  assert.ok(pIdx > 0, '写入内容应含 prefix 行')
  assert.ok(!/^ {14}prefix: >-/.test(lines[pIdx]), '写入内容不得使用跨行折叠块')
  const nextRow = lines.findIndex((l, i) => i > pIdx && /^ {10}- id: /.test(l))
  assert.ok(nextRow > pIdx, 'prefix 之后应紧跟缩进 10 空格的插件行')
  const r2 = deployOfficialPreset({ sourceDir: ROOT, harness: tmp, log: () => {} })
  assert.equal(r2.reason, 'already-in-patch', '复跑应命中幂等')
  fs.rmSync(tmp, { recursive: true, force: true })
})

// ── 7) 可选：真实 YAML 解析 ─────────────────────────────────────────────────
await check(`真实 YAML 解析（js-yaml${yaml ? '' : ' 不可用 → 跳过'}）`, () => {
  if (!yaml) return
  const doc = yaml.load(BLOCK.replace(/!!js\s+[^\n]*/g, '"<js>"'))
  const rows = []
  const collect = (node) => {
    if (Array.isArray(node)) { node.forEach(collect); return }
    if (!node || typeof node !== 'object') return
    if (node.name === '@deepseek-ai/dsh-agent-preset' && node.config) rows.push(node)
    if (node.insert) collect(node.insert)
  }
  collect(doc)
  assert.equal(rows.length, 1, '应解析出 1 个预设行')
  const cfg = rows[0].config
  const persona = cfg.plugins.find((p) => p.id === 'persona')
  assert.ok(persona, '应解析出 persona')
  assert.ok(!persona.config.prefix.includes('\n'), '解析后 prefix 仍应是单行')
  assert.ok(!/maxBytes|agent-instructions/.test(persona.config.prefix), '解析后 prefix 不得含插件行文本')
  for (const id of ['tool-liuyao', 'tool-bazi', 'tool-fengshui']) {
    const tool = cfg.plugins.find((p) => p.id === id)
    assert.ok(tool, `应解析出 ${id}`)
    assert.deepEqual(tool.config, { prompt: 'full' })
  }
})

// ── 输出 ──────────────────────────────────────────────────────────────────
let failed = 0
for (const r of results) {
  if (!r.ok) failed++
  console.log(`[${r.ok ? 'PASS' : 'FAIL'}] ${r.name}${r.ok ? '' : ' → ' + r.err}`)
}
console.log(`\n${results.length - failed}/${results.length} passed`)
process.exit(failed ? 1 : 0)
