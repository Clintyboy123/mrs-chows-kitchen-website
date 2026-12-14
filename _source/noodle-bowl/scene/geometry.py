"""
Geometry for the noodle bowl: bowl, broth volume, noodles, toppings, chopsticks.
Units: metres, real scale (bowl Ø ~18.6 cm). Every object is a closed solid so the
contact checker can test it; the broth is the only liquid.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix

# ---------------------------------------------------------------- bowl profile
# (radius, height): outside from the foot up, over a rounded rim, down the inside.
OUTER = [(0.000, 0.000), (0.036, 0.000), (0.038, 0.0006), (0.0395, 0.002), (0.0405, 0.006),
         (0.0415, 0.0085), (0.046, 0.0102), (0.062, 0.020), (0.076, 0.036), (0.086, 0.055),
         (0.0912, 0.072), (0.0932, 0.0800)]
RIM = [(0.0934, 0.0815), (0.0925, 0.0826), (0.0910, 0.0829), (0.0898, 0.0818)]
INNER = [(0.0890, 0.0800), (0.0855, 0.0640), (0.0770, 0.0460), (0.0640, 0.0300),
         (0.0450, 0.0180), (0.0220, 0.0130), (0.000, 0.0120)]
BROTH_Z = 0.058


def catmull(points, per_seg=10):
    """Smooth a polyline through its points (Catmull-Rom), endpoints kept."""
    P = [np.array(p, float) for p in points]
    out = []
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i > 0 else P[i]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < len(P) else P[i + 1]
        for k in range(per_seg):
            t = k / per_seg
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return [tuple(map(float, q)) for q in out]


SMOOTH_INNER = catmull(INNER, 14)          # shared with the noodle physics


def inner_radius_at(z):
    pts = sorted(SMOOTH_INNER, key=lambda p: p[1])
    return float(np.interp(z, [p[1] for p in pts], [p[0] for p in pts]))


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lathe(name, profile, steps=160):
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=steps, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = True
    return ob


def build_bowl(mats):
    """mats: dict with 'glaze_red', 'glaze_cream', 'clay', 'gold'. Returns the bowl object."""
    profile = catmull(OUTER, 8) + catmull(RIM, 6)[1:] + SMOOTH_INNER[1:]
    bowl = lathe("Bowl", profile)
    me = bowl.data
    for m in (mats["glaze_red"], mats["glaze_cream"], mats["clay"], mats["gold"]):
        me.materials.append(m)
    for p in me.polygons:
        c = p.center
        r = math.hypot(c.x, c.y)
        radial = Vector((c.x, c.y, 0)).normalized() if r > 1e-6 else Vector((0, 0, 0))
        if c.z > 0.0812:
            p.material_index = 3                    # thin gilt rim
        elif c.z < 0.0088 and p.normal.z < 0.2 and r < 0.042 or c.z < 0.0004:
            p.material_index = 2                    # unglazed foot ring
        elif p.normal.dot(radial) < -0.02 or (r < 0.03 and p.normal.z > 0.5 and c.z > 0.01):
            p.material_index = 1                    # cream inside
        else:
            p.material_index = 0                    # red outside
    return bowl


def build_broth(mat, inset=0.0004):
    """A closed volume of broth: the inside of the bowl filled to BROTH_Z, a hair inside the glaze."""
    prof = [(max(0.0, r - inset), z + inset) for r, z in SMOOTH_INNER if z <= BROTH_Z]
    r_top = inner_radius_at(BROTH_Z) - inset
    prof = [(0.0, BROTH_Z), (r_top, BROTH_Z)] + sorted(prof, key=lambda p: -p[1])
    prof = [p for i, p in enumerate(prof) if i == 0 or p != prof[i - 1]]
    if prof[-1][0] > 1e-6:
        prof.append((0.0, prof[-1][1]))
    ob = lathe("Broth", prof, steps=160)
    ob.data.materials.append(mat)
    return ob


def build_noodles(strands, radius, mat, crimp=0.0004, seed=11):
    """Noodle strands as beveled curves, with a fine egg-noodle crimp (within the solver's gap)."""
    rng = np.random.default_rng(seed)
    cu = bpy.data.curves.new("Noodles", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.resolution_u = 3
    cu.use_fill_caps = True
    for s in strands:
        s = np.asarray(s)
        tang = np.gradient(s, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-12
        side = np.cross(tang, [0, 0, 1.0])
        side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9
        up = np.cross(side, tang)
        ph = rng.uniform(0, 6.28)
        k = np.arange(len(s))
        wav = crimp * (np.sin(k * 0.95 + ph)[:, None] * side + 0.6 * np.cos(k * 0.95 + ph)[:, None] * up)
        pts = s + wav
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (co[0], co[1], co[2], 1.0)
        sp.use_smooth = True
    cu.materials.append(mat)
    return link(bpy.data.objects.new("Noodles", cu))


# ---------------------------------------------------------------- toppings
def _obj_from_bm(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = smooth
    if mat:
        me.materials.append(mat)
    return ob


def build_egg(white_mat, yolk_mat):
    """A halved soft-boiled egg lying cut-face-up, its jammy yolk domed in the middle."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0)
    for v in bm.verts:                                   # egg shape: blunter top, pointier bottom
        v.co.x *= 0.0165
        v.co.y *= 0.0235 * (1.0 + 0.10 * v.co.y)         # asymmetric long axis
        v.co.z *= 0.0165
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_outer=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    egg = _obj_from_bm("Egg_White", bm, white_mat)
    egg.data.materials.append(yolk_mat)
    # yolk: a soft dome sitting proud of the cut face
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1.0)
    for v in bm.verts:
        v.co.x *= 0.0095
        v.co.y *= 0.0110
        v.co.z = v.co.z * 0.0042 if v.co.z > 0 else v.co.z * 0.0085
    yolk = _obj_from_bm("Egg_Yolk", bm, yolk_mat)
    yolk.location = (0, -0.001, -0.0002)
    yolk.parent = egg
    return egg


def build_char_siu(i, mat, seed):
    """A slice of char siu: an irregular rounded slab with a gentle curl."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    w, d, t = rng.uniform(0.050, 0.058), rng.uniform(0.026, 0.032), 0.0048
    for v in bm.verts:
        v.co.x *= w; v.co.y *= d; v.co.z *= t
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0016, segments=4, affect="EDGES", profile=0.55)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    for v in bm.verts:                                   # curl + uneven thickness + ragged edge
        v.co.z += 3.5 * (v.co.x ** 2) * (1 if v.co.z > 0 else 1) - 0.0012
        v.co.z *= 1.0 + 0.18 * math.sin(v.co.x * 160 + i)
        v.co.y *= 1.0 + 0.05 * math.sin(v.co.x * 120 + 2 * i)
    return _obj_from_bm(f"CharSiu_{i}", bm, mat)


def build_bok_choy(i, stem_mat, leaf_mat, seed):
    """Half a baby bok choy: pale spoon-shaped stem, dark crinkled leaf, as one solid."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        v.co.x = x * 0.046                                # length
        taper = 0.55 + 0.45 * (x + 1) / 2                 # wider toward the leaf end
        v.co.y = y * 0.0125 * taper
        v.co.z = z * 0.0055 if z > 0 else z * 0.0035      # halved: flat-ish underside
        if x > 0.15:                                      # leaf: wider, thinner, crinkled
            f = (x - 0.15) / 0.85
            v.co.y *= 1.0 + 1.6 * math.sin(f * math.pi * 0.9)
            v.co.z *= 1.0 - 0.45 * f
            v.co.z += 0.0011 * math.sin(v.co.x * 900 + rng.uniform(0, 6)) * math.sin(v.co.y * 700) * f
    ob = _obj_from_bm(f"BokChoy_{i}", bm, stem_mat)
    ob.data.materials.append(leaf_mat)
    for p in ob.data.polygons:
        if p.center.x > 0.006:
            p.material_index = 1
    return ob


def build_onion_ring(i, mat, seed):
    """A hollow slice of spring onion: a short tube, open in the middle."""
    rng = np.random.default_rng(seed)
    r_out = rng.uniform(0.0030, 0.0040)
    wall = rng.uniform(0.00045, 0.0006)
    h = rng.uniform(0.0018, 0.0028)
    bm = bmesh.new()
    segs = 24
    rings = []
    for z in (-h / 2, h / 2):
        for r in (r_out, r_out - wall):
            rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for a in (k / segs * math.tau for k in range(segs))])
    ob_, ib_, ot_, it_ = rings
    for k in range(segs):
        k2 = (k + 1) % segs
        bm.faces.new((ob_[k], ob_[k2], ot_[k2], ot_[k]))          # outside
        bm.faces.new((ib_[k2], ib_[k], it_[k], it_[k2]))          # inside
        bm.faces.new((ot_[k], ot_[k2], it_[k2], it_[k]))          # top
        bm.faces.new((ob_[k2], ob_[k], ib_[k], ib_[k2]))          # bottom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj_from_bm(f"Onion_{i}", bm, mat)


# ---------------------------------------------------------------- chopsticks
STICK_L = 0.235


def build_chopstick(name, mats):
    """A lacquered chopstick along +Z from its tip at the origin: square-to-round taper, gold bands, red top."""
    bm = bmesh.new()
    rings, segs, ring_verts = 90, 24, []
    for i in range(rings + 1):
        t = i / rings
        z = t * STICK_L
        r = 0.00125 + (0.0034 - 0.00125) * t
        if t > 0.985:
            r *= 0.4 + 0.6 * math.cos((t - 0.985) / 0.015 * math.pi / 2)
        if t < 0.012:
            r *= 0.55 + 0.45 * (t / 0.012)
        sq = 0.10 * t                                   # rounder at the tip, a touch squarer at the top
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            m = 1.0 + sq * (abs(math.cos(a)) ** 6 + abs(math.sin(a)) ** 6 - 0.6)
            ring.append(bm.verts.new((r * m * math.cos(a), r * m * math.sin(a), z)))
        ring_verts.append(ring)
    for i in range(rings):
        a, b = ring_verts[i], ring_verts[i + 1]
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _obj_from_bm(name, bm, mats["lacquer"])
    ob.data.materials.append(mats["gold"])
    ob.data.materials.append(mats["lacquer_red"])
    for p in ob.data.polygons:
        t = p.center.z / STICK_L
        p.material_index = 1 if (0.655 < t < 0.668 or 0.700 < t < 0.708) else (2 if t > 0.708 else 0)
    return ob
