/* Panel J.A.R.V.I.S — application monopage sans dépendance. */
'use strict';

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Math.round(n || 0).toLocaleString('fr-FR');
const fmtShort = (n) => n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' M' : n >= 1e4 ? Math.round(n / 1e3) + ' k' : fmt(n);
const bytes = (b) => b >= 1e9 ? (b / 1e9).toFixed(1) + ' Go' : (b / 1e6).toFixed(0) + ' Mo';
const today = () => new Date().toLocaleDateString('sv-SE');

// ---------------------------------------------------------------- icônes
const ICONS = {
  dashboard: '<path d="M3 13h8V3H3zM13 21h8V11h-8zM3 21h8v-6H3zM13 3v6h8V3z"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 21l1.9-5.4A8 8 0 1 1 21 12z"/>',
  models: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
  plug: '<path d="M9 2v6M15 2v6M6 8h12v4a6 6 0 0 1-12 0zM12 18v4"/>',
  report: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
  memory: '<path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2zM9 21h6"/>',
  pc: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  log: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 6-10 7L2 6"/>',
  discord: '<path d="M8 12h.01M16 12h.01M7.5 17.5 6 20c-2-.5-3.6-1.6-4-2 0-5 1.5-9.5 3-12 1.5-1 3-1.5 4.5-1.5L10 6h4l.5-1.5c1.5 0 3 .5 4.5 1.5 1.5 2.5 3 7 3 12-.4.4-2 1.5-4 2l-1.5-2.5"/><path d="M7 16.5c3 1.3 7 1.3 10 0"/>',
  whatsapp: '<path d="M3 21l1.6-4.7A9 9 0 1 1 8 19.6z"/><path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1.2-1.4-2-1-1 .9c-1-.4-1.8-1.2-2.2-2.2l.9-1-1-2z"/>',
  instagram: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.5 6.5h.01"/>',
  messenger: '<path d="M12 2C6.5 2 2 6.1 2 11.2c0 2.9 1.4 5.4 3.7 7.1V22l3.4-1.9c.9.3 1.9.4 2.9.4 5.5 0 10-4.1 10-9.2S17.5 2 12 2z"/><path d="m7 13 3-3 3 2 4-3-3 3-3-2z"/>',
  telegram: '<path d="M21 4 2.5 11.2l6.3 2.3L19 7l-8 8 .5 5 3-3.5 4.5 3.5z"/>',
  slack: '<path d="M14.5 2a1.5 1.5 0 0 0 0 3H16V3.5A1.5 1.5 0 0 0 14.5 2zM9.5 22a1.5 1.5 0 0 0 0-3H8v1.5A1.5 1.5 0 0 0 9.5 22zM2 9.5A1.5 1.5 0 0 0 5 9.5V8H3.5A1.5 1.5 0 0 0 2 9.5zM22 14.5a1.5 1.5 0 0 0-3 0V16h1.5a1.5 1.5 0 0 0 1.5-1.5z"/><path d="M8 5h3M13 19h3M5 11v3M19 10v3M10 8h4v8h-4z"/>',
  home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  google: '<path d="M21 12.2c0-.7-.1-1.3-.2-1.9H12v3.6h5.1a4.4 4.4 0 0 1-1.9 2.9v2.4h3.1c1.8-1.7 2.7-4.1 2.7-7z"/><path d="M12 21.5c2.6 0 4.7-.9 6.3-2.3l-3.1-2.4c-.9.6-2 .9-3.2.9-2.5 0-4.6-1.7-5.3-3.9H3.5v2.5A9.5 9.5 0 0 0 12 21.5z"/><path d="M6.7 13.8a5.7 5.7 0 0 1 0-3.6V7.7H3.5a9.5 9.5 0 0 0 0 8.6z"/><path d="M12 6.3c1.4 0 2.6.5 3.6 1.4l2.7-2.7A9.5 9.5 0 0 0 3.5 7.7l3.2 2.5C7.4 8 9.5 6.3 12 6.3z"/>',
  microsoft: '<rect x="3" y="3" width="8" height="8"/><rect x="13" y="3" width="8" height="8"/><rect x="3" y="13" width="8" height="8"/><rect x="13" y="13" width="8" height="8"/>',
  webhook: '<path d="M18 16.9A4 4 0 1 1 14 21H8M6 17l3.5-6A4 4 0 1 1 15.4 8M12 7l3.5 6a4 4 0 1 1-1.4 5.5"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5"/>',
  send: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
  speaker: '<path d="M11 5 6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/>',
  update: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
  clip: '<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/>',
  video: '<rect x="2" y="5" width="14" height="14" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
  audio: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  sheet: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18"/>',
  slides: '<rect x="3" y="4" width="18" height="12" rx="1"/><path d="M2 4h20M12 16v5M8 21l4-5 4 5"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
  timer: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>',
  agent: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 8V4M9 13h.01M15 13h.01M9 16.5h6"/><circle cx="12" cy="3.5" r="1"/>',
  code: '<path d="m8 8-5 4 5 4M16 8l5 4-5 4M14 4l-4 16"/>',
  phone: '<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  backup: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/>',
};
const icon = (name, cls = '') => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ICONS.plug}</svg>`;

const NAV = [
  ['dashboard', 'Tableau de bord', 'dashboard'],
  ['mail', 'Rapport des e-mails', 'mail'],
  ['chat', 'Parler à Jarvis', 'chat'],
  ['timers', 'Minuteurs', 'timer'],
  ['agent', 'Agent', 'agent'],
  ['studio', 'Studio code & 3D', 'code'],
  ['files', 'Fichiers & vidéos', 'clip'],
  ['models', 'Modèles IA', 'models'],
  ['integrations', 'Intégrations', 'plug'],
  ['reports', 'Rapports', 'report'],
  ['history', 'Historique', 'history'],
  ['memory', 'Mémoire', 'memory'],
  ['clients', 'Client PC', 'pc'],
  ['mobile', 'Appli mobile', 'phone'],
  ['journal', 'Journal', 'log'],
  ['backups', 'Sauvegardes', 'backup'],
  ['settings', 'Paramètres', 'settings'],
  ['updates', 'Mises à jour', 'update'],
];

const SOURCE_LABELS = {
  client: 'Client PC', panel: 'Panel web', api: 'API', report: 'Rapports', email: 'E-mail', discord: 'Discord',
  whatsapp: 'WhatsApp', instagram: 'Instagram', messenger: 'Messenger', telegram: 'Telegram', slack: 'Slack',
  webhook: 'Webhook', system: 'Système', mail_report: 'Rapport des e-mails', analyse: 'Analyses d’e-mails',
  files: 'Lecture de fichiers', mobile: 'Appli mobile', briefing: 'Briefing du matin', memoire: 'Mémoire automatique',
};

// ---------------------------------------------------------------- API
async function api(path, opts = {}) {
  const init = { credentials: 'same-origin', headers: {}, ...opts };
  if (opts.json !== undefined) {
    init.body = JSON.stringify(opts.json);
    init.headers['Content-Type'] = 'application/json';
    init.method = init.method || 'POST';
  }
  const r = await fetch(path, init);
  if (r.status === 401 && !path.startsWith('/api/auth/login')) {
    showLogin();
    throw new Error('Session expirée');
  }
  const type = r.headers.get('content-type') || '';
  const data = type.includes('json') ? await r.json() : await r.text();
  if (!r.ok) throw new Error((data && data.detail) || data || r.statusText);
  return data;
}

async function sse(path, body, onEvent) {
  const r = await fetch(path, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(await r.text());
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i).trim();
      buf = buf.slice(i + 2);
      if (chunk.startsWith('data:')) onEvent(JSON.parse(chunk.slice(5)));
    }
  }
}

function toast(msg, type = '') {
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  $('#toast').appendChild(el);
  setTimeout(() => el.remove(), type === 'error' ? 7000 : 4000);
}

function modal(html) {
  $('#modal-box').innerHTML = html;
  $('#modal').classList.remove('hidden');
  $$('[data-close]', $('#modal-box')).forEach((b) => (b.onclick = closeModal));
  return $('#modal-box');
}
function closeModal() { $('#modal').classList.add('hidden'); $('#modal-box').innerHTML = ''; $('#modal-box').classList.remove('wide'); }
$('#modal').addEventListener('mousedown', (e) => { if (e.target.id === 'modal') closeModal(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

async function guard(btn, fn) {
  const old = btn && btn.innerHTML;
  if (btn) { btn.disabled = true; btn.innerHTML = '…'; }
  try { return await fn(); }
  catch (e) { toast(e.message, 'error'); }
  finally { if (btn) { btn.disabled = false; btn.innerHTML = old; } }
}

// ---------------------------------------------------------------- shell
let STATUS = null;
const orbs = {};

function showLogin() {
  $('#app').classList.add('hidden');
  $('#login').classList.remove('hidden');
  if (!orbs.login) orbs.login = new JarvisOrb($('#login-orb'));
  $('#login-password').focus();
}

$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  $('#login-error').textContent = '';
  orbs.login && orbs.login.setState('thinking');
  try {
    await api('/api/auth/login', { json: { password: $('#login-password').value } });
    orbs.login && orbs.login.setState('wake');
    $('#login-password').value = '';
    boot();
  } catch (err) {
    orbs.login && orbs.login.setState('error');
    setTimeout(() => orbs.login && orbs.login.setState('idle'), 1200);
    $('#login-error').textContent = err.message;
  }
});

$('#logout').addEventListener('click', async (e) => {
  e.preventDefault();
  await api('/api/auth/logout', { method: 'POST' }).catch(() => {});
  showLogin();
});

async function refreshStatus() {
  STATUS = await api('/api/status');
  $('#ollama-dot').className = 'dot ' + (STATUS.ollama.online ? 'on' : 'off');
  $('#ollama-ver').textContent = STATUS.ollama.online ? STATUS.ollama.version : 'hors ligne';
  $('#side-model').textContent = STATUS.model;
  $('#side-model').title = STATUS.model;
  return STATUS;
}

async function boot() {
  try { await api('/api/auth/me'); } catch { return; }
  $('#login').classList.add('hidden');
  $('#app').classList.remove('hidden');
  $('#nav').innerHTML = NAV.map(([id, label, ic]) => id === 'studio'
    ? `<a href="/studio/" target="_blank" rel="noopener" data-page="studio">${icon(ic)}${label} ↗</a>`
    : `<a href="#${id}" data-page="${id}">${icon(ic)}${label}</a>`).join('');
  if (!orbs.side) orbs.side = new JarvisOrb($('#side-orb'), { particles: 20 });
  await refreshStatus().catch(() => {});
  route();
  watchTimers();
  // nouvelle version disponible ? (vérification en arrière-plan, en cache côté serveur)
  api('/api/update').then((u) => {
    const c = u.last_check || {};
    markUpdateNav(!c.error && c.available ? (c.behind || 1) : 0);
  }).catch(() => {});
}

window.addEventListener('hashchange', route);

let cleanup = null;
function route() {
  const page = (location.hash || '#dashboard').slice(1);
  const view = VIEWS[page] || VIEWS.dashboard;
  $$('#nav a').forEach((a) => a.classList.toggle('active', a.dataset.page === page));
  if (cleanup) { try { cleanup(); } catch {} cleanup = null; }
  // Chaque navigation rend dans un conteneur neuf : une page lente qui finit après coup écrit dans
  // un conteneur détaché et n'écrase jamais la page affichée.
  const ticket = ++routeTicket;
  const root = document.createElement('div');
  root.innerHTML = '<div class="muted">Chargement…</div>';
  $('#view').replaceChildren(root);
  Promise.resolve(view(root)).then((c) => {
    if (typeof c !== 'function') return;
    if (ticket === routeTicket) cleanup = c; else { try { c(); } catch {} }
  }).catch((e) => { if (ticket === routeTicket) root.innerHTML = `<div class="card">Erreur : ${esc(e.message)}</div>`; });
}
let routeTicket = 0;

const head = (title, sub = '', actions = '') =>
  `<div class="page-head"><div><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ''}</div><div class="row">${actions}</div></div>`;

// ---------------------------------------------------------------- graphique empilé
function stackedBars(el, rows, keys) {
  // rows: [{label, sub, values:{key:n}}], keys: [{key, label, color}]
  const W = Math.max(el.clientWidth, 320), H = 240, padL = 48, padB = 26, padT = 10;
  const innerW = W - padL - 8, innerH = H - padB - padT;
  const totals = rows.map((r) => keys.reduce((s, k) => s + (r.values[k.key] || 0), 0));
  const rawMax = Math.max(4, ...totals);
  const step = Math.pow(10, Math.floor(Math.log10(rawMax)));
  const niceMax = [1, 2, 2.5, 5, 10].map((m) => m * step).find((v) => v >= rawMax) || rawMax;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * niceMax);
  const slot = innerW / rows.length;
  const bw = Math.max(4, Math.min(34, slot * 0.62));
  const y = (v) => padT + innerH - (v / niceMax) * innerH;
  const labelEvery = Math.ceil(rows.length / 10);
  let svg = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Tokens par jour">`;
  ticks.forEach((t) => {
    svg += `<line class="grid-line" x1="${padL}" x2="${W - 8}" y1="${y(t)}" y2="${y(t)}"/>`;
    svg += `<text class="axis-label" x="${padL - 8}" y="${y(t) + 4}" text-anchor="end">${fmtShort(t)}</text>`;
  });
  rows.forEach((r, i) => {
    const x = padL + slot * i + (slot - bw) / 2;
    let base = padT + innerH;
    const segs = keys.filter((k) => (r.values[k.key] || 0) > 0);
    segs.forEach((k, si) => {
      const hgt = ((r.values[k.key] || 0) / niceMax) * innerH;
      const gap = si > 0 ? 2 : 0;
      const top = base - hgt;
      const h2 = Math.max(0, hgt - gap);
      if (si === segs.length - 1) {
        const rad = Math.min(4, h2, bw / 2);
        svg += `<path fill="${k.color}" d="M${x},${base - gap} V${top + rad} Q${x},${top} ${x + rad},${top} H${x + bw - rad} Q${x + bw},${top} ${x + bw},${top + rad} V${base - gap} Z"/>`;
      } else {
        svg += `<rect fill="${k.color}" x="${x}" y="${top}" width="${bw}" height="${h2}"/>`;
      }
      base = top;
    });
    if (i % labelEvery === 0 || i === rows.length - 1) {
      svg += `<text class="axis-label" x="${x + bw / 2}" y="${H - 8}" text-anchor="middle">${esc(r.label)}</text>`;
    }
    svg += `<rect class="hit" data-i="${i}" x="${padL + slot * i}" y="${padT}" width="${slot}" height="${innerH}"/>`;
  });
  svg += '</svg>';
  el.innerHTML = svg + '<div class="tooltip hidden"></div>';
  const tip = $('.tooltip', el);
  $$('.hit', el).forEach((h) => {
    h.addEventListener('mousemove', (e) => {
      const r = rows[+h.dataset.i];
      tip.innerHTML = `<div class="muted">${esc(r.sub || r.label)}</div>` +
        keys.map((k) => `<div><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${k.color};margin-right:6px"></i>${k.label} : <b>${fmt(r.values[k.key])}</b></div>`).join('') +
        `<div>Total : <b>${fmt(totals[+h.dataset.i])}</b></div>`;
      tip.classList.remove('hidden');
      const box = el.getBoundingClientRect();
      let left = e.clientX - box.left + 14;
      if (left + 190 > box.width) left = e.clientX - box.left - 190;
      tip.style.left = left + 'px';
      tip.style.top = Math.max(0, e.clientY - box.top - 40) + 'px';
    });
    h.addEventListener('mouseleave', () => tip.classList.add('hidden'));
  });
}

function barRows(items, valueOf, labelOf) {
  if (!items.length) return '<div class="list-empty">Aucune donnée aujourd’hui</div>';
  const max = Math.max(1, ...items.map(valueOf));
  return items.map((it) => `<div class="bar-row"><span>${esc(labelOf(it))}</span><div class="track"><div style="width:${(valueOf(it) / max) * 100}%"></div></div><span class="v">${fmt(valueOf(it))}</span></div>`).join('');
}

// ---------------------------------------------------------------- pages
const VIEWS = {};

VIEWS.dashboard = async (root) => {
  const [st, usage, md] = await Promise.all([refreshStatus(), api('/api/usage?days=14'), api('/api/maildigest').catch(() => null)]);
  const t = usage.day;
  const delta = (() => {
    const s = usage.series; const y = s[s.length - 2];
    const yt = y ? y.prompt_tokens + y.completion_tokens : 0;
    if (!yt) return 'pas de donnée hier';
    const d = ((t.total_tokens - yt) / yt) * 100;
    return `${d >= 0 ? '+' : ''}${d.toFixed(0)} % vs hier`;
  })();
  root.innerHTML = head(`Bonjour, je suis ${esc(st.assistant_name)}.`, 'Vue d’ensemble de votre assistant local.',
    `<a class="btn primary" href="#chat">${icon('chat')}Parler à Jarvis</a>`) + mailDashCard(md) + `
    <div class="grid g4">
      <div class="card stat"><div class="label">Tokens aujourd’hui</div><div class="value">${fmt(t.total_tokens)}</div><div class="sub">${fmt(t.prompt_tokens)} entrée · ${fmt(t.completion_tokens)} générés · ${delta}</div></div>
      <div class="card stat"><div class="label">Requêtes aujourd’hui</div><div class="value">${fmt(t.requests)}</div><div class="sub">temps moyen ${(t.avg_ms / 1000).toFixed(1).replace('.', ',')} s</div></div>
      <div class="card stat"><div class="label">Cumul des tokens</div><div class="value">${fmtShort(usage.totals.total_tokens)}</div><div class="sub">${fmt(usage.totals.requests)} requêtes depuis l’installation</div></div>
      <div class="card stat"><div class="label">Modèle actif</div><div class="value" style="font-size:18px;margin-top:12px;overflow:hidden;text-overflow:ellipsis">${esc(st.model)}</div>
        <div class="sub"><span class="dot ${st.ollama.online ? 'on' : 'off'}"></span>${st.ollama.online ? 'Ollama ' + esc(st.ollama.version) + (st.ollama.running.length ? ' · chargé en mémoire' : '') : 'Ollama hors ligne'}</div></div>
    </div>
    <div class="card" style="margin-top:16px">
      <div class="card-head">
        <h2>Tokens consommés par jour</h2>
        <div class="row">
          <div class="legend"><span><i style="background:var(--series-1)"></i>Entrée (prompt)</span><span><i style="background:var(--series-2)"></i>Générés</span></div>
          <select id="range" style="width:auto"><option value="7">7 jours</option><option value="14" selected>14 jours</option><option value="30">30 jours</option><option value="90">90 jours</option></select>
          <button class="btn sm ghost" id="toggle-table">Tableau</button>
        </div>
      </div>
      <div class="chart" id="chart"></div>
      <div id="chart-table" class="hidden"></div>
    </div>
    <div class="grid g2" style="margin-top:16px">
      <div class="card"><div class="card-head"><h2>Aujourd’hui par source</h2><span class="muted small">tokens</span></div>
        ${barRows(t.by_source, (s) => (s.prompt_tokens || 0) + (s.completion_tokens || 0), (s) => SOURCE_LABELS[s.source] || s.source)}</div>
      <div class="card"><div class="card-head"><h2>Aujourd’hui par modèle</h2><span class="muted small">tokens</span></div>
        ${barRows(t.by_model, (s) => (s.prompt_tokens || 0) + (s.completion_tokens || 0), (s) => s.model)}</div>
    </div>
    <div id="jobs-card"></div>
    <div class="grid g3" style="margin-top:16px">
      <div class="card"><h3>Voix</h3><p style="margin-top:8px">Reconnaissance : ${st.stt ? '<span class="badge good">Whisper actif</span>' : '<span class="badge">non installée</span>'}</p><p>Synthèse : ${st.tts ? '<span class="badge good">active</span>' : '<span class="badge">navigateur</span>'}</p></div>
      <div class="card"><h3>Intégrations</h3><p style="margin-top:8px"><span class="value mono" style="font-size:22px">${st.integrations}</span> active(s)</p><a href="#integrations">Gérer les comptes →</a></div>
      <div class="card"><h3>Client PC</h3><p style="margin-top:8px" class="muted">Dites « Hey Jarvis » depuis votre ordinateur.</p><a href="#clients">Connecter un PC →</a></div>
    </div>`;

  let series = usage.series;
  const draw = () => {
    const rows = series.map((d) => {
      const dt = new Date(d.day + 'T12:00:00');
      return { label: dt.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }), sub: dt.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' }) + ` · ${d.requests} requêtes`, values: { p: d.prompt_tokens, c: d.completion_tokens } };
    });
    stackedBars($('#chart'), rows, [{ key: 'p', label: 'Entrée', color: 'var(--series-1)' }, { key: 'c', label: 'Générés', color: 'var(--series-2)' }]);
    $('#chart-table').innerHTML = `<table><thead><tr><th>Jour</th><th class="num">Requêtes</th><th class="num">Entrée</th><th class="num">Générés</th><th class="num">Total</th></tr></thead><tbody>${series.slice().reverse().map((d) => `<tr><td>${d.day}</td><td class="num">${fmt(d.requests)}</td><td class="num">${fmt(d.prompt_tokens)}</td><td class="num">${fmt(d.completion_tokens)}</td><td class="num">${fmt(d.prompt_tokens + d.completion_tokens)}</td></tr>`).join('')}</tbody></table>`;
  };
  draw();
  $('#range').onchange = async (e) => { series = (await api('/api/usage?days=' + e.target.value)).series; draw(); };
  $('#toggle-table').onclick = () => { $('#chart').classList.toggle('hidden'); $('#chart-table').classList.toggle('hidden'); };
  const onResize = () => draw();
  window.addEventListener('resize', onResize);
  $$('[data-tab]', root).forEach((a) => (a.onclick = () => sessionStorage.setItem('jarvis_mail_tab', a.dataset.tab)));
  $$('.card-head a[href="#mail"]', root).forEach((a) => (a.onclick = () => sessionStorage.removeItem('jarvis_mail_tab')));
  const stopJobs = jobsCard(root);
  return () => { window.removeEventListener('resize', onResize); stopJobs(); };
};

