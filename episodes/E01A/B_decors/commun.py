"""ANTS E01A – décors : outils communs (Blender 5.3, tout en code).

Unités : 1 unité Blender = 1 H = hauteur d'Ants hors coiffe et antennes = 5 mm.
Repère : Z haut. Les cotes viennent du JSON DA « ANTS_BLD11_12_13_17_V3.json » (copie : cotes_v3.json).
"""
import bpy, bmesh, math, random, os, sys, json
from mathutils import Vector, Matrix, Euler, noise

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(ICI, "..", "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "personnage"))
from outils import Noeuds, lier, objet_maillage, materiau  # noqa: E402

ECHELLE_OUVERTURE = 0.005
COTES = json.load(open(os.path.join(ICI, "cotes_v3.json")))


def hexa(h):
    """#RRGGBB (sRGB) -> RGB linéaire."""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def scene_vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def collection(nom, parent=None):
    c = bpy.data.collections.new(nom)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def ranger(o, coll):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o)
    return o


def vide(nom, loc=(0, 0, 0), coll=None):
    e = bpy.data.objects.new(nom, None); e.location = loc
    (coll or bpy.context.scene.collection).objects.link(e)
    return e


def kelvin(K):
    t = K / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.1 if t <= 66 else 288.1 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)
    return tuple(max(0, min(1, c / 255.0)) ** 2.2 for c in (r, g, b))


def camera(nom, lens, loc, cible, fstop=4.0, coll=None, focus=None):
    cd = bpy.data.cameras.new(nom); cd.lens = lens; cd.sensor_width = 36
    cam = bpy.data.objects.new(nom, cd); cam.location = loc
    (coll or bpy.context.scene.collection).objects.link(cam)
    c = vide(nom + "_cible", cible, coll)
    tr = cam.constraints.new("TRACK_TO"); tr.target = c
    cd.dof.use_dof = fstop > 0
    # Cycles n'applique pas l'échelle d'unité à l'ouverture : on ramène l'ouverture réelle (objectif macro,
    # 1 H = 5 mm) à l'échelle de la scène (1 H = 1 unité), soit f / 200.
    cd.dof.aperture_fstop = max(fstop * ECHELLE_OUVERTURE, 0.001)
    if focus is None:
        cd.dof.focus_object = c
    else:
        cd.dof.focus_distance = focus
    cd.clip_start = 0.02; cd.clip_end = 3000
    return cam


def lampe(nom, type_, loc, energie, coul=(1, 1, 1), taille=1.0, cible=None, coll=None):
    ld = bpy.data.lights.new(nom, type_); ld.energy = energie; ld.color = coul
    if type_ == "AREA":
        ld.size = taille
    elif type_ == "SUN":
        ld.angle = math.radians(taille)
    else:
        ld.shadow_soft_size = taille
    o = bpy.data.objects.new(nom, ld); o.location = loc
    (coll or bpy.context.scene.collection).objects.link(o)
    if cible is not None:
        tr = o.constraints.new("TRACK_TO")
        tr.target = cible if isinstance(cible, bpy.types.Object) else vide(nom + "_c", cible, coll)
    return o


def soleil(nom, direction_vers_soleil, energie, coul, angle=2.0, coll=None):
    d = Vector(direction_vers_soleil).normalized()
    ld = bpy.data.lights.new(nom, "SUN"); ld.energy = energie; ld.color = coul; ld.angle = math.radians(angle)
    o = bpy.data.objects.new(nom, ld)
    (coll or bpy.context.scene.collection).objects.link(o)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return o


