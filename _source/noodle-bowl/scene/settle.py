"""
Physical placement: toppings dropped with Blender rigid bodies onto the settled
noodles, then chopsticks laid in a stable rest (tips on the noodles, shafts over the
rim, centre of mass inside the bowl so they could not tip out).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


def world_bvh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.transform(ob.matrix_world)
    t = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    ev.to_mesh_clear()
    return t


def mesh_copy(ob, name):
    """A real mesh copy of an object (for a curve: its beveled surface)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    cp = bpy.data.objects.new(name, me)
    cp.matrix_world = ob.matrix_world.copy()
    bpy.context.scene.collection.objects.link(cp)
    return cp


def drop_toppings(actives, passives, frames=180, seed=5):
    """Rigid-body settle. actives: [(obj, mass_kg)], already posed just above where they should land."""
    scene = bpy.context.scene
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    rbw = scene.rigidbody_world
    rbw.substeps_per_frame = 20
    rbw.solver_iterations = 40
    rbw.point_cache.frame_start = 1
    rbw.point_cache.frame_end = frames
    scene.frame_start, scene.frame_end = 1, frames
    col = bpy.data.collections.new("RigidBodies")
    rbw.collection = col

    def add(ob, kind, shape, mass=0.01):
        col.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.rigidbody.object_add(type=kind)
        rb = ob.rigid_body
        rb.collision_shape = shape
        rb.collision_margin = 0.0002
        rb.friction = 0.9
        rb.restitution = 0.02
        if kind == "ACTIVE":
            rb.mass = mass
            rb.linear_damping = 0.6
            rb.angular_damping = 0.85
        ob.select_set(False)

    for ob in passives:
        add(ob, "PASSIVE", "MESH")
    for ob, mass in actives:
        add(ob, "ACTIVE", "CONVEX_HULL", mass)

    import time
    t0 = time.time()
    for f in range(1, frames + 1):
        scene.frame_set(f)
        if f % 20 == 0:
            print(f"  rigid body frame {f}/{frames}  ({time.time() - t0:.0f}s)", flush=True)
    # freeze where they came to rest and drop the simulation
    rest = {ob.name: ob.matrix_world.copy() for ob, _ in actives}
    for ob in [o for o, _ in actives] + list(passives):
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.rigidbody.object_remove()
        ob.select_set(False)
    for ob, _ in actives:
        ob.matrix_world = rest[ob.name]
    scene.frame_set(1)
    bpy.ops.rigidbody.world_remove()
    return rest


_BVH_CACHE = {}


def cached_bvh(ob):
    """BVH of an object that is not moving any more (rebuilt only if its matrix changed)."""
    key = (ob.name, tuple(round(v, 7) for row in ob.matrix_world for v in row))
    t = _BVH_CACHE.get(ob.name)
    if t is None or t[0] != key:
        t = (key, world_bvh(ob))
        _BVH_CACHE[ob.name] = t
    return t[1]


def lift_clear(ob, obstacles, step=0.0002, tries=80):
    """Safety net: nudge an object straight up until it no longer cuts into any obstacle."""
    obs = [cached_bvh(o) for o in obstacles]
    for _ in range(tries):
        a = world_bvh(ob)
        if not any(a.overlap(o) for o in obs):
            return True
        ob.location.z += step
        bpy.context.view_layer.update()
    return False


