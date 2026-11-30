---
titre: Personnages et animaux
description: Construire personnes, créatures et animaux à partir de formes simples, avec visage bien placé.
---
# Personnage (recette `personnage`, ou à la main)

Bas en haut : chaussures (cubes), jambes (cylindres verticaux), torse (cube biseauté), bras (cylindres le long du
corps ou inclinés), mains (sphères), cou, tête (sphère lisse), cheveux (sphère aplatie un peu en arrière).
Proportions de la fiche `proportions` (tête = 1/8 de la hauteur ; style mignon : tête bien plus grosse).

# Visage (toujours du côté -Y)

Pour une tête sphérique de centre (0, 0, zt) et de rayon r :
- yeux : sphères de rayon 0.1 r à (±0.35 r, -0.9 r, zt + 0.25 r) — ils affleurent la surface ;
- nez : petite sphère à (0, -r, zt) ou cône rotation [90, 0, 0] centré à (0, -1.2 r, zt) (carotte) ;
- bouche : tore aplati ou petit cube sombre à (0, -0.93 r, zt - 0.4 r) ;
- oreilles : sphères aplaties à (±r, 0, zt) ; ou `stick_to` side left/right.
Astuce : `stick_to: {object: "Tête", side: "front", offset: [-0.1, 0.05]}` colle exactement sur la surface.

# Animaux (quadrupède)

- corps : sphère ou cube biseauté allongé selon X (dimensions [L, 0.45 L, 0.45 L]) à hauteur des pattes ;
- 4 pattes : cylindres à (±0.35 L, ±0.15 L), hauteur = garrot - corps/2 ;
- tête : sphère à l'avant (+X) un peu plus haute ; museau : sphère plus petite devant la tête ;
- queue : cylindre fin incliné à l'arrière (-X) ; oreilles : cônes (chat) ou sphères aplaties (chien).
- yeux sur la tête du côté où elle regarde (ici +X : yeux à x = centre tête + 0.9 r).

# Créatures stylisées (bonhomme de neige, robot, extraterrestre)

Recettes `bonhomme_de_neige` et `robot`, puis modifie couleurs et proportions. Garde des formes rondes et des
couleurs vives ; ajoute `emission` aux yeux d'un robot ou d'un extraterrestre.
