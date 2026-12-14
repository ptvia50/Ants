"""Génère toutes les répliques de E01 avec les voix de référence et écrit leur durée."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "voix"))
from voix import dire
from dialogues import DIALOGUES
SORTIE = sys.argv[1]
os.makedirs(SORTIE, exist_ok=True)
info = []
for i, (plan, perso, texte, opt) in enumerate(DIALOGUES):
    f = os.path.join(SORTIE, f"{i:02d}_{plan}_{perso}.wav")
    d = dire(perso, texte, f, reverb=opt.get("reverb", False))
    info.append(dict(i=i, plan=plan, perso=perso, texte=texte, fichier=f, duree=round(d, 2), **opt))
    print(f"{plan:5} {perso:10} {d:5.2f}s {texte[:50]}")
json.dump(info, open(os.path.join(SORTIE, "repliques.json"), "w"), ensure_ascii=False, indent=1)
