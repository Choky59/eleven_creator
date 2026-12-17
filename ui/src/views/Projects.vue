<script setup>
import { ref } from 'vue'
import { act, mediaUrl, store } from '../api'
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import SetupCheck from '../components/SetupCheck.vue'

const name = ref('')
const template = ref('short')
const TEMPLATES = [
  { id: 'short', icon: '🎬' }, { id: 'ad', icon: '📣' }, { id: 'music', icon: '🎵' }, { id: 'explainer', icon: '💡' },
]
const STEP_KEYS = ['', 'idea', 'script', 'cast', 'board', 'animate', 'sound', 'edit', 'export', 'qc']
async function create() { if (name.value.trim()) await act('new_project', name.value.trim(), template.value) }
function cover(pr) { return pr.cover ? `/media/${encodeURIComponent(pr.name)}/${pr.cover.split('/').map(encodeURIComponent).join('/')}` : '' }
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('p.title')" :subtitle="t('p.sub')" />
    <SetupCheck />

    <div class="card">
      <div class="panel-title"><h3>{{ t('p.new') }}</h3></div>
      <div class="small muted label">{{ t('p.kind') }}</div>
      <div class="tpls">
        <button v-for="tp in TEMPLATES" :key="tp.id" class="tpl" :class="{ on: template === tp.id }" @click="template = tp.id">
          <span class="ico">{{ tp.icon }}</span>
          <b>{{ t('tpl.' + tp.id) }}</b>
          <span class="small muted">{{ t('tpl.' + tp.id + '.d') }}</span>
        </button>
      </div>
      <div class="row nowrap create">
        <input v-model="name" :placeholder="t('p.name.ph')" :aria-label="t('p.name')" @keyup.enter="create" />
        <button class="btn primary" :disabled="!name.trim()" @click="create">{{ t('p.create') }} →</button>
      </div>
    </div>

    <div v-if="store.init.projects.length" class="films">
      <button v-for="pr in store.init.projects" :key="pr.name" class="film" @click="act('open_project', pr.name)">
        <div class="poster" :style="pr.cover ? { backgroundImage: `url(${cover(pr)})` } : {}">
          <span v-if="!pr.cover" class="ico">🎞️</span>
        </div>
        <div class="meta">
          <b>{{ pr.title || pr.name }}</b>
          <span class="small muted clamp">{{ pr.idea || '—' }}</span>
          <span class="small muted">{{ t('p.shots', { n: pr.shots }) }} · {{ t('p.takes', { n: pr.takes }) }} · {{ t('p.step', { step: t('s.' + (STEP_KEYS[pr.step] || 'idea')) }) }}</span>
        </div>
      </button>
    </div>
    <div v-else class="empty">{{ t('p.none') }}</div>
  </div>
</template>

<style scoped>
.wide { max-width: 1100px; }
.label { margin-bottom: 8px; }
.tpls { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.tpl { background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 4px; text-align: left; cursor: pointer; color: var(--text); }
.tpl:hover { border-color: var(--muted); }
.tpl.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent) inset; }
.tpl .ico { font-size: 22px; }
.create { margin-top: 14px; }
.create input { flex: 1; font-size: 15px; padding: 10px 12px; }
.films { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.film { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; padding: 0; text-align: left; cursor: pointer; color: var(--text); display: flex; flex-direction: column; }
.film:hover { border-color: var(--accent); }
.poster { aspect-ratio: 16 / 9; background: var(--panel2) center / cover; display: grid; place-items: center; }
.poster .ico { font-size: 34px; opacity: .6; }
.meta { padding: 10px 12px 12px; display: flex; flex-direction: column; gap: 3px; }
.clamp { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
@media (max-width: 1000px) { .tpls { grid-template-columns: repeat(2, 1fr); } }
</style>
