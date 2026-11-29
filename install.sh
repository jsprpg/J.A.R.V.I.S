#!/usr/bin/env bash
# =============================================================================
#  J.A.R.V.I.S — installation serveur en une commande (Linux : Debian/Ubuntu,
#  Fedora/RHEL, Arch, Raspberry Pi OS)
#
#    curl -fsSL https://raw.githubusercontent.com/VOTRE-COMPTE/jarvis/main/install.sh | sudo bash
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
#    --yes                aucune question : valeurs par défaut
# =============================================================================
set -euo pipefail

REPO_URL="${JARVIS_REPO:-https://github.com/VOTRE-COMPTE/jarvis.git}"
BRANCH="${JARVIS_BRANCH:-main}"
INSTALL_DIR="/opt/jarvis"
DATA_DIR="/var/lib/jarvis"
SERVICE_USER="jarvis"

MODEL="" PORT="" PASSWORD="" PANEL="" VOICE="" WHISPER="" OLLAMA_URL="" ASSUME_YES=0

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
      --yes|-y) ASSUME_YES=1; shift ;;
      -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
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
  elif lspci 2>/dev/null | grep -qiE 'vga.*(amd|radeon)'; then
    GPU="AMD (ROCm)"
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
    if [[ "$here" != "$INSTALL_DIR" ]]; then
      say "Copie des fichiers depuis $here…"
      mkdir -p "$INSTALL_DIR"
      cp -a "$here/server" "$here/install.sh" "$INSTALL_DIR/"
      [[ -d "$here/.git" ]] && cp -a "$here/.git" "$INSTALL_DIR/" || true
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
    local names=(llama3.2:3b qwen2.5:7b llama3.1:8b mistral-nemo:12b qwen2.5:14b mistral-small:24b qwen2.5:32b llama3.3:70b)
    local sizes=(2.0 4.7 4.9 7.1 9.0 14 20 43)
    local ram=(4 8 8 12 16 24 32 64)
    local desc=("très léger, petites machines / Raspberry Pi" "excellent en français + outils (recommandé)" "polyvalent, rapide" "Mistral, français natif" "plus intelligent" "très bonne qualité, GPU conseillé" "haut de gamme, GPU 24 Go" "qualité maximale")
    local rec=1
    (( RAM_GB < 7 )) && rec=0
    (( RAM_GB >= 20 )) && rec=4
    (( RAM_GB >= 40 )) && rec=6
    echo
    echo "  Modèle d'IA (Ollama) — RAM détectée : ${RAM_GB} Go"
    for i in "${!names[@]}"; do
      local mark="  "; [[ $i -eq $rec ]] && mark="${CG}★${C0} "
      local warnram=""; (( ${ram[$i]} > RAM_GB + 2 )) && warnram=" ${CY}(RAM insuffisante ?)${C0}"
      printf "   %s%d) %-18s %5s Go  %s%s\n" "$mark" $((i + 1)) "${names[$i]}" "${sizes[$i]}" "${desc[$i]}" "$warnram"
    done
    echo "     9) Autre modèle (saisir le nom Ollama)"
    ask "Votre choix" "$((rec + 1))"
    if [[ "$REPLY" == "9" ]]; then
      ask "Nom du modèle (ex. gemma3:12b)" "qwen2.5:7b"; MODEL="$REPLY"
    elif [[ "$REPLY" =~ ^[1-8]$ ]]; then
      MODEL="${names[$((REPLY - 1))]}"
    else
      MODEL="$REPLY"
    fi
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

  # --- Mot de passe -----------------------------------------------------------
  if [[ -z "$PASSWORD" ]]; then
    if [[ $ASSUME_YES -eq 1 ]]; then
      PASSWORD="$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 14)"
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

