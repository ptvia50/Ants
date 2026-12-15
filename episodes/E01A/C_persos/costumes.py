"""ANTS E01A, chantier C : matières, ailes et accessoires des personnages secondaires.

Tout se pose APRÈS la construction du corps nu (personnage/exploratrice.py, construire(costume=False)) :
les positions sont mesurées sur le corps réel (lancers de rayons sur la tête et le thorax), puis chaque
accessoire est un objet indépendant attaché à un os du squelette.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

from fiches import lin, AILES
import exploratrice as X
from outils import materiau, bruiter, bosseler, detailler, user_bords, Noeuds, sphere, tube, segment, feuille, \
    mat_feuille, objet_maillage, placer, ruban, lier


# ================================================================ outils de pose sur le corps
def maj():
    bpy.context.view_layer.update()


def attacher(rig, objs, os_nom):
    """Parente des objets (déjà à leur place dans le monde) à un os, sans les déplacer."""
    if os_nom not in rig.data.bones:
        os_nom = "colonne"
    objs = objs if isinstance(objs, (list, tuple)) else [objs]
    maj()
    mws = [o.matrix_world.copy() for o in objs]
    for o in objs:
        o.parent = rig; o.parent_type = "BONE"; o.parent_bone = os_nom
        o["costume"] = 1
    maj()
    for o, mw in zip(objs, mws):
        o.matrix_world = mw
    return objs


def rayon(obj, origine, direction):
    """Lance un rayon sur un objet (maillage évalué) ; renvoie (point, normale) monde ou None."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    inv = obj.matrix_world.inverted()
    o = inv @ Vector(origine)
    d = (inv.to_3x3() @ Vector(direction)).normalized()
    ok, p, n, _ = ev.ray_cast(o, d)
    if not ok:
        return None
    nm = (obj.matrix_world.to_3x3().inverted().transposed() @ n).normalized()
    return obj.matrix_world @ p, nm


def boite(obj):
    """Centre et demi-tailles monde de la boîte englobante (maillage évalué)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    pts = [obj.matrix_world @ v.co for v in ev.data.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return (mn + mx) / 2, (mx - mn) / 2


def sur(obj, centre, direction, decal=0.0):
    """Point de surface d'un objet vu depuis l'extérieur dans 'direction' (depuis 'centre')."""
    d = Vector(direction).normalized()
    r = rayon(obj, Vector(centre) + d * 3.0, -d)
    if r is None:
        return None
    p, n = r
    return p + n * decal, n


def obj_os(rig, os_nom, prefixes):
    """Premier objet attaché à l'os dont le nom commence par un des préfixes."""
    for o in rig.children:
        if o.parent_bone == os_nom and o.name.startswith(tuple(prefixes)):
            return o
    return None


# ================================================================ matières
def palette(f):
    """Règle les couleurs globales du modèle (avant la construction du corps)."""
    ch = lin(f["chitine"]); mb = lin(f["membre"])
    X.COUL.update(
        peau=ch, membre=mb, gastre=tuple(c * 0.8 for c in mb), peau_fonce=tuple(c * 0.35 for c in ch),
        joue=tuple(min(1, c * k) for c, k in zip(ch, (1.35, 0.95, 0.95))), rousseur=tuple(c * 0.55 for c in ch),
        gant=mb, manchette=mb,
    )


def retoucher_matieres(f):
    """Iris et museau : couleurs propres au personnage (codées en dur dans le modèle d'Ants)."""
    iris = lin(f["iris"])
    m = bpy.data.materials.get("oeil")
    if m:
        for nd in m.node_tree.nodes:
            if nd.type == "VALTORGB":
                el = nd.color_ramp.elements
                for e, k in zip(list(el)[2:6], (0.1, 0.16, 0.55, 1.0)):
                    e.color = (*(c * k for c in iris), 1)
            if nd.type == "MIX" and nd.data_type == "RGBA":
                v = tuple(nd.inputs[7].default_value)[:3]
                if abs(v[0] - 0.55) < 1e-3 and abs(v[1] - 0.24) < 1e-3:
                    nd.inputs[7].default_value = (*(min(1, c * 1.15) for c in iris), 1)
    m = bpy.data.materials.get("tete")
    ch = lin(f["chitine"])
    if m:
        for nd in m.node_tree.nodes:
            if nd.type == "MIX" and nd.data_type == "RGBA":
                v = tuple(nd.inputs[7].default_value)[:3]
                if abs(v[0] - 0.4) < 1e-3 and abs(v[1] - 0.09) < 1e-3:
                    nd.inputs[7].default_value = (*(min(1, c * 1.12) for c in ch), 1)


