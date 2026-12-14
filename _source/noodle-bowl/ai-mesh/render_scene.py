"""
Look-dev + render for the cleaned AI noodle bowl.

  Blender -b --factory-startup noodle_bowl_ai_clean.blend -P render_scene.py -- \
      [--az 0,90,180,270] [--elev 28] [--samples 256] [--res 1600] [--transparent] [--tag hero] [--save]

Material: Principled BSDF fed by the derived maps (albedo, roughness, subsurface weight, bump).
Light: Poly Haven studio_small_09 HDRI (fill + reflections), a large softbox key front-left,
a warm rim back-right, and a cream paper sweep (or a shadow catcher with --transparent).
"""
import bpy, os, sys, math, argparse
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--az', default='35'); ap.add_argument('--elev', type=float, default=28)
ap.add_argument('--samples', type=int, default=256); ap.add_argument('--res', type=int, default=1600)
ap.add_argument('--transparent', action='store_true'); ap.add_argument('--tag', default='hero')
ap.add_argument('--save', action='store_true')
a = ap.parse_args(argv)

HERE = os.path.dirname(bpy.data.filepath)
MAPS = os.path.join(HERE, 'maps')
HDRI = os.path.join(HERE, '..', 'assets', 'polyhaven', 'studio_small_09_2k.exr')
OUT = os.path.join(HERE, 'render'); os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
bowl = bpy.data.objects['NoodleBowl_High']

def img(name, data=True):
    im = bpy.data.images.load(os.path.join(MAPS, name), check_existing=True)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return im

# ---------------------------------------------------------------- material
def build_material():
    m = bpy.data.materials.get('NoodleBowl_PBR') or bpy.data.materials.new('NoodleBowl_PBR')
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    N, L = nt.nodes, nt.links
    out = N.new('ShaderNodeOutputMaterial'); out.location = (900, 0)
    p = N.new('ShaderNodeBsdfPrincipled'); p.location = (500, 0)
    uv = N.new('ShaderNodeUVMap'); uv.location = (-700, 0); uv.uv_map = bowl.data.uv_layers[0].name
    def tex(name, data, y):
        t = N.new('ShaderNodeTexImage'); t.image = img(name, data); t.location = (-400, y)
        t.interpolation = 'Cubic'; L.new(uv.outputs['UV'], t.inputs['Vector']); return t
    alb, rough, sss, hgt = tex('albedo.png', False, 300), tex('roughness.png', True, 0), tex('sss.png', True, -300), tex('height.png', True, -600)
    L.new(alb.outputs['Color'], p.inputs['Base Color'])
    L.new(rough.outputs['Color'], p.inputs['Roughness'])
    L.new(sss.outputs['Color'], p.inputs['Subsurface Weight'])
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.55, 0.3)       # warm scatter: noodles, onion
    p.inputs['Subsurface Scale'].default_value = 0.0015
    p.inputs['IOR'].default_value = 1.5
    bump = N.new('ShaderNodeBump'); bump.location = (150, -500)
    bump.inputs['Strength'].default_value = 0.35; bump.inputs['Distance'].default_value = 0.0004
    L.new(hgt.outputs['Color'], bump.inputs['Height']); L.new(bump.outputs['Normal'], p.inputs['Normal'])
    L.new(p.outputs['BSDF'], out.inputs['Surface'])
    bowl.data.materials.clear(); bowl.data.materials.append(m)
    low = bpy.data.objects.get('NoodleBowl_Low')
    if low: low.data.materials.clear(); low.data.materials.append(m)
build_material()

# ---------------------------------------------------------------- world + lights
for o in list(sc.objects):
    if o.type in ('LIGHT', 'CAMERA') or o.name.startswith(('Sweep', 'Flag')): bpy.data.objects.remove(o)
