# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- 98 files · ~149,940 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 23 file(s) not represented in the graph (top: .xml 10, (none) 6, .onnx 4)

## Summary
- 2086 nodes · 5249 edges · 83 communities (57 shown, 26 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 195 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `79fd553d`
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
- integrations/__init__.py
- API du serveur : routes (main.py)
- Mises à jour (serveur)
- Rapport des e-mails (maildigest.py)
- Routes des unités (live, minuteurs, code, 3D)
- Onglets du logiciel PC (viewer.js)
- API du serveur : modèles de requêtes
- Client PC : moteur vocal
- jarvis_server/__main__.py
- fastpath.py
- llm.py
- typing
- Installeur Linux (install.sh)
- Voix du serveur : Whisper et synthèse
- Client PC : API de la fenêtre
- Client PC : connexion au serveur
- Visionneuse 3D (three.js)
- files.py
- Intégration e-mail IMAP/SMTP
- Pont Blender sans écran (serveur)
- Client PC : visionneuse d'onglets
- devicectl.py
- Integration
- Gestionnaire d'intégrations
- Intégration Discord
- Environnement Linux clos (Docker)
- Configuration du serveur (config.py)
- Application Android : dépendances npm
- Intégrations Meta (Instagram, Messenger)
- Client PC : interface de discussion (app.js)
- API : intégrations et réglages
- asyncio
- JarvisAppsPlugin.java
- Discord : commandes de l'application
- Client PC : lien avec Blender
- agents.py
- Studio : interface code & 3D
- Boule animée (client PC)
- Unité de code (projets, exécution, IA de code)
- Intégration Slack
- Boule animée (panel web)
- Request
- studio3d.py
- Outils exécutés par le PC (clientlink)
- assistant.py
- Routes des unités : actions
- delete
- Installeur Windows (install.ps1)
- Intégration Home Assistant
- _hardware
- MainActivity.java
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- list_files
- goalmode.py
- Client PC : sonnerie des minuteurs
- Client PC : mise à jour automatique
- CodeUnit
- Unit3D
- _Handler
- WebhookIntegration
- .request
- display.py
- Routes des unités : modèles de requêtes
- API : connexion OAuth collée

## God Nodes (most connected - your core abstractions)
1. `Database` - 46 edges
2. `Integration` - 32 edges
3. `VoiceEngine` - 30 edges
4. `Api` - 30 edges
5. `ToolDef` - 26 edges
6. `Field` - 25 edges
7. `JarvisServer` - 22 edges
8. `GoogleIntegration` - 21 edges
9. `extract()` - 21 edges
10. `esc()` - 20 edges

## Surprising Connections (you probably didn't know these)
- `call_js()` --indirect_call--> `window()`  [INFERRED]
  client/jarvis_client/app.py → server/jarvis_server/maildigest.py
- `_st()` --indirect_call--> `_state()`  [INFERRED]
  server/jarvis_server/llm.py → server/jarvis_server/sandbox.py
- `_save_state()` --indirect_call--> `_state()`  [INFERRED]
  server/jarvis_server/llm.py → server/jarvis_server/sandbox.py
- `Api` --uses--> `UI`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py
- `Api` --uses--> `VoiceEngine`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/voice.py

## Import Cycles
- 2-file cycle: `server/jarvis_server/codeunit.py -> server/jarvis_server/goalmode.py -> server/jarvis_server/codeunit.py`
- 2-file cycle: `server/jarvis_server/goalmode.py -> server/jarvis_server/studio3d.py -> server/jarvis_server/goalmode.py`

## Communities (83 total, 26 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.12
Nodes (25): embed_for(), _yt_time(), _bing(), _bing_url(), Blocked, call_tool(), cfg(), _challenge() (+17 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.07
Nodes (58): api(), barRows(), bindUnitsCard(), bindWebCard(), boot(), checkBlock(), clientBlock(), closeModal() (+50 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.07
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "Analyse Gmail en masse : réponses"
Cohesion: 0.11
Nodes (17): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), GmailBulk, worker() (+9 more)

### Community 5 - "Connexions OAuth (Google, Microsoft)"
Cohesion: 0.21
Nodes (11): check_code(), access_token(), app_credentials(), _cleanup(), finish(), OAuthError, providers_public(), set_app_credentials() (+3 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.09
Nodes (54): add(), addFiles(), api(), applyAction(), autoGrow(), beep(), blobs, checkServer() (+46 more)

### Community 7 - "integrations/__init__.py"
Cohesion: 0.09
Nodes (14): check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel(), _secret() (+6 more)

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.10
Nodes (32): client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw(), get_config() (+24 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.12
Nodes (24): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+16 more)

### Community 10 - "Rapport des e-mails (maildigest.py)"
Cohesion: 0.13
Nodes (29): boundary(), _cfg(), _classify(), create_draft(), _fallback(), _fmt_when(), _hints(), _is_own_report() (+21 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.11
Nodes (28): _code(), code_create(), code_extras(), code_file(), code_graph_build(), code_history(), code_photo(), code_run() (+20 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.09
Nodes (26): add_memory(), add_url(), cancel_job(), chat(), chat_continue(), ChatIn, ContinueIn, DraftIn (+18 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.09
Nodes (6): level_of(), read_wav(), _thumb_b64(), UI, VoiceEngine, wav_bytes()

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.35
Nodes (7): set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "fastpath.py"
Cohesion: 0.14
Nodes (12): available(), build(), call_tool(), _digits(), _yt_first(), answer(), _count(), _failed() (+4 more)

### Community 17 - "llm.py"
Cohesion: 0.09
Nodes (31): _bad_tool_call(), _base(), base_ctx(), chat(), chat_stream(), context_for(), cpu_entry(), create_model() (+23 more)

### Community 18 - "typing"
Cohesion: 0.09
Nodes (7): find_blender(), _version_key(), relaunch(), resource_path(), list_input_devices(), list_local_voices(), _lan_ips()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.25
Nodes (26): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), install_blender() (+18 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.16
Nodes (18): tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model(), _load_stt() (+10 more)

### Community 21 - "Client PC : API de la fenêtre"
Cohesion: 0.07
Nodes (4): Api, _web_url(), load(), save()

### Community 22 - "Client PC : connexion au serveur"
Cohesion: 0.12
Nodes (3): JarvisServer, ServerError, work()

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "files.py"
Cohesion: 0.05
Nodes (80): _allowed_folders(), assemble(), _audio_array(), call_tool(), capabilities(), _cell(), cfg(), _check_public() (+72 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.10
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.14
Nodes (5): kind_of(), LocalServer, _oembed_title(), probe(), Viewer

### Community 28 - "devicectl.py"
Cohesion: 0.14
Nodes (12): call(), find_app(), installed_apps(), list_apps(), media(), _norm(), open_app(), open_link() (+4 more)

### Community 32 - "Intégration Discord"
Cohesion: 0.14
Nodes (4): _chunks(), DiscordIntegration, on_message(), TelegramIntegration

### Community 33 - "Environnement Linux clos (Docker)"
Cohesion: 0.12
Nodes (25): background(), build_image(), work(), cfg(), cname(), container_status(), _docker(), docker_bin() (+17 more)

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations Meta (Instagram, Messenger)"
Cohesion: 0.11
Nodes (4): InstagramIntegration, MessengerIntegration, MetaIntegration, WhatsAppIntegration

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.12
Nodes (8): addMessage(), api(), form, linkify(), openSettings(), orb, rings, setAttachments()

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "asyncio"
Cohesion: 0.24
Nodes (6): collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 43 - "JarvisAppsPlugin.java"
Cohesion: 0.08
Nodes (4): ExampleInstrumentedTest, JarvisAppsPlugin, App, ExampleUnitTest

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "agents.py"
Cohesion: 0.13
Nodes (9): busy(), _clean(), last_tools(), run(), flush(), on_delta(), _short(), start() (+1 more)

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.08
Nodes (55): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, codeCol, esc() (+47 more)

### Community 49 - "Unité de code (projets, exécution, IA de code)"
Cohesion: 0.08
Nodes (48): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source() (+40 more)

### Community 52 - "Request"
Cohesion: 0.14
Nodes (12): mobile_info(), mobile_latest(), mobile_pair_code(), no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri() (+4 more)

### Community 53 - "studio3d.py"
Cohesion: 0.06
Nodes (49): go(), s3d_status(), _as_obj(), build(), _f(), _front_matter(), part(), r_arbre() (+41 more)

### Community 54 - "Outils exécutés par le PC (clientlink)"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 55 - "assistant.py"
Cohesion: 0.10
Nodes (15): Assistant, _builtin(), _clean_reply(), light_select(), _live_get(), _live_put(), load_memories(), routing_hint() (+7 more)

### Community 56 - "Routes des unités : actions"
Cohesion: 0.12
Nodes (20): stop(), AgentIn, code_chat(), code_chat_stop(), code_delete(), code_mkdir(), code_run_stop(), goal_note() (+12 more)

### Community 57 - "delete"
Cohesion: 0.29
Nodes (6): revoke_api_token(), del_integration(), del_token(), delete(), delete_conversation(), delete_file()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 61 - "_hardware"
Cohesion: 0.22
Nodes (7): create(), CreateModelIn, _hardware(), ModelIn, pull(), select(), _sse()

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (23): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+15 more)

### Community 75 - "list_files"
Cohesion: 0.33
Nodes (5): storage(), list_files(), status(), stt(), stt_available()

### Community 76 - "goalmode.py"
Cohesion: 0.42
Nodes (13): clear(), _goal_block(), load(), _loop(), execute(), note(), _path(), pause() (+5 more)

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.12
Nodes (12): work(), main(), call_js(), on_drop(), on_loaded(), watch_updates(), build_info(), compare() (+4 more)

### Community 84 - ".request"
Cohesion: 0.08
Nodes (13): _b64decode(), _body(), GoogleIntegration, one(), MicrosoftIntegration, _sender(), _utc_to_local(), day_range() (+5 more)

### Community 85 - "display.py"
Cohesion: 0.52
Nodes (4): call_tool(), _dur(), _seconds(), _youtube_search()

### Community 86 - "Routes des unités : modèles de requêtes"
Cohesion: 0.17
Nodes (10): code_move(), MoveIn, new_timer(), pause_timer(), PauseIn, s3d_file_action(), S3DFileIn, snooze_timer() (+2 more)

### Community 90 - "API : connexion OAuth collée"
Cohesion: 0.50
Nodes (3): oauth_paste(), OAuthPasteIn, parse_pasted_url()

## Knowledge Gaps
- **26 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `Client PC : lien avec Blender`, `Client PC : mise à jour automatique`, `typing`, `Client PC : API de la fenêtre`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06628621597892889 - nodes in this community are weakly interconnected._
- **Why does `Api` connect `Client PC : API de la fenêtre` to `Client PC : sonnerie des minuteurs`, `Client PC : mise à jour automatique`, `Client PC : moteur vocal`, `typing`, `Client PC : connexion au serveur`, `Client PC : visionneuse d'onglets`?**
  _High betweenness centrality (0.026) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.11806543385490754 - nodes in this community are weakly interconnected._
- **Why does `DiscordIntegration` connect `Intégration Discord` to `Integration`, `integrations/__init__.py`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.07002012072434607 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.06944444444444445 - nodes in this community are weakly interconnected._