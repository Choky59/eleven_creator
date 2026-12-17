<script setup>
// Step 4: the storyboard. Each shot has a START picture and, when the camera or the action moves, an END picture;
// the video model moves from one to the other. Between two shots sits the cut: it says how the next start picture is
// made from where the last shot ENDS (a new angle, a continuous take, a match cut, a smash cut, a whip pan, or fresh).
import { computed, ref } from 'vue'
import { act, runJob, mediaUrl, defaultImageModel, okToSpend, priceOf, shotsOf, store, visibleTakes } from '../api'
import Optimize from '../components/Optimize.vue'
import { lang, num, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'
import TakeCard from '../components/TakeCard.vue'
import Lightbox from '../components/Lightbox.vue'
import Animatic from '../components/Animatic.vue'

const p = computed(() => store.project)
const cat = computed(() => store.init.catalog)
const draftModel = ref(defaultImageModel('draft'))
const bestModel = defaultImageModel('final') === 'chatgpt-image' ? 'chatgpt-image' : Object.keys(cat.value.image).find((k) => cat.value.image[k].stage === 'final' && cat.value.image[k].provider !== 'chatgpt')
const box = ref(null)
const editing = ref({})
const shots = computed(() => shotsOf())
const number = (s) => shots.value.indexOf(s) + 1
const take = (tid) => (tid ? p.value.takes?.[tid] : null)
const pic = (tid) => take(tid)?.file

// ---- pictures of a shot
const pics = (s, label) => visibleTakes('shot', s.id, 'image').filter((x) => (x.label || 'frame') === label)
const wantsEnd = (s) => !!s.end_prompt || (s.camera || 'static') !== 'static'

// ---- the cut into a shot (same rules as the app's prompts.py)
const CUT_STARTS = ['cut', 'smash', 'whip']
function cutOf(s) {
  if (cat.value.cuts?.[s.cut]) return s.cut
  if (s.continue_prev) return 'continuous'
  if (s.follows === false) return 'fresh'
  return 'cut'
}
const cutName = (c) => cat.value.cuts?.[c]?.[lang.code] || c
const cutAbout = (c) => cat.value.cuts?.[c]?.['about_' + lang.code] || ''
function before(s) { const i = shots.value.indexOf(s); return i > 0 ? shots.value[i - 1] : null }
const sceneOf = (s) => p.value.script.scenes.find((sc) => sc.shots.some((x) => x.id === s.id))
// The picture the next start is made from: where the shot before ends (its end picture, else its start).
function startOf(s) {
  if (cutOf(s) === 'continuous') { const b = before(s); return b ? b.end_frame : null }
  return s.frame
}
function endOf(s) { return s.end_frame || startOf(s) }
function source(s) {
  const b = before(s); const c = cutOf(s)
  if (!b || c === 'fresh' || (CUT_STARTS.includes(c) && sceneOf(b) !== sceneOf(s))) return { needed: false }
  return { needed: true, from: b, tid: endOf(b) }
}
const blocked = (s) => { const src = source(s); return src.needed && !src.tid }
const staleStart = (s) => { const src = source(s); return src.tid && pics(s, 'frame').some((x) => x.from_take && x.from_take !== src.tid && x.verdict !== 'rejected') }
const staleEnd = (s) => startOf(s) && pics(s, 'end').some((x) => x.from_take && x.from_take !== startOf(s) && x.verdict !== 'rejected')
const setCut = (s, c) => act('update_shot', s.id, { cut: c })
// The camera department: size, lens and angle shape the pictures; the move and the speed shape the video.
const CAMERA = [['sizes', 'size', 'medium'], ['lenses', 'lens', 'auto'], ['angles', 'angle', 'eye level'], ['moves', 'camera', 'static'], ['speeds', 'speed', 'normal']]
const optName = (table, id) => cat.value[table]?.[id]?.[lang.code] || id

// ---- what is left to make, and its price
// ---- continuity bible: each scene's setting, state and master plate
const plates = (sc) => visibleTakes('scene', sc.id, 'image')
const needsPlate = (sc) => !!(sc.setting || '').trim() && !sc.plate && !plates(sc).some((x) => x.status !== 'failed')
const bibleOpen = ref({})
function plateDraft(sc) { if (okToSpend(one.value != null ? one.value * 2 : null, t)) act('generate_plate', sc.id, 2, draftModel.value) }
const unchecked = computed(() => shots.value.reduce((n, s) => n + [s.frame, s.end_frame].filter((id) => take(id)?.file && !take(id).check).length, 0))
const flagged = computed(() => shots.value.reduce((n, s) => n + [s.frame, s.end_frame].filter((id) => take(id)?.check && !take(id).check.ok).length, 0))
const missing = computed(() => p.value.script.scenes.filter(needsPlate).length + shots.value.reduce((n, s) => {
  if (!s.image_prompt) return n
  if (cutOf(s) !== 'continuous' && !pics(s, 'frame').some((x) => x.status !== 'failed')) n++
  if (wantsEnd(s) && !pics(s, 'end').some((x) => x.status !== 'failed')) n++
  return n
}, 0))
const one = computed(() => priceOf('image', { model: draftModel.value }))
const best = computed(() => priceOf('image', { model: bestModel }))
const est = (n, each) => (each === 0 ? t('cost.chatgpt') : each != null ? t('take.est', { n: num(n * each) }) : t('cost.unknown'))
const allImages = computed(() => Object.values(p.value.takes).filter((x) => x.kind === 'image' && x.target.type === 'shot'))
const tiles = computed(() => [
  { value: `${shots.value.filter((s) => startOf(s)).length} / ${shots.value.length}`, label: t('sb.approved'), tone: 'ok' },
  { value: `${shots.value.filter((s) => s.end_frame).length} / ${shots.value.filter(wantsEnd).length}`, label: t('sb.ends') },
  { value: flagged.value, label: t('sb.flagged'), tone: flagged.value ? 'warn' : 'ok' },
  { value: num(allImages.value.reduce((a, x) => a + (x.cost || 0), 0)), label: t('sb.spent'), tone: 'accent' },
])
function all() { if (okToSpend(one.value != null ? one.value * missing.value : null, t)) runJob('generate_storyboard', draftModel.value) }
function draft(s) { if (okToSpend(one.value != null ? one.value * 2 : null, t)) act('generate_frames', s.id, 2, draftModel.value) }
function hq(s) { if (okToSpend(best.value, t)) act('generate_frames', s.id, 1, bestModel) }
function endDraft(s) { if (okToSpend(one.value != null ? one.value * 2 : null, t)) act('generate_end', s.id, 2, draftModel.value) }
const open = (list, tk) => { box.value = { takes: list.filter((x) => x.file), start: tk.id } }
const animatic = ref(false)
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('sb.title')" :subtitle="t('sb.sub')">
      <button class="btn" @click="animatic = true">🎞 {{ t('anim.open') }}</button>
      <label class="small muted">{{ t('sb.model') }}
        <select v-model="draftModel"><option v-for="(m, id) in cat.image" :key="id" :value="id">{{ m.label }}</option></select></label>
      <button v-if="missing" class="btn primary" @click="all">✨ {{ t('sb.all') }} ({{ missing }}) · {{ est(missing, one) }}</button>
      <span v-else class="pill ok">✓ {{ t('sb.alldone') }}</span>
      <button class="btn" :disabled="!unchecked || store.job.running" :title="t('sb.check.about')" @click="runJob('check_storyboard', lang.code)">🔍 {{ t('sb.check') }}<template v-if="unchecked"> ({{ unchecked }})</template></button>
    </PageHeader>
    <Tiles :tiles="tiles" />
    <div class="hint small">💡 {{ t('sb.tip') }}</div>

    <div v-for="(sc, si) in p.script.scenes" :key="sc.id" class="scene">
      <h3><span class="pill accent">{{ t('sc.scene', { n: si + 1 }) }}</span> {{ sc.title }}</h3>
      <!-- continuity bible: what every shot of this scene keeps -->
      <div class="card bible" :class="{ done: sc.plate }">
        <div class="bible-text">
          <div class="row"><b>📖 {{ t('bible.title') }}</b><span class="small muted">{{ t('bible.about') }}</span></div>
          <label class="col">{{ t('bible.setting') }}
            <textarea rows="2" :value="sc.setting" :placeholder="t('bible.setting.ph')" @change="act('update_scene', sc.id, { setting: $event.target.value })"></textarea></label>
          <Optimize kind="setting" :text="sc.setting || ''" ref-type="scene" :ref-id="sc.id" @apply="(v) => act('update_scene', sc.id, { setting: v })" />
          <label class="col">{{ t('bible.state') }}
            <textarea rows="2" :value="sc.state" :placeholder="t('bible.state.ph')" @change="act('update_scene', sc.id, { state: $event.target.value })"></textarea></label>
          <Optimize kind="state" :text="sc.state || ''" ref-type="scene" :ref-id="sc.id" @apply="(v) => act('update_scene', sc.id, { state: v })" />
        </div>
        <div class="lane">
          <div class="lane-head"><b>{{ t('bible.plate') }}</b>
            <button class="btn" :disabled="!(sc.setting || '').trim()" @click="plateDraft(sc)">{{ t('bible.make') }}</button>
            <span class="small muted">{{ est(2, one) }}</span>
          </div>
          <span class="small muted">{{ sc.plate ? t('bible.used') : t('bible.plate.about') }}</span>
          <div class="takes">
            <TakeCard v-for="tk in plates(sc)" :key="tk.id" :take="tk" aspect="16:9" small @open="open(plates(sc), tk)" />
            <div v-if="!plates(sc).length" class="none muted small">—</div>
          </div>
        </div>
      </div>
      <template v-for="s in sc.shots" :key="s.id">
        <!-- the edit point: how this shot is cut from the one before -->
        <div v-if="before(s)" class="cutline">
          <span class="rule"></span>
          <div class="cuts">
            <button v-for="(c, id) in cat.cuts" :key="id" class="cutbtn" :class="{ on: cutOf(s) === id }" :title="cutAbout(id)" @click="setCut(s, id)">
              <span>{{ c.icon }}</span> {{ cutName(id) }}</button>
          </div>
          <span class="small muted">{{ cutAbout(cutOf(s)) }}</span>
          <span class="rule"></span>
        </div>

        <div class="card shot" :class="{ done: startOf(s) && (!wantsEnd(s) || s.end_frame) }">
          <div class="info">
            <div class="row"><b class="num">{{ number(s) }}</b><span class="small muted">{{ s.duration }} s</span></div>
            <p>{{ s.action }}</p>
            <div class="camera">
              <label v-for="[table, key, def] in CAMERA" :key="key">{{ t('cam.' + key) }}
                <select :value="s[key] || def" @change="act('update_shot', s.id, { [key]: $event.target.value })">
                  <option v-for="(o, id) in cat[table]" :key="id" :value="id">{{ o[lang.code] }}</option>
                </select></label>
            </div>
            <div v-if="source(s).needed && cutOf(s) !== 'continuous'" class="from">
              <img v-if="pic(source(s).tid)" :src="mediaUrl(pic(source(s).tid))" alt="" />
              <span class="small" :class="source(s).tid ? 'muted' : 'warn'">{{ source(s).tid ? t('sb.cutfrom', { n: number(source(s).from) }) : t('sb.cutfrom.none', { n: number(source(s).from) }) }}</span>
            </div>
            <span v-else-if="before(s) && cutOf(s) !== 'fresh'" class="small muted">✦ {{ t('sb.newscene') }}</span>
            <button class="link" @click="editing[s.id] = !editing[s.id]">✎ {{ t('sb.edit') }}</button>
            <template v-if="editing[s.id]">
              <span class="small muted">{{ t('sb.start') }}</span>
              <textarea rows="4" :value="s.image_prompt" @change="act('update_shot', s.id, { image_prompt: $event.target.value })"></textarea>
              <Optimize kind="image" :text="s.image_prompt" ref-type="shot" :ref-id="s.id" @apply="(v) => act('update_shot', s.id, { image_prompt: v })" />
              <span class="small muted">{{ t('sb.end') }}</span>
              <textarea rows="3" :value="s.end_prompt" :placeholder="t('sb.end.ph')" @change="act('update_shot', s.id, { end_prompt: $event.target.value })"></textarea>
              <Optimize kind="image" :text="s.end_prompt" ref-type="shot" :ref-id="s.id" @apply="(v) => act('update_shot', s.id, { end_prompt: v })" />
            </template>
            <p v-if="!s.image_prompt" class="small warn">{{ t('sb.noprompt') }}</p>
          </div>

          <!-- START -->
          <div class="lane">
            <div class="lane-head"><b>{{ t('sb.start') }}</b>
              <template v-if="cutOf(s) !== 'continuous'">
                <button class="btn primary" :disabled="!s.image_prompt || blocked(s)" @click="draft(s)">{{ t('sb.draft2') }}</button>
                <button class="btn" :disabled="!s.image_prompt || blocked(s)" @click="hq(s)">★ {{ t('sb.best') }}</button>
                <span class="small muted">{{ est(2, one) }}</span>
              </template>
            </div>
            <div v-if="cutOf(s) === 'continuous'" class="inherit">
              <img v-if="pic(startOf(s))" :src="mediaUrl(pic(startOf(s)))" alt="" />
              <span class="small" :class="startOf(s) ? 'muted' : 'warn'">{{ startOf(s) ? t('sb.cont', { n: number(before(s)) }) : t('sb.cont.none', { n: number(before(s)) }) }}</span>
            </div>
            <template v-else>
              <span v-if="blocked(s)" class="small warn">{{ t('sb.cutfrom.none', { n: number(source(s).from) }) }}</span>
              <span v-if="staleStart(s)" class="small warn">⚠ {{ t('sb.stale', { n: number(source(s).from) }) }}</span>
              <div class="takes">
                <TakeCard v-for="tk in pics(s, 'frame')" :key="tk.id" :take="tk" :aspect="p.idea.aspect" fix small check @open="open(pics(s, 'frame'), tk)" />
                <div v-if="!pics(s, 'frame').length" class="none muted small">—</div>
              </div>
            </template>
          </div>

          <div class="arrow"><span>🎥</span><b>→</b><span class="small muted">{{ optName('moves', s.camera) }}</span>
            <span v-if="s.speed && s.speed !== 'normal'" class="small accent">{{ optName('speeds', s.speed) }}</span></div>

          <!-- END -->
          <div class="lane">
            <div class="lane-head"><b>{{ t('sb.end') }}</b>
              <button class="btn" :disabled="!startOf(s)" @click="endDraft(s)">{{ t('sb.endmake') }}</button>
              <span class="small muted">{{ est(2, one) }}</span>
            </div>
            <span v-if="!startOf(s)" class="small muted">{{ t('sb.end.needstart') }}</span>
            <span v-else-if="!wantsEnd(s) && !pics(s, 'end').length" class="small muted">{{ t('sb.end.static') }}</span>
            <span v-if="staleEnd(s)" class="small warn">⚠ {{ t('sb.end.stale') }}</span>
            <div class="takes">
              <TakeCard v-for="tk in pics(s, 'end')" :key="tk.id" :take="tk" :aspect="p.idea.aspect" fix small check @open="open(pics(s, 'end'), tk)" />
              <div v-if="!pics(s, 'end').length" class="none muted small">—</div>
            </div>
          </div>
        </div>
      </template>
    </div>
    <Lightbox v-if="box" :takes="box.takes" :start="box.start" @close="box = null" />
    <Animatic v-if="animatic" @close="animatic = false" />
  </div>
</template>

<style scoped>
.wide { max-width: 1500px; }
.scene { display: flex; flex-direction: column; gap: 6px; }
.scene h3 { display: flex; gap: 10px; align-items: center; margin: 8px 0 0; font-size: 15px; }
.shot { display: grid; grid-template-columns: 250px minmax(0, 1fr) 70px minmax(0, 1fr); gap: 12px; }
.shot.done, .bible.done { border-color: #23462b; }
.bible { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr); gap: 16px; }
.bible-text { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.bible-text .row { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
.bible-text textarea { width: 100%; resize: vertical; font-size: 12px; }
label.col { flex-direction: column; align-items: stretch; gap: 2px; font-size: 12px; color: var(--muted); }
.info { display: flex; flex-direction: column; gap: 6px; }
.info p { margin: 0; font-size: 13px; }
.info textarea { width: 100%; resize: vertical; font-size: 12px; }
.num { font-size: 18px; color: var(--accent); }
.camera { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 4px 6px; }
.camera label { display: flex; flex-direction: column; align-items: stretch; gap: 1px; font-size: 11px; color: var(--muted); }
.camera select { font-size: 12px; padding: 3px 4px; width: 100%; min-width: 0; }
.camera label { min-width: 0; }
.accent { color: var(--accent); }
.lane { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.lane-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.lane-head b { font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin-right: 4px; }
.takes { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 8px; align-content: start; }
.none { border: 1px dashed var(--line); border-radius: 10px; display: grid; place-items: center; min-height: 100px; }
.arrow { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; text-align: center; }
.arrow b { font-size: 26px; color: var(--accent); line-height: 1; }
.arrow .small { font-size: 11px; }
.from, .inherit { display: flex; gap: 8px; align-items: center; }
.from img { width: 72px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 4px; border: 1px solid var(--line); flex: none; }
.inherit img { width: 200px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 8px; border: 1px solid var(--accent); flex: none; }
.cutline { display: flex; align-items: center; gap: 10px; padding: 2px 4px; }
.cutline .rule { flex: 1; border-top: 1px dashed var(--line); min-width: 20px; }
.cuts { display: flex; gap: 4px; flex-wrap: wrap; }
.cutbtn { background: var(--bg); border: 1px solid var(--line); color: var(--muted); border-radius: 999px; padding: 3px 10px; font-size: 12px; cursor: pointer; }
.cutbtn.on { background: var(--accent); border-color: var(--accent); color: #111; font-weight: 700; }
label { display: flex; align-items: center; gap: 6px; }
</style>
