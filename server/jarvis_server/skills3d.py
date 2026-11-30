"""Skills de l'IA 3D : ce qui l'aide à faire de beaux modèles malgré un petit modèle de langage.

1. Des RECETTES paramétrées (blender_recipe) : des objets courants construits proprement à partir de formes
   simples, aux bonnes proportions, avec des pièces correctement placées et nommées. L'IA choisit la recette, la
   taille, les couleurs, la position et l'orientation ; elle peut ensuite retoucher les pièces avec blender_edit.
2. Des FICHES de savoir-faire (skill_list / skill_read, dossier skills3d/) : méthode, proportions réelles,
   repères et rotations, matériaux, personnages, bâtiments, véhicules, nature.

Repères : X à droite, Y en profondeur (DEVANT = -Y, face à la caméra), Z vers le haut, sol à z = 0, mètres.
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Callable

SKILLS_DIR = Path(__file__).resolve().parent / "skills3d"


# ----- fiches de savoir-faire ---------------------------------------------------------------------------------------
def _front_matter(text: str) -> tuple[dict[str, str], str]:
    meta: dict[str, str] = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        text = text[m.end():]
    return meta, text


def skills() -> list[dict[str, str]]:
    out = []
    for f in sorted(SKILLS_DIR.glob("*.md")):
        meta, _ = _front_matter(f.read_text(encoding="utf-8"))
        out.append({"name": f.stem, "title": meta.get("titre", f.stem), "description": meta.get("description", "")})
    return out


def skill_text(name: str) -> str | None:
    import unicodedata
    name = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-z0-9_-]", "", name.lower().removesuffix(".md"))
    f = SKILLS_DIR / f"{name}.md"
    if not f.is_file():
        return None
    return _front_matter(f.read_text(encoding="utf-8"))[1].strip()


# ----- recettes : outils de construction -------------------------------------------------------------------------
def _f(v: Any, d: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def part(kind: str, name: str, loc: tuple, **kw: Any) -> dict[str, Any]:
    return {"type": kind, "name": name, "location": list(loc), **kw}


def _transform(parts: list[dict], x: float, y: float, z: float, angle: float, s: float, prefix: str) -> list[dict]:
    """Place la recette : échelle s, rotation autour de Z (degrés), puis position (x, y, z du sol)."""
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for p in parts:
        q = dict(p)
        lx, ly, lz = (list(p["location"]) + [0, 0, 0])[:3]
        q["location"] = [round(x + s * (lx * ca - ly * sa), 4), round(y + s * (lx * sa + ly * ca), 4),
                         round(z + s * lz, 4)]
        rot = list(p.get("rotation") or [0, 0, 0])
        if angle:
            rot[2] = rot[2] + angle
        if any(rot):
            q["rotation"] = [round(r, 3) for r in rot]
        for k in ("radius", "height", "top_radius", "bevel", "size", "depth"):
            if k in q and isinstance(q[k], (int, float)) and k != "top_radius":
                q[k] = round(q[k] * s, 4)
        if "top_radius" in q:
            q["top_radius"] = round(q["top_radius"] * s, 4)
        if "dimensions" in q:
            q["dimensions"] = [round(d * s, 4) for d in q["dimensions"]]
        if prefix:
            q["name"] = f"{prefix} {q['name']}"
        out.append(q)
    return out


SQRT2 = math.sqrt(2)


# ----- les recettes --------------------------------------------------------------------------------------------
def r_table(o: dict) -> list[dict]:
    L, W, H = _f(o.get("longueur"), 1.2), _f(o.get("largeur"), 0.8), _f(o.get("hauteur"), 0.75)
    e = _f(o.get("epaisseur"), 0.05)
    c, cp = o.get("couleur", "bois"), o.get("couleur_pieds", o.get("couleur", "bois"))
    parts = [part("cube", "plateau", (0, 0, H - e / 2), dimensions=[L, W, e], color=c, bevel=0.01)]
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1)), 1):
        parts.append(part("cylinder", f"pied {i}", (sx * (L / 2 - 0.08), sy * (W / 2 - 0.08), (H - e) / 2),
                          radius=0.03, height=H - e, color=cp))
    return parts


def r_chaise(o: dict) -> list[dict]:
    h, w = _f(o.get("hauteur_assise"), 0.45), _f(o.get("largeur"), 0.45)
    c = o.get("couleur", "bois")
    parts = [part("cube", "assise", (0, 0, h - 0.02), dimensions=[w, w, 0.04], color=c, bevel=0.005)]
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1)), 1):
        parts.append(part("cube", f"pied {i}", (sx * (w / 2 - 0.025), sy * (w / 2 - 0.025), (h - 0.04) / 2),
                          dimensions=[0.04, 0.04, h - 0.04], color=c))
    for sx in (1, -1):                                   # montants du dossier, à l'arrière (+Y)
        parts.append(part("cube", f"montant {'droit' if sx > 0 else 'gauche'}", (sx * (w / 2 - 0.025), w / 2 - 0.02,
                                                                                h + 0.225), dimensions=[0.04, 0.04, 0.45], color=c))
    parts.append(part("cube", "dossier", (0, w / 2 - 0.02, h + 0.33), dimensions=[w, 0.03, 0.2], color=c, bevel=0.005))
    return parts


def r_maison(o: dict) -> list[dict]:
    W, D = _f(o.get("largeur"), 7), _f(o.get("profondeur"), 6)
    floors = max(1, min(5, int(_f(o.get("etages"), 1))))
    hf = _f(o.get("hauteur_etage"), 2.8)
    H = hf * floors
    cw, cr = o.get("couleur_murs", "crème"), o.get("couleur_toit", "brique")
    rh = min(W, D) * 0.42
    parts = [part("cube", "murs", (0, 0, H / 2), dimensions=[W, D, H], color=cw),
             # toit à quatre pans : la pyramide de base a une diagonale de 1, d'où le facteur √2
             part("pyramid", "toit", (0, 0, H + rh / 2), dimensions=[(W + 0.6) * SQRT2, (D + 0.6) * SQRT2, rh],
                  color=cr),
             part("cube", "porte", (0, -D / 2 - 0.03, 1.0), dimensions=[0.95, 0.08, 2.0], color="marron"),
             part("sphere", "poignée", (0.32, -D / 2 - 0.08, 1.0), radius=0.04, color="or", metallic=1),
             part("cube", "cheminée", (W * 0.25, D * 0.15, H + rh * 0.55), dimensions=[0.5, 0.5, rh * 0.9 + 0.4],
                  color="brique")]
    for f in range(floors):
        z = 1.55 + f * hf
        for sx in (-1, 1):
            if f == 0 and abs(sx * W * 0.28) < 0.9:
                continue
            parts.append(part("cube", f"fenêtre façade {f + 1}{'d' if sx > 0 else 'g'}", (sx * W * 0.28, -D / 2 - 0.03, z),
                              dimensions=[1.1, 0.08, 1.1], color="bleu ciel", roughness=0.05))
        if f > 0:
            parts.append(part("cube", f"fenêtre façade {f + 1}", (0, -D / 2 - 0.03, z), dimensions=[1.1, 0.08, 1.1],
                              color="bleu ciel", roughness=0.05))
        for sx in (-1, 1):
            parts.append(part("cube", f"fenêtre côté {f + 1}{'d' if sx > 0 else 'g'}", (sx * (W / 2 + 0.03), 0, z),
                              dimensions=[0.08, 1.1, 1.1], color="bleu ciel", roughness=0.05))
    return parts


def r_arbre(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 4.5)
    leaf = o.get("couleur_feuilles", "vert" if o.get("style") != "sapin" else "vert foncé")
    trunk = o.get("couleur_tronc", "marron")
    if str(o.get("style", "feuillu")).lower().startswith("sap"):
        parts = [part("cylinder", "tronc", (0, 0, 0.1 * H), radius=0.045 * H, height=0.2 * H, color=trunk)]
        for i, (r, z) in enumerate(((0.33, 0.35), (0.26, 0.55), (0.18, 0.75)), 1):
            parts.append(part("cone", f"étage {i}", (0, 0, z * H), radius=r * H, height=0.4 * H, color=leaf))
        return parts
    parts = [part("cylinder", "tronc", (0, 0, 0.22 * H), radius=0.05 * H, height=0.44 * H, color=trunk)]
    for i, (dx, dy, dz, r) in enumerate(((0, 0, 0.64, 0.27), (0.16, 0.05, 0.56, 0.19), (-0.15, -0.06, 0.58, 0.2),
                                         (0.02, -0.12, 0.74, 0.17)), 1):
        parts.append(part("sphere", f"feuillage {i}", (dx * H, dy * H, dz * H), radius=r * H, color=leaf,
                          subdivision=1, smooth=True))
    return parts


def r_bonhomme_de_neige(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 1.8)
    r1, r2, r3 = 0.2 * H, 0.15 * H, 0.11 * H
    z1 = r1
    z2 = z1 + r1 + r2 * 0.85
    z3 = z2 + r2 + r3 * 0.85
    scarf = o.get("couleur_echarpe", "rouge")
    parts = [part("sphere", "boule du bas", (0, 0, z1), radius=r1, color="blanc", smooth=True),
             part("sphere", "boule du milieu", (0, 0, z2), radius=r2, color="blanc", smooth=True),
             part("sphere", "tête", (0, 0, z3), radius=r3, color="blanc", smooth=True)]
    for sx in (-1, 1):                                  # yeux sur la surface avant de la tête (devant = -Y)
        parts.append(part("sphere", f"œil {'droit' if sx > 0 else 'gauche'}",
                          (sx * 0.35 * r3, -0.9 * r3, z3 + 0.25 * r3), radius=0.09 * r3, color="noir"))
    parts.append(part("cone", "nez carotte", (0, -1.2 * r3, z3), radius=0.12 * r3, height=0.6 * r3,
                      rotation=[90, 0, 0], color="orange"))
    for i, k in enumerate((0.4, 0.0, -0.4), 1):
        parts.append(part("sphere", f"bouton {i}", (0, -math.sqrt(1 - k * k) * r2 * 0.98, z2 + k * r2),
                          radius=0.08 * r2, color="noir"))
    parts.append(part("torus", "écharpe", (0, 0, z3 - 0.78 * r3), dimensions=[1.75 * r3, 1.75 * r3, 0.32 * r3],
                      color=scarf, smooth=True))
    if o.get("chapeau", True):
        zb = z3 + 0.88 * r3
        parts += [part("cylinder", "bord du chapeau", (0, 0, zb), radius=1.05 * r3, height=0.1 * r3, color="noir"),
                  part("cylinder", "chapeau", (0, 0, zb + 0.05 * r3 + 0.55 * r3), radius=0.68 * r3, height=1.1 * r3,
                       color="noir")]
    for sx in (-1, 1):                                  # bras en branches
        parts.append(part("cylinder", f"bras {'droit' if sx > 0 else 'gauche'}",
                          (sx * (r2 + 0.13 * H), 0, z2 + 0.08 * H), radius=0.012 * H, height=0.32 * H,
                          rotation=[0, sx * 62, 0], color="marron"))
    return parts


def r_voiture(o: dict) -> list[dict]:
    L = _f(o.get("longueur"), 4.2)
    W, R = 0.44 * L, 0.085 * L
    c = o.get("couleur", "rouge")
    parts = [part("cube", "carrosserie", (0, 0, R + 0.075 * L), dimensions=[L, W, 0.15 * L], color=c, bevel=0.03 * L,
                  metallic=0.6, roughness=0.3),
             part("cube", "habitacle", (-0.06 * L, 0, R + 0.15 * L + 0.06 * L), dimensions=[0.5 * L, 0.9 * W, 0.13 * L],
                  color="verre", opacity=0.55, bevel=0.025 * L, roughness=0.05),
             part("cube", "toit", (-0.06 * L, 0, R + 0.15 * L + 0.13 * L), dimensions=[0.44 * L, 0.86 * W, 0.02 * L],
                  color=c, bevel=0.008 * L, metallic=0.6, roughness=0.3)]
    for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1)), 1):   # roues : axe selon Y
        parts.append(part("cylinder", f"roue {i}", (sx * 0.31 * L, sy * (W / 2 - 0.02 * L), R), radius=R,
                          height=0.06 * L, rotation=[90, 0, 0], color="noir", roughness=0.9))
    for sy in (1, -1):                                  # avant = +X
        parts.append(part("sphere", f"phare {'gauche' if sy > 0 else 'droit'}", (L / 2, sy * 0.32 * W, R + 0.09 * L),
                          radius=0.025 * L, color="jaune", emission=3))
    return parts


def r_personnage(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 1.75)
    top, bot = o.get("couleur_haut", "bleu"), o.get("couleur_bas", "gris foncé")
    skin, hair = o.get("couleur_peau", "#e8b98a"), o.get("couleur_cheveux", "marron")
    parts = []
    for sx in (-1, 1):
        side = "droite" if sx > 0 else "gauche"
        parts.append(part("cylinder", f"jambe {side}", (sx * 0.055 * H, 0, 0.235 * H), radius=0.045 * H,
                          height=0.47 * H, color=bot))
        parts.append(part("cube", f"chaussure {side}", (sx * 0.055 * H, -0.02 * H, 0.015 * H),
                          dimensions=[0.07 * H, 0.14 * H, 0.03 * H], color="noir", bevel=0.01 * H))
        parts.append(part("cylinder", f"bras {side}", (sx * 0.15 * H, 0, 0.625 * H), radius=0.03 * H,
                          height=0.31 * H, color=top))
        parts.append(part("sphere", f"main {side}", (sx * 0.15 * H, 0, 0.455 * H), radius=0.033 * H, color=skin))
    parts += [part("cube", "torse", (0, 0, 0.63 * H), dimensions=[0.235 * H, 0.125 * H, 0.32 * H], color=top,
                   bevel=0.035 * H),
              part("cylinder", "cou", (0, 0, 0.805 * H), radius=0.03 * H, height=0.04 * H, color=skin),
              part("sphere", "tête", (0, 0, 0.89 * H), radius=0.075 * H, color=skin, smooth=True),
              part("sphere", "cheveux", (0, 0.015 * H, 0.925 * H), dimensions=[0.158 * H, 0.155 * H, 0.1 * H],
                   color=hair, smooth=True)]
    for sx in (-1, 1):
        parts.append(part("sphere", f"œil {'droit' if sx > 0 else 'gauche'}", (sx * 0.026 * H, -0.069 * H, 0.9 * H),
                          radius=0.009 * H, color="noir"))
    return parts


def r_lampe(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 1.6)
    c, cs = o.get("couleur", "noir"), o.get("couleur_abat_jour", "crème")
    return [part("cylinder", "socle", (0, 0, 0.02), radius=0.15, height=0.04, color=c, metallic=0.8, roughness=0.3),
            part("cylinder", "tige", (0, 0, 0.04 + 0.425 * H), radius=0.012, height=0.85 * H, color=c, metallic=0.8),
            part("cone", "abat-jour", (0, 0, 0.04 + 0.85 * H + 0.08), radius=0.24, top_radius=0.13, height=0.3,
                 color=cs, emission=0.4),
            part("light", "ampoule", (0, 0, 0.04 + 0.85 * H + 0.02), light_type="point", power=60, color="#ffd9a0")]


def r_tasse(o: dict) -> list[dict]:
    c = o.get("couleur", "blanc")
    return [part("cylinder", "corps", (0, 0, 0.05), radius=0.04, height=0.1, color=c, smooth=True),
            part("torus", "anse", (0.047, 0, 0.052), dimensions=[0.055, 0.055, 0.014], rotation=[90, 0, 0], color=c,
                 smooth=True),
            part("cylinder", "café", (0, 0, 0.091), radius=0.036, height=0.004, color="#3b2314")]


def r_fusee(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 6)
    c, cd = o.get("couleur", "blanc"), o.get("couleur_details", "rouge")
    R = 0.11 * H
    parts = [part("cylinder", "corps", (0, 0, 0.12 * H + 0.3 * H), radius=R, height=0.6 * H, color=c, metallic=0.4),
             part("cone", "coiffe", (0, 0, 0.72 * H + 0.12 * H), radius=R, height=0.24 * H, color=cd),
             part("sphere", "hublot", (0, -R * 0.97, 0.55 * H), dimensions=[0.12 * H, 0.03 * H, 0.12 * H],
                  color="bleu ciel", roughness=0.05),
             part("cone", "tuyère", (0, 0, 0.06 * H), radius=0.07 * H, top_radius=0.04 * H, height=0.12 * H,
                  color="gris foncé", metallic=1)]
    for i, ang in enumerate((0, 120, 240), 1):
        a = math.radians(ang)
        d = R + 0.08 * H
        parts.append(part("cube", f"aileron {i}", (d * math.cos(a), d * math.sin(a), 0.2 * H),
                          dimensions=[0.17 * H, 0.025 * H, 0.22 * H], rotation=[0, 0, ang], color=cd))
    return parts


def r_robot(o: dict) -> list[dict]:
    H = _f(o.get("hauteur"), 1.5)
    c, ce = o.get("couleur", "gris clair"), o.get("couleur_yeux", "cyan")
    parts = []
    for sx in (-1, 1):
        side = "droite" if sx > 0 else "gauche"
        parts.append(part("cube", f"jambe {side}", (sx * 0.09 * H, 0, 0.2 * H), dimensions=[0.11 * H, 0.13 * H, 0.4 * H],
                          color=c, metallic=0.8, roughness=0.35, bevel=0.01 * H))
        parts.append(part("cylinder", f"bras {side}", (sx * 0.27 * H, 0, 0.6 * H), radius=0.04 * H, height=0.32 * H,
                          color=c, metallic=0.8, roughness=0.35))
        parts.append(part("sphere", f"épaule {side}", (sx * 0.27 * H, 0, 0.77 * H), radius=0.06 * H, color="gris foncé",
                          metallic=0.9))
        parts.append(part("sphere", f"œil {side}", (sx * 0.06 * H, -0.105 * H, 0.95 * H), radius=0.025 * H, color=ce,
                          emission=4))
    parts += [part("cube", "corps", (0, 0, 0.6 * H), dimensions=[0.42 * H, 0.26 * H, 0.4 * H], color=c, metallic=0.8,
                   roughness=0.35, bevel=0.02 * H),
              part("cube", "écran du torse", (0, -0.132 * H, 0.63 * H), dimensions=[0.2 * H, 0.01 * H, 0.12 * H],
                   color=ce, emission=1.5),
              part("cube", "tête", (0, 0, 0.93 * H), dimensions=[0.24 * H, 0.2 * H, 0.18 * H], color=c, metallic=0.8,
                   roughness=0.35, bevel=0.015 * H),
              part("cylinder", "antenne", (0, 0, 1.06 * H), radius=0.008 * H, height=0.08 * H, color="gris foncé"),
              part("sphere", "bout d'antenne", (0, 0, 1.105 * H), radius=0.02 * H, color="rouge", emission=3)]
    return parts


def r_lit(o: dict) -> list[dict]:
    L, W = _f(o.get("longueur"), 2.0), _f(o.get("largeur"), 1.4)
    c, cd = o.get("couleur", "bois"), o.get("couleur_draps", "blanc")
    return [part("cube", "cadre", (0, 0, 0.17), dimensions=[L + 0.08, W + 0.08, 0.2], color=c, bevel=0.01),
            part("cube", "matelas", (0, 0, 0.38), dimensions=[L, W, 0.22], color=cd, bevel=0.04),
            part("cube", "couette", (0.15, 0, 0.5), dimensions=[L * 0.72, W + 0.02, 0.05], color=o.get("couleur_couette", "bleu"),
                 bevel=0.02),
            part("cube", "oreiller 1", (-L / 2 + 0.25, W / 4, 0.54), dimensions=[0.35, W * 0.42, 0.12], color=cd, bevel=0.05),
            part("cube", "oreiller 2", (-L / 2 + 0.25, -W / 4, 0.54), dimensions=[0.35, W * 0.42, 0.12], color=cd, bevel=0.05),
            part("cube", "tête de lit", (-L / 2 - 0.06, 0, 0.5), dimensions=[0.06, W + 0.1, 1.0], color=c, bevel=0.01)]


def r_bibliotheque(o: dict) -> list[dict]:
    H, W, D = _f(o.get("hauteur"), 1.8), _f(o.get("largeur"), 0.9), _f(o.get("profondeur"), 0.3)
    n = max(2, min(8, int(_f(o.get("rangees"), 5))))
    c = o.get("couleur", "bois")
    t = 0.025
    parts = [part("cube", "côté gauche", (-W / 2 + t / 2, 0, H / 2), dimensions=[t, D, H], color=c),
             part("cube", "côté droit", (W / 2 - t / 2, 0, H / 2), dimensions=[t, D, H], color=c),
             part("cube", "fond", (0, D / 2 - 0.005, H / 2), dimensions=[W, 0.01, H], color=c)]
    colors = ["rouge", "bleu marine", "vert foncé", "#c9a227", "brique", "gris foncé", "violet", "beige"]
    step = (H - t) / n
    k = 0
    for i in range(n + 1):
        z = t / 2 + i * step
        parts.append(part("cube", f"étagère {i + 1}", (0, 0, z), dimensions=[W - 2 * t, D, t], color=c))
        if i < n:
            x = -W / 2 + t + 0.03
            while x < W / 2 - t - 0.06 and k < 400:
                bw = 0.025 + (k * 7 % 5) * 0.006
                bh = step * (0.62 + (k * 3 % 4) * 0.07)
                parts.append(part("cube", f"livre {k + 1}", (x + bw / 2, -0.01, z + t / 2 + bh / 2),
                                  dimensions=[bw, D * 0.8, bh], color=colors[k % len(colors)]))
                x += bw + 0.004
                k += 1
    return parts


def r_sol(o: dict) -> list[dict]:
    s = _f(o.get("taille"), 20)
    return [part("plane", "sol", (0, 0, 0), dimensions=[s, s, 0], color=o.get("couleur", "herbe"), roughness=0.9)]


def r_eclairage_studio(o: dict) -> list[dict]:
    return [part("light", "soleil", (4, -4, 8), light_type="sun", power=_f(o.get("puissance"), 3), rotation=[45, 0, 35]),
            part("light", "lumière d'appoint", (-4, -3, 3), light_type="area", power=300, size=3, look_at=[0, 0, 1]),
            part("light", "contre-jour", (0, 5, 4), light_type="area", power=200, size=2, look_at=[0, 0, 1])]


RECIPES: dict[str, tuple[str, Callable[[dict], list[dict]], str]] = {
    "table": ("Table rectangulaire à 4 pieds", r_table, "longueur, largeur, hauteur, couleur, couleur_pieds"),
    "chaise": ("Chaise avec dossier (dossier à l'arrière, +Y)", r_chaise, "hauteur_assise, largeur, couleur"),
    "maison": ("Maison : murs, toit à 4 pans, porte, fenêtres, cheminée", r_maison,
               "largeur, profondeur, etages, hauteur_etage, couleur_murs, couleur_toit"),
    "arbre": ("Arbre feuillu ou sapin (style)", r_arbre, "hauteur, style (feuillu|sapin), couleur_feuilles, couleur_tronc"),
    "bonhomme_de_neige": ("Bonhomme de neige : 3 boules, yeux, nez carotte, boutons, écharpe, chapeau, bras",
                          r_bonhomme_de_neige, "hauteur, couleur_echarpe, chapeau (true/false)"),
    "voiture": ("Voiture (avant = +X) : carrosserie, habitacle vitré, 4 roues, phares", r_voiture, "longueur, couleur"),
    "personnage": ("Personnage debout stylisé : jambes, chaussures, torse, bras, mains, tête, yeux, cheveux",
                   r_personnage, "hauteur, couleur_haut, couleur_bas, couleur_peau, couleur_cheveux"),
    "lampe": ("Lampadaire avec abat-jour et ampoule allumée", r_lampe, "hauteur, couleur, couleur_abat_jour"),
    "tasse": ("Tasse de café avec anse", r_tasse, "couleur"),
    "fusee": ("Fusée : corps, coiffe, hublot, 3 ailerons, tuyère", r_fusee, "hauteur, couleur, couleur_details"),
    "robot": ("Robot : jambes, corps avec écran, bras, tête, yeux lumineux, antenne", r_robot,
              "hauteur, couleur, couleur_yeux"),
    "lit": ("Lit double : cadre, matelas, couette, oreillers, tête de lit (tête côté -X)", r_lit,
            "longueur, largeur, couleur, couleur_draps, couleur_couette"),
    "bibliotheque": ("Bibliothèque remplie de livres", r_bibliotheque, "hauteur, largeur, profondeur, rangees, couleur"),
    "sol": ("Sol plat (herbe, parquet, carrelage…)", r_sol, "taille, couleur"),
    "eclairage_studio": ("Éclairage de studio : soleil + lumière d'appoint + contre-jour", r_eclairage_studio, "puissance"),
}


def recipe_lines() -> str:
    return "\n".join(f"- {k} : {d} (options : {p})" for k, (d, _, p) in RECIPES.items())


def _as_obj(value: Any, default: Any) -> Any:
    """Le modèle envoie parfois un objet JSON sous forme de texte : on le relit."""
    if isinstance(value, str):
        import json
        try:
            return json.loads(value)
        except ValueError:
            nums = re.findall(r"-?\d+(?:\.\d+)?", value)
            return [float(n) for n in nums] if nums and isinstance(default, list) else default
    return default if value is None else value


def build(name: str, options: dict | None = None, position: Any = None, orientation: Any = 0, scale: Any = 1,
          label: str = "") -> list[dict]:
    key = re.sub(r"[^a-z_]", "", str(name or "").lower().replace("é", "e").replace("è", "e").replace(" ", "_")
                 .replace("-", "_"))
    if key not in RECIPES:
        raise KeyError(f"Recette inconnue : {name}. Recettes : {', '.join(RECIPES)}")
    opts = _as_obj(options, {})
    if not isinstance(opts, dict):
        opts = {}
    pos = _as_obj(position, [0, 0, 0])
    if not isinstance(pos, (list, tuple)):
        pos = [0, 0, 0]
    pos = list(pos) + [0, 0, 0]
    opts = {k: (v.replace("_", " ") if isinstance(v, str) and k.startswith("couleur") else v) for k, v in opts.items()}
    parts = RECIPES[key][1](opts)
    prefix = str(label or "").strip()[:40] or key.replace("_", " ").capitalize()
    return _transform(parts, _f(pos[0], 0), _f(pos[1], 0), _f(pos[2], 0), _f(orientation, 0),
                      max(0.05, min(50.0, _f(scale, 1))), prefix)


TOOLS = [
    {"type": "function", "function": {
        "name": "blender_recipe",
        "description": "Construit un objet courant d'un seul coup, proprement (bonnes proportions, pièces bien "
                       "placées et nommées) : " + ", ".join(RECIPES) + ". Donne la position au sol, l'orientation, "
                       "l'échelle et les options (tailles en m, couleurs). Retouche ensuite les pièces avec "
                       "blender_edit si besoin. Préfère TOUJOURS une recette quand l'objet en fait partie.",
        "parameters": {"type": "object", "properties": {
            "recette": {"type": "string", "enum": list(RECIPES)},
            "nom": {"type": "string", "description": "Préfixe des pièces, ex. « Table salon » (évite les doublons)"},
            "position": {"type": "array", "items": {"type": "number"}, "description": "[x, y] au sol (ou [x, y, z])"},
            "orientation": {"type": "number", "description": "Rotation autour de la verticale, en degrés"},
            "echelle": {"type": "number", "description": "Facteur de taille global (1 = taille réelle)"},
            "options": {"type": "object", "description": "Options de la recette (voir la liste), ex. {\"couleur\": "
                                                         "\"rouge\", \"hauteur\": 2}"},
        }, "required": ["recette"]}}},
    {"type": "function", "function": {
        "name": "skill_list",
        "description": "Liste les fiches de savoir-faire 3D (méthode, proportions, repères, matériaux, personnages, "
                       "bâtiments, véhicules, nature).",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "skill_read",
        "description": "Lit une fiche de savoir-faire 3D (à faire AVANT de construire un type d'objet).",
        "parameters": {"type": "object", "properties": {"nom": {"type": "string"}}, "required": ["nom"]}}},
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}