def monde_degrade(nom, haut, horizon, bas, force=1.0, astre=None, etoiles=0.0):
    """Ciel : dégradé vertical bas -> horizon -> haut ; astre = (direction, couleur, force, finesse) ; étoiles."""
    w = bpy.data.worlds.new(nom); bpy.context.scene.world = w
    nt = w.node_tree; N = Noeuds(nt); bg = nt.nodes["Background"]
    tc = N.n("ShaderNodeTexCoord")
    nz = N.n("ShaderNodeVectorMath"); nz.operation = "NORMALIZE"; N.l(tc.outputs["Generated"], nz.inputs[0])
    sep = N.n("ShaderNodeSeparateXYZ"); N.l(nz.outputs[0], sep.inputs[0])
    z = sep.outputs[2]
    c = N.mix(N.smooth(z, -0.25, 0.02), bas, horizon)
    c = N.mix(N.smooth(z, 0.0, 0.45), c, haut)
    if astre is not None:
        d, ac, af, fin = astre
        dp = N.n("ShaderNodeVectorMath"); dp.operation = "DOT_PRODUCT"; N.l(nz.outputs[0], dp.inputs[0])
        dp.inputs[1].default_value = tuple(Vector(d).normalized())
        mx = N.math("MAXIMUM", dp.outputs["Value"], 0.0)
        halo = N.math("POWER", mx, fin)
        disque = N.smooth(mx, 0.99985, 0.99992)
        k = N.math("ADD", N.math("MULTIPLY", halo, af * 0.15), N.math("MULTIPLY", disque, af))
        ad = N.n("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs[0].default_value = 1
        N.l(c, ad.inputs[6])
        sc = N.n("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs[0].default_value = ac
        N.l(k, sc.inputs["Scale"]); N.l(sc.outputs[0], ad.inputs[7]); c = ad.outputs[2]
    if etoiles > 0:
        vo = N.n("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 260
        N.l(nz.outputs[0], vo.inputs["Vector"])
        e = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(vo.outputs["Distance"], 0.0, 0.035)), etoiles)
        e = N.math("MULTIPLY", e, N.smooth(z, 0.12, 0.5))
        ad = N.n("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs[0].default_value = 1
        N.l(c, ad.inputs[6]); N.l(e, ad.inputs[7]); c = ad.outputs[2]
    N.l(c, bg.inputs[0]); bg.inputs[1].default_value = force
    return w


# ------------------------------------------------------------------ matériaux
def mat_mangue(nom, vert=(0.030, 0.085, 0.012), clair=(0.10, 0.20, 0.025), nervure=(0.32, 0.36, 0.10),
               paires=22, mouille=0.0, translu=0.3, envers=False):
    """Feuille de manguier réaliste. UV : u en travers (0..1, nervure en 0.5), v le long (0 = pétiole, 1 = pointe).
    Nervure centrale jaune-vert saillante, ~22 paires de nervures latérales presque droites qui se rejoignent
    près du bord, réseau fin, cuticule cireuse brillante (plus brillante si mouillée), translucidité."""
    m = materiau(nom, vert, 0.4)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    uvn = N.n("ShaderNodeUVMap"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(uvn.outputs[0], sep.inputs[0])
    u = N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", sep.outputs[0], 2.0), 1.0))
    v = sep.outputs[1]
    lc = N.math("ADD", 0.008, N.math("MULTIPLY", N.math("SUBTRACT", 1.0, v), 0.022))
    centrale = N.math("SUBTRACT", 1.0, N.smooth(N.math("DIVIDE", u, lc), 0.55, 1.0))
    ph = N.math("SUBTRACT", v, N.math("MULTIPLY", N.math("POWER", u, 1.15), 0.10))
    fr = N.math("FRACT", N.math("MULTIPLY", ph, float(paires)))
    tri = N.math("ABSOLUTE", N.math("SUBTRACT", fr, 0.5))
    ep = N.math("SUBTRACT", 0.07, N.math("MULTIPLY", u, 0.045))
    lat = N.math("SUBTRACT", 1.0, N.smooth(N.math("DIVIDE", N.math("SUBTRACT", 0.5, tri), ep), 0.55, 1.0))
    lat = N.math("MULTIPLY", lat, N.math("SUBTRACT", 1.0, N.smooth(u, 0.80, 0.93)))
    lat = N.math("MULTIPLY", lat, N.smooth(u, 0.02, 0.06))
    # veine marginale (les nervures se rejoignent près du bord)
    marg = N.math("SUBTRACT", 1.0, N.smooth(N.math("ABSOLUTE", N.math("SUBTRACT", u, 0.9)), 0.004, 0.018))
    # réseau tertiaire : coordonnées objet (échelle réelle, pas d'étirement UV), déformées par un bruit
    # pour casser toute régularité ; mailles fines (~0,15 H), traits doux et peu contrastés
    tco = N.n("ShaderNodeTexCoord")
    dis = N.n("ShaderNodeTexNoise", in_Scale=1.2, in_Detail=4.0)
    N.l(tco.outputs["Object"], dis.inputs["Vector"])
    vd = N.n("ShaderNodeMix"); vd.data_type = "VECTOR"; vd.inputs[0].default_value = 0.35
    N.l(tco.outputs["Object"], vd.inputs[4]); N.l(dis.outputs["Color"], vd.inputs[5])
    vo = N.n("ShaderNodeTexVoronoi", in_Scale=6.5, feature="DISTANCE_TO_EDGE"); vo.inputs["Randomness"].default_value = 1.0
    N.l(vd.outputs[1], vo.inputs["Vector"])
    vo2 = N.n("ShaderNodeTexVoronoi", in_Scale=17.0, feature="DISTANCE_TO_EDGE"); vo2.inputs["Randomness"].default_value = 1.0
    N.l(vd.outputs[1], vo2.inputs["Vector"])
    areole = N.math("MAXIMUM", N.math("SUBTRACT", 1.0, N.smooth(vo.outputs["Distance"], 0.0, 0.025)),
                    N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(vo2.outputs["Distance"], 0.0, 0.02)), 0.5))
    areole = N.math("MULTIPLY", areole, N.smooth(dis.outputs["Fac"], 0.3, 0.6))
    ner = N.math("MAXIMUM", centrale, N.math("MULTIPLY", lat, 0.9))
    ner = N.math("MAXIMUM", ner, N.math("MULTIPLY", marg, 0.35))
    bruit = N.n("ShaderNodeTexNoise", in_Scale=4.0, in_Detail=8.0); N.l(uvn.outputs[0], bruit.inputs["Vector"])
    tache = N.n("ShaderNodeTexNoise", in_Scale=22.0, in_Detail=5.0); N.l(uvn.outputs[0], tache.inputs["Vector"])
    fond = N.mix(N.math("MULTIPLY", N.smooth(u, 0.2, 1.0), 0.45), vert, clair)
    fond = N.mix(N.math("MULTIPLY", bruit.outputs["Fac"], 0.55), fond, tuple(c * 0.65 for c in vert))
    fond = N.mix(N.math("MULTIPLY", N.smooth(u, 0.93, 1.0), 0.6), fond, (clair[0] * 1.6, clair[1] * 1.2, clair[2] * 0.5))
    fond = N.mix(N.math("MULTIPLY", N.smooth(tache.outputs["Fac"], 0.68, 0.76), 0.3), fond, (0.12, 0.10, 0.02))
    if envers:
        fond = N.mix(0.45, fond, (0.16, 0.22, 0.10))
        nervure = (0.42, 0.48, 0.2)
    col = N.mix(N.math("MULTIPLY", areole, 0.05), fond, nervure)
    col = N.mix(N.math("MULTIPLY", ner, 0.9), col, nervure)
    N.l(col, b.inputs["Base Color"])
    gonfle = N.math("MULTIPLY", N.math("SUBTRACT", 0.5, tri), 2.0)
    grain = N.n("ShaderNodeTexNoise", in_Scale=900.0, in_Detail=3.0); N.l(uvn.outputs[0], grain.inputs["Vector"])
    h = N.math("ADD", N.math("MULTIPLY", ner, 0.9), N.math("MULTIPLY", gonfle, 0.25))
    h = N.math("ADD", h, N.math("ADD", N.math("MULTIPLY", areole, 0.04), N.math("MULTIPLY", grain.outputs["Fac"], 0.05)))
    bp = N.n("ShaderNodeBump", in_Strength=0.9 if envers else 0.5, in_Distance=0.08 if envers else 0.06)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    rug = 0.38 - 0.12 * mouille
    N.l(N.mix(ner, (rug, rug, rug), (rug + 0.15,) * 3), b.inputs["Roughness"])
    b.inputs["Coat Weight"].default_value = 0.2 + 0.35 * mouille
    b.inputs["Coat Roughness"].default_value = 0.25 - 0.12 * mouille
    b.inputs["Specular IOR Level"].default_value = 0.5
    b.inputs["Sheen Weight"].default_value = 0.15
    out = nt.nodes["Material Output"]
    tl = N.n("ShaderNodeBsdfTranslucent")
    N.l(N.mix(0.65, col, (0.42, 0.62, 0.08)), tl.inputs["Color"])
    N.l(bp.outputs["Normal"], tl.inputs["Normal"])
    mx = N.n("ShaderNodeMixShader", in_0=translu)
    N.l(b.outputs[0], mx.inputs[1]); N.l(tl.outputs[0], mx.inputs[2]); N.l(mx.outputs[0], out.inputs["Surface"])
    return m


def mat_ecorce(nom="ecorce", fonce=(0.035, 0.024, 0.016), clair=(0.16, 0.115, 0.075), mouille=0.0, lichen=0.25,
               fissures=0.45):
    """Écorce de jeune branche de manguier : brun-gris, fines fissures longitudinales, lenticelles, lichen."""
    m = materiau(nom, fonce, 0.8)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 1)
    N.l(tc.outputs["UV"], mp.inputs[0])
    mp2 = N.n("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (14.0, 0.9, 1)
    N.l(tc.outputs["UV"], mp2.inputs[0])
    # fibres : bruit très étiré le long de la branche (pas de cellules), + fines stries
    fis = N.n("ShaderNodeTexNoise", in_Scale=3.0, in_Detail=12.0, in_Roughness=0.65); N.l(mp2.outputs[0], fis.inputs["Vector"])
    no = N.n("ShaderNodeTexNoise", in_Scale=9.0, in_Detail=10.0); N.l(mp.outputs[0], no.inputs["Vector"])
    lent = N.n("ShaderNodeTexVoronoi", in_Scale=12.0); lent.inputs["Randomness"].default_value = 1.0; N.l(mp.outputs[0], lent.inputs["Vector"])
    li = N.n("ShaderNodeTexNoise", in_Scale=5.0, in_Detail=6.0); N.l(mp.outputs[0], li.inputs["Vector"])
    col = N.mix(no.outputs["Fac"], fonce, clair)
    stri = N.smooth(fis.outputs["Fac"], 0.35, 0.5)
    col = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, stri), fissures), col, tuple(c * 0.55 for c in fonce))
    col = N.mix(N.math("MULTIPLY", N.math("SUBTRACT", 1.0, N.smooth(lent.outputs["Distance"], 0.02, 0.045)), 0.6), col, (0.30, 0.25, 0.17))
    col = N.mix(N.math("MULTIPLY", N.smooth(li.outputs["Fac"], 0.62, 0.70), lichen), col, (0.25, 0.30, 0.20))
    N.l(col, b.inputs["Base Color"])
    h = N.math("ADD", N.math("MULTIPLY", fis.outputs["Fac"], 0.8 * fissures + 0.2), N.math("MULTIPLY", no.outputs["Fac"], 0.3))
    bp = N.n("ShaderNodeBump", in_Strength=0.7, in_Distance=0.05)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.85 - 0.4 * mouille
    b.inputs["Coat Weight"].default_value = 0.4 * mouille
    b.inputs["Coat Roughness"].default_value = 0.25
    return m


