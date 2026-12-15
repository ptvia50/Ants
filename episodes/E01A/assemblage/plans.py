"""E01A — mise en place 3D des 6 plans (layout).

Unités : 1 H = 1 unité Blender (hauteur d'Ants hors coiffe et antennes, H = 5 mm).
Sources : JSON DA V3 (ANTS_BLD11_12_13_17_V3.json) et minutage CSV DA (ANTS_E01A_P06_minutage.csv).

Chaque plan est une scène Blender (P001..P006) avec sa caméra, ses lumières, son décor
et ses personnages. Tant qu'un chantier n'a pas livré son asset dans
/mnt/project-files/E01A/assets/, un volume provisoire (proxy) aux bonnes cotes le remplace.

Usage :
  python plans.py                 # construit E01A_layout.blend
  python plans.py --apercus       # + une image basse déf par plan (milieu du plan)
"""
import math
import os
import sys

import bpy
from mathutils import Vector, Euler

FPS = 24
ASSETS = "/mnt/project-files/E01A/assets"
SORTIE = "/mnt/project-files/E01A/layout"

# minutage DA (début inclus, fin exclue, secondes)
MINUTAGE = {
    "P001": (0, 8), "P002": (8, 20), "P003": (20, 45),
    "P004": (45, 70), "P005": (70, 95), "P006": (95, 100),
}

# tailles tranchées dans la liaison (H)
TAILLES = {
    "Ants": 1.00, "Zuri": 1.35, "SoeurMoqueuse": 1.35, "SoeurDouce": 1.35,
    "Gardienne": 1.25, "GarconA": 1.12, "GarconB": 1.12, "Princesse": 1.35, "PrincesseA": 1.35, "PrincesseB": 1.35,
}
COULEURS = {
    "Ants": "#A25935", "Zuri": "#D98A2B", "SoeurMoqueuse": "#CA7737",
    "SoeurDouce": "#E6A958", "Gardienne": "#6E5A44", "GarconA": "#2A2220",
    "GarconB": "#2A2220", "Princesse": "#CA7737", "PrincesseA": "#CA7737", "PrincesseB": "#E6A958",
}
AILES = {"Zuri": "#D8CFA8", "SoeurMoqueuse": "#E6D8B6", "SoeurDouce": "#E6D8B6",
         "GarconA": "#CFC6A8", "GarconB": "#CFC6A8", "Princesse": "#E6D8B6", "PrincesseA": "#E6D8B6", "PrincesseB": "#E6D8B6"}

# BLD-12 V3 (repère : origine au milieu du bord proche, X le long de la nervure, Y vers Ants)
PENTE = math.radians(-8)
PRISES = [Vector((-0.17, 0.0, 0.0237)), Vector((0.17, 0.0, -0.0237))]  # projetées sur le bord
BRANCHE_BASSE = (Vector((0, 0, -1.62)), 0.44)
# BLD-13 V3 (repère : centre de la loge, X vers la sortie)
PIEDS_PRINCESSES = [(-1.72222, -1.5), (-0.37778, -1.5), (0.96667, -1.5)]
TRAJET_MALE = [(-1.94444, 0.53333), (2.16667, 0.53333), (3.1, -0.02222)]
SORTIE_NID = Vector((4, 0, 0))
EXT = ['SET_Nid', 'SET_Sortie', 'SET_Nid_fond', 'SET_Nid_reperes', 'SET_Nid_lumieres', 'SET_Nid_cameras']
# noms des collections livrées par les chantiers A et C
NOMS_LIVRES = {"SoeurMoqueuse": "Moqueuse", "SoeurDouce": "Douce"}


