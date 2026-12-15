"""Personnage principal : la fourmi exploratrice (d'après l'image de référence de reno).

Construit un modèle complet et riggé :
  - géométrie (tête sculptée, visage, corps, gants, bottes, accessoires en feuilles),
  - squelette (os) avec cibles IK pour les mains, doigts, antennes, yeux, paupières, sourcils, cape,
  - expressions (bouche à clés de forme + paupières + sourcils + regard),
  - poses (dont la pose de la référence).
Le résultat est enregistré dans exploratrice.blend, que les épisodes chargent.

Usage :
  python exploratrice.py --blend sortie.blend          # construit et enregistre
  python exploratrice.py --rendu image.png [--vue face|ref|profil|visage] [--res 720 900 32]
"""
import bpy, math, sys, os
from mathutils import Vector, Matrix, Euler, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from outils import (Noeuds, materiau, bruiter, sphere, tube, segment, feuille, mat_feuille,
                    objet_maillage, repere, placer, lier, bosseler, user_bords, tour, plaquer, catmull, ruban, detailler)

# ================================================================ charte
COUL = dict(
    peau=(0.36, 0.1, 0.036), peau_fonce=(0.11, 0.028, 0.012), joue=(0.5, 0.11, 0.07),
    membre=(0.25, 0.065, 0.028), gastre=(0.2, 0.05, 0.022),
    rousseur=(0.16, 0.035, 0.015), gant=(0.075, 0.028, 0.013), manchette=(0.1, 0.042, 0.018),
    cuir=(0.085, 0.034, 0.013), ficelle=(0.55, 0.33, 0.12), bois=(0.17, 0.09, 0.042),
    feuille=(0.06, 0.15, 0.012), feuille_claire=(0.17, 0.3, 0.03), nervure=(0.38, 0.45, 0.12),
    lin=(0.62, 0.53, 0.34), gland=(0.6, 0.27, 0.05), cupule=(0.17, 0.085, 0.035),
    baie=(0.55, 0.015, 0.06), semelle=(0.13, 0.07, 0.032), chaussette=(0.075, 0.1, 0.025),
    sourcil=(0.06, 0.015, 0.008), bouche=(0.12, 0.008, 0.01), langue=(0.42, 0.075, 0.07),
    fond_haut=(0.2, 0.3, 0.22), fond_milieu=(0.55, 0.6, 0.45), fond_bas=(0.48, 0.35, 0.26),
)

# Cotes DA (BLD-03, BLD-11) exprimées en H puis converties : H = hauteur d'Ants hors coiffe et antennes,
# mesurée sur le modèle (sommet du crâne, tête à l'échelle 1,12) = 2,42 unités
H_MODELE = 2.42
BOUCLE = (0.090 * H_MODELE, 0.062 * H_MODELE)  # boucle de bandoulière, bois
SANGLE = 0.032 * H_MODELE
GOUTTE = (0.038 * H_MODELE, 0.052 * H_MODELE)  # largeur, hauteur
BATON = 0.82 * H_MODELE

# Tête : centre, rayons (avant déformation)
TC = Vector((0, -0.02, 2.0)); TR = Vector((0.385, 0.34, 0.33))


def gauss(n, c, s):
    return math.exp(-((n - Vector(c).normalized()).length ** 2) / (s * s))


def deform_tete(n):
    f = 1.0
    for s in (1, -1):
        f += 0.11 * gauss(n, (0.58 * s, -0.7, -0.38), 0.36)  # joues rondes et pleines
        f -= 0.085 * gauss(n, (0.72 * s, -0.2, -0.66), 0.33)  # mâchoire affinée sous les joues
    f += 0.06 * gauss(n, (0, -0.74, -0.67), 0.22)  # petit menton rond, bien dessiné
    f += 0.045 * gauss(n, (0, -0.9, -0.42), 0.22)  # museau doux autour de la bouche
    f += 0.012 * gauss(n, (0, -0.99, 0.02), 0.07)  # arête du nez discrète
    f += 0.13 * gauss(n, (0, -0.985, -0.17), 0.1)  # bout du nez, petit et retroussé
    f += 0.03 * gauss(n, (0, -0.96, -0.25), 0.07)
    for s in (1, -1):
        f -= 0.02 * gauss(n, (0.07 * s, -0.96, -0.24), 0.04)  # narines
    f += 0.06 * max(0.0, n.z) ** 2  # crâne haut
    f -= 0.32 * max(0.0, -n.z) * abs(n.x) ** 1.3  # bas du visage en cœur : mâchoire étroite
    f += 0.05 * gauss(n, (0, -0.85, -0.5), 0.3)  # museau qui avance
    f += 0.03 * gauss(n, (0, -0.8, 0.55), 0.45)  # front bombé
    f -= 0.09 * max(0.0, -n.z) ** 2 * max(0.0, n.y + 0.3)  # mâchoire plus fine à l'arrière
    return f


def sur_tete(lon, lat, enfonce=0.0):
    """Point de la surface de la tête. lon=0 : face (-Y) ; lon>0 vers +X (gauche du perso)."""
    lo, la = math.radians(lon), math.radians(lat)
    n = Vector((math.sin(lo) * math.cos(la), -math.cos(lo) * math.cos(la), math.sin(la)))
    f = deform_tete(n)
    p = TC + Vector((TR.x * n.x, TR.y * n.y, TR.z * n.z)) * f
    nor = Vector((n.x / TR.x, n.y / TR.y, n.z / TR.z)).normalized()
    return p - nor * enfonce, nor


def cadre(axe_y, axe_z):
    """Matrice 3x3 : Y local = axe_y, Z local ≈ axe_z."""
    y = Vector(axe_y).normalized(); z = Vector(axe_z)
    z = (z - y * z.dot(y)).normalized(); x = y.cross(z)
    return Matrix((x, y, z)).transposed()


# ================================================================ matériaux
def materiaux():
    M = {}
    M["peau"] = bruiter(materiau("peau", COUL["peau"], 0.5, sss=0.15), 0.12, 25)
    M["membre"] = bosseler(bruiter(materiau("membre", COUL["membre"], 0.5, sss=0.1), 0.18, 12), 0.1, 90, 0.01)
    M["gastre"] = mat_gastre()
    M["gant"] = bruiter(materiau("gant", COUL["gant"], 0.6), 0.25, 30)
    M["manchette"] = bruiter(materiau("manchette", COUL["manchette"], 0.65), 0.3, 25)
    M["cuir"] = bruiter(materiau("cuir", COUL["cuir"], 0.6), 0.3, 18)
    M["ficelle"] = bruiter(materiau("ficelle", COUL["ficelle"], 0.8), 0.25, 60)
    M["bois"] = bruiter(materiau("bois", COUL["bois"], 0.75), 0.45, 9, 6)
    M["lin"] = bruiter(materiau("lin", COUL["lin"], 0.85), 0.15, 40)
    M["gland"] = materiau("gland", COUL["gland"], 0.3, vernis=0.4)
    M["cupule"] = bruiter(materiau("cupule", COUL["cupule"], 0.9), 0.4, 80)
    M["baie"] = materiau("baie", COUL["baie"], 0.15, vernis=0.6)
    M["semelle"] = bruiter(materiau("semelle", COUL["semelle"], 0.8), 0.3, 30)
    M["chaussette"] = bruiter(materiau("chaussette", COUL["chaussette"], 0.9), 0.3, 60)
    M["sourcil"] = materiau("sourcil", COUL["sourcil"], 0.6)
    M["cils"] = materiau("cils", (0.02, 0.008, 0.005), 0.5)
    M["bouche"] = materiau("bouche", COUL["bouche"], 0.6)
    M["langue"] = materiau("langue", COUL["langue"], 0.35, sss=0.1)
    M["dent"] = materiau("dent", (0.92, 0.9, 0.85), 0.25)
    M["noir"] = materiau("noir", (0.01, 0.008, 0.006), 0.3)
    M["reflet"] = materiau("reflet", (1, 1, 1), 0.5, emission=12)
    M["feuille"] = mat_feuille("feuille", COUL["feuille"], COUL["feuille_claire"], COUL["nervure"])
    M["feuille_claire"] = mat_feuille("feuille_claire", COUL["feuille_claire"],
                                      tuple(min(1, c * 1.3) for c in COUL["feuille_claire"]), COUL["nervure"])
    M["feuille_dessous"] = mat_feuille("feuille_dessous", tuple(c * 0.55 for c in COUL["feuille"]),
                                       tuple(c * 0.6 for c in COUL["feuille_claire"]), tuple(c * 0.5 for c in COUL["nervure"]))
    M["oeil"] = mat_oeil()
    M["tete"] = bosseler(mat_tete(), 0.06, 140, 0.01)
    # relief et usure : matières douces comme sur la référence
    bosseler(M["peau"], 0.08, 120, 0.01)
    for k, (f, e) in dict(gant=(0.25, 70), manchette=(0.3, 60), lin=(0.35, 160), bois=(0.5, 25),
                          cupule=(0.8, 140), semelle=(0.4, 50), chaussette=(0.5, 120), ficelle=(0.6, 200),
                          ).items():
        bosseler(M[k], f, e)
    M["cuir"] = user_bords(bosseler(M["cuir"], 0.3, 45), (0.3, 0.16, 0.07), 0.53, 0.7)
    M["cuir_botte"] = mat_cuir_botte()
    M["semelle"] = user_bords(M["semelle"], (0.36, 0.22, 0.11), 0.52, 0.8)
    M["cosse"] = mat_cosse()
    M["alveole"] = materiau("alveole", (0.05, 0.025, 0.012), 0.8)
    M["graine"] = bosseler(materiau("graine", (0.16, 0.08, 0.03), 0.25, vernis=0.5), 0.2, 60)
    M["liane"] = bosseler(bruiter(materiau("liane", (0.13, 0.22, 0.035), 0.45, sss=0.1), 0.25, 20), 0.2, 80)
    M["cuir_rabat"] = user_bords(bosseler(bruiter(materiau("cuir_rabat", (0.1, 0.042, 0.017), 0.55), 0.3, 18), 0.3, 45), (0.34, 0.18, 0.08), 0.53, 0.7)
    M["cuir_sangle"] = user_bords(bosseler(bruiter(materiau("cuir_sangle", (0.14, 0.06, 0.025), 0.5), 0.3, 14), 0.3, 50), (0.32, 0.17, 0.07), 0.53, 0.6)
    M["gant_couture"] = materiau("gant_couture", (0.03, 0.012, 0.006), 0.8)
    M["ecorce"] = mat_ecorce()
    M["bois_clair"] = user_bords(bosseler(bruiter(materiau("bois_clair", (0.3, 0.14, 0.05), 0.6), 0.35, 6, 6), 0.3, 40),
                                 (0.55, 0.32, 0.14), 0.52, 0.8)
    M["bois_grave"] = materiau("bois_grave", (0.14, 0.06, 0.022), 0.7)
    M["goutte"] = bosseler(materiau("goutte", (0.888, 0.651, 0.381), 0.42, sss=0.05), 0.06, 140, 0.01)  # #F2D3A6
    M["paupiere"] = bosseler(bruiter(materiau("paupiere", tuple(c * 1.05 for c in COUL["peau"]), 0.42, sss=0.08), 0.1, 25), 0.06, 140, 0.01)
    # v8 : deuxième couche de micro-détails partout (pores, grain de cuir, fibres)
    for k, (e, f, cu) in dict(tete=(260, 0.18, False), peau=(260, 0.18, False), membre=(220, 0.2, False),
                              gastre=(200, 0.22, False), paupiere=(260, 0.15, False), gant=(160, 0.6, True),
                              manchette=(150, 0.6, True), cuir=(140, 0.6, True), cuir_rabat=(140, 0.6, True),
                              cuir_sangle=(160, 0.55, True), cuir_botte=(120, 0.6, True), semelle=(90, 0.4, False),
                              bois=(120, 0.4, False), bois_clair=(150, 0.35, False), ecorce=(90, 0.45, False),
                              lin=(400, 0.4, False), cosse=(220, 0.3, False), chaussette=(300, 0.4, False),
                              ficelle=(500, 0.4, False)).items():
        detailler(M[k], e, f, 0.004, cu)
    return M


def mat_cuir_botte():
    """Cuir de botte vieilli : brun profond, plis et craquelures, zones éclaircies par l'usure."""
    base = (0.065, 0.026, 0.011)
    m = materiau("cuir_botte", base, 0.62)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 4.0)
    N.l(tc.outputs["Object"], mp.inputs["Vector"])
    pli = N.n("ShaderNodeTexNoise", in_Scale=7.0, in_Detail=6.0, in_Roughness=0.6)
    N.l(mp.outputs["Vector"], pli.inputs["Vector"])
    vor = N.n("ShaderNodeTexVoronoi", in_Scale=90.0, feature="DISTANCE_TO_EDGE")
    N.l(tc.outputs["Object"], vor.inputs["Vector"])
    tache = N.n("ShaderNodeTexNoise", in_Scale=4.0, in_Detail=4.0)
    col = N.mix(N.smooth(tache.outputs["Fac"], 0.4, 0.7), base, (0.2, 0.09, 0.04))
    col = N.mix(N.math("MULTIPLY", N.smooth(pli.outputs["Fac"], 0.55, 0.75), 0.6), col, (0.3, 0.16, 0.08))
    N.l(col, b.inputs["Base Color"])
    h = N.math("ADD", N.math("MULTIPLY", pli.outputs["Fac"], 1.0), N.math("MULTIPLY", N.smooth(vor.outputs["Distance"], 0.0, 0.08), 0.25))
    bp = N.n("ShaderNodeBump", in_Strength=0.55, in_Distance=0.03)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return user_bords(m, (0.38, 0.22, 0.11), 0.52, 0.9)


