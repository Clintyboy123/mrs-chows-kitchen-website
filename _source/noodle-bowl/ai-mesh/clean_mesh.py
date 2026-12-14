"""
Clean the AI-generated (Tripo/Meshy) noodle bowl into usable topology.

  Blender -b --factory-startup noodle_bowl_ai_original.blend -P clean_mesh.py

In:  1.5M-triangle soup (every face split at UV seams, 305k open edges), scale 5.22, 1.5 m wide.
Out: noodle_bowl_ai_clean.blend with
     - HIGH  (~400k tris): welded, junk removed, normals outward, real-world size (bowl ~19 cm),
             origin on the bowl's foot. Used for the Cycles render and as the normal-bake source.
     - LOW   (~60k tris):  the same, decimated for the web GLB.
UVs are kept on both (collapse decimation delimited at UV seams), so the original
colour texture still maps exactly.
"""
import bpy, bmesh, os, sys
from mathutils import Vector

HERE = os.path.dirname(bpy.data.filepath)
BOWL_WIDTH = 0.19          # metres: a generous ramen bowl incl. rim
HIGH_TRIS, LOW_TRIS = 400_000, 60_000

def stats(ob, tag):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    b = sum(1 for e in bm.edges if e.is_boundary)
    nm = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
    print(f"[{tag}] verts {len(bm.verts):,}  tris {len(bm.faces):,}  open edges {b:,}  non-manifold {nm:,}", flush=True)
    bm.free()

src = bpy.data.objects['Mesh_0.001']
bpy.context.view_layer.objects.active = src
for o in bpy.context.scene.objects: o.select_set(o is src)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
stats(src, 'source')

# ---- weld + clean
me = src.data
bm = bmesh.new(); bm.from_mesh(me)
diag = max(src.dimensions)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=diag * 2e-6)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=diag * 1e-7)
# drop tiny floating islands (AI debris): < 60 faces
bm.faces.ensure_lookup_table()
seen, junk = set(), []
for f in bm.faces:
    if f.index in seen: continue
    stack, isl = [f], []
    seen.add(f.index)
    while stack:
        g = stack.pop(); isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen:
                    seen.add(h.index); stack.append(h)
    if len(isl) < 60: junk.extend(isl)
bmesh.ops.delete(bm, geom=junk, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
print(f"removed {len(junk)} debris faces", flush=True)
stats(src, 'welded')

# ---- real-world size, origin at the bowl foot centre, sitting on z=0
bb = [src.matrix_world @ Vector(c) for c in src.bound_box]
mn = Vector([min(v[i] for v in bb) for i in range(3)]); mx = Vector([max(v[i] for v in bb) for i in range(3)])
# bowl width: widest horizontal slice in the lower 60% (chopsticks excluded)
zs = [v.co.z for v in me.vertices]
zcut = mn.z + 0.6 * (mx.z - mn.z)
xs = [v.co.x for v in me.vertices if v.co.z < zcut]; ys = [v.co.y for v in me.vertices if v.co.z < zcut]
width = max(max(xs) - min(xs), max(ys) - min(ys))
cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
s = BOWL_WIDTH / width
for v in me.vertices:
    v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - mn.z) * s))
me.update()
print(f"scaled x{s:.4f}: bowl width {BOWL_WIDTH*100:.0f} cm, total {[round(d,3) for d in src.dimensions]}", flush=True)

def decimated(name, target):
    ob = src.copy(); ob.data = src.data.copy(); ob.name = ob.data.name = name
    bpy.context.collection.objects.link(ob)
    n = len(ob.data.polygons)
    if n > target:
        m = ob.modifiers.new('Decimate', 'DECIMATE')
        m.decimate_type = 'COLLAPSE'; m.ratio = target / n
        m.delimit = {'SEAM', 'UV'}; m.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.scene.objects: o.select_set(o is ob)
        bpy.ops.object.modifier_apply(modifier='Decimate')
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.scene.objects: o.select_set(o is ob)
    bpy.ops.object.shade_smooth_by_angle(angle=0.61)     # 35°: soft food, crisp rim/chopstick edges
    stats(ob, name)
    return ob

high = decimated('NoodleBowl_High', HIGH_TRIS)
low = decimated('NoodleBowl_Low', LOW_TRIS)
low.hide_render = True; low.hide_set(True)
bpy.data.objects.remove(src)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'noodle_bowl_ai_clean.blend'))
print("saved noodle_bowl_ai_clean.blend", flush=True)
