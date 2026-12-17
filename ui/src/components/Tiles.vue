<script setup>
// A row of number tiles: [{ value, label, tone: 'ok'|'accent'|'bad'|'warn'|'' }]
defineProps({ tiles: Array })
</script>

<template>
  <div class="tiles" :style="{ gridTemplateColumns: `repeat(${tiles.length}, 1fr)` }">
    <div v-for="t in tiles" :key="t.label" class="tile">
      <b :class="t.tone">{{ t.value }}</b><span>{{ t.label }}</span>
    </div>
  </div>
</template>
