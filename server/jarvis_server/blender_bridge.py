"""Pont Jarvis ↔ Blender : exécuté DANS Blender (blender.exe --python bridge.py).

Écoute sur 127.0.0.1 (port et clé fournis via les variables d'environnement) et exécute les commandes dans le fil
principal de Blender : par le minuteur bpy.app.timers quand Blender a une fenêtre (logiciel PC), ou par une boucle
bloquante en mode sans écran (blender -b, unité 3D du serveur). Une commande = une ligne JSON
{"token", "op", "args"} ; réponse = une ligne JSON {"ok", "result" | "error"}.

Fichier partagé : client/jarvis_client/blender/bridge.py et server/jarvis_server/blender_bridge.py sont identiques.
"""
import ast
import contextlib
import fnmatch
import hmac
import io
import json
import math
import os
import queue
import socket
import threading
import time
import traceback

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PORT = int(os.environ.get("JARVIS_BLENDER_PORT", "0"))
TOKEN = os.environ.get("JARVIS_BLENDER_TOKEN", "")
PROJECTS = os.environ.get("JARVIS_3D_DIR") or os.path.join(os.path.expanduser("~"), "Documents", "Jarvis 3D")
ALLOW_PYTHON = os.environ.get("JARVIS_BLENDER_PYTHON") == "1"
INBOX = queue.Queue()

COLORS = {
    "rouge": "#d62828", "red": "#d62828", "vert": "#2a9d4b", "green": "#2a9d4b", "bleu": "#2563eb",
    "blue": "#2563eb", "jaune": "#f4c430", "yellow": "#f4c430", "orange": "#f77f00", "violet": "#7b2cbf",
    "purple": "#7b2cbf", "rose": "#f472b6", "pink": "#f472b6", "blanc": "#f2f2f2", "white": "#f2f2f2",
    "noir": "#151515", "black": "#151515", "gris": "#8a8f98", "gray": "#8a8f98", "grey": "#8a8f98",
    "marron": "#6b4226", "brun": "#6b4226", "brown": "#6b4226", "beige": "#d9c7a7", "or": "#d4a017",
    "doré": "#d4a017", "gold": "#d4a017", "argent": "#c0c4cc", "silver": "#c0c4cc", "cyan": "#22d3ee",
    "turquoise": "#1abc9c", "bois": "#a0703c", "wood": "#a0703c", "brique": "#a8442e", "brick": "#a8442e",
    "pierre": "#9a9389", "stone": "#9a9389", "verre": "#cfe8ff", "glass": "#cfe8ff", "herbe": "#4c9a2a",
    "grass": "#4c9a2a", "sable": "#e2c98f", "sand": "#e2c98f", "bleu ciel": "#87ceeb", "bleu marine": "#1e3a5f",
    "vert foncé": "#1f5f3a", "gris foncé": "#3d4148", "gris clair": "#c9ccd1", "crème": "#f3ead3",
    "bleu foncé": "#1e3a8a", "bleu clair": "#93c5fd", "rouge foncé": "#8b1a1a", "bordeaux": "#6d1a2a",
    "vert clair": "#86c96a", "vert pomme": "#7cc242", "jaune pâle": "#f7e7a1", "rose pâle": "#f9c6d3",
    "marron foncé": "#4a2c17", "marron clair": "#a0785a", "neige": "#f5f8fb", "glace": "#d6eef8",
    "kaki": "#8a8a4a", "olive": "#6b8e23", "corail": "#ff7f50", "saumon": "#fa8072", "lavande": "#b9a6e3",
    "anthracite": "#2b2d31", "ivoire": "#fffbe8", "peau": "#e8b98a", "terre": "#7a5230", "eau": "#2f7fb5",
    "chrome": "#d7dbe0", "bronze": "#b0803e", "cuivre": "#b87333", "acier": "#9aa3ad",
}
TYPE_FR = {"MESH": "maillage", "CURVE": "courbe", "FONT": "texte", "LIGHT": "lumière", "CAMERA": "caméra",
           "EMPTY": "vide", "SURFACE": "surface", "META": "metaball", "GPENCIL": "crayon", "GREASEPENCIL": "crayon"}
MODEL_EXT = (".glb", ".gltf", ".obj", ".fbx", ".stl", ".ply")


class Oops(Exception):
    """Erreur expliquée à Jarvis (sans pile d'appels)."""


# ----- outils généraux ----------------------------------------------------------------------------
def _v3(value, default=(0.0, 0.0, 0.0)):
    if value is None:
        return Vector(default)
    if isinstance(value, (int, float)):
        return Vector((float(value),) * 3)
    vals = [float(x) for x in list(value)[:3]]
    while len(vals) < 3:
        vals.append(default[len(vals)])
    return Vector(vals)


def _rad(value):
    return Euler([math.radians(a) for a in _v3(value)], "XYZ")