// Carte « Tâches de fond » : analyses longues (ex. 10 000 e-mails) avec progression en direct.
function jobsCard(root) {
  let timer = 0, alive = true;
  const render = async () => {
    if (!alive) return;
    let list = [];
    try { list = await api('/api/jobs'); } catch { return; }
    const el = $('#jobs-card', root);
    if (!el || !alive) return;
    const recent = list.filter((j) => j.status === 'en cours' || (j.finished && Date.now() - new Date(j.finished) < 864e5)).slice(0, 6);
    el.innerHTML = recent.length ? `<div class="card" style="margin-top:16px"><div class="card-head"><h2>Tâches de fond</h2><span class="muted small">analyses longues</span></div>
      ${recent.map((j) => `<div style="padding:10px 0;border-bottom:1px solid var(--border)">
        <div class="row"><b style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(j.title)}</b>
          <span class="badge ${j.status === 'terminée' ? 'good' : j.status === 'erreur' ? 'bad' : j.status === 'en cours' ? 'accent' : ''}">${esc(j.status)}</span>
          ${j.status === 'en cours' ? `<button class="btn sm ghost" data-cancel="${j.id}">Annuler</button>` : `<button class="btn sm" data-result="${j.id}">Résultat</button>`}</div>
        ${j.status === 'en cours' ? `<div class="progress" style="margin:8px 0 4px"><div style="width:${(j.progress * 100).toFixed(1)}%"></div></div>
          <div class="small muted">${Math.round(j.progress * 100)} % — ${esc(j.detail)}${j.eta ? ` · reste ~${esc(j.eta)}` : ''}</div>` : `<div class="small muted">${esc(j.finished ? j.finished.replace('T', ' ') : '')}</div>`}
      </div>`).join('')}</div>` : '';
    $$('[data-cancel]', el).forEach((b) => (b.onclick = () => guard(b, async () => { await api(`/api/jobs/${b.dataset.cancel}/cancel`, { method: 'POST' }); render(); })));
    $$('[data-result]', el).forEach((b) => (b.onclick = () => {
      const j = recent.find((x) => x.id === b.dataset.result);
      modal(`<div class="card-head"><h2>${esc(j.title)}</h2><button class="btn ghost" data-close>✕</button></div><pre style="white-space:pre-wrap;font:inherit;margin:0">${esc(j.result || j.detail)}</pre>`);
    }));
    clearTimeout(timer);
    if (alive) timer = setTimeout(render, list.some((j) => j.status === 'en cours') ? 2000 : 15000);
  };
  render();
  return () => { alive = false; clearTimeout(timer); };
}

// ---------------------------------------------------------------- chat vocal
VIEWS.chat = async (root) => {
  const st = STATUS || (await refreshStatus());
  let convId = sessionStorage.getItem('jarvis_conv') || null;
  let speak = localStorage.getItem('jarvis_speak') !== '0';
  root.innerHTML = head('Parler à Jarvis', 'Écrivez, parlez, joignez un fichier ou une vidéo (trombone, glisser-déposer), ou collez un lien.',
    `<button class="btn ${speak ? 'primary' : ''}" id="speak-toggle">${icon('speaker')}Voix ${speak ? 'activée' : 'coupée'}</button>
     <button class="btn" id="new-conv">${icon('plus')}Nouvelle conversation</button>`) + `
    <div class="chat-wrap">
      <div class="card orb-panel"><canvas id="chat-orb"></canvas><div class="orb-status" id="orb-status">en veille</div></div>
      <div class="card chat">
        <div class="messages" id="messages"></div>
        <div class="attach-bar hidden" id="attach-bar"></div>
        <form class="composer" id="composer">
          <button type="button" class="btn" id="attach" title="Joindre un fichier, une image, une vidéo…">${icon('clip')}</button>
          <input type="file" id="file-input" multiple hidden>
          <button type="button" class="btn mic" id="mic" title="Parler">${icon('mic')}</button>
          <textarea id="input" placeholder="Demandez quelque chose à Jarvis… (Entrée pour envoyer)" rows="1"></textarea>
          <button class="btn primary" type="submit">${icon('send')}</button>
        </form>
      </div>
    </div>`;
  const orb = new JarvisOrb($('#chat-orb'));
  const label = $('#orb-status');
  const setState = (s, text) => { orb.setState(s); label.textContent = text; };
  const msgs = $('#messages');
  let audioCtx = null, rafId = 0, currentAudio = null;

  const add = (role, text, meta = '') => {
    const el = document.createElement('div');
    el.className = `msg ${role}`;
    el.innerHTML = esc(text) + (meta ? `<span class="meta">${esc(meta)}</span>` : '');
    msgs.appendChild(el);
    msgs.scrollTop = msgs.scrollHeight;
  };

  if (convId) {
    try {
      (await api('/api/conversations/' + convId)).forEach((m) => {
        const att = m.content.match(/\n\[Fichiers joints : (.*)\]$/);
        add(m.role, att ? m.content.slice(0, att.index) : m.content, att ? 'pièces jointes : ' + att[1].replace(/ \(id \w+\)/g, '') : '');
      });
    } catch {}
  }
  if (!msgs.children.length) add('assistant', `Bonjour. Je suis ${st.assistant_name}, à votre service.`);

  const ctx = () => (audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)());
  const meter = (analyser) => {
    const data = new Uint8Array(analyser.fftSize);
    const loop = () => {
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (const v of data) sum += ((v - 128) / 128) ** 2;
      const lvl = Math.min(1, Math.sqrt(sum / data.length) * 4);
      orb.setLevel(lvl);
      rafId = requestAnimationFrame(loop);
      return lvl;
    };
    loop();
  };
  const stopMeter = () => { cancelAnimationFrame(rafId); orb.setLevel(0); };

  async function say(text) {
    if (!speak) { setState('idle', 'en veille'); return; }
    setState('speaking', 'parle');
    try {
      if (st.tts) {
        const r = await fetch('/api/tts', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
        if (!r.ok) throw new Error('tts');
        const buf = await ctx().decodeAudioData(await r.arrayBuffer());
        const src = ctx().createBufferSource();
        const an = ctx().createAnalyser(); an.fftSize = 1024;
        src.buffer = buf; src.connect(an); an.connect(ctx().destination);
        currentAudio = src;
        meter(an);
        await new Promise((res) => { src.onended = res; src.start(); });
        stopMeter();
      } else if ('speechSynthesis' in window) {
        await new Promise((res) => {
          const u = new SpeechSynthesisUtterance(text);
          u.lang = 'fr-FR';
          u.onboundary = () => orb.setLevel(0.6 + Math.random() * 0.4);
          u.onend = res; u.onerror = res;
          speechSynthesis.speak(u);
        });
      }
    } catch (e) { /* voix indisponible : on continue silencieusement */ }
    currentAudio = null;
    setState('idle', 'en veille');
  }

  // Voix en continu : chaque phrase est synthétisée dès qu'elle arrive (en parallèle) et dite dans l'ordre
  const ttsBuf = (text) => fetch('/api/tts', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })
    .then((r) => { if (!r.ok) throw new Error('tts'); return r.arrayBuffer(); }).then((b) => ctx().decodeAudioData(b));
  function newVoice() {
    const v = { count: 0, chain: Promise.resolve() };
    v.push = (text) => {
      if (!speak || !/[\p{L}\p{N}]/u.test(text)) return;
      v.count++;
      if (!st.tts) { v.chain = v.chain.then(() => say(text)); return; }
      const audio = ttsBuf(text).catch(() => null);
      v.chain = v.chain.then(async () => {
        const buf = await audio;
        if (!buf || !speak) return;
        setState('speaking', 'parle');
        const src = ctx().createBufferSource();
        const an = ctx().createAnalyser(); an.fftSize = 1024;
        src.buffer = buf; src.connect(an); an.connect(ctx().destination);
        currentAudio = src;
        meter(an);
        await new Promise((res) => { src.onended = res; src.start(); });
        stopMeter();
        currentAudio = null;
      });
    };
    return v;
  }
  async function streamChat(payload, onSentence) {
    const r = await fetch('/api/chat/stream', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    if (r.status === 404) return null;                       // serveur plus ancien
    if (!r.ok) { let d = r.statusText; try { d = (await r.json()).detail || d; } catch {} throw new Error(d); }
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = '', result = null;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i).trim();
        buf = buf.slice(i + 1);
        if (!line) continue;
        const ev = JSON.parse(line);
        if (ev.type === 'sentence') onSentence(ev.text);
        else if (ev.type === 'done') result = ev.result;
        else if (ev.type === 'error') throw new Error(ev.detail || 'Erreur du serveur');
      }
    }
    if (!result) throw new Error('Réponse interrompue : renvoyez votre demande.');
    return result;
  }

  // ---- pièces jointes : envoi immédiat, lecture en arrière-plan, progression dans les pastilles
  let pending = [];
  const bar = $('#attach-bar');
  const chipState = (p) => {
    if (p.error) return `<span class="bad-text">${esc(p.error)}</span>`;
    if (!p.id) return `envoi ${Math.round((p.up || 0) * 100)} %`;
    if (p.status === 'prêt') return 'lu · prêt';
    if (p.status === 'erreur') return `<span class="bad-text">${esc(p.detail)}</span>`;
    if (p.status === 'en attente') return 'en attente de lecture';
    return `lecture ${Math.round((p.progress || 0) * 100)} %${p.detail ? ' · ' + esc(p.detail) : ''}`;
  };
  const renderChips = () => {
    bar.classList.toggle('hidden', !pending.length);
    bar.innerHTML = pending.map((p) => `<div class="chip${p.status === 'prêt' ? ' ok' : ''}${p.error || p.status === 'erreur' ? ' err' : ''}">
      ${icon(KIND_ICON[p.kind] || 'file')}<div class="chip-text"><b>${esc(p.name)}</b><small>${chipState(p)}</small></div>
      <button type="button" class="x" data-key="${esc(p.key)}" title="Retirer">✕</button></div>`).join('');
    $$('.x', bar).forEach((b) => (b.onclick = () => { pending = pending.filter((p) => p.key !== b.dataset.key); renderChips(); }));
  };
  const addFiles = (list) => {
    for (const file of list) {
      const p = { key: Math.random().toString(36).slice(2), name: file.name || 'image collée.png', kind: guessKind(file.name), up: 0 };
      pending.push(p);
      uploadFile(file, (r) => { p.up = r; renderChips(); })
        .then((row) => { Object.assign(p, { id: row.id, kind: row.kind || p.kind, status: row.status, progress: row.progress, detail: row.detail }); renderChips(); })
        .catch((e) => { p.error = e.message; renderChips(); });
    }
    renderChips();
  };
  try {   // fichiers choisis depuis la page « Fichiers & vidéos » (bouton Demander)
    for (const f of JSON.parse(sessionStorage.getItem('jarvis_attach') || '[]')) pending.push({ key: f.id, id: f.id, name: f.name, kind: f.kind, status: f.status, progress: 1, detail: '' });
  } catch {}
  sessionStorage.removeItem('jarvis_attach');
  renderChips();
  const pollTimer = setInterval(async () => {
    const todo = pending.filter((p) => p.id && !fileDone(p));
    if (!todo.length) return;
    for (const p of todo) {
      try { const f = await api(`/api/files/${p.id}?light=1`); Object.assign(p, { status: f.status, progress: f.progress, detail: f.detail, kind: f.kind || p.kind, name: f.name }); } catch {}
    }
    renderChips();
  }, 1500);
  $('#attach').onclick = () => $('#file-input').click();
  $('#file-input').onchange = (e) => { addFiles([...e.target.files]); e.target.value = ''; };
  const chatCard = $('.card.chat', root);
  chatCard.addEventListener('dragover', (e) => { if ([...e.dataTransfer.types].includes('Files')) { e.preventDefault(); chatCard.classList.add('drop'); } });
  chatCard.addEventListener('dragleave', (e) => { if (!chatCard.contains(e.relatedTarget)) chatCard.classList.remove('drop'); });
  chatCard.addEventListener('drop', (e) => { e.preventDefault(); chatCard.classList.remove('drop'); if (e.dataTransfer.files.length) addFiles([...e.dataTransfer.files]); });
  $('#input').addEventListener('paste', (e) => { const fl = [...((e.clipboardData && e.clipboardData.files) || [])]; if (fl.length) { e.preventDefault(); addFiles(fl); } });

  async function send(text) {
    text = text.trim();
    if (pending.some((p) => !p.id && !p.error)) return toast('Patientez : un fichier est encore en cours d’envoi.');
    const ready = pending.filter((p) => p.id && p.status !== 'erreur');
    if (!text && !ready.length) return;
    const ids = ready.map((p) => p.id);
    const reading = ready.some((p) => !fileDone(p));
    add('user', text || (ids.length > 1 ? 'Lis ces fichiers.' : 'Lis ce fichier.'), ready.length ? 'pièces jointes : ' + ready.map((p) => p.name).join(', ') : '');
    pending = [];
    renderChips();
    $('#input').value = '';
    setState('thinking', reading ? 'lecture du fichier' : 'réflexion');
    try {
      const payload = { message: text, conversation_id: convId, source: 'panel', files: ids };
      const voice = newVoice();
      const r = await streamChat(payload, voice.push) || await api('/api/chat', { json: payload });
      convId = r.conversation_id;
      sessionStorage.setItem('jarvis_conv', convId);
      add('assistant', r.reply, `${fmt(r.usage.total_tokens)} tokens${r.tools_used.length ? ' · outils : ' + r.tools_used.join(', ') : ''}`);
      await voice.chain;
      if (voice.count) setState('idle', 'en veille');
      else await say(r.reply);                                   // rien reçu en continu : lecture d'un bloc
    } catch (e) {
      setState('error', 'erreur');
      add('assistant', 'Erreur : ' + e.message);
      setTimeout(() => setState('idle', 'en veille'), 1500);
    }
  }

  $('#composer').onsubmit = (e) => { e.preventDefault(); send($('#input').value); };
  $('#input').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send($('#input').value); } };
  $('#new-conv').onclick = () => { convId = null; sessionStorage.removeItem('jarvis_conv'); msgs.innerHTML = ''; add('assistant', 'Nouvelle conversation. Je vous écoute.'); };
  $('#speak-toggle').onclick = (e) => {
    speak = !speak; localStorage.setItem('jarvis_speak', speak ? '1' : '0');
    e.currentTarget.className = 'btn ' + (speak ? 'primary' : '');
    e.currentTarget.innerHTML = `${icon('speaker')}Voix ${speak ? 'activée' : 'coupée'}`;
    if (!speak && currentAudio) currentAudio.stop();
    if (!speak) speechSynthesis && speechSynthesis.cancel();
  };

  // Micro : enregistrement + arrêt automatique après un silence
  let rec = null;
  $('#mic').onclick = async () => {
    if (rec) { rec.stop(); return; }
    if (!st.stt) return toast('La reconnaissance vocale n’est pas installée sur le serveur.', 'error');
    if (!navigator.mediaDevices || !window.isSecureContext) return toast('Le micro du navigateur exige HTTPS (ou localhost). Utilisez le client PC ou un reverse-proxy HTTPS.', 'error');
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
    catch { return toast('Accès au micro refusé.', 'error'); }
    const chunks = [];
    rec = new MediaRecorder(stream);
    const an = ctx().createAnalyser(); an.fftSize = 1024;
    ctx().createMediaStreamSource(stream).connect(an);
    const data = new Uint8Array(an.fftSize);
    let lastVoice = performance.now(), heard = false;
    const started = performance.now();
    const loop = () => {
      if (!rec) return;
      an.getByteTimeDomainData(data);
      let sum = 0; for (const v of data) sum += ((v - 128) / 128) ** 2;
      const lvl = Math.min(1, Math.sqrt(sum / data.length) * 5);
      orb.setLevel(lvl);
      if (lvl > 0.08) { lastVoice = performance.now(); heard = true; }
      const now = performance.now();
      if ((heard && now - lastVoice > 1500) || now - started > 20000 || (!heard && now - started > 7000)) { rec.state === 'recording' && rec.stop(); return; }
      rafId = requestAnimationFrame(loop);
    };
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      cancelAnimationFrame(rafId); orb.setLevel(0);
      $('#mic').classList.remove('rec');
      rec = null;
      setState('thinking', 'transcription');
      const fd = new FormData();
      fd.append('audio', new Blob(chunks, { type: chunks[0]?.type || 'audio/webm' }), 'voice.webm');
      try {
        const r = await api('/api/stt', { method: 'POST', body: fd });
        if (r.text) send(r.text); else { setState('idle', 'en veille'); toast('Je n’ai rien entendu.'); }
      } catch (e) { setState('error', 'erreur'); toast(e.message, 'error'); setTimeout(() => setState('idle', 'en veille'), 1200); }
    };
    rec.start();
    $('#mic').classList.add('rec');
    setState('listening', 'écoute');
    loop();
  };

  return () => { clearInterval(pollTimer); cancelAnimationFrame(rafId); if (currentAudio) try { currentAudio.stop(); } catch {} ; if (rec) rec.stop(); audioCtx && audioCtx.close(); };
};

// ---------------------------------------------------------------- fichiers, vidéos et liens
const KIND_ICON = { pdf: 'file', doc: 'file', text: 'file', archive: 'file', sheet: 'sheet', slides: 'slides', image: 'image', audio: 'audio', video: 'video', web: 'link' };
const EXT_GUESS = { image: /\.(png|jpe?g|jfif|webp|gif|bmp|tiff?)$/i, video: /\.(mp4|mkv|webm|mov|avi|m4v|wmv|flv|mpe?g|3gp)$/i, audio: /\.(mp3|wav|m4a|ogg|oga|opus|flac|aac|wma)$/i, sheet: /\.(xlsx|xlsm|csv|tsv|ods)$/i, slides: /\.(pptx|odp)$/i };
const guessKind = (name) => Object.keys(EXT_GUESS).find((k) => EXT_GUESS[k].test(name || '')) || 'file';
const fileDone = (f) => f.status === 'prêt' || f.status === 'erreur';
const kindIcon = (f) => KIND_ICON[f.kind] || (f.source === 'url' ? 'link' : 'file');
const webUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : '');
const fsize = (b) => (b >= 1e9 ? (b / 1e9).toFixed(1).replace('.', ',') + ' Go' : b >= 1e6 ? (b / 1e6).toFixed(1).replace('.', ',') + ' Mo' : b >= 1e3 ? Math.round(b / 1e3) + ' Ko' : (b || 0) + ' o');
const fdate = (iso) => new Date(iso).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });

function uploadFile(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/files');
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch {}
      if (xhr.status === 401) { showLogin(); return reject(new Error('Session expirée')); }
      if (xhr.status >= 400) return reject(new Error((data && data.detail) || xhr.statusText || 'Envoi impossible'));
      resolve(data);
    };
    xhr.onerror = () => reject(new Error('Envoi interrompu'));
    const fd = new FormData();
    fd.append('file', file, file.name || 'image.png');
    xhr.send(fd);
  });
}

function fileBadge(f) {
  if (f.status === 'prêt') return '<span class="badge good">lu</span>';
  if (f.status === 'erreur') return '<span class="badge bad">erreur</span>';
  if (f.status === 'en attente') return '<span class="badge">en attente</span>';
  return `<span class="badge accent">${Math.round((f.progress || 0) * 100)} %</span>`;
}

