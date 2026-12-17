<script setup>
// The progress card shared by every long step (import, shots, tagging, building the cut, Resolve, QC):
// a ring, the percent, "N of M <unit> processed", Ready / Processing / Queued tiles, the item being worked on,
// what was skipped, the queue and the technical log. Steps without per-item rows just show the ring and bar.
import { computed } from 'vue'
import { store } from '../api'
import Tiles from './Tiles.vue'
import StatusIcon from './StatusIcon.vue'

const props = defineProps({
  name: String,            // the job name this card belongs to
  title: String,           // while running
  doneTitle: String,       // when finished
  subtitle: String,
  unit: { type: String, default: 'items' },
  queueTitle: { type: String, default: 'Queue' },
  skippedText: { type: String, default: 'skipped' },
  icon: { type: String, default: 'video' }, // video | scissors | tag | send | check
})
const job = computed(() => store.job)
const items = computed(() => job.value.items || [])
const running = computed(() => job.value.running)
const pct = computed(() => Math.round((job.value.progress || 0) * 100))
const n = (st) => items.value.filter((x) => x.status === st).length
const skipped = computed(() => items.value.filter((x) => x.status === 'skipped'))
const current = computed(() => items.value.find((x) => x.status === 'processing'))
const tiles = computed(() => [
  { value: n('ready'), label: 'Ready', tone: 'ok' },
  { value: n('processing'), label: 'Processing', tone: 'accent' },
  { value: n('queued'), label: 'Queued', tone: '' },
  ...(skipped.value.length ? [{ value: skipped.value.length, label: 'Skipped', tone: 'warn' }] : []),
])
const STATUS = { ready: 'Ready', processing: 'Processing', queued: 'Queued', skipped: 'Skipped' }
const R = 34, C = 2 * Math.PI * R
</script>

<template>
  <section class="jobcard card">
    <div class="ring">
      <svg viewBox="0 0 80 80" width="80" height="80" class="ring-svg">
        <circle cx="40" cy="40" :r="R" class="track" />
        <circle cx="40" cy="40" :r="R" class="arc" :class="{ err: job.error && !running }"
                :stroke-dasharray="C" :stroke-dashoffset="C * (1 - Math.max(pct, running ? 4 : 0) / 100)" />
      </svg>
      <span class="ico" :class="{ done: !running && !job.error, err: job.error && !running }">
        <svg v-if="!running && !job.error" viewBox="0 0 24 24" width="28" height="28"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <svg v-else-if="!running" viewBox="0 0 24 24" width="28" height="28"><path d="M12 7v6M12 16.5v.5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>
        <svg v-else-if="icon === 'scissors'" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="6.5" cy="7" r="2.5"/><circle cx="6.5" cy="17" r="2.5"/><path d="M8.6 8.4L19 16M8.6 15.6L19 8"/></svg>
        <svg v-else-if="icon === 'tag'" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3.5 12.2V4.5h7.7l9.3 9.3-7.7 7.7z"/><circle cx="8" cy="9" r="1.4" fill="currentColor"/></svg>
        <svg v-else-if="icon === 'send'" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M4 12l16-8-6 16-3-6z"/></svg>
        <svg v-else-if="icon === 'check'" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 12.3l2.7 2.7L16 9.7"/></svg>
        <svg v-else viewBox="0 0 24 24" width="26" height="26"><rect x="3" y="5" width="18" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M10 9.2v5.6l4.6-2.8z" fill="currentColor"/></svg>
      </span>
    </div>
    <h2 class="title">{{ running ? title : job.error ? 'Something went wrong' : doneTitle }}</h2>
    <p class="muted center">{{ running ? subtitle : job.error || job.message }}</p>

    <div class="prog">
      <div class="row nowrap"><b>{{ running ? job.message : 'Finished' }}</b><span class="spacer"></span><b class="pct">{{ pct }}%</b></div>
      <div class="bigbar"><div :style="{ width: pct + '%' }"></div></div>
      <div v-if="items.length" class="row nowrap muted small">
        <span>{{ n('ready') + skipped.length }} of {{ items.length }} {{ unit }} processed</span><span class="spacer"></span>
        <span>{{ running ? 'In progress' : job.error ? 'Stopped' : 'Finished' }}</span>
      </div>
    </div>

    <template v-if="items.length">
      <Tiles :tiles="tiles" />
      <div v-if="current && running" class="now">
        <span class="spinner"></span>
        <div class="grow"><b>{{ current.name }}</b><div class="small muted">{{ current.detail }}</div></div>
        <span class="accent small">Processing</span>
      </div>
      <div v-if="skipped.length" class="skip small">
        <StatusIcon status="skipped" /> {{ skipped.length }} {{ unit }} {{ skippedText }}
      </div>
    </template>
  </section>

  <template v-if="items.length">
    <h2 class="section">{{ queueTitle }}</h2>
    <div class="queue">
      <div v-for="(it, i) in items" :key="i" class="qrow" :class="it.status">
        <span class="qname">{{ it.name }}</span>
        <span v-if="it.detail && it.status !== 'processing'" class="qdetail muted small" :title="it.detail">{{ it.detail }}</span>
        <span class="spacer"></span>
        <span class="qst"><StatusIcon :status="it.status" />{{ STATUS[it.status] }}</span>
      </div>
    </div>
  </template>
  <details class="logs">
    <summary>Technical logs</summary>
    <pre>{{ job.log.join('\n') || 'No log yet.' }}</pre>
  </details>
</template>

<style scoped>
.jobcard { max-width: 820px; padding: 28px 24px 20px; display: flex; flex-direction: column; }
.ring { position: relative; width: 80px; height: 80px; margin: 0 auto 10px; }
.ring-svg { transform: rotate(-90deg); }
.track { fill: none; stroke: var(--line); stroke-width: 5; }
.arc { fill: none; stroke: var(--accent); stroke-width: 5; stroke-linecap: round; transition: stroke-dashoffset .4s; }
.arc.err { stroke: var(--bad); }
.ico { position: absolute; inset: 0; display: grid; place-items: center; color: var(--accent); }
.ico.done { color: var(--ok); } .ico.err { color: var(--bad); }
.title { text-align: center; font-size: 20px; margin: 6px 0 4px; }
.center { text-align: center; margin-bottom: 22px; max-width: 640px; align-self: center; }
.prog { border-bottom: 1px solid var(--line); padding-bottom: 16px; margin-bottom: 16px; }
.pct { color: var(--accent); font-size: 17px; }
.bigbar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; margin: 10px 0 8px; }
.bigbar > div { height: 100%; background: var(--accent); border-radius: 4px; transition: width .4s; }
.now { display: flex; align-items: center; gap: 12px; margin-top: 16px; }
.grow { flex: 1; min-width: 0; }
.skip { display: flex; align-items: center; gap: 8px; color: var(--warn); margin-top: 12px; }
.queue { display: flex; flex-direction: column; gap: 6px; max-width: 820px; max-height: 320px; overflow-y: auto; }
.qrow { display: flex; align-items: center; gap: 12px; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 10px 14px; }
.qname { font-weight: 500; white-space: nowrap; }
.qdetail { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.qst { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); white-space: nowrap; }
.qrow.ready .qst { color: var(--ok); } .qrow.processing .qst { color: var(--accent); } .qrow.skipped .qst { color: var(--warn); }
.logs { max-width: 820px; margin-top: 14px; }
.logs summary { cursor: pointer; font-weight: 500; color: var(--muted); }
.logs pre { background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 10px; font-size: 12px; max-height: 220px; overflow: auto; white-space: pre-wrap; color: var(--muted); }
</style>
