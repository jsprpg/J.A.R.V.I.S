# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1888 nodes · 4771 edges · 94 communities (62 shown, 32 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 176 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `9eed6e55`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Pont Blender (bridge.py, dans Blender)
- Cerveau de l'assistant + recherche web + onglets
- Panel web (app.js)
- Base de données SQLite (db.py)
- Analyse Gmail en masse : réponses
- Connexions OAuth (Google, Microsoft)
- Application Android (www/app.js)
- Intégrations : base et messageries Meta
- API du serveur : routes (main.py)
- Mises à jour (serveur)
- Rapport des e-mails (maildigest.py)
- Minuteurs et routes des unités (live, code, 3D)
- Onglets du logiciel PC (viewer.js)
- API du serveur : modèles de requêtes
- Client PC : moteur vocal
- Authentification (mot de passe, jetons)
- Intégrations : base et Telegram
- Ollama et catalogue de modèles (llm.py)
- Gestionnaire d'intégrations et appairage mobile
- Installeur Linux (install.sh)
- Voix du serveur : Whisper et synthèse
- Client PC : API de la fenêtre
- Client PC : connexion au serveur
- Visionneuse 3D (three.js)
- Lecture de fichiers : extraction de texte
- Intégration e-mail IMAP/SMTP
- Pont Blender sans écran (serveur)
- Client PC : visionneuse d'onglets
- Lecture de fichiers : embeddings
- Lecture de fichiers : outils de Jarvis
- Gestionnaire d'intégrations
- Lecture de fichiers : découpage et résumés
- Intégration Discord
- Environnement Linux clos (Docker)
- Configuration du serveur (config.py)
- Application Android : dépendances npm
- Intégrations WhatsApp / Instagram
- Client PC : démarrage de l'application
- Client PC : interface de discussion (app.js)
- Rapports journaliers
- Tâches de fond (jobs.py)
- API : intégrations et réglages
- Lecture de fichiers : réglages
- Application Android : tests d'exemple
- Discord : commandes de l'application
- Client PC : lien avec Blender
- Commandes d'administration (jarvis setup/run)
- Studio : interface code & 3D
- Boule animée (client PC)
- Unité de code (projets, exécution, IA de code)
- Intégration Slack
- Boule animée (panel web)
- API : OAuth et webhooks
- Unité 3D (Blender serveur, IA 3D)
- Outils exécutés par le PC (clientlink)
- Cerveau : boucle de réponse
- Intégration webhook générique
- API : suppressions
- Installeur Windows (install.ps1)
- Conversion HTML vers texte
- Intégration Home Assistant
- Détection du matériel (API)
- Application Android : activité principale
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- Fichiers : capacités des modèles
- Mode objectif (travail en continu)
- Client PC : sonnerie des minuteurs
- Client PC : mise à jour automatique
- Détection du matériel et de Blender
- Intégrations : journal Discord
- OAuth Google : requêtes
- Client PC : chemins et réglages
- OAuth : base commune
- Intégration Microsoft
- Client PC : onglets Studio et fichiers
- Gmail en masse : moteur
- Recherche web : réglages
- Client PC : relais HTTP local
- Onglets d'affichage (serveur)
- Lecture de fichiers : traitement
- OAuth Google : corps des messages
- Unité de code : routes de l'API

## God Nodes (most connected - your core abstractions)
1. `Database` - 45 edges
2. `Integration` - 32 edges
3. `VoiceEngine` - 30 edges
4. `Api` - 29 edges
5. `ToolDef` - 26 edges
6. `Field` - 25 edges
7. `JarvisServer` - 22 edges
8. `GoogleIntegration` - 21 edges
9. `extract()` - 21 edges
10. `EmailIntegration` - 20 edges

## Surprising Connections (you probably didn't know these)
- `call_js()` --indirect_call--> `window()`  [INFERRED]
  client/jarvis_client/app.py → server/jarvis_server/maildigest.py
- `Api` --uses--> `UI`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `Api` --uses--> `VoiceEngine`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `VoiceEngine` --uses--> `BlenderLink`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/blender3d.py
- `VoiceEngine` --uses--> `JarvisServer`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/server.py

## Import Cycles
- None detected.

## Communities (94 total, 32 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.17
Nodes (18): routing_hint(), _bing(), _bing_url(), Blocked, _challenge(), _ddg_url(), _duckduckgo(), enabled() (+10 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.07
Nodes (58): api(), barRows(), bindUnitsCard(), bindWebCard(), boot(), checkBlock(), clientBlock(), closeModal() (+50 more)

### Community 4 - "Analyse Gmail en masse : réponses"
Cohesion: 0.15
Nodes (14): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), _line(), _norm() (+6 more)

