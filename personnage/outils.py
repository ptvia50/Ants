"""Outils de modélisation procédurale partagés par les personnages (Blender 5.3)."""
import bpy, bmesh, math
from mathutils import Vector, Matrix


# ------------------------------------------------------------------ nœuds
class Noeuds:
    """Petit assistant pour écrire des arbres de nœuds en Python."""

    def __init__(self, nt):
        self.nt = nt

    def n(self, typ, **params):
        nd = self.nt.nodes.new(typ)
        for k, v in params.items():
            if k.startswith("in_"):
                nd.inputs[k[3:].replace("_", " ") if not k[3:].isdigit() else int(k[3:])].default_value = v
            else:
                setattr(nd, k, v)
        return nd

    def l(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        nd = self.nt.nodes.new("ShaderNodeMath"); nd.operation = op; nd.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                self.l(v, nd.inputs[i])
        return nd.outputs[0]

    def mix(self, fac, a, b):
        nd = self.nt.nodes.new("ShaderNodeMix"); nd.data_type = "RGBA"
        for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v, 1) if len(v) == 3 else v
            else:
                self.l(v, sock)
        return nd.outputs[2]

    def smooth(self, x, a, b):
        """smoothstep(a, b, x)"""
        nd = self.nt.nodes.new("ShaderNodeMapRange"); nd.interpolation_type = "SMOOTHSTEP"
        nd.inputs["From Min"].default_value = a; nd.inputs["From Max"].default_value = b
        self.l(x, nd.inputs["Value"])
        return nd.outputs[0]


def materiau(nom, couleur, rug=0.5, sss=0.0, vernis=0.0, emission=0.0):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*couleur, 1)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Coat Weight"].default_value = vernis
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.5, 0.15, 0.07)
        b.inputs["Subsurface Scale"].default_value = 0.03
    if emission:
        b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        b.inputs["Emission Strength"].default_value = emission
    return m