VIEWS.files = async (root) => {
  let data = await api('/api/files');
  const uploads = [];
  const c = data.config || {};
  const langs = [['', 'Détection automatique'], ['fr', 'Français'], ['en', 'Anglais'], ['es', 'Espagnol'], ['de', 'Allemand'], ['it', 'Italien']];
  root.innerHTML = head('Fichiers & vidéos', 'Donnez à Jarvis un document, une image, un enregistrement, une vidéo ou un lien : il le lit, le résume et répond à vos questions dessus.') + `
    <div class="grid g2">
      <div class="card dropzone" id="drop" tabindex="0" role="button" aria-label="Choisir des fichiers">
        ${icon('clip', 'big')}
        <div><b>Déposez des fichiers ici</b> ou cliquez pour choisir</div>
        <div class="muted small">PDF, Word, Excel, PowerPoint, OpenOffice, EPUB, texte et code, images, audio, vidéos, ZIP</div>
        <input type="file" id="pick" multiple hidden>
      </div>
      <div class="card">
        <div class="card-head"><h2>${icon('link', 'ico-inline')}Lire un lien</h2></div>
        <form id="url-form" class="form">
          <input id="url" placeholder="https://… page web, article, PDF, vidéo YouTube, TikTok, Vimeo…" autocomplete="off">
          <div class="row"><button class="btn primary">Lire le lien</button></div>
        </form>
        <div class="muted small" id="caps" style="margin-top:12px"></div>
      </div>
    </div>
    <div class="card"><div class="card-head"><h2>Fichiers lus</h2><span class="muted small" id="storage"></span></div><div id="files-list"></div></div>
    <details class="card" id="fsettings"><summary><b>Réglages de lecture</b></summary>
      <form class="form" id="fs-form" style="margin-top:14px">
        <label class="field">Modèle de vision (images, pages scannées, images des vidéos)
          <select name="vision_model"><option value="">Automatique (${esc(data.vision_model || 'aucun modèle installé')})</option>${data.vision_models.map((m) => `<option ${m === c.vision_model ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>
          <span class="help">${data.chat_sees_images ? 'Votre modèle de conversation voit les images : il est utilisé par défaut.' : 'Votre modèle de conversation ne voit pas les images : un modèle de vision est utilisé pour les décrire.'}</span></label>
        <div class="grid g3">
          <label class="field">Images analysées par vidéo<input type="number" name="video_frames" min="0" max="40" value="${esc(c.video_frames)}"><span class="help">0 = transcription seule</span></label>
          <label class="field">Durée max. d’une vidéo (minutes)<input type="number" name="max_media_minutes" min="1" max="600" value="${esc(c.max_media_minutes)}"></label>
          <label class="field">Langue des transcriptions<select name="transcribe_language">${langs.map(([v, l]) => `<option value="${v}" ${v === (c.transcribe_language || '') ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
          <label class="field">Taille max. d’un envoi (Mo)<input type="number" name="max_upload_mb" min="1" value="${esc(c.max_upload_mb)}"></label>
          <label class="field">Garder les originaux jusqu’à (Mo)<input type="number" name="keep_originals_mb" min="0" value="${esc(c.keep_originals_mb)}"><span class="help">Au-delà, seul le contenu lu est gardé</span></label>
          <label class="field">Pages scannées lues par PDF<input type="number" name="max_ocr_pages" min="0" max="500" value="${esc(c.max_ocr_pages)}"></label>
        </div>
        <label class="field">Dossiers du serveur que Jarvis peut lire
          <textarea name="folders" rows="3" placeholder="C:\\Users\\vous\\Documents">${esc((c.folders || []).join('\n'))}</textarea>
          <span class="help">Un chemin par ligne. Vide = aucun accès. Jarvis pourra alors chercher et lire ces fichiers quand vous le lui demandez (« lis le devis dans mes documents »).</span></label>
        <label class="check"><input type="checkbox" name="allow_private_urls" ${c.allow_private_urls ? 'checked' : ''}> Autoriser les liens du réseau local (déconseillé)</label>
        <div class="row"><button class="btn primary">Enregistrer</button></div>
      </form>
    </details>`;

  const caps = () => {
    const parts = [data.vision_model ? `Vision : <b>${esc(data.vision_model)}</b>` : '<span class="bad-text">Aucun modèle de vision : images et pages scannées non lisibles (installez par ex. gemma3:4b)</span>',
      data.stt ? 'Transcription : <b>Whisper</b>' : '<span class="bad-text">Transcription indisponible (Whisper non installé)</span>'];
    $('#caps').innerHTML = parts.join(' · ') + '<br>Vous pouvez aussi coller un lien directement dans la conversation.';
  };
  caps();

  const ask = (f) => {
    sessionStorage.setItem('jarvis_attach', JSON.stringify([{ id: f.id, name: f.name, kind: f.kind, status: f.status }]));
    location.hash = '#chat';
  };

  const viewFile = async (id) => {
    const f = await api('/api/files/' + id);
    const box = modal(`<div class="card-head"><h2>${icon(kindIcon(f), 'ico-inline')}${esc(f.name)}</h2><button class="btn ghost sm" data-close>✕</button></div>
      <div class="muted small">${esc(f.kind_label)}${f.meta_line ? ' · ' + esc(f.meta_line) : ''}${f.size ? ' · ' + fsize(f.size) : ''} · ${esc(f.detail)}</div>
      ${webUrl(f.origin) ? `<div class="small" style="margin-top:4px;overflow-wrap:anywhere"><a href="${esc(webUrl(f.origin))}" target="_blank" rel="noopener noreferrer">${esc(f.origin)}</a></div>` : ''}
      ${f.kind === 'image' && f.has_original ? `<img class="file-preview" src="/api/files/${esc(f.id)}/raw" alt="${esc(f.name)}">` : ''}
      ${f.meta && f.meta.note ? `<div class="doc" style="margin-top:10px">${esc(f.meta.note)}</div>` : ''}
      <h3 style="margin:18px 0 6px">Résumé</h3><div class="file-summary">${esc(f.summary)}</div>
      <h3 style="margin:18px 0 6px">Contenu lu par Jarvis</h3><pre class="file-content">${esc(f.content)}${f.truncated ? '\n\n[… aperçu limité aux 60 000 premiers caractères]' : ''}</pre>
      <div class="row" style="margin-top:14px"><span class="spacer"></span>${f.has_original ? `<a class="btn" href="/api/files/${esc(f.id)}/raw" download>${icon('download')}Original</a>` : ''}<button class="btn primary" id="m-ask">${icon('chat')}Poser une question</button></div>`);
    box.classList.add('wide');
    $('#m-ask').onclick = () => { closeModal(); ask(f); };
  };

  const renderList = () => {
    const rows = data.files;
    $('#storage').textContent = `${rows.length} fichier${rows.length > 1 ? 's' : ''} · ${fsize(data.storage.bytes)} sur le disque`;
    const up = uploads.map((u) => `<div class="file-row"><div class="ico">${icon(guessKind(u.name) === 'file' ? 'file' : guessKind(u.name))}</div><div class="file-main"><div class="file-name">${esc(u.name)}</div>
      ${u.error ? `<div class="bad-text small">${esc(u.error)}</div>` : `<div class="progress" style="margin-top:6px"><div style="width:${Math.round(u.pct * 100)}%"></div></div><div class="muted small">envoi ${Math.round(u.pct * 100)} %</div>`}</div><div></div></div>`).join('');
    $('#files-list').innerHTML = up + (rows.length ? rows.map((f) => `
      <div class="file-row">
        <div class="ico">${icon(kindIcon(f))}</div>
        <div class="file-main">
          <div class="file-name">${esc(f.name)}</div>
          <div class="muted small">${esc(f.kind_label)}${f.meta_line ? ' · ' + esc(f.meta_line) : ''}${f.size ? ' · ' + fsize(f.size) : ''} · ${esc(fdate(f.created))}</div>
          ${!fileDone(f) ? `<div class="progress" style="margin-top:6px"><div style="width:${Math.round((f.progress || 0) * 100)}%"></div></div><div class="muted small">${esc(f.detail)}</div>`
            : f.status === 'erreur' ? `<div class="bad-text small">${esc(f.detail)}</div>`
            : f.summary ? `<div class="file-sum">${esc(f.summary.replace(/\s+/g, ' ').slice(0, 240))}${f.summary.length > 240 ? '…' : ''}</div>` : ''}
        </div>
        <div class="row file-actions">${fileBadge(f)}
          ${f.status === 'prêt' ? `<button class="btn sm" data-view="${esc(f.id)}">Voir</button><button class="btn sm primary" data-ask="${esc(f.id)}">${icon('chat')}Demander</button>` : ''}
          ${f.status === 'erreur' ? `<button class="btn sm" data-retry="${esc(f.id)}">${icon('refresh')}Réessayer</button>` : ''}
          <button class="btn sm ghost" data-del="${esc(f.id)}" title="Supprimer" aria-label="Supprimer">${icon('trash')}</button>
        </div>
      </div>`).join('') : (up ? '' : '<div class="list-empty">Aucun fichier pour l’instant. Déposez-en un ci-dessus, ou joignez-le directement dans « Parler à Jarvis ».</div>'));
    const byId = (id) => data.files.find((f) => f.id === id);
    $$('[data-view]', root).forEach((b) => (b.onclick = () => guard(b, () => viewFile(b.dataset.view))));
    $$('[data-ask]', root).forEach((b) => (b.onclick = () => ask(byId(b.dataset.ask))));
    $$('[data-retry]', root).forEach((b) => (b.onclick = () => guard(b, async () => { await api(`/api/files/${b.dataset.retry}/retry`, { method: 'POST' }); await reload(); })));
    $$('[data-del]', root).forEach((b) => (b.onclick = () => {
      const f = byId(b.dataset.del);
      if (!confirm(`Supprimer « ${f ? f.name : ''} » et tout ce que Jarvis en a lu ?`)) return;
      guard(b, async () => { await api('/api/files/' + b.dataset.del, { method: 'DELETE' }); await reload(); });
    }));
  };
  const reload = async () => { data = await api('/api/files'); renderList(); };
  renderList();

  const send = (list) => {
    for (const file of list) {
      const u = { name: file.name || 'image collée.png', pct: 0 };
      uploads.push(u);
      uploadFile(file, (p) => { u.pct = p; renderList(); })
        .then(() => { uploads.splice(uploads.indexOf(u), 1); return reload(); })
        .catch((e) => { u.error = e.message; renderList(); setTimeout(() => { uploads.splice(uploads.indexOf(u), 1); renderList(); }, 8000); });
    }
    renderList();
  };
  const drop = $('#drop');
  drop.onclick = () => $('#pick').click();
  drop.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#pick').click(); } };
  $('#pick').onclick = (e) => e.stopPropagation();
  $('#pick').onchange = (e) => { send([...e.target.files]); e.target.value = ''; };
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); send([...e.dataTransfer.files]); });
  const onPaste = (e) => { const fl = [...((e.clipboardData && e.clipboardData.files) || [])]; if (fl.length && !e.target.closest('input,textarea')) { e.preventDefault(); send(fl); } };
  document.addEventListener('paste', onPaste);

  $('#url-form').onsubmit = (e) => {
    e.preventDefault();
    const url = $('#url').value.trim();
    if (!url) return;
    guard(e.submitter, async () => { await api('/api/files/url', { json: { url } }); $('#url').value = ''; toast('Lien en cours de lecture.', 'success'); await reload(); });
  };

  $('#fs-form').onsubmit = (e) => {
    e.preventDefault();
    const f = e.target;
    const files = {
      vision_model: f.vision_model.value, transcribe_language: f.transcribe_language.value,
      folders: f.folders.value.split('\n').map((s) => s.trim()).filter(Boolean), allow_private_urls: f.allow_private_urls.checked,
    };
    for (const k of ['video_frames', 'max_media_minutes', 'max_upload_mb', 'keep_originals_mb', 'max_ocr_pages']) files[k] = Math.max(0, parseInt(f[k].value, 10) || 0);
    guard(e.submitter, async () => {
      await api('/api/config', { method: 'PUT', json: { files } });
      data = await api('/api/files');
      caps();
      toast('Réglages enregistrés.', 'success');
    });
  };

  let timer = 0;
  const tick = async () => {
    const busy = data.files.some((f) => !fileDone(f)) || uploads.length;
    if (!document.hidden) {
      try {
        const next = await api('/api/files');
        const sig = (d) => d.files.map((f) => f.id + f.status + f.progress + f.name).join();
        if (sig(next) !== sig(data) || busy) { data = next; renderList(); }
      } catch {}
    }
    timer = setTimeout(tick, busy ? 1500 : 10000);
  };
  timer = setTimeout(tick, 1500);
  return () => { clearTimeout(timer); document.removeEventListener('paste', onPaste); };
};

// ---------------------------------------------------------------- modèles
VIEWS.models = async (root) => {
  const [m, cfg] = await Promise.all([api('/api/models'), api('/api/config')]);
  const installed = m.installed || [];
  const names = installed.map((x) => x.name);
  const running = new Set((m.running || []).map((x) => x.name));
  const opt = cfg.options || {};
  const hw = m.hardware || {};
  const cpuFirst = !!hw.cpu_only;
  const card = (c) => `<div class="card model-card${c.name === hw.recommended_cpu && cpuFirst ? ' rec' : ''}">
        <div class="row"><b class="mono">${esc(c.name)}</b>${c.name === hw.recommended_cpu && cpuFirst ? '<span class="badge accent">★ conseillé</span>' : ''}<span class="spacer"></span>${names.includes(c.name) ? '<span class="badge good">installé</span>' : ''}</div>
        <p class="muted small" style="margin:6px 0 10px">${esc(c.desc)}</p>
        <div class="row small" style="flex-wrap:wrap"><span class="badge">${String(c.size_gb).replace('.', ',')} Go</span><span class="badge ${hw.ram_gb && c.ram_gb > hw.ram_gb ? 'bad' : ''}">RAM ≥ ${c.ram_gb} Go</span>${c.active ? `<span class="badge">${esc(c.active)} actifs</span>` : ''}${c.speed ? `<span class="badge good">CPU : ${esc(c.speed)}</span>` : ''}${c.tools ? '<span class="badge accent">outils</span>' : ''}${c.vision ? '<span class="badge accent">vision</span>' : ''}<span class="spacer"></span>
        ${names.includes(c.name) ? (c.name === m.current ? '' : `<button class="btn sm" data-use="${c.name}">Utiliser</button>`) : `<button class="btn sm" data-pull="${c.name}">Télécharger</button>`}</div></div>`;
  const gpuGroup = `<h3 class="model-group">Avec carte graphique (GPU)</h3><div class="grid g3">${m.catalog.map(card).join('')}</div>`;
  const cpuGroup = `<h3 class="model-group">Optimisés CPU — serveur avec de la RAM mais sans carte graphique</h3>
    <p class="help">Sur processeur, la vitesse dépend des paramètres <b>actifs</b> à chaque mot : les modèles « MoE » sont gros (donc intelligents) mais n’en activent qu’une petite partie, ils restent rapides. En choisissant l’un d’eux sur un serveur sans GPU, Jarvis coupe la réflexion et garde le modèle en mémoire ${'1 h'} pour répondre plus vite.</p>
    <div class="grid g3">${(m.cpu_catalog || []).map(card).join('')}</div>`;
  const hwLine = hw.ram_gb ? `<div class="hw-line ${cpuFirst ? 'cpu' : ''}">${icon('models')}<div>Serveur : <b>${String(hw.ram_gb).replace('.', ',')} Go de RAM</b> · ${hw.cpu_threads} threads · carte graphique : <b>${esc(hw.gpu || 'aucune utilisable')}</b>${hw.ollama_local ? '' : ' · Ollama tourne sur une autre machine'}${hw.ollama_uses ? ` · Ollama utilise actuellement le <b>${hw.ollama_uses === 'gpu' ? 'GPU' : 'CPU seul'}</b>` : ''}
      ${cpuFirst ? `<br><span class="small">Pas de GPU : les modèles optimisés CPU sont affichés en premier${hw.recommended_cpu ? ` — conseillé pour cette RAM : <b class="mono">${esc(hw.recommended_cpu)}</b>` : ''}.</span>` : ''}</div></div>` : '';
  root.innerHTML = head('Modèles IA', 'Configurateur Ollama : choisissez, téléchargez et réglez le modèle utilisé par Jarvis.') +
    (!m.online ? `<div class="card" style="border-color:rgba(239,68,68,.4)"><b>Ollama est injoignable</b><p class="muted">${esc(m.error)}</p><p class="muted">Vérifiez l’URL dans Paramètres ou lancez <code>ollama serve</code>.</p></div>` : '') + `
    <div class="card">
      <div class="card-head"><h2>Modèle actif</h2><span class="badge accent">${esc(m.current)}</span></div>
      <div class="row"><select id="active-model" style="max-width:420px">${(names.includes(m.current) ? names : [m.current, ...names]).map((n) => `<option ${n === m.current ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>
      <button class="btn primary" id="apply-model">Utiliser ce modèle</button></div>
      ${!names.includes(m.current) && m.online ? `<p class="small" style="color:#fcd34d;margin-top:8px">Ce modèle n’est pas encore téléchargé : téléchargez-le ci-dessous.</p>` : ''}
    </div>
    <div class="card">
      <div class="card-head"><h2>Modèles installés</h2><span class="muted small">${installed.length} modèle(s)</span></div>
      ${installed.length ? `<table><thead><tr><th>Nom</th><th>Paramètres</th><th>Quantification</th><th class="num">Taille</th><th></th></tr></thead><tbody>
        ${installed.map((x) => `<tr><td><b>${esc(x.name)}</b> ${x.name === m.current ? '<span class="badge accent">actif</span>' : ''} ${running.has(x.name) ? '<span class="badge good">en mémoire</span>' : ''}</td>
          <td class="mono">${esc(x.details?.parameter_size || '')}</td><td class="mono">${esc(x.details?.quantization_level || '')}</td><td class="num">${bytes(x.size)}</td>
          <td style="text-align:right"><div class="row" style="justify-content:flex-end">
            ${x.name !== m.current ? `<button class="btn sm" data-use="${esc(x.name)}">Utiliser</button>` : ''}
            <button class="btn sm ghost" data-info="${esc(x.name)}">Infos</button>
            <button class="btn sm danger" data-del="${esc(x.name)}">Supprimer</button></div></td></tr>`).join('')}
      </tbody></table>` : '<div class="list-empty">Aucun modèle installé.</div>'}
    </div>
    <div class="card">
      <div class="card-head"><h2>Télécharger un modèle</h2></div>
      <div class="row" style="margin-bottom:14px"><input id="pull-name" placeholder="Nom Ollama (ex. qwen2.5:7b, llama3.2:3b, mistral…)" style="max-width:420px"><button class="btn primary" id="pull-btn">${icon('download')}Télécharger</button>
        <a class="small" href="https://ollama.com/library" target="_blank" rel="noopener">Bibliothèque Ollama ↗</a></div>
      <div id="pull-progress" class="hidden" style="margin-bottom:14px"><div class="row small"><span id="pull-label"></span><span class="spacer"></span><span id="pull-pct" class="mono"></span></div><div class="progress"><div id="pull-bar"></div></div></div>
      ${hwLine}
      ${cpuFirst ? cpuGroup + gpuGroup : gpuGroup + cpuGroup}
    </div>
    <div class="card">
      <div class="card-head"><h2>Vitesse</h2><span class="spacer"></span><button class="btn ghost" id="speed-warm">Préchauffer maintenant</button><button class="btn primary" id="save-speed">Enregistrer</button></div>
      <p class="muted small" style="margin-top:0">Sur une petite machine, le modèle passe l'essentiel de son temps à relire ses consignes et la liste de ses outils avant d'écrire le premier mot. Ces réglages lui évitent de recommencer à chaque question.</p>
      <div id="speed-stats" class="small mono" style="margin:10px 0 14px">Mesures…</div>
      <div class="grid g3 form">
        <div class="field"><label class="check"><input type="checkbox" id="fast_intents" ${cfg.fast_intents !== false ? 'checked' : ''}> Réponses instantanées</label><span class="help">Heure, date, calculs, météo, pause, morceau suivant, volume, minuteurs, alarmes et rappels, ouvrir une appli, itinéraire, musique : exécutés tout de suite, sans passer par l'IA.</span></div>
        <label class="field">Ville pour la météo<input id="weather_city" value="${esc(cfg.weather_city || '')}" placeholder="ex. Lyon" maxlength="80"><span class="help">Pour « quel temps fait-il ? » sans ville. Seul ce nom est envoyé au service gratuit Open-Meteo. Vide : l'IA répond.</span></label>
        <div class="field"><label class="check"><input type="checkbox" id="warmup" ${cfg.warmup !== false ? 'checked' : ''}> Préchauffer au démarrage</label><span class="help">Le modèle est chargé et ses consignes préparées dès le démarrage : la première question ne paie pas ce temps.</span></div>
        <label class="field">Mode léger (liste d'outils réduite)<select id="light_tools"><option value="auto" ${!['on', 'off'].includes(cfg.light_tools) ? 'selected' : ''}>Automatique (selon le modèle)</option><option value="on" ${cfg.light_tools === 'on' ? 'selected' : ''}>Toujours</option><option value="off" ${cfg.light_tools === 'off' ? 'selected' : ''}>Jamais</option></select><span class="help">N'envoie que les outils utiles à la demande. Automatique : pour les modèles hybrides (granite4, qwen3.5…) et Llama 3, qui ne peuvent pas réutiliser la liste complète d'une question à l'autre.</span></label>
      </div>
    </div>
    <div class="card">
      <div class="card-head"><h2>Réglages de génération</h2><button class="btn primary" id="save-gen">Enregistrer</button></div>
      <div class="grid g3 form">
        <label class="field"><span>Température <span class="mono" id="temp-v">${opt.temperature ?? 0.7}</span></span><input type="range" id="o-temperature" min="0" max="1.5" step="0.05" value="${opt.temperature ?? 0.7}"><span class="help">Bas = précis, haut = créatif.</span></label>
        <label class="field"><span>Top P <span class="mono" id="topp-v">${opt.top_p ?? 0.9}</span></span><input type="range" id="o-top_p" min="0.1" max="1" step="0.05" value="${opt.top_p ?? 0.9}"></label>
        <label class="field">Pénalité de répétition<input type="number" id="o-repeat_penalty" step="0.05" min="0.8" max="2" value="${opt.repeat_penalty ?? 1.1}"></label>
        <label class="field">Fenêtre de contexte (num_ctx)<select id="o-num_ctx">${[2048, 4096, 8192, 16384, 32768, 65536, 131072].map((v) => `<option value="${v}" ${+opt.num_ctx === v ? 'selected' : ''}>${fmt(v)} tokens</option>`).join('')}</select><span class="help">Plus grand = plus de mémoire vive.</span></label>
        <label class="field">Garder en mémoire (keep_alive)<select id="keep_alive">${['5m', '10m', '30m', '1h', '24h', '-1'].map((v) => `<option ${cfg.keep_alive === v ? 'selected' : ''} value="${v}">${v === '-1' ? 'toujours' : v}</option>`).join('')}</select></label>
        <label class="field">Mode réflexion (modèles « thinking »)<select id="think"><option value="" ${cfg.think == null ? 'selected' : ''}>Par défaut du modèle</option><option value="false" ${cfg.think === false ? 'selected' : ''}>Désactivé (plus rapide)</option><option value="low" ${cfg.think === 'low' ? 'selected' : ''}>Minimale (gpt-oss, conseillé sur CPU)</option><option value="true" ${cfg.think === true ? 'selected' : ''}>Activé</option></select></label>
        <label class="field">Mémoire de conversation (échanges)<input type="number" id="history_turns" min="0" max="50" value="${cfg.history_turns}"></label>
        <label class="check" style="align-self:end"><input type="checkbox" id="tools_enabled" ${cfg.tools_enabled ? 'checked' : ''}> Autoriser les outils (intégrations, stats…)</label>
      </div>
      <label class="field" style="margin-top:14px"><span>Personnalité (prompt système) — variables : <code>{name}</code>, <code>{language_name}</code></span>
        <textarea id="system_prompt" style="min-height:140px">${esc(cfg.system_prompt)}</textarea></label>
      <button class="btn sm ghost" id="reset-prompt" style="margin-top:6px">Rétablir la personnalité par défaut</button>
    </div>
    <div class="card">
      <div class="card-head"><h2>Créer un modèle personnalisé</h2><span class="muted small">Équivalent d’un Modelfile Ollama</span></div>
      <div class="grid g3 form">
        <label class="field">Nom du nouveau modèle<input id="c-name" placeholder="jarvis-perso"></label>
        <label class="field">Modèle de base<select id="c-base">${names.map((n) => `<option>${esc(n)}</option>`).join('')}</select></label>
        <label class="field">Température<input id="c-temp" type="number" step="0.05" value="0.6"></label>
      </div>
      <label class="field" style="margin-top:12px">Prompt système intégré<textarea id="c-system" placeholder="Tu es Jarvis..."></textarea></label>
      <div class="row" style="margin-top:12px"><button class="btn primary" id="c-create">Créer le modèle</button><span id="c-status" class="muted small"></span></div>
    </div>`;

  $('#o-temperature').oninput = (e) => ($('#temp-v').textContent = e.target.value);
  $('#o-top_p').oninput = (e) => ($('#topp-v').textContent = e.target.value);
  const select = async (name) => {
    const r = await api('/api/models/select', { json: { name } });
    toast(`Modèle actif : ${name}${r.notes && r.notes.length ? ' — ' + r.notes.join(', ') : ''}`, 'success');
    refreshStatus(); route();
  };
  $('#apply-model').onclick = (e) => guard(e.currentTarget, () => select($('#active-model').value));
  $$('[data-use]').forEach((b) => (b.onclick = () => guard(b, () => select(b.dataset.use))));
  $$('[data-del]').forEach((b) => (b.onclick = () => {
    if (!confirm(`Supprimer le modèle ${b.dataset.del} du disque ?`)) return;
    guard(b, async () => { await api('/api/models?name=' + encodeURIComponent(b.dataset.del), { method: 'DELETE' }); toast('Modèle supprimé', 'success'); route(); });
  }));
  $$('[data-info]').forEach((b) => (b.onclick = () => guard(b, async () => {
    const info = await api('/api/models/info?name=' + encodeURIComponent(b.dataset.info));
    modal(`<div class="card-head"><h2>${esc(b.dataset.info)}</h2><button class="btn ghost" data-close>✕</button></div>
      <p>Famille : <b>${esc(info.details?.family || '')}</b> · ${esc(info.details?.parameter_size || '')} · ${esc(info.details?.quantization_level || '')}</p>
      <p>Contexte max : <b class="mono">${info.context_length ? fmt(info.context_length) : '?'}</b> tokens</p>
      <p>Capacités : ${(info.capabilities || []).map((c) => `<span class="badge accent">${esc(c)}</span>`).join(' ') || '—'}</p>
      ${info.parameters ? `<h3 style="margin-top:14px">Paramètres</h3><pre class="mono small" style="white-space:pre-wrap">${esc(info.parameters)}</pre>` : ''}
      ${info.system ? `<h3 style="margin-top:14px">Prompt système</h3><pre class="mono small" style="white-space:pre-wrap">${esc(info.system)}</pre>` : ''}`);
  })));

  const pull = async (name, btn) => {
    if (!name) return;
    $('#pull-progress').classList.remove('hidden');
    $('#pull-label').textContent = `Téléchargement de ${name}…`;
    if (btn) btn.disabled = true;
    try {
      let failed = null;
      await sse('/api/models/pull', { name }, (ev) => {
        if (ev.error) { failed = ev.error; return; }
        if (ev.total && ev.completed != null) {
          const pct = (ev.completed / ev.total) * 100;
          $('#pull-bar').style.width = pct + '%';
          $('#pull-pct').textContent = `${pct.toFixed(0)} % · ${bytes(ev.completed)} / ${bytes(ev.total)}`;
        }
        $('#pull-label').textContent = `${name} — ${ev.status || ''}`;
      });
      if (failed) throw new Error(failed);
      toast(`${name} téléchargé`, 'success');
      route();
    } catch (e) { toast(e.message, 'error'); $('#pull-label').textContent = 'Échec : ' + e.message; }
    finally { if (btn) btn.disabled = false; }
  };
  $('#pull-btn').onclick = (e) => pull($('#pull-name').value.trim(), e.currentTarget);
  $$('[data-pull]').forEach((b) => (b.onclick = () => pull(b.dataset.pull, b)));

  const showSpeed = async () => {
    const el = $('#speed-stats');
    if (!el) return;
    try {
      const sp = await api('/api/speed');
      const st = sp.stats[sp.model];
      const loaded = (sp.loaded || []).find((m) => m.name === sp.model);
      const sec = (ms) => (ms / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' s';
      const where = loaded ? `chargé (${loaded.gpu ? 'carte graphique' : 'processeur'}, contexte ${fmt(loaded.context || 0)})` : 'non chargé en mémoire';
      el.innerHTML = `${esc(sp.model)} : ${where}` + (!st ? '<br>Pas encore de mesure : posez une question ou préchauffez.'
        : st.last.kind === 'warmup' ? `<br>Préchauffage : chargement ${sec(st.last.load_ms)} · lecture des consignes ${sec(st.last.prompt_ms)} (${fmt(st.last.prompt_tokens)} tokens prêts d'avance)`
        : `<br>Dernière réponse : chargement ${sec(st.last.load_ms)} · lecture des consignes ${sec(st.last.prompt_ms)} (${fmt(st.last.prompt_tokens)} tokens) · écriture ${st.tokens_per_s ?? '?'} tokens/s` +
          `<br>Moyenne sur ${st.answers} réponse(s) : lecture ${sec(st.avg_prompt_ms)}${st.reloads ? ` · ${st.reloads} rechargement(s) du modèle` : ''}`);
    } catch (e) { el.textContent = 'Mesures indisponibles : ' + e.message; }
  };
  showSpeed();
  $('#speed-warm').onclick = (e) => guard(e.currentTarget, async () => {
    $('#speed-stats').textContent = 'Préchauffage en cours (chargement du modèle et lecture des consignes)…';
    const r = await api('/api/speed/warmup', { method: 'POST' });
    toast(`Modèle prêt en ${(r.ms / 1000).toFixed(1)} s (${r.prompt_tokens} tokens de consignes préparés)`, 'success');
    showSpeed();
  });
  $('#save-speed').onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: { fast_intents: $('#fast_intents').checked, warmup: $('#warmup').checked, light_tools: $('#light_tools').value, weather_city: $('#weather_city').value.trim() } });
    toast('Réglages de vitesse enregistrés', 'success');
  });
  $('#reset-prompt').onclick = () => ($('#system_prompt').value = cfg.default_system_prompt);
  $('#save-gen').onclick = (e) => guard(e.currentTarget, async () => {
    const think = $('#think').value;
    await api('/api/config', { method: 'PUT', json: {
      options: { temperature: +$('#o-temperature').value, top_p: +$('#o-top_p').value, repeat_penalty: +$('#o-repeat_penalty').value, num_ctx: +$('#o-num_ctx').value },
      keep_alive: $('#keep_alive').value, think: think === '' ? null : think === 'low' ? 'low' : think === 'true',
      history_turns: +$('#history_turns').value, tools_enabled: $('#tools_enabled').checked, system_prompt: $('#system_prompt').value,
    } });
    toast('Réglages enregistrés', 'success');
  });
  $('#c-create').onclick = (e) => {
    const name = $('#c-name').value.trim();
    if (!name) return toast('Donnez un nom au modèle', 'error');
    guard(e.currentTarget, async () => {
      let failed = null;
      await sse('/api/models/create', { name, base: $('#c-base').value, system: $('#c-system').value || null, parameters: { temperature: +$('#c-temp').value } },
        (ev) => { if (ev.error) failed = ev.error; else $('#c-status').textContent = ev.status || ''; });
      if (failed) throw new Error(failed);
      toast(`Modèle ${name} créé`, 'success');
      route();
    });
  };
};