def mat_petale(nom, couleur, revers):
    """Pétale : face externe couleur, face interne revers, stries fines, translucide."""
    c, r = lin(couleur), lin(revers)
    m = materiau(nom, c, 0.45, sss=0.25)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    sepn = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Normal"], sepn.inputs[0])
    sepu = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["UV"], sepu.inputs[0])
    dehors = N.smooth(sepn.outputs[2], -0.2, 0.2)
    # stries le long du pétale (u étiré)
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (26, 1.5, 1)
    N.l(tc.outputs["UV"], mp.inputs["Vector"])
    st = N.n("ShaderNodeTexNoise", in_Scale=4.0, in_Detail=3.0); N.l(mp.outputs["Vector"], st.inputs["Vector"])
    base = N.mix(N.smooth(sepu.outputs[1], 0.0, 0.5), tuple(x * 0.75 for x in c), c)
    base = N.mix(N.math("MULTIPLY", N.smooth(st.outputs["Fac"], 0.45, 0.7), 0.35), base, tuple(x * 0.7 for x in c))
    col = N.mix(dehors, r, base)
    N.l(col, b.inputs["Base Color"]); N.l(col, b.inputs["Subsurface Radius"])
    bp = N.n("ShaderNodeBump", in_Strength=0.25, in_Distance=0.004)
    N.l(st.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Sheen Weight"].default_value = 0.3
    return m


def mat_ecorce_plate(nom, hexa):
    """Écorce de plastron : plaques fibreuses, fentes sombres, arêtes usées claires."""
    c = lin(hexa)
    m = materiau(nom, c, 0.8)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (30, 30, 4)
    N.l(tc.outputs["Object"], mp.inputs["Vector"])
    tx = N.n("ShaderNodeTexNoise", in_Scale=5.0, in_Detail=10.0, in_Roughness=0.7)
    N.l(mp.outputs["Vector"], tx.inputs["Vector"])
    vo = N.n("ShaderNodeTexVoronoi", in_Scale=9.0); vo.feature = "DISTANCE_TO_EDGE"
    N.l(mp.outputs["Vector"], vo.inputs["Vector"])
    fente = N.smooth(vo.outputs["Distance"], 0.0, 0.06)
    col = N.mix(N.smooth(tx.outputs["Fac"], 0.35, 0.65), tuple(x * 0.55 for x in c), tuple(min(1, x * 1.5) for x in c))
    col = N.mix(fente, tuple(x * 0.25 for x in c), col)
    N.l(col, b.inputs["Base Color"])
    h = N.math("ADD", N.math("MULTIPLY", fente, 0.6), N.math("MULTIPLY", tx.outputs["Fac"], 0.4))
    bp = N.n("ShaderNodeBump", in_Strength=0.9, in_Distance=0.02)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return detailler(user_bords(m, tuple(min(1, x * 2.0) for x in c), 0.53, 0.6), 120, 0.4, 0.004, False)


def mat_fibre(nom, hexa, rug=0.85):
    """Raphia / fibre végétale tressée (écharpe, liens)."""
    c = lin(hexa)
    m = bruiter(materiau(nom, c, rug), 0.2, 40)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.0, 60.0, 1)
    N.l(tc.outputs["UV"], mp.inputs["Vector"])
    w = N.n("ShaderNodeTexWave", in_Scale=1.0, in_Distortion=2.0)
    N.l(mp.outputs["Vector"], w.inputs["Vector"])
    bp = N.n("ShaderNodeBump", in_Strength=0.5, in_Distance=0.004)
    N.l(w.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return detailler(m, 400, 0.4, 0.003, False)


def mat_aile(nom, membrane, nervure):
    """Membrane d'aile : fine, translucide, irisée (film mince), un peu plus dense vers la base."""
    c = lin(membrane)
    m = materiau(nom, c, 0.12)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 0.6
    b.inputs["IOR"].default_value = 1.25
    if "Thin Film Thickness" in b.inputs:
        b.inputs["Thin Film Thickness"].default_value = 380.0
        b.inputs["Thin Film IOR"].default_value = 1.45
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["UV"], sep.inputs[0])
    alpha = N.n("ShaderNodeMapRange"); alpha.inputs["To Min"].default_value = 0.85; alpha.inputs["To Max"].default_value = 0.45
    N.l(sep.outputs[0], alpha.inputs["Value"])
    N.l(alpha.outputs[0], b.inputs["Alpha"])
    tx = N.n("ShaderNodeTexNoise", in_Scale=30.0, in_Detail=3.0)
    bp = N.n("ShaderNodeBump", in_Strength=0.08, in_Distance=0.002)
    N.l(tx.outputs["Fac"], bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    mn = materiau(nom + "_nervure", lin(nervure), 0.4, vernis=0.3)
    return m, mn


# ================================================================ ailes (BLD-01/08)
# contours des planches DA (px, racine en 0, x vers la pointe, y vers le bas = bord de fuite)
AILE_AV = dict(
    contour=[("C", (0, 0), (165, -57), (726, -223), (860, -102)), ("Q", (860, -102), (923, -19), (754, 9)),
             ("Q", (754, 9), (499, 65), (0, 0))],
    nervures=[[(0, 0), (260, -53), (483, -104), (687, -101), (808, -118)], [(260, -53), (369, 3), (586, -20), (687, -101)],
              [(369, 3), (412, 32)], [(586, -20), (737, 11)], [(483, -104), (586, -20)], [(0, 0), (369, 3)]],
    cassure=[(112, -36), (127, -20), (104, -8), (121, 13)],
)
AILE_AR = dict(
    contour=[("Q", (0, 0), (360, -148), (578, -62)), ("Q", (578, -62), (660, -12), (568, 32)), ("Q", (568, 32), (356, 99), (0, 0))],
    nervures=[[(0, 0), (205, -23), (422, -43), (541, -73)], [(205, -23), (317, 30), (422, -43), (519, 45)], [(317, 30), (327, 53)]],
)


def _bezier(seg, n=24):
    t_, pts = seg[0], [Vector(p) for p in seg[1:]]
    out = []
    for i in range(n):
        t = i / n
        if t_ == "C":
            a, b, c, d = pts
            p = a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3
        else:
            a, b, c = pts
            p = a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t * t
        out.append(p)
    return out


def maillage_aile(nom, dessin, longueur, mat, mat_n, epaisseur=0.004, nervure=0.006, cassee=False):
    """Aile plate : X local = envergure (racine en 0), -Y local = bord d'attaque, Z = normale."""
    pts = []
    for seg in dessin["contour"]:
        pts += _bezier(seg)
    k = longueur / max(p.x for p in pts)
    if cassee:  # fragment gauche après le vol : on ne garde que 0,14 H proximaux (k en unités internes)
        pass
    bm = bmesh.new()
    vs = [bm.verts.new((p.x * k, p.y * k, 0)) for p in pts]
    for i in range(len(vs)):
        bm.edges.new((vs[i], vs[(i + 1) % len(vs)]))
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=bm.edges[:])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=False)
    me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
    o = lier(bpy.data.objects.new(nom, me)); me.materials.append(mat)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (v.x / longueur, 0.5 + v.y / longueur)
    so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = epaisseur; so.offset = 0
    objs = [o]
    # nervures en relief (des deux côtés de la membrane) + bord épais
    lignes = [[Vector(p) * k for p in l] for l in dessin["nervures"]] + [[p * k for p in pts] + [pts[0] * k]]
    for i, l in enumerate(lignes):
        bord = i == len(lignes) - 1
        r = nervure * (0.8 if bord else 1.0)
        ray = [r * (1.3 - 0.6 * j / max(1, len(l) - 1)) if not bord else r for j in range(len(l))]
        objs += (tube(nom + "_nerv", [(p.x, p.y, 0) for p in l], ray, mat_n, bouts=True, res=4, n_resol=4 if bord else 8))
    for t in objs[1:]:
        t.scale.z *= 0.45  # nervures aplaties sur la membrane
    # une seule pièce par aile (membrane + nervures) : plus léger et plus simple à animer
    maj()
    bpy.ops.object.select_all(action="DESELECT")
    for t in objs[1:]:
        t.select_set(True)
    bpy.context.view_layer.objects.active = objs[1]
    bpy.ops.object.convert(target="MESH")
    objs[0].select_set(True); bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    return [objs[0]]


