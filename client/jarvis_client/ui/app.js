/* Interface du client PC : reçoit les évènements du moteur vocal Python. */
'use strict';
const $ = (s) => document.querySelector(s);
const orb = new JarvisOrb($('#orb'), { particles: 110 });
let toastTimer = 0;
let hasAttachments = false;

window.jarvis = {
  setState(state, label) {
    orb.setState(state);
    $('#state').textContent = label || '';
    if (window.jarvisViewer) window.jarvisViewer.onJarvisState(state);   // pause des vidéos pendant l'écoute
  },
  setLevel(v) { orb.setLevel(v); },
  addMessage(role, text, meta, links) {
    const el = document.createElement('div');
    el.className = `msg ${role}`;
    linkify(el, text);
    if (meta) { const m = document.createElement('span'); m.className = 'meta'; m.textContent = meta; el.appendChild(m); }
    if (links && links.length) {
      const row = document.createElement('div');
      row.className = 'msg-links';
      for (const l of links) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'msg-link';
        b.textContent = '▸ ' + l.label;
        b.title = 'Afficher dans un onglet';
        b.onclick = () => window.jarvisViewer && window.jarvisViewer.open(l.spec);
        row.appendChild(b);
      }
      el.appendChild(row);
    }
    const log = $('#log');
    log.appendChild(el);
    while (log.children.length > 40) log.firstChild.remove();
    log.scrollTop = log.scrollHeight;
  },
  setStatus(info) {
    $('#dot').className = 'dot ' + (info.online ? 'on' : 'off');
    if (info.online) {
      $('#name').textContent = (info.name || 'Jarvis').toUpperCase();
      $('#model').textContent = `${info.model || ''}${info.wake ? ' · « Hey Jarvis » actif' : ''}`;
    } else {
      $('#model').textContent = 'hors ligne';
      if (info.error) jarvis.showError(info.error);
    }
  },
  setAttachments(items) {
    const bar = $('#attach-bar');
    hasAttachments = items.some((a) => a.id);
    bar.classList.toggle('hidden', !items.length);
    bar.innerHTML = '';
    for (const a of items) {
      const chip = document.createElement('div');
      chip.className = 'chip' + (a.status === 'prêt' ? ' ok' : '') + (a.status === 'erreur' ? ' err' : '');
      const state = a.error || (a.status === 'envoi' ? 'envoi…' : a.status === 'prêt' ? 'lu · prêt'
        : a.status === 'erreur' ? (a.detail || 'erreur') : a.status === 'en attente' ? 'en attente'
        : `lecture ${Math.round((a.progress || 0) * 100)} %`);
      chip.innerHTML = '<div class="chip-text"><b></b><small></small></div><button type="button" title="Retirer">✕</button>';
      chip.querySelector('b').textContent = a.name;
      if (a.path || a.id) {
        chip.querySelector('.chip-text').classList.add('openable');
        chip.querySelector('.chip-text').title = 'Afficher dans un onglet';
        chip.querySelector('.chip-text').onclick = () => window.jarvisViewer &&
          window.jarvisViewer.open(a.path ? { path: a.path } : { file: a.id, title: a.name });
      }
      chip.querySelector('small').textContent = state;
      chip.querySelector('button').onclick = () => api() && api().detach(a.key);
      bar.appendChild(chip);
    }
  },
  showUpdate(info) {
    const l = info.latest || {};
    $('#update-text').textContent = `Nouvelle version du logiciel : ${l.version || ''} (${String(l.commit || '').slice(0, 7)})`;
    $('#update-go').disabled = false;
    $('#update-bar').classList.remove('hidden');
  },
  updateProgress(p, msg) {
    const bar = $('#update-bar');
    bar.classList.remove('hidden');
    if (p < 0) { $('#update-text').textContent = msg; $('#update-go').disabled = false; return; }
    $('#update-go').disabled = true;
    $('#update-text').textContent = msg || `Téléchargement de la mise à jour… ${Math.round(p * 100)} %`;
  },
  showError(text) {
    const t = $('#toast');
    t.textContent = text;
    t.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.add('hidden'), 7000);
  },
  showToast(text) { jarvis.showError(text); },
};

const api = () => window.pywebview && window.pywebview.api;

