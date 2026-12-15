"""SET_Feuille – E01A P001 et P002 : la feuille de manguier, sa branche porteuse et la branche basse hors de portée.

Repère (JSON DA BLD-12 V3) : origine = ancre, au milieu du bord proche de la feuille ; X suit la nervure projetée
(base vers -X, pointe vers +X) ; Y vers Ants (Ants pend du côté +Y) ; Z haut. Pente de la feuille −8° (la pointe
descend). Feuille 40 × 15 H. Prises des deux mains hautes projetées sur le bord (Y = 0), écart 0,34 H.
Branche porteuse Ø 0,9 H. Branche basse Ø 0,44 H, centre 1,62 H sous l'ancre : dessus à 1,40 H sous le bord.
"""
import bpy, math, random
from mathutils import Vector, Matrix, Euler
from commun import (COTES, hexa, collection, ranger, vide, camera, lampe, soleil, monde_degrade, mat_mangue,
                    mat_ecorce, feuille_mangue, petiole, branche, bouquet, kelvin)

C12 = COTES["BLD12"]
PENTE = math.radians(-C12["inclination_deg"])  # 8° : la pointe descend
L, W = C12["blade_length"], C12["max_width"]


def vers_monde(p_local):
    """Repère de construction de la feuille (x en travers, y le long depuis la base, z haut) -> repère BLD-12."""
    x, y, z = p_local
    u = y - L / 2
    Y = -W / 2 - x  # bord proche (x = -demi-largeur) en Y = 0 au milieu
    X = u * math.cos(PENTE) + z * math.sin(PENTE)
    Z = -u * math.sin(PENTE) + z * math.cos(PENTE)
    return (X, Y, Z)


def demi_largeur_bld12(s):
    """Bord du JSON : demi-largeur 7,5 (1 − (u/20)²), base en coin et pointe acuminée hors de la zone des prises."""
    u = (s - 0.5) * 2
    w = (W / 2) * (1 - u * u)
    if s > 0.8:
        w *= 1 - 0.45 * ((s - 0.8) / 0.2) ** 1.4
    if s < 0.08:
        w *= (s / 0.08) ** 0.6
    return w