// ---------------------------------------------------------------- intégrations
// ---------------------------------------------------------------- connexion par fenêtre (OAuth)
const POPUP_FEATURES = 'width=520,height=720,menubar=no,toolbar=no,location=yes,status=no';

function popupLoading(popup, label) {
  try {
    popup.document.write(`<title>Connexion…</title><body style="margin:0;height:100vh;display:grid;place-items:center;background:#060a12;color:#8fa3c0;font:15px 'Segoe UI',sans-serif">Ouverture de la connexion ${esc(label)}…</body>`);
  } catch {}
}

// Ouvre la fenêtre de connexion. Elle est créée immédiatement (dans le clic) pour ne pas être bloquée.
async function connectOAuth(type, integrationId = null) {
  const providerLabel = type.oauth === 'google' ? 'Google' : 'Microsoft';
  let popup = window.open('about:blank', 'jarvis-oauth', POPUP_FEATURES);
  if (popup) popupLoading(popup, providerLabel);
  try {
    const providers = await api('/api/oauth/providers');
    const p = providers[type.oauth];
    if (!p.configured) {
      if (popup) popup.close();
      return oauthSetup(type, p, integrationId);
    }
    const { url } = await api('/api/oauth/start', { json: { type: type.type, integration_id: integrationId } });
    if (!popup || popup.closed) popup = window.open(url, 'jarvis-oauth', POPUP_FEATURES);
    else popup.location.href = url;
    oauthWaiting(type, popup, providerLabel);
  } catch (e) {
    if (popup) popup.close();
    toast(e.message, 'error');
  }
}

function oauthWaiting(type, popup, label) {
  const box = modal(`<div class="card-head"><div class="row"><div class="ico" style="width:34px;height:34px;display:grid;place-items:center;background:var(--surface-3);border-radius:8px;color:var(--accent)">${icon(type.icon)}</div><h2>Connexion ${esc(label)}</h2></div><button class="btn ghost" data-close>✕</button></div>
    ${popup ? `<p>Une fenêtre s’est ouverte : <b>connectez-vous</b> à votre compte ${esc(label)} et <b>acceptez les autorisations</b> demandées par Jarvis.</p>
      <p class="muted small">Jarvis ne voit jamais votre mot de passe : ${esc(label)} lui remet un jeton d’accès, révocable à tout moment depuis votre compte.</p>`
      : `<p style="color:#fcd34d">Votre navigateur a bloqué la fenêtre. Autorisez les fenêtres pop-up pour ce site puis réessayez.</p>`}
    <div class="row" style="margin:14px 0"><span class="dot on"></span><span class="muted small" id="oauth-state">En attente de votre connexion…</span>
      <span class="spacer"></span>${popup ? '<button class="btn sm" id="oauth-focus">Afficher la fenêtre</button>' : ''}</div>
    <details style="margin-top:8px"><summary class="small muted" style="cursor:pointer">La fenêtre affiche « Ce site est inaccessible » après la connexion ?</summary>
      <p class="small muted" style="margin-top:8px">C’est normal si vous utilisez le panel depuis un autre appareil que le serveur : copiez l’adresse complète de cette page (barre d’adresse) et collez-la ici.</p>
      <form class="row" id="oauth-paste"><input id="oauth-url" placeholder="http://localhost:8765/oauth/callback?state=…&code=…" style="flex:1"><button class="btn primary">Valider</button></form>
    </details>`);
  let done = false;
  const finish = (ok, message) => {
    if (done) return;
    done = true;
    window.removeEventListener('message', onMessage);
    clearInterval(timer);
    closeModal();
    toast(message, ok ? 'success' : 'error');
    if (location.hash === '#integrations') route();
  };
  const onMessage = (e) => {
    if (e.origin !== location.origin || !e.data || e.data.type !== 'jarvis-oauth') return;
    finish(e.data.ok, e.data.ok ? `Compte connecté : ${e.data.account || label}` : e.data.message);
  };
  window.addEventListener('message', onMessage);
  const timer = setInterval(() => {
    if (popup && popup.closed && !done) {
      clearInterval(timer);
      const el = $('#oauth-state', box);
      if (el) el.textContent = 'Fenêtre fermée. Si la connexion a abouti, le compte apparaît dans la liste.';
      setTimeout(() => { if (!done && location.hash === '#integrations') route(); }, 800);
    }
  }, 600);
  const focus = $('#oauth-focus', box);
  if (focus) focus.onclick = () => popup && !popup.closed && popup.focus();
  $('#oauth-paste', box).onsubmit = (e) => {
    e.preventDefault();
    guard($('button', e.target), async () => {
      const r = await api('/api/oauth/paste', { json: { url: $('#oauth-url', box).value } });
      if (popup && !popup.closed) popup.close();
      finish(true, `Compte connecté : ${r.account || label}`);
    });
  };
}