w = bpy.data.worlds.get('Studio') or bpy.data.worlds.new('Studio'); sc.world = w
w.use_nodes = True; wn = w.node_tree; wn.nodes.clear()
env = wn.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(HDRI, check_existing=True)
mp = wn.nodes.new('ShaderNodeMapping'); tc = wn.nodes.new('ShaderNodeTexCoord')
mp.inputs['Rotation'].default_value[2] = math.radians(110)
bg = wn.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 0.22
wo = wn.nodes.new('ShaderNodeOutputWorld')
wn.links.new(tc.outputs['Generated'], mp.inputs['Vector']); wn.links.new(mp.outputs['Vector'], env.inputs['Vector'])
wn.links.new(env.outputs['Color'], bg.inputs['Color']); wn.links.new(bg.outputs['Background'], wo.inputs['Surface'])

bb = [bowl.matrix_world @ Vector(c) for c in bowl.bound_box]
mn = Vector([min(v[i] for v in bb) for i in range(3)]); mx = Vector([max(v[i] for v in bb) for i in range(3)])
centre = (mn + mx) / 2; size = (mx - mn).length

def area(name, loc, power, sz, col):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = power; d.size = sz; d.color = col
    d.shape = 'RECTANGLE'; d.size_y = sz * 0.75
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (centre - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
area('Key_Softbox', centre + Vector((-0.45, -0.35, 0.55)), 30, 0.6, (1.0, 0.97, 0.93))
area('Rim_Warm', centre + Vector((0.40, 0.45, 0.30)), 26, 0.35, (1.0, 0.85, 0.68))
area('Top_Fill', centre + Vector((0.0, 0.0, 0.9)), 4, 0.8, (1.0, 1.0, 1.0))

def flag(name, loc):
    bpy.ops.mesh.primitive_plane_add(size=0.9, location=loc)
    f = bpy.context.active_object; f.name = name
    f.rotation_euler = (centre - Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    fm = bpy.data.materials.get('Flag_Black') or bpy.data.materials.new('Flag_Black'); fm.use_nodes = True
    fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.005, 0.005, 0.005, 1)
    fm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    f.data.materials.append(fm); f.visible_camera = False
flag('Flag_L', centre + Vector((-0.75, 0.15, 0.10)))
flag('Flag_R', centre + Vector((0.75, -0.05, 0.10)))

# ---------------------------------------------------------------- sweep / shadow catcher
bpy.ops.mesh.primitive_plane_add(size=6, location=(centre.x, centre.y, mn.z))
sweep = bpy.context.active_object; sweep.name = 'Sweep'
sm = bpy.data.materials.new('Sweep_Paper'); sm.use_nodes = True
sp = sm.node_tree.nodes['Principled BSDF']
sp.inputs['Base Color'].default_value = (0.62, 0.54, 0.44, 1)    # warm cream paper (reads as the site's cream once lit)
sp.inputs['Roughness'].default_value = 0.75
sweep.data.materials.append(sm)
if a.transparent:
    sweep.is_shadow_catcher = True
    sc.render.film_transparent = True

# ---------------------------------------------------------------- camera
cam_d = bpy.data.cameras.new('Cam'); cam_d.lens = 85; cam_d.sensor_width = 36
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 8.0
cam = bpy.data.objects.new('Cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
aim = centre + Vector((0, 0, -0.08 * (mx.z - mn.z)))
cam_d.dof.focus_distance = 0  # set per shot

# ---------------------------------------------------------------- render settings
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'; prefs.get_devices()
for dv in prefs.devices: dv.use = True
sc.cycles.device = 'GPU'
sc.cycles.samples = a.samples; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8; sc.cycles.caustics_reflective = False
sc.render.resolution_x = sc.render.resolution_y = a.res; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'; sc.view_settings.exposure = -0.2
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA' if a.transparent else 'RGB'

for az in [float(x) for x in a.az.split(',')]:
    el = math.radians(a.elev); azr = math.radians(az)
    dist = size * 2.05
    cam.location = aim + Vector((math.sin(azr) * math.cos(el), -math.cos(azr) * math.cos(el), math.sin(el))) * dist
    cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam_d.dof.focus_distance = (aim - cam.location).length
    sc.render.filepath = os.path.join(OUT, f"{a.tag}_az{int(az):03d}{'_alpha' if a.transparent else ''}.png")
    bpy.ops.render.render(write_still=True)
    print('wrote', sc.render.filepath, flush=True)

if a.save:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'noodle_bowl_ai_lookdev.blend'))
    print('saved lookdev blend', flush=True)
