<script setup>
// What this PC needs, with a button for whatever is missing. The ElevenLabs key is checked by Python; the window
// only sees whether it works and the credits, never the key.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { call, notify, store } from '../api'
import { num, t } from '../i18n'
const s = ref(null)
const key = ref('')
let timer = null
async function check(refresh = true) {
  const r = await call('setup_status', refresh)
  if (!r.error) {
    s.value = r
    Object.assign(store.init, { credentials: r.credentials, eleven: r.eleven, chatgpt: r.chatgpt, image_maker: r.image_maker })
  }
}
onMounted(() => check(false))
onBeforeUnmount(() => clearInterval(timer))
function poll() { clearInterval(timer); let n = 0; timer = setInterval(() => { check(); if (++n > 100) clearInterval(timer) }, 3000) }
async function run(method) { const r = await call(method); if (r.error) notify(r.error, 'error'); else poll() }
async function saveKey() {
  const r = await call('save_eleven_key', key.value)
  key.value = ''
  if (!r.error) { store.init.eleven = r; s.value.eleven = r }
}
const cc = computed(() => s.value?.credentials.claude_code || {})
const el = computed(() => s.value?.eleven || {})
const claudeOk = computed(() => s.value?.credentials.ok)
const gpt = computed(() => s.value?.chatgpt || {})
async function maker(who) {
  const r = await call('set_image_maker', who)
  if (!r.error) { s.value.image_maker = who; store.init.image_maker = who }
}
const allOk = computed(() => s.value && s.value.ffmpeg && claudeOk.value && el.value.ok)
</script>

<template>
  <div v-if="s" class="card setup" :class="{ good: allOk }">
    <div class="panel-title"><span class="pill" :class="allOk ? 'ok' : 'warn'">{{ allOk ? t('setup.ready') : t('setup.setup') }}</span>
      <h3>{{ allOk ? t('setup.all') : t('setup.some') }}</h3>
      <span class="spacer"></span><button class="link" @click="check()">{{ t('setup.check') }}</button></div>
    <div class="items">
      <div class="it">
        <span :class="el.ok ? 'ok' : 'warn'">{{ el.ok ? '✓' : '!' }}</span>
        <div><b>ElevenLabs</b>
          <div class="small muted">{{ el.ok ? t('setup.eleven.ok', { tier: el.tier, left: num(el.left), how: el.how }) : el.has_key ? t('setup.eleven.bad', { error: el.error }) : t('setup.eleven.no') }}</div>
          <div v-if="!el.ok" class="row nowrap keyrow">
            <input type="password" v-model="key" :placeholder="t('setup.eleven.paste')" autocomplete="off" />
            <button class="btn primary" :disabled="!key" @click="saveKey">{{ t('setup.eleven.save') }}</button>
            <button class="link" @click="call('open_url', 'https://elevenlabs.io/app/developers/api-keys')">{{ t('setup.eleven.get') }}</button>
          </div>
        </div>
        <span></span>
      </div>
      <div class="it">
        <span :class="claudeOk ? 'ok' : 'warn'">{{ claudeOk ? '✓' : '!' }}</span>
        <div><b>Claude</b><div class="small muted">{{ claudeOk ? (s.credentials.provider === 'subscription' ? t('setup.claude.sub') : t('setup.claude.api')) : t('setup.claude.no') }}</div></div>
        <template v-if="!claudeOk">
          <button v-if="!cc.installed" class="btn primary" @click="run('claude_install')">{{ t('setup.claude.install') }}</button>
          <button v-else class="btn primary" @click="run('claude_login')">{{ t('setup.claude.login') }}</button>
        </template>
        <span v-else></span>
      </div>
      <div class="it">
        <span :class="gpt.ok ? 'ok' : 'muted'">{{ gpt.ok ? '✓' : '–' }}</span>
        <div><b>{{ t('setup.chatgpt') }}</b>
          <div class="small muted">{{ gpt.ok ? t('setup.chatgpt.ok', { v: gpt.version || '' }) : gpt.method === 'api' ? t('setup.chatgpt.api') : t('setup.chatgpt.no') }}</div>
          <div class="row small maker">{{ t('setup.pictures') }}
            <div class="seg">
              <button :class="{ on: s.image_maker === 'chatgpt' }" :disabled="!gpt.ok" @click="maker('chatgpt')">{{ t('setup.pictures.chatgpt') }}</button>
              <button :class="{ on: s.image_maker !== 'chatgpt' }" @click="maker('eleven')">{{ t('setup.pictures.eleven') }}</button>
            </div>
          </div>
        </div>
        <template v-if="!gpt.ok">
          <button v-if="!gpt.installed" class="btn" @click="run('chatgpt_install')">{{ t('setup.chatgpt.install') }}</button>
          <button v-else class="btn primary" @click="run('chatgpt_login')">{{ t('setup.chatgpt.login') }}</button>
        </template>
        <span v-else></span>
      </div>
      <div class="it">
        <span :class="s.ffmpeg ? 'ok' : 'warn'">{{ s.ffmpeg ? '✓' : '!' }}</span>
        <div><b>FFmpeg</b><div class="small muted">{{ t('setup.ffmpeg') }}</div></div>
        <button v-if="!s.ffmpeg" class="btn primary" @click="run('ffmpeg_install')">{{ t('setup.ffmpeg.btn') }}</button>
        <span v-else></span>
      </div>
      <div v-if="s.gpu" class="it">
        <span :class="s.gpu.nvidia ? 'ok' : 'muted'">{{ s.gpu.nvidia ? '✓' : '–' }}</span>
        <div><b>{{ t('setup.gpu') }}</b><div class="small muted">{{ s.gpu.nvidia ? t('setup.gpu.yes', { name: s.gpu.name }) : t('setup.gpu.no') }}</div></div>
        <span></span>
      </div>
      <div class="it">
        <span :class="s.resolve ? 'ok' : 'muted'">{{ s.resolve ? '✓' : '–' }}</span>
        <div><b>{{ t('setup.resolve') }}</b><div class="small muted">{{ t('setup.resolve.no') }}</div></div>
        <button v-if="!s.resolve" class="btn" @click="call('open_url', 'https://www.blackmagicdesign.com/products/davinciresolve/studio')">{{ t('setup.resolve.get') }}</button>
        <span v-else></span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.setup { margin-bottom: 18px; }
.setup.good { border-color: #23462b; }
.items { display: flex; flex-direction: column; gap: 8px; }
.it { display: grid; grid-template-columns: 22px 1fr auto; align-items: center; gap: 10px; background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
.it > span { font-weight: 700; text-align: center; }
.keyrow { margin-top: 8px; }
.maker { margin-top: 6px; gap: 8px; align-items: center; color: var(--muted); }
.maker .seg button { padding: 4px 10px; font-size: 12px; }
.maker .seg button:disabled { opacity: .45; cursor: not-allowed; }
.keyrow input { flex: 1; max-width: 360px; }
</style>
