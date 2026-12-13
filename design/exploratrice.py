"""Fourmi exploratrice (personnage principal), d'après l'image de référence de reno.

Formes simples (sphères, tubes, feuilles) pour un rendu Cycles CPU rapide.
Usage : python exploratrice.py <dossier_sortie> [images] [largeur hauteur samples] [image_fixe]
  - images = 0 : une seule image fixe (image_fixe donne le numéro de frame)
"""
import bpy, math, sys
from mathutils import Vector, Matrix

# ---------------------------------------------------------------- charte
C = dict(
    peau=(0.36, 0.09, 0.035), peau_sss=0.0,
    gant=(0.16, 0.06, 0.03), cuir=(0.22, 0.11, 0.05), bois=(0.28, 0.16, 0.07),
    feuille=(0.22, 0.42, 0.06), feuille_claire=(0.45, 0.58, 0.14), lin=(0.72, 0.64, 0.46),
    gland=(0.62, 0.38, 0.12), cupule=(0.30, 0.18, 0.08), baie=(0.55, 0.05, 0.12),
    iris=(0.35, 0.13, 0.03), sourcil=(0.12, 0.04, 0.02), bouche=(0.25, 0.02, 0.02),
    fond_haut=(0.42, 0.55, 0.38), fond_bas=(0.95, 0.85, 0.65), sol=(0.75, 0.62, 0.45),
)
FPS = 24


def mat(nom, couleur, rug=0.5, sss=0.0, emission=0.0, bruit=0.0):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*couleur, 1)
    b.inputs["Roughness"].default_value = rug
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.4, 0.12, 0.06)
        b.inputs["Subsurface Scale"].default_value = 0.05
    if emission:
        b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        b.inputs["Emission Strength"].default_value = emission
    if bruit:  # légère variation de teinte (feuilles, bois, cuir)
        tx = nt.nodes.new("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = 12
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*[c * (1 - bruit) for c in couleur], 1)
        ramp.color_ramp.elements[1].color = (*[min(1, c * (1 + bruit)) for c in couleur], 1)
        nt.links.new(tx.outputs["Fac"], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    return m


def lier(enfant, parent):
    """Parente en gardant la position monde."""
    bpy.context.view_layer.update()
    enfant.parent = parent
    enfant.matrix_parent_inverse = parent.matrix_world.inverted()


def pivot(nom, loc, parent=None):
    e = bpy.data.objects.new(nom, None); e.location = loc
    bpy.context.scene.collection.objects.link(e)
    if parent:
        lier(e, parent)
    return e


def sphere(nom, loc, ech, m, parent, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, location=loc, rotation=rot)
    o = bpy.context.object; o.name = nom; o.scale = ech
    o.data.materials.append(m); bpy.ops.object.shade_smooth(); lier(o, parent)
    return o


def cylindre(nom, loc, r, h, m, parent, rot=(0, 0, 0), biseau=0.02):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=32, location=loc, rotation=rot)
    o = bpy.context.object; o.name = nom; o.data.materials.append(m)
    if biseau:
        bv = o.modifiers.new("b", "BEVEL"); bv.width = biseau; bv.segments = 3
    bpy.ops.object.shade_smooth(); lier(o, parent)
    return o


