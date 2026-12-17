<script setup>
// Step 3: a card per character, place and prop. A kept reference sheet is "locked" and used in every shot.
import { computed, ref } from 'vue'
import { act, call, defaultImageModel, talks, mediaUrl, okToSpend, priceOf, runJob, shotsOf, store, visibleTakes } from '../api'
import Optimize from '../components/Optimize.vue'
import { lang, num, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import TakeCard from '../components/TakeCard.vue'
import Lightbox from '../components/Lightbox.vue'
import VoicePicker from '../components/VoicePicker.vue'

const cards = computed(() => store.project.cast || [])
const voiceFor = ref(null)
const box = ref(null)
const ICON = { character: '👤', place: '🏠', prop: '📦' }
const SHEET_MODEL = computed(() => defaultImageModel('final'))
const sheetCost = computed(() => priceOf('image', { model: SHEET_MODEL.value }))
const inShots = (id) => shotsOf().filter((s) => s.cast.includes(id)).length
async function addPhotos(c) {
  const r = await call('pick_images', true)
  if (r.paths?.length) await act('add_card_refs', c.id, r.paths)
}
function sheets(c) { return visibleTakes('cast', c.id, 'image') }
function makeSheets(c) {
  if (okToSpend(sheetCost.value != null ? sheetCost.value * 2 : null, t)) act('generate_sheet', c.id, 2)
}
let audio = null
function playVoice(c) {
  if (audio) audio.pause()
  const url = c.voice.preview_url || (c.voice.preview_file ? mediaUrl(c.voice.preview_file) : null)
  if (url) { audio = new Audio(url); audio.play() }
}
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('ca.title')" :subtitle="t('ca.sub')">
      <button class="btn" @click="act('add_card', 'character')">{{ t('ca.add.character') }}</button>
      <button class="btn" @click="act('add_card', 'place')">{{ t('ca.add.place') }}</button>
      <button class="btn" @click="act('add_card', 'prop')">{{ t('ca.add.prop') }}</button>
    </PageHeader>

    <div v-if="!cards.length" class="empty">{{ t('ca.empty') }}</div>

    <div v-for="c in cards" :key="c.id" class="card cardrow" :class="{ locked: c.sheet }">
      <div class="left">
        <div class="row nowrap">
          <span class="ico">{{ ICON[c.kind] }}</span>
          <input class="name" :value="c.name" :placeholder="t('ca.name')" @change="act('update_card', c.id, { name: $event.target.value })" />
          <select :value="c.kind" @change="act('update_card', c.id, { kind: $event.target.value })">
            <option value="character">{{ t('kind.character') }}</option><option value="place">{{ t('kind.place') }}</option><option value="prop">{{ t('kind.prop') }}</option>
          </select>
        </div>
        <span class="small muted">{{ t('ca.shots', { n: inShots(c.id) }) }}</span>
        <label>{{ t('ca.desc') }}<textarea rows="3" :value="c.description" @change="act('update_card', c.id, { description: $event.target.value })"></textarea></label>
        <Optimize kind="card" :text="c.description" ref-type="card" :ref-id="c.id" @apply="(v) => act('update_card', c.id, { description: v })" />
        <div>
          <div class="row nowrap small muted">{{ t('ca.photos') }}<span class="spacer"></span><button class="link" @click="addPhotos(c)">{{ t('ca.addphotos') }}</button></div>
          <div v-if="c.refs?.length" class="photos">
            <div v-for="r in c.refs" :key="r.id" class="photo"><img :src="mediaUrl(r.file)" /><button class="x" @click="act('remove_card_ref', c.id, r.id)">✕</button></div>
          </div>
        </div>
        <div v-if="c.kind === 'character' && talks()" class="voice">
          <span class="small muted">🎙 {{ t('ca.voice') }}</span>
          <template v-if="c.voice">
            <button class="btn" @click="playVoice(c)">▶</button><b>{{ c.voice.name }}</b>
            <button class="link" @click="voiceFor = c">{{ t('ca.voice.change') }}</button>
          </template>
          <button v-else class="btn primary" @click="voiceFor = c">{{ t('ca.voice.choose') }}</button>
        </div>
        <button class="link bad del" @click="act('delete_card', c.id)">🗑 {{ t('ca.delete') }}</button>
      </div>

      <div class="right">
        <div class="row nowrap">
          <b>{{ t('ca.sheet') }}</b>
          <span v-if="c.sheet" class="pill ok">🔒 {{ t('ca.locked') }}</span>
          <span class="spacer"></span>
          <span class="small muted">{{ sheetCost === 0 ? t('cost.chatgpt') : sheetCost != null ? t('take.est', { n: num(sheetCost * 2) }) : t('cost.unknown') }}</span>
          <button class="btn primary" :disabled="!c.description && !c.refs?.length" @click="makeSheets(c)">✨ {{ t('ca.sheet.make') }}</button>
        </div>
        <div v-if="sheets(c).length" class="takes">
          <TakeCard v-for="tk in sheets(c)" :key="tk.id" :take="tk" :aspect="c.kind === 'place' ? '16:9' : '1:1'" small @open="box = { takes: sheets(c).filter((x) => x.file), start: tk.id }" />
        </div>
        <div v-else class="nosheet muted small">{{ t('ca.nosheet') }}</div>
      </div>
    </div>

    <VoicePicker v-if="voiceFor" :card="voiceFor" @close="voiceFor = null" />
    <Lightbox v-if="box" :takes="box.takes" :start="box.start" @close="box = null" />
  </div>
</template>

<style scoped>
.wide { max-width: 1200px; }
.cardrow { display: grid; grid-template-columns: 340px 1fr; gap: 18px; }
.cardrow.locked { border-color: #23462b; }
.left { display: flex; flex-direction: column; gap: 8px; }
.right { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.ico { font-size: 22px; }
.name { flex: 1; font-size: 16px; font-weight: 600; min-width: 0; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
textarea { width: 100%; resize: vertical; color: var(--text); }
.photos { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin-top: 6px; }
.photo { position: relative; aspect-ratio: 1; border-radius: 6px; overflow: hidden; border: 1px solid var(--line); }
.photo img { width: 100%; height: 100%; object-fit: cover; }
.photo .x { position: absolute; top: 3px; right: 3px; background: #000a; color: #fff; border: 0; border-radius: 50%; width: 20px; height: 20px; cursor: pointer; font-size: 11px; }
.voice { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.takes { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 10px; }
.nosheet { border: 1px dashed var(--line); border-radius: 10px; padding: 40px; text-align: center; }
.del { align-self: flex-start; margin-top: auto; }
.link.bad { color: var(--bad); }
</style>