def bruiter(m, force=0.25, echelle=15.0, detail=4.0):
    """Ajoute une variation de teinte (bruit) sur la couleur de base."""
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    base = tuple(b.inputs["Base Color"].default_value)[:3]
    lien = b.inputs["Base Color"].links
    src = lien[0].from_socket if lien else None
    tx = N.n("ShaderNodeTexNoise", in_Scale=echelle, in_Detail=detail)
    fonce = tuple(c * (1 - force) for c in base); clair = tuple(min(1, c * (1 + force)) for c in base)
    col = N.mix(tx.outputs["Fac"], fonce, clair)
    if src is not None:
        col = N.mix(0.5, src, col)
    N.l(col, b.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ objets
def lier(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def objet_maillage(nom, verts, faces, mat=None, lisse=True, uv=None):
    me = bpy.data.meshes.new(nom); me.from_pydata(verts, [], faces); me.update()
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                lay.data[li].uv = uv[me.loops[li].vertex_index]
    for p in me.polygons:
        p.use_smooth = lisse
    o = lier(bpy.data.objects.new(nom, me))
    if mat:
        o.data.materials.append(mat)
    return o


def sphere(nom, centre, rayons, mat, rot=None, seg=48, anneaux=24, deform=None):
    """Ellipsoïde. deform(v unitaire) -> facteur de rayon, pour sculpter."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=anneaux, radius=1.0, calc_uvs=True)
    if deform:
        for v in bm.verts:
            v.co = v.co * deform(v.co.normalized())
    me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = lier(bpy.data.objects.new(nom, me))
    o.location = centre; o.scale = rayons
    if isinstance(rot, tuple):
        o.rotation_euler = rot
    elif rot is not None:
        o.rotation_mode = "QUATERNION"; o.rotation_quaternion = rot.to_quaternion()
    if mat:
        o.data.materials.append(mat)
    return o


def tube(nom, pts, rayons, mat, bouts=True, res=6, n_resol=12):
    """Tube lisse (Bézier) à rayon variable, avec bouts arrondis."""
    cu = bpy.data.curves.new(nom, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = 1.0; cu.bevel_resolution = res; cu.use_fill_caps = True
    cu.resolution_u = n_resol
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for bp, p, r in zip(sp.bezier_points, pts, rayons):
        bp.co = Vector(p); bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = r
    o = lier(bpy.data.objects.new(nom, cu))
    if mat:
        o.data.materials.append(mat)
    res_objs = [o]
    if bouts:
        for p, r in ((pts[0], rayons[0]), (pts[-1], rayons[-1])):
            res_objs.append(sphere(nom + "_bout", Vector(p), (r, r, r), mat, seg=24, anneaux=12))
    return res_objs


def segment(nom, a, b, ra, rb, mat, renfle=0.0, n=24, m=16):
    """Segment de membre (capsule effilée), légèrement renflé au milieu."""
    a, b = Vector(a), Vector(b); d = b - a; L = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    verts, faces = [], []
    anneaux = []
    for i in range(m + 1):  # corps
        t = i / m
        r = ra + (rb - ra) * t + renfle * math.sin(math.pi * t) * (ra + rb) / 2
        anneaux.append((t * L, r))
    k = 6
    cap_b = [(-ra * math.sin(math.pi / 2 * (1 - j / k)), ra * math.cos(math.pi / 2 * (1 - j / k))) for j in range(k)]
    cap_h = [(L + rb * math.sin(math.pi / 2 * j / k), rb * math.cos(math.pi / 2 * j / k)) for j in range(1, k + 1)]
    prof = cap_b + anneaux + cap_h
    for z, r in prof:
        for j in range(n):
            a2 = 2 * math.pi * j / n
            verts.append((r * math.cos(a2), r * math.sin(a2), z))
    for i in range(len(prof) - 1):
        for j in range(n):
            faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    o = objet_maillage(nom, verts, faces, mat)
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q; o.location = a
    return o


def feuille(nom, mat, longueur, largeur, courbure=0.25, dents=7, plie=0.0, pointe=0.8, n=40):
    """Feuille dentelée dans le plan XY local : tige à l'origine, pointe vers +Y.
    UV : u = x/largeur (-1..1), v = y/longueur (0..1) pour les nervures du matériau."""
    cote = []
    for i in range(n + 1):
        t = i / n
        w = largeur * math.sin(math.pi * t ** pointe)
        w *= 1 + 0.07 * (1 - abs(math.cos(t * math.pi * dents)))
        cote.append((w, t * longueur))
    lignes = 6
    verts, uv, faces = [], [], []
    for i, (w, y) in enumerate(cote):  # grille : rangées le long de la feuille
        for j in range(-lignes, lignes + 1):
            u = j / lignes; x = u * w
            z = courbure * (abs(x) ** 2) / max(largeur, 1e-3) - plie * math.sin(math.pi * y / longueur) * longueur * 0.3
            verts.append((x, y, z)); uv.append((u * 0.5 + 0.5, y / longueur))
    W = 2 * lignes + 1
    for i in range(n):
        for j in range(W - 1):
            faces.append((i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j))
    o = objet_maillage(nom, verts, faces, mat, uv=uv)
    so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.006; so.offset = 0
    return o


def mat_feuille(nom, couleur, claire, nervure):
    """Feuille réaliste : nervure centrale en relief, nervures latérales courbes, réseau fin (aréoles),
    limbe bombé entre les nervures, bord plus jaune, taches d'âge, translucidité en contre-jour."""
    m = materiau(nom, couleur, 0.5, sss=0.0)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    uvn = N.n("ShaderNodeUVMap"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(uvn.outputs[0], sep.inputs[0])
    u = N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", sep.outputs[0], 2.0), 1.0))
    v = sep.outputs[1]
    # nervure centrale : large à la base, fine à la pointe (bords adoucis)
    lc = N.math("ADD", 0.012, N.math("MULTIPLY", N.math("SUBTRACT", 1.0, v), 0.035))
    centrale = N.math("SUBTRACT", 1.0, N.smooth(N.math("DIVIDE", u, lc), 0.6, 1.0))
    # nervures latérales : arcs qui remontent vers la pointe
    ph = N.math("SUBTRACT", v, N.math("MULTIPLY", N.math("POWER", u, 1.25), 0.32))
    fr = N.math("FRACT", N.math("MULTIPLY", ph, 8.0))
    tri = N.math("ABSOLUTE", N.math("SUBTRACT", fr, 0.5))  # 0.5 sur la nervure
    ep = N.math("SUBTRACT", 0.085, N.math("MULTIPLY", u, 0.06))  # plus fines vers le bord
    lat = N.math("SUBTRACT", 1.0, N.smooth(N.math("DIVIDE", N.math("SUBTRACT", 0.5, tri), ep), 0.6, 1.0))
    lat = N.math("MULTIPLY", lat, N.math("SUBTRACT", 1.0, N.smooth(u, 0.75, 0.92)))
    lat = N.math("MULTIPLY", lat, N.smooth(u, 0.03, 0.08))
    # réseau fin d'aréoles (Voronoï, distance aux arêtes)
    vo = N.n("ShaderNodeTexVoronoi", in_Scale=55.0, feature="DISTANCE_TO_EDGE"); N.l(uvn.outputs[0], vo.inputs["Vector"])
    areole = N.math("SUBTRACT", 1.0, N.smooth(vo.outputs["Distance"], 0.0, 0.05))
    ner = N.math("MAXIMUM", centrale, N.math("MULTIPLY", lat, 0.9))
    # couleurs : base plus sombre, bord et pointe plus clairs/jaunes, taches et marbrures
    bruit = N.n("ShaderNodeTexNoise", in_Scale=5.0, in_Detail=8.0); N.l(uvn.outputs[0], bruit.inputs["Vector"])
    tache = N.n("ShaderNodeTexNoise", in_Scale=14.0, in_Detail=4.0); N.l(uvn.outputs[0], tache.inputs["Vector"])
    fond = N.mix(N.math("MULTIPLY", N.smooth(u, 0.15, 1.0), 0.75), tuple(c * 0.85 for c in couleur), claire)
    fond = N.mix(N.math("MULTIPLY", bruit.outputs["Fac"], 0.5), fond, tuple(c * 0.62 for c in couleur))
    jaune = (min(1, claire[0] * 1.6), min(1, claire[1] * 1.25), claire[2] * 0.6)
    fond = N.mix(N.math("MULTIPLY", N.smooth(u, 0.82, 1.0), 0.65), fond, jaune)
    fond = N.mix(N.math("MULTIPLY", N.smooth(tache.outputs["Fac"], 0.66, 0.74), 0.35), fond, (0.18, 0.14, 0.03))
    col = N.mix(N.math("MULTIPLY", areole, 0.18), fond, nervure)
    col = N.mix(N.math("MULTIPLY", ner, 0.85), col, nervure)
    N.l(col, b.inputs["Base Color"])
    # relief : nervures saillantes, limbe gonflé entre elles, grain fin
    gonfle = N.math("MULTIPLY", N.math("SUBTRACT", 0.5, tri), 2.0)
    grain = N.n("ShaderNodeTexNoise", in_Scale=300.0, in_Detail=4.0); N.l(uvn.outputs[0], grain.inputs["Vector"])
    h = N.math("ADD", N.math("MULTIPLY", ner, 0.8), N.math("MULTIPLY", gonfle, 0.35))
    h = N.math("ADD", h, N.math("ADD", N.math("MULTIPLY", areole, 0.12), N.math("MULTIPLY", grain.outputs["Fac"], 0.12)))
    bp = N.n("ShaderNodeBump", in_Strength=0.45, in_Distance=0.01)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    N.l(N.mix(ner, (0.42, 0.42, 0.42), (0.6, 0.6, 0.6)), b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.0
    b.inputs["Sheen Weight"].default_value = 0.3
    b.inputs["Specular IOR Level"].default_value = 0.45
    # feuille fine : laisse passer la lumière (translucidité) pour le contre-jour
    out = nt.nodes["Material Output"]
    tl = N.n("ShaderNodeBsdfTranslucent"); N.l(col, tl.inputs["Color"])
    mx = N.n("ShaderNodeMixShader", in_0=0.28)
    N.l(b.outputs[0], mx.inputs[1]); N.l(tl.outputs[0], mx.inputs[2]); N.l(mx.outputs[0], out.inputs["Surface"])
    return m


def repere(avant, haut):
    """Matrice 3x3 dont -Y local = avant, Z local ≈ haut."""
    f = Vector(avant).normalized(); u = Vector(haut)
    u = (u - f * u.dot(f)).normalized(); x = (-f).cross(u)
    return Matrix((x, -f, u)).transposed()


def placer(o, loc, rot3):
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = rot3.to_quaternion()
    o.location = loc
    return o


def bosseler(m, force=0.15, echelle=80.0, distance=0.02):
    """Relief fin (grain de peau, cuir, tissu) par bosselage procédural."""
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tx = N.n("ShaderNodeTexNoise", in_Scale=echelle, in_Detail=6.0)
    bp = N.n("ShaderNodeBump", in_Strength=force, in_Distance=distance)
    N.l(tx.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def user_bords(m, clair, seuil=0.52, force=0.8):
    """Usure : éclaircit les arêtes saillantes (Pointiness de Cycles)."""
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    lien = b.inputs["Base Color"].links
    src = lien[0].from_socket if lien else tuple(b.inputs["Base Color"].default_value)[:3]
    geo = N.n("ShaderNodeNewGeometry")
    tx = N.n("ShaderNodeTexNoise", in_Scale=25.0)
    usure = N.math("MULTIPLY", N.smooth(geo.outputs["Pointiness"], seuil, seuil + 0.06),
                   N.math("ADD", tx.outputs["Fac"], 0.2))
    N.l(N.mix(N.math("MULTIPLY", usure, force), src, clair), b.inputs["Base Color"])
    return m


def tour(nom, profil, mat, n=48):
    """Objet de révolution autour de Z : profil = [(rayon, z), ...] de bas en haut."""
    verts, faces = [], []
    for r, z in profil:
        for j in range(n):
            a = 2 * math.pi * j / n
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(len(profil) - 1):
        for j in range(n):
            faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    return objet_maillage(nom, verts, faces, mat)


def plaquer(o, cible, decalage=0.008):
    """Plaque un objet (feuille) sur la surface d'un autre (Shrinkwrap avant l'épaisseur)."""
    sw = o.modifiers.new("plaque", "SHRINKWRAP"); sw.target = cible
    sw.wrap_method = "NEAREST_SURFACEPOINT"; sw.wrap_mode = "OUTSIDE_SURFACE"; sw.offset = decalage
    o.modifiers.move(len(o.modifiers) - 1, 0)
    return o


def catmull(pts, n=12):
    """Échantillonne une courbe lisse passant par les points (Catmull-Rom)."""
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


def ruban(nom, chemin, largeur, epaisseur, normale, mat):
    """Sangle plate : bande le long du chemin ; normale(p) donne la direction « hors du corps »."""
    verts, uv, faces = [], [], []
    L = 0.0
    for i, p in enumerate(chemin):
        t = (chemin[min(i + 1, len(chemin) - 1)] - chemin[max(i - 1, 0)]).normalized()
        nrm = Vector(normale(p)); nrm = (nrm - t * nrm.dot(t)).normalized()
        w = t.cross(nrm).normalized() * largeur / 2
        if i:
            L += (p - chemin[i - 1]).length
        verts += [tuple(p - w), tuple(p + w)]; uv += [(0, L * 10), (1, L * 10)]
    for i in range(len(chemin) - 1):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    o = objet_maillage(nom, verts, faces, mat, uv=uv)
    so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = epaisseur; so.offset = 0
    bv = o.modifiers.new("b", "BEVEL"); bv.width = epaisseur * 0.35; bv.segments = 2
    return o


def detailler(m, echelle=200.0, force=0.25, distance=0.004, cuir=False):
    """Ajoute une 2e couche de micro-relief (pores, grain du cuir, fibres) par-dessus le relief existant,
    et une variation de teinte fine : double la densité de détails sans effacer ce qui existe."""
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    lien = b.inputs["Normal"].links
    prec = lien[0].from_socket if lien else None
    tc = N.n("ShaderNodeTexCoord")
    tx = N.n("ShaderNodeTexNoise", in_Scale=echelle, in_Detail=8.0, in_Roughness=0.7); N.l(tc.outputs["Object"], tx.inputs["Vector"])
    h = tx.outputs["Fac"]
    if cuir:  # grain de cuir : cellules + plis fins
        vo = N.n("ShaderNodeTexVoronoi", in_Scale=echelle * 0.6, feature="DISTANCE_TO_EDGE"); N.l(tc.outputs["Object"], vo.inputs["Vector"])
        h = N.math("ADD", N.math("MULTIPLY", h, 0.5), N.smooth(vo.outputs["Distance"], 0.0, 0.08))
    bp = N.n("ShaderNodeBump", in_Strength=force, in_Distance=distance)
    N.l(h, bp.inputs["Height"])
    if prec is not None:
        N.l(prec, bp.inputs["Normal"])
    N.l(bp.outputs["Normal"], b.inputs["Normal"])
    # rugosité qui varie avec le grain (reflets moins uniformes)
    r0 = b.inputs["Roughness"].default_value
    if not b.inputs["Roughness"].links:
        N.l(N.mix(h, (r0 * 0.85,) * 3, (min(1, r0 * 1.15),) * 3), b.inputs["Roughness"])
    return m
