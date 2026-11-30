/* J.A.R.V.I.S Studio : unité de code et unité 3D du serveur, suivies et pilotées en direct.
 * Authentification : cookie du panel, ou jeton passé dans l'adresse (#token=…) par le logiciel PC. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// ---------------------------------------------------------------- accès au serveur
const hash = new URLSearchParams(location.hash.slice(1));
if (hash.get('token')) { sessionStorage.setItem('jarvis.studio.token', hash.get('token')); history.replaceState(null, '', location.pathname + location.search); }
const TOKEN = sessionStorage.getItem('jarvis.studio.token') || '';
const params = new URLSearchParams(location.search);

async function api(path, { method, json, raw } = {}) {
  const headers = {};
  if (TOKEN) headers.Authorization = 'Bearer ' + TOKEN;
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  const r = await fetch(path, { method: method || (json !== undefined ? 'POST' : 'GET'), headers, credentials: 'same-origin',
    body: json !== undefined ? JSON.stringify(json) : undefined });
  if (r.status === 401) { toast('Non connecté : ouvrez le Studio depuis le panel ou le logiciel Jarvis.', 'error', 8000); throw new Error('Non connecté'); }
  if (!r.ok) { let d = r.statusText; try { d = (await r.json()).detail || d; } catch {} throw new Error(d); }
  return raw ? r : r.json();
}
async function blobUrl(path) { const r = await api(path, { raw: true }); return URL.createObjectURL(await r.blob()); }

function toast(msg, type = '', ms = 3500) {
  const t = $('#toast');
  t.textContent = msg; t.className = 'toast ' + type;
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.add('hidden'), ms);
}
const guard = async (fn) => { try { return await fn(); } catch (e) { toast(e.message, 'error'); } };

// ---------------------------------------------------------------- canal en direct (longue attente)
const live = { seq: null, topics: () => [], handlers: [], ctrl: null };
async function liveLoop() {
  for (;;) {
    try {
      if (live.seq === null) live.seq = (await api('/api/live?since=999999999&timeout=0')).seq;
      live.ctrl = new AbortController();
      const headers = TOKEN ? { Authorization: 'Bearer ' + TOKEN } : {};
      const r = await fetch(`/api/live?since=${live.seq}&topics=${encodeURIComponent(live.topics().join(','))}`, { headers, credentials: 'same-origin', signal: live.ctrl.signal });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      $('#live-dot').className = 'dot ok';
      live.seq = d.seq;
      for (const ev of d.events) for (const h of live.handlers) { try { h(ev); } catch (e) { console.error(e); } }
    } catch (e) {
      if (e.name !== 'AbortError') { $('#live-dot').className = 'dot bad'; await new Promise((r) => setTimeout(r, 2500)); }
    }
  }
}
const relisten = () => live.ctrl && live.ctrl.abort();

// ---------------------------------------------------------------- discussion avec une IA dédiée (code ou 3D)
function makeChat(el, { title, sub, send, stop, history }) {
  el.innerHTML = `<div class="chat-head"><b>${esc(title)}</b><span class="spacer"></span><span class="small muted chat-sub"></span></div>
    <div class="feed"></div>
    <form class="chat-form"><textarea placeholder="Demandez à l'IA… (Entrée pour envoyer, Maj+Entrée pour aller à la ligne)"></textarea>
      <div style="display:flex;flex-direction:column;gap:6px"><button class="btn primary" type="submit">Envoyer</button><button class="btn danger hidden" type="button">Arrêter</button></div></form>`;
  const feed = $('.feed', el), ta = $('textarea', el), stopBtn = $('.btn.danger', el);
  const scroll = () => { feed.scrollTop = feed.scrollHeight; };
  const add = (cls, text) => { const d = document.createElement('div'); d.className = cls; d.textContent = text; feed.appendChild(d); scroll(); return d; };
  const chat = {
    busy: false,
    setSub(t) { $('.chat-sub', el).textContent = t; },
    setBusy(b) { chat.busy = b; stopBtn.classList.toggle('hidden', !b); },
    async reload() {
      feed.innerHTML = '';
      try { for (const m of await history()) add('msg ' + m.role, m.content); } catch {}
      if (!feed.children.length) add('msg assistant', sub);
    },
    event(ev) {
      if (ev.type !== 'agent') return;
      if (ev.state === 'start') { chat.setBusy(true); }
      else if (ev.state === 'tool') add('act tool', `→ ${ev.name}${ev.args ? ' (' + ev.args + ')' : ''}`);
      else if (ev.state === 'result') add('act' + (ev.error ? ' err' : ''), ev.text.split('\n')[0].slice(0, 220));
      else if (ev.state === 'say') add('act say', ev.text);
      else if (ev.state === 'done') { add('msg assistant', ev.text); chat.setBusy(false); }
      else if (ev.state === 'stopped') { add('act err', 'Tâche arrêtée.'); chat.setBusy(false); }
    },
  };
  $('form', el).onsubmit = (e) => {
    e.preventDefault();
    const text = ta.value.trim();
    if (!text) return;
    if (chat.busy) return toast('L’IA travaille encore : attendez ou arrêtez-la.');
    add('msg user', text); ta.value = '';
    guard(() => send(text)).then((r) => { if (r) chat.setBusy(true); });
  };
  ta.onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('form', el).requestSubmit(); } };
  stopBtn.onclick = () => guard(stop);
  return chat;
}

// ================================================================= UNITÉ DE CODE
const code = { slug: params.get('p') || localStorage.getItem('jarvis.studio.project') || '', project: null, file: '', text: '', dirty: false, saveT: 0, anim: null, tree: [], running: false };

// ---- coloration syntaxique légère (Python, JS/TS, HTML/CSS, JSON, shell…)
const KW = {
  py: 'and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield self',
  js: 'async await break case catch class const continue default delete do else export extends false finally for from function if import in instanceof let new null of return static super switch this throw true try typeof undefined var void while yield',
  css: 'important media keyframes from to root',
  sh: 'if then else fi for do done while case esac function in echo export local return',
};
const LANG = { py: 'py', js: 'js', mjs: 'js', cjs: 'js', ts: 'js', tsx: 'js', jsx: 'js', json: 'js', java: 'js', c: 'js', h: 'js', cpp: 'js', cs: 'js', go: 'js', rs: 'js', php: 'js', css: 'css', scss: 'css', html: 'html', htm: 'html', xml: 'html', svg: 'html', vue: 'html', sh: 'sh', bash: 'sh', ps1: 'sh', yml: 'sh', yaml: 'sh', toml: 'sh', ini: 'sh', md: 'md' };
function highlight(text, path) {
  if (text.length > 250000) return esc(text);
  const lang = LANG[(path.split('.').pop() || '').toLowerCase()] || '';
  if (!lang || lang === 'md') return esc(text);
  if (lang === 'html') {
    return esc(text).replace(/(&lt;!--[\s\S]*?--&gt;)|(&lt;\/?)([\w-]+)|([\w-:]+)(=)(&quot;[^&]*?&quot;)/g,
      (m, c, lt, tag, attr, eq, val) => c ? `<span class="tk-c">${c}</span>` : tag ? `${lt}<span class="tk-t">${tag}</span>` : `<span class="tk-a">${attr}</span>${eq}<span class="tk-s">${val}</span>`);
  }
  const kws = new Set(KW[lang].split(' '));
  const comment = lang === 'py' || lang === 'sh' ? '#[^\\n]*' : '\\/\\/[^\\n]*|\\/\\*[\\s\\S]*?\\*\\/';
  const re = new RegExp(`(${comment})|("""[\\s\\S]*?"""|'''[\\s\\S]*?'''|\`(?:\\\\.|[^\`\\\\])*\`|"(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*')|(\\b\\d[\\d_.xXa-fA-F]*\\b)|([A-Za-z_$][\\w$]*)(\\s*\\()?`, 'g');
  let out = '', last = 0, m;
  while ((m = re.exec(text))) {
    out += esc(text.slice(last, m.index));
    if (m[1]) out += `<span class="tk-c">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tk-s">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="tk-n">${esc(m[3])}</span>`;
    else if (m[4]) out += kws.has(m[4]) ? `<span class="tk-k">${m[4]}</span>${m[5] || ''}` : m[5] ? `<span class="tk-f">${m[4]}</span>${m[5]}` : m[4];
    last = re.lastIndex;
  }
  return out + esc(text.slice(last));
}

const ta = $('#code');
function paint() {
  $('#hl-code').innerHTML = highlight(ta.value, code.file) + '\n';
  const n = ta.value.split('\n').length;
  $('#gutter').textContent = Array.from({ length: n }, (_, i) => i + 1).join('\n');
  syncScroll();
}
function syncScroll() { $('#hl').scrollTop = ta.scrollTop; $('#hl').scrollLeft = ta.scrollLeft; $('#gutter').scrollTop = ta.scrollTop; }
ta.addEventListener('scroll', syncScroll);
ta.addEventListener('input', () => { paint(); markDirty(); });
ta.addEventListener('keydown', (e) => {
  if (e.key === 'Tab') { e.preventDefault(); document.execCommand('insertText', false, '    '); }
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); saveNow(); }
});

function setState(t) { $('#ed-state').textContent = t; }
function markDirty() {
  code.dirty = true; setState('modifié…');
  clearTimeout(code.saveT); code.saveT = setTimeout(saveNow, 900);
}
async function saveNow() {
  if (!code.file || !code.dirty) return;
  clearTimeout(code.saveT);
  const content = ta.value;
  try {
    await api(`/api/code/${code.slug}/file`, { method: 'PUT', json: { path: code.file, content } });
    code.text = content;
    if (ta.value === content) { code.dirty = false; setState('enregistré'); }
  } catch (e) { setState('non enregistré'); toast(e.message, 'error'); }
}

function showFile(path, content) {
  stopAnim();
  code.file = path; code.text = content; code.dirty = false;
  ta.disabled = false; ta.readOnly = false; ta.value = content;
  $('#ed-path').textContent = path; setState('');
  paint(); ta.scrollTop = 0; markTree();
}
async function openFile(path) {
  if (code.dirty) await saveNow();
  await guard(async () => { const r = await api(`/api/code/${code.slug}/file?path=${encodeURIComponent(path)}`); showFile(r.path, r.content); });
}
function closeFile() { code.file = ''; ta.value = ''; ta.disabled = true; $('#ed-path').textContent = 'Aucun fichier ouvert'; paint(); markTree(); }

// ---- animation : l'IA « tape » la partie qui change
function stopAnim() { if (code.anim) { cancelAnimationFrame(code.anim.raf); const a = code.anim; code.anim = null; ta.value = a.final; paint(); ta.readOnly = false; $('#ed-ai').classList.add('hidden'); } }
function animateTo(final) {
  stopAnim();
  const cur = ta.value;
  let p = 0; while (p < cur.length && p < final.length && cur[p] === final[p]) p++;
  let s = 0; while (s < cur.length - p && s < final.length - p && cur[cur.length - 1 - s] === final[final.length - 1 - s]) s++;
  const head = final.slice(0, p), mid = final.slice(p, final.length - s), tail = final.slice(final.length - s);
  if (!mid.length || mid.length > 20000) { ta.value = final; paint(); return; }
  ta.readOnly = true; $('#ed-ai').classList.remove('hidden');
  const total = Math.min(2600, 250 + mid.length * 4), t0 = performance.now();
  const lineTop = head.split('\n').length - 1;
  ta.scrollTop = Math.max(0, lineTop * 19.5 - ta.clientHeight / 3);
  const a = code.anim = { final, raf: 0 };
  const step = (now) => {
    if (code.anim !== a) return;
    const k = Math.min(1, (now - t0) / total);
    ta.value = head + mid.slice(0, Math.ceil(mid.length * k)) + (k < 1 ? '▌' : '') + tail;
    paint();
    if (k < 1) a.raf = requestAnimationFrame(step); else { code.anim = null; ta.value = final; paint(); ta.readOnly = false; $('#ed-ai').classList.add('hidden'); }
  };
  a.raf = requestAnimationFrame(step);
}

// ---- arborescence
function renderTree() {
  const box = $('#tree');
  if (!code.slug) { box.innerHTML = '<div class="muted small">Créez un projet avec ＋.</div>'; return; }
  if (!code.tree.length) { box.innerHTML = '<div class="muted small" style="padding:6px">Projet vide. Demandez à l’IA de code (à droite) d’écrire quelque chose, ou créez un fichier.</div>'; return; }
  box.innerHTML = code.tree.map((n) => {
    const depth = n.path.split('/').length - 1;
    const name = n.path.split('/').pop();
    return `<div class="node ${n.dir ? 'dir' : 'file'}" data-path="${esc(n.path)}" style="padding-left:${6 + depth * 14}px" title="${esc(n.path)}"><span class="ico">${n.dir ? '▸' : '·'}</span>${esc(name)}</div>`;
  }).join('');
  $$('.node.file', box).forEach((d) => (d.onclick = () => openFile(d.dataset.path)));
  markTree();
}
function markTree(flashPath) {
  $$('#tree .node').forEach((d) => {
    d.classList.toggle('on', d.dataset.path === code.file);
    if (flashPath && d.dataset.path === flashPath) { d.classList.remove('flash'); void d.offsetWidth; d.classList.add('flash'); }
  });
}
let treeT = 0;
function refreshTree(flash) { clearTimeout(treeT); treeT = setTimeout(async () => { try { const r = await api(`/api/code/${code.slug}/tree`); code.tree = r.tree; code.project = r.project; renderTree(); markTree(flash); renderExec(); } catch {} }, 150); }

// ---- projets
async function loadProjects(select) {
  const r = await api('/api/code/projects');
  $('#bar-model').textContent = 'IA de code : ' + r.model;
  code.timeout = r.exec_timeout;
  const sel = $('#proj-select');
  sel.innerHTML = r.projects.length ? r.projects.map((p) => `<option value="${esc(p.slug)}">${esc(p.name)}</option>`).join('') : '<option value="">Aucun projet</option>';
  if (select !== undefined) code.slug = select;
  if (!r.projects.find((p) => p.slug === code.slug)) code.slug = r.projects[0]?.slug || '';
  sel.value = code.slug;
  await openProject(code.slug);
}
async function openProject(slug) {
  if (code.dirty) await saveNow();
  code.slug = slug; localStorage.setItem('jarvis.studio.project', slug);
  closeFile(); $('#term-out').innerHTML = '';
  if (!slug) { code.tree = []; code.project = null; renderTree(); renderExec(); $('#proj-desc').textContent = ''; codeChat.reload(); relisten(); return; }
  const r = await api(`/api/code/${slug}/tree`);
  code.tree = r.tree; code.project = r.project;
  $('#proj-desc').textContent = r.project.description || '';
  renderTree(); renderExec();
  codeChat.setBusy(r.busy); codeChat.setSub(r.project.name);
  await codeChat.reload();
  relisten();
  const first = r.tree.find((n) => !n.dir && /^(main|app|index)\.\w+$/i.test(n.path)) || r.tree.find((n) => !n.dir && !/\//.test(n.path));
  if (first) openFile(first.path);
}
$('#proj-select').onchange = (e) => openProject(e.target.value);
$('#proj-new').onclick = () => guard(async () => {
  const name = prompt('Nom du nouveau projet :');
  if (!name) return;
  const description = prompt('Description courte (optionnel) :') || '';
  const p = await api('/api/code/projects', { json: { name, description } });
  await loadProjects(p.slug);
});
$('#proj-menu').onclick = () => guard(async () => {
  if (!code.project) return;
  const choice = prompt(`Projet « ${code.project.name} » — tapez :\n1 = renommer\n2 = changer la description\n3 = mettre le projet à la corbeille`);
  if (choice === '1') { const name = prompt('Nouveau nom :', code.project.name); if (name) { await api(`/api/code/projects/${code.slug}`, { method: 'PUT', json: { name } }); await loadProjects(code.slug); } }
  if (choice === '2') { const description = prompt('Description :', code.project.description || ''); if (description !== null) { await api(`/api/code/projects/${code.slug}`, { method: 'PUT', json: { description } }); await loadProjects(code.slug); } }
  if (choice === '3' && confirm(`Mettre « ${code.project.name} » à la corbeille (data/code/.corbeille) ?`)) { await api(`/api/code/projects/${code.slug}`, { method: 'DELETE' }); await loadProjects(''); }
});
$('#f-new').onclick = () => guard(async () => {
  if (!code.slug) return toast('Créez d’abord un projet.');
  const path = prompt('Nom du fichier (ex. main.py, src/app.js) :');
  if (!path) return;
  await api(`/api/code/${code.slug}/file`, { method: 'PUT', json: { path, content: '' } });
  refreshTree(); openFile(path.replace(/^\/+/, ''));
});
$('#d-new').onclick = () => guard(async () => {
  if (!code.slug) return;
  const path = prompt('Nom du dossier :');
  if (path) { await api(`/api/code/${code.slug}/mkdir`, { json: { path } }); refreshTree(); }
});
$('#ed-rename').onclick = () => guard(async () => {
  if (!code.file) return;
  const dst = prompt('Nouveau chemin :', code.file);
  if (dst && dst !== code.file) { await saveNow(); const r = await api(`/api/code/${code.slug}/move`, { json: { src: code.file, dst } }); code.file = r.path; $('#ed-path').textContent = r.path; refreshTree(); }
});
$('#ed-delete').onclick = () => guard(async () => {
  if (!code.file || !confirm(`Supprimer « ${code.file} » ? (il va dans la corbeille du projet, .jarvis-trash)`)) return;
  await api(`/api/code/${code.slug}/delete`, { json: { path: code.file } }); closeFile(); refreshTree();
});
$('#f-zip').onclick = () => guard(async () => {
  if (!code.slug) return;
  const url = await blobUrl(`/api/code/${code.slug}/zip`);
  const a = document.createElement('a'); a.href = url; a.download = code.slug + '.zip'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
});

// ---- exécution
function renderExec() {
  const on = !!code.project?.exec;
  const b = $('#exec-toggle');
  b.className = 'exec-btn' + (on ? ' on' : '');
  b.textContent = on ? `⚡ Exécution activée (${code.timeout || 60} s max)` : '🔒 Exécution désactivée';
  $('#term').classList.toggle('disabled', !on);
}
$('#exec-toggle').onclick = () => guard(async () => {
  if (!code.project) return;
  const on = !code.project.exec;
  if (on && !confirm('Autoriser l’exécution du code de ce projet sur le serveur ?\n\nLe code lancé (par vous ou par l’IA de code) aura les mêmes droits que le service Jarvis sur la machine. Limité au dossier du projet et à ' + (code.timeout || 60) + ' s par commande.')) return;
  code.project = await api(`/api/code/projects/${code.slug}`, { method: 'PUT', json: { exec: on } });
  renderExec();
});
function termAdd(text, cls = '') { const out = $('#term-out'); const s = document.createElement('span'); if (cls) s.className = cls; s.textContent = text; out.appendChild(s); out.scrollTop = out.scrollHeight; }
$('#term-run').onclick = () => guard(async () => {
  const cmd = $('#term-cmd').value.trim();
  if (!cmd || !code.slug) return;
  if (code.dirty) await saveNow();
  await api(`/api/code/${code.slug}/run`, { json: { command: cmd } });
});
$('#term-cmd').onkeydown = (e) => { if (e.key === 'Enter') $('#term-run').click(); };
$('#term-stop').onclick = () => guard(() => api(`/api/code/${code.slug}/run/stop`, { json: {} }));
$('#term-clear').onclick = () => ($('#term-out').innerHTML = '');

const codeChat = makeChat($('#code-chat'), {
  title: 'IA de code', sub: 'Décrivez ce que vous voulez programmer : l’IA écrit les fichiers du projet, vous la regardez faire et pouvez modifier en même temps.',
  send: async (text) => { if (!code.slug) { const p = await api('/api/code/projects', { json: { name: text.slice(0, 40) } }); await loadProjects(p.slug); } if (code.dirty) await saveNow(); return api(`/api/code/${code.slug}/chat`, { json: { message: text, file: code.file } }); },
  stop: () => api(`/api/code/${code.slug}/chat/stop`, { json: {} }),
  history: () => (code.slug ? api(`/api/code/${code.slug}/history`) : Promise.resolve([])),
});

function onCodeEvent(ev) {
  if (ev.topic === 'code' && ev.type === 'projects') { loadProjects(code.slug).catch(() => {}); return; }
  if (ev.topic !== 'code:' + code.slug) return;
  if (ev.type === 'agent') { codeChat.event(ev); if (ev.state === 'done' || ev.state === 'stopped') refreshTree(); return; }
  if (ev.type === 'project') { refreshTree(); return; }
  if (ev.type === 'focus' && ev.by === 'ai') { markTree(ev.path); if ($('#follow').checked && ev.path !== code.file && !code.dirty) openFile(ev.path); return; }
  if (ev.type === 'file') {
    if (ev.action !== 'write' || ev.created) refreshTree(ev.path);
    else markTree(ev.path);
    if (ev.action === 'write') {
      const follow = $('#follow').checked && ev.by === 'ai';
      if (ev.path === code.file) {
        if (ev.reload) { openFile(ev.path); return; }
        if (ev.content === ta.value || ev.content === code.anim?.final) return;           // notre propre enregistrement
        if (code.dirty && ev.by !== 'user') toast('Jarvis a modifié ce fichier pendant que vous écriviez : sa version est affichée.');
        clearTimeout(code.saveT); code.dirty = false; code.text = ev.content;
        if (ev.animate) animateTo(ev.content); else { const pos = ta.selectionStart; ta.value = ev.content; paint(); ta.selectionStart = ta.selectionEnd = Math.min(pos, ev.content.length); }
      } else if (follow && !code.dirty) {
        code.file = ev.path; ta.disabled = false; ta.value = ''; $('#ed-path').textContent = ev.path; markTree(ev.path);
        if (ev.reload) openFile(ev.path); else { code.text = ev.content; animateTo(ev.content); }
      }
    }
    if ((ev.action === 'delete' && ev.path === code.file)) closeFile();
    if (ev.action === 'move' && ev.path === code.file) { code.file = ev.to; $('#ed-path').textContent = ev.to; }
    return;
  }
  if (ev.type === 'run') {
    if (ev.state === 'start') { code.running = true; termAdd(`$ ${ev.command}${ev.by === 'ai' ? '   (lancé par l’IA)' : ''}\n`, 'sys'); }
    else if (ev.state === 'out') termAdd(ev.text);
    else if (ev.state === 'end') { code.running = false; termAdd(`\n[terminé${ev.code !== null && ev.code !== undefined ? ', code ' + ev.code : ''}${ev.seconds !== undefined ? ', ' + ev.seconds + ' s' : ''}]${ev.note ? ' ' + ev.note : ''}\n`, ev.code === 0 ? 'ok' : 'err'); }
    $('#term-run').classList.toggle('hidden', code.running);
    $('#term-stop').classList.toggle('hidden', !code.running);
  }
}

// ================================================================= UNITÉ 3D
const s3d = { view: 'image', glb: '', image: '', viewer: null, frameUrl: '' };
const s3dChat = makeChat($('#s3d-chat'), {
  title: 'IA 3D', sub: 'Décrivez la scène ou l’objet à créer : l’IA 3D le construit dans Blender, sur le serveur, et vous le voyez apparaître ici.',
  send: (text) => api('/api/3d/chat', { json: { message: text } }),
  stop: () => api('/api/3d/chat/stop', { json: {} }),
  history: () => api('/api/3d/history'),
});
async function load3d() {
  const r = await api('/api/3d/status');
  $('#bar-model').textContent = 'IA 3D : ' + r.model;
  $('#s3d-status').innerHTML = r.blender
    ? `${r.running ? '<span style="color:#86efac">● en marche</span> ' + esc(r.version) : '○ arrêté (démarre à la première demande)'}<br><span class="muted">${esc(r.blender)}</span>`
    : '<span style="color:#fca5a5">Blender n’est pas installé sur le serveur.</span><br><span class="muted">Linux : relancez l’installeur et choisissez « Installer Blender ». Sinon indiquez son chemin dans le panel (Paramètres).</span>';
  $('#s3d-projects').innerHTML = r.projects.map((p) => `<div class="item"><span title="${esc(p.modified)}">${esc(p.name)}</span><button class="ib" data-open="${esc(p.name)}">Ouvrir</button></div>`).join('') || '<div class="muted small">Aucun projet enregistré.</div>';
  $$('[data-open]').forEach((b) => (b.onclick = () => guard(async () => { await api('/api/3d/file', { json: { action: 'open', name: b.dataset.open } }); $('#s3d-save-name').value = b.dataset.open; load3d(); })));
  $('#s3d-exports').innerHTML = r.exports.map((x) => `<div class="item"><span>${esc(x.name)}</span><button class="ib" data-dl="${esc(x.url)}" data-name="${esc(x.name)}">⤓</button></div>`).join('') || '<div class="muted small">Rien pour l’instant.</div>';
  $$('[data-dl]').forEach((b) => (b.onclick = () => guard(async () => { const u = await blobUrl(b.dataset.dl); const a = document.createElement('a'); a.href = u; a.download = b.dataset.name; a.click(); })));
  s3dChat.setBusy(r.busy);
  if (r.last && r.last.n) showFrame(r.last);
  await s3dChat.reload();
}
async function showFrame(ev) {
  $('#s3d-frame').textContent = ev.n ? `aperçu n° ${ev.n}` : '';
  if (ev.scene) $('#s3d-scene').textContent = ev.scene;
  if (ev.image) {
    const url = await blobUrl(ev.image).catch(() => '');
    if (url) { if (s3d.frameUrl) URL.revokeObjectURL(s3d.frameUrl); s3d.frameUrl = url; $('#s3d-img').src = url; $('#s3d-empty').classList.add('hidden'); }
  }
  s3d.glb = ev.glb || '';
  if (s3d.view === 'orbit') loadOrbit();
}
async function loadOrbit() {
  if (!s3d.glb) return;
  if (!s3d.viewer) { const m = await import('./viewer3d.js'); s3d.viewer = m.mount($('#s3d-orbit')); }
  const url = await blobUrl(s3d.glb).catch(() => '');
  if (url) s3d.viewer.show(url);
}
$$('.seg button').forEach((b) => (b.onclick = () => {
  s3d.view = b.dataset.view;
  $$('.seg button').forEach((x) => x.classList.toggle('on', x === b));
  $('#s3d-img').classList.toggle('hidden', s3d.view !== 'image');
  $('#s3d-orbit').classList.toggle('hidden', s3d.view !== 'orbit');
  if (s3d.view === 'orbit') loadOrbit();
}));
$('#s3d-new').onclick = () => guard(async () => { if (confirm('Repartir d’une scène vide ? (ce qui n’est pas enregistré est perdu)')) { await api('/api/3d/file', { json: { action: 'new' } }); load3d(); } });
$('#s3d-refresh').onclick = () => guard(async () => { await api('/api/3d/preview', { json: {} }); });
$('#s3d-save').onclick = () => guard(async () => { const name = $('#s3d-save-name').value.trim() || 'projet'; await api('/api/3d/file', { json: { action: 'save', name } }); toast('Projet enregistré : ' + name); load3d(); });
$('#s3d-stop').onclick = () => guard(async () => { if (confirm('Arrêter Blender sur le serveur ? La scène non enregistrée sera perdue.')) { await api('/api/3d/stop', { json: {} }); load3d(); } });

function on3dEvent(ev) {
  if (ev.topic !== '3d') return;
  if (ev.type === 'agent') {
    s3dChat.event(ev);
    $('#s3d-ai').classList.toggle('hidden', !(ev.state === 'start' || ev.state === 'tool' || ev.state === 'result' || ev.state === 'say'));
    if (ev.state === 'tool') $('#s3d-activity').textContent = '→ ' + ev.name.replace('blender_', '') + (ev.args ? ' : ' + ev.args : '');
    if (ev.state === 'done' || ev.state === 'stopped') { $('#s3d-activity').textContent = ''; load3d().catch(() => {}); }
    return;
  }
  if (ev.type === 'frame') showFrame(ev);
  if (ev.type === 'render') { toast('Rendu terminé : visible dans « Rendus et exports ».'); blobUrl(ev.image).then((u) => { $('#s3d-img').src = u; }).catch(() => {}); }
  if (ev.type === 'export' || ev.type === 'status') load3d().catch(() => {});
}

// ================================================================= démarrage
let unit = params.get('unit') === '3d' ? '3d' : 'code';
function setUnit(u) {
  unit = u;
  $$('.units button').forEach((b) => b.classList.toggle('on', b.dataset.unit === u));
  $('#unit-code').classList.toggle('hidden', u !== 'code');
  $('#unit-3d').classList.toggle('hidden', u !== '3d');
  (u === 'code' ? loadProjects() : load3d()).catch((e) => toast(e.message, 'error'));
  relisten();
}
$$('.units button').forEach((b) => (b.onclick = () => setUnit(b.dataset.unit)));
live.topics = () => (unit === 'code' ? ['code', 'code:' + code.slug] : ['3d']);
live.handlers.push((ev) => (unit === 'code' ? onCodeEvent(ev) : on3dEvent(ev)));
setUnit(unit);
liveLoop();
