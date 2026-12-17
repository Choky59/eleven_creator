// The bridge to Python: window.pywebview.api.<method>(...) returns a Promise with plain JSON.
// Every method answers {error: "..."} instead of throwing, so callers only check .error.
import { reactive } from 'vue'
import { lang } from './i18n'

export const store = reactive({
  ready: false,
  init: null,          // catalog, credentials, eleven, projects, lang
  project: null,       // the open film (project.json plus a few helpers)
  job: { running: false, progress: 0, message: '', log: [], error: null, name: null, items: [] },
  toast: null,
})

let readyPromise = null
function whenReady() {
  if (window.pywebview && window.pywebview.api) return Promise.resolve()
  if (!readyPromise) {
    readyPromise = new Promise((resolve) => window.addEventListener('pywebviewready', () => resolve(), { once: true }))
  }
  return readyPromise
}

export async function call(method, ...args) {
  await whenReady()
  const fn = window.pywebview.api[method]
  if (!fn) return { error: `The app has no method ${method}` }
  try {
    return await fn(...args)
  } catch (e) {
    return { error: String(e?.message || e) }
  }
}

export function notify(text, kind = 'info', undo = null) {
  store.toast = { text, kind, at: Date.now(), undo }
  setTimeout(() => { if (store.toast && Date.now() - store.toast.at > 5500) store.toast = null }, 6000)
}

// Calls a method that returns the film and keeps the store in sync; shows the error if any.
export async function act(method, ...args) {
  const r = await call(method, ...args)
  if (r && r.error) { notify(r.error, 'error'); return null }
  if (r && r.name && r.idea) store.project = r
  return r
}

// Starts a long task (Claude); when it finishes the film is reloaded.
export async function runJob(method, ...args) {
  const r = await call(method, ...args)
  if (r && r.error) { notify(r.error, 'error'); return false }
  store.job = { ...store.job, running: true, name: r.started, progress: 0, message: '…', error: null, log: [], items: [] }
  return true
}

window.__job = (state) => applyJob(state)
// Takes change in the background (ElevenLabs): patch them in place.
window.__take = ({ take, credits_spent }) => {
  if (!store.project) return
  store.project.takes[take.id] = take
  store.project.credits_spent = credits_spent
}

async function applyJob(state) {
  const wasRunning = store.job.running
  store.job = state
  if (wasRunning && !state.running) {
    const p = await call('project')
    if (p && !p.error) store.project = p
    if (state.error) notify(state.error, 'error')
    else notify(state.message || 'Done', 'ok')
  }
}

let polling = null
export function startPolling() {
  if (polling) return
  polling = setInterval(async () => {
    if (!store.job.running) return
    const s = await call('get_job')
    if (s && !s.error) applyJob(s)
  }, 800)
  // credits every minute
  setInterval(refreshCredits, 60000)
}

export async function refreshCredits(force = false) {
  const r = await call('credits', force)
  if (r && !r.error && store.init) store.init.eleven = r
}

export async function setLang(code) {
  lang.code = code
  await call('set_language', code)
}

export function mediaUrl(rel) {
  return store.project && rel ? store.project.media + rel.split('/').map(encodeURIComponent).join('/') : ''
}

export function takesFor(type, id, kind = null) {
  return Object.values(store.project?.takes || {}).filter((t) => t.target.type === type && t.target.id === id
    && (!kind || t.kind === kind)).sort((a, b) => a.created.localeCompare(b.created))
}

// ---- what a generation will cost, from what earlier ones really cost (Python learns the prices) ----
export function nearest(list, x) { return list.reduce((a, b) => (Math.abs(b - x) < Math.abs(a - x) ? b : a), list[0]) }

// The picture model used when none is picked: ChatGPT when it is the chosen maker, else ElevenLabs for that stage
export function defaultImageModel(stage) {
  const cat = store.init?.catalog?.image || {}
  if (store.init?.image_maker === 'chatgpt') return 'chatgpt-image'
  return Object.keys(cat).find((k) => cat[k].stage === stage && cat[k].provider !== 'chatgpt')
}

export function priceOf(kind, opts = {}) {
  const prices = store.project?.prices || {}
  const cat = store.init?.catalog || {}
  if (kind === 'image') {
    const m = cat.image?.[opts.model]
    if (m?.provider === 'chatgpt') return 0
    return prices[`image|${opts.model}|${m?.res}`] ?? null
  }
  if (kind === 'video') {
    const m = cat.video?.[opts.model]
    if (!m) return null
    const d = nearest(m.durations, opts.duration || 4)
    return prices[`video|${opts.model}|${opts.resolution || m.res}|${d}`] ?? null
  }
  if (kind === 'sfx') return prices[`sfx|${Math.round(opts.duration || 0)}`] ?? null
  if (kind === 'music') return prices[`music|${Math.round(opts.seconds || 0)}`] ?? null
  if (kind === 'speech') return Math.round((prices['tts|chars'] ?? prices['dialogue|chars'] ?? 1) * (opts.chars || 0))
  return null
}

// Sum of several; null when any of them is unknown yet.
export function sumPrices(list) {
  let total = 0
  for (const x of list) { if (x == null) return null; total += x }
  return total
}

// Asks before a batch that costs a lot of credits (over 3000, or over a quarter of what is left).
export function okToSpend(n, t) {
  const left = store.init?.eleven?.left
  if (n == null || left == null) return true
  if (n < 3000 && n < left / 4) return true
  return window.confirm(t('confirm.big', { n: n.toLocaleString(), left: left.toLocaleString() }))
}

export const shotsOf = () => (store.project?.script?.scenes || []).flatMap((sc) => sc.shots)
export const cardOf = (id) => (store.project?.cast || []).find((c) => c.id === id)
export const visibleTakes = (type, id, kind = null) => takesFor(type, id, kind).filter((x) => !x.hidden)

// False when the film is set to "No dialogue" in Idea & look (nobody speaks, no voices to choose).
export const talks = () => store.project?.idea?.dialogue !== false

// The take id of a shot's start picture: a continuous shot starts on the end picture of the shot before.
export function shotStart(s) {
  const continuous = s.cut === 'continuous' || (!s.cut && s.continue_prev)
  if (!continuous) return s.frame
  const all = shotsOf(); const i = all.findIndex((x) => x.id === s.id)
  return i > 0 ? all[i - 1].end_frame : null
}
