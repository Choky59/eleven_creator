<script setup>
// Plays a stretch (start..end, in seconds) of a proxy in a loop.
import { ref, watch } from 'vue'
const props = defineProps({ src: String, start: Number, end: Number, title: String })
const emit = defineEmits(['close'])
const v = ref(null)
function seek() { if (v.value) { v.value.currentTime = props.start; v.value.play().catch(() => {}) } }
function tick() { if (v.value && v.value.currentTime >= props.end) seek() }
watch(() => [props.src, props.start], seek)
</script>

<template>
  <div class="modal" @click.self="emit('close')">
    <div class="modal-box">
      <div class="row" style="margin-bottom:8px"><b>{{ title }}</b><span class="spacer"></span><button class="btn" @click="emit('close')">Close</button></div>
      <video ref="v" :src="src" width="960" controls @loadedmetadata="seek" @timeupdate="tick"></video>
    </div>
  </div>
</template>