def tube(nom, pts, rayons, m, parent, bouts=True):
    cu = bpy.data.curves.new(nom, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = 1.0; cu.bevel_resolution = 5; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for bp, p, r in zip(sp.bezier_points, pts, rayons):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = r
    o = bpy.data.objects.new(nom, cu); bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(m); lier(o, parent)
    if bouts:
        for p, r in ((pts[0], rayons[0]), (pts[-1], rayons[-1])):
            sphere(nom + "_bout", p, (r,) * 3, m, parent)
    return o


def feuille(nom, loc, longueur, largeur, m, parent, rot=(0, 0, 0), courbure=0.25, dents=7):
    """Feuille dentelée, tige à l'origine, pointe vers +Y local, bombée."""
    n = 48; pts = []
    for i in range(n + 1):  # bord droit puis gauche
        t = i / n
        w = largeur * math.sin(math.pi * t ** 0.8) * (1 + 0.08 * abs(math.sin(t * math.pi * dents)))
        pts.append((w, t * longueur))
    contour = pts + [(-x, y) for x, y in reversed(pts[1:-1])]
    verts = [(0, 0.5 * longueur, 0)] + [(x, y, 0) for x, y in contour]
    verts = [(x, y, courbure * x * x / max(largeur, 1e-3) - 0.08 * courbure * y) for x, y, _ in verts]
    k = len(contour)
    faces = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)]
    me = bpy.data.meshes.new(nom); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(nom, me); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot; o.data.materials.append(m)
    so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.008
    sd = o.modifiers.new("sub", "SUBSURF"); sd.levels = sd.render_levels = 1
    for p in me.polygons:
        p.use_smooth = True
    lier(o, parent)
    return o


def gland(nom, loc, taille, M, parent, rot=(0, 0, 0)):
    p = pivot(nom, loc, parent); p.rotation_euler = rot
    bpy.context.view_layer.update()
    w = p.matrix_world
    sphere(nom + "_noix", w @ Vector((0, 0, -0.35 * taille)), (0.8 * taille, 0.8 * taille, taille), M["gland"], p)
    sphere(nom + "_cupule", w @ Vector((0, 0, 0.15 * taille)), (0.85 * taille, 0.85 * taille, 0.5 * taille), M["cupule"], p)
    return p


def sur_tete(c, e, lon, lat, enfonce=0.0):
    """Point à la surface de la tête. lon=0 : face (-Y), lon>0 vers +X."""
    lo, la = math.radians(lon), math.radians(lat)
    n = Vector((math.sin(lo) * math.cos(la), -math.cos(lo) * math.cos(la), math.sin(la)))
    p = Vector((c[0] + e[0] * n.x, c[1] + e[1] * n.y, c[2] + e[2] * n.z))
    nor = Vector((n.x / e[0], n.y / e[1], n.z / e[2])).normalized()
    return p - nor * enfonce, nor