// liens dans les messages : un clic les ouvre dans un onglet du logiciel
function linkify(node, text) {
  const re = /\bhttps?:\/\/[^\s<>"«»]+[^\s<>"«».,;:!?)\]]/g;
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) node.appendChild(document.createTextNode(text.slice(last, m.index)));
    const a = document.createElement('a');
    a.href = '#';
    a.textContent = m[0];
    const url = m[0];
    a.onclick = (e) => { e.preventDefault(); window.jarvisViewer && window.jarvisViewer.open({ url }); };
    node.appendChild(a);
    last = m.index + m[0].length;
  }
  if (last < text.length) node.appendChild(document.createTextNode(text.slice(last)));
}

$('#orb').addEventListener('click', () => api() && api().press());
document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && document.activeElement === document.body) { e.preventDefault(); api() && api().press(); }
  if (e.key === 'Escape') $('#sheet').classList.add('hidden');
  if ((e.ctrlKey && (e.key === 'o' || e.key === 'O')) && window.jarvisViewer) { e.preventDefault(); $('#tab-new').click(); }
});
$('#toast').addEventListener('click', () => $('#toast').classList.add('hidden'));
$('#composer').addEventListener('submit', (e) => {
  e.preventDefault();
  const v = $('#text').value.trim();
  if ((v || hasAttachments) && api()) { api().send_text(v); $('#text').value = ''; }
});
$('#btn-attach').onclick = () => api() && api().attach_files();
// le dépôt est géré côté Python (chemin complet) : ici on autorise simplement le glisser-déposer
// sur la zone des onglets : le fichier s'affiche ; ailleurs : il est joint au prochain message
document.addEventListener('dragover', (e) => {
  e.preventDefault();
  const zone = e.target.closest && e.target.closest('#viewer') ? 'viewer' : 'chat';
  document.body.dataset.dropzone = zone;
  document.body.classList.add('dropping');
  document.body.classList.toggle('drop-viewer', zone === 'viewer');
});
document.addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('dropping', 'drop-viewer'); });
document.addEventListener('drop', () => document.body.classList.remove('dropping', 'drop-viewer'));
$('#btn-panel').onclick = () => api() && api().open_panel();
$('#btn-studio-code').onclick = () => window.jarvisViewer && window.jarvisViewer.open({ studio: 'code', title: 'Studio code' });
$('#btn-studio-3d').onclick = () => window.jarvisViewer && window.jarvisViewer.open({ studio: '3d', title: 'Studio 3D' });