// Configuration unique de l'application OAuth (ID client + secret), avec la procédure pas à pas.
function oauthSetup(type, p, integrationId) {
  const redirect = p.redirect_uri;
  const u = new URL(redirect);
  const insecure = u.protocol === 'http:' && !['localhost', '127.0.0.1'].includes(u.hostname);
  const box = modal(`<div class="card-head"><div class="row"><div class="ico" style="width:34px;height:34px;display:grid;place-items:center;background:var(--surface-3);border-radius:8px;color:var(--accent)">${icon(type.icon)}</div><h2>Activer la connexion ${esc(p.label)}</h2></div><button class="btn ghost" data-close>✕</button></div>
    <p class="muted">À faire <b>une seule fois</b> : déclarez Jarvis auprès de ${esc(p.label)} (gratuit, environ 5 minutes). Ensuite, il suffira de cliquer sur « Se connecter ».</p>
    <ol style="padding-left:20px;margin:12px 0">${p.steps.map((s) => `<li style="margin:5px 0">${esc(s)}</li>`).join('')}</ol>
    <a class="btn sm" href="${esc(p.console)}" target="_blank" rel="noopener">Ouvrir la console ${esc(p.label)} ↗</a>
    <label class="field" style="margin-top:16px">Adresse de redirection à autoriser
      <div class="row"><code class="secret-box" style="flex:1;padding:8px 10px">${esc(redirect)}</code><button type="button" class="btn sm" id="copy-redirect">Copier</button></div></label>
    ${insecure ? `<p class="small" style="color:#fcd34d;margin-top:8px">${esc(p.label)} n’accepte que des adresses HTTPS ou « localhost ». Ouvrez le panel via <code>http://localhost:${esc(u.port || '80')}</code> sur le serveur, ou renseignez une adresse publique HTTPS dans Paramètres.</p>` : ''}
    ${p.note ? `<div class="doc" style="margin-top:12px">${esc(p.note)}</div>` : ''}
    <form class="form" id="oauth-app" style="margin-top:16px">
      <label class="field">ID client<input id="oa-id" value="${esc(p.client_id)}" required autocomplete="off"></label>
      <label class="field">Code secret du client<input id="oa-secret" type="password" ${p.client_id ? 'placeholder="(inchangé)"' : 'required'} autocomplete="off"></label>
      <div class="row"><span class="spacer"></span><button type="button" class="btn ghost" data-close>Annuler</button><button class="btn primary">Enregistrer et se connecter</button></div>
    </form>`);
  $('#copy-redirect', box).onclick = () => { navigator.clipboard?.writeText(redirect); toast('Adresse copiée'); };
  $('#oauth-app', box).onsubmit = (e) => {
    e.preventDefault();
    const btn = $('button.primary', e.target);
    const popup = window.open('about:blank', 'jarvis-oauth', POPUP_FEATURES);   // ouverte dans le geste de clic
    if (popup) popupLoading(popup, p.label);
    guard(btn, async () => {
      try {
        await api('/api/oauth/providers/' + type.oauth, { method: 'PUT', json: { client_id: $('#oa-id', box).value, client_secret: $('#oa-secret', box).value || null } });
        const { url } = await api('/api/oauth/start', { json: { type: type.type, integration_id: integrationId } });
        let win = popup;
        if (win && !win.closed) win.location.href = url;
        else win = window.open(url, 'jarvis-oauth', POPUP_FEATURES);
        oauthWaiting(type, win, p.label);
      } catch (err) {
        if (popup) popup.close();
        throw err;
      }
    });
  };
}

VIEWS.integrations = async (root) => {
  const data = await api('/api/integrations');
  const types = Object.fromEntries(data.types.map((t) => [t.type, t]));
  const statusBadge = (s) => {
    const cls = /erreur/.test(s) ? 'bad' : /actif|connect|écoute/.test(s) ? 'good' : /connexion/.test(s) ? 'warn' : '';
    return `<span class="badge ${cls}">${esc(s)}</span>`;
  };
  root.innerHTML = head('Intégrations', 'Liez Jarvis à vos boîtes mail, Discord, WhatsApp, Instagram, Telegram, Slack, domotique…') + `
    <div class="card"><div class="card-head"><h2>Comptes connectés</h2><span class="muted small">${data.instances.length} compte(s)</span></div>
      ${data.instances.length ? data.instances.map((i) => `<div class="inst">
        <div class="ico">${icon(types[i.type]?.icon)}</div>
        <div style="flex:1;min-width:0"><b>${esc(i.name)}</b> <span class="muted small">· ${esc(types[i.type]?.label || i.type)}</span>${i.oauth && i.account && i.account !== i.name ? ` <span class="small mono">${esc(i.account)}</span>` : ''}
          <div class="row small" style="margin-top:3px">${i.enabled ? statusBadge(i.status) : '<span class="badge">désactivé</span>'}
          ${Object.entries(i.links || {}).map(([label, url]) => `<a class="btn sm primary" href="${esc(url)}" target="_blank" rel="noopener">${esc(label)} ↗</a>`).join('')}
          ${i.webhook_path ? `<span class="muted">Webhook :</span> <code class="small" title="Cliquer pour copier" data-copy="${esc(location.origin + i.webhook_path)}" style="cursor:pointer">${esc(location.origin + i.webhook_path)}</code>` : ''}</div></div>
        <label class="check small"><input type="checkbox" data-toggle="${i.id}" ${i.enabled ? 'checked' : ''}> actif</label>
        ${i.oauth ? `<button class="btn sm" data-reconnect="${i.id}" data-type="${i.type}">Reconnecter</button>` : ''}
        <button class="btn sm" data-test="${i.id}">Tester</button>
        <button class="btn sm ghost" data-edit="${i.id}">Modifier</button>
        <button class="btn sm danger" data-remove="${i.id}">Supprimer</button></div>`).join('') : '<div class="list-empty">Aucun compte connecté pour l’instant. Ajoutez-en un ci-dessous.</div>'}
    </div>
    <h3 style="margin:26px 0 12px">Ajouter une intégration</h3>
    <div class="grid g3">${data.types.map((t) => `<div class="card type-card" data-add="${t.type}"><div class="row"><div class="ico">${icon(t.icon)}</div><b>${esc(t.label)}</b></div><p>${esc(t.description)}</p>
      <div class="row small">${t.tools.length ? `<span class="badge accent">${t.tools.length} outil(s)</span>` : ''}${t.can_notify ? '<span class="badge">rapports</span>' : ''}${t.has_listener || t.has_webhook ? '<span class="badge">réponses auto</span>' : ''}${t.oauth ? `<span class="badge good">Se connecter avec ${t.oauth === 'google' ? 'Google' : 'Microsoft'}</span>` : ''}</div></div>`).join('')}</div>`;

  const form = (type, inst) => {
    const t = types[type];
    const cfg = inst ? inst.config : {};
    const val = (f) => (cfg[f.key] ?? f.default ?? '');
    const box = modal(`<div class="card-head"><div class="row"><div class="ico" style="width:34px;height:34px;display:grid;place-items:center;background:var(--surface-3);border-radius:8px;color:var(--accent)">${icon(t.icon)}</div><h2>${inst ? 'Modifier' : 'Connecter'} : ${esc(t.label)}</h2></div><button class="btn ghost" data-close>✕</button></div>
      ${t.doc ? `<div class="doc" style="margin-bottom:16px">${esc(t.doc)}</div>` : ''}
      <form class="form" id="int-form">
        <label class="field">Nom du compte<input name="__name" value="${esc(inst ? inst.name : t.label)}" required></label>
        ${t.fields.map((f) => {
          const help = f.help ? `<span class="help">${esc(f.help)}</span>` : '';
          const req = f.required ? ' *' : '';
          if (f.type === 'bool') return `<label class="check"><input type="checkbox" name="${f.key}" ${val(f) ? 'checked' : ''}> ${esc(f.label)}</label>${help}`;
          if (f.type === 'select') return `<label class="field">${esc(f.label)}${req}<select name="${f.key}">${f.options.map((o) => `<option ${o === val(f) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>${help}</label>`;
          if (f.type === 'textarea') return `<label class="field">${esc(f.label)}${req}<textarea name="${f.key}">${esc(val(f))}</textarea>${help}</label>`;
          return `<label class="field">${esc(f.label)}${req}<input name="${f.key}" type="${f.type === 'password' ? 'password' : f.type === 'number' ? 'number' : 'text'}" value="${esc(val(f))}" ${f.required && !(inst && f.secret) ? 'required' : ''} autocomplete="off">${help}</label>`;
        }).join('')}
        ${t.tools.length ? `<div class="small muted">Outils donnés à Jarvis : ${t.tools.map((x) => `<code>${esc(x.name)}</code>`).join(' ')}</div>` : ''}
        <div class="row"><span class="spacer"></span><button type="button" class="btn ghost" data-close>Annuler</button><button class="btn primary" type="submit">${inst ? 'Enregistrer' : 'Connecter'}</button></div>
      </form>`);
    $('#int-form', box).onsubmit = (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const config = {};
      t.fields.forEach((f) => { config[f.key] = f.type === 'bool' ? fd.has(f.key) : fd.get(f.key); });
      guard($('button[type=submit]', box), async () => {
        if (inst) await api('/api/integrations/' + inst.id, { method: 'PUT', json: { name: fd.get('__name'), config } });
        else await api('/api/integrations', { json: { type, name: fd.get('__name'), config } });
        closeModal();
        toast('Intégration enregistrée', 'success');
        route();
      });
    };
  };

  $$('[data-add]').forEach((c) => (c.onclick = () => (types[c.dataset.add].oauth ? connectOAuth(types[c.dataset.add]) : form(c.dataset.add))));
  $$('[data-reconnect]').forEach((b) => (b.onclick = () => connectOAuth(types[b.dataset.type], b.dataset.reconnect)));
  $$('[data-edit]').forEach((b) => (b.onclick = () => { const i = data.instances.find((x) => x.id === b.dataset.edit); form(i.type, i); }));
  $$('[data-remove]').forEach((b) => (b.onclick = () => {
    if (!confirm('Supprimer cette intégration ? Ses identifiants seront effacés.')) return;
    guard(b, async () => { await api('/api/integrations/' + b.dataset.remove, { method: 'DELETE' }); route(); });
  }));
  $$('[data-toggle]').forEach((c) => (c.onchange = () => guard(null, async () => { await api('/api/integrations/' + c.dataset.toggle, { method: 'PUT', json: { enabled: c.checked } }); route(); })));
  $$('[data-test]').forEach((b) => (b.onclick = () => guard(b, async () => {
    const r = await api(`/api/integrations/${b.dataset.test}/test`, { method: 'POST' });
    toast(r.message, r.ok ? 'success' : 'error');
  })));
  $$('[data-copy]').forEach((c) => (c.onclick = () => { navigator.clipboard?.writeText(c.dataset.copy); toast('URL copiée'); }));
};

// ---------------------------------------------------------------- rapports
function markdown(md) {
  const lines = esc(md).split('\n');
  let out = '', inList = false, table = [];
  const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>');
  const flushTable = () => {
    if (!table.length) return;
    const rows = table.filter((r) => !/^\|[-:| ]+\|$/.test(r)).map((r) => r.slice(1, -1).split('|').map((c) => c.trim()));
    out += `<table><thead><tr>${rows[0].map((c, i) => `<th class="${i ? 'num' : ''}">${inline(c)}</th>`).join('')}</tr></thead><tbody>${rows.slice(1).map((r) => `<tr>${r.map((c, i) => `<td class="${i ? 'num' : ''}">${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    table = [];
  };
  for (const raw of lines) {
    const l = raw.trimEnd();
    if (l.startsWith('|')) { table.push(l); continue; } else flushTable();
    if (/^[-*] /.test(l.trim())) { if (!inList) { out += '<ul>'; inList = true; } out += `<li>${inline(l.trim().slice(2))}</li>`; continue; }
    if (inList) { out += '</ul>'; inList = false; }
    if (l.startsWith('## ')) out += `<h2>${inline(l.slice(3))}</h2>`;
    else if (l.startsWith('# ')) out += `<h1>${inline(l.slice(2))}</h1>`;
    else if (/^###+ /.test(l)) out += `<h3>${inline(l.replace(/^#+ /, ''))}</h3>`;
    else if (l.trim()) out += `<p>${inline(l)}</p>`;
  }
  flushTable();
  if (inList) out += '</ul>';
  return out;
}

VIEWS.reports = async (root) => {
  const [list, cfg] = await Promise.all([api('/api/reports'), api('/api/config')]);
  const rc = cfg.reports;
  const time = `${String(rc.hour).padStart(2, '0')}:${String(rc.minute).padStart(2, '0')}`;
  root.innerHTML = head('Rapports journaliers', 'Chaque jour, Jarvis compile les tokens consommés, l’activité et un résumé de vos échanges.') + `
    <div class="card"><div class="card-head"><h2>Planification</h2><button class="btn primary" id="save-rep">Enregistrer</button></div>
      <div class="grid g3 form">
        <label class="check"><input type="checkbox" id="r-enabled" ${rc.enabled ? 'checked' : ''}> Générer automatiquement chaque jour</label>
        <label class="field">Heure de génération<input type="time" id="r-time" value="${time}"></label>
        <label class="check"><input type="checkbox" id="r-llm" ${rc.llm_summary ? 'checked' : ''}> Ajouter un résumé rédigé par l’IA</label>
      </div>
      <div style="margin-top:14px"><div class="muted small" style="margin-bottom:6px">Envoyer le rapport vers :</div>
        <div class="row">${cfg.notifiers.length ? cfg.notifiers.map((n) => `<label class="check badge" style="padding:5px 10px"><input type="checkbox" class="r-send" value="${n.id}" ${rc.send_to.includes(n.id) ? 'checked' : ''}> ${esc(n.name)}</label>`).join('') : '<span class="muted small">Aucune intégration capable d’envoyer des rapports. <a href="#integrations">Ajoutez un e-mail, Discord, Telegram…</a></span>'}</div></div>
    </div>
    <div class="grid" style="grid-template-columns:260px 1fr;margin-top:16px">
      <div class="card"><div class="card-head"><h2>Historique</h2></div>
        <div class="form" style="margin-bottom:12px"><input type="date" id="g-day" value="${today()}"><label class="check small"><input type="checkbox" id="g-send"> envoyer après génération</label><button class="btn primary" id="g-btn">${icon('refresh')}Générer</button></div>
        <div class="report-list" id="r-list">${list.length ? list.map((r) => `<a href="#" data-day="${r.day}"><span>${new Date(r.day + 'T12:00').toLocaleDateString('fr-FR', { weekday: 'short', day: '2-digit', month: 'short' })}</span><span class="mono muted small">${fmtShort(r.stats.total_tokens)}</span></a>`).join('') : '<div class="list-empty">Aucun rapport</div>'}</div></div>
      <div class="card" id="r-view"><div class="list-empty">Sélectionnez ou générez un rapport.</div></div>
    </div>`;

  const show = async (day) => {
    $$('#r-list a').forEach((a) => a.classList.toggle('active', a.dataset.day === day));
    const r = await api('/api/reports/' + day);
    $('#r-view').innerHTML = `<div class="row" style="justify-content:flex-end;margin-bottom:6px"><span class="muted small">généré le ${esc(r.created_at.replace('T', ' à '))}</span><a class="btn sm" href="/api/reports/${day}/download">${icon('download')}Markdown</a></div><div class="md">${markdown(r.content)}</div>`;
  };
  $$('#r-list a').forEach((a) => (a.onclick = (e) => { e.preventDefault(); show(a.dataset.day); }));
  if (list.length) show(list[0].day);
  $('#g-btn').onclick = (e) => guard(e.currentTarget, async () => {
    const r = await api('/api/reports/generate', { json: { day: $('#g-day').value, send: $('#g-send').checked } });
    if (r.send_errors?.length) toast('Envoi : ' + r.send_errors.join(' ; '), 'error'); else toast('Rapport généré', 'success');
    await VIEWS.reports(root);
    show(r.day);
  });
  $('#save-rep').onclick = (e) => guard(e.currentTarget, async () => {
    const [h, m] = $('#r-time').value.split(':').map(Number);
    await api('/api/config', { method: 'PUT', json: { reports: { enabled: $('#r-enabled').checked, hour: h, minute: m, llm_summary: $('#r-llm').checked, send_to: $$('.r-send').filter((c) => c.checked).map((c) => c.value) } } });
    toast('Planification enregistrée', 'success');
  });
};

// ---------------------------------------------------------------- rapport des e-mails
const safeUrl = (u) => (/^https:\/\//i.test(u || '') ? u : '');
const mailTime = (ts) => new Date(ts * 1000).toLocaleString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
const hhmm = (iso) => (iso ? new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }) : '');
const periodLabel = (d) => {
  const s = new Date(d.start), e = new Date(d.end);
  const f = (x) => x.toLocaleDateString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit' });
  return `${f(s)} ${hhmm(d.start)} → ${f(e)} ${hhmm(d.end)}`;
};

function mailDashCard(md) {
  if (!md || !md.active_sources.length) return '';
  const d = md.last || md.current;
  if (!d) return `<div class="card" style="margin-bottom:16px"><div class="card-head"><h2>${icon('mail', 'ico-inline')}Rapport des e-mails</h2><a href="#mail">Ouvrir →</a></div><p class="muted">Première relève en cours… ${esc(md.state.detail || '')}</p></div>`;
  const c = md.current ? md.current.stats : null;
  return `<div class="card" style="margin-bottom:16px">
    <div class="card-head"><h2>${icon('mail', 'ico-inline')}${md.last ? 'Rapport des e-mails de cette nuit' : 'Vos e-mails depuis 2 h'}</h2><a href="#mail">Voir le rapport complet →</a></div>
    <div class="row small" style="margin-bottom:8px">
      <span class="badge accent">${d.stats.important} important(s)</span><span class="badge">${d.stats.replies} réponse(s) proposée(s)</span>
      <span class="badge">${d.stats.indesirable} indésirable(s)</span>${d.stats.suspect ? `<span class="badge bad">${d.stats.suspect} arnaque(s) suspectée(s)</span>` : ''}
      <span class="muted">${esc(periodLabel(d))}</span></div>
    <p class="summary-text">${esc(d.summary)}</p>
    ${md.last && c ? `<p class="small muted" style="margin:10px 0 0">Depuis 2 h : <b>${c.total}</b> nouvel(s) e-mail(s), dont <b>${c.important}</b> important(s) — <a href="#mail" data-tab="current">voir</a></p>` : ''}
  </div>`;
}

VIEWS.mail = async (root) => {
  let data = await api('/api/maildigest');
  let tab = sessionStorage.getItem('jarvis_mail_tab') || (data.last ? 'last' : 'current');
  let archive = null, timer = 0, alive = true, shownStamp = '';

  const current = () => (tab === 'last' ? data.last : tab === 'current' ? data.current : archive);
  const statusLine = () => {
    const st = data.state, cfg = data.config;
    const next = st.next_send ? new Date(st.next_send).toLocaleString('fr-FR', { weekday: 'long', hour: '2-digit', minute: '2-digit' }) : '';
    return `${st.running ? `<span class="badge accent">${esc(st.detail || 'relève en cours…')}</span>` : ''}
      ${st.last_poll ? `Dernière relève à ${hhmm(st.last_poll)} · ` : ''}relève toutes les ${cfg.poll_minutes} min · ${cfg.send ? `prochain envoi ${esc(next)}` : 'envoi désactivé'}
      ${st.last_error ? `<span class="badge bad" title="${esc(st.last_error)}">erreur : ${esc(st.last_error.slice(0, 90))}</span>` : ''}`;
  };

  const item = (i) => `<div class="mail-item">
      <div class="mail-top"><b>${esc(i.sender_name)}</b><span class="muted small">${esc(mailTime(i.ts))}</span>
        ${i.suspect ? '<span class="badge bad">⚠ arnaque suspectée</span>' : ''}${data.sources.length > 1 ? `<span class="badge">${esc(i.account)}</span>` : ''}
        <span class="spacer"></span>${safeUrl(i.link) ? `<a class="btn sm ghost" href="${esc(safeUrl(i.link))}" target="_blank" rel="noopener">Ouvrir ↗</a>` : ''}</div>
      <div class="mail-subj">${esc(i.subject || '(sans sujet)')}</div>
      <p>${esc(i.summary)}</p>
      <div class="small muted">Pourquoi : ${esc(i.reason)}</div>
      ${i.reply ? `<div class="reply"><div class="small" style="color:var(--accent);margin-bottom:6px">Réponse proposée — modifiable</div>
        <textarea data-reply="${esc(i.integ)}|${esc(i.id)}">${esc(i.reply)}</textarea>
        <div class="row" style="margin-top:8px"><button class="btn sm" data-copy-reply>Copier</button>
          ${i.can_draft ? '<button class="btn sm primary" data-draft>Créer le brouillon dans ma boîte</button>' : ''}
          <span class="small muted">Rien n’est envoyé sans vous : le brouillon attend votre relecture.</span></div></div>` : ''}
    </div>`;
  const row = (i) => `<div class="mail-row"><b title="${esc(i.sender)}">${esc(i.sender_name)}</b>
      <span>${esc(i.subject || '(sans sujet)')}${i.summary && i.summary !== i.subject ? `<span class="muted"> — ${esc(i.summary)}</span>` : ''}
        ${i.suspect ? ' <span class="badge bad">⚠ arnaque suspectée</span>' : ''}${i.reply ? ' <span class="badge accent">réponse proposée</span>' : ''}</span>
      <span class="muted small" style="white-space:nowrap">${esc(mailTime(i.ts))}${safeUrl(i.link) ? ` · <a href="${esc(safeUrl(i.link))}" target="_blank" rel="noopener">ouvrir</a>` : ''}</span></div>`;

  const body = () => {
    const d = current();
    if (!data.sources.length) return `<div class="card"><h2>Aucune boîte mail connectée</h2><p class="muted">Connectez votre compte Google ou Microsoft (ou une boîte IMAP) pour que Jarvis trie votre courrier.</p><a class="btn primary" href="#integrations">${icon('plug')}Connecter une boîte mail</a></div>`;
    if (!d) return `<div class="card"><div class="list-empty">${tab === 'last' ? 'Le premier rapport de nuit sera prêt à la prochaine heure d’envoi.' : 'Première relève en cours… le rapport apparaîtra ici dans quelques minutes.'}</div></div>`;
    const imp = d.items.filter((i) => i.category === 'important');
    const norm = d.items.filter((i) => i.category === 'normal');
    const junk = d.items.filter((i) => i.category === 'indesirable');
    // Les e-mails « à lire » avec une réponse proposée sont montrés en entier, comme les importants
    const normFull = norm.filter((i) => i.reply), normRows = norm.filter((i) => !i.reply);
    return `
      <div class="grid g4">
        <div class="card stat"><div class="label">E-mails reçus</div><div class="value">${d.stats.total}</div><div class="sub">${esc(periodLabel(d))}</div></div>
        <div class="card stat"><div class="label">Importants</div><div class="value">${d.stats.important}</div><div class="sub">à traiter en priorité</div></div>
        <div class="card stat"><div class="label">Réponses proposées</div><div class="value">${d.stats.replies}</div><div class="sub">brouillons prêts à relire</div></div>
        <div class="card stat"><div class="label">Indésirables</div><div class="value">${d.stats.indesirable}</div><div class="sub">${d.stats.suspect ? `<span style="color:#fca5a5">dont ${d.stats.suspect} arnaque(s) suspectée(s)</span>` : 'pub, newsletters, spam'}</div></div>
      </div>
      <div class="card" style="margin-top:16px"><div class="card-head"><h2>Résumé</h2><span class="muted small">${d.final ? `rapport figé à ${hhmm(d.end)}${d.sent_at ? ` · envoyé à ${hhmm(d.sent_at)}` : ''}` : `réécrit à chaque nouvel e-mail · mis à jour à ${hhmm(d.updated_at)}`}</span></div>
        <p class="summary-text">${esc(d.summary)}</p></div>
      <div class="card" style="margin-top:16px"><div class="card-head"><h2>Importants (${imp.length})</h2></div>
        ${imp.length ? imp.map(item).join('') : '<div class="list-empty">Aucun e-mail important sur cette période.</div>'}</div>
      ${norm.length ? `<div class="card" style="margin-top:16px"><div class="card-head"><h2>À lire (${norm.length})</h2><span class="muted small">informations sans action urgente</span></div>
        ${normFull.map(item).join('')}${normRows.map(row).join('')}</div>` : ''}
      ${junk.length ? `<div class="card" style="margin-top:16px"><div class="card-head"><h2>Indésirables (${junk.length})</h2><span class="muted small">publicités, newsletters, spam${d.stats.suspect ? ' et arnaques' : ''}</span></div>
        ${junk.slice().sort((a, b) => b.suspect - a.suspect).map(row).join('')}</div>` : ''}`;
  };

  const settings = () => {
    const cfg = data.config;
    const time = `${String(cfg.hour).padStart(2, '0')}:${String(cfg.minute).padStart(2, '0')}`;
    const accounts = cfg.accounts || [];
    return `<details class="card" style="margin-top:16px" id="md-settings"><summary><b>Réglages du rapport</b> <span class="muted small">heure d’envoi, boîtes surveillées, destinataires</span></summary>
      <div class="grid g3 form" style="margin-top:14px">
        <label class="check"><input type="checkbox" id="md-enabled" ${cfg.enabled ? 'checked' : ''}> Trier mes e-mails en continu</label>
        <label class="field">Heure du rapport et de l’envoi<input type="time" id="md-time" value="${time}"></label>
        <label class="field">Relever les boîtes toutes les (minutes)<input type="number" id="md-poll" min="1" max="60" value="${cfg.poll_minutes}"></label>
      </div>
      <div style="margin-top:12px"><div class="muted small" style="margin-bottom:6px">Boîtes surveillées :</div>
        <div class="row">${data.sources.map((s) => `<label class="check badge" style="padding:5px 10px"><input type="checkbox" class="md-acc" value="${esc(s.id)}" ${!accounts.length || accounts.includes(s.id) ? 'checked' : ''}> ${esc(s.name)}${s.connected ? '' : ' (non connecté)'}</label>`).join('') || '<span class="muted small">aucune</span>'}</div></div>
      <div style="margin-top:12px"><label class="check"><input type="checkbox" id="md-send" ${cfg.send ? 'checked' : ''}> M’envoyer le rapport chaque jour à cette heure</label>
        <div class="row" style="margin-top:6px">${data.notifiers.map((n) => `<label class="check badge" style="padding:5px 10px"><input type="checkbox" class="md-to" value="${esc(n.id)}" ${data.targets.includes(n.id) ? 'checked' : ''}> ${esc(n.name)}</label>`).join('')}</div></div>
      <div class="row" style="margin-top:14px"><span class="spacer"></span><button class="btn primary" id="md-save">Enregistrer</button></div>
    </details>`;
  };

  const tabs = () => {
    const c = data.current, l = data.last;
    const finals = data.history.filter((h) => h.final && (!l || h.period !== l.period));
    return `<div class="row" style="margin-bottom:16px">
      <div class="seg" role="tablist">
        <button data-tab="last" class="${tab === 'last' ? 'active' : ''}" ${l ? '' : 'disabled'}>Rapport de la nuit${l ? ` · ${new Date(l.end).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' })}` : ''}</button>
        <button data-tab="current" class="${tab === 'current' ? 'active' : ''}">Depuis ${c ? hhmm(c.start) : '2 h'} · en direct${c ? ` (${c.stats.total})` : ''}</button>
        ${finals.length ? `<select id="md-archive" style="width:auto;border:0;background:transparent"><option value="">Archives…</option>${finals.map((h) => `<option value="${h.period}" ${tab === 'archive' && archive && archive.period === h.period ? 'selected' : ''}>${new Date(h.start).toLocaleDateString('fr-FR', { weekday: 'short', day: '2-digit', month: '2-digit' })} · ${h.stats.total} e-mails</option>`).join('')}</select>` : ''}
      </div>
      <span class="spacer"></span><span class="small muted" id="md-status">${statusLine()}</span></div>`;
  };

  const render = () => {
    const d = current();
    shownStamp = d ? d.updated_at + d.items.length : '';
    root.innerHTML = head('Rapport des e-mails', 'Jarvis trie votre courrier en continu : importants, indésirables et réponses proposées. Le résumé est réécrit à chaque nouvel e-mail et vous est envoyé chaque nuit.',
      `<button class="btn" id="md-refresh">${icon('refresh')}Relever maintenant</button>${d ? `<button class="btn" id="md-send-now">${icon('send')}M’envoyer ce rapport</button>` : ''}`) + tabs() + body() + settings();
    bind();
  };

  const bind = () => {
    $$('[data-tab]', root).forEach((b) => (b.onclick = () => { tab = b.dataset.tab; sessionStorage.setItem('jarvis_mail_tab', tab); render(); }));
    const ar = $('#md-archive', root);
    if (ar) ar.onchange = () => ar.value && guard(null, async () => { archive = await api('/api/maildigest/' + ar.value); tab = 'archive'; render(); });
    $('#md-refresh', root).onclick = (e) => guard(e.currentTarget, async () => { await api('/api/maildigest/refresh', { method: 'POST' }); toast('Relève lancée'); setTimeout(poll, 1500); });
    const sn = $('#md-send-now', root);
    if (sn) sn.onclick = (e) => guard(e.currentTarget, async () => {
      const r = await api(`/api/maildigest/${current().period}/send`, { method: 'POST' });
      if (r.ok) toast('Rapport envoyé', 'success'); else toast(r.errors.join(' ; '), 'error');
    });
    $$('[data-copy-reply]', root).forEach((b) => (b.onclick = () => { navigator.clipboard?.writeText($('textarea', b.closest('.reply')).value); toast('Réponse copiée'); }));
    $$('[data-draft]', root).forEach((b) => (b.onclick = () => guard(b, async () => {
      const ta = $('textarea', b.closest('.reply'));
      const [integ, id] = ta.dataset.reply.split('|');
      const r = await api('/api/maildigest/draft', { json: { integ, id, text: ta.value } });
      toast('Brouillon créé dans votre boîte mail', 'success');
      if (safeUrl(r.link)) window.open(safeUrl(r.link), '_blank', 'noopener');
    })));
    $$('textarea[data-reply]', root).forEach((t) => (t.oninput = () => { t.dataset.dirty = '1'; }));
    $('#md-save', root).onclick = (e) => guard(e.currentTarget, async () => {
      const [h, m] = $('#md-time', root).value.split(':').map(Number);
      const acc = $$('.md-acc', root);
      await api('/api/config', { method: 'PUT', json: { mail_digest: {
        enabled: $('#md-enabled', root).checked, hour: h, minute: m,
        poll_minutes: Math.max(1, Math.min(60, +$('#md-poll', root).value || 2)), send: $('#md-send', root).checked,
        accounts: acc.every((c) => c.checked) ? [] : acc.filter((c) => c.checked).map((c) => c.value),
        send_to: $$('.md-to', root).filter((c) => c.checked).map((c) => c.value) } } });
      toast('Réglages enregistrés', 'success');
      data = await api('/api/maildigest'); render();
    });
  };

  // Mise à jour en direct : le statut à chaque passage, le contenu seulement s'il a changé (sans perdre une réponse en cours d'édition)
  const poll = async () => {
    clearTimeout(timer);
    if (!alive) return;
    try { data = await api("/api/maildigest"); } catch { /* réseau : on garde les données affichées */ }
    if (!alive) return;
    const st = $('#md-status', root);
    if (st) st.innerHTML = statusLine();
    const d = current();
    const stamp = d ? d.updated_at + d.items.length : '';
    const editing = $$('textarea[data-reply]', root).some((t) => t.dataset.dirty) || $('#md-settings', root)?.open;
    if (stamp !== shownStamp && tab !== 'archive' && !editing) render();
    timer = setTimeout(poll, data.state.running ? 3000 : 20000);
  };

  render();
  timer = setTimeout(poll, data.state.running ? 3000 : 20000);
  return () => { alive = false; clearTimeout(timer); };
};

// ---------------------------------------------------------------- historique
VIEWS.history = async (root) => {
  const convs = await api('/api/conversations');
  root.innerHTML = head('Historique des conversations', 'Toutes les demandes faites à Jarvis, quelle que soit la source.') + `
    <div class="card">${convs.length ? `<table><thead><tr><th>Début</th><th>Source</th><th>Premier message</th><th class="num">Messages</th><th></th></tr></thead><tbody>
      ${convs.map((c) => `<tr><td class="mono small">${esc(c.started.replace('T', ' '))}</td><td><span class="badge">${esc(SOURCE_LABELS[c.source] || c.source)}</span></td>
        <td style="max-width:480px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.first_message || '')}</td><td class="num">${c.messages}</td>
        <td style="text-align:right"><button class="btn sm" data-open="${esc(c.conversation_id)}">Ouvrir</button> <button class="btn sm danger" data-delc="${esc(c.conversation_id)}">Supprimer</button></td></tr>`).join('')}
    </tbody></table>` : '<div class="list-empty">Aucune conversation.</div>'}</div>`;
  $$('[data-open]').forEach((b) => (b.onclick = () => guard(b, async () => {
    const msgs = await api('/api/conversations/' + encodeURIComponent(b.dataset.open));
    modal(`<div class="card-head"><h2>Conversation</h2><button class="btn ghost" data-close>✕</button></div><div class="messages" style="padding:0">${msgs.map((m) => `<div class="msg ${m.role}">${esc(m.content)}<span class="meta">${esc(m.ts.replace('T', ' '))}</span></div>`).join('')}</div>
      <div class="row" style="margin-top:14px"><span class="spacer"></span><button class="btn" id="continue">Continuer dans le chat</button></div>`);
    $('#continue').onclick = () => { sessionStorage.setItem('jarvis_conv', b.dataset.open); closeModal(); location.hash = '#chat'; };
  })));
  $$('[data-delc]').forEach((b) => (b.onclick = () => { if (confirm('Supprimer cette conversation ?')) guard(b, async () => { await api('/api/conversations/' + encodeURIComponent(b.dataset.delc), { method: 'DELETE' }); route(); }); }));
};

// ---------------------------------------------------------------- mémoire
VIEWS.memory = async (root) => {
  const [mems, cfg] = await Promise.all([api('/api/memories'), api('/api/config')]);
  const autoCount = mems.filter((m) => m.auto).length;
  const autoOn = (cfg.memory_auto || {}).enabled !== false;
  root.innerHTML = head('Mémoire à long terme', 'Ce que Jarvis sait de vous. Il l’enrichit quand vous lui dites « souviens-toi que… » et, avec la mémoire automatique, retient seul après vos conversations les faits durables (proches, habitudes, préférences, projets, lieux) — jamais vos mots de passe, codes ou numéros, ni le contenu de vos e-mails. Les faits marqués « auto » ont été appris seuls.',
    `<label class="check" title="Relecture des conversations quand Jarvis est inactif depuis quelques minutes"><input type="checkbox" id="mem-auto" ${autoOn ? 'checked' : ''}> Mémoire automatique</label>${autoCount ? `<button class="btn danger" id="mem-forget-auto">${icon('trash')}Oublier les faits automatiques (${autoCount})</button>` : ''}`) + `
    <div class="card"><form class="row" id="mem-form"><input id="mem-fact" placeholder="Ex. : Je m’appelle Tony, je préfère être appelé « monsieur »." style="flex:1"><button class="btn primary">${icon('plus')}Ajouter</button></form></div>
    <div class="card">${mems.length ? `<table><tbody>${mems.slice().reverse().map((m) => `<tr><td>${esc(m.fact)}${m.auto ? ' <span class="badge accent" title="Appris seul par Jarvis">auto</span>' : ''}</td><td class="mono small muted" style="white-space:nowrap" title="${m.updated ? 'Mis à jour le ' + esc(m.updated.slice(0, 10)) : ''}">${esc((m.updated || m.created).slice(0, 10))}</td><td style="text-align:right"><button class="btn sm danger" data-delm="${m.id}">Oublier</button></td></tr>`).join('')}</tbody></table>` : '<div class="list-empty">Aucun souvenir.</div>'}</div>`;
  $('#mem-form').onsubmit = (e) => { e.preventDefault(); const f = $('#mem-fact').value.trim(); if (f) guard(null, async () => { await api('/api/memories', { json: { fact: f } }); route(); }); };
  $$('[data-delm]').forEach((b) => (b.onclick = () => guard(b, async () => { await api('/api/memories/' + b.dataset.delm, { method: 'DELETE' }); route(); })));
  $('#mem-auto').onchange = (e) => guard(null, async () => {
    await api('/api/config', { method: 'PUT', json: { memory_auto: { enabled: e.target.checked } } });
    toast(e.target.checked ? 'Mémoire automatique activée' : 'Mémoire automatique désactivée', 'success');
  });
  if ($('#mem-forget-auto')) $('#mem-forget-auto').onclick = (e) => { if (confirm('Oublier tous les faits appris seuls par Jarvis ? Les souvenirs ajoutés à la main restent.')) guard(e.currentTarget, async () => { await api('/api/memories/forget-auto', { method: 'POST', json: {} }); route(); }); };
};

// ---------------------------------------------------------------- client PC
VIEWS.clients = async (root) => {
  const [tokens, st] = await Promise.all([api('/api/tokens'), refreshStatus()]);
  root.innerHTML = head('Client PC', 'Application Windows qui écoute « Hey Jarvis », affiche la boule animée et parle avec la voix de Jarvis.') + `
    <div class="grid g2">
      <div class="card"><h2>1. Installer le client</h2>
        <p class="muted" style="margin-top:8px">Téléchargez <b>Jarvis.exe</b> et lancez-le. Aucun prérequis : tout est inclus.</p>
        ${st.client_download ? `<a class="btn primary" href="/download/client">${icon('download')}Télécharger Jarvis.exe</a>` : `<p class="small muted">Aucun exécutable n’a été déposé sur ce serveur. Compilez-le avec <code>client\\build.ps1</code> puis copiez <code>Jarvis.exe</code> dans <code>data/downloads/</code>.</p>`}
      </div>
      <div class="card"><h2>2. Le connecter à ce serveur</h2>
        <p class="muted" style="margin-top:8px">Au premier lancement, renseignez :</p>
        <p>Adresse du serveur : <code data-copy="${esc(location.origin)}" style="cursor:pointer">${esc(location.origin)}</code></p>
        <p>Jeton d’accès : créez-en un ci-dessous (un par PC).</p></div>
    </div>
    <div class="card"><div class="card-head"><h2>Jetons d’accès</h2><form class="row" id="tok-form"><input id="tok-name" placeholder="Nom du PC" style="width:200px"><button class="btn primary">${icon('plus')}Créer un jeton</button></form></div>
      ${tokens.length ? `<table><thead><tr><th>Nom</th><th>Préfixe</th><th>Créé le</th><th></th></tr></thead><tbody>${tokens.map((t) => `<tr><td><b>${esc(t.name)}</b></td><td class="mono">${esc(t.prefix)}…</td><td class="mono small">${esc(t.created.replace('T', ' '))}</td><td style="text-align:right"><button class="btn sm danger" data-revoke="${t.id}">Révoquer</button></td></tr>`).join('')}</tbody></table>` : '<div class="list-empty">Aucun jeton.</div>'}
    </div>`;
  $$('[data-copy]').forEach((c) => (c.onclick = () => { navigator.clipboard?.writeText(c.dataset.copy); toast('Copié'); }));
  $('#tok-form').onsubmit = (e) => {
    e.preventDefault();
    guard(null, async () => {
      const r = await api('/api/tokens', { json: { name: $('#tok-name').value.trim() || 'PC' } });
      modal(`<div class="card-head"><h2>Jeton créé</h2><button class="btn ghost" data-close>✕</button></div><p class="muted">Copiez-le maintenant : il ne sera plus jamais affiché.</p><div class="secret-box">${esc(r.token)}</div>
        <div class="row" style="margin-top:14px"><span class="spacer"></span><button class="btn primary" id="copy-tok">Copier</button></div>`);
      $('#copy-tok').onclick = () => { navigator.clipboard?.writeText(r.token); toast('Jeton copié', 'success'); };
      VIEWS.clients(root);
    });
  };
  $$('[data-revoke]').forEach((b) => (b.onclick = () => { if (confirm('Révoquer ce jeton ? Le PC associé sera déconnecté.')) guard(b, async () => { await api('/api/tokens/' + b.dataset.revoke, { method: 'DELETE' }); route(); }); }));
};

// ---------------------------------------------------------------- minuteurs (page + sonnerie partout dans le panel)
const JOURS_FR = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];
const fmtLeft = (s) => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m}:${String(x).padStart(2, '0')}`; };

let ring = null;
function ringBeep() {
  try {
    const ctx = ring.ctx = ring.ctx || new (window.AudioContext || window.webkitAudioContext)();
    const t = ctx.currentTime;
    for (const [f, d] of [[880, 0], [1175, 0.18], [880, 0.36]]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f; o.connect(g); g.connect(ctx.destination);
      g.gain.setValueAtTime(0.0001, t + d); g.gain.exponentialRampToValueAtTime(0.25, t + d + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + d + 0.16);
      o.start(t + d); o.stop(t + d + 0.17);
    }
  } catch {}
}
function showRing(ev) {
  hideRing();
  const el = document.createElement('div');
  el.className = 'ring-box';
  el.innerHTML = `<div class="ring-ico">${icon('timer')}</div><div class="ring-text"><b>${esc(ev.label || 'Minuteur')}</b><span>${esc(ev.say || (ev.task ? 'Jarvis exécute la consigne programmée…' : ''))}</span></div>
    <button class="btn" data-snooze>+5 min</button><button class="btn primary" data-stop>Arrêter</button>`;
  document.body.appendChild(el);
  ring = { id: ev.id, el, timer: setInterval(ringBeep, 1600) };
  ringBeep();
  $('[data-stop]', el).onclick = () => { api(`/api/timers/${ev.id}/stop`, { method: 'POST', json: {} }).catch(() => {}); hideRing(); };
  $('[data-snooze]', el).onclick = () => { api(`/api/timers/${ev.id}/snooze`, { method: 'POST', json: { minutes: 5 } }).catch(() => {}); hideRing(); };
}
function hideRing() { if (ring) { clearInterval(ring.timer); ring.el.remove(); ring.ctx && ring.ctx.close(); ring = null; } }

let timerWatch = false;
async function watchTimers() {
  if (timerWatch) return;
  timerWatch = true;
  let seq = null;
  for (;;) {
    try {
      if (seq === null) seq = (await api('/api/live?since=999999999&timeout=0')).seq;
      const d = await api(`/api/live?since=${seq}&topics=timer`);
      seq = d.seq;
      for (const ev of d.events) {
        if (ev.type === 'ring') showRing(ev);
        else if (ev.type === 'result' && ring && ring.id === ev.id) $('.ring-text span', ring.el).textContent = ev.say;
        else if (ev.type === 'result') toast(`${ev.label} : ${ev.say.slice(0, 200)}`);
        else if (ev.type === 'stopped' && ring && ring.id === ev.id) hideRing();
        else if (ev.type === 'changed') window.dispatchEvent(new Event('timers-changed'));
      }
    } catch (e) {
      if (e.message === 'Session expirée') { timerWatch = false; return; }   // relancé par boot() après reconnexion
      await new Promise((r) => setTimeout(r, 4000));
    }
  }
}

// ---------------------------------------------------------------- agent : tâches de fond, validations, journal
const TASK_STATES = { running: ['accent', 'en cours'], paused: ['', 'en pause'], stopped: ['', 'arrêtée'],
  done: ['good', 'terminée'], blocked: ['warn', 'bloquée'] };
VIEWS.agent = async (root) => {
  root.innerHTML = head('Agent', 'Jarvis travaille seul sur des objectifs longs (recherches, comparatifs, organisation, tri d’e-mails…). Il ne fait jamais lui-même une action visible par d’autres : envois, événements et domotique attendent votre validation ici.',
    `<button class="btn danger" id="ag-stop">Tout arrêter</button>`) + `
    <div class="card"><h2>Nouvelle tâche de fond</h2>
      <textarea id="ag-goal" placeholder="Ex. Compare les trois meilleurs aspirateurs robots à moins de 400 € et fais-moi un résumé avec les liens" style="min-height:70px"></textarea>
      <div class="row" style="margin-top:10px"><button class="btn primary" id="ag-new">Lancer</button><span class="muted small">Vous pouvez aussi le demander à Jarvis : « occupe-toi de… en arrière-plan ».</span></div>
    </div>
    <div class="card"><div class="card-head"><h2>Validations</h2><span id="ag-pending" class="badge"></span></div><div id="ag-appr"></div></div>
    <div class="card"><h2>Tâches</h2><div id="ag-tasks"></div></div>
    <div class="card"><h2>Journal de l’agent</h2><p class="muted small" style="margin-top:0">Chaque outil utilisé par une IA de fond (tâches, code, 3D), avec son résultat.</p><div id="ag-log"></div></div>`;
  const pre = (o) => `<pre class="mono small" style="white-space:pre-wrap;margin:6px 0 0;max-height:160px;overflow:auto">${esc(JSON.stringify(Object.fromEntries(Object.entries(o || {}).filter(([k]) => k !== "ref")), null, 1))}</pre>`;   // jeton interne du navigateur jamais affiché
  async function refresh() {
    const d = await api('/api/tasks');
    const pend = d.approvals.filter((a) => a.status === 'pending');
    $('#ag-pending', root).textContent = pend.length ? `${pend.length} en attente` : 'aucune en attente';
    $('#ag-pending', root).className = 'badge ' + (pend.length ? 'warn' : '');
    $('#ag-appr', root).innerHTML = d.approvals.length ? d.approvals.slice(0, 20).map((a) => `
      <div class="list-row" style="display:block;padding:10px 0;border-bottom:1px solid var(--border)">
        <div class="row"><b>${esc(a.label)}</b><span class="spacer"></span>${a.status === 'pending'
          ? `<button class="btn sm primary" data-ok="${a.id}">Valider</button><button class="btn sm" data-no="${a.id}">Refuser</button>`
          : `<span class="badge ${a.status === 'done' ? 'good' : ''}">${a.status === 'done' ? 'validée' : 'refusée'}</span>`}</div>
        <div class="muted small">${esc(a.asked.replace('T', ' '))} · tâche ${esc(a.goal)} · outil ${esc(a.tool)}</div>
        ${a.status === 'pending' ? pre(a.args) : a.result ? `<div class="small muted">${esc(a.result.slice(0, 300))}</div>` : ''}
      </div>`).join('') : '<div class="list-empty">Aucune action à valider.</div>';
    $('#ag-tasks', root).innerHTML = d.tasks.length ? d.tasks.map((t) => {
      const [cls, txt] = TASK_STATES[t.status] || ['', t.status || ''];
      return `<div style="padding:12px 0;border-bottom:1px solid var(--border)">
        <div class="row"><b style="flex:1">${esc(t.goal)}</b><span class="badge ${cls}">${txt}</span><span class="muted small">cycle ${t.cycle || 0}</span></div>
        ${t.result ? `<p class="small" style="margin:6px 0">${esc(t.result)}</p>` : ''}
        ${t.plan ? `<details><summary class="small">Plan de travail</summary><pre class="mono small" style="white-space:pre-wrap">${esc(t.plan)}</pre></details>` : ''}
        <div class="row" style="margin-top:8px;flex-wrap:wrap">
          ${t.status === 'running' ? `<button class="btn sm" data-act="pause" data-slug="${t.slug}">Pause</button>` : t.status !== 'done' ? `<button class="btn sm" data-act="resume" data-slug="${t.slug}">Reprendre</button>` : ''}
          ${t.status !== 'done' && t.status !== 'stopped' ? `<button class="btn sm" data-act="stop" data-slug="${t.slug}">Arrêter</button>` : ''}
          <input class="ag-note" data-slug="${t.slug}" placeholder="Remarque pour la suite…" style="max-width:300px">
          <button class="btn sm ghost" data-del="${t.slug}">${icon('trash')}</button>
        </div></div>`;
    }).join('') : '<div class="list-empty">Aucune tâche de fond.</div>';
    const lvl = (l) => `<span class="badge ${l === 'error' ? 'bad' : l === 'warning' ? 'warn' : ''}">${esc(l)}</span>`;
    $('#ag-log', root).innerHTML = d.journal.length ? `<table><tbody>${d.journal.slice(0, 80).map((e) => `<tr><td class="mono small" style="white-space:nowrap">${esc(e.ts.replace('T', ' '))}</td><td>${lvl(e.level)}</td><td class="small">${esc(e.message)}</td></tr>`).join('')}</tbody></table>` : '<div class="list-empty">Rien pour l’instant.</div>';
    $$('[data-ok],[data-no]', root).forEach((b) => (b.onclick = () => guard(b, async () => {
      const ok = !!b.dataset.ok;
      const r = await api(`/api/approvals/${ok ? b.dataset.ok : b.dataset.no}`, { json: { approve: ok } });
      toast(ok ? `Validée : ${r.result.slice(0, 120)}` : 'Action refusée', ok ? 'success' : '');
      refresh();
    })));
    $$('[data-act]', root).forEach((b) => (b.onclick = () => guard(b, async () => { await api(`/api/tasks/${b.dataset.slug}/${b.dataset.act}`, { json: {} }); refresh(); })));
    $$('[data-del]', root).forEach((b) => (b.onclick = () => {
      if (!confirm('Supprimer cette tâche et son plan ?')) return;
      guard(b, async () => { await api('/api/tasks/' + b.dataset.del, { method: 'DELETE' }); refresh(); });
    }));
    $$('.ag-note', root).forEach((i) => (i.onkeydown = (e) => {
      if (e.key !== 'Enter' || !i.value.trim()) return;
      guard(null, async () => { await api(`/api/tasks/${i.dataset.slug}/note`, { json: { note: i.value } }); toast('Remarque transmise pour le prochain cycle', 'success'); refresh(); });
    }));
  }
  $('#ag-new', root).onclick = (e) => guard(e.currentTarget, async () => {
    const goal = $('#ag-goal', root).value.trim();
    await api('/api/tasks', { json: { goal } });
    $('#ag-goal', root).value = '';
    toast('Tâche lancée : Jarvis y travaille en arrière-plan', 'success');
    refresh();
  });
  $('#ag-stop', root).onclick = (e) => {
    if (!confirm('Arrêter toutes les IA de fond (tâches, code, 3D) ?')) return;
    guard(e.currentTarget, async () => { const r = await api('/api/agents/stop-all', { method: 'POST' }); toast(`${r.stopped.length} élément(s) arrêté(s)`, 'success'); refresh(); });
  };
  await refresh();
  const timer = setInterval(() => { if (!document.activeElement || !document.activeElement.classList.contains('ag-note')) refresh().catch(() => {}); }, 5000);
  return () => clearInterval(timer);
};

VIEWS.timers = async (root) => {
  const [data, cfg] = await Promise.all([api('/api/timers'), api('/api/config')]);
  root.innerHTML = head('Minuteurs', 'Comptes à rebours, alarmes et rappels récurrents. Ils sonnent sur le logiciel PC, l’appli mobile et ici. Vous pouvez aussi les demander à Jarvis : « mets un minuteur de 10 minutes », « réveille-moi à 7 h », « tous les lundis à 9 h rappelle-moi la réunion ».') + `
    <div class="grid g2">
      <div class="card"><h2>Nouveau</h2>
        <div class="seg-tabs" id="t-kind"><button data-k="minuteur" class="on">Minuteur</button><button data-k="alarme">Alarme</button><button data-k="recurrent">Rappel récurrent</button></div>
        <div class="grid g2 form" style="margin-top:12px">
          <label class="field" data-show="minuteur">Durée<input id="t-dur" placeholder="10 min, 1h30, 45 s" value="10 min"></label>
          <label class="field" data-show="alarme recurrent">Heure<input id="t-time" placeholder="7h30" value="07:30"></label>
          <label class="field" data-show="alarme">Date<input id="t-date" type="date"></label>
          <div class="field" data-show="recurrent" style="grid-column: span 2">Jours<div class="row" style="flex-wrap:wrap;gap:10px;margin-top:6px">${JOURS_FR.map((j, i) => `<label class="check"><input type="checkbox" value="${j}" ${i < 5 ? 'checked' : ''}> ${j}</label>`).join('')}</div></div>
          <label class="field">Nom<input id="t-label" placeholder="pâtes, réveil, médicament…"></label>
          <label class="field">Message à dire (optionnel)<input id="t-say" placeholder="C’est l’heure de sortir les pâtes"></label>
          <label class="field" style="grid-column: span 2">Consigne pour Jarvis (optionnel)<input id="t-task" placeholder="ex. résume mes e-mails importants, donne la météo du jour"><span class="help">Au moment voulu, Jarvis l’exécute et lit le résultat.</span></label>
        </div>
        <div class="row" style="margin-top:12px"><span class="spacer"></span><button class="btn primary" id="t-add">${icon('plus')}Programmer</button></div>
      </div>
      <div class="card"><div class="card-head"><h2>En cours</h2></div><div id="t-list"></div>
        <h3 style="margin:18px 0 8px">Prévenir aussi par</h3>
        <div class="row" style="flex-wrap:wrap;gap:12px" id="t-notify">${(cfg.notifiers || []).map((n) => `<label class="check"><input type="checkbox" value="${esc(n.id)}" ${(data.notify || []).includes(n.id) ? 'checked' : ''}> ${esc(n.name)}</label>`).join('') || '<span class="muted small">Aucune intégration capable d’envoyer des notifications (Discord, Telegram, e-mail…).</span>'}</div>
      </div>
    </div>`;
  let kind = 'minuteur';
  const showKind = () => $$('[data-show]', root).forEach((el) => el.classList.toggle('hidden', !el.dataset.show.split(' ').includes(kind)));
  $$('#t-kind button', root).forEach((b) => (b.onclick = () => { kind = b.dataset.k; $$('#t-kind button', root).forEach((x) => x.classList.toggle('on', x === b)); showKind(); }));
  showKind();
  let items = data.timers, base = Date.now();
  const render = () => {
    const now = Date.now();
    $('#t-list', root).innerHTML = items.length ? items.map((t) => {
      const left = t.status === 'actif' ? t.remaining - (now - base) / 1000 : t.remaining;
      const what = t.kind === 'minuteur' ? `<span class="mono big-left">${t.ringing ? 'sonne !' : fmtLeft(left)}</span>${t.status === 'pause' ? ' <span class="badge warn">en pause</span>' : ''}`
        : t.kind === 'recurrent' ? `${esc(t.days_text || '')} à ${esc(t.time)} · prochain ${esc(t.due_text)}` : `le ${esc(t.due_text)}`;
      return `<div class="timer-row${t.ringing ? ' ringing' : ''}"><div style="flex:1"><b>${esc(t.label)}</b> <span class="muted small">${{ minuteur: 'minuteur', alarme: 'alarme', recurrent: 'rappel' }[t.kind]}</span><div>${what}</div>${t.task ? `<div class="small muted">Consigne : ${esc(t.task)}</div>` : t.say ? `<div class="small muted">« ${esc(t.say)} »</div>` : ''}</div>
        ${t.kind === 'minuteur' && !t.ringing ? `<button class="btn sm" data-pause="${t.id}" data-resume="${t.status === 'pause' ? 1 : ''}">${t.status === 'pause' ? 'Reprendre' : 'Pause'}</button>` : ''}
        <button class="btn sm danger" data-cancel="${t.id}">Annuler</button></div>`;
    }).join('') : '<div class="list-empty">Aucun minuteur en cours.</div>';
    $$('[data-cancel]', root).forEach((b) => (b.onclick = () => guard(b, () => api('/api/timers/' + b.dataset.cancel, { method: 'DELETE' }))));
    $$('[data-pause]', root).forEach((b) => (b.onclick = () => guard(b, () => api(`/api/timers/${b.dataset.pause}/pause`, { method: 'POST', json: { resume: !!b.dataset.resume } }))));
  };
  const reload = async () => { const d = await api('/api/timers'); items = d.timers; base = Date.now(); render(); };
  render();
  const tick = setInterval(() => { if (items.some((t) => t.status === 'actif' && t.kind === 'minuteur')) render(); }, 1000);
  window.addEventListener('timers-changed', reload);
  $('#t-add', root).onclick = (e) => guard(e.currentTarget, async () => {
    const body = { libelle: $('#t-label').value, message: $('#t-say').value, consigne: $('#t-task').value };
    if (kind === 'minuteur') body.duree = $('#t-dur').value;
    else { body.heure = $('#t-time').value; if (kind === 'alarme' && $('#t-date').value) body.date = $('#t-date').value; if (kind === 'recurrent') body.jours = $$('[data-show="recurrent"] input:checked', root).map((c) => c.value); }
    await api('/api/timers', { json: body });
    toast('Programmé', 'success'); reload();
  });
  $$('#t-notify input', root).forEach((c) => (c.onchange = () => guard(null, () => api('/api/config', { method: 'PUT', json: { timers: { notify: $$('#t-notify input:checked', root).map((x) => x.value) } } }))));
  return () => { clearInterval(tick); window.removeEventListener('timers-changed', reload); };
};

// ---------------------------------------------------------------- appli mobile (Android)
const loadQR = () => window.qrcode ? Promise.resolve() : new Promise((res, rej) => {
  const s = document.createElement('script');
  s.src = '/assets/qrcode.js'; s.onload = res; s.onerror = () => rej(new Error('QR code indisponible'));
  document.head.appendChild(s);
});
const qrSvg = (text) => { const q = window.qrcode(0, 'M'); q.addData(text); q.make(); return q.createSvgTag({ cellSize: 5, margin: 3, scalable: true }); };

VIEWS.mobile = async (root) => {
  const [info, tokens] = await Promise.all([api('/api/mobile/info'), api('/api/tokens')]);
  await loadQR().catch(() => {});
  const apk = info.apk;
  const base = info.urls[0] || location.origin;
  const apkUrl = base + '/download/jarvis.apk';
  const phones = tokens.filter((t) => t.name.startsWith('Téléphone'));
  root.innerHTML = head('Appli mobile', 'Jarvis sur votre téléphone Android : chat, voix, photos et fichiers, avec la boule animée.') + `
    ${info.local_only ? `<div class="card" style="border-color:rgba(245,158,11,.5)"><b>Le serveur n’écoute que sur cette machine (127.0.0.1).</b> <span class="muted">Un téléphone ne peut pas le joindre : relancez-le avec <code>--host 0.0.0.0</code> (réglage par défaut des installations), ou passez par une adresse publique HTTPS.</span></div>` : ''}
    <div class="grid g2">
      <div class="card"><h2>1. Installer l’application</h2>
        ${apk.available ? `<div class="row" style="align-items:flex-start;gap:18px;margin-top:10px">
            <div class="qr-box">${window.qrcode ? qrSvg(apkUrl) : ''}</div>
            <div style="flex:1"><p>Scannez ce QR code avec l’appareil photo du téléphone, ou ouvrez :</p>
              <p><code data-copy="${esc(apkUrl)}" style="cursor:pointer;word-break:break-all">${esc(apkUrl)}</code></p>
              <p class="small muted">Version ${esc(apk.version)} · ${fsize(apk.size)}. Android demande d’autoriser l’installation depuis le navigateur (« sources inconnues ») : c’est normal pour une appli hors Play Store.</p>
              <a class="btn" href="/download/jarvis.apk">${icon('download')}Télécharger l’APK</a></div></div>`
          : '<p class="muted">Aucune APK sur ce serveur. Compilez-la sur le PC de développement avec <code>mobile\\build.ps1</code>.</p>'}
      </div>
      <div class="card"><h2>2. Connecter le téléphone</h2>
        <p class="muted" style="margin-top:8px">Dans l’application, saisissez l’adresse du serveur puis le code ci-dessous. Le code sert une seule fois et expire au bout de 10 minutes.</p>
        <div id="pair-box" style="margin-top:12px"><button class="btn primary" id="pair-new">${icon('phone')}Générer un code</button></div>
        <p class="small muted" style="margin-top:12px">Adresses de ce serveur : ${info.urls.length ? info.urls.map((u) => `<code data-copy="${esc(u)}" style="cursor:pointer">${esc(u)}</code>`).join(' · ') : '<i>aucune adresse réseau détectée</i>'}<br>Le téléphone doit être sur le même réseau (Wi-Fi), ou utiliser l’adresse publique.</p>
      </div>
    </div>
    <div class="card"><div class="card-head"><h2>Téléphones connectés</h2></div>
      ${phones.length ? `<table><thead><tr><th>Appareil</th><th>Connecté le</th><th></th></tr></thead><tbody>${phones.map((t) => `<tr><td><b>${esc(t.name.replace(/^Téléphone · /, ''))}</b></td><td class="mono small">${esc(t.created.replace('T', ' '))}</td><td style="text-align:right"><button class="btn sm danger" data-revoke="${t.id}">Déconnecter</button></td></tr>`).join('')}</tbody></table>` : '<div class="list-empty">Aucun téléphone connecté.</div>'}
    </div>`;
  $$('[data-copy]', root).forEach((c) => (c.onclick = () => { navigator.clipboard?.writeText(c.dataset.copy); toast('Copié'); }));
  let timer = 0;
  const newCode = (e) => guard(e?.currentTarget, async () => {
    const r = await api('/api/mobile/pair-code', { method: 'POST' });
    const until = Date.now() + r.expires_in * 1000;
    $('#pair-box').innerHTML = `<div class="pair-code">${r.code.slice(0, 3)} ${r.code.slice(3)}</div><p class="small muted" id="pair-left"></p><button class="btn ghost sm" id="pair-again">Nouveau code</button>`;
    const tick = () => {
      const left = Math.max(0, Math.round((until - Date.now()) / 1000));
      const el = $('#pair-left');
      if (!el) return clearInterval(timer);
      el.textContent = left ? `expire dans ${Math.floor(left / 60)} min ${String(left % 60).padStart(2, '0')}` : 'expiré';
      if (!left) clearInterval(timer);
    };
    clearInterval(timer); tick(); timer = setInterval(tick, 1000);
    $('#pair-again').onclick = newCode;
  });
  $('#pair-new').onclick = newCode;
  $$('[data-revoke]', root).forEach((b) => (b.onclick = () => { if (confirm('Déconnecter ce téléphone ? Il devra être appairé à nouveau.')) guard(b, async () => { await api('/api/tokens/' + b.dataset.revoke, { method: 'DELETE' }); VIEWS.mobile(root); }); }));
  return () => clearInterval(timer);
};

// ---------------------------------------------------------------- journal
VIEWS.journal = async (root) => {
  const events = await api('/api/events?limit=300');
  const lvl = (l) => `<span class="badge ${l === 'error' ? 'bad' : l === 'warning' ? 'warn' : ''}">${esc(l)}</span>`;
  root.innerHTML = head('Journal', 'Évènements du serveur et des intégrations.', `<button class="btn" id="refresh">${icon('refresh')}Actualiser</button>`) + `
    <div class="card">${events.length ? `<table><thead><tr><th>Date</th><th>Niveau</th><th>Source</th><th>Message</th></tr></thead><tbody>${events.map((e) => `<tr><td class="mono small" style="white-space:nowrap">${esc(e.ts.replace('T', ' '))}</td><td>${lvl(e.level)}</td><td class="small">${esc(e.source)}</td><td>${esc(e.message)}</td></tr>`).join('')}</tbody></table>` : '<div class="list-empty">Journal vide.</div>'}</div>`;
  $('#refresh').onclick = () => route();
};

// ---------------------------------------------------------------- mises à jour
const dlong = (iso) => (iso ? new Date(iso).toLocaleString('fr-FR', { day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '');
const UPD_STATES = {
  idle: ['', 'aucune mise à jour en cours'], running: ['accent', 'en cours'], queued: ['accent', 'en attente du service'],
  restarting: ['accent', 'redémarrage'], done: ['good', 'terminée'], error: ['bad', 'échec'],
};

function markUpdateNav(n) {
  const a = $('#nav a[data-page="updates"]');
  if (!a) return;
  let b = a.querySelector('.nav-count');
  if (!n) { if (b) b.remove(); return; }
  if (!b) { b = document.createElement('span'); b.className = 'nav-count'; a.appendChild(b); }
  b.textContent = n > 99 ? '99+' : n;
  b.title = 'Mise à jour disponible';
}

VIEWS.updates = async (root) => {
  let timer = 0;
  let stopped = false;
  let info = await api('/api/update');

  const commitLine = (l) => l.commit
    ? `<span class="mono">${esc(l.commit.slice(0, 7))}</span>${l.date ? ` · ${esc(dlong(l.date))}` : ''}${l.subject ? ` · « ${esc(l.subject)} »` : ''}`
    : '<span class="muted">commit inconnu (installation par archive)</span>';

  function checkBlock(c) {
    if (!c) return '<p class="muted">Pas encore vérifié.</p>';
    if (c.error) return `<p class="bad-text">${esc(c.error)}</p>`;
    let html = '';
    if (c.available) {
      html += `<p><span class="badge accent">${c.behind ? `${c.behind} nouveauté${c.behind > 1 ? 's' : ''}` : 'nouvelle version'}</span>
        <span class="muted small">dernière version : ${c.remote ? commitLine(c.remote) : ''}</span></p>`;
      if (c.commits && c.commits.length) {
        html += `<ul class="upd-list">${c.commits.map((x) => `<li><span class="mono small">${esc(x.commit)}</span> ${esc(x.subject)} <span class="muted small">${esc(fdate(x.date))}</span></li>`).join('')}</ul>`;
      }
    } else {
      html += '<p><span class="badge good">à jour</span> <span class="muted small">Jarvis a la dernière version publiée.</span></p>';
    }
    if (c.note) html += `<p class="help">${esc(c.note)}</p>`;
    html += `<p class="help">Vérifié ${esc(dlong(c.checked))}${c.cached ? ' (résultat en cache)' : ''}.</p>`;
    return html;
  }

  function clientBlock() {
    const here = info.client || {};
    const rel = (info.last_check || {}).client_release;
    let html = here.available
      ? `<p>Proposé par ce serveur : <b>${esc(here.version || '')}</b> ${here.commit ? `<span class="mono">${esc(here.commit.slice(0, 7))}</span>` : ''} · ${esc(fsize(here.size))} · ${esc(dlong(here.built || here.date))}</p>`
      : '<p class="muted">Aucun Jarvis.exe sur ce serveur pour l’instant.</p>';
    if (rel) {
      if (rel.has_exe) {
        html += `<p class="small">Dernière release GitHub : <b>${esc(rel.name || rel.tag)}</b> · ${esc(dlong(rel.published))}
          ${rel.update ? ' <span class="badge accent">sera téléchargée avec la mise à jour</span>' : ' <span class="badge good">identique</span>'}</p>`;
      } else {
        html += `<p class="help">Release GitHub : ${esc(rel.note || 'aucun Jarvis.exe publié')}. Publiez-en une avec <span class="mono">publish.ps1</span> depuis le PC de développement.</p>`;
      }
    }
    html += '<p class="help">Les logiciels PC connectés à ce serveur proposent eux-mêmes leur mise à jour en un clic.</p>';
    return html;
  }

  function progressBlock(st) {
    if (!st || !st.state || st.state === 'idle') return '';
    const [cls, label] = UPD_STATES[st.state] || ['', st.state];
    return `<div class="card" id="upd-progress"><div class="card-head"><h2>Progression</h2><span class="badge ${cls}">${esc(label)}</span></div>
      <p>${esc(st.step || '')}${st.error ? ` — <span class="bad-text">${esc(st.error)}</span>` : ''}</p>
      ${st.log && st.log.length ? `<pre class="upd-log">${esc(st.log.join('\n'))}</pre>` : ''}
      ${st.finished ? `<p class="help">Terminé ${esc(dlong(st.finished))}.</p>` : ''}</div>`;
  }

  function render() {
    const l = info.local || {};
    const c = info.last_check;
    const canUpdate = c && !c.error && (c.available || (c.client_release || {}).update);
    const busy = ['running', 'queued', 'restarting'].includes((info.status || {}).state);
    root.innerHTML = head('Mises à jour', 'Mettre Jarvis à jour depuis son dépôt GitHub, en un clic.',
      `<button class="btn" id="upd-check">${icon('refresh')}Rechercher</button>
       <button class="btn primary" id="upd-go" ${canUpdate && !busy ? '' : 'disabled'}>${icon('update')}Mettre à jour maintenant</button>`) + `
      ${progressBlock(info.status)}
      <div class="card"><div class="card-head"><h2>Jarvis (serveur)</h2></div>
        <p>Version <b>${esc(l.version || '')}</b> · ${commitLine(l)}</p>
        ${l.dirty ? '<p class="bad-text small">Des fichiers ont été modifiés localement : la mise à jour automatique refusera de les écraser.</p>' : ''}
        <p class="small">Source : ${info.repo ? `<span class="mono">${esc(info.repo)}</span>` : '<span class="muted">aucune</span>'} · branche <span class="mono">${esc(info.branch || '')}</span></p>
        <p class="help">Méthode : ${esc(info.mode_label)}.</p>
        <div class="upd-check">${checkBlock(c)}</div></div>
      <div class="card"><div class="card-head"><h2>Logiciel PC (Jarvis.exe)</h2></div>${clientBlock()}</div>`;
    $('#upd-check', root).onclick = (e) => guard(e.currentTarget, async () => {
      info.last_check = await api('/api/update/check', { method: 'POST' });
      markUpdateNav(info.last_check.available ? (info.last_check.behind || 1) : 0);
      render();
    });
    $('#upd-go', root).onclick = () => confirmUpdate();
    if (busy) poll();
  }

  function confirmUpdate() {
    const box = modal(`<h2>Mettre Jarvis à jour ?</h2>
      <p>Jarvis va télécharger la nouvelle version, installer ses dépendances puis <b>redémarrer</b> (environ une minute).
      Les réponses en cours seront interrompues ; vos données, réglages et comptes connectés sont conservés.</p>
      <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn" data-close>Annuler</button>
      <button class="btn primary" id="upd-yes">Mettre à jour</button></div>`);
    $('#upd-yes', box).onclick = (e) => guard(e.currentTarget, async () => {
      info.status = await api('/api/update/start', { method: 'POST' });
      closeModal();
      render();
    });
  }

  // suivi : statut, puis attente du redémarrage (le serveur ne répond plus quelques secondes)
  let downSince = 0;
  async function poll() {
    clearTimeout(timer);
    if (stopped) return;
    try {
      const st = await api('/api/update/status');
      if (downSince) {                                  // de retour après redémarrage
        downSince = 0;
        info = await api('/api/update');
        toast(`Jarvis a redémarré (${(info.local.commit || '').slice(0, 7)}).`, 'success');
        markUpdateNav(info.last_check && info.last_check.available ? 1 : 0);
        refreshStatus().catch(() => {});
        render();
        return;
      }
      info.status = st;
      const el = $('#upd-progress', root);
      if (el) el.outerHTML = progressBlock(st); else render();
      if (['running', 'queued', 'restarting'].includes(st.state)) timer = setTimeout(poll, 1500);
      else if (st.state === 'done' || st.state === 'error') { info = await api('/api/update'); render(); }
    } catch (e) {
      // serveur en cours de redémarrage : on attend qu'il revienne (2 minutes au plus)
      downSince = downSince || Date.now();
      const el = $('#upd-progress', root);
      if (el) el.querySelector('p').textContent = 'Redémarrage de Jarvis… la page se mettra à jour toute seule.';
      if (Date.now() - downSince < 180000) timer = setTimeout(poll, 2000);
      else toast('Jarvis ne répond plus : consultez ses journaux sur le serveur (jarvis logs).', 'error');
    }
  }

  render();
  return () => { stopped = true; clearTimeout(timer); };
};

// ---------------------------------------------------------------- sauvegardes
VIEWS.backups = async (root) => {
  let st = await api('/api/backups');

  // attente du redémarrage : le serveur ne répond plus quelques secondes, puis la page est rechargée
  async function restartNow(btn) {
    await guard(btn, async () => {
      await api('/api/backups/restart', { method: 'POST' });
      closeModal();
      toast('Redémarrage de Jarvis… la page se rechargera toute seule.');
      let down = false;
      const t0 = Date.now();
      const wait = async () => {
        try {
          const r = await fetch('/api/health', { cache: 'no-store' });
          if (down && r.ok) return location.reload();
        } catch { down = true; }
        if (Date.now() - t0 < 180000) setTimeout(wait, 2000);
        else toast('Jarvis ne répond plus : consultez ses journaux sur le serveur (jarvis logs).', 'error');
      };
      setTimeout(wait, 1500);
    });
  }

  function pendingBlock() {
    const p = st.pending;
    if (!p) return '';
    return `<div class="card"><div class="card-head"><h2>Restauration en attente</h2><span class="badge accent">redémarrage nécessaire</span></div>
      <p>${esc(p.source)} (sauvegarde du ${esc(dlong(p.created))}) est prête. Elle sera appliquée au prochain démarrage de Jarvis.</p>
      ${p.safety ? `<p class="help">Sauvegarde de sécurité de l’état actuel : <span class="mono">${esc(p.safety)}</span>.</p>` : ''}
      <div class="row"><button class="btn primary" id="bk-restart">${icon('refresh')}Redémarrer maintenant</button>
      <button class="btn" id="bk-cancel">Annuler la restauration</button></div></div>`;
  }

  function lastBlock() {
    const r = st.last_restore;
    if (!r) return '';
    return `<p class="help">Dernière restauration : ${esc(r.source)}, le ${esc(dlong(r.at))} —
      ${r.ok ? `<span class="badge good">réussie</span> ${r.restored} fichiers` : `<span class="badge bad">avec erreurs</span> ${esc((r.errors || []).slice(0, 3).join(' ; '))}`}</p>`;
  }

  function listBlock() {
    if (!st.backups.length) return '<div class="list-empty">Aucune sauvegarde pour l’instant.</div>';
    return `<div style="overflow-x:auto"><table><thead><tr><th>Date</th><th>Type</th><th>Taille</th><th>Contenu</th><th></th></tr></thead><tbody>${st.backups.map((b) => `<tr>
      <td style="white-space:nowrap">${esc(dlong(b.created))}</td>
      <td><span class="badge ${b.kind === 'securite' ? 'warn' : b.kind === 'manuelle' ? 'accent' : ''}">${esc(b.kind_label)}</span></td>
      <td class="mono small">${esc(fsize(b.size))}</td>
      <td class="small">${b.damaged ? '<span class="bad-text">archive illisible</span>' : `données${b.projects ? ' + projets' : ''}${b.files ? ' + fichiers lus' : ''}`}</td>
      <td style="text-align:right;white-space:nowrap"><a class="btn sm ghost" href="/api/backups/${encodeURIComponent(b.name)}/download" download title="Télécharger">${icon('download')}</a>
        <button class="btn sm" data-restore="${esc(b.name)}" ${b.damaged ? 'disabled' : ''}>Restaurer</button>
        <button class="btn sm danger" data-del="${esc(b.name)}" title="Supprimer">${icon('trash')}</button></td></tr>`).join('')}</tbody></table></div>`;
  }

  function render() {
    const s = st.settings;
    const time = `${String(s.hour).padStart(2, '0')}:${String(s.minute).padStart(2, '0')}`;
    root.innerHTML = head('Sauvegardes', 'Réglages, conversations, mémoires, jetons et comptes connectés, dans une archive à garder en lieu sûr.',
      `<button class="btn" id="bk-upload">${icon('update')}Restaurer depuis un fichier…</button>
       <button class="btn primary" id="bk-now" ${st.busy ? 'disabled' : ''}>${icon('plus')}Sauvegarder maintenant</button>
       <input type="file" id="bk-file" accept=".zip,application/zip" class="hidden">`) + `
      ${pendingBlock()}
      <div class="card"><p class="bad-text"><b>Ces archives contiennent vos secrets</b> : mot de passe du panel (chiffré), jetons des appareils,
        comptes connectés (Google, Microsoft…), clés des intégrations. Ne les partagez pas ; quiconque les possède peut prendre la place de votre Jarvis.</p>
        <p class="help">Elles sont rangées sur ce serveur (<span class="mono">${esc(st.dir)}</span>) : copiez-en une de temps en temps ailleurs
        (clé USB, autre ordinateur), sinon une panne du disque emporte aussi les sauvegardes.</p>${lastBlock()}</div>
      <div class="card"><div class="card-head"><h2>Sauvegardes disponibles</h2><span class="muted small">${st.backups.length}</span></div>${listBlock()}</div>
      <div class="card"><div class="card-head"><h2>Sauvegarde automatique</h2><button class="btn primary" id="bk-save">Enregistrer</button></div>
        <div class="grid g3 form">
          <label class="check"><input type="checkbox" id="bk-on" ${s.enabled ? 'checked' : ''}> Sauvegarder chaque jour</label>
          <label class="field">Heure<input type="time" id="bk-time" value="${time}"></label>
          <label class="field">Sauvegardes automatiques gardées<input type="number" id="bk-keep" min="1" max="365" value="${esc(s.keep)}"><span class="help">Les plus anciennes sont supprimées. Les sauvegardes manuelles sont gardées jusqu’à ce que vous les supprimiez.</span></label>
          <label class="check"><input type="checkbox" id="bk-projects" ${s.projects ? 'checked' : ''}> Inclure les projets (code et 3D)</label>
          <label class="check"><input type="checkbox" id="bk-files" ${s.files ? 'checked' : ''}> Inclure les fichiers lus (souvent volumineux)</label>
        </div>
        <p class="help">Jamais inclus, car retéléchargés ou recréés tout seuls : Blender installé, modèles de reconnaissance vocale, voix,
          dépendances des projets (node_modules, environnements Python), images Docker, fichiers temporaires.</p></div>`;

    $('#bk-now', root).onclick = (e) => guard(e.currentTarget, async () => {
      const b = await api('/api/backups', { json: { projects: $('#bk-projects', root).checked, files: $('#bk-files', root).checked } });
      toast(`Sauvegarde créée (${fsize(b.size)}).`, 'success');
      st = await api('/api/backups');
      render();
    });
    $('#bk-save', root).onclick = (e) => guard(e.currentTarget, async () => {
      const [hour, minute] = ($('#bk-time', root).value || '03:30').split(':').map((x) => parseInt(x, 10) || 0);
      st.settings = await api('/api/backups/settings', { method: 'PUT', json: {
        enabled: $('#bk-on', root).checked, hour, minute, keep: parseInt($('#bk-keep', root).value, 10) || 7,
        projects: $('#bk-projects', root).checked, files: $('#bk-files', root).checked,
      } });
      toast('Réglages enregistrés.', 'success');
    });
    $('#bk-upload', root).onclick = () => $('#bk-file', root).click();
    $('#bk-file', root).onchange = (e) => {
      const file = e.target.files[0];
      e.target.value = '';
      if (file) confirmRestore(file.name, async () => {
        const fd = new FormData();
        fd.append('file', file, file.name);
        return api('/api/backups/upload-restore', { method: 'POST', body: fd });
      });
    };
    $$('[data-restore]', root).forEach((b) => (b.onclick = () => {
      const name = b.dataset.restore;
      const item = st.backups.find((x) => x.name === name);
      confirmRestore(`la sauvegarde du ${dlong(item.created)}`, () => api(`/api/backups/${encodeURIComponent(name)}/restore`, { method: 'POST' }));
    }));
    $$('[data-del]', root).forEach((b) => (b.onclick = () => {
      if (!confirm('Supprimer définitivement cette sauvegarde ?')) return;
      guard(b, async () => { await api(`/api/backups/${encodeURIComponent(b.dataset.del)}`, { method: 'DELETE' }); st = await api('/api/backups'); render(); });
    }));
    if (st.pending) {
      $('#bk-restart', root).onclick = (e) => restartNow(e.currentTarget);
      $('#bk-cancel', root).onclick = (e) => guard(e.currentTarget, async () => {
        await api('/api/backups/pending', { method: 'DELETE' });
        toast('Restauration annulée.');
        st = await api('/api/backups');
        render();
      });
    }
  }

  function confirmRestore(label, send) {
    const box = modal(`<h2>Restaurer ${esc(label)} ?</h2>
      <p>Les réglages, conversations, mémoires, jetons, comptes connectés, minuteurs et tâches de cette sauvegarde
      <b>remplaceront ceux d’aujourd’hui</b> (les fichiers créés depuis sont gardés). Une sauvegarde de sécurité de l’état actuel est faite avant.</p>
      <p>La restauration s’applique au <b>redémarrage de Jarvis</b>. Ensuite, le mot de passe du panel et les appareils connectés seront ceux de la sauvegarde.</p>
      <label class="check" style="margin-top:10px"><input type="checkbox" id="bk-sure"> J’ai compris, les données actuelles seront remplacées</label>
      <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn" data-close>Annuler</button>
      <button class="btn primary" id="bk-yes" disabled>Préparer la restauration</button></div>`);
    $('#bk-sure', box).onchange = (e) => { $('#bk-yes', box).disabled = !e.target.checked; };
    $('#bk-yes', box).onclick = (e) => guard(e.currentTarget, async () => {
      const p = await send();
      st = await api('/api/backups');
      render();
      const done = modal(`<h2>Restauration prête</h2>
        <p>${esc(p.source)} : ${p.entries} fichiers vérifiés. Sauvegarde de sécurité : <span class="mono">${esc(p.safety)}</span>.</p>
        <p><b>Redémarrez Jarvis</b> pour l’appliquer. Vous devrez peut-être vous reconnecter au panel.</p>
        <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn" data-close>Plus tard</button>
        <button class="btn primary" id="bk-restart-now">${icon('refresh')}Redémarrer maintenant</button></div>`);
      $('#bk-restart-now', done).onclick = (ev) => restartNow(ev.currentTarget);
    });
  }

  render();
};

// ---------------------------------------------------------------- paramètres
function voiceOptions(info, current) {
  return Object.entries(info.engines).filter(([, e]) => e.installed).map(([key, e]) => {
    const list = info.voices.filter((v) => v.engine === key);
    if (!list.length) return '';
    return `<optgroup label="${esc(e.label)}">${list.map((v) => `<option value="${esc(v.id)}" ${v.id === current ? 'selected' : ''}>${esc(v.label)}${v.lang === 'en' ? ' · EN' : ''}</option>`).join('')}</optgroup>`;
  }).join('');
}

VIEWS.settings = async (root) => {
  const [cfg, voices] = await Promise.all([api('/api/config'), api('/api/voices')]);
  root.innerHTML = head('Paramètres') + `
    <div class="card"><div class="card-head"><h2>Général</h2><button class="btn primary" id="save-gen">Enregistrer</button></div>
      <div class="grid g3 form">
        <label class="field">Nom de l’assistant<input id="s-name" value="${esc(cfg.assistant_name)}"></label>
        <label class="field">Langue<select id="s-lang">${[['fr', 'Français'], ['en', 'English'], ['es', 'Español'], ['de', 'Deutsch'], ['it', 'Italiano']].map(([v, l]) => `<option value="${v}" ${cfg.language === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
        <label class="field">URL d’Ollama<input id="s-ollama" value="${esc(cfg.ollama_url)}"><span class="help">Ollama peut tourner sur une autre machine (GPU).</span></label>
        <label class="field">Adresse publique (optionnel)<input id="s-public" value="${esc(cfg.public_url || '')}" placeholder="https://jarvis.mondomaine.fr"><span class="help">Utilisée pour les connexions Google/Microsoft et les webhooks.</span></label>
      </div></div>
    <div class="card"><div class="card-head"><h2>Voix (serveur)</h2><button class="btn primary" id="save-voice">Enregistrer</button></div>
      <div class="grid g3 form">
        <label class="check"><input type="checkbox" id="stt-on" ${cfg.stt.enabled ? 'checked' : ''}> Reconnaissance vocale (Whisper)</label>
        <label class="field">Modèle Whisper<select id="stt-model">${['tiny', 'base', 'small', 'medium', 'large-v3', 'large-v3-turbo'].map((v) => `<option ${cfg.stt.model === v ? 'selected' : ''}>${v}</option>`).join('')}</select><span class="help">small = bon compromis CPU ; large-v3-turbo si GPU.</span></label>
        <label class="field">Matériel<select id="stt-device">${[['auto', 'Automatique'], ['cpu', 'CPU'], ['cuda', 'GPU NVIDIA']].map(([v, l]) => `<option value="${v}" ${cfg.stt.device === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      </div>
      <h3 style="margin:22px 0 12px">Voix de Jarvis</h3>
      <div class="grid g3 form">
        <label class="check"><input type="checkbox" id="tts-on" ${cfg.tts.enabled ? 'checked' : ''}> Synthèse vocale côté serveur</label>
        <label class="field" style="grid-column: span 2">Voix<select id="tts-voice">${voiceOptions(voices, voices.current)}</select>
          <span class="help" id="voice-help"></span></label>
        <label class="field"><span>Vitesse <span class="mono" id="rate-v">${(+voices.rate).toFixed(2)}×</span></span><input type="range" id="tts-rate" min="0.7" max="1.4" step="0.05" value="${voices.rate}"></label>
        <label class="field"><span>Hauteur <span class="mono" id="pitch-v">${voices.pitch} Hz</span></span><input type="range" id="tts-pitch" min="-20" max="20" step="1" value="${voices.pitch}"><span class="help">Voix Edge uniquement. Un peu plus grave (-5 Hz) = plus « Jarvis ».</span></label>
        <label class="field">Voix de secours (si Internet coupé)<select id="tts-fallback">${voiceOptions({ ...voices, voices: voices.voices.filter((v) => v.engine !== 'edge') }, cfg.tts.fallback_voice || 'piper:fr_FR-siwis-medium')}</select></label>
      </div>
      <div class="row" style="margin-top:14px"><input id="tts-sample" value="Bonjour monsieur. Tous les systèmes sont opérationnels, et la météo annonce un ciel dégagé." style="flex:1">
        <button class="btn" id="tts-test">${icon('speaker')}Écouter</button></div>
      <div class="row small muted" style="margin-top:10px">${Object.values(voices.engines).map((e) => `<span class="badge ${e.installed ? (e.local ? 'good' : 'warn') : ''}">${esc(e.label)}${e.installed ? '' : ' — non installé'}</span>`).join('')}</div>
    </div>
    ${webCard(cfg.web || {})}
    ${initiativesCard(cfg)}
    ${browserCard(cfg.browser || {})}
    ${unitsCard(cfg)}
    <div class="card"><div class="card-head"><h2>Mot de passe du panel</h2></div>
      <form class="grid g3 form" id="pw-form"><input type="password" id="pw-cur" placeholder="Mot de passe actuel" autocomplete="current-password"><input type="password" id="pw-new" placeholder="Nouveau mot de passe" autocomplete="new-password"><button class="btn primary">Changer</button></form></div>`;
  $('#save-gen').onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: { assistant_name: $('#s-name').value, language: $('#s-lang').value, ollama_url: $('#s-ollama').value, public_url: $('#s-public').value.trim().replace(/\/+$/, '') } });
    toast('Enregistré', 'success'); refreshStatus();
  });
  const voiceHelp = () => {
    const v = voices.voices.find((x) => x.id === $('#tts-voice').value);
    const eng = v && voices.engines[v.engine];
    $('#voice-help').textContent = !v ? '' : eng.local
      ? (v.engine === 'kokoro' ? '100 % local. Modèle de 350 Mo téléchargé à la première écoute.' : '100 % local, téléchargée à la première utilisation.')
      : 'En ligne : le texte prononcé est envoyé aux serveurs Microsoft. Repli automatique sur la voix de secours sans Internet.';
    if (v && v.lang === 'en' && cfg.language === 'fr') $('#voice-help').textContent += ' Voix anglaise : à utiliser avec la langue « English ».';
  };
  voiceHelp();
  $('#tts-voice').onchange = voiceHelp;
  $('#tts-rate').oninput = (e) => ($('#rate-v').textContent = (+e.target.value).toFixed(2) + '×');
  $('#tts-pitch').oninput = (e) => ($('#pitch-v').textContent = e.target.value + ' Hz');
  $('#save-voice').onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: {
      stt: { enabled: $('#stt-on').checked, model: $('#stt-model').value, device: $('#stt-device').value },
      tts: { enabled: $('#tts-on').checked, voice: $('#tts-voice').value, fallback_voice: $('#tts-fallback').value, rate: +$('#tts-rate').value, pitch: +$('#tts-pitch').value },
    } });
    toast('Enregistré', 'success'); refreshStatus();
  });
  let preview = null;
  $('#tts-test').onclick = (e) => guard(e.currentTarget, async () => {
    if (preview) preview.pause();
    const r = await fetch('/api/tts', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: $('#tts-sample').value || 'Bonjour.', voice: $('#tts-voice').value, rate: +$('#tts-rate').value, pitch: +$('#tts-pitch').value }) });
    if (!r.ok) throw new Error((await r.json()).detail);
    preview = new Audio(URL.createObjectURL(await r.blob()));
    preview.play();
  });
  $('#pw-form').onsubmit = (e) => { e.preventDefault(); guard(null, async () => { await api('/api/auth/password', { method: 'PUT', json: { current: $('#pw-cur').value, new: $('#pw-new').value } }); toast('Mot de passe modifié', 'success'); e.target.reset(); }); };
  bindWebCard(root);
  bindInitiativesCard(root);
  bindBrowserCard(root);
  bindUnitsCard(root, cfg);
};

// Unités Code & 3D : modèles dédiés, exécution, Blender du serveur
function unitsCard(cfg) {
  const c = cfg.code || {}, s = cfg.studio3d || {};
  return `<div class="card" id="units-card"><div class="card-head"><h2>Unités Code &amp; 3D</h2><a class="btn" href="/studio/" target="_blank" rel="noopener">${icon('code')}Ouvrir le Studio</a><button class="btn primary" id="save-units">Enregistrer</button></div>
    <p class="help">Deux IA spécialisées travaillent sur le serveur : l’unité de code écrit des programmes dans des projets (data/code) et l’unité 3D construit des scènes dans Blender sans écran (data/studio3d). On les regarde travailler en direct dans le Studio, depuis le panel ou le logiciel PC. Chacune peut utiliser son propre modèle.</p>
    <div class="grid g3 form">
      <label class="field">Modèle de l’IA de code<select id="u-code-model"><option value="">Modèle de Jarvis</option></select><span class="help">Un modèle « coder » (ex. qwen2.5-coder, qwen3-coder) écrit mieux le code.</span></label>
      <label class="field">Durée max d’une commande (s)<input id="u-code-timeout" type="number" min="5" max="600" value="${+c.exec_timeout || 60}"><span class="help">L’exécution s’active projet par projet, dans le Studio.</span></label>
      <label class="check"><input type="checkbox" id="u-code-think" ${c.think ? 'checked' : ''}> Réflexion longue (plus lent)</label>
      <label class="field">Modèle de l’IA 3D<select id="u-3d-model"><option value="">Modèle de Jarvis</option></select><span class="help">Un modèle avec vision vérifie mieux ses constructions.</span></label>
      <label class="field">Blender du serveur<input id="u-3d-blender" value="${esc(s.blender_path || '')}" placeholder="détection automatique"><span class="help" id="u-3d-found"></span></label>
      <label class="field">Aperçu en direct<select id="u-3d-engine">${[['workbench', 'Workbench (rapide)'], ['cycles', 'Cycles (réaliste, lent sur CPU)'], ['eevee', 'EEVEE (carte graphique)']].map(([v, l]) => `<option value="${v}" ${(s.preview_engine || 'workbench') === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <label class="check"><input type="checkbox" id="u-3d-on" ${s.enabled !== false ? 'checked' : ''}> Unité 3D activée</label>
      <label class="check"><input type="checkbox" id="u-3d-auto" ${s.auto_install !== false ? 'checked' : ''}> Installer Blender tout seul s’il manque</label>
      <label class="check"><input type="checkbox" id="u-3d-python" ${s.allow_python ? 'checked' : ''}> Scripts Python bpy (bac à sable)</label>
      <label class="check"><input type="checkbox" id="u-3d-think" ${s.think ? 'checked' : ''}> Réflexion longue (plus lent)</label>
    </div></div>`;
}
function bindUnitsCard(root, cfg) {
  if (!$('#units-card', root)) return;
  api('/api/models').then((m) => {
    const names = (m.installed || []).map((x) => x.name || x.model).filter(Boolean);
    for (const [sel, cur] of [['#u-code-model', cfg.code?.model], ['#u-3d-model', cfg.studio3d?.model]]) {
      $(sel, root).innerHTML += names.map((n) => `<option ${n === cur ? 'selected' : ''}>${esc(n)}</option>`).join('');
    }
  }).catch(() => {});
  api('/api/3d/status').then((s) => { $('#u-3d-found', root).textContent = s.blender ? 'Trouvé : ' + s.blender : 'Introuvable : installez Blender sur le serveur (installeur Linux, option 3D).'; }).catch(() => {});
  $('#save-units', root).onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: {
      code: { model: $('#u-code-model').value, exec_timeout: +$('#u-code-timeout').value || 60, think: $('#u-code-think').checked },
      studio3d: { model: $('#u-3d-model').value, blender_path: $('#u-3d-blender').value.trim(), preview_engine: $('#u-3d-engine').value,
        enabled: $('#u-3d-on').checked, auto_install: $('#u-3d-auto').checked, allow_python: $('#u-3d-python').checked, think: $('#u-3d-think').checked },
    } });
    toast('Enregistré', 'success');
  });
}

// Navigateur piloté par l'IA : Chromium sans écran sur le serveur (si Playwright est installé)
function browserCard(b) {
  return `<div class="card" id="browser-card"><div class="card-head"><h2>Navigateur piloté par l’IA</h2><button class="btn primary" id="save-browser">Enregistrer</button></div>
    <p class="help">Jarvis ouvre des sites dans un navigateur sans écran sur le serveur : il les lit, clique, remplit des champs et regarde des captures. Il ne saisit jamais de mot de passe, d’identifiant, de numéro de carte ni de code de vérification ; envoyer un formulaire, acheter, réserver, publier, se connecter ou accepter des conditions demande toujours votre accord (page Agent pour les tâches de fond). Les adresses du réseau local lui sont interdites.</p>
    <div class="grid g3 form">
      <label class="check"><input type="checkbox" id="browser-on" ${b.enabled !== false ? 'checked' : ''}> Autoriser le navigateur</label>
      <label class="check"><input type="checkbox" id="browser-auto" ${b.auto_install !== false ? 'checked' : ''}> Installer Chromium tout seul s’il manque</label>
      <label class="field">Sessions ouvertes au maximum<input id="browser-max" type="number" min="1" max="8" value="${+b.max_sessions || 3}"><span class="help">Une par conversation ou tâche ; fermée après ${+b.idle_minutes || 10} min sans action.</span></label>
    </div>
    <p class="small muted" id="browser-state" style="margin-top:10px"></p></div>`;
}
function bindBrowserCard(root) {
  if (!$('#browser-card', root)) return;
  api('/api/browser/status').then((s) => {
    const inst = s.install || {};
    $('#browser-state', root).textContent = !s.installed ? s.hint
      : inst.state === 'installing' ? 'Installation de Chromium en cours…'
      : inst.state === 'error' ? 'Installation de Chromium impossible : ' + inst.error
      : s.running ? `Navigateur en marche (${s.sessions} session(s) ouverte(s)).` : 'Prêt (démarre à la première demande).';
  }).catch(() => {});
  $('#save-browser', root).onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: { browser: { enabled: $('#browser-on').checked, auto_install: $('#browser-auto').checked, max_sessions: Math.min(8, Math.max(1, +$('#browser-max').value || 3)) } } });
    toast('Enregistré', 'success');
  });
}

// Recherche web libre : moteurs dans l'ordre d'essai, instance SearXNG optionnelle, test en direct
const WEB_ENGINES = [['searxng', 'SearXNG (votre instance)'], ['duckduckgo', 'DuckDuckGo'], ['bing', 'Bing'], ['wikipedia', 'Wikipédia']];
function webCard(w) {
  const order = [...(w.engines || []), ...WEB_ENGINES.map(([k]) => k).filter((k) => !(w.engines || []).includes(k))];
  const on = new Set(w.engines || WEB_ENGINES.map(([k]) => k));
  return `<div class="card" id="web-card"><div class="card-head"><h2>Recherche web</h2><button class="btn primary" id="save-web">Enregistrer</button></div>
    <p class="help">Jarvis cherche sur internet sans compte ni clé d’API, puis lit les meilleures pages pour répondre en citant ses sources. Les moteurs sont essayés dans l’ordre ; un moteur qui demande une vérification anti-robot est mis en pause 15 min et le suivant prend le relais. Pour une recherche 100 % libre et fiable, installez <a href="https://docs.searxng.org/" target="_blank" rel="noopener">SearXNG</a> sur le serveur et indiquez son adresse.</p>
    <div class="grid g3 form">
      <label class="check"><input type="checkbox" id="web-on" ${w.enabled !== false ? 'checked' : ''}> Autoriser la recherche web</label>
      <label class="field">Adresse SearXNG (optionnel)<input id="web-searx" value="${esc(w.searxng_url || '')}" placeholder="http://127.0.0.1:8888"><span class="help">Format JSON à activer dans settings.yml (search → formats : html, json).</span></label>
      <label class="field">Région<select id="web-region">${[['fr-fr', 'Français (France)'], ['fr-be', 'Français (Belgique)'], ['fr-ca', 'Français (Canada)'], ['fr-ch', 'Français (Suisse)'], ['en-us', 'English (US)'], ['en-gb', 'English (UK)'], ['de-de', 'Deutsch'], ['es-es', 'Español'], ['it-it', 'Italiano']].map(([v, l]) => `<option value="${v}" ${(w.region || 'fr-fr') === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <label class="field">Filtre adulte<select id="web-safe">${[['off', 'Désactivé'], ['moderate', 'Modéré'], ['strict', 'Strict']].map(([v, l]) => `<option value="${v}" ${(w.safesearch || 'moderate') === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
      <label class="field">Pages lues par recherche<select id="web-read">${[0, 1, 2, 3, 4, 5].map((n) => `<option ${(w.read_pages ?? 3) === n ? 'selected' : ''}>${n}</option>`).join('')}</select><span class="help">0 = extraits seulement (plus rapide, moins précis).</span></label>
    </div>
    <h3 style="margin:18px 0 10px">Moteurs <span class="muted small">(ordre d’essai, ▲▼ pour changer)</span></h3>
    <div id="web-engines">${order.map((k) => `<div class="row web-eng" data-k="${k}"><label class="check" style="flex:1"><input type="checkbox" ${on.has(k) ? 'checked' : ''}> ${esc(Object.fromEntries(WEB_ENGINES)[k] || k)}</label><button class="btn ghost small" data-up>▲</button><button class="btn ghost small" data-down>▼</button></div>`).join('')}</div>
    <div class="row" style="margin-top:14px"><input id="web-q" placeholder="Tester une recherche, ex. météo Lorient demain" style="flex:1"><button class="btn" id="web-test">${icon('search')}Tester</button></div>
    <div id="web-out" class="small" style="margin-top:10px"></div></div>`;
}
function bindWebCard(root) {
  const box = $('#web-engines', root);
  if (!box) return;
  box.onclick = (e) => {
    const row = e.target.closest('.web-eng');
    if (!row) return;
    if (e.target.closest('[data-up]') && row.previousElementSibling) box.insertBefore(row, row.previousElementSibling);
    if (e.target.closest('[data-down]') && row.nextElementSibling) box.insertBefore(row.nextElementSibling, row);
  };
  const values = () => ({
    enabled: $('#web-on').checked, searxng_url: $('#web-searx').value.trim().replace(/\/+$/, ''),
    region: $('#web-region').value, safesearch: $('#web-safe').value, read_pages: +$('#web-read').value,
    engines: $$('.web-eng', box).filter((r) => $('input', r).checked).map((r) => r.dataset.k),
  });
  $('#save-web').onclick = (e) => guard(e.currentTarget, async () => {
    await api('/api/config', { method: 'PUT', json: { web: values() } });
    toast('Enregistré', 'success');
  });
  const run = (e) => guard(e?.currentTarget || $('#web-test'), async () => {
    const q = $('#web-q').value.trim();
    if (!q) return;
    $('#web-out').innerHTML = '<span class="muted">Recherche…</span>';
    const r = await api('/api/web/test', { method: 'POST', json: { q, web: values() } });
    $('#web-out').innerHTML = (r.results.length
      ? `<p class="muted">${r.results.length} résultats via ${esc(r.engines.join(', '))} en ${r.ms} ms</p><ol style="margin:6px 0 0 18px">${r.results.map((x) => `<li style="margin-bottom:6px"><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.title || x.url)}</a><br><span class="muted">${esc((x.snippet || '').slice(0, 220))}</span></li>`).join('')}</ol>`
      : '<p>Aucun résultat.</p>') + (r.issues.length ? `<p class="muted">${r.issues.map(esc).join('<br>')}</p>` : '');
  });
  $('#web-test').onclick = run;
  $('#web-q').onkeydown = (e) => { if (e.key === 'Enter') run(); };
}

// Initiatives : briefing du matin (heure, jours, ville pour la météo) et échéances repérées dans le courrier
function initiativesCard(cfg) {
  const b = (cfg.initiatives || {}).briefing || {};
  const days = b.days && b.days.length ? b.days : [0, 1, 2, 3, 4, 5, 6];
  return `<div class="card" id="init-card"><div class="card-head"><h2>Initiatives</h2><button class="btn" id="init-test" title="Enregistre puis prépare et annonce le briefing tout de suite">${icon('speaker')}Tester maintenant</button><button class="btn primary" id="save-init">Enregistrer</button></div>
    <p class="help">Jarvis prend la parole de lui-même. Le briefing du matin rassemble votre agenda du jour (Google, Outlook), la météo (recherche web), les e-mails importants et les échéances repérées par le rapport des e-mails, ainsi que les minuteurs et rappels du jour. Il est dit à voix haute sur le PC et le téléphone, et gardé dans l’Historique. Une tâche de fond bloquée est aussi annoncée.</p>
    <div class="grid g3 form">
      <label class="check"><input type="checkbox" id="init-on" ${b.enabled ? 'checked' : ''}> Briefing du matin</label>
      <label class="field">Heure<input type="time" id="init-time" value="${esc(b.time || '07:30')}"></label>
      <label class="field">Ville pour la météo<input id="init-city" value="${esc(b.city || '')}" placeholder="Ex. : Lorient"><span class="help">Vide = pas de météo.</span></label>
    </div>
    <div class="row" id="init-days" style="margin-top:12px;flex-wrap:wrap">${JOURS_FR.map((j, i) => `<label class="check"><input type="checkbox" value="${i}" ${days.includes(i) ? 'checked' : ''}> ${j}</label>`).join('')}</div>
    <div id="init-info" class="small muted" style="margin-top:12px"></div>
    <div id="init-last" style="margin-top:10px"></div></div>`;
}
function bindInitiativesCard(root) {
  if (!$('#init-card', root)) return;
  const ddmm = (d) => d.split('-').reverse().slice(0, 2).join('/');
  const show = (o) => {
    const lines = [o.next_run ? `Prochain briefing : ${esc(dlong(o.next_run))}` : 'Briefing du matin désactivé.'];
    if (o.deadlines.length) lines.push('Échéances repérées dans le courrier : ' + o.deadlines.slice(0, 8).map((d) => `${ddmm(d.date)} — ${esc(d.what || d.subject)}`).join(' · '));
    if (o.memory) lines.push(`Mémoire automatique : ${o.memory.enabled ? 'activée' : 'désactivée'}${o.memory.pending ? ` · ${o.memory.pending} conversation(s) à relire au calme` : ''}${o.memory.last_result ? ` · dernière relecture : ${esc(o.memory.last_result)}` : ''}`);
    $('#init-info', root).innerHTML = lines.join('<br>');
    $('#init-last', root).innerHTML = o.last ? `<div class="small muted">Dernier briefing — ${esc(dlong(o.last.at))}</div><p style="margin:6px 0 0">${esc(o.last.text)}</p>` : '';
  };
  const load = () => api('/api/initiatives').then(show).catch(() => {});
  const save = () => api('/api/config', { method: 'PUT', json: { initiatives: { briefing: {
    enabled: $('#init-on').checked, time: $('#init-time').value || '07:30', city: $('#init-city').value.trim(),
    days: $$('#init-days input', root).filter((c) => c.checked).map((c) => +c.value) } } } });
  load();
  $('#save-init', root).onclick = (e) => guard(e.currentTarget, async () => { await save(); toast('Enregistré', 'success'); load(); });
  $('#init-test', root).onclick = (e) => guard(e.currentTarget, async () => {
    await save();
    toast('Briefing en préparation (agenda, météo, e-mails)…');
    await api('/api/initiatives/briefing/test', { method: 'POST', json: {} });
    load();
  });
}

// ---------------------------------------------------------------- démarrage
api('/api/auth/me').then(boot).catch(() => showLogin());
