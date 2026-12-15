# Chantier A — Ants à 4 bras (E01A)

Code : `personnage/exploratrice.py` (modèle), `episodes/E01A/A_ants/livrer.py` (livraison à l'échelle H = 1).
Livraison : `/mnt/project-files/E01A/assets/A_ants/` → `CHR_Ants.blend`, `CHR_Fourmi_nue.blend` + aperçus.

## Échelle
Modèle construit à H = 2,42 unités ; livré avec `RIG_<Nom>.scale = 1/2,42`, pieds à Z = 0, -Y = avant.
Cibles IK et pôles sont enfants de `RIG_<Nom>` : déplacer ou tourner le rig emporte tout.

## Os (noms figés)
- Tronc : racine, bassin, colonne, cou, tete, gastre, cape, sacoche, chapeau.
- Jambes : cuisse.L/R, tibia.L/R, pied.L/R.
- Bras haut (noms v8) : epaule.L, bras.L, avantbras.L, main.L, doigt{0..2}_{1..3}.L, pouce_{1,2}.L.
- Bras bas (80 %) : epaule_bas.L, bras_bas.L, avantbras_bas.L, main_bas.L, doigt{0..2}_{1..3}_bas.L, pouce_{1,2}_bas.L.
- doigt0 = index (côté pouce), doigt1 = majeur, doigt2 = annulaire. 3 doigts + pouce partout.
- Contrôleurs : cible_main.L, cible_main_bas.L (IK, rotation de la main), pole_coude.L, pole_coude_bas.L.
- Visage : oeil, paupiere, paupiere_inf, sourcil (.L/R), antenne1/2.L/R ; bouche = clés de forme de `bouche_coupe`.
- Bâton (Ants) : os `baton` guidé par 2 contraintes COPY_TRANSFORMS : `au_dos` (os baton_dos, fils de colonne)
  et `en_main` (os baton_main.L/R, fils de main.L/R). Influence de `en_main` : 0 = au dos, 1 = en main (animable).
  Les attaches du dos se cachent seules quand le bâton est en main.

## Fonctions utiles (exploratrice.py)
- `construire(costume=True|False, pose="reference"|"neutre"|None)`.
- `orienter_main(rig, cote, poignet, d, n, paire="" | "_bas")`, `courber_doigts(rig, cote, deg, pouce, etalement, paire=...)`.
- `expression(rig, nom)` : joie, neutre, sourire, surprise, triste, peur, cligne.
- `baton_au_dos(rig)`, `baton_en_main(rig, "R")`.
Attention : ces fonctions prennent des positions en unités du modèle (H = 2,42) quand le rig n'est pas encore mis à l'échelle.

## Cotes DA appliquées
BLD-11 : pivots haut/bas, paire basse 80 %. BLD-03 : boucle bois 0,090 × 0,062 H, sangle 0,032 H, goutte 0,038 × 0,052 H
#F2D3A6, bâton 0,82 H au dos, aucun métal (chevilles de bois sur la sacoche). Bottines : Ants seulement.
