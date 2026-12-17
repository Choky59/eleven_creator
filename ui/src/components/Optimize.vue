<script setup>
// "✨ Optimize" next to a text box: Claude keeps the idea and adds what is missing for that kind of text
// (a picture prompt gets light, lens and framing; a line of dialogue gets a delivery tag…). Undo puts the old text back.
import { ref } from 'vue'
import { call, notify } from '../api'
import { lang, t } from '../i18n'

const props = defineProps({
  kind: { type: String, required: true },   // see OPTIMIZE in app/planner.py
  text: { type: String, default: '' },
  refType: { type: String, default: '' },   // shot | scene | card
  refId: { type: String, default: '' },
})
const emit = defineEmits(['apply'])
const busy = ref(false)
async function go() {
  if (busy.value) return
  busy.value = true
  const old = props.text || ''
  const r = await call('optimize_text', props.kind, old, props.refType, props.refId, lang.code)
  busy.value = false
  if (r.error) return notify(r.error, 'error')
  emit('apply', r.text)
  notify(t('opt.done', { what: (r.added || []).join(', ') || '—' }), 'info', () => emit('apply', old))
}
</script>

<template>
  <button type="button" class="opt" :class="{ busy }" :disabled="busy" :title="t('opt.tip')" @click="go">
    <span v-if="busy" class="spinner"></span><span v-else>✨</span> {{ busy ? t('opt.busy') : t('opt.go') }}
  </button>
</template>

<style scoped>
.opt { display: inline-flex; align-items: center; gap: 5px; background: #f0883e18; border: 1px solid #5a3418; color: var(--accent);
  border-radius: 999px; padding: 3px 10px; font-size: 12px; cursor: pointer; white-space: nowrap; align-self: flex-start; }
.opt:hover:not(:disabled) { background: #f0883e30; }
.opt.busy { opacity: .8; cursor: wait; }
.opt .spinner { width: 11px; height: 11px; }
</style>
