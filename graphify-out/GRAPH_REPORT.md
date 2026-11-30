# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1443 nodes · 3467 edges · 74 communities (44 shown, 30 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 144 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `d2afc294`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Pont Blender (bridge.py, dans Blender)
- Cerveau de l'assistant + recherche web + onglets
- Panel web (app.js)
- Base de données SQLite (db.py)
- Intégrations Google / Microsoft (OAuth)
- OAuth, outils côté PC, appairage mobile
- Application Android (www/app.js)
- Intégrations : définitions et Instagram/Messenger
- API du serveur : routes (main.py)
- Mises à jour en un clic (updater.py)
- Rapport des e-mails (maildigest.py)
- Analyse Gmail en masse
- Onglets du logiciel PC (viewer.js)
- API du serveur : modèles de requêtes
- Client PC : moteur vocal
- Authentification (mot de passe, jetons)
- Intégrations : base et Telegram
- Ollama et catalogue de modèles (llm.py)
- Client PC : réglages et recherche de Blender
- Installeur Linux (install.sh)
- Voix du serveur : Whisper et synthèse
- Client PC : API de la fenêtre
- Client PC : connexion au serveur
- Visionneuse 3D (three.js)
- Lecture de fichiers : extraction de texte
- Intégration e-mail IMAP/SMTP
- Client PC : mise à jour automatique
- Client PC : visionneuse de liens
- Lecture de fichiers : audio, vidéo, embeddings
- Lecture de fichiers : outils et stockage
- Gestionnaire d'intégrations
- Lecture de fichiers : découpage et résumés
- Intégration Discord
- Client PC : micro et voix locales
- Configuration du serveur (config.py)
- Application Android : dépendances npm
- Intégrations WhatsApp / Meta
- Client PC : démarrage de l'application
- Client PC : interface de discussion (app.js)
- Rapports journaliers
- Tâches de fond (jobs.py)
- API : intégrations et réglages
- Lecture de liens : téléchargement sécurisé
- Application Android : tests d'exemple
- Discord : commandes de l'application
- Client PC : lien avec Blender
- Commandes d'administration (jarvis setup/run)
- Détection du matériel (CPU/GPU/RAM)
- Boule animée (client PC)
- Client PC : serveur local de l'interface
- Intégration Slack
- Boule animée (panel web)
- API : OAuth et webhooks
- Client PC : relais HTTP local
- Client PC : pièces jointes
- Fichiers : vision et stockage
- Intégration webhook générique
- API : suppressions
- Installeur Windows (install.ps1)
- Conversion HTML vers texte
- Intégration Home Assistant
- API : téléchargement de modèles Ollama
- Application Android : activité principale

## God Nodes (most connected - your core abstractions)
1. `Database` - 45 edges
2. `Integration` - 32 edges
3. `VoiceEngine` - 29 edges
4. `Api` - 27 edges
5. `ToolDef` - 26 edges
6. `Field` - 25 edges
7. `JarvisServer` - 22 edges
8. `GoogleIntegration` - 21 edges
9. `extract()` - 21 edges
10. `EmailIntegration` - 20 edges

## Surprising Connections (you probably didn't know these)
- `call_js()` --indirect_call--> `window()`  [INFERRED]
  client/jarvis_client/app.py → server/jarvis_server/maildigest.py
- `GoogleIntegration` --uses--> `GmailBulk`  [INFERRED]
  server/jarvis_server/integrations/google.py → server/jarvis_server/integrations/gmail_bulk.py
- `Api` --uses--> `UI`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `Api` --uses--> `VoiceEngine`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `VoiceEngine` --uses--> `BlenderLink`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/blender3d.py

## Import Cycles
- None detected.

