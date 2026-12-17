<script setup>
// Step 8: the MP4 (and subtitles), then optionally the same edit as a DaVinci Resolve timeline.
import { computed, onMounted, ref } from 'vue'
import { call, mediaUrl, runJob, store } from '../api'
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'

const p = computed(() => store.project)
const ex = computed(() => p.value.export)
const busy = computed(() => store.job.running)
const rs = ref(null)
const checking = ref(false)
async function checkResolve() { checking.value = true; rs.value = await call('resolve_status'); checking.value = false }
onMounted(checkResolve)
const when = computed(() => (ex.value?.created ? new Date(ex.value.created * 1000).toLocaleString() : ''))
const sent = computed(() => p.value.resolve)
const tiles = computed(() => ex.value ? [
  { value: `${ex.value.size[0]}×${ex.value.size[1]}`, label: 'MP4' },
  { value: `${Math.round(ex.value.length || 0)} s`, label: t('ed.length') },
  { value: ex.value.clips.length, label: t('ed.video') },
  { value: t('ex.subs', { n: ex.value.subtitles || 0 }), label: 'SRT' },
] : [])
</script>

<template>
  <div class="stack">
    <PageHeader :title="t('ex.title')" :subtitle="t('ex.sub')">
      <button class="btn primary" :disabled="busy" @click="runJob('export_film')">{{ ex ? t('ex.again') : t('ex.go') }}</button>
    </PageHeader>

    <template v-if="ex">
      <div class="card film">
        <video :src="mediaUrl(ex.file) + '?v=' + (ex.created || '') + '#t=1'" controls class="player" :style="{ aspectRatio: `${ex.size[0]} / ${ex.size[1]}` }"></video>
        <div class="side">
          <div class="done">✓ {{ t('ex.done', { at: when }) }}</div>
          <Tiles :tiles="tiles" />
          <div v-if="ex.missing" class="warnline bad">{{ t('ex.warn.missing', { n: ex.missing }) }}</div>
          <div v-if="ex.stills" class="warnline">{{ t('ex.warn.stills', { n: ex.stills }) }}</div>
          <div v-if="ex.drafts" class="warnline">{{ t('ex.warn.drafts', { n: ex.drafts }) }}</div>
          <button class="btn" @click="call('open_export')">📂 {{ t('ex.folder') }}</button>
        </div>
      </div>

      <div class="card">
        <div class="row nowrap">
          <span class="dot" :class="rs?.running ? 'on' : 'off'"></span>
          <h3 class="grow">{{ t('ex.resolve') }}</h3>
          <button class="btn" :disabled="checking" @click="checkResolve">{{ t('ex.check') }}</button>
          <button class="btn primary" :disabled="busy || !rs?.running" @click="runJob('send_to_resolve')">{{ t('ex.resolve.send') }}</button>
        </div>
        <div class="small muted">{{ rs?.running ? t('ex.resolve.on', { v: rs.version || '', p: rs.project || '' }) : t('ex.resolve.off') }}</div>
        <div v-if="sent" class="sent">✓ {{ t('ex.resolve.sent', { t: sent.timeline, c: sent.clips, a: sent.audio }) }}</div>
      </div>
    </template>
    <div v-else class="hint">{{ t('ex.sub') }}</div>
  </div>
</template>

<style scoped>
.film { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(260px, 1fr); gap: 18px; align-items: start; }
.player { width: 100%; max-height: 60vh; background: #000; border-radius: 8px; }
.side { display: flex; flex-direction: column; gap: 10px; }
.done { color: var(--ok); font-weight: 600; }
.warnline { font-size: 13px; padding: 8px 10px; border-radius: 8px; background: rgba(240, 180, 60, .1); color: var(--warn); }
.warnline.bad { background: rgba(230, 80, 80, .1); color: var(--bad); }
.dot { width: 10px; height: 10px; border-radius: 50%; }
.dot.on { background: var(--ok); } .dot.off { background: var(--bad); }
.grow { flex: 1; margin: 0; }
.sent { margin-top: 8px; color: var(--ok); font-size: 13px; }
</style>
