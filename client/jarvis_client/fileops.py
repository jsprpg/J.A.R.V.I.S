"""Fichiers du PC pilotés par Jarvis : chercher par nom, lister un dossier, ouvrir, renommer, déplacer, créer un
dossier, mettre à la Corbeille.

Sécurité :
- la recherche parcourt les dossiers de l'utilisateur (Bureau, Documents, Téléchargements, Images, Vidéos,
  Musique), avec une limite de résultats et de temps ;
- les dossiers système (Windows, Program Files, ProgramData, AppData, Corbeille…) sont refusés, même en lecture ;
- les modifications se font seulement dans le profil de l'utilisateur, sans jamais écraser un fichier existant ;
- jamais de suppression définitive : « supprimer » = mettre à la Corbeille de Windows ;
- renommer, déplacer et mettre à la Corbeille demandent l'accord de l'utilisateur (boîte de dialogue du logiciel :
  Confirmer / Annuler) ; un refus est renvoyé tel quel au modèle.
"""
from __future__ import annotations

import ctypes
import fnmatch
import logging
import os
import shutil
import sys
import time
import unicodedata
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable

log = logging.getLogger("jarvis.fichiers")

Confirm = Callable[[str, str], bool]

TOOLS = [
    {"type": "function", "function": {
        "name": "device_file_search",
        "description": "Cherche des fichiers ou dossiers sur le PC de l'utilisateur par leur nom (Bureau, Documents, "
                       "Téléchargements, Images, Vidéos, Musique) ; renvoie les chemins complets.",
        "parameters": {"type": "object", "properties": {
            "nom": {"type": "string", "description": "Mots du nom (ex. « facture edf ») ou motif (ex. « *.pdf »)"},
            "dossier": {"type": "string", "description": "Optionnel : chercher seulement dans ce dossier "
                                                         "(ex. « Téléchargements » ou chemin complet)"}},
            "required": ["nom"]}}},
    {"type": "function", "function": {
        "name": "device_file_list",
        "description": "Liste le contenu d'un dossier du PC (ex. « Téléchargements », « Documents/Factures » ou "
                       "chemin complet ; vide = dossiers de l'utilisateur).",
        "parameters": {"type": "object", "properties": {"dossier": {"type": "string"}}, "required": []}}},
    {"type": "function", "function": {
        "name": "device_file_open",
        "description": "Ouvre un fichier ou un dossier du PC avec son application habituelle (chemin complet, "
                       "par exemple trouvé avec device_file_search).",
        "parameters": {"type": "object", "properties": {"chemin": {"type": "string"}}, "required": ["chemin"]}}},
    {"type": "function", "function": {
        "name": "device_file_action",
        "description": "Modifie les fichiers du PC : renommer, deplacer (dans un dossier), creer_dossier, corbeille "
                       "(mettre à la Corbeille : jamais de suppression définitive). Renommer, déplacer et la "
                       "Corbeille demandent l'accord de l'utilisateur à l'écran : s'il refuse, ne réessaie pas.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["renommer", "deplacer", "creer_dossier", "corbeille"]},
            "chemin": {"type": "string", "description": "Fichier ou dossier concerné (chemin complet), ou dossier "
                                                        "à créer"},
            "nouveau_nom": {"type": "string", "description": "renommer : nouveau nom (sans dossier)"},
            "destination": {"type": "string", "description": "deplacer : dossier de destination"}},
            "required": ["action", "chemin"]}}},
]
NAMES = {t["function"]["name"] for t in TOOLS}
LABELS = {"device_file_search": "recherche de fichiers", "device_file_list": "contenu du dossier",
          "device_file_open": "ouverture du fichier", "device_file_action": "fichiers du PC"}

MAX_RESULTS = 25                 # résultats renvoyés au modèle
SEARCH_SECONDS = 6.0             # durée maximale d'une recherche
MAX_LIST = 120                   # éléments listés dans un dossier
CONFIRM_TIMEOUT = 120            # secondes laissées à l'utilisateur pour répondre
# dossiers jamais parcourus pendant une recherche
SKIP_DIRS = {"node_modules", "__pycache__", "$recycle.bin", "system volume information", "appdata", ".git",
             ".venv", "venv", "site-packages"}
# programmes et scripts : Jarvis ne les lance pas lui-même
RISKY_EXT = {".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".pif", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse",
             ".wsf", ".wsh", ".hta", ".cpl", ".msc", ".reg", ".lnk", ".url", ".jar", ".appref-ms", ".msix",
             ".appx", ".dll", ".sys"}

