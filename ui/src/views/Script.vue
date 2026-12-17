<script setup>
// Step 2: Claude writes scenes and shots; every field stays editable. Saves when a field loses focus.
import { computed, ref } from 'vue'
import { talks, act, call, notify, runJob, store } from '../api'
import { lang, t } from '../i18n'
import PageHeader from '../components/PageHeader.vue'
import Tiles from '../components/Tiles.vue'
import Optimize from '../components/Optimize.vue'

const p = computed(() => store.project)
const sc = computed(() => p.value.script)
const cast = computed(() => p.value.cast || [])
const shots = computed(() => (sc.value?.scenes || []).flatMap((s) => s.shots))
const total = computed(() => shots.value.reduce((a, s) => a + Number(s.duration || 0), 0))
const claudeOk = computed(() => store.init.credentials?.ok)
const optsOf = (table) => store.init.catalog[table] || {}
const open = ref({})          // shot id -> prompts panel open
const ask = ref({})           // scene id -> rewrite instruction

function write() {
  if (sc.value && !window.confirm(t('sc.rewrite.confirm'))) return
  runJob('write_script', lang.code)
}
const shot = (id, fields) => act('update_shot', id, fields)
const scene = (id, fields) => act('update_scene', id, fields)
function toggleCast(s, cid) {
  const list = s.cast.includes(cid) ? s.cast.filter((x) => x !== cid) : [...s.cast, cid]
  shot(s.id, { cast: list })
}
function setLine(s, i, fields) {
  const d = s.dialogue.map((x, k) => (k === i ? { ...x, ...fields } : x))
  shot(s.id, { dialogue: d })
}
function addLine(s) {
  const who = s.cast.find((c) => cast.value.find((x) => x.id === c)?.kind === 'character') || cast.value.find((c) => c.kind === 'character')?.id || null
  shot(s.id, { dialogue: [...s.dialogue, { character: who, name: cast.value.find((c) => c.id === who)?.name || '', text: '' }] })
}
const delLine = (s, i) => shot(s.id, { dialogue: s.dialogue.filter((_, k) => k !== i) })
async function del(scene, s, i) {
  const r = await act('delete_shot', s.id)
  if (r) notify(t('sc.deleted'), 'info', () => act('restore_shot', scene.id, i, s))
}
function rewrite(s) {
  if (!ask.value[s.id]) return
  runJob('rewrite_scene', s.id, ask.value[s.id], lang.code).then((ok) => { if (ok) ask.value[s.id] = '' })
}
const tiles = computed(() => [
  { value: sc.value?.scenes.length || 0, label: t('sc.scenes') },
  { value: shots.value.length, label: t('sc.shots') },
  ...(talks() ? [{ value: shots.value.reduce((a, s) => a + s.dialogue.length, 0), label: t('sc.lines') }] : []),
  { value: `${Math.round(total.value)} / ${p.value.idea.duration} s`, label: t('ed.length'), tone: Math.abs(total.value - p.value.idea.duration) > p.value.idea.duration * 0.25 ? 'warn' : 'ok' },
])
const kindIcon = { character: '👤', place: '🏠', prop: '📦' }
</script>

