"""Rend un plan de E01.  python rendre.py PLAN QUALITE [IMAGE_DEBUT IMAGE_FIN] [--pas N] [--still IMAGE]
QUALITE : test | apercu | final. Images numérotées dans le plan à partir de 1.
Sortie : /home/user/work/E01/rendus/QUALITE/PLAN/0001.jpg ..."""
import bpy, sys, os, json, time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
plan, qualite = a[0], a[1]
pas = int(a[a.index("--pas") + 1]) if "--pas" in a else 1
still = int(a[a.index("--still") + 1]) if "--still" in a else None
nums = [x for x in a[2:] if x.isdigit() and (a[a.index(x) - 1] not in ("--pas", "--still"))]
M = json.load(open(os.path.join(ICI, "..", "minutage.json")))
info = next(p for p in M if p["plan"] == plan)
bpy.ops.wm.read_factory_settings(use_empty=True)
import plans, decors as D
sc = bpy.context.scene
n = info["images"]
sc.frame_start, sc.frame_end = 1, n
t0 = time.time()
plans.construire(plan, sc, info)
D.rendu(sc, qualite)
print(f"construction {time.time() - t0:.1f} s")
out = os.path.join(os.environ.get("ANTS_RENDUS", "/home/user/work/E01/rendus"), qualite, plan)
os.makedirs(out, exist_ok=True)
if still:
    sc.frame_set(still); sc.render.filepath = os.path.join(out, f"still_{still:04d}.jpg")
    bpy.ops.render.render(write_still=True)
else:
    f0, f1 = (int(nums[0]), int(nums[1])) if len(nums) >= 2 else (1, n)
    for f in range(f0, min(f1, n) + 1, pas):
        p = os.path.join(out, f"{f:04d}.jpg")
        if os.path.exists(p):
            continue
        t = time.time(); sc.frame_set(f); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        print(f"image {f}/{n} {time.time() - t:.1f} s", flush=True)
