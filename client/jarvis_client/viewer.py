"""Visionneuse à onglets du logiciel PC : documents, images, vidéos, sons, PDF, pages web, YouTube…

Un petit serveur HTTP local (127.0.0.1, port aléatoire, clé secrète dans l'adresse) sert :
  /<clé>/ui/…        l'interface (une vraie origine http : nécessaire aux lecteurs intégrés type YouTube)
  /<clé>/local/<n>/… les fichiers du PC ouverts par l'utilisateur (lecture en continu, requêtes Range)
  /<clé>/srv/<id>    les fichiers du serveur Jarvis (relais avec le jeton, requêtes Range)
Seuls des types inoffensifs sont servis (images, vidéos, sons, PDF, texte brut) : jamais de HTML ni de SVG,
qui pourraient exécuter du code dans la fenêtre de Jarvis.
"""
from __future__ import annotations

import hmac
import logging
import os
import re
import secrets
import shutil
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, quote, unquote, urlparse

import httpx

log = logging.getLogger("jarvis.viewer")

IMAGE = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg",
         ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp", ".ico": "image/x-icon",
         ".avif": "image/avif"}
VIDEO = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm",
         ".mkv": "video/webm", ".ogv": "video/ogg"}
AUDIO = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".wav": "audio/wav", ".ogg": "audio/ogg",
         ".oga": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac", ".weba": "audio/webm"}
PDF = {".pdf": "application/pdf"}
MODEL = {".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".stl": "model/stl", ".obj": "model/obj",
         ".fbx": "application/octet-stream", ".ply": "application/octet-stream"}
# fichiers annexes d'un .gltf / .obj (données, textures, matériaux), servis depuis le même dossier
MODEL_PARTS = {".bin": "application/octet-stream", ".mtl": "text/plain; charset=utf-8", **IMAGE}
TEXT = set(".txt .md .markdown .log .json .jsonl .xml .yaml .yml .ini .cfg .conf .toml .py .js .mjs .ts .jsx "
           ".tsx .java .kt .c .cc .cpp .h .hpp .cs .go .rs .rb .php .sh .bash .bat .cmd .ps1 .sql .css .scss "
           ".html .htm .srt .vtt .tex .rst .lua .dart .swift .r .vue .svelte .csv .tsv".split())
SERVABLE = {**IMAGE, **VIDEO, **AUDIO, **PDF, **MODEL}
PROXY_TYPES = set({**IMAGE, **VIDEO, **AUDIO, **PDF}.values())   # relais des fichiers du serveur Jarvis
# Types que l'on peut ouvrir avec l'application Windows associée (jamais d'exécutables ni de scripts)
EXTERNAL_OK = set(".pdf .docx .odt .rtf .epub .xlsx .csv .tsv .ods .pptx .odp .txt .md .log .json .png .jpg .jpeg "
                  ".gif .webp .bmp .tif .tiff .mp4 .mkv .webm .mov .avi .m4v .wmv .mp3 .wav .m4a .ogg .flac .aac "
                  ".opus .glb .gltf .stl .obj .fbx .ply".split())
UI_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8", ".png": "image/png", ".ico": "image/x-icon"}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
CHUNK = 256 * 1024


