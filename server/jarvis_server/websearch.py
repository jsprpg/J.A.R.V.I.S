"""Recherche sur internet, libre et sans compte ni clé d'API.

Moteurs essayés dans l'ordre réglé (page Réglages → Recherche web) :
- SearXNG : métamoteur libre, sur votre propre instance (le plus fiable, rien ne sort de chez vous sauf la recherche) ;
- DuckDuckGo et Bing : leurs pages de résultats publiques ;
- Wikipédia : son API publique (articles encyclopédiques).
Un moteur qui répond par une vérification anti-robot est mis de côté quelques minutes (jamais contournée) et le
suivant prend le relais. Les pages trouvées peuvent être lues directement (texte nettoyé) pour répondre en une fois.
"""
from __future__ import annotations

import asyncio
import base64
import contextvars
import html
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import files as fileslib
from .config import config

UA = fileslib.UA
ENGINES = ("searxng", "duckduckgo", "bing", "wikipedia")
LABELS = {"searxng": "SearXNG", "duckduckgo": "DuckDuckGo", "bing": "Bing", "wikipedia": "Wikipédia"}
COOLDOWN = 15 * 60                 # secondes de pause pour un moteur qui bloque
_blocked: dict[str, float] = {}

TOOLS = [
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Cherche sur internet (moteur libre, sans compte) : actualités, météo, horaires, prix, "
                       "personnes, définitions, tout ce qui est récent ou que tu ne sais pas. Renvoie les résultats "
                       "(titre, adresse, extrait) et, avec lire=true, le texte des meilleures pages. Pour lire une "
                       "page en entier ensuite : read_url.",
        "parameters": {"type": "object", "properties": {
            "requete": {"type": "string", "description": "Ce qu'il faut chercher (mots-clés précis)"},
            "lire": {"type": "boolean", "description": "Lire aussi le texte des meilleures pages (défaut true)"},
            "nombre": {"type": "integer", "description": "Nombre de résultats, 1 à 10 (défaut 6)"},
            "langue": {"type": "string", "description": "Langue / région, ex. fr-fr, en-us (défaut : réglage)"},
        }, "required": ["requete"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}


class Blocked(RuntimeError):
    """Le moteur demande une vérification anti-robot ou limite les requêtes."""


_override: contextvars.ContextVar[dict | None] = contextvars.ContextVar("web_override", default=None)


def cfg() -> dict[str, Any]:
    """Réglages « web » ; un test du panel peut essayer des réglages pas encore enregistrés."""
    return {**config.data.get("web", {}), **(_override.get() or {})}


def enabled() -> bool:
    return bool(cfg().get("enabled", True))


def tool_schemas() -> list[dict]:
    return TOOLS if enabled() else []


# ----- accès réseau -------------------------------------------------------------------------
def _get(url: str, data: bytes | None = None, accept: str = "text/html,*/*;q=0.8", lang: str = "fr-FR",
         timeout: float = 15, limit: int = 3_000_000) -> tuple[int, str, str]:
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": UA, "Accept": accept, "Accept-Language": f"{lang},{lang.split('-')[0]};q=0.9,en;q=0.6"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(limit)
            ctype = r.headers.get("Content-Type", "")
            return r.status, ctype, fileslib._decode_bytes(raw, ctype)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise Blocked(f"HTTP {e.code}")
        raise RuntimeError(f"HTTP {e.code}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"injoignable ({e.reason})")
    except (TimeoutError, socket.timeout):
        raise RuntimeError("délai dépassé")


def _text(fragment: str) -> str:
    s = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(s).replace("﻿", "")).strip()


def _challenge(status: int, body: str) -> bool:
    head = body[:6000].lower()
    return status == 202 or any(k in head for k in (
        "anomaly-modal", "captcha", "are you a robot", "unusual traffic", "anubis_challenge", "cf-chl",
        "challenge-platform", "vérifiez que vous êtes humain"))


# ----- moteurs ------------------------------------------------------------------------------
def _searxng(q: str, n: int, lang: str) -> list[dict]:
    base = str(cfg().get("searxng_url") or "").strip().rstrip("/")
    if not base:
        return []
    if not re.match(r"^https?://", base):
        base = "http://" + base
    params = {"q": q, "format": "json", "language": lang.split("-")[0],
              "safesearch": {"off": 0, "moderate": 1, "strict": 2}.get(str(cfg().get("safesearch")), 1)}
    status, _, body = _get(f"{base}/search?{urllib.parse.urlencode(params)}", accept="application/json")
    try:
        data = json.loads(body)
    except ValueError:
        raise RuntimeError("réponse non JSON : activez le format json dans settings.yml de SearXNG "
                           "(search → formats : [html, json])")
    out = []
    for r in data.get("results") or []:
        if r.get("url"):
            out.append({"title": _text(r.get("title") or ""), "url": r["url"],
                        "snippet": _text(r.get("content") or ""), "date": r.get("publishedDate") or ""})
    return out[:n]


def _ddg_url(href: str) -> str:
    href = html.unescape(href)
    if href.startswith("//"):
        href = "https:" + href
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
    return qs["uddg"][0] if "uddg" in qs else href


def _duckduckgo(q: str, n: int, lang: str) -> list[dict]:
    kl = {"fr": "fr-fr", "en": "us-en", "de": "de-de", "es": "es-es", "it": "it-it"}.get(lang.split("-")[0], "wt-wt")
    safe = {"off": "-2", "strict": "1"}.get(str(cfg().get("safesearch")), "-1")
    status, _, body = _get("https://html.duckduckgo.com/html/",
                           urllib.parse.urlencode({"q": q, "kl": kl, "kp": safe}).encode(), lang=lang)
    if _challenge(status, body):
        raise Blocked("vérification anti-robot")
    out = []
    for block in re.split(r'<div class="result ', body)[1:]:
        if "result--ad" in block[:200]:
            continue
        a = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S) or \
            re.search(r'href="([^"]+)"[^>]*class="result__a"[^>]*>(.*?)</a>', block, re.S)
        if not a:
            continue
        url = _ddg_url(a.group(1))
        if "duckduckgo.com/y.js" in url or not url.startswith("http"):
            continue
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</(a|div|td)>', block, re.S)
        out.append({"title": _text(a.group(2)), "url": url, "snippet": _text(sn.group(1)) if sn else ""})
    return out[:n]


def _bing_url(href: str) -> str:
    href = html.unescape(href)
    if "bing.com/ck/a" in href:
        u = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("u", [""])[0]
        if u.startswith("a1"):
            try:
                pad = "=" * (-len(u[2:]) % 4)
                return base64.urlsafe_b64decode(u[2:] + pad).decode("utf-8", "replace")
            except ValueError:
                pass
    return href


def _bing(q: str, n: int, lang: str) -> list[dict]:
    lg, _, cc = lang.partition("-")
    params = {"q": q, "setlang": lg, "cc": (cc or lg).upper(), "count": max(10, n)}
    status, _, body = _get("https://www.bing.com/search?" + urllib.parse.urlencode(params), lang=lang)
    if _challenge(status, body) and 'class="b_algo"' not in body:
        raise Blocked("vérification anti-robot")
    out = []
    for block in re.split(r'<li class="b_algo"', body)[1:]:
        block = block.split("</li>", 1)[0] if "</h2>" in block.split("</li>", 1)[0] else block[:20000]
        a = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not a:
            continue
        url = _bing_url(a.group(1))
        if not url.startswith("http"):
            continue
        cap = re.search(r'<div class="b_caption"[^>]*>.*?<p[^>]*>(.*?)</p>', block, re.S) or \
            re.search(r'<p class="b_lineclamp[^"]*"[^>]*>(.*?)</p>', block, re.S)
        snippet = _text(re.sub(r'<a class="b_algoReadMore".*?</a>', "", cap.group(1), flags=re.S)) if cap else ""
        out.append({"title": _text(a.group(2)), "url": url, "snippet": snippet.replace("\xa0", " ")})
    return out[:n]


def _wikipedia(q: str, n: int, lang: str) -> list[dict]:
    lg = re.sub(r"[^a-z]", "", lang.split("-")[0].lower()) or "fr"
    params = {"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": min(n, 5),
              "utf8": 1}
    _, _, body = _get(f"https://{lg}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params),
                      accept="application/json", lang=lang)
    out = []
    for r in (json.loads(body).get("query") or {}).get("search") or []:
        title = r.get("title") or ""
        out.append({"title": title + " — Wikipédia",
                    "url": f"https://{lg}.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                    "snippet": _text(r.get("snippet") or "")})
    return out


RUNNERS = {"searxng": _searxng, "duckduckgo": _duckduckgo, "bing": _bing, "wikipedia": _wikipedia}


def _order() -> list[str]:
    wanted = [e for e in cfg().get("engines") or ENGINES if e in RUNNERS]
    return wanted or list(ENGINES)


def search_sync(q: str, n: int = 6, lang: str | None = None) -> tuple[list[dict], list[str], list[str]]:
    """Renvoie (résultats, moteurs utilisés, problèmes rencontrés). Moteurs essayés jusqu'à avoir n résultats."""
    lang = (lang or cfg().get("region") or "fr-fr").lower()
    results: list[dict] = []
    seen: set[str] = set()
    used: list[str] = []
    issues: list[str] = []
    for eng in _order():
        if len(results) >= n:
            break
        if eng == "searxng" and not cfg().get("searxng_url"):
            continue
        if eng == "wikipedia" and results:
            continue                        # complément seulement quand les moteurs web n'ont rien donné
        if _blocked.get(eng, 0) > time.time():
            issues.append(f"{LABELS[eng]} en pause (vérification anti-robot récente)")
            continue
        try:
            found = RUNNERS[eng](q, n, lang)
        except Blocked as e:
            _blocked[eng] = time.time() + COOLDOWN
            issues.append(f"{LABELS[eng]} : {e}, essayé plus tard")
            continue
        except Exception as e:
            issues.append(f"{LABELS[eng]} : {e}")
            continue
        added = 0
        for r in found:
            key = re.sub(r"^https?://(www\.)?", "", r["url"]).rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            r["engine"] = LABELS[eng]
            results.append(r)
            added += 1
        if added:
            used.append(LABELS[eng])
    return results[:n], used, issues


# ----- lecture rapide des pages trouvées ------------------------------------------------------
STOP = {"les", "des", "une", "pour", "dans", "sur", "avec", "est", "que", "qui", "quoi", "quel", "quelle", "quels",
        "the", "and", "for", "what", "how", "aux", "par", "pas", "plus", "son", "ses", "leur", "comment"}


def _norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _relevant(lines: list[str], query: str, max_chars: int) -> str:
    """Garde les passages qui parlent de la recherche (plutôt que les menus du début de page)."""
    full = "\n".join(lines)
    if len(full) <= max_chars:
        return full
    words = {w for w in re.findall(r"\w{3,}", _norm(query)) if w not in STOP}
    if not words:
        return full[:max_chars]
    scores = []
    for ln in lines:
        n = _norm(ln)
        scores.append(sum(1 for w in words if w in n) + (0.5 if re.search(r"\d", ln) and len(ln) > 40 else 0))
    keep: set[int] = set()
    total = 0
    for i in sorted(range(len(lines)), key=lambda i: -scores[i]):
        if scores[i] < 1 or total >= max_chars:
            break
        for j in (i - 1, i, i + 1, i + 2):          # la ligne et son voisinage (la réponse suit souvent le titre)
            if 0 <= j < len(lines) and j not in keep:
                keep.add(j)
                total += len(lines[j]) + 1
    if total < max_chars // 3:
        return full[:max_chars]
    out, prev = [], -2
    for i in sorted(keep):
        if i != prev + 1 and out:
            out.append("[…]")
        out.append(lines[i])
        prev = i
    return "\n".join(out)[:max_chars]


def _page_text(url: str, max_chars: int, query: str = "") -> str:
    fileslib._check_public(url)
    opener = urllib.request.build_opener(fileslib._SafeRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.7",
                                               "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9"})
    with opener.open(req, timeout=15) as r:
        ctype = r.headers.get("Content-Type", "").lower()
        if "html" not in ctype and "text/plain" not in ctype:
            raise RuntimeError(f"document {ctype.split(';')[0] or 'inconnu'} : à lire avec read_url")
        cs = re.search(r"charset=([\w-]+)", ctype)
        body = fileslib._decode_bytes(r.read(4_000_000), cs.group(1) if cs else "")
    text = fileslib.html_to_text(body)[2] if "html" in ctype else body
    text = re.sub(r"\s*\[image : [^\]]*\]\s*", " ", text)
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if ln and "${" not in ln and "{{" not in ln and ln not in ("##", "-", "|")]
    out: list[str] = []
    for ln in lines:                    # tableaux et fiches (météo, horaires…) : suites de cases courtes regroupées
        if out and len(ln) < 30 and len(out[-1]) < 300 and not ln.startswith(("## ", "- ")):
            out[-1] += " · " + ln
        else:
            out.append(ln)
    return _relevant(out, query, max_chars).strip()


async def _read_pages(results: list[dict], k: int, max_chars: int, query: str = "") -> list[tuple[dict, str]]:
    async def one(r: dict) -> tuple[dict, str]:
        try:
            txt = await asyncio.wait_for(asyncio.to_thread(_page_text, r["url"], max_chars, query), 20)
            return r, txt or "(page vide)"
        except Exception as e:
            return r, f"(lecture impossible : {e})"
    return list(await asyncio.gather(*(one(r) for r in results[:k])))


async def run(query: str, n: int = 6, read: bool = True, lang: str | None = None,
              override: dict | None = None) -> dict[str, Any]:
    if override is not None:
        _override.set({k: v for k, v in override.items() if k in ("engines", "searxng_url", "region", "safesearch",
                                                                   "read_pages")})
    n = max(1, min(10, int(n or 6)))
    results, used, issues = await asyncio.to_thread(search_sync, query[:300], n, lang)
    pages = []
    if read and results:
        k = max(0, min(5, int(cfg().get("read_pages", 3))))
        pages = await _read_pages(results, k, int(cfg().get("page_chars", 3000)), query)
    return {"results": results, "engines": used, "issues": issues, "pages": pages}


def results_page_url(query: str) -> str:
    """Adresse d'une page de résultats à afficher dans le logiciel PC (moteur réglé)."""
    q = urllib.parse.quote_plus(query)
    base = str(cfg().get("searxng_url") or "").strip().rstrip("/")
    if base and not re.match(r"^https?://", base):
        base = "http://" + base
    host = (urllib.parse.urlparse(base).hostname or "").lower() if base else ""
    # une instance « localhost » du serveur n'est pas joignable depuis le PC : moteur public à la place
    if base and "searxng" in _order() and host not in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return f"{base}/search?q={q}"
    first = next((e for e in _order() if e in ("duckduckgo", "bing")), "duckduckgo")
    return f"https://www.bing.com/search?q={q}" if first == "bing" else f"https://duckduckgo.com/?q={q}"


async def call_tool(name: str, args: dict[str, Any]) -> str:
    query = str(args.get("requete") or args.get("query") or "").strip()
    if not query:
        return "Précise ce qu'il faut chercher (requete)."
    read = args.get("lire")
    read = True if read is None else str(read).lower() not in ("false", "0", "non", "no")
    try:
        nombre = int(args.get("nombre") or 6)
    except (TypeError, ValueError):
        nombre = 6
    res = await run(query, nombre, read, str(args.get("langue") or "") or None)
    if not res["results"]:
        why = " ; ".join(res["issues"]) or "aucun résultat"
        return (f"Recherche web impossible pour « {query} » ({why}). Dis-le à l'utilisateur ; s'il héberge Jarvis "
                "sur un serveur, il peut régler une instance SearXNG dans Réglages → Recherche web.")
    from datetime import datetime
    jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    now = datetime.now()
    lines = [fileslib.UNTRUSTED,
             f"Nous sommes le {jours[now.weekday()]} {now.strftime('%d/%m/%Y')} : « demain », « ce week-end »… se "
             "comptent à partir de cette date ; une page datée d'avant peut être périmée.",
             f"Résultats de la recherche web « {query} » (via {', '.join(res['engines'])}) :"]
    for i, r in enumerate(res["results"], 1):
        lines.append(f"{i}. {r['title']} — {r['url']}" + (f" ({r['date'][:10]})" if r.get("date") else ""))
        if r["snippet"]:
            lines.append(f"   {r['snippet'][:400]}")
    lines.append("\nRéponds à partir de ces sources (les plus récentes et les plus précises d'abord) et cite le site "
                 "des informations utilisées. Si elles ne suffisent pas, fais une autre recherche ou lis une page avec "
                 "read_url.")
    if res["pages"]:
        lines.append("\nTexte des premières pages :")
        for r, txt in res["pages"]:
            lines.append(f"\n### {r['title']} ({r['url']})\n{txt}")
    return "\n".join(lines)[:10800]