def mat_cosse():
    """Cosse de lotus séchée : côtes verticales, peau finement alvéolée, dessus plus clair, bords usés."""
    m = materiau("cosse", (0.2, 0.11, 0.05), 0.75)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Object"], sep.inputs[0])
    ang = N.math("ARCTAN2", sep.outputs[1], sep.outputs[0])
    cotes = N.math("ABSOLUTE", N.math("SINE", N.math("MULTIPLY", ang, 14.0)))
    vo = N.n("ShaderNodeTexVoronoi", in_Scale=260.0); N.l(tc.outputs["Object"], vo.inputs["Vector"])
    tn = N.n("ShaderNodeTexNoise", in_Scale=40.0, in_Detail=6.0); N.l(tc.outputs["Object"], tn.inputs["Vector"])
    dessus = N.smooth(sep.outputs[2], 0.17, 0.2)
    col = N.mix(N.math("MULTIPLY", cotes, 0.5), (0.09, 0.045, 0.02), (0.17, 0.09, 0.04))
    col = N.mix(N.math("MULTIPLY", dessus, 0.8), col, (0.24, 0.14, 0.07))
    col = N.mix(N.math("MULTIPLY", tn.outputs["Fac"], 0.4), col, (0.09, 0.045, 0.02))
    N.l(col, b.inputs["Base Color"])
    h = N.math("ADD", N.math("MULTIPLY", cotes, N.math("SUBTRACT", 1.0, dessus)), N.math("MULTIPLY", vo.outputs["Distance"], 0.6))
    bp = N.n("ShaderNodeBump", in_Strength=0.5, in_Distance=0.004)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return user_bords(m, (0.42, 0.27, 0.14), 0.52, 0.7)


def mat_gastre():
    """Gastre : anneaux (tergites) plus clairs au milieu, sillons sombres, peau satinée et grenue."""
    m = materiau("gastre", COUL["gastre"], 0.45, sss=0.05)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Object"], sep.inputs[0])
    ph = N.math("SINE", N.math("MULTIPLY", sep.outputs[1], 3.2 * math.pi))
    bande = N.smooth(ph, -0.85, 0.6)  # 0 dans les sillons
    tn = N.n("ShaderNodeTexNoise", in_Scale=9.0, in_Detail=6.0)
    clair = tuple(min(1, c * 1.9) for c in COUL["gastre"])
    col = N.mix(bande, tuple(c * 0.45 for c in COUL["gastre"]), COUL["gastre"])
    col = N.mix(N.math("MULTIPLY", N.smooth(sep.outputs[2], -0.1, 0.9), N.math("MULTIPLY", tn.outputs["Fac"], 0.9)), col, clair)
    N.l(col, b.inputs["Base Color"])
    gr = N.n("ShaderNodeTexNoise", in_Scale=160.0, in_Detail=4.0)
    h = N.math("ADD", N.math("MULTIPLY", bande, 0.6), N.math("MULTIPLY", gr.outputs["Fac"], 0.15))
    bp = N.n("ShaderNodeBump", in_Strength=0.5, in_Distance=0.02)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def mat_ecorce():
    """Écorce : stries étirées le long du bâton, creux plus sombres, arêtes usées."""
    m = materiau("ecorce", COUL["bois"], 0.8)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (22, 22, 1.6)
    N.l(tc.outputs["Object"], mp.inputs["Vector"])
    tx = N.n("ShaderNodeTexNoise", in_Scale=6.0, in_Detail=10.0, in_Roughness=0.65)
    N.l(mp.outputs["Vector"], tx.inputs["Vector"])
    col = N.mix(N.smooth(tx.outputs["Fac"], 0.35, 0.65), tuple(c * 0.45 for c in COUL["bois"]), tuple(min(1, c * 1.9) for c in COUL["bois"]))
    N.l(col, b.inputs["Base Color"])
    bp = N.n("ShaderNodeBump", in_Strength=0.8, in_Distance=0.03)
    N.l(tx.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return user_bords(m, (0.32, 0.2, 0.11), 0.53, 0.6)


def mat_oeil():
    """Globe oculaire : iris et pupille dessinés selon l'axe -Y local (le regard)."""
    m = materiau("oeil", (0.95, 0.93, 0.9), 0.08, vernis=1.0)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Object"], sep.inputs[0])
    c = N.math("MULTIPLY", sep.outputs[1], -1.0)
    r = N.n("ShaderNodeValToRGB"); cr = r.color_ramp
    pts = [(0.0, (0.9, 0.88, 0.85)), (0.68, (0.9, 0.88, 0.85)), (0.71, (0.05, 0.015, 0.005)),
           (0.735, (0.08, 0.022, 0.006)), (0.83, (0.25, 0.075, 0.014)), (0.89, (0.5, 0.18, 0.03)),
           (0.905, (0.02, 0.008, 0.004)), (1.0, (0.0, 0.0, 0.0))]
    cr.elements[0].position, cr.elements[0].color = pts[0][0], (*pts[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = pts[-1][0], (*pts[-1][1], 1)
    for p, col in pts[1:-1]:
        e = cr.elements.new(p); e.color = (*col, 1)
    N.l(c, r.inputs[0])
    # stries radiales de l'iris : bruit étiré selon l'angle autour de l'axe du regard
    ang = N.math("ARCTAN2", sep.outputs[0], sep.outputs[2])
    st = N.n("ShaderNodeTexNoise", in_Scale=6.0, in_Detail=8.0)
    cv = N.n("ShaderNodeCombineXYZ"); N.l(N.math("MULTIPLY", ang, 4.0), cv.inputs[0]); N.l(c, cv.inputs[1])
    N.l(cv.outputs[0], st.inputs["Vector"])
    iris = N.math("MULTIPLY", N.smooth(c, 0.7, 0.72), N.math("SUBTRACT", 1.0, N.smooth(c, 0.9, 0.905)))
    fac = N.math("MULTIPLY", iris, N.math("MULTIPLY", N.math("SUBTRACT", st.outputs["Fac"], 0.5), 1.6))
    col = N.mix(N.math("ABSOLUTE", fac), r.outputs[0], (0.55, 0.24, 0.05))
    N.l(col, b.inputs["Base Color"])
    return m


def mat_tete():
    """Peau de la tête : calotte et rayures plus foncées, joues rosées, taches de rousseur."""
    m = materiau("tete", COUL["peau"], 0.42, sss=0.08)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Object"], sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    ax = N.math("ABSOLUTE", x)
    calotte = N.smooth(z, 0.5, 0.72)
    raie = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(ax, 0.05, 0.11)), N.smooth(z, 0.12, 0.35))
    cote = N.math("ABSOLUTE", N.math("SUBTRACT", ax, N.math("ADD", 0.30, N.math("MULTIPLY", z, -0.1))))
    cotes = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(cote, 0.03, 0.07)), N.smooth(z, 0.32, 0.5))
    tp = N.math("ABSOLUTE", N.math("SUBTRACT", ax, N.math("ADD", 0.8, N.math("MULTIPLY", z, 0.12))))
    tempe = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(tp, 0.035, 0.09)), N.smooth(z, -0.6, -0.35))
    tempe = N.math("MULTIPLY", tempe, N.smooth(N.math("MULTIPLY", y, -1.0), -0.4, 0.0))
    fonce = N.math("MINIMUM", N.math("MAXIMUM", N.math("MAXIMUM", calotte, raie), N.math("MAXIMUM", cotes, N.math("MULTIPLY", tempe, 0.85))), 1.0)
    # joues : distance au centre de la joue (symétrique)
    v = N.n("ShaderNodeCombineXYZ"); N.l(ax, v.inputs[0]); N.l(y, v.inputs[1]); N.l(z, v.inputs[2])
    d = N.n("ShaderNodeVectorMath", operation="DISTANCE"); N.l(v.outputs[0], d.inputs[0])
    d.inputs[1].default_value = (0.52, -0.72, -0.3)
    joue = N.math("SUBTRACT", 1.0, N.smooth(d.outputs["Value"], 0.08, 0.42))
    vor = N.n("ShaderNodeTexVoronoi", in_Scale=38.0, in_Randomness=0.9); N.l(tc.outputs["Object"], vor.inputs["Vector"])
    taches = N.math("LESS_THAN", vor.outputs["Distance"], 0.26)
    zone_r = N.math("SUBTRACT", 1.0, N.smooth(d.outputs["Value"], 0.1, 0.38))
    taches = N.math("MULTIPLY", taches, zone_r)
    tn = N.n("ShaderNodeTexNoise", in_Scale=20.0)
    col = N.mix(N.math("MULTIPLY", tn.outputs["Fac"], 0.25), COUL["peau"], tuple(c * 0.8 for c in COUL["peau"]))
    dm = N.n("ShaderNodeVectorMath", operation="DISTANCE"); N.l(tc.outputs["Object"], dm.inputs[0])
    dm.inputs[1].default_value = (0, -0.9, -0.3)
    museau = N.math("SUBTRACT", 1.0, N.smooth(dm.outputs["Value"], 0.15, 0.75))
    col = N.mix(N.math("MULTIPLY", museau, 0.55), col, (0.4, 0.09, 0.03))
    col = N.mix(N.math("MULTIPLY", joue, 0.8), col, COUL["joue"])
    col = N.mix(N.math("MULTIPLY", taches, 0.75), col, COUL["rousseur"])
    col = N.mix(N.math("MULTIPLY", fonce, 0.9), col, COUL["peau_fonce"])
    N.l(col, b.inputs["Base Color"])
    return m