def _hex_rgba(value, alpha=1.0):
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        c = [float(x) for x in value][:3]
        if max(c) > 1:
            c = [x / 255 for x in c]
        return (*_lin(c), alpha)
    s = str(value).strip().lower().replace("_", " ")
    s = COLORS.get(s, s)
    if s.startswith("#"):
        s = s[1:]
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise Oops(f"Couleur inconnue : {value} (utilise #rrggbb ou un nom : rouge, bois, gris…)")
    c = [int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return (*_lin(c), alpha)


def _lin(c):
    """sRGB → linéaire (Blender travaille en linéaire)."""
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def _hex(rgba):
    out = []
    for x in rgba[:3]:
        x = max(0.0, min(1.0, x))
        x = x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
        out.append(round(x * 255))
    return "#%02x%02x%02x" % tuple(out)


def _override():
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                return {"window": win, "screen": win.screen, "area": area, "region": region}
    if wm.windows:
        return {"window": wm.windows[0], "screen": wm.windows[0].screen}
    return {}


def _op(fn, **kw):
    with bpy.context.temp_override(**_override()):
        return fn(**kw)


def _frame_view():
    """Recadre la vue 3D sur toute la scène, pour que l'utilisateur voie le résultat."""
    try:
        ov = _override()
        if ov.get("area"):
            with bpy.context.temp_override(**ov):
                bpy.ops.view3d.view_all(center=False)
    except Exception:
        pass


def _find(pattern, required=True):
    names = [o.name for o in bpy.data.objects]
    if pattern in names:
        return [bpy.data.objects[pattern]]
    low = str(pattern).lower()
    hits = [bpy.data.objects[n] for n in names if fnmatch.fnmatch(n.lower(), low)]
    if not hits:
        hits = [bpy.data.objects[n] for n in names if n.lower() == low]
    if not hits and required:
        raise Oops(f"Objet introuvable : « {pattern} ». Objets de la scène : " + ", ".join(names[:40]))
    return hits


def _collection():
    return bpy.context.scene.collection


def _unique(name):
    if name not in bpy.data.objects:
        return name
    i = 2
    while f"{name} {i}" in bpy.data.objects:
        i += 1
    return f"{name} {i}"


# ----- création ------------------------------------------------------------------------------------
def _torus(bm, major=0.375, minor=0.125, seg=48, ring=16):
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            r = major + minor * math.cos(b)
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), minor * math.sin(b))))
        verts.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % ring],
                          verts[i][(j + 1) % ring]))


