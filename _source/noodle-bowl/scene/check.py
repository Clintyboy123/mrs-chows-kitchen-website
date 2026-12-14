"""
Contact checker for the noodle bowl scene: nothing may pass through anything else.

Run on a saved scene:
  Blender -b noodle_bowl.blend --python-exit-code 1 -P scene/check.py
Exit code 1 (and a list of violations) if any check fails.

Checks
  1. Solid vs solid: triangle-level intersection between every pair of solid
     objects (bowl, toppings, chopsticks, noodles…), via BVH trees in world space.
     Surfaces that only touch don't count; surfaces that cut through each other do.
  2. Noodle vs noodle: strand centre-lines closer than 2 × radius (minus a small
     tolerance) anywhere, between different strands or far-apart parts of one strand.
The broth is a liquid surface, so things may sit in it; it is not checked.
"""
import bpy, sys
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

LIQUIDS = {"Broth", "Chilli_Oil"}
TOL = 0.0001          # 0.1 mm tolerance on strand spacing
IGNORE_PREFIX = ("Rig", "Camera", "Focus")


def solids():
    out = []
    for ob in bpy.context.scene.objects:
        if ob.type not in {"MESH", "CURVE"} or ob.name in LIQUIDS or ob.name.startswith(IGNORE_PREFIX):
            continue
        if ob.hide_render:
            continue
        out.append(ob)
    return out


def bvh(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.transform(ob.matrix_world)
    verts = [v.co.copy() for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys, all_triangles=False) if polys else None


def noodle_strands():
    """World-space centre-line points per strand, plus the strand radius."""
    strands, radius = [], None
    for ob in bpy.context.scene.objects:
        if ob.type != "CURVE" or not ob.name.startswith("Noodle"):
            continue
        radius = radius or ob.data.bevel_depth
        mw = ob.matrix_world
        for sp in ob.data.splines:
            pts = [mw @ p.co.xyz for p in sp.points] if sp.type in {"NURBS", "POLY"} else \
                  [mw @ p.co for p in sp.bezier_points]
            strands.append(pts)
    return strands, radius or 0.0


def check_scene():
    problems = []
    dg = bpy.context.evaluated_depsgraph_get()
    obs = solids()
    trees = {ob.name: bvh(ob, dg) for ob in obs}
    names = [n for n in trees if trees[n]]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a.startswith("Noodle") and b.startswith("Noodle"):
                continue                       # strand spacing handled below
            if {a, b} <= {"Egg_White", "Egg_Yolk"}:
                continue                       # yolk sits inside the white by design
            hits = trees[a].overlap(trees[b])
            if hits:
                problems.append(f"intersect: {a} × {b} ({len(hits)} triangle pairs)")

    strands, r = noodle_strands()
    if strands and r:
        kd_pts = []
        for si, pts in enumerate(strands):
            for pi, p in enumerate(pts):
                kd_pts.append((p, si, pi))
        kd = KDTree(len(kd_pts))
        for idx, (p, _, _) in enumerate(kd_pts):
            kd.insert(p, idx)
        kd.balance()
        bad = 0
        for p, si, pi in kd_pts:
            for co, idx, dist in kd.find_range(p, 2 * r - TOL):
                _, sj, pj = kd_pts[idx]
                if si == sj and abs(pi - pj) <= 3:
                    continue                   # neighbours along the same strand
                bad += 1
        if bad:
            problems.append(f"noodle strands closer than 2r ({2000 * r:.1f} mm): {bad // 2} point pairs")
    return problems


if __name__ == "__main__":
    probs = check_scene()
    if probs:
        print("CHECK FAILED")
        for p in probs:
            print("  " + p)
        raise SystemExit(1)
    print("CHECK PASSED: no intersections")
