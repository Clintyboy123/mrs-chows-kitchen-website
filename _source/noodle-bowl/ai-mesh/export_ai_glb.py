"""
Web GLB from the cleaned AI bowl.

  Blender -b --factory-startup noodle_bowl_ai_lookdev.blend -P export_ai_glb.py [-- --web]

- bakes the 400k HIGH mesh's surface detail into a 2K tangent normal map on the 60k LOW mesh
  (both share one UV layout, so it is a straight selected-to-active bake with a tiny cage)
- glTF material: albedo (JPEG) + ORM (G roughness, B metallic) + baked normal map
- Draco-compressed GLB, real-world metres, +Y up -> noodle-bowl-ai.glb
"""
import bpy, os

HERE = os.path.dirname(bpy.data.filepath)
MAPS = os.path.join(HERE, 'maps')
OUT = os.path.join(HERE, 'noodle-bowl-ai.glb')
sc = bpy.context.scene
high, low = bpy.data.objects['NoodleBowl_High'], bpy.data.objects['NoodleBowl_Low']
low.hide_set(False); low.hide_render = False

def load(name, data):
    im = bpy.data.images.load(os.path.join(MAPS, name), check_existing=True)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return im

# ---- web material on LOW
m = bpy.data.materials.new('NoodleBowl_Web'); m.use_nodes = True
N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
out = N.new('ShaderNodeOutputMaterial'); p = N.new('ShaderNodeBsdfPrincipled')
alb = N.new('ShaderNodeTexImage'); alb.image = load('albedo.png', False)
orm = N.new('ShaderNodeTexImage'); orm.image = load('orm.png', True)
sep = N.new('ShaderNodeSeparateColor')
nrm_img = bpy.data.images.new('normal_baked', 2048, 2048, float_buffer=False)
nrm_img.colorspace_settings.name = 'Non-Color'
nrm = N.new('ShaderNodeTexImage'); nrm.image = nrm_img
nmap = N.new('ShaderNodeNormalMap')
L.new(alb.outputs['Color'], p.inputs['Base Color'])
L.new(orm.outputs['Color'], sep.inputs['Color'])
L.new(sep.outputs['Green'], p.inputs['Roughness']); L.new(sep.outputs['Blue'], p.inputs['Metallic'])
L.new(nrm.outputs['Color'], nmap.inputs['Color']); L.new(nmap.outputs['Normal'], p.inputs['Normal'])
L.new(p.outputs['BSDF'], out.inputs['Surface'])
low.data.materials.clear(); low.data.materials.append(m)

# ---- bake HIGH -> LOW normals (active image node = bake target)
for n in N: n.select = False
nrm.select = True; N.active = nrm
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 1
for o in sc.objects: o.select_set(False)
high.hide_set(False); high.select_set(True); low.select_set(True)
bpy.context.view_layer.objects.active = low
bk = sc.render.bake
bk.use_selected_to_active = True; bk.cage_extrusion = 0.0015; bk.max_ray_distance = 0.004
bk.margin = 8; bk.normal_space = 'TANGENT'
bpy.ops.object.bake(type='NORMAL')
nrm_img.filepath_raw = os.path.join(MAPS, 'normal_baked.png'); nrm_img.file_format = 'PNG'; nrm_img.save()
print('baked normal map', flush=True)

# ---- web weight: colour stays 2K (it carries the detail), gloss + normal at 1K
import sys
if '--web' in sys.argv:
    for im in (orm.image, nrm_img):
        im.scale(1024, 1024)
    OUT = OUT.replace('.glb', '-web.glb')

# ---- export LOW only
for o in sc.objects: o.select_set(o is low)
bpy.context.view_layer.objects.active = low
low.name = 'NoodleBowl'
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_texcoords=True, export_normals=True, export_tangents=True,
    export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12,
    export_cameras=False, export_lights=False)
print('wrote', OUT, round(os.path.getsize(OUT) / 1e6, 2), 'MB', flush=True)
