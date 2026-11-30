---
titre: Nature et décors
description: Arbres, forêts, rochers, buissons, fleurs, eau, nuages, montagnes, et composer une scène extérieure.
---
# Éléments

- **Arbres** : recette `arbre` (style feuillu ou sapin, hauteur). Variez hauteur (± 30 %), orientation et teinte
  (vert, vert foncé, `#6b8e23`) pour une forêt naturelle ; ne les alignez jamais en grille parfaite.
- **Rocher** : sphère `dimensions` irrégulières [1.2, 0.9, 0.6], couleur pierre, `roughness: 1`, posée au sol et
  un peu enfoncée (`offset` [0, 0, -0.1]).
- **Buisson** : 2 ou 3 sphères vertes de 0.5 à 0.8 m qui se chevauchent, `subdivision: 1`.
- **Fleur** : tige cylindre fin vert 0.4 m + cœur sphère jaune + 5 pétales sphères aplaties autour.
- **Herbe / sol** : recette `sol` couleur herbe ; sable, neige (blanc), terre (marron).
- **Eau** : plan ou cube très plat bleu `#2f7fb5`, `opacity: 0.7`, `roughness: 0.05`.
- **Nuage** : 4 ou 5 sphères blanches qui se chevauchent, à 8 - 15 m de haut, `roughness: 1`.
- **Montagne** : grands cônes gris (rayon 20 à 50 m, hauteur 15 à 40 m), sommet blanc = petit cône par-dessus.
- **Soleil** : lumière `sun` ; pour le voir, une sphère jaune `emission: 5` loin dans le ciel.

# Composer une scène extérieure

1. `sol` (20 à 60 m). 2. L'élément principal au centre. 3. Décor autour, plus loin et plus petit.
4. `eclairage_studio` ou un soleil incliné. 5. Vérifie l'aperçu : rien ne flotte, la scène est équilibrée.
