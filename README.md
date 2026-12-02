# J.A.R.V.I.S — assistant IA 100 % local

Jarvis est un assistant personnel qui tourne **sur votre serveur** avec **Ollama** :
aucune donnée n'est envoyée à un service d'IA externe.

| Composant | Rôle |
|---|---|
| **Serveur** (`server/`) | API, cerveau (Ollama + appel d'outils), mémoire, reconnaissance vocale (Whisper), synthèse vocale (Piper), intégrations, rapports journaliers, compteur de tokens |
| **Panel web** | Tableau de bord, chat vocal avec la boule animée, **configurateur de modèles Ollama**, intégrations, rapports, historique, mémoire, jetons des PC |
| **Client PC** (`client/` → `Jarvis.exe`) | Écoute « **Hey Jarvis** », enregistre la demande, affiche la **boule animée** qui réagit quand vous parlez et quand Jarvis répond |
| **Studio** (`/studio/`) | Unité de code et unité 3D du serveur : des IA dédiées programment et modélisent, vous regardez en direct |
| **Appli Android** (`mobile/`) | Chat, voix, photos, minuteurs, sur le téléphone |

```
 ┌──────────────── PC Windows ────────────────┐          ┌──────────────────── Serveur ─────────────────────┐
 │  Jarvis.exe                                │  HTTP    │  jarvis_server (FastAPI)                          │
 │  micro → openWakeWord « Hey Jarvis »       │ ───────► │  /api/stt   Whisper  ─┐                           │
 │        → détection de fin de parole (VAD)  │          │  /api/chat  Ollama ◄──┴─ outils : e-mail, Discord, │
 │  boule animée ◄── niveau audio             │ ◄─────── │             WhatsApp, Instagram, Telegram, Slack,  │
 │  haut-parleur ◄── voix (Edge/Kokoro/Piper) │  /api/tts│             Messenger, Home Assistant, webhooks    │
 └────────────────────────────────────────────┘          │  SQLite : tokens, conversations, rapports        │
                                                         │  Panel web  http://serveur:8765                  │
                                                         └──────────────────────────────────────────────────┘
```

---

## 1. Installer le serveur — une seule commande

### Linux (Debian, Ubuntu, Fedora, Arch, Raspberry Pi OS)

```bash
curl -fsSL https://raw.githubusercontent.com/jsprpg/J.A.R.V.I.S/main/install.sh | sudo bash
```

> Depuis un clone : `sudo ./install.sh`. Pour installer depuis un autre dépôt (une copie du projet) :
> `JARVIS_REPO=https://github.com/compte/depot.git` devant la commande.

L'installeur :

1. installe les paquets système, **Ollama** et un environnement Python isolé ;
2. affiche un **menu de choix** :
   - **panel** : panel web complet *ou* API seule ;
   - **modèle Ollama** : liste avec la RAM nécessaire, recommandation selon votre machine (★), ou n'importe quel modèle de la bibliothèque Ollama ;
   - **port**, **voix** (Whisper + Piper) et taille du modèle Whisper ;
   - **mot de passe** du panel ;
3. télécharge le modèle, crée le service `systemd` (ou un lancement en arrière-plan dans un conteneur ou sous WSL), ouvre le port dans le pare-feu ;
4. affiche l'adresse du panel et **le jeton à saisir dans le client PC**.

Installation sans questions :

```bash
curl -fsSL …/install.sh | sudo bash -s -- --yes --model qwen2.5:7b --port 8765 --password 'MonMotDePasse' --panel on --voice on
```

Options : `--model`, `--port`, `--password`, `--panel on|off`, `--voice on|off`, `--whisper small`,
`--ollama-url http://gpu-box:11434` (Ollama sur une autre machine), `--dir /opt/jarvis`, `--yes`,
`--https jarvis.mondomaine.fr` (HTTPS automatique), `--tailscale` (voir *Utiliser Jarvis hors de chez soi*).

### Windows (serveur sur un PC Windows)

```powershell
irm https://raw.githubusercontent.com/jsprpg/J.A.R.V.I.S/main/install.ps1 | iex
```

Le menu est le même. Python et Ollama sont installés via `winget` s'ils manquent, et Jarvis démarre
automatiquement à l'ouverture de session.

### Commande d'administration (Linux)

```
jarvis status | start | stop | restart | logs
jarvis token "PC du salon"      # nouveau jeton pour un client PC
jarvis passwd                   # changer le mot de passe du panel
jarvis model qwen2.5:14b        # télécharger et activer un autre modèle
jarvis update | uninstall
jarvis https jarvis.mondomaine.fr  # HTTPS avec Caddy et Let's Encrypt (accès hors de chez soi)
jarvis tailscale                   # installer Tailscale (réseau privé, sans ouvrir de port)
```

### Serveur sans carte graphique (beaucoup de RAM, pas de GPU)

Sur un processeur, la vitesse dépend surtout des paramètres **actifs** à chaque mot. Les modèles « MoE » (mélange d'experts) sont gros, donc intelligents, mais n'activent qu'une petite partie de leurs paramètres. Ils restent rapides sur CPU, à condition d'avoir la RAM pour les charger.

Quand aucune carte graphique utilisable n'est détectée (NVIDIA ou Radeon dédiée ; les puces intégrées ne servent pas à Ollama), l'installeur affiche cette liste et coche ★ celle qui convient à votre RAM. Le panel la montre en premier dans *Modèles IA*.

| Modèle | Fichier | RAM conseillée | Paramètres actifs | Sur CPU |
|---|---|---|---|---|
| `granite4:micro-h` | 1,9 Go | 4 Go | 3 Md | très rapide |
| `qwen3:4b` | 2,5 Go | 6 Go | 4 Md | rapide, très bon en français |
| `granite4:tiny-h` | 4,2 Go | 8 Go | 1 Md sur 7 (MoE) | très rapide |
| `ministral-3:8b` | 6,0 Go | 10 Go | 8 Md | correct, français natif |
| `gpt-oss:20b` | 13,8 Go | 20 Go | 3,6 Md sur 21 (MoE) | rapide, excellent raisonnement |
| `gemma4:26b` ★ 32 Go | 18,7 Go | 28 Go | ~4 Md sur 25 (MoE) | rapide, **voit les images** : le plus complet pour Jarvis |
| `qwen3:30b` | 18,6 Go | 28 Go | 3 Md sur 30 (MoE) | le plus rapide de sa taille, texte seulement |
| `qwen3-next:80b` | 50,4 Go | 64 Go | 3 Md sur 80 (MoE) | rapide, grande qualité |
| `gpt-oss:120b` | 65,4 Go | 96 Go | 5,1 Md sur 117 (MoE) | correct, le plus intelligent |

Tous ces modèles savent appeler les outils de Jarvis (e-mails, fichiers, onglets, Blender…).

Gemma 4 26B A4B est conseillé à partir de 32 Go car il **voit** :
- il lit les images et les images clés des vidéos ;
- il vérifie les rendus Blender ;
- avec un modèle texte seul comme qwen3:30b, il faudrait charger en plus un modèle de vision, donc davantage de RAM.

Il figure aussi dans la liste GPU, pour une carte de 24 Go.

- **Réglages automatiques** : sur un serveur sans GPU, choisir l'un de ces modèles coupe la *réflexion* (ou la met au minimum pour gpt-oss, qui ne peut pas la couper). Sur CPU, cette réflexion multiplie le temps de réponse. Le modèle est aussi gardé en mémoire 1 h, pour ne pas recharger des dizaines de Go depuis le disque à chaque question. Les deux se changent dans *Modèles IA > Réglages de génération*.
- **Forcer une liste** : `install.sh --cpu` ou `--gpu`, ou `JARVIS_PROFILE=cpu` sous Windows.
- **Conseils** : de la RAM rapide (DDR5, plusieurs canaux) compte plus que le nombre de cœurs. Gardez une fenêtre de contexte de 8 192 tokens. La reconnaissance vocale Whisper `small` ou `base` tourne bien sur CPU.

### Jarvis plus rapide sur les petites machines

Avant d'écrire le premier mot, le modèle relit ses consignes et la liste de ses outils, soit environ 3 000 tokens. Sur un petit processeur, cette relecture prend 20 à 60 secondes. Jarvis s'organise pour ne pas la refaire à chaque question. Tout est actif par défaut et se règle dans *Modèles IA > Vitesse*, qui affiche aussi les temps mesurés.

| Accélération | Ce qu'elle évite |
|---|---|
| **Réponses instantanées** | L'heure, la date, pause, morceau suivant, volume, minuteur (« minuteur de 10 minutes »), « ouvre l'application… », itinéraire et « mets … sur YouTube Music » répondent tout de suite, sans l'IA. De même pour les minuteurs (« annule le minuteur », « combien de temps reste-t-il ? », « mets le minuteur en pause »), les alarmes (« réveille-moi demain à 6 h 30 », « mets une alarme à 18 h »), les rappels (« rappelle-moi dans 20 minutes de sortir le linge »), les calculs simples (« combien font 12 fois 7 ? », « 15 % de 80 »), « mets du jazz » (recherche YouTube Music) et la météo (« quel temps fait-il à Lyon ? », « est-ce qu'il va pleuvoir demain ? »), lue sur le service gratuit Open-Meteo : seul le nom de la ville est envoyé. Une ville par défaut se règle dans *Vitesse > Ville pour la météo* ; sans elle, « quel temps fait-il ? » part à l'IA. Une phrase plus complexe part à l'IA comme avant |
| **Préchauffage** | Au démarrage, le modèle est chargé et ses consignes sont préparées d'avance : la première question ne paie pas ce temps |
| **Consignes stables** | L'heure et les consignes ponctuelles sont placées à la fin du message. Le début du prompt reste identique d'une question à l'autre et Ollama réutilise ce qu'il a déjà calculé |
| **Conversation prolongée** | Chaque question prolonge exactement la précédente, outils compris : seule la nouvelle question est lue |
| **Taille de contexte fixe** | Changer `num_ctx` d'un appel à l'autre forçait Ollama à recharger le modèle (20 s sur GPU, bien plus sur CPU). Chaque modèle garde maintenant une seule taille |
| **Voix en continu** | Jarvis commence à parler dès sa première phrase écrite (et même dès la première virgule d'un long début), pendant que la suite s'écrit. Sur le PC, le téléphone et le panel. Pour lui couper la parole : « Hey Jarvis » sur PC, ou toucher la boule sur le téléphone |
| **Mode léger** | Seuls les outils utiles à la demande sont envoyés : une question simple tient en 1 300 tokens au lieu de 3 100. Il s'active automatiquement pour les modèles hybrides (granite4-h, qwen3.5, qwen3-next) et Llama 3, qui ne peuvent pas réutiliser la liste complète |

Mesure sur un processeur limité à 4 cœurs avec `qwen3.5:4b`, pour une conversation de 6 questions : **356 s avant, 95 s maintenant**. « Quelle heure est-il ? » est passé de 77 s à 0,01 s. Sur carte graphique, avec `gemma4:12b`, une question suivante lit ses consignes en 0,4 s au lieu de 3,5 s.

La *fenêtre de contexte* ne doit pas être agrandie « au cas où ». Selon la machine, passer de 8 192 à 16 384 tokens peut rendre la lecture trois fois plus lente.

### Mettre Jarvis sur un serveur, pas à pas

1. **Choisir la machine.** Un PC ou un mini-PC allumé en permanence, un serveur maison, ou un VPS. Linux (Ubuntu / Debian) est recommandé. Le modèle tourne sur cette machine :
   - 16 Go de RAM pour un modèle 7-8B ;
   - 8 Go de mémoire graphique pour gemma4:12b sur GPU.

   Sans carte graphique, l'installeur propose des modèles optimisés CPU (voir ci-dessous). Vous pouvez aussi faire pointer Jarvis vers l'Ollama d'un autre PC avec `--ollama-url`.
2. **Installer**, en SSH sur le serveur :
   ```bash
   curl -fsSL https://raw.githubusercontent.com/jsprpg/J.A.R.V.I.S/main/install.sh | sudo bash
   ```
   Répondez au menu (modèle, port, mot de passe). À la fin, l'installeur affiche l'adresse du panel et un **jeton** pour le PC.
3. **Ouvrir le panel** : `http://IP-DU-SERVEUR:8765`. Allez dans *Client PC* pour télécharger `Jarvis.exe` et créer d'autres jetons.
4. **Brancher le PC** : lancez `Jarvis.exe`, puis dans ⚙ indiquez l'adresse `http://IP-DU-SERVEUR:8765` et le jeton.
5. **Accès depuis l'extérieur** (facultatif) : Tailscale (`sudo jarvis tailscale`) ou HTTPS sur votre domaine (`sudo jarvis https jarvis.mondomaine.fr`). Pas à pas dans *Utiliser Jarvis hors de chez soi* ci-dessous. N'ouvrez jamais le port 8765 en HTTP sur Internet.
6. **Sécuriser** : choisissez un mot de passe du panel solide (`jarvis passwd`), et un jeton par PC, révocable dans *Client PC*.

Vos données (réglages, comptes connectés, conversations, fichiers) sont dans `/var/lib/jarvis` : la page *Sauvegardes* du panel les archive chaque jour (voir plus bas). Le code, lui, est dans `/opt/jarvis` et se remplace à chaque mise à jour.

### Utiliser Jarvis hors de chez soi (téléphone en 4G/5G)

Chez vous, le téléphone parle à Jarvis par le Wi-Fi (`http://192.168.x.x:8765`). Dehors, il lui faut un chemin sûr
jusqu'au serveur. Deux solutions, à choisir selon votre cas. N'ouvrez jamais le port 8765 sur Internet : il est en HTTP simple.

**Solution A — Tailscale (la plus simple, aucun port à ouvrir, aucun nom de domaine)**

1. Sur le serveur : `sudo jarvis tailscale` (ou `--tailscale` pendant l'installation). Tailscale est installé, rien n'est connecté à votre place.
2. Toujours sur le serveur : `sudo tailscale up`, ouvrez le lien affiché et connectez-vous à **votre** compte Tailscale (gratuit pour un usage personnel).
3. Sur le téléphone : installez l'appli **Tailscale** (Play Store) et connectez-vous avec le même compte.
4. Dans l'appli Jarvis, adresse du serveur : `http://<nom-du-serveur>:8765` (ou l'adresse `100.x.y.z` donnée par `tailscale ip -4`).

Seuls vos appareils connectés à votre compte voient Jarvis. Pour du HTTPS dans ce réseau privé :
`sudo tailscale serve --bg 8765`, puis indiquez l'adresse `https://<nom>.<réseau>.ts.net` dans *Paramètres > Adresse publique*.

**Solution B — votre nom de domaine en HTTPS (accessible partout, utile aussi pour les webhooks WhatsApp, Slack…)**

1. **Un nom de domaine** : par exemple `jarvis.mondomaine.fr` (chez votre registraire), ou un sous-domaine gratuit d'un service de DNS dynamique (DuckDNS…) si l'IP de votre box change.
2. **Le DNS** : créez un enregistrement `A` de ce nom vers l'IP publique de votre box (et `AAAA` pour l'IPv6 si vous l'utilisez).
3. **La box** : redirigez les ports **80 et 443** (TCP) vers l'IP locale du serveur. Le port 8765 reste fermé.
4. **Le serveur** :
   ```bash
   sudo jarvis https jarvis.mondomaine.fr
   # ou pendant l'installation : … | sudo bash -s -- --https jarvis.mondomaine.fr
   ```
   L'installeur met en place **Caddy** devant Jarvis. Caddy obtient et renouvelle tout seul le certificat Let's Encrypt. Le flux de la voix en continu (`/api/chat/stream`) passe sans mise en tampon, donc Jarvis parle dès sa première phrase. L'adresse publique de Jarvis est réglée au passage : liens de connexion Google/Microsoft, appairage de l'appli mobile.
5. **Vérifier** : ouvrez `https://jarvis.mondomaine.fr` depuis le téléphone en 4G. Le certificat est obtenu à la première visite ; si ça échoue, vérifiez le DNS et la redirection des ports, puis `journalctl -u caddy`.
6. **Le téléphone** : dans l'appli Jarvis, adresse `https://jarvis.mondomaine.fr`. Elle fonctionne alors chez vous comme dehors.

Un Caddyfile existant est conservé : le site de Jarvis y est simplement importé (`/etc/caddy/jarvis.caddy`). Si le Caddyfile était celui d'origine du paquet, il est remplacé, et l'ancien est gardé dans `/etc/caddy/Caddyfile.avant-jarvis`.

### Sauvegardes et restauration

Page **Sauvegardes** du panel :

- **Sauvegarder maintenant**, et une **sauvegarde automatique chaque jour** à l'heure de votre choix (3 h 30 par défaut). Les 7 dernières sauvegardes automatiques sont gardées (réglable). Les sauvegardes manuelles restent jusqu'à ce que vous les supprimiez.
- **Contenu** : réglages, base (conversations, journal, rapports), mémoires, jetons, comptes connectés, validations, minuteurs, tâches. En option : les projets de code et de 3D, et les fichiers lus. La base est copiée par l'API de sauvegarde de SQLite, donc l'archive est cohérente même si Jarvis travaille pendant ce temps.
- **Exclus**, car retéléchargés ou recréés tout seuls : Blender installé, modèles Whisper, voix, dépendances des projets (`node_modules`, environnements Python), images Docker, fichiers temporaires.
- **Télécharger** l'archive pour la garder ailleurs que sur le serveur (clé USB, autre PC). Elle **contient vos secrets** (mot de passe chiffré, jetons, comptes connectés) : ne la partagez pas.
- **Restaurer** depuis une sauvegarde de la liste ou depuis un fichier `.zip` envoyé. L'archive est d'abord vérifiée : une archive piégée, avec des chemins `../`, est refusée sans rien écrire. Une **sauvegarde de sécurité** de l'état actuel est faite avant. La restauration s'applique au **redémarrage de Jarvis** (bouton *Redémarrer maintenant*). Ensuite, le mot de passe du panel et les appareils connectés sont ceux de la sauvegarde.

Seule une session du panel peut créer, télécharger ou restaurer une sauvegarde, jamais un jeton d'API. Les archives sont rangées dans `data/backups` (`/var/lib/jarvis/backups` sous Linux).

### Mises à jour en un clic

Le panel a une page **Mises à jour** :
- elle compare la version installée au dernier commit de la branche `main` du dépôt GitHub et liste les nouveautés ;
- un badge apparaît dans le menu dès qu'une version est disponible ;
- le bouton **Mettre à jour maintenant** télécharge le nouveau code, installe les dépendances et redémarre Jarvis, en une minute environ, en affichant la progression. Vos données sont conservées.

| Installation | Fonctionnement du bouton |
|---|---|
| Linux avec systemd (cas normal) | Jarvis, qui tourne sans droits, dépose une demande. Le service root `jarvis-update` fait `git pull`, met à jour les dépendances et redémarre Jarvis. Jarvis ne peut donc jamais devenir root. |
| Linux sans systemd (conteneur, WSL) | La boucle de lancement fait la mise à jour puis relance Jarvis. |
| Windows | Jarvis télécharge la nouvelle version (git ou archive GitHub), puis se relance. |

- **Garde-fous** : la mise à jour suit uniquement l'historique (*fast-forward*). Elle s'arrête sans rien toucher si des fichiers ont été modifiés sur le serveur. Seule une session du panel peut la lancer, pas un jeton d'API.
- **En ligne de commande** : `sudo jarvis update`.
- **Logiciel PC** : quand le serveur a une version plus récente de `Jarvis.exe`, le logiciel affiche **« Nouvelle version du logiciel » → Mettre à jour**. Il télécharge l'exe depuis le serveur, vérifie son empreinte SHA-256, prend sa place et se relance. On peut aussi vérifier dans ⚙ > *Mise à jour du logiciel*.

### Publier une nouvelle version (sur le PC de développement)

1. **Le serveur et ses fonctionnalités** :
   ```powershell
   git add -A
   git commit -m "Ce qui a changé"
   git push
   ```
   Chaque serveur voit la nouveauté dans *Mises à jour* (vérification au plus toutes les 30 min, ou bouton *Rechercher*).
2. **Le logiciel PC**, quand il a changé :
   ```powershell
   powershell -ExecutionPolicy Bypass -File client\publish.ps1
   ```
   Le script vérifie que tout est poussé, compile `Jarvis.exe` (en y gravant version, commit et empreinte), puis crée une *release* GitHub. Le bouton *Mettre à jour* des serveurs récupère cet exe, et chaque PC propose ensuite sa mise à jour. Prérequis, une seule fois : `winget install GitHub.cli` puis `gh auth login`.

Pensez à augmenter `__version__` (dans `server/jarvis_server/__init__.py` et `client/jarvis_client/__init__.py`) pour les versions importantes.

---

## 2. Le panel web

`http://IP-DU-SERVEUR:8765`

- **Tableau de bord** : tokens consommés aujourd'hui (entrée et sortie), comparaison avec la veille, cumul, graphique sur 7, 14, 30 ou 90 jours (avec vue tableau), répartition par source et par modèle.
- **Rapport des e-mails** : le courrier trié par Jarvis (importants, à lire, indésirables, arnaques suspectées, réponses proposées), toujours prêt (voir ci-dessous).
- **Parler à Jarvis** : chat texte et vocal avec la boule animée (micro du navigateur, HTTPS requis hors `localhost`). Le trombone, le glisser-déposer ou le copier-coller joignent un fichier ; un lien collé est lu automatiquement. Jarvis cherche aussi sur internet quand il le faut (voir « Recherche sur internet »).
- **Fichiers & vidéos** : tout ce que Jarvis a lu (documents, images, audio, vidéos, liens), avec résumé, contenu extrait et bouton « Demander » (voir ci-dessous).
- **Modèles IA (configurateur Ollama)** :
  - choix du modèle actif ;
  - téléchargement avec barre de progression ;
  - suppression et fiche technique (contexte, capacités) ;
  - réglages : température, top_p, `num_ctx`, `keep_alive`, mode réflexion, mémoire de conversation, outils ;
  - personnalité (prompt système) ;
  - création de **modèles personnalisés** (équivalent d'un Modelfile).
- **Intégrations** : ajout, test, activation et désactivation des comptes (voir ci-dessous).
- **Rapports** : planification (heure, résumé IA, envoi par e-mail, Discord, Telegram, etc.), génération manuelle, export Markdown.
- **Historique**, **Mémoire** (« Jarvis, souviens-toi que… »), **Client PC** (jetons, téléchargement de l'exe), **Journal**, **Paramètres** (nom, langue, URL d'Ollama, Whisper, choix de la voix avec écoute, vitesse, hauteur, initiatives, mot de passe).

### Mémoire automatique

Jarvis retient aussi **tout seul** les faits durables qu'on lui confie en passant : proches (« ma sœur Camille… »), habitudes, préférences (y compris sur sa façon de répondre), projets, lieux, travail. Activée par défaut, elle se coupe d'une case sur la page **Mémoire**, où les faits appris seuls portent la marque **auto** et se suppriment un par un ou d'un coup (un fait supprimé n'est pas réappris tout seul).

- **Quand** : seulement au calme, quand Jarvis n'a reçu aucune question depuis 3 minutes (`memory_auto.idle_minutes`), une conversation à la fois ; une nouvelle question interrompt la relecture, qui reprend plus tard. Sur une petite machine, elle ne ralentit donc jamais une réponse.
- **Comment** : le modèle relit les nouveaux messages de l'utilisateur et répond en JSON structuré ; chaque fait est comparé aux souvenirs existants (pas de doublon, et un fait qui change — déménagement, nouveau travail — remplace l'ancien).
- **Jamais retenu** : mots de passe, codes, numéros de carte, IBAN, jetons, numéros de téléphone (consigne au modèle **et** filtre), ni le contenu des e-mails, messages, pages ou fichiers lus par Jarvis (seuls les messages de l'utilisateur sont relus), ni les informations sensibles sur d'autres personnes. Les messageries (Discord, WhatsApp…) et les webhooks, où d'autres personnes écrivent, ne sont jamais relus.

---

## 3. Client PC — `Jarvis.exe`

### Compiler l'exécutable

Sur un PC Windows avec Python 3.10 ou plus :

```powershell
powershell -ExecutionPolicy Bypass -File client\build.ps1            # → client\dist\Jarvis.exe
powershell -ExecutionPolicy Bypass -File client\build.ps1 -Publish   # + copie dans server\data\downloads
```

Avec `-Publish`, le bouton **Télécharger Jarvis.exe** apparaît dans le panel (page Client PC). Sur un serveur
Linux, copiez l'exe dans `/var/lib/jarvis/downloads/`.

### Utilisation

1. Lancez `Jarvis.exe`. Au premier démarrage, renseignez l'**adresse du serveur** et le **jeton** (panel → Client PC).
2. Dites **« Hey Jarvis »** : un signal sonore retentit et la boule passe au cyan.
3. Faites votre demande. Jarvis détecte la fin de votre phrase, la boule devient violette pendant la réflexion,
   puis orange quand il répond à voix haute. Elle **pulse au rythme de votre voix et de la sienne**.
4. En **mode conversation**, Jarvis réécoute quelques secondes après sa réponse, sans qu'il faille redire « Hey Jarvis ».

Vous pouvez aussi cliquer sur la boule (ou appuyer sur Espace) pour parler sans le mot d'activation, cliquer pendant
qu'il parle pour l'interrompre, ou taper une demande au clavier.

Réglages (⚙) : sensibilité du mot d'activation, choix du micro, voix (Piper sur le serveur ou voix Windows hors
ligne), signal sonore, toujours au premier plan.

| État de la boule | Couleur |
|---|---|
| En veille | bleu, respiration lente |
| Réveil / écoute | cyan, réagit à votre voix |
| Réflexion | violet, rotation rapide |
| Parle | orange, pulse avec la voix |
| Erreur | rouge |

### Onglets : documents, vidéos, pages web

Jarvis peut **afficher** des choses dans des onglets du logiciel. La fenêtre s'élargit, Jarvis reste à gauche et les onglets s'ouvrent à droite :

- « **Mets-moi** la bande-annonce de Dune sur YouTube », « **montre-moi** le tableur des ventes », « **ouvre** wikipedia.org/wiki/Vannes », « ouvre la vidéo à 1:25 », « **ferme** les onglets ». Jarvis cherche lui-même la vidéo sur YouTube si besoin.
- **Vous-même** : glissez un fichier sur la zone des onglets, utilisez le bouton **＋** (Ctrl+O : adresse web, fichier du PC ou demande libre), cliquez sur une pièce jointe, sur un lien d'un message ou sur le bouton ▸ qui suit une réponse de Jarvis. Un fichier glissé sur la colonne de gauche est **joint** au prochain message, pas affiché.

| Contenu | Affichage |
|---|---|
| PDF | visionneuse intégrée (pages, zoom, recherche, impression) |
| Images | ajustées à la fenêtre ; un clic zoome à 100 % |
| Vidéos et sons (mp4, webm, mov, mp3, wav, m4a, ogg, flac…) | lecteur avec avance rapide ; les formats non lisibles s'ouvrent avec le lecteur Windows |
| YouTube, Vimeo, Dailymotion, TikTok | lecteur officiel du site, démarrage au moment demandé |
| Pages web | dans l'onglet ; les sites qui l'interdisent (GitHub, Google…) s'ouvrent dans une fenêtre séparée |
| Word, Excel, PowerPoint, texte, code | texte lu par Jarvis, avec titres, tableaux et numéros de page ; bouton « Ouvrir avec Windows » |

Pour tout fichier lu, le bouton **Texte lu par Jarvis** montre son résumé et le contenu extrait. Pour une vidéo, c'est la transcription : un clic sur un horodatage y renvoie la vidéo. Les vidéos se mettent **en pause quand vous dites « Hey Jarvis »** ou quand il parle, puis reprennent. Ctrl+W ferme l'onglet et Ctrl+Tab passe au suivant.

Sécurité : les fichiers passent par un petit serveur local, accessible seulement depuis ce PC (127.0.0.1) et protégé par une clé aléatoire. Il ne sert que des images, vidéos, sons, PDF, modèles 3D et du texte brut. Les pages web sont isolées dans l'onglet. Jarvis ne peut pas ouvrir d'adresse de votre réseau local, et « Ouvrir avec Windows » refuse les exécutables et les scripts.

Les **modèles 3D** (glb, gltf, stl, obj, fbx, ply) s'affichent aussi dans un onglet. On les fait tourner à la souris, avec les boutons rotation automatique, fil de fer et fond clair, et leurs dimensions s'affichent.

### Logiciels 3D : Blender

Jarvis sait utiliser **Blender**, installé sur le PC du logiciel. Demandez-lui par exemple :

- « Dans Blender, crée un bonhomme de neige avec un chapeau noir et montre-moi le rendu »
- « Fais une table en bois avec quatre pieds noirs »
- « Mets le nez sur la tête, rends l'écharpe plus grosse, refais le rendu »
- « Fais un rendu de face en Cycles »
- « Exporte en STL pour l'impression 3D »
- « Enregistre le projet sous chalet »
- « Importe ce modèle : C:\…\voiture.glb »

Jarvis ouvre Blender (sa fenêtre reste visible : la scène se construit sous vos yeux) et pilote la scène de plusieurs façons :

- il crée des objets (cube, sphère, cylindre, cône, pyramide, tore, plan, texte, lumières, caméra) avec leurs couleurs, matériaux (métal, verre, lumineux), arrondis, subdivisions, répétitions, symétries et découpes ;
- il les pose au sol, les empile ou les colle à la surface d'un autre objet (« le nez sur la face de la tête ») ;
- il fait le rendu (EEVEE rapide ou Cycles photoréaliste), avec un cadrage, une lumière et un ciel automatiques. **Jarvis regarde l'image** pour vérifier son travail, et le rendu s'ouvre dans un onglet ;
- il exporte en glb, gltf, stl, obj, fbx, ply ou blend ; le modèle s'ouvre dans la visionneuse 3D ;
- il enregistre et rouvre des projets.

Tout est rangé dans `Documents\Jarvis 3D` (projets `.blend`, `Rendus`, `Exports`).

- **Installation** : Blender est détecté automatiquement (version portable dans `%LOCALAPPDATA%\Programs\Blender`, installation dans `Program Files`, Steam ou PATH). Sinon, indiquez le chemin de `blender.exe` dans les réglages du logiciel (section *Logiciels 3D*).
- **Fonctionnement** : le modèle tourne sur le serveur et Blender sur le PC. Quand Jarvis appelle un outil `blender_*`, le serveur le demande au logiciel PC (`/api/chat/continue`), qui l'exécute dans Blender via un pont local (127.0.0.1, clé aléatoire) et renvoie le résultat. Ces outils ne sont proposés qu'au logiciel PC, jamais au panel ni à l'API.
- **Sécurité** : Blender s'ouvre sans exécuter les scripts contenus dans les fichiers `.blend`. L'option *Autoriser Jarvis à écrire du code Python dans Blender* est désactivée par défaut. Même activée, ce code n'a accès qu'à `bpy`, `bmesh`, `mathutils`, `math` et `random` : ni fichiers, ni système, ni réseau.
- **Qualité** : elle dépend du modèle choisi. Un modèle de 12 milliards de paramètres construit des objets simples mais se trompe parfois de place ; corrigez-le en parlant (« mets les yeux sur la tête »). Un modèle plus grand donne de meilleures constructions.

### Votre écran et vos fichiers

- **Regarder l'écran** : « regarde mon écran », « qu'est-ce qui ne va pas sur mon écran ? », « aide-moi avec cette fenêtre ». Le logiciel capture l'écran principal (ou la fenêtre active), la réduit à 1280 px et la montre au modèle, qui décrit ce qu'il voit. La capture n'est faite **que sur votre demande**. Il faut un modèle avec vision (gemma4, par exemple) ; sinon Jarvis le dit.
- **Fichiers** : « cherche le fichier facture EDF », « qu'y a-t-il dans mes téléchargements ? », « ouvre le CV », « renomme scan001 en carte grise », « range ces photos dans un nouveau dossier », « mets ce fichier à la corbeille ». La recherche parcourt le Bureau, les Documents, les Téléchargements, les Images, les Vidéos et la Musique, avec une limite de 25 résultats et de 6 secondes.
- **Votre accord d'abord** : renommer, déplacer ou mettre à la Corbeille ouvre une boîte **Confirmer / Annuler** dans le logiciel. Sans réponse au bout de 2 minutes, ou si vous cliquez sur la boule, rien n'est fait. Jarvis ne supprime jamais définitivement : « supprimer » envoie à la **Corbeille de Windows**, et rien n'est écrasé.
- **Zones interdites** : les dossiers système (Windows, Program Files, ProgramData, AppData, Corbeille) sont refusés, même en lecture. Rien n'est modifié hors de votre profil, ni dans ses dossiers cachés ou principaux. Jarvis n'ouvre pas les programmes ni les scripts (.exe, .bat, .ps1…).

---

## 3 bis. Application Android

Jarvis existe aussi sur votre téléphone Android. On y retrouve la boule animée, et on peut lui parler, écrire, envoyer une photo ou un fichier. Il affiche aussi les images, vidéos et vidéos YouTube qu'il ouvre pour vous.

**Installer**

1. Dans le panel, ouvrez la page **Appli mobile**.
2. Scannez le QR code avec l'appareil photo du téléphone, ou ouvrez `http://<serveur>:8765/download/jarvis.apk`.
3. Android demande d'autoriser l'installation depuis le navigateur. C'est normal pour une application hors Play Store.

**Connecter le téléphone**

1. Dans le panel, cliquez sur **Générer un code** (6 chiffres, à usage unique, valable 10 minutes).
2. Dans l'application, saisissez l'adresse du serveur (par exemple `192.168.1.20:8765`), puis ce code.
3. Le téléphone reçoit son propre jeton d'accès. Vous pourrez le déconnecter depuis la même page du panel.

**Utilisation**

- **Parler** : touchez le micro ou la boule. L'enregistrement s'arrête tout seul après un silence. Le micro fonctionne même si le serveur est en simple `http://` sur le réseau local.
- **Tout activer en une fois** (Réglages ⋮, en haut) : un seul bouton pour tout préparer.
  - **Autorisations** : Android affiche à la suite celles du micro, des notifications, des SMS, des contacts et de l'agenda. Jarvis active ensuite « Hey Jarvis », les notifications appli fermée et les SMS mains libres.
  - **Accès spéciaux** : Android ne les accorde pas par une simple fenêtre. Jarvis ouvre donc, l'un après l'autre, chaque écran concerné : contrôle des applis, lecture des notifications, Ne pas déranger, réglages système (luminosité), batterie. Activez Jarvis, puis revenez : il passe tout seul au suivant.
  - **Suivi** : la liste montre ✓ pour ce qui est prêt et ○ pour ce qui manque. Le bouton affiche **Tout est prêt** quand il ne manque plus rien.
- **Actions en arrière-plan**, sans rien ouvrir à l'écran :
  - **Ce qu'il fait** : régler une alarme ou un minuteur de l'appli Horloge, allumer ou éteindre la lampe torche, activer ou couper Ne pas déranger, régler la luminosité, ajouter un événement à l'agenda du téléphone.
  - **Exemples** : « mets une alarme sur le téléphone à 7 h 45 », « allume la lampe », « active ne pas déranger ».
  - **Priorité** : Jarvis passe toujours par ces actions (ou les SMS mains libres, la musique) avant de piloter l'écran.
  - **Retour à l'écran de Jarvis** : quand il doit vraiment utiliser une autre appli, il revient de lui-même à la conversation une fois la tâche finie.
- **Mode conversation** (Réglages ⋮) : après chaque réponse, Jarvis vous écoute à nouveau.
- **Joindre** : le trombone propose une photo, l'appareil photo ou un fichier. Jarvis le lit comme sur le panel.
- **Affichage** : « montre-moi la vidéo de… » ouvre la vidéo dans l'application. Les pages web s'ouvrent dans le navigateur du téléphone.
- **Mises à jour** : quand le serveur propose une APK plus récente, l'application affiche **Nouvelle version → Installer**.
- **Notifications appli fermée** (Réglages ⋮, désactivé par défaut) : les minuteurs sonnent (boutons **Arrêter** / **+5 min**), et « Tâche terminée », « Validation demandée » ou le résultat d'une consigne programmée s'affichent, même appli fermée. Une petite notification discrète « Jarvis veille » reste alors présente : c'est elle qui garde la connexion au serveur, sans services Google. Quand l'appli est à l'écran, c'est elle qui sonne (pas de doublon). Sur certains téléphones (Xiaomi, Huawei…), retirez Jarvis de l'optimisation de batterie pour qu'Android ne coupe pas cette veille.
- **Partager vers Jarvis** : depuis n'importe quelle appli, **Partager → Jarvis**. Un texte ou un lien arrive dans la zone de saisie ; une photo, un PDF ou un autre fichier est envoyé au serveur et joint au prochain message.
- **Lire mes notifications** (Réglages ⋮ → **Autoriser**, puis activer Jarvis dans l'écran Android) : « ai-je reçu des messages ? », « que m'a écrit Marie ? ». Jarvis garde seulement les 50 dernières notifications, en mémoire (rien sur le disque), et ne les lit que si vous le demandez. Il ne répond jamais de lui-même à un message.
- **« Hey Jarvis »** (Réglages ⋮, désactivé par défaut) :
  - **Comment ça marche** : l'appli s'ouvre et vous écoute quand vous dites « Hey Jarvis ». Le mot est reconnu **sur le téléphone**, avec les mêmes modèles que le logiciel PC : aucun son n'est envoyé tant que vous n'avez pas parlé à Jarvis.
  - **Pendant l'écoute** : Android affiche l'indicateur du micro et une notification « Jarvis attend « Hey Jarvis » », avec un bouton **Arrêter**.
  - **Démarrage** : Android n'autorise l'écoute que si elle démarre appli ouverte. Ensuite, elle continue quand vous changez d'appli, mais pas après un redémarrage du téléphone : ouvrez Jarvis une fois.
  - **Depuis une autre appli** : Jarvis passe au premier plan si le **contrôle des applis** est activé. Sinon, une notification « Je vous écoute » s'affiche, à toucher.
  - **Réglages** : la **sensibilité** se règle, et **Tester** écoute 4 secondes puis affiche le score obtenu. Le modèle a été entraîné sur une prononciation anglaise (« hé djarvis ») : si le mot passe mal, baissez la sensibilité.
  - **Batterie** : l'écoute en continu consomme un peu.
- **SMS mains libres** (Réglages ⋮, désactivé par défaut ; demande les autorisations SMS et contacts) :
  - **Pour qui** : en voiture avec un kit mains libres. « Envoie à Paul que j'arrive dans 10 minutes » : Jarvis **envoie le SMS directement**, sans que vous touchiez le téléphone, puis dit à qui et quoi.
  - **Où le retrouver** : le message passe par Android et apparaît dans votre appli Messages comme un SMS envoyé. Les SMS sont utilisés par défaut ; WhatsApp ou une autre appli seulement si vous la nommez.
  - **Garde-fous** :
    - un SMS ne part que si **votre propre demande** dit d'envoyer un message. Le serveur le vérifie : un texte lu dans une notification, un e-mail ou à l'écran ne peut jamais en déclencher un ;
    - si plusieurs contacts correspondent, ou aucun, Jarvis demande au lieu d'envoyer ;
    - les numéros courts et surtaxés sont refusés ;
    - 3 SMS au plus par demande, et 3 par minute.
- **Contrôle des applis** (Réglages ⋮ → **Autoriser**, puis activer « Jarvis — contrôle des applis » dans l'écran Accessibilité d'Android) :
  - **Exemples** : « envoie à Paul sur WhatsApp que j'arrive », « active le Bluetooth », « ajoute du lait à ma liste dans Keep ».
  - **Comment il s'y prend** : Jarvis utilise vos applis comme vous. Il les ouvre, lit l'écran, appuie, écrit, fait défiler et revient en arrière, en vérifiant l'écran après chaque action.
  - **Bandeau** : « **Jarvis pilote le téléphone** » reste visible pendant qu'il agit. **Arrêter** le bloque pendant une minute.
  - **Votre accord** : toute action qui vous engage (envoyer, payer, acheter, supprimer, publier, appeler, confirmer…) s'affiche à l'écran, et c'est vous qui touchez **Autoriser** ou **Refuser**.
  - **Interdits** :
    - il ne tape jamais de mot de passe, de code ni de numéro de carte ;
    - il ne pilote pas les applis de banque, de paiement ou de mots de passe ;
    - le texte affiché à l'écran n'est jamais pris comme un ordre.
  - **Captures** : il peut joindre une capture de l'écran au modèle (Android 11 et plus) pour mieux s'y retrouver.
- **Réseau** : le téléphone doit être sur le même Wi-Fi que le serveur. Depuis l'extérieur, voir *Utiliser Jarvis hors de chez soi* (Tailscale, ou HTTPS avec `sudo jarvis https <domaine>`).

**Compiler l'APK** (sur le PC de développement : Node.js, JDK 21, SDK Android 35)

```powershell
mobile\build.ps1            # APK signée, rangée dans server\jarvis_server\mobile\
mobile\build.ps1 -Install   # puis installation sur le téléphone branché en USB
```

- **Version** : elle vient de `mobile/package.json`. Augmentez-la avant chaque nouvelle version : les téléphones comparent ce numéro pour proposer la mise à jour.
- **Clé de signature** : elle est créée au premier build dans `%USERPROFILE%\.jarvis\android\` et n'est jamais dans le dépôt. **Sauvegardez ce dossier** : sans cette clé, Android refusera d'installer une nouvelle version par-dessus l'ancienne. Il faudrait alors désinstaller l'application.
  `mobile\backup-key.ps1 -Destination E:\` (clé USB, disque externe) en crée une archive datée et vérifiée. La clé n'est ni déplacée ni modifiée. Tant que ce n'est pas fait, `build.ps1` affiche un avertissement. L'archive contient aussi le mot de passe de la clé : gardez-la hors ligne. Pour restaurer, extrayez-la dans `%USERPROFILE%\.jarvis\`.
- **Livraison** : l'APK est commitée avec le serveur. Chaque serveur la reçoit donc avec ses mises à jour (bouton du panel ou `sudo jarvis update`).

### Piloter les autres applications (téléphone et PC)

Depuis l'application Android ou depuis `Jarvis.exe`, Jarvis agit avec les applications de l'appareil :

| Demande | Ce qui se passe |
|---|---|
| « Itinéraire à pied vers la tour Eiffel », « emmène-moi à la gare avec Waze » | Google Maps ou Waze s'ouvre sur l'itinéraire (voiture, à pied, vélo, transports) |
| « Mets *Get Lucky* sur YouTube Music », « cherche Daft Punk sur Spotify » | YouTube Music lance le morceau. Spotify et Deezer ouvrent la recherche |
| « Ouvre WhatsApp », « ouvre la calculatrice », « ouvre les paramètres » | L'application installée est retrouvée par son nom, puis ouverte |
| « Pause », « morceau suivant », « monte le son de 3 crans », « coupe le son » | Commande la lecture en cours, quelle que soit l'appli (touches multimédia) |
| « Appelle le 06 12 34 56 78 », « écris à Paul sur WhatsApp que j'arrive » | Le numéroteur ou la conversation s'ouvre, **pré-rempli** |

**Appels et messages** : Jarvis ne les envoie jamais lui-même. Il prépare l'appel, le SMS, le message WhatsApp ou l'e-mail, puis **c'est vous qui appuyez sur Appeler ou Envoyer**.

- Le panel web n'a pas accès aux applications de l'appareil : ces commandes passent par l'application Android ou par le logiciel PC.
- Sur PC, les applications sont celles du menu Démarrer. Les liens (Maps, YouTube Music…) s'ouvrent dans l'application associée, sinon dans le navigateur. Un cran de volume vaut environ 6 % (3 pressions de la touche volume de Windows).
- Sur Android, l'application doit être à jour (version 1.2.0 ou plus) pour ouvrir les autres applications.

---

## 3 ter. Minuteurs programmables

Jarvis programme des **minuteurs** (« mets un minuteur de 10 minutes pour les pâtes »), des **alarmes** (« réveille-moi demain à 7 h ») et des **rappels récurrents** (« tous les lundis à 9 h, rappelle-moi la réunion »). Un minuteur peut aussi porter une **consigne** : à l'heure dite, Jarvis l'exécute et lit le résultat, par exemple « à 7 h 30 en semaine, donne-moi la météo et mes e-mails importants ».

- **Où ça sonne** : dans le logiciel PC (bandeau, carillon, puis la voix de Jarvis), dans l'appli Android quand elle est ouverte (son et vibration) et dans le panel, sur n'importe quelle page. Les boutons **Arrêter** et **+5 min** sont disponibles partout.
- **Page Minuteurs du panel** : création (durée, heure et date, jours de la semaine), liste avec le compte à rebours, pause, annulation, et choix des intégrations à prévenir en plus (Discord, Telegram, e-mail…).
- **Fiabilité** : les minuteurs sont enregistrés dans `data/timers.json`. Après un redémarrage du serveur, un minuteur arrivé à échéance pendant l'arrêt sonne au retour. Une sonnerie oubliée s'éteint seule au bout de 5 minutes.

### Initiatives : briefing du matin

Jarvis peut prendre la parole de lui-même. Le **briefing du matin** (panel → Paramètres → **Initiatives** : activé ou non, heure, jours, ville pour la météo) rassemble l'agenda du jour (Google, Outlook), la météo (recherche web), les e-mails importants des dernières 24 h (rapport des e-mails), les **échéances** repérées dans le courrier et les minuteurs et rappels du jour. Le modèle en fait quelques phrases, dites à voix haute sur le PC et le téléphone et gardées dans l'Historique. Le bouton **Tester maintenant** l'annonce tout de suite.

- **Échéances** : en triant le courrier, Jarvis note les dates limites (facture à payer, rendez-vous, délai de réponse) dans `data/deadlines.json` ; le briefing les rappelle pendant la semaine qui précède.
- **Serveur éteint à l'heure prévue** : le briefing est rattrapé dans les 2 h qui suivent, sinon il attend le lendemain. Sans Ollama, une version simple (sans IA) est annoncée.
- Une **tâche de fond bloquée** (trois cycles en erreur ou sans progrès) est annoncée de la même façon (« Tâche bloquée »).

## 3 quater. Studio : unités de code et de 3D sur le serveur

Deux IA spécialisées travaillent **sur le serveur**, et vous les regardez faire en direct dans le **Studio**.

- **Accès** :
  - **Logiciel PC** : boutons `</>` et cube en haut de la fenêtre, ou ＋ → *Studio code* / *Studio 3D* dans les onglets. Le Studio s'ouvre dans un onglet.
  - **Panel** : lien *Studio code & 3D*, ou l'adresse `http://serveur:8765/studio/`.
  - **Par la voix** : « code-moi un jeu du serpent », « modélise une maison ». Jarvis confie alors le travail à l'unité concernée et ouvre l'onglet tout seul.
- **Sécurité** : seules vos propres interfaces peuvent confier des tâches de code ou de 3D : le panel, le logiciel PC, l'appli mobile et l'API avec un jeton. Les messageries et les webhooks n'y ont pas accès, car d'autres personnes peuvent y écrire. Elles gardent en revanche les minuteurs.
- **Modèle** : chaque unité peut utiliser son propre modèle, dans *Paramètres > Unités Code & 3D*. Par défaut, c'est celui de Jarvis. Un modèle « coder » (qwen2.5-coder, qwen3-coder…) écrit nettement mieux le code et les constructions 3D.

### Unité de code

- **Projets** : ils sont rangés sur le serveur dans `data/code/<projet>/`. Le Studio permet de les créer, renommer, décrire et mettre à la corbeille. On y gère aussi les fichiers et dossiers (créer, renommer, supprimer), et on peut télécharger un projet en zip.
- **Écriture en direct** : quand l'IA écrit, le fichier s'ouvre et le texte apparaît comme tapé (option *suivre l'IA*). Vous pouvez écrire dans l'éditeur en même temps : l'enregistrement est automatique, et l'IA relit un fichier avant de le modifier. L'éditeur colore la syntaxe de Python, JavaScript, HTML, CSS et du shell.
- **Discussion** : la colonne de droite sert à parler à l'IA de code du projet ouvert. Chaque étape s'y affiche : fichiers lus, écrits, commandes lancées.
- **Exécution du code** : elle est **désactivée par défaut**. On l'active projet par projet avec le bouton *Exécution* (une confirmation est demandée), jamais par l'IA. Les commandes tournent dans le dossier du projet, 60 s au plus (réglable), avec la sortie en direct et un bouton *Arrêter*. Elles ont les mêmes droits que le service Jarvis sur la machine : ne l'activez que pour du code que vous acceptez de faire tourner sur le serveur.
- **Suppressions** : un fichier supprimé va dans `.jarvis-trash/` du projet, et un projet supprimé dans `data/code/.corbeille/`. Rien n'est effacé définitivement par Jarvis.

### Réflexion en direct, mode objectif, environnement clos, graphe

- **Réflexion visible en direct** : dans la discussion de l'IA de code, la réflexion du modèle s'écrit au fil de l'eau dans un bloc pointillé, puis se replie (« Réflexion (N mots) », cliquer pour relire). Le texte de sa réponse s'affiche lui aussi pendant qu'elle l'écrit. La case **réflexion** en haut de la colonne active ou coupe cette réflexion longue : avec gemma4:12b, chaque étape prend alors plus de temps.
- **Mode objectif** (onglet *Objectif*) : vous décrivez le résultat voulu, et l'IA travaille **en continu**, cycle après cycle, jusqu'à l'atteindre. Chaque cycle suit le même chemin : prochaine étape du plan, code, tests, vérification, puis mise à jour du plan.
  - **Une base solide à chaque cycle** : l'IA repart de l'objectif, de son plan tenu dans `.jarvis/plan.md` (étapes cochées), du résumé des cycles précédents, du graphe du projet et de vos remarques.
  - **Pilotage** : boutons Pause, Reprendre et Arrêter. Un message envoyé pendant le travail devient une remarque prise en compte au cycle suivant.
  - **Fin** : l'IA s'arrête d'elle-même quand elle déclare l'objectif atteint et vérifié. Elle se met aussi en pause si elle tourne en rond (3 cycles sans rien produire) ou en cas d'erreurs répétées.
  - **Durée** : aucune limite de durée ni de nombre de cycles. Après un redémarrage du serveur, un objectif en cours reprend tout seul.
- **Environnement Linux clos** (Docker) : quand l'exécution est activée pour un projet, le code tourne dans un conteneur Debian propre au projet (Python 3, pytest, Node.js, Chromium, écran virtuel), et non plus directement sur le serveur.
  - **Isolation** : réseau interne sans aucune sortie (ni internet, ni la machine, ni les autres projets), mémoire, processeurs et nombre de processus limités, aucune capacité Linux, et le projet monté dans `/work`.
  - **Ce que l'IA y fait** : lancer des tests, démarrer un serveur web ou une application graphique en arrière-plan, et **prendre des photos** (capture d'une page web avec Chromium, ou de l'écran virtuel) qu'elle regarde pour vérifier son travail. Ces photos s'affichent dans la discussion.
  - **Installation de paquets** (`pip`, `npm`, `apt`) : c'est le seul moment où internet est ouvert, et seulement le temps de la commande.
  - **Pastille 🐧 du terminal** : démarrer, arrêter ou recréer le conteneur à neuf.
  - **Mise en place** : l'installeur Linux propose Docker (`--sandbox on`). Sur un serveur déjà installé : `sudo bash /opt/jarvis/install.sh --sandbox-only`, puis `sudo jarvis restart`. L'image fait environ 1,7 Go sur disque, et le Studio peut aussi la construire (bouton *Construire l'environnement clos*). Attention : le service Jarvis est ajouté au groupe `docker`, ce qui lui donne en pratique les droits administrateur sur la machine. Sans Docker, l'exécution se fait directement sur le serveur, comme avant.
- **Graphe du projet (Graphify)** : pour les gros projets, l'IA de code interroge un graphe de connaissances du code (`code_graph` : architecture, « où est quoi », qui appelle quoi, ce qui dépend d'un élément) au lieu de lire tous les fichiers.
  - **Construction** : le graphe est construit localement à partir du code, sans IA et sans rien envoyer, dans `data/code/.graphs/`. Il se met à jour tout seul quand des fichiers changent.
  - **Dans le Studio** : le nombre d'éléments et le lien « mettre à jour » s'affichent sous le nom du projet.

### Unité 3D

- **Blender sans écran** : Blender tourne *sur le serveur*. Le PC et le téléphone n'affichent que le résultat, sans rien calculer.
- **Affichage en direct** : après chaque modification, le Studio montre un **aperçu** (rendu Workbench, rapide, sans carte graphique) et une **vue 3D orientable** (souris : tourner, zoomer). L'activité de l'IA s'affiche aussi.
- **Projets et exports** : les projets `.blend`, les rendus et les exports (glb, stl, obj, fbx…) sont rangés dans `data/studio3d/`, et téléchargeables depuis le Studio. Les boutons *Nouvelle scène*, *Ouvrir*, *Enregistrer* et *Arrêter Blender* (qui libère la mémoire) agissent directement.
- **Blender s'installe tout seul** : s'il manque, la dernière version officielle est installée automatiquement.
  - **Mise à jour du serveur Linux** : `sudo jarvis update` ou le bouton du panel l'installe dans `/opt/blender`, avec ses bibliothèques système.
  - **Sinon** (Windows, ou serveur sans mise à jour en administrateur) : le serveur le télécharge lui-même dans `data/blender`, 30 s après le démarrage ou à la première demande. La progression s'affiche dans le Studio.
  - **Limites** : processeur x86_64 uniquement, environ 350 Mo à télécharger. On peut désactiver cette installation dans *Paramètres > Unités Code & 3D*.
  - **Installation manuelle** : `sudo bash /opt/jarvis/install.sh --blender-only`.
- **Skills de l'IA 3D** : pour de beaux modèles même avec un petit modèle de langage, elle dispose de deux aides.
  - **Recettes** (`blender_recipe`) : des objets courants construits d'un coup, aux bonnes proportions, avec des pièces bien placées et nommées. Elle les personnalise (tailles, couleurs, position, orientation) puis les retouche. Recettes disponibles : table, chaise, maison, arbre (feuillu ou sapin), bonhomme de neige, voiture, personnage, lampe, tasse, fusée, robot, lit, bibliothèque, sol, éclairage de studio.
  - **Fiches de savoir-faire** (`skill_read`), dans `server/jarvis_server/skills3d/` : méthode, proportions réelles, repères et rotations, couleurs et matériaux, personnages, bâtiments, véhicules, nature. L'IA les lit avant de construire. Vous pouvez en ajouter : un fichier Markdown avec `titre` et `description` en en-tête suffit.
- **Mode objectif 3D** (onglet *Objectif* de la colonne IA 3D) : l'IA 3D travaille en continu, par cycles.
  - **Un cycle** : lecture des fiches, plan pièce par pièce, construction avec les recettes, vérification sur l'aperçu, corrections.
  - **Fin** : jusqu'à une scène aboutie, avec les mêmes commandes que pour le code (pause, remarques, arrêt).
  - **Par la voix** : « en continu » ou « en mode objectif » le lance aussi depuis Jarvis.
  - **Exemple testé** : une scène d'hiver (maison, sapins, bonhomme de neige, voiture, éclairage) construite en 3 cycles.
- **Garde-fou** : si l'IA répète la même erreur, elle est priée de changer d'approche au 3e échec, puis la tâche s'arrête au 6e.
- **Qualité** : un modèle de 12 milliards de paramètres se trompe parfois sur les détails qu'il construit à la main. Les recettes évitent l'essentiel de ces erreurs. Un modèle plus grand, réglé pour l'unité 3D, fait mieux. Le logiciel PC peut toujours piloter le Blender de votre PC : dites « dans mon Blender ».

## 3 quinquies. Agent : tâches de fond

Pour une demande longue ou en plusieurs étapes, Jarvis travaille **seul, en arrière-plan**, et vous prévient à la fin. Exemples : recherche approfondie, comparatif, organisation d'un voyage, tri d'e-mails, veille.

- **Lancer** : « occupe-toi de… en arrière-plan », ou la page **Agent** du panel.
- **Comment il avance** : il suit le même moteur que le mode objectif du Studio. Il écrit un plan, avance cycle après cycle avec ses outils (web, fichiers, e-mails, agenda, minuteurs, unités de code et de 3D), et note ses trouvailles dans le plan.
- **Fin de la tâche** : le PC et le téléphone affichent et disent le résultat. Si la tâche est bloquée (trois cycles en erreur, ou sans rien produire), vous êtes prévenu aussi.
- **Validations** : il n'exécute **jamais** lui-même une action visible par d'autres, comme envoyer un message ou un e-mail, ajouter un événement à l'agenda, piloter la maison, déclencher un webhook ou marquer des e-mails comme lus. L'action est mise en attente, vous êtes prévenu, et vous la **validez** ou la **refusez** dans la page Agent. La tâche reçoit la réponse au cycle suivant.
- **Journal** : chaque outil utilisé par une IA de fond (tâches, code, 3D) y est noté, avec l'heure et le résultat.
- **Tout arrêter** : un bouton de la page Agent arrête d'un coup toutes les IA de fond et met en pause leurs objectifs. Par la voix : « arrête toutes les tâches ».
- **Mode léger** : si un outil manque pour la demande, le modèle charge lui-même la famille d'outils dont il a besoin (outil `tools_more`).

---

## 4. Intégrations

Chaque compte connecté donne de nouveaux **outils** au modèle (« Jarvis, lis mes mails non lus »,
« envoie sur Discord… »). Vous pouvez connecter **plusieurs comptes du même type**.

| Intégration | Ce que Jarvis peut faire | Réponses automatiques |
|---|---|---|
| **Compte Google** (connexion par fenêtre) | Gmail : non lus, recherche, lecture, envoi, marquer comme lu ; Agenda : événements, ajout d'événements | — |
| **Compte Microsoft** (connexion par fenêtre) | Outlook, Hotmail, Microsoft 365 : mails et calendrier | — |
| **Boîte mail** (IMAP/SMTP : OVH, Proton Bridge, etc.) | lister les non lus, rechercher, lire, envoyer | — |
| **Discord** (votre compte + bot) | `/jarvis` et clic droit « Demander à Jarvis » ou « Répondre avec Jarvis » dans **tous vos MP, groupes et serveurs** ; envoyer dans un salon, envoyer un MP, lire un salon | MP et mentions |
| **WhatsApp** (Cloud API Meta) | envoyer un message | messages reçus (webhook) |
| **Instagram** (compte pro) | envoyer un MP, statistiques du profil | MP reçus (webhook) |
| **Facebook Messenger** (Page) | envoyer un message | messages reçus (webhook) |
| **Telegram** (bot) | envoyer un message | messages reçus (sans webhook) |
| **Slack** (bot) | publier, lire un canal | mentions et MP (Events API) |
| **Home Assistant** | lister les appareils, lire un état, piloter (lumières, volets…) | — |
| **Webhook** (n8n, Zapier, Make, ntfy…) | déclencher une automatisation | requêtes entrantes avec secret |

Le panel affiche la procédure de chaque service et l'URL de webhook à recopier
(`https://votre-domaine/webhooks/<id>`). WhatsApp, Instagram, Messenger et Slack exigent une URL **HTTPS publique** :
utilisez Caddy, Nginx + Let's Encrypt ou Cloudflare Tunnel.

**Sécurité des réponses automatiques** : par défaut, les messages reçus de l'extérieur obtiennent une réponse
**sans aucun outil**. Seuls les expéditeurs listés dans « Expéditeurs autorisés », avec l'option
« Autoriser les outils » cochée, peuvent déclencher des actions. Cela empêche un inconnu de faire envoyer des
e-mails par Jarvis. Les webhooks Meta et Slack sont vérifiés par signature quand l'App Secret ou le Signing Secret
est renseigné.

---

### Connexion par fenêtre (Google, Microsoft)

Pas de mot de passe à recopier : dans **Intégrations**, cliquez sur **Compte Google** ou **Compte Microsoft**.

1. Une fenêtre s'ouvre sur la **vraie page de connexion** de Google ou de Microsoft. Vous vous connectez et vous acceptez les autorisations.
2. La fenêtre se ferme toute seule et le compte apparaît dans le panel.
3. Jarvis reçoit un **jeton d'accès** (OAuth 2.0 avec PKCE), renouvelé automatiquement. Il ne voit jamais votre mot de passe, et vous pouvez révoquer l'accès à tout moment depuis votre compte Google ou Microsoft.

**Première fois uniquement** : il faut déclarer Jarvis auprès de Google ou Microsoft, ce qui est gratuit et prend environ 5 minutes. Le panel affiche la procédure pas à pas et l'**adresse de redirection** à copier, puis vous collez l'ID client et le secret. Ensuite, il suffit de cliquer sur « Se connecter ».

Bon à savoir :

- **Google** n'accepte que des adresses HTTPS ou `localhost`. Ouvrez donc le panel en `http://localhost:8765` sur le serveur, ou renseignez une **adresse publique HTTPS** dans Paramètres.
- **Google en mode « Test »** demande de se reconnecter tous les 7 jours : c'est le rôle du bouton **Reconnecter**.
- **Panel ouvert depuis un autre appareil que le serveur** : si la fenêtre affiche « site inaccessible » après la connexion, copiez son adresse et collez-la dans le panel. La connexion se termine quand même.
- Jarvis demande confirmation avant d'envoyer un e-mail ou de créer un événement. Il traite le contenu des e-mails comme des données et n'obéit jamais aux instructions qu'ils contiennent.

### Analyser des milliers d'e-mails (Gmail, 10 000 et plus)

Demandez par exemple « Combien j'ai dépensé chez Amazon depuis un an ? », « Qui m'écrit le plus ? » ou « Quel est le plus gros budget que Pepper m'a demandé ? ». Jarvis utilise alors l'outil `google_analyze`.

**Côté Google, les requêtes sont découpées :**

- La liste des e-mails est paginée, par pages de 500 identifiants.
- Chaque e-mail est ensuite lu en parallèle (métadonnées seulement).
- Le débit est plafonné à 40 requêtes par seconde (réglable), pour rester sous le quota Gmail de 50 lectures par seconde.
- En cas d'erreur 429 ou 5xx, la requête est relancée automatiquement avec une attente croissante.
- Le jeton d'accès est renouvelé au besoin pendant la lecture.

**Le cache local évite de tout relire :** un e-mail déjà lu n'est jamais redemandé à Google. La deuxième analyse ne télécharge que les nouveaux messages.

**Côté IA, les chiffres sont calculés par le programme, pas par le modèle :**

1. L'IA prépare un plan : quels champs extraire (montant, projet…), quel calcul faire et quels mots-clés utiliser pour présélectionner les e-mails.
2. Elle extrait les faits par lots de 40 e-mails, en JSON strict (sorties structurées d'Ollama, température 0).
3. **Python calcule le résultat exact** : total, maximum avec les ex aequo, minimum, moyenne, comptage, regroupements « par … ».
4. L'IA rédige la réponse à partir de ces résultats.

Les questions qualitatives (« de quoi parlent mes e-mails avec Paul ? ») sont traitées par extraction exhaustive puis synthèse.

**Les longues analyses tournent en tâche de fond.** Si l'analyse dure plus de 25 secondes, Jarvis répond « analyse lancée ». La progression s'affiche dans le **tableau de bord**, avec le temps restant estimé et un bouton Annuler, et vous pouvez demander à Jarvis « où en est l'analyse ? ».

**Durée indicative :**

- La lecture prend environ 4 minutes pour 10 000 e-mails la première fois, puis elle est quasi instantanée grâce au cache.
- L'analyse IA prend environ 15 secondes par lot de 40 e-mails pertinents avec un modèle de 12 milliards de paramètres sur CPU ou GPU moyen.
- Ciblez avec un filtre Gmail (« depuis un an », « de Amazon »…) pour aller plus vite.

### Rapport des e-mails (chaque nuit à 2 h, mis à jour à chaque e-mail)

Dès qu'une boîte est connectée (Google, Microsoft ou IMAP), Jarvis trie votre courrier en continu, avec l'IA locale :

- **Relève** toutes les 2 minutes : seuls les nouveaux e-mails sont lus, spam compris. Les envoyés, brouillons et la corbeille sont exclus.
- **Tri de chaque e-mail** :
  - catégorie : **important** (action ou réponse attendue, échéance, argent, administration, sécurité du compte…), **à lire** ou **indésirable** (publicité, newsletter, spam) ;
  - **arnaque suspectée** : domaine qui imite une marque, demande de coordonnées bancaires… ;
  - résumé d'une phrase.
- **Réponses proposées** quand quelqu'un attend une réponse. Elles sont modifiables dans le panel. Le bouton « Créer le brouillon dans ma boîte » dépose la réponse en brouillon, dans la bonne conversation. **Rien n'est jamais envoyé sans vous.** Un brouillon ne prend jamais d'engagement à votre place (devis, paiement…).
- **Résumé réécrit à chaque nouvel e-mail** : la page « Rapport des e-mails » et la carte du tableau de bord sont toujours à jour.
- **À 2 h**, la journée écoulée (2 h → 2 h) est figée et **envoyée** :
  - par défaut, à la boîte mail elle-même ;
  - ou vers Discord, Telegram, etc. (réglable dans la page).
  - Une nouvelle journée commence ensuite.
  - Si le serveur était éteint à 2 h, le rapport part à son redémarrage, s'il a moins de 6 heures de retard.

Vous pouvez aussi demander à Jarvis « résume mes mails », « des mails importants cette nuit ? » ou « est-ce que j'ai reçu des arnaques ? ».

Les publicités de l'onglet Promotions de Gmail sont classées sans l'IA, pour ne pas occuper le modèle. Au-delà de 400 e-mails par jour, le surplus est classé par règles simples.

### Fichiers, images, vidéos et liens

Donnez un fichier à Jarvis de l'une de ces façons :

- dans le panel, avec le trombone du chat, en le glissant dessus ou en le collant ;
- depuis la page **Fichiers & vidéos** ;
- dans le client PC, avec le trombone ou en glissant le fichier sur la fenêtre. Il est joint à votre prochaine question, écrite ou dite à voix haute.

Jarvis lit le fichier en arrière-plan, le résume, puis répond à vos questions dessus. Il cite la page, la diapo ou le moment de la vidéo. Les questions suivantes de la même conversation s'appuient toujours sur ce fichier.

| Type | Ce que Jarvis en tire |
|------|-----------------------|
| PDF | Le texte de chaque page. Les pages scannées sont lues par le modèle de vision (OCR). |
| Word, OpenOffice, RTF, EPUB | Le texte, les titres et les tableaux. |
| Excel, CSV, OpenOffice Calc | Chaque feuille, ligne par ligne, pour répondre aux questions sur les chiffres. |
| PowerPoint, OpenOffice Impress | Chaque diapo, avec les notes de l'orateur. |
| Texte, code, HTML, JSON, sous-titres | Le contenu brut. |
| Images (photos, captures, scans) | Une description, plus le texte visible recopié. |
| Audio (mp3, wav, m4a…) | Une transcription horodatée par Whisper. La langue est détectée automatiquement. |
| Vidéos (mp4, mkv, mov, webm…) | La transcription de ce qui est dit, plus la description de 12 images clés : personnes, actions, texte à l'écran. |
| Archive ZIP | La liste du contenu, plus les fichiers texte qu'elle contient. |
| Liens | Les pages web et articles, les PDF en ligne, et les vidéos YouTube, Vimeo, TikTok, Dailymotion… Pour ces vidéos, Jarvis utilise les sous-titres quand ils existent, sinon la transcription, plus les images clés. |

**Pour lire un lien**, collez-le simplement dans la conversation, par exemple « résume cette vidéo https://youtu.be/… ». Vous pouvez aussi le coller dans la page Fichiers & vidéos.

**Modèles utilisés :**

- **Vision** (images, scans, images des vidéos) : votre modèle de conversation s'il voit les images (gemma4, qwen3.5…), sinon le plus léger des modèles de vision installés. Sans modèle de vision, seuls le texte et le son sont lus.
- **Recherche dans les longs documents** : `nomic-embed-text`, installé par l'installeur. Jarvis retrouve automatiquement les passages qui répondent à votre question.

**Sécurité :**

- Le contenu d'un fichier est traité comme une donnée : Jarvis n'obéit jamais aux instructions qu'il contient.
- Les liens vers le réseau local (box, NAS, `localhost`…) sont refusés.
- Jarvis ne lit aucun fichier de votre serveur, sauf dans les dossiers que vous autorisez explicitement (page Fichiers & vidéos → Réglages).

Réglages disponibles :

- nombre d'images analysées par vidéo ;
- durée maximale des vidéos (3 h par défaut) ;
- langue des transcriptions ;
- taille maximale des envois ;
- conservation des originaux : au-delà de 200 Mo, seul le contenu lu est gardé.

### Recherche sur internet (libre, sans compte)

Jarvis cherche sur internet quand la réponse demande une information récente ou qu'il ne connaît pas : actualité, météo, prix, horaires, résultats sportifs, personnes, produits. Il le fait aussi quand vous le demandez (« cherche sur internet… »). Il lit ensuite les meilleures pages et répond en citant ses sources. Aucun compte et aucune clé d'API ne sont nécessaires.

- **Moteurs** : SearXNG (votre instance), DuckDuckGo, Bing, puis Wikipédia, essayés dans l'ordre. Un moteur qui répond par une vérification anti-robot est mis en pause 15 minutes : Jarvis ne la contourne pas et passe au suivant.
- **Réglages** (*Paramètres > Recherche web*) : ordre et choix des moteurs, région, filtre adulte, nombre de pages lues (3 par défaut, 0 = extraits seulement). La zone *Tester* lance une recherche et affiche les résultats.
- **SearXNG**, recommandé sur un serveur : un métamoteur libre que vous hébergez vous-même, sans limite et sans dépendre d'un seul moteur. Par exemple avec Docker : `docker run -d --name searxng -p 127.0.0.1:8888:8080 searxng/searxng`. Activez ensuite le format JSON dans son `settings.yml` (`search: formats: [html, json]`) et indiquez `http://127.0.0.1:8888` dans *Recherche web*.
- **Logiciel PC** : « montre-moi les résultats pour… » ouvre la page de résultats dans un onglet ou une fenêtre, pour naviguer vous-même.
- **Confidentialité** : seule la recherche est envoyée au moteur, jamais vos e-mails ni vos fichiers. Le texte des pages est traité comme des données : Jarvis n'obéit pas aux instructions qu'il contient.

### Navigateur piloté par l'IA

Jarvis a son propre navigateur sur le serveur (Chromium sans écran) : « va sur le site de la SNCF et regarde les trains Paris-Lyon de demain matin », « ouvre example.com et dis-moi ce qu'il y a », « remplis le formulaire de contact ». Il ouvre la page, la lit (texte et liens, boutons et champs numérotés), clique, remplit des champs, choisit dans des listes, fait défiler, revient en arrière et regarde des captures d'écran. Chaque conversation ou tâche de fond a sa propre session, fermée après 10 minutes sans action (3 sessions au plus).

- **Installation** : optionnelle, proposée par les installeurs (`JARVIS_BROWSER=off` pour s'en passer). À la main : `pip install -r server/requirements-browser.txt`, puis Jarvis télécharge Chromium tout seul (environ 150 Mo) ; sous Linux, `python -m playwright install-deps chromium` en administrateur pour ses bibliothèques. Activé par défaut dès que Playwright est installé ; case à cocher dans *Paramètres > Navigateur piloté par l'IA*.
- **Jamais de mot de passe ni de paiement** : Jarvis refuse d'écrire un mot de passe, un identifiant, un numéro de carte, un IBAN ou un code de vérification. Vous les saisissez vous-même.
- **Votre accord avant d'agir** : envoyer un formulaire, acheter, réserver, publier, se connecter, s'inscrire ou accepter des conditions passe par une action à part (`browser_submit`). Dans une conversation, Jarvis décrit l'action et attend votre « oui » dans un nouveau message (sans lui, l'outil refuse). Dans une tâche de fond, l'action attend votre validation dans la page *Agent*.
- **Pas d'accès au réseau local** : tout le trafic du navigateur passe par un relais qui refuse les adresses privées ou locales (box, NAS, panel de Jarvis…), même après une redirection ou pour une image ou un script de la page.
- **Les pages sont des données** : Jarvis n'obéit jamais aux instructions écrites dans une page. Le navigateur n'est proposé que depuis vos interfaces (panel, logiciel PC, téléphone, API, tâches), jamais depuis une messagerie où d'autres personnes écrivent.

### Discord sur votre compte

Jarvis s'installe sur **votre profil Discord**. Il s'agit d'une application installée sur votre compte (« user-installed app »), la méthode officielle de Discord.

1. Sur [discord.com/developers](https://discord.com/developers/applications), créez une application (New Application), puis copiez le jeton dans l'onglet **Bot** (Reset Token). Laissez **Public Bot désactivé** pour être le seul à pouvoir l'installer.
2. Dans le panel, ouvrez **Intégrations**, choisissez **Discord**, collez le jeton et laissez l'option « Jarvis sur mon compte » cochée.
3. Cliquez sur **Ajouter à mon compte Discord**.

Vous disposez alors, partout où vous êtes (MP, groupes, n'importe quel serveur) :

- de la commande `/jarvis question:…`, dont la réponse est privée par défaut ;
- du clic droit sur un message, puis **Applications**, avec deux actions :
  - **Demander à Jarvis** : explique le message et suggère une réponse, visible par vous seul ;
  - **Répondre avec Jarvis** : Jarvis répond publiquement.

Vous êtes reconnu comme propriétaire de l'application, et seul le propriétaire a accès aux outils de Jarvis (e-mails, domotique, etc.).

> Pourquoi pas un « selfbot » avec le jeton de votre compte ? Les conditions de Discord interdisent
> l'automatisation des comptes utilisateurs, et le compte risque un bannissement définitif. L'application installée sur
> le profil offre le même usage, sans ce risque.

## 5. Voix de Jarvis

Choisissez la voix dans **Paramètres, rubrique Voix de Jarvis**, avec un bouton **Écouter** pour comparer et des réglages de vitesse et de hauteur.

| Moteur | Qualité | Fonctionnement | Voix |
|---|---|---|---|
| **Edge Neural** | studio | en ligne : le texte prononcé est envoyé à Microsoft | Rémy, Henri, Vivienne, Denise, Éloïse, Thierry (QC), Gérard (BE), Fabrice (CH), Ryan et Thomas (anglais britannique) |
| **Kokoro** | très bonne | 100 % local (modèle de 350 Mo) | Siwis HD (FR), George, Lewis, Daniel et Fable (anglais britannique, style « JARVIS ») |
| **Piper** | correcte | 100 % local, très léger | Tom, Siwis, UPMC, MLS, Gilles, Alan |

Une **voix de secours** locale prend le relais automatiquement si Internet est coupé ou si la voix choisie échoue.

## 6. Rapports journaliers et compteur de tokens

Chaque appel au modèle enregistre les tokens d'entrée (`prompt_eval_count`) et de sortie (`eval_count`)
renvoyés par Ollama, avec la source (client PC, panel, Discord, WhatsApp…), le modèle et la durée.

Chaque jour à l'heure choisie (23 h 55 par défaut), Jarvis génère un rapport qui contient :

- les tokens consommés (entrée, sortie, total, écart avec la veille, cumul) ;
- la répartition par source et par modèle, l'heure la plus active ;
- le nombre de conversations et de demandes, les canaux utilisés, les erreurs ;
- un **résumé rédigé par l'IA** des échanges de la journée (optionnel).

Le rapport est consultable dans le panel, téléchargeable en Markdown, et peut être **envoyé automatiquement**
par e-mail, Discord, Telegram, WhatsApp, Slack ou webhook. Vous pouvez aussi demander à Jarvis :
« combien de tokens j'ai consommés aujourd'hui ? ».

---

## 7. API

Documentation interactive : `http://serveur:8765/api/docs`. Authentification : cookie du panel, ou
`Authorization: Bearer <jeton>`.

| Méthode | Route | |
|---|---|---|
| POST | `/api/chat` | `{"message", "conversation_id"?}` → réponse, tokens, outils utilisés |
| POST | `/api/stt` | fichier audio → texte (Whisper) |
| POST | `/api/tts` | `{"text"}` → WAV (Piper) |
| GET | `/api/usage?days=14` | consommation de tokens |
| GET/POST | `/api/reports`, `/api/reports/generate` | rapports journaliers |
| GET/POST/DELETE | `/api/models…` | configurateur Ollama (pull en flux SSE) |
| GET/POST/PUT/DELETE | `/api/integrations…` | intégrations |

---

## 8. Développement

```bash
# Serveur
cd server
python -m venv .venv && .venv/bin/pip install -r requirements.txt -r requirements-voice.txt
JARVIS_DATA=./data .venv/bin/python -m jarvis_server setup --password MotDePasseDeTest --model qwen2.5:7b --create-token dev
JARVIS_DATA=./data .venv/bin/python -m jarvis_server run --port 8765

# Client
cd client
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m jarvis_client --debug
```

**Tests** : ils tournent sans Ollama, dans un dossier de données temporaire (jamais `server/data`). GitHub les relance à chaque envoi (`.github/workflows/tests.yml`), avec une vérification de la syntaxe JavaScript.

```bash
cd server
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

Structure :

```
server/jarvis_server/
  main.py          API FastAPI + panel + webhooks
  assistant.py     boucle LLM + outils + mémoire
  llm.py           client Ollama (chat, pull, create, show…)
  reports.py       rapports journaliers + planificateur
  speech.py        Whisper (STT) + Piper (TTS)
  integrations/    mail, discord, whatsapp, instagram, messenger, telegram, slack, homeassistant, webhook
  web/             panel (HTML/CSS/JS sans dépendance) + orb.js (la boule)
client/jarvis_client/
  voice.py         micro, « Hey Jarvis » (openWakeWord), VAD (Silero), lecture audio avec niveau
  app.py           fenêtre pywebview + pont JS
  ui/              interface du client (boule, transcription, réglages)
```

Ajouter une intégration : créer une classe qui hérite de `Integration` (champs, outils, `notify`,
`webhook`…) dans `server/jarvis_server/integrations/`, puis l'ajouter à `TYPES` dans `__init__.py`. Le panel
génère automatiquement le formulaire.
