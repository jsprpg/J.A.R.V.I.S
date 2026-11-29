"""Pilotage de Blender depuis le logiciel Jarvis.

Blender est lancé (fenêtre visible) avec le pont jarvis_client/blender/bridge.py, qui écoute sur 127.0.0.1 avec une
clé aléatoire. Jarvis (le modèle, sur le serveur) appelle les outils blender_* ; le logiciel PC les exécute ici et
renvoie le résultat. Les rendus et exports s'ouvrent dans les onglets.
"""
from __future__ import annotations

import glob
import json
import logging
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

from .settings import resource_path

log = logging.getLogger("jarvis.blender")

PROJECTS_DIR = Path.home() / "Documents" / "Jarvis 3D"

_VEC = {"type": "array", "items": {"type": "number"}}
_OBJ_PROPS = {
    "name": {"type": "string", "description": "Nom clair en français"},
    "location": {**_VEC, "description": "Centre [x, y, z] en m. Omis : posé au sol"},
    "on": {"type": "string", "description": "Nom de l'objet sur lequel le poser (empiler)"},
    "stick_to": {"type": "object", "description": "Coller à la surface d'un objet : {object, side: front|back|"
                                                  "left|right|top, offset: [horizontal, vertical] en m}"},
    "offset": {**_VEC, "description": "Petit décalage [x, y, z] en m après placement"},
    "rotation": {**_VEC, "description": "Degrés [x, y, z]"},
    "dimensions": {**_VEC, "description": "Taille [x, y, z] en m"},
    "radius": {"type": "number", "description": "m (sphère, cylindre, cône)"},
    "height": {"type": "number", "description": "m (cylindre, cône)"},
    "color": {"type": "string", "description": "#rrggbb ou nom (rouge, bois, verre…)"},
    "metallic": {"type": "number"},
    "roughness": {"type": "number", "description": "0 brillant, 1 mat"},
    "emission": {"type": "number", "description": "Lumière émise (0 à 10)"},
    "opacity": {"type": "number", "description": "1 opaque, 0.2 verre"},
    "smooth": {"type": "boolean"},
    "bevel": {"type": "number", "description": "Arrondi des arêtes en m"},
    "subdivision": {"type": "integer", "description": "0 à 4"},
    "array": {"type": "object", "description": "Répétition {count, offset [x,y,z]}"},
    "mirror": {"type": "string", "description": "Axes : x, y, xy…"},
    "cut_with": {"type": "string", "description": "Objet qui creuse celui-ci (trou)"},
    "parent": {"type": "string"},
    "look_at": {**_VEC, "description": "Point visé (caméra, lumière)"},
}

