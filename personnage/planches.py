"""Rend les planches de validation du personnage (comparaison, tour, expressions) et enregistre le .blend."""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exploratrice as X

out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else sys.argv[1]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
p, rig = X.construire()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "exploratrice.blend"), compress=True)
X.studio(sc, "ref", (720, 900, 32))
cam, cible = sc.camera, bpy.data.objects["cible_cam"]
VUES = {"ref": ((-1.2, -6.6, 0.95), (0, 0, 1.38), 78), "visage": ((-0.5, -3.2, 2.0), (0.02, 0, 2.05), 85),
        "face": ((0, -6.8, 1.3), (0, 0, 1.38), 75), "profil": ((6.8, -0.3, 1.3), (0, 0, 1.38), 75),
        "dos": ((1.5, 6.6, 1.4), (0, 0, 1.38), 75), "gros_plan": ((-0.2, -2.6, 2.05), (0.03, 0, 2.03), 85)}


def rendu(nom, vue, res):
    loc, tgt, lens = VUES[vue]
    cam.location = loc; cible.location = tgt; cam.data.lens = lens
    import math
    bpy.data.objects["cyclo"].rotation_euler = (0, 0, math.atan2(loc[0], -loc[1]))
    sc.render.resolution_x, sc.render.resolution_y = res[0], res[1]; sc.cycles.samples = res[2]
    sc.render.filepath = os.path.join(out, nom + ".png")
    bpy.ops.render.render(write_still=True)


etapes = sys.argv[sys.argv.index("--") + 2:] if "--" in sys.argv else []
if not etapes or "ref" in etapes:
    rendu("ref", "ref", (720, 900, 32)); rendu("visage", "visage", (720, 900, 32))
if not etapes or "tour" in etapes:
    for v in ("face", "profil", "dos"):
        rendu("tour_" + v, v, (420, 525, 16))
if not etapes or "expr" in etapes:
    for e in ("joie", "sourire", "neutre", "surprise", "triste", "peur", "cligne", "joie"):
        X.expression(rig, e)
        rendu("expr_" + e, "gros_plan", (400, 400, 16))
