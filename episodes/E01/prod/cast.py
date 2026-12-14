"""ANTS E01 – construit les personnages de l'épisode à partir du modèle de l'exploratrice
(personnage/exploratrice.py) et les enregistre en fichiers maîtres CHR_<nom>.blend.

Version PROVISOIRE en attendant les fiches de conception : chaque personnage est une variante
de l'exploratrice (couleurs de chitine, proportions, accessoires retirés, ailes ajoutées).

Usage : python cast.py DOSSIER_SORTIE [nom ...]
"""
import bpy, math, os, sys, random
from mathutils import Vector, Matrix, Euler

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
import exploratrice as X
from outils import materiau, lier, objet_maillage, Noeuds

BASE = {k: v for k, v in X.COUL.items()}


def teinte(peau, f_membre=0.7, f_gastre=0.56):
    """Couleurs de chitine dérivées d'une couleur de peau (valeurs linéaires)."""
    return dict(peau=peau, membre=tuple(c * f_membre for c in peau), gastre=tuple(c * f_gastre for c in peau),
                peau_fonce=tuple(c * 0.3 for c in peau), joue=tuple(min(1, c * 1.35) for c in peau),
                rousseur=tuple(c * 0.45 for c in peau))


# nom : couleurs, échelle (x, y, z), groupes retirés (par os ou par nom), ailes
CAST = {
    "Ants": dict(coul=teinte((0.36, 0.1, 0.036)), ech=(1, 1, 1), sans=["baton", "cape"], ailes=True),
    "Zuri": dict(coul=teinte((0.55, 0.13, 0.03)), ech=(1.1, 1.08, 0.94), sans=["baton", "cape", "sacoche", "sangle"], ailes=True),
    "Mika": dict(coul=teinte((0.13, 0.055, 0.03)), ech=(0.92, 0.92, 1.0), sans=["baton", "cape", "sacoche", "sangle", "chapeau"], ailes=True),
    "Gardienne": dict(coul=teinte((0.22, 0.12, 0.075)), ech=(1.25, 1.2, 1.12), sans=["baton", "cape", "sacoche", "sangle", "chapeau"], ailes=False),
    "Balafre": dict(coul=teinte((0.19, 0.06, 0.022)), ech=(1.25, 1.2, 1.12), sans=["baton", "cape", "sacoche", "sangle", "chapeau"], ailes=False),
    "male": dict(coul=teinte((0.03, 0.024, 0.02)), ech=(0.8, 0.8, 0.85), sans=["baton", "cape", "sacoche", "sangle", "chapeau"], ailes=True),
    "male_ailleurs": dict(coul=teinte((0.1, 0.065, 0.04)), ech=(0.8, 0.8, 0.85), sans=["baton", "cape", "sacoche", "sangle", "chapeau"], ailes=True),
}
GROUPES = {  # groupe -> (os porteurs, préfixes de noms)
    "baton": (["main.R"], ["baton", "cosse", "f_baton", "liane", "graine", "trou", "f_liane"]),
    "cape": (["cape"], []),
    "sacoche": (["sacoche"], ["cordon", "cupule", "gland"]),
    "sangle": ([], ["bandouliere", "couture_sangle", "broche"]),
    "chapeau": (["chapeau"], []),
}


def retirer(groupes):
    for g in groupes:
        os_, pref = GROUPES[g]
        for o in list(bpy.data.objects):
            nom_os = o.parent_bone if o.parent_type == "BONE" else ""
            if (nom_os in os_ and not (g == "baton" and o.name.startswith(("paume", "phal", "pouce", "art_", "articulation", "jointure", "pouce")))
                    and not (g == "baton" and nom_os != "main.R")) or (pref and o.name.startswith(tuple(pref))):
                if g == "baton" and not o.name.startswith(tuple(pref)):
                    continue
                if g == "sacoche" and nom_os == "bassin" and o.name.startswith(("ceinture", "jupe", "taille", "hanches")):
                    continue
                bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- ailes
