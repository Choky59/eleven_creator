<script setup>
// Every take of the film in one place: search prompts, copy them, reuse a picture elsewhere, recover lost generations.
import { computed, ref } from 'vue'
import { act, call, mediaUrl, notify, store } from '../api'
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import TakeCard from '../components/TakeCard.vue'
import Lightbox from '../components/Lightbox.vue'

const p = computed(() => store.project)
const kind = ref('all')
const kept = ref(false)
const q = ref('')
const AUDIO = ['tts', 'dialogue', 'sfx', 'music']
const takes = computed(() => Object.values(p.value.takes || {}).reverse()
  .filter((x) => !x.hidden)
  .filter((x) => kind.value === 'all' || (kind.value === 'audio' ? AUDIO.includes(x.kind) : x.kind === kind.value))
  .filter((x) => !kept.value || x.verdict === 'approved')
  .filter((x) => !q.value || (x.prompt || '').toLowerCase().includes(q.value.toLowerCase()))
  .sort((a, b) => String(b.created || '').localeCompare(String(a.created || ''))))
const open = ref(null)
function copy(x) { navigator.clipboard.writeText(x.prompt || ''); notify(t('li.copied')) }

const rkind = ref('image')
const rec = ref(null)
const loading = ref(false)
async function loadRecover() { loading.value = true; rec.value = await call('recover_list', rkind.value); loading.value = false }
async function bring(id) { await act('recover_import', rkind.value, id); rec.value.items = rec.value.items.filter((x) => x.id !== id) }
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('li.title')" :subtitle="t('li.sub')" />
    <div class="row">
      <div class="seg"><button v-for="k in ['all', 'image', 'video', 'audio']" :key="k" :class="{ on: kind === k }" @click="kind = k">{{ t('li.' + k) }}</button></div>
      <label class="check"><input type="checkbox" v-model="kept" /> {{ t('li.kept') }}</label>
      <input v-model="q" class="search" :placeholder="t('li.search')" />
    </div>
    <div v-if="takes.length" class="grid">
      <div v-for="x in takes" :key="x.id" class="item">
        <TakeCard :take="x" @open="open = x" />
        <div class="meta small">
          <div class="prompt" :title="x.prompt">{{ x.prompt }}</div>
          <div class="muted">{{ x.model }}<span v-if="x.seed"> · {{ t('li.seed') }} {{ x.seed }}</span></div>
          <button class="link" @click="copy(x)">{{ t('li.copy') }}</button>
        </div>
      </div>
    </div>
    <div v-else class="hint">{{ t('li.none') }}</div>

    <div class="card">
      <div class="row nowrap"><h3 class="grow">{{ t('li.recover') }}</h3>
        <div class="seg"><button v-for="k in ['image', 'video']" :key="k" :class="{ on: rkind === k }" @click="rkind = k; rec = null">{{ t('li.' + k) }}</button></div>
        <button class="btn" :disabled="loading" @click="loadRecover">{{ t('li.recover') }}</button></div>
      <div class="small muted">{{ t('li.recover.sub') }}</div>
      <div v-if="rec?.items?.length" class="grid rec">
        <div v-for="x in rec.items" :key="x.id" class="item">
          <img v-if="rkind === 'image'" :src="x.url" /><video v-else :src="x.url" muted controls preload="metadata"></video>
          <button class="btn" @click="bring(x.id)">{{ t('li.import') }}</button>
        </div>
      </div>
      <div v-else-if="rec" class="small muted">{{ t('li.none') }}</div>
    </div>
    <Lightbox v-if="open" :takes="takes.filter((x) => x.kind === open.kind)" :start="open.id" @close="open = null" />
  </div>
</template>

<style scoped>
.wide { max-width: 1250px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 14px; }
.item { display: flex; flex-direction: column; gap: 6px; }
.meta { display: flex; flex-direction: column; gap: 2px; }
.prompt { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.link { background: none; border: 0; color: var(--accent); padding: 0; cursor: pointer; text-align: left; font-size: 12px; }
.search { flex: 1; min-width: 200px; }
.check { display: flex; gap: 6px; align-items: center; font-size: 13px; }
.grow { flex: 1; margin: 0; }
.rec img, .rec video { width: 100%; border-radius: 8px; background: #000; }
.rec { margin-top: 10px; }
</style>
