"""Construit les décors d'E01A, enregistre les .blend et rend des aperçus.

Usage :
  bl/bin/python construire.py feuille [--nuit] [--qualite apercu|final] [--cams P001,P002] [--sortie DOSSIER]
  bl/bin/python construire.py nid [--cams P003,P004,P005,P006,EXT] ...
Sans --cams : toutes les caméras du décor. --gabarits : silhouettes de 1 H (contrôle d'échelle) dans les aperçus.
"""
import sys, os, argparse, time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bpy
from mathutils import Vector
import commun
from commun import scene_vide, reglages_rendu, rendre, collection, ranger

ap = argparse.ArgumentParser()
ap.add_argument("decor", choices=["feuille", "nid"])
ap.add_argument("--nuit", action="store_true")
ap.add_argument("--qualite", default="apercu")
ap.add_argument("--cams", default="")
ap.add_argument("--sortie", default="/mnt/project-files/E01A/assets/B_decors")
ap.add_argument("--gabarits", action="store_true")
ap.add_argument("--pas_de_rendu", action="store_true")
ap.add_argument("--res", default="640x360")
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])

t0 = time.time()
sc = scene_vide()
res = tuple(int(x) for x in a.res.split("x"))
reglages_rendu(sc, a.qualite, res)


def gabarit(nom, pied, coll, hauteur=1.0, pend=False):
    """Silhouette grise de contrôle : hauteur 1 H (corps) ; pend=True : suspendue par les mains au point donné."""
    import bmesh
    from outils import sphere, materiau
    m = bpy.data.materials.get("gabarit") or materiau("gabarit", (0.5, 0.25, 0.12), 0.5)
    p = Vector(pied)
    if pend:
        p = p - Vector((0, 0, hauteur * 1.25))
    obs = [sphere(nom + "_corps", p + Vector((0, 0, 0.5 * hauteur)), (0.16, 0.16, 0.32), m),
           sphere(nom + "_tete", p + Vector((0, 0, 0.88 * hauteur)), (0.14, 0.14, 0.13), m),
           sphere(nom + "_gastre", p + Vector((0, 0.08, 0.28 * hauteur)), (0.15, 0.17, 0.2), m)]
    for o in obs:
        ranger(o, coll)


if a.decor == "feuille":
    import set_feuille as S
    nom = "SET_Feuille"
    racine, cams, lum = S.construire(sc, "nuit" if a.nuit else "jour")
    if a.gabarits:
        cg = collection("GABARITS")
        gabarit("GAB_Ants", (0, 0.12, 0), cg, pend=True)
else:
    import set_nid as S
    nom = "SET_Nid"
    racine, cams, lum = S.construire(sc)
    if a.gabarits:
        cg = collection("GABARITS")
        for k, (x, z) in enumerate(commun.COTES["BLD13"]["princess_feet_XZ"]):
            gabarit(f"GAB_P{k}", (x, 0.2, z), cg, hauteur=1.35)
        for k, p in enumerate(S.POINTS_PISTE):
            gabarit(f"GAB_S{k}", p, cg, hauteur=1.35)
print(f"construit en {time.time() - t0:.1f} s", flush=True)

os.makedirs(a.sortie, exist_ok=True)
suffixe = "_nuit" if a.nuit else ""
if not a.gabarits:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(a.sortie, f"{nom}{suffixe}.blend"), compress=True)
if not a.pas_de_rendu:
    choix = [c for c in a.cams.split(",") if c] or list(cams)
    for c in choix:
        t = time.time()
        if hasattr(S, "regler_visibilite"):
            S.regler_visibilite(cams[c])
        rendre(sc, cams[c], os.path.join(a.sortie, "apercus", f"{nom}{suffixe}_{c}.png"))
        print(f"rendu {c} en {time.time() - t:.1f} s", flush=True)
