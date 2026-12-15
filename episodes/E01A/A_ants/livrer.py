"""Chantier A (E01A) : livre le personnage Ants (4 bras) et le corps nu de base, à l'échelle de l'épisode.

Contrat commun (E01A/CONTRAT_CHANTIERS.md) : 1 H = 1 unité Blender, H = hauteur d'Ants hors coiffe et antennes,
pieds à Z = 0, -Y = avant. Collection racine CHR_<Nom>, armature RIG_<Nom>. Les cibles IK et pôles de coude sont
rattachés à l'armature : déplacer ou mettre à l'échelle RIG_<Nom> emporte tout le personnage.

Usage :
  python livrer.py --sortie /mnt/project-files/E01A/assets/A_ants [--apercu]
Produit : CHR_Ants.blend (costume complet, bâton au dos, pose de repos), CHR_Fourmi_nue.blend (corps nu commun),
et des aperçus PNG basse définition si --apercu.
"""
import bpy, sys, os, math
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
import exploratrice as X


def hauteur_H(rig):
    """H mesurée : sommet du crâne (objet « tete », sans chapeau ni antennes) au-dessus du sol, en unités du modèle."""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    t = bpy.data.objects["tete"].evaluated_get(dg)
    return max((t.matrix_world @ v.co).z for v in t.data.vertices)


def mettre_a_l_echelle(rig, nom):
    """Rattache les contrôleurs au rig, ramène le personnage à H = 1, renomme selon le contrat."""
    H = hauteur_H(rig)
    for o in bpy.data.objects:
        if o.name.startswith(("cible_main", "pole_coude")):
            mw = o.matrix_world.copy(); o.parent = rig; o.matrix_world = mw
    pied = rig.location.z
    rig.scale = (1 / H,) * 3
    rig.location.z = pied / H
    rig.name = "RIG_" + nom
    coll = rig.users_collection[0]; coll.name = "CHR_" + nom
    for o in bpy.data.objects:  # contrôleurs dans la collection du personnage
        if o.name.startswith(("cible_main", "pole_coude")) and coll not in o.users_collection:
            for c in o.users_collection:
                c.objects.unlink(o)
            coll.objects.link(o)
    rig["H_modele"] = H
    rig["contrat"] = "1 H = 1 unité ; paire haute = noms v8, paire basse = suffixe _bas ; bâton : contrainte en_main"
    bpy.context.view_layer.update()
    return H


def construire(nom, costume):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p, rig = X.construire(costume=costume, pose=None)
    X.expression(rig, "sourire")
    H = mettre_a_l_echelle(rig, nom)
    return p, rig, H


def apercu(chemin, vue="trois_quarts", res=(480, 600, 12)):
    """Aperçu basse déf, caméra adaptée à H = 1."""
    sc = bpy.context.scene
    X.studio(sc, "face", res)
    cam = bpy.data.objects["Camera"]; cible = bpy.data.objects["cible_cam"]
    for o in bpy.data.objects:  # studio dimensionné pour H = 2,33 : on le ramène à l'échelle
        if o.name.startswith(("cyclo", "lum_")):
            o.location = o.location / 2.33
            if o.type == "LIGHT":
                o.data.energy /= 2.33 ** 2; o.data.size /= 2.33
    o = bpy.data.objects["cyclo"]; o.scale = (1 / 2.33,) * 3
    vues = {"face": (0, -2.9, 0.55), "trois_quarts": (-1.95, -2.15, 0.6), "dos": (0.65, 2.85, 0.6), "profil": (2.9, -0.1, 0.55)}
    cam.location = vues[vue]; cible.location = (0, 0, 0.58)
    bpy.data.objects["mise_au_point"].location = (0, 0, 0.6)
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)


def principal():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sortie = a[a.index("--sortie") + 1] if "--sortie" in a else "."
    os.makedirs(sortie, exist_ok=True)
    for nom, costume in (("Ants", True), ("Fourmi_nue", False)):
        p, rig, H = construire(nom, costume)
        print(f"{nom} : H modèle = {H:.4f}, échelle = {1 / H:.4f}")
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(sortie, f"CHR_{nom}.blend"), compress=True)
        if "--apercu" in a:
            apercu(os.path.join(sortie, f"CHR_{nom}_apercu.png"))


if __name__ == "__main__":
    principal()
