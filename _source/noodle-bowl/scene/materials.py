"""
Physically based materials. Scanned Poly Haven maps where they help (lacquered walnut
under the chopstick lacquer, raw clay on the unglazed foot); measured-style shader
values for glaze, broth, noodles and toppings.
"""
import bpy, os

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "polyhaven")


def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt.nodes, nt.links, nt.nodes["Principled BSDF"]


def _set(b, **kw):
    names = {"base": "Base Color", "rough": "Roughness", "metal": "Metallic", "ior": "IOR",
             "sss": "Subsurface Weight", "sss_r": "Subsurface Radius", "sss_s": "Subsurface Scale",
             "coat": "Coat Weight", "coat_r": "Coat Roughness", "coat_ior": "Coat IOR",
             "spec": "Specular IOR Level", "trans": "Transmission Weight", "sheen": "Sheen Weight",
             "sheen_r": "Sheen Roughness", "aniso": "Anisotropic"}
    for k, v in kw.items():
        b.inputs[names[k]].default_value = v


def _img(n, file, colour=True, proj="BOX", blend=0.25):
    t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(ASSETS, file), check_existing=True)
    if not colour:
        t.image.colorspace_settings.name = "Non-Color"
    t.projection = proj
    t.projection_blend = blend
    return t


def _noise(n, scale, detail=6.0, rough=0.55):
    t = n.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = scale
    t.inputs["Detail"].default_value = detail
    t.inputs["Roughness"].default_value = rough
    return t


def _ramp(n, l, src, stops):
    r = n.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    els[0].position, els[0].color = stops[0]
    els[1].position, els[1].color = stops[1]
    for pos, col in stops[2:]:
        e = els.new(pos); e.color = col
    l.new(src, r.inputs[0])
    return r


def _bump(n, l, height, strength, distance, b, normal_in=None):
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    l.new(height, bp.inputs["Height"])
    if normal_in is not None:
        l.new(normal_in, bp.inputs["Normal"])
    l.new(bp.outputs["Normal"], b.inputs["Normal"])
    return bp


