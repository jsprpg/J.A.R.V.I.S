#!/usr/bin/env bash
# =============================================================================
#  J.A.R.V.I.S — installation serveur en une commande (Linux : Debian/Ubuntu,
#  Fedora/RHEL, Arch, Raspberry Pi OS)
#
#    curl -fsSL https://raw.githubusercontent.com/jsprpg/J.A.R.V.I.S/main/install.sh | sudo bash
#
#  ou depuis un clone du dépôt :   sudo ./install.sh
#
#  Options (toutes facultatives, sinon un menu interactif s'affiche) :
#    --model NOM          modèle Ollama (ex. qwen2.5:7b)
#    --port N             port du serveur (défaut 8765)
#    --password MDP       mot de passe du panel
#    --panel on|off       panel web (on) ou API seule (off)
#    --voice on|off       voix serveur : Whisper (reconnaissance) + Piper (synthèse)
#    --whisper TAILLE     tiny | base | small | medium | large-v3   (défaut small)
#    --ollama-url URL     utiliser un Ollama existant (autre machine / GPU)
#    --dir CHEMIN         dossier d'installation (défaut /opt/jarvis)
#    --cpu | --gpu        forcer la liste de modèles optimisés CPU (serveur sans carte
#                         graphique) ou GPU ; par défaut selon le matériel détecté
#    --yes                aucune question : valeurs par défaut
#    --blender on|off     installer Blender sur le serveur pour l'unité 3D (~400 Mo)
#    --blender-only       installer ou mettre à jour seulement Blender (ou : sudo jarvis blender)
#    --sandbox on|off     environnement Linux clos (Docker) où l'IA de code teste et prend des captures
#    --sandbox-only       installer seulement cet environnement (ou : sudo jarvis sandbox)
#    --https DOMAINE      HTTPS automatique (Caddy + Let's Encrypt) pour l'accès hors de chez soi ;
#                         le domaine doit pointer vers la box, ports 80 et 443 redirigés vers ce serveur
#    --https-only DOMAINE configurer seulement HTTPS sur une installation existante (ou : sudo jarvis https DOMAINE)
#    --tailscale          installer Tailscale (réseau privé, sans ouvrir de port) et expliquer la suite ;
#                         seul (ou : sudo jarvis tailscale), sur une installation existante
#    --update             mettre à jour une installation existante (code + dépendances
#                         + redémarrage), sans rien demander : c'est ce que fait le
#                         bouton « Mettre à jour » du panel (ou : sudo jarvis update)
# =============================================================================
set -euo pipefail

REPO_URL="${JARVIS_REPO:-https://github.com/jsprpg/J.A.R.V.I.S.git}"
BRANCH="${JARVIS_BRANCH:-main}"
INSTALL_DIR="/opt/jarvis"
DATA_DIR="/var/lib/jarvis"
SERVICE_USER="jarvis"

MODEL="" PORT="" PASSWORD="" PANEL="" VOICE="" WHISPER="" OLLAMA_URL="" ASSUME_YES=0 UPDATE_ONLY=0 NO_RESTART=0
PROFILE="" CPU_TUNING=0 BLENDER="" BLENDER_ONLY=0 SANDBOX="" SANDBOX_ONLY=0
HTTPS_DOMAIN="" HTTPS_ONLY=0 TAILSCALE=0

C0=$'\e[0m'; CB=$'\e[1m'; CC=$'\e[36m'; CG=$'\e[32m'; CY=$'\e[33m'; CR=$'\e[31m'; CD=$'\e[2m'
say()  { printf '%s\n' "${CC}▸${C0} $*"; }
ok()   { printf '%s\n' "${CG}✔${C0} $*"; }
warn() { printf '%s\n' "${CY}!${C0} $*"; }
die()  { printf '%s\n' "${CR}✘ $*${C0}" >&2; exit 1; }

ask() {  # ask "Question" "défaut" -> REPLY
  local q="$1" def="${2:-}"
  if [[ $ASSUME_YES -eq 1 ]]; then REPLY="$def"; return; fi
  printf '%s' "${CB}?${C0} $q ${CD}[${def}]${C0} " > /dev/tty
  read -r REPLY < /dev/tty || REPLY=""
  REPLY="${REPLY:-$def}"
}

ask_secret() {
  local p1 p2
  while true; do
    printf '%s' "${CB}?${C0} Mot de passe du panel (6 caractères min.) : " > /dev/tty
    read -rs p1 < /dev/tty; echo > /dev/tty
    printf '%s' "${CB}?${C0} Confirmez : " > /dev/tty
    read -rs p2 < /dev/tty; echo > /dev/tty
    [[ ${#p1} -ge 6 && "$p1" == "$p2" ]] && { PASSWORD="$p1"; return; }
    warn "Les mots de passe ne correspondent pas ou sont trop courts."
  done
}

banner() {
  cat <<'EOF'

       ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
       ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
       ██║███████║██████╔╝██║   ██║██║███████╗
  ██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
  ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
   ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
        Assistant IA local — installation serveur
EOF
  echo
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --model) MODEL="$2"; shift 2 ;;
      --port) PORT="$2"; shift 2 ;;
      --password) PASSWORD="$2"; shift 2 ;;
      --panel) PANEL="$2"; shift 2 ;;
      --voice) VOICE="$2"; shift 2 ;;
      --whisper) WHISPER="$2"; shift 2 ;;
      --ollama-url) OLLAMA_URL="$2"; shift 2 ;;
      --dir) INSTALL_DIR="$2"; shift 2 ;;
      --cpu) PROFILE="cpu"; shift ;;
      --blender) BLENDER="$2"; shift 2 ;;
      --blender-only) BLENDER_ONLY=1; BLENDER="on"; shift ;;
      --sandbox) SANDBOX="$2"; shift 2 ;;
      --sandbox-only) SANDBOX_ONLY=1; SANDBOX="on"; shift ;;
      --gpu) PROFILE="gpu"; shift ;;
      --https) HTTPS_DOMAIN="$2"; shift 2 ;;
      --https-only) HTTPS_DOMAIN="$2"; HTTPS_ONLY=1; shift 2 ;;
      --tailscale) TAILSCALE=1; shift ;;
      --yes|-y) ASSUME_YES=1; shift ;;
      --update) UPDATE_ONLY=1; ASSUME_YES=1; shift ;;
      --no-restart) NO_RESTART=1; shift ;;
      -h|--help) sed -n '2,33p' "$0"; exit 0 ;;
      *) die "Option inconnue : $1" ;;
    esac
  done
  [[ -t 0 || -e /dev/tty ]] || ASSUME_YES=1
}