def _mesh(kind, spec):
    bm = bmesh.new()
    seg = int(spec.get("segments") or 48)
    if kind in ("cube", "box", "cuboid", "pave", "pavé"):
        bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    elif kind in ("sphere", "sphère", "ball", "boule"):
        bmesh.ops.create_uvsphere(bm, u_segments=max(8, seg), v_segments=max(6, seg // 2), radius=0.5,
                                  calc_uvs=True)
    elif kind in ("cylinder", "cylindre", "tube"):
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=max(3, seg), radius1=0.5, radius2=0.5,
                              depth=1.0, calc_uvs=True)
    elif kind in ("cone", "cône", "pyramid", "pyramide"):
        top = float(spec.get("top_radius") or 0.0)
        base = float(spec.get("radius") or 0.5)
        segs = 4 if kind.startswith("pyram") else max(3, seg)
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=0.5,
                              radius2=0.5 * top / base if base else 0.0, depth=1.0, calc_uvs=True)
        if segs == 4:
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 4, 3, "Z"))
    elif kind in ("plane", "plan", "sol", "ground", "floor"):
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
    elif kind in ("torus", "tore", "donut", "anneau"):
        _torus(bm, seg=max(12, seg), ring=max(8, seg // 3))
    elif kind in ("monkey", "suzanne", "singe"):
        bmesh.ops.create_monkey(bm, calc_uvs=True)
    else:
        bm.free()
        raise Oops(f"Type d'objet inconnu : {kind}. Types : cube, sphere, cylinder, cone, pyramid, plane, torus, "
                   "monkey, text, light, camera, empty.")
    me = bpy.data.meshes.new(spec.get("name") or kind)
    bm.to_mesh(me)
    bm.free()
    return me


def _base_dims(kind):
    if kind in ("plane", "plan", "sol", "ground", "floor"):
        return Vector((1, 1, 0))
    if kind in ("torus", "tore", "donut", "anneau"):
        return Vector((1, 1, 0.25))
    return None


def _target_dims(kind, spec):
    if spec.get("dimensions") is not None:
        return _v3(spec["dimensions"], (1, 1, 1))
    r, h = spec.get("radius"), spec.get("height", spec.get("depth"))
    if r is not None or h is not None:
        d = 2 * float(r if r is not None else 0.5)
        hh = float(h if h is not None else (d if kind in ("sphere", "sphère", "ball", "boule") else 1.0))
        if kind in ("plane", "plan", "sol", "ground", "floor"):
            return Vector((d, d, 0))
        return Vector((d, d, hh))
    return None


def _apply_size(obj, kind, spec):
    size = spec.get("size")
    dims = _target_dims(kind, spec)
    if dims is not None and obj.type == "MESH":
        base = _base_dims(kind) or Vector((1, 1, 1))
        obj.scale = Vector([(d / b) if b else 1.0 for d, b in zip(dims, base)])
        if kind in ("plane", "plan", "sol", "ground", "floor"):
            obj.scale.z = 1.0
    elif size is not None:
        obj.scale = _v3(size, (1, 1, 1)) if not isinstance(size, (int, float)) else Vector((float(size),) * 3)
    if spec.get("scale") is not None:
        obj.scale = _v3(spec["scale"], (1, 1, 1))


def _material(obj, spec):
    keys = ("color", "couleur", "metallic", "roughness", "emission", "opacity", "material")
    if not any(k in spec for k in keys) or obj.type not in ("MESH", "CURVE", "FONT", "SURFACE", "META"):
        return
    name = spec.get("material")
    mat = bpy.data.materials.get(name) if name else None
    if mat is None:
        mat = obj.active_material if (obj.active_material and obj.active_material.name.startswith("Jarvis")) \
            else bpy.data.materials.new(name or f"Jarvis {obj.name}")
    if getattr(mat, "node_tree", None) is None:
        with contextlib.suppress(Exception):
            mat.use_nodes = True
    bsdf = None
    if mat.node_tree:
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    color = spec.get("color", spec.get("couleur"))
    opacity = float(spec["opacity"]) if spec.get("opacity") is not None else None
    rgba = _hex_rgba(color, opacity if opacity is not None else 1.0) if color is not None else None
    if rgba:
        mat.diffuse_color = rgba
    if bsdf:
        def put(names, value):
            for n in names:
                if n in bsdf.inputs:
                    bsdf.inputs[n].default_value = value
                    return
        if rgba:
            put(("Base Color",), rgba)
        if spec.get("metallic") is not None:
            put(("Metallic",), float(spec["metallic"]))
        if spec.get("roughness") is not None:
            put(("Roughness",), float(spec["roughness"]))
        if spec.get("emission") is not None:
            put(("Emission Color", "Emission"), rgba or (1, 1, 1, 1))
            put(("Emission Strength",), float(spec["emission"]))
        if opacity is not None:
            put(("Alpha",), opacity)
    if opacity is not None and opacity < 1:
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            with contextlib.suppress(Exception):
                setattr(mat, attr, val)
    if not obj.data.materials:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat


def _shape(obj, spec):
    """Lissage, biseau, subdivision, réseau, miroir, découpe (modificateurs non destructifs)."""
    if obj.type != "MESH":
        return
    if spec.get("smooth") is not None:
        if spec["smooth"]:
            with contextlib.suppress(Exception):
                obj.data.shade_smooth()
        else:
            with contextlib.suppress(Exception):
                obj.data.shade_flat()
    if spec.get("bevel"):
        m = obj.modifiers.get("Biseau") or obj.modifiers.new("Biseau", "BEVEL")
        m.width = float(spec["bevel"])
        m.segments = 3
        with contextlib.suppress(Exception):
            m.limit_method = "ANGLE"
    if spec.get("subdivision") is not None:
        lvl = max(0, min(4, int(spec["subdivision"])))
        m = obj.modifiers.get("Subdivision")
        if lvl == 0 and m:
            obj.modifiers.remove(m)
        elif lvl:
            m = m or obj.modifiers.new("Subdivision", "SUBSURF")
            m.levels = lvl
            m.render_levels = lvl
    arr = spec.get("array")
    if isinstance(arr, dict) and arr.get("count"):
        m = obj.modifiers.get("Réseau") or obj.modifiers.new("Réseau", "ARRAY")
        m.count = max(1, min(200, int(arr["count"])))
        m.use_relative_offset = False
        m.use_constant_offset = True
        m.constant_offset_displace = _v3(arr.get("offset"), (1, 0, 0))
    if spec.get("mirror"):
        m = obj.modifiers.get("Miroir") or obj.modifiers.new("Miroir", "MIRROR")
        axes = str(spec["mirror"]).lower()
        m.use_axis = ("x" in axes, "y" in axes, "z" in axes)
    if spec.get("cut_with"):
        for cutter in _find(spec["cut_with"]):
            m = obj.modifiers.new(f"Découpe {cutter.name}", "BOOLEAN")
            m.operation = "DIFFERENCE"
            m.object = cutter
            cutter.display_type = "WIRE"
            cutter.hide_render = True


def _look_at(obj, target):
    direction = _v3(target) - obj.location
    if direction.length > 1e-6:
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


SIDES = {"front": (0, -1, 0), "avant": (0, -1, 0), "face": (0, -1, 0), "back": (0, 1, 0), "arrière": (0, 1, 0),
         "arriere": (0, 1, 0), "left": (-1, 0, 0), "gauche": (-1, 0, 0), "right": (1, 0, 0), "droite": (1, 0, 0),
         "top": (0, 0, 1), "dessus": (0, 0, 1), "haut": (0, 0, 1), "bottom": (0, 0, -1), "dessous": (0, 0, -1),
         "bas": (0, 0, -1)}
POINTY = ("cone", "cône", "cylinder", "cylindre", "tube", "pyramid", "pyramide")


def _box(obj):
    """Boîte englobante en coordonnées du monde (avec modificateurs)."""
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def _stick(obj, kind, spec):
    """Colle l'objet à la surface d'un autre, d'un côté donné (nez, yeux, boutons, poignée, fenêtre…)."""
    st = spec["stick_to"] if isinstance(spec["stick_to"], dict) else {"object": spec["stick_to"]}
    target = _find(st.get("object") or st.get("name"))[0]
    n = Vector(SIDES.get(str(st.get("side") or "front").lower(), SIDES["front"]))
    if spec.get("rotation") is None and kind in POINTY:          # un nez, un bras… pointe vers l'extérieur
        obj.rotation_euler = Vector((0, 0, 1)).rotation_difference(n).to_euler()
    bpy.context.view_layer.update()
    tlo, thi = _box(target)
    center, ext = (tlo + thi) / 2, thi - tlo
    # deux axes perpendiculaires au côté : décalage [horizontal, vertical] (ou [x, y] pour dessus/dessous)
    u, v = (Vector((1, 0, 0)), Vector((0, 1, 0))) if abs(n.z) > 0.5 else \
        ((Vector((1, 0, 0)) if abs(n.y) > 0.5 else Vector((0, 1, 0))), Vector((0, 0, 1)))
    off = list(st.get("offset") or [0, 0]) + [0, 0]
    p = center + u * float(off[0]) + v * float(off[1])
    origin = p + n * (ext.length + 1)
    inv = target.matrix_world.inverted()
    hit = None
    with contextlib.suppress(Exception):
        dg = bpy.context.evaluated_depsgraph_get()
        ok, loc, _nrm, _i = target.ray_cast(inv @ origin, (inv.to_3x3() @ -n).normalized(), depsgraph=dg)
        if ok:
            hit = target.matrix_world @ loc
    if hit is None:                                               # repli : face de la boîte englobante
        hit = p + n * (abs(n.dot(ext)) / 2)
    lo, hi = _box(obj)
    half = abs(n.dot(hi - lo)) / 2
    embed = float(st.get("embed", 0.1 if kind in POINTY else 0.3))
    obj.location = hit + n * half * (1 - 2 * max(0.0, min(1.0, embed)))


def _place(obj, spec, kind="", new=False):
    if spec.get("location") is not None:
        loc = list(spec["location"])
        obj.location = _v3(loc)
    if spec.get("rotation") is not None:
        obj.rotation_euler = _rad(spec["rotation"])
    if spec.get("look_at") is not None:
        bpy.context.view_layer.update()
        _look_at(obj, spec["look_at"])
    if spec.get("on"):                                            # posé sur un autre objet (empiler)
        bpy.context.view_layer.update()
        target = _find(spec["on"])[0]
        tlo, thi = _box(target)
        lo, _hi = _box(obj)
        if spec.get("location") is None:
            obj.location.x, obj.location.y = (tlo.x + thi.x) / 2, (tlo.y + thi.y) / 2
        obj.location.z += thi.z - lo.z - float(spec.get("sink") or 0)
    elif spec.get("stick_to"):
        _stick(obj, kind, spec)
    elif new and obj.type in ("MESH", "CURVE", "FONT") and \
            (spec.get("location") is None or len(list(spec["location"])) < 3):
        bpy.context.view_layer.update()                           # sans hauteur précisée : posé au sol
        lo, _hi = _box(obj)
        obj.location.z -= lo.z
    if spec.get("offset") is not None and not spec.get("stick_to"):
        obj.location += _v3(spec["offset"])
    if spec.get("parent"):
        parent = _find(spec["parent"])[0]
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()


def op_add(args):
    items = args.get("objects") or ([args] if args.get("type") else [])
    if not items:
        raise Oops("Donne la liste « objects » des objets à créer.")
    made = []
    try:
        _add_all(items[:60], made)
    except Exception:
        # tout ou rien : une erreur au milieu de la liste n'en laisse pas la moitié dans la scène
        for obj in made:
            with contextlib.suppress(Exception):
                bpy.data.objects.remove(obj, do_unlink=True)
        raise
    bpy.context.view_layer.update()
    _frame_view()
    return "Créé : " + "; ".join(_short(o) for o in made)


def _add_all(items, made):
    for spec in items:
        kind = str(spec.get("type") or "cube").lower().strip()
        name = _unique(str(spec.get("name") or kind.capitalize())[:60])
        if kind in ("text", "texte"):
            cu = bpy.data.curves.new(name, "FONT")
            cu.body = str(spec.get("text") or name)[:500]
            cu.size = float(spec.get("size") or 0.5)
            cu.extrude = float(spec.get("depth") or 0.05)
            cu.align_x, cu.align_y = "CENTER", "CENTER"
            obj = bpy.data.objects.new(name, cu)
            spec = {k: v for k, v in spec.items() if k != "size"}
        elif kind in ("light", "lumière", "lumiere", "lampe"):
            lt = str(spec.get("light_type") or "POINT").upper()
            lt = {"SOLEIL": "SUN", "SPOT": "SPOT", "ZONE": "AREA", "POINT": "POINT", "SUN": "SUN",
                  "AREA": "AREA"}.get(lt, "POINT")
            data = bpy.data.lights.new(name, lt)
            data.energy = float(spec.get("power") or (3 if lt == "SUN" else 800))
            if spec.get("color"):
                data.color = _hex_rgba(spec["color"])[:3]
            if lt == "AREA":
                data.size = float(spec.get("size") or 2)
            obj = bpy.data.objects.new(name, data)
        elif kind in ("camera", "caméra", "camera_"):
            data = bpy.data.cameras.new(name)
            if spec.get("lens"):
                data.lens = float(spec["lens"])
            data.clip_end = 1000
            obj = bpy.data.objects.new(name, data)
            if spec.get("active", True):
                bpy.context.scene.camera = obj
        elif kind in ("empty", "vide", "groupe", "group"):
            obj = bpy.data.objects.new(name, None)
            obj.empty_display_type = "PLAIN_AXES"
        else:
            obj = bpy.data.objects.new(name, _mesh(kind, {**spec, "name": name}))
        _collection().objects.link(obj)
        made.append(obj)
        _apply_size(obj, kind, spec)
        obj["jarvis_type"] = kind
        _place(obj, spec, kind, new=True)
        _material(obj, spec)
        _shape(obj, spec)


def op_edit(args):
    items = args.get("objects") or ([args] if args.get("name") else [])
    if not items:
        raise Oops("Donne la liste « objects » avec le nom (name) de chaque objet à modifier.")
    done = []
    for spec in items[:80]:
        targets = _find(spec.get("name"))
        for obj in targets:
            if spec.get("delete"):
                done.append(f"supprimé {obj.name}")
                bpy.data.objects.remove(obj, do_unlink=True)
                continue
            if spec.get("rename"):
                obj.name = str(spec["rename"])[:60]
            kind = obj.data.name.split(".")[0].lower() if obj.type == "MESH" and obj.data else ""
            if spec.get("dimensions") is not None and obj.type == "MESH":
                bpy.context.view_layer.update()
                target = _v3(spec["dimensions"], tuple(obj.dimensions))
                obj.scale = Vector([(t / d * s) if d > 1e-9 else s for t, d, s in
                                    zip(target, obj.dimensions, obj.scale)])
            elif spec.get("size") is not None or spec.get("scale") is not None:
                _apply_size(obj, kind, {k: spec[k] for k in ("size", "scale") if k in spec})
            if spec.get("move_by") is not None:
                obj.location += _v3(spec["move_by"])
            if spec.get("rotate_by") is not None:
                r = _v3(spec["rotate_by"])
                obj.rotation_euler = Euler([a + math.radians(b) for a, b in zip(obj.rotation_euler, r)], "XYZ")
            if spec.get("scale_by") is not None:
                f = _v3(spec["scale_by"], (1, 1, 1))
                obj.scale = Vector([a * b for a, b in zip(obj.scale, f)])
            if spec.get("hide") is not None:
                obj.hide_viewport = obj.hide_render = bool(spec["hide"])
                with contextlib.suppress(Exception):
                    obj.hide_set(bool(spec["hide"]))
            if obj.type == "LIGHT":
                if spec.get("power") is not None:
                    obj.data.energy = float(spec["power"])
                if spec.get("color"):
                    obj.data.color = _hex_rgba(spec["color"])[:3]
            _place(obj, spec, str(obj.get("jarvis_type", "")))
            _material(obj, spec)
            _shape(obj, spec)
            done.append(_short(obj))
    bpy.context.view_layer.update()
    _frame_view()
    return "Modifié : " + "; ".join(done)


# ----- lecture de la scène -------------------------------------------------------------------------------
def _fmt(v, n=2):
    return "(" + ", ".join(f"{round(x, n):g}" for x in v) + ")"


def _color_of(obj):
    mat = obj.active_material if hasattr(obj, "active_material") else None
    if not mat:
        return ""
    if mat.node_tree:
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and "Base Color" in bsdf.inputs:
            return _hex(bsdf.inputs["Base Color"].default_value)
    return _hex(mat.diffuse_color)


def _short(obj):
    d = obj.dimensions
    return f"{obj.name} ({TYPE_FR.get(obj.type, obj.type.lower())} {d.x:.2g}×{d.y:.2g}×{d.z:.2g} m à " \
           f"{_fmt(obj.location)})"


def op_scene(args):
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    path = bpy.data.filepath
    lines = [f"Fichier : {os.path.basename(path) if path else 'non enregistré'}"
             + (f" ({os.path.dirname(path)})" if path else "")
             + f" — {len(sc.objects)} objets — moteur de rendu {sc.render.engine} — caméra active : "
             + (sc.camera.name if sc.camera else "aucune")]
    for obj in list(sc.objects)[:120]:
        t = TYPE_FR.get(obj.type, obj.type.lower())
        bits = [f"- « {obj.name} » {t}", f"position {_fmt(obj.location)}"]
        if obj.type in ("MESH", "CURVE", "FONT", "SURFACE"):
            d = obj.dimensions
            bits.append(f"taille {d.x:.3g} × {d.y:.3g} × {d.z:.3g} m")
            col = _color_of(obj)
            if col:
                bits.append(f"couleur {col}")
            if obj.type == "MESH" and obj.data:
                bits.append(f"{len(obj.data.polygons)} faces")
        if any(abs(a) > 1e-4 for a in obj.rotation_euler):
            bits.append("rotation " + _fmt([math.degrees(a) for a in obj.rotation_euler], 1) + "°")
        if obj.type == "LIGHT":
            bits.append(f"{obj.data.type} {obj.data.energy:g} W")
        if obj.type == "FONT":
            bits.append(f"texte « {obj.data.body[:60]} »")
        if obj.modifiers:
            bits.append("modificateurs : " + ", ".join(m.name for m in obj.modifiers))
        if obj.parent:
            bits.append(f"parent {obj.parent.name}")
        if obj.hide_render:
            bits.append("caché")
        lines.append(", ".join(bits))
    if len(sc.objects) > 120:
        lines.append(f"… {len(sc.objects) - 120} autres objets")
    return "\n".join(lines)


# ----- rendu ----------------------------------------------------------------------------------------------
VIEWS = {"iso": (1.0, -1.25, 0.85), "face": (0, -1, 0.12), "front": (0, -1, 0.12), "avant": (0, -1, 0.12),
         "dessus": (0.001, -0.001, 1), "top": (0.001, -0.001, 1), "côté": (1, 0, 0.12), "cote": (1, 0, 0.12),
         "side": (1, 0, 0.12), "droite": (1, 0, 0.12), "gauche": (-1, 0, 0.12), "left": (-1, 0, 0.12),
         "arrière": (0, 1, 0.12), "back": (0, 1, 0.12), "dessous": (0.001, 0.001, -1)}


def _bounds():
    objs = [o for o in bpy.context.scene.objects
            if o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META") and not o.hide_render]
    # un sol (objet plat et large : plan, disque, dalle) ne doit pas dicter le cadrage s'il y a autre chose
    def flat(o):
        d = o.dimensions
        return o.type != "FONT" and d.z < 0.08 * max(d.x, d.y, 1e-6)
    solid = [o for o in objs if not flat(o)]
    pts = []
    for obj in solid or objs:
        pts += [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    if not pts:
        return Vector((0, 0, 0)), 1.0
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return (lo + hi) / 2, max((hi - lo).length / 2, 0.1)


def _auto_camera(view, res):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("Jarvis Caméra")
    if cam is None or cam.type != "CAMERA":
        data = bpy.data.cameras.new("Jarvis Caméra")
        cam = bpy.data.objects.new("Jarvis Caméra", data)
        _collection().objects.link(cam)
    cam.data.lens = 50
    cam.data.clip_end = 10000
    center, radius = _bounds()
    direction = Vector(VIEWS.get(str(view).lower(), VIEWS["iso"])).normalized()
    fov = cam.data.angle if res[0] >= res[1] else cam.data.angle * res[0] / res[1]
    fov = min(fov, cam.data.angle * min(res) / max(res)) if res[0] != res[1] else fov
    dist = radius / math.sin(fov / 2) * 1.08
    cam.location = center + direction * dist
    bpy.context.view_layer.update()
    _look_at(cam, center)
    cam.data.clip_start = max(0.01, dist / 1000)
    sc.camera = cam
    return cam


def _ensure_light():
    sc = bpy.context.scene
    if any(o.type == "LIGHT" and not o.hide_render for o in sc.objects):
        return False
    data = bpy.data.lights.new("Jarvis Soleil", "SUN")
    data.energy = 3.5
    sun = bpy.data.objects.new("Jarvis Soleil", data)
    sun.rotation_euler = Euler((math.radians(50), math.radians(10), math.radians(35)), "XYZ")
    _collection().objects.link(sun)
    return True


def _soft_world():
    """Fond gris foncé par défaut de Blender → ciel clair qui éclaire doucement la scène (si non personnalisé)."""
    sc = bpy.context.scene
    if sc.world is None:
        sc.world = bpy.data.worlds.new("Jarvis Monde")
    w = sc.world
    if getattr(w, "node_tree", None) is None:
        with contextlib.suppress(Exception):
            w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None) if w.node_tree else None
    if bg is None:
        return
    col = bg.inputs["Color"]
    if col.is_linked:
        return
    if all(abs(c - 0.0508) < 0.01 for c in col.default_value[:3]):     # valeur d'usine
        col.default_value = _hex_rgba("#c4d0de")
        bg.inputs["Strength"].default_value = 0.9


def _engine(name):
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    name = str(name or "eevee").lower()
    if name.startswith("cycles"):
        return "CYCLES"
    if name.startswith("work"):
        return "BLENDER_WORKBENCH"
    return next((e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in items), items[0])


def op_render(args):
    sc = bpy.context.scene
    res = args.get("resolution") or [1280, 720]
    res = (max(64, min(3840, int(res[0]))), max(64, min(2160, int(res[1]))))
    view = str(args.get("view") or "iso")
    if view.lower() == "camera" and sc.camera:
        cam = sc.camera
    else:
        cam = _auto_camera(view, res)
    added_light = _ensure_light()
    _soft_world()
    sc.render.engine = _engine(args.get("engine"))
    samples = int(args.get("samples") or (64 if sc.render.engine == "CYCLES" else 32))
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = max(1, min(1024, samples))
        with contextlib.suppress(Exception):
            sc.cycles.use_denoising = True
    elif "EEVEE" in sc.render.engine:
        with contextlib.suppress(Exception):
            sc.eevee.taa_render_samples = max(1, min(512, samples))
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = bool(args.get("transparent"))
    sc.render.image_settings.file_format = "PNG"
    out_dir = os.path.join(PROJECTS, "Rendus")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0] if bpy.data.filepath else "scene"
    base = os.path.join(out_dir, f"{stem}_{time.strftime('%Y%m%d_%H%M%S')}")
    path, i = base + ".png", 2
    while os.path.exists(path):
        path, i = f"{base}_{i}.png", i + 1
    sc.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    if not os.path.exists(path):
        raise Oops("Le rendu n'a pas produit d'image.")
    return {"text": f"Rendu terminé en {time.time() - t0:.1f} s ({sc.render.engine}, {res[0]}×{res[1]}, vue "
                    f"{view}, caméra {cam.name}{', soleil ajouté' if added_light else ''}) : {path}",
            "files": [path]}


# ----- fichiers : export, import, projets ----------------------------------------------------------------
def _select(names):
    objs = [o for n in names for o in _find(n)] if names else []
    for o in bpy.context.view_layer.objects:
        with contextlib.suppress(Exception):
            o.select_set(o in objs)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    return objs


def _safe_name(name, default):
    keep = "".join(c for c in str(name or default) if c.isalnum() or c in " -_àâäéèêëîïôöùûüçÀÉÈ")
    return keep.strip()[:60] or default


def op_export(args):
    fmt = str(args.get("format") or "glb").lower().lstrip(".")
    names = args.get("objects") or []
    sel = bool(_select(names))
    stem = _safe_name(args.get("name"), os.path.splitext(os.path.basename(bpy.data.filepath))[0] or "modele")
    out_dir = os.path.join(PROJECTS, "Exports")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{stem}.{fmt}")
    if fmt in ("glb", "gltf"):
        _op(bpy.ops.export_scene.gltf, filepath=path, export_format="GLB" if fmt == "glb" else "GLTF_SEPARATE",
            use_selection=sel)
    elif fmt == "stl":
        _op(bpy.ops.wm.stl_export, filepath=path, export_selected_objects=sel)
    elif fmt == "obj":
        _op(bpy.ops.wm.obj_export, filepath=path, export_selected_objects=sel)
    elif fmt == "ply":
        _op(bpy.ops.wm.ply_export, filepath=path, export_selected_objects=sel)
    elif fmt == "fbx":
        _op(bpy.ops.export_scene.fbx, filepath=path, use_selection=sel)
    elif fmt == "blend":
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    else:
        raise Oops("Format d'export inconnu : glb, gltf, stl, obj, fbx, ply ou blend.")
    if not os.path.exists(path):
        raise Oops("L'export n'a pas créé de fichier.")
    size = os.path.getsize(path)
    what = ", ".join(names) if sel else "toute la scène"
    return {"text": f"Exporté ({what}) en {fmt.upper()} : {path} ({size / 1024:.0f} Ko)",
            "files": [path] if fmt != "blend" else []}


def op_import(args):
    path = str(args.get("path") or "")
    if not os.path.isfile(path):
        raise Oops(f"Fichier introuvable : {path}")
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects.keys())
    if ext in (".glb", ".gltf"):
        _op(bpy.ops.import_scene.gltf, filepath=path)
    elif ext == ".obj":
        _op(bpy.ops.wm.obj_import, filepath=path)
    elif ext == ".stl":
        _op(bpy.ops.wm.stl_import, filepath=path)
    elif ext == ".ply":
        _op(bpy.ops.wm.ply_import, filepath=path)
    elif ext == ".fbx":
        _op(bpy.ops.import_scene.fbx, filepath=path)
    else:
        raise Oops("Formats importables : glb, gltf, obj, stl, ply, fbx (un .blend s'ouvre avec blender_file).")
    new = [n for n in bpy.data.objects.keys() if n not in before]
    _frame_view()
    return f"Importé {len(new)} objet(s) : " + ", ".join(new[:40])


def _project_path(name):
    os.makedirs(PROJECTS, exist_ok=True)
    name = str(name or "")
    if name.lower().endswith(".blend") and os.path.isabs(name):
        return name
    return os.path.join(PROJECTS, _safe_name(name.removesuffix(".blend"), "projet") + ".blend")


def op_file(args):
    action = str(args.get("action") or "").lower()
    if action in ("list", "liste"):
        os.makedirs(PROJECTS, exist_ok=True)
        files = sorted((f for f in os.listdir(PROJECTS) if f.endswith(".blend")),
                       key=lambda f: -os.path.getmtime(os.path.join(PROJECTS, f)))
        return f"Projets dans {PROJECTS} : " + (", ".join(files) if files else "aucun")
    if action in ("new", "nouveau"):
        bpy.ops.wm.read_homefile(use_empty=False)
        if args.get("empty", True):
            for obj in list(bpy.data.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
        if args.get("name"):
            bpy.ops.wm.save_as_mainfile(filepath=_project_path(args["name"]))
        return "Nouvelle scène vide" + (f", enregistrée sous {bpy.data.filepath}" if bpy.data.filepath else "") + "."
    if action in ("open", "ouvrir"):
        path = _project_path(args.get("name"))
        if not os.path.isfile(path):
            raise Oops(f"Projet introuvable : {path}. " + op_file({"action": "list"}))
        bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)   # jamais de scripts embarqués
        _frame_view()
        return f"Projet ouvert : {path}\n" + op_scene({})
    if action in ("save", "enregistrer"):
        path = _project_path(args["name"]) if args.get("name") else (bpy.data.filepath or _project_path("projet"))
        bpy.ops.wm.save_as_mainfile(filepath=path)
        return f"Enregistré : {path}"
    raise Oops("Action inconnue : new, open, save ou list.")


# ----- code Python (option avancée, désactivée par défaut) -------------------------------------------------
PY_IMPORTS = {"bpy", "bmesh", "mathutils", "math", "random"}
PY_BLOCKED_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "input",
                    "breakpoint", "getattr", "setattr", "delattr", "help", "exit", "quit", "memoryview"}
