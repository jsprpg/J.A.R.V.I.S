"""Outils Blender de l'unité 3D du serveur : mêmes définitions que les outils blender_* du logiciel PC, adaptées
(import d'un fichier reçu par Jarvis, projets rangés sur le serveur). Généré depuis client/jarvis_client/blender3d.py."""
from __future__ import annotations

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
        "description": "Rendu de qualité (image finale) de la scène, montré à l'utilisateur. Inutile pour suivre le "
                       "travail : un aperçu est mis à jour automatiquement après chaque modification.",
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
        "description": "Exporte la scène (ou certains objets) en fichier 3D téléchargeable : glb (web, "
                       "défaut), stl (impression 3D), obj, fbx (jeux, Unreal/Unity), ply, blend.",
        "parameters": {"type": "object", "properties": {
            "format": {"type": "string", "enum": ["glb", "gltf", "stl", "obj", "fbx", "ply", "blend"]},
            "name": {"type": "string", "description": "Nom du fichier (sans extension)"},
            "objects": {"type": "array", "items": {"type": "string"},
                        "description": "Noms des objets à exporter (défaut : toute la scène)"},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "blender_import",
        "description": "Importe dans la scène un modèle 3D (glb, gltf, obj, stl, ply, fbx) que l'utilisateur a "
                       "envoyé à Jarvis (identifiant de fichier, voir files_list).",
        "parameters": {"type": "object", "properties": {"file_id": {"type": "string"}}, "required": ["file_id"]}}},
    {"type": "function", "function": {
        "name": "blender_file",
        "description": "Projets 3D du serveur : new = nouvelle scène vide, open = ouvrir, "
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