def hexa(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (a,)


_MATS = {}


def mat(h, rugo=0.6, trans=0.0):
    cle = (h, rugo, trans)
    if cle not in _MATS:
        m = bpy.data.materials.new("M_" + h.lstrip("#"))
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = hexa(h)
        b.inputs["Roughness"].default_value = rugo
        if trans:
            b.inputs["Alpha"].default_value = 1 - trans
        _MATS[cle] = m
    return _MATS[cle]


def lier(obj, coll):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def collection(nom, parent):
    c = bpy.data.collections.new(nom)
    parent.children.link(c)
    return c


# ------------------------------------------------------------------ assets livrés ou proxys
_CACHE = {}


def asset_livre(sous_dossier, nom_coll):
    """Cherche (récursivement) un .blend livré contenant la collection nom_coll ;
    renvoie la collection liée, ou None si le chantier ne l'a pas encore livrée."""
    if nom_coll in _CACHE:
        return _CACHE[nom_coll]
    d = os.path.join(ASSETS, sous_dossier)
    trouve = None
    for racine, _, fichiers in sorted(os.walk(d)) if os.path.isdir(d) else []:
        for f in sorted(fichiers):
            if not f.endswith(".blend") or trouve:
                continue
            with bpy.data.libraries.load(os.path.join(racine, f), link=True) as (src, dst):
                if nom_coll in src.collections:
                    dst.collections = [nom_coll]
            trouve = next((c for c in bpy.data.collections if c.name == nom_coll and c.library), None)
    _CACHE[nom_coll] = trouve
    return trouve


def instance(coll_src, coll_dst, nom, loc, rot=(0, 0, 0), ech=1.0):
    e = bpy.data.objects.new(nom, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = coll_src
    e.location = loc
    e.rotation_euler = Euler(rot)
    e.scale = (ech,) * 3
    coll_dst.objects.link(e)
    return e


def proxy_perso(nom, coll, loc, rot_z=0.0, ailes=None, suspendu=False):
    """Volume provisoire : tête, thorax, gastre, 4 bras, 2 jambes, aux bonnes proportions."""
    taille = TAILLES[nom]
    racine = bpy.data.objects.new("PRX_" + nom, None)
    coll.objects.link(racine)
    racine.location = loc
    racine.rotation_euler = (0, 0, rot_z)
    m = mat(COULEURS[nom], 0.5)
    k = taille

    def bloc(prim, nm, p, s, matiere=m, r=(0, 0, 0)):
        if prim == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=p)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, location=p)
        o = bpy.context.object
        o.name = nom + "_" + nm
        o.scale = s
        o.rotation_euler = r
        o.data.materials.append(matiere)
        lier(o, coll)
        o.parent = racine
        return o

    # proportions du modèle v8 ramenées à 1 H
    bloc("sphere", "tete", (0, 0, 0.80 * k), (0.17 * k, 0.15 * k, 0.15 * k))
    bloc("sphere", "thorax", (0, 0, 0.56 * k), (0.08 * k, 0.07 * k, 0.11 * k))
    bloc("sphere", "gastre", (0, 0.10 * k, 0.40 * k), (0.11 * k, 0.15 * k, 0.11 * k))
    for s in (1, -1):
        bloc("cyl", "jambe", (0.06 * s * k, 0, 0.18 * k), (0.022 * k, 0.022 * k, 0.18 * k))
        if suspendu:  # bras hauts levés vers les prises
            bloc("cyl", "bras_haut", (0.10 * s * k, 0, 0.85 * k), (0.018 * k, 0.018 * k, 0.17 * k), r=(0, -0.25 * s, 0))
            bloc("cyl", "bras_bas", (0.12 * s * k, -0.05 * k, 0.35 * k), (0.015 * k, 0.015 * k, 0.15 * k), r=(0.3, 0.3 * s, 0))
        else:
            bloc("cyl", "bras_haut", (0.15 * s * k, 0, 0.55 * k), (0.018 * k, 0.018 * k, 0.12 * k), r=(0, 0.6 * s, 0))
            bloc("cyl", "bras_bas", (0.13 * s * k, 0, 0.46 * k), (0.015 * k, 0.015 * k, 0.10 * k), r=(0, 0.7 * s, 0))
    if ailes:
        ma = mat(AILES.get(nom, "#D8CFA8"), 0.3, 0.45)
        ouv = math.radians(28) if ailes == "ouvertes" else math.radians(-80)
        for s in (1, -1):
            for lg, z in ((1.10, 0.84), (0.77, 0.78)):
                bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
                o = bpy.context.object
                o.name = nom + "_aile"
                o.data.materials.append(ma)
                o.scale = (lg * k / taille, 0.28 * lg * k / taille, 1)
                o.location = (s * (0.055 + 0.5 * lg) * k / taille * math.cos(ouv),
                              0.08 * k, z * k + 0.5 * lg * k / taille * math.sin(ouv))
                o.rotation_euler = (math.pi / 2 - 0.2, -s * ouv, 0)
                lier(o, coll)
                o.parent = racine
    return racine


