"""Affichage dans le logiciel PC : Jarvis ouvre des onglets (documents, images, vidéos, pages web, YouTube).

Les outils ne renvoient que des « actions » : c'est le client PC qui les applique à la fin de la réponse.
Ils ne sont proposés au modèle que pour les conversations venant du client PC (source « client »).
"""
from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import urlparse

from .db import db
from . import files as fileslib

TOOLS = [
    {"type": "function", "function": {
        "name": "open_tab",
        "description": "Affiche quelque chose à l'utilisateur dans un nouvel onglet du logiciel Jarvis : un fichier "
                       "déjà reçu (file_id, voir files_list), une page web ou une vidéo en ligne (url), ou la "
                       "première vidéo YouTube trouvée pour une recherche (youtube_search), ou une page de résultats de "
                       "recherche internet (web_search). À utiliser pour "
                       "« ouvre », « affiche », « montre-moi », « mets-moi la vidéo… », « lance… ». Ouvrir un onglet "
                       "ne lit pas le contenu : pour le résumer ou répondre dessus, utilise read_url ou file_read.",
        "parameters": {"type": "object", "properties": {
            "file_id": {"type": "string", "description": "Identifiant d'un fichier reçu (files_list)"},
            "url": {"type": "string", "description": "Adresse exacte http(s) d'une page, d'un document ou d'une vidéo"},
            "youtube_search": {"type": "string", "description": "Recherche YouTube (ouvre le premier résultat)"},
            "web_search": {"type": "string", "description": "Recherche internet : affiche la page de résultats du "
                                                            "moteur libre, pour que l'utilisateur navigue lui-même"},
            "start": {"type": "string", "description": "Moment où démarrer une vidéo ou un audio, ex. « 1:25 »"},
            "page": {"type": "integer", "description": "Page d'un PDF à afficher"},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "close_tabs",
        "description": "Ferme des onglets du logiciel Jarvis (« ferme l'onglet », « ferme tout »).",
        "parameters": {"type": "object", "properties": {
            "which": {"type": "string", "enum": ["current", "all"],
                      "description": "current = l'onglet affiché (défaut), all = tous"}}, "required": []}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
SOURCES = ("client", "mobile")    # le logiciel PC et l'appli Android savent afficher des onglets


def available(source: str | None) -> bool:
    return source in SOURCES


def _seconds(value: Any) -> int:
    if value in (None, ""):
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    s = str(value).strip().lower().replace("h", ":").replace("min", ":").replace("m", ":").replace("s", "")
    parts = [p for p in re.split(r"[:\s]+", s) if p]
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return 0
    total = 0.0
    for n in nums:
        total = total * 60 + n
    return max(0, int(total))


def _youtube_search(query: str, n: int = 5) -> list[dict]:
    import yt_dlp
    opts = fileslib._yt_opts(skip_download=True, extract_flat=True)
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(f"ytsearch{n}:{query}", download=False)
    out = []
    for e in (info or {}).get("entries") or []:
        if not e or not e.get("id"):
            continue
        out.append({"url": f"https://www.youtube.com/watch?v={e['id']}", "title": e.get("title") or "",
                    "channel": e.get("channel") or e.get("uploader") or "", "duration": e.get("duration")})
    return out


def _dur(sec: Any) -> str:
    try:
        sec = int(sec)
    except (TypeError, ValueError):
        return ""
    h, rem = divmod(sec, 3600)
    return f"{h} h {rem // 60:02d}" if h else f"{rem // 60}:{rem % 60:02d}"


async def call_tool(name: str, args: dict[str, Any], ctx: dict) -> str:
    actions: list[dict] = ctx.setdefault("actions", [])
    if name == "close_tabs":
        which = "all" if str(args.get("which") or "").lower() in ("all", "tous", "tout") else "current"
        actions.append({"type": "close", "which": which})
        return "Onglets fermés." if which == "all" else "Onglet fermé."

    start = _seconds(args.get("start"))
    page = args.get("page")
    extra: dict[str, Any] = {}
    if start:
        extra["start"] = start
    if isinstance(page, int) and page > 0:
        extra["page"] = page

    fid = str(args.get("file_id") or "").strip()
    if fid:
        row = db.file(fid)
        if not row:
            return "Fichier introuvable : utilise files_list pour trouver son identifiant."
        actions.append({"type": "open", "file": fid, "title": row["name"], **extra})
        return f"« {row['name']} » est affiché dans un onglet du logiciel."

    query = str(args.get("youtube_search") or "").strip()
    if query:
        try:
            results = await asyncio.wait_for(asyncio.to_thread(_youtube_search, query[:200]), 40)
        except Exception as e:
            return f"Recherche YouTube impossible : {e}"
        if not results:
            return f"Aucune vidéo YouTube trouvée pour « {query} »."
        first = results[0]
        actions.append({"type": "open", "url": first["url"], "title": first["title"], **extra})
        lines = [f"Affiché dans un onglet : « {first['title']} » ({first['channel']}, {_dur(first['duration'])})."]
        if len(results) > 1:
            lines.append("Autres résultats (ouvrables avec open_tab url) :")
            lines += [f"- « {r['title']} » ({r['channel']}, {_dur(r['duration'])}) {r['url']}" for r in results[1:]]
        return "\n".join(lines)

    web = str(args.get("web_search") or "").strip()
    if web and not args.get("url"):
        from . import websearch
        actions.append({"type": "open", "url": websearch.results_page_url(web[:300]), "title": f"Recherche : {web[:60]}"})
        return (f"La page de résultats pour « {web} » est affichée dans le logiciel. Pour répondre toi-même à la "
                "question, utilise web_search.")

    url = str(args.get("url") or "").strip()
    if url:
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url.lstrip("/")
        if len(url) > 2000 or not urlparse(url).hostname:
            return "Adresse invalide."
        try:
            await asyncio.to_thread(fileslib._check_public, url)
        except fileslib.FileError as e:
            return f"Ouverture refusée : {e}"
        actions.append({"type": "open", "url": url, **extra})
        return f"{url} est affiché dans un onglet du logiciel."

    return "Précise ce qu'il faut afficher : file_id, url, youtube_search ou web_search."