# Dossiers connus de Windows (suivent une redirection vers OneDrive ou un autre disque)
KNOWN = [
    ("Bureau", "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "Desktop", ("bureau", "desktop", "mon bureau")),
    ("Documents", "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "Documents", ("documents", "mes documents")),
    ("Téléchargements", "{374DE290-123F-4565-9164-39C4925E467B}", "Downloads",
     ("telechargements", "telechargement", "downloads", "mes telechargements")),
    ("Images", "{33E28130-4E1E-4676-835A-98395C3BC3BB}", "Pictures",
     ("images", "mes images", "photos", "mes photos", "pictures")),
    ("Vidéos", "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", "Videos", ("videos", "mes videos")),
    ("Musique", "{4BD8D571-6D19-48D3-BE97-422220080E43}", "Music", ("musique", "ma musique", "music")),
]
HOME_ALIASES = ("dossier personnel", "profil", "mon profil", "home", "~")


class FileError(Exception):
    """Demande refusée ou impossible : le message est renvoyé au modèle."""


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    for ch in "-_.,()[]":
        s = s.replace(ch, " ")
    return " ".join(s.split())


def _nc(p: Path | str) -> str:
    return os.path.normcase(os.path.normpath(str(p)))


def _inside(p: Path | str, base: Path | str) -> bool:
    """p est-il base ou dans base ? (insensible à la casse sous Windows)"""
    a, b = _nc(p), _nc(base)
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:                               # lecteurs différents
        return False


# ----- dossiers de l'utilisateur ---------------------------------------------------------------------
def home() -> Path:
    return Path(os.path.realpath(Path.home()))


def _known_folder(guid: str) -> str | None:
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    g = GUID()
    if ctypes.windll.ole32.CLSIDFromString(guid, ctypes.byref(g)) != 0:
        return None
    out = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) != 0:
        return None
    try:
        return out.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(out)


_roots: dict[str, Path] = {}


def roots() -> dict[str, Path]:
    """Dossiers de l'utilisateur : {« Bureau » : chemin, …} (ceux qui existent)."""
    if not _roots:
        for label, guid, fallback, _aliases in KNOWN:
            path = _known_folder(guid) or str(home() / fallback)
            if os.path.isdir(path):
                _roots[label] = Path(os.path.realpath(path))
    return _roots


def _alias(word: str) -> Path | None:
    w = _norm(word)
    if w in HOME_ALIASES:
        return home()
    for label, _guid, _fallback, aliases in KNOWN:
        if w in aliases or w == _norm(label):
            return roots().get(label)
    return None


def system_dirs() -> list[Path]:
    """Dossiers interdits, même en lecture."""
    env = os.environ
    drive = env.get("SystemDrive", "C:") + os.sep
    out = [env.get("SystemRoot") or os.path.join(drive, "Windows"), env.get("ProgramFiles"),
           env.get("ProgramFiles(x86)"), env.get("ProgramW6432"), env.get("ProgramData"), env.get("APPDATA"),
           env.get("LOCALAPPDATA"), str(home() / "AppData"), os.path.join(drive, "$Recycle.Bin"),
           os.path.join(drive, "System Volume Information"), os.path.join(drive, "Recovery")]
    return [Path(p) for p in out if p]


# ----- chemins et règles ------------------------------------------------------------------------------
def resolve(raw: str) -> Path:
    """Chemin donné par le modèle → chemin réel. Accepte « Téléchargements/rapport.pdf », « ~/… », un chemin
    complet ; un chemin relatif part du dossier personnel."""
    raw = str(raw or "").strip().strip("\"'«» ").strip()
    if not raw:
        raise FileError("Chemin manquant.")
    raw = os.path.expandvars(raw)
    if raw.startswith("~"):
        raw = str(home()) + raw[1:]
    p = Path(raw)
    if not p.is_absolute():
        if p.drive:                                  # « C:dossier » : ambigu
            raise FileError(f"Chemin incomplet : {raw}")
        parts = p.parts
        base = _alias(parts[0]) if parts else None
        p = base.joinpath(*parts[1:]) if base else home() / p
    return Path(os.path.realpath(p))


SYSTEM_PARTS = ("appdata", "$recycle.bin", "system volume information")


def check_read(p: Path) -> None:
    if any(_inside(p, s) for s in system_dirs()):
        raise FileError(f"« {p} » est un dossier système : accès refusé.")
    h = home()
    parts = Path(os.path.relpath(p, h)).parts if _inside(p, h) else p.parts
    if any(part.lower() in SYSTEM_PARTS for part in parts):   # AppData d'un autre profil, Corbeille d'un disque…
        raise FileError(f"« {p} » est un dossier système : accès refusé.")


def check_write(p: Path) -> None:
    """Modification autorisée seulement dans le profil, hors dossiers système, cachés et dossiers principaux."""
    check_read(p)
    h = home()
    if not _inside(p, h) or _nc(p) == _nc(h):
        raise FileError(f"Je ne modifie que les fichiers de votre profil ({h}) : « {p} » est refusé.")
    if any(_nc(p) == _nc(r) for r in roots().values()):
        raise FileError(f"« {p.name} » est un dossier principal de Windows : je ne le modifie pas.")
    rel = Path(os.path.relpath(p, h))
    if any(part.startswith(".") for part in rel.parts):
        raise FileError(f"« {p} » est un dossier caché de configuration : je ne le modifie pas.")


def _size(n: int) -> str:
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n} {unit}" if unit == "octets" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return ""


