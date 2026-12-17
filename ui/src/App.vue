<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { call, store, startPolling, setLang, notify } from './api'
import { lang, num, t } from './i18n'
import Projects from './views/Projects.vue'
import Idea from './views/Idea.vue'
import Soon from './views/Soon.vue'

const p = computed(() => store.project)
const takes = computed(() => Object.values(p.value?.takes || {}))
const approved = (kind) => takes.value.some((x) => x.kind === kind && x.verdict === 'approved')
const nShots = computed(() => (p.value?.script?.scenes || []).reduce((a, s) => a + s.shots.length, 0))

// Each step: whether it can be opened yet and a short status for the side menu
const steps = computed(() => [
  { n: 1, key: 'idea', view: Idea, ok: true, status: p.value?.idea?.text ? '✓' : '' },
  { n: 2, key: 'script', view: Soon, ok: !!p.value?.idea?.text, status: nShots.value ? `${nShots.value}` : '' },
  { n: 3, key: 'cast', view: Soon, ok: !!p.value?.script, status: p.value?.cast?.length ? `${p.value.cast.length}` : '' },
  { n: 4, key: 'board', view: Soon, ok: !!p.value?.script, status: '' },
  { n: 5, key: 'animate', view: Soon, ok: approved('image'), status: '' },
  { n: 6, key: 'sound', view: Soon, ok: !!p.value?.script, status: '' },
  { n: 7, key: 'edit', view: Soon, ok: approved('video'), status: '' },
  { n: 8, key: 'export', view: Soon, ok: !!p.value?.edit, status: p.value?.export ? '✓' : '' },
  { n: 9, key: 'qc', view: Soon, ok: !!p.value?.export, status: '' },
])

const current = ref(1)
const step = computed(() => steps.value.find((s) => s.n === current.value))
const prev = computed(() => steps.value.find((s) => s.n === current.value - 1))
const next = computed(() => steps.value.find((s) => s.n === current.value + 1))

function go(n) {
  const s = steps.value.find((x) => x.n === n)
  if (!s || !s.ok) return
  current.value = n
  call('set_step', n)
}
watch(() => store.project?.name, () => { current.value = Math.min(store.project?.step || 1, steps.value.length) })

onMounted(async () => {
  const r = await call('init')
  if (!r.error) {
    store.init = r
    if (r.lang) lang.code = r.lang
    if (r.project) store.project = r.project
  } else notify(r.error, 'error')
  const j = await call('get_job')
  if (j && !j.error && j.name) store.job = j
  store.ready = true
  startPolling()
})

async function closeProject() {
  const r = await call('close_project')
  store.project = null
  if (!r.error) store.init.projects = r.projects
}

const el = computed(() => store.init?.eleven || {})
</script>

<template>
  <div class="app">
    <aside class="side">
      <div class="brand">
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1m1 2v2h2V7zm0 4v2h2v-2zm0 4v2h2v-2zm12-8v2h2V7zm0 4v2h2v-2zm0 4v2h2v-2zM9 8v8l6-4z"/></svg>
        <span>{{ t('app.name') }}</span>
        <span class="spacer"></span>
        <div class="langs">
          <button :class="{ on: lang.code === 'en' }" @click="setLang('en')">EN</button>
          <button :class="{ on: lang.code === 'es' }" @click="setLang('es')">ES</button>
        </div>
      </div>
      <template v-if="p">
        <div class="proj">
          <div class="proj-name" :title="p.dir">{{ p.script?.title || p.name }}</div>
          <button class="link" @click="closeProject">{{ t('change') }}</button>
        </div>
        <nav>
          <button v-for="s in steps" :key="s.n" class="step" :class="{ on: current === s.n, off: !s.ok }"
                  :disabled="!s.ok" @click="go(s.n)">
            <span class="num">{{ s.n }}</span>
            <span class="t">{{ t('s.' + s.key) }}</span>
            <span class="st">{{ s.status }}</span>
          </button>
        </nav>
      </template>
      <div class="usage">
        <div v-if="el.ok" class="credits" :title="el.tier">
          <div class="row nowrap"><span class="dot ok"></span><b>{{ t('credits.left', { n: num(el.left) }) }}</b></div>
          <div class="meter"><div :style="{ width: (100 * el.left / (el.limit || 1)).toFixed(1) + '%' }"></div></div>
          <div v-if="p" class="small muted">{{ t('credits.film', { n: num(p.credits_spent) }) }}</div>
        </div>
        <div v-else class="row nowrap small warn"><span class="dot warn"></span>{{ t('credits.nokey') }}</div>
        <div v-if="p && p.usage?.calls" class="small muted">{{ t('claude.spent', { n: p.claude_usd.toFixed(2) }) }}</div>
      </div>
    </aside>

    <main class="main">
      <div v-if="store.job.running || (store.job.error && store.job.name)" class="jobbar" :class="{ err: store.job.error && !store.job.running }">
        <div class="jobtxt"><b>{{ store.job.name }}</b> — {{ store.job.error || store.job.message }}</div>
        <div v-if="store.job.running" class="bar"><div :style="{ width: (store.job.progress * 100).toFixed(1) + '%' }"></div></div>
      </div>
      <div class="content">
        <div v-if="!store.ready" class="muted">{{ t('loading') }}</div>
        <Projects v-else-if="!p" />
        <component v-else :is="step.view" :step="step.key" @go="go" />
      </div>
      <footer v-if="p" class="foot">
        <button class="btn" :disabled="!prev" @click="go(current - 1)">← {{ prev ? t('s.' + prev.key) : t('back') }}</button>
        <span class="spacer"></span>
        <span class="muted small">{{ t('step_of', { n: current, total: steps.length }) }}</span>
        <span class="spacer"></span>
        <span v-if="next && !next.ok" class="muted small">{{ t('w.' + next.key) }}</span>
        <span v-else-if="next && store.job.running" class="muted small">{{ t('wait_for', { name: store.job.name }) }}</span>
        <button v-if="next" class="btn primary" :disabled="!next.ok || store.job.running" @click="go(next.n)">{{ t('next') }}: {{ t('s.' + next.key) }} →</button>
        <span v-else class="ok small">{{ t('last_step') }}</span>
      </footer>
    </main>

    <div v-if="store.toast" class="toast" :class="store.toast.kind" @click="store.toast = null">
      {{ store.toast.text }}
      <button v-if="store.toast.undo" class="link" @click.stop="store.toast.undo(); store.toast = null">{{ t('undo') }}</button>
    </div>
  </div>
</template>

<style scoped>
.langs { display: flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
.langs button { background: none; border: 0; color: var(--muted); font-size: 11px; padding: 3px 7px; cursor: pointer; }
.langs button.on { background: var(--accent); color: #111; font-weight: 700; }
.credits { display: flex; flex-direction: column; gap: 5px; }
.meter { height: 5px; background: var(--line); border-radius: 3px; overflow: hidden; }
.meter > div { height: 100%; background: linear-gradient(90deg, var(--accent2), var(--accent)); }
.dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; display: inline-block; }
.dot.ok { color: var(--ok); } .dot.warn { color: var(--warn); }
.usage { display: flex; flex-direction: column; gap: 6px; }
.toast .link { margin-left: 10px; font-size: 13px; }
</style>
