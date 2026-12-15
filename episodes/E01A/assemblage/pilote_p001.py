"""E01A — plan pilote P001 (0–5 s d'action + 5–8 s de titre).

Ants suspendue sous le bord de la feuille (décor chantier B, pose chantier A).
Rendu basse déf gratuit pour validation par reno avant toute dépense.

Usage :
  python pilote_p001.py --still apercu.png            # une image de contrôle
  python pilote_p001.py --anim DEBUT FIN              # images DEBUT..FIN (inclus) dans SORTIE/frames
Variables : CHEMIN_A = checkout de la branche du chantier A (pour poses.py / exploratrice.py).
"""
import math
import os
import sys

import bpy
from mathutils import Vector, Euler

ASSETS = "/mnt/project-files/E01A/assets"
SORTIE = "/mnt/project-files/E01A/pilote_P001"
CHEMIN_A = os.environ.get("CHEMIN_A", "/home/user/wt_a")
sys.path.insert(0, os.path.join(CHEMIN_A, "episodes", "E01A", "A_ants"))
sys.path.insert(0, os.path.join(CHEMIN_A, "personnage"))

FPS = 24
FIN_ACTION = 5 * FPS  # 0–5 s : action ; 5–8 s : titre (monté à part)


def construire():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ASSETS, "B_decors", "SET_Feuille.blend"))
    sc = bpy.context.scene
    with bpy.data.libraries.load(os.path.join(ASSETS, "A_ants", "CHR_Ants.blend"), link=False) as (src, dst):
        dst.collections = ["CHR_Ants"]
    sc.collection.children.link(dst.collections[0])
    rig = bpy.data.objects["RIG_Ants"]
    import poses
    poses.pose_p001(rig)
    p1 = bpy.data.objects["PRISE_HAUTE_1"].matrix_world.translation
    p2 = bpy.data.objects["PRISE_HAUTE_2"].matrix_world.translation
    g, d = (p1, p2) if p1.x > p2.x else (p2, p1)  # gauche anatomique = +X
    ecart = poses.placer_p001(rig, g, d)
    print("écart résiduel des prises (H) :", round(ecart, 4))
    return sc, rig


def cle_rot(rig, os_nom, frame, deg):
    b = rig.pose.bones[os_nom]
    b.rotation_mode = "XYZ"
    b.rotation_euler = Euler([math.radians(a) for a in deg])
    b.keyframe_insert("rotation_euler", frame=frame)


def animer(sc, rig):
    """Animation simple et lisible : balancement, jambes qui cherchent un appui,
    mains basses qui tendent vers la branche, clignement, antennes."""
    sc.frame_start, sc.frame_end = 0, FIN_ACTION - 1
    sc.render.fps = FPS
    base = {n: tuple(math.degrees(a) for a in rig.pose.bones[n].rotation_euler)
            for n in ("racine", "cuisse.L", "cuisse.R", "tibia.L", "tibia.R", "antenne1.L", "antenne1.R")}
    for f in range(0, FIN_ACTION, 6):
        t = f / FPS
        s = math.sin(2 * math.pi * t / 2.4)
        r = base["racine"]
        cle_rot(rig, "racine", f, (r[0] + 2.5 * s, r[1] + 4 * s, r[2] + 1.5 * s))
        k = math.sin(2 * math.pi * t / 1.3)
        for cote, ph in (("L", 0), ("R", math.pi)):
            kk = math.sin(2 * math.pi * t / 1.3 + ph)
            c, ti = base["cuisse." + cote], base["tibia." + cote]
            cle_rot(rig, "cuisse." + cote, f, (c[0] - 14 * max(kk, 0), c[1], c[2]))
            cle_rot(rig, "tibia." + cote, f, (ti[0] + 22 * max(kk, 0), ti[1], ti[2]))
            a = base["antenne1." + cote]
            cle_rot(rig, "antenne1." + cote, f, (a[0] + 8 * math.sin(2 * math.pi * t / 0.9 + ph), a[1], a[2]))
    # mains basses : cibles IK qui descendent vers la branche puis remontent (n'atteignent pas)
    for cote in ("L", "R"):
        cib = bpy.data.objects.get(f"cible_main_bas.{cote}") or rig.pose.bones.get(f"cible_main_bas.{cote}")
        if cib is None:
            continue
        p0 = cib.location.copy()
        for f, dz in ((0, 0), (36, -0.06), (60, -0.10), (84, -0.03), (FIN_ACTION - 1, -0.08)):
            cib.location = p0 + Vector((0, 0, dz / rig.scale.z))
            cib.keyframe_insert("location", frame=f)
    # clignement à 2,2 s (paupières)
    for n in ("paupiere.L", "paupiere.R"):
        b = rig.pose.bones.get(n)
        if not b:
            continue
        b.rotation_mode = "XYZ"
        r0 = b.rotation_euler.copy()
        for f, dx in ((50, 0), (53, 35), (56, 0)):
            b.rotation_euler = (r0[0] + math.radians(dx), r0[1], r0[2])
            b.keyframe_insert("rotation_euler", frame=f)