def perso(nom, coll, loc, rot_z=0.0, **kw):
    nom_livre = "CHR_" + NOMS_LIVRES.get(nom, nom)
    livre = asset_livre("A_ants" if nom == "Ants" else "C_persos", nom_livre)
    if livre:
        return instance(livre, coll, nom_livre, loc, (0, 0, rot_z))
    return proxy_perso(nom, coll, loc, rot_z, **kw)


# ------------------------------------------------------------------ décors livrés (chantier B)
def lier_set(sc, fichier, colls, monde_nom, camera_nom=None):
    """Lie dans la scène du plan les sous-collections voulues d'un décor livré, son monde,
    et prend sa caméra comme point de départ. Renvoie True si le décor est livré."""
    chemin = os.path.join(ASSETS, "B_decors", fichier)
    if not os.path.exists(chemin):
        return False
    with bpy.data.libraries.load(chemin, link=True) as (src, dst):
        dst.collections = [c for c in colls if c in src.collections]
        dst.worlds = [monde_nom] if monde_nom in src.worlds else []
    for c in dst.collections:
        if c.name not in sc.collection.children:
            sc.collection.children.link(c)
    if dst.worlds:
        sc.world = dst.worlds[0]
    if camera_nom and camera_nom in bpy.data.objects:
        sc.camera = bpy.data.objects[camera_nom]
    return True


def repere(nom, defaut):
    o = bpy.data.objects.get(nom)
    return o.matrix_world.translation.copy() if o else Vector(defaut)


# ------------------------------------------------------------------ décors (proxys)
def feuille(coll, mouillee=False):
    livre = asset_livre("B_decors", "SET_Feuille")
    if livre:
        return instance(livre, coll, "SET_Feuille", (0, 0, 0))
    # limbe 40 x 15 H : bord proche en Y = 0, limbe vers -Y, pente -8° le long de X
    me = bpy.data.meshes.new("feuille")
    verts, faces = [], []
    n, m = 60, 12
    for i in range(n + 1):
        u = -20 + 40 * i / n
        larg = 15 * (1 - (u / 20) ** 2)
        for j in range(m + 1):
            v = j / m
            y = -v * larg - (7.5 - larg / 2) * 0  # bord proche droit
            x = u * math.cos(PENTE)
            z = -u * math.sin(PENTE) + 0.4 * math.sin(math.pi * v) * (larg / 15)
            verts.append((x, y, z))
    for i in range(n):
        for j in range(m):
            a = i * (m + 1) + j
            faces.append((a, a + m + 1, a + m + 2, a + 1))
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("PRX_Feuille", me)
    o.data.materials.append(mat("#4F7A34", 0.45))
    coll.objects.link(o)
    sol = o.modifiers.new("ep", "SOLIDIFY")
    sol.thickness = 0.03
    # branche basse Ø 0,44 H, le long de X
    c, d = BRANCHE_BASSE
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=d / 2, depth=30, location=c, rotation=(0, math.pi / 2, 0))
    b = lier(bpy.context.object, coll)
    b.name = "PRX_BrancheBasse"
    b.data.materials.append(mat("#73553A", 0.8))
    # branche porteuse Ø 0,9 H au pétiole
    base = Vector((-19.805, -7.5, 2.783))
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.45, depth=30, location=base + Vector((0, -3, 0.6)), rotation=(math.pi / 2, 0, 0.3))
    p = lier(bpy.context.object, coll)
    p.name = "PRX_BranchePorteuse"
    p.data.materials.append(mat("#73553A", 0.8))
    return o


