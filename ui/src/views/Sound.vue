<script setup>
// Step 6: dialogue, the effect of each shot, the background of each scene and the film's music.
import { computed, ref } from 'vue'
import { act, cardOf, okToSpend, priceOf, shotsOf, store, sumPrices, visibleTakes } from '../api'
import { num, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import TakeCard from '../components/TakeCard.vue'
import Optimize from '../components/Optimize.vue'

const emit = defineEmits(['go'])
const p = computed(() => store.project)
const shots = computed(() => shotsOf())
const filmLen = computed(() => shots.value.reduce((a, s) => a + Number(s.duration), 0))
const byLabel = (type, id, label) => visibleTakes(type, id).filter((x) => x.label === label)
const noVoice = computed(() => {
  const ids = new Set(shots.value.flatMap((s) => s.dialogue.map((d) => d.character)))
  return [...ids].map(cardOf).filter((c) => c && !c.voice)
})
const defaultMusic = computed(() => {
  const moods = (p.value.script?.scenes || []).map((s) => s.music).filter(Boolean)
  return `Instrumental film score. ${moods.length ? moods.join('; then ') : 'cinematic score that fits the story'}. Clean ending, no vocals.`
})
const musicPrompt = ref(p.value.music_prompt || defaultMusic.value)
const fmt = (s) => (s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`)
const est = (n) => (n != null ? t('take.est', { n: num(n) }) : t('cost.unknown'))
const missingCost = computed(() => {
  const list = []
  for (const s of shots.value) {
    if (s.dialogue.length && !byLabel('shot', s.id, 'dialogue').length) list.push(priceOf('speech', { chars: s.dialogue.reduce((a, d) => a + d.text.length, 0) }))
    if (s.sfx && !byLabel('shot', s.id, 'sfx').length) list.push(priceOf('sfx', { duration: s.duration }))
  }
  for (const sc of p.value.script?.scenes || []) {
    if (sc.ambience && !byLabel('scene', sc.id, 'ambience').length) list.push(priceOf('sfx', { duration: Math.min(30, sc.shots.reduce((a, s) => a + s.duration, 0)) }))
  }
  if (!byLabel('film', 'film', 'music').length) list.push(priceOf('music', { seconds: filmLen.value }))
  return { n: list.length, cost: sumPrices(list) }
})
function all() { if (okToSpend(missingCost.value.cost, t)) act('sound_all') }
function music() { if (okToSpend(priceOf('music', { seconds: filmLen.value }), t)) act('generate_music', musicPrompt.value, filmLen.value) }
const number = (s) => shots.value.indexOf(s) + 1
const clean = (txt) => txt
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('so.title')" :subtitle="t('so.sub')">
      <button v-if="missingCost.n" class="btn primary" @click="all">✨ {{ t('so.all') }} ({{ missingCost.n }}) · {{ est(missingCost.cost) }}</button>
      <span v-else class="pill ok">✓ {{ t('so.alldone') }}</span>
    </PageHeader>

    <div v-if="noVoice.length" class="hint warn">
      ⚠ <span>{{ noVoice.map((c) => t('so.novoice', { name: c.name })).join(' · ') }}</span>
      <span class="spacer"></span><button class="btn" @click="emit('go', 3)">{{ t('so.setvoice') }} →</button>
    </div>
    <div class="hint small">💡 {{ t('so.tip') }}</div>

    <div class="card">
      <div class="panel-title"><span class="pill accent">🎵 {{ t('so.music') }}</span><h3>{{ t('so.film') }}</h3><span class="small muted">{{ t('so.music.len', { n: fmt(filmLen) }) }}</span></div>
      <label class="small muted">{{ t('so.music.prompt') }}<textarea rows="2" v-model="musicPrompt"></textarea></label>
      <Optimize kind="music" :text="musicPrompt" @apply="(v) => (musicPrompt = v)" />
      <div class="row"><button class="btn primary" @click="music">{{ byLabel('film', 'film', 'music').length ? t('so.again') : t('so.make') }}</button><span class="small muted">{{ est(priceOf('music', { seconds: filmLen })) }}</span></div>
      <div class="takes"><TakeCard v-for="tk in byLabel('film', 'film', 'music')" :key="tk.id" :take="tk" small /></div>
    </div>

    <div v-for="(sc, si) in p.script.scenes" :key="sc.id" class="card scene">
      <div class="panel-title"><span class="pill accent">{{ t('sc.scene', { n: si + 1 }) }}</span><h3>{{ sc.title }}</h3></div>
      <div class="row-sound">
        <div class="what"><b>🌧 {{ t('so.amb') }}</b>
          <input :value="sc.ambience" @change="act('update_scene', sc.id, { ambience: $event.target.value })" />
          <Optimize kind="ambience" :text="sc.ambience" ref-type="scene" :ref-id="sc.id" @apply="(v) => act('update_scene', sc.id, { ambience: v })" />
          <div class="row"><button class="btn" :disabled="!sc.ambience" @click="act('generate_ambience', sc.id)">{{ byLabel('scene', sc.id, 'ambience').length ? t('so.again') : t('so.make') }}</button></div>
        </div>
        <div class="takes"><TakeCard v-for="tk in byLabel('scene', sc.id, 'ambience')" :key="tk.id" :take="tk" small /></div>
      </div>
      <div v-for="s in sc.shots.filter((x) => x.dialogue.length || x.sfx)" :key="s.id" class="shotbox">
        <div class="small muted"><b class="num">{{ number(s) }}</b> {{ s.action }}</div>
        <div v-if="s.dialogue.length" class="row-sound">
          <div class="what"><b>💬 {{ t('so.dialogue') }}</b>
            <div v-for="(d, k) in s.dialogue" :key="k" class="line"><span class="who">{{ cardOf(d.character)?.name || d.name }}</span>{{ clean(d.text) }}</div>
            <div class="row"><button class="btn" @click="act('generate_dialogue', s.id)">{{ byLabel('shot', s.id, 'dialogue').length ? t('so.again') : t('so.make') }}</button></div>
          </div>
          <div class="takes"><TakeCard v-for="tk in byLabel('shot', s.id, 'dialogue')" :key="tk.id" :take="tk" small /></div>
        </div>
        <div v-if="s.sfx" class="row-sound">
          <div class="what"><b>🔊 {{ t('so.sfx') }}</b>
            <input :value="s.sfx" @change="act('update_shot', s.id, { sfx: $event.target.value })" />
            <Optimize kind="sfx" :text="s.sfx" ref-type="shot" :ref-id="s.id" @apply="(v) => act('update_shot', s.id, { sfx: v })" />
            <div class="row"><button class="btn" @click="act('generate_sfx', s.id)">{{ byLabel('shot', s.id, 'sfx').length ? t('so.again') : t('so.make') }}</button></div>
          </div>
          <div class="takes"><TakeCard v-for="tk in byLabel('shot', s.id, 'sfx')" :key="tk.id" :take="tk" small /></div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.wide { max-width: 1250px; }
textarea { width: 100%; resize: vertical; color: var(--text); }
label { display: flex; flex-direction: column; gap: 4px; margin-bottom: 8px; }
.scene { display: flex; flex-direction: column; gap: 10px; }
.row-sound { display: grid; grid-template-columns: 340px 1fr; gap: 14px; }
.what { display: flex; flex-direction: column; gap: 6px; }
.shotbox { border-top: 1px solid var(--line); padding-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.num { color: var(--accent); margin-right: 6px; }
.line { font-size: 13px; }
.who { color: var(--accent2); font-weight: 600; margin-right: 6px; }
.takes { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 8px; align-content: start; }
</style>
