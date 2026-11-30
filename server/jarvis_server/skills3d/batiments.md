---
titre: Bâtiments et intérieurs
description: Maisons, toits, portes et fenêtres sur les façades, immeubles, pièces meublées.
---
# Maison (recette `maison`, options largeur, profondeur, etages, couleurs)

À la main : murs = un cube [L, P, H] au centre z = H/2.
- Toit à 4 pans : pyramide, `dimensions` = [(L + 0.6) × 1.414, (P + 0.6) × 1.414, 0.4 × min(L, P)], centre
  z = H + hauteur_toit / 2. Débord de 0.3 m de chaque côté.
- Toit à 2 pans (faîtage selon X) : deux planches cube [L + 0.6, P / 2 / cos(35°) + 0.3, 0.12] inclinées
  [-35, 0, 0] (avant) et [35, 0, 0] (arrière), centres y = ∓P/4, z = H + (P/4) × tan(35°).
- Porte sur la façade avant : cube [0.95, 0.08, 2.0] au centre (x, -P/2 - 0.03, 1.0).
- Fenêtres : cubes fins couleur verre ou bleu ciel, à 1.5 m du sol de chaque étage, légèrement sortis du mur
  (y = -P/2 - 0.03 pour la façade avant ; x = ±(L/2 + 0.03) et dimensions [0.08, l, h] sur les côtés).
- Étages : un étage = 2.8 m ; une rangée de fenêtres par étage.

# Immeuble, tour

Cube haut ; fenêtres en grille : utilise `array` sur une fenêtre ({count, offset [dx, 0, 0]}) puis duplique par
étage, ou une fine bande vitrée par étage (cube [L + 0.02, P + 0.02, 1.2] couleur verre). Toit plat + édicule.

# Intérieur (pièce meublée)

Sol (cube plat [L, P, 0.1]), murs du fond et de gauche seulement (pour voir dedans) : cubes [L, 0.15, 2.6] et
[0.15, P, 2.6]. Place ensuite les recettes `table`, `chaise` (orientation vers la table), `lit`,
`bibliotheque` (contre un mur, orientation pour que le devant regarde la pièce), `lampe`.