detect_system() {
  [[ $EUID -eq 0 ]] || die "Lancez l'installation avec sudo."
  [[ "$(uname -s)" == "Linux" ]] || die "Ce script est prévu pour Linux. Sous Windows, utilisez install.ps1."
  RAM_GB=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
  GPU="aucun"
  if command -v nvidia-smi >/dev/null 2>&1; then
    GPU="NVIDIA $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)"
  elif lspci 2>/dev/null | grep -iE 'vga|3d|display' | grep -qiE 'radeon (rx|pro|vii)|instinct|navi [0-9]+|vega (10|20)'; then
    GPU="AMD (ROCm)"            # carte dédiée uniquement : les puces graphiques intégrées ne servent pas à Ollama
  fi
  ARCH=$(uname -m)
  HAS_SYSTEMD=0
  [[ -d /run/systemd/system ]] && HAS_SYSTEMD=1
  ok "Système : $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}") · $ARCH · ${RAM_GB} Go RAM · GPU : $GPU"
}

install_packages() {
  say "Installation des paquets système…"
  if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq python3 python3-venv python3-pip git curl ca-certificates zstd sudo procps nodejs >/dev/null
  elif command -v dnf >/dev/null; then
    dnf install -y -q python3 python3-pip git curl zstd sudo procps-ng nodejs >/dev/null
  elif command -v pacman >/dev/null; then
    pacman -Sy --noconfirm --needed python python-pip git curl zstd sudo procps-ng nodejs >/dev/null
  else
    warn "Gestionnaire de paquets inconnu : vérifiez que python3 (≥ 3.10), venv, git et curl sont installés."
  fi
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || die "Python 3.10 ou plus récent est requis."
  ok "Paquets système prêts"
}

fetch_code() {
  local here
  here="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
  if [[ -n "$here" && -f "$here/server/jarvis_server/main.py" ]]; then
    if [[ "$here" != "$INSTALL_DIR" && -d "$here/.git" ]]; then
      # clone complet du dépôt local (version enregistrée = dernier commit) : le bouton « Mettre à jour »
      # du panel suivra ensuite le même dépôt distant (origin)
      say "Copie du dépôt depuis $here…"
      git config --global --add safe.directory "$here" 2>/dev/null || true
      git config --global --add safe.directory "$here/.git" 2>/dev/null || true
      rm -rf "$INSTALL_DIR.new"
      git clone -q "$here" "$INSTALL_DIR.new" || die "Copie du dépôt impossible."
      local origin
      origin="$(git -C "$here" remote get-url origin 2>/dev/null || echo "$REPO_URL")"
      git -C "$INSTALL_DIR.new" remote set-url origin "$origin"
      [[ -d "$INSTALL_DIR/venv" ]] && mv "$INSTALL_DIR/venv" "$INSTALL_DIR.new/venv"
      rm -rf "$INSTALL_DIR"
      mv "$INSTALL_DIR.new" "$INSTALL_DIR"
    elif [[ "$here" != "$INSTALL_DIR" ]]; then
      say "Copie des fichiers depuis $here…"
      mkdir -p "$INSTALL_DIR"
      cp -a "$here/server" "$here/install.sh" "$INSTALL_DIR/"
    fi
  elif [[ -d "$INSTALL_DIR/.git" ]]; then
    say "Mise à jour du code…"
    git -C "$INSTALL_DIR" pull --ff-only -q
  else
    say "Téléchargement de Jarvis ($REPO_URL)…"
    git clone -q --depth 1 -b "$BRANCH" "$REPO_URL" "$INSTALL_DIR" || die "Clonage impossible. Définissez JARVIS_REPO=<url du dépôt>."
  fi
  ok "Code installé dans $INSTALL_DIR"
}