# ================================================================ construction
class Perso:
    def __init__(self, costume=True):
        self.costume = costume  # False : corps nu (base des autres personnages), sans vêtements ni accessoires
        self.M = materiaux()
        self.attaches = []  # (objet, os)
        self.os = {}  # nom -> (tete, queue, parent, connecte, roll_z)
        self.bouche_cles = {}

    def att(self, objs, os_nom):
        for o in (objs if isinstance(objs, list) else [objs]):
            self.attaches.append((o, os_nom))
        return objs

    def os_(self, nom, tete, queue, parent=None, connecte=False, z=None):
        self.os[nom] = (Vector(tete), Vector(queue), parent, connecte, z)

    # ------------------------------------------------------------ tête
    def tete(self):
        M = self.M
        t = sphere("tete", TC, TR, M["tete"], seg=192, anneaux=96, deform=deform_tete)
        sub = t.modifiers.new("sub", "SUBSURF"); sub.levels = sub.render_levels = 1
        self.att(t, "tete")
        self.objet_tete = t
        self.os_("cou", (0, 0, 1.62), (0, 0, 1.78), "colonne", True)
        self.os_("tete", (0, 0, 1.78), (0, 0, 2.3), "cou", True)
        self.att(segment("cou", (0, 0.01, 1.6), (0, 0.0, 1.84), 0.085, 0.09, M["peau"]), "cou")
        # nez

        self.yeux(); self.bouche(); self.antennes()
        if self.costume:  # chapeau et goutte frontale : signes propres à Ants
            self.goutte(); self.chapeau()
        else:  # même os que le chapeau, pour les coiffes des autres personnages
            c = TC + Vector((0, 0.01, TR.z * 0.88)); self.os_("chapeau", c, c + Vector((0, 0, 0.2)), "tete")

    def yeux(self):
        M = self.M; re = 0.12 * TR.x / 0.34
        for s, cote in ((1, "L"), (-1, "R")):
            p, n = sur_tete(27 * s, 1, 0.072)
            f = (n + Vector((0, -1.4, 0))).normalized()  # les yeux regardent devant
            u = Vector((0, 0, 1)); u = (u - f * u.dot(f)).normalized(); h = f.cross(u)
            R = repere(f, u)
            g = sphere("oeil." + cote, p, (re,) * 3, M["oeil"], rot=R, seg=64, anneaux=32)
            self.att(g, "oeil." + cote)
            self.os_("oeil." + cote, p, p + f * 0.12, "tete")
            # paupière supérieure : demi-sphère au-dessus du centre, tourne autour de h
            verts, faces = [], []
            nu, nv = 40, 14
            for i in range(nv + 1):
                a = math.pi / 2 * i / nv  # 0 = bord, pi/2 = sommet
                for j in range(nu + 1):
                    b = math.pi * j / nu - math.pi / 2
                    d = (f * math.cos(b) + h * math.sin(b)) * math.cos(a) + u * math.sin(a)
                    verts.append(tuple(p + d * re * 1.03))
            for i in range(nv):
                for j in range(nu):
                    k = i * (nu + 1) + j
                    faces.append((k, k + 1, k + nu + 2, k + nu + 1))
            for i in range(nv + 1):  # côté arrière fermé par la tête : on prolonge vers l'arrière
                pass
            lid = objet_maillage("paupiere." + cote, verts, faces, M["paupiere"])
            so = lid.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.012; so.offset = 1
            sd = lid.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
            self.att(lid, "paupiere." + cote)
            self.os_("paupiere." + cote, p, p + h * 0.08, "tete")
            # paupière inférieure : donne la forme en amande (remonte quand elle sourit)
            verts = []
            for i in range(nv + 1):
                a = math.pi / 2 * i / nv
                for j in range(nu + 1):
                    b = math.pi * j / nu - math.pi / 2
                    d = (f * math.cos(b) + h * math.sin(b)) * math.cos(a) - u * math.sin(a)
                    verts.append(tuple(p + d * re * 1.025))
            low = objet_maillage("paupiere_inf." + cote, verts, [fc[::-1] for fc in faces], M["paupiere"])
            so = low.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.01; so.offset = 1
            sd = low.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
            self.att(low, "paupiere_inf." + cote)
            self.os_("paupiere_inf." + cote, p, p + h * 0.08, "tete")
            pts = []
            for k in range(9):  # fin trait sous l'oeil
                b = math.radians(-80 + 160 * k / 8)
                pts.append(p + (f * math.cos(b) + h * math.sin(b)) * re * 1.06 - u * 0.004)
            self.att(tube("cils_inf." + cote, pts, [0.003 + 0.003 * math.sin(math.pi * k / 8) for k in range(9)],
                          M["cils"]), "paupiere_inf." + cote)
            # trait de cils épais sur le bord de la paupière
            ext = -s  # côté extérieur = -s*h
            pts, rs = [], []
            for k in range(9):
                b = math.radians(-95 + 190 * k / 8)
                d = f * math.cos(b) + h * math.sin(b)
                pts.append(p + d * re * 1.1 + u * 0.004)
                ext_t = (math.sin(b) * ext + 1) / 2  # 1 côté extérieur
                rs.append(0.009 + 0.01 * math.sin(math.pi * k / 8) + 0.007 * ext_t)
            self.att(tube("cils." + cote, pts, rs, M["cils"]), "paupiere." + cote)
            for k, b in enumerate((40, 52, 64, 76, 88)):  # longs cils recourbés vers l'extérieur
                b = math.radians(b) * ext
                d = f * math.cos(b) + h * math.sin(b)
                a0 = p + d * re * 1.1
                lg = 0.7 + 0.3 * k / 4
                a1 = a0 + (d * 0.045 + u * 0.03) * lg
                a2 = a1 + (d * 0.03 + u * 0.04 - f * 0.006) * lg
                self.att(tube("cil", [a0, a1, a2], [0.008, 0.005, 0.0015], M["cils"], bouts=False), "paupiere." + cote)
            # reflet fixe (ne suit pas le globe)
            hl = p + f * re * 1.02 + u * re * 0.35 + h * re * 0.25 * s
            self.att(sphere("reflet." + cote, hl, (0.016, 0.016, 0.016), M["reflet"], seg=16, anneaux=8), "tete")
            # sourcil épais
            pts = []
            for lon, lat, lev in ((7, 24, 0.010), (16, 31, 0.012), (28, 34, 0.012), (40, 29, 0.008), (47, 22, 0.004)):
                q, nq = sur_tete(lon * s, lat, -lev)
                pts.append(q)
            self.att(tube("sourcil." + cote, pts, [0.012, 0.017, 0.016, 0.01, 0.004], M["sourcil"]), "sourcil." + cote)
            sm, _ = sur_tete(26 * s, 33)
            self.os_("sourcil." + cote, sm, sm + Vector((0, 0, 0.06)), "tete")

    # ------------------------------------------------------------ bouche
    @staticmethod
    def contour_bouche(w, haut, o, s, n=24):
        """Contour de bouche (x, z) : lèvre sup. puis lèvre inf. (sans les coins)."""
        sup = []
        for i in range(n + 1):
            t = -1 + 2 * i / n
            sup.append((w * t, s * t * t + haut * (1 - t * t) ** 0.6))
        inf = []
        for i in range(n - 1, 0, -1):
            t = -1 + 2 * i / n
            inf.append((w * t, s * t * t - o * (1 - t * t) ** 0.75))
        return sup + inf

    FORMES_BOUCHE = dict(  # w, haut, ouverture, sourire
        joie=(0.155, 0.014, 0.115, 0.05),
        sourire=(0.125, 0.006, 0.014, 0.04),
        neutre=(0.085, 0.004, 0.012, 0.004),
        o=(0.055, 0.035, 0.055, 0.0),
        triste=(0.09, 0.004, 0.014, -0.035),
        parle=(0.11, 0.01, 0.06, 0.015),
        peur=(0.12, 0.02, 0.05, -0.02),
    )

    def bouche(self):
        M = self.M
        p, n = sur_tete(2, -31, 0.0)
        f = (n + Vector((0, -1.0, 0))).normalized()
        u = Vector((0, 0, 1)); u = (u - f * u.dot(f)).normalized()
        R = repere(f, u)

        def geom(params):
            cont = self.contour_bouche(*params)
            v = [(x, -0.14, z) for x, z in cont] + [(x * 0.7, 0.10, z * 0.7) for x, z in cont]
            return v

        k = len(self.contour_bouche(*self.FORMES_BOUCHE["joie"]))
        faces = [tuple(range(k))[::-1], tuple(range(k, 2 * k))]
        faces += [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
        coupe = objet_maillage("bouche_coupe", geom(self.FORMES_BOUCHE["joie"]), faces, M["bouche"], lisse=False)
        placer(coupe, p, R)
        coupe.shape_key_add(name="Base")
        for nom, prm in self.FORMES_BOUCHE.items():
            if nom == "joie":
                continue
            sk = coupe.shape_key_add(name=nom, from_mix=False)
            for i, co in enumerate(geom(prm)):
                sk.data[i].co = co
        coupe.hide_render = True; coupe.display_type = "WIRE"
        self.att(coupe, "tete")
        self.coupe = coupe
        # dents et langue posées DANS la cavité : on mesure la peau par lancer de rayons (avant la découpe)
        t = self.objet_tete
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        Mi = t.matrix_world.inverted(); ax = R @ Vector((0, 1, 0))
        def peau(x, z):
            o = p + R @ Vector((x, -0.5, z))
            ok, loc, nor, idx = t.ray_cast(Mi @ o, (Mi.to_3x3() @ ax).normalized(), depsgraph=dg)
            return t.matrix_world @ loc if ok else p + R @ Vector((x, 0, z))
        w, haut, o, sr = self.FORMES_BOUCHE["joie"]
        verts, faces = [], []
        n_ = 28
        for i in range(n_ + 1):
            tt = -0.97 + 1.94 * i / n_
            x = w * tt * 0.97
            zl = sr * tt * tt + haut * (1 - tt * tt) ** 0.6  # bord de la lèvre supérieure
            hd = 0.027 * (1 - tt * tt) ** 0.35  # hauteur visible des dents
            col = []
            for z, prof in ((zl + 0.03, 0.03), (zl - hd * 0.6, 0.022), (zl - hd, 0.024), (zl - hd - 0.006, 0.034)):
                col.append(tuple(peau(x, z) + ax * prof))
            verts += col
        for i in range(n_):
            for j in range(3):
                faces.append((i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1))
        dents = objet_maillage("dents", verts, faces, M["dent"])
        so = dents.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.01; so.offset = 1
        sd = dents.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
        # langue : posée au fond de la mâchoire, bombée, avec un sillon central
        cl = peau(0.01, -o * 0.62) + ax * 0.1
        lang = sphere("langue", cl, (w * 0.6, 0.075, 0.032), M["langue"], rot=R,
                      deform=lambda n: 1 - 0.12 * math.exp(-(n.x / 0.15) ** 2) * max(0, n.z))
        self.att([dents, lang], "tete")
        bo = self.objet_tete.modifiers.new("bouche", "BOOLEAN")
        bo.object = coupe; bo.operation = "DIFFERENCE"; bo.solver = "EXACT"; bo.material_mode = "TRANSFER"

    # ------------------------------------------------------------ antennes
    def antennes(self):
        M = self.M
        for s, cote in ((1, "L"), (-1, "R")):
            base, n = sur_tete(28 * s, 58, 0.03)
            coude = base + Vector((0.17 * s, 0.05, 0.46))
            bout = coude + Vector((0.33 * s, -0.07, -0.18))
            self.os_("antenne1." + cote, base, coude, "tete")
            self.os_("antenne2." + cote, coude, bout, "antenne1." + cote, True)
            # scape : tube courbe et épais
            mid = base.lerp(coude, 0.5) + Vector((-0.03 * s, 0.03, 0.0))
            self.att(tube("scape", [base, mid, coude + Vector((-0.01 * s, 0, -0.02)), coude],
                          [0.03, 0.029, 0.027, 0.027], M["membre"]), "antenne1." + cote)
            d = bout - coude
            # funicule : courbe vers l'extérieur puis le bas, avec des anneaux
            f1 = coude + d * 0.25 + Vector((0, 0, 0.05)); f2 = coude + d * 0.55 + Vector((0, 0, 0.02))
            fin = coude + d * 0.62
            self.att(tube("funicule", [coude, f1, f2, fin], [0.027, 0.025, 0.025, 0.026], M["membre"]), "antenne2." + cote)
            for t in (0.12, 0.22, 0.32, 0.42, 0.52):
                q = coude + d * t + Vector((0, 0, 0.05 * math.sin(math.pi * t / 0.62)))
                tg = (d + Vector((0, 0, 0.1 * math.cos(math.pi * t / 0.62)))).normalized()
                self.att(segment("anneau", q - tg * 0.006, q + tg * 0.006, 0.029, 0.029, M["membre"]), "antenne2." + cote)
            self.att(segment("massue", fin, bout + d.normalized() * 0.06, 0.03, 0.026, M["membre"], renfle=0.7),
                     "antenne2." + cote)

    # ------------------------------------------------------------ chapeau
    def chapeau(self):
        M = self.M
        c = TC + Vector((0, 0.01, TR.z * 0.88))
        self.os_("chapeau", c, c + Vector((0, 0, 0.2)), "tete")
        cal = sphere("calotte", c, (TR.x * 1.0, TR.y * 1.03, 0.29), M["feuille"],
                     deform=lambda n: 1.0 if n.z > -0.05 else min(1.0, 0.12 / max(1e-3, -n.z)))  # dôme : le dessous rentre dans la tête
        self.att(cal, "chapeau")
        # bord : grande feuille ronde dentelée, plus courte devant (front dégagé), relevée à gauche, tombante à droite
        def bord_pt(th, rr, R=None):
            R = rr if R is None else R
            cth, sth = math.cos(th), math.sin(th)
            x = (0.6 + 0.08 * max(0, -cth)) * R * cth
            y = (0.56 if sth > 0 else 0.47) * R * sth
            z = ((-0.06 + 0.035 * math.sin(4 * th + 0.5) + 0.16 * max(0, cth) + 0.045 * max(0, -sth) ** 2) * rr ** 2
                 - 0.2 * max(0, math.cos(th - 2.85)) ** 4 * rr ** 2.5)
            return Vector((x, y, z))
        verts, uv, faces = [], [], []
        na, nr = 96, 10
        for j in range(nr + 1):
            rr = 0.3 + 0.7 * j / nr
            for i in range(na):
                th = 2 * math.pi * i / na
                dent = 1 + 0.045 * (1 - abs(math.cos(th * 11)))
                q = bord_pt(th, rr, rr * dent if j == nr else rr)
                verts.append(tuple(q)); uv.append((0.5 + q.x / 1.2, 0.5 + q.y / 1.1))
        for j in range(nr):
            for i in range(na):
                a = j * na + i; b = j * na + (i + 1) % na
                faces.append((a, b, b + na, a + na))
        bord = objet_maillage("bord_chapeau", verts, faces, M["feuille_dessous"], uv=uv)
        so = bord.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.014; so.offset = 0
        bord.data.materials.append(M["feuille"]); so.material_offset = 1  # dessus clair, dessous plus sombre
        bord.location = c + Vector((0, -0.02, -0.02))
        self.att(bord, "chapeau")
        # la calotte est faite de grandes feuilles cousues, plaquées sur le dôme
        sommet = c + Vector((0, 0, 0.29))
        for k in range(7):
            a = 2 * math.pi * k / 7 + 0.2
            out = Vector((math.cos(a), math.sin(a), 0))
            fe = feuille("f_calotte", M["feuille"] if k % 2 else M["feuille_claire"], 0.5, 0.2, courbure=0.0, dents=6)
            placer(fe, sommet + out * 0.02, cadre(out + Vector((0, 0, -0.75)), out + Vector((0, 0, 1.0))))
            plaquer(fe, cal, 0.006 + 0.002 * (k % 2)); self.att(fe, "chapeau")
        # le bord aussi : feuilles rayonnantes qui débordent en dents
        for k in range(11):
            a = 2 * math.pi * k / 11
            out = Vector((math.cos(a), math.sin(a), 0))
            fe = feuille("f_bord", M["feuille"] if k % 3 else M["feuille_claire"], 0.34, 0.15, courbure=0.0, dents=6)
            placer(fe, c + Vector((0.33 * out.x, 0.31 * out.y, 0)), cadre(out, Vector((0, 0, 1))))
            plaquer(fe, bord, 0.005 + 0.002 * (k % 2)); self.att(fe, "chapeau")
        # ruban de ficelle + points en X
        pts = [c + Vector((TR.x * 1.03 * math.cos(a), TR.y * 1.06 * math.sin(a), 0.02))
               for a in (2 * math.pi * k / 32 for k in range(33))]
        self.att(tube("ruban", pts, [0.012] * 33, M["ficelle"], bouts=False), "chapeau")
        # ourlet de ficelle tout le long du bord + points en X réguliers (comme la photo)
        org = c + Vector((0, -0.02, -0.02))
        pts = [org + bord_pt(2 * math.pi * k / 96, 0.95) + Vector((0, 0, 0.012)) for k in range(97)]
        self.att(tube("ourlet", pts, [0.008] * 97, M["ficelle"], bouts=False), "chapeau")
        for k in range(18):
            a = 2 * math.pi * k / 18
            o = org + bord_pt(a, 0.86) + Vector((0, 0, 0.014))
            t1 = Vector((-math.sin(a), math.cos(a), 0)) * 0.022; t2 = Vector((math.cos(a), math.sin(a), 0)) * 0.022
            for sg in (1, -1):
                q0 = o - t1 - t2 * sg; q1 = o + t1 + t2 * sg
                q0.z = (org + bord_pt(a, 0.86 - 0.04 * sg)).z + 0.014; q1.z = (org + bord_pt(a, 0.86 + 0.04 * sg)).z + 0.014
                self.att(tube("point_x", [q0, q1], [0.006, 0.006], M["ficelle"]), "chapeau")
        for k in range(5):  # coutures de la calotte (méridiens)
            a = 2 * math.pi * k / 5 + 0.3
            for j in range(4):
                el = math.radians(15 + 17 * j)
                q = c + Vector((TR.x * 1.01 * math.cos(a) * math.cos(el), TR.y * 1.04 * math.sin(a) * math.cos(el), 0.295 * math.sin(el)))
                t1 = Vector((-math.sin(a), math.cos(a), 0)) * 0.018; t2 = Vector((0, 0, 0.018))
                for sg in (1, -1):
                    self.att(tube("x_cal", [q - t1 - t2 * sg, q + t1 + t2 * sg], [0.005] * 2, M["ficelle"]), "chapeau")
        # décor côté droit du personnage (-X), sur le bord : grandes feuilles, pomme de pin, baies
        base = c + Vector((-0.43, -0.06, -0.06))
        for k, (dx, dy, dz, ax_, lg) in enumerate((((0.0, 0.04, 0.05, (-0.45, 0.15, 1.0), 0.32)),
                                                  ((-0.05, 0.02, 0.0, (-1.0, 0.05, 0.35), 0.3)),
                                                  ((-0.03, -0.05, -0.04, (-0.85, -0.45, -0.1), 0.26)))):
            fe = feuille("deco_chap", M["feuille_claire"] if k != 1 else M["feuille"], lg, 0.16, courbure=0.3, dents=6)
            placer(fe, base + Vector((dx, dy, dz)), cadre(Vector(ax_), Vector((0.2, -1, 0.1))))
            self.att(fe, "chapeau")
        self.pomme_de_pin(base + Vector((0.07, -0.12, 0.13)), 0.09, Euler((math.radians(-60), math.radians(-25), 0)).to_matrix(), "chapeau")
        for dx, dy, dz in ((-0.05, -0.1, -0.06), (0.02, -0.14, -0.09), (-0.08, -0.04, -0.1)):
            self.att(sphere("baie", base + Vector((dx, dy, dz)), (0.042,) * 3, self.M["baie"], seg=24, anneaux=12), "chapeau")

    def pomme_de_pin(self, loc, t, R, os_nom):
        """Pomme de pin : écailles en spirale (phyllotaxie) autour d'un noyau ovoïde."""
        M = self.M; loc = Vector(loc); objs = []
        objs.append(sphere("pin_noyau", loc, (0.62 * t, 0.62 * t, 0.95 * t), M["cupule"], rot=R))
        n = 70; or_ = math.radians(137.5)
        for i in range(n):
            u = i / (n - 1); z = (u * 2 - 1) * 0.9
            r = math.sqrt(max(0.0, 1 - z * z)) * 0.68 + 0.05
            a = i * or_
            out = Vector((math.cos(a), math.sin(a), 0.0))
            q = Vector((r * t * out.x, r * t * out.y, z * t * 1.0))
            d = (out + Vector((0, 0, -0.55))).normalized()
            Rs = R @ cadre(d, Vector((0, 0, 1)) - out * 0.3)
            e = 0.24 * t * (0.6 + 0.4 * math.sin(math.pi * u))
            objs.append(sphere("ecaille", loc + R @ q, (e, e * 1.05, e * 0.42), M["cupule"], rot=Rs, seg=16, anneaux=8))
        self.att(objs, os_nom)
        return objs

    def gland(self, loc, t, rot, os_nom, tige=True):
        M = self.M; R = Euler(rot).to_matrix()
        loc = Vector(loc)
        noix = sphere("gland", loc + R @ Vector((0, 0, -0.45 * t)), (0.72 * t, 0.72 * t, t), M["gland"],
                      rot=R, deform=lambda n: 1 - 0.18 * max(0, -n.z) ** 3)
        cup = sphere("cupule", loc + R @ Vector((0, 0, 0.12 * t)), (0.82 * t, 0.82 * t, 0.5 * t), M["cupule"],
                     rot=R, deform=lambda n: 1 if n.z > -0.1 else 0.9)
        objs = [noix, cup]
        if tige:
            objs += tube("tige", [loc + R @ Vector((0, 0, 0.5 * t)), loc + R @ Vector((0.05 * t, 0, 0.85 * t))],
                         [0.1 * t, 0.07 * t], M["cupule"])
        self.att(objs, os_nom)
        return objs

    # ------------------------------------------------------------ corps
    def corps(self):
        M = self.M
        self.os_("racine", (0, 0, 0), (0, -0.3, 0))
        self.os_("bassin", (0, 0, 1.0), (0, 0, 1.25), "racine")
        self.os_("colonne", (0, 0, 1.25), (0, 0, 1.62), "bassin", True)
        self.os_("gastre", (0, 0.1, 1.1), (0, 0.6, 0.86), "bassin")
        self.att(sphere("taille", (0, 0.01, 1.25), (0.12, 0.1, 0.09), M["peau"]), "bassin")
        self.att(sphere("hanches", (0, 0.02, 1.12), (0.15, 0.13, 0.12), M["peau"]), "bassin")
        self.att(sphere("petiole", (0, 0.14, 1.1), (0.07, 0.07, 0.08), M["gastre"]), "gastre")

        def deform_gastre(n):  # anneaux du gastre
            return 1 - 0.06 * (0.5 + 0.5 * math.cos(n.y * math.pi * 3.2)) ** 6
        self.att(sphere("gastre", (0, 0.4, 0.98), (0.3, 0.4, 0.28), M["gastre"],
                        rot=(math.radians(28), 0, 0), deform=deform_gastre), "gastre")
        self.att(sphere("thorax", (0, 0.02, 1.45), (0.165, 0.13, 0.21), M["peau"]), "colonne")
        self.os_("cape", (0.1, 0.12, 1.62), (0.45, 0.2, 1.05), "colonne")
        if not self.costume:  # corps nu : mêmes os (cape, sacoche) pour que tous les personnages partagent le rig
            c = Vector((0.26, -0.24, 1.05)); R = Euler((math.radians(4), 0, math.radians(-22))).to_matrix()
            self.os_("sacoche", c + R @ Vector((0, 0, 0.22)), c - R @ Vector((0, 0, 0.22)), "bassin")
            return
        tun = sphere("tunique", (0, 0.01, 1.45), (0.182, 0.148, 0.212), M["lin"],
                     deform=lambda n: 1 + 0.03 * math.sin(n.z * 14) * max(0, -n.y))
        self.att(tun, "colonne")
        # ceinture + boucle
        self.att(segment("ceinture", (0, 0.01, 1.235), (0, 0.01, 1.3), 0.152, 0.152, M["cuir"]), "bassin")
        self.att(self.boucle_bois(Vector((0.03, -0.162, 1.267)), Vector((1, 0, 0)), Vector((0, -1, 0)), 0.1, 0.075),
                 "bassin")
        # gland suspendu à la ceinture (côté droit, -X)
        self.att(tube("cordon", [(-0.1, -0.13, 1.25), (-0.11, -0.15, 1.18), (-0.11, -0.16, 1.13)],
                      [0.006] * 3, M["ficelle"]), "bassin")
        self.gland((-0.11, -0.16, 1.11), 0.055, (0, 0, 0), "bassin", tige=False)
        # jupe de feuilles
        for i in range(8):
            a = math.radians(-165 + i * 47)
            out = Vector((math.sin(a), -math.cos(a), 0))
            loc = Vector((0.155 * out.x, 0.01 + 0.13 * out.y, 1.26))
            fe = feuille("jupe", M["feuille"] if i % 2 else M["feuille_claire"], 0.38, 0.13, courbure=0.3, dents=7)
            placer(fe, loc, cadre(out * 0.35 + Vector((0, 0, -1)), out))
            self.att(fe, "bassin")
        # col de feuilles (châle) + revers
        for i in (0, 1, 3, 4):  # grand châle : larges feuilles sur les épaules et le dos (devant dégagé pour la broche)
            a = math.radians(-120 + i * 60)
            out = Vector((math.sin(a), -math.cos(a), 0))
            loc = Vector((0.13 * out.x, 0.01 + 0.11 * out.y, 1.71))
            fe = feuille("col", M["feuille_claire"] if i % 2 else M["feuille"], 0.4, 0.2, courbure=0.4, dents=6)
            placer(fe, loc, cadre(out * 0.9 + Vector((0, 0, -0.75)), out + Vector((0, 0, 1.0))))
            self.att(fe, "colonne")
        for s in (1, -1):  # revers en V sur la poitrine
            fe = feuille("revers", M["feuille"], 0.3, 0.085, courbure=0.3, dents=6)
            placer(fe, Vector((0.07 * s, -0.13, 1.68)), cadre(Vector((0.25 * s, -0.12, -1)), Vector((0.25 * s, -1, 0.1))))
            self.att(fe, "colonne")
            fe = feuille("gilet", M["feuille_claire"], 0.3, 0.075, courbure=0.25, dents=6)
            placer(fe, Vector((0.13 * s, -0.11, 1.55)), cadre(Vector((0.05 * s, -0.05, -1)), Vector((0.5 * s, -1, 0))))
            self.att(fe, "colonne")
        # broche en bois avec feuille gravée
        prof = [(0.0, 0.0), (0.068, 0.0), (0.078, 0.008), (0.08, 0.02), (0.075, 0.03), (0.066, 0.031),
                (0.06, 0.024), (0.03, 0.022), (0.0, 0.022)]
        bro = tour("broche", prof, M["bois_clair"], n=64)
        sd = bro.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
        bro.location = (0, -0.235, 1.6); bro.rotation_euler = (math.radians(90), 0, 0)
        self.att(bro, "colonne")
        fe = feuille("broche_f", M["bois_grave"], 0.09, 0.03, courbure=0.0, dents=4)
        placer(fe, Vector((-0.032, -0.261, 1.568)), cadre(Vector((1, 0, 1)), Vector((0, -1, 0))))
        self.att(fe, "colonne")
        # cape : grande feuille derrière l'épaule gauche, plus une petite à droite
        fe = feuille("cape", M["feuille_claire"], 1.1, 0.42, courbure=0.32, dents=10, plie=0.15)
        placer(fe, Vector((0.1, 0.13, 1.64)), cadre(Vector((0.55, 0.08, -0.83)), Vector((0.25, -1, 0.1))))
        self.att(fe, "cape")
        fe = feuille("cape2", M["feuille"], 0.7, 0.25, courbure=0.2, dents=9, plie=0.1)
        placer(fe, Vector((-0.08, 0.14, 1.63)), cadre(Vector((-0.35, 0.15, -0.93)), Vector((-0.2, -1, 0))))
        self.att(fe, "cape")
        self.sacoche()

    def sacoche(self):
        """Sacoche : objet indépendant avec son os, suspendue par la bandoulière à deux anneaux."""
        M = self.M
        rx, ry, rz = 0.25, 0.11, 0.22
        def dsac(n):  # boîte arrondie (super-ellipsoïde), un peu plus large en bas, aplatie devant/derrière
            k = (abs(n.x) ** 4 + abs(n.y) ** 4 + abs(n.z) ** 4) ** -0.25
            return k * (1 + 0.08 * max(0, -n.z)) * (1 - 0.25 * abs(n.y) ** 3)
        def avant(x, z):  # point sur la face avant de la sacoche (repère local)
            u = max(0.0, 1 - (x / rx) ** 2 - (z / rz) ** 2)
            n = Vector((x / rx, -math.sqrt(u), z / rz)).normalized()
            k = dsac(n)
            return Vector((rx * n.x * k, ry * n.y * k, rz * n.z * k))
        # repère de la sacoche : sur la hanche gauche, tournée avec le bassin, pend légèrement
        c = Vector((0.26, -0.24, 1.05))
        R = Euler((math.radians(4), 0, math.radians(-22))).to_matrix()
        W = lambda v: c + R @ Vector(v)
        self.os_("sacoche", W((0, 0, rz)), W((0, 0, -rz)), "bassin")
        objs = []
        objs.append(sphere("sac", c, (rx, ry, rz), M["cuir"], rot=R, seg=64, anneaux=32, deform=dsac))
        # soufflet (couture de côté)
        pts = [W(avant(0, 0) * 0 + Vector((rx * 0.98 * math.cos(a), 0.0, rz * 1.02 * math.sin(a)))) for a in
               (math.pi * k / 16 - math.pi for k in range(17))]
        objs += tube("couture_cote", pts, [0.006] * 17, M["ficelle"], bouts=False)
        # rabat : grille posée sur la face avant, bord bas arrondi
        nx, nz = 16, 12
        verts, faces = [], []
        for i in range(nz + 1):
            t = i / nz
            for j in range(nx + 1):
                x = -0.21 + 0.42 * j / nx
                zb = -0.03 - 0.09 * math.cos(math.pi * x / 0.42)
                z = rz * 0.97 + (zb - rz * 0.97) * t
                q = avant(x, z); q.y -= 0.012
                verts.append(tuple(W(q)))
        for i in range(nz):
            for j in range(nx):
                k = i * (nx + 1) + j
                faces.append((k, k + 1, k + nx + 2, k + nx + 1))
        rab = objet_maillage("rabat", verts, faces, M["cuir_rabat"])
        so = rab.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.014; so.offset = 1
        sd = rab.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
        objs.append(rab)
        # couture en points sur le bord du rabat
        bord = [(-0.195 + 0.39 * k / 20) for k in range(21)]
        pts = []
        for x in bord:
            zb = -0.03 - 0.09 * math.cos(math.pi * x / 0.42) + 0.018
            q = avant(x, zb); q.y -= 0.03; pts.append(W(q))
        objs += tube("couture_rabat", pts, [0.005] * 21, M["ficelle"], bouts=False)
        for x in bord[1::3]:
            zb = -0.03 - 0.09 * math.cos(math.pi * x / 0.42) + 0.04
            q = avant(x, zb); q.y -= 0.03; q = W(q)
            for sg in (1, -1):
                objs += tube("x_rabat", [q + R @ Vector((-0.012, 0, -0.012 * sg)), q + R @ Vector((0.012, 0, 0.012 * sg))],
                             [0.004] * 2, M["ficelle"])
        # emblème : feuille cousue au centre du rabat
        q = avant(0.0, 0.03); q.y -= 0.032
        fe = feuille("embleme", M["feuille_claire"], 0.11, 0.045, courbure=0.1, dents=5)
        placer(fe, W(q + Vector((-0.03, 0, -0.04))), R @ cadre(Vector((0.55, 0, 0.83)), Vector((0, -1, 0))))
        objs.append(fe)
        # glands suspendus au coin bas
        for k, (dx, dz) in enumerate(((0.12, -0.1), (0.165, -0.13))):
            q = W(avant(dx, -0.1) + Vector((0, 0.01, 0)))
            objs += tube("cordon", [q, q + Vector((0, -0.01, dz))], [0.005] * 2, M["ficelle"])
            objs += self.gland(q + Vector((0, -0.01, dz - 0.02)), 0.05, (0, math.radians(8 * k), 0), "sacoche", tige=False)
        # points d'attache de la sangle : sur les flancs, fixés par des chevilles de bois (aucun métal)
        self.flancs = []
        for sg in (-1, 1):
            nrm = R @ Vector((sg, 0, 0))
            hautp = W((sg * (rx + 0.012), 0.0, rz * 0.55)); basp = W((sg * (rx + 0.008), 0.0, rz * 0.12))
            self.flancs.append((hautp, basp, nrm))
            for z in (0.5, 0.2):
                objs.append(sphere("cheville", W((sg * (rx + 0.026), 0.0, rz * z)), (0.013, 0.013, 0.013), M["bois_clair"], seg=16, anneaux=8))
        self.att(objs, "sacoche")
        # bandoulière : épaule droite -> anneau intérieur (devant), anneau extérieur -> dos
        (a_in, b_in, n_in), (a_out, b_out, n_out) = self.flancs
        # sangle plate en cuir, posée sur la tunique (projection sur l'ellipsoïde du buste)
        TCe, TRe = Vector((0, 0.01, 1.45)), Vector((0.2, 0.166, 0.23))
        def sur_buste(p):
            q = Vector(((p.x - TCe.x) / TRe.x, (p.y - TCe.y) / TRe.y, (p.z - TCe.z) / TRe.z))
            if q.length < 1.0 and p.z > 1.24:
                q.normalize(); return TCe + Vector((q.x * TRe.x, q.y * TRe.y, q.z * TRe.z))
            return p
        def hors_corps(p):
            d = p - Vector((0, 0.01, p.z)); d.z = 0.25 * (p.z - 1.45)
            return d.normalized() if d.length > 1e-4 else Vector((0, -1, 0))
        def hors(p):  # près de la sacoche, la sangle se couche sur le flanc
            for a_, n_ in ((a_in, n_in), (a_out, n_out)):
                w = max(0.0, min(1.0, 1.0 - ((p - a_).length - 0.06) / 0.12))
                if w > 0:
                    return hors_corps(p).lerp(n_, w).normalized()
            return hors_corps(p)
        epaule = Vector((-0.13, 0.0, 1.66))
        ch = catmull([epaule, (-0.13, -0.1, 1.64), (-0.07, -0.17, 1.54), (0.03, -0.18, 1.44),
                      (0.0, -0.19, 1.4), a_in + n_in * 0.025 + Vector((0, 0, 0.12)), a_in, b_in], 10)
        ch = [sur_buste(p) + hors_corps(p) * 0.035 if 1.3 < p.z < 1.68 else p for p in ch]
        # dos : la sangle passe sur l'épaule et descend dans le dos jusqu'à la ceinture (pas d'anse au-dessus du sac)
        ch2 = catmull([epaule, (-0.1, 0.12, 1.62), (-0.02, 0.17, 1.48), (0.04, 0.16, 1.34), (0.06, 0.15, 1.26)], 10)
        ch2 = [sur_buste(p) + hors_corps(p) * 0.012 if 1.3 < p.z < 1.68 else p for p in ch2]
        ch_av = ch; ch = list(reversed(ch2)) + ch[1:]  # une seule sangle continue : dos -> épaule -> poitrine -> sac
        sangle = ruban("bandouliere", ch, SANGLE, 0.012, hors, M["cuir_sangle"])
        objs_s = [sangle]
        for sg in (-1, 1):  # coutures le long des deux bords
            pts = []
            for k in range(1, len(ch) - 1):
                t = (ch[k + 1] - ch[k - 1]).normalized(); nrm = hors(ch[k]).normalized()
                w = t.cross(nrm).normalized()
                pts.append(ch[k] + w * sg * (SANGLE / 2 - 0.009) + nrm * 0.007)
            objs_s += tube("couture_sangle", pts, [0.0035] * len(pts), M["ficelle"], bouts=False)
        # boucle en bois sur la poitrine (BLD-03) : cadre arrondi + traverse, la sangle passe dedans
        k = len(ch2) + len(ch_av) // 2; t = (ch[k + 1] - ch[k - 1]).normalized(); nrm = hors(ch[k]).normalized()
        objs_s += self.boucle_bois(ch[k] + nrm * 0.006, t, nrm, BOUCLE[0], BOUCLE[1])
        # dos : de l'épaule à l'anneau extérieur
        self.att(objs_s, "colonne")

    def boucle_bois(self, c, t, nrm, L, W):
        """Boucle sculptée dans le bois : cadre aux coins arrondis + traverse centrale (BLD-03).
        c centre, t sens de la sangle, nrm normale sortante, L longueur (le long de t), W largeur."""
        M = self.M
        t = (t - nrm * t.dot(nrm)).normalized(); w = t.cross(nrm).normalized()
        e = min(L, W) * 0.11  # rayon du bois du cadre
        a, b, rc = L / 2 - e, W / 2 - e, min(L, W) * 0.2
        pts = []
        for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            cx, cy = sx * (a - rc), sy * (b - rc)
            for j in range(7):
                th = math.pi / 2 * q + math.pi / 2 * j / 6
                pts.append(c + t * (cx + rc * math.cos(th)) + w * (cy + rc * math.sin(th)))
        pts.append(pts[0])
        objs = tube("boucle_cadre", pts, [e] * len(pts), M["bois_clair"], bouts=False)
        objs += tube("boucle_barre", [c + w * (b + e * 0.3) + nrm * 0.004, c + nrm * 0.008, c - w * (b + e * 0.3) + nrm * 0.004],
                     [e * 0.95] * 3, M["bois_clair"])
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.convert(target="MESH")  # courbes -> maillages, pour pouvoir aplatir la section
        objs = list(bpy.context.selected_objects)
        for o in objs:  # aplatir le cadre : pièce de bois plate, pas un anneau rond
            mw = Matrix.Translation(c) @ Matrix([[(1.0 if i == j else 0.0) - 0.4 * nrm[i] * nrm[j] for j in range(3)] for i in range(3)]).to_4x4() @ Matrix.Translation(-c)
            o.data.transform(o.matrix_world.inverted() @ mw @ o.matrix_world)
        return objs

    def goutte(self):
        """Goutte frontale #F2D3A6 (BLD-03) : marque claire intégrée à la chitine, au centre du front, sans relief."""
        M = self.M
        lar, hau = GOUTTE[0] / 2 / 1.12, GOUTTE[1] / 2 / 1.12  # la tête est agrandie de 1,12 dans la pose
        lat0 = 33.0  # au-dessus des yeux, sous le bord du chapeau
        def contour(th):  # goutte pointe en haut
            x = math.sin(th) * math.sin(th / 2) ** 0.9; z = math.cos(th)
            return x, z
        xs = [contour(2 * math.pi * i / 64)[0] for i in range(64)]; xm = max(abs(x) for x in xs)
        verts, faces = [], []
        nr, na = 8, 64
        for r in range(nr + 1):
            for i in range(na):
                x, z = contour(2 * math.pi * i / na)
                x, z = x / xm * lar * r / nr, (z * hau) * r / nr - hau * 0.12 * (1 - r / nr)
                lon = math.degrees(x / (TR.x * 0.95)); lat = lat0 + math.degrees(z / (TR.z * 1.02))
                p, nor = sur_tete(lon, lat)
                verts.append(tuple(p + nor * 0.0015))
        for r in range(nr):
            for i in range(na):
                a_, b_ = r * na + i, r * na + (i + 1) % na
                faces.append((a_, b_, b_ + na, a_ + na))
        o = objet_maillage("goutte", verts, faces, M["goutte"])
        sd = o.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
        self.att(o, "tete")

    # ------------------------------------------------------------ bras et mains
    # Anatomie validée (décision reno 14/12, fiches DA BLD-06/07/11) : 4 bras, paire basse à 80 % de la paire haute,
    # 3 doigts + 1 pouce par main. Paire haute = noms v8 (bras.L…), paire basse = suffixe « _bas » (bras_bas.L…).
    PAIRES = (("", 1.0), ("_bas", 0.8))
    N_DOIGTS = 3

    def bras(self):
        M = self.M
        for s, cote in ((1, "L"), (-1, "R")):
            for suf, e in self.PAIRES:
                if suf == "":  # pivot haut (BLD-11 : ±0,085 H, +0,045 H du centre du thorax, ajusté au thorax réel)
                    ep = Vector((0.2 * s, 0, 1.6))
                    co = ep + Vector((0.559 * s, 0.041, -0.828)) * 0.523
                    po = co + Vector((0.384 * s, -0.179, -0.906)) * 0.407
                else:  # pivot bas (±0,075 H, −0,030 H) : coude vers l'arrière, derrière la sacoche
                    ep = Vector((0.205 * s, 0.0, 1.38))
                    co = ep + Vector((0.408 * s, 0.316, -0.842)) * 0.523 * e
                    po = co + Vector((0.286 * s, -0.064, -0.956)) * 0.407 * e
                d = (po - co).normalized(); bout = po + d * 0.12 * e
                nm = lambda x: f"{x}{suf}.{cote}"
                self.os_(nm("epaule"), (0.06 * s, 0, ep.z - 0.02), ep, "colonne")
                self.os_(nm("bras"), ep, co, nm("epaule"), True)
                self.os_(nm("avantbras"), co, po, nm("bras"), True)
                self.os_(nm("main"), po, bout, nm("avantbras"), True, z=Vector((-s, 0, 0)))
                self.att(sphere("epaule", ep, (0.058 * e,) * 3, M["membre"], seg=32, anneaux=16), nm("epaule"))
                self.att(segment("bras", ep, co, 0.05 * e, 0.042 * e, M["membre"], renfle=0.06), nm("bras"))
                self.att(sphere("coude", co, (0.047 * e,) * 3, M["membre"], seg=32, anneaux=16), nm("bras"))
                self.att(segment("avbras", co, po, 0.044 * e, 0.036 * e, M["membre"], renfle=0.06), nm("avantbras"))
                if self.costume:
                    self.emmanchure(ep, s, e)
                    man = segment("manchette", po - d * 0.08 * e, po + d * 0.005, 0.05 * e, 0.056 * e, M["manchette"])
                    self.att(man, nm("avantbras"))
                    n = Vector((-s, 0, 0)); a = d.cross(n).normalized()
                    mid = po - d * 0.04 * e
                    for sg in (1, -1):  # couture en X sur la manchette (côté extérieur)
                        o = mid - n * 0.054 * e
                        self.att(tube("x", [o - (d + a * sg) * 0.022 * e, o + (d + a * sg) * 0.022 * e], [0.005 * e] * 2,
                                      M["ficelle"]), nm("avantbras"))
                self.main(s, cote, po, d, Vector((-s, 0, 0)), k=1.45 * e, suf=suf)

    def emmanchure(self, ep, s, e):
        """Emmanchure de la tunique : bourrelet de lin renforcé de fibre autour de l'épaule (une par bras)."""
        M = self.M
        ax = Vector((s, 0, -0.25 if e < 1 else 0.15)).normalized()  # axe de sortie du bras
        u = ax.cross(Vector((0, 1, 0))).normalized(); v = ax.cross(u)
        c = ep - ax * 0.035 * e; r = 0.062 * e
        pts = [c + (u * math.cos(t) + v * math.sin(t)) * r for t in (2 * math.pi * k / 24 for k in range(25))]
        self.att(tube("emmanchure", pts, [0.016 * e] * 25, M["lin"], bouts=False), "colonne")
        pts = [c + ax * 0.012 * e + (u * math.cos(t) + v * math.sin(t)) * (r + 0.012 * e)
               for t in (2 * math.pi * k / 24 for k in range(25))]
        self.att(tube("emmanchure_fil", pts, [0.0045 * e] * 25, M["ficelle"], bouts=False), "colonne")

    def main(self, s, cote, poignet, d, n, k=1.45, suf=""):
        """Main : paume bombée, 3 doigts à 3 phalanges (45/32/23 %), pouce opposable à 2 phalanges.
        Gantée (cuir cousu) avec le costume, chitine nue sinon. 1 os par phalange."""
        M = self.M
        mat = M["gant"] if self.costume else M["membre"]
        nm = lambda x: f"{x}{suf}.{cote}"
        n = (n - d * n.dot(d)).normalized(); a = d.cross(n)
        R = Matrix((a, n, d)).transposed()
        def boite(v):  # paume : coussin arrondi, un peu creusé côté paume, plus large vers les doigts
            q = (abs(v.x) ** 3 + abs(v.y) ** 3 + abs(v.z) ** 3) ** (-1 / 3)
            return q * (1 + 0.08 * max(0, v.z)) * (1 - 0.12 * max(0, v.y) ** 2)
        self.att(sphere("paume", poignet + d * 0.052 * k, (0.048 * k, 0.025 * k, 0.056 * k), mat, rot=R,
                        deform=boite, seg=48, anneaux=24), nm("main"))
        avant = Vector((0, -1, 0)); avant = (avant - d * avant.dot(d)).normalized()
        # doigt0 = index (côté pouce), doigt1 = majeur (le plus long), doigt2 = annulaire
        for i, (o, ech) in enumerate(((0.031, 0.92), (0.0, 1.0), (-0.031, 0.82))):
            base = poignet + (d * (0.097 - 0.005 * abs(i - 1)) + avant * o) * k
            L = 0.086 * ech * k
            ls = [L * 0.45, L * 0.32, L * 0.23]
            r0 = 0.0172 * k * (1.0 if i < 2 else 0.93)
            rs = [r0, r0 * 0.93, r0 * 0.86, r0 * 0.8]
            q = base; parent = nm("main")
            for j in range(3):
                nom = f"doigt{i}_{j + 1}{suf}.{cote}"
                q1 = q + d * ls[j]
                self.os_(nom, q, q1, parent, j > 0, z=n)
                self.att(sphere("articulation", q, (rs[j] * 1.04,) * 3, mat, seg=24, anneaux=12), nom)
                self.att(segment("phalange", q, q1, rs[j], rs[j + 1], mat, renfle=0.05), nom)
                if j == 2:  # bout du doigt arrondi, légèrement aplati
                    self.att(sphere("bout_doigt", q1, (rs[3] * 1.02,) * 3, mat, seg=24, anneaux=12), nom)
                q = q1; parent = nom
        if self.costume:  # coutures du dos de la main (le long des doigts) : lisent le gant comme un vrai cuir cousu
            for o in (-0.031, 0.0, 0.031):
                p0 = poignet + (d * 0.03 + avant * o) * k - n * 0.026 * k
                p1 = poignet + (d * 0.085 + avant * o * 1.1) * k - n * 0.024 * k
                self.att(tube("couture_gant", [p0, p0.lerp(p1, 0.5) - n * 0.003, p1], [0.0016 * k / 1.45] * 3,
                              M["gant_couture"]), nm("main"))
        tb = poignet + (d * 0.035 + avant * 0.05 + n * 0.014) * k
        td = (d * 0.6 + avant * 0.55 + n * 0.3).normalized()
        t1, t2 = tb + td * 0.041 * k, tb + td * 0.075 * k
        self.os_(nm("pouce_1"), tb, t1, nm("main"), False, z=n)
        self.os_(nm("pouce_2"), t1, t2, nm("pouce_1"), True, z=n)
        self.att(segment("pouce1", tb, t1, 0.021 * k, 0.018 * k, mat, renfle=0.1), nm("pouce_1"))
        self.att(sphere("art_pouce", t1, (0.018 * k,) * 3, mat, seg=24, anneaux=12), nm("pouce_2"))
        self.att(segment("pouce2", t1, t2, 0.018 * k, 0.014 * k, mat, renfle=0.08), nm("pouce_2"))

    # ------------------------------------------------------------ jambes et bottes
    def jambes(self):
        M = self.M
        for s, cote in ((1, "L"), (-1, "R")):
            h = Vector((0.11 * s, 0.0, 1.08)); g = Vector((0.2 * s, -0.035, 0.74)); ch = Vector((0.3 * s, 0, 0.38))
            self.os_("cuisse." + cote, h, g, "bassin")
            self.os_("tibia." + cote, g, ch, "cuisse." + cote, True)
            self.os_("pied." + cote, ch, ch + Vector((0, -0.3, -0.22)), "tibia." + cote, True)
            self.att(segment("cuisse", h, g, 0.085, 0.056, M["membre"], renfle=0.12), "cuisse." + cote)
            self.att(sphere("genou", g, (0.062,) * 3, M["membre"], seg=32, anneaux=16), "cuisse." + cote)
            self.att(segment("tibia", g, ch, 0.06, 0.045, M["membre"], renfle=0.1), "tibia." + cote)
            if self.costume:
                self.botte(s, cote, Vector((0.31 * s, 0, 0)))  # bottines : seule Ants en porte (décision reno 15/12)
            else:
                self.pied_nu(s, cote, Vector((0.31 * s, 0, 0)))

    def pied_nu(self, s, cote, b):
        """Pied nu en chitine (tous les personnages sauf Ants) : cheville, trois tarsomères, deux griffes."""
        M = self.M; P = "pied." + cote
        self.att(segment("cheville", b + Vector((-0.01 * s, 0, 0.38)), b + Vector((0, -0.02, 0.1)), 0.045, 0.042,
                         M["membre"], renfle=0.05), P)
        for i, (y, rx, ry, rz) in enumerate(((-0.07, 0.085, 0.12, 0.07), (-0.2, 0.07, 0.085, 0.055),
                                             (-0.29, 0.058, 0.06, 0.045))):
            self.att(sphere("semelle_pied" if i == 0 else "tarse", b + Vector((0, y, rz)), (rx, ry, rz), M["membre"],
                            seg=32, anneaux=16), P)
        for sg in (1, -1):
            q = b + Vector((0.025 * sg, -0.33, 0.04))
            self.att(tube("griffe", [q, q + Vector((0.012 * sg, -0.04, -0.005)), q + Vector((0.016 * sg, -0.06, -0.03))],
                          [0.013, 0.009, 0.003], M["membre"]), P)

    def botte(self, s, cote, b):
        M = self.M; P = "pied." + cote
        cb = M["cuir_botte"]
        # tige + bout fusionnés en une seule forme organique (remaillage voxel puis lissage)
        tige = segment("tige", b + Vector((0, 0.03, 0.14)), b + Vector((0, 0.02, 0.42)), 0.15, 0.13, cb, renfle=0.05)
        bout = sphere("bout", b + Vector((0, -0.165, 0.115)), (0.185, 0.27, 0.135), cb,
                      deform=lambda n: 1 + 0.1 * max(0, -n.y) * max(0, n.z) - 0.06 * max(0, -n.z))
        plis = []
        for z in (0.25, 0.32):  # plis du cuir sur la cheville
            pts = [b + Vector((0.142 * math.cos(a), 0.03 + 0.142 * math.sin(a), z + 0.015 * math.sin(3 * a + z * 20)))
                   for a in (2 * math.pi * k / 24 for k in range(25))]
            plis.append(tube("pli", pts, [0.014] * 25, cb, bouts=False)[0])
        bpy.ops.object.select_all(action="DESELECT")
        for o in plis:
            o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.convert(target="MESH")
        for o in [tige, bout] + plis:
            o.select_set(True)
        bpy.context.view_layer.objects.active = tige
        bpy.ops.object.join()
        rm = tige.modifiers.new("remail", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.008
        sm = tige.modifiers.new("lisse", "SMOOTH"); sm.factor = 0.8; sm.iterations = 8
        bpy.ops.object.shade_smooth()
        tige.name = "botte"; self.att(tige, P)
        self.att(self.semelle(b), P)
        # revers : bourrelet de chaussette verte + rebord de cuir
        bpy.ops.mesh.primitive_torus_add(location=b + Vector((0, 0.02, 0.47)), major_radius=0.1, minor_radius=0.032)
        o = bpy.context.object; o.data.materials.append(M["chaussette"]); bpy.ops.object.shade_smooth(); self.att(o, P)
        # col rembourré en cuir, un peu ondulé, rabattu sur l'extérieur
        pts = [b + Vector((0.14 * math.cos(a), 0.02 + 0.14 * math.sin(a), 0.43 + 0.012 * math.sin(3 * a)))
               for a in (2 * math.pi * k / 32 for k in range(33))]
        self.att(tube("rebord", pts, [0.03] * 33, cb, bouts=False), P)
        # lacets croisés + œillets + nœud
        f = -0.105
        for k in range(4):
            z0 = 0.18 + 0.06 * k; z1 = z0 + 0.06
            for sg in (1, -1):
                self.att(tube("lacet", [b + Vector((-0.06 * sg, f - 0.015, z0)), b + Vector((0, f - 0.035, (z0 + z1) / 2)),
                                        b + Vector((0.06 * sg, f - 0.015, z1))], [0.009] * 3, M["ficelle"]), P)
            for sg in (1, -1):
                self.att(sphere("oeillet", b + Vector((0.065 * sg, f - 0.012, z0)), (0.012,) * 3, M["noir"], seg=12, anneaux=6), P)
        top = b + Vector((0, f - 0.04, 0.42))
        for sg in (1, -1):
            self.att(tube("boucle", [top, top + Vector((0.07 * sg, -0.02, 0.05)), top + Vector((0.09 * sg, -0.01, -0.01)),
                                     top + Vector((0.02 * sg, 0, -0.01))], [0.009] * 4, M["ficelle"]), P)
            self.att(tube("brin", [top, top + Vector((0.03 * sg, -0.03, -0.08)), top + Vector((0.05 * sg, -0.03, -0.13))],
                          [0.008] * 3, M["ficelle"]), P)
        if s == 1:  # feuille sur la botte gauche (côté extérieur)
            fe = feuille("deco_botte", M["feuille_claire"], 0.13, 0.05, courbure=0.1, dents=5)
            placer(fe, b + Vector((0.12, -0.1, 0.18)), cadre(Vector((0.1, -0.5, 0.85)), Vector((1, -0.3, 0))))
            self.att(fe, P)

    def semelle(self, b):
        """Semelle épaisse : dalle arrondie, crampons sur la tranche, trépointe cousue au-dessus."""
        M = self.M
        cy, L = -0.11, 0.355
        def contour(th):
            c, sn = math.cos(th), math.sin(th)
            w = 0.19 if sn < 0 else 0.165  # plus large à l'avant (-Y)
            k = (abs(c) ** 2.6 + abs(sn) ** 2.6) ** (-1 / 2.6)
            return Vector((w * c * k, cy + L * sn * k, 0))
        na = 160
        prof = [(-0.012, 0.0), (-0.004, 0.004), (0.0, 0.012), (0.0, 0.03), (0.0, 0.05), (-0.002, 0.075),
                (-0.006, 0.088), (-0.014, 0.095)]
        verts, faces = [], []
        centre = Vector((0, cy, 0))
        for iz, (ins, z) in enumerate(prof):
            for i in range(na):
                th = 2 * math.pi * i / na
                q = contour(th); rad = (q - centre); rad.z = 0
                lug = 0.0
                if 0 < iz < 6:  # crampons : côtes verticales sur la tranche
                    lug = 0.011 * max(0.0, math.sin(th * 44)) ** 0.4 * (1 if z < 0.06 else 0.4)
                q = q + rad.normalized() * (ins + lug)
                verts.append(tuple(b + q + Vector((0, 0, z))))
        for iz in range(len(prof) - 1):
            for i in range(na):
                a_, b_ = iz * na + i, iz * na + (i + 1) % na
                faces.append((a_, b_, b_ + na, a_ + na))
        faces.append(tuple(range(na))[::-1]); faces.append(tuple(range((len(prof) - 1) * na, len(prof) * na)))
        so = objet_maillage("semelle", verts, faces, M["semelle"])
        bv = so.modifiers.new("sub", "SUBSURF"); bv.levels = bv.render_levels = 1
        objs = [so]
        pts = [b + contour(2 * math.pi * i / 64) * 0.985 + Vector((0, 0, 0.098)) + Vector((0, cy * 0.015, 0)) for i in range(65)]
        objs += tube("trepointe", pts, [0.012] * 65, M["cuir_botte"], bouts=False)
        pts = [b + contour(2 * math.pi * i / 96) * 1.0 + Vector((0, cy * 0.0, 0.102)) for i in range(97)]
        return objs

    # ------------------------------------------------------------ squelette
    def squelette(self):
        arm = bpy.data.armatures.new("Squelette")
        ob = lier(bpy.data.objects.new("Exploratrice", arm))
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        eb = {}
        for nom, (t, q, par, con, z) in self.os.items():
            b = arm.edit_bones.new(nom); b.head = t; b.tail = q
            if z is not None:
                b.align_roll(z)
            eb[nom] = b
        for nom, (t, q, par, con, z) in self.os.items():
            if par:
                eb[nom].parent = eb[par]; eb[nom].use_connect = con
        bpy.ops.object.mode_set(mode="OBJECT")
        self.rig = ob
        bpy.context.view_layer.update()
        mws = [(o, o.matrix_world.copy()) for o, _ in self.attaches]
        for o, nom in self.attaches:
            o.parent = ob; o.parent_type = "BONE"; o.parent_bone = nom
        bpy.context.view_layer.update()
        for o, mw in mws:
            o.matrix_world = mw
        # cibles IK des mains (rotation = rotation de repos de la main)
        for cote, suf in [(c, s_) for s_, _ in Perso.PAIRES for c in ("L", "R")]:
            b = arm.bones[f"main{suf}.{cote}"]
            e = lier(bpy.data.objects.new(f"cible_main{suf}.{cote}", None))
            e.empty_display_type = "SPHERE"; e.empty_display_size = 0.06
            e.matrix_world = Matrix.Translation(b.head_local) @ b.matrix_local.to_3x3().to_4x4()
            pb = ob.pose.bones[f"avantbras{suf}.{cote}"]
            ik = pb.constraints.new("IK"); ik.target = e; ik.chain_count = 2
            pole = lier(bpy.data.objects.new(f"pole_coude{suf}.{cote}", None))  # contrôleur du coude
            pole.empty_display_type = "CUBE"; pole.empty_display_size = 0.04
            pole.location = b.head_local + Vector((0.5 * (1 if cote == "L" else -1), 0.6, 0.3))
            ik.pole_target = pole; ik.pole_angle = math.radians(90)
            cr = ob.pose.bones[f"main{suf}.{cote}"].constraints.new("COPY_ROTATION"); cr.target = e
        for pb in ob.pose.bones:
            pb.rotation_mode = "QUATERNION"
        coll = bpy.data.collections.new("Exploratrice")
        bpy.context.scene.collection.children.link(coll)
        for o in list(bpy.context.scene.collection.objects):
            if o.name.startswith(("cyclo", "Camera", "Light", "lum", "cible_cam")):
                continue
            coll.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
        return ob


# ================================================================ poses et expressions
def rot_monde(rig, nom, R):
    """Tourne un os d'une rotation exprimée dans les axes du monde (au repos)."""
    pb = rig.pose.bones[nom]
    M0 = pb.bone.matrix_local.to_3x3()
    pb.rotation_quaternion = (M0.inverted() @ R.to_3x3() @ M0).to_quaternion()


def E(x=0, y=0, z=0):
    return Euler((math.radians(x), math.radians(y), math.radians(z)), "XYZ").to_matrix()


def courber_doigts(rig, cote, doigts, pouce, etalement=0.0, paire=""):
    """Ferme les 3 doigts (degrés par phalange, la 2e un peu plus) et le pouce. paire = "" (haut) ou "_bas"."""
    for i in range(Perso.N_DOIGTS):
        for k, f in ((1, 1.0), (2, 1.1), (3, 0.9)):
            pb = rig.pose.bones[f"doigt{i}_{k}{paire}.{cote}"]
            ecart = math.radians(etalement * (i - 1) * 1.5) if k == 1 else 0.0
            pb.rotation_quaternion = Euler((math.radians(doigts * f), 0, ecart)).to_quaternion()
    for k in (1, 2):
        rig.pose.bones[f"pouce_{k}{paire}.{cote}"].rotation_quaternion = Euler((math.radians(pouce), 0, 0)).to_quaternion()


def orienter_main(rig, cote, poignet, d1, n1, paire=""):
    """Place la cible IK : poignet en 'poignet', doigts vers d1, paume vers n1. paire = "" (haut) ou "_bas"."""
    e = bpy.data.objects[f"cible_main{paire}.{cote}"]
    d1 = Vector(d1).normalized(); n1 = Vector(n1); n1 = (n1 - d1 * n1.dot(d1)).normalized()
    # repère d'os Blender : Y = le long de l'os, Z = paume (align_roll)
    x1 = d1.cross(n1)
    Rm = Matrix((x1, d1, n1)).transposed()
    e.matrix_world = Matrix.Translation(Vector(poignet)) @ Rm.to_4x4()


EXPRESSIONS = {
    # bouche, paupière (deg, + = plus ouvert), sourcils (montée, rotation), regard (x, z)
    "joie": dict(bouche="joie", paupiere=66, inf=-55, sourcil=(0.012, 0), regard=(0.3, 0.14)),
    "neutre": dict(bouche="neutre", paupiere=60, sourcil=(0.0, 0), regard=(0, 0)),
    "sourire": dict(bouche="sourire", inf=-48, paupiere=50, sourcil=(0.008, 0), regard=(0, 0)),
    "surprise": dict(bouche="o", inf=-70, paupiere=85, sourcil=(0.03, 0), regard=(0, 0.1)),
    "triste": dict(bouche="triste", paupiere=40, sourcil=(0.0, 14), regard=(0, -0.3)),
    "peur": dict(bouche="peur", inf=-68, paupiere=80, sourcil=(0.02, 10), regard=(0.3, 0)),
    "decidee": dict(bouche="sourire", inf=-50, paupiere=48, sourcil=(-0.004, -9), regard=(0, 0)),  # décidée, complice
    "cligne": dict(bouche="sourire", inf=-12, paupiere=-28, sourcil=(0.0, 0), regard=(0, 0)),
}


def expression(rig, nom, coupe=None):
    ex = EXPRESSIONS[nom]
    coupe = coupe or bpy.data.objects["bouche_coupe"]
    for kb in coupe.data.shape_keys.key_blocks[1:]:
        kb.value = 1.0 if kb.name == ex["bouche"] else 0.0
    # dents et langue rentrées quand la bouche est (presque) fermée
    ouverte = Perso.FORMES_BOUCHE[ex["bouche"]][2] > 0.03
    for nom in ("dents", "langue"):
        o = bpy.data.objects.get(nom)
        if o:
            if "echelle" not in o:
                o["echelle"] = list(o.scale)
            o.scale = Vector(o["echelle"]) * (1 if ouverte else 0.001)
    for nom in ("reflet.L", "reflet.R"):  # le reflet disparaît quand l'oeil est fermé
        o = bpy.data.objects.get(nom)
        if o:
            if "echelle" not in o:
                o["echelle"] = list(o.scale)
            o.scale = Vector(o["echelle"]) * (1 if ex["paupiere"] > 0 else 0.001)
    for cote, s in (("L", 1), ("R", -1)):
        pb = rig.pose.bones["paupiere." + cote]
        pb.rotation_quaternion = Euler((0, math.radians(ex["paupiere"]), 0)).to_quaternion()
        pb = rig.pose.bones["paupiere_inf." + cote]
        pb.rotation_quaternion = Euler((0, math.radians(ex.get("inf", -55)), 0)).to_quaternion()
        pb = rig.pose.bones["sourcil." + cote]
        pb.location = (0, ex["sourcil"][0], 0)
        pb.rotation_quaternion = Euler((0, 0, math.radians(ex["sourcil"][1] * s))).to_quaternion()
        gx, gz = ex["regard"]
        b = rig.data.bones["oeil." + cote]
        f0 = (b.tail_local - b.head_local).normalized()
        f1 = Vector((gx - 0.035 * s, -1.0, gz)).normalized()  # deux yeux parallèles, légère convergence
        rot_monde(rig, "oeil." + cote, f0.rotation_difference(f1).to_matrix())


def poser_a_plat(rig, nom, lacet):
    """Oriente un pied pour que la semelle soit à plat, pointe tournée de 'lacet' degrés (monde)."""
    pb = rig.pose.bones[nom]
    bpy.context.view_layer.update()
    tete = pb.matrix.translation.copy()
    R = Matrix.Rotation(math.radians(lacet), 3, "Z") @ pb.bone.matrix_local.to_3x3()
    pb.matrix = Matrix.Translation(tete) @ R.to_4x4()
    bpy.context.view_layer.update()


def poser_au_sol(rig):
    """Descend tout le personnage pour que la semelle la plus basse touche le sol."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    zmin = min((o.matrix_world @ v.co).z for o in bpy.data.objects if o.name.startswith("semelle")
               for v in o.evaluated_get(dg).data.vertices)
    rig.pose.bones["racine"].location = rig.pose.bones["racine"].location + Vector((0, 0, 0))
    rig.location.z -= zmin
    bpy.context.view_layer.update()


def pose_reference(rig):
    """La pose de l'image de référence : bâton à droite, main en visière, regard au loin."""
    rot_monde(rig, "racine", E(0, 0, 28))
    rot_monde(rig, "cou", E(-3, 3, -4))
    rot_monde(rig, "tete", E(-9, 11, 0))
    rot_monde(rig, "colonne", E(0, -2, -4))
    for cote, s in (("L", 1), ("R", -1)):
        rot_monde(rig, "cuisse." + cote, E(0, -19 * s if s > 0 else 15, 0))
        rot_monde(rig, "tibia." + cote, E(0, 5 * s if s > 0 else 0, 0))
        rot_monde(rig, "pied." + cote, E(0, 14 * s if s > 0 else -15, -28 if s > 0 else 12))
        rot_monde(rig, "antenne1." + cote, E(0, -6 * s + 4, 0))
        rot_monde(rig, "antenne2." + cote, E(0, 0, 0))
    bpy.context.view_layer.update()
    for cote, lacet in (("L", 30), ("R", -5)):
        poser_a_plat(rig, "pied." + cote, lacet)
    rot_monde(rig, "cape", E(-6, -26, -18))
    rot_monde(rig, "chapeau", E(0, -5, 0))  # chapeau légèrement incliné vers le côté droit du perso
    rig.pose.bones["chapeau"].location = (0, 0.015, 0)  # chapeau posé plus haut : on voit le front
    # main gauche en visière au-dessus des yeux, paume vers le bas
    orienter_main(rig, "L", (0.47, -0.37, 2.18), (-0.92, -0.35, 0.08), (0.05, 0.25, -1))
    courber_doigts(rig, "L", 8, 10)
    bpy.data.objects["pole_coude.L"].location = (1.1, -0.35, 1.75)  # coude bien dehors, bras visible
    bpy.data.objects["pole_coude.R"].location = (-0.4, -0.2, 0.5)  # coude du bras du bâton : en arrière et vers le bas
    # main droite serre le bâton, dos de la main vers nous
    orienter_main(rig, "R", (-0.74, -0.14, 1.37), (-1, -0.3, -0.12), (0.25, 1, 0))  # bâton penché vers l'extérieur
    courber_doigts(rig, "R", 62, 50)
    # bras bas : main gauche posée sur le rabat de la sacoche, main droite sur la hanche
    bpy.data.objects["pole_coude_bas.L"].location = (0.9, 0.5, 1.0)
    bpy.data.objects["pole_coude_bas.R"].location = (-0.9, 0.5, 1.0)
    orienter_main(rig, "L", (0.3, -0.27, 1.33), (0.05, -0.75, -0.35), (0.1, -0.35, -1.0), paire="_bas")
    courber_doigts(rig, "L", 30, 10, etalement=6, paire="_bas")
    orienter_main(rig, "R", (-0.36, -0.12, 1.15), (0.55, -0.6, -0.55), (0.75, 0.2, 0.55), paire="_bas")
    courber_doigts(rig, "R", 35, 20, paire="_bas")
    expression(rig, "joie")


def pose_neutre(rig):
    """Pose de planche (face, dos, profil, 3/4) : quatre bras écartés, paumes vers l'avant, comme la planche DA V3."""
    for cote, s in (("L", 1), ("R", -1)):
        for suf, (x, z, pz) in (("", (0.78, 1.32, 1.9)), ("_bas", (0.62, 0.98, 1.0))):
            bpy.data.objects[f"pole_coude{suf}.{cote}"].location = (x * s, 0.8, pz)
            orienter_main(rig, cote, (x * s, -0.06, z), (0.75 * s, -0.05, -0.65), (0, -1, 0), paire=suf)
            courber_doigts(rig, cote, 10, 8, etalement=10, paire=suf)
        poser_a_plat(rig, "pied." + cote, -8 * s)
    expression(rig, "sourire")


PRISE_BATON = 0.62  # hauteur relative de la prise de main sur le bâton (pas de nœud à cet endroit)
BATON_DOS = ((0.8, 0.35, 0.53), (-0.2, 0.45, 2.15))  # bas, haut du bâton au dos (SCE-15) : passe à gauche du gastre (dégagement calculé ≥ 0,09)


def baton_geometrie(p):
    """Bâton noueux (0,82 H) avec liane et cosse de lotus, construit debout : bas en (0,0,0), axe +Z."""
    M = p.M
    bas = Vector((0.0, 0.0, 0.0)); haut = Vector((0.0, 0.0, BATON))
    centre = Vector((0.0, 0.0, PRISE_BATON * BATON))
    pts, rs = [], []
    th_main = PRISE_BATON
    import random; rnd = random.Random(7)
    for k in range(14):
        t = k / 13
        env = min(1.0, abs(t - th_main) / 0.15)  # pas de courbe sous la main (la prise reste juste)
        q = bas.lerp(haut, t) + Vector((rnd.uniform(-0.012, 0.012) + 0.035 * math.sin(t * 9.0 + 0.5) * math.sin(math.pi * t) * env,
                                        rnd.uniform(-0.012, 0.012) + 0.02 * math.sin(t * 7.0) * env, 0))
        pts.append(q); rs.append(0.04 - 0.008 * t + rnd.uniform(-0.004, 0.006))
    ch = catmull(pts, 8)
    nv = 32; verts, faces = [], []
    noeuds = [(0.18, 0.6, 1.0), (0.4, 2.6, 0.8), (0.58, 4.4, 1.1), (0.83, 1.4, 0.7)]
    for i, q in enumerate(ch):
        t = i / (len(ch) - 1)
        tg = (ch[min(i + 1, len(ch) - 1)] - ch[max(i - 1, 0)]).normalized()
        x = tg.cross(Vector((0, 1, 0))).normalized(); y = tg.cross(x)
        r0 = 0.066 - 0.024 * t + 0.012 * math.exp(-((t - 0.02) / 0.04) ** 2)
        for j in range(nv):
            th = 2 * math.pi * j / nv
            r = r0 * (1 + 0.1 * math.sin(3 * th + 16 * t) + 0.05 * math.sin(7 * th - 40 * t)
                      + 0.03 * math.sin(13 * th + 90 * t))
            for tn, an, h in noeuds:  # nœuds du bois
                da = math.atan2(math.sin(th - an), math.cos(th - an))
                r += r0 * 0.45 * h * math.exp(-((t - tn) / 0.025) ** 2 - (da / 0.5) ** 2)
            verts.append(tuple(q + (x * math.cos(th) + y * math.sin(th)) * r))
    for i in range(len(ch) - 1):
        for j in range(nv):
            faces.append((i * nv + j, i * nv + (j + 1) % nv, (i + 1) * nv + (j + 1) % nv, (i + 1) * nv + j))
    faces.append(tuple(range(nv))[::-1]); faces.append(tuple(range((len(ch) - 1) * nv, len(ch) * nv)))
    bt = objet_maillage("baton", verts, faces, M["ecorce"])
    sd = bt.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
    objs = [bt]
    liane = []
    for i in range(80):
        t = 0.12 + 0.75 * i / 79; a = t * 7 * math.pi
        ax_ = ch[min(len(ch) - 1, round(t * (len(ch) - 1)))]
        liane.append(ax_ + Vector((0.074 * math.cos(a), 0.074 * math.sin(a), 0)) * (1.25 - 0.4 * t))
    objs += tube("liane", liane, [0.028 - 0.008 * i / 79 for i in range(80)], M["liane"])
    for k in range(7):
        i = 6 + k * 11
        fe = feuille("f_liane", M["feuille_claire"], 0.13, 0.055, courbure=0.25, dents=4)
        a = (0.12 + 0.75 * i / 79) * 7 * math.pi
        out = Vector((math.cos(a), math.sin(a), 0))
        placer(fe, liane[i], cadre(out + Vector((0, 0, 0.6)), Vector((0, -1, 0.2))))
        objs.append(fe)
    # cosse de lotus
    prof = [(r * 1.4, z * 1.4) for r, z in ((0.03, -0.03), (0.055, -0.005), (0.09, 0.035), (0.112, 0.08), (0.12, 0.115),
                                             (0.114, 0.135), (0.095, 0.142), (0.0, 0.143))]
    co = tour("cosse", prof, M["cosse"], n=64)
    sd = co.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 2
    inc = Euler((math.radians(32), math.radians(-14), 0)).to_matrix()  # cosse penchée vers la caméra
    co.location = haut; co.rotation_euler = inc.to_euler(); objs.append(co)
    # alvéoles : vrais trous creusés dans le dessus (booléen), une graine luisante au fond de chacun
    import bmesh
    bm = bmesh.new(); pos = []
    for k in range(11):
        a = 2 * math.pi * (k - 1) / 10 + 0.3 if k else 0
        r = 0.098 if k else 0.014
        pos.append((r * math.cos(a), r * math.sin(a)))
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.024, radius2=0.027, depth=0.07,
                                    matrix=Matrix.Translation((r * math.cos(a), r * math.sin(a), 0.2)))
    me = bpy.data.meshes.new("cosse_trous"); bm.to_mesh(me); bm.free()
    trous = lier(bpy.data.objects.new("cosse_trous", me)); trous.data.materials.append(M["alveole"])
    trous.location = haut; trous.rotation_euler = inc.to_euler()
    trous.hide_render = True; trous.display_type = "WIRE"; objs.append(trous)
    bo = co.modifiers.new("alveoles", "BOOLEAN"); bo.object = trous; bo.operation = "DIFFERENCE"
    bo.solver = "EXACT"; bo.material_mode = "TRANSFER"
    for x, y in pos:
        objs.append(sphere("graine", haut + inc @ Vector((x, y, 0.2 - 0.024)), (0.019, 0.019, 0.017), M["graine"], seg=20, anneaux=10))
    for ang in (30, 160):
        fe = feuille("f_baton", M["feuille_claire"], 0.17, 0.06, courbure=0.3, dents=5)
        placer(fe, haut + Vector((0, 0, -0.03)), cadre(Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)) * 0.3 - 0.2, 0.9)),
                                                         Vector((0, -1, 0))))
        objs.append(fe)
    return objs


