<script setup>
// Step 7: the film in order with the kept takes. Play it all (pictures and sound on one clock), trim each shot,
// move shots, pick another take.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { shotStart, act, call, mediaUrl, store, visibleTakes } from '../api'
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'

const p = computed(() => store.project)
const tl = ref({ clips: [], audio: [], length: 0 })
const sel = ref(0)
async function load() { const r = await call('timeline'); if (!r.error) tl.value = r }
watch(() => [store.project?.takes, store.project?.script], load, { deep: true, immediate: true })

const shotOf = (id) => (p.value.script?.scenes || []).flatMap((s) => s.shots).find((s) => s.id === id)
const clip = computed(() => tl.value.clips[sel.value])
const shot = computed(() => clip.value && shotOf(clip.value.shot))
const videoTakes = computed(() => (shot.value ? visibleTakes('shot', shot.value.id, 'video').filter((x) => x.status === 'ready') : []))
const thumb = (c) => {
  const s = shotOf(c.shot)
  const f = s && p.value.takes[shotStart(s)]
  return f?.file ? mediaUrl(f.file) : (c.kind === 'still' ? mediaUrl(c.file) : '')
}
const fmt = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`
const tiles = computed(() => [
  { value: fmt(tl.value.length), label: t('ed.length') },
  { value: tl.value.clips.filter((c) => c.kind === 'video').length, label: t('ed.video'), tone: 'ok' },
  { value: tl.value.clips.filter((c) => c.kind === 'still').length, label: t('ed.still'), tone: 'warn' },
  { value: tl.value.clips.filter((c) => c.kind === 'missing').length, label: t('ed.missing'), tone: 'bad' },
  { value: tl.value.audio.length, label: t('ed.sounds', { n: '' }).trim() },
])

// ---- playing the whole film ----
const playing = ref(false)
const now = ref(0)
const vid = ref(null)
let raf = 0, t0 = 0, sounds = [], shown = -1
// Shows a video clip in the viewer from `offset` seconds into the shot. The src is set here only (not bound in
// the template): rebinding it made the browser reload the file and stop on its first frame.
function showClip(c, offset = 0) {
  const v = vid.value
  if (!v || c?.kind !== 'video') return
  const url = mediaUrl(c.file)
  const go = () => { v.currentTime = (c.in || 0) + Math.max(0, offset); v.play().catch(() => {}) }
  if (v.getAttribute('src') !== url) {
    v.setAttribute('src', url)
    v.addEventListener('loadedmetadata', go, { once: true })
    v.load()
  } else go()
}
// while the film is not playing, the selected shot plays on a loop between its in and out points
function loopPreview() {
  const c = clip.value; const v = vid.value
  if (playing.value || !c || c.kind !== 'video' || !v) return
  if (v.currentTime >= (c.in || 0) + c.length || v.ended) { v.currentTime = c.in || 0; v.play().catch(() => {}) }
}
// restart only when the shot, its file or its in point changes (the timeline reloads on every take update)
watch(() => clip.value && `${clip.value.shot}|${clip.value.file}|${clip.value.in}`, () => { if (!playing.value) showClip(clip.value, 0) }, { flush: 'post' })
function stop() {
  playing.value = false
  cancelAnimationFrame(raf)
  sounds.forEach((s) => s.a.pause())
  sounds = []
  shown = -1
}
function play(from = 0) {
  stop()
  playing.value = true
  sounds = tl.value.audio.map((e) => ({ e, a: new Audio(mediaUrl(e.file)), on: false }))
  sounds.forEach((s) => { s.a.volume = { dialogue: 1, sfx: 0.5, ambience: 0.18, music: 0.25 }[s.e.bus] })
  t0 = performance.now() - from * 1000
  const tick = () => {
    const tt = (performance.now() - t0) / 1000
    now.value = tt
    if (tt >= tl.value.length) return stop()
    const i = tl.value.clips.findIndex((c) => tt >= c.start && tt < c.start + c.length)
    if (i !== shown && i >= 0) {
      shown = i
      sel.value = i
      const c = tl.value.clips[i]
      if (c.kind === 'video') showClip(c, tt - c.start)
    }
    for (const s of sounds) {
      const end = s.e.start + (s.e.length || 9999)
      if (!s.on && tt >= s.e.start && tt < end) {
        s.on = true
        s.a.currentTime = tt - s.e.start
        s.a.loop = !!s.e.loop
        s.a.play().catch(() => {})
      } else if (s.on && tt >= end) { s.a.pause(); s.on = false }
    }
    raf = requestAnimationFrame(tick)
  }
  raf = requestAnimationFrame(tick)
}
onBeforeUnmount(stop)
const progress = computed(() => (tl.value.length ? (100 * now.value) / tl.value.length : 0))

function seek(e) {
  const r = e.currentTarget.getBoundingClientRect()
  const tt = ((e.clientX - r.left) / r.width) * tl.value.length
  play(Math.max(0, tt))
}
const setIn = (v) => act('set_trim', shot.value.id, Number(v), null)
const setLen = (v) => act('set_trim', shot.value.id, shot.value.trim_in || 0, Number(v))
const maxIn = computed(() => {
  const v = p.value.takes[clip.value?.take]
  const len = v?.settings?.duration || 8
  return Math.max(0, len - (shot.value?.duration || 0))
})
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('ed.title')" :subtitle="t('ed.sub')">
      <label class="check"><input type="checkbox" :checked="(p.edit || {}).title_card !== false" @change="act('edit_settings', { title_card: $event.target.checked })" /> {{ t('ed.titlecard') }}</label>
    </PageHeader>
    <Tiles :tiles="tiles" />

    <div class="card viewer">
      <div class="screen" :style="{ aspectRatio: p.idea.aspect.replace(':', ' / ') }">
        <video v-show="clip?.kind === 'video'" ref="vid" muted playsinline @timeupdate="loopPreview" @ended="loopPreview"></video>
        <img v-if="clip?.kind === 'still'" :src="mediaUrl(clip.file)" class="kb" :key="clip.shot + playing" />
        <div v-if="clip?.kind === 'missing'" class="miss">{{ t('ed.missing') }}</div>
        <div v-if="sel === 0 && (p.edit || {}).title_card !== false && p.script?.title" class="titlecard">{{ p.script.title }}</div>
      </div>
      <div class="controls">
        <button class="btn primary" @click="playing ? stop() : play(clip?.start || 0)">{{ playing ? '■ ' + t('ed.stop') : '▶ ' + t('ed.play') }}</button>
        <span class="small muted">{{ fmt(now) }} / {{ fmt(tl.length) }}</span>
      </div>
    </div>

    <div class="strip" @click.self="seek">
      <button v-for="(c, i) in tl.clips" :key="c.shot" class="clip" :class="[c.kind, { on: i === sel }]"
              :style="{ flexGrow: c.length }" @click="sel = i; !playing || play(c.start)">
        <img v-if="thumb(c)" :src="thumb(c)" />
        <span class="n">{{ i + 1 }}</span><span class="d">{{ c.length }}s</span>
      </button>
      <div class="head" :style="{ left: progress + '%' }"></div>
    </div>
    <div class="small muted">{{ t('ed.legend') }}</div>

    <div v-if="shot" class="card detail">
      <div class="row nowrap"><b>{{ t('sc.shot', { n: sel + 1 }) }}</b><span class="muted small">{{ shot.action }}</span><span class="spacer"></span>
        <button class="btn" @click="act('move_shot', shot.id, -1)">◀</button><button class="btn" @click="act('move_shot', shot.id, 1)">▶</button></div>
      <div class="two">
        <label>{{ t('ed.dur') }}: <b>{{ shot.duration }} s</b><input type="range" min="1" max="10" step="0.25" :value="shot.duration" @change="setLen($event.target.value)" /></label>
        <label v-if="clip.kind === 'video'">{{ t('ed.in') }}: <b>{{ (shot.trim_in || 0).toFixed(2) }} s</b><input type="range" min="0" :max="maxIn" step="0.05" :value="shot.trim_in || 0" @change="setIn($event.target.value)" /></label>
      </div>
      <div v-if="videoTakes.length > 1" class="picks">
        <span class="small muted">{{ t('ed.pick') }}:</span>
        <button v-for="tk in videoTakes" :key="tk.id" class="pick" :class="{ on: tk.id === clip.take }" @click="act('set_verdict', tk.id, 'approved')">
          <video :src="mediaUrl(tk.file) + '#t=0.5'" muted preload="metadata"></video><span class="pill" :class="tk.stage === 'final' ? 'accent' : ''">{{ t(tk.stage === 'final' ? 'take.final' : 'take.draft') }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.wide { max-width: 1250px; }
.check { display: flex; gap: 6px; align-items: center; font-size: 13px; }
.viewer { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.screen { position: relative; background: #000; border-radius: 8px; overflow: hidden; max-height: 44vh; max-width: 100%; height: 44vh; }
.screen video, .screen img { width: 100%; height: 100%; object-fit: cover; display: block; }
.kb { animation: kb 8s linear forwards; }
@keyframes kb { from { transform: scale(1); } to { transform: scale(1.08); } }
.miss { position: absolute; inset: 0; display: grid; place-items: center; color: var(--bad); }
.titlecard { position: absolute; left: 0; right: 0; bottom: 22%; text-align: center; font-size: 34px; font-weight: 700; text-shadow: 0 2px 8px #000; pointer-events: none; }
.controls { display: flex; gap: 12px; align-items: center; }
.strip { position: relative; display: flex; gap: 3px; height: 74px; background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 6px; cursor: pointer; }
.clip { position: relative; min-width: 24px; flex-basis: 0; border-radius: 6px; overflow: hidden; border: 2px solid transparent; padding: 0; cursor: pointer; background: var(--panel2); }
.clip img { width: 100%; height: 100%; object-fit: cover; opacity: .75; }
.clip.video { border-bottom: 4px solid var(--accent2); }
.clip.still { border-bottom: 4px solid var(--warn); }
.clip.missing { border-bottom: 4px solid var(--bad); }
.clip.on { border-color: var(--accent); }
.clip .n { position: absolute; top: 2px; left: 4px; font-size: 11px; font-weight: 700; text-shadow: 0 1px 3px #000; }
.clip .d { position: absolute; bottom: 2px; right: 4px; font-size: 10px; text-shadow: 0 1px 3px #000; }
.head { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--accent); pointer-events: none; }
.detail { display: flex; flex-direction: column; gap: 10px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.two label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.picks { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.pick { position: relative; width: 160px; aspect-ratio: 16 / 9; padding: 0; border: 2px solid var(--line); border-radius: 6px; overflow: hidden; background: #000; cursor: pointer; }
.pick.on { border-color: var(--ok); }
.pick video { width: 100%; height: 100%; object-fit: cover; }
.pick .pill { position: absolute; bottom: 4px; left: 4px; }
</style>
