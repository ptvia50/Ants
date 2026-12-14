"""ANTS E01 – construction de chaque plan (décor, personnages, caméra, animation).
Chaque fonction reçoit la scène et les infos du minutage (images, répliques avec leur image de départ)."""
import bpy, math, os, random
from mathutils import Vector, Euler
import decors as D
from scene import Acteur, lisser_cles

PERSO_ACTEUR = {"ANTS": "Ants", "ZURI": "Zuri", "MIKA": "Mika", "GARDIENNE": "Gardienne"}
PLANS = {}


def plan(*noms):
    def deco(fn):
        for n in noms:
            PLANS[n] = fn
        return fn
    return deco


def construire(nom, sc, info):
    PLANS[nom](sc, info)
    lisser_cles()


def faire_parler(info, acteurs):
    """Anime la bouche de chaque acteur présent sur ses répliques du plan."""
    for r in info["repliques"]:
        a = acteurs.get(PERSO_ACTEUR.get(r["perso"]))
        if a is not None:
            a.parler(r["image"] - info["debut"] + 1, r["fichier"])


def rep(info, perso, k=0):
    """Image de départ (dans le plan) de la k-ième réplique de perso."""
    l = [r for r in info["repliques"] if r["perso"] == perso]
    return (l[k]["image"] - info["debut"] + 1, l[k]["images"]) if len(l) > k else (1, 0)


# ================================================================ SÉQ. 1 – bout de feuille, crépuscule
def set_seq1(sc):
    m = D.mat_feuille_manguier()
    f = D.feuille_manguier("SET_feuille_manguier_hero", L=50, W=11, mat=m, arche=1.5)
    f.location = (0, -38, -D.z_feuille(38))   # la nervure passe par (0, 0, 0) ; la pointe est vers y = +12
    mb = D.mat_feuille_manguier("feuille_fond", vert=(0.018, 0.05, 0.01), part_translu=0.5, translu=(0.5, 0.35, 0.05))
    # couronne de la Cité natale, au loin (floue)
    for k, (c, r, n) in enumerate((((-160, 260, 30), 70, 260), ((150, 330, 10), 90, 300), ((-20, 520, 60), 120, 300))):
        D.bosquet(f"SET_cite_natale_{k}", c, r, n, mb, k, aplati=0.6)
    D.branche("SET_branche", [(0, -140, -14), (0, -90, -6), (0, -44, -1.2)], [2.4, 1.6, 0.6], D.mat_ecorce_manguier())
    # ciel de crépuscule : horizon orange, haut bleu-violet, halo du soleil bas derrière les personnages
    D.monde("SKY_crepuscule", (0.06, 0.07, 0.16), (1.0, 0.36, 0.09), 1.0, halo=(15, 4, (1.0, 0.5, 0.15), 8.0, 24))
    D.soleil(5, 15, 5.0, 2600, 1.0)
    D.lampe("rebond_vert", "AREA", (0, -3, -6), 400, (0.35, 0.7, 0.2), 14, cible=(0, 0, 2))
    D.lampe("face_douce", "AREA", (-8, -14, 6), 300, D.kelvin(4200), 10, cible=(0, 0, 2))
    return f


@plan("1.1", "1.2", "1.3", "1.4")
def seq1(sc, info):
    set_seq1(sc)
    n = info["images"]; p = info["plan"]
    ants = Acteur("Ants", loc=(0, 0, 0), rot_z=180)
    ac = {"Ants": ants}
    ants.vivre(1, n, antennes=(12, 0))
    ants.expression("neutre", 1)
    if p == "1.1":  # plan général, contre-plongée au ras de la feuille, travelling avant lent ; Ants en silhouette au bout
        zc = lambda y: D.z_feuille(y + 38) - D.z_feuille(38) + 0.9
        cam, c = D.camera("CAM_1.1", 24, (0.8, -30, zc(-30)), (0, 0, 2.6), 4.0)
        cam.keyframe_insert("location", frame=1)
        cam.location = (0.6, -24, zc(-24)); cam.keyframe_insert("location", frame=n)
        ants.ailes_pose(1, 0.0)
    elif p == "1.2":  # gros plan de face, à hauteur d'antennes ; elle parle au ciel, ses ailes frémissent
        ants.cle_pos(1, rot_z=0)
        cam, c = D.camera("CAM_1.2", 85, (1.2, -7.5, 2.15), (0, 0, 2.2), 1.2)
        ants.rot("tete", -12, 0, 0, 1)
        f0, nf = rep(info, "ANTS")
        ants.expression("neutre", 1); ants.expression("sourire", f0 + nf + 4)
        for f in range(1, n + 1, 4):
            ants.ailes_pose(f, 0.12 + 0.05 * math.sin(f * 0.9), 0)
    elif p == "1.3":  # deux-shot : Zuri entre par derrière, la taquine ; Ants sourit sans se retourner
        ants.cle_pos(1, rot_z=0)
        zuri = Acteur("Zuri", loc=(1.8, 3.0, 0), rot_z=150)
        ac["Zuri"] = zuri
        zuri.cle_pos(1, loc=(2.2, 5.0, -0.25)); zuri.cle_pos(20, loc=(1.5, 2.0, -0.1))
        zuri.vivre(1, n, antennes=(14, 8), tete=(0, 0, 12))
        zuri.expression("sourire", 1)
        cam, c = D.camera("CAM_1.3", 50, (-1.8, -11.5, 1.9), (0.8, 0.5, 1.9), 2.2)
        f0, nf = rep(info, "ANTS")
        ants.expression("neutre", 1); ants.expression("sourire", f0 + nf + 2)
    else:  # 1.4 de dos, grue montante : elle ouvre ses ailes, le vent les gonfle ; coupe au noir
        cam, c = D.camera("CAM_1.4", 35, (0.5, -9, 1.6), (0, 0, 2.4), 3.0)
        cam.keyframe_insert("location", frame=1); cam.location = (0.5, -9.5, 4.5); cam.keyframe_insert("location", frame=n)
        ants.ailes_pose(1, 0.0); ants.ailes_pose(int(n * 0.45), 1.0, 25); ants.ailes_pose(n, 1.0, 10)
    faire_parler(info, ac)
