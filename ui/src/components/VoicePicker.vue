<script setup>
// Pick a voice for a character: one of the account's voices, one from the ElevenLabs library, or a new one
// designed from a description (three previews to choose from).
import { computed, onMounted, ref } from 'vue'
import { act, call, mediaUrl, notify, runJob, store } from '../api'
import { t } from '../i18n'
import Optimize from './Optimize.vue'
const props = defineProps({ card: Object })
const emit = defineEmits(['close'])
const tab = ref('mine')
const q = ref('')
const list = ref([])
const loading = ref(false)
const desc = ref(props.card.voice_brief || '')
let audio = null
const playing = ref('')

async function load() {
  if (tab.value === 'design') return
  loading.value = true
  const r = await call('voices', tab.value, q.value)
  loading.value = false
  if (r.error) return notify(r.error, 'error')
  list.value = r.voices
}
onMounted(load)
function play(url, id) {
  if (audio) audio.pause()
  if (playing.value === id) { playing.value = ''; return }
  audio = new Audio(url)
  audio.onended = () => { playing.value = '' }
  audio.play()
  playing.value = id
}
async function use(v) {
  if (audio) audio.pause()
  const r = await act('set_card_voice', props.card.id, v)
  if (r) emit('close')
}
const designs = computed(() => store.project.cast.find((c) => c.id === props.card.id)?.voice_designs || [])
async function keep(d) {
  if (audio) audio.pause()
  const r = await act('keep_designed_voice', props.card.id, d.generated_voice_id)
  if (r) emit('close')
}
</script>

<template>
  <div class="modal" @click.self="emit('close')">
    <div class="box">
      <div class="row nowrap"><h3>{{ t('vo.title', { name: card.name }) }}</h3><span class="spacer"></span><button class="btn" @click="emit('close')">{{ t('vo.close') }}</button></div>
      <p v-if="card.voice_brief" class="small muted">“{{ card.voice_brief }}”</p>
      <div class="tabs">
        <button :class="{ on: tab === 'mine' }" @click="tab = 'mine'; load()">{{ t('vo.mine') }}</button>
        <button :class="{ on: tab === 'library' }" @click="tab = 'library'; load()">{{ t('vo.library') }}</button>
        <button :class="{ on: tab === 'design' }" @click="tab = 'design'">✨ {{ t('vo.design') }}</button>
      </div>

      <template v-if="tab !== 'design'">
        <div class="row nowrap"><input v-model="q" :placeholder="t('vo.search')" @keyup.enter="load" style="flex:1" /><button class="btn" @click="load">🔍</button></div>
        <p v-if="tab === 'library'" class="small muted">{{ t('vo.added') }}</p>
        <div class="list">
          <div v-if="loading" class="row"><span class="spinner"></span></div>
          <div v-else-if="!list.length" class="muted small">{{ t('vo.none') }}</div>
          <div v-for="v in list" :key="v.voice_id" class="voice">
            <button class="play" :disabled="!v.preview_url" @click="play(v.preview_url, v.voice_id)">{{ playing === v.voice_id ? '■' : '▶' }}</button>
            <div class="info"><b>{{ v.name }}</b>
              <span class="small muted">{{ [v.gender, v.age, v.accent, v.use_case].filter(Boolean).join(' · ') }}</span>
              <span v-if="v.description" class="small muted clamp">{{ v.description }}</span></div>
            <button class="btn primary" @click="use(v)">{{ t('vo.use') }}</button>
          </div>
        </div>
      </template>

      <template v-else>
        <p class="small muted">{{ t('vo.design.tip') }}</p>
        <textarea v-model="desc" rows="3" :placeholder="t('vo.design.ph')"></textarea>
        <Optimize kind="voice" :text="desc" ref-type="card" :ref-id="card.id" @apply="(v) => (desc = v)" />
        <button class="btn primary" :disabled="!desc || store.job.running" @click="runJob('design_voice', card.id, desc, '')">{{ store.job.running ? '…' : t('vo.design.go') }}</button>
        <div class="list">
          <div v-for="(d, i) in designs" :key="d.generated_voice_id" class="voice">
            <button class="play" @click="play(mediaUrl(d.file), d.generated_voice_id)">{{ playing === d.generated_voice_id ? '■' : '▶' }}</button>
            <div class="info"><b>#{{ i + 1 }}</b></div>
            <button class="btn primary" @click="keep(d)">{{ t('vo.design.keep') }}</button>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.box { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 16px; width: min(720px, 94vw); max-height: 88vh; display: flex; flex-direction: column; gap: 10px; }
h3 { margin: 0; }
.tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--line); }
.tabs button { background: none; border: 0; color: var(--muted); padding: 8px 12px; cursor: pointer; border-bottom: 2px solid transparent; }
.tabs button.on { color: var(--text); border-bottom-color: var(--accent); }
.list { overflow-y: auto; display: flex; flex-direction: column; gap: 6px; min-height: 80px; }
.voice { display: grid; grid-template-columns: 36px 1fr auto; gap: 10px; align-items: center; background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
.play { width: 32px; height: 32px; border-radius: 50%; border: 1px solid var(--line); background: var(--panel2); color: var(--accent); cursor: pointer; }
.info { display: flex; flex-direction: column; min-width: 0; }
.clamp { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
textarea { width: 100%; resize: vertical; }
</style>