def nid_loge(coll):
    livre = asset_livre("B_decors", "SET_Nid")
    if livre:
        return instance(livre, coll, "SET_Nid", (0, 0, 0))
    m = mat("#3F6B33", 0.6)
    # sol, plafond, fond de la loge 5 x 3 H (profondeur 3 H) ; paroi avant ouverte (coupe)
    for nm, p, s in (("sol", (0, 0, -1.55), (2.6, 1.6, 0.05)),
                     ("plafond", (0, 0, 1.55), (2.6, 1.6, 0.05)),
                     ("fond", (0, 1.55, 0), (2.6, 0.05, 1.6)),
                     ("gauche", (-2.55, 0, 0), (0.05, 1.6, 1.6))):
        bpy.ops.mesh.primitive_cube_add(location=p)
        o = lier(bpy.context.object, coll)
        o.name = "PRX_Loge_" + nm
        o.scale = s
        o.data.materials.append(m)
    # paroi de sortie avec l'ouverture Ø 1,6 H en X = 4 (tunnel de 2,5 H à 4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.8, depth=1.5, location=(3.25, 0, 0), rotation=(0, math.pi / 2, 0))
    t = lier(bpy.context.object, coll)
    t.name = "PRX_Sortie"
    t.data.materials.append(mat("#22403A", 0.9))
    return None


def piste_exterieure(coll):
    livre = asset_livre("B_decors", "SET_Sortie")
    if livre:
        return instance(livre, coll, "SET_Sortie", (0, 0, 0))
    # nid V3 40 x 25 x 15 H (centre X = -16), branche-piste ~10 H depuis la sortie
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=(-16, 0, 0))
    n = lier(bpy.context.object, coll)
    n.name = "PRX_NidExterieur"
    n.scale = (20, 12.5, 7.5)
    n.data.materials.append(mat("#556F3A", 0.6))
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.45, depth=14, location=(10, 0, -1.95), rotation=(0, math.pi / 2, 0))
    b = lier(bpy.context.object, coll)
    b.name = "PRX_Piste"
    b.data.materials.append(mat("#73553A", 0.8))
    # lampe lointaine (fausse lune) : centre 434 H, globe Ø 44 H, à ~800 H
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=22, location=(600, 900, 434))
    l = lier(bpy.context.object, coll)
    l.name = "PRX_Lampe"
    em = bpy.data.materials.new("M_lampe")
    em.use_nodes = True
    bsdf = em.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Emission Color"].default_value = hexa("#FFF2BA")
    bsdf.inputs["Emission Strength"].default_value = 8
    l.data.materials.append(em)


# ------------------------------------------------------------------ caméras, lumières, monde
def camera(sc, coll, pos, cible, focale=35):
    cd = bpy.data.cameras.new("CAM_" + sc.name)
    cd.lens = focale
    cd.clip_start = 0.05
    cd.clip_end = 5000
    c = bpy.data.objects.new("CAM_" + sc.name, cd)
    coll.objects.link(c)
    c.location = pos
    d = Vector(cible) - Vector(pos)
    c.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.camera = c
    return c


def monde(sc, haut, bas, force=1.0):
    w = bpy.data.worlds.new("W_" + sc.name)
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    grad = nt.nodes.new("ShaderNodeTexGradient")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = hexa(bas)
    ramp.color_ramp.elements[1].color = hexa(haut)
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[1].position = 0.75
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = force
    sc.world = w


def soleil(coll, nom, rot, coul, force):
    l = bpy.data.lights.new(nom, "SUN")
    l.energy = force
    l.color = hexa(coul)[:3]
    l.angle = math.radians(8)
    o = bpy.data.objects.new(nom, l)
    o.rotation_euler = Euler([math.radians(a) for a in rot])
    coll.objects.link(o)


def zone(coll, nom, pos, coul, force, taille=3):
    l = bpy.data.lights.new(nom, "AREA")
    l.energy = force
    l.size = taille
    l.color = hexa(coul)[:3]
    o = bpy.data.objects.new(nom, l)
    o.location = pos
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(o)


def scene_plan(nom):
    sc = bpy.data.scenes.new(nom)
    d, f = MINUTAGE[nom]
    sc.frame_start = d * FPS
    sc.frame_end = f * FPS - 1
    sc.render.fps = FPS
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        pass
    coll = collection(nom, sc.collection)
    return sc, coll


