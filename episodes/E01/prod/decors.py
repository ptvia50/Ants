"""ANTS – décors, lumières et caméras de l'épisode 1 (tout en code, échelle : la reine ≈ 2,6 unités ≈ 13 mm,
donc 1 unité ≈ 5 mm ; une feuille de manguier adulte ≈ 50 unités)."""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, noise

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
from outils import Noeuds, lier, objet_maillage, materiau


# ---------------------------------------------------------------- utilitaires
def kelvin(K):
    """Couleur (linéaire, approchée) d'un corps noir."""
    t = K / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.1 if t <= 66 else 288.1 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)
    return tuple(max(0, min(1, c / 255.0)) ** 2.2 for c in (r, g, b))


def vide(nom, loc=(0, 0, 0)):
    e = lier(bpy.data.objects.new(nom, None)); e.location = loc
    return e


def camera(nom, lens, loc, cible, fstop=2.0, focus=None):
    cd = bpy.data.cameras.new(nom); cd.lens = lens; cd.sensor_width = 36
    cam = lier(bpy.data.objects.new(nom, cd)); cam.location = loc
    c = vide(nom + "_cible", cible)
    tr = cam.constraints.new("TRACK_TO"); tr.target = c
    cd.dof.use_dof = fstop > 0
    cd.dof.aperture_fstop = max(fstop, 0.05)
    if focus is not None:
        if isinstance(focus, bpy.types.Object):
            cd.dof.focus_object = focus
        else:
            cd.dof.focus_distance = focus
    else:
        cd.dof.focus_object = c
    cd.clip_start = 0.05; cd.clip_end = 5000
    bpy.context.scene.camera = cam
    return cam, c


def lampe(nom, type_, loc, energie, coul=(1, 1, 1), taille=1.0, cible=None, rot=None):
    ld = bpy.data.lights.new(nom, type_); ld.energy = energie; ld.color = coul
    if type_ == "AREA":
        ld.size = taille
    elif type_ == "SUN":
        ld.angle = math.radians(taille)
    else:
        ld.shadow_soft_size = taille
    o = lier(bpy.data.objects.new(nom, ld)); o.location = loc
    if cible is not None:
        tr = o.constraints.new("TRACK_TO"); tr.target = cible if isinstance(cible, bpy.types.Object) else vide(nom + "_c", cible)
    if rot is not None:
        o.rotation_euler = rot
    return o


def direction(azim, elev):
    """Vecteur unitaire : azimut 0 = vers +Y (le fond quand la caméra regarde +Y), 90 = vers +X ; élévation en degrés."""
    a, e = math.radians(azim), math.radians(elev)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def soleil(elev, azim, energie, K, angle=1.5, coul=None):
    """Lumière directionnelle venant de la direction (azim, elev)."""
    o = lampe("soleil", "SUN", tuple(direction(azim, elev) * 100), energie, coul or kelvin(K), angle, cible=(0, 0, 0))
    return o


