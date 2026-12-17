<script setup>
// Step 1: the idea in plain words, length, shape, dialogue language and the look. Saves as you type.
import { computed, reactive, ref, watch } from 'vue'
import { act, call, mediaUrl, okToSpend, priceOf, runJob, store, visibleTakes, defaultImageModel } from '../api'
import TakeCard from '../components/TakeCard.vue'
import { lang, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Optimize from '../components/Optimize.vue'

const p = computed(() => store.project)
const cat = computed(() => store.init.catalog)
const form = reactive({ ...p.value.idea })
const saved = ref(true)
let timer = null
watch(() => store.project?.idea, (v) => { if (saved.value && v) Object.assign(form, v) })

function save(fields) {
  Object.assign(form, fields)
  saved.value = false
  clearTimeout(timer)
  timer = setTimeout(async () => {
    const r = await act('set_idea', fields)
    if (r) saved.value = true
  }, 500)
}
const talks = computed(() => form.dialogue !== false)
async function setTalk(on) {
  const n = (p.value.script?.scenes || []).reduce((a, sc) => a + sc.shots.reduce((b, s) => b + s.dialogue.length, 0), 0)
  if (!on && n && !window.confirm(t('i.talk.confirm', { n }))) return
  form.dialogue = on
  await act('set_idea', { dialogue: on })
}
function setLook(id) { save({ look: id, sublook: null, style_prompt: cat.value.looks[id] }) }
function setSub(s) { save({ sublook: s ? s.id : null, style_prompt: s ? s.prompt : cat.value.looks[form.look] }) }
const subs = computed(() => cat.value.sublooks?.[form.look] || [])
const subQuery = ref('')
const shownSubs = computed(() => {
  const q = subQuery.value.trim().toLowerCase()
  return q ? subs.value.filter(s => (s.en + ' ' + s.es + ' ' + s.prompt).toLowerCase().includes(q)) : subs.value
})
const preview = (name) => `${import.meta.env.BASE_URL}looks/${name}.jpg`
const noPic = ref({})
const subName = (s) => (lang.code === 'es' ? s.es : s.en)
// style reference proposals made from the idea + look
const proposals = computed(() => visibleTakes('style', 'film', 'image'))
const maker = computed(() => (defaultImageModel('final') === 'chatgpt-image' ? 'ChatGPT' : 'ElevenLabs'))
function makeRefs() {
  const each = priceOf('image', { model: defaultImageModel('final') })
  if (okToSpend(each != null ? each * 3 : null, t)) act('generate_style_refs', 3)
}

const LENGTHS = [15, 30, 45, 60, 90, 120, 180, 300, 600]
const fmt = (s) => (s < 60 ? t('seconds', { n: s }) : t('minutes', { n: +(s / 60).toFixed(1) }))
const SWATCH = {
  cinematic: 'linear-gradient(135deg,#0f2a33 0%,#1f4c57 45%,#d98b3a 100%)',
  anime: 'linear-gradient(135deg,#7cc6ff 0%,#ffd1e8 55%,#ffeaa0 100%)',
  pixar: 'linear-gradient(135deg,#ff9f43 0%,#feca57 45%,#54a0ff 100%)',
  documentary: 'linear-gradient(135deg,#5b5a4e 0%,#8a8770 50%,#c9c2a3 100%)',
  noir: 'linear-gradient(135deg,#050505 0%,#3a3a3a 55%,#d8d8d8 100%)',
  commercial: 'linear-gradient(135deg,#ffffff 0%,#dfe9f3 50%,#4facfe 100%)',
}
const ASPECT_BOX = { '16:9': [48, 27], '9:16': [22, 39], '1:1': [32, 32] }

async function addRefs() {
  const r = await call('pick_images', true)
  if (r.paths?.length) await act('add_style_refs', r.paths)
}
const refs = computed(() => p.value.idea.style_refs || [])
</script>

<template>
  <div class="stack">
    <PageHeader :title="t('i.title')" :subtitle="t('i.sub')">
      <span class="small" :class="saved ? 'muted' : 'accent'">{{ saved ? '✓ ' + t('i.saved') : '…' }}</span>
    </PageHeader>

    <div class="card">
      <div class="panel-title"><h3>{{ t('i.idea') }}</h3></div>
      <textarea class="idea" :value="form.text" :placeholder="t('i.idea.ph')" rows="5"
                @input="save({ text: $event.target.value })"></textarea>
      <Optimize kind="idea" :text="form.text" @apply="(v) => save({ text: v })" />
      <div class="hint small">💡 {{ t('i.idea.tip') }}</div>
    </div>

    <div class="three">
      <div class="card">
        <div class="panel-title"><h3>{{ t('i.length') }}</h3><span class="spacer"></span><b class="accent">{{ fmt(form.duration) }}</b></div>
        <div class="chips">
          <button v-for="s in LENGTHS" :key="s" class="chip" :class="{ on: form.duration === s }" @click="save({ duration: s })">{{ fmt(s) }}</button>
        </div>
      </div>
      <div class="card">
        <div class="panel-title"><h3>{{ t('i.aspect') }}</h3></div>
        <div class="aspects">
          <button v-for="a in cat.aspects" :key="a" class="aspect" :class="{ on: form.aspect === a }" @click="save({ aspect: a })">
            <span class="box" :style="{ width: ASPECT_BOX[a][0] + 'px', height: ASPECT_BOX[a][1] + 'px' }"></span>
            <b>{{ t('aspect.' + a) }}</b><span class="small muted">{{ t('aspect.' + a + '.d') }}</span>
          </button>
        </div>
      </div>
      <div class="card">
        <div class="panel-title"><h3>{{ t('i.talk') }}</h3></div>
        <div class="seg talk">
          <button :class="{ on: talks }" @click="setTalk(true)">💬 {{ t('i.talk.yes') }}</button>
          <button :class="{ on: !talks }" @click="setTalk(false)">🔇 {{ t('i.talk.no') }}</button>
        </div>
        <template v-if="talks">
          <div class="small muted lang-label">{{ t('i.lang') }}</div>
          <select :value="form.language" @change="save({ language: $event.target.value })">
            <option v-for="(name, code) in cat.languages" :key="code" :value="code">{{ name }}</option>
          </select>
        </template>
        <p v-else class="small muted">{{ t('i.talk.nod') }}</p>
      </div>
    </div>

    <div class="card">
      <div class="panel-title"><h3>{{ t('i.look') }}</h3><span class="small muted">{{ t('i.look.sub') }}</span></div>
      <div class="looks">
        <button v-for="(prompt, id) in cat.looks" :key="id" class="look" :class="{ on: form.look === id }" @click="setLook(id)">
          <img v-if="!noPic[id]" class="sw" :src="preview(id)" alt="" @error="noPic[id] = true" />
          <span v-else class="sw" :style="{ background: SWATCH[id] }"></span>
          <b>{{ t('look.' + id) }}</b>
        </button>
      </div>
      <div v-if="subs.length" class="subs">
        <div class="subs-head">
          <span class="small muted">{{ t('i.sub.title', { look: t('look.' + form.look) }) }} · {{ subs.length }}</span>
          <input v-model="subQuery" class="subs-search" :placeholder="t('i.sub.search')" />
        </div>
        <div class="looks">
          <button v-if="!subQuery" class="look" :class="{ on: !form.sublook }" @click="setSub(null)">
            <img v-if="!noPic[form.look]" class="sw" :src="preview(form.look)" alt="" @error="noPic[form.look] = true" />
            <span v-else class="sw" :style="{ background: SWATCH[form.look] }"></span>
            <b>{{ t('i.sub.base') }}</b>
          </button>
          <button v-for="s in shownSubs" :key="s.id" class="look" :class="{ on: form.sublook === s.id }" @click="setSub(s)">
            <img v-if="!noPic[form.look + '-' + s.id]" loading="lazy" class="sw" :src="preview(form.look + '-' + s.id)" alt="" @error="noPic[form.look + '-' + s.id] = true" />
            <span v-else class="sw" :style="{ background: SWATCH[form.look] }"></span>
            <b>{{ subName(s) }}</b>
          </button>
        </div>
        <div v-if="!shownSubs.length" class="small muted">{{ t('i.sub.none') }}</div>
      </div>
    </div>

    <div class="card">
      <div class="panel-title"><h3>{{ t('i.refs') }}</h3><span class="spacer"></span>
        <button class="btn" @click="addRefs">+ {{ t('i.refs.add') }}</button>
        <button class="btn" :disabled="!form.text" :title="form.text ? '' : t('i.refs.needidea')" @click="makeRefs">✨ {{ t('i.refs.make', { who: maker }) }}</button>
        <button class="btn primary" :disabled="!refs.length || store.job.running" @click="runJob('write_style_bible', lang.code)">✨ {{ t('i.refs.write') }}</button>
      </div>
      <p class="small muted">{{ t('i.refs.sub') }}</p>
      <div v-if="refs.length" class="refs">
        <div v-for="r in refs" :key="r.id" class="ref">
          <img :src="mediaUrl(r.file)" :alt="r.name" />
          <button class="x" :title="t('remove')" @click="act('remove_style_ref', r.id)">✕</button>
        </div>
      </div>
      <div v-else class="small muted">{{ t('i.refs.none') }}</div>
      <template v-if="proposals.length">
        <div class="small muted props-title">{{ t('i.refs.props') }}</div>
        <div class="props"><TakeCard v-for="tk in proposals" :key="tk.id" :take="tk" small /></div>
      </template>
    </div>

    <div class="card">
      <div class="panel-title"><h3>{{ t('i.style') }}</h3><span class="small muted">{{ t('i.style.sub') }}</span></div>
      <p v-if="p.idea.style_summary" class="summary">{{ p.idea.style_summary }}</p>
      <div v-if="p.idea.palette?.length" class="row small muted">{{ t('i.palette') }}: <span v-for="c in p.idea.palette" :key="c" class="tag">{{ c }}</span></div>
      <textarea :value="form.style_prompt" rows="3" @input="save({ style_prompt: $event.target.value })"></textarea>
      <Optimize kind="style" :text="form.style_prompt" @apply="(v) => save({ style_prompt: v })" />
    </div>
  </div>
</template>

<style scoped>
textarea { width: 100%; resize: vertical; font: inherit; line-height: 1.5; }
.idea { font-size: 15px; }
.hint { margin-top: 10px; }
.three { display: grid; grid-template-columns: 1.3fr 1.3fr 1fr; gap: 14px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { background: var(--bg); border: 1px solid var(--line); border-radius: 999px; padding: 5px 11px; cursor: pointer; color: var(--text); font-size: 13px; }
.chip.on { background: var(--accent); border-color: var(--accent); color: #111; font-weight: 700; }
.aspects { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.aspect { background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 10px 6px; display: flex; flex-direction: column; align-items: center; gap: 4px; cursor: pointer; color: var(--text); }
.aspect.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
.box { border: 2px solid currentColor; border-radius: 3px; display: block; margin: 4px 0; opacity: .8; height: 39px; }
.aspect.on .box { color: var(--accent); }
select { width: 100%; }
.looks { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.subs { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; flex-direction: column; gap: 8px; }
.subs .looks { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; max-height: 470px; overflow-y: auto; padding: 2px; }
.subs .look { padding: 6px; gap: 6px; }
.subs .look b { font-size: 12.5px; line-height: 1.25; }
.subs-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.subs-search { width: 240px; }
.talk { width: 100%; margin-bottom: 10px; }
.talk button { flex: 1; }
.lang-label { margin-bottom: 4px; }
.props-title { margin: 12px 0 6px; }
.props { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
.look { background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 8px; display: flex; flex-direction: column; gap: 8px; cursor: pointer; color: var(--text); }
.look.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
.sw { aspect-ratio: 16 / 9; border-radius: 6px; display: block; width: 100%; object-fit: cover; }
.refs { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; }
.ref { position: relative; border-radius: 8px; overflow: hidden; border: 1px solid var(--line); aspect-ratio: 4 / 3; background: var(--bg); }
.ref img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ref .x { position: absolute; top: 6px; right: 6px; background: #000a; border: 0; color: #fff; border-radius: 50%; width: 24px; height: 24px; cursor: pointer; }
.summary { margin: 0 0 8px; }
@media (max-width: 1100px) { .three { grid-template-columns: 1fr; } .looks { grid-template-columns: repeat(3, 1fr); } }
</style>