def ailes(rig, f, longueur, haut_av, haut_ar, ecart, groupe):
    """4 ailes + 4 os (aile1 = antérieure, aile2 = postérieure). Repos = ailes ouvertes (+28° / -12° vue de dos)."""
    th = obj_os(rig, "colonne", ["thorax"])
    c, r = boite(th)
    m, mn = mat_aile("aile_" + groupe, *AILES[groupe])
    infos = []
    for k, (dessin, L, z, ang, dy) in enumerate(((AILE_AV, longueur, haut_av, 28, 0.012),
                                                    (AILE_AR, longueur * 0.77 / 1.10, haut_ar, -12, 0.0))):
        for s, cote in ((1, "L"), (-1, "R")):
            hit = sur(th, Vector((ecart * s, c.y, z)), (0, 1, 0))
            base = (hit[0] if hit else Vector((ecart * s, c.y + r.y, z))) + Vector((0, dy + 0.01, 0))
            a = math.radians(ang)
            ux = Vector((math.cos(a) * s, 0.0, math.sin(a)))  # envergure (vers l'extérieur)
            uy = Vector((math.sin(a) * s, 0.0, -math.cos(a)))  # bord de fuite vers le bas, bord d'attaque en haut
            uz = ux.cross(uy).normalized()
            R = Matrix((ux, uy, uz)).transposed()
            objs = maillage_aile(f"aile{k + 1}.{cote}", dessin, L, m, mn)
            for o in objs:
                o.matrix_world = Matrix.Translation(base) @ R.to_4x4() @ o.matrix_basis
            infos.append((f"aile{k + 1}.{cote}", base, ux, uz, objs))
    # os des ailes (sous la colonne)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    inv = rig.matrix_world.inverted()
    for nom, base, ux, uz, _ in infos:
        b = eb.new(nom); b.head = inv @ base; b.tail = inv @ (base + ux * 0.25)
        b.align_roll(inv.to_3x3() @ uz); b.parent = eb["colonne"]
    bpy.ops.object.mode_set(mode="OBJECT")
    for nom, _, _, _, objs in infos:
        attacher(rig, objs, nom)
        rig.pose.bones[nom].rotation_mode = "QUATERNION"
    return [i[0] for i in infos]


