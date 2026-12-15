"""ANTS E01A, chantier C : fiches des personnages secondaires (source : planches DA du Drive,
05_DIRECTION_ARTISTIQUE_CHATGPT/01_personnages, E01A_08_14, E01A_15_16, E01A_01_08, BLD-21, et liaison V3).

Règles communes (décisions reno / liaison V3, 15/12) :
  - debout, habillés, 4 bras (paire basse à 80 %), 2 jambes, 3 doigts + pouce sur chaque main ;
  - pieds nus pour tous (seule Ants porte des bottines) ; aucune matière métallique ni « cuir » ;
  - 1 H = hauteur d'Ants hors coiffe et antennes = 1 unité Blender dans les fichiers livrés.

Couleurs : hexadécimal sRGB des planches, converties en linéaire par lin().
"""


def lin(hexa):
    """'#D98A2B' -> (r, g, b) linéaires."""
    h = hexa.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


AILES = {  # BLD-01/08 : membrane / nervures
    "zuri": ("#D8CFA8", "#59432F"),
    "soeurs": ("#E6D8B6", "#805734"),
    "garcons": ("#CFC6A8", "#3A2A1E"),
    "ailleurs": ("#D3D6CF", "#3F3428"),
}

# hauteur : en H ; largeur : facteur sur la largeur du tronc et des épaules (Zuri : 1,30 / 1,35)
# tete : facteur d'échelle de la tête ; yeux : facteur sur les globes (garçons : gros yeux)
# expression : expression de repos (personnage.EXPRESSIONS) ; costume : liste d'accessoires
FICHES = {
    "Zuri": dict(
        hauteur=1.35, largeur=0.96, tete=1.0, yeux=1.0,
        chitine="#D98A2B", membre="#B86F24", iris="#8C9A3C",
        ailes="zuri", costume=["jupe", "fleur", "collier", "echarpe", "bracelets"],
        jupe=("#D63B26", "#B02A1C"), fleur=("#E8452C", "#F4D35E"), echarpe="#DCC28E",
        expression="sourire",
        note="Future reine. Fleur de flamboyant à GAUCHE (côté +X du perso). Pas de bottines (décision reno 15/12).",
    ),
    "Moqueuse": dict(
        hauteur=1.35, largeur=0.96, tete=1.0, yeux=1.0,
        chitine="#CA7737", membre="#A85A2A", iris="#6E5A22",
        ailes="soeurs", costume=["jupe", "echarpe"],
        jupe=("#DA8540", "#B5652A"), echarpe="#D9BF8C",
        expression="moqueuse",
        note="Sœur princesse A : cuivre, sans fleur ni rouge.",
    ),
    "Douce": dict(
        hauteur=1.35, largeur=0.96, tete=1.0, yeux=1.0,
        chitine="#E6A958", membre="#C9843A", iris="#7A5A22",
        ailes="soeurs", costume=["jupe", "echarpe"],
        jupe=("#DA8540", "#B5652A"), echarpe="#D9BF8C",
        expression="sourire",
        note="Sœur princesse B : miel, sans fleur ni rouge. Sert aussi de base aux princesses de fond.",
    ),
    "Gardienne": dict(
        hauteur=1.25, largeur=1.14, tete=1.05, yeux=0.95,
        chitine="#8B5A3C", membre="#6E4430", iris="#7A5228",
        cils=False, ailes=None, costume=["plastron", "brassards", "cape_seche", "mandibules"],
        ecorce="#6E5A44", lien="#C9A96A", cape="#9A7A45",
        expression="severe",
        note="Ni cheveux ni métal. Mandibule gauche (côté +X) ébréchée avec éclat clair.",
    ),
    "GarconA": dict(
        hauteur=1.12, largeur=0.9, tete=1.08, yeux=1.25,
        chitine="#2A2220", membre="#2E2422", iris="#4A3020",
        cils=False, ailes="garcons", costume=["pagne"], pagne="#5E7A2A",
        expression="neutre",
        note="Mâle du nid, presque noir, gros yeux, mince. Ailes repliées dans le nid.",
    ),
    "GarconB": dict(
        hauteur=1.12, largeur=1.12, tete=1.1, yeux=1.25,
        chitine="#2A2220", membre="#2E2422", iris="#4A3020",
        cils=False, ailes="garcons", costume=["pagne"], pagne="#5E7A2A",
        expression="sourire",
        note="Mâle du nid, plus large que A.",
    ),
    "Ouvriere": dict(
        hauteur=1.0, largeur=1.0, tete=1.0, yeux=1.0,
        chitine="#904F2E", membre="#603321", iris="#A46129",
        cils=False, ailes=None, costume=["pagne"], pagne="#5E7A2A",
        variantes={"A": "#A25935", "B": "#904F2E", "C": "#804526", "D": "#6E3B1F"},
        expression="neutre",
        note="BLD-21, ouvrière générique (pas en E01A). Seule la chitine change entre A et D.",
    ),
}

# princesses de fond (P005-P006, jusqu'à 24) : instances allégées des sœurs, variantes A/B
FOND = {"PrincesseA": "Moqueuse", "PrincesseB": "Douce"}
