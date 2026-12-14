"""Aperçu rapide d'un personnage : python apercu_chr.py CHR.blend sortie.png [ailes] [vue]"""
import bpy, sys, os, math
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI); sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
import exploratrice as X, cast
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
sc = bpy.context.scene
rig = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
if len(a) > 2 and "aile1.L" in rig.pose.bones:
    cast.ailes_pose(rig, a[2])
X.studio(sc, a[3] if len(a) > 3 else "ref", (640, 640, 12))
sc.render.filepath = os.path.abspath(a[1]); bpy.ops.render.render(write_still=True)
