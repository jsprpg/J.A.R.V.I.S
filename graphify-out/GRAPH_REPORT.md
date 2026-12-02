# Graph Report - J.A.R.V.I.S  (2026-12-02)

## Corpus Check
- 136 files · ~206,110 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 28 file(s) not represented in the graph (top: .xml 12, .onnx 7, (none) 6)

## Summary
- 3199 nodes · 8033 edges · 130 communities (94 shown, 36 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 277 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b1ae6bad`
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
- voice.py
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
- .c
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
- android.content.Context
- delete
- Installeur Windows (install.ps1)
- JarvisLiveService
- assistant.py
- _hardware
- MainActivity.java
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- assistant.py
- goalmode.py
- TimerWatch
- Client PC : mise à jour automatique
- _builtin
- Any
- mobile.py
- _Handler
- WebhookIntegration
- .request
- routes_backup.py
- browser.py
- WakeWordDetector
- devicectl.py
- apps.py
- Request
- _Speaker
- test_navigateur.py
- test_fastpath.py
- auth.py
- _do
- Engine
- JarvisSmsPlugin
- boundary
- Proxy
- engine
- call_tool
- lifespan
- ExampleInstrumentedTest.java
- com.getcapacitor.PluginCall
- Path
- briefing
- FakeUser32
- meteo.py
- call_tool
- android.content.Intent
- _note_deadlines
- enter_engaging
- _check_public
- cfg
- clientlink.py
- process
- oauth_common.py
- Config
- codegraph.py
- sources
- Integration
- GoogleIntegration
- GmailBulk
- capabilities
- google.py
- stop_all
- _matcher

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

## Communities (130 total, 36 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.12
Nodes (22): _weather(), _bing(), _bing_url(), Blocked, call_tool(), cfg(), _challenge(), _ddg_url() (+14 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.06
Nodes (71): api(), barRows(), bindBrowserCard(), bindInitiativesCard(), bindUnitsCard(), bindWebCard(), boot(), checkBlock() (+63 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.07
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "answer"
Cohesion: 0.17
Nodes (14): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), _line(), _norm() (+6 more)

### Community 5 - "oauth.py"
Cohesion: 0.18
Nodes (13): oauth_paste(), OAuthPasteIn, access_token(), app_credentials(), _cleanup(), finish(), OAuthError, parse_pasted_url() (+5 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.06
Nodes (75): add(), addFiles(), api(), applyAction(), assist(), autoGrow(), beep(), blobs (+67 more)

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.09
Nodes (36): browser_status(), client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw() (+28 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.13
Nodes (24): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+16 more)

### Community 10 - "maildigest.py"
Cohesion: 0.18
Nodes (18): _classify(), create_draft(), _fallback(), _fmt_when(), _hints(), _is_own_report(), _llm_batch(), _memories() (+10 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.07
Nodes (56): stop(), AgentIn, _code(), code_chat(), code_chat_stop(), code_create(), code_delete(), code_extras() (+48 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.07
Nodes (33): close_session(), deliver(), add_memory(), add_url(), agents_stop_all(), approval_decide(), cancel_job(), chat() (+25 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.07
Nodes (6): level_of(), read_wav(), UI, VoiceEngine, wav_bytes(), run()

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.32
Nodes (8): create_api_token(), set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "re"
Cohesion: 0.09
Nodes (23): answer(), _calc(), _count(), _dur_text(), _eval(), _expr(), _failed(), _full() (+15 more)

### Community 17 - "llm.py"
Cohesion: 0.07
Nodes (32): _bad_tool_call(), _base(), base_ctx(), chat(), chat_stream(), context_for(), create_model(), delete_model() (+24 more)

### Community 18 - "voice.py"
Cohesion: 0.08
Nodes (9): main(), find_blender(), _version_key(), resource_path(), embed_for(), _yt_time(), list_input_devices(), list_local_voices() (+1 more)

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.22
Nodes (32): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), https_only() (+24 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.14
Nodes (19): stt(), tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model() (+11 more)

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
Cohesion: 0.15
Nodes (16): chunkify(), _complete(), _fmt_t(), _from_video_site(), _group(), _is_video_site(), _loc_range(), _meta_line() (+8 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.10
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.14
Nodes (5): kind_of(), LocalServer, _oembed_title(), probe(), Viewer

### Community 28 - "os"
Cohesion: 0.22
Nodes (6): _known_folder(), test_dossiers_connus_reels(), detect(), _gpu(), ram_gb(), _run()

### Community 29 - "fileops.py"
Cohesion: 0.16
Nodes (25): _alias(), _ask(), check_read(), check_write(), _describe(), _existing(), FileError, home() (+17 more)

### Community 31 - "test_flux.py"
Cohesion: 0.15
Nodes (10): SentenceSplitter, speakable(), split(), test_flux_avec_outil_de_l_appareil(), refuse(), test_long_debut_coupe_a_la_virgule(), test_nombres_non_coupes(), test_phrases_regroupees_et_propres() (+2 more)

### Community 32 - ".c"
Cohesion: 0.14
Nodes (4): _chunks(), DiscordIntegration, on_message(), TelegramIntegration

### Community 34 - "cfg"
Cohesion: 0.27
Nodes (8): auto_install_on_boot(), available(), cfg(), _install_sync(), installed(), start_install(), status(), _chromium_ready()

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations Meta (Instagram, Messenger)"
Cohesion: 0.11
Nodes (4): InstagramIntegration, MessengerIntegration, MetaIntegration, WhatsAppIntegration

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
Cohesion: 0.06
Nodes (3): JarvisControlService, TakeScreenshotCallback, Cb

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.24
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "run"
Cohesion: 0.15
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
Cohesion: 0.05
Nodes (41): BackupError, cancel_restore(), _check_archive(), create(), _db_ok(), delete(), _describe(), _included() (+33 more)

### Community 55 - "memauto.py"
Cohesion: 0.06
Nodes (50): load_memories(), save_memories(), del_memory(), build_prompt(), busy(), cfg(), _clean_fact(), enabled() (+42 more)

### Community 57 - "delete"
Cohesion: 0.25
Nodes (7): revoke_api_token(), del_integration(), del_token(), delete(), delete_conversation(), delete_file(), tasks_delete()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 60 - "assistant.py"
Cohesion: 0.07
Nodes (15): Assistant, _live_get(), _live_put(), more_tools(), _unfinished(), available(), chat_ctx(), light_mode() (+7 more)

### Community 61 - "_hardware"
Cohesion: 0.18
Nodes (9): cpu_entry(), recommend_cpu(), create(), CreateModelIn, _hardware(), ModelIn, pull(), select() (+1 more)

### Community 62 - "MainActivity.java"
Cohesion: 0.12
Nodes (4): JarvisNotificationListener, Item, MainActivity, OnBackPressedCallback

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (23): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+15 more)

### Community 75 - "assistant.py"
Cohesion: 0.08
Nodes (24): light_select(), routing_hint(), _flux(), refuse(), test_capture_montree_au_modele(), test_capture_sans_vision(), test_ecran_aiguille(), test_ecran_pas_sans_demande() (+16 more)

### Community 76 - "goalmode.py"
Cohesion: 0.05
Nodes (38): busy(), last_tools(), start(), add(), decide(), items(), _load(), _save() (+30 more)

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.16
Nodes (12): work(), call_js(), on_drop(), on_loaded(), watch_updates(), build_info(), compare(), frozen() (+4 more)

### Community 79 - "_builtin"
Cohesion: 0.23
Nodes (9): needs_approval(), _builtin(), call_tool(), _dur(), _seconds(), _youtube_search(), run(), test_validation_detectee_pour_les_taches() (+1 more)

### Community 80 - "Any"
Cohesion: 0.17
Nodes (18): cfg(), _days(), deadlines(), _deadlines_text(), due(), _hm(), last_briefing(), _load() (+10 more)

### Community 81 - "mobile.py"
Cohesion: 0.15
Nodes (10): mobile_info(), mobile_latest(), mobile_pair(), mobile_pair_code(), PairIn, apk_info(), check_code(), _lan_ips() (+2 more)

### Community 85 - "routes_backup.py"
Cohesion: 0.10
Nodes (12): BackupIn, backups_cancel_restore(), backups_create(), backups_delete(), backups_download(), backups_restart(), backups_restore(), backups_settings() (+4 more)

### Community 86 - "browser.py"
Cohesion: 0.14
Nodes (14): approval_args(), check_confirmation(), _clean_text(), format_element(), format_snapshot(), _is_field(), _kind(), _luhn() (+6 more)

### Community 88 - "devicectl.py"
Cohesion: 0.16
Nodes (12): find_app(), _foreground_window(), installed_apps(), _jpeg_b64(), list_apps(), media(), _norm(), open_app() (+4 more)

### Community 89 - "apps.py"
Cohesion: 0.19
Nodes (10): available(), build(), call_tool(), _digits(), _yt_first(), run(), test_appareil_seulement(), test_appel_et_messages_prepares() (+2 more)

### Community 90 - "Request"
Cohesion: 0.28
Nodes (6): no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri(), webhook()

### Community 91 - "_Speaker"
Cohesion: 0.12
Nodes (3): _Speaker, test_interruption_arrete_la_suite(), test_phrases_dites_dans_l_ordre()

### Community 92 - "test_navigateur.py"
Cohesion: 0.12
Nodes (14): describe(), engaging(), resolve_public(), sensitive_field(), _words(), private_ip(), test_actions_engageantes(), test_actions_libres() (+6 more)

### Community 94 - "test_fastpath.py"
Cohesion: 0.09
Nodes (21): _ask(), fakes(), _meteo_simulee(), _scenario(), run(), test_alarme_et_rappel_reels(), test_arguments(), test_arrete_la_sonnerie() (+13 more)

### Community 95 - "auth.py"
Cohesion: 0.14
Nodes (10): check_api_token(), check_session(), hash_password(), make_session(), require_auth(), require_panel(), _secret(), _token_hash() (+2 more)

### Community 96 - "_do"
Cohesion: 0.24
Nodes (9): _act(), _approved(), _do(), _element(), _goto(), Session, _settle(), _shot() (+1 more)

### Community 97 - "Engine"
Cohesion: 0.11
Nodes (8): BrowserError, Engine, idle_victims(), lru_victims(), shutdown(), nav(), test_fermeture_apres_inactivite(), test_sessions_limitees()

### Community 99 - "boundary"
Cohesion: 0.30
Nodes (12): _mails(), boundary(), _cfg(), loop(), overview(), period_of(), send(), sources() (+4 more)

### Community 100 - "Proxy"
Cohesion: 0.18
Nodes (4): _pipe(), Proxy, _split_hostport(), test_hote_et_port()

### Community 101 - "engine"
Cohesion: 0.15
Nodes (6): engine(), RecUI, test_accord_confirme_et_refuse(), test_accord_sans_reponse_ou_interrompu(), test_run_tool_renvoie_la_capture(), test_stream_envoie_l_image_au_serveur()

### Community 102 - "call_tool"
Cohesion: 0.17
Nodes (8): _blocked_note(), call_tool(), _last_user(), _normalize_url(), test_jeton_de_validation_invalide(), test_ouverture_refusee_pour_une_adresse_locale(), test_page_publique(), test_redirection_vers_le_reseau_local_bloquee()

### Community 103 - "lifespan"
Cohesion: 0.22
Nodes (8): loop(), lifespan(), collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 106 - "Path"
Cohesion: 0.19
Nodes (21): _audio_array(), _decode_bytes(), extract(), FileError, _frames(), _from_url(), _jpeg(), kind_for() (+13 more)

### Community 107 - "briefing"
Cohesion: 0.23
Nodes (8): _agenda(), briefing(), compose(), fallback(), gather(), _timers_text(), test_briefing_sans_ollama(), test_contenu_rassemble()

### Community 108 - "FakeUser32"
Cohesion: 0.20
Nodes (4): FakeUser32, grab(), keys(), profil()

### Community 109 - "meteo.py"
Cohesion: 0.22
Nodes (11): answer(), _answer(), _cap(), _day(), _deg(), forecast(), geocode(), _get() (+3 more)

### Community 110 - "call_tool"
Cohesion: 0.15
Nodes (18): _allowed_folders(), call_tool(), context_for(), create(), delete(), _embed(), enqueue(), file_dir() (+10 more)

### Community 112 - "_note_deadlines"
Cohesion: 0.22
Nodes (5): _note_deadlines(), test_bouton_tester_maintenant(), test_briefing_annonce_et_garde(), test_tri_des_mails_repere_l_echeance(), chat()

### Community 113 - "enter_engaging"
Cohesion: 0.40
Nodes (3): enter_engaging(), search_field(), test_entree_dans_un_champ()

### Community 114 - "_check_public"
Cohesion: 0.16
Nodes (8): _clean(), _drop_menus(), html_to_text(), _HTMLText, _x_epub(), _x_odf(), _x_rtf(), _xml_text()

### Community 115 - "cfg"
Cohesion: 0.16
Nodes (10): _cell(), cfg(), _check_public(), _download(), _download_sync(), _ext_from(), _SafeRedirect, _x_xlsx() (+2 more)

### Community 116 - "clientlink.py"
Cohesion: 0.11
Nodes (10): open_session(), clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start() (+2 more)

### Community 117 - "process"
Cohesion: 0.29
Nodes (6): assemble(), image_jpeg(), original(), process(), turn_images(), worker()

### Community 119 - "oauth_common.py"
Cohesion: 0.23
Nodes (5): _utc_to_local(), day_range(), fmt_local(), parse_when(), to_utc_naive_iso()

### Community 121 - "codegraph.py"
Cohesion: 0.33
Nodes (8): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source()

### Community 123 - "Integration"
Cohesion: 0.15
Nodes (3): Integration, split_list(), HomeAssistantIntegration

### Community 125 - "GmailBulk"
Cohesion: 0.27
Nodes (3): GmailBulk, worker(), RateLimiter

### Community 126 - "capabilities"
Cohesion: 0.47
Nodes (6): capabilities(), storage(), vision_model(), vision_models(), list_files(), stt_available()

### Community 127 - "google.py"
Cohesion: 0.28
Nodes (4): _b64decode(), _body(), one(), html_to_text()

### Community 130 - "_matcher"
Cohesion: 0.50
Nodes (3): _matcher(), score(), _norm()

## Knowledge Gaps
- **36 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `JarvisControlService` connect `JarvisControlService` to `com.getcapacitor.PluginCall`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06784260515603799 - nodes in this community are weakly interconnected._
- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `Client PC : lien avec Blender`, `llm.py`, `voice.py`, `Client PC : API de la fenêtre`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.12477718360071301 - nodes in this community are weakly interconnected._
- **Why does `GoogleIntegration` connect `GoogleIntegration` to `answer`, `integrations/__init__.py`, `oauth_common.py`, `GmailBulk`, `google.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.06429548563611491 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.06778846153846153 - nodes in this community are weakly interconnected._