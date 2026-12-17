<script setup>
// One take: the picture, video or sound, its status while ElevenLabs makes it, and the buttons to keep it,
// reject it, try again or (pictures) ask Claude to fix it. Used by every step and by the library.
import { computed, onBeforeUnmount, ref } from 'vue'
import { act, mediaUrl, notify, runJob, store } from '../api'
import { lang, num, t } from '../i18n'

const props = defineProps({
  take: Object,
  aspect: { type: String, default: '16:9' },
  fix: Boolean,          // show "Fix with Claude"
  check: Boolean,        // show the continuity supervisor
  endFrame: String,      // shot id: show "Use as last frame"
  isEnd: Boolean,
  final: Boolean,        // show "Make the final version" (approved draft videos)
  small: Boolean,
})
const emit = defineEmits(['open', 'final'])
const tk = computed(() => props.take)
const busy = computed(() => ['queued', 'running'].includes(tk.value.status))
const isAudio = computed(() => ['tts', 'dialogue', 'sfx', 'music'].includes(tk.value.kind))
const model = computed(() => {
  const c = store.init.catalog
  return c.image[tk.value.model]?.label || c.video[tk.value.model]?.label || tk.value.model || ''
})
const fixing = ref(false)
const complaint = ref('')
const now = ref(Date.now())
const timer = setInterval(() => { now.value = Date.now() }, 1000)
onBeforeUnmount(() => clearInterval(timer))
const elapsed = computed(() => {
  const s = Math.max(0, Math.round((now.value - new Date(tk.value.created.replace(' ', 'T')).getTime()) / 1000))
  return s < 3600 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : ''
})

async function verdict(v) {
  const before = tk.value.verdict
  const r = await act('set_verdict', tk.value.id, v)
  if (r && v === 'rejected') notify(t('take.rejected'), 'info', () => act('set_verdict', tk.value.id, before))
}
async function hide() {
  const id = tk.value.id
  const r = await act('delete_take', id)
  if (r) notify(t('take.hidden'), 'info', () => act('unhide_take', id))
}
const showIssues = ref(false)
const checking = ref(false)
async function doCheck() {
  checking.value = true
  await runJob('check_take', tk.value.id, lang.code)
  checking.value = false
  showIssues.value = true
}
async function fixIssue(i) { await runJob('fix_take', tk.value.id, `${i.problem} Fix: ${i.fix}`, lang.code) }
async function doFix() {
  if (await runJob('fix_take', tk.value.id, complaint.value, lang.code)) { fixing.value = false; complaint.value = '' }
}
</script>

