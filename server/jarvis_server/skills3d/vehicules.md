---
titre: Véhicules
description: Voitures, camions, vélos, bateaux, avions, fusées : carrosserie, roues bien orientées, vitres, phares.
---
# Règles

- L'avant est du côté +X (recette `voiture`). Pour un autre sens, utilise `orientation`.
- **Roues** : cylindres rotation [90, 0, 0] (axe selon Y), centre à hauteur = rayon (elles touchent le sol),
  posées sous la carrosserie aux 4 coins : x = ±0.31 × longueur, y = ±(largeur / 2). Pneus noirs, jantes = petit
  cylindre argent `metallic: 1` un peu plus large (épaisseur + 0.01).
- **Vitres** : habitacle couleur verre `opacity: 0.5` ; phares : sphères ou cylindres couchés `emission: 3` à
  l'avant ; feux arrière rouges `emission: 2` à l'arrière (-X).
- Carrosserie arrondie : `bevel` ≈ 3 % de la longueur ; peinture `metallic: 0.6, roughness: 0.3`.

# Exemples de compositions

- **Camion** : cabine cube [2.2, 2.4, 2.6] à l'avant, benne cube [5, 2.5, 2.8] derrière, 6 roues Ø 1.0.
- **Vélo** : 2 tores debout rotation [90, 0, 0] Ø 0.7 (pneus), cadre en cylindres fins inclinés, selle cube.
- **Bateau** : coque = cube biseauté allongé ou sphère aplatie [6, 2.2, 1] dont seule la moitié dépasse de l'eau
  (plan bleu `opacity: 0.7` à z = 0) ; cabine cube ; mât cylindre ; voile = cube très fin [0.05, 2, 3] blanc à côté du mât, légèrement
  incliné (rotate_by [0, 0, 15]).
- **Avion** : fuselage cylindre couché [0, 90, 0], nez cône rotation [0, 90, 0], ailes cube [3, 12, 0.2] au
  milieu, dérive cube fin vertical à l'arrière, empennage cube.
- **Fusée** : recette `fusee`.