PY_BLOCKED_ATTRS = {"app", "utils", "wm", "script", "preferences", "texts", "handlers", "driver_add",
                    "driver_namespace", "execfile", "run_script", "save", "save_render", "save_as_mainfile",
                    "save_mainfile", "filepath", "filepath_raw", "libraries", "unpack", "pack", "addon", "system",
                    "path", "os", "sys", "subprocess", "file", "quit_blender", "read_factory_settings"}


def _check_code(code):
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                if m.split(".")[0] not in PY_IMPORTS:
                    raise Oops(f"Import interdit : {m} (autorisés : {', '.join(sorted(PY_IMPORTS))})")
        elif isinstance(node, ast.Name) and node.id in PY_BLOCKED_NAMES:
            raise Oops(f"Fonction interdite : {node.id}")
        elif isinstance(node, ast.Attribute) and (node.attr.startswith("_") or node.attr in PY_BLOCKED_ATTRS):
            raise Oops(f"Accès interdit : .{node.attr}")
    return tree


def op_python(args):
    if not ALLOW_PYTHON:
        raise Oops("Le code Python est désactivé (réglage du logiciel Jarvis).")
    code = str(args.get("code") or "")
    _check_code(code)
    import random
    env = {"bpy": bpy, "bmesh": bmesh, "math": math, "random": random, "Vector": Vector, "Euler": Euler,
           "Matrix": Matrix, "__builtins__": {k: __builtins__[k] if isinstance(__builtins__, dict)
                                              else getattr(__builtins__, k)
                                              for k in ("range", "len", "min", "max", "abs", "round", "sum",
                                                        "enumerate", "zip", "list", "dict", "tuple", "set", "float",
                                                        "int", "str", "bool", "print", "sorted", "reversed", "map",
                                                        "filter", "any", "all", "isinstance", "Exception",
                                                        "ValueError", "KeyError", "IndexError")}}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code, "<jarvis>", "exec"), env)          # noqa: S102 — code vérifié, option explicite
    bpy.context.view_layer.update()
    _frame_view()
    out = buf.getvalue().strip()
    res = env.get("result")
    return (out + ("\n" if out and res is not None else "") + (f"result = {res!r}" if res is not None else "")) \
        or "Code exécuté."