def kind_of(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in IMAGE:
        return "image"
    if ext in VIDEO or ext in (".avi", ".wmv", ".flv", ".mpg", ".mpeg", ".3gp"):
        return "video"
    if ext in AUDIO or ext in (".wma", ".amr"):
        return "audio"
    if ext == ".pdf":
        return "pdf"
    if ext in TEXT:
        return "text"
    if ext in (".docx", ".docm", ".odt", ".rtf", ".epub"):
        return "doc"
    if ext in (".xlsx", ".xlsm", ".ods"):
        return "sheet"
    if ext in (".pptx", ".odp"):
        return "slides"
    if ext in MODEL:
        return "model"
    return "file"


# ----- sites vidéo : lecteurs intégrables ---------------------------------------------------------
def _yt_time(v: str) -> int:
    if not v:
        return 0
    if v.isdigit():
        return int(v)
    total = 0
    for n, unit in re.findall(r"(\d+)([hms])", v):
        total += int(n) * {"h": 3600, "m": 60, "s": 1}[unit]
    return total


def embed_for(url: str, start: int = 0) -> dict | None:
    """Adresse du lecteur intégrable pour YouTube, Vimeo, Dailymotion, TikTok (sinon None)."""
    u = urlparse(url)
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    q = parse_qs(u.query)
    if host in ("youtube.com", "music.youtube.com", "youtube-nocookie.com", "youtu.be"):
        vid = ""
        if host == "youtu.be":
            vid = u.path.strip("/").split("/")[0]
        elif u.path == "/watch":
            vid = (q.get("v") or [""])[0]
        else:
            m = re.match(r"^/(?:embed|shorts|live|v)/([\w-]{6,})", u.path)
            vid = m.group(1) if m else ""
        if not re.fullmatch(r"[\w-]{6,20}", vid or ""):
            return None
        start = start or _yt_time((q.get("t") or q.get("start") or [""])[0])
        return {"provider": "youtube", "id": vid, "start": start,
                "watch": f"https://www.youtube.com/watch?v={vid}" + (f"&t={start}s" if start else "")}
    if host in ("vimeo.com", "player.vimeo.com"):
        m = re.search(r"/(?:video/)?(\d{5,})", u.path)
        if m:
            return {"provider": "vimeo", "id": m.group(1), "start": start, "watch": f"https://vimeo.com/{m.group(1)}"}
    if host in ("dailymotion.com", "dai.ly"):
        m = re.search(r"(?:/video/|^/)([a-z0-9]{5,})", u.path, re.I)
        if m:
            return {"provider": "dailymotion", "id": m.group(1), "start": start,
                    "watch": f"https://www.dailymotion.com/video/{m.group(1)}"}
    if host == "tiktok.com":
        m = re.search(r"/video/(\d+)", u.path)
        if m:
            return {"provider": "tiktok", "id": m.group(1), "start": 0, "watch": url}
    return None


def _oembed_title(emb: dict) -> str:
    """Titre d'une vidéo YouTube / Vimeo (service oEmbed public), pour nommer l'onglet."""
    import json
    import urllib.request
    from urllib.parse import quote as q
    api = {"youtube": "https://www.youtube.com/oembed?format=json&url=",
           "vimeo": "https://vimeo.com/api/oembed.json?url="}.get(emb["provider"])
    if not api:
        return ""
    try:
        req = urllib.request.Request(api + q(emb["watch"], safe=""), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=4) as r:   # noqa: S310 — adresse fixe
            return str(json.loads(r.read(200_000)).get("title") or "")[:160]
    except Exception:
        return ""


def probe(url: str) -> dict:
    """Regarde (en-têtes + début de page) si une adresse peut s'afficher dans un onglet intégré."""
    # urllib plutôt que httpx : certains sites (Wikipédia…) refusent l'empreinte TLS de httpx
    import html
    import urllib.error
    import urllib.request
    out = {"url": url, "frame": True, "type": "", "title": ""}
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.6",
                                               "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    try:
        resp = urllib.request.urlopen(req, timeout=8)    # noqa: S310 — http(s) vérifié par l'appelant
    except urllib.error.HTTPError as e:                  # page d'erreur : ses en-têtes restent utiles
        resp = e
    except (urllib.error.URLError, OSError, ValueError) as e:
        out["error"] = f"Site injoignable : {getattr(e, 'reason', e)}"
        return out
    with resp:
        out["url"] = resp.geturl() or url
        out["status"] = getattr(resp, "status", None) or getattr(resp, "code", None)
        headers = resp.headers
        ctype = (headers.get("content-type") or "").split(";")[0].strip().lower()
        out["type"] = ctype
        xfo = (headers.get("x-frame-options") or "").strip().lower()
        csp = " ".join(headers.get_all("content-security-policy") or []).lower()
        fa = re.search(r"frame-ancestors([^;]*)", csp)
        if xfo or (fa and "*" not in fa.group(1).split()):
            out["frame"] = False
        if ctype in ("text/html", "application/xhtml+xml"):
            try:
                buf = resp.read(150_000)
            except OSError:
                buf = b""
            m = re.search(rb"<title[^>]*>(.*?)</title>", buf, re.S | re.I)
            if m:
                out["title"] = re.sub(r"\s+", " ", html.unescape(m.group(1).decode("utf-8", "replace"))).strip()[:160]
    return out


# ----- serveur local -------------------------------------------------------------------------------
class LocalServer:
    def __init__(self, ui_dir: Path, creds: Callable[[], tuple[str, str]]):
        self.ui_dir = ui_dir.resolve()
        self.creds = creds
        self.secret = secrets.token_urlsafe(18)
        self.local: dict[str, Path] = {}
        self.lock = threading.Lock()
        self.proxy = httpx.Client(timeout=httpx.Timeout(60, connect=8), follow_redirects=False)
        handler = type("Handler", (_Handler,), {"owner": self})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True, name="jarvis-viewer").start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/{self.secret}/"

    @property
    def ui_url(self) -> str:
        return self.base + "ui/index.html"

    def register(self, path: str | Path) -> str:
        """Rend un fichier du PC lisible par la visionneuse ; renvoie son adresse locale."""
        p = Path(path).resolve()
        with self.lock:
            key = next((k for k, v in self.local.items() if v == p), None) or secrets.token_hex(6)
            self.local[key] = p
        return f"{self.base}local/{key}/{quote(p.name)}"

    def srv_url(self, fid: str) -> str:
        return f"{self.base}srv/{quote(fid)}"

    def close(self) -> None:
        self.httpd.shutdown()
        self.proxy.close()


