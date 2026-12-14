"""
Noodle settling must be physical: strands rest on each other and on the bowl,
never pass through either. Run with Blender's Python:
  Blender -b --factory-startup --python-exit-code 1 -P tests/test_noodles.py
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scene"))
import noodles  # noqa: E402

PROFILE = [(0.0890, 0.0800), (0.0855, 0.0640), (0.0770, 0.0460), (0.0640, 0.0300),
           (0.0450, 0.0180), (0.0220, 0.0130), (0.000, 0.0120)]
BROTH_Z = 0.058
R = 0.0016

failures = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""))
    if not ok:
        failures.append(name)

strands = noodles.settle_noodles(PROFILE, BROTH_Z, n_strands=8, strand_len=0.20, radius=R, steps=240, seed=3)
pts = np.concatenate(strands)
owner = np.concatenate([np.full(len(s), i) for i, s in enumerate(strands)])
idx = np.concatenate([np.arange(len(s)) for s in strands])

# 1. no two noodle points closer than 2r (other strands, or the same strand > 3 points apart)
d = np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=-1)
same_near = (owner[:, None] == owner[None, :]) & (np.abs(idx[:, None] - idx[None, :]) <= 3)
d[same_near] = np.inf
check("test_strands_never_closer_than_two_radii", d.min() >= 2 * R - 1e-4, f"min gap {d.min()*1000:.2f} mm vs {2*R*1000:.1f} mm")

# 2. every point inside the bowl's inner wall, with room for the noodle's radius
rr = np.hypot(pts[:, 0], pts[:, 1])
inner = noodles.inner_radius(PROFILE, pts[:, 2])
check("test_noodles_stay_inside_bowl_wall", np.all(rr <= inner - R + 1e-4), f"worst {np.max(rr - (inner - R))*1000:.2f} mm")

# 2b. true clearance from the glaze, measured square to the surface (the floor-to-wall curve too):
#     at least the noodle radius plus 0.5 mm (crimp + polygon allowance), so the tube never cuts in
prof = np.stack(noodles._inner_pts(PROFILE), 1)
q = np.stack([rr, pts[:, 2]], 1)
a, b = prof[:-1], prof[1:]
ab = b - a
t = np.clip(((q[:, None, :] - a[None]) * ab[None]).sum(-1) / (ab * ab).sum(-1)[None], 0, 1)
closest = a[None] + t[..., None] * ab[None]
clear = np.linalg.norm(q[:, None, :] - closest, axis=-1).min(1)
check("test_noodles_clear_glaze_square_to_surface", np.all(clear >= R + 0.0005 - 1e-5),
      f"closest {clear.min()*1000:.2f} mm vs {(R+0.0005)*1000:.1f} mm")

# 3. nothing below the bowl's inner floor
floor = noodles.floor_height(PROFILE, rr)
check("test_noodles_rest_on_or_above_floor", np.all(pts[:, 2] >= floor + R - 1e-4), f"worst {np.min(pts[:, 2] - floor - R)*1000:.2f} mm")

# 4. they have actually settled (fallen into the bowl, not hanging in the air)
check("test_noodles_settle_into_bowl", pts[:, 2].max() < BROTH_Z + 0.02, f"highest {pts[:, 2].max()*1000:.1f} mm")

# 5. strand segments keep their length (noodles don't stretch)
seg = np.concatenate([np.linalg.norm(np.diff(s, axis=0), axis=1) for s in strands])
check("test_strands_do_not_stretch", np.all(np.abs(seg - noodles.SEG) < 0.15 * noodles.SEG), f"max stretch {np.max(np.abs(seg - noodles.SEG))/noodles.SEG*100:.1f}%")

if failures:
    raise SystemExit(1)
print("ALL NOODLE TESTS PASSED")