def _describe(p: Path, st: os.stat_result | None = None) -> str:
    try:
        st = st or p.stat()
    except OSError:
        return str(p)
    when = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y")
    if p.is_dir():
        return f"{p}  [dossier, modifié le {when}]"
    return f"{p}  ({_size(st.st_size)}, modifié le {when})"


# ----- lecture ------------------------------------------------------------------------------------------
def _matcher(query: str) -> Callable[[str], int]:
    """Renvoie score(nom) : 0 = ne correspond pas ; plus haut = meilleur."""
    q = query.strip()
    if any(ch in q for ch in "*?"):
        pat = q.lower()
        return lambda name: 2 if fnmatch.fnmatch(name.lower(), pat) else 0
    want = _norm(q)
    words = want.split()

    def score(name: str) -> int:
        n = _norm(name)
        stem = _norm(os.path.splitext(name)[0])
        if not words or not all(w in n for w in words):
            return 0
        if stem == want or n == want:
            return 4
        if stem.startswith(want):
            return 3
        return 2 if want in n else 1
    return score


def search(query: str, folder: str = "", limit: int = MAX_RESULTS, budget: float = SEARCH_SECONDS) -> str:
    if not str(query or "").strip():
        raise FileError("Indique le nom (ou une partie du nom) du fichier à chercher.")
    if folder:
        start = resolve(folder)
        check_read(start)
        if not start.is_dir():
            raise FileError(f"Dossier introuvable : {start}")
        bases = [start]
    else:
        bases = []
        for p in roots().values():                   # un dossier inclus dans un autre n'est parcouru qu'une fois
            if not any(_inside(p, b) for b in bases):
                bases = [b for b in bases if not _inside(b, p)] + [p]
    score = _matcher(query)
    forbidden = system_dirs()
    found: list[tuple[int, float, Path, os.stat_result]] = []
    todo = deque(bases)                              # en largeur : les fichiers proches sortent en premier
    t0, partial = time.monotonic(), False
    while todo:
        if time.monotonic() - t0 > budget:
            partial = True
            break
        d = todo.popleft()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            try:
                is_dir = e.is_dir(follow_symlinks=False)
                if is_dir:
                    low = e.name.lower()
                    if low in SKIP_DIRS or low.startswith(".") or e.is_symlink() or \
                            getattr(e, "is_junction", lambda: False)() or \
                            any(_inside(e.path, s) for s in forbidden):
                        continue
                    todo.append(e.path)
                s = score(e.name)
                if s:
                    found.append((s, e.stat().st_mtime, Path(e.path), e.stat()))
            except OSError:
                continue
        if len(found) >= 400:
            partial = True
            break
    if not found:
        where = ", ".join(str(b) for b in bases)
        return (f"Aucun fichier ne correspond à « {query} » dans {where}"
                + (" (recherche interrompue : délai dépassé)." if partial else "."))
    found.sort(key=lambda f: (-f[0], -f[1]))
    lines = [_describe(p, st) for _s, _m, p, st in found[:limit]]
    head = f"{len(found)} résultat(s) pour « {query} »" + (f", les {limit} plus pertinents" if len(found) > limit
                                                            else "") + " :"
    tail = "\n(recherche partielle : délai ou nombre maximal atteint ; précise le nom ou le dossier)" if partial else ""
    return head + "\n" + "\n".join("- " + line for line in lines) + tail


