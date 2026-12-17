<script setup>
// The animatic: the storyboard played as a film before any video is made. Each shot shows its start picture and
// dissolves into its end picture over the shot's real length, with a simulated camera move (push in, pan, crane,
// orbit, crash zoom…), the cut between shots (hard cut, smash flash, whip blur, match dissolve) and the film's music.
// Shots that already have an approved video can play it instead.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { mediaUrl, shotStart, shotsOf, store } from '../api'
import { lang, t } from '../i18n'

const emit = defineEmits(['close'])
const p = computed(() => store.project)
const shots = computed(() => shotsOf())
const take = (tid) => (tid ? p.value.takes?.[tid] : null)
const file = (tid) => (take(tid)?.file ? mediaUrl(take(tid).file) : '')
const sceneOf = (s) => p.value.script.scenes.find((sc) => sc.shots.some((x) => x.id === s.id))
const useVideos = ref(true)

// ---- the clock: one time for the whole film
const starts = computed(() => { let a = 0; return shots.value.map((s) => { const x = a; a += Number(s.duration) || 4; return x }) })
const total = computed(() => shots.value.reduce((a, s) => a + (Number(s.duration) || 4), 0))
const time = ref(0)
const playing = ref(false)
const index = computed(() => { let k = 0; starts.value.forEach((st, i) => { if (time.value >= st) k = i }); return k })
const shot = computed(() => shots.value[index.value])
const progress = computed(() => shot.value ? Math.min(1, (time.value - starts.value[index.value]) / (Number(shot.value.duration) || 4)) : 0)

const startPic = computed(() => file(shot.value && shotStart(shot.value)))
const endPic = computed(() => file(shot.value && (shot.value.end_frame || shotStart(shot.value))))
const video = computed(() => (useVideos.value && shot.value ? file(shot.value.video) : ''))
const missing = computed(() => shots.value.filter((s) => !shotStart(s)).length)

// ---- simulated camera: scale, x/y in %, rotation in degrees, blur in px, as the shot goes from 0 to 1
const ease = (x) => x * x * (3 - 2 * x)
const lerp = (a, b, k) => a + (b - a) * k
const MOVES = {
  static: () => ({ s: 1.02 }),
  'slow push in': (k) => ({ s: lerp(1, 1.15, k) }),
  'pull out': (k) => ({ s: lerp(1.15, 1, k) }),
  'pan left': (k) => ({ s: 1.15, x: lerp(-6, 6, k) }),
  'pan right': (k) => ({ s: 1.15, x: lerp(6, -6, k) }),
  'tilt up': (k) => ({ s: 1.15, y: lerp(-6, 6, k) }),
  'tilt down': (k) => ({ s: 1.15, y: lerp(6, -6, k) }),
  tracking: (k) => ({ s: 1.12, x: lerp(5, -5, k) }),
  'steadicam follow': (k) => ({ s: lerp(1.1, 1.16, k), x: lerp(3, -3, k), r: Math.sin(k * 9) * 0.3 }),
  handheld: (k) => ({ s: 1.08, x: Math.sin(k * 23) * 0.6, y: Math.cos(k * 17) * 0.6, r: Math.sin(k * 11) * 0.4 }),
  orbit: (k) => ({ s: 1.14, x: lerp(7, -7, k), r: lerp(1, -1, k) }),
  'orbit 180': (k) => ({ s: 1.18, x: lerp(10, -10, k), r: lerp(2, -2, k) }),
  'crane up': (k) => ({ s: lerp(1.08, 1.16, k), y: lerp(7, -7, k) }),
  'crane down': (k) => ({ s: lerp(1.16, 1.08, k), y: lerp(-7, 7, k) }),
  'drone reveal': (k) => ({ s: lerp(1.4, 1, k), y: lerp(5, 0, k) }),
  'fpv dive': (k) => ({ s: lerp(1, 1.5, k * k), y: lerp(-5, 5, k), r: Math.sin(k * 6) * 2 }),
  'crash zoom': (k) => ({ s: k < 0.25 ? lerp(1, 1.6, ease(k / 0.25)) : 1.6 }),
  'dolly zoom': (k) => ({ s: lerp(1.25, 1, k), b: 0 }),
  'whip pan': (k) => ({ s: 1.1, x: k > 0.8 ? lerp(0, -30, (k - 0.8) / 0.2) : 0, b: k > 0.8 ? 6 : 0 }),
  'rack focus': (k) => ({ s: 1.05, b: k < 0.5 ? lerp(4, 0, k * 2) : 0 }),
  snorricam: (k) => ({ s: 1.2, r: Math.sin(k * 8) * 1.5 }),
  'bullet time': (k) => ({ s: 1.12, x: lerp(8, -8, k), r: lerp(-1, 1, k) }),
  'barrel roll': (k) => ({ s: 1.3, r: lerp(0, 25, ease(k)) }),
}
const cam = computed(() => {
  const f = MOVES[shot.value?.camera] || MOVES.static
  const sp = shot.value?.speed
  const k = sp === 'speed ramp' ? (progress.value < 0.5 ? progress.value * 0.4 : 0.2 + (progress.value - 0.5) * 1.6)
    : sp === 'slow motion' ? progress.value * 0.6 : progress.value
  const m = { s: 1, x: 0, y: 0, r: 0, b: 0, ...f(Math.min(1, k)) }
  return { transform: `translate(${m.x}%, ${m.y}%) scale(${m.s}) rotate(${m.r}deg)`, filter: m.b ? `blur(${m.b}px)` : 'none' }
})
// the end picture dissolves in over the second half, so the move reads as one shot
const endOpacity = computed(() => Math.max(0, Math.min(1, (progress.value - 0.35) / 0.55)))