install_ollama() {
  if [[ -n "$OLLAMA_URL" ]]; then
    ok "Ollama distant utilisé : $OLLAMA_URL"
    return
  fi
  OLLAMA_URL="http://127.0.0.1:11434"
  if ! command -v ollama >/dev/null 2>&1; then
    say "Installation d'Ollama…"
    curl -fsSL https://ollama.com/install.sh | sh
  fi
  if [[ $HAS_SYSTEMD -eq 1 ]]; then
    systemctl enable --now ollama >/dev/null 2>&1 || true
  elif ! curl -fs "$OLLAMA_URL/api/version" >/dev/null 2>&1; then
    nohup ollama serve >/var/log/ollama.log 2>&1 &
  fi
  for _ in $(seq 1 30); do
    curl -fs "$OLLAMA_URL/api/version" >/dev/null 2>&1 && break
    sleep 1
  done
  curl -fs "$OLLAMA_URL/api/version" >/dev/null 2>&1 || die "Ollama ne répond pas sur $OLLAMA_URL"
  ok "Ollama $(curl -fs "$OLLAMA_URL/api/version" | sed -E 's/.*"version":"([^"]+)".*/\1/') opérationnel"
}

choose_options() {
  echo
  printf '%s\n' "${CB}━━━ Configuration ━━━${C0}"

  # --- Panel web ---------------------------------------------------------------
  if [[ -z "$PANEL" ]]; then
    echo
    echo "  Interface de gestion :"
    echo "    1) Panel web complet — tableau de bord, chat vocal, modèles, intégrations, rapports (recommandé)"
    echo "    2) API seule — pas de site web (clients PC et intégrations uniquement)"
    ask "Votre choix" "1"
    [[ "$REPLY" == "2" ]] && PANEL="off" || PANEL="on"
  fi

  # --- Modèle Ollama -------------------------------------------------------------
  if [[ -z "$MODEL" ]]; then
    # Deux listes : avec carte graphique (GPU) ou optimisée CPU (serveur avec de la RAM mais sans GPU).
    # Sur CPU, la vitesse dépend des paramètres ACTIFS : les modèles « MoE » restent rapides malgré leur taille.
    local profile="gpu"; [[ "$GPU" == "aucun" ]] && profile="cpu"
    [[ -n "$PROFILE" ]] && profile="$PROFILE"
    while true; do
      local names sizes ram desc rec
      if [[ "$profile" == "cpu" ]]; then
        names=(granite4:micro-h qwen3:4b granite4:tiny-h ministral-3:8b gpt-oss:20b gemma4:26b qwen3:30b qwen3-next:80b gpt-oss:120b)
        sizes=(1.9 2.5 4.2 6.0 13.8 18.7 18.6 50.4 65.4)
        ram=(4 6 8 10 20 28 28 64 96)
        desc=("très rapide, petites machines" "très bon en français pour sa taille" "MoE 1 Md actif sur 7 : très rapide" "Mistral, français natif (dense, plus lent)" "MoE 3,6 Md actifs sur 21 : raisonnement + outils" "Gemma 4 MoE ~4 Md actifs : voit les images" "MoE 3 Md actifs sur 30 : le plus rapide (texte)" "MoE 3 Md actifs sur 80 : grande qualité" "MoE 5,1 Md actifs sur 117 : le plus intelligent")
        rec=0
        (( RAM_GB >= 6 )) && rec=1; (( RAM_GB >= 8 )) && rec=2; (( RAM_GB >= 20 )) && rec=4
        (( RAM_GB >= 28 )) && rec=5; (( RAM_GB >= 64 )) && rec=7; (( RAM_GB >= 96 )) && rec=8
        echo
        echo "  Modèle d'IA optimisé CPU (pas de carte graphique détectée) — RAM : ${RAM_GB} Go"
      else
        names=(llama3.2:3b qwen2.5:7b llama3.1:8b mistral-nemo:12b qwen2.5:14b mistral-small:24b gemma4:26b qwen2.5:32b llama3.3:70b)
        sizes=(2.0 4.7 4.9 7.1 9.0 14 18.7 20 43)
        ram=(4 8 8 12 16 24 24 32 64)
        desc=("très léger, petites machines / Raspberry Pi" "excellent en français + outils (recommandé)" "polyvalent, rapide" "Mistral, français natif" "plus intelligent" "très bonne qualité, GPU conseillé" "Gemma 4 26B A4B : voit les images, GPU 24 Go" "haut de gamme, GPU 24 Go" "qualité maximale")
        rec=1
        (( RAM_GB < 7 )) && rec=0
        (( RAM_GB >= 20 )) && rec=4
        (( RAM_GB >= 40 )) && rec=6
        echo
        echo "  Modèle d'IA (Ollama) — RAM détectée : ${RAM_GB} Go · GPU : $GPU"
      fi
      for i in "${!names[@]}"; do
        local mark="  "; [[ $i -eq $rec ]] && mark="${CG}★${C0} "
        local warnram=""; (( ${ram[$i]} > RAM_GB + 2 )) && warnram=" ${CY}(RAM insuffisante ?)${C0}"
        printf "   %s%d) %-18s %5s Go  %s%s\n" "$mark" $((i + 1)) "${names[$i]}" "${sizes[$i]}" "${desc[$i]}" "$warnram"
      done
      echo "     a) Autre modèle (saisir le nom Ollama)"
      if [[ "$profile" == "cpu" ]]; then echo "     0) Voir les modèles pour carte graphique"
      else echo "     0) Voir les modèles optimisés CPU (serveur sans carte graphique)"; fi
      ask "Votre choix" "$((rec + 1))"
      if [[ "$REPLY" == "0" ]]; then
        [[ "$profile" == "cpu" ]] && profile="gpu" || profile="cpu"
        continue
      elif [[ "$REPLY" =~ ^[aA]$ ]]; then
        ask "Nom du modèle (ex. gemma4:26b)" "${names[$rec]}"; MODEL="$REPLY"
      elif [[ "$REPLY" =~ ^[1-9]$ ]] && (( REPLY <= ${#names[@]} )); then
        MODEL="${names[$((REPLY - 1))]}"
      else
        MODEL="$REPLY"
      fi
      break
    done
  fi
  # Serveur sans GPU : réflexion coupée (minimale pour gpt-oss) et modèle gardé en mémoire 1 h
  if [[ "$GPU" == "aucun" || "$PROFILE" == "cpu" ]]; then
    CPU_TUNING=1
  fi

  # --- Port ---------------------------------------------------------------------
  [[ -z "$PORT" ]] && { ask "Port du serveur Jarvis" "8765"; PORT="$REPLY"; }
  [[ "$PORT" =~ ^[0-9]+$ ]] || die "Port invalide : $PORT"

  # --- Voix ---------------------------------------------------------------------
  if [[ -z "$VOICE" ]]; then
    echo
    echo "  Voix côté serveur (100 % locale) : Whisper pour comprendre, Piper pour parler."
    echo "  Nécessaire pour le client PC « Hey Jarvis ». (~1 Go de dépendances)"
    ask "Installer la voix ? (o/n)" "o"
    [[ "$REPLY" =~ ^[nN] ]] && VOICE="off" || VOICE="on"
  fi
  if [[ "$VOICE" == "on" && -z "$WHISPER" ]]; then
    local def="small"; (( RAM_GB < 6 )) && def="base"; [[ "$GPU" == NVIDIA* ]] && def="large-v3-turbo"
    ask "Taille du modèle Whisper (tiny/base/small/medium/large-v3-turbo)" "$def"; WHISPER="$REPLY"
  fi

  # --- Unité 3D : Blender sur le serveur ------------------------------------------
  if [[ -z "$BLENDER" ]]; then
    if [[ "$ARCH" != "x86_64" ]]; then
      BLENDER="off"
    else
      echo
      echo "  Unité 3D : une IA dédiée construit des scènes 3D dans Blender, ici sur le serveur (rien n'est"
      echo "  calculé sur votre PC), et vous la regardez faire en direct dans le Studio."
      local defb="o"; (( RAM_GB < 6 )) && defb="n"
      ask "Installer Blender sur le serveur (~400 Mo) ? (o/n)" "$defb"
      [[ "$REPLY" =~ ^[nN] ]] && BLENDER="off" || BLENDER="on"
    fi
  fi

  # --- Environnement Linux clos pour l'unité de code (Docker) ------------------------
  if [[ -z "$SANDBOX" ]]; then
    echo
    echo "  Unité de code : l'IA peut tester son code et prendre des captures d'écran dans un environnement"
    echo "  Linux clos (conteneur Docker sans internet). Le service Jarvis sera ajouté au groupe docker, ce"
    echo "  qui lui donne en pratique les droits administrateur sur cette machine."
    local defs="o"; (( RAM_GB < 4 )) && defs="n"
    ask "Installer l'environnement clos (Docker, ~1,7 Go) ? (o/n)" "$defs"
    [[ "$REPLY" =~ ^[nN] ]] && SANDBOX="off" || SANDBOX="on"
  fi

  # --- Mot de passe -----------------------------------------------------------
  if [[ -z "$PASSWORD" ]]; then
    if [[ $ASSUME_YES -eq 1 ]]; then
      # « || true » : head ferme le tube, tr reçoit SIGPIPE ; avec pipefail cela arrêterait l'installation
      PASSWORD="$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 14 || true)"
      GENERATED_PASSWORD=1
    else
      echo; ask_secret
    fi
  fi

  echo
  printf '%s\n' "  Récapitulatif : panel ${CB}${PANEL}${C0} · modèle ${CB}${MODEL}${C0} · port ${CB}${PORT}${C0} · voix ${CB}${VOICE}${C0}${WHISPER:+ (whisper $WHISPER)}"
  ask "Lancer l'installation ? (o/n)" "o"
  if [[ "$REPLY" =~ ^[nN] ]]; then die "Installation annulée."; fi
}

# ----- Blender sans écran pour l'unité 3D (dernière version officielle, /opt/blender) ---------------------------
install_blender() {
  [[ "$BLENDER" == "on" ]] || return 0
  if [[ "$(uname -m)" != "x86_64" ]]; then
    warn "Blender officiel n'existe que pour x86_64 : unité 3D indisponible sur $(uname -m)."; return 0
  fi
  say "Installation de Blender pour l'unité 3D…"
  if command -v apt-get >/dev/null; then
    apt-get install -y -qq xz-utils libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 \
      libice6 libx11-6 libxext6 >/dev/null || warn "Bibliothèques graphiques de Blender incomplètes."
  elif command -v dnf >/dev/null; then
    dnf install -y -q xz mesa-libGL mesa-libEGL libXi libXxf86vm libXfixes libXrender libxkbcommon libSM >/dev/null || true
  elif command -v pacman >/dev/null; then
    pacman -Sy --noconfirm --needed xz libxi libxxf86vm libxfixes libxrender mesa libxkbcommon libsm >/dev/null || true
  fi
  local base="https://download.blender.org/release" dir file ver
  dir="$(curl -fsSL "$base/" | grep -o 'Blender[0-9]*\.[0-9]*/' | sort -uV | tail -1)" \
    || { warn "Liste des versions de Blender inaccessible : unité 3D non installée."; return 0; }
  file="$(curl -fsSL "$base/$dir" | grep -o 'blender-[0-9.]*-linux-x64\.tar\.xz' | sort -uV | tail -1)"
  [[ -n "$file" ]] || { warn "Archive Blender introuvable dans $base/$dir"; return 0; }
  ver="${file%-linux-x64.tar.xz}"
  if [[ -x "/opt/$ver/blender" ]]; then
    ok "$ver déjà installé"
  else
    local tmp; tmp="$(mktemp -d)"
    say "Téléchargement de $file…"
    curl -fL --progress-bar -o "$tmp/$file" "$base/$dir$file" || { rm -rf "$tmp"; warn "Téléchargement de Blender impossible."; return 0; }
    tar -xJf "$tmp/$file" -C /opt && mv "/opt/${file%.tar.xz}" "/opt/$ver" 2>/dev/null || true
    rm -rf "$tmp"
  fi
  ln -sfn "/opt/$ver" /opt/blender
  if /opt/blender/blender -b --factory-startup --version >/dev/null 2>&1; then
    ok "Blender prêt : /opt/blender ($ver)"
  else
    warn "Blender installé mais ne démarre pas sans écran (bibliothèques manquantes ?) : voir /opt/blender/blender -b --version"
  fi
}

# ----- environnement Linux clos de l'unité de code (Docker + image jarvis-sandbox) -----------------------------
install_sandbox() {
  [[ "$SANDBOX" == "on" ]] || return 0
  say "Installation de l'environnement Linux clos (Docker)…"
  if ! command -v docker >/dev/null 2>&1; then
    if command -v apt-get >/dev/null; then
      apt-get install -y -qq docker.io >/dev/null || { warn "Installation de Docker impossible : environnement clos ignoré."; return 0; }
    elif command -v dnf >/dev/null; then
      dnf install -y -q moby-engine >/dev/null 2>&1 || dnf install -y -q docker >/dev/null 2>&1 \
        || { warn "Installation de Docker impossible : environnement clos ignoré."; return 0; }
    elif command -v pacman >/dev/null; then
      pacman -Sy --noconfirm --needed docker >/dev/null || { warn "Installation de Docker impossible."; return 0; }
    else
      warn "Installez Docker vous-même puis relancez : sudo bash $INSTALL_DIR/install.sh --sandbox-only"; return 0
    fi
  fi
  if [[ -d /run/systemd/system ]]; then systemctl enable --now docker >/dev/null 2>&1 || true; fi
  docker info >/dev/null 2>&1 || { warn "Docker est installé mais ne démarre pas : environnement clos ignoré."; return 0; }
  id -u "$SERVICE_USER" >/dev/null 2>&1 && usermod -aG docker "$SERVICE_USER"
  say "Construction de l'image (Debian + Python + Node + Chromium, plusieurs minutes)…"
  if docker build -q -t jarvis-sandbox:1 "$INSTALL_DIR/server/jarvis_server/sandbox" >/dev/null; then
    ok "Environnement clos prêt (image jarvis-sandbox:1)"
  else
    warn "Construction de l'image impossible : elle pourra être relancée depuis le Studio (bouton « Construire »)."
  fi
}

# ----- accès depuis l'extérieur : HTTPS (Caddy + Let's Encrypt) et Tailscale --------------------------------
jarvis_port() {  # port réel de Jarvis : option --port, sinon config.json, sinon 8765
  if [[ -n "$PORT" ]]; then echo "$PORT"; return; fi
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("port", 8765))' "$DATA_DIR/config.json" 2>/dev/null \
    || echo 8765
}

set_public_url() {  # set_public_url URL : liens OAuth, webhooks, appairage de l'appli mobile
  (cd "$INSTALL_DIR/server" && sudo -u "$SERVICE_USER" env JARVIS_DATA="$DATA_DIR" "$INSTALL_DIR/venv/bin/python" \
    -m jarvis_server setup --public-url "$1" >/dev/null) && ok "Adresse publique de Jarvis : $1" \
    || warn "Adresse publique non enregistrée : indiquez $1 dans le panel (Paramètres)."
}

install_caddy() {
  command -v caddy >/dev/null 2>&1 && return 0
  say "Installation de Caddy (serveur HTTPS)…"
  if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    if ! apt-get install -y -qq caddy >/dev/null 2>&1; then
      # dépôt officiel de Caddy (distributions dont les dépôts n'ont pas le paquet)
      apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https gnupg curl >/dev/null
      curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key \
        | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
      curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
      apt-get update -qq && apt-get install -y -qq caddy >/dev/null
    fi
  elif command -v dnf >/dev/null; then
    dnf install -y -q caddy >/dev/null 2>&1 \
      || { dnf install -y -q 'dnf-command(copr)' >/dev/null 2>&1; dnf copr enable -y @caddy/caddy >/dev/null 2>&1; dnf install -y -q caddy >/dev/null; }
  elif command -v pacman >/dev/null; then
    pacman -Sy --noconfirm --needed caddy >/dev/null
  fi
  command -v caddy >/dev/null 2>&1 || die "Installation de Caddy impossible : installez-le (https://caddyserver.com/docs/install) puis relancez."
}

setup_https() {
  [[ -n "$HTTPS_DOMAIN" ]] || return 0
  HTTPS_DOMAIN="${HTTPS_DOMAIN#https://}"; HTTPS_DOMAIN="${HTTPS_DOMAIN#http://}"; HTTPS_DOMAIN="${HTTPS_DOMAIN%%/*}"
  [[ "$HTTPS_DOMAIN" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$ ]] \
    || die "Nom de domaine invalide : $HTTPS_DOMAIN (exemple : jarvis.mondomaine.fr)"
  local port tls="" site=/etc/caddy/jarvis.caddy main=/etc/caddy/Caddyfile
  port="$(jarvis_port)"
  # JARVIS_HTTPS_TLS=internal : certificat de l'autorité locale de Caddy (tests, réseau local), sans Let's Encrypt
  [[ "${JARVIS_HTTPS_TLS:-}" == "internal" ]] && tls=$'\n\ttls internal'
  install_caddy
  say "Configuration HTTPS : https://$HTTPS_DOMAIN → Jarvis (port $port)…"
  mkdir -p /etc/caddy
  cat > "$site" <<EOF
# J.A.R.V.I.S — généré par install.sh --https (relancez « sudo jarvis https $HTTPS_DOMAIN » pour le régénérer).
# Certificat Let's Encrypt obtenu et renouvelé automatiquement par Caddy (ports 80 et 443 ouverts vers ce serveur).
$HTTPS_DOMAIN {$tls
	reverse_proxy 127.0.0.1:$port {
		# réponses envoyées au fil de l'eau : flux NDJSON de /api/chat/stream (voix en continu), SSE, téléchargements
		flush_interval -1
	}
	header -Server
}
EOF
  # Caddyfile principal : celui fourni par le paquet (page d'accueil sur :80) est remplacé, un Caddyfile
  # personnalisé est gardé et importe simplement le site de Jarvis.
  if [[ -f "$main" && ! -f "$main.avant-jarvis" ]]; then cp "$main" "$main.avant-jarvis"; fi
  if [[ ! -f "$main" ]] || grep -q '/usr/share/caddy' "$main"; then
    printf '%s\n' "# Caddyfile (install.sh de J.A.R.V.I.S) — ancien fichier : $main.avant-jarvis" "import $site" > "$main"
  elif ! grep -qF "import $site" "$main"; then
    printf '\n%s\n' "import $site" >> "$main"
  fi
  if ! caddy validate --config "$main" --adapter caddyfile >/dev/null 2>&1; then
    caddy validate --config "$main" --adapter caddyfile 2>&1 | tail -5 >&2 || true
    die "Configuration de Caddy invalide ($main) : corrigez-la puis relancez."
  fi
  if [[ -d /run/systemd/system ]]; then
    systemctl enable caddy >/dev/null 2>&1 || true
    systemctl reload caddy 2>/dev/null || systemctl restart caddy || die "Caddy ne démarre pas : journalctl -u caddy"
  else
    caddy reload --config "$main" --adapter caddyfile >/dev/null 2>&1 \
      || caddy start --config "$main" --adapter caddyfile >/dev/null 2>&1 || die "Caddy ne démarre pas."
  fi
  if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q "Status: active"; then
    ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ok "Ports 80 et 443 ouverts (ufw)"
  elif command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; then
    firewall-cmd --permanent --add-service=http --add-service=https >/dev/null && firewall-cmd --reload >/dev/null \
      && ok "Ports 80 et 443 ouverts (firewalld)"
  fi
  set_public_url "https://$HTTPS_DOMAIN"
  getent hosts "$HTTPS_DOMAIN" >/dev/null 2>&1 \
    || warn "$HTTPS_DOMAIN ne pointe encore vers aucune adresse : créez l'enregistrement DNS (A/AAAA) vers l'IP publique de votre box."
  ok "HTTPS configuré : https://$HTTPS_DOMAIN (certificat obtenu à la première visite, si le domaine et les ports sont prêts)"
  echo "  ${CD}Box internet : redirigez les ports 80 et 443 (TCP) vers ce serveur. N'exposez pas le port $port :"
  echo "  il reste en HTTP simple, pour le réseau local uniquement.${C0}"
}

https_only() {
  [[ $EUID -eq 0 ]] || die "Lancez avec sudo."
  [[ -f "$DATA_DIR/config.json" && -x "$INSTALL_DIR/venv/bin/python" ]] \
    || die "Jarvis n'est pas installé ici ($INSTALL_DIR, $DATA_DIR) : lancez d'abord l'installation complète (avec --https $HTTPS_DOMAIN)."
  # Jarvis arrêté pendant l'écriture de l'adresse publique : il ne la réécrit pas avec son ancienne configuration
  local was_running=0
  if [[ -d /run/systemd/system ]] && systemctl is-active --quiet jarvis 2>/dev/null; then was_running=1; systemctl stop jarvis; fi
  setup_https
  if [[ $was_running -eq 1 ]]; then systemctl start jarvis; ok "Jarvis redémarré"
  elif [[ ! -d /run/systemd/system && -x "$INSTALL_DIR/jarvis-run.sh" ]]; then
    nohup "$INSTALL_DIR/jarvis-run.sh" >/dev/null 2>&1 &
    ok "Jarvis relancé"
  fi
}

setup_tailscale() {
  [[ $TAILSCALE -eq 1 ]] || return 0
  [[ $EUID -eq 0 ]] || die "Lancez avec sudo."
  local port
  port="$(jarvis_port)"
  if ! command -v tailscale >/dev/null 2>&1; then
    say "Installation de Tailscale (réseau privé entre vos appareils)…"
    curl -fsSL https://tailscale.com/install.sh | sh >/dev/null 2>&1 \
      || { warn "Installation de Tailscale impossible : voir https://tailscale.com/download/linux"; return 0; }
  fi
  if [[ -d /run/systemd/system ]]; then systemctl enable --now tailscaled >/dev/null 2>&1 || true; fi
  ok "Tailscale installé"
  echo
  echo "  ${CB}Accès à Jarvis hors de chez vous, sans ouvrir de port sur la box :${C0}"
  if tailscale status >/dev/null 2>&1; then
    echo "  Ce serveur est déjà connecté à Tailscale : http://$(tailscale ip -4 2>/dev/null | head -1):$port"
  else
    echo "  1. Connectez ce serveur à VOTRE compte Tailscale (l'installeur ne le fait jamais à votre place) :"
    echo "       ${CB}sudo tailscale up${C0}   puis ouvrez le lien affiché et connectez-vous."
  fi
  echo "  2. Installez l'appli Tailscale sur le téléphone et connectez-vous avec le même compte."
  echo "  3. Dans l'appli Jarvis, adresse du serveur : http://<nom-de-ce-serveur>:$port"
  echo "     (ou l'adresse 100.x.y.z donnée par « tailscale ip -4 »). Seuls vos appareils y ont accès."
  echo "  ${CD}HTTPS facultatif : « sudo tailscale serve --bg $port » publie https://<nom>.<votre-réseau>.ts.net"
  echo "  dans votre réseau Tailscale ; indiquez cette adresse dans le panel (Paramètres, adresse publique).${C0}"
  echo
}

setup_python() {
  say "Création de l'utilisateur système et de l'environnement Python…"
  id -u "$SERVICE_USER" >/dev/null 2>&1 || useradd --system --home "$DATA_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
  mkdir -p "$DATA_DIR" "$DATA_DIR/update"
  python3 -m venv "$INSTALL_DIR/venv"
  "$INSTALL_DIR/venv/bin/pip" install -q --upgrade pip
  "$INSTALL_DIR/venv/bin/pip" install -q -r "$INSTALL_DIR/server/requirements.txt"
  if [[ "$VOICE" == "on" ]]; then
    say "Installation de la voix (Whisper + Piper), patience…"
    "$INSTALL_DIR/venv/bin/pip" install -q -r "$INSTALL_DIR/server/requirements-voice.txt" \
      || warn "Installation de la voix incomplète : Jarvis fonctionnera en texte."
  fi
  if [[ "${JARVIS_BROWSER:-on}" != "off" ]]; then
    # navigateur piloté par l'IA : Chromium lui-même est téléchargé par Jarvis (utilisateur du service) au démarrage
    say "Navigateur piloté par l'IA (Playwright et bibliothèques de Chromium)…"
    { "$INSTALL_DIR/venv/bin/pip" install -q -r "$INSTALL_DIR/server/requirements-browser.txt" \
      && "$INSTALL_DIR/venv/bin/python" -m playwright install-deps chromium >/dev/null; } \
      || warn "Navigateur non installé : Jarvis utilisera read_url pour lire les pages."
  fi
  chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"
  ok "Environnement Python prêt"
}

pull_model() {
  if [[ "$OLLAMA_URL" == "http://127.0.0.1:11434" ]]; then
    say "Téléchargement du modèle $MODEL (peut prendre plusieurs minutes)…"
    ollama pull "$MODEL" || warn "Téléchargement du modèle échoué : réessayez depuis le panel (Modèles IA)."
  else
    say "Téléchargement du modèle $MODEL sur $OLLAMA_URL…"
    curl -fsS "$OLLAMA_URL/api/pull" -d "{\"model\":\"$MODEL\",\"stream\":false}" >/dev/null \
      || warn "Téléchargement distant échoué : utilisez le panel."
  fi
  ok "Modèle $MODEL prêt"
  say "Modèle de recherche dans les fichiers (nomic-embed-text, 270 Mo)…"
  curl -fsS "$OLLAMA_URL/api/pull" -d '{"model":"nomic-embed-text","stream":false}' >/dev/null \
    || warn "nomic-embed-text non installé : la recherche dans les fichiers se fera par mots-clés."
}

configure() {
  say "Configuration de Jarvis…"
  local stt_arg="off" tts_arg="off"
  if [[ "$VOICE" == "on" ]]; then stt_arg="${WHISPER:-small}"; tts_arg="on"; fi
  local out cpu_args=()
  if [[ $CPU_TUNING -eq 1 ]]; then
    # sur CPU, la réflexion des modèles « thinking » multiplie le temps de réponse
    if [[ "$MODEL" == gpt-oss* ]]; then cpu_args=(--think low); else cpu_args=(--think off); fi
    cpu_args+=(--keep-alive 1h)
    say "Serveur sans GPU : réflexion ${cpu_args[1]}, modèle gardé en mémoire 1 h"
  fi
  out=$(cd "$INSTALL_DIR/server" && sudo -u "$SERVICE_USER" env JARVIS_DATA="$DATA_DIR" "$INSTALL_DIR/venv/bin/python" -m jarvis_server setup \
      --model "$MODEL" --port "$PORT" --panel "$PANEL" --ollama-url "$OLLAMA_URL" \
      --stt "$stt_arg" --tts "$tts_arg" --password "$PASSWORD" --create-token "PC" ${cpu_args[@]+"${cpu_args[@]}"})
  CLIENT_TOKEN="$(printf '%s\n' "$out" | sed -n 's/^JETON_CLIENT=//p')"
  ok "Configuration enregistrée dans $DATA_DIR"
}

start_without_systemd() {
  warn "systemd absent (conteneur / WSL) : Jarvis est lancé en arrière-plan."
  cat > "$INSTALL_DIR/jarvis-run.sh" <<EOF
#!/usr/bin/env bash
# Boucle de lancement (sans systemd) : relance Jarvis après une mise à jour demandée depuis le panel.
pkill -f "jarvis_server run" 2>/dev/null || true
while true; do
  cd "$INSTALL_DIR/server" || exit 1
  sudo -u $SERVICE_USER env JARVIS_DATA="$DATA_DIR" JARVIS_UPDATER=wrapper JARVIS_SUPERVISED=1 PYTHONUNBUFFERED=1 \\
    "$INSTALL_DIR/venv/bin/python" -m jarvis_server run >> "$DATA_DIR/jarvis.log" 2>&1
  code=\$?
  if [[ -f "$DATA_DIR/update/request" ]]; then
    bash "$INSTALL_DIR/install.sh" --update --no-restart --dir "$INSTALL_DIR" >> "$DATA_DIR/jarvis.log" 2>&1 || true
    continue
  fi
  [[ \$code -eq 3 ]] && continue      # redémarrage demandé par Jarvis
  break
done
EOF
  chmod +x "$INSTALL_DIR/jarvis-run.sh"
  nohup "$INSTALL_DIR/jarvis-run.sh" >/dev/null 2>&1 &
}

install_service() {
  if [[ $HAS_SYSTEMD -eq 0 ]]; then
    start_without_systemd
  else
  say "Création du service systemd…"
  cat > /etc/systemd/system/jarvis.service <<EOF
[Unit]
Description=J.A.R.V.I.S - assistant IA local
After=network-online.target ollama.service
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$INSTALL_DIR/server
Environment=JARVIS_DATA=$DATA_DIR
Environment=PYTHONUNBUFFERED=1
Environment=JARVIS_UPDATER=systemd
Environment=JARVIS_SUPERVISED=1
ExecStart=$INSTALL_DIR/venv/bin/python -m jarvis_server run
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=full
ReadWritePaths=$DATA_DIR

[Install]
WantedBy=multi-user.target
EOF
  # Mise à jour depuis le panel : Jarvis (sans droits) dépose une demande dans $DATA_DIR/update/request ;
  # ce service root la traite (install.sh --update) puis redémarre Jarvis. Le contenu de la demande est ignoré.
  cat > /etc/systemd/system/jarvis-update.service <<EOF
[Unit]
Description=J.A.R.V.I.S - mise à jour demandée depuis le panel

[Service]
Type=oneshot
ExecStart=/bin/bash $INSTALL_DIR/install.sh --update --dir $INSTALL_DIR
TimeoutStartSec=1800
EOF
  cat > /etc/systemd/system/jarvis-update.path <<EOF
[Unit]
Description=J.A.R.V.I.S - surveille les demandes de mise à jour du panel

[Path]
PathExists=$DATA_DIR/update/request
Unit=jarvis-update.service

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now jarvis >/dev/null 2>&1
  systemctl enable --now jarvis-update.path >/dev/null 2>&1
  systemctl restart jarvis
  fi

  cat > /usr/local/bin/jarvis <<EOF
#!/usr/bin/env bash
# Commande d'administration de Jarvis
PY="$INSTALL_DIR/venv/bin/python"
run_cli() { cd "$INSTALL_DIR/server" && sudo -u $SERVICE_USER env JARVIS_DATA="$DATA_DIR" "\$PY" -m jarvis_server "\$@"; }
case "\${1:-help}" in
  start|stop|restart|status)
    if [[ -d /run/systemd/system ]]; then sudo systemctl "\$1" jarvis
    else case "\$1" in
      stop) sudo pkill -f "jarvis_server run" ;;
      status) pgrep -af "jarvis_server run" || echo "arrêté" ;;
      *) sudo nohup "$INSTALL_DIR/jarvis-run.sh" >/dev/null 2>&1 & ;;
    esac; fi ;;
  logs) if [[ -d /run/systemd/system ]]; then sudo journalctl -u jarvis -f -n 100; else tail -f "$DATA_DIR/jarvis.log"; fi ;;
  token) run_cli token "\${2:-PC}" ;;
  passwd) run_cli passwd ;;
  config) run_cli status ;;
  model) [[ -n "\${2:-}" ]] || { echo "Usage : jarvis model <nom>"; exit 1; }
         ollama pull "\$2" && run_cli setup --model "\$2" && "\$0" restart ;;
  update) sudo bash "$INSTALL_DIR/install.sh" --update --dir "$INSTALL_DIR" ;;
  blender) sudo bash "$INSTALL_DIR/install.sh" --blender-only && "\$0" restart ;;
  sandbox) sudo bash "$INSTALL_DIR/install.sh" --sandbox-only && "\$0" restart ;;
  https) [[ -n "\${2:-}" ]] || { echo "Usage : jarvis https <domaine>"; exit 1; }
         sudo bash "$INSTALL_DIR/install.sh" --https-only "\$2" --dir "$INSTALL_DIR" ;;
  tailscale) sudo bash "$INSTALL_DIR/install.sh" --tailscale ;;
  uninstall)
    read -rp "Supprimer Jarvis (le service et $INSTALL_DIR) ? Les données de $DATA_DIR sont conservées. [o/N] " r
    [[ "\$r" =~ ^[oO] ]] || exit 0
    sudo systemctl disable --now jarvis jarvis-update.path 2>/dev/null
    sudo rm -f /etc/systemd/system/jarvis.service /etc/systemd/system/jarvis-update.service \\
      /etc/systemd/system/jarvis-update.path /usr/local/bin/jarvis
    sudo rm -rf "$INSTALL_DIR"; echo "Jarvis désinstallé." ;;
  *) echo "Usage : jarvis {start|stop|restart|status|logs|token [nom]|passwd|config|model <nom>|update|blender|sandbox|https <domaine>|tailscale|uninstall}" ;;