def craquement(sc, rig, cam, debut=4 * FPS + 6):
    """« La feuille craque » (script v5, ~4,3 s) : Ants chute de 0,03 H d'un coup, rebond, caméra secouée."""
    p0 = rig.location.copy()
    for f, dz in ((debut - 1, 0), (debut + 2, -0.035), (debut + 5, -0.022), (debut + 9, -0.03)):
        rig.location = p0 + Vector((0, 0, dz))
        rig.keyframe_insert("location", frame=f)
    rig.location = p0
    c0 = cam.location.copy()
    for i, f in enumerate(range(debut, debut + 10, 2)):
        a = 0.025 * (1 - i / 5)
        cam.location = c0 + Vector((a * (1 if i % 2 else -1), 0, a * 0.6))
        cam.keyframe_insert("location", frame=f)


def camera(sc, rig):
    """Sous la feuille, de trois quarts face : on voit le visage d'Ants levé vers sa prise,
    le dessous de la feuille au-dessus et la branche basse hors de portée en bas."""
    tete = rig.matrix_world @ rig.pose.bones["tete"].head
    cd = bpy.data.cameras.new("CAM_P001_pilote")
    cd.lens = 50
    cd.clip_start = 0.02
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 2.8 * 200 / 40  # même logique « macro » que le chantier B, un peu plus ouvert
    c = bpy.data.objects.new("CAM_P001_pilote", cd)
    sc.collection.objects.link(c)
    cible = tete + Vector((0, 0, -0.25))
    cd.dof.focus_distance = 0  # remplacé par l'objet ci-dessous
    foc = bpy.data.objects.new("CAM_P001_focus", None)
    foc.location = tete
    sc.collection.objects.link(foc)
    cd.dof.focus_object = foc
    for f, pos in ((0, (1.1, -3.6, -1.9)), (FIN_ACTION - 1, (0.9, -3.0, -1.7))):  # léger travelling avant
        c.location = cible + Vector(pos)
        d = cible - c.location
        c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        c.keyframe_insert("location", frame=f)
        c.keyframe_insert("rotation_euler", frame=f)
    sc.camera = c
    sc.frame_set(4 * FPS + 6)
    craquement(sc, rig, c)
    # lumière de face (le décor est en contre-jour) : clé chaude douce depuis la caméra, contre bleuté
    for nom, pos, coul, w, taille in (("CLE_visage", (1.6, -2.2, -1.0), (1.0, 0.86, 0.7), 120, 1.2),
                                      ("REMPLISSAGE", (-1.8, -1.5, -1.6), (0.75, 0.85, 1.0), 35, 2.0)):
        l = bpy.data.lights.new(nom, "AREA")
        l.energy, l.size, l.color = w, taille, coul
        o = bpy.data.objects.new(nom, l)
        o.location = tete + Vector(pos)
        o.rotation_euler = (tete - o.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)


def reglages(sc, res=(640, 360), samples=int(os.environ.get("SAMPLES", 16))):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.use_persistent_data = True  # pas de reconstruction du décor à chaque image


if __name__ == "__main__":
    a = sys.argv[1:]
    sc, rig = construire()
    PLAN = os.environ.get("PLAN", "p001")
    if PLAN == "p002":
        import poses
        animer(sc, rig)  # même balancement jusqu'à 5 s, pour la continuité de position
        poses.pose_p002(rig, f0=8 * FPS, fps=FPS)  # 8–12 s : Mika crie, Ants se reprend
        SORTIE = SORTIE.replace("P001", "P002")
    camera(sc, rig)
    reglages(sc)
    os.makedirs(SORTIE, exist_ok=True)
    if "--still" in a:
        sc.frame_set(int(a[a.index("--still") + 2]) if len(a) > a.index("--still") + 2 else 30)
        sc.render.filepath = a[a.index("--still") + 1]
        bpy.ops.render.render(write_still=True)
    if "--anim" in a:
        i = a.index("--anim")
        sc.frame_start, sc.frame_end = int(a[i + 1]), int(a[i + 2])
        sc.render.filepath = os.path.join(SORTIE if PLAN == "p001" else SORTIE.replace("P001", "P002"), "frames", "f_")
        bpy.ops.render.render(animation=True)
    if "--blend" in a:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SORTIE, "P001_pilote.blend"))