def poser_ailes(rig, etat="repliees"):
    """'ouvertes' = repos ; 'repliees' = à plat sur le dos, vers l'arrière et le bas, bord d'attaque dehors."""
    for pb in rig.pose.bones:
        if not pb.name.startswith("aile"):
            continue
        pb.location = (0, 0, 0)
        if etat == "ouvertes":
            pb.rotation_quaternion = (1, 0, 0, 0); continue
        s = 1 if pb.name.endswith(".L") else -1
        av = pb.name.startswith("aile1")
        d = Vector((0.1 * s, 0.86, -0.5)) if av else Vector((0.06 * s, 0.82, -0.57))
        d.normalize()
        n = Vector((0.0, 0.5, 0.86)) * s
        n = (n - d * n.dot(d)).normalized()
        y = n.cross(d)  # bord de fuite vers l'intérieur
        Bt = Matrix((-y, d, n)).transposed()  # repère d'os : X = -fuite, Y = envergure, Z = normale
        M0 = pb.bone.matrix_local.to_3x3()
        pb.rotation_quaternion = (M0.inverted() @ Bt).to_quaternion()
        if not av:
            pb.location = (0, 0, -0.015 * s)  # postérieures sous les antérieures


# ================================================================ costumes
def jupe_petales(rig, f, n=11):
    """Jupe de pétales (flamboyant pour Zuri) : pétales qui se chevauchent tout autour des hanches."""
    m = mat_petale("petale_jupe", *f["jupe"])
    ha = obj_os(rig, "bassin", ["hanches"]); c, r = boite(ha)
    z0 = c.z + r.z * 0.95
    objs = []
    for i in range(n):
        a = math.radians(-180 + (i + 0.5) * 360 / n)
        out = Vector((math.sin(a), -math.cos(a), 0))
        hit = sur(ha, Vector((c.x, c.y, z0)), out, 0.01)
        loc = hit[0] if hit else c + Vector((out.x * r.x, out.y * r.y, r.z))
        L = 0.5 if out.y < 0.3 else 0.44
        fe = feuille("jupe_petale", m, L, 0.17, courbure=0.55, dents=0, plie=-0.12, pointe=0.75)
        placer(fe, loc, X.cadre(out * 0.42 + Vector((0, 0, -1)), out))
        fe.location += out * (0.004 * (i % 2))  # chevauchement
        objs.append(fe)
    # ceinture de fibre qui tient les pétales
    pts = []
    for i in range(33):
        a = 2 * math.pi * i / 32
        out = Vector((math.sin(a), -math.cos(a), 0))
        h = sur(ha, Vector((c.x, c.y, z0)), out, 0.012)
        pts.append(h[0] if h else c + out * r.x)
    objs += (tube("jupe_lien", pts, [0.018] * len(pts), mat_fibre("lien_jupe", f["jupe"][1], 0.7), bouts=False))
    attacher(rig, objs, "bassin")


