"""Poses d'Ants pour E01A. S'appliquent au personnage livré (CHR_Ants.blend, RIG_Ants à l'échelle H = 1).

Les coordonnées ci-dessous sont dans le repère du modèle (H = 2,42 unités, pieds à Z = 0, -Y = avant) :
elles sont converties par la matrice du rig, donc la pose suit le rig où qu'il soit placé.

Usage (apercu) :  python poses.py --blend CHR_Ants.blend --pose p001 --apercu sortie.png
"""
import bpy, sys, os, math
from mathutils import Vector, Matrix

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
import exploratrice as X


def _rig():
    return next(o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith(("RIG_", "Exploratrice")))


def main_locale(rig, cote, poignet, d, n, paire=""):
    """orienter_main avec des coordonnées dans le repère du modèle."""
    Mw = rig.matrix_world; R = Mw.to_3x3().normalized()
    X.orienter_main(rig, cote, Mw @ Vector(poignet), R @ Vector(d), R @ Vector(n), paire=paire)


def pole_local(rig, nom, p):
    o = bpy.data.objects[nom]
    o.matrix_world = Matrix.Translation(rig.matrix_world @ Vector(p))


PRISES_P001 = ((0.41, -0.56, 2.36), (-0.41, -0.56, 2.36))  # paumes sur le bord de la feuille (repère modèle)


def pose_p001(rig=None):
    """P001 (accroche) : Ants suspendue sous le bord de la feuille. Deux mains hautes agrippent le bord
    (prises écartées de 0,34 H, devant le bord du chapeau), deux mains basses tendues vers la branche 1,40 H plus bas,
    jambes pendantes, bâton au dos qui pend, regard vers le haut, expression de peur."""
    rig = rig or _rig()
    X.baton_au_dos(rig)
    rot = X.rot_monde
    # dégagement sous le limbe (retour assemblage 15/12) : buste et tête basculés en arrière (+Y),
    # chapeau rabattu vers la nuque, les doigts restent par-dessus le bord
    rot(rig, "colonne", X.E(-9, 0, 0))
    rot(rig, "cou", X.E(-8, 0, 0))
    rot(rig, "tete", X.E(-22, 0, 0))  # lève les yeux vers la prise
    rot(rig, "chapeau", X.E(-16, 0, 0)); rig.pose.bones["chapeau"].location = (0, 0.0, -0.02)
    for cote, s in (("L", 1), ("R", -1)):
        # mains hautes : bord de feuille, doigts par-dessus, pouce dessous (prise « bord de feuille » DA)
        p = Vector(PRISES_P001[0 if s > 0 else 1])
        pole_local(rig, f"pole_coude.{cote}", (0.95 * s, -0.2, 1.75))
        main_locale(rig, cote, p - Vector((0.03 * s, -0.05, 0.13)), (-0.15 * s, -0.25, 0.95), (0.0, 1.0, 0.15))
        X.courber_doigts(rig, cote, 55, 35, etalement=6)
        # mains basses : tendues vers la branche, doigts écartés
        # mains basses : bien écartées vers l'extérieur et vers l'avant (-Y), doigts grands ouverts vers la branche
        pole_local(rig, f"pole_coude_bas.{cote}", (1.1 * s, 0.3, 1.2))
        main_locale(rig, cote, (0.64 * s, -0.55, 0.86), (0.45 * s, -0.45, -0.8), (-0.2 * s, -0.95, 0.25), paire="_bas")
        X.courber_doigts(rig, cote, 4, -5, etalement=24, paire="_bas")
        # jambes qui pendent, pointes de pied vers le bas, légèrement décalées
        rot(rig, "cuisse." + cote, X.E(-22 if s > 0 else 4, 0, 4 * s))  # une jambe repliée, l'autre pend
        rot(rig, "tibia." + cote, X.E(38 if s > 0 else 6, 0, 0))
        rot(rig, "pied." + cote, X.E(-50 if s > 0 else -40, 0, 0))
        rot(rig, "antenne1." + cote, X.E(-12, 6 * s, 0))
        rot(rig, "antenne2." + cote, X.E(-10, 0, 0))
    rot(rig, "cape", X.E(4, 0, 0))
    rot(rig, "racine", X.E(0, 4, 0))  # léger balancement
    X.expression(rig, "peur")
    bpy.context.view_layer.update()
    return rig


def placer_p001(rig, prise_gauche, prise_droite):
    """Place RIG_Ants (sans le tourner) pour que le milieu de ses deux prises tombe au milieu des prises du décor
    (coordonnées monde, par ex. BLD-12 grips après transformation). Retourne l'écart résiduel en H."""
    bpy.context.view_layer.update()
    Mw = rig.matrix_world
    mil_modele = Mw @ ((Vector(PRISES_P001[0]) + Vector(PRISES_P001[1])) / 2)
    mil_decor = (Vector(prise_gauche) + Vector(prise_droite)) / 2
    rig.location += mil_decor - mil_modele
    bpy.context.view_layer.update()
    ecart_modele = (Mw.to_3x3() @ (Vector(PRISES_P001[0]) - Vector(PRISES_P001[1]))).length
    return abs(ecart_modele - (Vector(prise_gauche) - Vector(prise_droite)).length)


