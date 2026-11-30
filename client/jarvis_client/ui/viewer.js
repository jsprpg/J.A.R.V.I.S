/* Visionneuse à onglets du logiciel : documents, images, vidéos, sons, PDF, pages web, YouTube…
   Ouverte par l'utilisateur (clic, glisser-déposer, bouton +) ou par Jarvis (outil open_tab). */
'use strict';
(() => {
  const $ = (s) => document.querySelector(s);
  const api = () => window.pywebview && window.pywebview.api;
  const SVG = {
    web: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    video: '<rect x="3" y="5" width="14" height="14" rx="2"/><path d="m17 10 4-2v8l-4-2"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
    audio: '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    file: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/>',
    model: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
    sheet: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
    slides: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M12 16v4M8 20h8"/>',
    error: '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>',
    ext: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    win: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/>',
    full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    text: '<path d="M4 6h16M4 12h16M4 18h10"/>',
    eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    ask: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
  };
  const KIND_ICON = { web: 'web', video: 'video', image: 'image', audio: 'audio', pdf: 'file', doc: 'file',
    text: 'file', sheet: 'sheet', slides: 'slides', model: 'model', archive: 'file', file: 'file', error: 'error' };
  const svg = (name) => `<svg viewBox="0 0 24 24">${SVG[name] || SVG.file}</svg>`;
  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  };
  const fmtTime = (s) => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    return (h ? `${h}:${String(m).padStart(2, '0')}` : `${m}`) + ':' + String(s % 60).padStart(2, '0'); };
  const parseTime = (txt) => { const m = /(?:(\d+):)?(\d{1,2}):(\d{2})/.exec(txt || '');
    return m ? (+(m[1] || 0)) * 3600 + (+m[2]) * 60 + (+m[3]) : null; };

  const tabs = [];
  let active = null;
  let seq = 0;
  let jarvisBusy = false;
  const pausedByJarvis = new Set();

  // ---------- ouverture / fermeture ------------------------------------------------------------------
  function provisionalKey(spec) {
    if (spec.path) return 'local:' + String(spec.path).toLowerCase();
    if (spec.file) return 'file:' + spec.file;
    if (spec.url) return 'url:' + spec.url;
    return 'tab:' + (++seq);
  }

  function guessTitle(spec) {
    if (spec.title) return spec.title;
    if (spec.path) return String(spec.path).split(/[\\/]/).pop();
    if (spec.url) { try { return new URL(spec.url).hostname.replace(/^www\./, ''); } catch (e) { return spec.url; } }
    return 'Chargement…';
  }

  function open(spec) {
    spec = { ...spec };
    delete spec.type;
    const pk = provisionalKey(spec);
    const same = tabs.find((t) => t.key === pk || t.pk === pk);
    if (same) { reuse(same, spec); return same; }
    const t = { id: ++seq, pk, key: pk, spec, view: null, title: guessTitle(spec), kind: 'loading', showText: false };
    t.btn = el('div', 'tab loading');
    t.btn.innerHTML = '<span class="tab-ico"><span class="spin"></span></span><span class="tab-title"></span><button class="tab-x" title="Fermer (Ctrl+W)">✕</button>';
    t.btn.querySelector('.tab-title').textContent = t.title;
    t.btn.title = t.title;
    t.btn.onclick = (e) => { if (!e.target.closest('.tab-x')) activate(t); };
    t.btn.onauxclick = (e) => { if (e.button === 1) close(t); };
    t.btn.querySelector('.tab-x').onclick = () => close(t);
    t.pane = el('section', 'pane');
    t.pane.appendChild(loadingBox('Ouverture…'));
    $('#tabs').appendChild(t.btn);
    $('#panes').appendChild(t.pane);
    tabs.push(t);
    layout();
    activate(t);
    load(t, spec);
    return t;
  }

  function load(t, spec) {
    const p = api() ? api().resolve(spec) : Promise.resolve({ mode: 'error', error: 'Logiciel non prêt.' });
    p.then((view) => {
      if (!tabs.includes(t)) return;
      const dup = view.key && tabs.find((x) => x !== t && x.key === view.key);
      if (dup) { close(t); reuse(dup, spec); return; }
      render(t, view);
    }).catch((e) => render(t, { mode: 'error', title: t.title, error: String(e) }));
  }

  // déjà ouvert : on y revient (au bon moment pour une vidéo ; fenêtre rouverte pour un site non intégrable)
  function reuse(t, spec) {
    activate(t);
    if (spec.start) seek(t, spec.start);
    const v = t.view;
    if (v && v.mode === 'web' && v.frame === false && api()) api().open_window(v.url, v.title || '');
  }

  function close(t) {
    if (!t) return;
    stopMedia(t);
    clearTimeout(t.poll);
    pausedByJarvis.delete(t);
    t.btn.remove();
    t.pane.remove();
    const i = tabs.indexOf(t);
    if (i >= 0) tabs.splice(i, 1);
    if (active === t) { active = null; const next = tabs[Math.min(i, tabs.length - 1)]; if (next) activate(next); }
    if (!tabs.length) $('#tab-tools').innerHTML = '';
    layout();
  }

  function closeAll() { [...tabs].forEach(close); }

  function activate(t) {
    active = t;
    for (const x of tabs) {
      x.btn.classList.toggle('active', x === t);
      x.pane.classList.toggle('active', x === t);
    }
    document.body.classList.remove('show-side');
    t.btn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    tools(t);
  }

  function layout() {
    const on = tabs.length > 0;
    const was = document.body.classList.contains('with-tabs');
    document.body.classList.toggle('with-tabs', on);
    $('#viewer').classList.toggle('hidden', !on);
    if (on !== was && api()) api().set_layout(on);
    const log = $('#log');
    if (log) log.scrollTop = log.scrollHeight;
  }

  // ---------- rendu d'un onglet --------------------------------------------------------------------------
  function loadingBox(text) {
    const b = el('div', 'center');
    b.innerHTML = '<span class="spin big"></span>';
    b.appendChild(el('p', 'muted', text));
    return b;
  }

  function setHead(t) {
    const ico = t.btn.querySelector('.tab-ico');
    ico.innerHTML = svg(KIND_ICON[t.view.mode === 'error' ? 'error' : (t.view.kind || 'file')]);
    t.btn.classList.remove('loading');
    t.btn.classList.toggle('err', t.view.mode === 'error');
    t.title = t.view.title || t.title;
    t.btn.querySelector('.tab-title').textContent = t.title;
    t.btn.title = t.title;
  }

  function render(t, view) {
    stopMedia(t);
    t.view = view;
    t.key = view.key || t.key;
    t.media = null;
    t.frame = null;
    setHead(t);
    t.pane.innerHTML = '';
    const hasText = !!(view.summary || view.content);
    const preview = view.mode !== 'doc' && view.mode !== 'error';
    if (preview && !(t.showText && hasText)) t.pane.appendChild(previewOf(t, view));
    else if (view.mode === 'error') t.pane.appendChild(errorBox(t, view));
    else t.pane.appendChild(reader(t, view));
    if (active === t) tools(t);
    // fichier encore en cours de lecture par Jarvis : rafraîchir
    clearTimeout(t.poll);
    if (view.file && view.status && view.status !== 'prêt' && view.status !== 'erreur' && (view.mode === 'doc' || t.showText)) {
      t.poll = setTimeout(() => api().resolve(t.spec).then((v) => tabs.includes(t) && render(t, v)), 2000);
    }
  }

  function previewOf(t, v) {
    const start = +v.start || 0;
    if (v.mode === 'image') {
      const wrap = el('div', 'img-wrap');
      const img = el('img');
      img.src = v.src;
      img.alt = v.title || '';
      img.title = 'Cliquer pour zoomer';
      img.onclick = () => wrap.classList.toggle('zoom');
      img.onerror = () => { wrap.replaceWith(fallback(t, v, 'Image illisible.')); };
      wrap.appendChild(img);
      return wrap;
    }
    if (v.mode === 'video' || v.mode === 'audio') {
      const box = el('div', v.mode === 'video' ? 'media-wrap' : 'media-wrap audio');
      const m = el(v.mode);
      m.controls = true;
      m.preload = 'auto';
      m.src = v.src + (start ? `#t=${start}` : '');
      if (jarvisBusy) t.pendingPlay = true; else m.autoplay = true;
      m.onerror = () => box.replaceWith(fallback(t, v, 'Ce format ne se lit pas dans la fenêtre.'));
      t.media = m;
      if (v.mode === 'audio') {
        const ico = el('div', 'audio-ico');
        ico.innerHTML = svg('audio');
        box.appendChild(ico);
        box.appendChild(el('div', 'audio-title', v.title));
      }
      box.appendChild(m);
      if (v.mode === 'audio' && (v.summary || v.content)) box.appendChild(reader(t, v, true));
      return box;
    }
    if (v.mode === 'pdf') {
      const f = el('iframe', 'frame');
      f.src = v.src + (v.page ? `#page=${v.page}` : '');
      t.frame = f;
      return f;
    }
    if (v.mode === 'embed') return embed(t, v);
    if (v.mode === 'model') {
      const host = el('div', 'model-host');
      const go = () => { if (tabs.includes(t) && host.isConnected) t.model3d = window.Jarvis3D.mount(host, v.src, v.ext); };
      if (window.Jarvis3D) setTimeout(go, 0); else window.addEventListener('jarvis3d-ready', go, { once: true });
      return host;
    }
    if (v.mode === 'web') {
      if (v.frame === false) return blocked(t, v);
      const f = el('iframe', 'frame web');
      f.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox allow-presentation');
      f.setAttribute('allow', 'autoplay; fullscreen; encrypted-media; picture-in-picture; clipboard-write');
      f.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
      f.src = v.url + (v.page ? `#page=${v.page}` : '');
      t.frame = f;
      return f;
    }
    if (v.mode === 'text') {
      const pre = el('pre', 'code', 'Chargement…');
      fetch(v.src).then((r) => r.arrayBuffer()).then((buf) => {
        const bytes = new Uint8Array(buf.slice(0, 3_000_000));
        let txt;
        try { txt = new TextDecoder('utf-8', { fatal: true }).decode(bytes); }
        catch (e) { txt = new TextDecoder('windows-1252').decode(bytes); }
        pre.textContent = txt + (buf.byteLength > 3_000_000 ? '\n\n[… fichier tronqué à 3 Mo]' : '');
      }).catch((e) => { pre.textContent = `Lecture impossible : ${e}`; });
      return pre;
    }
    return reader(t, v);
  }

  function embed(t, v) {
    const e = v.embed;
    const auto = jarvisBusy ? 0 : 1;
    if (jarvisBusy) t.pendingPlay = true;
    const start = +v.start || 0;
    let src = '';
    if (e.provider === 'youtube') {
      src = `https://www.youtube.com/embed/${encodeURIComponent(e.id)}?enablejsapi=1&rel=0&playsinline=1&autoplay=${auto}` +
        `&start=${start}&origin=${encodeURIComponent(location.origin)}`;
    } else if (e.provider === 'vimeo') {
      src = `https://player.vimeo.com/video/${encodeURIComponent(e.id)}?autoplay=${auto}${start ? `#t=${start}s` : ''}`;
    } else if (e.provider === 'dailymotion') {
      src = `https://www.dailymotion.com/embed/video/${encodeURIComponent(e.id)}?autoplay=${auto}&start=${start}`;
    } else if (e.provider === 'tiktok') {
      src = `https://www.tiktok.com/embed/v2/${encodeURIComponent(e.id)}`;
    }
    const f = el('iframe', 'frame embed');
    f.setAttribute('allow', 'autoplay; encrypted-media; fullscreen; picture-in-picture; clipboard-write');
    f.setAttribute('allowfullscreen', '');
    f.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    f.src = src;
    t.frame = f;
    t.provider = e.provider;
    if (e.provider === 'youtube') {
      f.onload = () => { try { f.contentWindow.postMessage(JSON.stringify({ event: 'listening', id: t.id, channel: 'widget' }), '*'); } catch (err) { /* */ } };
    }
    return f;
  }

  function blocked(t, v) {
    const box = el('div', 'center card-msg');
    box.innerHTML = svg('web');
    box.appendChild(el('h3', '', v.title || v.url));
    box.appendChild(el('p', 'muted', 'Ce site refuse de s’afficher dans un onglet intégré : il est ouvert dans une fenêtre séparée.'));
    box.appendChild(el('p', 'small url', v.url));
    const row = el('div', 'row-btns');
    row.appendChild(button('Ouvrir dans une fenêtre', 'win', () => api().open_window(v.url, v.title || '')));
    row.appendChild(button('Ouvrir dans le navigateur', 'ext', () => api().open_browser(v.url)));
    box.appendChild(row);
    if (!t.windowOpened && api()) { t.windowOpened = true; api().open_window(v.url, v.title || ''); }
    return box;
  }

  function fallback(t, v, msg) {
    const box = el('div', 'fallback');
    const head = el('div', 'center card-msg');
    head.innerHTML = svg(KIND_ICON[v.kind] || 'file');
    head.appendChild(el('p', 'muted', msg));
    const row = el('div', 'row-btns');
    if (v.external) row.appendChild(button('Ouvrir avec Windows', 'ext', () => openExternal(t)));
    head.appendChild(row);
    box.appendChild(head);
    if (v.summary || v.content) box.appendChild(reader(t, v, true));
    t.media = null;
    return box;
  }

  function errorBox(t, v) {
    const box = el('div', 'center card-msg');
    box.innerHTML = svg('error');
    box.appendChild(el('p', '', v.error || 'Impossible d’afficher ceci.'));
    const row = el('div', 'row-btns');
    row.appendChild(button('Réessayer', null, () => { t.pane.innerHTML = ''; t.pane.appendChild(loadingBox('Ouverture…')); load(t, t.spec); }));
    if (t.spec.url) row.appendChild(button('Ouvrir dans le navigateur', 'ext', () => api().open_browser(t.spec.url)));
    box.appendChild(row);
    return box;
  }

  // lecteur de texte : résumé + contenu extrait par Jarvis (titres, tableaux, pages, horodatages cliquables)
  function reader(t, v, inline) {
    const box = el('div', inline ? 'reader inline' : 'reader');
    if (v.web_url) {
      const n = el('p', 'note', 'Ce site refuse l’affichage intégré : voici le texte lu par Jarvis. ');
      const a = el('a', '', 'Ouvrir la page dans une fenêtre');
      a.href = '#';
      a.onclick = (e) => { e.preventDefault(); api().open_window(v.web_url, v.title || ''); };
      n.appendChild(a);
      box.appendChild(n);
    }
    if (v.note) box.appendChild(el('p', 'note', v.note));
    if (v.askable && v.path) box.appendChild(button('Demander à Jarvis de le lire', 'ask', () => askAbout(t)));
    if (v.status && v.status !== 'prêt') {
      const st = el('div', 'status-line');
      st.innerHTML = '<span class="spin"></span>';
      st.appendChild(el('span', '', v.status === 'erreur' ? (v.detail || 'erreur de lecture')
        : `Jarvis lit le fichier… ${Math.round((v.progress || 0) * 100)} % ${v.detail ? '· ' + v.detail : ''}`));
      if (v.status === 'erreur') st.querySelector('.spin').remove();
      box.appendChild(st);
    }
    if (!inline) {
      const h = el('div', 'reader-head');
      h.appendChild(el('h2', '', v.title || ''));
      const sub = [v.kind_label, v.meta_line].filter(Boolean).join(' · ');
      if (sub) h.appendChild(el('div', 'muted small', sub));
      box.appendChild(h);
    }
    const squash = (s) => String(s || '').replace(/\s+/g, '');
    const summaryIsContent = v.content && squash(v.content).includes(squash(v.summary).slice(0, 300));
    if (v.summary && !summaryIsContent) {
      const d = el('details', 'summary');
      d.open = !inline || !v.content;
      d.appendChild(el('summary', '', 'Résumé de Jarvis'));
      d.appendChild(el('div', 'summary-body', v.summary));
      box.appendChild(d);
    }
    if (v.content) {
      const body = el('div', 'doc');
      renderContent(body, v.content, t);
      box.appendChild(body);
      if (v.truncated) {
        box.appendChild(button('Afficher tout le document', null, () => {
          t.spec = { ...t.spec, full: true };
          api().resolve(t.spec).then((nv) => tabs.includes(t) && render(t, nv));
        }));
      }
    } else if (!v.summary && v.status === 'prêt' && !v.note) {
      box.appendChild(el('p', 'muted', 'Aucun texte n’a été extrait de ce fichier.'));
    }
    return box;
  }

  function renderContent(body, content, t) {
    const lines = String(content).slice(0, 600000).split('\n');
    let para = [];
    let table = null;
    const flushPara = () => { if (para.length) { body.appendChild(el('p', '', para.join('\n'))); para = []; } };
    const flushTable = () => { if (table) { body.appendChild(table.wrap); table = null; } };
    for (const raw of lines) {
      const line = raw.replace(/\s+$/, '');
      const loc = /^\[([^\]]{1,80})\]$/.exec(line);
      if (loc) {
        flushPara(); flushTable();
        const tag = el('div', 'loc', loc[1]);
        const secs = parseTime(loc[1]);
        if (secs !== null && (t.view.mode === 'video' || t.view.mode === 'audio' || t.view.mode === 'embed')) {
          tag.classList.add('seek');
          tag.title = 'Aller à ce moment';
          tag.onclick = () => seek(t, secs);
        }
        body.appendChild(tag);
        continue;
      }
      if (/^#{1,3} /.test(line)) {
        flushPara(); flushTable();
        body.appendChild(el(line.startsWith('# ') ? 'h2' : 'h3', '', line.replace(/^#+ /, '')));
        continue;
      }
      if (line.includes(' | ')) {
        flushPara();
        if (!table) { table = { wrap: el('div', 'table-wrap'), tbl: el('table') }; table.wrap.appendChild(table.tbl); }
        const tr = el('tr');
        for (const cell of line.split(' | ')) tr.appendChild(el(table.tbl.rows.length ? 'td' : 'th', '', cell));
        table.tbl.appendChild(tr);
        continue;
      }
      flushTable();
      if (!line.trim()) { flushPara(); continue; }
      para.push(line);
    }
    flushPara(); flushTable();
  }

  // ---------- barre d'outils de l'onglet actif ------------------------------------------------------------
  function button(label, icon, fn, title) {
    const b = el('button', 'btn small-btn');
    b.type = 'button';
    if (icon) b.innerHTML = svg(icon);
    b.appendChild(document.createTextNode(label));
    if (title) b.title = title;
    b.onclick = fn;
    return b;
  }

  function tools(t) {
    const bar = $('#tab-tools');
    bar.innerHTML = '';
    const v = t && t.view;
    if (!v) return;
    const tool = (icon, title, fn, on) => {
      const b = el('button', 'icon-btn' + (on ? ' on' : ''));
      b.innerHTML = svg(icon);
      b.title = title;
      b.onclick = fn;
      bar.appendChild(b);
    };
    const hasText = !!(v.summary || v.content);
    if (hasText && v.mode !== 'doc' && v.mode !== 'error') {
      tool(t.showText ? 'eye' : 'text', t.showText ? 'Revenir à l’aperçu' : 'Texte lu par Jarvis (résumé, transcription)',
        () => { t.showText = !t.showText; render(t, t.view); }, t.showText);
    }
    if (v.path || v.file) tool('ask', 'Demander à Jarvis à propos de ce fichier', () => askAbout(t));
    if (v.external) tool('ext', 'Ouvrir avec l’application Windows', () => openExternal(t));
    const url = v.web_url || v.url;
    if (url && /^https?:/i.test(url)) {
      tool('win', 'Ouvrir dans une fenêtre séparée', () => api().open_window(url, v.title || ''));
      tool('web', 'Ouvrir dans le navigateur', () => api().open_browser(url));
    }
    if (v.mode !== 'error') tool('full', 'Plein écran', () => { if (t.pane.requestFullscreen) t.pane.requestFullscreen(); });
  }

  function openExternal(t) {
    api().open_external(t.key).then((r) => { if (r && !r.ok && window.jarvis) window.jarvis.showError(r.message); });
  }

  function askAbout(t) {
    const v = t.view || {};
    if (v.path) api().attach_path(v.path);
    else if (v.file) api().attach_file_id(v.file, v.title || '');
    const input = $('#text');
    document.body.classList.add('show-side');
    if (input) input.focus();
  }

  // ---------- lecture : se placer à un moment, pause pendant que Jarvis écoute / parle ----------------------
  function ytCommand(t, func, args) {
    if (t.frame && t.frame.contentWindow) {
      t.frame.contentWindow.postMessage(JSON.stringify({ event: 'command', func, args: args || [] }), '*');
    }
  }

  function seek(t, secs) {
    secs = +secs || 0;
    if (t.showText) { t.showText = false; render(t, t.view); }
    activate(t);
    if (t.media) {
      const go = () => { t.media.currentTime = secs; if (!jarvisBusy) t.media.play().catch(() => {}); };
      if (t.media.readyState >= 1) go(); else t.media.addEventListener('loadedmetadata', go, { once: true });
    } else if (t.provider === 'youtube') {
      ytCommand(t, 'seekTo', [secs, true]);
      if (!jarvisBusy) ytCommand(t, 'playVideo');
    } else if (t.view && t.view.embed) {
      t.view = { ...t.view, start: secs };
      render(t, t.view);
    }
  }

  function isPlaying(t) {
    if (t.media) return !t.media.paused && !t.media.ended;
    if (t.provider === 'youtube') return t.ytState === 1 || t.ytState === 3;
    return false;
  }

  function pause(t) {
    if (t.media) t.media.pause();
    else if (t.provider === 'youtube') ytCommand(t, 'pauseVideo');
    else if (t.provider === 'vimeo' && t.frame) t.frame.contentWindow.postMessage(JSON.stringify({ method: 'pause' }), '*');
  }

  function play(t) {
    if (t.media) t.media.play().catch(() => {});
    else if (t.provider === 'youtube') ytCommand(t, 'playVideo');
    else if (t.provider === 'vimeo' && t.frame) t.frame.contentWindow.postMessage(JSON.stringify({ method: 'play' }), '*');
  }

  function stopMedia(t) {
    if (t.model3d) { try { t.model3d.dispose(); } catch (e) { /* */ } t.model3d = null; }
    if (t.media) { try { t.media.pause(); t.media.removeAttribute('src'); t.media.load(); } catch (e) { /* */ } }
  }

  function onJarvisState(state) {
    if (state === 'wake' || state === 'listening' || state === 'speaking') {
      for (const t of tabs) if (isPlaying(t)) { pause(t); pausedByJarvis.add(t); }
    }
    jarvisBusy = state !== 'idle' && state !== 'error';
    if (!jarvisBusy) {
      for (const t of tabs) {
        if (pausedByJarvis.has(t) || t.pendingPlay) { t.pendingPlay = false; play(t); }
      }
      pausedByJarvis.clear();
    }
  }

  window.addEventListener('message', (e) => {
    if (!/^https:\/\/(www\.)?youtube(-nocookie)?\.com$/.test(e.origin)) return;
    let d;
    try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data; } catch (err) { return; }
    const t = tabs.find((x) => x.frame && x.frame.contentWindow === e.source);
    if (!t || !d) return;
    if (d.event === 'onStateChange') t.ytState = d.info;
    if (d.event === 'infoDelivery' && d.info && 'playerState' in d.info) t.ytState = d.info.playerState;
  });

  // ---------- commandes : bouton +, raccourcis, glisser-déposer ----------------------------------------------
  const looksLikeUrl = (v) => /^https?:\/\//i.test(v) || /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(v);
  $('#tab-new').onclick = () => {
    const o = $('#opener');
    o.classList.toggle('hidden');
    if (!o.classList.contains('hidden')) $('#opener-input').focus();
  };
  $('#opener-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const v = $('#opener-input').value.trim();
    if (!v) return;
    $('#opener-input').value = '';
    $('#opener').classList.add('hidden');
    if (looksLikeUrl(v)) open({ url: /^https?:/i.test(v) ? v : 'https://' + v });
    else if (api()) api().send_text(`Affiche dans un onglet : ${v}`);   // Jarvis cherche (YouTube, fichiers reçus…)
  });
  $('#opener-file').onclick = () => {
    $('#opener').classList.add('hidden');
    api().pick_files().then((paths) => (paths || []).forEach((p) => open({ path: p })));
  };
  $('#opener-code').onclick = () => { $('#opener').classList.add('hidden'); open({ studio: 'code', title: 'Studio code' }); };
  $('#opener-3d').onclick = () => { $('#opener').classList.add('hidden'); open({ studio: '3d', title: 'Studio 3D' }); };
  $('#tab-back').onclick = () => document.body.classList.toggle('show-side');
  document.addEventListener('keydown', (e) => {
    if (!tabs.length) return;
    if (e.ctrlKey && (e.key === 'w' || e.key === 'W')) { e.preventDefault(); close(active); }
    if (e.ctrlKey && e.key === 'Tab') {
      e.preventDefault();
      const i = tabs.indexOf(active);
      activate(tabs[(i + (e.shiftKey ? tabs.length - 1 : 1)) % tabs.length]);
    }
    if (e.key === 'Escape') $('#opener').classList.add('hidden');
  });

  window.jarvisViewer = {
    open, close: () => close(active), closeAll, onJarvisState,
    count: () => tabs.length,
  };
  Object.assign(window.jarvis, {
    applyActions(actions) {
      for (const a of actions || []) {
        if (a.type === 'open') open(a);
        else if (a.type === 'launch') { if (api()) api().open_link(a.url, a.fallback || ''); if (a.label) window.jarvis.showToast && window.jarvis.showToast('↗ ' + a.label); }
        else if (a.type === 'close') { if (a.which === 'all') closeAll(); else close(active); }
      }
    },
    openPaths(paths) { (paths || []).forEach((p) => open({ path: p })); },
    openTab(spec) { open(spec); },
  });
})();