def mat_soie(nom="soie", coul=(0.80, 0.74, 0.60), alpha=1.0, fils=True):
    """Soie de larve : ivoire, fibreuse, translucide, avec un lustre doux (sheen)."""
    m = materiau(nom, coul, 0.45)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    if fils:
        tc = N.n("ShaderNodeTexCoord")
        wv = N.n("ShaderNodeTexWave", in_Scale=40.0, in_Distortion=6.0, in_Detail=6.0)
        wv.wave_profile = "SAW"; N.l(tc.outputs["Object"], wv.inputs["Vector"])
        no = N.n("ShaderNodeTexNoise", in_Scale=6.0); N.l(tc.outputs["Object"], no.inputs["Vector"])
        col = N.mix(N.math("MULTIPLY", wv.outputs["Fac"], 0.35), coul, tuple(c * 0.75 for c in coul))
        col = N.mix(N.math("MULTIPLY", no.outputs["Fac"], 0.3), col, (0.62, 0.58, 0.45))
        pl = N.n("ShaderNodeTexNoise", in_Scale=1.5, in_Detail=6.0, in_Roughness=0.7)
        N.l(tc.outputs["Object"], pl.inputs["Vector"])
        col = N.mix(N.math("MULTIPLY", N.smooth(pl.outputs["Fac"], 0.4, 0.65), 0.55), col, tuple(c * 0.45 for c in coul))
        fin = N.n("ShaderNodeTexWave", in_Scale=6.0, in_Distortion=12.0, in_Detail=8.0)
        N.l(tc.outputs["Object"], fin.inputs["Vector"])
        col = N.mix(N.math("MULTIPLY", N.smooth(fin.outputs["Fac"], 0.75, 0.95), 0.4), col, tuple(min(1, c * 1.3) for c in coul))
        N.l(col, b.inputs["Base Color"])
        bp = N.n("ShaderNodeBump", in_Strength=0.3, in_Distance=0.01)
        N.l(wv.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Sheen Weight"].default_value = 0.5; b.inputs["Sheen Roughness"].default_value = 0.5
    b.inputs["Roughness"].default_value = 0.7
    b.inputs["Subsurface Weight"].default_value = 0.25
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.9, 0.7); b.inputs["Subsurface Scale"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.15
    b.inputs["Alpha"].default_value = alpha
    return m


def mat_eau(nom="goutte", reflet="#D4ECFF"):
    """Eau de pluie : verre IOR 1,33, très légèrement teintée du reflet froid #D4ECFF."""
    m = bpy.data.materials.new(nom); nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    r = hexa(reflet)
    b.inputs["Base Color"].default_value = (*(0.85 + 0.15 * c for c in r), 1)
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.333
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.5
    return m


def mat_coupe(nom="coupe_nid"):
    """Tranche du nid vue en coupe : feuilles serrées et soie tassée, vert sombre et brun, fines fibres claires
    peu contrastées (lecture « matière végétale tranchée », sans rayures)."""
    m = materiau(nom, (0.04, 0.07, 0.02), 0.7)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    no = N.n("ShaderNodeTexNoise", in_Scale=0.9, in_Detail=8.0, in_Roughness=0.6); N.l(tc.outputs["Object"], no.inputs["Vector"])
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.6, 1.0, 5.0)
    N.l(tc.outputs["Object"], mp.inputs[0])
    wv = N.n("ShaderNodeTexWave", in_Scale=2.5, in_Distortion=8.0, in_Detail=6.0); wv.bands_direction = "Z"
    N.l(mp.outputs[0], wv.inputs["Vector"])
    fib = N.smooth(wv.outputs["Fac"], 0.88, 0.97)
    col = N.mix(no.outputs["Fac"], (0.025, 0.05, 0.015), (0.075, 0.11, 0.03))
    col = N.mix(N.math("MULTIPLY", N.smooth(no.outputs["Fac"], 0.55, 0.7), 0.5), col, (0.09, 0.06, 0.03))
    col = N.mix(N.math("MULTIPLY", fib, 0.35), col, (0.45, 0.42, 0.32))
    N.l(col, b.inputs["Base Color"])
    bp = N.n("ShaderNodeBump", in_Strength=0.6, in_Distance=0.05)
    N.l(N.math("ADD", fib, no.outputs["Fac"]), bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Sheen Weight"].default_value = 0.3
    return m


# ------------------------------------------------------------------ feuille de manguier paramétrique
def demi_largeur_mangue(s, W):
    """Demi-largeur d'une feuille de manguier à l'abscisse s (0 = base, 1 = pointe) : lancéolée,
    base en coin, plus large un peu après le milieu, pointe acuminée."""
    s = min(max(s, 0.0), 1.0)
    base = math.sin(math.pi * min(1.0, s ** 0.92)) ** 0.8
    acum = 1.0 - 0.35 * max(0.0, (s - 0.75) / 0.25) ** 1.5
    return 0.5 * W * base * acum


def feuille_mangue(nom, L, W, mat, deform=None, largeur=None, ns=120, nv=24, bombe=0.06, tombe=0.10,
                   relief=0.04, onde=0.0, ep=0.06, graine=1, garder=None, mat_dessous=None, plancher=None):
    """Feuille de manguier en grille (s le long, v en travers). Repère local : base en (0,0,0), pointe en (0,L,0),
    dessus vers +Z. largeur(s) remplace le profil. deform((x,y,z), s, v) -> point final (pour plaquer sur un nid).
    garder(p) -> bool pour tailler la feuille (coupe). Attribut de point « nervure » (0..1) et UV prêts pour mat_mangue.
    Renvoie l'objet ; o["grille"] = (ns, nv) pour retrouver les points du dessus."""
    larg = largeur or (lambda s: demi_largeur_mangue(s, W))
    rnd = random.Random(graine)
    ph = rnd.uniform(0, 100)
    verts, uv, ner, keep = [], [], [], []
    for i in range(ns + 1):
        s = i / ns
        w = max(larg(s), 0.002)
        for j in range(nv + 1):
            v = -1 + 2 * j / nv
            x = v * w
            # bombé en travers (nervure haute, bords plus bas) + bords qui retombent + nervure saillante
            z = bombe * 2 * w * (1 - v * v) - tombe * w * v ** 4
            z += relief * math.exp(-(x / 0.12) ** 2) * (1.2 - 0.6 * s)
            if onde:
                z += onde * math.sin(s * 23 + ph + v) * abs(v) ** 2
            z += 0.015 * noise.noise(Vector((x * 0.3, s * L * 0.3, graine)))
            p = Vector((x, s * L, z))
            if deform:
                p = Vector(deform(p, s, v))
            ok = True if garder is None else garder(p)
            if plancher is not None and p.y < plancher:
                p.y = plancher  # coupe nette : la rangée coupée est plaquée derrière la tranche
                ok = False
            verts.append(tuple(p)); uv.append(((v + 1) / 2, s))
            ner.append(math.exp(-(x / 0.12) ** 2))
            keep.append(ok)
    faces = []
    for i in range(ns):
        for j in range(nv):
            a = i * (nv + 1) + j
            q = (a, a + 1, a + nv + 2, a + nv + 1)
            if (all(keep[k] for k in q) if plancher is None else any(keep[k] for k in q)):
                faces.append(q)
    o = objet_maillage(nom, verts, faces, mat, lisse=True, uv=uv)
    at = o.data.attributes.new("nervure", "FLOAT", "POINT")
    for k, val in enumerate(ner):
        at.data[k].value = val
    if mat_dessous is not None:
        o.data.materials.append(mat_dessous)
    if ep:
        s_ = o.modifiers.new("ep", "SOLIDIFY"); s_.thickness = ep; s_.offset = -1
        s_.use_rim = True
        if mat_dessous is not None:
            s_.material_offset = 1
    o["grille"] = (ns, nv)
    return o


def _catmull(pts, n):
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return out


def branche(nom, pts, rayons, mat, n=16, seg=20, bosses=0.06, graine=3, bout_rond=True):
    """Branche en maillage (UV : u autour en H, v le long en H) à rayon variable, noeuds et bosses légers."""
    C = _catmull(pts, n)
    R = []
    for i in range(len(pts) - 1):
        for k in range(n):
            t = k / n
            R.append(rayons[i] * (1 - t) + rayons[i + 1] * t)
    R.append(rayons[-1])
    verts, uv, faces = [], [], []
    long_ = 0.0
    prev_n = None
    for i, c in enumerate(C):
        tng = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized()
        if prev_n is None:
            a = Vector((0, 0, 1)) if abs(tng.z) < 0.9 else Vector((1, 0, 0))
            nrm = (a - tng * a.dot(tng)).normalized()
        else:
            nrm = (prev_n - tng * prev_n.dot(tng)).normalized()
        prev_n = nrm
        bi = tng.cross(nrm)
        if i:
            long_ += (C[i] - C[i - 1]).length
        for j in range(seg + 1):
            a = 2 * math.pi * j / seg
            d = nrm * math.cos(a) + bi * math.sin(a)
            r = R[i] * (1 + bosses * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, long_ * 0.8 + graine))))
            verts.append(tuple(c + d * r)); uv.append((a * R[i], long_))
    for i in range(len(C) - 1):
        for j in range(seg):
            a = i * (seg + 1) + j
            faces.append((a, a + 1, a + seg + 2, a + seg + 1))
    o = objet_maillage(nom, verts, faces, mat, lisse=True, uv=uv)
    objs = [o]
    if bout_rond:
        from outils import sphere
        objs.append(sphere(nom + "_bout", C[-1], (R[-1],) * 3, mat, seg=seg, anneaux=10))
    return objs