def monde(nom, haut, bas=None, force=1.0, ciel=None, etoiles=0.0, halo=None):
    """Fond : dégradé vertical (haut, bas) ou ciel physique (ciel=(élévation, azimut)). etoiles > 0 ajoute des étoiles."""
    w = bpy.data.worlds.new(nom); bpy.context.scene.world = w
    nt = w.node_tree; N = Noeuds(nt); bg = nt.nodes["Background"]
    if ciel is not None:
        sk = N.n("ShaderNodeTexSky"); sk.sky_type = "MULTIPLE_SCATTERING"
        sk.sun_elevation = math.radians(ciel[0]); sk.sun_rotation = math.radians(ciel[1])
        sk.sun_disc = False
        if len(ciel) > 2:
            sk.air_density = ciel[2]; sk.aerosol_density = ciel[3] if len(ciel) > 3 else 1.0
        col = sk.outputs[0]
        if bas is not None:  # teinte
            mx = N.n("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1
            N.l(col, mx.inputs[6]); mx.inputs[7].default_value = (*bas, 1); col = mx.outputs[2]
    else:
        tc = N.n("ShaderNodeTexCoord"); sep = N.n("ShaderNodeSeparateXYZ"); N.l(tc.outputs["Generated"], sep.inputs[0])
        mr = N.n("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -0.2; mr.inputs["From Max"].default_value = 0.6
        N.l(sep.outputs[2], mr.inputs["Value"])
        mx = N.n("ShaderNodeMix"); mx.data_type = "RGBA"
        mx.inputs[6].default_value = (*(bas or haut), 1); mx.inputs[7].default_value = (*haut, 1)
        N.l(mr.outputs[0], mx.inputs[0]); col = mx.outputs[2]
    if halo is not None:  # halo du soleil/de la lune : (azimut, élévation, couleur, force, largeur)
        az, el, hc, hf, hl = halo
        tc = N.n("ShaderNodeTexCoord")
        dp = N.n("ShaderNodeVectorMath"); dp.operation = "DOT_PRODUCT"; N.l(tc.outputs["Generated"], dp.inputs[0])
        dp.inputs[1].default_value = tuple(direction(az, el))
        pw = N.n("ShaderNodeMath"); pw.operation = "POWER"; N.l(dp.outputs["Value"], pw.inputs[0]); pw.inputs[1].default_value = hl
        mx = N.n("ShaderNodeMath"); mx.operation = "MAXIMUM"; N.l(dp.outputs["Value"], mx.inputs[0]); mx.inputs[1].default_value = 0
        N.l(mx.outputs[0], pw.inputs[0])
        sc_ = N.n("ShaderNodeVectorMath"); sc_.operation = "SCALE"; sc_.inputs[0].default_value = tuple(c * hf for c in hc)
        N.l(pw.outputs[0], sc_.inputs["Scale"])
        ad = N.n("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs[0].default_value = 1
        N.l(col, ad.inputs[6]); N.l(sc_.outputs[0], ad.inputs[7]); col = ad.outputs[2]
    if etoiles > 0:
        tc = N.n("ShaderNodeTexCoord")
        vo = N.n("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 420; N.l(tc.outputs["Generated"], vo.inputs["Vector"])
        mr = N.n("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 0.06
        mr.inputs["To Min"].default_value = etoiles; mr.inputs["To Max"].default_value = 0.0
        N.l(vo.outputs["Distance"], mr.inputs["Value"])
        ad = N.n("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "ADD"; ad.inputs[0].default_value = 1
        N.l(col, ad.inputs[6]); N.l(mr.outputs[0], ad.inputs[7]); col = ad.outputs[2]
    N.l(col, bg.inputs[0]); bg.inputs[1].default_value = force
    return w


# ---------------------------------------------------------------- matériaux de décor
def mat_feuille_manguier(nom="feuille_manguier", vert=(0.035, 0.11, 0.012), clair=(0.16, 0.26, 0.03),
                         translu=(0.3, 0.45, 0.04), part_translu=0.35, brillance=0.35):
    m = bpy.data.materials.new(nom); nt = m.node_tree; N = Noeuds(nt)
    b = nt.nodes["Principled BSDF"]; out = nt.nodes["Material Output"]
    at = N.n("ShaderNodeAttribute"); at.attribute_name = "nervure"
    tc = N.n("ShaderNodeTexCoord")
    no = N.n("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 0.25; no.inputs["Detail"].default_value = 6
    N.l(tc.outputs["Object"], no.inputs["Vector"])
    base = N.n("ShaderNodeMix"); base.data_type = "RGBA"
    base.inputs[6].default_value = (*vert, 1); base.inputs[7].default_value = (*[c * 1.6 for c in vert], 1)
    N.l(no.outputs["Fac"], base.inputs[0])
    col = N.n("ShaderNodeMix"); col.data_type = "RGBA"; col.inputs[7].default_value = (*clair, 1)
    N.l(base.outputs[2], col.inputs[6]); N.l(at.outputs["Fac"], col.inputs[0])
    N.l(col.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Coat Weight"].default_value = brillance; b.inputs["Coat Roughness"].default_value = 0.2
    # micro-relief (cellules, petites nervures)
    vo = N.n("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 1.4
    N.l(tc.outputs["Object"], vo.inputs["Vector"])
    bp = N.n("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.05
    mr = N.n("ShaderNodeMapRange"); mr.inputs["From Max"].default_value = 0.06
    N.l(vo.outputs["Distance"], mr.inputs["Value"]); N.l(mr.outputs[0], bp.inputs["Height"])
    N.l(bp.outputs[0], b.inputs["Normal"])
    tr = N.n("ShaderNodeBsdfTranslucent"); tr.inputs[0].default_value = (*translu, 1)
    N.l(bp.outputs[0], tr.inputs["Normal"])
    mix = N.n("ShaderNodeMixShader"); mix.inputs[0].default_value = part_translu
    N.l(b.outputs[0], mix.inputs[1]); N.l(tr.outputs[0], mix.inputs[2]); N.l(mix.outputs[0], out.inputs[0])
    return m


def mat_simple(nom, coul, rug=0.5, **k):
    return materiau(nom, coul, rug, **k)


def mat_emission(nom, coul, force):
    m = bpy.data.materials.new(nom); nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*coul, 1)
    b.inputs["Emission Color"].default_value = (*coul, 1); b.inputs["Emission Strength"].default_value = force
    return m


# ---------------------------------------------------------------- feuille de manguier
def feuille_manguier(nom, L=50.0, W=11.0, mat=None, nx=48, ny=150, arche=2.5, tombe=0.22, torsion=0.0,
                     nervure=0.55, graine=1, recourbe=None):
    """Feuille lancéolée le long de +Y (pétiole en y=0, pointe en y=L), face supérieure vers +Z.
    Nervure centrale saillante (« une route »), nervures latérales en relief, bords qui retombent.
    recourbe : None, ou (rayon) pour une clé de forme « berceau » (feuille enroulée autour de l'axe Y)."""
    rnd = random.Random(graine)
    verts, faces, ner = [], [], []
    def pos(t, u, enroule=None):
        hw = 0.5 * W * (math.sin(math.pi * min(1.0, t ** 0.85)) ** 0.85) * (1.0 - 0.15 * t) + 0.02
        x = u * hw
        ax = abs(u)
        z = -tombe * hw * ax ** 2 + nervure * math.exp(-(x / 0.35) ** 2) + arche * math.sin(math.pi * t) - arche * 0.35 * t
        # nervures latérales : arêtes qui partent de la nervure centrale vers l'avant
        esp = 2.3
        ph = (L * t - ax * hw * 0.9) / esp
        r = max(0.0, math.cos(2 * math.pi * ph)) ** 24 * (1 - ax) * 0.12
        z += r + 0.02 * noise.noise(Vector((x * 0.6, t * L * 0.6, graine)))
        nv = min(1.0, math.exp(-(x / 0.3) ** 2) + r * 7)
        y = L * t
        if torsion:
            a = torsion * t; x, z = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
        if enroule:
            R = enroule
            a = x / R
            x, z = R * math.sin(a), z + R * (1 - math.cos(a))
        return (x, y, z), nv
    for i in range(ny + 1):
        t = i / ny
        for j in range(nx + 1):
            u = -1 + 2 * j / nx
            p, nv = pos(t, u)
            verts.append(p); ner.append(nv)
    for i in range(ny):
        for j in range(nx):
            a = i * (nx + 1) + j
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    o = objet_maillage(nom, verts, faces, mat, lisse=True)
    at = o.data.attributes.new("nervure", "FLOAT", "POINT")
    for k, v in enumerate(ner):
        at.data[k].value = v
    s = o.modifiers.new("ep", "SOLIDIFY"); s.thickness = 0.12; s.offset = -1
    if recourbe:
        o.shape_key_add(name="Base")
        sk = o.shape_key_add(name="berceau")
        for i in range(ny + 1):
            t = i / ny
            for j in range(nx + 1):
                u = -1 + 2 * j / nx
                p, _ = pos(t, u, enroule=recourbe * (0.7 + 0.6 * abs(t - 0.5)))
                sk.data[i * (nx + 1) + j].co = p
    return o


def z_feuille(y_local, L=50.0, arche=1.5, nervure=0.55):
    """Hauteur du dessus de la nervure centrale à la distance y_local du pétiole."""
    t = max(0.0, min(1.0, y_local / L))
    return nervure + arche * math.sin(math.pi * t) - arche * 0.35 * t


def petiole(nom, L, mat):
    from outils import tube
    return tube(nom, [(0, -L, -1.5), (0, -L * 0.5, -0.6), (0, 0.5, 0.2)], [0.9, 0.7, 0.45], mat)


# ---------------------------------------------------------------- bosquets de fond (instances de feuilles)
_feuille_fond = {}


def feuille_fond(mat, L=50, W=11):
    cle = (mat.name, L, W)
    if cle not in _feuille_fond:
        o = feuille_manguier("fond_feuille", L, W, mat, nx=10, ny=24, arche=2, nervure=0.4)
        o.modifiers.clear()
        bpy.context.scene.collection.objects.unlink(o)
        _feuille_fond[cle] = o.data
    return _feuille_fond[cle]


def bosquet(nom, centre, rayon, n, mat, graine=0, L=50, W=11, aplati=0.7, coll=None):
    """Nuage de feuilles (une couronne d'arbre, un nid vu de loin). Feuilles orientées vers l'extérieur."""
    rnd = random.Random(graine)
    me = feuille_fond(mat, L, W)
    coll = coll or bpy.context.scene.collection
    obs = []
    for k in range(n):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1) * aplati)).normalized()
        r = rayon * (0.75 + 0.25 * rnd.random())
        o = bpy.data.objects.new(f"{nom}_{k}", me); coll.objects.link(o)
        o.location = Vector(centre) + d * r
        # la feuille pointe vers l'extérieur et vers le bas, face vers l'extérieur
        q = Vector((0, 1, 0)).rotation_difference(d + Vector((0, 0, -0.6)))
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q @ Euler((0, rnd.uniform(-1, 1), 0)).to_quaternion()
        s = rnd.uniform(0.7, 1.15); o.scale = (s, s, s)
        obs.append(o)
    return obs


def branche(nom, pts, rayons, mat):
    from outils import tube
    return tube(nom, pts, rayons, mat, res=10, n_resol=16)


def mat_ecorce_manguier():
    m = bpy.data.materials.new("ecorce_manguier"); nt = m.node_tree; N = Noeuds(nt)
    b = nt.nodes["Principled BSDF"]
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 0.25)
    N.l(tc.outputs["Object"], mp.inputs[0])
    vo = N.n("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 0.35
    N.l(mp.outputs[0], vo.inputs["Vector"])
    no = N.n("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 0.4; no.inputs["Detail"].default_value = 8
    N.l(tc.outputs["Object"], no.inputs["Vector"])
    cr = N.n("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (0.05, 0.035, 0.025, 1); cr.color_ramp.elements[1].color = (0.2, 0.15, 0.1, 1)
    N.l(no.outputs["Fac"], cr.inputs[0]); N.l(cr.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    bp = N.n("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.8; bp.inputs["Distance"].default_value = 0.4
    N.l(vo.outputs["Distance"], bp.inputs["Height"]); N.l(bp.outputs[0], b.inputs["Normal"])
    return m


# ---------------------------------------------------------------- réglages de rendu
def rendu(sc, qualite="apercu", res=(1280, 720)):
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.render.fps = 24
    f = {"apercu": 0.5, "final": 1.0, "test": 0.375}[qualite]
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = int(f * 100)
    sc.cycles.samples = {"apercu": 6, "final": 24, "test": 8}[qualite]
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03 if qualite != "final" else 0.015
    sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 4 if qualite != "final" else 6
    sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 4 if qualite != "final" else 6; sc.cycles.transparent_max_bounces = 8
    sc.cycles.volume_bounces = 0
    sc.cycles.use_light_tree = True
    sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.unit_settings.scale_length = 0.005  # 1 unité = 5 mm : la profondeur de champ devient « macro »
    sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.4
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 92
