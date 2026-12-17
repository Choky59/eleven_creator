<script setup>
// Step 4: still frames for every shot. Cheap drafts, keep one, or ask Claude to fix a take.
import { computed, ref } from 'vue'
import { act, runJob, mediaUrl, defaultImageModel, okToSpend, priceOf, shotsOf, store, visibleTakes } from '../api'
import Optimize from '../components/Optimize.vue'
import { num, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'
import TakeCard from '../components/TakeCard.vue'
import Lightbox from '../components/Lightbox.vue'

const p = computed(() => store.project)
// Continuity: a shot that is not the first of its scene uses the previous shot's frame as a reference.
// Every shot continues from the picture approved for the shot before it (across scenes too).
function before(s) { const i = shots.value.indexOf(s); return i > 0 ? shots.value[i - 1] : null }
const follows = (s) => before(s) && s.follows !== false
const blocked = (s) => follows(s) && !before(s).frame
// Pictures of this shot made from a different picture of the shot before than the approved one.
const pic = (tid) => store.project.takes?.[tid]?.file
const stale = (s) => follows(s) && before(s).frame && frames(s).some((x) => x.from_take && x.from_take !== before(s).frame && x.verdict !== 'rejected')
const cat = computed(() => store.init.catalog)
const draftModel = ref(defaultImageModel('draft'))
const bestModel = defaultImageModel('final') === 'chatgpt-image' ? 'chatgpt-image' : Object.keys(cat.value.image).find((k) => cat.value.image[k].stage === 'final' && cat.value.image[k].provider !== 'chatgpt')
const box = ref(null)
const editing = ref({})
const shots = computed(() => shotsOf())
const frames = (s) => visibleTakes('shot', s.id, 'image')
const missing = computed(() => shots.value.filter((s) => s.image_prompt && !frames(s).some((x) => x.status !== 'failed')))
const one = computed(() => priceOf('image', { model: draftModel.value }))
const best = computed(() => priceOf('image', { model: bestModel }))
const est = (n, each) => (each === 0 ? t('cost.chatgpt') : each != null ? t('take.est', { n: num(n * each) }) : t('cost.unknown'))
const allImages = computed(() => Object.values(p.value.takes).filter((x) => x.kind === 'image' && x.target.type === 'shot'))
const tiles = computed(() => [
  { value: `${shots.value.filter((s) => s.frame).length} / ${shots.value.length}`, label: t('sb.approved'), tone: 'ok' },
  { value: allImages.value.length, label: t('sb.takes') },
  { value: num(allImages.value.reduce((a, x) => a + (x.cost || 0), 0)), label: t('sb.spent'), tone: 'accent' },
])
function all() { if (okToSpend(one.value != null ? one.value * missing.value.length : null, t)) runJob('generate_storyboard', draftModel.value) }
function draft(s) { if (okToSpend(one.value != null ? one.value * 2 : null, t)) act('generate_frames', s.id, 2, draftModel.value) }
function hq(s) { if (okToSpend(best.value, t)) act('generate_frames', s.id, 1, bestModel) }
const number = (s) => shots.value.indexOf(s) + 1
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('sb.title')" :subtitle="t('sb.sub')">
      <label class="small muted">{{ t('sb.model') }}
        <select v-model="draftModel"><option v-for="(m, id) in cat.image" :key="id" :value="id">{{ m.label }}</option></select></label>
      <button v-if="missing.length" class="btn primary" @click="all">✨ {{ t('sb.all') }} ({{ missing.length }}) · {{ est(missing.length, one) }}</button>
      <span v-else class="pill ok">✓ {{ t('sb.alldone') }}</span>
    </PageHeader>
    <Tiles :tiles="tiles" />
    <div class="hint small">💡 {{ t('sb.tip') }}</div>

    <div v-for="(sc, si) in p.script.scenes" :key="sc.id" class="scene">
      <h3><span class="pill accent">{{ t('sc.scene', { n: si + 1 }) }}</span> {{ sc.title }}</h3>
      <div v-for="s in sc.shots" :key="s.id" class="card shot" :class="{ done: s.frame }">
        <div class="info">
          <div class="row nowrap"><b class="num">{{ number(s) }}</b><span class="pill">{{ s.size }}</span><span class="small muted">{{ s.duration }} s</span></div>
          <p>{{ s.action }}</p>
          <template v-if="before(s)">
            <label class="follow small"><input type="checkbox" :checked="s.follows !== false" @change="act('update_shot', s.id, { follows: $event.target.checked })" />
              🔗 {{ t('sb.follows', { n: number(before(s)) }) }}</label>
            <div v-if="follows(s) && before(s).frame" class="from">
              <img v-if="pic(before(s).frame)" :src="mediaUrl(pic(before(s).frame))" alt="" />
              <span class="small muted">{{ t('sb.follows.ok') }}</span>
            </div>
            <span v-else-if="blocked(s)" class="small warn">{{ t('sb.follows.none', { n: number(before(s)) }) }}</span>
            <span v-if="stale(s)" class="small warn">⚠ {{ t('sb.follows.stale', { n: number(before(s)) }) }}</span>
          </template>
          <button class="link" @click="editing[s.id] = !editing[s.id]">✎ {{ t('sb.edit') }}</button>
          <textarea v-if="editing[s.id]" rows="5" :value="s.image_prompt" @change="act('update_shot', s.id, { image_prompt: $event.target.value })"></textarea>
          <Optimize v-if="editing[s.id]" kind="image" :text="s.image_prompt" ref-type="shot" :ref-id="s.id" @apply="(v) => act('update_shot', s.id, { image_prompt: v })" />
          <p v-if="!s.image_prompt" class="small warn">{{ t('sb.noprompt') }}</p>
          <div class="btns">
            <button class="btn primary" :disabled="!s.image_prompt || blocked(s)" @click="draft(s)">{{ t('sb.draft2') }}</button>
            <button class="btn" :disabled="!s.image_prompt || blocked(s)" @click="hq(s)">★ {{ t('sb.best') }}</button>
          </div>
          <span class="small muted">{{ est(2, one) }}</span>
        </div>
        <div class="takes">
          <TakeCard v-for="tk in frames(s)" :key="tk.id" :take="tk" :aspect="p.idea.aspect" fix small
                    :end-frame="s.id" :is-end="s.end_frame === tk.id"
                    @open="box = { takes: frames(s).filter((x) => x.file), start: tk.id }" />
          <div v-if="!frames(s).length" class="none muted small">—</div>
        </div>
      </div>
    </div>
    <Lightbox v-if="box" :takes="box.takes" :start="box.start" @close="box = null" />
  </div>
</template>

<style scoped>
.wide { max-width: 1300px; }
.scene { display: flex; flex-direction: column; gap: 10px; }
.scene h3 { display: flex; gap: 10px; align-items: center; margin: 8px 0 0; font-size: 15px; }
.shot { display: grid; grid-template-columns: 260px 1fr; gap: 14px; }
.shot.done { border-color: #23462b; }
.info { display: flex; flex-direction: column; gap: 6px; }
.info p { margin: 0; font-size: 13px; }
.info textarea { width: 100%; resize: vertical; font-size: 12px; }
.num { font-size: 18px; color: var(--accent); }
.btns { display: flex; gap: 6px; flex-wrap: wrap; }
.takes { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; align-content: start; }
.none { border: 1px dashed var(--line); border-radius: 10px; display: grid; place-items: center; min-height: 120px; }
label { display: flex; align-items: center; gap: 6px; }
.follow { cursor: pointer; }
.from { display: flex; gap: 8px; align-items: center; }
.from img { width: 72px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 4px; border: 1px solid var(--line); flex: none; }
</style>
