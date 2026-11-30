# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- 106 files · ~153,979 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 23 file(s) not represented in the graph (top: .xml 10, (none) 6, .onnx 4)

## Summary
- 2229 nodes · 5505 edges · 96 communities (67 shown, 29 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 213 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `74eef132`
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
- app.py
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
- integrations/__init__.py
- Gestionnaire d'intégrations
- test_flux.py
- Integration
- Environnement Linux clos (Docker)
- Assistant
- Application Android : dépendances npm
- Intégrations Meta (Instagram, Messenger)
- voice.py
- Client PC : interface de discussion (app.js)
- steps
- DiscordIntegration
- API : intégrations et réglages
- asyncio
- JarvisAppsPlugin.java
- Discord : commandes de l'application
- Client PC : lien avec Blender
- run
- Studio : interface code & 3D
- Boule animée (client PC)
- Unité de code (projets, exécution, IA de code)
- Intégration Slack
- Boule animée (panel web)
- mobile.py
- studio3d.py
- Outils exécutés par le PC (clientlink)
- json
- _st
- delete
- Installeur Windows (install.ps1)
- oauth_common.py
- Intégration Home Assistant
- _hardware
- MainActivity.java
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- test_vitesse.py
- goalmode.py
- Client PC : sonnerie des minuteurs
- Client PC : mise à jour automatique
- GoogleIntegration
- CodeUnit
- Unit3D
- _Handler
- WebhookIntegration
- .request
- display.py
- cfg
- jarvis_server/__init__.py
- GmailBulk
- apps.py
- Request
- _Speaker
- google.py
- fakes
- chat_stream

## God Nodes (most connected - your core abstractions)
1. `Database` - 46 edges
2. `VoiceEngine` - 33 edges
3. `Integration` - 32 edges
4. `Api` - 30 edges
5. `ToolDef` - 26 edges
6. `Field` - 25 edges
7. `JarvisServer` - 24 edges
8. `extract()` - 21 edges
9. `GoogleIntegration` - 21 edges
10. `DiscordIntegration` - 20 edges

## Surprising Connections (you probably didn't know these)
- `call_js()` --indirect_call--> `window()`  [INFERRED]
  client/jarvis_client/app.py → server/jarvis_server/maildigest.py
- `Api` --uses--> `JarvisServer`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/server.py
- `Api` --uses--> `ServerError`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/server.py
- `Api` --uses--> `TimerWatch`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/timerwatch.py
- `Api` --uses--> `Viewer`  [INFERRED]
  client/jarvis_client/app.py → client/jarvis_client/viewer.py

## Import Cycles
- 2-file cycle: `server/jarvis_server/codeunit.py -> server/jarvis_server/goalmode.py -> server/jarvis_server/codeunit.py`
- 2-file cycle: `server/jarvis_server/goalmode.py -> server/jarvis_server/studio3d.py -> server/jarvis_server/goalmode.py`

## Communities (96 total, 29 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.17
Nodes (14): _bing(), _bing_url(), Blocked, _challenge(), _ddg_url(), _duckduckgo(), enabled(), _get() (+6 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.07
Nodes (61): api(), barRows(), bindUnitsCard(), bindWebCard(), boot(), checkBlock(), clientBlock(), closeModal() (+53 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.06
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "Analyse Gmail en masse : réponses"
Cohesion: 0.17
Nodes (14): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), _line(), _norm() (+6 more)

### Community 5 - "Connexions OAuth (Google, Microsoft)"
Cohesion: 0.21
Nodes (11): access_token(), app_credentials(), _cleanup(), finish(), OAuthError, parse_pasted_url(), providers_public(), set_app_credentials() (+3 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.08
Nodes (60): add(), addFiles(), api(), applyAction(), autoGrow(), beep(), blobs, checkServer() (+52 more)

### Community 7 - "integrations/__init__.py"
Cohesion: 0.12
Nodes (12): check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel(), _secret() (+4 more)

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.10
Nodes (29): client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw(), get_config() (+21 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.09
Nodes (30): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+22 more)

### Community 10 - "Rapport des e-mails (maildigest.py)"
Cohesion: 0.13
Nodes (29): boundary(), _cfg(), _classify(), create_draft(), _fallback(), _fmt_when(), _hints(), _is_own_report() (+21 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.07
Nodes (58): stop(), AgentIn, _code(), code_chat(), code_chat_stop(), code_create(), code_delete(), code_extras() (+50 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.07
Nodes (31): add_memory(), add_url(), cancel_job(), chat_continue(), chat_result(), ContinueIn, DraftIn, LoginIn (+23 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.10
Nodes (3): UI, VoiceEngine, run()

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.35
Nodes (7): set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "fastpath.py"
Cohesion: 0.13
Nodes (12): answer(), _count(), _failed(), _full(), _mode(), _norm(), _result(), test_appli_introuvable() (+4 more)

### Community 17 - "llm.py"
Cohesion: 0.15
Nodes (21): _base(), chat(), chat_stream(), cpu_entry(), create_model(), delete_model(), list_models(), OllamaError (+13 more)

### Community 18 - "app.py"
Cohesion: 0.10
Nodes (8): main(), call_js(), on_drop(), on_loaded(), watch_updates(), find_blender(), _version_key(), resource_path()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.25
Nodes (26): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), install_blender() (+18 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.09
Nodes (19): Config, _deep_merge(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model() (+11 more)

### Community 21 - "Client PC : API de la fenêtre"
Cohesion: 0.06
Nodes (4): Api, _web_url(), load(), save()

### Community 22 - "Client PC : connexion au serveur"
Cohesion: 0.11
Nodes (3): JarvisServer, ServerError, work()

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "files.py"
Cohesion: 0.05
Nodes (84): _allowed_folders(), assemble(), _audio_array(), call_tool(), capabilities(), _cell(), cfg(), _check_public() (+76 more)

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
Cohesion: 0.15
Nodes (12): call(), find_app(), installed_apps(), list_apps(), media(), _norm(), open_app(), open_link() (+4 more)

### Community 31 - "test_flux.py"
Cohesion: 0.10
Nodes (14): close_session(), deliver(), open_session(), SentenceSplitter, speakable(), lines(), split(), test_flux_avec_outil_de_l_appareil() (+6 more)

### Community 32 - "Integration"
Cohesion: 0.11
Nodes (3): Integration, split_list(), TelegramIntegration

### Community 33 - "Environnement Linux clos (Docker)"
Cohesion: 0.12
Nodes (25): background(), build_image(), work(), cfg(), cname(), container_status(), _docker(), docker_bin() (+17 more)

### Community 34 - "Assistant"
Cohesion: 0.15
Nodes (4): Assistant, available(), test_consignes_stables_dans_le_temps(), test_historique_par_blocs()

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations Meta (Instagram, Messenger)"
Cohesion: 0.13
Nodes (4): InstagramIntegration, MessengerIntegration, MetaIntegration, WhatsAppIntegration

### Community 37 - "voice.py"
Cohesion: 0.20
Nodes (6): level_of(), list_input_devices(), list_local_voices(), read_wav(), _thumb_b64(), wav_bytes()

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.12
Nodes (8): addMessage(), api(), form, linkify(), openSettings(), orb, rings, setAttachments()

### Community 39 - "steps"
Cohesion: 0.11
Nodes (17): jobs, serveur, name, on, pull_request, push, branches, runs-on (+9 more)

### Community 40 - "DiscordIntegration"
Cohesion: 0.26
Nodes (3): _chunks(), DiscordIntegration, on_message()

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "asyncio"
Cohesion: 0.24
Nodes (8): report_generate(), ReportIn, collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 43 - "JarvisAppsPlugin.java"
Cohesion: 0.08
Nodes (4): ExampleInstrumentedTest, JarvisAppsPlugin, App, ExampleUnitTest

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "run"
Cohesion: 0.20
Nodes (6): _clean(), run(), flush(), on_delta(), _short(), _clean_reply()

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.08
Nodes (55): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, codeCol, esc() (+47 more)

### Community 49 - "Unité de code (projets, exécution, IA de code)"
Cohesion: 0.08
Nodes (47): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source() (+39 more)

### Community 52 - "mobile.py"
Cohesion: 0.23
Nodes (7): mobile_info(), mobile_latest(), mobile_pair_code(), apk_info(), _lan_ips(), new_code(), server_urls()

### Community 53 - "studio3d.py"
Cohesion: 0.06
Nodes (49): go(), s3d_status(), _as_obj(), build(), _f(), _front_matter(), part(), r_arbre() (+41 more)

### Community 54 - "Outils exécutés par le PC (clientlink)"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 55 - "json"
Cohesion: 0.20
Nodes (9): _builtin(), _live_get(), _live_put(), load_memories(), routing_hint(), save_memories(), _unfinished(), chat_ctx() (+1 more)

### Community 56 - "_st"
Cohesion: 0.17
Nodes (11): base_ctx(), context_for(), last_client_tools(), last_source(), remember_source(), reset_contexts(), _save_state(), speed_summary() (+3 more)

### Community 57 - "delete"
Cohesion: 0.29
Nodes (6): revoke_api_token(), del_integration(), del_token(), delete(), delete_conversation(), delete_file()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 59 - "oauth_common.py"
Cohesion: 0.23
Nodes (5): _utc_to_local(), day_range(), fmt_local(), parse_when(), to_utc_naive_iso()

### Community 61 - "_hardware"
Cohesion: 0.22
Nodes (7): create(), CreateModelIn, _hardware(), ModelIn, pull(), select(), _sse()

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (23): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+15 more)

### Community 75 - "test_vitesse.py"
Cohesion: 0.15
Nodes (8): light_select(), _bad_tool_call(), light_mode(), profile(), test_appel_outil_illisible(), test_mode_leger(), test_outils_communs_en_premier(), test_profil_modele()

### Community 76 - "goalmode.py"
Cohesion: 0.18
Nodes (19): busy(), last_tools(), start(), clear(), _goal_block(), load(), _loop(), execute() (+11 more)

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.18
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 85 - "display.py"
Cohesion: 0.33
Nodes (6): embed_for(), _yt_time(), call_tool(), _dur(), _seconds(), _youtube_search()

### Community 86 - "cfg"
Cohesion: 0.24
Nodes (8): call_tool(), cfg(), _order(), _read_pages(), one(), results_page_url(), run(), search_sync()

### Community 87 - "jarvis_server/__init__.py"
Cohesion: 0.24
Nodes (5): run(), test_appel_et_messages_prepares(), test_duree_invalide(), test_durees(), test_itineraire()

### Community 88 - "GmailBulk"
Cohesion: 0.27
Nodes (3): GmailBulk, worker(), RateLimiter

### Community 89 - "apps.py"
Cohesion: 0.33
Nodes (6): available(), build(), call_tool(), _digits(), _yt_first(), test_appareil_seulement()

### Community 90 - "Request"
Cohesion: 0.28
Nodes (6): no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri(), webhook()

### Community 92 - "google.py"
Cohesion: 0.28
Nodes (4): _b64decode(), _body(), one(), html_to_text()

### Community 95 - "chat_stream"
Cohesion: 0.50
Nodes (3): chat(), chat_stream(), ChatIn

## Knowledge Gaps
- **29 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `JarvisServer` connect `Client PC : connexion au serveur` to `app.py`, `voice.py`, `Client PC : API de la fenêtre`, `Client PC : moteur vocal`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06628621597892889 - nodes in this community are weakly interconnected._
- **Why does `DiscordIntegration` connect `DiscordIntegration` to `Integration`, `integrations/__init__.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.06522522522522523 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.060764587525150904 - nodes in this community are weakly interconnected._
- **Should `Application Android (www/app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.07688492063492064 - nodes in this community are weakly interconnected._
- **Should `integrations/__init__.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12413793103448276 - nodes in this community are weakly interconnected._