<template>
  <div class="stack wide">
    <PageHeader :title="t('sc.title')" :subtitle="t('sc.sub')">
      <button v-if="sc" class="btn" :disabled="store.job.running || !claudeOk" @click="write">↻ {{ t('sc.rewrite') }}</button>
    </PageHeader>

    <div v-if="!claudeOk" class="hint warn">⚠ {{ t('setup.claude.no') }}
      <button v-if="!store.init.credentials.claude_code?.installed" class="btn primary" @click="call('claude_install')">{{ t('setup.claude.install') }}</button>
      <button v-else class="btn primary" @click="call('claude_login')">{{ t('setup.claude.login') }}</button>
    </div>

    <div v-if="!sc" class="empty big">
      <div class="ico">✍️</div>
      <p>{{ t('sc.empty') }}</p>
      <button class="btn primary lg" :disabled="store.job.running || !claudeOk" @click="write">{{ store.job.running ? t('sc.writing') : '✨ ' + t('sc.write') }}</button>
    </div>

    <template v-else>
      <div class="card head">
        <input class="title" :value="sc.title" @change="act('update_script', { title: $event.target.value })" />
        <div class="with-opt"><input class="logline muted" :value="sc.logline" @change="act('update_script', { logline: $event.target.value })" />
          <Optimize kind="logline" :text="sc.logline" @apply="(v) => act('update_script', { logline: v })" /></div>
        <Tiles :tiles="tiles" />
      </div>

      <div v-for="(s, si) in sc.scenes" :key="s.id" class="card scene">
        <div class="panel-title">
          <span class="pill accent">{{ t('sc.scene', { n: si + 1 }) }}</span>
          <input class="scene-title" :value="s.title" @change="scene(s.id, { title: $event.target.value })" />
        </div>
        <div class="with-opt"><textarea class="summary" rows="1" :value="s.summary" @change="scene(s.id, { summary: $event.target.value })"></textarea>
          <Optimize kind="summary" :text="s.summary" ref-type="scene" :ref-id="s.id" @apply="(v) => scene(s.id, { summary: v })" /></div>
        <div class="two">
          <label>💡 {{ t('bible.setting') }}<div class="with-opt"><input :value="s.setting" :placeholder="t('bible.setting.ph')" @change="scene(s.id, { setting: $event.target.value })" />
            <Optimize kind="setting" :text="s.setting || ''" ref-type="scene" :ref-id="s.id" @apply="(v) => scene(s.id, { setting: v })" /></div></label>
          <label>🧍 {{ t('bible.state') }}<div class="with-opt"><input :value="s.state" :placeholder="t('bible.state.ph')" @change="scene(s.id, { state: $event.target.value })" />
            <Optimize kind="state" :text="s.state || ''" ref-type="scene" :ref-id="s.id" @apply="(v) => scene(s.id, { state: v })" /></div></label>
          <label>🌧 {{ t('sc.ambience') }}<div class="with-opt"><input :value="s.ambience" @change="scene(s.id, { ambience: $event.target.value })" />
            <Optimize kind="ambience" :text="s.ambience" ref-type="scene" :ref-id="s.id" @apply="(v) => scene(s.id, { ambience: v })" /></div></label>
          <label>🎵 {{ t('sc.music') }}<div class="with-opt"><input :value="s.music" @change="scene(s.id, { music: $event.target.value })" />
            <Optimize kind="music" :text="s.music" ref-type="scene" :ref-id="s.id" @apply="(v) => scene(s.id, { music: v })" /></div></label>
        </div>

        <div v-for="(x, i) in s.shots" :key="x.id" class="shot">
          <div class="shot-head">
            <b>{{ t('sc.shot', { n: shots.indexOf(x) + 1 }) }}</b>
            <label class="inline">{{ t('sc.duration') }}<input type="number" min="1" max="20" step="0.5" :value="x.duration" @change="shot(x.id, { duration: +$event.target.value })" /></label>
            <label class="inline">{{ t('sc.size') }}<select :value="x.size" @change="shot(x.id, { size: $event.target.value })"><option v-for="(o, id) in optsOf('sizes')" :key="id" :value="id">{{ o[lang.code] }}</option></select></label>
            <label class="inline">{{ t('sc.camera') }}<select :value="x.camera" @change="shot(x.id, { camera: $event.target.value })"><option v-for="(o, id) in optsOf('moves')" :key="id" :value="id">{{ o[lang.code] }}</option></select></label>
            <label class="inline">{{ t('cam.lens') }}<select :value="x.lens || 'auto'" @change="shot(x.id, { lens: $event.target.value })"><option v-for="(o, id) in optsOf('lenses')" :key="id" :value="id">{{ o[lang.code] }}</option></select></label>
            <label class="inline">{{ t('cam.angle') }}<select :value="x.angle || 'eye level'" @change="shot(x.id, { angle: $event.target.value })"><option v-for="(o, id) in optsOf('angles')" :key="id" :value="id">{{ o[lang.code] }}</option></select></label>
            <label class="inline">{{ t('cam.speed') }}<select :value="x.speed || 'normal'" @change="shot(x.id, { speed: $event.target.value })"><option v-for="(o, id) in optsOf('speeds')" :key="id" :value="id">{{ o[lang.code] }}</option></select></label>
            <span class="spacer"></span>
            <button class="link" :title="t('sc.up')" @click="act('move_shot', x.id, -1)">▲</button>
            <button class="link" :title="t('sc.down')" @click="act('move_shot', x.id, 1)">▼</button>
            <button class="link bad" :title="t('sc.delete')" @click="del(s, x, i)">🗑</button>
          </div>
          <div class="with-opt"><textarea rows="2" :placeholder="t('sc.action')" :value="x.action" @change="shot(x.id, { action: $event.target.value })"></textarea>
            <Optimize kind="action" :text="x.action" ref-type="shot" :ref-id="x.id" @apply="(v) => shot(x.id, { action: v })" /></div>
          <div class="row cast">
            <span class="small muted">{{ t('sc.cast') }}:</span>
            <button v-for="c in cast" :key="c.id" class="chip" :class="{ on: x.cast.includes(c.id) }" @click="toggleCast(x, c.id)">{{ kindIcon[c.kind] }} {{ c.name || '—' }}</button>
          </div>
          <div v-for="(ln, k) in x.dialogue" :key="k" class="line">
            <select :value="ln.character" @change="setLine(x, k, { character: $event.target.value, name: cast.find((c) => c.id === $event.target.value)?.name })">
              <option v-for="c in cast.filter((c) => c.kind === 'character')" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
            <input :value="ln.text" @change="setLine(x, k, { text: $event.target.value })" />
            <Optimize kind="line" :text="ln.text" ref-type="shot" :ref-id="x.id" @apply="(v) => setLine(x, k, { text: v })" />
            <button class="link bad" @click="delLine(x, k)">✕</button>
          </div>
          <div class="row">
            <button v-if="talks()" class="link" @click="addLine(x)">💬 {{ t('sc.addline') }}</button>
            <label class="inline grow">🔊 {{ t('sc.sfx') }}<input :value="x.sfx" @change="shot(x.id, { sfx: $event.target.value })" /></label>
            <Optimize kind="sfx" :text="x.sfx" ref-type="shot" :ref-id="x.id" @apply="(v) => shot(x.id, { sfx: v })" />
            <button class="link" @click="open[x.id] = !open[x.id]">{{ open[x.id] ? '▾' : '▸' }} {{ t('sc.prompts') }}</button>
          </div>
          <div v-if="open[x.id]" class="prompts">
            <label>🖼 {{ t('sc.picture') }}<div class="with-opt"><textarea rows="3" :value="x.image_prompt" @change="shot(x.id, { image_prompt: $event.target.value })"></textarea>
              <Optimize kind="image" :text="x.image_prompt" ref-type="shot" :ref-id="x.id" @apply="(v) => shot(x.id, { image_prompt: v })" /></div></label>
            <label>🎥 {{ t('sc.motion') }}<div class="with-opt"><textarea rows="2" :value="x.motion_prompt" @change="shot(x.id, { motion_prompt: $event.target.value })"></textarea>
              <Optimize kind="motion" :text="x.motion_prompt" ref-type="shot" :ref-id="x.id" @apply="(v) => shot(x.id, { motion_prompt: v })" /></div></label>
          </div>
        </div>

        <div class="row foot-row">
          <button class="btn" @click="act('add_shot', s.id, null)">{{ t('sc.addshot') }}</button>
          <span class="spacer"></span>
          <input class="ask" v-model="ask[s.id]" :placeholder="t('sc.scene.rewrite.ph')" @keyup.enter="rewrite(s)" />
          <button class="btn" :disabled="!ask[s.id] || store.job.running || !claudeOk" @click="rewrite(s)">✨ {{ t('sc.scene.rewrite') }}</button>
        </div>
      </div>
      <button class="btn" @click="act('add_scene')">{{ t('sc.addscene') }}</button>
    </template>
  </div>