<template>
  <div class="take" :class="[tk.verdict, tk.status, { small, audio: isAudio }]">
    <div v-if="!isAudio" class="media" :style="{ aspectRatio: aspect.replace(':', ' / ') }" @click="tk.file && emit('open', tk)">
      <img v-if="tk.kind === 'image' && tk.file" :src="mediaUrl(tk.file)" loading="lazy" />
      <video v-else-if="tk.kind === 'video' && tk.file" :src="mediaUrl(tk.file) + '#t=0.5'" muted loop playsinline preload="metadata"
             @mouseenter="$event.target.play()" @mouseleave="$event.target.pause()"></video>
      <div v-if="busy" class="over"><span class="spinner"></span><span>{{ t(tk.status === 'queued' ? 'take.queued' : 'take.running') }}</span><span class="small muted">{{ elapsed }}</span></div>
      <div v-else-if="tk.status === 'failed'" class="over bad"><b>{{ t('take.failed') }}</b><span class="small">{{ tk.error }}</span><span v-if="tk.free" class="small muted">{{ t('take.free') }}</span></div>
      <span v-if="tk.verdict === 'approved'" class="badge ok">✓ {{ t('take.approved') }}</span>
      <span v-if="isEnd" class="badge end">{{ t('take.end.on') }}</span>
    </div>
    <div v-else class="sound">
      <audio v-if="tk.file" :src="mediaUrl(tk.file)" controls preload="none"></audio>
      <div v-else-if="busy" class="row nowrap small"><span class="spinner"></span>{{ t(tk.status === 'queued' ? 'take.queued' : 'take.running') }}</div>
      <div v-else class="small bad">{{ tk.error }}</div>
      <span v-if="tk.verdict === 'approved'" class="pill ok">✓ {{ t('take.approved') }}</span>
    </div>

    <div class="meta small muted">
      <span v-if="tk.kind === 'image' || tk.kind === 'video'" class="pill" :class="tk.stage === 'final' ? 'accent' : ''">{{ t(tk.stage === 'final' ? 'take.final' : 'take.draft') }}</span>
      <span class="model">{{ model }}</span>
      <span class="spacer"></span>
      <span v-if="tk.model === 'chatgpt-image'">{{ t('take.chatgpt') }}</span>
      <span v-else-if="tk.cost != null">{{ t('take.cost', { n: num(tk.cost) }) }}</span>
      <span v-else-if="tk.estimated != null">{{ t('take.est', { n: num(tk.estimated) }) }}</span>
    </div>
    <div v-if="check && tk.check" class="check small" :class="tk.check.ok ? 'ok' : 'warn'" @click="showIssues = !showIssues">
      <span>{{ tk.check.ok ? '✓ ' + t('take.check.ok') : '⚠ ' + t('take.check.bad', { n: tk.check.issues.length }) }}</span>
      <span v-if="tk.check.issues.length" class="muted">{{ showIssues ? '▴' : '▾' }}</span>
    </div>
    <div v-if="check && tk.check && showIssues && tk.check.issues.length" class="issues small">
      <div v-for="(i, k) in tk.check.issues" :key="k" class="issue" :class="i.severity">
        <span>{{ i.problem }}</span>
        <button class="btn" :disabled="store.job.running" @click="fixIssue(i)">✨ {{ t('take.check.fix') }}</button>
      </div>
    </div>
    <div v-if="tk.notes?.length" class="notes small muted">ⓘ {{ tk.notes.join(' ') }}</div>

    <div class="acts">
      <template v-if="tk.status === 'ready'">
        <button class="btn ok-btn" :class="{ on: tk.verdict === 'approved' }" :title="t('take.approve')" @click="verdict(tk.verdict === 'approved' ? null : 'approved')">✓ <span v-if="!small">{{ t('take.approve') }}</span></button>
        <button class="btn" :class="{ on: tk.verdict === 'rejected' }" :title="t('take.reject')" @click="verdict(tk.verdict === 'rejected' ? null : 'rejected')">✕</button>
        <button v-if="fix" class="btn" :title="t('take.fix')" @click="fixing = !fixing">✨</button>
        <button v-if="check" class="btn" :class="{ on: tk.check }" :disabled="checking || store.job.running" :title="t('take.check')" @click="doCheck">🔍</button>
        <button v-if="endFrame" class="btn" :class="{ on: isEnd }" :title="t('take.end')" @click="act('set_end_frame', endFrame, isEnd ? null : tk.id)">⇥</button>
      </template>
      <button v-if="tk.status === 'failed'" class="btn" @click="act('retry_take', tk.id)">↻ {{ t('take.retry') }}</button>
      <span class="spacer"></span>
      <button v-if="!busy" class="link muted" :title="t('take.hide')" @click="hide">🗑</button>
    </div>
    <button v-if="final && tk.verdict === 'approved' && tk.stage === 'draft'" class="btn primary wide" @click="$emit('final', tk)">★ {{ t('take.makefinal') }}</button>
    <div v-if="fixing" class="fixbox">
      <input v-model="complaint" :placeholder="t('take.fix.ph')" @keyup.enter="doFix" />
      <button class="btn primary" :disabled="store.job.running" @click="doFix">{{ t('take.fix.go') }}</button>
    </div>
  </div>
</template>

<style scoped>
.take { background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 6px; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.take.approved { border-color: var(--ok); box-shadow: 0 0 0 1px var(--ok) inset; }
.take.rejected { opacity: .45; }
.media { position: relative; border-radius: 6px; overflow: hidden; background: #000; cursor: zoom-in; max-height: 340px; }
.media img, .media video { width: 100%; height: 100%; object-fit: contain; display: block; }
.over { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; text-align: center; padding: 10px; background: var(--panel2); }
.over.bad { color: var(--bad); }
.badge { position: absolute; top: 6px; left: 6px; font-size: 11px; padding: 2px 8px; border-radius: 999px; background: #000c; }
.badge.ok { color: var(--ok); }
.badge.end { left: auto; right: 6px; color: var(--accent2); }
.sound { display: flex; flex-direction: column; gap: 6px; }
.sound audio { width: 100%; height: 34px; }
.meta { display: flex; align-items: center; gap: 6px; }
.model { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.notes { line-height: 1.35; }
.acts { display: flex; gap: 4px; align-items: center; }
.acts .btn { padding: 4px 9px; font-size: 13px; }
.acts .btn.on { border-color: var(--accent); color: var(--accent); }
.ok-btn.on { border-color: var(--ok) !important; color: var(--ok) !important; }
.wide { width: 100%; }
.fixbox { display: flex; gap: 6px; }
.check { display: flex; justify-content: space-between; gap: 6px; padding: 3px 7px; border-radius: 6px; cursor: pointer; background: var(--panel2); }
.check.ok { color: var(--ok); }
.check.warn { color: var(--accent); }
.issues { display: flex; flex-direction: column; gap: 4px; }
.issue { display: flex; flex-direction: column; gap: 4px; padding: 5px 7px; border-left: 2px solid var(--line); background: var(--panel2); border-radius: 4px; line-height: 1.35; }
.issue.high { border-left-color: var(--accent); }
.issue .btn { align-self: flex-start; padding: 2px 8px; font-size: 12px; }
.fixbox input { flex: 1; min-width: 0; }
.small .acts .btn { padding: 3px 7px; }
</style>
