<script setup>
defineProps({ title: String, subtitle: String })
</script>

<template>
  <header class="page-head">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="subtitle" class="muted">{{ subtitle }}</p>
    </div>
    <div class="row"><slot /></div>
  </header>
</template>
