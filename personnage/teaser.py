"""Teaser de 5 s (120 images à 24 i/s) : l'exploratrice regarde au loin, cligne des yeux,
se tourne vers la caméra, fait un salut joyeux de la main, puis un clin d'œil. Fond neutre.

Usage : python teaser.py -- dossier_sortie [debut fin] [--res L H S]
Les images sont écrites en PNG (f_0001.png ...) ; assemblage MP4 avec ffmpeg.
"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exploratrice as X
from mathutils import Vector, Euler, Matrix

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
res = (1280, 720, 32)
if "--res" in a:
    i = a.index("--res"); res = tuple(int(x) for x in a[i + 1:i + 4]); a = a[:i] + a[i + 4:]
out = a[0]
if len(a) > 1 and "," in a[1]:
    IMAGES = [int(x) for x in a[1].split(",")]
else:
    IMAGES = list(range(int(a[1]) if len(a) > 1 else 1, (int(a[2]) if len(a) > 2 else 120) + 1))
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
X.COUL.update(fond_haut=(0.13, 0.13, 0.135), fond_milieu=(0.34, 0.32, 0.3), fond_bas=(0.36, 0.33, 0.3))
p, rig = X.construire()
X.studio(sc, "ref", res)
sc.render.fps = 24; sc.frame_start, sc.frame_end = 1, 120
sc.render.use_motion_blur = os.environ.get("FLOU", "0") == "1"; sc.render.motion_blur_shutter = 0.4
sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2; sc.cycles.transmission_bounces = 4
sc.cycles.adaptive_threshold = 0.02; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False

P = rig.pose.bones
coupe = bpy.data.objects["bouche_coupe"]
OBJ = {n: bpy.data.objects.get(n) for n in ("dents", "langue", "reflet.L", "reflet.R")}


def kpb(nom, f, rot=True, loc=False):
    if rot:
        P[nom].keyframe_insert("rotation_quaternion", frame=f)
    if loc:
        P[nom].keyframe_insert("location", frame=f)


def expr(f, nom, clin=None):
    """Pose une expression complète et la fixe à l'image f (clin = 'L'/'R' : un seul oeil fermé)."""
    X.expression(rig, nom, coupe)
    if clin:
        P["paupiere." + clin].rotation_quaternion = Euler((0, math.radians(-28), 0)).to_quaternion()
        P["paupiere_inf." + clin].rotation_quaternion = Euler((0, math.radians(-12), 0)).to_quaternion()
        OBJ["reflet." + clin].scale = Vector(OBJ["reflet." + clin]["echelle"]) * 0.001
    for kb in coupe.data.shape_keys.key_blocks[1:]:
        kb.keyframe_insert("value", frame=f)
    for c in ("L", "R"):
        for n in ("paupiere.", "paupiere_inf.", "oeil.", "sourcil."):
            kpb(n + c, f, loc=(n == "sourcil."))
    for o in OBJ.values():
        if o:
            o.keyframe_insert("scale", frame=f)


def regard(f, gx, gz):
    for c, s in (("L", 1), ("R", -1)):
        b = rig.data.bones["oeil." + c]
        f0 = (b.tail_local - b.head_local).normalized()
        X.rot_monde(rig, "oeil." + c, f0.rotation_difference(Vector((gx - 0.035 * s, -1.0, gz)).normalized()).to_matrix())
        kpb("oeil." + c, f)


def tete(f, cou, t):
    X.rot_monde(rig, "cou", X.E(*cou)); X.rot_monde(rig, "tete", X.E(*t))
    kpb("cou", f); kpb("tete", f)


def main_g(f, poignet, d, n, doigts=8, pouce=10, etal=0.0):
    X.orienter_main(rig, "L", poignet, d, n)
    e = bpy.data.objects["cible_main.L"]; e.rotation_mode = "QUATERNION"
    e.rotation_quaternion = e.matrix_world.to_quaternion()
    e.keyframe_insert("location", frame=f); e.keyframe_insert("rotation_quaternion", frame=f)
    X.courber_doigts(rig, "L", doigts, pouce, etal)
    for i in range(X.Perso.N_DOIGTS):
        for k in (1, 2, 3):
            kpb(f"doigt{i}_{k}.L", f)
    kpb("pouce_1.L", f); kpb("pouce_2.L", f)


VISIERE = ((0.47, -0.37, 2.18), (-0.92, -0.35, 0.08), (0.05, 0.25, -1))

