# Graph Report - J.A.R.V.I.S  (2026-11-30)

## Corpus Check
- 130 files · ~196,749 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 24 file(s) not represented in the graph (top: .xml 11, (none) 6, .onnx 4)

## Summary
- 3010 nodes · 7528 edges · 119 communities (83 shown, 36 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 255 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `87cc4218`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Pont Blender (bridge.py, dans Blender)
- Cerveau de l'assistant + recherche web + onglets
- Panel web (app.js)
- Base de données SQLite (db.py)
- config.py
- time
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
- os
- fileops.py
- Gestionnaire d'intégrations
- test_flux.py
- Integration
- .ask
- Application Android : dépendances npm
- Intégrations Meta (Instagram, Messenger)
- test_voix.py
- Client PC : interface de discussion (app.js)
- steps
- test_appareil.py
- API : intégrations et réglages
- asyncio
- JarvisPhonePlugin
- Discord : commandes de l'application
- Client PC : lien avec Blender
- agents.py
- Studio : interface code & 3D
- Boule animée (client PC)
- Unité de code (projets, exécution, IA de code)
- Intégration Slack
- Boule animée (panel web)
- mobile.py
- studio3d.py
- backup.py
- memauto.py
- _st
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
- Client PC : sonnerie des minuteurs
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
- apps.py
- Request
- _Speaker
- test_navigateur.py
- test_fastpath.py
- chatstream.py
- _do
- Engine
- json
- Proxy
- engine
- call_tool
- conftest.py
- ExampleInstrumentedTest.java
- android.content.Context
- JarvisNotificationListener
- main
- FakeUser32
- TaskUnit
- test_outils_a_la_demande.py
- _check_archive
- enter_engaging
- profile
- _clean_reply
- lru_victims
- delete

## God Nodes (most connected - your core abstractions)
1. `Database` - 46 edges
2. `VoiceEngine` - 36 edges
3. `Integration` - 32 edges
4. `Api` - 31 edges
5. `esc()` - 27 edges
6. `JarvisLiveService` - 26 edges
7. `answer()` - 26 edges
8. `ToolDef` - 26 edges
9. `Field` - 25 edges
10. `JarvisServer` - 24 edges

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

## Communities (119 total, 36 thin omitted)

### Community 0 - "Pont Blender (bridge.py, dans Blender)"
Cohesion: 0.07
Nodes (50): _add_all(), _apply_size(), _auto_camera(), _base_dims(), _bounds(), _box(), _check_code(), _clear_default_cube() (+42 more)

### Community 1 - "Cerveau de l'assistant + recherche web + onglets"
Cohesion: 0.12
Nodes (22): _bing(), _bing_url(), Blocked, call_tool(), cfg(), _challenge(), _ddg_url(), _duckduckgo() (+14 more)

### Community 2 - "Panel web (app.js)"
Cohesion: 0.06
Nodes (71): api(), barRows(), bindBrowserCard(), bindInitiativesCard(), bindUnitsCard(), bindWebCard(), boot(), checkBlock() (+63 more)

### Community 3 - "Base de données SQLite (db.py)"
Cohesion: 0.07
Nodes (5): Database, _now(), Job, JobManager, runner()

### Community 4 - "config.py"
Cohesion: 0.07
Nodes (19): Config, _deep_merge(), answer(), chunk_lines(), _compute(), _domain(), _extract(), _fmt_num() (+11 more)

### Community 5 - "time"
Cohesion: 0.07
Nodes (31): clean_schemas(), ClientGone, _next(), _reap(), resume(), Session, start(), call() (+23 more)

### Community 6 - "Application Android (www/app.js)"
Cohesion: 0.07
Nodes (66): add(), addFiles(), api(), applyAction(), autoGrow(), beep(), blobs, checkServer() (+58 more)

### Community 7 - "integrations/__init__.py"
Cohesion: 0.09
Nodes (12): check_api_token(), check_session(), create_api_token(), hash_password(), make_session(), require_auth(), require_panel(), _secret() (+4 more)

### Community 8 - "API du serveur : routes (main.py)"
Cohesion: 0.09
Nodes (36): browser_status(), client_latest(), conversation(), conversations(), download_apk(), download_client(), events(), file_raw() (+28 more)

### Community 9 - "Mises à jour (serveur)"
Cohesion: 0.13
Nodes (24): check(), _check_sync(), _clean_url(), client_local(), _download(), _git(), _http_json(), info() (+16 more)

### Community 10 - "maildigest.py"
Cohesion: 0.05
Nodes (65): _agenda(), briefing(), cfg(), compose(), _days(), deadlines(), _deadlines_text(), due() (+57 more)

### Community 11 - "Routes des unités (live, minuteurs, code, 3D)"
Cohesion: 0.08
Nodes (51): AgentIn, _code(), code_chat(), code_create(), code_delete(), code_extras(), code_file(), code_graph_build() (+43 more)

### Community 12 - "Onglets du logiciel PC (viewer.js)"
Cohesion: 0.15
Nodes (31): activate(), applyActions(), askAbout(), blocked(), button(), close(), closeAll(), embed() (+23 more)

### Community 13 - "API du serveur : modèles de requêtes"
Cohesion: 0.08
Nodes (26): add_memory(), agents_stop_all(), approval_decide(), cancel_job(), chat_continue(), ContinueIn, DecisionIn, DraftIn (+18 more)

### Community 14 - "Client PC : moteur vocal"
Cohesion: 0.07
Nodes (7): level_of(), read_wav(), _thumb_b64(), UI, VoiceEngine, wav_bytes(), run()

### Community 15 - "jarvis_server/__main__.py"
Cohesion: 0.38
Nodes (6): set_password(), cmd_passwd(), cmd_setup(), cmd_status(), cmd_token(), main()

### Community 16 - "re"
Cohesion: 0.10
Nodes (21): answer(), _calc(), _count(), _dur_text(), _eval(), _expr(), _failed(), _full() (+13 more)

### Community 17 - "llm.py"
Cohesion: 0.11
Nodes (28): _bad_tool_call(), _base(), chat(), chat_stream(), cpu_entry(), create_model(), delete_model(), last_client_tools() (+20 more)

### Community 18 - "typing"
Cohesion: 0.08
Nodes (9): find_blender(), _version_key(), load(), resource_path(), save(), embed_for(), _yt_time(), list_input_devices() (+1 more)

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
Cohesion: 0.05
Nodes (85): _allowed_folders(), assemble(), _audio_array(), call_tool(), capabilities(), _cell(), cfg(), _check_public() (+77 more)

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
Cohesion: 0.21
Nodes (5): open_link(), detect(), _gpu(), ram_gb(), _run()

### Community 29 - "fileops.py"
Cohesion: 0.14
Nodes (29): _alias(), _ask(), check_read(), check_write(), _describe(), _existing(), FileError, home() (+21 more)

### Community 31 - "test_flux.py"
Cohesion: 0.15
Nodes (10): SentenceSplitter, speakable(), split(), test_flux_avec_outil_de_l_appareil(), refuse(), test_long_debut_coupe_a_la_virgule(), test_nombres_non_coupes(), test_phrases_regroupees_et_propres() (+2 more)

### Community 32 - "Integration"
Cohesion: 0.10
Nodes (6): Integration, split_list(), _chunks(), DiscordIntegration, on_message(), TelegramIntegration

### Community 34 - ".ask"
Cohesion: 0.11
Nodes (9): Assistant, _live_get(), _live_put(), available(), available(), chat_ctx(), available(), test_consignes_stables_dans_le_temps() (+1 more)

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
Cohesion: 0.15
Nodes (22): call(), _decode(), no(), test_capture_ecran_reduite(), test_capture_fenetre_active(), test_corbeille(), test_creer_dossier_sans_accord(), test_deplacer() (+14 more)

### Community 41 - "API : intégrations et réglages"
Cohesion: 0.15
Nodes (11): trigger(), add_integration(), change_password(), edit_integration(), IntegrationIn, maildigest_refresh(), oauth_set_app(), OAuthAppIn (+3 more)

### Community 42 - "asyncio"
Cohesion: 0.27
Nodes (8): report_generate(), ReportIn, collect_stats(), _fmt(), generate_report(), render_markdown(), scheduler(), _summarize()

### Community 43 - "JarvisPhonePlugin"
Cohesion: 0.19
Nodes (3): JarvisAppsPlugin, App, JarvisPhonePlugin

### Community 44 - "Discord : commandes de l'application"
Cohesion: 0.29
Nodes (7): build_tree(), answer_message(), explain_message(), jarvis_command(), chunks(), send(), where()

### Community 46 - "agents.py"
Cohesion: 0.10
Nodes (13): busy(), last_tools(), run(), flush(), on_delta(), _short(), start(), stop() (+5 more)

### Community 47 - "Studio : interface code & 3D"
Cohesion: 0.08
Nodes (55): animateTo(), api(), blobUrl(), closeFile(), code, codeChat, codeCol, esc() (+47 more)

### Community 49 - "Unité de code (projets, exécution, IA de code)"
Cohesion: 0.05
Nodes (72): ask(), _cli(), ensure(), graph_file(), GraphError, info(), installed(), _newest_source() (+64 more)

### Community 52 - "mobile.py"
Cohesion: 0.15
Nodes (10): mobile_info(), mobile_latest(), mobile_pair(), mobile_pair_code(), PairIn, apk_info(), check_code(), _lan_ips() (+2 more)

### Community 53 - "studio3d.py"
Cohesion: 0.06
Nodes (48): go(), s3d_status(), _as_obj(), build(), _f(), _front_matter(), part(), r_arbre() (+40 more)

### Community 54 - "backup.py"
Cohesion: 0.18
Nodes (16): BackupError, create(), _db_ok(), delete(), _describe(), list_backups(), loop(), _path() (+8 more)

### Community 55 - "memauto.py"
Cohesion: 0.06
Nodes (51): load_memories(), save_memories(), del_memory(), lifespan(), build_prompt(), busy(), cfg(), _clean_fact() (+43 more)

### Community 56 - "_st"
Cohesion: 0.28
Nodes (6): base_ctx(), context_for(), remember_source(), reset_contexts(), _save_state(), test_contexte_fixe()

### Community 57 - "delete"
Cohesion: 0.25
Nodes (7): revoke_api_token(), del_integration(), del_token(), delete(), delete_conversation(), delete_file(), tasks_delete()

### Community 58 - "Installeur Windows (install.ps1)"
Cohesion: 0.46
Nodes (7): Fail(), Install-Jarvis(), Invoke-Py(), Ask(), Ok(), Say(), Warn()

### Community 61 - "_hardware"
Cohesion: 0.22
Nodes (7): create(), CreateModelIn, _hardware(), ModelIn, pull(), select(), _sse()

### Community 74 - "Minuteurs programmables"
Cohesion: 0.15
Nodes (25): list_timers(), call_tool(), cancel(), cfg(), create(), _describe(), find(), _fire() (+17 more)

### Community 75 - "assistant.py"
Cohesion: 0.11
Nodes (15): light_select(), routing_hint(), _unfinished(), _flux(), refuse(), test_capture_montree_au_modele(), test_capture_sans_vision(), test_ecran_aiguille() (+7 more)

### Community 76 - "goalmode.py"
Cohesion: 0.16
Nodes (25): _task_tool(), clear(), _goal_block(), load(), _loop(), execute(), new_task(), note() (+17 more)

### Community 78 - "Client PC : mise à jour automatique"
Cohesion: 0.22
Nodes (8): work(), build_info(), compare(), frozen(), install(), on_start(), relaunch(), _sha256()

### Community 79 - "approvals.py"
Cohesion: 0.14
Nodes (14): add(), decide(), describe(), items(), _load(), needs_approval(), _save(), _builtin() (+6 more)

### Community 84 - ".request"
Cohesion: 0.08
Nodes (13): _b64decode(), _body(), GoogleIntegration, one(), MicrosoftIntegration, _sender(), _utc_to_local(), day_range() (+5 more)

### Community 85 - "asyncio"
Cohesion: 0.10
Nodes (16): call_tool(), _dur(), _seconds(), _youtube_search(), BackupIn, backups_cancel_restore(), backups_create(), backups_delete() (+8 more)

### Community 86 - "browser.py"
Cohesion: 0.11
Nodes (19): approval_args(), auto_install_on_boot(), check_confirmation(), _clean_text(), format_element(), format_snapshot(), _install_sync(), installed() (+11 more)

### Community 87 - "db.py"
Cohesion: 0.14
Nodes (11): cancel_restore(), bk(), _evil_zip(), _names(), test_api_reservee_au_panel(), test_archive_etrangere(), test_archive_piegee(), test_contenu_et_exclusions() (+3 more)

### Community 88 - "devicectl.py"
Cohesion: 0.15
Nodes (15): call(), find_app(), _foreground_window(), installed_apps(), _jpeg_b64(), list_apps(), media(), _norm() (+7 more)

### Community 89 - "apps.py"
Cohesion: 0.18
Nodes (11): available(), build(), call_tool(), _digits(), _yt_first(), run(), test_appareil_seulement(), test_appel_et_messages_prepares() (+3 more)

### Community 90 - "Request"
Cohesion: 0.28
Nodes (6): no_cache_panel(), oauth_providers(), oauth_start(), OAuthStartIn, _redirect_uri(), webhook()

### Community 91 - "_Speaker"
Cohesion: 0.12
Nodes (3): _Speaker, test_interruption_arrete_la_suite(), test_phrases_dites_dans_l_ordre()

### Community 92 - "test_navigateur.py"
Cohesion: 0.14
Nodes (12): engaging(), resolve_public(), sensitive_field(), _words(), private_ip(), test_actions_engageantes(), test_actions_libres(), test_adresses_privees() (+4 more)

### Community 94 - "test_fastpath.py"
Cohesion: 0.08
Nodes (21): _ask(), fakes(), _meteo_simulee(), _scenario(), run(), test_alarme_et_rappel_reels(), test_appli_introuvable(), test_arguments() (+13 more)

### Community 95 - "chatstream.py"
Cohesion: 0.14
Nodes (9): close_session(), deliver(), open_session(), chat(), chat_result(), chat_stream(), lines(), ChatIn (+1 more)

### Community 96 - "_do"
Cohesion: 0.22
Nodes (11): _act(), _approved(), cfg(), _do(), _element(), _goto(), Session, _settle() (+3 more)

### Community 97 - "Engine"
Cohesion: 0.14
Nodes (5): BrowserError, Engine, shutdown(), nav(), test_fermeture_apres_inactivite()

### Community 99 - "json"
Cohesion: 0.19
Nodes (6): last_restore(), _report_restore(), cmd_run(), apply_pending(), pending(), safe_relpath()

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
Cohesion: 0.19
Nodes (6): client(), data_dir(), no_ollama(), refuse(), pytest_sessionfinish(), token()

### Community 107 - "main"
Cohesion: 0.29
Nodes (5): main(), call_js(), on_drop(), on_loaded(), watch_updates()

### Community 108 - "FakeUser32"
Cohesion: 0.20
Nodes (4): FakeUser32, grab(), keys(), profil()

### Community 110 - "test_outils_a_la_demande.py"
Cohesion: 0.29
Nodes (3): more_tools(), test_le_modele_charge_les_minuteurs(), test_more_tools()

### Community 113 - "enter_engaging"
Cohesion: 0.40
Nodes (3): enter_engaging(), search_field(), test_entree_dans_un_champ()

### Community 114 - "profile"
Cohesion: 0.50
Nodes (3): light_mode(), profile(), test_profil_modele()

### Community 116 - "lru_victims"
Cohesion: 0.50
Nodes (3): idle_victims(), lru_victims(), test_sessions_limitees()

### Community 117 - "delete"
Cohesion: 0.50
Nodes (3): del_timer(), goal_clear(), s3d_goal_clear()

## Knowledge Gaps
- **36 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `VoiceEngine` connect `Client PC : moteur vocal` to `main`, `Client PC : lien avec Blender`, `Client PC : sonnerie des minuteurs`, `typing`, `Client PC : API de la fenêtre`, `Client PC : connexion au serveur`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Should `Pont Blender (bridge.py, dans Blender)` be split into smaller, more focused modules?**
  _Cohesion score 0.06784260515603799 - nodes in this community are weakly interconnected._
- **Why does `Database` connect `Base de données SQLite (db.py)` to `db.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Should `Cerveau de l'assistant + recherche web + onglets` be split into smaller, more focused modules?**
  _Cohesion score 0.125 - nodes in this community are weakly interconnected._
- **Why does `TelegramIntegration` connect `Integration` to `integrations/__init__.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Panel web (app.js)` be split into smaller, more focused modules?**
  _Cohesion score 0.06429548563611491 - nodes in this community are weakly interconnected._
- **Should `Base de données SQLite (db.py)` be split into smaller, more focused modules?**
  _Cohesion score 0.06778846153846153 - nodes in this community are weakly interconnected._