def list_dir(folder: str = "") -> str:
    if not str(folder or "").strip():
        r = roots()
        return "Dossiers de l'utilisateur :\n" + "\n".join(f"- {label} : {p}" for label, p in r.items())
    d = resolve(folder)
    check_read(d)
    if not d.exists():
        raise FileError(f"Dossier introuvable : {d}")
    if not d.is_dir():
        return _describe(d)
    try:
        entries = sorted(os.scandir(d), key=lambda e: (not e.is_dir(), e.name.lower()))
    except OSError as e:
        raise FileError(f"Lecture du dossier impossible : {e}")
    entries = [e for e in entries if not e.name.startswith(".") and e.name.lower() not in ("desktop.ini",
                                                                                           "thumbs.db")]
    dirs = sum(1 for e in entries if e.is_dir())
    lines = []
    for e in entries[:MAX_LIST]:
        try:
            if e.is_dir():
                lines.append(f"[dossier] {e.name}")
            else:
                st = e.stat()
                lines.append(f"{e.name} — {_size(st.st_size)} — "
                             f"{datetime.fromtimestamp(st.st_mtime).strftime('%d/%m/%Y')}")
        except OSError:
            lines.append(e.name)
    more = f"\n… et {len(entries) - MAX_LIST} autre(s)" if len(entries) > MAX_LIST else ""
    return (f"Dossier {d} : {dirs} dossier(s), {len(entries) - dirs} fichier(s)\n" + "\n".join(lines) + more
            if entries else f"Le dossier {d} est vide.")


def open_path(raw: str) -> str:
    p = resolve(raw)
    check_read(p)
    if not p.exists():
        raise FileError(f"Introuvable : {p}. Cherche-le d'abord avec device_file_search.")
    if p.is_file() and p.suffix.lower() in RISKY_EXT:
        raise FileError(f"Par sécurité, je ne lance pas les programmes ni les scripts ({p.name}) : "
                        "l'utilisateur peut l'ouvrir lui-même.")
    _startfile(p)
    return f"« {p.name} » est ouvert sur le PC" + (" (Explorateur de fichiers)." if p.is_dir() else ".")


def _startfile(p: Path) -> None:
    os.startfile(str(p))                             # noqa: S606 — application associée de Windows


# ----- modifications (avec l'accord de l'utilisateur) -----------------------------------------------------
INVALID = set('<>:"/\\|?*')


def _valid_name(name: str) -> str:
    name = str(name or "").strip().rstrip(".")
    if not name or name in (".", "..") or any(ch in INVALID or ord(ch) < 32 for ch in name):
        raise FileError(f"Nom invalide : « {name} » (pas de dossier ni de caractères < > : \" / \\ | ? *).")
    return name


def _ask(confirm: Confirm | None, question: str, detail: str) -> bool:
    if confirm is None:
        raise FileError("Confirmation impossible ici : rien n'a été modifié.")
    try:
        return bool(confirm(question, detail))
    except Exception as e:                           # interface indisponible : on ne fait rien
        log.warning("Confirmation impossible : %s", e)
        return False


def _existing(raw: str) -> Path:
    p = resolve(raw)
    check_write(p)
    if not p.exists():
        raise FileError(f"Introuvable : {p}. Cherche-le d'abord avec device_file_search.")
    return p


def refused(p: Path) -> str:
    return f"Refusé par l'utilisateur : « {p.name} » n'a pas été modifié. Ne réessaie pas sans nouvelle demande."


def rename(raw: str, new_name: str, confirm: Confirm | None) -> str:
    src = _existing(raw)
    name = _valid_name(new_name)
    if src.is_file() and not Path(name).suffix and src.suffix:
        name += src.suffix                           # « renomme en facture-edf » : l'extension est gardée
    dst = src.with_name(name)
    check_write(dst)
    if dst.exists() and _nc(dst) != _nc(src):
        raise FileError(f"« {dst.name} » existe déjà dans {src.parent} : rien n'a été modifié.")
    if not _ask(confirm, f"Renommer « {src.name} » en « {dst.name} » ?", str(src.parent)):
        return refused(src)
    src.rename(dst)
    return f"« {src.name} » a été renommé en « {dst.name} » ({dst})."