def construire():
    M = {k: mat(k, v, 0.5) for k, v in C.items() if not k.startswith(("fond", "peau_"))}
    M["peau"] = mat("peau", C["peau"], 0.45, C["peau_sss"])
    M["feuille"] = mat("feuille", C["feuille"], 0.55, 0.1, bruit=0.35)
    M["feuille_claire"] = mat("feuille_claire", C["feuille_claire"], 0.55, 0.1, bruit=0.3)
    M["bois"] = mat("bois", C["bois"], 0.7, bruit=0.4)
    M["cuir"] = mat("cuir", C["cuir"], 0.65, bruit=0.3)
    M["blanc"] = mat("blanc", (0.95, 0.94, 0.9), 0.3)
    M["noir"] = mat("noir", (0.01, 0.01, 0.01), 0.2)
    M["reflet"] = mat("reflet", (1, 1, 1), 0.5, emission=8)
    M["dent"] = mat("dent", (0.95, 0.93, 0.88), 0.3)
    M["langue"] = mat("langue", (0.75, 0.25, 0.25), 0.4)

    R = pivot("Exploratrice", (0, 0, 0))
    corps = pivot("corps", (0, 0, 0.85), R)  # respire

    # ---- jambes + bottes
    for s in (1, -1):
        x = 0.17 * s
        tube("cuisse", [(x, 0, 0.88), (x * 1.25, -0.04, 0.52), (x * 1.45, 0, 0.26)],
             [0.055, 0.045, 0.045], M["peau"], R)
        sphere("genou", (x * 1.25, -0.04, 0.52), (0.052,) * 3, M["peau"], R)
        bx = x * 1.5
        cylindre("tige_botte", (bx, 0.0, 0.2), 0.105, 0.24, M["cuir"], R)
        cylindre("revers", (bx, 0.0, 0.32), 0.112, 0.05, M["feuille"], R, biseau=0.01)
        sphere("pied", (bx, -0.1, 0.085), (0.13, 0.21, 0.085), M["cuir"], R)
        cylindre("semelle", (bx, -0.08, 0.025), 0.13, 0.05, M["bois"], R, biseau=0.015).scale = (1, 1.75, 1)
        for k in range(3):
            tube("lacet", [(bx - 0.06, -0.12 - 0.012 * k, 0.17 + 0.04 * k), (bx, -0.14 - 0.012 * k, 0.18 + 0.04 * k),
                           (bx + 0.06, -0.12 - 0.012 * k, 0.17 + 0.04 * k)], [0.008] * 3, M["gland"], R, bouts=False)

    # ---- gastre (abdomen de fourmi) derrière, thorax, tunique
    sphere("gastre", (0, 0.32, 0.95), (0.34, 0.42, 0.30), M["peau"], corps, (math.radians(25), 0, 0))
    sphere("thorax", (0, 0, 1.18), (0.16, 0.13, 0.24), M["peau"], corps)
    sphere("tunique", (0, -0.01, 1.17), (0.175, 0.145, 0.21), M["lin"], corps)
    cylindre("ceinture", (0, 0, 0.99), 0.175, 0.05, M["cuir"], corps).scale = (1, 0.85, 1)
    bpy.ops.mesh.primitive_torus_add(location=(0.05, -0.155, 0.99), rotation=(math.radians(90), 0, 0),
                                     major_radius=0.035, minor_radius=0.01)
    o = bpy.context.object; o.data.materials.append(M["gland"]); lier(o, corps)
    gland("gland_ceinture", (-0.11, -0.15, 0.93), 0.045, M, corps)
    # jupe de feuilles
    for i in range(9):
        a = math.radians(-160 + i * 40)
        p = Vector((0.16 * math.sin(a), -0.13 * math.cos(a), 0.98))
        feuille("jupe", p, 0.26, 0.09, M["feuille"] if i % 2 else M["feuille_claire"], corps,
                (math.radians(160), math.radians(-12 * math.cos(a)) , -a + math.pi), courbure=0.3)
    # col de feuilles + broche
    for i in range(6):
        a = math.radians(-75 + i * 30)
        feuille("col", (0.13 * math.sin(a), -0.10 * math.cos(a), 1.37), 0.18, 0.08, M["feuille_claire"], corps,
                (math.radians(115), 0, -a + math.pi), courbure=0.4)
    cylindre("broche", (0, -0.17, 1.33), 0.045, 0.02, M["bois"], corps, rot=(math.radians(80), 0, 0), biseau=0.006)
    # cape : deux grandes feuilles dans le dos
    capes = []
    for s, ang in ((1, 40), (-1, -15)):
        cp = pivot("cape_pivot", (0.12 * s, 0.1, 1.36), corps)
        feuille("cape", (0.12 * s, 0.1, 1.36), 0.85, 0.3, M["feuille"], cp,
                (math.radians(-160), math.radians(ang), math.radians(35 * s)), courbure=0.2, dents=9)
        capes.append(cp)
    # sacoche + bandoulière
    sac = pivot("sacoche", (0.3, -0.12, 0.84), corps)
    bpy.ops.mesh.primitive_cube_add(location=(0.3, -0.12, 0.84))
    o = bpy.context.object; o.scale = (0.14, 0.07, 0.12); o.data.materials.append(M["cuir"])
    bv = o.modifiers.new("b", "BEVEL"); bv.width = 0.05; bv.segments = 4; lier(o, sac)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cube_add(location=(0.3, -0.19, 0.89))
    o = bpy.context.object; o.scale = (0.145, 0.012, 0.08); o.rotation_euler = (math.radians(-8), 0, 0)
    o.data.materials.append(M["cuir"]); bv = o.modifiers.new("b", "BEVEL"); bv.width = 0.01; lier(o, sac)
    feuille("deco_sac", (0.32, -0.205, 0.86), 0.07, 0.03, M["feuille_claire"], sac, (math.radians(-95), 0, math.radians(30)))
    for k, dx in enumerate((0.36, 0.42)):
        gland("gland_sac", (dx, -0.15, 0.68 - 0.02 * k), 0.04, M, sac)
    tube("bandouliere", [(-0.15, -0.06, 1.36), (0.0, -0.17, 1.18), (0.2, -0.16, 0.98), (0.3, -0.12, 0.92)],
         [0.018] * 4, M["cuir"], corps, bouts=False)

    # ---- bras droit (côté -X) tient le bâton
    tube("bras_d", [(-0.17, 0, 1.32), (-0.36, -0.02, 1.1), (-0.5, -0.12, 1.02)], [0.04, 0.035, 0.035], M["peau"], corps)
    sphere("coude_d", (-0.36, -0.02, 1.1), (0.04,) * 3, M["peau"], corps)
    cylindre("manchette_d", (-0.47, -0.1, 1.035), 0.05, 0.08, M["cuir"], corps, rot=(math.radians(-60), 0, math.radians(-60)))
    sphere("main_d", (-0.55, -0.14, 1.02), (0.07, 0.065, 0.075), M["gant"], corps)
    # bâton + liane
    b0, b1 = Vector((-0.66, -0.14, 0.0)), Vector((-0.54, -0.14, 1.72))
    tube("baton", [b0, (b0 + b1) / 2 + Vector((0.02, 0, 0)), b1], [0.032, 0.03, 0.035], M["bois"], R)
    liane = []
    for i in range(40):
        t = 0.25 + 0.7 * i / 39; a = t * 6 * math.pi
        liane.append(b0.lerp(b1, t) + Vector((0.045 * math.cos(a), 0.045 * math.sin(a), 0)))
    tube("liane", liane, [0.012] * 40, M["feuille_claire"], R)
    cylindre("cosse", b1 + Vector((0, 0, 0.07)), 0.085, 0.12, M["bois"], R, biseau=0.03)
    for k in range(6):
        a = k * math.pi / 3
        sphere("trou", b1 + Vector((0.045 * math.cos(a), 0.045 * math.sin(a), 0.13)), (0.018, 0.018, 0.01), M["noir"], R)
    for k, a in enumerate((40, 150, 260)):
        feuille("f_baton", b1 + Vector((0, 0, 0.05 - 0.4 * k)), 0.12, 0.05, M["feuille_claire"], R,
                (math.radians(-40), 0, math.radians(a)))

    # ---- tête (pivot au cou) : regarde au loin
    tete = pivot("tete_pivot", (0, 0, 1.42), corps)
    sphere("cou", (0, 0, 1.43), (0.08, 0.08, 0.08), M["peau"], tete)
    tc, te = (0, -0.02, 1.74), (0.31, 0.28, 0.30)
    sphere("tete", tc, te, M["peau"], tete)
    regard = Vector((0.45, -1.0, 0.45)).normalized()
    for s in (1, -1):
        r = 0.095
        p, n = sur_tete(tc, te, 24 * s, 6, r * 0.55)
        sphere("oeil", p, (r, r, r * 1.12), M["blanc"], tete)
        d = (n * 0.4 + regard).normalized()
        sphere("iris", p + d * (r - 0.065 * 0.5), (0.065,) * 3, M["iris"], tete)
        sphere("pupille", p + d * (r + 0.065 * 0.5 - 0.035 * 0.6), (0.035,) * 3, M["noir"], tete)
        sphere("reflet", p + d * (r + 0.03) + Vector((-0.015, 0, 0.025)), (0.014,) * 3, M["reflet"], tete)
        sb, _ = sur_tete(tc, te, 10 * s, 26, -0.01); sm, _ = sur_tete(tc, te, 24 * s, 31, -0.012)
        se, _ = sur_tete(tc, te, 40 * s, 27, -0.01)
        tube("sourcil", [sb, sm, se], [0.014, 0.018, 0.01], M["sourcil"], tete)
    # bouche ouverte souriante
    pb, nb = sur_tete(tc, te, 4, -26, 0.025)
    sphere("bouche", pb, (0.085, 0.035, 0.05), M["bouche"], tete, (math.radians(-25), 0, 0))
    sphere("dents", pb + Vector((0, -0.012, 0.022)), (0.07, 0.025, 0.018), M["dent"], tete, (math.radians(-25), 0, 0))
    sphere("langue", pb + Vector((0.01, -0.01, -0.025)), (0.05, 0.025, 0.02), M["langue"], tete)
    for s in (1, -1):  # joues
        pj, _ = sur_tete(tc, te, 38 * s, -12, 0.03)
        sphere("joue", pj, (0.07, 0.05, 0.06), M["peau"], tete)
    # antennes coudées, massue au bout (pivots pour le balancement)
    antennes = []
    for s in (1, -1):
        base, _ = sur_tete(tc, te, 22 * s, 48, 0.02)
        ap = pivot("antenne_pivot", base, tete)
        coude = base + Vector((0.08 * s, -0.02, 0.38))
        bout = coude + Vector((0.32 * s, -0.05, 0.08))
        tube("antenne", [base, coude, coude + (bout - coude) * 0.5 + Vector((0, 0, 0.06)), bout],
             [0.018, 0.016, 0.016, 0.02], M["peau"], ap)
        sphere("massue", bout + Vector((0.04 * s, 0, -0.01)), (0.09, 0.04, 0.04), M["peau"], ap,
               (0, math.radians(20 * s), 0))
        antennes.append(ap)
    # chapeau de feuille, gland et baies
    chap = pivot("chapeau", (0, 0, 1.92), tete)
    chap.rotation_euler = (math.radians(-8), math.radians(-12), 0)
    sphere("calotte", (0, 0.0, 1.93), (0.30, 0.28, 0.16), M["feuille"], chap)
    sphere("bord", (0, -0.02, 1.95), (0.52, 0.48, 0.03), M["feuille"], chap)
    for i in range(7):  # bord dentelé : petites feuilles
        a = i * 2 * math.pi / 7
        feuille("bord_f", (0.38 * math.cos(a), 0.35 * math.sin(a), 1.95), 0.2, 0.09, M["feuille"], chap,
                (0, 0, a - math.pi / 2), courbure=-0.15)
    for k, a in enumerate((140, 175, 205)):
        feuille("deco_chap", (-0.22, -0.12, 2.0), 0.24, 0.09, M["feuille_claire"], chap,
                (math.radians(-60), 0, math.radians(a)))
    gland("gland_chap", (-0.2, -0.2, 2.06), 0.07, M, chap, (math.radians(-30), 0, 0))
    for dx, dz in ((-0.31, 2.0), (-0.27, 1.95)):
        sphere("baie", (dx, -0.25, dz), (0.035,) * 3, M["baie"], chap)

    # ---- bras gauche levé, main en visière au front (suit la tête)
    epaule = pivot("epaule_g", (0.17, 0, 1.32), corps)
    tube("bras_g", [(0.17, 0, 1.32), (0.45, -0.05, 1.58), (0.3, -0.25, 1.9)], [0.04, 0.035, 0.035], M["peau"], epaule)
    sphere("coude_g", (0.45, -0.05, 1.58), (0.042,) * 3, M["peau"], epaule)
    cylindre("manchette_g", (0.36, -0.18, 1.8), 0.05, 0.09, M["cuir"], epaule, rot=(math.radians(40), math.radians(30), 0))
    sphere("main_g", (0.22, -0.3, 1.96), (0.12, 0.08, 0.035), M["gant"], epaule, (math.radians(10), math.radians(-20), math.radians(25)))

    return dict(racine=R, corps=corps, tete=tete, epaule=epaule, antennes=antennes, capes=capes)