def build_materials():
    M = {}
    # --- red glaze: deep, glassy, slightly uneven (orange-peel), pooling darker near the foot
    m, n, l, b = _mat("Glaze_Red")
    _set(b, rough=0.09, coat=1.0, coat_r=0.02, coat_ior=1.52, spec=0.5)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ"); l.new(tc.outputs["Object"], sep.inputs[0])
    pool = _ramp(n, l, sep.outputs["Z"], [(0.0, (0.16, 0.012, 0.010, 1)), (0.035, (0.30, 0.026, 0.018, 1)), (0.08, (0.34, 0.032, 0.022, 1))])
    var = _noise(n, 9.0, 4.0)
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.12
    l.new(pool.outputs[0], mix.inputs[6]); l.new(var.outputs["Color"], mix.inputs[7])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    peel = _noise(n, 900.0, 2.0, 0.5)
    rv = _ramp(n, l, _noise(n, 40.0, 3.0).outputs["Fac"], [(0.3, (0.06, 0.06, 0.06, 1)), (0.7, (0.14, 0.14, 0.14, 1))])
    l.new(rv.outputs[0], b.inputs["Roughness"])
    _bump(n, l, peel.outputs["Fac"], 0.025, 0.0002, b)
    M["glaze_red"] = m

    # --- cream inner glaze with fine iron speckle
    m, n, l, b = _mat("Glaze_Cream")
    _set(b, rough=0.11, coat=0.8, coat_r=0.03, sss=0.04, sss_r=(1, 0.9, 0.8), sss_s=0.002)
    vor = n.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 260
    sp = _ramp(n, l, vor.outputs["Distance"], [(0.0, (0.30, 0.22, 0.15, 1)), (0.05, (0.84, 0.80, 0.71, 1))])
    l.new(sp.outputs[0], b.inputs["Base Color"])
    _bump(n, l, _noise(n, 700.0, 2.0).outputs["Fac"], 0.02, 0.0002, b)
    M["glaze_cream"] = m

    # --- unglazed foot: scanned raw clay (Poly Haven clay_plaster), lightened to biscuit stoneware
    m, n, l, b = _mat("Clay_Foot")
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (14, 14, 14)
    l.new(tc.outputs["Object"], mp.inputs[0])
    diff = _img(n, "clay_plaster_diff_2k.jpg"); rough = _img(n, "clay_plaster_rough_2k.jpg", False); nor = _img(n, "clay_plaster_nor_gl_2k.jpg", False)
    for t in (diff, rough, nor):
        l.new(mp.outputs[0], t.inputs[0])
    hsv = n.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.55; hsv.inputs["Value"].default_value = 1.35
    l.new(diff.outputs["Color"], hsv.inputs["Color"]); l.new(hsv.outputs[0], b.inputs["Base Color"])
    l.new(rough.outputs["Color"], b.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.6
    l.new(nor.outputs["Color"], nm.inputs["Color"]); l.new(nm.outputs[0], b.inputs["Normal"])
    M["clay"] = m

    m, n, l, b = _mat("Gilt_Rim")
    _set(b, base=(0.78, 0.55, 0.24, 1), metal=1.0, rough=0.24)
    M["gold"] = m

    # --- broth: clear amber liquid with depth (volume absorption), glossy surface, fine fat sheen
    m, n, l, b = _mat("Broth")
    _set(b, base=(1, 1, 1, 1), trans=1.0, rough=0.0, ior=1.335, spec=0.5)
    out = n["Material Output"]
    vol = n.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.78, 0.46, 0.17, 1)
    vol.inputs["Density"].default_value = 14.0      # clear amber: you see the noodles through it
    l.new(vol.outputs[0], out.inputs["Volume"])
    ripple = _noise(n, 60.0, 3.0)
    _bump(n, l, ripple.outputs["Fac"], 0.06, 0.0003, b)
    M["broth"] = m

    # --- egg noodles: wheat-gold, translucent, oily
    m, n, l, b = _mat("Egg_Noodle")
    _set(b, rough=0.32, sss=0.55, sss_r=(1.0, 0.62, 0.25), sss_s=0.0035, coat=0.45, coat_r=0.12)
    tone = _ramp(n, l, _noise(n, 120.0, 4.0).outputs["Fac"], [(0.35, (0.74, 0.50, 0.17, 1)), (0.65, (0.86, 0.64, 0.27, 1))])
    l.new(tone.outputs[0], b.inputs["Base Color"])
    _bump(n, l, _noise(n, 1400.0, 2.0).outputs["Fac"], 0.08, 0.0001, b)
    M["noodle"] = m

    # --- egg white and jammy yolk
    m, n, l, b = _mat("Egg_White")
    _set(b, base=(0.93, 0.91, 0.86, 1), rough=0.22, sss=0.7, sss_r=(1.0, 0.95, 0.85), sss_s=0.006, coat=0.3, coat_r=0.15)
    _bump(n, l, _noise(n, 300.0, 3.0).outputs["Fac"], 0.04, 0.0002, b)
    M["egg_white"] = m
    m, n, l, b = _mat("Egg_Yolk")
    _set(b, rough=0.10, sss=0.6, sss_r=(1.0, 0.45, 0.10), sss_s=0.004, coat=0.7, coat_r=0.05)
    y = _ramp(n, l, _noise(n, 80.0, 3.0).outputs["Fac"], [(0.3, (0.88, 0.36, 0.03, 1)), (0.7, (0.95, 0.47, 0.06, 1))])
    l.new(y.outputs[0], b.inputs["Base Color"])
    M["egg_yolk"] = m

    # --- char siu: pink-brown meat with fibre, caramelised red-lacquered edge
    m, n, l, b = _mat("CharSiu")
    _set(b, rough=0.36, sss=0.25, sss_r=(1.0, 0.3, 0.2), sss_s=0.002, coat=0.55, coat_r=0.18)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ"); l.new(tc.outputs["Generated"], sep.inputs[0])
    # distance from the slab's middle in x/y -> edge factor
    ax = n.new("ShaderNodeMath"); ax.operation = "PINGPONG"; ax.inputs[1].default_value = 0.5; l.new(sep.outputs["X"], ax.inputs[0])
    ay = n.new("ShaderNodeMath"); ay.operation = "PINGPONG"; ay.inputs[1].default_value = 0.5; l.new(sep.outputs["Y"], ay.inputs[0])
    mn = n.new("ShaderNodeMath"); mn.operation = "MINIMUM"; l.new(ax.outputs[0], mn.inputs[0]); l.new(ay.outputs[0], mn.inputs[1])
    edge = _ramp(n, l, mn.outputs[0], [(0.0, (0.20, 0.025, 0.012, 1)), (0.10, (0.36, 0.07, 0.04, 1)), (0.16, (0.56, 0.30, 0.22, 1))])
    fib = n.new("ShaderNodeTexWave"); fib.wave_type = "BANDS"; fib.inputs["Scale"].default_value = 90; fib.inputs["Distortion"].default_value = 6
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 0.18
    l.new(edge.outputs[0], mix.inputs[6]); l.new(fib.outputs["Color"], mix.inputs[7]); l.new(mix.outputs[2], b.inputs["Base Color"])
    _bump(n, l, fib.outputs["Fac"], 0.15, 0.0002, b)
    M["char_siu"] = m

    # --- bok choy: pale, juicy stem; deep green crinkled leaf with veins
    m, n, l, b = _mat("BokChoy_Stem")
    _set(b, base=(0.80, 0.88, 0.66, 1), rough=0.22, sss=0.6, sss_r=(0.6, 1.0, 0.5), sss_s=0.004, coat=0.5, coat_r=0.1)
    M["bok_stem"] = m
    m, n, l, b = _mat("BokChoy_Leaf")
    _set(b, rough=0.28, sss=0.35, sss_r=(0.4, 1.0, 0.3), sss_s=0.002, coat=0.55, coat_r=0.12)
    vein = n.new("ShaderNodeTexVoronoi"); vein.feature = "DISTANCE_TO_EDGE"; vein.inputs["Scale"].default_value = 140
    lc = _ramp(n, l, vein.outputs["Distance"], [(0.0, (0.30, 0.48, 0.18, 1)), (0.06, (0.05, 0.19, 0.04, 1))])
    l.new(lc.outputs[0], b.inputs["Base Color"])
    _bump(n, l, vein.outputs["Distance"], 0.2, 0.0003, b)
    M["bok_leaf"] = m

    # --- spring onion: green, translucent, a pale inner wall
    m, n, l, b = _mat("Spring_Onion")
    _set(b, base=(0.20, 0.52, 0.12, 1), rough=0.25, sss=0.5, sss_r=(0.5, 1.0, 0.4), sss_s=0.002, coat=0.5, coat_r=0.1)
    M["onion"] = m

    # --- chopsticks: black lacquer over walnut grain (Poly Haven black_walnut_veneer_02)
    m, n, l, b = _mat("Lacquer_Black")
    _set(b, rough=0.16, coat=1.0, coat_r=0.03, coat_ior=1.5)
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.5, 2.5, 0.6)
    l.new(tc.outputs["Object"], mp.inputs[0])
    diff = _img(n, "black_walnut_veneer_02_diff_2k.jpg"); rough = _img(n, "black_walnut_veneer_02_rough_2k.jpg", False)
    for t in (diff, rough):
        l.new(mp.outputs[0], t.inputs[0])
    dark = n.new("ShaderNodeMix"); dark.data_type = "RGBA"; dark.blend_type = "MULTIPLY"; dark.inputs["Factor"].default_value = 1.0
    dark.inputs[7].default_value = (0.05, 0.04, 0.035, 1)
    l.new(diff.outputs["Color"], dark.inputs[6]); l.new(dark.outputs[2], b.inputs["Base Color"])
    rr = n.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.10; rr.inputs[4].default_value = 0.28
    l.new(rough.outputs["Color"], rr.inputs[0]); l.new(rr.outputs[0], b.inputs["Roughness"])
    M["lacquer"] = m
    m, n, l, b = _mat("Lacquer_Red")
    _set(b, base=(0.42, 0.035, 0.025, 1), rough=0.18, coat=1.0, coat_r=0.03)
    M["lacquer_red"] = m
    return M