esac
EOF
  chmod +x /usr/local/bin/jarvis

  if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q "Status: active"; then
    ufw allow "$PORT/tcp" >/dev/null && ok "Port $PORT ouvert dans le pare-feu (ufw)"
  elif command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; then
    firewall-cmd --permanent --add-port="$PORT/tcp" >/dev/null && firewall-cmd --reload >/dev/null && ok "Port $PORT ouvert (firewalld)"
  fi

  for _ in $(seq 1 30); do
    curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && break
    sleep 1
  done
  curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 || die "Le service ne démarre pas : consultez 'jarvis logs'."
  ok "Service jarvis démarré"
}

summary() {
  local ip
  ip="$(hostname -I 2>/dev/null | awk '{print $1}')"; ip="${ip:-IP-DU-SERVEUR}"
  echo
  printf '%s\n' "${CG}${CB}━━━ J.A.R.V.I.S est en ligne ━━━${C0}"
  echo
  if [[ "$PANEL" == "on" ]]; then
    echo "  Panel web      : ${CB}http://$ip:$PORT${C0}"
  else
    echo "  API            : ${CB}http://$ip:$PORT/api/docs${C0}"
  fi
  [[ -n "$HTTPS_DOMAIN" ]] && echo "  Hors de chez vous : ${CB}https://$HTTPS_DOMAIN${C0}  (appli mobile, client PC, webhooks)"
  [[ "${GENERATED_PASSWORD:-0}" == "1" ]] && echo "  Mot de passe   : ${CB}$PASSWORD${C0}  (changez-le dans Paramètres)"
  echo "  Modèle         : $MODEL"
  echo
  echo "  Client PC (Jarvis.exe) — à saisir au premier lancement :"
  echo "    Adresse      : http://$ip:$PORT"
  echo "    Jeton        : ${CB}${CLIENT_TOKEN:-<jarvis token PC>}${C0}"
  echo
  [[ "$BLENDER" == "on" && -x /opt/blender/blender ]] && echo "  Unité 3D       : Blender installé (/opt/blender) — Studio : http://$ip:$PORT/studio/"
  [[ "$SANDBOX" == "on" ]] && docker image inspect jarvis-sandbox:1 >/dev/null 2>&1 && echo "  Unité de code  : environnement Linux clos prêt (Docker)"
  echo "  Commandes      : jarvis status | logs | restart | token | passwd | model <nom> | update | blender | sandbox"
  echo "  ${CD}Pour WhatsApp / Instagram / Messenger / Slack (webhooks), exposez le serveur en HTTPS"
  echo "  (ex. Caddy, Nginx + Let's Encrypt, ou Cloudflare Tunnel).${C0}"
  echo
}