## Communities (74 total, 30 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (49): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+41 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.07
Nodes (37): Assistant, _builtin(), _clean_reply(), load_memories(), routing_hint(), save_memories(), _unfinished(), available() (+29 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.08
Nodes (51): api(), barRows(), bindWebCard(), boot(), checkBlock(), clientBlock(), closeModal(), confirmUpdate() (+43 more)

### Community 4 - "Intégrations Google / Microsoft (OAuth)"
Cohesion: 0.08
Nodes (13): _b64decode(), _body(), GoogleIntegration, one(), MicrosoftIntegration, _sender(), _utc_to_local(), day_range() (+5 more)

### Community 5 - "OAuth, outils côté PC, appairage mobile"
Cohesion: 0.07
Nodes (26): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+18 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.10
Nodes (44): add(), addFiles(), api(), applyAction(), autoGrow(), blobs, checkServer(), checkUpdate() (+36 more)

### Community 7 - "Intégrations : définitions et Instagram/Messenger"
Cohesion: 0.08
Nodes (4): Field, ToolDef, InstagramIntegration, MessengerIntegration

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.09
Nodes (29): client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw(), get_config() (+21 more)

### Community 9 - "Mises à jour en un clic (updater.py)"
Cohesion: 0.12
Nodes (26): update_info(), update_status(), check(), _check_sync(), _clean_url(), client_local(), _download(), _git() (+18 more)

### Community 10 - "Rapport des e-mails (maildigest.py)"
Cohesion: 0.14
Nodes (28): boundary(), _cfg(), _classify(), _fallback(), _fmt_when(), _hints(), _is_own_report(), _llm_batch() (+20 more)

### Community 11 - "Analyse Gmail en masse"
Cohesion: 0.11
Nodes (17): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), GmailBulk, worker() (+9 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.08
Nodes (27): create_draft(), cancel_job(), chat_continue(), ContinueIn, DraftIn, LoginIn, logout(), maildigest_draft() (+19 more)

### Community 15 - "Authentification (mot de passe, jetons)"
Cohesion: 0.14
Nodes (12): check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel(), _secret() (+4 more)

### Community 16 - "Intégrations : base et Telegram"
Cohesion: 0.15
Nodes (3): Integration, split_list(), TelegramIntegration

### Community 17 - "Ollama et catalogue de modèles (llm.py)"
Cohesion: 0.15
Nodes (19): _base(), chat(), cpu_entry(), create_model(), list_models(), OllamaError, pull_model(), recommend_cpu() (+11 more)

### Community 18 - "Client PC : réglages et recherche de Blender"
Cohesion: 0.11
Nodes (5): find_blender(), _version_key(), load(), resource_path(), save()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.25
Nodes (24): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), install_ollama() (+16 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.16
Nodes (18): tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model(), _load_stt() (+10 more)

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "Lecture de fichiers : extraction de texte"
Cohesion: 0.17
Nodes (21): _clean(), _decode_bytes(), _drop_menus(), extract(), _frames(), html_to_text(), image_jpeg(), _jpeg() (+13 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.15
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Client PC : mise à jour automatique"
Cohesion: 0.16
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 27 - "Client PC : visionneuse de liens"
Cohesion: 0.16
Nodes (6): embed_for(), kind_of(), _oembed_title(), probe(), Viewer, _yt_time()

### Community 28 - "Lecture de fichiers : audio, vidéo, embeddings"
Cohesion: 0.19
Nodes (16): _audio_array(), _cell(), cfg(), _embed(), _fmt_t(), _from_video_site(), _group(), _media() (+8 more)

### Community 29 - "Lecture de fichiers : outils et stockage"
Cohesion: 0.15
Nodes (19): _allowed_folders(), call_tool(), context_for(), create(), delete(), enqueue(), file_dir(), _in_allowed() (+11 more)

### Community 31 - "Lecture de fichiers : découpage et résumés"
Cohesion: 0.18
Nodes (13): assemble(), chunkify(), _complete(), _loc_range(), _meta_line(), original(), process(), _split() (+5 more)

### Community 32 - "Intégration Discord"
Cohesion: 0.22
Nodes (3): _chunks(), DiscordIntegration, on_message()

### Community 33 - "Client PC : micro et voix locales"
Cohesion: 0.20
Nodes (6): level_of(), list_input_devices(), list_local_voices(), read_wav(), _thumb_b64(), wav_bytes()

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 37 - "Client PC : démarrage de l'application"
Cohesion: 0.20
Nodes (5): main(), call_js(), on_drop(), on_loaded(), watch_updates()

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.16
Nodes (7): addMessage(), api(), form, linkify(), openSettings(), orb, setAttachments()

### Community 39 - "Rapports journaliers"
Cohesion: 0.21
Nodes (6): collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 40 - "Tâches de fond (jobs.py)"
Cohesion: 0.19
Nodes (3): Job, JobManager, runner()

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (12): put(), trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app() (+4 more)

### Community 42 - "Lecture de liens : téléchargement sécurisé"
Cohesion: 0.18
Nodes (9): _check_public(), _download(), _download_sync(), _ext_from(), FileError, _from_url(), _is_video_site(), kind_for() (+1 more)

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "Commandes d'administration (jarvis setup/run)"
Cohesion: 0.29
Nodes (7): set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 47 - "Détection du matériel (CPU/GPU/RAM)"
Cohesion: 0.29
Nodes (4): detect(), _gpu(), ram_gb(), _run()

### Community 52 - "API : OAuth et webhooks"
Cohesion: 0.28
Nodes (6): no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri(), webhook()

### Community 55 - "Fichiers : vision et stockage"
Cohesion: 0.22
Nodes (7): capabilities(), storage(), turn_images(), vision_models(), list_files(), stt(), stt_available()

### Community 57 - "API : suppressions"
Cohesion: 0.25
Nodes (7): revoke_api_token(), delete_model(), del_integration(), del_token(), delete(), delete_conversation(), delete_file()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 61 - "API : téléchargement de modèles Ollama"
Cohesion: 0.33
Nodes (5): create(), CreateModelIn, ModelIn, pull(), _sse()

## Knowledge Gaps
- **30 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `JarvisServer` connect `Client PC : connexion au serveur` to `Client PC : micro et voix locales`, `Client PC : démarrage de l'application`, `Client PC : moteur vocal`, `Client PC : réglages et recherche de Blender`, `Client PC : API de la fenêtre`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `VoiceEngine` (e.g. with `Api` and `BlenderLink`) actually correct?**
  _`VoiceEngine` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06558118498417007 - nodes in this community are weakly interconnected._
- **Why does `Integration` connect `Intégrations : base et Telegram` to `Intégration Discord`, `Intégrations WhatsApp / Meta`, `Intégrations Google / Microsoft (OAuth)`, `Intégrations : définitions et Instagram/Messenger`, `Authentification (mot de passe, jetons)`, `Intégration Slack`, `Intégration webhook générique`, `Intégration e-mail IMAP/SMTP`, `Intégration Home Assistant`, `Gestionnaire d'intégrations`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.07219662058371736 - nodes in this community are weakly interconnected._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.07680491551459294 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.0899854862119013 - nodes in this community are weakly interconnected._