def fleur(rig, f):
    """Fleur de flamboyant côté GAUCHE de la tête (+X) : 4 pétales rouges, 1 pétale strié jaune, étamines."""
    rouge, jaune = f["fleur"]
    tete = obj_os(rig, "tete", ["tete"]); c, r = boite(tete)
    d = Vector((0.55, -0.45, 0.7)).normalized()
    p, nrm = sur(tete, c, d, 0.0)
    nrm = (nrm + Vector((0.1, -0.9, 0.15))).normalized()  # la fleur regarde vers l'avant (planche de face)
    R = X.cadre(Vector((0, 0, 1)) - nrm * nrm.z, nrm)  # Y local ≈ haut, Z local = normale
    Rm = R.to_4x4()
    mr = mat_petale("petale_fleur", rouge, "#C2321F")
    mj = mat_petale("petale_strie", jaune, "#E0B840")
    mst = materiau("strie", lin("#B02A1C"), 0.5)
    taille = r.x * 0.8
    objs = []
    for i in range(5):
        a = math.radians(i * 72)
        dirp = Vector((-math.sin(a), math.cos(a), 0.0))
        m = mj if i == 0 else mr
        pe = feuille("fleur_petale", m, taille, taille * 0.46, courbure=0.5, dents=0, plie=0.1, pointe=0.6)
        Rl = X.cadre(dirp, Vector((0, 0, 1)))
        pe.matrix_world = Matrix.Translation(p + nrm * (0.02 + 0.004 * i)) @ Rm @ Rl.to_4x4() @ \
            Matrix.Rotation(math.radians(-14), 4, "X")
        objs.append(pe)
        for st in tube("fleur_strie", [(0, taille * 0.12, 0.004), (0, taille * 0.5, 0.012), (0, taille * 0.85, 0.02)],
                       [0.004, 0.003, 0.0015], mst):
            st.matrix_world = pe.matrix_basis @ st.matrix_basis
            objs.append(st)
    coeur = sphere("fleur_coeur", (0, 0, 0), (taille * 0.2, taille * 0.2, taille * 0.12), mat_petale("coeur", jaune, jaune))
    coeur.matrix_world = Matrix.Translation(p + nrm * 0.035) @ Rm @ coeur.matrix_basis
    objs.append(coeur)
    me = materiau("etamine", lin("#7A1E12"), 0.4)
    for i in range(6):
        a = math.radians(30 + i * 60)
        q0 = Vector((0, 0, 0)); q1 = Vector((math.cos(a) * taille * 0.35, math.sin(a) * taille * 0.35, taille * 0.45))
        et = tube("fleur_etamine", [q0, q0.lerp(q1, 0.5) + Vector((0, 0, taille * 0.12)), q1], [0.003, 0.0025, 0.002], me)
        bout = sphere("fleur_anthere", q1, (0.009,) * 3, me, seg=12, anneaux=6)
        for o in et + [bout]:
            o.matrix_world = Matrix.Translation(p + nrm * 0.03) @ Rm @ o.matrix_basis
            objs.append(o)
    attacher(rig, objs, "tete")


def collier(rig, f, n=9):
    """Collier de graines rouges à œil noir (graines de liane, pas de métal) sur un fil de fibre."""
    th = obj_os(rig, "colonne", ["thorax"]); c, r = boite(th)
    z = c.z + r.z * 0.8
    mg = bosseler(materiau("graine_rouge", lin("#C8102E"), 0.18, vernis=0.8), 0.1, 60)
    mo = materiau("graine_oeil", lin("#1A0A08"), 0.2, vernis=0.8)
    objs, fil = [], []
    for i in range(n + 6):
        a = math.radians(-78 + 156 * i / (n + 5))
        out = Vector((math.sin(a), -math.cos(a), 0))
        h = sur(th, Vector((c.x, c.y, z - 0.05 * math.cos(a) ** 2)), out, 0.018)
        if h:
            fil.append(h[0])
    for j, q in enumerate(fil[3:-3]):
        out = (q - Vector((c.x, c.y, q.z))).normalized()
        g = sphere("collier_graine", q, (0.034, 0.034, 0.028), mg, rot=X.cadre(out, Vector((0, 0, 1))), seg=24, anneaux=12)
        o = sphere("collier_oeil", q + out * 0.026, (0.014, 0.014, 0.01), mo, rot=X.cadre(Vector((0, 0, 1)), out), seg=16, anneaux=8)
        objs += [g, o]
    objs += (tube("collier_fil", fil, [0.004] * len(fil), mat_fibre("fil", "#7A5A30"), bouts=True))
    attacher(rig, objs, "colonne")


def echarpe(rig, f, largeur=0.1):
    """Deux bandes de raphia croisées sur la poitrine (bandoulières), visibles devant et dans le dos."""
    th = obj_os(rig, "colonne", ["thorax"]); c, r = boite(th)
    m = mat_fibre("raphia", f["echarpe"])
    objs = []
    for sgn in (1, -1):
        pts = []
        for i in range(49):
            ph = 2 * math.pi * i / 48
            out = Vector((math.sin(ph), -math.cos(ph), 0))
            z = c.z - r.z * 0.05 + sgn * r.z * 0.68 * math.sin(ph)
            h = sur(th, Vector((c.x, c.y, z)), out, 0.016 + 0.004 * (sgn > 0))
            if h:
                pts.append(h[0])
        o = ruban("echarpe", pts, largeur, 0.014, lambda p: (p - Vector((c.x, c.y, p.z))).normalized(), m)
        objs.append(o)
    attacher(rig, objs, "colonne")


def os_avantbras(rig):
    return [b.name for b in rig.data.bones if b.name.startswith("avantbras")]


