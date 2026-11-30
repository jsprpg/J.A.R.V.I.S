---
titre: Méthode de modélisation
description: Comment construire un beau modèle pièce par pièce, dans le bon ordre, et le vérifier. À lire en premier.
---
# Méthode de modélisation

1. **Recette d'abord** : si l'objet (ou une partie) existe dans les recettes (`blender_recipe`), utilise-la : elle a
   déjà les bonnes proportions. Personnalise avec les options (tailles, couleurs) puis retouche avec `blender_edit`.
2. **Décompose** l'objet en 3 à 15 pièces simples : cube (boîtes, planches, murs), cylindre (pieds, troncs, bras,
   roues), sphère (têtes, boules, feuillage), cône (toits pointus, nez, sapins), pyramide (toits à 4 pans), tore
   (anneaux, anses, écharpes, pneus), plan (sol).
3. **Tailles réelles en mètres** (voir la fiche `proportions`). Donne TOUJOURS une taille à chaque pièce
   (`dimensions`, ou `radius` + `height`).
4. **Ordre de construction** : du bas vers le haut, le support avant ce qui est posé dessus. Une pièce sans
   `location` est posée au sol. `on: "Nom"` la pose sur une autre. `stick_to` la colle sur une face (yeux, boutons,
   poignées, fenêtres).
5. **Positions exactes** : `location` = CENTRE de la pièce. Une pièce de hauteur h posée sur le sol a son centre à
   z = h/2 ; posée sur une surface à la hauteur z0, son centre est à z0 + h/2.
6. **Noms clairs en français** et préfixés par l'objet (« Table pied 1 », « Maison toit ») pour pouvoir les
   retoucher ensuite avec un motif (`"Table*"`).
7. **Couleurs et matières** : une couleur par pièce (voir la fiche `materiaux`). Ajoute `bevel` (0.005 à 0.03 m)
   sur les boîtes pour des arêtes adoucies et `smooth: true` sur les sphères/tores.
8. **Vérifie l'aperçu** reçu après chaque modification : tout est-il là ? posé (rien ne flotte, rien n'est
   enfoncé) ? orienté face à la caméra (devant = -Y) ? proportions crédibles ? Corrige avec `blender_edit`
   (`move_by`, `scale_by`, `rotate_by`, `dimensions`).
9. Une scène : un `sol` (recette), l'objet au centre (x = 0, y = 0), et `eclairage_studio` pour un rendu soigné.
10. Enregistre le projet (`blender_file save`) quand c'est terminé.