### Community 5 - "Connexions OAuth (Google, Microsoft)"
Cohesion: 0.22
Nodes (10): access_token(), app_credentials(), _cleanup(), finish(), OAuthError, providers_public(), set_app_credentials(), start() (+2 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.10
Nodes (48): add(), addFiles(), api(), applyAction(), autoGrow(), beep(), blobs, checkServer() (+40 more)

### Community 7 - "Intégrations : base et messageries Meta"
Cohesion: 0.09
Nodes (7): Field, Integration, split_list(), ToolDef, InstagramIntegration, MessengerIntegration, MetaIntegration

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.10
Nodes (31): client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw(), get_config() (+23 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.13
Nodes (24): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+16 more)

### Community 10 - "Rapport des e-mails (maildigest.py)"
Cohesion: 0.13
Nodes (29): boundary(), _cfg(), _classify(), create_draft(), _fallback(), _fmt_when(), _hints(), _is_own_report() (+21 more)

### Community 11 - "Minuteurs et routes des unités (live, code, 3D)"
Cohesion: 0.08
Nodes (50): stop(), AgentIn, _code(), code_chat(), code_chat_stop(), code_create(), code_delete(), code_extras() (+42 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.08
Nodes (29): add_memory(), add_url(), cancel_job(), chat(), chat_continue(), ChatIn, ContinueIn, DraftIn (+21 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.10
Nodes (5): level_of(), read_wav(), UI, VoiceEngine, wav_bytes()

### Community 15 - "Authentification (mot de passe, jetons)"
Cohesion: 0.18
Nodes (11): check_api_token(), check_session(), hash_password(), make_session(), require_auth(), require_panel(), _secret(), _token_hash() (+3 more)

### Community 17 - "Ollama et catalogue de modèles (llm.py)"
Cohesion: 0.17
Nodes (16): _base(), chat(), chat_stream(), create_model(), list_models(), OllamaError, pull_model(), _request() (+8 more)

### Community 18 - "Gestionnaire d'intégrations et appairage mobile"
Cohesion: 0.10
Nodes (12): _clean(), last_tools(), run(), flush(), on_delta(), _short(), _builtin(), _clean_reply() (+4 more)

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.25
Nodes (26): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), install_blender() (+18 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.15
Nodes (18): stt(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model(), _load_stt() (+10 more)

### Community 22 - "Client PC : connexion au serveur"
Cohesion: 0.12
Nodes (3): JarvisServer, ServerError, work()

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "Lecture de fichiers : extraction de texte"
Cohesion: 0.20
Nodes (21): _decode_bytes(), extract(), FileError, _frames(), _from_url(), image_jpeg(), _jpeg(), kind_for() (+13 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.15
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.18
Nodes (3): kind_of(), LocalServer, Viewer

### Community 28 - "Lecture de fichiers : embeddings"
Cohesion: 0.29
Nodes (5): _audio_array(), context_for(), _embed(), _keywords(), search()

### Community 29 - "Lecture de fichiers : outils de Jarvis"
Cohesion: 0.36
Nodes (9): _allowed_folders(), call_tool(), create(), delete(), enqueue(), file_dir(), _in_allowed(), _now() (+1 more)

### Community 31 - "Lecture de fichiers : découpage et résumés"
Cohesion: 0.13
Nodes (20): chunkify(), _complete(), _fmt_t(), _from_video_site(), _group(), _is_video_site(), _list_line(), _loc_range() (+12 more)

### Community 33 - "Environnement Linux clos (Docker)"
Cohesion: 0.12
Nodes (25): background(), build_image(), work(), cfg(), cname(), container_status(), _docker(), docker_bin() (+17 more)

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 37 - "Client PC : démarrage de l'application"
Cohesion: 0.13
Nodes (8): main(), call_js(), on_drop(), on_loaded(), watch_updates(), list_input_devices(), list_local_voices(), _thumb_b64()

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.12
Nodes (8): addMessage(), api(), form, linkify(), openSettings(), orb, rings, setAttachments()

### Community 39 - "Rapports journaliers"
Cohesion: 0.23
Nodes (7): lifespan(), collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 40 - "Tâches de fond (jobs.py)"
Cohesion: 0.19
Nodes (3): Job, JobManager, runner()

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "Lecture de fichiers : réglages"
Cohesion: 0.20
Nodes (8): _cell(), cfg(), _check_public(), _download(), _download_sync(), _ext_from(), _SafeRedirect, _x_xlsx()

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "Commandes d'administration (jarvis setup/run)"
Cohesion: 0.32
Nodes (8): create_api_token(), set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.09
Nodes (49): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, esc(), guard() (+41 more)

### Community 49 - "Unité de code (projets, exécution, IA de code)"
Cohesion: 0.08
Nodes (48): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source() (+40 more)

### Community 52 - "API : OAuth et webhooks"
Cohesion: 0.13
Nodes (12): mobile_info(), mobile_latest(), mobile_pair_code(), no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri() (+4 more)

### Community 53 - "Unité 3D (Blender serveur, IA 3D)"
Cohesion: 0.12
Nodes (17): s3d_chat(), s3d_status(), agent_tools(), ask_agent(), available(), call_tool(), cfg(), _execute() (+9 more)

### Community 54 - "Outils exécutés par le PC (clientlink)"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 55 - "Cerveau : boucle de réponse"
Cohesion: 0.31
Nodes (4): Assistant, _unfinished(), available(), tool_schemas()

### Community 57 - "API : suppressions"
Cohesion: 0.25
Nodes (7): revoke_api_token(), delete_model(), del_integration(), del_token(), delete(), delete_conversation(), delete_file()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 59 - "Conversion HTML vers texte"
Cohesion: 0.16
Nodes (8): _clean(), _drop_menus(), html_to_text(), _HTMLText, _x_epub(), _x_odf(), _x_rtf(), _xml_text()

### Community 61 - "Détection du matériel (API)"
Cohesion: 0.18
Nodes (9): cpu_entry(), recommend_cpu(), create(), CreateModelIn, _hardware(), ModelIn, pull(), select() (+1 more)

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (23): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+15 more)

### Community 75 - "Fichiers : capacités des modèles"
Cohesion: 0.47
Nodes (6): capabilities(), storage(), vision_model(), vision_models(), list_files(), stt_available()

### Community 76 - "Mode objectif (travail en continu)"
Cohesion: 0.25
Nodes (16): busy(), start(), clear(), _goal_block(), load(), _loop(), execute(), note() (+8 more)

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.16
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 79 - "Détection du matériel et de Blender"
Cohesion: 0.17
Nodes (6): find_blender(), _version_key(), detect(), _gpu(), ram_gb(), _run()

### Community 82 - "Client PC : chemins et réglages"
Cohesion: 0.12
Nodes (3): load(), resource_path(), save()

### Community 83 - "OAuth : base commune"
Cohesion: 0.26
Nodes (5): _utc_to_local(), day_range(), fmt_local(), parse_when(), to_utc_naive_iso()

### Community 85 - "Client PC : onglets Studio et fichiers"
Cohesion: 0.18
Nodes (4): embed_for(), _oembed_title(), probe(), _yt_time()

### Community 87 - "Gmail en masse : moteur"
Cohesion: 0.27
Nodes (3): GmailBulk, worker(), RateLimiter

### Community 88 - "Recherche web : réglages"
Cohesion: 0.31
Nodes (6): call_tool(), cfg(), _order(), results_page_url(), run(), search_sync()

### Community 90 - "Onglets d'affichage (serveur)"
Cohesion: 0.52
Nodes (4): call_tool(), _dur(), _seconds(), _youtube_search()

### Community 91 - "Lecture de fichiers : traitement"
Cohesion: 0.33
Nodes (5): assemble(), original(), process(), turn_images(), worker()

### Community 92 - "OAuth Google : corps des messages"
Cohesion: 0.33
Nodes (4): _b64decode(), _body(), one(), html_to_text()

### Community 93 - "Unité de code : routes de l'API"
Cohesion: 0.50
Nodes (3): code_trash(), del_timer(), goal_clear()

## Knowledge Gaps
- **32 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Integration` connect `Intégrations : base et messageries Meta` to `Intégration Discord`, `Intégrations WhatsApp / Instagram`, `Intégrations : journal Discord`, `Intégrations : base et Telegram`, `OAuth Google : requêtes`, `OAuth : base commune`, `Intégration Slack`, `Intégration Google`, `Intégration webhook générique`, `Intégration e-mail IMAP/SMTP`, `Intégration Home Assistant`, `Gestionnaire d'intégrations`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06628621597892889 - nodes in this community are weakly interconnected._
- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `Client PC : API de la fenêtre`, `Client PC : lien avec Blender`, `Client PC : démarrage de l'application`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.07002012072434607 - nodes in this community are weakly interconnected._
- **Why does `DiscordIntegration` connect `Intégration Discord` to `Intégrations : journal Discord`, `Intégrations : base et Telegram`, `Intégrations : base et messageries Meta`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.10034013605442177 - nodes in this community are weakly interconnected._
- **Should `Analyse Gmail en masse : réponses` be split into smaller, more focused modules?**
  _Cohesion score 0.14761904761904762 - nodes in this community are weakly interconnected._