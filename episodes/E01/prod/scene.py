"""ANTS – chargement des personnages dans un plan et outils d'animation (rejouables, en français)."""
import bpy, math, os, sys, wave, random
import numpy as np
from mathutils import Vector, Euler, Quaternion, Matrix

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI); sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "personnage"))
import exploratrice as X
import cast

CHR = os.environ.get("ANTS_CHR", "/home/user/work/E01/chr")


class Acteur:
    """Un personnage chargé dans la scène : rig + objets, avec des raccourcis d'animation."""

    def __init__(self, nom, alias=None, loc=(0, 0, 0), rot_z=0.0, echelle=1.0):
        chemin = os.path.join(CHR, f"CHR_{nom}.blend")
        avant = set(bpy.data.objects)
        with bpy.data.libraries.load(chemin, link=False) as (src, dst):
            dst.collections = [c for c in src.collections if c.startswith("CHR_")]
        coll = dst.collections[0]
        coll.name = "ACT_" + (alias or nom)
        bpy.context.scene.collection.children.link(coll)
        self.objets = [o for o in bpy.data.objects if o not in avant]
        self.rig = [o for o in self.objets if o.type == "ARMATURE"][0]
        self.rig.name = "RIG_" + (alias or nom)
        self.nom = alias or nom
        self.bouche = next((o for o in self.objets if o.name.startswith("bouche_coupe")), None)
        self.coll = coll
        self.rig.location = loc
        self.rig.rotation_euler = (0, 0, math.radians(rot_z))
        self.rig.scale = tuple(s * echelle for s in self.rig.scale)
        self.ailes = "aile1.L" in self.rig.pose.bones
        for pb in self.rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self.rnd = random.Random(hash(self.nom) % 1000)

    # ------------------------------------------------ poses de base
    def os_(self, nom):
        return self.rig.pose.bones[nom]

    def rot(self, os_nom, x=0, y=0, z=0, f=None):
        """Rotation locale de l'os (degrés, XYZ), clé à l'image f si donnée."""
        pb = self.os_(os_nom)
        pb.rotation_quaternion = Euler((math.radians(x), math.radians(y), math.radians(z))).to_quaternion()
        if f is not None:
            pb.keyframe_insert("rotation_quaternion", frame=f)

    def cle_pos(self, f, loc=None, rot_z=None):
        if loc is not None:
            self.rig.location = loc
            self.rig.keyframe_insert("location", frame=f)
        if rot_z is not None:
            self.rig.rotation_euler = (0, 0, math.radians(rot_z))
            self.rig.keyframe_insert("rotation_euler", frame=f)

    def expression(self, nom, f=None):
        ex = X.EXPRESSIONS[nom]
        if self.bouche is not None:
            for kb in self.bouche.data.shape_keys.key_blocks[1:]:
                kb.value = 1.0 if kb.name == ex["bouche"] else 0.0
                if f is not None:
                    kb.keyframe_insert("value", frame=f)
        for cote, s in (("L", 1), ("R", -1)):
            self.rot("paupiere." + cote, 0, ex["paupiere"], 0, f)
            self.rot("paupiere_inf." + cote, 0, ex.get("inf", -55), 0, f)
            pb = self.os_("sourcil." + cote)
            pb.location = (0, ex["sourcil"][0], 0)
            pb.rotation_quaternion = Euler((0, 0, math.radians(ex["sourcil"][1] * s))).to_quaternion()
            if f is not None:
                pb.keyframe_insert("location", frame=f); pb.keyframe_insert("rotation_quaternion", frame=f)

    def ailes_pose(self, f, ouverture, battement=0.0):
        if not self.ailes:
            return
        cast.ailes_pose(self.rig, ouverture=ouverture, battement=battement)
        for k in (1, 2):
            for c in "LR":
                self.os_(f"aile{k}.{c}").keyframe_insert("rotation_quaternion", frame=f)

    def battre(self, f0, f1, freq=6.0, amp=38.0, ouverture=1.0):
        """Battement d'ailes : une clé toutes les 2 images (vol)."""
        for f in range(f0, f1 + 1, 2):
            self.ailes_pose(f, ouverture, amp * math.sin(2 * math.pi * freq * (f - f0) / 24.0))

    # ------------------------------------------------ vie : antennes, respiration, clignements
    def vivre(self, f0, f1, agitation=1.0, antennes=(10, 0), tete=(0, 0, 0), regard=None):
        """Mouvements permanents et discrets : antennes qui ondulent, respiration, clignements, petits mouvements de tête."""
        r = self.rnd
        a0, a1 = antennes
        for f in range(f0, f1 + 1, 6):
            t = (f - f0) / 24.0
            for cote, s in (("L", 1), ("R", -1)):
                w = 1.3 + 0.4 * s
                self.rot("antenne1." + cote, a0 + 6 * agitation * math.sin(w * t + s), 4 * agitation * math.sin(0.7 * t + s), 0, f)
                self.rot("antenne2." + cote, a1 + 9 * agitation * math.sin(1.7 * w * t + 2 * s), 0, 5 * agitation * math.sin(t), f)
            self.rot("colonne", 1.2 * math.sin(2 * math.pi * t / 3.2), 0, 0, f)
            self.rot("tete", tete[0] + 2 * math.sin(0.6 * t), tete[1] + 2.5 * math.sin(0.43 * t + 1), tete[2], f)
        # clignements (toutes les 2 à 5 s)
        f = f0 + r.randint(10, 50)
        while f < f1 - 6:
            self.cligner(f)
            f += r.randint(48, 120)

    def cligner(self, f):
        for cote in "LR":
            pb = self.os_("paupiere." + cote)
            q0 = pb.rotation_quaternion.copy()
            for df, ang in ((0, None), (2, -60), (4, None)):
                if ang is None:
                    pb.rotation_quaternion = q0
                else:
                    pb.rotation_quaternion = Euler((0, math.radians(ang), 0)).to_quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=f + df)

    def parler(self, f0, wav, gain=1.0):
        """Ouvre la bouche (clé de forme « parle » / « o ») selon l'enveloppe de la voix, image par image."""
        if self.bouche is None:
            return
        kb = self.bouche.data.shape_keys.key_blocks
        with wave.open(wav) as w:
            sr = w.getframerate(); n = w.getnframes()
            x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768.0
        hop = sr // 24
        env = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2) + 1e-9) for i in range(0, len(x), hop)])
        env = np.clip(env / (env.max() + 1e-6) * 1.4 * gain, 0, 1)
        ouv0 = kb["parle"].value
        for k, v in enumerate(env):
            kb["parle"].value = float(0.25 + 0.75 * v) if v > 0.08 else 0.15
            kb["parle"].keyframe_insert("value", frame=f0 + k)
            kb["o"].value = float(max(0, v - 0.6) * 1.2)
            kb["o"].keyframe_insert("value", frame=f0 + k)
        for kn in ("parle", "o"):
            kb[kn].value = 0.0
            kb[kn].keyframe_insert("value", frame=f0 - 1)
            kb[kn].keyframe_insert("value", frame=f0 + len(env) + 1)


def lisser_cles():
    """Interpolations douces pour toutes les clés (Bézier auto)."""
    for a in bpy.data.actions:
        for fc in getattr(a, "fcurves", []):
            for k in fc.keyframe_points:
                k.interpolation = "BEZIER"; k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