# ------------------------------------------------------------------ les 6 plans
def P001():
    """0–8 s : Ants suspendue sous le bord de la feuille par ses 2 mains hautes, bâton au dos ;
    bras bas tendus vers la branche basse hors de portée. Titre seul de 5 à 8 s."""
    sc, c = scene_plan("P001")
    livre = lier_set(sc, "SET_Feuille.blend", ['SET_Feuille_heros', 'SET_Feuille_branches', 'SET_Feuille_fond', 'SET_Feuille_reperes', 'SET_Feuille_lumieres', 'SET_Feuille_cameras'], "ciel_jour", "CAM_P001")
    if not livre:
        feuille(c)
    perso("Ants", c, (0, 0.06, -1.06), suspendu=True)
    if not livre: camera(sc, c, (1.0, 5.5, -2.3), (0, 0, -0.6), 40)
    if not livre: monde(sc, "#8FB8C8", "#2F5A3A", 0.8)
    if not livre: soleil(c, "SOL_jour", (50, 10, 30), "#FFF1D6", 3.0)
    return sc


def P002():
    """8–20 s : Ants au début puis feuille seule (souvenir, bascule vers la nuit). Mika hors champ."""
    sc, c = scene_plan("P002")
    livre = lier_set(sc, "SET_Feuille.blend", ['SET_Feuille_heros', 'SET_Feuille_branches', 'SET_Feuille_fond', 'SET_Feuille_reperes', 'SET_Feuille_lumieres', 'SET_Feuille_cameras'], "ciel_jour", "CAM_P002")
    if not livre:
        feuille(c)
    perso("Ants", c, (0, 0.06, -1.06), suspendu=True)
    if not livre: camera(sc, c, (6, 14, 1.5), (0, -4, -0.5), 35)
    if not livre: monde(sc, "#102842", "#174844", 0.5)
    if not livre: soleil(c, "SOL_lune", (60, 0, -40), "#BFD4FF", 0.6)
    return sc


def P003():
    """20–45 s : Zuri et les deux sœurs dans la loge (A, Z, B)."""
    sc, c = scene_plan("P003")
    livre = lier_set(sc, "SET_Nid.blend", ['SET_Loge', 'SET_Nid_coupe', 'SET_Nid_fond', 'SET_Nid_reperes', 'SET_Nid_lumieres', 'SET_Nid_cameras'], "ciel_crepuscule", "CAM_P003")
    if not livre:
        nid_loge(c)
    noms = ("SoeurMoqueuse", "Zuri", "SoeurDouce")
    for nm, (x, z) in zip(noms, PIEDS_PRINCESSES):
        perso(nm, c, (x, 0, z), ailes="repliees")
    if not livre: camera(sc, c, (-0.38, -7.5, -0.4), (-0.38, 0, -0.6), 35)
    if not livre: monde(sc, "#1A2A24", "#0E1A16", 0.3)
    if not livre: zone(c, "ZONE_chaude", (-1.5, -3, 1.2), "#FFD9A0", 120, 2.5)
    if not livre: zone(c, "ZONE_sortie", (3.5, -1, 0.3), "#8FB8C8", 40, 1.5)
    return sc


def P004():
    """45–70 s : la Gardienne et les garçons du nid, ailes repliées ; un garçon passe au-dessus du groupe."""
    sc, c = scene_plan("P004")
    livre = lier_set(sc, "SET_Nid.blend", ['SET_Loge', 'SET_Nid_coupe', 'SET_Nid_fond', 'SET_Nid_reperes', 'SET_Nid_lumieres', 'SET_Nid_cameras'], "ciel_crepuscule", "CAM_P004")
    if not livre:
        nid_loge(c)
    perso("Gardienne", c, (-1.9, -0.3, -1.5))
    perso("GarconA", c, (-0.8, 0.4, -1.5), ailes="repliees")
    g = perso("GarconB", c, (TRAJET_MALE[0][0], 0.2, TRAJET_MALE[0][1] - 0.56), ailes="repliees")
    perso("Zuri", c, (1.2, -0.2, -1.5), ailes="repliees")
    # trajet du garçon (axe indicatif DA) : clés aux 3 points
    d, f = MINUTAGE["P004"]
    t = [d * FPS + 6 * FPS, d * FPS + 12 * FPS, d * FPS + 14 * FPS]
    for fr, (x, z) in zip(t, TRAJET_MALE):
        g.location = (x, 0.2, z - 0.56)
        g.keyframe_insert("location", frame=fr)
    if not livre: camera(sc, c, (0.0, -7.5, -0.2), (0.0, 0, -0.4), 32)
    if not livre: monde(sc, "#1A2A24", "#0E1A16", 0.3)
    if not livre: zone(c, "ZONE_chaude", (-1.5, -3, 1.2), "#FFD9A0", 120, 2.5)
    if not livre: zone(c, "ZONE_sortie", (3.5, -1, 0.3), "#8FB8C8", 40, 1.5)
    return sc


