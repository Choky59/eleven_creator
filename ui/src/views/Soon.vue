<script setup>
import { t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
defineProps({ step: String })
</script>

<template>
  <div class="stack">
    <PageHeader :title="t('s.' + step)" />
    <div class="empty"><b>{{ t('soon.title') }}</b><br />{{ t('soon.body') }}</div>
  </div>
</template>
