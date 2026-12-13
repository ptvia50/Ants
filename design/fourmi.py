"""Personnage fourmi paramétrable (Blender 5.3, rendu Cycles CPU).

Usage : python fourmi.py <variante> <sortie.png> [largeur hauteur samples]
Les variantes sont dans VARIANTES ; chaque clé surcharge BASE.
"""
import bpy, math, sys, mathutils
from mathutils import Vector

BASE = dict(
    couleur=(0.45, 0.14, 0.05), rugosite=0.35, vernis=0.3, sss=0.0,
    tete=1.0, gastre=1.0, thorax=1.0, finesse_pattes=1.0, longueur_pattes=1.0,
    yeux="cartoon", taille_yeux=1.0, regard=(1.0, -0.6, 0.15),
    antennes=1.0, mandibules=1.0, contour=0.0,
    sol=(0.62, 0.45, 0.28), fond=(0.85, 0.80, 0.70), fond_force=0.8,
)

VARIANTES = {
    # A : cartoon rond, grosse tête, grands yeux, fourmi rousse
    "A_cartoon": dict(couleur=(0.36, 0.07, 0.025), tete=1.35, gastre=0.95, taille_yeux=1.25,
                      finesse_pattes=1.3, longueur_pattes=0.9, sss=0.15, mandibules=0.6,
                      fond=(0.80, 0.86, 0.95)),
    # B : naturaliste, noire brillante, yeux composés, proportions réelles
    "B_naturaliste": dict(couleur=(0.025, 0.02, 0.018), rugosite=0.25, vernis=0.8, tete=0.95,
                          yeux="compose", taille_yeux=0.7, finesse_pattes=0.75,
                          longueur_pattes=1.15, mandibules=1.2, antennes=1.1,
                          sol=(0.55, 0.42, 0.30), fond=(0.90, 0.88, 0.82)),
    # C : graphique BD, ambre vif, contour noir, formes simplifiées
    "C_graphique": dict(couleur=(0.95, 0.55, 0.08), rugosite=0.7, vernis=0.0, tete=1.25,
                        taille_yeux=1.15, finesse_pattes=1.15, contour=0.012, mandibules=0.7,
                        sol=(0.80, 0.68, 0.42), fond=(0.70, 0.85, 0.95), fond_force=1.0),
}


def materiau(nom, couleur, rug=0.4, vernis=0.0, sss=0.0, emission=0.0):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*couleur, 1)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Coat Weight"].default_value = vernis
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.3, 0.1, 0.05)
        b.inputs["Subsurface Scale"].default_value = 0.05
    if emission:
        b.inputs["Emission Color"].default_value = (*couleur, 1)
        b.inputs["Emission Strength"].default_value = emission
    return m