def _frame(a, b, avant=Vector((0, -1, 0))):
    """Matrice monde d'un bâton allant de a (bas) à b (haut)."""
    z = (Vector(b) - Vector(a)).normalized(); x = avant.cross(z).normalized(); y = z.cross(x)
    return Matrix.Translation(Vector(a)) @ Matrix((x, y, z)).transposed().to_4x4()


def baton(p, rig, en_main="R"):
    """Ajoute le bâton au rig. Os « baton » (porte la géométrie) guidé par deux contraintes COPY_TRANSFORMS :
    « au_dos » -> os baton_dos (fils de colonne, sangle végétale) et « en_main » -> os baton_main.L/R (fils de la main haute).
    Passer de l'un à l'autre : influence de « en_main » (0 = au dos, 1 = en main), animable.
    Les attaches du dos disparaissent au rendu quand le bâton est en main (pilote sur l'influence)."""
    M = p.M
    B = _frame(*BATON_DOS)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    def os_mat(nom, mat, parent):
        b = eb.new(nom); b.head = mat.translation; b.tail = mat.translation + mat.to_3x3().col[2] * BATON
        b.align_roll(mat.to_3x3().col[1]); b.parent = eb[parent]; return b
    os_mat("baton", B, "racine")
    os_mat("baton_dos", B, "colonne")
    for cote in ("L", "R"):  # prise : axe du bâton = -X de la main, paume (Z) contre le bâton
        h = eb["main." + cote].matrix.copy()
        sgn = 1 if cote == "R" else -1
        Xh, Yh, Zh = h.to_3x3().col[0], h.to_3x3().col[1], h.to_3x3().col[2]
        zs = -Xh * sgn; centre = h.translation + Yh * 0.145 + Zh * 0.064
        bas = centre - zs * PRISE_BATON * BATON
        ys = -Zh; xs = ys.cross(zs)
        os_mat("baton_main." + cote, Matrix.Translation(bas) @ Matrix((xs, ys, zs)).transposed().to_4x4(), "main." + cote)
    bpy.ops.object.mode_set(mode="OBJECT")
    pb = rig.pose.bones["baton"]; pb.rotation_mode = "QUATERNION"
    c1 = pb.constraints.new("COPY_TRANSFORMS"); c1.name = "au_dos"; c1.target = rig; c1.subtarget = "baton_dos"
    c2 = pb.constraints.new("COPY_TRANSFORMS"); c2.name = "en_main"; c2.target = rig; c2.subtarget = "baton_main." + (en_main or "R")
    c2.influence = 0.0  # la géométrie est attachée au repos (dos) ; la prise en main est réglée à la fin
    # géométrie, posée au repos de l'os (dos)
    objs = baton_geometrie(p)
    bpy.context.view_layer.update()
    for o in objs:
        o.matrix_world = B @ o.matrix_world
    # attaches au dos : deux anneaux de fibre (haut et guide bas) reliés à la bandoulière
    att = []
    for t, r in ((0.74, 0.062), (0.56, 0.066)):  # attache haute + guide bas, sur le dos du thorax
        q = Vector(BATON_DOS[0]).lerp(Vector(BATON_DOS[1]), t)
        z = B.to_3x3().col[2]; x = B.to_3x3().col[0]; y = B.to_3x3().col[1]
        pts = [q + (x * math.cos(a) + y * math.sin(a)) * r for a in (2 * math.pi * k / 20 for k in range(21))]
        att += tube("attache_baton", pts, [0.011] * 21, M["liane"], bouts=False)
        cible = Vector((q.x * 0.35, 0.17, q.z))  # point sur le dos (bandoulière / tunique)
        att += tube("attache_baton", [q - y * r, q.lerp(cible, 0.5) + Vector((0, 0, -0.02)), cible], [0.01] * 3, M["liane"])
    coll = rig.users_collection[0]
    bpy.context.view_layer.update()
    for liste, os_nom in ((objs, "baton"), (att, "colonne")):
        mws = [(o, o.matrix_world.copy()) for o in liste]
        for o in liste:
            for c in o.users_collection:
                c.objects.unlink(o)
            coll.objects.link(o)
            o.parent = rig; o.parent_type = "BONE"; o.parent_bone = os_nom
        bpy.context.view_layer.update()
        for o, mw in mws:
            o.matrix_world = mw
    for o in att:  # cachées quand le bâton est en main
        for prop in ("hide_render", "hide_viewport"):
            fc = o.driver_add(prop); dr = fc.driver; dr.type = "SCRIPTED"
            v = dr.variables.new(); v.name = "m"; v.type = "SINGLE_PROP"
            v.targets[0].id = rig; v.targets[0].data_path = 'pose.bones["baton"].constraints["en_main"].influence'
            dr.expression = "m > 0.5"
    if en_main:
        baton_en_main(rig, en_main)
    bpy.context.view_layer.update()
    return objs


