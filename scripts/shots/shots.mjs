// Takes the screenshots of the documentation: every entry of shots.yaml, in light and dark, into public/shots/.
// It starts the demo (demo.py) for each scene it needs. See README.md.
//   node scripts/shots/shots.mjs --proxer ../proxer [--only a,b] [--scene main] [--out public/shots] [--url main=http://127.0.0.1:8790]
import { execFileSync, spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs'
import { request } from 'node:http'
import { createServer } from 'node:https'
import { tmpdir } from 'node:os'
import { join, resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import sharp from 'sharp'
import { parse } from 'yaml'

const here = dirname(fileURLToPath(import.meta.url))
const { values: arg } = parseArgs({ options: {
  proxer: { type: 'string', default: process.env.PROXER_SRC ?? '../proxer' }, only: { type: 'string' }, scene: { type: 'string' },
  out: { type: 'string', default: resolve(here, '../../public/shots') }, url: { type: 'string', multiple: true, default: [] }, theme: { type: 'string' } } })
const { chromium } = createRequire(join(resolve(process.env.PLAYWRIGHT_DIR ?? join(here, '../..')), 'x.js'))('playwright')
const HOST = 'proxer.home.arpa', ORIGIN = `https://${HOST}:8443`, PASSWORD = 'sample-password-for-the-demo', MAX = 350_000, EDGE = 16
const only = arg.only?.split(',')
const shots = parse(readFileSync(join(here, 'shots.yaml'), 'utf8')).filter((s) => (!only || only.includes(s.name)) && (!arg.scene || (s.scene ?? 'main') === arg.scene)).filter((s) => !s.terminal || !arg.scene)
const given = Object.fromEntries(arg.url.map((u) => [u.slice(0, u.indexOf('=')), u.slice(u.indexOf('=') + 1)]))
mkdirSync(arg.out, { recursive: true })

// --- the demo -------------------------------------------------------------------------------------------------
let port = 8790
async function demo(scene) {
  if (given[scene]) return { url: given[scene], stop() {} }
  const python = join(resolve(arg.proxer), 'backend/.venv/bin/python'), at = port++
  const p = spawn(python, [join(here, 'demo.py'), '--proxer', resolve(arg.proxer), '--scene', scene, '--port', String(at)], { stdio: ['ignore', 'pipe', 'pipe'] })
  p.stderr.on('data', () => {})
  await new Promise((done, fail) => {
    let text = ''
    p.stdout.on('data', (d) => { text += d; for (const l of String(d).split('\n')) if (l.startsWith('PROBLEM')) console.log(scene, l); if (/^ready$/m.test(text)) done() })
    p.on('exit', (code) => fail(new Error(`the demo of the scene ${scene} ended (${code})`)))
  })
  const url = `http://127.0.0.1:${at}`
  for (let i = 0; i < 100 && !(await fetch(url).then(() => true, () => false)); i++) await new Promise((r) => setTimeout(r, 100))
  return { url, stop: () => p.kill('SIGTERM') }
}

// The browser opens the demo as an installed Proxer is opened: https://proxer.home.arpa:8443. The UI prints the address
// it was opened with, so it is this one in the pictures. This server ends TLS and passes everything to the demo.
let behind
async function front() {
  const dir = mkdtempSync(join(tmpdir(), 'proxer-shots-'))
  execFileSync('openssl', ['req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-days', '2', '-subj', `/CN=${HOST}`, '-keyout', join(dir, 'key'), '-out', join(dir, 'crt')], { stdio: 'ignore' })
  const server = createServer({ key: readFileSync(join(dir, 'key')), cert: readFileSync(join(dir, 'crt')) }, (q, r) => {
    const up = request({ host: behind.hostname, port: behind.port, method: q.method, path: q.url, headers: q.headers }, (a) => { r.writeHead(a.statusCode, a.headers); a.pipe(r) })
    up.on('error', () => r.destroy())
    r.on('close', () => up.destroy())
    q.pipe(up)
  })
  rmSync(dir, { recursive: true })
  await new Promise((done) => server.listen(0, '127.0.0.1', done))
  return server
}

// --- one picture ------------------------------------------------------------------------------------------------
const pick = (page, w) => typeof w === 'string' ? page.locator(w).first()
  : w.role ? page.getByRole(w.role, { name: w.name instanceof RegExp || !w.name ? w.name : w.exact === false ? new RegExp(w.name) : w.name, exact: w.exact !== false }).nth(w.nth ?? 0)
    : w.label ? page.getByLabel(w.label, { exact: w.exact !== false }).nth(w.nth ?? 0)
      : w.text ? page.getByText(w.text, { exact: w.exact !== false }).nth(w.nth ?? 0) : page.locator(w.css, w.has ? { hasText: w.has } : {}).nth(w.nth ?? 0)

async function act(page, step) {
  const [[what, v]] = Object.entries(step)
  if (what === 'click') await pick(page, v).click()
  else if (what === 'check') await pick(page, v).check()
  else if (what === 'fill') await pick(page, v).fill(v.value)
  else if (what === 'select') await pick(page, v).selectOption(v.value)
  else if (what === 'wait') typeof v === 'number' ? await page.waitForTimeout(v) : await pick(page, v).waitFor()
  else if (what === 'press') await page.keyboard.press(v)
  else if (what === 'scroll') await pick(page, v).scrollIntoViewIfNeeded()
  else if (what === 'hide') await page.addStyleTag({ content: `${v} { display: none !important }` })
  else throw new Error(`unknown step: ${what}`)
}

const boxOf = (page, l) => l.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height } })

