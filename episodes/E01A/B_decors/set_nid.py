"""SET_Nid + SET_Loge + SET_Sortie – E01A P003 à P006 : le grand nid de tisserandes, la loge des princesses
(en coupe), la sortie et la piste d'envol, au crépuscule juste après la pluie (gouttes fixes).

Repère (JSON DA BLD-13 V3) : origine = centre de la loge ; X vers la sortie ; Z haut ; la caméra de coupe
regarde vers +Y. Enveloppe 40 × 25 × 15 H centrée en X = −16 : le nid va de X = −36 à X = +4.
12 feuilles repliées (2 rangées de 6), cousues de soie ivoire. Loge 5 × 3 H (X × Z), sol à Z = −1,5.
Sortie Ø 1,6 H centrée en (4, 0, 0). Piste ≈ 10 H depuis la sortie (BLD-17).
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler, noise
from commun import (COTES, hexa, collection, ranger, vide, camera, lampe, soleil, monde_degrade, mat_mangue,
                    mat_ecorce, mat_soie, mat_eau, mat_coupe, feuille_mangue, petiole, branche, bouquet,
                    poser_gouttes, objet_maillage, _catmull)

C13 = COTES["BLD13"]; C17 = COTES["BLD17"]
CX = C13["shell_center"][0]
A, B, CZ = (d / 2 for d in C13["shell_XYZ"])       # 20 ; 12,5 ; 7,5
LX, LZ = (d / 2 for d in C13["chamber_XZ"])        # 2,5 ; 1,5
LY = 1.6                                           # demi-profondeur de la loge (choix BLD : 3,2 H)
RS = C13["opening_diameter"] / 2                   # 0,8
SORTIE = Vector(C13["exit"])                       # (4, 0, 0)
COUPE_Y = -LY                                      # plan de coupe (vue P003-P004)

# piste (branche porteuse du nid qui ressort sous la sortie) : dessus de branche à Z = −0,8 en X = 4,3
PISTE = [(-46.0, -2.5, -6.4), (-30.0, -0.6, -4.1), (-12.0, 0.0, -3.25), (0.0, 0.0, -2.75), (4.3, 0.0, -1.5),
         (9.0, 0.7, -1.2), (14.3, 1.6, -0.95)]
R_PISTE = [1.45, 1.25, 1.0, 0.85, 0.7, 0.6, 0.5]
POINTS_PISTE = [(6.5, 0.35, -0.75), (10.0, 0.9, -0.62), (13.6, 1.5, -0.45)]  # dessus de branche (gabarits)


def ellipsoide(X, th, gonfle=0.0):
    """Point de l'enveloppe (X absolu, angle th autour de l'axe X ; th = 0 vers +Y, 90° vers +Z) et sa normale."""
    xn = max(-1.0, min(1.0, (X - CX) / A))
    k = math.sqrt(max(0.0, 1 - xn * xn))
    p = Vector((X, B * k * math.cos(th), CZ * k * math.sin(th)))
    n = Vector(((X - CX) / A ** 2, p.y / B ** 2, p.z / CZ ** 2)).normalized()
    return p + n * gonfle, n


def construire(sc):
    racine = collection("SET_Nid_E01A")
    c_nid = collection("SET_Nid", racine)
    c_loge = collection("SET_Loge", racine)
    c_coupe = collection("SET_Nid_coupe", racine)
    c_sortie = collection("SET_Sortie", racine)
    c_gouttes = collection("SET_Gouttes", c_sortie)
    c_fond = collection("SET_Nid_fond", racine)
    c_rep = collection("SET_Nid_reperes", racine)
    c_lum = collection("SET_Nid_lumieres", racine)
    c_cam = collection("SET_Nid_cameras", racine)
    rnd = random.Random(13)

    m_f = mat_mangue("nid_feuille", vert=(0.05, 0.12, 0.022), clair=(0.13, 0.24, 0.04), paires=22, mouille=0.45)
    m_fd = mat_mangue("nid_feuille_envers", envers=True, paires=22, translu=0.55)
    m_fi = mat_mangue("loge_feuille", vert=(0.05, 0.12, 0.02), clair=(0.14, 0.24, 0.04), paires=20, translu=0.5,
                      envers=True)
    m_e = mat_ecorce("piste_ecorce", mouille=0.35, fissures=0.3)
    m_soie = mat_soie("soie_ivoire", coul=hexa("#BDB39C"))
    m_soie_in = mat_soie("soie_loge", coul=hexa("#8F8A72"))
    b = m_soie_in.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*hexa("#5E8A6A"), 1); b.inputs["Emission Strength"].default_value = 0.08
    m_eau = mat_eau()
    m_coupe = mat_coupe()
    m_fond = mat_mangue("nid_fond", vert=hexa("#174844"), clair=hexa("#1E5A50"), paires=16, mouille=0.6)

    # ------------------------------------------------------------ enveloppe : soie dessous + 12 feuilles
    def sous_couche(nom, coupe):
        nx, nt = 90, 72
        verts, faces, keep = [], [], []
        for i in range(nx + 1):
            X = CX - A + 2 * A * (i / nx) ** 1.0
            X = min(X, SORTIE.x - 1.0)  # le bout est fermé par le col de sortie
            for j in range(nt):
                th = 2 * math.pi * j / nt
                p, n = ellipsoide(X, th, -0.12 + 0.05 * noise.noise(Vector((X * 0.2, th * 3, 1))))
                ok = True
                if coupe and p.y < COUPE_Y + 0.02:
                    p.y = COUPE_Y + 0.02; ok = False
                verts.append(tuple(p)); keep.append(ok)
        for i in range(nx):
            for j in range(nt):
                a, c = i * nt + j, i * nt + (j + 1) % nt
                q = (a, c, c + nt, a + nt)
                if any(keep[k] for k in q):
                    faces.append(q)
        o = objet_maillage(nom, verts, faces, m_soie)
        so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.08; so.offset = -1
        return o

    def col_sortie(nom, coupe):
        """Entonnoir de soie : de l'anneau de l'enveloppe (X = 3) au bord de la sortie (cercle Ø 1,6 en X = 4)."""
        n, m = 14, 64
        verts, faces, keep = [], [], []
        X0 = SORTIE.x - 1.0
        for i in range(n + 1):
            t = i / n
            for j in range(m):
                th = 2 * math.pi * j / m
                p0, _ = ellipsoide(X0, th, -0.12)
                p1 = Vector((SORTIE.x, RS * math.cos(th), RS * math.sin(th)))
                tt = t ** 0.8
                p = p0.lerp(p1, tt)
                p.x = X0 + (SORTIE.x - X0) * math.sin(t * math.pi / 2) + 0.15 * math.sin(t * math.pi)
                ok = True
                if coupe and p.y < COUPE_Y + 0.02:
                    p.y = COUPE_Y + 0.02; ok = False
                verts.append(tuple(p)); keep.append(ok)
        # lèvre : bourrelet de soie qui rentre dans le tunnel
        for i in range(1, 5):
            for j in range(m):
                th = 2 * math.pi * j / m
                a = i / 4 * math.pi
                r = RS + 0.12 * math.sin(a)
                verts.append((SORTIE.x + 0.12 * (1 - math.cos(a)) * 0.5 - 0.12 * i / 4, r * math.cos(th),
                              r * math.sin(th)))
                ok = True
                if coupe and verts[-1][1] < COUPE_Y + 0.02:
                    verts[-1] = (verts[-1][0], COUPE_Y + 0.02, verts[-1][2]); ok = False
                keep.append(ok)
        rows = n + 1 + 4
        for i in range(rows - 1):
            for j in range(m):
                a, c = i * m + j, i * m + (j + 1) % m
                q = (a, c, c + m, a + m)
                if any(keep[k] for k in q):
                    faces.append(q)
        o = objet_maillage(nom, verts, faces, m_soie)
        so = o.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.1; so.offset = -1
        return o

    def feuilles_nid(prefixe, coupe):
        obs, bords = [], []
        span = math.radians(205)
        for r_, th_c in enumerate((math.radians(90), math.radians(270))):
            for i in range(6):
                Xc = CX - A + 4.5 + i * 6.3 + rnd.uniform(-1.0, 1.0)   # de −31,5 à +0
                Wl = 15.0 * rnd.uniform(0.85, 1.1) * (0.8 if i == 5 else 1.0)
                couche = 0.05 + 0.16 * ((i + r_) % 2) + 0.04 * r_ + rnd.uniform(0, 0.08)
                tc = th_c + rnd.uniform(-0.3, 0.3)
                tors = rnd.uniform(-0.25, 0.25)

                def deform(p, s, v, Xc=Xc, tc=tc, couche=couche, tors=tors):
                    th = tc + (s - 0.5) * span
                    X = Xc - p.x + tors * (s - 0.5) * 10
                    q, n = ellipsoide(X, th, couche + p.z)
                    return q

                garder = None

                L_ = span * 0.5 * (B + CZ)
                f = feuille_mangue(f"{prefixe}_{r_}{i}", L_ * rnd.uniform(0.85, 1.0), Wl, m_f, deform=deform,
                                   garder=garder, plancher=(COUPE_Y + 0.02) if coupe else None, ns=90, nv=20, bombe=0.03, tombe=0.12, relief=0.06, ep=0.07,
                                   graine=200 + 10 * r_ + i, mat_dessous=m_fd, onde=0.45)
                obs.append(f)
                bords.append((Xc, Wl, tc, couche, r_, i))
        return obs, bords

    def coutures(nom, bords, coupe, mat):
        """Points de soie (fils ivoire) en travers des recouvrements entre feuilles voisines (même rangée)
        et le long de la jonction entre les deux rangées."""
        bm = bmesh.new()

        def fil(a, b, r=0.022):
            d = (b - a); L = d.length
            if L < 1e-4:
                return
            t = d.normalized(); u = t.orthogonal().normalized(); w = t.cross(u)
            ring = []
            for e in (a, b):
                ring.append([bm.verts.new(e + (u * math.cos(k * math.pi / 2) + w * math.sin(k * math.pi / 2)) * r)
                             for k in range(4)])
            for k in range(4):
                bm.faces.new((ring[0][k], ring[0][(k + 1) % 4], ring[1][(k + 1) % 4], ring[1][k]))

        rr = random.Random(77)
        par_rangee = {}
        for (Xc, Wl, tc, couche, r_, i) in bords:
            par_rangee.setdefault(r_, []).append((Xc, Wl, tc, couche))
        for r_, L in par_rangee.items():
            L.sort()
            for (X1, W1, t1, c1), (X2, W2, t2, c2) in zip(L, L[1:]):
                Xb = (X1 + W1 * 0.42 + X2 - W2 * 0.42) / 2
                th0 = (t1 + t2) / 2 - math.radians(95); th1 = (t1 + t2) / 2 + math.radians(95)
                n = 70
                for k in range(n):
                    th = th0 + (th1 - th0) * (k + rr.random() * 0.5) / n
                    for _ in range(2):
                        dx = rr.uniform(0.7, 1.3)
                        dth = rr.uniform(-0.02, 0.02)
                        pa, _ = ellipsoide(Xb - dx, th, max(c1, c2) + 0.13)
                        pb, _ = ellipsoide(Xb + dx, th + dth, max(c1, c2) + 0.13)
                        if coupe and (pa.y < COUPE_Y or pb.y < COUPE_Y):
                            continue
                        fil(pa, pb)
        # jonction entre rangées (th = 0 et 180°)
        for th_j in (0.0, math.pi):
            X = CX - A + 2.5
            while X < SORTIE.x - 1.2:
                for _ in range(2):
                    d = rr.uniform(0.08, 0.16)
                    pa, _ = ellipsoide(X, th_j - d, 0.32)
                    pb, _ = ellipsoide(X + rr.uniform(-0.3, 0.3), th_j + d, 0.32)
                    if not (coupe and (pa.y < COUPE_Y or pb.y < COUPE_Y)):
                        fil(pa, pb)
                X += rr.uniform(0.3, 0.55)
        me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(nom, me); me.materials.append(mat)
        return o

    # extérieur complet (P005, P006, plans larges)
    so = sous_couche("NID_SOIE", False); ranger(so, c_nid)
    ranger(col_sortie("NID_COL_SORTIE", False), c_nid)
    feuilles, bords = feuilles_nid("NID_FEUILLE", False)
    for f in feuilles:
        ranger(f, c_nid)
    c_out = coutures("NID_COUTURES", bords, False, m_soie); c_nid.objects.link(c_out)
    # version coupée (P003, P004) : mêmes graines, donc mêmes feuilles, taillées au plan Y = −1,6
    rnd.seed(13)
    so_c = sous_couche("COUPE_SOIE", True); ranger(so_c, c_coupe)
    cs = col_sortie("COUPE_COL_SORTIE", True); cs.data.materials[0] = m_soie_in; ranger(cs, c_coupe)
    feuilles_c, _ = feuilles_nid("COUPE_FEUILLE", True)
    for f in feuilles_c:
        ranger(f, c_coupe)
    c_cc = coutures("COUPE_COUTURES", bords, True, m_soie); c_coupe.objects.link(c_cc)

    # ------------------------------------------------------------ face de coupe (tranche du nid en Y = −1,6)
    k2 = 1 - (COUPE_Y / B) ** 2
    ax, az = A * math.sqrt(k2) + 0.1, CZ * math.sqrt(k2) + 0.1
    # contour unique : ellipse de la tranche avec une encoche (couloir de sortie + loge) ouverte à droite
    t1 = math.asin(RS / az)
    poly = []
    n = 200
    for k in range(n + 1):
        t = t1 + (2 * math.pi - 2 * t1) * k / n
        poly.append((CX + ax * math.cos(t), az * math.sin(t)))
    x0, x1, z0, z1, r = -LX - 0.15, LX + 0.15, -LZ - 0.12, LZ + 0.15, 0.55
    poly.append((x1, -RS))

    def arc(cx, cz, a0, a1, m=8):
        return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / m)),
                 cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / m))) for i in range(m + 1)]
    poly += arc(x1 - r, z0 + r, 0, -90)       # coin bas droit
    poly += arc(x0 + r, z0 + r, 270, 180)     # coin bas gauche
    poly += arc(x0 + r, z1 - r, 180, 90)      # coin haut gauche
    poly += arc(x1 - r, z1 - r, 90, 0)        # coin haut droit
    poly.append((x1, RS))
    bm = bmesh.new()
    vs = [bm.verts.new((x, COUPE_Y, z)) for (x, z) in poly]
    es = [bm.edges.new((vs[k], vs[(k + 1) % len(vs)])) for k in range(len(vs))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=es, normal=Vector((0, -1, 0)))

    def dedans(x, z):
        c = False
        for k in range(len(poly)):
            (xa, za), (xb, zb) = poly[k], poly[(k + 1) % len(poly)]
            if (za > z) != (zb > z) and x < (xb - xa) * (z - za) / (zb - za + 1e-12) + xa:
                c = not c
        return c
    morts = [f for f in bm.faces if not dedans(f.calc_center_median().x, f.calc_center_median().z)]
    bmesh.ops.delete(bm, geom=morts, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    me = bpy.data.meshes.new("COUPE_TRANCHE"); bm.to_mesh(me); bm.free()
    tr = bpy.data.objects.new("COUPE_TRANCHE", me); me.materials.append(m_coupe); c_coupe.objects.link(tr)
    s_ = tr.modifiers.new("ep", "SOLIDIFY"); s_.thickness = 0.12; s_.offset = 1

    # ------------------------------------------------------------ la loge (intérieur)
    def boite_soie(nom, x0, x1, y0, y1, z0, z1, mat, n=28, ouvre_devant=True):
        """Boîte arrondie vue de l'intérieur (normales vers le dedans), sans la face avant (côté caméra),
        percée du couloir de sortie à droite."""
        bmx = bmesh.new()
        bmesh.ops.create_cube(bmx, size=2.0)
        bmesh.ops.subdivide_edges(bmx, edges=bmx.edges[:], cuts=n, use_grid_fill=True)
        cx_, cy_, cz_ = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        hx, hy, hz = (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2
        for v in bmx.verts:
            q = v.co.copy()
            # superellipsoïde : coins très arrondis
            s = (abs(q.x) ** 4 + abs(q.y) ** 4 + abs(q.z) ** 4) ** (1 / 4)
            q /= s
            bos = 1 + 0.07 * noise.noise(q * 1.6)
            v.co = Vector((cx_ + q.x * hx * bos, cy_ + q.y * hy * bos, cz_ + q.z * hz * bos))
        morts = []
        for f in bmx.faces:
            c = f.calc_center_median()
            if ouvre_devant and c.y < y0 + 0.25 * hy:
                morts.append(f)
            elif c.x > x1 - 0.5 and math.hypot(c.y, c.z) < RS * 1.05:
                morts.append(f)
        bmesh.ops.delete(bmx, geom=morts, context="FACES")
        bmesh.ops.recalc_face_normals(bmx, faces=bmx.faces)
        for f in bmx.faces:
            f.normal_flip()
        me_ = bpy.data.meshes.new(nom); bmx.to_mesh(me_); bmx.free()
        for p in me_.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(nom, me_); me_.materials.append(mat)
        return o

    boite = boite_soie("LOGE_SOIE", -LX - 0.7, LX + 0.3, COUPE_Y - 0.6, LY + 0.5, -LZ - 0.55, LZ + 0.75, m_soie_in)
    c_loge.objects.link(boite)
    so = boite.modifiers.new("ep", "SOLIDIFY"); so.thickness = 0.06; so.offset = 1

    # sol : une feuille presque plate (dessus de la feuille à Z = −1,5 sous les pieds des princesses)
    sol = feuille_mangue("LOGE_SOL", 9.0, 5.6, m_fi, ns=80, nv=24, bombe=-0.012, tombe=-0.25, relief=0.03,
                         ep=0.07, graine=301, onde=0.05, plancher=COUPE_Y + 0.02,
                         deform=lambda p, s, v: (p.y - 4.5, -p.x + 0.1, p.z - LZ + 0.067 - 0.03
                                                 + 0.2 * max(0.0, -p.x + 0.1 - 1.0) ** 2))
    ranger(sol, c_loge)
    # fond : deux feuilles qui se recouvrent, cousues (face envers vers la loge, lumière qui traverse)
    for k, (zc, larg, tilt) in enumerate(((0.75, 2.6, 0.04), (-0.65, 2.4, -0.05))):
        def dfond(p, s, v, zc=zc, tilt=tilt):
            x = p.y - 4.6
            return (x, LY + 0.05 - 0.10 * p.z - 0.06 * k - 0.18 * max(0.0, abs(x) - 1.8) ** 2, zc + p.x + tilt * x)
        fo = feuille_mangue(f"LOGE_FOND_{k}", 9.2, larg * 2, m_fi, ns=80, nv=20, bombe=0.04, tombe=0.1, relief=0.03,
                            ep=0.06, graine=310 + k, deform=dfond, onde=0.04)
        ranger(fo, c_loge)
    # plafond : feuille en voûte vue par-dessous
    pla = feuille_mangue("LOGE_PLAFOND", 9.4, 5.4, m_fi, ns=80, nv=22, bombe=0.05, tombe=0.1, relief=0.03, ep=0.06,
                         graine=320, plancher=COUPE_Y + 0.02,
                         deform=lambda p, s, v: (p.y - 4.7, p.x + 0.05, LZ + 0.05 + 0.4 * (1 - (p.x / 2.7) ** 2)
                                                 - p.z * 0.5))
    ranger(pla, c_loge)
    # fils de soie sur les jonctions de la loge (fond/plafond/sol)
    bmf = bmesh.new()
    rr = random.Random(9)

    def fil(a, b, r=0.018):
        d = b - a; t = d.normalized(); u = t.orthogonal().normalized(); w = t.cross(u)
        ring = [[bmf.verts.new(e + (u * math.cos(k * math.pi / 2) + w * math.sin(k * math.pi / 2)) * r)
                 for k in range(4)] for e in (a, b)]
        for k in range(4):
            bmf.faces.new((ring[0][k], ring[0][(k + 1) % 4], ring[1][(k + 1) % 4], ring[1][k]))
    x = -LX - 0.1
    while x < LX + 0.1:
        z = 0.08 + 0.045 * x
        a_ = Vector((x, LY - 0.12, z - rr.uniform(0.07, 0.13)))
        b_ = Vector((x + rr.uniform(-0.05, 0.05), LY - 0.14, z + rr.uniform(0.07, 0.13)))
        fil(a_, b_, 0.012)
        x += rr.uniform(0.07, 0.13)
    me = bpy.data.meshes.new("LOGE_COUTURES"); bmf.to_mesh(me); bmf.free()
    o = bpy.data.objects.new("LOGE_COUTURES", me); me.materials.append(m_soie); c_loge.objects.link(o)

    # couloir de sortie (de la loge à la sortie) : gouttière ouverte côté caméra jusqu'au plan de coupe
    bmc = bmesh.new()
    prof = []
    for k in range(25):
        a = math.radians(-90 + 180 * k / 24)
        prof.append((RS * math.sin(a) * 1.0, RS * math.cos(a)))  # (z, y) : demi-cercle côté +Y
    prof = [(RS, COUPE_Y)] + [(z, y) for (z, y) in [(RS * math.cos(math.radians(a)), RS * math.sin(math.radians(a)))
                                                     for a in range(90, -91, -10)]][::-1] + [(-RS, COUPE_Y)]
    prof = [(-RS, COUPE_Y)] + [(RS * math.sin(math.radians(a)), RS * math.cos(math.radians(a))) for a in range(-90, 91, 10)] + [(RS, COUPE_Y)]
    rangs = []
    nx_ = 14
    for i in range(nx_ + 1):
        X = LX + 0.0 + (SORTIE.x - LX + 0.1) * i / nx_
        rangs.append([bmc.verts.new((X, y + 0.03 * noise.noise(Vector((X, y, z))), z)) for (z, y) in prof])
    for i in range(nx_):
        for k in range(len(prof) - 1):
            bmc.faces.new((rangs[i][k], rangs[i][k + 1], rangs[i + 1][k + 1], rangs[i + 1][k]))
    me = bpy.data.meshes.new("COUPE_COULOIR"); bmc.to_mesh(me); bmc.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("COUPE_COULOIR", me); me.materials.append(m_soie_in); c_coupe.objects.link(o)
    o.modifiers.new("ep", "SOLIDIFY").thickness = 0.05
    # couloir fermé (vue extérieure)
    o2 = branche("NID_COULOIR", [(LX - 0.1, 0, 0), (SORTIE.x - 0.5, 0, 0), (SORTIE.x + 0.05, 0, 0)], [RS + 0.04] * 3,
                 m_soie_in, n=4, seg=24, bosses=0.03, bout_rond=False)[0]
    o2.data.flip_normals() if hasattr(o2.data, "flip_normals") else None
    ranger(o2, c_nid)

    for k, (zc, ang) in enumerate(((0.4, 8), (-0.7, -6))):
        def dgauche(p, s, v, zc=zc, ang=ang):
            y = p.y - 2.0
            return (-LX - 0.05 + 0.15 * max(0.0, y - 0.8) ** 2 - 0.05 * p.z,
                    y, zc + p.x + math.radians(ang) * y)
        fg = feuille_mangue(f"LOGE_GAUCHE_{k}", 4.4, 2.6, m_fi, ns=40, nv=14, bombe=0.04, tombe=0.1, ep=0.05,
                            graine=340 + k, deform=dgauche, plancher=COUPE_Y + 0.02)
        ranger(fg, c_loge)
    # mur droit : deux feuilles au-dessus et au-dessous du couloir, et un bourrelet de soie autour de l'entrée
    for k, zc in enumerate((RS + 0.42, -RS - 0.38)):
        def ddroit(p, s, v, zc=zc):
            y = p.y - 2.0
            return (LX + 0.08 - 0.15 * max(0.0, -y - 0.8) ** 2 + 0.05 * p.z, -y, zc + p.x)
        fd = feuille_mangue(f"LOGE_DROITE_{k}", 4.4, 1.25, m_fi, ns=40, nv=12, bombe=0.04, tombe=0.1, ep=0.05,
                            graine=350 + k, deform=ddroit, plancher=COUPE_Y + 0.02)
        ranger(fd, c_loge)
    bmb = bmesh.new()
    bmesh.ops.create_circle(bmb, cap_ends=False, segments=48, radius=RS + 0.06)
    me_b = bpy.data.meshes.new("LOGE_BOURRELET_C"); bmb.to_mesh(me_b); bmb.free()
    cu = bpy.data.curves.new("LOGE_BOURRELET", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.13
    cu.bevel_resolution = 4
    sp = cu.splines.new("POLY"); sp.points.add(47); sp.use_cyclic_u = True
    for k, pt in enumerate(sp.points):
        a = 2 * math.pi * k / 48
        r = RS + 0.08 + 0.03 * noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, 0.5)))
        pt.co = (LX + 0.12, r * math.cos(a), r * math.sin(a), 1)
    bour = bpy.data.objects.new("LOGE_BOURRELET", cu); cu.materials.append(mat_soie("soie_bourrelet", coul=hexa("#76705A"))); c_loge.objects.link(bour)
    # rabat : petite feuille souple à l'entrée du couloir (le garçon s'y cogne en P004) ; pivot = charnière haute
    piv = vide("RABAT_PIVOT", (LX + 0.25, 0.0, RS - 0.02), c_loge)
    rab = feuille_mangue("LOGE_RABAT", 1.7, 1.25, m_fi, ns=30, nv=10, bombe=0.06, tombe=0.2, ep=0.03, graine=330,
                         deform=lambda p, s, v: (0.04 * p.z, p.x, -p.y))
    ranger(rab, c_loge); rab.parent = piv; rab.rotation_euler = (0, math.radians(8), 0)

    # ------------------------------------------------------------ branches : porteuse du nid + piste + fourches
    for o in branche("PISTE_BRANCHE", PISTE, R_PISTE, m_e, seg=28):
        ranger(o, c_sortie)
    axe = _catmull(PISTE, 16)
    fourches = [((-6.0, 0.4, -3.0), [(-2.0, 6.0, -2.0), (3.0, 12.0, 0.5), (6.0, 17.0, 2.5)], [0.55, 0.42, 0.3, 0.22]),
                ((1.5, -0.4, -2.6), [(5.0, -5.0, -3.4), (9.0, -10.0, -4.2), (11.5, -14.0, -5.5)], [0.5, 0.38, 0.28, 0.2])]
    bouts = []
    for k, (dep, pts, rr_) in enumerate(fourches):
        for o in branche(f"FOURCHE_{k}", [dep] + pts, rr_, m_e, seg=18):
            ranger(o, c_sortie)
        bouts.append((Vector(pts[-1]), Vector(pts[-1]) - Vector(pts[-2])))
    feuilles_ext = []
    specs = [(Vector(PISTE[-1]) + Vector((0.3, 0.1, 0.0)), (-20, 0, -78), 22, 8.0),     # feuille du bout de piste
             (Vector((9.5, 0.95, -0.7)), (25, 0, -20), 26, 9.0),
             (Vector((7.0, 0.2, -1.4)), (-35, 0, -150), 24, 8.5),
             (bouts[0][0], (15, 0, 10), 30, 11.0), (bouts[0][0], (-10, 0, -40), 28, 10.0),
             (bouts[1][0], (-25, 0, -160), 30, 11.0), (bouts[1][0], (5, 0, -120), 26, 9.5)]
    for k, (pied, rot, L_, W_) in enumerate(specs):
        d = Euler(tuple(math.radians(a) for a in rot)).to_matrix() @ Vector((0, 1, 0))
        bout = pied + d * 2.2
        for o in petiole(f"PISTE_PETIOLE_{k}", pied, bout, 0.2, 0.13, m_e, coude=0.1):
            ranger(o, c_sortie)
        f = feuille_mangue(f"PISTE_FEUILLE_{k}", L_, W_, m_f, ns=90, nv=20, bombe=0.06, tombe=0.15, ep=0.06,
                           graine=400 + k, mat_dessous=m_fd, onde=0.2)
        f.rotation_euler = tuple(math.radians(a) for a in rot); f.location = bout
        ranger(f, c_sortie); feuilles_ext.append(f)
    from outils import sphere
    bud = sphere("PISTE_BOURGEON", Vector(PISTE[-1]) + Vector((0.55, 0.06, 0.05)), (0.5, 0.32, 0.3), m_e)
    ranger(bud, c_sortie)
    vide("BORD_SAUT", (PISTE[-1][0] + 0.2, PISTE[-1][1], PISTE[-1][2] + R_PISTE[-1]), c_rep)
    vide("SORTIE_CENTRE", tuple(SORTIE), c_rep)
    for k, (x, z) in enumerate(C13["princess_feet_XZ"]):
        vide(f"LOGE_PIEDS_{'AZB'[k]}", (x, 0.0, z), c_rep)
    chem = C13["male_path_XZ"] + [[4.5, -0.02]]
    for k, (x, z) in enumerate(chem):
        vide(f"CHEMIN_GARCON_{k}", (x, 0.0, z), c_rep)

    # ------------------------------------------------------------ gouttes fixes (fin de pluie)
    bpy.context.view_layer.update()
    zone_nid = lambda p: p.x > -14 or abs(p.y) > 6
    poser_gouttes("GOUTTE_PISTE", feuilles_ext, 260, m_eau, c_gouttes, diam=tuple(C17["droplet_diameter_H"]),
                  graine=17)
    c_gn = collection("SET_Nid_gouttes", c_nid)  # cachées avec l'extérieur en vue de coupe
    poser_gouttes("GOUTTE_NID", feuilles, 320, m_eau, c_gn, diam=tuple(C17["droplet_diameter_H"]), graine=18,
                  zone=lambda p: p.x > -22)
    branche_obj = bpy.data.objects["PISTE_BRANCHE"]
    branche_obj.data.attributes.new("nervure", "FLOAT", "POINT")
    poser_gouttes("GOUTTE_BRANCHE", [branche_obj], 70, m_eau, c_gouttes, diam=(0.08, 0.2), graine=19,
                  zone=lambda p: p.x > 2.0, haut_min=0.75)

    # ------------------------------------------------------------ fond : canopée sombre, lampe lointaine
    for k, (c, r, n) in enumerate([((-150, 700, -150), 380, 420), ((450, 800, -250), 380, 420),
                                   ((-700, 300, -300), 330, 300), ((900, 200, -300), 330, 300),
                                   ((-200, -800, -250), 420, 380), ((600, -700, -300), 380, 300)]):
        bouquet(f"NID_FOND_{k}", c_fond, c, r, n, m_fond, graine=500 + k, taille=(3.0, 5.0))
    m_lampe = bpy.data.materials.new("lampe_lointaine"); bn = m_lampe.node_tree.nodes["Principled BSDF"]
    bn.inputs["Emission Color"].default_value = (*hexa("#FFF2BA"), 1); bn.inputs["Emission Strength"].default_value = 40
    from outils import sphere
    la = sphere("LAMPE_LOINTAINE", Vector((900, 1400, 60)), (6, 6, 6), m_lampe); ranger(la, c_fond)

    # ------------------------------------------------------------ lumière : crépuscule après la pluie
    lune_dir = (0.35, 0.55, 0.75)
    monde_degrade("ciel_crepuscule", hexa(C17.get("ciel_haut", "#102842")), hexa("#B57D80"), hexa("#174844"),
                  force=1.8, astre=(lune_dir, (0.95, 0.92, 0.85), 18.0, 1200), etoiles=1.2)
    lum = {}
    lum["lune"] = soleil("LUNE", lune_dir, 1.1, (0.75, 0.82, 1.0), angle=0.8, coll=c_lum)
    lum["horizon"] = soleil("LUEUR_HORIZON", (1.0, 0.25, 0.08), 0.6, hexa("#E0A090"), angle=12, coll=c_lum)
    lum["reflets"] = lampe("REFLETS_GOUTTES", "AREA", (12, -10, 8), 80, hexa("#D4ECFF"), taille=6,
                           cible=(9, 0.5, -1), coll=c_lum)
    lum["loge_face"] = lampe("LOGE_FACE", "AREA", (0.3, -6.0, 1.8), 160, (0.8, 0.9, 0.82), taille=5,
                             cible=(0, 0.5, -0.3), coll=c_lum)
    lum["loge_sortie"] = lampe("LOGE_SORTIE", "POINT", (SORTIE.x + 0.9, 0, 0.1), 8, hexa("#E8A090"), taille=0.4,
                               coll=c_lum)
    lum["loge_fond"] = lampe("LOGE_LUEUR", "AREA", (0.0, LY - 0.45, 0.2), 35, (0.55, 0.85, 0.6), taille=3.5,
                             cible=(0, -3, 0), coll=c_lum)

    # ------------------------------------------------------------ caméras (cadrages animatique)
    sc.view_settings.exposure = 0.6
    cams = {}
    cams["P003"] = camera("CAM_P003", 28, (0.2, -6.3, -0.2), (0.2, 0.0, -0.25), fstop=16, coll=c_cam)
    cams["P004"] = camera("CAM_P004", 30, (0.9, -6.0, 0.0), (0.8, 0.0, -0.2), fstop=16, coll=c_cam)
    cams["P005"] = camera("CAM_P005", 24, (10.0, -15.0, 0.5), (7.0, 0.5, -0.6), fstop=8, coll=c_cam)
    cams["P006"] = camera("CAM_P006", 30, (12.6, -6.5, -0.2), (13.4, 1.4, -0.4), fstop=11, coll=c_cam)
    cams["EXT"] = camera("CAM_EXT", 26, (-2.0, -62.0, -4.0), (-12.0, 0.0, -1.0), fstop=4, coll=c_cam)
    cams["GOUTTES"] = camera("CAM_GOUTTES", 50, (11.0, -3.5, 1.6), (10.5, 1.5, -0.8), fstop=16, coll=c_cam)
    # visibilités : coupe seulement pour P003/P004 (marqueurs de caméra pour l'assemblage)
    for k in ("P003", "P004"):
        cams[k]["coupe"] = True
    return racine, cams, lum


def regler_visibilite(cam):
    """Montre la version coupée du nid pour les caméras de coupe, l'extérieur sinon."""
    coupe = bool(cam.get("coupe"))
    for nom, vis in (("SET_Nid", not coupe), ("SET_Nid_coupe", coupe)):
        c = bpy.data.collections[nom]
        c.hide_render = not vis