TOOLS = [
    {"type": "function", "function": {
        "name": "blender_scene",
        "description": "Ouvre Blender si besoin et décrit la scène 3D : objets, positions, tailles (m), couleurs, "
                       "lumières, caméra, fichier. À appeler avant de modifier une scène.",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "blender_add",
        "description": "Crée un ou plusieurs objets 3D dans Blender. Un objet complexe = plusieurs pièces simples "
                       "(ex. table = plateau cube + 4 pieds cylindres). Tailles en mètres, sol à z = 0.",
        "parameters": {"type": "object", "properties": {"objects": {"type": "array", "items": {
            "type": "object", "properties": {
                "type": {"type": "string", "enum": ["cube", "sphere", "cylinder", "cone", "pyramid", "plane",
                                                    "torus", "monkey", "text", "light", "camera", "empty"]},
                **_OBJ_PROPS,
                "text": {"type": "string", "description": "Texte affiché (type text)"},
                "size": {"type": "number", "description": "Taille du texte en mètres (type text)"},
                "depth": {"type": "number", "description": "Épaisseur du texte en mètres"},
                "top_radius": {"type": "number", "description": "Rayon du haut d'un cône (0 = pointe)"},
                "light_type": {"type": "string", "enum": ["point", "sun", "spot", "area"]},
                "power": {"type": "number", "description": "Puissance de la lumière en W (soleil : 1 à 10)"},
            }, "required": ["type"]}}}, "required": ["objects"]}}},
    {"type": "function", "function": {
        "name": "blender_edit",
        "description": "Modifie ou supprime des objets existants (nom exact, ou motif avec * comme « Pied* »).",
        "parameters": {"type": "object", "properties": {"objects": {"type": "array", "items": {
            "type": "object", "properties": {
                **_OBJ_PROPS,
                "name": {"type": "string", "description": "Nom de l'objet (ou motif « Pied* »)"},
                "rename": {"type": "string"},
                "delete": {"type": "boolean"},
                "hide": {"type": "boolean"},
                "move_by": {**_VEC, "description": "Déplacement relatif [dx, dy, dz] en mètres"},
                "rotate_by": {**_VEC, "description": "Rotation relative en degrés"},
                "scale_by": {**_VEC, "description": "Facteur d'échelle [fx, fy, fz]"},
                "power": {"type": "number", "description": "Puissance d'une lumière en W"},
            }, "required": ["name"]}}}, "required": ["objects"]}}},
    {"type": "function", "function": {
        "name": "blender_render",
        "description": "Fait un rendu (image) de la scène et l'affiche dans un onglet. Cadrage automatique sur "
                       "tous les objets.",
        "parameters": {"type": "object", "properties": {
            "view": {"type": "string", "enum": ["iso", "face", "côté", "dessus", "arrière", "camera"],
                     "description": "Angle de vue (camera = caméra de la scène)"},
            "engine": {"type": "string", "enum": ["eevee", "cycles", "workbench"],
                       "description": "eevee = rapide (défaut), cycles = photoréaliste mais lent"},
            "resolution": {**_VEC, "description": "[largeur, hauteur] en pixels (défaut 1280×720)"},
            "transparent": {"type": "boolean", "description": "Fond transparent"},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "blender_export",
        "description": "Exporte la scène (ou certains objets) en fichier 3D et l'affiche dans un onglet : glb (web, "
                       "défaut), stl (impression 3D), obj, fbx (jeux, Unreal/Unity), ply, blend.",
        "parameters": {"type": "object", "properties": {
            "format": {"type": "string", "enum": ["glb", "gltf", "stl", "obj", "fbx", "ply", "blend"]},
            "name": {"type": "string", "description": "Nom du fichier (sans extension)"},
            "objects": {"type": "array", "items": {"type": "string"},
                        "description": "Noms des objets à exporter (défaut : toute la scène)"},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "blender_import",
        "description": "Importe un modèle 3D (glb, gltf, obj, stl, ply, fbx) dans la scène à partir de son chemin "
                       "sur le PC.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "blender_file",
        "description": "Projets Blender (dossier Documents\\Jarvis 3D) : new = nouvelle scène vide, open = ouvrir, "
                       "save = enregistrer, list = lister.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": ["new", "open", "save", "list"]},
            "name": {"type": "string", "description": "Nom du projet"},
        }, "required": ["action"]}}},
]
PYTHON_TOOL = {"type": "function", "function": {
    "name": "blender_python",
    "description": "Exécute du code Python bpy dans Blender pour ce que les autres outils ne savent pas faire "
                   "(modificateurs avancés, géométrie procédurale). Imports permis : bpy, bmesh, mathutils, math, "
                   "random. Affecte la variable result ou utilise print pour renvoyer une valeur.",
    "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}}}
OPS = {"blender_scene": "scene", "blender_add": "add", "blender_edit": "edit", "blender_render": "render",
       "blender_export": "export", "blender_import": "import", "blender_file": "file", "blender_python": "python"}
LABELS = {"blender_scene": "Blender : lecture de la scène", "blender_add": "Blender : création",
          "blender_edit": "Blender : modification", "blender_render": "Blender : rendu",
          "blender_export": "Blender : export", "blender_import": "Blender : import",
          "blender_file": "Blender : projet", "blender_python": "Blender : script"}
TIMEOUTS = {"render": 900, "export": 300, "import": 300, "file": 120}


def _version_key(path: str) -> tuple:
    nums = re.findall(r"(\d+)\.(\d+)(?:\.(\d+))?", path)
    return tuple(int(x or 0) for x in nums[-1]) if nums else (0,)


def find_blender(configured: str = "") -> str | None:
    """Chemin de blender.exe : réglage, sinon emplacements habituels (portable, installé, Steam, PATH)."""
    if configured and Path(configured).is_file():
        return configured
    local = os.environ.get("LOCALAPPDATA", "")
    patterns = [
        os.path.join(local, "Programs", "Blender", "*", "blender.exe"),
        os.path.join(local, "Programs", "Blender*", "blender.exe"),
        r"C:\Program Files\Blender Foundation\*\blender.exe",
        r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        os.path.join(local, "Microsoft", "WindowsApps", "blender.exe"),
    ]
    found = [p for pat in patterns for p in glob.glob(pat)]
    if found:
        return max(found, key=_version_key)
    return shutil.which("blender")


class BlenderLink:
    def __init__(self, settings: dict):
        self.settings = settings
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.token = ""
        self.lock = threading.Lock()

    @property
    def exe(self) -> str | None:
        return find_blender(self.settings.get("blender_path") or "")

    def available(self) -> bool:
        return bool(self.settings.get("blender_enabled", True)) and bool(self.exe)

    def schemas(self) -> list[dict]:
        if not self.available():
            return []
        return TOOLS + ([PYTHON_TOOL] if self.settings.get("blender_python") else [])

    # ----- processus Blender ---------------------------------------------------------------------------
    def _alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _start(self) -> str:
        exe = self.exe
        if not exe:
            raise RuntimeError("Blender est introuvable : installez-le (blender.org) ou indiquez son chemin dans "
                               "les réglages du logiciel Jarvis.")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.token = secrets.token_urlsafe(24)
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "JARVIS_BLENDER_PORT": str(self.port), "JARVIS_BLENDER_TOKEN": self.token,
               "JARVIS_3D_DIR": str(PROJECTS_DIR),
               "JARVIS_BLENDER_PYTHON": "1" if self.settings.get("blender_python") else "0"}
        bridge = resource_path("jarvis_client", "blender", "bridge.py")
        self.proc = subprocess.Popen([exe, "--python", str(bridge)], env=env, cwd=str(PROJECTS_DIR),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.time() + 90
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("Blender s'est fermé au démarrage.")
            try:
                return self._send("ping", {}, 5)["result"]
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("Blender ne répond pas (démarrage trop long).")

    def _send(self, op: str, args: dict, timeout: float) -> dict:
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as s:
            s.settimeout(timeout)
            s.sendall(json.dumps({"token": self.token, "op": op, "args": args}).encode("utf-8") + b"\n")
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        if not buf:
            raise OSError("réponse vide")
        return json.loads(buf)

    def call(self, tool: str, args: dict) -> tuple[str, list[str]]:
        """Exécute un outil blender_* ; renvoie (texte pour Jarvis, fichiers à afficher)."""
        op = OPS.get(tool)
        if not op or (op == "python" and not self.settings.get("blender_python")):
            return f"Outil inconnu : {tool}", []
        with self.lock:
            prefix = ""
            try:
                if not self._alive():
                    prefix = self._start() + " (Blender vient d'être ouvert : nouvelle scène).\n"
                resp = self._send(op, args, TIMEOUTS.get(op, 120))
            except (OSError, RuntimeError, ValueError) as e:
                log.warning("Blender : %s", e)
                return f"Erreur Blender : {e}", []
        if not resp.get("ok"):
            return prefix + f"Erreur Blender : {resp.get('error')}", []
        return prefix + str(resp.get("result", "")), [f for f in resp.get("files") or [] if Path(f).is_file()]

    def close(self) -> None:
        """Blender reste ouvert à la fermeture de Jarvis : l'utilisateur garde son travail."""
        self.proc = None
