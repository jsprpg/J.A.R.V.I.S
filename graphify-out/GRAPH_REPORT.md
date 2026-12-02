# Graph Report - J.A.R.V.I.S  (2026-12-02)

## Corpus Check
- 135 files · ~204,126 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 28 file(s) not represented in the graph (top: .xml 12, .onnx 7, (none) 6)

## Summary
- 3163 nodes · 7936 edges · 132 communities (92 shown, 40 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 275 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4d0d991b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Pont Blender (bridge.py, dans Blender)
- Cerveau de l'assistant + recherche web + onglets
- Panel web (app.js)
- Base de données SQLite (db.py)
- answer
- oauth.py
- Application Android (www/app.js)
- integrations/__init__.py
- API du serveur : routes (main.py)
- Mises à jour (serveur)
- maildigest.py
- Routes des unités (live, minuteurs, code, 3D)
- Onglets du logiciel PC (viewer.js)
- API du serveur : modèles de requêtes
- Client PC : moteur vocal
- jarvis_server/__main__.py
- re
- llm.py
- sys
- Installeur Linux (install.sh)
- Voix du serveur : Whisper et synthèse
- Client PC : API de la fenêtre
- Client PC : connexion au serveur
- Visionneuse 3D (three.js)
- files.py
- Intégration e-mail IMAP/SMTP
- Pont Blender sans écran (serveur)
- Client PC : visionneuse d'onglets
- os
- fileops.py
- Gestionnaire d'intégrations
- test_flux.py
- TelegramIntegration
- cfg
- Application Android : dépendances npm
- Intégrations Meta (Instagram, Messenger)
- test_voix.py
- Client PC : interface de discussion (app.js)
- steps
- test_appareil.py
- API : intégrations et réglages
- JarvisControlService
- JarvisAppsPlugin
- Discord : commandes de l'application
- Client PC : lien avec Blender
- run
- Studio : interface code & 3D
- Boule animée (client PC)
- codeunit.py
- Intégration Slack
- Boule animée (panel web)
- sandbox.py
- studio3d.py
- backup.py
- memauto.py
- JarvisWakeService
- delete
- Installeur Windows (install.ps1)
- JarvisLiveService
- Intégration Home Assistant
- _hardware
- MainActivity.java
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- assistant.py
- goalmode.py
- app.py
- Client PC : mise à jour automatique
- approvals.py
- CodeUnit
- Unit3D
- _Handler
- WebhookIntegration
- .request
- asyncio
- browser.py
- db.py
- devicectl.py
- test_outils.py
- Request
- _Speaker
- test_navigateur.py
- test_fastpath.py
- time
- _do
- Engine
- json
- Proxy
- engine
- call_tool
- conftest.py
- ExampleInstrumentedTest.java
- com.getcapacitor.PluginCall
- Path
- FakeUser32
- meteo.py
- call_tool
- JarvisPhonePlugin
- voice.py
- enter_engaging
- _check_public
- cfg
- clientlink.py
- DiscordIntegration
- oauth_common.py
- Config
- codegraph.py
- create
- Integration
- GoogleIntegration
- GmailBulk
- capabilities
- google.py
- _from_url
- _matcher
- save_settings

## God Nodes (most connected - your core abstractions)
1. `Database` - 46 edges
2. `JarvisControlService` - 38 edges
3. `VoiceEngine` - 36 edges
4. `Integration` - 32 edges
5. `Api` - 31 edges
6. `JarvisAssistPlugin` - 27 edges
7. `esc()` - 27 edges
8. `JarvisLiveService` - 26 edges
9. `answer()` - 26 edges
10. `ToolDef` - 26 edges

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
- 2-file cycle: `server/jarvis_server/approvals.py -> server/jarvis_server/browser.py -> server/jarvis_server/approvals.py`
- 2-file cycle: `server/jarvis_server/approvals.py -> server/jarvis_server/goalmode.py -> server/jarvis_server/approvals.py`

## Communities (132 total, 40 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.07
Nodes (34): embed_for(), probe(), _yt_time(), available(), build(), call_tool(), _digits(), _yt_first() (+26 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.06
Nodes (71): api(), barRows(), bindBrowserCard(), bindInitiativesCard(), bindUnitsCard(), bindWebCard(), boot(), checkBlock() (+63 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.07
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "answer"
Cohesion: 0.15
Nodes (14): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), _line(), _norm() (+6 more)

### Community 5 - "oauth.py"
Cohesion: 0.18
Nodes (13): oauth_paste(), OAuthPasteIn, access_token(), app_credentials(), _cleanup(), finish(), OAuthError, parse_pasted_url() (+5 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.07
Nodes (71): add(), addFiles(), api(), applyAction(), assist(), autoGrow(), beep(), blobs (+63 more)

### Community 7 - "integrations/__init__.py"
Cohesion: 0.15
Nodes (3): Field, ToolDef, MetaIntegration

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.08
Nodes (37): browser_status(), client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw() (+29 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.13
Nodes (24): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+16 more)

### Community 10 - "maildigest.py"
Cohesion: 0.05
Nodes (63): _agenda(), briefing(), cfg(), compose(), _days(), deadlines(), _deadlines_text(), due() (+55 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.07
Nodes (56): stop(), AgentIn, _code(), code_chat(), code_chat_stop(), code_create(), code_delete(), code_extras() (+48 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.07
Nodes (30): deliver(), create_draft(), agents_stop_all(), approval_decide(), cancel_job(), chat(), chat_continue(), chat_result() (+22 more)

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.35
Nodes (7): set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "re"
Cohesion: 0.09
Nodes (21): answer(), _calc(), _count(), _dur_text(), _eval(), _expr(), _failed(), _full() (+13 more)

### Community 17 - "llm.py"
Cohesion: 0.05
Nodes (41): Assistant, _live_get(), _live_put(), _unfinished(), available(), _bad_tool_call(), _base(), base_ctx() (+33 more)

### Community 18 - "sys"
Cohesion: 0.15
Nodes (3): load(), resource_path(), save()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.22
Nodes (32): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), https_only() (+24 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.16
Nodes (18): tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model(), _load_stt() (+10 more)

### Community 22 - "Client PC : connexion au serveur"
Cohesion: 0.11
Nodes (3): JarvisServer, ServerError, work()

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "files.py"
Cohesion: 0.14
Nodes (17): assemble(), chunkify(), _complete(), context_for(), _embed(), _keywords(), _loc_range(), _meta_line() (+9 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.10
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.16
Nodes (4): kind_of(), LocalServer, _oembed_title(), Viewer

### Community 28 - "os"
Cohesion: 0.22
Nodes (6): _known_folder(), test_dossiers_connus_reels(), detect(), _gpu(), ram_gb(), _run()

### Community 29 - "fileops.py"
Cohesion: 0.16
Nodes (25): _alias(), _ask(), check_read(), check_write(), _describe(), _existing(), FileError, home() (+17 more)

### Community 31 - "test_flux.py"
Cohesion: 0.15
Nodes (10): SentenceSplitter, speakable(), split(), test_flux_avec_outil_de_l_appareil(), refuse(), test_long_debut_coupe_a_la_virgule(), test_nombres_non_coupes(), test_phrases_regroupees_et_propres() (+2 more)

### Community 34 - "cfg"
Cohesion: 0.27
Nodes (8): auto_install_on_boot(), available(), cfg(), _install_sync(), installed(), start_install(), status(), _chromium_ready()

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations Meta (Instagram, Messenger)"
Cohesion: 0.16
Nodes (3): InstagramIntegration, MessengerIntegration, WhatsAppIntegration

### Community 37 - "test_voix.py"
Cohesion: 0.11
Nodes (8): engine(), FakeOut, FakeUI, FakeWake, no_sound(), test_hey_jarvis_coupe_la_parole(), test_option_desactivee(), test_sa_propre_voix_ne_declenche_pas()

### Community 38 - "Client PC : interface de discussion (app.js)"
Cohesion: 0.10
Nodes (9): addMessage(), api(), confirms, form, linkify(), openSettings(), orb, rings (+1 more)

### Community 39 - "steps"
Cohesion: 0.12
Nodes (20): jobs, logiciel-pc, serveur, runs-on, steps, name, on, pull_request (+12 more)

### Community 40 - "test_appareil.py"
Cohesion: 0.14
Nodes (25): call(), call(), _decode(), no(), test_autres_touches_une_seule_pression(), test_capture_ecran_reduite(), test_capture_fenetre_active(), test_corbeille() (+17 more)

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "JarvisControlService"
Cohesion: 0.11
Nodes (3): JarvisControlService, TakeScreenshotCallback, Cb

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "run"
Cohesion: 0.20
Nodes (6): _clean(), run(), flush(), on_delta(), _short(), _clean_reply()

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.08
Nodes (55): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, codeCol, esc() (+47 more)

### Community 49 - "codeunit.py"
Cohesion: 0.11
Nodes (40): agent_tools(), ask_agent(), _base(), call_tool(), cfg(), CodeError, create_project(), edit() (+32 more)

### Community 52 - "sandbox.py"
Cohesion: 0.12
Nodes (26): sandbox_build(), background(), build_image(), work(), cfg(), cname(), container_status(), _docker() (+18 more)

### Community 53 - "studio3d.py"
Cohesion: 0.06
Nodes (50): s3d_file(), go(), s3d_status(), _as_obj(), build(), _f(), _front_matter(), part() (+42 more)

### Community 54 - "backup.py"
Cohesion: 0.16
Nodes (10): BackupError, _check_archive(), _db_ok(), delete(), _included(), _path(), prepare_restore(), _sqlite_copy() (+2 more)

### Community 55 - "memauto.py"
Cohesion: 0.06
Nodes (52): load_memories(), save_memories(), add_memory(), del_memory(), build_prompt(), busy(), cfg(), _clean_fact() (+44 more)

### Community 57 - "delete"
Cohesion: 0.22
Nodes (8): revoke_api_token(), delete_model(), del_integration(), del_token(), delete(), delete_conversation(), delete_file(), tasks_delete()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 59 - "JarvisLiveService"
Cohesion: 0.11
Nodes (3): JarvisLiveService, Unauthorized, JarvisReceiver

### Community 61 - "_hardware"
Cohesion: 0.18
Nodes (9): cpu_entry(), recommend_cpu(), create(), CreateModelIn, _hardware(), ModelIn, pull(), select() (+1 more)

### Community 62 - "MainActivity.java"
Cohesion: 0.13
Nodes (4): JarvisNotificationListener, Item, MainActivity, OnBackPressedCallback

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (23): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+15 more)

### Community 75 - "assistant.py"
Cohesion: 0.07
Nodes (22): light_select(), more_tools(), routing_hint(), _flux(), refuse(), test_capture_montree_au_modele(), test_capture_sans_vision(), test_ecran_aiguille() (+14 more)

### Community 76 - "goalmode.py"
Cohesion: 0.15
Nodes (25): stop_all(), _task_tool(), clear(), _goal_block(), load(), _loop(), execute(), new_task() (+17 more)

### Community 77 - "app.py"
Cohesion: 0.12
Nodes (7): main(), call_js(), on_drop(), on_loaded(), watch_updates(), TimerWatch, UI

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.18
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 79 - "approvals.py"
Cohesion: 0.11
Nodes (13): add(), decide(), items(), _load(), needs_approval(), _save(), _builtin(), TaskUnit (+5 more)

### Community 85 - "asyncio"
Cohesion: 0.06
Nodes (22): busy(), last_tools(), start(), resume_on_boot(), lifespan(), collect_stats(), _fmt(), generate_report() (+14 more)

### Community 86 - "browser.py"
Cohesion: 0.14
Nodes (14): approval_args(), check_confirmation(), _clean_text(), format_element(), format_snapshot(), _is_field(), _kind(), _luhn() (+6 more)

### Community 87 - "db.py"
Cohesion: 0.15
Nodes (12): cancel_restore(), test_duree_invalide(), bk(), _evil_zip(), _names(), test_api_reservee_au_panel(), test_archive_etrangere(), test_archive_piegee() (+4 more)

### Community 88 - "devicectl.py"
Cohesion: 0.16
Nodes (12): find_app(), _foreground_window(), installed_apps(), _jpeg_b64(), list_apps(), media(), _norm(), open_app() (+4 more)

### Community 89 - "test_outils.py"
Cohesion: 0.38
Nodes (4): run(), test_appel_et_messages_prepares(), test_durees(), test_itineraire()

### Community 90 - "Request"
Cohesion: 0.15
Nodes (11): mobile_info(), mobile_latest(), mobile_pair_code(), no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri() (+3 more)

### Community 91 - "_Speaker"
Cohesion: 0.12
Nodes (3): _Speaker, test_interruption_arrete_la_suite(), test_phrases_dites_dans_l_ordre()

### Community 92 - "test_navigateur.py"
Cohesion: 0.12
Nodes (14): describe(), engaging(), resolve_public(), sensitive_field(), _words(), private_ip(), test_actions_engageantes(), test_actions_libres() (+6 more)

### Community 94 - "test_fastpath.py"
Cohesion: 0.08
Nodes (23): _ask(), fakes(), _meteo_simulee(), _scenario(), run(), test_alarme_et_rappel_reels(), test_appli_introuvable(), test_arguments() (+15 more)

### Community 95 - "time"
Cohesion: 0.10
Nodes (19): _version_key(), check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel() (+11 more)

### Community 96 - "_do"
Cohesion: 0.24
Nodes (9): _act(), _approved(), _do(), _element(), _goto(), Session, _settle(), _shot() (+1 more)

### Community 97 - "Engine"
Cohesion: 0.11
Nodes (8): BrowserError, Engine, idle_victims(), lru_victims(), shutdown(), nav(), test_fermeture_apres_inactivite(), test_sessions_limitees()

### Community 99 - "json"
Cohesion: 0.29
Nodes (3): apply_pending(), pending(), safe_relpath()

### Community 100 - "Proxy"
Cohesion: 0.18
Nodes (4): _pipe(), Proxy, _split_hostport(), test_hote_et_port()

### Community 101 - "engine"
Cohesion: 0.15
Nodes (6): engine(), RecUI, test_accord_confirme_et_refuse(), test_accord_sans_reponse_ou_interrompu(), test_run_tool_renvoie_la_capture(), test_stream_envoie_l_image_au_serveur()

### Community 102 - "call_tool"
Cohesion: 0.17
Nodes (8): _blocked_note(), call_tool(), _last_user(), _normalize_url(), test_jeton_de_validation_invalide(), test_ouverture_refusee_pour_une_adresse_locale(), test_page_publique(), test_redirection_vers_le_reseau_local_bloquee()

### Community 103 - "conftest.py"
Cohesion: 0.13
Nodes (6): client(), data_dir(), no_ollama(), refuse(), pytest_sessionfinish(), token()

### Community 106 - "Path"
Cohesion: 0.18
Nodes (21): _clean(), _decode_bytes(), extract(), _frames(), image_jpeg(), _jpeg(), _ocr_pages(), _probe() (+13 more)

### Community 108 - "FakeUser32"
Cohesion: 0.20
Nodes (4): FakeUser32, grab(), keys(), profil()

### Community 109 - "meteo.py"
Cohesion: 0.22
Nodes (11): answer(), _answer(), _cap(), _day(), _deg(), forecast(), geocode(), _get() (+3 more)

### Community 110 - "call_tool"
Cohesion: 0.18
Nodes (17): _allowed_folders(), call_tool(), create(), delete(), enqueue(), file_dir(), _in_allowed(), kind_for() (+9 more)

### Community 112 - "voice.py"
Cohesion: 0.21
Nodes (6): level_of(), list_input_devices(), list_local_voices(), read_wav(), _thumb_b64(), wav_bytes()

### Community 113 - "enter_engaging"
Cohesion: 0.40
Nodes (3): enter_engaging(), search_field(), test_entree_dans_un_champ()

### Community 114 - "_check_public"
Cohesion: 0.15
Nodes (7): _check_public(), _drop_menus(), html_to_text(), _HTMLText, _SafeRedirect, _page_text(), one()

### Community 115 - "cfg"
Cohesion: 0.21
Nodes (12): _audio_array(), _cell(), cfg(), _fmt_t(), _from_video_site(), _group(), _media(), _parse_srv1() (+4 more)

### Community 116 - "clientlink.py"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 117 - "DiscordIntegration"
Cohesion: 0.26
Nodes (3): _chunks(), DiscordIntegration, on_message()

### Community 119 - "oauth_common.py"
Cohesion: 0.25
Nodes (5): _utc_to_local(), day_range(), fmt_local(), parse_when(), to_utc_naive_iso()

### Community 121 - "codegraph.py"
Cohesion: 0.33
Nodes (8): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source()

### Community 122 - "create"
Cohesion: 0.28
Nodes (9): create(), _describe(), last_restore(), list_backups(), loop(), _report_restore(), _rotate(), settings() (+1 more)

### Community 125 - "GmailBulk"
Cohesion: 0.27
Nodes (3): GmailBulk, worker(), RateLimiter

### Community 126 - "capabilities"
Cohesion: 0.24
Nodes (8): capabilities(), storage(), turn_images(), vision_model(), vision_models(), list_files(), stt(), stt_available()

### Community 127 - "google.py"
Cohesion: 0.28
Nodes (4): _b64decode(), _body(), one(), html_to_text()

### Community 128 - "_from_url"
Cohesion: 0.29
Nodes (6): _download(), _download_sync(), _ext_from(), FileError, _from_url(), _is_video_site()

### Community 130 - "_matcher"
Cohesion: 0.50
Nodes (3): _matcher(), score(), _norm()

## Knowledge Gaps
- **40 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `JarvisControlService` connect `JarvisControlService` to `com.getcapacitor.PluginCall`, `JarvisControlService.java`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06784260515603799 - nodes in this community are weakly interconnected._
- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `Client PC : lien avec Blender`, `app.py`, `voice.py`, `Client PC : API de la fenêtre`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.07441016333938294 - nodes in this community are weakly interconnected._
- **Why does `HomeAssistantIntegration` connect `Intégration Home Assistant` to `Integration`, `integrations/__init__.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.06429548563611491 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.06778846153846153 - nodes in this community are weakly interconnected._