setup_python() {
  say "Création de l'utilisateur système et de l'environnement Python…"
  id -u "$SERVICE_USER" >/dev/null 2>&1 || useradd --system --home "$DATA_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
  mkdir -p "$DATA_DIR"
  python3 -m venv "$INSTALL_DIR/venv"
  "$INSTALL_DIR/venv/bin/pip" install -q --upgrade pip
  "$INSTALL_DIR/venv/bin/pip" install -q -r "$INSTALL_DIR/server/requirements.txt"
  if [[ "$VOICE" == "on" ]]; then
    say "Installation de la voix (Whisper + Piper), patience…"
    "$INSTALL_DIR/venv/bin/pip" install -q -r "$INSTALL_DIR/server/requirements-voice.txt" \
      || warn "Installation de la voix incomplète : Jarvis fonctionnera en texte."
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
  local out
  out=$(cd "$INSTALL_DIR/server" && sudo -u "$SERVICE_USER" env JARVIS_DATA="$DATA_DIR" "$INSTALL_DIR/venv/bin/python" -m jarvis_server setup \
      --model "$MODEL" --port "$PORT" --panel "$PANEL" --ollama-url "$OLLAMA_URL" \
      --stt "$stt_arg" --tts "$tts_arg" --password "$PASSWORD" --create-token "PC")
  CLIENT_TOKEN="$(printf '%s\n' "$out" | sed -n 's/^JETON_CLIENT=//p')"
  ok "Configuration enregistrée dans $DATA_DIR"
}

start_without_systemd() {
  warn "systemd absent (conteneur / WSL) : Jarvis est lancé en arrière-plan."
  cat > "$INSTALL_DIR/jarvis-run.sh" <<EOF
#!/usr/bin/env bash
pkill -f "jarvis_server run" 2>/dev/null || true
cd "$INSTALL_DIR/server" || exit 1
exec sudo -u $SERVICE_USER env JARVIS_DATA="$DATA_DIR" PYTHONUNBUFFERED=1 "$INSTALL_DIR/venv/bin/python" -m jarvis_server run >> "$DATA_DIR/jarvis.log" 2>&1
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
ExecStart=$INSTALL_DIR/venv/bin/python -m jarvis_server run
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=full
ReadWritePaths=$DATA_DIR

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now jarvis >/dev/null 2>&1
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
  update) sudo bash "$INSTALL_DIR/install.sh" --yes --model "\$(run_cli status | sed -n 's/.*"model": "\\(.*\\)".*/\\1/p')" ;;
  uninstall)
    read -rp "Supprimer Jarvis (le service et $INSTALL_DIR) ? Les données de $DATA_DIR sont conservées. [o/N] " r
    [[ "\$r" =~ ^[oO] ]] || exit 0
    sudo systemctl disable --now jarvis; sudo rm -f /etc/systemd/system/jarvis.service /usr/local/bin/jarvis
    sudo rm -rf "$INSTALL_DIR"; echo "Jarvis désinstallé." ;;
  *) echo "Usage : jarvis {start|stop|restart|status|logs|token [nom]|passwd|config|model <nom>|update|uninstall}" ;;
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
  [[ "${GENERATED_PASSWORD:-0}" == "1" ]] && echo "  Mot de passe   : ${CB}$PASSWORD${C0}  (changez-le dans Paramètres)"
  echo "  Modèle         : $MODEL"
  echo
  echo "  Client PC (Jarvis.exe) — à saisir au premier lancement :"
  echo "    Adresse      : http://$ip:$PORT"
  echo "    Jeton        : ${CB}${CLIENT_TOKEN:-<jarvis token PC>}${C0}"
  echo
  echo "  Commandes      : jarvis status | logs | restart | token | passwd | model <nom> | update"
  echo "  ${CD}Pour WhatsApp / Instagram / Messenger / Slack (webhooks), exposez le serveur en HTTPS"
  echo "  (ex. Caddy, Nginx + Let's Encrypt, ou Cloudflare Tunnel).${C0}"
  echo
}

main() {
  parse_args "$@"
  banner
  detect_system
  install_packages
  fetch_code
  install_ollama
  choose_options
  setup_python
  pull_model
  configure
  install_service
  summary
}

main "$@"