# ---------------------------------------------------------------- animation : clés
def cle(rig, f):
    """Fixe l'état complet du personnage à l'image f : os, contrôleurs (cibles IK, pôles), bouche, dents, reflets."""
    bpy.context.view_layer.update()
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
    for o in bpy.data.objects:
        if o.name.startswith(("cible_main", "pole_coude")):
            mw = o.matrix_world.copy(); o.rotation_mode = "QUATERNION"; o.matrix_world = mw
            o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
        elif o.name in ("dents", "langue", "reflet.L", "reflet.R"):
            o.keyframe_insert("scale", frame=f)
    for kb in bpy.data.objects["bouche_coupe"].data.shape_keys.key_blocks[1:]:
        kb.keyframe_insert("value", frame=f)
    rig.pose.bones["baton"].constraints["en_main"].keyframe_insert("influence", frame=f)


def regard(rig, gx, gz):
    for c, s in (("L", 1), ("R", -1)):
        b = rig.data.bones["oeil." + c]
        f0 = (b.tail_local - b.head_local).normalized()
        X.rot_monde(rig, "oeil." + c, f0.rotation_difference(Vector((gx - 0.035 * s, -1.0, gz)).normalized()).to_matrix())


def pose_p002(rig=None, f0=193, fps=24):
    """P002, 8–12 s (images f0 = 8 s … f0 + 4 s) : même accroche que P001. Mika crie hors champ « Ne lâche rien ! »
    (en bas, côté −X / −Z) : Ants tourne la tête vers elle, passe de la peur à un air décidé et complice,
    resserre ses mains hautes (petit regrip) et fait un petit geste de la main basse droite vers Mika.
    La suite (12–20 s) est sans Ants. Les clés sont posées ; l'assemblage n'a qu'à régler l'image de début."""
    rig = rig or _rig()
    T = lambda s: f0 + round(s * fps)
    rot = X.rot_monde
    pose_p001(rig); cle(rig, T(0)); cle(rig, T(0.6))  # tenue : elle encaisse le cri
    # 8,9 s : la tête part vers Mika (anticipation : un léger recul)
    rot(rig, "tete", X.E(-25, 0, 6)); cle(rig, T(0.9))
    # 9,5 s : tête tournée et penchée vers Mika, yeux sur elle, encore inquiète
    rot(rig, "cou", X.E(-4, 0, -12)); rot(rig, "tete", X.E(-6, 4, -30))
    X.expression(rig, "surprise"); regard(rig, -0.55, -0.35); cle(rig, T(1.5))
    # 10 s : air décidé, complice ; regrip des mains hautes (les doigts s'ouvrent un peu puis se recourbent)
    X.expression(rig, "decidee"); regard(rig, -0.5, -0.3)
    for c in ("L", "R"):
        X.courber_doigts(rig, c, 40, 25, etalement=6)
    cle(rig, T(1.85))
    for c in ("L", "R"):
        X.courber_doigts(rig, c, 72, 45, etalement=4)
    rot(rig, "colonne", X.E(-11, 0, -3)); cle(rig, T(2.15))
    # 10,6–11,4 s : main basse droite vers Mika, petit geste (doigts ouverts puis pouce levé)
    pole_local(rig, "pole_coude_bas.R", (-1.2, 0.2, 1.0))
    main_locale(rig, "R", (-0.82, -0.62, 0.95), (-0.7, -0.4, -0.45), (0.1, -0.9, -0.4), paire="_bas")
    X.courber_doigts(rig, "R", 10, 0, etalement=20, paire="_bas"); cle(rig, T(2.6))
    X.courber_doigts(rig, "R", 70, -25, etalement=0, paire="_bas"); cle(rig, T(3.0))  # poing, pouce levé
    rot(rig, "tete", X.E(-4, 6, -28)); cle(rig, T(3.4))  # petit hochement complice
    rot(rig, "tete", X.E(-7, 4, -30)); cle(rig, T(4.0))
    sc = bpy.context.scene; sc.render.fps = fps
    sc.frame_start, sc.frame_end = T(0), T(4.0)
    return rig


POSES = {"p001": pose_p001, "p002": pose_p002}


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    bpy.ops.wm.open_mainfile(filepath=a[a.index("--blend") + 1])
    rig = POSES[a[a.index("--pose") + 1]]()
    if "--image" in a:
        bpy.context.scene.frame_set(int(a[a.index("--image") + 1]))
    if "--apercu" in a:
        sys.path.insert(0, ICI)
        import livrer
        bpy.data.objects.new  # noqa
        # bord de feuille témoin (plaque verte) au niveau des prises, pour juger la pose
        Mw = rig.matrix_world
        bpy.ops.mesh.primitive_cube_add(size=1)
        b = bpy.context.object; b.name = "temoin_feuille"
        b.scale = (0.8, 0.5, 0.006); b.location = Mw @ Vector((0, 0.02, 2.42))  # bord avant en y ≈ -0,58 (modèle)
        m = bpy.data.materials.new("temoin"); m.diffuse_color = (0.1, 0.4, 0.05, 1); b.data.materials.append(m)
        livrer.apercu(a[a.index("--apercu") + 1], vue=a[a.index("--vue") + 1] if "--vue" in a else "trois_quarts")
