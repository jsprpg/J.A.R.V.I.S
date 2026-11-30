# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1789 nodes · 4416 edges · 79 communities (53 shown, 26 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 170 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e41fd154`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Pont Blender (bridge.py, dans Blender)
- Cerveau de l'assistant + recherche web + onglets
- Panel web (app.js)
- Base de données SQLite (db.py)
- Intégrations Google / Microsoft (OAuth)
- Connexions OAuth (Google, Microsoft)
- Application Android (www/app.js)
- Intégrations : définitions des outils
- API du serveur : routes (main.py)
- Mises à jour (serveur et logiciel PC)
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
- API : téléchargement de modèles Ollama
- Application Android : activité principale
- Canal en direct (bus d'évènements)
- Agents spécialisés (boucle IA + outils)
- API : fichiers et modèles
- Intégrations : classe de base
- Client PC : sonnerie des minuteurs
- API : connexion OAuth collée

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
- `Api` --uses--> `VoiceEngine`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `VoiceEngine` --uses--> `BlenderLink`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/blender3d.py
- `VoiceEngine` --uses--> `JarvisServer`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/server.py
- `VoiceEngine` --uses--> `ServerError`  [INFERRED]
  client/jarvis_client/voice.py → client/jarvis_client/server.py

## Import Cycles
- None detected.

## Communities (79 total, 26 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.11
Nodes (23): routing_hint(), call_tool(), _dur(), _seconds(), _youtube_search(), _bing(), _bing_url(), Blocked (+15 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.07
Nodes (58): api(), barRows(), bindUnitsCard(), bindWebCard(), boot(), checkBlock(), clientBlock(), closeModal() (+50 more)

### Community 4 - "Intégrations Google / Microsoft (OAuth)"
Cohesion: 0.05
Nodes (27): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), GmailBulk, worker() (+19 more)

### Community 5 - "Connexions OAuth (Google, Microsoft)"
Cohesion: 0.24
Nodes (10): access_token(), app_credentials(), _cleanup(), finish(), OAuthError, providers_public(), set_app_credentials(), start() (+2 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.10
Nodes (48): add(), addFiles(), api(), applyAction(), autoGrow(), beep(), blobs, checkServer() (+40 more)

### Community 7 - "Intégrations : définitions des outils"
Cohesion: 0.12
Nodes (5): Field, ToolDef, _b64decode(), _body(), html_to_text()

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.10
Nodes (33): client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw(), get_config() (+25 more)

### Community 9 - "Mises à jour (serveur et logiciel PC)"
Cohesion: 0.06
Nodes (36): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256() (+28 more)

### Community 10 - "Rapport des e-mails (maildigest.py)"
Cohesion: 0.13
Nodes (29): boundary(), _cfg(), _classify(), create_draft(), _fallback(), _fmt_when(), _hints(), _is_own_report() (+21 more)

### Community 11 - "Minuteurs et routes des unités (live, code, 3D)"
Cohesion: 0.06
Nodes (64): busy(), stop(), AgentIn, _code(), code_chat(), code_chat_stop(), code_create(), code_delete() (+56 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.09
Nodes (26): enqueue(), add_memory(), add_url(), cancel_job(), chat(), chat_continue(), ChatIn, ContinueIn (+18 more)

### Community 15 - "Authentification (mot de passe, jetons)"
Cohesion: 0.14
Nodes (11): check_api_token(), check_session(), hash_password(), make_session(), require_auth(), require_panel(), _secret(), _token_hash() (+3 more)

### Community 17 - "Ollama et catalogue de modèles (llm.py)"
Cohesion: 0.23
Nodes (12): _base(), chat(), create_model(), list_models(), OllamaError, pull_model(), _request(), _retry() (+4 more)

### Community 18 - "Gestionnaire d'intégrations et appairage mobile"
Cohesion: 0.17
Nodes (6): _builtin(), load_memories(), save_memories(), del_memory(), _lan_ips(), new_code()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.25
Nodes (25): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), install_blender() (+17 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.16
Nodes (18): tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model(), _load_stt() (+10 more)

### Community 21 - "Client PC : API de la fenêtre"
Cohesion: 0.07
Nodes (4): Api, _web_url(), load(), save()

### Community 22 - "Client PC : connexion au serveur"
Cohesion: 0.11
Nodes (3): JarvisServer, ServerError, work()

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "Lecture de fichiers : extraction de texte"
Cohesion: 0.20
Nodes (19): _clean(), _decode_bytes(), _download(), extract(), _from_url(), html_to_text(), kind_for(), _probe() (+11 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.10
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.09
Nodes (8): embed_for(), _Handler, kind_of(), LocalServer, _oembed_title(), probe(), Viewer, _yt_time()

### Community 28 - "Lecture de fichiers : audio, vidéo, embeddings"
Cohesion: 0.18
Nodes (17): _audio_array(), _cell(), cfg(), _embed(), _fmt_t(), _from_video_site(), _group(), _media() (+9 more)

### Community 29 - "Lecture de fichiers : outils et stockage"
Cohesion: 0.17
Nodes (14): _allowed_folders(), call_tool(), context_for(), create(), delete(), file_dir(), _in_allowed(), _keywords() (+6 more)

### Community 31 - "Lecture de fichiers : découpage et résumés"
Cohesion: 0.12
Nodes (19): assemble(), chunkify(), _complete(), _drop_menus(), _frames(), image_jpeg(), _is_video_site(), _jpeg() (+11 more)

### Community 32 - "Intégration Discord"
Cohesion: 0.26
Nodes (3): _chunks(), DiscordIntegration, on_message()

### Community 33 - "Client PC : micro et voix locales"
Cohesion: 0.20
Nodes (6): level_of(), list_input_devices(), list_local_voices(), read_wav(), _thumb_b64(), wav_bytes()

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations WhatsApp / Meta"
Cohesion: 0.13
Nodes (4): InstagramIntegration, MessengerIntegration, MetaIntegration, WhatsAppIntegration

### Community 37 - "Client PC : démarrage de l'application"
Cohesion: 0.17
Nodes (6): main(), call_js(), on_drop(), on_loaded(), watch_updates(), UI

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.12
Nodes (8): addMessage(), api(), form, linkify(), openSettings(), orb, rings, setAttachments()

### Community 39 - "Rapports journaliers"
Cohesion: 0.18
Nodes (10): lifespan(), collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize(), call_tool() (+2 more)

### Community 40 - "Tâches de fond (jobs.py)"
Cohesion: 0.19
Nodes (3): Job, JobManager, runner()

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "Lecture de liens : téléchargement sécurisé"
Cohesion: 0.22
Nodes (7): _check_public(), _download_sync(), _ext_from(), FileError, _SafeRedirect, _page_text(), one()

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 45 - "Client PC : lien avec Blender"
Cohesion: 0.14
Nodes (4): BlenderLink, find_blender(), _version_key(), resource_path()

### Community 46 - "Commandes d'administration (jarvis setup/run)"
Cohesion: 0.32
Nodes (8): create_api_token(), set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.09
Nodes (45): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, esc(), guard() (+37 more)

### Community 49 - "Unité de code (projets, exécution, IA de code)"
Cohesion: 0.10
Nodes (38): agent_tools(), ask_agent(), _base(), call_tool(), cfg(), CodeError, create_project(), edit() (+30 more)

### Community 52 - "API : OAuth et webhooks"
Cohesion: 0.15
Nodes (11): mobile_info(), mobile_latest(), mobile_pair_code(), no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri() (+3 more)

### Community 53 - "Unité 3D (Blender serveur, IA 3D)"
Cohesion: 0.11
Nodes (18): start(), s3d_file(), s3d_status(), agent_tools(), ask_agent(), available(), call_tool(), cfg() (+10 more)

### Community 54 - "Outils exécutés par le PC (clientlink)"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 55 - "Cerveau : boucle de réponse"
Cohesion: 0.23
Nodes (6): Assistant, _unfinished(), available(), capabilities(), tool_schemas(), turn_images()

### Community 57 - "API : suppressions"
Cohesion: 0.25
Nodes (7): revoke_api_token(), delete_model(), del_integration(), del_token(), delete(), delete_conversation(), delete_file()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 61 - "API : téléchargement de modèles Ollama"
Cohesion: 0.33
Nodes (5): create(), CreateModelIn, ModelIn, pull(), _sse()

### Community 74 - "Agents spécialisés (boucle IA + outils)"
Cohesion: 0.21
Nodes (4): _clean(), run(), _short(), _clean_reply()

### Community 75 - "API : fichiers et modèles"
Cohesion: 0.20
Nodes (10): storage(), cpu_entry(), recommend_cpu(), running_models(), _hardware(), list_files(), models(), select() (+2 more)

### Community 78 - "API : connexion OAuth collée"
Cohesion: 0.50
Nodes (3): oauth_paste(), OAuthPasteIn, parse_pasted_url()

## Knowledge Gaps
- **26 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Database` connect `Base de données SQLite (db.py)` to `Gestionnaire d'intégrations et appairage mobile`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06784260515603799 - nodes in this community are weakly interconnected._
- **Why does `Integration` connect `Intégrations : classe de base` to `Intégration Discord`, `Intégrations WhatsApp / Meta`, `Intégrations Google / Microsoft (OAuth)`, `Intégrations : définitions des outils`, `Authentification (mot de passe, jetons)`, `Intégrations : base et Telegram`, `Gestionnaire d'intégrations et appairage mobile`, `Intégration Slack`, `Intégration webhook générique`, `Intégration e-mail IMAP/SMTP`, `Intégration Home Assistant`, `Gestionnaire d'intégrations`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.11025641025641025 - nodes in this community are weakly interconnected._
- **Why does `Api` connect `Client PC : API de la fenêtre` to `Client PC : micro et voix locales`, `Client PC : démarrage de l'application`, `Mises à jour (serveur et logiciel PC)`, `Client PC : sonnerie des minuteurs`, `Client PC : moteur vocal`, `Client PC : connexion au serveur`, `Client PC : visionneuse d'onglets`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.07002012072434607 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.10034013605442177 - nodes in this community are weakly interconnected._