def anneau_os(rig, os_nom, t, ep, mat, nom, decal=0.006, haut=None):
    """Anneau autour d'un os (bracelet, lien) mesuré sur le maillage du membre."""
    b = rig.data.bones[os_nom]
    mw = rig.matrix_world
    a = mw @ b.head_local; z = mw @ b.tail_local
    q = a.lerp(z, t); d = (z - a).normalized()
    u = d.orthogonal().normalized(); v = d.cross(u)
    pts = []
    for i in range(25):
        ang = 2 * math.pi * i / 24
        w = u * math.cos(ang) + v * math.sin(ang)
        rr = None
        for o in rig.children:
            if o.parent_bone == os_nom and o.type == "MESH" and not o.get("costume"):
                h = rayon(o, q + w * 0.4, -w)
                if h and (rr is None or (h[0] - q).length > rr):
                    rr = (h[0] - q).length
        pts.append(q + w * ((rr or 0.04) + decal))
    o = tube(nom, pts, [ep] * len(pts), mat, bouts=False)
    return o


def bracelets(rig, f):
    """Bracelets de liane verte (2 brins) aux poignets des quatre bras (planche Zuri)."""
    m = bosseler(bruiter(materiau("liane_bracelet", lin("#5E7A2A"), 0.45, sss=0.1), 0.25, 20), 0.2, 80)
    for nom in os_avantbras(rig):
        objs = anneau_os(rig, nom, 0.66, 0.0075, m, "bracelet") + anneau_os(rig, nom, 0.74, 0.0075, m, "bracelet")
        attacher(rig, objs, nom)


def plastron(rig, f):
    """Plastron de trois plaques d'écorce imbriquées, liens croisés en X (Gardienne)."""
    th = obj_os(rig, "colonne", ["thorax"]); c, r = boite(th)
    me = mat_ecorce_plate("ecorce_plastron", f["ecorce"])
    ml = mat_fibre("lien_plastron", f["lien"])
    objs = []
    rangs = 3
    for k in range(rangs):
        z1 = c.z + r.z * (0.78 - k * 0.5); z0 = z1 - r.z * 0.62
        largeur = (1.25 - 0.12 * k)
        nu, nv = 18, 7
        verts, faces = [], []
        for j in range(nv + 1):
            z = z0 + (z1 - z0) * j / nv
            w = largeur * (0.82 + 0.18 * j / nv)
            for i in range(nu + 1):
                a = math.radians(-70 * w + 140 * w * i / nu)
                out = Vector((math.sin(a), -math.cos(a), 0))
                h = sur(th, Vector((c.x, c.y, z)), out, 0.03 + 0.014 * (rangs - k) + 0.012 * (j / nv) + 0.03 * abs(math.sin(a)))
                verts.append(tuple(h[0]) if h else tuple(c + out * r.x))
        for j in range(nv):
            for i in range(nu):
                a0 = j * (nu + 1) + i
                faces.append((a0, a0 + 1, a0 + nu + 2, a0 + nu + 1))
        pl = objet_maillage("plastron", verts, faces, me)
        so = pl.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.022; so.offset = -1
        bv = pl.modifiers.new("b", "BEVEL"); bv.width = 0.008; bv.segments = 2
        sd = pl.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
        objs.append(pl)
        # lien en X au centre de la plaque
        zm = (z0 + z1) / 2; hh = (z1 - z0) * 0.28
        for sg in (1, -1):
            pts = []
            for t in range(7):
                u = -1 + 2 * t / 6
                a = math.radians(14 * u * sg)
                out = Vector((math.sin(a), -math.cos(a), 0))
                h = sur(th, Vector((c.x, c.y, zm + hh * u)), out, 0.03 + 0.014 * (rangs - k) + 0.04)
                if h:
                    pts.append(h[0])
            objs += (tube("plastron_lien", pts, [0.011] * len(pts), ml))
    attacher(rig, objs, "colonne")


def brassards(rig, f):
    """Brassards d'écorce sur les quatre avant-bras, tenus par un lien."""
    me = mat_ecorce_plate("ecorce_brassard", f["ecorce"])
    ml = mat_fibre("lien_brassard", f["lien"])
    for nom in os_avantbras(rig):
        b = rig.data.bones[nom]; mw = rig.matrix_world
        a = mw @ b.head_local; z = mw @ b.tail_local
        q0 = a.lerp(z, 0.35); q1 = a.lerp(z, 0.82)
        r0 = r1 = 0.05
        for o in rig.children:
            if o.parent_bone == nom and o.type == "MESH" and not o.get("costume"):
                d = (z - a).normalized(); w = d.orthogonal().normalized()
                for t, which in ((0.35, 0), (0.82, 1)):
                    q = a.lerp(z, t)
                    h = rayon(o, q + w * 0.4, -w)
                    if h:
                        if which == 0:
                            r0 = max(r0 if r0 != 0.05 else 0, (h[0] - q).length)
                        else:
                            r1 = max(r1 if r1 != 0.05 else 0, (h[0] - q).length)
        br = segment("brassard", q0, q1, r0 + 0.02, r1 + 0.017, me, renfle=0.08)
        objs = [br] + anneau_os(rig, nom, 0.6, 0.009, ml, "brassard_lien", decal=0.026)
        attacher(rig, objs, nom)