def baton_au_dos(rig):
    rig.pose.bones["baton"].constraints["en_main"].influence = 0.0


def baton_en_main(rig, cote="R"):
    c = rig.pose.bones["baton"].constraints["en_main"]
    c.subtarget = "baton_main." + cote; c.influence = 1.0


def construire(costume=True, pose="reference"):
    """costume=False : corps nu (4 bras, 3 doigts + pouce, pieds nus), base des autres personnages.
    pose : "reference" (pose de l'image de reno, bâton en main droite), "neutre" (planche 4 vues), None (repos)."""
    p = Perso(costume)
    p.corps(); p.tete(); p.bras(); p.jambes()
    rig = p.squelette()
    rig.pose.bones["tete"].scale = (1.12, 1.12, 1.12)  # proportions de la photo : grosse tête
    if pose == "reference":
        pose_reference(rig)
    elif pose == "neutre":
        pose_neutre(rig)
    poser_au_sol(rig)
    if costume:
        baton(p, rig, en_main="R" if pose == "reference" else None)
    return p, rig


# ================================================================ studio et rendu
def studio(sc, vue="ref", res=(720, 900, 32)):
    prof = [(-30, 0)] + [(6 + 4 * math.sin(a), 4 - 4 * math.cos(a)) for a in (i * math.pi / 32 for i in range(17))] + [(10, 30)]
    v = [(x, y, z) for x in (-40, 40) for y, z in prof]; k = len(prof)
    f = [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)]
    m = bpy.data.materials.new("cyclo"); m.use_nodes = True; nt = m.node_tree; N = Noeuds(nt)
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 1
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Object"], sep.inputs[0])
    col = N.mix(N.smooth(sep.outputs[2], -0.5, 2.2), COUL["fond_bas"], COUL["fond_milieu"])
    col = N.mix(N.smooth(sep.outputs[2], 2.2, 5.5), col, COUL["fond_haut"])
    N.l(col, b.inputs["Base Color"]); N.l(col, b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.22
    objet_maillage("cyclo", v, f, m)
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.45, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    cible = lier(bpy.data.objects.new("cible_cam", None))
    # éclairage studio « photo » : clé chaude douce, contre-jours marqués pour les reflets de bord
    for nom, loc, e, taille, coul in (("lum_cle", (-3.0, -4.2, 4.6), 750, 4.0, (1, 0.86, 0.7)),
                                      ("lum_remplissage", (3.6, -3.2, 1.2), 160, 4.0, (0.9, 0.95, 1)),
                                      ("lum_contre", (2.6, 3.2, 3.2), 950, 1.6, (1, 0.8, 0.55)),
                                      ("lum_contre2", (-2.8, 2.8, 2.8), 450, 1.6, (1, 0.9, 0.75)),
                                      ("lum_dessus", (0.3, -0.5, 6.0), 220, 3.0, (1, 0.97, 0.9))):
        ld = bpy.data.lights.new(nom, "AREA"); ld.energy = e; ld.size = taille; ld.color = coul
        lo = lier(bpy.data.objects.new(nom, ld)); lo.location = loc
        tr = lo.constraints.new("TRACK_TO"); tr.target = cible
    vues = {  # position caméra, cible, focale
        "ref": ((-1.2, -6.6, 0.85), (0, 0, 1.36), 80),
        "face": ((0, -6.8, 1.3), (0, 0, 1.38), 75),
        "profil": ((6.8, -0.3, 1.3), (0, 0, 1.38), 75),
        "dos": ((1.5, 6.6, 1.4), (0, 0, 1.38), 75),
        "visage": ((-0.5, -3.2, 2.0), (0.02, 0, 2.05), 85),
        "main": ((-1.4, -2.2, 1.6), (-0.55, -0.1, 1.35), 60),
        "poing": ((-1.15, -1.0, 1.5), (-0.74, -0.14, 1.34), 70),
        "buste": ((-0.6, -3.0, 1.5), (0.05, -0.1, 1.35), 60),
        "bouche": ((-0.3, -2.4, 1.9), (0.08, -0.3, 1.87), 200),
        "visiere": ((-0.6, -2.6, 2.1), (0.3, -0.35, 2.25), 110),
        "sac": ((-0.6, -2.4, 1.4), (0.2, -0.25, 1.2), 70),
        "canne": ((-1.5, -1.6, 2.2), (-0.62, -0.12, 1.98), 80),
    }
    loc, tgt, lens = vues[vue]
    cible.location = tgt
    cd = bpy.data.cameras.new("Camera"); cd.lens = lens
    cam = lier(bpy.data.objects.new("Camera", cd)); cam.location = loc
    cam.constraints.new("TRACK_TO").target = cible
    net = lier(bpy.data.objects.new("mise_au_point", None)); net.location = (0.05, -0.3, 1.75)
    cd.dof.use_dof = True; cd.dof.focus_object = net; cd.dof.aperture_fstop = 5.6
    sc.camera = cam
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.samples = res[2]; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8; sc.cycles.transparent_max_bounces = 8
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.01
    sc.cycles.denoiser = "OPENIMAGEDENOISE"; sc.render.film_transparent = False
    sc.view_settings.exposure = -0.4
    sc.view_settings.view_transform = os.environ.get("VT", "Khronos PBR Neutral"); sc.view_settings.look = os.environ.get("LOOK", "None")
    sc.render.resolution_x, sc.render.resolution_y = res[0], res[1]


def principal():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opt = {}
    i = 0
    while i < len(a):
        if a[i] == "--res":
            opt["res"] = tuple(int(x) for x in a[i + 1:i + 4]); i += 4
        else:
            opt[a[i].lstrip("-")] = a[i + 1]; i += 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    p, rig = construire(costume=opt.get("costume", "1") != "0",
                        pose=None if opt.get("pose") == "repos" else opt.get("pose", "reference"))
    if "expr" in opt:
        expression(rig, opt["expr"])
    if "blend" in opt:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt["blend"]), compress=True)
    if "rendu" in opt:
        studio(sc, opt.get("vue", "ref"), opt.get("res", (720, 900, 32)))
        sc.render.filepath = os.path.abspath(opt["rendu"])
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    principal()
