---
titre: Couleurs et matériaux
description: Palette de couleurs nommées et réglages metallic / roughness / opacity / emission pour chaque matière.
---
# Couleurs

Noms reconnus : rouge, vert, bleu, jaune, orange, violet, rose, blanc, noir, gris, gris clair, gris foncé, marron,
beige, crème, or, argent, cyan, turquoise, bois, brique, pierre, verre, herbe, sable, bleu ciel, bleu marine,
vert foncé. Sinon un code `#rrggbb` (ex. peau `#e8b98a`, peau foncée `#8d5524`, chocolat `#3b2314`).

# Matières (propriétés à ajouter à la pièce)

| Matière | Réglages |
|---|---|
| métal brillant (chrome, acier) | `metallic: 1, roughness: 0.15` (couleur argent ou gris clair) |
| métal brossé | `metallic: 1, roughness: 0.45` |
| or, laiton | couleur or, `metallic: 1, roughness: 0.25` |
| peinture de voiture | `metallic: 0.6, roughness: 0.3` |
| plastique | `roughness: 0.4` |
| bois | couleur bois / marron, `roughness: 0.6` |
| pierre, brique, béton | `roughness: 0.9` |
| tissu, herbe, neige | `roughness: 1` |
| verre, vitre | couleur verre ou bleu ciel, `opacity: 0.3` à `0.6`, `roughness: 0.05` |
| eau | couleur `#2f7fb5`, `opacity: 0.7`, `roughness: 0.05` |
| écran, lampe allumée, néon, yeux de robot | `emission: 2` à `5` (la pièce éclaire) |
| caoutchouc, pneu | couleur noir, `roughness: 0.9` |

# Conseils

- 3 à 5 couleurs par objet, qui vont bien ensemble ; détails (yeux, boutons, poignées) en contraste.
- Arêtes adoucies : `bevel` 0.005 à 0.03 m sur les boîtes. Formes lisses : `smooth: true`, `subdivision: 1` ou 2.
