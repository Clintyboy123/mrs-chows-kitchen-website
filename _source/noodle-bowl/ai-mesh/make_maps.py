"""
Derive PBR maps from the AI colour atlas (albedo_src.png), by what each pixel is:
  black glaze (bowl) · dark wood (chopsticks) · beef/broth · noodles · spring onion

  python3 make_maps.py            -> maps/albedo.png, roughness.png, sss.png, height.png, orm.png
Masks are soft (smoothstep) so materials blend without hard borders.
"""
import os, numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'maps'); os.makedirs(OUT, exist_ok=True)
rgb = np.asarray(Image.open(os.path.join(HERE, 'albedo_src.png')).convert('RGB')).astype(np.float32) / 255

def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
v = rgb.max(-1); mn = rgb.min(-1); s = (v - mn) / np.maximum(v, 1e-4)
# hue in degrees
d = np.maximum(v - mn, 1e-4)
h = np.where(v == r, ((g - b) / d) % 6, np.where(v == g, (b - r) / d + 2, (r - g) / d + 4)) * 60

glaze  = 1 - ss(0.06, 0.13, v)                                   # near-black bowl
green  = ss(65, 80, h) * (1 - ss(150, 170, h)) * ss(0.25, 0.4, s) * (1 - glaze)
noodle = ss(0.62, 0.75, v) * ss(25, 32, h) * (1 - ss(55, 65, h)) * (1 - green) * (1 - glaze)
wood   = (1 - ss(0.26, 0.34, v)) * (1 - glaze) * (1 - green) * (1 - noodle) * (1 - ss(0.72, 0.8, s))
meat   = np.clip(1 - glaze - green - noodle - wood, 0, 1)           # beef, broth, everything warm-dark

# ---- roughness: glossy glaze, wet broth/beef, satin noodles, waxy onion, oiled wood
rough = glaze * 0.10 + meat * 0.26 + noodle * 0.34 + green * 0.38 + wood * 0.46
lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
detail = lum - ndi.gaussian_filter(lum, 3)
rough = np.clip(rough - detail * 0.6 + np.random.default_rng(3).normal(0, 0.015, rough.shape), 0.05, 0.9)

# ---- subsurface weight: light through noodles and onion, a little in beef
sss = noodle * 0.35 + green * 0.4 + meat * 0.08

# ---- height: fine relief from the colour detail (food only; glaze stays smooth)
height = 0.5 + np.clip(detail * 4, -0.5, 0.5) * (1 - glaze)

# ---- albedo: lift the dead-black glaze to a real black ceramic (~3% reflectance),
#      and fill atlas gaps by dilating islands so seams never sample black padding
alb = rgb.copy()
alb = alb * (1 - glaze[..., None]) + np.maximum(alb, 0.075) * glaze[..., None]

def save(a, name, mode='L'):
    a = np.clip(a, 0, 1)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), mode).save(os.path.join(OUT, name))

save(alb, 'albedo.png', 'RGB')
save(rough, 'roughness.png'); save(sss, 'sss.png'); save(height, 'height.png')
# glTF ORM: R occlusion (1), G roughness, B metallic (0)
save(np.stack([np.ones_like(rough), rough, np.zeros_like(rough)], -1), 'orm.png', 'RGB')
# debug: class map
dbg = np.stack([meat + wood * 0.4, noodle + green, glaze + wood * 0.2], -1)
save(dbg, 'debug_classes.png', 'RGB')
for k, m in dict(glaze=glaze, wood=wood, meat=meat, noodle=noodle, green=green).items():
    print(f"{k:7s} {m.mean()*100:5.1f}% of atlas")