</template>

<style scoped>
.wide { max-width: 1150px; }
.big { padding: 50px; display: flex; flex-direction: column; align-items: center; gap: 12px; }
.big .ico { font-size: 40px; }
.big p { max-width: 520px; }
.lg { font-size: 15px; padding: 10px 20px; }
.head .title { font-size: 20px; font-weight: 700; background: none; border: 0; color: var(--text); padding: 0; width: 100%; }
.head .logline { background: none; border: 0; width: 100%; padding: 0; margin: 4px 0 12px; }
.scene { display: flex; flex-direction: column; gap: 10px; }
.scene-title { flex: 1; font-size: 16px; font-weight: 600; }
.summary { width: 100%; resize: vertical; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
label input, label textarea, label select { color: var(--text); font-size: 13px; }
.inline { flex-direction: row; align-items: center; gap: 6px; }
.inline input[type=number] { width: 64px; }
.grow { flex: 1; } .grow input { flex: 1; }
.shot { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; background: var(--bg); }
.shot-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.shot textarea { width: 100%; resize: vertical; }
.chip { background: var(--panel); border: 1px solid var(--line); border-radius: 999px; padding: 3px 10px; cursor: pointer; color: var(--muted); font-size: 12px; }
.chip.on { border-color: var(--accent); color: var(--text); background: #f0883e22; }
.line { display: grid; grid-template-columns: 160px 1fr auto; gap: 8px; align-items: center; }
.prompts { display: flex; flex-direction: column; gap: 8px; }
.foot-row .ask { flex: 1; max-width: 460px; }
.link.bad { color: var(--bad); }
</style>