def mat_feuille_seche(nom, c0):
    """Feuille morte : brun ocre marbré, nervures plus claires en relief, taches sombres, mate et opaque."""
    m = materiau(nom, c0, 0.75)
    nt = m.node_tree; N = Noeuds(nt); b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["UV"], sep.inputs[0])
    u = N.math("ABSOLUTE", N.math("SUBTRACT", sep.outputs[0], 0.5))
    # nervure centrale + nervures latérales obliques
    centrale = N.math("SUBTRACT", 1.0, N.smooth(u, 0.004, 0.014))
    lat = N.math("SINE", N.math("MULTIPLY", N.math("SUBTRACT", sep.outputs[1], N.math("MULTIPLY", u, 0.9)), 55.0))
    laterales = N.math("MULTIPLY", N.smooth(lat, 0.93, 0.99), N.smooth(u, 0.02, 0.05))
    nerv = N.math("MAXIMUM", centrale, N.math("MULTIPLY", laterales, 0.7))
    tx = N.n("ShaderNodeTexNoise", in_Scale=6.0, in_Detail=8.0, in_Roughness=0.6)
    N.l(tc.outputs["Object"], tx.inputs["Vector"])
    tache = N.n("ShaderNodeTexNoise", in_Scale=14.0, in_Detail=2.0); N.l(tc.outputs["Object"], tache.inputs["Vector"])
    col = N.mix(N.smooth(tx.outputs["Fac"], 0.3, 0.7), tuple(x * 0.6 for x in c0), tuple(min(1, x * 1.25) for x in c0))
    col = N.mix(N.math("MULTIPLY", N.smooth(tache.outputs["Fac"], 0.6, 0.75), 0.7), col, tuple(x * 0.35 for x in c0))
    col = N.mix(N.math("MULTIPLY", nerv, 0.8), col, tuple(min(1, x * 1.6) for x in c0))
    N.l(col, b.inputs["Base Color"])
    h = N.math("ADD", N.math("MULTIPLY", nerv, 0.5), N.math("MULTIPLY", tx.outputs["Fac"], 0.3))
    bp = N.n("ShaderNodeBump", in_Strength=0.6, in_Distance=0.01)
    N.l(h, bp.inputs["Height"]); N.l(bp.outputs["Normal"], b.inputs["Normal"])
    return detailler(m, 150, 0.4, 0.003, False)


def cape_seche(rig, f):
    """Cape de feuille sèche dans le dos (Gardienne), des épaules jusqu'aux mollets."""
    c0 = lin(f["cape"])
    m = mat_feuille_seche("feuille_seche", c0)
    th = obj_os(rig, "colonne", ["thorax"]); c, r = boite(th)
    os_cape = "cape" if "cape" in rig.data.bones else "colonne"
    # cape drapée : grille qui tombe des épaules et épouse le dos et le gastre (lancers de rayons depuis l'arrière)
    corps = [o for o in rig.children if o.type == "MESH" and o.parent_bone in ("colonne", "bassin", "gastre")
             and not o.get("costume")]
    nu, nv = 16, 26
    z_haut = c.z + r.z * 0.9; z_bas = 0.4 * (c.z + r.z)  # jusqu aux genoux
    verts, faces, uvs = [], [], []
    for j in range(nv + 1):
        v = j / nv
        z = z_haut + (z_bas - z_haut) * v
        demi = r.x * (1.15 + 1.5 * v ** 0.8) * (1 - 0.55 * max(0.0, v - 0.75) ** 1.5 / 0.25 ** 1.5 * 0.8)
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            x = c.x + u * demi
            yb = c.y + r.y * 0.6
            for o in corps:
                h = rayon(o, Vector((x * 0.85, c.y + 3.0, z)), Vector((0, -1, 0)))
                if h:
                    yb = max(yb, h[0].y)
            y = yb + 0.045 + 0.05 * v + 0.03 * (u * u) * (1 - v) - 0.12 * abs(u) ** 3 * v
            y += 0.012 * math.sin(u * 9 + v * 4)  # plis
            z += (0.05 * math.sin(i * 2.7) - 0.09 * (1 - u * u)) * (j == nv)  # bas déchiqueté, pointe au milieu
            verts.append((x, y, z)); uvs.append((u * 0.5 + 0.5, v))
    for j in range(nv):
        for i in range(nu):
            k0 = j * (nu + 1) + i
            faces.append((k0, k0 + nu + 1, k0 + nu + 2, k0 + 1))
    fe = objet_maillage("cape_seche", verts, faces, m)
    uvl = fe.data.uv_layers.new(name="UVMap")
    for poly in fe.data.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[fe.data.loops[li].vertex_index]
    so = fe.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.008; so.offset = 0
    sd = fe.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
    dp = fe.modifiers.new("froisse", "DISPLACE")
    tx = bpy.data.textures.new("froisse", "CLOUDS"); tx.noise_scale = 0.1
    dp.texture = tx; dp.strength = 0.02
    objs = [fe]
    # attache : lien de fibre autour du cou, noué devant
    ml = mat_fibre("lien_cape", f["lien"])
    pts = []
    for i in range(25):
        a = 2 * math.pi * i / 24
        out = Vector((math.sin(a), -math.cos(a), 0))
        h = sur(th, Vector((c.x, c.y, c.z + r.z * 0.88)), out, 0.02)
        if h:
            pts.append(h[0])
    objs += tube("cape_lien", pts, [0.012] * len(pts), ml, bouts=False)
    attacher(rig, objs, os_cape)