def animer(P, n):
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, n
    for f in range(1, n + 1):
        t = (f - 1) / FPS
        scan = math.sin(t * 2 * math.pi / 3.2) * math.radians(18)  # balaye l'horizon
        P["tete"].rotation_euler = (0, math.radians(3) * math.sin(t * 3), scan)
        P["tete"].keyframe_insert("rotation_euler", frame=f)
        P["epaule"].rotation_euler = (0, 0, scan * 0.8)
        P["epaule"].keyframe_insert("rotation_euler", frame=f)
        P["corps"].scale = (1, 1, 1 + 0.012 * math.sin(t * 2 * math.pi / 1.6))  # respiration
        P["corps"].keyframe_insert("scale", frame=f)
        for k, a in enumerate(P["antennes"]):
            a.rotation_euler = (math.radians(6) * math.sin(t * 5 + k), math.radians(5) * math.sin(t * 3.7 + 2 * k), 0)
            a.keyframe_insert("rotation_euler", frame=f)
        for k, c in enumerate(P["capes"]):  # la cape flotte au vent
            c.rotation_euler = (math.radians(-10 - 7 * math.sin(t * 4 + k)), 0, math.radians(4) * math.sin(t * 2.3 + k))
            c.keyframe_insert("rotation_euler", frame=f)


