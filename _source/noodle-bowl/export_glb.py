"""
Export the settled noodle bowl as a web GLB for the live three.js hero.

Real-time 3D can't run Blender's shader nodes, so the look is baked in Cycles:
  * DIFFUSE colour (glaze, speckle, char siu edge, noodle tone…) and
  * ambient occlusion from the whole scene (contact shading where things touch)
are multiplied into one vertex-colour layer (COLOR_0). The site gives each part
its physical surface (roughness, clear coat, transmission for the broth) by name.
Draco-compressed. Also writes a small studio HDRI for the site's lighting.

Run on the scene built by noodle_bowl.py --save:
  Blender -b --factory-startup noodle_bowl.blend -P export_glb.py -- [--out PATH] [--samples 64]
"""
import bpy, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
SITE = os.path.join(os.path.dirname(HERE), "..", "mrs-chows-kitchen-website", "assets", "img", "noodles")
OUT = arg("--out", os.path.normpath(os.path.join(HERE, "..", "..", "mrs-chows-kitchen-website", "assets", "models", "noodle-bowl.glb")))
SAMPLES = int(arg("--samples", 64))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- rest pose, drop helpers
rig = bpy.data.objects.get("Rig")
if rig:
    rig.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    for ob in list(scene.objects):
        if ob.parent == rig:
            mw = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = mw
    bpy.data.objects.remove(rig, do_unlink=True)
for name in ("NoodleCollider", "Camera"):
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)
# ---------------------------------------------------------------- noodles: lighter mesh for the web
nd = bpy.data.objects["Noodles"]
nd.data.bevel_resolution = 3
nd.data.resolution_u = 3
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(nd.evaluated_get(dg))
mesh_nd = bpy.data.objects.new("Noodles_Mesh", me)
mesh_nd.matrix_world = nd.matrix_world.copy()
scene.collection.objects.link(mesh_nd)
bpy.data.objects.remove(nd, do_unlink=True)
mesh_nd.name = "Noodles"

# yolk: keep as its own part, unparent (parenting is baked into world space)
for ob in list(scene.objects):
    if ob.parent is not None:
        mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw

# apply transforms so the GLB carries clean world-space geometry
for ob in scene.objects:
    ob.select_set(ob.type in {"MESH", "CURVE"})
bpy.context.view_layer.objects.active = mesh_nd
bpy.ops.object.convert(target="MESH")
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
for ob in scene.objects:
    ob.select_set(False)

# the bake needs the same studio as the render (HDRI + softboxes); add it if the file has none
if not any(o.type == "LIGHT" for o in scene.objects):
    sys.path.insert(0, os.path.join(HERE, "scene"))
    import lighting as LIT
    LIT.setup_lighting()
    for name in ("Camera",):
        ob = bpy.data.objects.get(name)
        if ob:
            bpy.data.objects.remove(ob, do_unlink=True)

# ---------------------------------------------------------------- bake the Cycles lighting into the vertices
# COLOR_0 "Light": what Cycles sees on each surface from the studio HDRI and softboxes, diffuse
#                  and subsurface, with every soft shadow and bounce (the broth is left out so
#                  the live broth in the browser does the tinting once, not twice).
# COLOR_1 "Base":  the plain surface colour, so the site can tell gold leaf from glaze.
# Reflections and gloss stay live in the browser, so they move as the bowl turns.
scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed:", e)
bake = scene.render.bake
bake.target = "VERTEX_COLORS"

def bake_layer(ob, layer, kind, **passes):
    ca = ob.data.color_attributes
    if layer in ca:
        ca.remove(ca[layer])
    ca.new(layer, "FLOAT_COLOR", "POINT")
    ca.active_color = ca[layer]
    for o in scene.objects: o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for k, v in passes.items():
        setattr(bake, k, v)
    bpy.ops.object.bake(type=kind)

broth = bpy.data.objects.get("Broth")
if broth:
    broth.hide_render = True

parts = [o for o in scene.objects if o.type == "MESH" and o.name != "Broth"]
for ob in parts:
    print("baking", ob.name, len(ob.data.vertices), "verts", flush=True)
    bake_layer(ob, "Base", "DIFFUSE", use_pass_direct=False, use_pass_indirect=False, use_pass_color=True)
    bake_layer(ob, "Light", "COMBINED", use_pass_direct=True, use_pass_indirect=True,
               use_pass_diffuse=True, use_pass_glossy=False,   # (subsurface is part of diffuse in 5.x)
               use_pass_transmission=False, use_pass_emit=True)
    ca = ob.data.color_attributes
    # glTF writes colour layers in order: Light first (COLOR_0), Base second (COLOR_1)
    base = np.empty(len(ob.data.vertices) * 4, np.float32); ca["Base"].data.foreach_get("color", base)
    ca.remove(ca["Base"])
    nb = ca.new("Base", "FLOAT_COLOR", "POINT"); nb.data.foreach_set("color", base)
    ca.active_color = ca["Light"]
    ca.render_color_index = ca.find("Light")
if broth:
    broth.hide_render = False
for ob in [o for o in scene.objects if o.type == "LIGHT"]:
    bpy.data.objects.remove(ob, do_unlink=True)

# ---------------------------------------------------------------- simple glTF materials (the site replaces them by name)
for ob in scene.objects:
    if ob.type != "MESH":
        continue
    names = [s.material.name if s.material else "x" for s in ob.material_slots]
    role = "Broth" if ob.name == "Broth" else ob.name.split("_")[0]
    m = bpy.data.materials.get("web_" + role) or bpy.data.materials.new("web_" + role)
    ob.data.materials.clear()
    ob.data.materials.append(m)

# ---------------------------------------------------------------- export
for o in scene.objects:
    o.select_set(o.type == "MESH")
tris = sum(len(p.vertices) - 2 for o in scene.objects if o.type == "MESH" for p in o.data.polygons)
print("triangles:", tris, flush=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True,
                          export_apply=True, export_texcoords=False, export_normals=True,
                          export_vertex_color="ACTIVE", export_all_vertex_colors=True, export_materials="EXPORT",
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_color_quantization=10, export_yup=True)
print("GLB:", OUT, os.path.getsize(OUT) // 1024, "KB", flush=True)

# ---------------------------------------------------------------- small studio HDRI for the site
src = os.path.join(HERE, "assets", "polyhaven", "studio_small_09_2k.exr")
img = bpy.data.images.load(src)
img.scale(512, 256)
scene.render.image_settings.file_format = "HDR"
hdr_out = os.path.join(os.path.dirname(OUT), "studio_small_09_512.hdr")
img.save_render(hdr_out, scene=scene)
print("HDR:", hdr_out, os.path.getsize(hdr_out) // 1024, "KB", flush=True)