// ---- minuteurs : bandeau de sonnerie (le carillon et la voix viennent du logiciel)
const rings = {};
Object.assign(window.jarvis, {
  timerRing(ev) {
    const el = document.createElement('div');
    el.className = 'ring-box';
    el.innerHTML = '<div class="ring-ico">⏰</div><div class="ring-text"><b></b><span></span></div><button class="btn small" data-s>+5 min</button><button class="btn small primary" data-x>Arrêter</button>';
    el.querySelector('b').textContent = ev.label || 'Minuteur';
    el.querySelector('span').textContent = ev.say || (ev.task ? 'Jarvis exécute la consigne programmée…' : '');
    el.querySelector('[data-x]').onclick = () => { api() && api().timer_action(ev.id, 'stop'); jarvis.timerStopped(ev.id); };
    el.querySelector('[data-s]').onclick = () => { api() && api().timer_action(ev.id, 'snooze'); jarvis.timerStopped(ev.id); };
    document.body.appendChild(el);
    rings[ev.id] = el;
  },
  timerResult(ev) {
    const el = rings[ev.id];
    if (el) el.querySelector('span').textContent = ev.say;
    jarvis.addMessage('assistant', `${ev.label} : ${ev.say}`, 'consigne programmée');
  },
  timerStopped(id) { const el = rings[id]; if (el) { el.remove(); delete rings[id]; } },
});
// ---- accord de l'utilisateur avant de modifier ses fichiers (renommer, déplacer, Corbeille)
const confirms = {};
Object.assign(window.jarvis, {
  askConfirm(id, question, detail) {
    const el = document.createElement('div');
    el.className = 'confirm';
    el.innerHTML = '<div class="confirm-box" role="alertdialog" aria-modal="true"><h3>Jarvis demande votre accord</h3>' +
      '<p class="confirm-q"></p><p class="confirm-d"></p><div class="confirm-actions">' +
      '<button type="button" class="btn" data-no>Annuler</button>' +
      '<button type="button" class="btn primary" data-yes>Confirmer</button></div></div>';
    el.querySelector('.confirm-q').textContent = question;
    el.querySelector('.confirm-d').textContent = detail || '';
    const answer = (ok) => { api() && api().confirm_answer(id, ok); jarvis.closeConfirm(id); };
    el.querySelector('[data-yes]').onclick = () => answer(true);
    el.querySelector('[data-no]').onclick = () => answer(false);
    el.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); answer(false); } });
    document.body.appendChild(el);
    confirms[id] = el;
    el.querySelector('[data-no]').focus();             // Entrée par réflexe = Annuler, jamais Confirmer
  },
  closeConfirm(id) { const el = confirms[id]; if (el) { el.remove(); delete confirms[id]; } },
});
$('#update-go').onclick = () => { $('#update-go').disabled = true; jarvis.updateProgress(0, 'Téléchargement de la mise à jour…'); api().install_update(); };
$('#update-close').onclick = () => $('#update-bar').classList.add('hidden');
$('#update-check').onclick = async () => {
  $('#update-result').textContent = '…';
  const r = await api().check_update();
  const cur = r.current || {};
  const here = `version ${cur.version || '?'}${cur.commit ? ' (' + cur.commit.slice(0, 7) + ')' : ''}`;
  if (r.error) $('#update-result').textContent = `${here} — ${r.error}`;
  else if (r.available) { $('#update-result').textContent = `${here} — nouvelle version disponible`; jarvis.showUpdate(r); }
  else if (!r.frozen) $('#update-result').textContent = `${here} — mode développement (git pull)`;
  else $('#update-result').textContent = `${here} — à jour`;
};

// ---------- réglages
const form = $('#settings-form');
async function openSettings() {
  const { settings, devices, voices, version, blender } = await api().get_settings();
  $('#devices').innerHTML = '<option value="default">Périphérique par défaut</option>' +
    devices.map((d) => `<option value="${d.index}">${d.name.replace(/</g, '&lt;')}</option>`).join('');
  $('#voices').innerHTML = '<option value="">Automatique (française)</option>' +
    voices.map((v) => `<option>${v.replace(/</g, '&lt;')}</option>`).join('');
  for (const el of form.elements) {
    if (!el.name || !(el.name in settings)) continue;
    const v = settings[el.name];
    if (el.type === 'checkbox') el.checked = !!v;
    else el.value = v === null || v === undefined ? (el.name === 'input_device' ? 'default' : '') : v;
  }
  $('#thr-v').textContent = settings.wake_threshold;
  $('#rate-v').textContent = settings.local_rate;
  $('#version').textContent = `Client Jarvis ${version}`;
  $('#blender-found').textContent = blender ? `(trouvé : ${blender})` : '(Blender introuvable : installez-le depuis blender.org)';
  $('#test-result').textContent = '';
  $('#sheet').classList.remove('hidden');
}
function readForm() {
  const out = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    out[el.name] = el.type === 'checkbox' ? el.checked : el.value;
  }
  return out;
}
form.wake_threshold.oninput = (e) => ($('#thr-v').textContent = e.target.value);
form.local_rate.oninput = (e) => ($('#rate-v').textContent = e.target.value);
$('#btn-settings').onclick = openSettings;
$('#close-settings').onclick = () => $('#sheet').classList.add('hidden');
$('#test-conn').onclick = async () => {
  $('#test-result').textContent = '…';
  const r = await api().test_connection(form.server_url.value.trim(), form.token.value.trim());
  $('#test-result').textContent = r.message;
  $('#test-result').style.color = r.ok ? '#86efac' : '#fca5a5';
};
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const data = readForm();
  data.server_url = data.server_url.trim().replace(/\/+$/, '');
  data.token = data.token.trim();
  await api().save_settings(data);
  $('#sheet').classList.add('hidden');
});

window.addEventListener('pywebviewready', async () => {
  const { settings } = await api().get_settings();
  if (!settings.token) openSettings();
});