# ---------------------------------------------------------------- 0-1 s : regard au loin, visière
expr(1, "joie"); regard(1, 0.3, 0.14)
tete(1, (-3, 3, -4), (-9, 11, 0))
main_g(1, *VISIERE)
regard(14, 0.12, 0.12)  # elle scrute l'horizon
# ---------------------------------------------------------------- clignement
expr(20, "joie"); regard(20, 0.12, 0.12)
expr(23, "cligne"); regard(23, 0.12, 0.12)
expr(26, "joie"); regard(26, 0.0, 0.0)
# ---------------------------------------------------------------- 1,1-1,8 s : elle remarque la caméra
tete(26, (-3, 3, -4), (-9, 11, 0))
main_g(26, *VISIERE)
expr(34, "surprise"); regard(34, -0.05, -0.02)
tete(38, (0, 2, -14), (2, 6, -18))
# ---------------------------------------------------------------- 1,8-3,7 s : grand sourire et salut de la main
expr(44, "joie"); regard(44, -0.06, -0.04)
SALUT = [((0.66, -0.42, 2.05), (0.15, -0.1, 1)), ((0.72, -0.4, 2.07), (0.45, -0.1, 0.9))]
for k, f in enumerate(range(42, 92, 8)):
    (pw, dd) = SALUT[k % 2]
    main_g(f, pw, dd, (0.0, -1.0, 0.1), doigts=4, pouce=-10, etal=7)
tete(52, (0, 2, -14), (1, 9, -18))
tete(64, (0, 2, -14), (3, 3, -18))
tete(78, (0, 2, -14), (1, 9, -18))
expr(84, "joie"); regard(84, -0.06, -0.04)
# ---------------------------------------------------------------- 3,9-5 s : clin d'oeil complice
main_g(96, (0.6, -0.36, 1.95), (0.3, -0.2, 0.9), (0.0, -1.0, 0.1), doigts=20, pouce=10, etal=4)
expr(92, "sourire"); regard(92, -0.06, -0.04)
expr(97, "sourire", clin="R"); regard(97, -0.06, -0.04)
expr(108, "sourire", clin="R"); regard(108, -0.06, -0.04)
expr(112, "sourire"); regard(112, -0.06, -0.04)
tete(98, (0, 2, -14), (0, 13, -18))
tete(120, (0, 2, -14), (1, 11, -17))

# ---------------------------------------------------------------- vie secondaire : respiration, rebond, antennes, cape
for f in range(1, 121, 4):
    t = (f - 1) / 24.0
    X.rot_monde(rig, "colonne", X.E(1.2 * math.sin(2 * math.pi * t / 2.2), -2, -4)); kpb("colonne", f)
    joie = 1.0 if 44 <= f <= 96 else 0.25
    P["racine"].location = (0, 0, 0.012 * joie * abs(math.sin(2 * math.pi * t * 1.5))); kpb("racine", f, rot=False, loc=True)
    for c, s in (("L", 1), ("R", -1)):
        ph = 2 * math.pi * (t * (1.3 if joie > 0.5 else 0.8)) + (0.6 if s > 0 else 0)
        X.rot_monde(rig, "antenne1." + c, X.E(4 * math.sin(ph), -6 * s + 4 + 3 * math.sin(ph + 0.4), 0)); kpb("antenne1." + c, f)
        X.rot_monde(rig, "antenne2." + c, X.E(10 * math.sin(ph - 0.9), 8 * math.sin(ph - 1.2) * s, 0)); kpb("antenne2." + c, f)
    X.rot_monde(rig, "cape", X.E(-8 + 3 * math.sin(2 * math.pi * t / 1.7), -26 + 4 * math.sin(2 * math.pi * t / 2.3 + 1), -18))
    kpb("cape", f)

# ---------------------------------------------------------------- caméra : léger travelling avant en arc
cam = sc.camera; cib = bpy.data.objects["cible_cam"]
for f, loc, tgt, lens in ((1, (-1.5, -7.6, 1.3), (-0.15, 0, 1.36), 50), (40, (-1.3, -7.0, 1.4), (-0.05, 0, 1.45), 52),
                          (120, (-0.6, -5.6, 1.8), (0.06, 0, 1.78), 58)):
    cam.location = loc; cib.location = tgt; cam.data.lens = lens
    cam.keyframe_insert("location", frame=f); cib.keyframe_insert("location", frame=f); cam.data.keyframe_insert("lens", frame=f)
net = bpy.data.objects["mise_au_point"]; net.location = (0.05, -0.35, 1.9)
cam.data.dof.aperture_fstop = 4.0
bpy.data.objects["cyclo"].rotation_euler = (0, 0, math.atan2(-1.0, 6.0))
def courbes(act):
    fcs = list(getattr(act, "fcurves", []) or [])
    for ly in getattr(act, "layers", []):
        for st in ly.strips:
            for cb in st.channelbags:
                fcs += list(cb.fcurves)
    return fcs


# interpolations douces (ease) partout, sauf les bascules dents/reflets
for o in list(bpy.data.objects) + [coupe.data.shape_keys, cam.data]:
    ad = getattr(o, "animation_data", None)
    if ad and ad.action:
        for fc in courbes(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"; kp.easing = "AUTO"
                if fc.data_path == "scale":
                    kp.interpolation = "CONSTANT"

if "--blend" in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "teaser.blend"), compress=True)
for f in IMAGES:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, "f_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
