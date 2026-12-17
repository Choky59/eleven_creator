<script setup>
// Step 5: each chosen frame becomes a video. Cheap draft first; a kept draft gets the final render.
import { computed, ref, watch } from 'vue'
import { shotStart, act, mediaUrl, okToSpend, priceOf, shotsOf, store, sumPrices, visibleTakes } from '../api'
import { num, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'
import TakeCard from '../components/TakeCard.vue'
import Lightbox from '../components/Lightbox.vue'
import Animatic from '../components/Animatic.vue'

const p = computed(() => store.project)
const cat = computed(() => store.init.catalog)
// models the ElevenLabs account cannot use (ByteDance until support enables it) are left out
const ids = (stage) => Object.keys(cat.value.video).filter((k) => cat.value.video[k].stage === stage
  && !(p.value.blocked || []).includes(cat.value.video[k].family))
const draftModel = ref(ids('draft')[0])
const finalModel = ref(ids('final')[0])
watch(() => p.value.blocked, () => {
  if (!ids('draft').includes(draftModel.value)) draftModel.value = ids('draft')[0]
  if (!ids('final').includes(finalModel.value)) finalModel.value = ids('final')[0]
}, { deep: true })
const box = ref(null)
const shots = computed(() => shotsOf())
const vids = (s) => visibleTakes('shot', s.id, 'video')
const frameOf = (s) => p.value.takes[shotStart(s)]
const endOf = (s) => p.value.takes[s.end_frame]
const needDraft = computed(() => shots.value.filter((s) => shotStart(s) && !vids(s).some((x) => x.status !== 'failed')))
const needFinal = computed(() => shots.value.filter((s) => {
  const v = p.value.takes[s.video]
  return v && v.stage === 'draft' && !vids(s).some((x) => x.stage === 'final' && x.status !== 'failed')
}))
const cost = (list, model) => sumPrices(list.map((s) => priceOf('video', { model, duration: s.duration })))
const est = (n) => (n != null ? t('take.est', { n: num(n) }) : t('cost.unknown'))
const tiles = computed(() => [
  { value: `${shots.value.filter((s) => s.video).length} / ${shots.value.length}`, label: t('an.withvideo'), tone: 'ok' },
  { value: shots.value.filter((s) => p.value.takes[s.video]?.stage === 'final').length, label: t('an.final'), tone: 'accent' },
  { value: num(Object.values(p.value.takes).filter((x) => x.kind === 'video').reduce((a, x) => a + (x.cost || 0), 0)), label: t('sb.spent') },
])
function drafts() { if (okToSpend(cost(needDraft.value, draftModel.value), t)) act('animate_all', 'draft', draftModel.value) }
function finals() { if (okToSpend(cost(needFinal.value, finalModel.value), t)) act('animate_all', 'final', finalModel.value) }
function one(s) { if (okToSpend(priceOf('video', { model: draftModel.value, duration: s.duration }), t)) act('generate_video', s.id, 'draft', draftModel.value, null) }
function final(s, tk) { if (okToSpend(priceOf('video', { model: finalModel.value, duration: s.duration }), t)) act('generate_video', s.id, 'final', finalModel.value, tk.id) }
const number = (s) => shots.value.indexOf(s) + 1
const animatic = ref(false)
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('an.title')" :subtitle="t('an.sub')" />
      <button class="btn" @click="animatic = true">🎞 {{ t('anim.open') }}</button>
    <div class="card models">
      <label>{{ t('an.drmodel') }}<select v-model="draftModel"><option v-for="id in ids('draft')" :key="id" :value="id">{{ cat.video[id].label }} · {{ cat.video[id].res }}</option></select>
        <span class="small muted">{{ cat.video[draftModel].about }}</span></label>
      <label>{{ t('an.fimodel') }}<select v-model="finalModel"><option v-for="id in ids('final')" :key="id" :value="id">{{ cat.video[id].label }} · {{ cat.video[id].res }}</option></select>
        <span class="small muted">{{ cat.video[finalModel].about }}</span></label>
      <div class="acts">
        <button class="btn primary" :disabled="!needDraft.length" @click="drafts">▶ {{ t('an.drafts') }} ({{ needDraft.length }}) · {{ est(cost(needDraft, draftModel)) }}</button>
        <button class="btn" :disabled="!needFinal.length" @click="finals">★ {{ t('an.finals') }} ({{ needFinal.length }}) · {{ est(cost(needFinal, finalModel)) }}</button>
      </div>
    </div>
    <Tiles :tiles="tiles" />
    <div class="hint small">💡 {{ t('an.tip') }}</div>

    <div v-for="s in shots" :key="s.id" class="card shot" :class="{ done: s.video }">
      <div class="info">
        <div class="row nowrap"><b class="num">{{ number(s) }}</b><span class="pill">{{ s.camera }}</span><span class="small muted">{{ s.duration }} s</span></div>
        <div class="keys">
          <div class="frame" :style="{ aspectRatio: p.idea.aspect.replace(':', ' / ') }">
            <img v-if="frameOf(s)" :src="mediaUrl(frameOf(s).file)" />
            <span v-else class="small muted">{{ t('an.nofr') }}</span>
          </div>
          <template v-if="endOf(s)"><b class="to">→</b>
            <div class="frame" :style="{ aspectRatio: p.idea.aspect.replace(':', ' / ') }"><img :src="mediaUrl(endOf(s).file)" /></div></template>
        </div>
        <p class="small">{{ s.motion_prompt || s.action }}</p>
        <label class="check"><input type="checkbox" :checked="s.audio" @change="act('update_shot', s.id, { audio: $event.target.checked })" /> {{ t('an.audio') }}</label>
        <button class="btn primary" :disabled="!shotStart(s)" @click="one(s)">▶ {{ t('an.draft') }}</button>
        <span class="small muted">{{ est(priceOf('video', { model: draftModel, duration: s.duration })) }}</span>
      </div>
      <div class="takes">
        <TakeCard v-for="tk in vids(s)" :key="tk.id" :take="tk" :aspect="p.idea.aspect === '1:1' ? '16:9' : p.idea.aspect" final small
                  @final="final(s, tk)" @open="box = { takes: vids(s).filter((x) => x.file), start: tk.id }" />
        <div v-if="!vids(s).length" class="none muted small">—</div>
      </div>
    </div>
    <Lightbox v-if="box" :takes="box.takes" :start="box.start" @close="box = null" />
    <Animatic v-if="animatic" @close="animatic = false" />
  </div>
</template>

<style scoped>
.wide { max-width: 1300px; }
.models { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.models label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.models select { color: var(--text); }
.acts { grid-column: 1 / -1; display: flex; gap: 10px; flex-wrap: wrap; }
.shot { display: grid; grid-template-columns: 260px 1fr; gap: 14px; }
.shot.done { border-color: #23462b; }
.info { display: flex; flex-direction: column; gap: 6px; }
.info p { margin: 0; }
.num { font-size: 18px; color: var(--accent); }
.keys { display: flex; align-items: center; gap: 4px; }
.keys .frame { flex: 1; }
.to { color: var(--accent); }
.frame { background: #000; border-radius: 6px; overflow: hidden; display: grid; place-items: center; }
.frame img { width: 100%; height: 100%; object-fit: cover; }
.check { display: flex; gap: 6px; align-items: center; font-size: 12px; color: var(--muted); }
.takes { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; align-content: start; }
.none { border: 1px dashed var(--line); border-radius: 10px; display: grid; place-items: center; min-height: 120px; }
</style>
