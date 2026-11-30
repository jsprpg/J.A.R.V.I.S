# Environnement Linux clos de l'unité de code de Jarvis : l'IA y lance ses tests et y prend des captures d'écran.
# Le conteneur tourne SANS réseau (--network none) ; internet n'est ouvert qu'un instant pour installer des paquets.
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1 PIP_BREAK_SYSTEM_PACKAGES=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DISPLAY=:99 HOME=/tmp/home

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv python3-pytest python3-tk \
      nodejs npm \
      chromium xvfb imagemagick x11-utils fonts-dejavu-core fonts-liberation \
      ca-certificates curl git procps coreutils \
 && rm -rf /var/lib/apt/lists/* \
 && ln -s /usr/bin/python3 /usr/local/bin/python \
 && useradd -m -u 1000 dev \
 && mkdir -p /tmp/home && chmod 1777 /tmp/home

WORKDIR /work
CMD ["sleep", "infinity"]
