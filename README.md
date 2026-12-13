# Fourmis — série animée éducative (Blender en Python)

- `design/exploratrice.py` : personnage principal (fourmi exploratrice) + courte animation de test.
- `design/fourmi.py` : premières pistes de style (A cartoon, B naturaliste, C graphique).

Rendu : `python design/exploratrice.py <dossier> <nb_images> 960 540 16` (module `bpy` 5.3.1, Cycles CPU).

## Personnage principal (v2, riggé)
- `personnage/exploratrice.py` : construit la fourmi exploratrice (géométrie, squelette, expressions, poses).
- `personnage/planches.py <dossier>` : rend comparaison, tour du personnage, expressions, et enregistre `exploratrice.blend`.
- `personnage/exploratrice.blend` : fichier maître à charger dans les épisodes.
  - Mains : déplacer les cibles `cible_main.L/R` (IK). Doigts : os `doigt*`/`pouce*`.
  - Expressions : `exploratrice.expression(rig, "joie" | "sourire" | "neutre" | "surprise" | "triste" | "peur" | "cligne")`.
