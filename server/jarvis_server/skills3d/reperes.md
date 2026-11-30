---
titre: Repères, orientations et rotations
description: Axes, côté avant, et la rotation à donner aux cylindres, cônes et tores pour les orienter correctement.
---
# Repères

- X = droite, Y = profondeur, Z = haut. Le sol est à z = 0. Unités : mètres. Rotations en degrés [x, y, z].
- **Devant = -Y** (face à la caméra). Les yeux, la porte, les phares d'une figure de face sont du côté -Y.
  Arrière = +Y, gauche = -X, droite = +X.
- Un véhicule « roule » vers +X (recette voiture : avant = +X) : tourne-le avec `orientation` si besoin.

# Orientation des formes

| Forme | Par défaut | Pour l'orienter |
|---|---|---|
| cylindre | axe vertical (Z) | couché selon X : rotation [0, 90, 0] ; selon Y (roue d'une voiture qui va vers X) : [90, 0, 0] |
| cône | pointe vers le haut (+Z) | pointe vers l'avant (-Y, un nez) : [90, 0, 0] ; vers l'arrière : [-90, 0, 0] ; vers +X : [0, 90, 0] ; vers le bas : [180, 0, 0] |
| tore | à plat (anneau horizontal) | debout face à l'avant (anse vue de côté) : [90, 0, 0] ; debout de profil : [0, 90, 0] |
| pyramide | pointe vers le haut, base carrée | toit : `dimensions` = [largeur × 1.414, profondeur × 1.414, hauteur] car sa base a une diagonale de 1 |
| plan | horizontal | mur ou tableau : [90, 0, 0] |

# Pièces inclinées

- Un bras levé à droite (+X) : cylindre rotation [0, 60, 0] ; à gauche : [0, -60, 0].
- Une planche de toit à deux pans (faîtage selon X) : côté avant rotation [-35, 0, 0], côté arrière [35, 0, 0].
- `rotate_by` ajoute une rotation à une pièce existante ; `look_at` oriente une caméra ou une lumière vers un point.