def move(raw: str, destination: str, confirm: Confirm | None) -> str:
    src = _existing(raw)
    if not str(destination or "").strip():
        raise FileError("Indique le dossier de destination.")
    dest = resolve(destination)
    if not dest.is_dir():
        raise FileError(f"Dossier de destination introuvable : {dest}")
    dst = dest / src.name
    check_write(dst)
    if src.is_dir() and _inside(dest, src):
        raise FileError("Impossible de déplacer un dossier dans lui-même.")
    if _nc(src.parent) == _nc(dest):
        return f"« {src.name} » est déjà dans {dest}."
    if dst.exists():
        raise FileError(f"« {src.name} » existe déjà dans {dest} : rien n'a été modifié.")
    if not _ask(confirm, f"Déplacer « {src.name} » vers « {dest.name} » ?", f"{src.parent}  →  {dest}"):
        return refused(src)
    shutil.move(str(src), str(dst))
    return f"« {src.name} » a été déplacé dans {dest}."


def make_dir(raw: str) -> str:
    p = resolve(raw)
    check_write(p)
    if p.exists():
        return f"Le dossier {p} existe déjà." if p.is_dir() else f"Un fichier porte déjà ce nom : {p}"
    _valid_name(p.name)
    p.mkdir(parents=True)
    return f"Dossier créé : {p}"


def to_trash(raw: str, confirm: Confirm | None) -> str:
    p = _existing(raw)
    detail = str(p)
    if p.is_dir():
        n = 0
        for _r, _d, files in os.walk(p):             # compte indicatif, arrêté à 10 000
            n += len(files)
            if n >= 10000:
                break
        detail += f"\n(dossier : {n if n < 10000 else 'plus de 10 000'} fichier(s) à l'intérieur)"
    if not _ask(confirm, f"Mettre « {p.name} » à la Corbeille ?", detail):
        return refused(p)
    _recycle(p)
    if p.exists():
        raise FileError(f"« {p.name} » n'a pas pu être mis à la Corbeille (fichier ouvert ?).")
    return f"« {p.name} » est dans la Corbeille (récupérable depuis la Corbeille de Windows)."


def _recycle(p: Path) -> None:
    """Corbeille de Windows (SHFileOperation + FOF_ALLOWUNDO) : jamais de suppression définitive."""
    if sys.platform != "win32":
        raise FileError("Corbeille disponible sous Windows seulement.")
    from ctypes import wintypes

    class SHQUERYRBINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]

    info = SHQUERYRBINFO(cbSize=ctypes.sizeof(SHQUERYRBINFO))
    if ctypes.windll.shell32.SHQueryRecycleBinW(p.anchor, ctypes.byref(info)) != 0:
        raise FileError(f"Pas de Corbeille sur {p.anchor} : je ne supprime jamais définitivement.")

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _pack_ = 1 if ctypes.sizeof(ctypes.c_void_p) == 4 else 8
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE = 3
    # FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI | FOF_WANTNUKEWARNING (avertit Windows si
    # l'élément ne pouvait PAS aller dans la Corbeille, au lieu de le détruire en silence)
    flags = 0x0004 | 0x0010 | 0x0040 | 0x0400 | 0x4000
    op = SHFILEOPSTRUCTW(hwnd=None, wFunc=FO_DELETE, pFrom=str(p) + "\0", pTo=None, fFlags=flags)
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if rc != 0 or op.fAnyOperationsAborted:
        raise FileError(f"Mise à la Corbeille impossible (code {rc}) : « {p.name} » est peut-être ouvert.")


# ----- point d'entrée -------------------------------------------------------------------------------------
def call(name: str, args: dict, confirm: Confirm | None = None) -> str:
    try:
        if name == "device_file_search":
            return search(str(args.get("nom") or ""), str(args.get("dossier") or ""))
        if name == "device_file_list":
            return list_dir(str(args.get("dossier") or ""))
        if name == "device_file_open":
            return open_path(str(args.get("chemin") or ""))
        if name == "device_file_action":
            action, path = str(args.get("action") or ""), str(args.get("chemin") or "")
            if action == "renommer":
                return rename(path, str(args.get("nouveau_nom") or ""), confirm)
            if action == "deplacer":
                return move(path, str(args.get("destination") or ""), confirm)
            if action == "creer_dossier":
                return make_dir(path)
            if action in ("corbeille", "supprimer"):
                return to_trash(path, confirm)
            return f"Action inconnue : {action} (renommer, deplacer, creer_dossier, corbeille)."
    except FileError as e:
        return str(e)
    except OSError as e:
        log.warning("Outil %s : %s", name, e)
        return f"Erreur du système de fichiers : {e.strerror or e}"
    return f"Outil inconnu : {name}"