// ---- the cut into this shot
const cut = computed(() => shot.value?.cut || 'cut')
const flash = ref('')
watch(index, (i, old) => {
  if (old == null || !playing.value) return
  flash.value = { smash: 'smash', whip: 'whip', match: 'match', continuous: 'match' }[cut.value] || ''
  setTimeout(() => { flash.value = '' }, cut.value === 'smash' ? 120 : 260)
})

// ---- music under the whole film
const music = computed(() => { const tid = p.value.sound?.['film:film']?.music; return file(tid) })
const audio = ref(null)
const vid = ref(null)
function syncAudio() { if (audio.value) { audio.value.currentTime = Math.min(time.value, (audio.value.duration || 1e9) - 0.05); playing.value ? audio.value.play().catch(() => {}) : audio.value.pause() } }

let raf = 0; let last = 0
function tick(now) {
  if (!playing.value) return
  time.value += last ? (now - last) / 1000 : 0
  last = now
  if (time.value >= total.value) { time.value = total.value; playing.value = false; audio.value?.pause(); return }
  raf = requestAnimationFrame(tick)
}
function play() { if (time.value >= total.value) time.value = 0; playing.value = true; last = 0; syncAudio(); raf = requestAnimationFrame(tick) }
function pause() { playing.value = false; cancelAnimationFrame(raf); audio.value?.pause() }
const toggle = () => (playing.value ? pause() : play())
function seek(sec) { time.value = Math.max(0, Math.min(total.value - 0.01, sec)); syncAudio() }
const go = (i) => seek(starts.value[Math.max(0, Math.min(shots.value.length - 1, i))] + 0.001)
watch(video, () => { if (vid.value) { vid.value.currentTime = Math.max(0, time.value - starts.value[index.value]); playing.value && vid.value.play().catch(() => {}) } }, { flush: 'post' })
watch(playing, (on) => { if (vid.value) on ? vid.value.play().catch(() => {}) : vid.value.pause() })

const tc = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
function key(e) {
  if (e.key === 'Escape') emit('close')
  else if (e.key === ' ') { e.preventDefault(); toggle() }
  else if (e.key === 'ArrowRight') go(index.value + 1)
  else if (e.key === 'ArrowLeft') go(time.value - starts.value[index.value] > 0.7 ? index.value : index.value - 1)
}
onMounted(() => { window.addEventListener('keydown', key); play() })
onBeforeUnmount(() => { window.removeEventListener('keydown', key); pause() })
const ratio = computed(() => (p.value.idea.aspect || '16:9').replace(':', ' / '))
</script>

