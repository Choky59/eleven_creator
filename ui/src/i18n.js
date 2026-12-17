// Interface text in English and Spanish. t('key', {n: 3}) fills {n}. Missing Spanish falls back to English.
import { reactive } from 'vue'
import { en as en2, es as es2 } from './strings'

export const lang = reactive({ code: (navigator.language || 'en').toLowerCase().startsWith('es') ? 'es' : 'en' })

const en = {
  // shell
  'app.name': 'Eleven Creator', 'change': 'change', 'back': 'Back', 'next': 'Next', 'step_of': 'Step {n} of {total}',
  'last_step': 'Last step', 'wait_for': 'Wait for “{name}” to finish', 'loading': 'Loading…',
  'credits.left': '{n} credits left', 'credits.film': 'this film: {n}', 'credits.nokey': 'ElevenLabs not connected',
  'claude.spent': 'Claude: ${n}',
  // steps
  's.idea': 'Idea & look', 's.script': 'Script', 's.cast': 'Cast & places', 's.board': 'Storyboard',
  's.animate': 'Animate', 's.sound': 'Voices & sound', 's.edit': 'Edit', 's.export': 'Export',
  's.qc': 'Check', 's.library': 'Library',
  'w.script': 'Write the idea first', 'w.cast': 'Write the script first', 'w.board': 'Write the script first',
  'w.animate': 'Approve a storyboard frame first', 'w.sound': 'Write the script first',
  'w.edit': 'Approve a video take first', 'w.export': 'Build the edit first', 'w.qc': 'Export the film first',
  'soon.title': 'This step arrives in the next update',
  'soon.body': 'Everything you do in the earlier steps is saved and will be used here.',
  // setup
  'setup.ready': 'Ready', 'setup.setup': 'Setup', 'setup.all': 'This PC has everything it needs',
  'setup.some': 'This PC needs a few things', 'setup.check': 'Check again',
  'setup.ffmpeg': 'Joins your clips, mixes the sound and exports the film.', 'setup.ffmpeg.btn': 'Install FFmpeg',
  'setup.eleven': 'ElevenLabs', 'setup.eleven.ok': '{tier} plan · {left} credits left ({how})',
  'setup.eleven.no': 'Makes every image, video, voice, sound and song.',
  'setup.eleven.bad': 'The key did not work: {error}', 'setup.eleven.paste': 'Paste an ElevenLabs API key',
  'setup.eleven.save': 'Save key', 'setup.eleven.get': 'Get a key',
  'setup.claude': 'Claude', 'setup.claude.sub': 'Your Claude subscription, via Claude Code', 'setup.claude.api': 'Claude API',
  'setup.claude.no': 'Writes the script and every prompt for you.', 'setup.claude.install': 'Install Claude Code',
  'setup.claude.login': 'Sign in with Claude', 'setup.resolve': 'DaVinci Resolve Studio',
  'setup.resolve.no': 'Optional: only to send the finished edit to Resolve.', 'setup.resolve.get': 'Get Resolve Studio',
  'setup.gpu': 'Graphics card', 'setup.gpu.yes': '{name}: exports run on the GPU.', 'setup.gpu.no': 'No NVIDIA card: exports run on the processor (slower).',
  // projects
  'p.title': 'Your films', 'p.sub': 'Make a film step by step: idea, script, pictures, motion, voices, music and the final edit.',
  'p.new': 'New film', 'p.name': 'Film name', 'p.name.ph': 'The Last Lighthouse', 'p.create': 'Create film',
  'p.kind': 'What are you making?', 'p.none': 'No films yet. Give your first one a name above.',
  'p.open': 'Open', 'p.shots': '{n} shots', 'p.takes': '{n} takes', 'p.step': 'at {step}',
  'tpl.short': 'Short film', 'tpl.short.d': 'A story with characters and dialogue, about 1 minute.',
  'tpl.ad': 'Ad spot', 'tpl.ad.d': 'A 30-second commercial for a product or a brand.',
  'tpl.music': 'Music video', 'tpl.music.d': 'Pictures cut to a song, vertical for social media.',
  'tpl.explainer': 'Explainer', 'tpl.explainer.d': 'A friendly animated video that explains one idea.',
  // idea
  'i.title': 'Idea & look', 'i.sub': 'Tell the story in your own words and pick how the film should look. Claude turns this into a script next.',
  'i.idea': 'Your idea', 'i.idea.ph': 'A lighthouse keeper on a stormy island finds a message in a bottle from his younger self…',
  'i.idea.tip': 'Tip: say who it is about, what they want and what changes by the end. One paragraph is enough.',
  'i.length': 'Length', 'i.aspect': 'Shape', 'i.lang': 'Language of the dialogue', 'i.talk': 'Dialogue', 'i.talk.yes': 'With dialogue', 'i.talk.no': 'No dialogue', 'i.talk.nod': 'Nobody speaks: the story is told with images, sound effects, ambience and music. No voices to choose.', 'i.talk.confirm': 'Remove the {n} dialogue lines already in the script?', 'sc.nolines': 'No dialogue in this film (change it in Idea & look).',
  'aspect.16:9': 'Wide', 'aspect.9:16': 'Vertical', 'aspect.1:1': 'Square',
  'aspect.16:9.d': 'YouTube, TV', 'aspect.9:16.d': 'Reels, TikTok, Shorts', 'aspect.1:1.d': 'Instagram feed',
  'i.look': 'Look', 'i.look.sub': 'Every picture and video of the film follows this look.',
  'look.cinematic': 'Cinematic', 'look.anime': 'Anime', 'look.pixar': '3D animation', 'look.documentary': 'Documentary',
  'look.noir': 'Film noir', 'look.commercial': 'Commercial',
  'i.refs': 'Style references', 'i.refs.sub': 'Optional: add pictures whose look you like (not the characters, the style). Claude writes the style from them.',
  'i.refs.add': 'Add pictures', 'i.refs.write': 'Write the style from my pictures', 'i.refs.none': 'No references yet.',
  'i.style': 'Style line', 'i.style.sub': 'Added to every picture and video prompt. Edit it freely.',
  'i.saved': 'Saved', 'i.palette': 'Palette', 'seconds': '{n} s', 'minutes': '{n} min',
  'remove': 'Remove', 'undo': 'Undo',
}

