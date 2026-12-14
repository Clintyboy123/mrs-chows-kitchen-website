"""
Mrs Chow's Kitchen — hero noodle bowl, photoreal (v4)
=====================================================
Builds a physically settled bowl of egg noodles and renders the 60-frame scroll
sequence the website plays (transparent, floating, turning as you scroll).

  * noodles: strand physics (scene/noodles.py) — they fall, settle and rest on each other
  * toppings: rigid-body drop onto the noodles (scene/settle.py)
  * chopsticks: stable rest, tips on the noodles, shafts on the rim
  * materials: PBR + Poly Haven scans; lighting: Studio Small 09 HDRI + softboxes
  * scene/check.py must pass (no intersections) before anything renders

Run headless (always with --factory-startup: a user add-on hangs headless runs):
  Blender -b --factory-startup -P noodle_bowl.py -- [--frames 0,30,59] [--samples 128]
          [--res 1600] [--count 60] [--save] [--no-check]
  --frames none   builds, checks and saves without rendering
Earlier versions: noodle_bowl_framed_v1.py, noodle_bowl_lift_v2.py, noodle_bowl_rotate_v3.py
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scene"))
import geometry as G, materials as MAT, lighting as LIT, settle as S, noodles as N, check as CHK  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
COUNT = int(arg("--count", 60))
SAMPLES = int(arg("--samples", 128))
RES = int(arg("--res", 1600))
_fr = arg("--frames", ",".join(str(i) for i in range(COUNT)))
FRAMES = [] if _fr == "none" else [int(f) for f in _fr.split(",") if f.strip()]
SAVE = "--save" in argv
CHECK = "--no-check" not in argv
OUT = os.path.join(HERE, "render")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- materials, bowl, broth
M = MAT.build_materials()
bowl = G.build_bowl(M)
broth = G.build_broth(M["broth"])

# ---------------------------------------------------------------- noodles (physics)
R = 0.0016
print("settling noodles…", flush=True)
strands = N.settle_noodles(G.SMOOTH_INNER, G.BROTH_Z, n_strands=18, strand_len=0.30, radius=R,
                           steps=900, seed=7, mound_top=G.BROTH_Z + 0.006)            # a real bowl: noodles crest above the broth
noodles = G.build_noodles(strands, R, M["noodle"])
bpy.context.view_layer.update()
collider = S.mesh_copy(noodles, "NoodleCollider")
collider.hide_render = True
print("noodles settled", flush=True)

# ---------------------------------------------------------------- toppings (rigid-body drop)
nb = S.world_bvh(collider)
def top_at(x, y):
    hit, _, _, _ = nb.ray_cast(Vector((x, y, 0.3)), Vector((0, 0, -1)))
    return hit.z if hit else G.BROTH_Z

rng = np.random.default_rng(5)
drops = []
egg = G.build_egg(M["egg_white"], M["egg_yolk"])
egg.location = (-0.036, -0.036, top_at(-0.036, -0.036) + 0.020)
egg.rotation_euler = Euler((math.radians(6), math.radians(-4), math.radians(28)))
drops.append((egg, 0.025))
for i, (x, y, yaw, h) in enumerate([(0.030, 0.036, 15, 0.014), (0.056, 0.020, 62, 0.026), (0.014, 0.054, -18, 0.038)]):
    cs = G.build_char_siu(i + 1, M["char_siu"], seed=40 + i)
    cs.location = (x, y, top_at(x, y) + h)
    cs.rotation_euler = Euler((math.radians(rng.uniform(-6, 6)), math.radians(rng.uniform(-6, 6)), math.radians(yaw)))
    drops.append((cs, 0.012))
for i, (x, y, yaw) in enumerate([(-0.056, -0.004, 100), (0.000, -0.056, 168)]):
    bc = G.build_bok_choy(i, M["bok_stem"], M["bok_leaf"], seed=60 + i)
    bc.location = (x, y, top_at(x, y) + 0.016 + 0.010 * i)
    bc.rotation_euler = Euler((0, math.radians(180), math.radians(yaw)))     # cut face down, leaf crinkles up
    drops.append((bc, 0.015))
for i in range(16):
    a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.012, 0.060)
    x, y = r * math.cos(a), r * math.sin(a)
    on = G.build_onion_ring(i, M["onion"], seed=100 + i)
    on.location = (x, y, top_at(x, y) + 0.030 + 0.006 * i)
    on.rotation_euler = Euler((rng.uniform(0, 3.1), rng.uniform(0, 3.1), rng.uniform(0, 6.28)))
    drops.append((on, 0.0006))
bpy.context.view_layer.update()
print("dropping toppings…", flush=True)
S.drop_toppings(drops, [bowl, collider], frames=200)
toppings = [o for o, _ in drops]
print("rigid bodies at rest; safety pass…", flush=True)
for sweep in range(4):                              # safety net: repeat until a whole pass moves nothing
    moved = 0
    for i, t in enumerate(toppings):
        z0 = t.location.z
        if not S.lift_clear(t, [bowl, collider] + toppings[:i] + toppings[i + 1:]):
            print("  could not clear", t.name, flush=True)
        moved += t.location.z != z0
    print(f"  safety sweep {sweep + 1}: {moved} lifted", flush=True)
    if not moved:
        break
print("toppings settled", flush=True)

# ---------------------------------------------------------------- chopsticks at rest
sticks = [G.build_chopstick("Chopstick_A", M), G.build_chopstick("Chopstick_B", M)]
S.place_across_rim(sticks, bowl, [collider] + toppings)   # laid across the rim, never upright (a funeral sign)
# ---------------------------------------------------------------- check: nothing passes through anything
if CHECK:
    probs = CHK.check_scene()
    if probs:
        print("CHECK FAILED")
        for p in probs:
            print("  " + p)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "noodle_bowl_failed.blend"))
        raise SystemExit(1)
    print("CHECK PASSED: no intersections", flush=True)

# ---------------------------------------------------------------- lights, camera, rig (same turn as v3)
# ~30° above the table so you see into the bowl; noodle-3d.js uses the same numbers
CAM_LOC, CAM_AIM = (0.03, -0.74, 0.47), (0.02, 0.0, 0.045)
LIT.setup_lighting()
cam = LIT.setup_camera_and_render(RES, SAMPLES, lens=78, cam_loc=CAM_LOC, aim=CAM_AIM)
PIVOT = Vector((0.02, 0.0, 0.05))                   # the bowl turns about its own centre
rig = bpy.data.objects.new("Rig", None); scene.collection.objects.link(rig); rig.location = PIVOT
bpy.context.view_layer.update()
for ob in list(scene.objects):
    if ob.type in {"LIGHT", "CAMERA"} or ob is rig or ob.parent is not None:
        continue
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.matrix_parent_inverse = rig.matrix_world.inverted()
    ob.matrix_world = mw

def lerp(a, b, t):
    return a + (b - a) * t

def rig_pose(t):
    rig.rotation_mode = "XYZ"
    rig.rotation_euler = (math.radians(lerp(-8, 16, t)), math.radians(lerp(-5, 6, t)), math.radians(lerp(-32, 38, t)))

if SAVE:
    rig_pose(0.0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "noodle_bowl.blend"))

for f in FRAMES:
    rig_pose(f / (COUNT - 1))
    scene.render.filepath = os.path.join(OUT, f"frame_{f:03d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"rendered {f}", flush=True)