def construire(sc, eclairage="jour"):
    racine = collection("SET_Feuille")
    c_feuille = collection("SET_Feuille_heros", racine)
    c_bois = collection("SET_Feuille_branches", racine)
    c_fond = collection("SET_Feuille_fond", racine)
    c_rep = collection("SET_Feuille_reperes", racine)
    c_lum = collection("SET_Feuille_lumieres", racine)
    c_cam = collection("SET_Feuille_cameras", racine)

    m_f = mat_mangue("feuille_heros", paires=24, translu=0.45)
    m_fd = mat_mangue("feuille_heros_envers", envers=True, paires=24, translu=0.6)
    m_e = mat_ecorce("ecorce_porteuse")
    m_fond = mat_mangue("feuille_fond", vert=(0.02, 0.06, 0.012), clair=(0.06, 0.12, 0.02), paires=18)
    m_jeune = mat_mangue("feuille_jeune", vert=(0.10, 0.06, 0.012), clair=(0.25, 0.12, 0.03),
                         nervure=(0.4, 0.25, 0.1), paires=16)  # jeunes feuilles de manguier : bronze-rouge

    # ---- la feuille héros : bord proche exactement à la cote (pas de bord qui retombe à l'endroit des prises)
    f = feuille_mangue("FEUILLE_P001", L, W, m_f, largeur=demi_largeur_bld12, ns=200, nv=40, bombe=0.045,
                       tombe=0.0, relief=0.05, ep=0.07, graine=11, mat_dessous=m_fd,
                       deform=lambda p, s, v: vers_monde(p))
    ranger(f, c_feuille)

    # ---- pétiole et branche porteuse (Ø 0,9 H) côté base
    base = Vector(C12["base"])  # (−19,8 ; −7,5 ; 2,78)
    accroche = base + Vector((-4.0, -0.6, 1.0))
    for o in petiole("PETIOLE_P001", accroche, base + Vector((0.4, 0, 0.05)), 0.32, 0.2, m_e, coude=0.12):
        ranger(o, c_bois)
    r_p = C12["carrier_diameter"] / 2
    pts = [(-26.0, 28.0, 9.0), (-25.0, 10.0, 6.0), (accroche.x - r_p * 0.9, accroche.y, accroche.z - 0.1),
           (-23.0, -18.0, 3.5), (-20.5, -34.0, 4.5)]
    for o in branche("BRANCHE_PORTEUSE", pts, [r_p * 1.5, r_p * 1.2, r_p, r_p * 0.9, r_p * 0.75], m_e, seg=24):
        ranger(o, c_bois)
    # autres feuilles du même rameau (en verticille, comme chez le manguier)
    rnd = random.Random(5)
    from commun import _catmull
    axe = _catmull(pts, 16)
    rameau = [(0.22, 160, 25), (0.40, 195, -15), (0.66, 150, 15), (0.80, 230, -30), (0.30, 20, 35), (0.55, 340, 20)]
    for k, (t, az, el) in enumerate(rameau):
        c = axe[int(t * (len(axe) - 1))]
        d = Euler((math.radians(el), 0, math.radians(az))).to_matrix() @ Vector((0, 1, 0))
        pied = c + d * (r_p * 0.9)
        bout = pied + d * 3.0
        for o in petiole(f"PETIOLE_RAMEAU_{k}", pied, bout, 0.22, 0.14, m_e, coude=0.1):
            ranger(o, c_bois)
        fl = feuille_mangue(f"FEUILLE_RAMEAU_{k}", rnd.uniform(34, 44), rnd.uniform(11, 15), m_f, ns=60, nv=14,
                            bombe=0.06, tombe=0.12, ep=0.06, graine=20 + k, mat_dessous=m_fd, onde=0.15)
        fl.rotation_euler = (math.radians(el), 0, math.radians(az))
        fl.location = bout
        ranger(fl, c_feuille)
    # jeune pousse bronze au bout du rameau
    for k in range(3):
        fl = feuille_mangue(f"FEUILLE_JEUNE_{k}", 14 + 3 * k, 3.2, m_jeune, ns=40, nv=8, bombe=0.12, tombe=0.4,
                            ep=0.04, graine=40 + k)
        fl.rotation_euler = (math.radians(-70 + 8 * k), math.radians(10 * k - 10), math.radians(180 + 25 * k))
        fl.location = (-20.6, -34.5, 4.6)
        ranger(fl, c_feuille)

    # ---- branche basse Ø 0,44 H, centre 1,62 H sous l'ancre, à peu près le long de X sous Ants
    cb = Vector(C12["lower_branch_center"]); r_b = C12["lower_branch_diameter"] / 2
    dirb = Vector((0.82, -0.57, 0.0))  # en biais sous Ants (diagonale de l'animatique)
    pts_b = [tuple(cb + dirb * t + Vector((0, 0, dz))) for t, dz in
             ((-30, -9.0), (-16, -3.4), (-7, -0.75), (0, 0.0), (6.5, 0.08), (12.5, -0.3), (17, -0.9))]
    for o in branche("BRANCHE_BASSE", pts_b, [0.55, 0.36, 0.25, r_b, 0.2, 0.17, 0.13], m_e, seg=18):
        ranger(o, c_bois)
    for k, (az, el) in enumerate([(35, 10), (-30, 20), (80, -5)]):
        fl = feuille_mangue(f"FEUILLE_BASSE_{k}", 22 + 4 * k, 7 + k, m_f, ns=50, nv=12, bombe=0.06, tombe=0.15,
                            ep=0.05, graine=60 + k, mat_dessous=m_fd, onde=0.1)
        fl.rotation_euler = (math.radians(-el), 0, math.radians(az - 125))
        fl.location = pts_b[-1]
        ranger(fl, c_feuille)

    # ---- repères pour l'animation (empties)
    ancre = vide("ANCRE_P001", C12["anchor"], c_rep)
    for nom, g in zip(("PRISE_HAUTE_1", "PRISE_HAUTE_2"), C12["grips"]):
        # projection sur le bord (Y = 0) en gardant X, Z et l'écart (décision BLD 15/12)
        vide(nom, (g[0], 0.0, g[2]), c_rep)
    vide("BRANCHE_BASSE_DESSUS", (cb.x, cb.y, cb.z + r_b), c_rep)

    # ---- fond : canopée (instances), troncs lointains, sol très bas
    # canopée lointaine : grosses touffes très floues qui dessinent des collines vert sombre (cf. animatique)
    for k, (c, r, n) in enumerate([((-350, -900, -280), 320, 520), ((420, -1000, -320), 360, 520),
                                   ((0, -1350, -150), 420, 520), ((-950, -500, -380), 320, 380),
                                   ((950, -600, -400), 320, 380), ((100, 950, -380), 420, 380)]):
        bouquet(f"FOND_{k}", c_fond, c, r, n, m_fond, graine=100 + k, taille=(3.0, 5.0))
    m_tronc = mat_ecorce("ecorce_lointaine", fonce=(0.02, 0.015, 0.012), clair=(0.06, 0.045, 0.03))
    for k, pts_t in enumerate([[(-250, -700, -1500), (-230, -650, -600), (-200, -600, -150)],
                               [(350, -850, -1500), (330, -800, -600), (300, -760, -200)]]):
        for o in branche(f"TRONC_{k}", pts_t, [40, 30, 20], m_tronc, seg=20):
            ranger(o, c_fond)

    # ---- éclairage
    lum = {}
    if eclairage == "jour":
        monde_degrade("ciel_jour", hexa("#8FC3D6"), hexa("#E9E2C2"), hexa("#4B6B3E"), force=1.0,
                      astre=((0.35, -0.75, 0.55), (1.0, 0.85, 0.6), 40.0, 300))
        lum["soleil"] = soleil("SOLEIL", (0.35, -0.75, 0.55), 3.5, kelvin(5200), angle=1.0, coll=c_lum)
        lum["rebond"] = lampe("REBOND_VERT", "AREA", (2, 8, -6), 400, (0.55, 0.8, 0.45), taille=8, cible=(0, 0, -0.5),
                              coll=c_lum)
    else:  # nuit (raccord P002 vers le souvenir)
        monde_degrade("ciel_nuit", hexa("#102842"), hexa("#2A4560"), hexa("#071820"), force=0.6,
                      astre=((-0.3, -0.6, 0.55), (0.8, 0.85, 1.0), 8.0, 900), etoiles=1.5)
        lum["lune"] = soleil("LUNE", (-0.3, -0.6, 0.55), 0.5, (0.65, 0.75, 1.0), angle=0.6, coll=c_lum)
        lum["rebond"] = lampe("REBOND_NUIT", "AREA", (2, 8, -6), 60, (0.4, 0.55, 0.8), taille=8, cible=(0, 0, -0.5),
                              coll=c_lum)

    # ---- caméras de contrôle (cadrages de l'animatique)
    cams = {}
    # P001 : Ants pend au bord, vue de face légèrement en contre-plongée, feuille en plafond, branche basse en bas
    cams["P001"] = camera("CAM_P001", 22, (1.0, 4.4, -1.05), (0.0, 0.1, -0.85), fstop=22, coll=c_cam)
    # P002 : on recule : toute la feuille, le vide et la branche basse
    cams["P002"] = camera("CAM_P002", 24, (12.0, 30.0, -12.0), (0.0, 0.0, -0.5), fstop=5.6, coll=c_cam)
    # Contrôle : profil de la feuille (pente −8°, vide de 1,40 H)
    cams["PROFIL"] = camera("CAM_PROFIL", 50, (0.0, 14.0, -0.7), (0.0, 0.0, -0.7), fstop=0, coll=c_cam)
    # Contrôle matières : dessous du limbe et écorce de la branche basse en gros plan
    cams["DESSOUS"] = camera("CAM_DESSOUS", 35, (1.2, -1.0, -1.3), (0.0, -3.5, 0.15), fstop=16, coll=c_cam)
    return racine, cams, lum