def petiole(nom, a, b, r0, r1, mat, coude=0.15):
    """Pétiole : renflé à la base (pulvinus), courbé."""
    a, b = Vector(a), Vector(b)
    m = (a + b) / 2 + Vector((0, 0, coude * (b - a).length))
    return branche(nom, [tuple(a), tuple(a.lerp(m, 0.5)), tuple(m), tuple(m.lerp(b, 0.5)), tuple(b)],
                   [r0 * 1.35, r0, (r0 + r1) / 2, r1, r1 * 0.95], mat, n=6, seg=12, bosses=0.02)


# ------------------------------------------------------------------ gouttes de pluie (positions fixes)
def maillage_goutte(nom="goutte_maillage", angle_contact=105, seg=24, anneaux=12):
    """Calotte sphérique de rayon de base 1, posée sur z = 0 (angle de contact en degrés), légèrement
    écrasée par la gravité. Mise à l'échelle par instance."""
    th = math.radians(angle_contact)
    R = 1.0 / math.sin(th) if th < math.pi / 2 or th > math.pi / 2 else 1.0
    R = 1.0 / math.sin(math.pi - th) if th > math.pi / 2 else R
    zc = -R * math.cos(th)
    bm = bmesh.new()
    verts = []
    for i in range(anneaux + 1):
        a = th * i / anneaux  # depuis le sommet
        for j in range(seg):
            b = 2 * math.pi * j / seg
            r = R * math.sin(a); z = zc + R * math.cos(a)
            verts.append(bm.verts.new((r * math.cos(b), r * math.sin(b), max(z, 0.0) * 0.82)))
    for i in range(anneaux):
        for j in range(seg):
            a = i * seg + j; c = i * seg + (j + 1) % seg
            bm.faces.new((verts[a], verts[c], verts[c + seg], verts[a + seg]))
    bas = bm.faces.new(verts[-seg:][::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def poser_gouttes(nom, cibles, n, mat, coll, diam=(0.08, 0.25), graine=7, sur_nervure=0.7, zone=None, haut_min=0.35):
    """Pose n gouttes fixes sur les feuilles « cibles » (objets feuille_mangue), de préférence sur les nervures
    (sur_nervure = part tirée là où l'attribut nervure est fort), seulement sur les faces tournées vers le ciel.
    zone(p) -> bool restreint la zone. Positions identiques à chaque construction (graine fixe)."""
    rnd = random.Random(graine)
    me = maillage_goutte(nom + "_maillage")
    me.materials.append(mat)
    cand_n, cand_r = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in cibles:
        mw = o.matrix_world
        md = o.data
        md.update()
        at = md.attributes.get("nervure")
        for k, vtx in enumerate(md.vertices):
            no = (mw.to_3x3() @ vtx.normal).normalized()
            if no.z < haut_min:
                continue
            p = mw @ vtx.co
            if zone and not zone(p):
                continue
            item = (p, no)
            if at is not None and at.data[k].value > 0.5:
                cand_n.append(item)
            else:
                cand_r.append(item)
    obs = []
    pris = []
    essais = 0
    while len(obs) < n and essais < n * 30 and (cand_n or cand_r):
        essais += 1
        src = cand_n if (cand_n and rnd.random() < sur_nervure) else (cand_r or cand_n)
        p, no = src[rnd.randrange(len(src))]
        d = rnd.uniform(*diam) if rnd.random() < 0.7 else rnd.uniform(diam[0], diam[0] * 1.6)
        r = d / 2
        if any((p - q).length < (r + rq) * 1.15 for q, rq in pris):
            continue
        pris.append((p, r))
        g = bpy.data.objects.new(f"{nom}_{len(obs):03d}", me)
        coll.objects.link(g)
        q = Vector((0, 0, 1)).rotation_difference(no)
        g.rotation_mode = "QUATERNION"
        g.rotation_quaternion = q @ Euler((0, 0, rnd.uniform(0, 6.28))).to_quaternion()
        g.location = p + no * 0.004
        e = 1.0 + 0.25 * rnd.random()  # gouttes un peu allongées le long de la pente
        g.scale = (r * e, r, r)
        obs.append(g)
    return obs


# ------------------------------------------------------------------ fonds (instances)
_fond = {}


def feuille_fond_maillage(mat, L=40, W=15):
    cle = (mat.name, L, W)
    if cle not in _fond:
        o = feuille_mangue("fond_feuille", L, W, mat, ns=28, nv=8, ep=0, relief=0.02)
        bpy.context.scene.collection.objects.unlink(o)
        _fond[cle] = o.data
    return _fond[cle]


def bouquet(nom, coll, centre, rayon, n, mat, graine=0, L=40, W=15, aplati=0.7, taille=(0.7, 1.15)):
    """Touffe de feuilles de manguier (fond de canopée) : instances d'un même maillage."""
    rnd = random.Random(graine)
    me = feuille_fond_maillage(mat, L, W)
    obs = []
    for k in range(n):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1) * aplati)).normalized()
        r = rayon * (0.6 + 0.4 * rnd.random())
        o = bpy.data.objects.new(f"{nom}_{k:03d}", me); coll.objects.link(o)
        o.location = Vector(centre) + d * r
        q = Vector((0, 1, 0)).rotation_difference(d + Vector((0, 0, -0.9)))
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q @ Euler((0, rnd.uniform(-0.8, 0.8), 0)).to_quaternion()
        s = rnd.uniform(*taille); o.scale = (s, s, s)
        obs.append(o)
    return obs


# ------------------------------------------------------------------ rendu
def reglages_rendu(sc, qualite="apercu", res=(640, 360)):
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.render.fps = 24
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.samples = {"apercu": 16, "final": 128}[qualite]
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.04 if qualite == "apercu" else 0.01
    sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 6 if qualite == "apercu" else 10
    sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 6 if qualite == "apercu" else 10
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.volume_bounces = 0
    sc.cycles.use_light_tree = True
    sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.unit_settings.scale_length = 0.005  # 1 unité = 5 mm : profondeur de champ « macro » réaliste
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = 0.0
    sc.render.image_settings.file_format = "PNG"


def rendre(sc, cam, chemin):
    sc.camera = cam
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    return chemin
