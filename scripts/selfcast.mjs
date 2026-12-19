#!/usr/bin/env node
// 自占开关 —— 让「我」在不确定时替自己起一卦，并且能事后对账。
//
// 用法：
//   node scripts/selfcast.mjs status        看开关、今日已占几卦、上限
//   node scripts/selfcast.mjs on|off        开 / 关（写 state/selfcast.json，工具下一次调用就生效；
//                                           提示词那段要等宿主重启后注册）
//   node scripts/selfcast.mjs max 5         改每日自占上限（0 = 不许占）
//   node scripts/selfcast.mjs log [n]       看最近 n 条自占记录（默认 10）
//   node scripts/selfcast.mjs settle <序号> hit|miss [备注]
//                                           回填某一卦准不准（序号看 log）
//   node scripts/selfcast.mjs stats         命中率（只统计回填过的）
//
// 这个文件不 import 插件内的模块，直接读同一份状态文件，避免循环依赖。
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)))
const STATE_DIR = join(ROOT, 'state')
const STATE_FILE = join(STATE_DIR, 'selfcast.json')
const LOG_FILE = join(STATE_DIR, 'selfcast-log.jsonl')

function readState() {
  try { return JSON.parse(readFileSync(STATE_FILE, 'utf8')) } catch { return {} }
}

function writeState(patch) {
  mkdirSync(STATE_DIR, { recursive: true })
  const next = { ...readState(), ...patch, updatedAt: new Date().toISOString() }
  writeFileSync(STATE_FILE, JSON.stringify(next, null, 2) + '\n', 'utf8')
  return next
}

function readLog() {
  if (!existsSync(LOG_FILE)) return []
  return readFileSync(LOG_FILE, 'utf8').split('\n').filter(Boolean).map((line, i) => {
    try { const o = JSON.parse(line); o._line = i; return o } catch { return null }
  }).filter(Boolean)
}

function todayCount() {
  const today = new Date().toLocaleDateString('sv-SE')
  return readLog().filter((e) => e.day === today || String(e.ts || '').slice(0, 10) === today).length
}

function cmdStatus() {
  const st = readState()
  const enabled = st.enabled !== false // 默认开：没有 state/selfcast.json 时视为开
  const max = Number.isInteger(st.maxPerDay) ? st.maxPerDay : 3
  console.log(`自占开关：${enabled ? '开' : '关'}`)
  console.log(`每日上限：${max < 0 ? '不限' : max}　今日已占：${todayCount()}`)
  console.log(`状态文件：${STATE_FILE}`)
  console.log(`记录文件：${LOG_FILE}`)
  if (st.updatedAt) console.log(`上次改动：${st.updatedAt}`)
  console.log(enabled
    ? '提示：提示词里的自占规范在宿主重启后才会挂上；工具闸与每日上限当场生效。'
    : '提示：打开后，我可以在「确实不确定且结果可验证」时替自己起卦；工具侧仍受每日上限约束。')
}

function cmdLog(n = 10) {
  const rows = readLog()
  if (!rows.length) { console.log('还没有自占记录。'); return }
  const tail = rows.slice(-n)
  tail.forEach((e, i) => {
    const idx = rows.length - tail.length + i + 1
    const dong = Array.isArray(e.dong) && e.dong.length ? `动${e.dong.join('、')}` : '安静'
    const mark = e.judged === 'hit' ? '✔准' : e.judged === 'miss' ? '✘不准' : '—未回填'
    console.log(`#${idx} ${e.ts || ''}　${mark}${e.method ? '　' + e.method : ''}`)
    console.log(`   问：${e.question || e.matter || ''}`)
    console.log(`   卦：${e.ben || ''}${e.bian ? ' 之 ' + e.bian : ''}　${dong}　用神 ${e.yongshen || '—'}　${e.level || ''}${typeof e.score === 'number' ? `（${e.score > 0 ? '+' : ''}${e.score}）` : ''}`)
    if (e.note) console.log(`   注：${e.note}`)
  })
}

function cmdSettle(idx, verdict, note) {
  const rows = readLog()
  const i = Number(idx)
  if (!Number.isInteger(i) || i < 1 || i > rows.length) {
    console.error(`没有第 ${idx} 条记录（现有 ${rows.length} 条）。先跑 log 看序号。`)
    process.exit(1)
  }
  const target = rows[i - 1]
  target.judged = verdict === 'hit' ? 'hit' : 'miss'
  if (note) target.note = note
  target.settledAt = new Date().toISOString()
  // 用已经改过的 rows 写回（别再 readLog()：重读会丢掉刚改的 target，settle 就不生效了），
  // 顺便去掉 readLog 加的临时字段 _line，不把它写进文件。
  const lines = rows.map((e) => { const { _line, ...rest } = e; return JSON.stringify(rest) })
  writeFileSync(LOG_FILE, lines.join('\n') + '\n', 'utf8')
  console.log(`已回填 #${i}：${verdict === 'hit' ? '准' : '不准'}${note ? '（' + note + '）' : ''}`)
}

function cmdStats() {
  const rows = readLog()
  const settled = rows.filter((e) => e.judged === 'hit' || e.judged === 'miss')
  const hit = settled.filter((e) => e.judged === 'hit').length
  console.log(`自占记录：${rows.length} 条，已回填 ${settled.length} 条`)
  if (!settled.length) { console.log('还没有回填，谈不了命中率。'); return }
  console.log(`命中 ${hit} / ${settled.length} = ${(hit / settled.length * 100).toFixed(1)}%`)
  console.log('注意：样本小，且「准」是自己判的，别拿这个数当能力证明。')
}

const [cmd, ...rest] = process.argv.slice(2)
switch (cmd) {
  case 'on': writeState({ enabled: true }); console.log('自占开关：已开'); cmdStatus(); break
  case 'off': writeState({ enabled: false }); console.log('自占开关：已关'); cmdStatus(); break
  case 'max': {
    const n = Number(rest[0])
    if (!Number.isInteger(n) || n <0) { console.error('用法：node scripts/selfcast.mjs max 3'); process.exit(1) }
    writeState({ maxPerDay: n })
    console.log(`每日自占上限：${n}`)
    break
  }
  case 'log': cmdLog(Number(rest[0]) || 10); break
  case 'settle': {
    const [idx, verdict, ...note] = rest
    if (!idx || !['hit', 'miss'].includes(verdict)) { console.error('用法：node scripts/selfcast.mjs settle 3 hit|miss [备注]'); process.exit(1) }
    cmdSettle(idx, verdict, note.join(' '))
    break
  }
  case 'stats': cmdStats(); break
  case 'status': case undefined: cmdStatus(); break
  default:
    console.log('用法：node scripts/selfcast.mjs status|on|off|max <n>|log [n]|settle <序号> hit|miss [备注]|stats')
}