def mat_aile():
    m = bpy.data.materials.new("aile"); m.use_nodes = True; nt = m.node_tree; N = Noeuds(nt)
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.75, 0.72, 0.62, 1)
    b.inputs["Roughness"].default_value = 0.08
    b.inputs["Transmission Weight"].default_value = 0.75
    b.inputs["IOR"].default_value = 1.2
    if "Thin Film Thickness" in b.inputs:
        b.inputs["Thin Film Thickness"].default_value = 420.0
    # nervures : bords de Voronoï étirés + lignes le long de l'aile, plus sombres et opaques
    tc = N.n("ShaderNodeTexCoord")
    mp = N.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 7.0, 1)
    N.l(tc.outputs["UV"], mp.inputs[0])
    vo = N.n("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 1.6
    N.l(mp.outputs[0], vo.inputs["Vector"])
    nerv = N.n("ShaderNodeMapRange"); nerv.inputs["From Min"].default_value = 0.0; nerv.inputs["From Max"].default_value = 0.04
    nerv.inputs["To Min"].default_value = 1.0; nerv.inputs["To Max"].default_value = 0.0
    N.l(vo.outputs["Distance"], nerv.inputs["Value"])
    mix = N.n("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.85, 0.8, 0.66, 1); mix.inputs[7].default_value = (0.12, 0.07, 0.035, 1)
    N.l(nerv.outputs[0], mix.inputs[0]); N.l(mix.outputs[2], b.inputs["Base Color"])
    tr = N.n("ShaderNodeMapRange"); tr.inputs["To Min"].default_value = 0.75; tr.inputs["To Max"].default_value = 0.2
    N.l(nerv.outputs[0], tr.inputs["Value"]); N.l(tr.outputs[0], b.inputs["Transmission Weight"])
    m["aile"] = 1
    return m


def maillage_aile(nom, longueur, largeur, mat):
    """Aile plate en ellipse asymétrique (racine en 0, pointe vers +Y local), avec UV."""
    n, m = 28, 6
    verts, faces, uvs = [], [], []
    for i in range(n + 1):
        t = i / n
        w = largeur * (math.sin(math.pi * min(1, t * 1.08)) ** 0.7) * (0.35 + 0.65 * t ** 0.5)
        for j in range(m + 1):
            s = j / m - 0.35
            verts.append((s * w, t * longueur, 0.004 * math.sin(math.pi * t)))
    for i in range(n):
        for j in range(m):
            a = i * (m + 1) + j
            faces.append((a, a + 1, a + m + 2, a + m + 1))
    o = objet_maillage(nom, verts, faces, mat, lisse=True)
    uv = o.data.uv_layers.new(name="UVMap")
    for poly in o.data.polygons:
        for li in poly.loop_indices:
            v = o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv = (v.x / largeur + 0.5, v.y / longueur)
    sol = o.modifiers.new("ep", "SOLIDIFY"); sol.thickness = 0.006
    return o


def ajouter_ailes(rig, taille=1.0):
    """4 ailes (2 avant, 2 arrière) avec un os chacune, parentés à la colonne. Repos : repliées sur le dos."""
    mat = mat_aile()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for cote, s in (("L", 1), ("R", -1)):
        for k, (z, L) in enumerate(((1.54, 1.45), (1.47, 1.15))):
            b = eb.new(f"aile{k + 1}.{cote}")
            b.head = (0.07 * s, 0.2, z); b.tail = (0.07 * s, 0.5, z)
            b.parent = eb["colonne"]
    bpy.ops.object.mode_set(mode="OBJECT")
    for cote, s in (("L", 1), ("R", -1)):
        for k, (L, W) in enumerate(((1.45, 0.42), (1.15, 0.32))):
            nom = f"aile{k + 1}.{cote}"
            o = maillage_aile(nom, L * taille, W * taille, mat)
            b = rig.data.bones[nom]
            o.parent = rig; o.parent_type = "BONE"; o.parent_bone = nom
            # le maillage est construit dans l'espace de l'os : racine à la tête de l'os (parent bone = queue)
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.location = (0, -b.length, 0)
            if s < 0:
                o.scale.x = -1
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    ailes_pose(rig, "repos")


def _rot(d, n):
    """Rotation qui envoie l'axe Y de l'os sur d et son axe Z sur n (repère du corps au repos)."""
    from mathutils import Vector, Matrix
    d = Vector(d).normalized(); n = Vector(n); n = (n - d * n.dot(d)).normalized()
    x = d.cross(n)
    return Matrix((x, d, n)).transposed().to_quaternion()


def ailes_pose(rig, nom=None, ouverture=None, battement=0.0):
    """ouverture 0 = repliées sur le dos ; 1 = déployées en V. battement en degrés (+ = haut)."""
    if nom is not None:
        ouverture = 0.0 if nom == "repos" else 1.0
        battement = {"haut": 40, "bas": -35}.get(nom, 0.0)
    b = math.radians(battement)
    for cote, s in (("L", 1), ("R", -1)):
        for k in (1, 2):
            pb = rig.pose.bones[f"aile{k}.{cote}"]
            ar = 0.15 if k == 1 else 0.35
            plie = _rot((s * (0.10 + 0.06 * k), 1, -0.42 - 0.08 * k), (-s * 0.05, 0.4, 1))
            # déployée : vers le côté, un peu en arrière, relevée en V ; le battement tourne autour de l'axe du corps
            e = math.radians(22) + b
            d = (s * math.cos(e), ar, math.sin(e)); n = (-s * math.sin(e) * 0.9, 0.75, math.cos(e))
            ouv = _rot(d, n)
            pb.rotation_quaternion = plie.slerp(ouv, ouverture)


def construire(nom, sortie):
    spec = CAST[nom]
    X.COUL.clear(); X.COUL.update(BASE); X.COUL.update(spec["coul"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = X.Perso()
    p.corps(); p.tete(); p.bras(); p.jambes()
    rig = p.squelette()
    retirer(spec["sans"])
    rig.name = "CHR_" + nom
    if spec["ailes"]:
        ajouter_ailes(rig)
    X.expression(rig, "neutre")
    X.poser_au_sol(rig)
    rig.scale = spec["ech"]
    coll = bpy.data.collections.get("Exploratrice"); coll.name = "CHR_" + nom
    for o in bpy.context.scene.collection.objects:
        if o.name not in coll.objects:
            coll.objects.link(o)
    for o in list(bpy.context.scene.collection.objects):
        bpy.context.scene.collection.objects.unlink(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(sortie, f"CHR_{nom}.blend"), compress=True)
    print("OK", nom, len(coll.objects), "objets")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for nom in (a[1:] or CAST):
        construire(nom, a[0])