<template>
  <div class="animatic" @click.self="emit('close')">
    <div class="frame">
      <div class="top small">
        <b>🎞 {{ t('anim.title') }}</b>
        <span class="muted">{{ t('anim.about') }}</span>
        <span class="spacer"></span>
        <label class="check"><input type="checkbox" v-model="useVideos" /> {{ t('anim.videos') }}</label>
        <button class="btn" @click="emit('close')">✕</button>
      </div>

      <div class="stage" :style="{ aspectRatio: ratio }" @click="toggle">
        <video v-if="video" ref="vid" :key="video" :src="video" muted playsinline class="layer"></video>
        <template v-else-if="startPic">
          <div class="cam" :style="cam">
            <img :src="startPic" class="layer" alt="" />
            <img v-if="endPic && endPic !== startPic" :src="endPic" class="layer" :style="{ opacity: endOpacity }" alt="" />
          </div>
        </template>
        <div v-else class="empty muted">{{ t('anim.nopic', { n: index + 1 }) }}</div>
        <div v-if="flash" class="flash" :class="flash"></div>
        <div class="hud small">
          <span class="pill">{{ t('anim.shot', { n: index + 1, of: shots.length }) }}</span>
          <span>{{ sceneOf(shot)?.title }}</span>
          <span class="muted">· {{ store.init.catalog.moves?.[shot.camera]?.[lang.code] || shot.camera }}</span>
        </div>
        <div v-if="shot.dialogue?.length" class="subs">
          <div v-for="(l, k) in shot.dialogue" :key="k"><b>{{ l.character }}:</b> {{ l.text.replace(/\[[^\]]*\]\s*/g, '') }}</div>
        </div>
        <div v-if="!playing" class="paused">▶</div>
      </div>

      <div class="strip">
        <button v-for="(s, i) in shots" :key="s.id" class="seg" :class="{ on: i === index, none: !shotStart(s) }"
                :style="{ flexGrow: Number(s.duration) || 4 }" :title="`${i + 1}. ${s.action}`" @click="go(i)">
          <img v-if="file(shotStart(s))" :src="file(shotStart(s))" alt="" />
          <span>{{ i + 1 }}</span>
          <i v-if="i === index" class="bar" :style="{ width: progress * 100 + '%' }"></i>
        </button>
      </div>

      <div class="controls">
        <button class="btn" @click="go(index - 1)">⏮</button>
        <button class="btn primary" @click="toggle">{{ playing ? '⏸ ' + t('anim.pause') : '▶ ' + t('anim.play') }}</button>
        <button class="btn" @click="go(index + 1)">⏭</button>
        <span class="small muted">{{ tc(time) }} / {{ tc(total) }}</span>
        <span class="spacer"></span>
        <span v-if="missing" class="small warn">⚠ {{ t('anim.missing', { n: missing }) }}</span>
        <span v-if="!music" class="small muted">♪ {{ t('anim.nomusic') }}</span>
        <span class="small muted">{{ t('anim.keys') }}</span>
      </div>
      <audio v-if="music" ref="audio" :src="music" preload="auto"></audio>
    </div>
  </div>
</template>

<style scoped>
.animatic { position: fixed; inset: 0; background: #000e; z-index: 50; display: grid; place-items: center; padding: 20px; }
.frame { width: min(1200px, 100%); display: flex; flex-direction: column; gap: 10px; }
.top, .controls { display: flex; align-items: center; gap: 10px; }
.spacer { flex: 1; }
.stage { position: relative; overflow: hidden; background: #000; border-radius: 10px; max-height: 70vh; margin: 0 auto; width: 100%; cursor: pointer; }
.cam { position: absolute; inset: 0; will-change: transform; }
.layer { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.empty { position: absolute; inset: 0; display: grid; place-items: center; text-align: center; padding: 20px; }
.flash { position: absolute; inset: 0; pointer-events: none; }
.flash.smash { background: #fff; animation: fade .12s ease-out forwards; }
.flash.whip { backdrop-filter: blur(14px); animation: fade .26s ease-out forwards; }
.flash.match { background: #000; animation: fade .26s ease-out forwards; }
@keyframes fade { from { opacity: 1; } to { opacity: 0; } }
.hud { position: absolute; left: 12px; top: 10px; display: flex; gap: 8px; align-items: center; background: #0009; padding: 4px 10px; border-radius: 999px; }
.subs { position: absolute; left: 0; right: 0; bottom: 22px; text-align: center; font-size: 17px; text-shadow: 0 1px 4px #000, 0 0 2px #000; padding: 0 40px; }
.paused { position: absolute; inset: 0; display: grid; place-items: center; font-size: 64px; color: #fffb; background: #0004; }
.strip { display: flex; gap: 3px; height: 54px; }
.seg { position: relative; flex-basis: 0; min-width: 18px; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; background: var(--bg); padding: 0; cursor: pointer; color: #fff; }
.seg img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .55; }
.seg span { position: relative; font-size: 11px; font-weight: 700; text-shadow: 0 1px 2px #000; }
.seg.on { border-color: var(--accent); }
.seg.on img { opacity: 1; }
.seg.none { border-style: dashed; }
.bar { position: absolute; left: 0; bottom: 0; height: 3px; background: var(--accent); }
.check { display: flex; align-items: center; gap: 6px; }
</style>
