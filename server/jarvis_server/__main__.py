"""Ligne de commande : python -m jarvis_server [run|setup|token|passwd|status]."""
from __future__ import annotations

import argparse
import getpass
import json
import sys


def cmd_run(args) -> None:
    import uvicorn
    from .config import DATA_DIR, config
    from .restore import apply_pending
    if apply_pending(DATA_DIR):         # restauration préparée dans le panel : appliquée avant d'ouvrir la base
        config.load()
        print("Sauvegarde restaurée (compte rendu : data/.restore-result.json)")
    host = args.host or config.data["host"]
    port = args.port or config.data["port"]
    import os
    os.environ["JARVIS_LISTEN"] = f"{host}:{port}"      # adresses proposées à l'appli mobile
    print(f"J.A.R.V.I.S en écoute sur http://{host}:{port}")
    uvicorn.run("jarvis_server.main:app", host=host, port=int(port), log_level="info", proxy_headers=True,
                forwarded_allow_ips="*")


def cmd_setup(args) -> None:
    from . import auth
    from .config import config
    patch = {}
    if args.model:
        patch["model"] = args.model
    if args.port:
        patch["port"] = int(args.port)
    if args.host:
        patch["host"] = args.host
    if args.ollama_url:
        patch["ollama_url"] = args.ollama_url
    if args.name:
        patch["assistant_name"] = args.name
    if args.language:
        patch["language"] = args.language
    if args.panel is not None:
        patch["panel_enabled"] = args.panel == "on"
    if args.stt is not None:
        patch["stt"] = {"enabled": args.stt != "off", **({"model": args.stt} if args.stt not in ("on", "off") else {})}
    if args.tts is not None:
        patch["tts"] = {"enabled": args.tts != "off", **({"voice": args.tts} if args.tts not in ("on", "off") else {})}
    if args.num_ctx:
        patch["options"] = {"num_ctx": int(args.num_ctx)}
    if args.think:
        patch["think"] = {"default": None, "on": True, "off": False}.get(args.think, args.think)
    if args.keep_alive:
        patch["keep_alive"] = args.keep_alive
    if args.public_url is not None:                 # adresse publique (HTTPS) : liens OAuth, appli mobile
        patch["public_url"] = args.public_url.strip().rstrip("/")
    if patch:
        config.update(patch)
    if args.password:
        auth.set_password(args.password)
    elif not config.data["auth"]["password_hash"]:
        pw = getpass.getpass("Mot de passe du panel : ")
        auth.set_password(pw)
    if args.create_token:
        print("JETON_CLIENT=" + auth.create_api_token(args.create_token))
    print("Configuration enregistrée :", config.path)


def cmd_token(args) -> None:
    from . import auth
    print(auth.create_api_token(args.name))


def cmd_passwd(args) -> None:
    from . import auth
    pw = args.password or getpass.getpass("Nouveau mot de passe : ")
    auth.set_password(pw)
    print("Mot de passe mis à jour.")


def cmd_status(args) -> None:
    from .config import config
    data = {k: config.data[k] for k in ("assistant_name", "host", "port", "model", "ollama_url", "panel_enabled")}
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="jarvis", description="Serveur J.A.R.V.I.S")
    sub = p.add_subparsers(dest="cmd")

    r = sub.add_parser("run", help="Démarre le serveur")
    r.add_argument("--host")
    r.add_argument("--port", type=int)
    r.set_defaults(func=cmd_run)

    s = sub.add_parser("setup", help="Configure Jarvis (utilisé par l'installeur)")
    s.add_argument("--model")
    s.add_argument("--port")
    s.add_argument("--host")
    s.add_argument("--ollama-url")
    s.add_argument("--name")
    s.add_argument("--language")
    s.add_argument("--password")
    s.add_argument("--panel", choices=["on", "off"])
    s.add_argument("--stt", help="on | off | nom du modèle whisper (tiny, base, small, medium, large-v3)")
    s.add_argument("--tts", help="on | off | nom de la voix Piper")
    s.add_argument("--num-ctx")
    s.add_argument("--think", choices=["default", "on", "off", "low"],
                   help="réflexion des modèles « thinking » (off ou low conseillé sur CPU)")
    s.add_argument("--keep-alive", help="durée de maintien du modèle en mémoire (ex. 10m, 1h)")
    s.add_argument("--create-token", metavar="NOM")
    s.add_argument("--public-url", metavar="URL", help="adresse publique, ex. https://jarvis.exemple.fr (vide = aucune)")
    s.set_defaults(func=cmd_setup)

    t = sub.add_parser("token", help="Crée un jeton API pour un client PC")
    t.add_argument("name", nargs="?", default="PC")
    t.set_defaults(func=cmd_token)

    pw = sub.add_parser("passwd", help="Change le mot de passe du panel")
    pw.add_argument("--password")
    pw.set_defaults(func=cmd_passwd)

    st = sub.add_parser("status", help="Affiche la configuration")
    st.set_defaults(func=cmd_status)

    args = p.parse_args(argv)
    if not getattr(args, "func", None):
        args = p.parse_args(["run"])
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