const es = {
  'change': 'cambiar', 'back': 'Atrás', 'next': 'Siguiente', 'step_of': 'Paso {n} de {total}',
  'last_step': 'Último paso', 'wait_for': 'Espera a que termine “{name}”', 'loading': 'Cargando…',
  'credits.left': '{n} créditos disponibles', 'credits.film': 'esta película: {n}', 'credits.nokey': 'ElevenLabs sin conectar',
  's.idea': 'Idea y estilo', 's.script': 'Guion', 's.cast': 'Personajes y lugares', 's.board': 'Storyboard',
  's.animate': 'Animar', 's.sound': 'Voces y sonido', 's.edit': 'Edición', 's.export': 'Exportar',
  's.qc': 'Revisión', 's.library': 'Biblioteca',
  'w.script': 'Escribe la idea primero', 'w.cast': 'Escribe el guion primero', 'w.board': 'Escribe el guion primero',
  'w.animate': 'Aprueba un cuadro del storyboard primero', 'w.sound': 'Escribe el guion primero',
  'w.edit': 'Aprueba una toma de video primero', 'w.export': 'Arma la edición primero', 'w.qc': 'Exporta la película primero',
  'soon.title': 'Este paso llega en la próxima actualización',
  'soon.body': 'Todo lo que hagas en los pasos anteriores queda guardado y se usará aquí.',
  'setup.ready': 'Listo', 'setup.setup': 'Configurar', 'setup.all': 'Esta PC tiene todo lo necesario',
  'setup.some': 'A esta PC le faltan algunas cosas', 'setup.check': 'Revisar de nuevo',
  'setup.ffmpeg': 'Une tus tomas, mezcla el sonido y exporta la película.', 'setup.ffmpeg.btn': 'Instalar FFmpeg',
  'setup.eleven.ok': 'Plan {tier} · {left} créditos disponibles ({how})',
  'setup.eleven.no': 'Crea cada imagen, video, voz, efecto y canción.',
  'setup.eleven.bad': 'La clave no funcionó: {error}', 'setup.eleven.paste': 'Pega una clave de API de ElevenLabs',
  'setup.eleven.save': 'Guardar clave', 'setup.eleven.get': 'Conseguir una clave',
  'setup.claude.sub': 'Tu suscripción de Claude, con Claude Code', 'setup.claude.api': 'API de Claude',
  'setup.claude.no': 'Escribe el guion y todos los prompts por ti.', 'setup.claude.install': 'Instalar Claude Code',
  'setup.claude.login': 'Entrar con Claude', 'setup.resolve.no': 'Opcional: solo para enviar la edición final a Resolve.',
  'setup.resolve.get': 'Conseguir Resolve Studio', 'setup.gpu': 'Tarjeta gráfica',
  'setup.gpu.yes': '{name}: la exportación usa la tarjeta.', 'setup.gpu.no': 'Sin tarjeta NVIDIA: la exportación usa el procesador (más lenta).',
  'p.title': 'Tus películas', 'p.sub': 'Haz una película paso a paso: idea, guion, imágenes, movimiento, voces, música y la edición final.',
  'p.new': 'Nueva película', 'p.name': 'Nombre de la película', 'p.name.ph': 'El último faro', 'p.create': 'Crear película',
  'p.kind': '¿Qué vas a hacer?', 'p.none': 'Todavía no hay películas. Ponle nombre a la primera arriba.',
  'p.open': 'Abrir', 'p.shots': '{n} tomas', 'p.takes': '{n} generaciones', 'p.step': 'en {step}',
  'tpl.short': 'Cortometraje', 'tpl.short.d': 'Una historia con personajes y diálogo, de un minuto aprox.',
  'tpl.ad': 'Comercial', 'tpl.ad.d': 'Un anuncio de 30 segundos para un producto o una marca.',
  'tpl.music': 'Video musical', 'tpl.music.d': 'Imágenes al ritmo de una canción, vertical para redes.',
  'tpl.explainer': 'Explicativo', 'tpl.explainer.d': 'Un video animado y amigable que explica una idea.',
  'i.title': 'Idea y estilo', 'i.sub': 'Cuenta la historia con tus palabras y elige cómo se verá. Después Claude la convierte en guion.',
  'i.idea': 'Tu idea', 'i.idea.ph': 'Un guardián de faro en una isla con tormenta encuentra un mensaje en una botella de su yo más joven…',
  'i.idea.tip': 'Consejo: di de quién trata, qué quiere y qué cambia al final. Un párrafo basta.',
  'i.length': 'Duración', 'i.aspect': 'Formato', 'i.lang': 'Idioma de los diálogos', 'i.talk': 'Diálogos', 'i.talk.yes': 'Con diálogos', 'i.talk.no': 'Sin diálogos', 'i.talk.nod': 'Nadie habla: la historia se cuenta con imágenes, efectos, ambiente y música. No hay voces que elegir.', 'i.talk.confirm': '¿Quitar las {n} líneas de diálogo que ya tiene el guion?', 'sc.nolines': 'Esta película no tiene diálogos (cámbialo en Idea y estilo).',
  'aspect.16:9': 'Horizontal', 'aspect.9:16': 'Vertical', 'aspect.1:1': 'Cuadrado',
  'aspect.16:9.d': 'YouTube, TV', 'aspect.9:16.d': 'Reels, TikTok, Shorts', 'aspect.1:1.d': 'Feed de Instagram',
  'i.look': 'Estilo', 'i.look.sub': 'Todas las imágenes y videos de la película siguen este estilo.',
  'look.cinematic': 'Cinematográfico', 'look.anime': 'Anime', 'look.pixar': 'Animación 3D', 'look.documentary': 'Documental',
  'look.noir': 'Cine negro', 'look.commercial': 'Comercial',
  'i.refs': 'Referencias de estilo', 'i.refs.sub': 'Opcional: agrega imágenes cuyo estilo te guste (no los personajes, el estilo). Claude escribe el estilo a partir de ellas.',
  'i.refs.add': 'Agregar imágenes', 'i.refs.write': 'Escribir el estilo con mis imágenes', 'i.refs.none': 'Todavía no hay referencias.',
  'i.style': 'Línea de estilo', 'i.style.sub': 'Se agrega a cada prompt de imagen y video. Edítala como quieras.',
  'i.saved': 'Guardado', 'i.palette': 'Paleta', 'seconds': '{n} s', 'minutes': '{n} min',
  'remove': 'Quitar', 'undo': 'Deshacer',
}

Object.assign(en, en2)
Object.assign(es, es2)
const dicts = { en, es }

export function t(key, params = {}) {
  const s = dicts[lang.code]?.[key] ?? en[key] ?? key
  return s.replace(/\{(\w+)\}/g, (_, k) => (params[k] ?? `{${k}}`))
}

export function num(n) {
  return Number(n || 0).toLocaleString(lang.code === 'es' ? 'es-MX' : 'en-US')
}