async function shoot(browser, base, shot, theme) {
  const width = shot.width ?? 1280, height = shot.height ?? 800
  const url = ORIGIN
  behind = new URL(base)
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: theme, locale: 'en-GB', timezoneId: 'Europe/Berlin', reducedMotion: 'reduce', ignoreHTTPSErrors: true })
  await ctx.addInitScript((setup) => { if (!setup) localStorage.setItem('proxer:setup-seen', '1') }, !!shot.setup)
  const page = await ctx.newPage()
  page.setDefaultTimeout(12000)
  const r = await ctx.request.post(`${base}/api/auth/login`, { data: { password: PASSWORD } })
  if (!r.ok()) throw new Error(`login: ${r.status()}`)
  const cookie = r.headers()['set-cookie'].split(';')[0], i = cookie.indexOf('=')
  await ctx.addCookies([{ name: cookie.slice(0, i), value: cookie.slice(i + 1), url }])
  let route = shot.route
  const m = route.match(/\{(\w+)(?::([^}]+))?\}/)
  if (m) { // {run:pipeline weekly-upgrade} or {test}: the id of something the demo made
    const api = async (p) => (await ctx.request.get(base + p)).json()
    const id = m[1] === 'test' ? (await api('/api/restore-tests')).tests[0].id
      : (await api('/api/jobs')).filter((j) => m[2].split(' ').every((w) => [j.action, j.target, j.job_def].includes(w))).at(0).id
    route = route.replace(m[0], id)
  }
  // A form that is filled in keeps itself as a draft. It goes after the picture, so that no other picture shows it.
  const drafts = async () => (await (await ctx.request.get(`${base}/api/drafts`)).json()).drafts.map((d) => d.id)
  const before = await drafts()
  await page.goto(`${url}/${route}`)
  await page.waitForLoadState('networkidle').catch(() => {})
  await page.waitForTimeout(shot.settle ?? 900)
  for (const s of shot.steps ?? []) await act(page, s)
  await page.waitForTimeout(400)
  await page.evaluate(() => document.activeElement?.blur?.())
  await page.mouse.move(0, 0)
  await page.addStyleTag({ content: '*, *::before, *::after { animation: none !important; transition: none !important; caret-color: transparent !important } .toast, .toasts { display: none !important }' })
  let clip
  const full = await page.evaluate(() => ({ w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight }))
  if (shot.element) {
    const list = [].concat(shot.element), boxes = []
    for (const e of list) boxes.push(await boxOf(page, pick(page, e)))
    const x = Math.min(...boxes.map((b) => b.x)), y = Math.min(...boxes.map((b) => b.y))
    const right = Math.max(...boxes.map((b) => b.x + b.width)), bottom = Math.max(...boxes.map((b) => b.y + b.height))
    clip = { x: Math.max(0, x - EDGE), y: Math.max(0, y - EDGE) }
    clip.width = Math.min(full.w, right + EDGE) - clip.x
    clip.height = Math.min(full.h, bottom + EDGE) - clip.y
  } else {
    let h = full.h
    if (shot.until) { const b = await boxOf(page, pick(page, shot.until)); h = Math.min(full.h, b.y + b.height + EDGE) }
    if (shot.before) h = (await boxOf(page, pick(page, shot.before))).y - 8
    const left = shot.main ? (await boxOf(page, page.locator('main').first())).x : 0
    clip = { x: left, y: shot.from ? Math.max(0, (await boxOf(page, pick(page, shot.from))).y - EDGE) : 0, width: width - left }
    clip.height = Math.min(h, full.h) - clip.y
  }
  // The window grows to what is photographed, so that the side bar and what sticks to the window are drawn once.
  if (!shot.dialog) { await page.setViewportSize({ width, height: Math.ceil(Math.max(height, clip.y + clip.height)) }); await page.waitForTimeout(250); await page.evaluate(() => scrollTo(0, 0)) }
  const png = await page.screenshot({ clip, fullPage: true, animations: 'disabled' })
  await page.goto('about:blank')
  for (const id of await drafts()) if (!before.includes(id)) await ctx.request.delete(`${base}/api/drafts/${id}`)
  await ctx.close()
  await save(png, shot.name, theme, clip)
}