def op_preview(args):
    """Aperçu rapide pour l'affichage en direct : image (Workbench, sinon Cycles à faibles échantillons) + modèle glb."""
    sc = bpy.context.scene
    img = str(args.get("image") or "")
    glb = str(args.get("glb") or "")
    res = args.get("resolution") or [960, 540]
    out = {"text": "", "files": []}
    meshes = [o for o in sc.objects if o.type in ("MESH", "CURVE", "FONT", "SURFACE", "META") and o.visible_get()]
    if img:
        prev = (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage,
                sc.render.filepath, sc.camera)
        cam = _auto_camera(str(args.get("view") or "iso"), res)
        added_light = _ensure_light()
        _soft_world()
        sc.render.resolution_x, sc.render.resolution_y = int(res[0]), int(res[1])
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "JPEG"
        sc.render.filepath = img
        engines = [str(args.get("engine") or "workbench"), "cycles"]
        last = None
        for name in engines:
            sc.render.engine = _engine(name)
            if sc.render.engine == "BLENDER_WORKBENCH":
                with contextlib.suppress(Exception):
                    sc.display.shading.light = "STUDIO"
                    sc.display.shading.color_type = "MATERIAL"
                    sc.display.shading.show_shadows = True
                    sc.display.shading.show_cavity = True
            elif sc.render.engine == "CYCLES":
                with contextlib.suppress(Exception):
                    sc.cycles.samples = int(args.get("samples") or 12)
                    sc.cycles.use_denoising = True
                    sc.cycles.device = "CPU"
            try:
                bpy.ops.render.render(write_still=True)
                if os.path.exists(img):
                    out["files"].append(img)
                    out["text"] = f"aperçu {sc.render.engine}"
                    break
            except Exception as e:           # pas de contexte OpenGL sur un serveur sans écran : on passe à Cycles
                last = e
        else:
            out["text"] = f"aperçu impossible : {last}"
        sc.render.engine, sc.render.resolution_x, sc.render.resolution_y = prev[0], prev[1], prev[2]
        sc.render.resolution_percentage, sc.render.filepath = prev[3], prev[4]
        if cam is not prev[5] and prev[5] is not None:
            sc.camera = prev[5]
        if added_light:
            pass                             # le soleil ajouté reste : la scène est éclairée pour les rendus suivants
    if glb:
        if meshes:
            _op(bpy.ops.export_scene.gltf, filepath=glb, export_format="GLB", use_selection=False)
            if os.path.exists(glb):
                out["files"].append(glb)
        out["text"] += f", {len(meshes)} objet(s)"
    return out


