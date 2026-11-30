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
  const nearBottom = () => feed.scrollHeight - feed.scrollTop - feed.clientHeight < 120;
  const scroll = (force) => { if (force || nearBottom()) feed.scrollTop = feed.scrollHeight; };
  const add = (cls, text) => { const stick = nearBottom(); const d = document.createElement('div'); d.className = cls; d.textContent = text; feed.appendChild(d); scroll(stick); return d; };
  // Flux en direct d'une étape : la réflexion (repliable) puis le texte de l'IA, écrits au fil de l'eau
  let live = { think: null, text: null };
  const closeThink = () => {
    const t = live.think;
    if (t && !t.classList.contains('done')) {
      t.classList.add('done', 'folded');
      const words = t.querySelector('.think-body').textContent.trim().split(/\s+/).length;
      t.querySelector('.think-head').textContent = `▸ Réflexion (${words} mots) — cliquer pour relire`;
    }
  };
  const thinkBlock = () => {
    if (!live.think) {
      const d = document.createElement('div');
      d.className = 'think';
      d.innerHTML = '<div class="think-head">● Réflexion en cours…</div><div class="think-body"></div>';
      d.querySelector('.think-head').onclick = () => d.classList.contains('done') && d.classList.toggle('folded');
      feed.appendChild(d);
      live.think = d;
    }
    return live.think;
  };
  const chat = {
    busy: false,
    setSub(t) { $('.chat-sub', el).textContent = t; },
    setBusy(b) { chat.busy = b; stopBtn.classList.toggle('hidden', !b); },
    add,
    async reload() {
      feed.innerHTML = ''; live = { think: null, text: null };
      try { for (const m of await history()) add('msg ' + m.role, m.content); } catch {}
      if (!feed.children.length) add('msg assistant', sub);
      scroll(true);
    },
    photo(url, what) {
      const d = document.createElement('div');
      d.className = 'photo';
      d.innerHTML = `<div class="small muted">📷 Capture : ${esc(what || '')}</div><img alt="">`;
      feed.appendChild(d);
      blobUrl(url).then((u) => { const img = $('img', d); img.src = u; img.onclick = () => window.open(u); scroll(true); }).catch(() => {});
    },
    event(ev) {
      if (ev.type !== 'agent') return;
      const stick = nearBottom();
      if (ev.state === 'start') { chat.setBusy(true); }
      else if (ev.state === 'step') { closeThink(); live = { think: null, text: null }; }
      else if (ev.state === 'think') { const b = thinkBlock(); b.querySelector('.think-body').textContent += ev.text; b.querySelector('.think-body').scrollTop = 1e9; }
      else if (ev.state === 'text') {
        closeThink();
        if (!live.text) { live.text = document.createElement('div'); live.text.className = 'msg assistant streaming'; feed.appendChild(live.text); }
        live.text.textContent += ev.text;
      }
      else if (ev.state === 'tool') { closeThink(); if (live.text) { live.text.classList.remove('streaming'); live.text.classList.add('act', 'say'); live.text.classList.remove('msg', 'assistant'); live.text = null; } add('act tool', `→ ${ev.name}${ev.args ? ' (' + ev.args + ')' : ''}`); }
      else if (ev.state === 'result') add('act' + (ev.error ? ' err' : ''), ev.text.split('\n')[0].slice(0, 220));
      else if (ev.state === 'say') add('act say', ev.text);
      else if (ev.state === 'done') {
        closeThink();
        if (live.text) { live.text.classList.remove('streaming'); live.text.textContent = ev.text; live.text = null; } else add('msg assistant', ev.text);
        chat.setBusy(false);
      }
      else if (ev.state === 'stopped') { closeThink(); live.text = null; add('act err', 'Tâche arrêtée.'); chat.setBusy(false); }
      scroll(stick);
    },
  };
  $('form', el).onsubmit = (e) => {
    e.preventDefault();
    const text = ta.value.trim();
    if (!text) return;
    if (chat.busy && !chat.onBusySend) return toast('L’IA travaille encore : attendez ou arrêtez-la.');
    add('msg user', text); ta.value = ''; scroll(true);
    if (chat.busy && chat.onBusySend) { guard(() => chat.onBusySend(text)); return; }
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
  loadExtras();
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
  const boxed = code.sb && code.sb.docker && code.sb.image;
  if (on && !confirm(boxed
    ? 'Autoriser l’exécution du code de ce projet ?\n\nIl tournera dans l’environnement Linux clos du projet (conteneur sans internet, ressources limitées), ' + (code.timeout || 60) + ' s par commande. L’IA pourra aussi y installer des paquets (internet ouvert le temps de l’installation) et y prendre des captures d’écran.'
    : 'Autoriser l’exécution du code de ce projet sur le serveur ?\n\nAucun environnement clos n’est disponible (Docker absent) : le code lancé (par vous ou par l’IA) aura les mêmes droits que le service Jarvis sur la machine. Limité au dossier du projet et à ' + (code.timeout || 60) + ' s par commande.')) return;
  code.project = await api(`/api/code/projects/${code.slug}`, { method: 'PUT', json: { exec: on } });
  renderExec(); loadExtras();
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

// ---- colonnes IA : onglets Discussion / Objectif et réflexion visible (communs au code et à la 3D)
function setupColumn(col, { chatEl, goalEl, thinkEl, thinkKey, thinkDefault }) {
  $$('.chat-tabs button', col).forEach((b) => (b.onclick = () => {
    $$('.chat-tabs button', col).forEach((x) => x.classList.toggle('on', x === b));
    chatEl.classList.toggle('hidden', b.dataset.tab !== 'chat');
    goalEl.classList.toggle('hidden', b.dataset.tab !== 'goal');
  }));
  api('/api/config').then((c) => { const v = (c[thinkKey] || {}).think; thinkEl.checked = v === undefined ? thinkDefault : !!v; }).catch(() => {});
  thinkEl.onchange = (e) => guard(async () => {
    await api('/api/config', { method: 'PUT', json: { [thinkKey]: { think: e.target.checked } } });
    toast(e.target.checked ? 'Réflexion activée : vous la verrez s’écrire (étapes plus lentes).' : 'Réflexion coupée : étapes plus rapides.');
  });
}

// ---- mode objectif : l'IA travaille en continu, cycle après cycle (panneau commun aux deux unités)
function makeGoalPanel({ box, badge, col, base, chat, intro, placeholder, planNote, beforeStart }) {
  const render = (g) => {
    g = g || { active: false };
    const st = g.status;
    badge.textContent = g.active ? (st === 'running' ? `cycle ${g.cycle}` : { done: 'atteint', paused: 'pause', blocked: 'bloqué', stopped: 'arrêté' }[st] || '') : '';
    chat.onBusySend = g.active && st === 'running' ? async (text) => { await api(`${base()}/goal/note`, { json: { text } }); toast('Remarque transmise : l’IA en tiendra compte au prochain cycle.'); } : null;
    if (!g.active) {
      box.innerHTML = `<p class="small muted">${intro}</p><textarea data-g="text" placeholder="${esc(placeholder)}"></textarea>
        <button class="btn primary" data-g="go">▶ Lancer l’objectif</button>`;
      $('[data-g="go"]', box).onclick = () => guard(async () => {
        const goal = $('[data-g="text"]', box).value.trim();
        if (!goal) return toast('Décrivez l’objectif.');
        if (beforeStart) await beforeStart();
        render(await api(`${base()}/goal`, { json: { goal } }));
        chat.setBusy(true);
        $('.chat-tabs button[data-tab="chat"]', col).click();
      });
      return;
    }
    const label = { running: `en cours — cycle ${g.cycle}`, paused: 'en pause', done: 'objectif atteint ✓', blocked: 'bloqué', stopped: 'arrêté' }[st] || st;
    box.innerHTML = `<div class="g-status"><span class="g-pill ${esc(st)}">${esc(label)}</span><span class="spacer"></span>
        ${st === 'running' ? '<button class="btn" data-g="pause">⏸ Pause</button>' : st !== 'done' ? '<button class="btn primary" data-g="resume">▶ Reprendre</button>' : ''}
        ${st !== 'done' && st !== 'stopped' ? '<button class="btn danger" data-g="stop">■ Arrêter</button>' : ''}<button class="ib" data-g="clear" title="Effacer l’objectif">🗑</button></div>
      <div><h4>Objectif</h4><div class="small">${esc(g.goal)}</div></div>
      ${g.result && st !== 'running' ? `<div class="small ${st === 'done' ? '' : 'muted'}">${esc(g.result)}</div>` : ''}
      <div class="row gap"><input data-g="note" placeholder="Remarque pour le prochain cycle…" style="flex:1"><button class="btn" data-g="note-go">Envoyer</button></div>
      ${g.notes && g.notes.length ? `<div class="small muted">En attente : ${g.notes.map(esc).join(' · ')}</div>` : ''}
      <div><h4>Plan de l’IA</h4><pre class="plan">${esc(g.plan || '(le plan sera écrit au premier cycle)')}</pre></div>
      <div><h4>Cycles</h4>${(g.history || []).slice().reverse().map((h) => `<div class="cycle"><b>Cycle ${h.cycle}</b> · ${Math.round((h.seconds || 0) / 60)} min\n${esc(h.summary)}</div>`).join('') || '<div class="small muted">Aucun cycle terminé.</div>'}</div>`;
    const act = (path) => guard(async () => render(await api(`${base()}/goal${path}`, { json: {} })));
    const on = (k, fn) => { const el = $(`[data-g="${k}"]`, box); if (el) el.onclick = fn; };
    on('pause', () => act('/pause'));
    on('stop', () => confirm('Arrêter l’objectif ? (il pourra être repris)') && act('/stop'));
    on('resume', () => act(''));
    on('clear', () => guard(async () => { if (confirm(`Effacer cet objectif et son historique ? ${planNote}`)) { await api(`${base()}/goal`, { method: 'DELETE' }); render({ active: false }); } }));
    on('note-go', () => guard(async () => { const t = $('[data-g="note"]', box).value.trim(); if (t) { render(await api(`${base()}/goal/note`, { json: { text: t } })); toast('Remarque transmise.'); } }));
  };
  return render;
}

const codeCol = $('#unit-code .chat-col');
setupColumn(codeCol, { chatEl: $('#code-chat'), goalEl: $('#goal-panel'), thinkEl: $('#think-toggle'), thinkKey: 'code', thinkDefault: true });
code.goal = { active: false };
const renderGoal = makeGoalPanel({
  box: $('#goal-panel'), badge: $('#goal-badge'), col: codeCol, chat: codeChat, base: () => `/api/code/${code.slug}`,
  intro: 'Donnez un objectif : l’IA travaille en continu, par cycles (plan → code → tests dans l’environnement clos → vérification), jusqu’à l’atteindre. Elle tient un plan dans le projet et repart de cette base à chaque cycle. Vous pouvez la mettre en pause, l’arrêter, ou lui envoyer des remarques à tout moment.',
  placeholder: "Ex. : une application web de liste de tâches en Flask, avec ajout, suppression, cases à cocher, sauvegarde SQLite et tests pytest. L'interface doit être propre sur mobile.",
  planNote: '(le plan reste dans .jarvis/plan.md)', beforeStart: async () => { if (code.dirty) await saveNow(); },
});

// ---- environnement Linux clos (conteneur) et graphe du projet
function renderSandbox(sb) {
  code.sb = sb;
  const chip = $('#sb-chip');
  if (!sb.docker) { chip.innerHTML = `<span title="${esc(sb.error || '')}">🐧 env. clos indisponible</span>`; return; }
  if (!sb.image) { chip.innerHTML = sb.building ? '🐧 construction de l’image…' : '🐧 <button class="ib" id="sb-build">Construire l’environnement clos</button>'; $('#sb-build') && ($('#sb-build').onclick = () => guard(async () => { await api('/api/code/sandbox/build', { json: {} }); termAdd('[construction de l’image de l’environnement clos : plusieurs minutes la première fois]\n', 'sys'); })); return; }
  const c = sb.container;
  const lbl = { running: '<span style="color:#86efac">● démarré</span>', exited: '○ arrêté', absent: '○ pas encore créé', created: '○ créé' }[c] || esc(c);
  chip.innerHTML = `🐧 conteneur clos ${lbl}
    ${c === 'running' ? '<button class="ib" data-sb="stop" title="Arrêter">■</button>' : '<button class="ib" data-sb="start" title="Démarrer">▶</button>'}
    <button class="ib" data-sb="reset" title="Recréer à neuf">↺</button>`;
  $$('[data-sb]', chip).forEach((b) => (b.onclick = () => guard(async () => {
    if (b.dataset.sb === 'reset' && !confirm('Recréer l’environnement à neuf ? (les paquets installés sont effacés ; le projet reste)')) return;
    const r = await api(`/api/code/${code.slug}/sandbox`, { json: { action: b.dataset.sb } });
    toast(r.text); renderSandbox({ ...sb, container: r.container });
  })));
}
function renderGraph(g) {
  const el = $('#graph-info');
  if (!g || !g.installed) { el.textContent = ''; return; }
  el.innerHTML = g.built ? `🕸 Graphe : ${g.nodes} éléments · ${g.communities} groupes · <a id="graph-rebuild">mettre à jour</a>` : '🕸 <a id="graph-rebuild">Construire le graphe du projet</a>';
  $('#graph-rebuild').onclick = () => guard(async () => { el.textContent = '🕸 construction du graphe…'; renderGraph(await api(`/api/code/${code.slug}/graph`, { json: {} })); });
}
async function loadExtras() {
  if (!code.slug) { renderGoal({ active: false }); return; }
  try { const x = await api(`/api/code/${code.slug}/extras`); renderGoal(x.goal); renderSandbox(x.sandbox); renderGraph(x.graph); } catch {}
}

function onCodeEvent(ev) {
  if (ev.topic === 'code' && ev.type === 'projects') { loadProjects(code.slug).catch(() => {}); return; }
  if (ev.topic === 'code' && ev.type === 'sandbox') {
    if (ev.state === 'build-log') termAdd(ev.text, 'sys');
    if (ev.state === 'build-end') { termAdd(ev.ok ? '\n[environnement clos prêt]\n' : '\n[construction échouée]\n', ev.ok ? 'ok' : 'err'); loadExtras(); }
    return;
  }
  if (ev.topic !== 'code:' + code.slug) return;
  if (ev.type === 'goal') { renderGoal(ev); return; }
  if (ev.type === 'photo') { codeChat.photo(ev.url, ev.what); return; }
  if (ev.type === 'graph') { if (ev.state === 'ready') renderGraph({ installed: true, built: true, ...ev }); else $('#graph-info').textContent = '🕸 mise à jour du graphe…'; return; }
  if (ev.type === 'sandbox' && ev.state === 'status') { if (code.sb) renderSandbox({ ...code.sb, container: ev.status }); return; }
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
    if (ev.state === 'start') {
      code.running = true;
      termAdd(`${ev.where === 'conteneur' ? '🐧' : '$'} ${ev.command}${ev.install ? '   (installation : internet ouvert le temps de la commande)' : ''}${ev.by === 'ai' ? '   (lancé par l’IA)' : ''}\n`, 'sys');
      if (ev.where === 'conteneur' && code.sb) renderSandbox({ ...code.sb, container: 'running' });
    }
    else if (ev.state === 'bg') termAdd(`🐧 en arrière-plan : ${ev.command}\n`, 'sys');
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
const s3dCol = $('#unit-3d .chat-col');
setupColumn(s3dCol, { chatEl: $('#s3d-chat'), goalEl: $('#s3d-goal-panel'), thinkEl: $('#s3d-think-toggle'), thinkKey: 'studio3d', thinkDefault: false });
const renderGoal3d = makeGoalPanel({
  box: $('#s3d-goal-panel'), badge: $('#s3d-goal-badge'), col: s3dCol, chat: s3dChat, base: () => '/api/3d',
  intro: 'Donnez un objectif : l’IA 3D travaille en continu, par cycles (fiches de savoir-faire → plan pièce par pièce → construction avec les recettes → vérification sur l’aperçu → corrections), jusqu’à un résultat abouti. Vous pouvez la mettre en pause, l’arrêter, ou lui envoyer des remarques à tout moment.',
  placeholder: 'Ex. : un petit village enneigé : trois maisons aux toits rouges, des sapins, un bonhomme de neige, une voiture garée, un sol blanc et un bel éclairage.',
  planNote: '',
});
function renderInstall(st) {
  if (!st || st.state === 'idle' || st.state === 'ready') return false;
  const pct = Math.round((st.progress || 0) * 100);
  $('#s3d-status').innerHTML = st.state === 'error'
    ? `<span style="color:#fca5a5">Installation de Blender impossible :</span><br><span class="muted">${esc(st.error)}</span><br><button class="btn" id="s3d-install">Réessayer</button>`
    : `Installation automatique de Blender ${esc(st.version || '')}… ${st.state === 'extracting' ? 'décompression' : pct + ' %'}<div class="install-bar"><div style="width:${st.state === 'extracting' ? 100 : pct}%"></div></div>`;
  $('#s3d-install') && ($('#s3d-install').onclick = () => guard(() => api('/api/3d/install', { json: {} })));
  return true;
}
async function load3d(full = true) {
  const r = await api('/api/3d/status');
  $('#bar-model').textContent = 'IA 3D : ' + r.model;
  if (!renderInstall(r.install)) {
    $('#s3d-status').innerHTML = r.blender
      ? `${r.running ? '<span style="color:#86efac">● en marche</span> ' + esc(r.version) : '○ arrêté (démarre à la première demande)'}<br><span class="muted">${esc(r.blender)}</span>`
      : r.auto_install ? 'Blender n’est pas encore installé : il s’installe tout seul (dernière version officielle, ~350 Mo).<br><button class="btn" id="s3d-install">Installer maintenant</button>'
        : '<span style="color:#fca5a5">Blender n’est pas installé sur le serveur.</span>';
    $('#s3d-install') && ($('#s3d-install').onclick = () => guard(async () => { await api('/api/3d/install', { json: {} }); renderInstall({ state: 'downloading', progress: 0 }); }));
  }
  renderGoal3d(r.goal);
  $('#s3d-projects').innerHTML = r.projects.map((p) => `<div class="item"><span title="${esc(p.modified)}">${esc(p.name)}</span><button class="ib" data-open="${esc(p.name)}">Ouvrir</button></div>`).join('') || '<div class="muted small">Aucun projet enregistré.</div>';
  $$('[data-open]').forEach((b) => (b.onclick = () => guard(async () => { await api('/api/3d/file', { json: { action: 'open', name: b.dataset.open } }); $('#s3d-save-name').value = b.dataset.open; load3d(); })));
  $('#s3d-exports').innerHTML = r.exports.map((x) => `<div class="item"><span>${esc(x.name)}</span><button class="ib" data-dl="${esc(x.url)}" data-name="${esc(x.name)}">⤓</button></div>`).join('') || '<div class="muted small">Rien pour l’instant.</div>';
  $$('[data-dl]').forEach((b) => (b.onclick = () => guard(async () => { const u = await blobUrl(b.dataset.dl); const a = document.createElement('a'); a.href = u; a.download = b.dataset.name; a.click(); })));
  s3dChat.setBusy(r.busy);
  if (full && r.last && r.last.n) showFrame(r.last);
  if (full) await s3dChat.reload();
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
    $('#s3d-ai').classList.toggle('hidden', ev.state === 'done' || ev.state === 'stopped');
    if (ev.state === 'tool') $('#s3d-activity').textContent = '→ ' + ev.name.replace('blender_', '') + (ev.args ? ' : ' + ev.args : '');
    if (ev.state === 'done' || ev.state === 'stopped') { $('#s3d-activity').textContent = ''; load3d(false).catch(() => {}); }
    return;
  }
  if (ev.type === 'goal') { renderGoal3d(ev); return; }
  if (ev.type === 'install') { if (ev.state === 'ready' || ev.state === 'error') load3d(false).catch(() => {}); else renderInstall({ ...ev, progress: (ev.progress || 0) / 100 }); return; }
  if (ev.type === 'skill') { s3dChat.add('act', `📘 fiche de savoir-faire lue : ${ev.name}`); return; }
  if (ev.type === 'frame') showFrame(ev);
  if (ev.type === 'render') { toast('Rendu terminé : visible dans « Rendus et exports ».'); blobUrl(ev.image).then((u) => { $('#s3d-img').src = u; }).catch(() => {}); }
  if (ev.type === 'export' || ev.type === 'status') load3d(false).catch(() => {});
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
