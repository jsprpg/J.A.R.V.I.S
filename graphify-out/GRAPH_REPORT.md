# Graph Report - J.A.R.V.I.S  (2026-12-02)

## Corpus Check
- 137 files · ~208,683 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 28 file(s) not represented in the graph (top: .xml 12, .onnx 7, (none) 6)

## Summary
- 3238 nodes · 8142 edges · 137 communities (101 shown, 36 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 279 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `0b6d3883`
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
- approvals.py
- Application Android : dépendances npm
- Intégrations Meta (Instagram, Messenger)
- test_voix.py
- Client PC : interface de discussion (app.js)
- steps
- test_appareil.py
- API : intégrations et réglages
- JarvisControlService
- Discord : commandes de l'application
- Client PC : lien avec Blender
- run
- Studio : interface code & 3D
- Boule animée (client PC)
- codeunit.py
- Intégration Slack
- Boule animée (panel web)
- test_sauvegardes.py
- studio3d.py
- backup.py
- memauto.py
- android.content.Context
- json
- Installeur Windows (install.ps1)
- JarvisLiveService
- assistant.py
- running_models
- MainActivity.java
- Canal en direct (bus d'évènements)
- Minuteurs programmables
- assistant.py
- goalmode.py
- app.py
- Client PC : mise à jour automatique
- _builtin
- Any
- mobile.py
- _Handler
- sys
- .request
- JarvisDevicePlugin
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
- typing
- ExampleInstrumentedTest.java
- com.getcapacitor.PluginCall
- Path
- _st
- FakeUser32
- meteo.py
- call_tool
- android.content.Intent
- test_initiatives.py
- enter_engaging
- _HTMLText
- cfg
- clientlink.py
- cfg
- re
- Config
- _sms_run
- jarvis_server/__init__.py
- .c
- CodeUnit
- Unit3D
- capabilities
- resume_on_boot
- stop
- _check_archive
- _matcher
- HomeAssistantIntegration
- profile
- delete
- check_confirmation
- lru_victims
- test_modele_injoignable_n_est_pas_un_cycle_vide

## God Nodes (most connected - your core abstractions)
1. `Database` - 46 edges
2. `JarvisControlService` - 38 edges
3. `VoiceEngine` - 36 edges
4. `Integration` - 32 edges
5. `Api` - 31 edges
6. `JarvisAssistPlugin` - 28 edges
7. `answer()` - 27 edges
8. `esc()` - 27 edges
9. `JarvisLiveService` - 26 edges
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

## Communities (137 total, 36 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.18
Nodes (15): _bing(), _bing_url(), Blocked, _challenge(), _ddg_url(), _duckduckgo(), _get(), _norm() (+7 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.06
Nodes (71): api(), barRows(), bindBrowserCard(), bindInitiativesCard(), bindUnitsCard(), bindWebCard(), boot(), checkBlock() (+63 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.07
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "answer"
Cohesion: 0.11
Nodes (17): answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num(), GmailBulk, worker() (+9 more)

### Community 5 - "oauth.py"
Cohesion: 0.18
Nodes (13): oauth_paste(), OAuthPasteIn, access_token(), app_credentials(), _cleanup(), finish(), OAuthError, parse_pasted_url() (+5 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.06
Nodes (82): add(), addFiles(), api(), applyAction(), assist(), autoGrow(), beep(), blobs (+74 more)

### Community 7 - "integrations/__init__.py"
Cohesion: 0.14
Nodes (4): Field, ToolDef, lifespan(), scheduler()

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.07
Nodes (45): revoke_api_token(), browser_status(), client_latest(), conversation(), conversations(), del_integration(), del_token(), delete() (+37 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.06
Nodes (36): BackupIn, backups_cancel_restore(), backups_create(), backups_delete(), backups_download(), backups_restart(), backups_restore(), backups_settings() (+28 more)

### Community 10 - "maildigest.py"
Cohesion: 0.18
Nodes (18): _classify(), _fallback(), _fmt_when(), _hints(), _is_own_report(), _llm_batch(), _memories(), _note_deadlines() (+10 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.09
Nodes (49): AgentIn, _code(), code_chat(), code_create(), code_delete(), code_extras(), code_file(), code_graph_build() (+41 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.08
Nodes (28): create_draft(), agents_stop_all(), approval_decide(), cancel_job(), chat_continue(), ContinueIn, create(), CreateModelIn (+20 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.08
Nodes (3): UI, VoiceEngine, work()

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.35
Nodes (7): set_password(), cmd_passwd(), cmd_run(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "re"
Cohesion: 0.08
Nodes (25): answer(), _calc(), _count(), _dur_text(), _eval(), _expr(), _failed(), _full() (+17 more)

### Community 17 - "llm.py"
Cohesion: 0.17
Nodes (18): _bad_tool_call(), _base(), chat(), chat_stream(), create_model(), delete_model(), list_models(), OllamaError (+10 more)

### Community 18 - "voice.py"
Cohesion: 0.24
Nodes (6): level_of(), list_input_devices(), list_local_voices(), read_wav(), _thumb_b64(), wav_bytes()

### Community 19 - "Installeur Linux (install.sh)"
Cohesion: 0.22
Nodes (32): ask_secret(), banner(), choose_options(), configure(), detect_system(), die(), fetch_code(), https_only() (+24 more)

### Community 20 - "Voix du serveur : Whisper et synthèse"
Cohesion: 0.14
Nodes (20): stt(), tts(), _decode(), _download(), _edge(), _engine_installed(), _kokoro(), _kokoro_model() (+12 more)

### Community 23 - "Visionneuse 3D (three.js)"
Cohesion: 0.10
Nodes (4): DEFAULT_MAT(), load(), mount(), stats()

### Community 24 - "files.py"
Cohesion: 0.09
Nodes (27): assemble(), _audio_array(), chunkify(), _complete(), context_for(), _drop_menus(), _embed(), _fmt_t() (+19 more)

### Community 25 - "Intégration e-mail IMAP/SMTP"
Cohesion: 0.10
Nodes (4): _body(), _dh(), EmailIntegration, _t()

### Community 26 - "Pont Blender sans écran (serveur)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 27 - "Client PC : visionneuse d'onglets"
Cohesion: 0.18
Nodes (3): kind_of(), LocalServer, Viewer

### Community 28 - "os"
Cohesion: 0.22
Nodes (6): _known_folder(), test_dossiers_connus_reels(), detect(), _gpu(), ram_gb(), _run()

### Community 29 - "fileops.py"
Cohesion: 0.17
Nodes (25): _alias(), _ask(), check_read(), check_write(), _describe(), _existing(), FileError, home() (+17 more)

### Community 31 - "test_flux.py"
Cohesion: 0.08
Nodes (20): close_session(), deliver(), open_session(), SentenceSplitter, speakable(), chat(), chat_result(), chat_stream() (+12 more)

### Community 32 - ".c"
Cohesion: 0.19
Nodes (3): _chunks(), DiscordIntegration, on_message()

### Community 34 - "approvals.py"
Cohesion: 0.10
Nodes (15): add(), decide(), describe(), items(), _load(), needs_approval(), _save(), _builtin() (+7 more)

### Community 35 - "Application Android : dépendances npm"
Cohesion: 0.15
Nodes (15): dependencies, @capacitor/android@^7.4.0, @capacitor/core@^7.4.0, description, devDependencies, @capacitor/cli@^7.4.0, license, name (+7 more)

### Community 36 - "Intégrations Meta (Instagram, Messenger)"
Cohesion: 0.11
Nodes (4): InstagramIntegration, MessengerIntegration, MetaIntegration, WhatsAppIntegration

### Community 37 - "test_voix.py"
Cohesion: 0.10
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
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 45 - "Client PC : lien avec Blender"
Cohesion: 0.16
Nodes (4): BlenderLink, find_blender(), _version_key(), resource_path()

### Community 46 - "run"
Cohesion: 0.33
Nodes (4): run(), flush(), on_delta(), _short()

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.08
Nodes (55): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, codeCol, esc() (+47 more)

### Community 49 - "codeunit.py"
Cohesion: 0.05
Nodes (72): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source() (+64 more)

### Community 52 - "test_sauvegardes.py"
Cohesion: 0.15
Nodes (12): cancel_restore(), test_duree_invalide(), bk(), _evil_zip(), _names(), test_api_reservee_au_panel(), test_archive_etrangere(), test_archive_piegee() (+4 more)

### Community 53 - "studio3d.py"
Cohesion: 0.06
Nodes (49): go(), s3d_status(), _as_obj(), build(), _f(), _front_matter(), part(), r_arbre() (+41 more)

### Community 54 - "backup.py"
Cohesion: 0.15
Nodes (19): BackupError, create(), _db_ok(), delete(), _describe(), _included(), last_restore(), list_backups() (+11 more)

### Community 55 - "memauto.py"
Cohesion: 0.06
Nodes (51): load_memories(), save_memories(), add_memory(), del_memory(), build_prompt(), busy(), cfg(), _clean_fact() (+43 more)

### Community 57 - "json"
Cohesion: 0.22
Nodes (4): load(), save(), apply_pending(), pending()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 60 - "assistant.py"
Cohesion: 0.08
Nodes (12): _clean(), Assistant, _clean_reply(), _live_get(), _live_put(), _unfinished(), available(), chat_ctx() (+4 more)

### Community 61 - "running_models"
Cohesion: 0.24
Nodes (8): cpu_entry(), recommend_cpu(), running_models(), version(), _hardware(), models(), select(), status()

### Community 62 - "MainActivity.java"
Cohesion: 0.13
Nodes (4): JarvisNotificationListener, Item, MainActivity, OnBackPressedCallback

### Community 74 - "Minuteurs programmables"
Cohesion: 0.16
Nodes (22): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+14 more)

### Community 75 - "assistant.py"
Cohesion: 0.11
Nodes (18): light_select(), routing_hint(), _flux(), refuse(), test_capture_montree_au_modele(), test_capture_sans_vision(), test_ecran_aiguille(), test_ecran_pas_sans_demande() (+10 more)

### Community 76 - "goalmode.py"
Cohesion: 0.19
Nodes (23): last_tools(), _task_tool(), clear(), _goal_block(), load(), _loop(), execute(), new_task() (+15 more)

### Community 77 - "app.py"
Cohesion: 0.13
Nodes (6): main(), call_js(), on_drop(), on_loaded(), watch_updates(), TimerWatch

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.22
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 79 - "_builtin"
Cohesion: 0.43
Nodes (4): call_tool(), _dur(), _seconds(), _youtube_search()

### Community 80 - "Any"
Cohesion: 0.14
Nodes (24): _agenda(), briefing(), cfg(), compose(), _days(), deadlines(), _deadlines_text(), due() (+16 more)

### Community 81 - "mobile.py"
Cohesion: 0.33
Nodes (4): mobile_pair_code(), _lan_ips(), new_code(), server_urls()

### Community 83 - "sys"
Cohesion: 0.14
Nodes (6): client(), data_dir(), no_ollama(), refuse(), pytest_sessionfinish(), token()

### Community 84 - ".request"
Cohesion: 0.08
Nodes (13): _b64decode(), _body(), GoogleIntegration, one(), MicrosoftIntegration, _sender(), _utc_to_local(), day_range() (+5 more)

### Community 86 - "browser.py"
Cohesion: 0.12
Nodes (19): approval_args(), auto_install_on_boot(), available(), cfg(), _clean_text(), format_element(), format_snapshot(), _install_sync() (+11 more)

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
Cohesion: 0.15
Nodes (12): engaging(), resolve_public(), sensitive_field(), _words(), private_ip(), test_actions_engageantes(), test_actions_libres(), test_adresses_privees() (+4 more)

### Community 94 - "test_fastpath.py"
Cohesion: 0.09
Nodes (20): items(), _ask(), fakes(), _meteo_simulee(), _scenario(), test_alarme_et_rappel_reels(), test_appli_introuvable(), test_arrete_la_sonnerie() (+12 more)

### Community 95 - "auth.py"
Cohesion: 0.15
Nodes (14): check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel(), _secret() (+6 more)

### Community 96 - "_do"
Cohesion: 0.25
Nodes (9): _act(), _approved(), _do(), _element(), _goto(), Session, _settle(), _shot() (+1 more)

### Community 97 - "Engine"
Cohesion: 0.14
Nodes (5): BrowserError, Engine, shutdown(), nav(), test_fermeture_apres_inactivite()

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

### Community 103 - "typing"
Cohesion: 0.16
Nodes (5): collect_stats(), _fmt(), generate_report(), render_markdown(), _summarize()

### Community 105 - "com.getcapacitor.PluginCall"
Cohesion: 0.12
Nodes (4): JarvisAppsPlugin, App, JarvisAssistPlugin, JarvisPhonePlugin

### Community 106 - "Path"
Cohesion: 0.17
Nodes (26): _clean(), _decode_bytes(), extract(), FileError, _frames(), _from_url(), html_to_text(), image_jpeg() (+18 more)

### Community 107 - "_st"
Cohesion: 0.17
Nodes (11): base_ctx(), context_for(), last_client_tools(), last_source(), remember_source(), reset_contexts(), _save_state(), speed_summary() (+3 more)

### Community 108 - "FakeUser32"
Cohesion: 0.20
Nodes (4): FakeUser32, grab(), keys(), profil()

### Community 109 - "meteo.py"
Cohesion: 0.22
Nodes (11): answer(), _answer(), _cap(), _day(), _deg(), forecast(), geocode(), _get() (+3 more)

### Community 110 - "call_tool"
Cohesion: 0.20
Nodes (16): _allowed_folders(), call_tool(), create(), delete(), enqueue(), file_dir(), _in_allowed(), _list_line() (+8 more)

### Community 112 - "test_initiatives.py"
Cohesion: 0.13
Nodes (9): propre(), sources(), test_bouton_tester_maintenant(), test_briefing_annonce_et_garde(), test_briefing_sans_ollama(), test_heure_du_briefing(), test_prochain_briefing(), test_tri_des_mails_repere_l_echeance() (+1 more)

### Community 113 - "enter_engaging"
Cohesion: 0.40
Nodes (3): enter_engaging(), search_field(), test_entree_dans_un_champ()

### Community 115 - "cfg"
Cohesion: 0.20
Nodes (8): _cell(), cfg(), _check_public(), _download(), _download_sync(), _ext_from(), _SafeRedirect, _x_xlsx()

### Community 116 - "clientlink.py"
Cohesion: 0.18
Nodes (9): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+1 more)

### Community 117 - "cfg"
Cohesion: 0.23
Nodes (9): _weather(), call_tool(), cfg(), enabled(), _order(), results_page_url(), run(), search_sync() (+1 more)

### Community 119 - "re"
Cohesion: 0.25
Nodes (4): embed_for(), _oembed_title(), probe(), _yt_time()

### Community 121 - "_sms_run"
Cohesion: 0.20
Nodes (7): _sms_run(), refuse(), test_capture_du_telephone_montree_au_modele(), fake_stream(), refuse(), test_sms_envoye_quand_l_utilisateur_le_demande(), test_sms_refuse_sans_demande_de_l_utilisateur()

### Community 122 - "jarvis_server/__init__.py"
Cohesion: 0.22
Nodes (3): more_tools(), test_le_modele_charge_les_minuteurs(), test_more_tools()

### Community 123 - ".c"
Cohesion: 0.11
Nodes (4): Integration, split_list(), TelegramIntegration, WebhookIntegration

### Community 126 - "capabilities"
Cohesion: 0.38
Nodes (6): capabilities(), storage(), turn_images(), vision_model(), vision_models(), list_files()

### Community 127 - "resume_on_boot"
Cohesion: 0.25
Nodes (5): busy(), start(), resume_on_boot(), s3d_file_action(), S3DFileIn

### Community 128 - "stop"
Cohesion: 0.33
Nodes (5): stop(), stop_all(), code_chat_stop(), s3d_chat_stop(), s3d_stop()

### Community 130 - "_matcher"
Cohesion: 0.50
Nodes (3): _matcher(), score(), _norm()

### Community 132 - "profile"
Cohesion: 0.50
Nodes (3): light_mode(), profile(), test_profil_modele()

### Community 133 - "delete"
Cohesion: 0.40
Nodes (4): code_trash(), del_timer(), goal_clear(), s3d_goal_clear()

### Community 134 - "check_confirmation"
Cohesion: 0.50
Nodes (3): check_confirmation(), user_confirmed(), test_confirmation_a_un_tour_suivant()

### Community 135 - "lru_victims"
Cohesion: 0.50
Nodes (3): idle_victims(), lru_victims(), test_sessions_limitees()

## Knowledge Gaps
- **36 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `JarvisControlService` connect `JarvisControlService` to `com.getcapacitor.PluginCall`?**
  _High betweenness centrality (0.039) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06784260515603799 - nodes in this community are weakly interconnected._
- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `Client PC : lien avec Blender`, `app.py`, `voice.py`, `Client PC : API de la fenêtre`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.06429548563611491 - nodes in this community are weakly interconnected._
- **Why does `CodeUnit` connect `CodeUnit` to `goalmode.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.06778846153846153 - nodes in this community are weakly interconnected._
- **Should `answer` be split into smaller, more focused modules?**
  _Cohesion score 0.11260504201680673 - nodes in this community are weakly interconnected._