OPS = {"ping": lambda a: f"Blender {bpy.app.version_string} prêt", "scene": op_scene, "add": op_add,
       "edit": op_edit, "render": op_render, "export": op_export, "import": op_import, "file": op_file,
       "python": op_python, "preview": op_preview}


# ----- serveur ------------------------------------------------------------------------------------------
def _execute(req):
    op = OPS.get(req.get("op"))
    if not op:
        return {"ok": False, "error": f"Commande inconnue : {req.get('op')}"}
    try:
        res = op(req.get("args") or {})
        if isinstance(res, dict):
            return {"ok": True, "result": res.get("text", ""), "files": res.get("files", [])}
        return {"ok": True, "result": str(res)}
    except Oops as e:
        return {"ok": False, "error": str(e)}
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": f"{type(e).__name__} : {e}"}


def _pump():
    try:
        while True:
            req, box, done = INBOX.get_nowait()
            box["resp"] = _execute(req)
            done.set()
    except queue.Empty:
        pass
    return 0.05


def _handle(conn):
    with conn:
        f = conn.makefile("rwb")
        for line in f:
            try:
                req = json.loads(line)
            except ValueError:
                break
            if not TOKEN or not hmac.compare_digest(str(req.get("token", "")), TOKEN):
                f.write(b'{"ok": false, "error": "cle invalide"}\n')
                f.flush()
                break
            box, done = {}, threading.Event()
            INBOX.put((req, box, done))
            done.wait()
            f.write(json.dumps(box["resp"], ensure_ascii=False).encode("utf-8") + b"\n")
            f.flush()