def piste(t):
    """Point du dessus de la piste, t = 0 à la sortie du nid, t = 1 au bord du saut (BORD_SAUT)."""
    p0 = repere("SORTIE_CENTRE", (4, 0, 0)) + Vector((0.6, 0, -0.75))
    p1 = repere("BORD_SAUT", (14.5, 1.6, -0.45))
    return p0.lerp(p1, t)


def cap_piste():
    d = repere("BORD_SAUT", (14.5, 1.6, -0.45)) - repere("SORTIE_CENTRE", (4, 0, 0))
    return math.atan2(d.y, d.x) - math.pi / 2  # le personnage regarde vers le bout de la piste


def P005():
    """70–95 s : dehors, crépuscule après la pluie ; Zuri et Sœur douce devant les princesses ailées."""
    sc, c = scene_plan("P005")
    livre = lier_set(sc, "SET_Nid.blend", EXT, "ciel_crepuscule", "CAM_P005")
    if not livre:
        piste_exterieure(c)
    cap = cap_piste()
    perso("Zuri", c, piste(0.55), rot_z=cap, ailes="ouvertes")
    perso("SoeurDouce", c, piste(0.47), rot_z=cap, ailes="ouvertes")
    # branche Ø 0,9 H : les princesses de fond en file indienne derrière elles (24 au plus)
    for i in range(24):
        perso("PrincesseA" if i % 2 else "PrincesseB", c, piste(0.40 - i * 0.016),
              rot_z=cap + 0.1 * (i % 3), ailes="ouvertes")
    if not livre:
        camera(sc, c, (9.5, -8, -0.4), (8.5, 0, -0.6), 35)
        monde(sc, "#102842", "#B57D80", 0.6)
        soleil(c, "SOL_crepuscule", (80, 0, 60), "#B57D80", 1.2)
    return sc


def P006():
    """95–100 s : la Gardienne dégage le passage ; Zuri au bord, ailes ouvertes, yeux fermés ; noir."""
    sc, c = scene_plan("P006")
    livre = lier_set(sc, "SET_Nid.blend", EXT, "ciel_crepuscule", "CAM_P006")
    if not livre:
        piste_exterieure(c)
    cap = cap_piste()
    perso("Gardienne", c, piste(0.82) + Vector((0, 0.5, 0)), rot_z=cap + 0.9)
    perso("Zuri", c, piste(0.97), rot_z=cap, ailes="ouvertes")
    if not livre:
        camera(sc, c, (16.5, -4.5, -0.6), (13.4, 0, -0.7), 40)
        monde(sc, "#102842", "#B57D80", 0.6)
        soleil(c, "SOL_crepuscule", (80, 0, 60), "#B57D80", 1.2)
    return sc


PLANS = [P001, P002, P003, P004, P005, P006]


def construire():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scenes = [p() for p in PLANS]
    os.makedirs(SORTIE, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SORTIE, "E01A_layout.blend"))
    return scenes


def apercus(scenes):
    for sc in scenes:
        sc.frame_set((sc.frame_start + sc.frame_end) // 2)
        sc.render.filepath = os.path.join(SORTIE, f"apercu_{sc.name}.png")
        with bpy.context.temp_override(scene=sc):
            bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    s = construire()
    if "--apercus" in sys.argv:
        apercus(s)