def place_chopsticks(sticks, noodle_ob, bowl_ob, rim_r=0.0918, rim_z=0.0829,
                     tip_xy=(-0.040, 0.030), rim_angle_deg=-28.0, spread_tip=0.0035, spread_rim=0.010):
    """Tips resting on the noodles, shafts resting on the rim (stable: centre of mass inside the bowl)."""
    nb = world_bvh(noodle_ob)
    a = math.radians(rim_angle_deg)
    rim_pt = Vector((rim_r * math.cos(a), rim_r * math.sin(a), rim_z))
    # the tip point can fall in a gap between strands: look around it for the nearest noodle top
    best = None
    for r in (0.0, 0.002, 0.004, 0.006, 0.009, 0.012):
        for k in range(1 if r == 0 else 12):
            ang = k * math.pi / 6
            o = Vector((tip_xy[0] + r * math.cos(ang), tip_xy[1] + r * math.sin(ang), 0.2))
            hit, _, _, _ = nb.ray_cast(o, Vector((0, 0, -1)))
            if hit is not None and (best is None or hit.z > best.z):
                best = hit
        if best is not None:
            break
    if best is None:                              # nothing nearby: tips rest in the broth
        print("chopsticks: no noodle under the tips, resting them in the broth", flush=True)
        best = Vector((tip_xy[0], tip_xy[1], 0.058 - 0.004))
    tip_base = Vector((tip_xy[0], tip_xy[1], best.z))
    axis = (rim_pt - tip_base)
    side = axis.cross(Vector((0, 0, 1))).normalized()
    out = []
    for s, sign in zip(sticks, (-1, 1)):
        tip = tip_base + side * sign * spread_tip + Vector((0, 0, 0.0016))     # lift by tip radius + noodle contact
        over = rim_pt + side * sign * spread_rim + Vector((0, 0, 0.0030))      # shaft radius over the rim
        d = (over - tip).normalized()
        s.location = tip
        s.rotation_mode = "QUATERNION"
        s.rotation_quaternion = d.to_track_quat("Z", "Y")
        bpy.context.view_layer.update()
        # settle down onto whatever it touches, without cutting in
        bb = world_bvh(bowl_ob)
        for _ in range(200):                      # first make sure it starts clear of everything
            sb = world_bvh(s)
            if not (sb.overlap(bb) or sb.overlap(nb)):
                break
            s.location.z += 0.0002
            bpy.context.view_layer.update()
        for _ in range(40):                       # lower until contact, then stop
            s.location.z -= 0.0001
            bpy.context.view_layer.update()
            sb = world_bvh(s)
            if sb.overlap(bb) or sb.overlap(nb):
                s.location.z += 0.0001
                bpy.context.view_layer.update()
                break
        out.append(s)
    return out


def place_across_rim(sticks, bowl_ob, obstacles, rim_r=0.0918, rim_z=0.0829, angle_deg=-14.0,
                     chord_y=-0.012, spacing=0.011, tip_spacing=0.006, tip_overhang=0.018):
    """The polite rest: both chopsticks laid across the bowl, each held by the rim at two points
    (a level, stable rest; the centre of mass sits between the supports). Tips to the left."""
    import math
    a = math.radians(angle_deg)
    d = Vector((math.cos(a), math.sin(a), 0.0))            # along the sticks, tips → tops
    nrm = Vector((-d.y, d.x, 0.0))                         # across the pair
    obs = [world_bvh(o) for o in [bowl_ob] + list(obstacles)]
    for k, s in enumerate(sticks):
        off_top = chord_y + (k - 0.5) * spacing
        off_tip = chord_y + (k - 0.5) * tip_spacing
        half = math.sqrt(max(rim_r ** 2 - off_tip ** 2, 0.0))
        tip = d * -(half + tip_overhang) + nrm * off_tip
        top_dir = (d * (2 * half) + nrm * (off_top - off_tip)).normalized()
        tip.z = rim_z + 0.02
        s.location = tip
        s.rotation_mode = "QUATERNION"
        s.rotation_quaternion = top_dir.to_track_quat("Z", "Y")
        bpy.context.view_layer.update()
        for _ in range(400):                               # lower straight down until first contact
            s.location.z -= 0.0001
            bpy.context.view_layer.update()
            sb = world_bvh(s)
            if any(sb.overlap(o) for o in obs):
                s.location.z += 0.0001
                bpy.context.view_layer.update()
                break
        obs.append(world_bvh(s))                           # the second rests beside the first, never through it
    return sticks
