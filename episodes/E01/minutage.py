"""Calcule le minutage final des plans de E01 à partir du découpage (CSV) et des durées réelles des voix.
- Un plan avec répliques est allongé si les voix ne tiennent pas (début 0,5 s, 0,35 s entre répliques, 0,6 s de fin).
- Les plans sans réplique absorbent la différence, au prorata, pour garder 300 s pile.
Sortie : minutage.json (plans avec début/fin en images, et répliques avec image de départ)."""
import csv, json, sys
FPS = 24
TOTAL = 300 * FPS
csv_path, rep_path, out = sys.argv[1:4]
plans = list(csv.DictReader(open(csv_path, encoding="utf-8")))
reps = json.load(open(rep_path))
for p in plans:
    p["duree"] = float(p["duree_s"])
    p["reps"] = [r for r in reps if r["plan"] == p["plan"]]
    t = 0.0
    for k, r in enumerate(p["reps"]):
        t += r.get("pause_avant", 0.5 if k == 0 else 0.35)
        r["t"] = t
        t += r["duree"]
    p["besoin"] = t + 0.6 if p["reps"] else 0
    p["libre"] = not p["reps"] and p["plan"] not in ("0.1",)  # le carton titre garde sa durée
for p in plans:
    p["duree"] = max(p["duree"], p["besoin"])
exces = sum(p["duree"] for p in plans) - 300
libres = [p for p in plans if p["libre"]]
tot_libre = sum(p["duree"] for p in libres)
for p in libres:
    p["duree"] = max(2.0, p["duree"] - exces * p["duree"] / tot_libre)
# arrondi en images et correction finale sur le plus long plan libre
f = 0
res = []
for p in plans:
    n = round(p["duree"] * FPS)
    res.append(dict(plan=p["plan"], sequence=p["sequence"], debut=f, images=n, valeur=p["valeur"], focale=float(p["focale_mm"] or 0),
                    mouvement=p["mouvement"], action=p["action"],
                    repliques=[dict(perso=r["perso"], texte=r["texte"], fichier=r["fichier"], image=f + round(r["t"] * FPS), images=round(r["duree"] * FPS)) for r in p["reps"]]))
    f += n
diff = TOTAL - f
lp = max((r for r in res if not r["repliques"] and r["plan"] != "0.1"), key=lambda r: r["images"])
lp["images"] += diff
f = 0
for r in res:
    d = r["debut"]; r["debut"] = f
    for q in r["repliques"]: q["image"] += f - d
    f += r["images"]
assert f == TOTAL, f
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
for r, p in zip(res, plans):
    print(f'{r["plan"]:5} {float(p["duree_s"]):5.1f} -> {r["images"]/FPS:5.2f}s  {"*" if r["repliques"] else ""}')
print("total", f / FPS)