# ----- mise à jour (bouton du panel, « jarvis update ») ----------------------------------------------------
upd_status() {  # upd_status état étape [erreur]
  local clean_err commit=""
  clean_err="$(printf '%s' "${3:-}" | tr '"\\' "''")"    # pas de guillemet ni d'antislash dans le JSON
  commit="$(git -C "$INSTALL_DIR" rev-parse HEAD 2>/dev/null || true)"
  printf '{"state": "%s", "step": "%s", "error": "%s", "updated": "%s", "commit": "%s"%s}\n' \
    "$1" "$2" "$clean_err" "$(date -Iseconds)" "$commit" \
    "$([[ "$1" == done || "$1" == error ]] && printf ', "finished": "%s"' "$(date -Iseconds)")" \
    > "$DATA_DIR/update/status.json"
  chown "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR/update/status.json" 2>/dev/null || true
}

upd_fail() { upd_status error "échec" "$1"; die "$1"; }

update_only() {
  [[ $EUID -eq 0 ]] || die "Lancez la mise à jour avec sudo (ou : sudo jarvis update)."
  # bash lit le script au fil de l'exécution : on travaille sur une copie, car git va remplacer ce fichier
  if [[ "${JARVIS_UPDATE_COPY:-}" != "1" ]]; then
    local copy
    copy="$(mktemp /tmp/jarvis-update.XXXXXX.sh)"
    cp "${BASH_SOURCE[0]:-$0}" "$copy"
    JARVIS_UPDATE_COPY=1 exec bash "$copy" "$@"
  fi
  mkdir -p "$DATA_DIR/update"
  chown "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR/update" 2>/dev/null || true
  rm -f "$DATA_DIR/update/request"
  : > "$DATA_DIR/update/update.log"
  chmod 644 "$DATA_DIR/update/update.log"
  exec > >(tee -a "$DATA_DIR/update/update.log") 2>&1
  say "Mise à jour de Jarvis ($INSTALL_DIR)…"
  upd_status running "téléchargement du code"
  [[ -d "$INSTALL_DIR/.git" ]] || upd_fail "installation sans git : relancez l'installation complète (install.sh)"
  git config --global --add safe.directory "$INSTALL_DIR" 2>/dev/null || true
  local branch before after
  branch="$(git -C "$INSTALL_DIR" rev-parse --abbrev-ref HEAD)"
  [[ -z "$(git -C "$INSTALL_DIR" status --porcelain --untracked-files=no)" ]] \
    || upd_fail "des fichiers ont été modifiés dans $INSTALL_DIR : mise à jour annulée pour ne rien écraser"
  before="$(git -C "$INSTALL_DIR" rev-parse HEAD)"
  git -C "$INSTALL_DIR" fetch -q origin "$branch" || upd_fail "téléchargement impossible (git fetch $branch)"
  git -C "$INSTALL_DIR" merge --ff-only -q "origin/$branch" \
    || upd_fail "mise à jour impossible : l'historique local a divergé de origin/$branch"
  after="$(git -C "$INSTALL_DIR" rev-parse HEAD)"
  ok "Code : ${before:0:7} → ${after:0:7}"
  upd_status running "dépendances Python"
  say "Dépendances Python…"
  "$INSTALL_DIR/venv/bin/pip" install -q --disable-pip-version-check -r "$INSTALL_DIR/server/requirements.txt" \
    || upd_fail "installation des dépendances impossible (pip)"
  if "$INSTALL_DIR/venv/bin/python" -c "import faster_whisper" 2>/dev/null; then
    "$INSTALL_DIR/venv/bin/pip" install -q --disable-pip-version-check -r "$INSTALL_DIR/server/requirements-voice.txt" \
      || warn "Mise à jour de la voix incomplète."
  fi
  if "$INSTALL_DIR/venv/bin/python" -c "import playwright" 2>/dev/null; then
    "$INSTALL_DIR/venv/bin/pip" install -q --disable-pip-version-check -r "$INSTALL_DIR/server/requirements-browser.txt" \
      || warn "Mise à jour du navigateur incomplète."
  fi
  # Unité 3D : Blender installé tout seul s'il manque (dans /opt/blender, avec ses bibliothèques système)
  if [[ "${BLENDER:-}" != "off" && "$(uname -m)" == "x86_64" && ! -x /opt/blender/blender ]]      && ! ls "$DATA_DIR"/blender/blender-*/blender >/dev/null 2>&1; then
    upd_status running "installation de Blender (unité 3D)"
    BLENDER=on install_blender || warn "Blender non installé : l'unité 3D le téléchargera elle-même au besoin."
  fi
  chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"
  if [[ $NO_RESTART -eq 0 ]]; then
    upd_status restarting "redémarrage de Jarvis"
    if [[ -d /run/systemd/system ]] && systemctl list-unit-files jarvis.service >/dev/null 2>&1; then
      systemctl restart jarvis
    fi
  fi
  upd_status done "mise à jour terminée"
  ok "Jarvis est à jour (${after:0:7})."
}

main() {
  parse_args "$@"
  if [[ $UPDATE_ONLY -eq 1 ]]; then update_only "$@"; exit 0; fi
  if [[ $BLENDER_ONLY -eq 1 ]]; then [[ $EUID -eq 0 ]] || die "Lancez avec sudo."; install_blender; exit 0; fi
  if [[ $SANDBOX_ONLY -eq 1 ]]; then [[ $EUID -eq 0 ]] || die "Lancez avec sudo."; install_sandbox; exit 0; fi
  if [[ $HTTPS_ONLY -eq 1 ]]; then https_only; setup_tailscale; exit 0; fi
  # --tailscale seul sur une installation existante : rien d'autre à faire
  if [[ $TAILSCALE -eq 1 && $# -eq 1 && -f "$DATA_DIR/config.json" ]]; then setup_tailscale; exit 0; fi
  banner
  detect_system
  install_packages
  fetch_code
  install_ollama
  choose_options
  setup_python
  install_blender
  pull_model
  configure
  install_sandbox
  setup_https
  install_service
  setup_tailscale
  summary
}

main "$@"