def mat_contour():
    m = bpy.data.materials.new("contour"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (0.01, 0.005, 0.0, 1)
    nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def sphere(nom, loc, echelle, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=loc, rotation=rot)
    o = bpy.context.object; o.name = nom; o.scale = echelle
    o.data.materials.append(m); bpy.ops.object.shade_smooth()
    return o


def tube(nom, points, rayons, m):
    """Tube lisse (courbe de Bézier) passant par des points, rayon variable."""
    cu = bpy.data.curves.new(nom, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = 1.0; cu.bevel_resolution = 6; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(points) - 1)
    for bp, p, r in zip(sp.bezier_points, points, rayons):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = r
    o = bpy.data.objects.new(nom, cu); bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(m)
    for p, r in ((points[0], rayons[0]), (points[-1], rayons[-1])):
        sphere(nom + "_bout", p, (r, r, r), m)
    return o


def sur_ellipsoide(c, e, lacet, tangage, enfonce=0.0):
    lr, tr = math.radians(lacet), math.radians(tangage)
    n = Vector((math.cos(tr) * math.cos(lr), math.cos(tr) * math.sin(lr), math.sin(tr)))
    p = Vector((c[0] + e[0] * n.x, c[1] + e[1] * n.y, c[2] + e[2] * n.z))
    normale = Vector((n.x / e[0], n.y / e[1], n.z / e[2])).normalized()
    return p - normale * enfonce, normale


def construire(P):
    corps = materiau("corps", P["couleur"], P["rugosite"], P["vernis"], P["sss"])
    noir = materiau("noir", (0.005, 0.005, 0.006), 0.15, 0.5)
    blanc = materiau("blanc", (0.95, 0.95, 0.93), 0.3)
    reflet = materiau("reflet", (1, 1, 1), 0.5, emission=6)

    # --- corps : gastre, pétiole, thorax (mésosome), tête
    g = P["gastre"]; t = P["thorax"]; h = P["tete"]
    sphere("gastre", (-0.62, 0, 0.50), (0.40 * g, 0.31 * g, 0.30 * g), corps, (0, math.radians(-12), 0))
    sphere("petiole", (-0.20, 0, 0.44), (0.075, 0.06, 0.09), corps)
    sphere("thorax", (0.05, 0, 0.46), (0.24 * t, 0.12 * t, 0.12 * t), corps, (0, math.radians(15), 0))
    sphere("cou", (0.27, 0, 0.53), (0.07, 0.06, 0.06), corps)
    tc = (0.45 + 0.12 * (h - 1), 0, 0.66 + 0.10 * (h - 1))
    te = (0.21 * h, 0.20 * h, 0.19 * h)
    sphere("tete", tc, te, corps)

    # --- yeux
    for s in (1, -1):
        r = 0.075 * P["taille_yeux"] * h
        if P["yeux"] == "cartoon":
            p, n = sur_ellipsoide(tc, te, 42 * s, 18, r * 0.45)
            sphere("oeil", p, (r, r, r * 1.1), blanc)
            d = (n + Vector(P["regard"]) * 1.2).normalized()
            d.y = d.y if s < 0 else -d.y * 0.2 + 0.05  # les deux yeux regardent vers la caméra
            d.normalize()
            rp = r * 0.55
            sphere("pupille", p + d * (r - rp * 0.55), (rp, rp, rp), noir)
            sphere("reflet", p + d * r * 0.95 + Vector((0, 0, r * 0.35)), (r * 0.15,) * 3, reflet)
        else:  # yeux composés : demi-ellipsoïde sombre et brillant
            p, n = sur_ellipsoide(tc, te, 60 * s, 12, r * 0.4)
            sphere("oeil", p, (r * 0.8, r * 0.6, r), noir,
                   (0, 0, math.atan2(n.y, n.x)))
            sphere("reflet", p + n * r * 0.55 + Vector((0, 0, r * 0.45)), (r * 0.12,) * 3, reflet)

    # --- mandibules
    m = P["mandibules"]
    for s in (1, -1):
        base, _ = sur_ellipsoide(tc, te, 22 * s, -35, 0.02)
        tube("mandibule", [base, base + Vector((0.10 * m, 0.02 * s, -0.03)),
                           base + Vector((0.15 * m, -0.04 * s * m, -0.04))],
             [0.028, 0.022, 0.006], corps)

    # --- antennes coudées : scape vers le haut, funicule vers l'avant, massue au bout
    a = P["antennes"]
    for s in (1, -1):
        base, _ = sur_ellipsoide(tc, te, 25 * s, 40, 0.01)
        coude = base + Vector((0.05, 0.12 * s, 0.25)) * a
        mil = coude + Vector((0.20, 0.10 * s, 0.05)) * a
        bout = coude + Vector((0.38, 0.17 * s, -0.05)) * a
        tube("antenne", [base, coude, mil, bout], [0.018, 0.013, 0.012, 0.022], corps)

    # --- 6 pattes depuis le thorax : hanche, genou haut, pied au sol
    f = 0.022 * P["finesse_pattes"]; L = P["longueur_pattes"]
    for i, (x, avance) in enumerate(((0.18, 0.30), (0.05, 0.0), (-0.08, -0.35))):
        for s in (1, -1):
            hanche = Vector((x, 0.07 * s, 0.40))
            genou = hanche + Vector((avance * 0.45, 0.34 * s, 0.13)) * L
            pied = Vector((hanche.x + avance * L, (0.07 + 0.52 * L) * s, 0.0))
            cheville = pied + Vector((-avance * 0.15, -0.06 * s, 0.10))
            tube("patte", [hanche, genou, cheville, pied], [f * 1.1, f * 0.9, f * 0.7, f * 0.75], corps)
            sphere("genou", genou, (f * 1.05,) * 3, corps)

    objets = [o for o in bpy.context.scene.objects]
    racine = bpy.data.objects.new("Fourmi", None); bpy.context.scene.collection.objects.link(racine)
    for o in objets:
        o.parent = racine

    # convertit les courbes en maillage (pour les contours)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objets:
        if o.type == "CURVE":
            o.select_set(True); bpy.context.view_layer.objects.active = o
    if bpy.context.selected_objects:
        bpy.ops.object.convert(target="MESH")

    if P["contour"] > 0:
        mc = mat_contour()
        for o in list(racine.children):
            if o.type != "MESH" or o.name.startswith("reflet"):
                continue
            c = o.copy(); c.data = o.data.copy(); c.data.materials.clear(); c.data.materials.append(mc)
            bpy.context.scene.collection.objects.link(c)
            # le contour n'est vu que par la caméra (pas d'ombre ni de reflet)
            c.visible_diffuse = c.visible_glossy = c.visible_shadow = False
            c.visible_transmission = c.visible_volume_scatter = False
            mod = c.modifiers.new("gonfle", "DISPLACE"); mod.mid_level = 0
            mod.strength = P["contour"] / max(min(o.scale), 0.05) if o.data.name.startswith("Sphere") else P["contour"]
    return racine


def scene(P, sortie, larg=1280, haut=720, samples=64):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    construire(P)
    # sol + fond
    bpy.ops.mesh.primitive_plane_add(size=400)
    bpy.context.object.data.materials.append(materiau("sol", P["sol"], 0.9))
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True  # noqa
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*P["fond"], 1)  # couleur du ciel / lointain; bg.inputs[1].default_value = P["fond_force"]
    # lumières : clé chaude, contre-jour froid
    bpy.ops.object.light_add(type="AREA", location=(2.0, -2.5, 3.0))
    cle = bpy.context.object; cle.data.energy = 220; cle.data.size = 2.5; cle.data.color = (1, 0.93, 0.82)
    cle.constraints.new("TRACK_TO").target = sc.objects["Fourmi"]
    bpy.ops.object.light_add(type="AREA", location=(-2.5, 2.0, 2.0))
    contre = bpy.context.object; contre.data.energy = 180; contre.data.size = 1.5; contre.data.color = (0.8, 0.9, 1)
    contre.constraints.new("TRACK_TO").target = sc.objects["Fourmi"]
    # caméra 3/4 avant, légèrement en contre-plongée douce
    cible = bpy.data.objects.new("cible", None); cible.location = (0.05, 0, 0.45)
    sc.collection.objects.link(cible)
    bpy.ops.object.camera_add(location=(2.6, -3.1, 1.35))
    cam = bpy.context.object; sc.camera = cam; cam.data.lens = 50
    cam.data.dof.use_dof = True; cam.data.dof.focus_object = cible; cam.data.dof.aperture_fstop = 2.8
    cam.constraints.new("TRACK_TO").target = cible
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 16
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    sc.render.resolution_x, sc.render.resolution_y = larg, haut
    sc.render.filepath = sortie
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    P = dict(BASE); P.update(VARIANTES[args[0]])
    dims = [int(x) for x in args[2:5]] if len(args) >= 5 else []
    scene(P, args[1], *dims)