def _serve():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", PORT))
    srv.listen(4)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=_handle, args=(conn,), daemon=True).start()


def _clear_default_cube():
    """Scène de démarrage intacte (cube, lumière, caméra) : on retire le cube pour partir d'une scène propre."""
    with contextlib.suppress(Exception):
        if not bpy.data.filepath and sorted(o.name for o in bpy.data.objects) == ["Camera", "Cube", "Light"]:
            bpy.data.objects.remove(bpy.data.objects["Cube"], do_unlink=True)
    return None


if PORT and TOKEN and bpy.app.background:
    # Mode sans écran (unité 3D du serveur) : pas de boucle d'événements, les commandes s'exécutent ici même.
    threading.Thread(target=_serve, daemon=True, name="jarvis-bridge").start()
    _clear_default_cube()
    print(f"[Jarvis] pont sans écran actif sur 127.0.0.1:{PORT}", flush=True)
    while True:
        req, box, done = INBOX.get()
        box["resp"] = _execute(req)
        done.set()
elif PORT and TOKEN:
    threading.Thread(target=_serve, daemon=True, name="jarvis-bridge").start()
    bpy.app.timers.register(_clear_default_cube, first_interval=0.1)
    bpy.app.timers.register(_pump, persistent=True)
    print(f"[Jarvis] pont actif sur 127.0.0.1:{PORT}")
else:
    print("[Jarvis] JARVIS_BLENDER_PORT / JARVIS_BLENDER_TOKEN absents : pont inactif")
