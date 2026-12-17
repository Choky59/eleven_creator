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
