"""Aperçus basse définition des personnages secondaires (contrôle interne, en H).

  python apercu.py --sortie DOSSIER --noms Zuri Gardienne ... [--vue face|dos|trois_quarts] [--res 640 480 12] [--ouvertes]
  python apercu.py --alignement DOSSIER_BLENDS --sortie image.png   # alignement des fichiers maîtres, côte à côte
"""
import bpy, math, os, sys
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import secondaires as S
import costumes as C
from fiches import FICHES


def studio(sc, cible, distance, vue="face", res=(640, 480, 12), focale=70):
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.73, 0.65, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.5
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    sol = bpy.context.object; m = bpy.data.materials.new("sol"); m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.58, 0.48, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    sol.data.materials.append(m)
    pivot = bpy.data.objects.new("pivot", None); sc.collection.objects.link(pivot); pivot.location = cible
    ang = {"face": 0, "trois_quarts": -35, "dos": 180, "profil": 90, "visage": -15}[vue]
    for nom, loc, e, t, c in (("cle", (-3, -4.5, 5), 900, 4, (1, 0.9, 0.78)), ("remp", (4, -3, 1.5), 260, 4, (0.85, 0.92, 1)),
                              ("contre", (2.5, 4, 3.5), 700, 2, (1, 0.85, 0.65)), ("contre2", (-3, 3.5, 3), 400, 2, (1, 0.92, 0.8))):
        ld = bpy.data.lights.new(nom, "AREA"); ld.energy = e * distance ** 2 / 44; ld.size = t
        lo = bpy.data.objects.new(nom, ld); sc.collection.objects.link(lo)
        lo.location = Vector(loc) * distance / 6.6 + Vector(cible) * 0
        lo.constraints.new("TRACK_TO").target = pivot
    cd = bpy.data.cameras.new("cam"); cd.lens = focale
    cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam)
    a = math.radians(ang)
    cam.location = Vector(cible) + Vector((math.sin(a) * distance, -math.cos(a) * distance, distance * 0.08))
    cam.constraints.new("TRACK_TO").target = pivot
    sc.camera = cam
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = res[2]
    sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.exposure = -0.4
    sc.render.resolution_x, sc.render.resolution_y = res[0], res[1]


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    o = {"noms": []}
    i = 0
    while i < len(a):
        if a[i] == "--noms":
            i += 1
            while i < len(a) and not a[i].startswith("--"):
                o["noms"].append(a[i]); i += 1
        elif a[i] == "--res":
            o["res"] = tuple(int(x) for x in a[i + 1:i + 4]); i += 4
        elif a[i] == "--ouvertes":
            o["ouvertes"] = True; i += 1
        else:
            o[a[i].lstrip("-")] = a[i + 1]; i += 2
    return o


def principal():
    o = args()
    res = o.get("res", (640, 480, 12))
    if "alignement" in o:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        x = 0.0
        noms = o["noms"] or [n for n in FICHES if n != "Ouvriere"]
        for nom in noms:
            chemin = os.path.join(o["alignement"], "CHR_" + nom, "CHR_%s.blend" % nom)
            with bpy.data.libraries.load(chemin) as (src, dst):
                dst.collections = ["CHR_" + nom]
            coll = dst.collections[0]; sc.collection.children.link(coll)
            rig = [ob for ob in coll.objects if ob.type == "ARMATURE"][0]
            rig.location.x = x; x += 1.25
        studio(sc, (x / 2 - 0.62, 0, 0.7), x * 1.5, o.get("vue", "face"), res, focale=50)
    else:
        nom = o["noms"][0]
        rig, coll, source = S.construire(nom, pose_ailes="ouvertes" if o.get("ouvertes") else "repliees")
        h = FICHES[nom]["hauteur"]
        if o.get("vue") == "visage":
            studio(bpy.context.scene, (0, 0, h * 0.8), h * 1.3, "visage", res)
        else:
            studio(bpy.context.scene, (0, 0, h * 0.55), h * 3.4, o.get("vue", "face"), res)
    sc = bpy.context.scene
    sc.render.filepath = os.path.abspath(o["sortie"])
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    principal()
