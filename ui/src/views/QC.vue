<script setup>
// Step 9: media-qc on the exported film, explained in plain words.
import { computed } from 'vue'
import { call, runJob, store } from '../api'
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'

const p = computed(() => store.project)
const q = computed(() => p.value.qc)
const TONE = { pass: 'ok', fail: 'bad', warn: 'warn', skip: '' }
const count = (st) => (q.value?.results || []).filter((r) => r.status === st).length
const tiles = computed(() => [
  { value: count('pass'), label: '✓', tone: 'ok' },
  { value: count('fail'), label: '✕', tone: count('fail') ? 'bad' : '' },
  { value: count('warn'), label: '!', tone: count('warn') ? 'warn' : '' },
])
const fmt = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`
</script>

<template>
  <div class="stack">
    <PageHeader :title="t('qc.title')" :subtitle="t('qc.sub')">
      <button class="btn primary" :disabled="store.job.running || !p.export" @click="runJob('run_qc')">{{ t('qc.go') }}</button>
    </PageHeader>
    <template v-if="q">
      <div class="card verdict" :class="q.passed ? 'pass' : 'fail'">
        <div class="big">{{ q.passed ? '✓' : '!' }}</div>
        <h2 class="grow">{{ q.passed ? t('qc.pass') : t('qc.fail') }}</h2>
        <button class="btn" @click="call('open_path', q.html)">{{ t('qc.report') }}</button>
      </div>
      <Tiles :tiles="tiles" />
      <div class="card">
        <table class="clean">
          <tr v-for="r in q.results" :key="r.check">
            <td style="width:40px"><span class="pill" :class="TONE[r.status]">{{ { pass: '✓', fail: '✕', warn: '!', skip: '–' }[r.status] }}</span></td>
            <td style="width:140px"><b>{{ r.check }}</b></td>
            <td class="muted">{{ r.message }}
              <div v-for="(i, k) in r.issues" :key="k" class="small">{{ t('qc.at', { t: fmt(i.start) }) }} · {{ i.note }}</div></td>
          </tr>
        </table>
      </div>
    </template>
    <div v-else class="hint">{{ t('qc.sub') }}</div>
  </div>
</template>

<style scoped>
.verdict { display: flex; align-items: center; gap: 14px; }
.verdict h2 { margin: 0; font-size: 20px; }
.big { font-size: 30px; font-weight: 700; width: 48px; height: 48px; display: grid; place-items: center; border-radius: 50%; border: 2px solid currentColor; }
.verdict.pass { color: var(--ok); } .verdict.fail { color: var(--bad); }
.verdict .btn { color: var(--text); }
.grow { flex: 1; }
</style>