def mandibules(rig, f):
    """Mandibules courtes de part et d'autre du menton ; la gauche (+X) ébréchée avec un éclat clair."""
    tete = obj_os(rig, "tete", ["tete"]); c, r = boite(tete)
    m = bosseler(materiau("mandibule", tuple(x * 0.3 for x in lin(f["chitine"])), 0.3, vernis=0.5), 0.1, 80)
    mc = materiau("eclat", lin("#E9D9B8"), 0.5)
    objs = []
    for s in (1, -1):
        p, n = sur(tete, c, Vector((0.3 * s, -0.66, -0.7)), -0.01)
        q1 = p + Vector((0.15 * s, -0.5, -0.85)).normalized() * r.x * 0.2
        q2 = q1 + Vector((-0.9 * s, -0.3, -0.25)).normalized() * r.x * (0.13 if s > 0 else 0.19)
        man = tube("mandibule", [p, q1, q2], [0.045, 0.034, 0.016 if s > 0 else 0.008], m)
        for o in man[:1]:
            o.data.bevel_resolution = 3
        objs += man
        for t in (0.4, 0.75):  # dents internes
            q = q1.lerp(q2, t)
            objs.append(segment("mandibule_dent", q, q + Vector((-0.5 * s, -0.1, 0.5)).normalized() * 0.026,
                                0.01, 0.002, m))
        if s > 0:  # éclat clair à la cassure (mandibule gauche anatomique)
            e = sphere("mandibule_eclat", q2 + Vector((0.004, -0.012, 0.0)), (0.018, 0.01, 0.014), mc, seg=12, anneaux=6)
            e.rotation_euler = (0.4, 0.3, 0.7)
            objs.append(e)
    attacher(rig, objs, "tete")


def pagne(rig, f, n=12):
    """Pagne court de feuilles vertes (garçons du nid, ouvrière générique)."""
    c0 = lin(f["pagne"])
    m = mat_feuille("feuille_pagne", tuple(x * 0.8 for x in c0), tuple(min(1, x * 1.35) for x in c0),
                    tuple(min(1, x * 1.8) for x in c0))
    ha = obj_os(rig, "bassin", ["hanches"]); c, r = boite(ha)
    objs = []
    z0 = c.z + r.z * 0.8
    for i in range(n):
        a = math.radians(-170 + i * 340 / (n - 1))
        out = Vector((math.sin(a), -math.cos(a), 0))
        h = sur(ha, Vector((c.x, c.y, z0)), out, 0.012)
        loc = h[0] if h else c + out * r.x
        fe = feuille("pagne", m, 0.42, 0.15, courbure=0.4, dents=6, pointe=0.85)
        placer(fe, loc, X.cadre(out * 0.38 + Vector((0, 0, -1)), out))
        objs.append(fe)
    pts = []
    for i in range(33):
        a = 2 * math.pi * i / 32
        out = Vector((math.sin(a), -math.cos(a), 0))
        h = sur(ha, Vector((c.x, c.y, z0)), out, 0.012)
        pts.append(h[0] if h else c + out * r.x)
    objs += (tube("pagne_lien", pts, [0.014] * len(pts), mat_fibre("lien_pagne", "#6B5A35"), bouts=False))
    attacher(rig, objs, "bassin")


COSTUMES = dict(jupe=jupe_petales, fleur=fleur, collier=collier, echarpe=echarpe, bracelets=bracelets,
                plastron=plastron, brassards=brassards, cape_seche=cape_seche, mandibules=mandibules, pagne=pagne)
