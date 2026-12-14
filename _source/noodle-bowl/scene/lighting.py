"""
Food-photography lighting: Poly Haven's Studio Small 09 HDRI for real softbox
reflections, a large soft key behind-left (backlight: broth sheen and glaze rim
highlights), a fill card front-right, a kicker for the chopsticks and noodle
strands, and a low bounce under the bowl. Camera and Cycles settings live here too.
"""
import bpy, math, os
from mathutils import Vector

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "polyhaven")


def area(name, loc, target, size, power, rgb):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"; ld.size, ld.size_y = size
    ld.energy = power; ld.color = rgb
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def setup_lighting(hdri_strength=0.55, hdri_rotation_deg=110):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Studio"); scene.world = world; world.use_nodes = True
    n, l = world.node_tree.nodes, world.node_tree.links
    env = n.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(ASSETS, "studio_small_09_2k.exr"), check_existing=True)
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(hdri_rotation_deg))
    l.new(tc.outputs["Generated"], mp.inputs[0]); l.new(mp.outputs[0], env.inputs[0])
    l.new(env.outputs["Color"], n["Background"].inputs["Color"])
    n["Background"].inputs["Strength"].default_value = hdri_strength
    # warm 4200 K key, neutral fill, slightly warm kicker
    area("Key_Softbox", (-0.42, 0.46, 0.58), (0, 0, 0.06), (0.75, 0.55), 22, (1.0, 0.90, 0.78))
    area("Fill_Card", (0.62, -0.55, 0.26), (0, 0, 0.07), (1.4, 1.2), 5, (1.0, 0.97, 0.93))
    area("Kicker", (0.42, 0.40, 0.22), (0.02, 0, 0.10), (0.22, 0.45), 7, (1.0, 0.86, 0.70))
    area("Under_Bounce", (0.0, -0.40, -0.24), (0, 0, 0.04), (0.9, 0.9), 2.5, (1.0, 0.93, 0.85))


def setup_camera_and_render(res, samples, lens=78, cam_loc=(0.045, -0.80, 0.42), aim=(0.035, 0.0, 0.13)):
    scene = bpy.context.scene
    cd = bpy.data.cameras.new("Camera"); cd.lens = lens; cd.sensor_fit = "AUTO"; cd.sensor_width = 36
    cd.dof.use_dof = False
    cam = bpy.data.objects.new("Camera", cd); scene.collection.objects.link(cam); scene.camera = cam
    cam.location = cam_loc
    cam.rotation_euler = (Vector(aim) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x = r.resolution_y = res
    r.resolution_percentage = 100
    r.film_transparent = True
    c = scene.cycles
    c.samples = samples
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 12
    c.transmission_bounces = 10
    c.transparent_max_bounces = 10
    c.volume_bounces = 1
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.blur_glossy = 0.6
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        c.device = "GPU"
    except Exception as e:
        print("GPU setup failed, using CPU:", e)
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.compression = 15
    return cam
