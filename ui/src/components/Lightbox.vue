<script setup>
// Large view of one take, with arrows to compare it with the other takes of the same shot or card.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { act, mediaUrl } from '../api'
import { t } from '../i18n'
const props = defineProps({ takes: Array, start: String })
const emit = defineEmits(['close'])
const i = ref(Math.max(0, props.takes.findIndex((x) => x.id === props.start)))
const tk = computed(() => props.takes[i.value])
function key(e) {
  if (e.key === 'Escape') emit('close')
  if (e.key === 'ArrowRight') i.value = (i.value + 1) % props.takes.length
  if (e.key === 'ArrowLeft') i.value = (i.value - 1 + props.takes.length) % props.takes.length
}
onMounted(() => window.addEventListener('keydown', key))
onBeforeUnmount(() => window.removeEventListener('keydown', key))
</script>

<template>
  <div class="modal" @click.self="emit('close')">
    <div class="box">
      <div class="row nowrap top">
        <b>{{ i + 1 }} / {{ takes.length }}</b>
        <span v-if="tk.verdict === 'approved'" class="pill ok">✓ {{ t('take.approved') }}</span>
        <span class="spacer"></span>
        <button v-if="tk.status === 'ready'" class="btn" @click="act('set_verdict', tk.id, tk.verdict === 'approved' ? null : 'approved')">✓ {{ t('take.approve') }}</button>
        <button v-if="tk.status === 'ready'" class="btn" @click="act('set_verdict', tk.id, tk.verdict === 'rejected' ? null : 'rejected')">✕ {{ t('take.reject') }}</button>
        <button class="btn" @click="emit('close')">{{ t('vo.close') }}</button>
      </div>
      <div class="stage">
        <button class="nav" @click="i = (i - 1 + takes.length) % takes.length">‹</button>
        <img v-if="tk.kind === 'image'" :src="mediaUrl(tk.file)" />
        <video v-else-if="tk.kind === 'video'" :src="mediaUrl(tk.file)" controls autoplay loop></video>
        <button class="nav" @click="i = (i + 1) % takes.length">›</button>
      </div>
      <div class="small muted prompt">{{ tk.prompt }}</div>
      <div class="strip">
        <button v-for="(x, k) in takes" :key="x.id" class="thumb" :class="{ on: k === i, ok: x.verdict === 'approved' }" @click="i = k">
          <img v-if="x.kind === 'image' && x.file" :src="mediaUrl(x.file)" />
          <video v-else-if="x.file" :src="mediaUrl(x.file)" muted preload="metadata"></video>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.box { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px; width: min(1300px, 94vw); max-height: 94vh; display: flex; flex-direction: column; gap: 10px; }
.stage { display: flex; align-items: center; gap: 8px; min-height: 0; }
.stage img, .stage video { flex: 1; min-width: 0; max-height: 66vh; object-fit: contain; background: #000; border-radius: 8px; }
.nav { background: var(--panel2); border: 1px solid var(--line); color: var(--text); font-size: 26px; width: 40px; height: 60px; border-radius: 8px; cursor: pointer; }
.prompt { max-height: 60px; overflow: auto; }
.strip { display: flex; gap: 6px; overflow-x: auto; }
.thumb { width: 110px; flex: none; aspect-ratio: 16 / 9; padding: 0; border: 2px solid transparent; border-radius: 6px; overflow: hidden; background: #000; cursor: pointer; }
.thumb.on { border-color: var(--accent); }
.thumb.ok { box-shadow: 0 0 0 2px var(--ok) inset; }
.thumb img, .thumb video { width: 100%; height: 100%; object-fit: cover; }
</style>
