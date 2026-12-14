"""Compare un rendu à l'image de référence, zone par zone (planche + écarts de couleur moyens).

Usage : python3 comparer.py reference.png rendu.png sortie.png
Les zones sont en fractions de l'image (cadrage « ref » identique des deux côtés).
"""
import sys
from PIL import Image, ImageDraw
import numpy as np

ZONES = {  # x0, y0, x1, y1 (fractions)
    "tete": (0.2, 0.05, 0.75, 0.4), "main_baton": (0.0, 0.2, 0.35, 0.6), "torse_sac": (0.3, 0.35, 0.85, 0.72),
    "bottes": (0.15, 0.75, 0.9, 1.0), "fond_haut": (0.0, 0.0, 0.15, 0.1), "fond_bas": (0.85, 0.9, 1.0, 1.0),
}


def main(ref, rendu, sortie, h=300):
    o = Image.open(rendu).convert("RGB"); r = Image.open(ref).convert("RGB").resize(o.size)
    W, H = o.size; lignes = []
    for nom, (a, b, c, d) in ZONES.items():
        box = (int(a * W), int(b * H), int(c * W), int(d * H))
        cr, co = r.crop(box), o.crop(box)
        dm = np.abs(np.asarray(cr, float).mean((0, 1)) - np.asarray(co, float).mean((0, 1)))
        s = h / cr.size[1]; cr = cr.resize((int(cr.size[0] * s), h)); co = co.resize(cr.size)
        l = Image.new("RGB", (cr.size[0] * 2 + 10, h + 20), (30, 30, 30)); l.paste(cr, (0, 20)); l.paste(co, (cr.size[0] + 10, 20))
        ImageDraw.Draw(l).text((4, 4), f"{nom}  écart couleur RVB {dm.round().astype(int).tolist()}", fill=(255, 255, 255))
        lignes.append(l); print(nom, dm.round(1).tolist())
    Wm = max(l.size[0] for l in lignes); out = Image.new("RGB", (Wm, sum(l.size[1] for l in lignes)), (30, 30, 30))
    y = 0
    for l in lignes:
        out.paste(l, (0, y)); y += l.size[1]
    out.save(sortie)


if __name__ == "__main__":
    main(*sys.argv[1:4])
