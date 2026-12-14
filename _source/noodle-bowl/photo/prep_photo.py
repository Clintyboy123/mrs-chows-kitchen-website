"""
Turn a square food photo on a plain light background into the two files the live
"depth photo" hero needs:

  bowl-photo.webp  the bowl cut out (RGBA, soft edge, no halo)
  bowl-depth.webp  a depth map (white = nearest), shaped for a bowl seen from ~30° above:
                   a rounded volume from the silhouette, the opening of the bowl set back,
                   and whatever rises above the rim (chopsticks, lifted noodles) pulled forward

Usage:  python3 prep_photo.py SOURCE.jpg OUT_DIR [--size 1600] [--bg-tol 26]
The background is found by flood-filling from the image border, so light highlights
inside the bowl are never cut away.
"""
import sys, argparse
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out")
ap.add_argument("--size", type=int, default=1600)
ap.add_argument("--bg-tol", type=float, default=26.0, help="how far from the background colour still counts as background")
a = ap.parse_args()

im = Image.open(a.src).convert("RGB")
side = min(im.size)
im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2, (im.height + side) // 2))
im = im.resize((a.size, a.size), Image.LANCZOS)
rgb = np.asarray(im).astype(np.float32)
H, W = rgb.shape[:2]

# ---- background: light, low-saturation pixels connected to the border
mx, mn = rgb.max(-1), rgb.min(-1)
sat = (mx - mn)
border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
bg_col = np.median(border, 0)
dist = np.linalg.norm(rgb - bg_col, axis=-1)
cand = ((dist < a.bg_tol) | ((sat < 14) & (mn > 196)))          # plain backdrop (and any baked-in checkerboard)
lab, _ = ndi.label(cand)
edge_labels = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
bg = np.isin(lab, edge_labels[edge_labels > 0])
fg = ~bg
fg = ndi.binary_opening(fg, iterations=2)
lab, n = ndi.label(fg)                                            # keep the bowl (largest piece) and anything touching it
if n > 1:
    sizes = ndi.sum(fg, lab, range(1, n + 1))
    fg = lab == (1 + int(np.argmax(sizes)))
fg = ndi.binary_fill_holes(fg)

# soft, halo-free edge: shrink 1 px, feather 1.5 px
alpha = ndi.gaussian_filter(ndi.binary_erosion(fg, iterations=1).astype(np.float32), 1.5)
alpha = np.clip((alpha - 0.15) / 0.7, 0, 1)

# de-fringe: pull edge colours away from the backdrop colour
a3 = alpha[..., None]
clean = np.where(a3 > 0.02, (rgb - (1 - a3) * bg_col) / np.maximum(a3, 0.02), rgb)
clean = np.clip(clean, 0, 255)

# ---- depth (white = near)
ys, xs = np.nonzero(fg)
# the bowl body: the widest rows of the silhouette; the rim ellipse sits near the top of that band
widths = fg.sum(1)
body_rows = np.nonzero(widths > 0.6 * widths.max())[0]
rim_y = body_rows.min()
cx = xs.mean()
half_w = 0.5 * widths.max()
vol = ndi.gaussian_filter(fg.astype(np.float32), 0.06 * W)        # rounded, like a ceramic body (no medial creases)
vol = np.sqrt(np.clip(vol / vol.max(), 0, 1))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
# the opening of the bowl: an ellipse just below the rim line, set back (you look down into it)
# rim top = first row where the silhouette is at least half the bowl's width (chopsticks are narrower)
rim_top = np.nonzero(widths > 0.5 * widths.max())[0].min()
ell_b = 0.56 * half_w                                              # ~34° view: the rim ellipse is about half as tall as wide
opening = (((xx - cx) / (half_w * 0.92)) ** 2 + ((yy - (rim_top + ell_b)) / (ell_b * 0.92)) ** 2) < 1
opening = ndi.gaussian_filter(opening.astype(np.float32), 0.02 * W)
# lower in the frame = nearer the camera (front of the bowl), a gentle ramp
ramp = np.clip((yy - ys.min()) / max(1, ys.max() - ys.min()), 0, 1)
# anything above the rim line (chopsticks, lifted noodles) comes forward
above = ((yy < rim_top - 0.04 * H) & fg).astype(np.float32)   # the back rim stays back; only what rises clear of it comes forward
above = ndi.gaussian_filter(above, 4)
depth = 0.45 * vol + 0.30 * ramp - 0.22 * opening + 0.55 * above
depth = ndi.gaussian_filter(depth, 3)
depth = np.where(fg, depth, ndi.grey_dilation(np.where(fg, depth, 0), size=9))   # no cliff at the edge
d = depth[fg]
depth = np.clip((depth - d.min()) / (d.max() - d.min() + 1e-6), 0, 1)

out = np.dstack([clean, alpha * 255]).astype(np.uint8)
Image.fromarray(out, "RGBA").save(f"{a.out}/bowl-photo.webp", "WEBP", quality=86, method=6, exact=False)
Image.fromarray((depth * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1)).save(
    f"{a.out}/bowl-depth.webp", "WEBP", quality=90, method=6)
Image.fromarray(out, "RGBA").resize((900, 900), Image.LANCZOS).save(f"{a.out}/bowl-photo-sm.webp", "WEBP", quality=86, method=6)
bb = [xs.min() / W, ys.min() / H, xs.max() / W, ys.max() / H]
print("bbox", [round(float(v), 3) for v in bb], "rim_top", round(rim_top / H, 3), "centre_x", round(cx / W, 3))