async function save(png, name, theme, clip) {
  const file = join(arg.out, `${name}-${theme}.png`)
  let done = false
  for (const [scale, colours] of [[2, 256], [2, 128], [1.5, 256], [1.5, 128]]) {
    const img = sharp(png)
    if (scale !== 2) img.resize({ width: Math.round(clip.width * scale) })
    await img.png({ palette: true, colours, effort: 10, compressionLevel: 9, dither: 0.6 }).toFile(file)
    if (statSync(file).size <= MAX) { done = true; break }
  }
  console.log(`${done ? 'ok   ' : 'LARGE'} ${name} ${theme} ${Math.round(clip.width)}x${Math.round(clip.height)} ${Math.round(statSync(file).size / 1000)} KB`)
}

// --- a terminal: text with colour codes, drawn as a page ------------------------------------------------------------
const COLOURS = ['#1d2329', '#c4362f', '#3f8f4f', '#b58718', '#2b5fb8', '#8a4fb0', '#2b8a96', '#d5dbe0', '#5d6771', '#e4574f', '#5bb56c', '#d6a62e', '#4d82db', '#a970cf', '#45adb9', '#ffffff']
function cells(text) {
  const esc = (c) => c.replace(/&/g, '&amp;').replace(/</g, '&lt;')
  let fg = 7, bg = 0, turned = false
  return text.replace(/\n+$/, '').split('\n').map((line) => line.split(/(\x1b\[[\d;]*m|\x0e|\x0f)/).map((part) => {
    const m = part.match(/^\x1b\[([\d;]*)m$/)
    if (!m) return part && part !== '\x0e' && part !== '\x0f' ? `<span style="color:${COLOURS[turned ? bg : fg]};background:${COLOURS[turned ? fg : bg]}">${esc(part)}</span>` : ''
    for (const n of m[1].split(';').map(Number)) {
      if (n === 0) [fg, bg, turned] = [7, 0, false]
      else if (n === 7) turned = true
      else if (n === 27) turned = false
      else if (n >= 30 && n < 38) fg = n - 30
      else if (n === 39) fg = 7
      else if (n >= 40 && n < 48) bg = n - 40
      else if (n === 49) bg = 0
      else if (n >= 90 && n < 98) fg = n - 82
      else if (n >= 100 && n < 108) bg = n - 92
    }
    return ''
  }).join('')).map((l) => `<div>${l}</div>`).join('')
}

async function terminal(browser, shot, theme) {
  const text = execFileSync(join(here, shot.terminal), [resolve(arg.proxer)], { encoding: 'utf8' })
  const page = await browser.newPage({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: 2 })
  await page.setContent(`<body style="margin:0;background:${theme === 'dark' ? '#0f1418' : '#e4eaec'}"><div id="t" style="display:inline-block;margin:16px;padding:10px;border-radius:8px;background:${COLOURS[0]};font:14px/18px 'DejaVu Sans Mono',monospace;white-space:pre">${cells(text)}</div>`)
  const b = await page.locator('#t').boundingBox()
  const clip = { x: 0, y: 0, width: b.width + 32, height: b.height + 32 }
  const png = await page.screenshot({ clip, fullPage: true })
  await page.close()
  await save(png, shot.name, theme, clip)
}

const tls = await front()
const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP ${HOST}:8443 127.0.0.1:${tls.address().port}`] })
let bad = 0
for (const shot of shots.filter((s) => s.terminal)) for (const theme of arg.theme ? [arg.theme] : ['light', 'dark']) {
  try { await terminal(browser, shot, theme) } catch (e) { bad++; console.log(`FAILED ${shot.name} ${theme}: ${e.message.split('\n')[0]}`) }
}
for (const scene of [...new Set(shots.filter((s) => !s.terminal).map((s) => s.scene ?? 'main'))]) {
  const d = await demo(scene)
  for (const shot of shots.filter((s) => !s.terminal && (s.scene ?? 'main') === scene)) for (const theme of arg.theme ? [arg.theme] : ['light', 'dark']) {
    try { await shoot(browser, d.url, shot, theme) } catch (e) { bad++; console.log(`FAILED ${shot.name} ${theme}: ${e.message.split('\n').slice(0, 3).join(' | ')}`) }
  }
  d.stop()
}
await browser.close()
process.exit(bad ? 1 : 0)