def cyclorama(sc):
    """Fond studio courbe : sol crème qui remonte en mur vert, sans ligne d'horizon."""
    prof = [(-30, 0)] + [(6 + 4 * math.sin(a), 4 - 4 * math.cos(a))
                          for a in (i * math.pi / 2 / 16 for i in range(17))] + [(10, 30)]
    v = [(x, y, z) for x in (-40, 40) for y, z in prof]
    k = len(prof)
    f = [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)]
    me = bpy.data.meshes.new("cyclo"); me.from_pydata(v, [], f); me.update()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("cyclo", me); sc.collection.objects.link(o)
    m = bpy.data.materials.new("cyclo"); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 1
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.5
    mr.inputs["From Max"].default_value = 5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*C["fond_bas"], 1); ramp.color_ramp.elements[1].color = (*C["fond_haut"], 1)
    nt.links.new(tc.outputs["Object"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    o.data.materials.append(m)


def scene(sortie, n=72, larg=960, haut=540, samples=16, fixe=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    P = construire()
    animer(P, max(n, fixe))
    cyclorama(sc)
    # fond en dégradé vert -> crème (vu seulement par la caméra)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*C["fond_bas"], 1); ramp.color_ramp.elements[1].color = (*C["fond_haut"], 1)
    ramp.color_ramp.elements[1].position = 0.5
    nt.links.new(tc.outputs["Window"], sep.inputs[0]); nt.links.new(sep.outputs["Y"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.9
    # lumières
    cible = pivot("cible", (0, 0, 1.2))
    for loc, e, taille, coul in (((-2.5, -3.0, 3.5), 900, 3, (1, 0.9, 0.78)),
                                 ((3.0, 2.5, 2.5), 600, 2, (0.85, 0.95, 1)),
                                 ((2.5, -3.0, 1.0), 200, 3, (1, 0.95, 0.9))):
        bpy.ops.object.light_add(type="AREA", location=loc)
        l = bpy.context.object; l.data.energy = e; l.data.size = taille; l.data.color = coul
        l.constraints.new("TRACK_TO").target = cible
    # caméra : léger travelling avant
    bpy.ops.object.camera_add(location=(1.3, -6.3, 1.1))
    cam = bpy.context.object; sc.camera = cam; cam.data.lens = 52
    cam.constraints.new("TRACK_TO").target = cible
    cam.keyframe_insert("location", frame=1)
    cam.location = (0.5, -5.8, 1.2); cam.keyframe_insert("location", frame=max(n, 2))
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4; sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    sc.render.resolution_x, sc.render.resolution_y = larg, haut
    sc.render.fps = FPS
    if n == 0:
        sc.frame_set(fixe); sc.render.filepath = sortie + "/fixe.png"
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = sortie + "/f_"
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sortie = a[0]; n = int(a[1]) if len(a) > 1 else 72
    dims = [int(x) for x in a[2:5]] if len(a) >= 5 else [960, 540, 16]
    fixe = int(a[5]) if len(a) > 5 else 1
    scene(sortie, n, *dims, fixe=fixe)
