"""ANTS E01A, chantier C : construit les personnages secondaires et enregistre un fichier maître par personnage.

Chaque personnage = le corps nu du modèle d'Ants (personnage/exploratrice.py, construire(costume=False) :
4 bras, 3 doigts + pouce, pieds nus) + ses proportions + sa palette + ses accessoires (costumes.py)
+ ses ailes pour les princesses et les garçons.

Livraison (contrat E01A) : collection CHR_<Nom>, armature RIG_<Nom>, 1 H = 1 unité Blender,
pieds à Z = 0, -Y = avant. Ailes : os aile1.L/R (antérieures) et aile2.L/R (postérieures),
au repos ouvertes (+28° / -12° vue de dos), posées repliées dans le fichier (passage du nid).

Usage (bpy 5.x) :
  python secondaires.py --sortie DOSSIER [--noms Zuri Gardienne ...] [--leger]
"""
import bpy, math, os, sys
from mathutils import Vector, Matrix

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.abspath(os.path.join(ICI, "..", "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "personnage"))
sys.path.insert(0, ICI)
import exploratrice as X
from outils import segment, sphere
import costumes as C
from fiches import FICHES, FOND, lin

COUL_ANTS = dict(X.COUL)

# expressions propres aux secondaires (même format que X.EXPRESSIONS)
X.EXPRESSIONS.setdefault("severe", dict(bouche="neutre", paupiere=46, inf=-50, sourcil=(-0.012, -16), regard=(0, 0)))
X.EXPRESSIONS.setdefault("moqueuse", dict(bouche="sourire", paupiere=38, inf=-45, sourcil=(0.006, -8), regard=(0.25, 0.05)))


# ================================================================ corps nu
class CorpsNu(X.Perso):
    """Repli tant que le modèle 4 bras n'offre pas construire(costume=False) : tronc nu, pieds nus."""

    def chapeau(self):
        pass

    def corps(self):
        M = self.M
        self.os_("racine", (0, 0, 0), (0, -0.3, 0))
        self.os_("bassin", (0, 0, 1.0), (0, 0, 1.25), "racine")
        self.os_("colonne", (0, 0, 1.25), (0, 0, 1.62), "bassin", True)
        self.os_("gastre", (0, 0.1, 1.1), (0, 0.6, 0.86), "bassin")
        self.att(sphere("taille", (0, 0.01, 1.25), (0.12, 0.1, 0.09), M["peau"]), "bassin")
        self.att(sphere("hanches", (0, 0.02, 1.12), (0.15, 0.13, 0.12), M["peau"]), "bassin")
        self.att(sphere("petiole", (0, 0.14, 1.1), (0.07, 0.07, 0.08), M["gastre"]), "gastre")
        self.att(sphere("gastre", (0, 0.4, 0.98), (0.3, 0.4, 0.28), M["gastre"], rot=(math.radians(28), 0, 0),
                        deform=lambda n: 1 - 0.06 * (0.5 + 0.5 * math.cos(n.y * math.pi * 3.2)) ** 6), "gastre")
        self.att(sphere("thorax", (0, 0.02, 1.45), (0.165, 0.13, 0.21), M["peau"]), "colonne")

    def jambes(self):
        M = self.M
        for s, cote in ((1, "L"), (-1, "R")):
            h = Vector((0.11 * s, 0.0, 1.08)); g = Vector((0.18 * s, -0.035, 0.62)); ch = Vector((0.22 * s, 0.0, 0.14))
            pi = ch + Vector((0.01 * s, -0.16, -0.09))
            self.os_("cuisse." + cote, h, g, "bassin")
            self.os_("tibia." + cote, g, ch, "cuisse." + cote, True)
            self.os_("pied." + cote, ch, pi, "tibia." + cote, True)
            self.att(segment("cuisse", h, g, 0.085, 0.058, M["membre"], renfle=0.12), "cuisse." + cote)
            self.att(sphere("genou", g, (0.062,) * 3, M["membre"], seg=32, anneaux=16), "cuisse." + cote)
            self.att(segment("tibia", g, ch, 0.058, 0.042, M["membre"], renfle=0.1), "tibia." + cote)
            self.att(sphere("cheville", ch, (0.047,) * 3, M["membre"], seg=32, anneaux=16), "pied." + cote)
            self.att(sphere("pied_nu", ch + Vector((0.005 * s, -0.1, -0.085)), (0.085, 0.15, 0.058), M["membre"],
                            deform=lambda n: 1 + 0.12 * max(0, -n.y) - 0.25 * max(0, -n.z) ** 3), "pied." + cote)


def construire_nu():
    try:
        p, rig = X.construire(costume=False, pose=None)
        return p, rig, "modele4bras"
    except TypeError:
        pass
    p = CorpsNu()
    p.corps(); p.tete(); p.bras(); p.jambes()
    rig = p.squelette()
    for o in list(bpy.data.objects):  # mains nues : pas de gants
        if o.name.startswith(("manchette", "x", "couture_gant")) and o.parent == rig:
            bpy.data.objects.remove(o, do_unlink=True)
    return p, rig, "repli2bras"


# ================================================================ proportions et pose figée
def remettre_pose(rig):
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0); rig.scale = (1, 1, 1)


def figer(rig):
    """Applique la pose courante comme pose de repos sans déplacer les objets attachés."""
    C.maj()
    enfants = [(o, o.matrix_world.copy()) for o in bpy.data.objects if o.parent == rig]
    muets = []
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if not c.mute:
                c.mute = True; muets.append(c)
    C.maj()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    C.maj()
    for o, mw in enfants:
        o.matrix_world = mw
    for c in muets:
        c.mute = False
    controles_au_repos(rig)


def controles_au_repos(rig):
    """Cibles IK des mains sur la main au repos ; cibles et pôles enfants du rig (ils suivent l'échelle)."""
    C.maj()
    for o in bpy.data.objects:
        if o.type != "EMPTY":
            continue
        if o.name.startswith("cible_main"):
            b = rig.data.bones.get(o.name.replace("cible_", "", 1))
            if b:
                o.matrix_world = rig.matrix_world @ Matrix.Translation(b.head_local) @ b.matrix_local.to_3x3().to_4x4()
        if o.name.startswith(("cible_main", "pole_coude")) and o.parent != rig:
            mw = o.matrix_world.copy(); o.parent = rig; C.maj(); o.matrix_world = mw


def proportions(rig, f):
    """Largeur du tronc, taille de la tête, gros yeux : posés puis figés dans la pose de repos."""
    w = f["largeur"]
    for nom in ("colonne", "bassin"):
        rig.pose.bones[nom].scale = (w, 1.0, w)
    for b in rig.data.bones:  # bras, jambes, cou, gastre : gardent leur épaisseur, seule leur attache s'écarte
        if b.parent and b.parent.name in ("colonne", "bassin"):
            b.inherit_scale = "NONE"
    k = 1.12 * f["tete"]
    rig.pose.bones["tete"].scale = (k, k, k)
    for cote in ("L", "R"):
        for nom in ("oeil.", "paupiere.", "paupiere_inf."):
            pb = rig.pose.bones.get(nom + cote)
            if pb:
                pb.scale = (f["yeux"],) * 3
    if f["largeur"] > 1.05:  # personnage costaud : membres un peu plus épais
        e = 1 + (f["largeur"] - 1) * 0.8
        for pb in rig.pose.bones:
            if pb.name.split(".")[0] in ("bras", "avantbras", "bras_bas", "avantbras_bas", "cuisse", "tibia"):
                pb.scale = (e, 1.0, e)
    figer(rig)
    for b in rig.data.bones:
        b.inherit_scale = "FULL"


def bras_au_repos(rig):
    """Pose de repos lisible (comme les planches) : bras hauts ouverts, bras bas le long du corps."""
    for cote, s in (("L", 1), ("R", -1)):
        if "bras_bas." + cote in rig.pose.bones:
            X.rot_monde(rig, "bras_bas." + cote, X.E(0, -6 * s, 0))


# ================================================================ assemblage
def mesurer(rig):
    """Hauteur hors antennes (sommet de la tête - plante des pieds), à l'échelle courante."""
    C.maj()
    dg = bpy.context.evaluated_depsgraph_get()
    tete = C.obj_os(rig, "tete", ["tete"])
    zt = max((tete.matrix_world @ v.co).z for v in tete.evaluated_get(dg).data.vertices)
    zp = min((o.matrix_world @ v.co).z for o in rig.children if o.type == "MESH" and o.parent_bone.startswith("pied")
             for v in o.evaluated_get(dg).data.vertices)
    return zt - zp, zp


def construire(nom, leger=False, pose_ailes="repliees"):
    f = FICHES[nom]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    X.COUL.clear(); X.COUL.update(COUL_ANTS)
    C.palette(f)
    p, rig, source = construire_nu()
    remettre_pose(rig)
    controles_au_repos(rig)
    C.retoucher_matieres(f)
    proportions(rig, f)
    if not f.get("cils", True):  # longs cils réservés aux personnages féminins de la planche
        for o in list(rig.children):
            if o.name.startswith("cil") and not o.name.startswith(("cils.", "cils_inf.")):
                bpy.data.objects.remove(o, do_unlink=True)
    for acc in f["costume"]:
        C.COSTUMES[acc](rig, f)
    h_int, zp = mesurer(rig)
    if f.get("ailes"):
        k = h_int / f["hauteur"]  # unités internes par H
        th = C.obj_os(rig, "colonne", ["thorax"]); c, r = C.boite(th)
        C.ailes(rig, f, 1.10 * k, c.z + r.z * 0.28, c.z - r.z * 0.12, 0.055 * k, f["ailes"])
        C.poser_ailes(rig, pose_ailes)
    X.expression(rig, f["expression"])
    bras_au_repos(rig)
    # échelle de livraison : 1 H = 1 unité, pieds au sol
    k = f["hauteur"] / h_int
    rig.scale = (k, k, k); rig.location = (0, 0, -zp * k)
    C.maj()
    # noms du contrat
    rig.name = "RIG_" + nom; rig.data.name = "RIG_" + nom
    coll = bpy.data.collections.new("CHR_" + nom)
    bpy.context.scene.collection.children.link(coll)
    for o in list(bpy.data.objects):
        if o.type == "CAMERA" or o.type == "LIGHT":
            continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    for c in list(bpy.data.collections):
        if c is not coll and not c.objects and not c.children:
            bpy.data.collections.remove(c)
    if leger:
        alleger(coll)
    rig["personnage"] = nom; rig["hauteur_H"] = f["hauteur"]; rig["corps"] = source
    return rig, coll, source


def alleger(coll):
    """Version de foule : subdivisions et résolutions réduites, micro-détails coupés."""
    for o in coll.objects:
        for m in o.modifiers:
            if m.type == "SUBSURF":
                m.levels = m.render_levels = 0
        if o.type == "CURVE":
            o.data.resolution_u = 3; o.data.bevel_resolution = 2


def principal():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sortie = a[a.index("--sortie") + 1] if "--sortie" in a else os.path.join(ICI, "sortie")
    noms = []
    if "--noms" in a:
        i = a.index("--noms") + 1
        while i < len(a) and not a[i].startswith("--"):
            noms.append(a[i]); i += 1
    noms = noms or list(FICHES) + list(FOND)
    for nom in noms:
        base = FOND.get(nom, nom)
        rig, coll, source = construire(base, leger=nom in FOND or "--leger" in a)
        if nom in FOND:
            rig.name = "RIG_" + nom; coll.name = "CHR_" + nom
        dossier = os.path.join(sortie, "CHR_" + nom); os.makedirs(dossier, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(dossier, "CHR_%s.blend" % nom), compress=True)
        print("OK", nom, source, round(rig.scale.x, 4))


if __name__ == "__main__":
    principal()