class _Handler(BaseHTTPRequestHandler):
    owner: LocalServer
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):            # pas de journal console (exe sans fenêtre)
        pass

    def _fail(self, code: int, msg: str = "") -> None:
        body = msg.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parts = urlparse(self.path).path.split("/")
        if len(parts) < 3 or not hmac.compare_digest(parts[1], self.owner.secret):
            return self._fail(404)
        area, rest = parts[2], [unquote(p) for p in parts[3:]]
        try:
            if area == "ui":
                return self._ui("/".join(rest) or "index.html")
            if area == "local" and rest:
                return self._local(rest[0], rest[1:])
            if area == "srv" and rest:
                return self._srv(rest[0])
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        return self._fail(404)

    # interface
    def _ui(self, rel: str) -> None:
        p = (self.owner.ui_dir / rel).resolve()
        if self.owner.ui_dir not in p.parents or not p.is_file() or p.suffix.lower() not in UI_TYPES:
            return self._fail(404)
        data = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", UI_TYPES[p.suffix.lower()])
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    # fichier du PC (avec requêtes Range pour se déplacer dans une vidéo)
    def _local(self, key: str, rest: list[str]) -> None:
        p = self.owner.local.get(key)
        if not p or not p.is_file():
            return self._fail(404, "Fichier introuvable")
        main, rel = p, "/".join(rest)
        if rel and rel != p.name:
            # ressource annexe d'un modèle 3D (.bin, textures, .mtl) : même dossier, jamais au-dessus
            if p.suffix.lower() not in (".gltf", ".obj"):
                return self._fail(404)
            sub = (p.parent / rel).resolve()
            if p.parent.resolve() not in sub.parents or sub.suffix.lower() not in MODEL_PARTS or not sub.is_file():
                return self._fail(404)
            p = sub
        ext = p.suffix.lower()
        if p != main:
            ctype = MODEL_PARTS.get(ext)
        else:
            ctype = SERVABLE.get(ext) or ("text/plain; charset=utf-8" if ext in TEXT else None)
        if not ctype:
            return self._fail(415, "Type non affichable")
        size = p.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
        partial = bool(m and (m.group(1) or m.group(2)))
        if partial:
            if m.group(1):
                start = int(m.group(1))
                end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            if start >= size or start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(p, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                data = f.read(min(CHUNK, left))
                if not data:
                    break
                self.wfile.write(data)
                left -= len(data)

    # fichier du serveur Jarvis (relais authentifié)
    def _srv(self, fid: str) -> None:
        if not re.fullmatch(r"[\w-]{4,64}", fid):
            return self._fail(404)
        url, token = self.owner.creds()
        if not url or not token:
            return self._fail(503, "Serveur non configuré")
        headers = {"Authorization": f"Bearer {token}"}
        if self.headers.get("Range"):
            headers["Range"] = self.headers["Range"]
        req = self.owner.proxy.build_request("GET", f"{url.rstrip('/')}/api/files/{quote(fid)}/raw",
                                             params={"inline": 1}, headers=headers)
        try:
            r = self.owner.proxy.send(req, stream=True)
        except httpx.HTTPError as e:
            return self._fail(502, f"Serveur injoignable : {e}")
        try:
            ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
            if r.status_code >= 400:
                return self._fail(r.status_code, "Original indisponible sur le serveur")
            if ctype not in PROXY_TYPES:
                return self._fail(415, "Type non affichable")
            self.send_response(r.status_code)
            self.send_header("Content-Type", ctype)
            for h in ("content-length", "content-range", "accept-ranges"):
                if r.headers.get(h):
                    self.send_header(h.title(), r.headers[h])
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command == "HEAD":
                return
            for chunk in r.iter_raw(CHUNK):
                self.wfile.write(chunk)
        finally:
            r.close()


# ----- résolution : « quoi afficher » → description d'onglet pour l'interface -------------------------
class Viewer:
    def __init__(self, local: LocalServer, server: Callable, local_paths: dict[str, str]):
        self.local = local
        self.server = server                    # () -> JarvisServer | None
        self.local_paths = local_paths          # id serveur → chemin du fichier sur ce PC (fichiers joints)
        self.external: dict[str, dict] = {}     # clé d'onglet → fichier ouvrable avec Windows

    def resolve(self, spec: dict) -> dict:
        try:
            if spec.get("studio"):
                return self._studio(spec)
            if spec.get("path"):
                return self._local(spec)
            if spec.get("file"):
                return self._file(spec)
            if spec.get("url"):
                return self._url(spec)
        except Exception as e:                  # jamais d'exception vers l'interface : un onglet d'erreur
            log.exception("Ouverture impossible")
            return {"mode": "error", "title": spec.get("title") or "Erreur", "error": str(e)}
        return {"mode": "error", "title": "Rien à afficher", "error": "Rien à afficher."}

    def _studio(self, spec: dict) -> dict:
        """Studio du serveur (unité de code ou 3D) : page du serveur, jeton passé hors de l'adresse envoyée."""
        srv = self.server()
        if not srv:
            return {"mode": "error", "title": "Studio", "error": "Serveur non configuré (⚙)."}
        unit = "3d" if spec.get("studio") == "3d" else "code"
        query = f"unit={unit}" + (f"&p={quote(str(spec['project']))}" if spec.get("project") else "")
        url = f"{srv.url}/studio/?embed=1&{query}#token={quote(srv.token)}"
        title = spec.get("title") or ("Studio 3D" if unit == "3d" else "Studio code")
        return {"key": f"studio:{unit}", "mode": "web", "kind": "web", "title": title, "url": url, "frame": True,
                "start": 0, "page": 0}

    def _common(self, key: str, title: str, kind: str, **kw) -> dict:
        return {"key": key, "title": title, "kind": kind, **kw}

    def _local(self, spec: dict) -> dict:
        p = Path(spec["path"])
        if not p.is_file():
            return {"mode": "error", "title": p.name, "error": "Fichier introuvable sur ce PC."}
        kind = kind_of(p.name)
        key = "local:" + str(p.resolve()).lower()
        view = self._common(key, p.name, kind, local=True, path=str(p))
        if p.suffix.lower() in EXTERNAL_OK:
            self.external[key] = {"path": str(p)}
            view["external"] = True
        ext = p.suffix.lower()
        if ext in SERVABLE or ext in TEXT:
            view["src"] = self.local.register(p)
        view["mode"] = {"image": "image", "video": "video", "audio": "audio", "pdf": "pdf",
                        "text": "text", "model": "model"}.get(kind, "doc") if view.get("src") else "doc"
        view["ext"] = ext.lstrip(".")
        if view["mode"] in ("video", "audio") and ext not in SERVABLE:
            view["mode"] = "doc"
            view["note"] = "Ce format ne se lit pas dans la fenêtre : ouvrez-le avec le lecteur Windows."
        if view["mode"] == "doc" and not view.get("note"):
            view["note"] = ("Aperçu impossible sans lecture : cliquez sur « Demander à Jarvis » pour qu'il le lise, "
                            "ou ouvrez-le avec l'application Windows.")
            view["askable"] = True
        view.update(start=spec.get("start") or 0, page=spec.get("page") or 0)
        return view

    def _file(self, spec: dict) -> dict:
        srv = self.server()
        if not srv:
            return {"mode": "error", "title": "Fichier", "error": "Serveur non configuré."}
        fid = str(spec["file"])
        f = srv.file_info(fid, full=bool(spec.get("full")))
        kind = f.get("kind") or "file"
        key = "file:" + fid
        start, page = spec.get("start") or 0, spec.get("page") or 0
        base = {"file": fid, "status": f.get("status"), "progress": f.get("progress"), "detail": f.get("detail"),
                "summary": f.get("summary") or "", "content": f.get("content") or "",
                "truncated": f.get("truncated"), "meta_line": f.get("meta_line") or "",
                "kind_label": f.get("kind_label") or "", "start": start, "page": page}
        name = f.get("name") or "Fichier"
        if f.get("source") == "url" and f.get("origin"):
            view = self._url({"url": f["origin"], "title": name, "start": start, "page": page}, probe_it=kind == "web")
            view.update({k: v for k, v in base.items() if k not in ("start", "page")})
            view["key"] = key
            if kind == "web" and not view.get("frame", True):
                view["mode"] = "doc"           # page qui refuse l'affichage intégré : texte lu par Jarvis
                view["web_url"] = view.get("url")
            return view
        lp = self.local_paths.get(fid)
        ext = (f.get("ext") or Path(name).suffix).lower()
        view = self._common(key, name, kind, **base)
        if lp and Path(lp).is_file():
            view["local"] = True
            if ext in SERVABLE:
                view["src"] = self.local.register(lp)
            if Path(lp).suffix.lower() in EXTERNAL_OK:
                self.external[key] = {"path": lp}
                view["external"] = True
        elif f.get("has_original"):
            if ext in SERVABLE:
                view["src"] = self.local.srv_url(fid)
            if ext in EXTERNAL_OK:
                self.external[key] = {"file": fid, "name": name, "ext": ext}
                view["external"] = True
        mode = {"image": "image", "video": "video", "audio": "audio", "pdf": "pdf"}.get(kind)
        view["mode"] = mode if (mode and view.get("src")) else "doc"
        if mode in ("video", "audio") and not view.get("src"):
            view["note"] = ("Le fichier original n'est plus sur le serveur (trop volumineux) : voici ce que Jarvis "
                            "en a retenu.")
        return view

    def _url(self, spec: dict, probe_it: bool = True) -> dict:
        url = str(spec["url"]).strip()
        if not re.match(r"^https?://", url, re.I):
            url = "https://" + url.lstrip("/")
        start, page = int(spec.get("start") or 0), int(spec.get("page") or 0)
        host = (urlparse(url).hostname or "").removeprefix("www.")
        emb = embed_for(url, start)
        if emb:
            title = spec.get("title") or _oembed_title(emb) or f"Vidéo {emb['provider'].capitalize()}"
            return {"key": "embed:" + emb["provider"] + ":" + emb["id"], "mode": "embed", "kind": "video",
                    "title": title, "embed": emb,
                    "url": emb["watch"], "start": emb["start"]}
        ext = Path(urlparse(url).path).suffix.lower()
        view = {"key": "url:" + url, "url": url, "title": spec.get("title") or host or url, "start": start,
                "page": page}
        if ext in IMAGE or ext in VIDEO or ext in AUDIO:
            kind = kind_of("x" + ext)
            return {**view, "mode": kind, "kind": kind, "src": url}
        info = probe(url) if probe_it else {"frame": True, "type": "", "title": ""}
        if info.get("error"):
            return {**view, "mode": "error", "kind": "web", "error": info["error"]}
        ctype = info.get("type", "")
        if ctype.startswith(("image/", "video/", "audio/")) and ctype != "image/svg+xml":
            kind = ctype.split("/")[0]
            return {**view, "mode": kind, "kind": kind, "src": info["url"]}
        kind = "pdf" if ctype == "application/pdf" or ext == ".pdf" else "web"
        title = spec.get("title") or info.get("title") or host or url
        return {**view, "title": title, "mode": "web", "kind": kind, "url": info.get("url") or url,
                "frame": bool(info.get("frame", True))}

    # ouvrir avec l'application Windows (Word, Excel, lecteur vidéo…)
    def open_external(self, key: str) -> dict:
        ent = self.external.get(key)
        if not ent:
            return {"ok": False, "message": "Ce fichier ne peut pas être ouvert avec Windows."}
        path = ent.get("path")
        if not path:
            srv = self.server()
            if not srv:
                return {"ok": False, "message": "Serveur non configuré."}
            folder = Path(tempfile.gettempdir()) / "Jarvis" / "ouverts" / re.sub(r"\W", "", ent["file"])
            folder.mkdir(parents=True, exist_ok=True)
            safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(ent["name"]).stem)[:80] or "fichier"
            dest = folder / f"{safe}{ent['ext']}"
            if not dest.exists():
                tmp = dest.with_suffix(dest.suffix + ".part")
                srv.download(ent["file"], tmp)
                shutil.move(str(tmp), str(dest))
            path = str(dest)
        if Path(path).suffix.lower() not in EXTERNAL_OK:
            return {"ok": False, "message": "Type de fichier non autorisé."}
        os.startfile(path)                      # noqa: S606 — types vérifiés ci-dessus
        return {"ok": True}


