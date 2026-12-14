"""
Settled egg noodles: a position-based strand simulation (the hair/rope method).

Each noodle is a chain of particles SEG apart. Per step: gravity (buoyant and
damped below the broth line), then constraint passes for segment length, a soft
bend limit, collision with the bowl's inner glaze (with friction), a hidden mound
standing in for the noodles below the surface, and every-pair noodle collision.

Pure numpy, so it runs inside Blender or standalone. Units: metres.
"""
import numpy as np

SEG = 0.003            # particle spacing along a noodle
G = 9.81


def _inner_pts(profile):
    """Inner profile as arrays sorted by radius: (r, z)."""
    p = sorted(profile, key=lambda t: t[0])
    return np.array([a for a, _ in p]), np.array([b for _, b in p])


def inner_radius(profile, z):
    """Radius of the inner glaze at height z (0 below the floor, rim radius above the top)."""
    r, zz = _inner_pts(profile)
    order = np.argsort(zz)
    return np.interp(z, zz[order], r[order], left=0.0, right=r.max())


def floor_height(profile, rr):
    """Height of the inner glaze at radius rr."""
    r, zz = _inner_pts(profile)
    return np.interp(rr, r, zz, left=zz[0], right=zz[-1])


def glaze_clearance(profile, pts):
    """Signed distance of each point from the inner glaze, measured square to the surface
    (positive = inside the bowl), with the inward normal in (r, z) of the closest bit of glaze."""
    r, zz = _inner_pts(profile)
    prof = np.stack([r, zz], 1)
    a, b = prof[:-1], prof[1:]
    ab = b - a
    nrm = np.stack([-ab[:, 1], ab[:, 0]], 1)                        # inward: up off the floor, in from the wall
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    rr = np.hypot(pts[:, 0], pts[:, 1])
    q = np.stack([rr, pts[:, 2]], 1)
    t = np.clip(((q[:, None, :] - a[None]) * ab[None]).sum(-1) / (ab * ab).sum(-1)[None], 0, 1)
    c = a[None] + t[..., None] * ab[None]
    dist = np.linalg.norm(q[:, None, :] - c, axis=-1)
    k = dist.argmin(1)
    i = np.arange(len(q))
    signed = ((q - c[i, k]) * nrm[k]).sum(1)
    return signed, nrm[k], rr


def push_off_glaze(profile, pts, need):
    """Move any point closer than `need` to the glaze straight out along the surface normal."""
    signed, n, rr = glaze_clearance(profile, pts)
    bad = signed < need
    if bad.any():
        dr = (need - signed[bad]) * n[bad, 0]
        dz = (need - signed[bad]) * n[bad, 1]
        scale = (rr[bad] + dr) / (rr[bad] + 1e-12)
        pts[bad, 0] *= scale
        pts[bad, 1] *= scale
        pts[bad, 2] += dz
    return bad


def _initial_strands(rng, n, length, broth_z, rim_r):
    """Loose wavy coils stacked above the bowl so nothing overlaps at the start."""
    count = max(4, int(length / SEG))
    out = []
    for k in range(n):
        z = broth_z + 0.03 + k * 0.011
        ang = rng.uniform(0, 2 * np.pi)
        rad = rng.uniform(0.0, 0.035)
        x, y = rad * np.cos(ang), rad * np.sin(ang)
        heading = rng.uniform(0, 2 * np.pi)
        turn = rng.choice([-1, 1]) * rng.uniform(0.18, 0.32)   # gentle coil
        pts = []
        for i in range(count):
            heading += turn + rng.normal(0, 0.12)
            x += SEG * np.cos(heading)
            y += SEG * np.sin(heading)
            rr = np.hypot(x, y)
            lim = rim_r * 0.55
            if rr > lim:                                   # keep the coil over the bowl
                heading += np.pi * 0.7
                x, y = x / rr * lim, y / rr * lim
            pts.append((x, y, z + 0.002 * np.sin(i * 0.4)))
        out.append(np.array(pts))
    return out


def settle_noodles(profile, broth_z, n_strands=16, strand_len=0.28, radius=0.0016, steps=900,
                   seed=7, mound_top=None, gap=0.0008, wall_margin=0.0015, glaze_gap=0.0007):
    """Drop and settle noodles. Returns a list of (k, 3) centre-line arrays, at rest."""
    rng = np.random.default_rng(seed)
    rim_r = max(a for a, _ in profile)
    strands = _initial_strands(rng, n_strands, strand_len, broth_z, rim_r)
    sizes = [len(s) for s in strands]
    x = np.concatenate(strands).astype(np.float64)
    prev = x.copy()
    n = len(x)
    owner = np.concatenate([np.full(s, i) for i, s in enumerate(sizes)])
    idx = np.concatenate([np.arange(s) for s in sizes])
    # consecutive pairs within each strand
    seg_i = np.nonzero((owner[:-1] == owner[1:]))[0]
    seg_j = seg_i + 1
    bend_i = np.nonzero((owner[:-2] == owner[2:]))[0]
    bend_j = bend_i + 2
    # pairs that may collide: different strands, or the same strand more than 3 apart
    far = ~((owner[:, None] == owner[None, :]) & (np.abs(idx[:, None] - idx[None, :]) <= 3))
    far &= np.triu(np.ones((n, n), bool), 1)
    D = 2 * radius + gap
    mound = broth_z - 0.008 if mound_top is None else mound_top

    def support(rr):
        """Floor under a point: the glaze, or the hidden mound of noodles below the broth."""
        glaze = floor_height(profile, rr)
        dome = mound - 18.0 * rr * rr          # gentle dome, meets the wall lower down
        return np.maximum(glaze, dome)

    dt = 1 / 240
    for step in range(steps):
        v = (x - prev) / dt
        below = x[:, 2] < broth_z
        g = np.where(below, -G * 0.12, -G)     # buoyant in the broth
        v[:, 2] += g * dt
        v *= np.where(below, 0.90, 0.995)[:, None]   # liquid drag / air
        prev = x.copy()
        p = x + v * dt

        for _ in range(4):
            # segment length (noodles don't stretch)
            d = p[seg_j] - p[seg_i]
            L = np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
            corr = 0.5 * (L - SEG) / L * d
            np.add.at(p, seg_i, corr)
            np.add.at(p, seg_j, -corr)
            # soft bend limit: no sharper than ~110 degrees
            d = p[bend_j] - p[bend_i]
            L = np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
            short = (L < 1.6 * SEG)[:, 0]
            corr = 0.25 * (L - 1.6 * SEG) / L * d * short[:, None]
            np.add.at(p, bend_i, corr)
            np.add.at(p, bend_j, -corr)

        # noodle against noodle (every pair)
        diff = p[:, None, :] - p[None, :, :]
        dist = np.sqrt((diff * diff).sum(-1))
        hit = far & (dist < D)
        ii, jj = np.nonzero(hit)
        if len(ii):
            dd = dist[ii, jj][:, None] + 1e-12
            push = 0.5 * (D - dd) / dd * diff[ii, jj]
            np.add.at(p, ii, push)
            np.add.at(p, jj, -push)

        # bowl and mound, with friction
        rr = np.hypot(p[:, 0], p[:, 1])
        floor = support(rr) + radius
        low = p[:, 2] < floor
        p[low, 2] = floor[low]
        rmax = inner_radius(profile, p[:, 2]) - radius - wall_margin
        rr = np.hypot(p[:, 0], p[:, 1])
        out = rr > rmax
        if out.any():
            s = np.maximum(rmax[out], 0) / (rr[out] + 1e-12)
            p[out, 0] *= s
            p[out, 1] *= s
        near = push_off_glaze(profile, p, radius + glaze_gap)
        touching = low | out | near
        prev[touching] = prev[touching] + 0.6 * (p[touching] - prev[touching])   # friction
        x = p

    # final clean-up passes: no motion, make every contact exact while keeping lengths
    for _ in range(300):
        for _ in range(4):
            d = x[seg_j] - x[seg_i]
            L = np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
            corr = 0.5 * (L - SEG) / L * d
            np.add.at(x, seg_i, corr)
            np.add.at(x, seg_j, -corr)
        diff = x[:, None, :] - x[None, :, :]
        dist = np.sqrt((diff * diff).sum(-1))
        hit = far & (dist < D)
        ii, jj = np.nonzero(hit)
        seg_err = np.abs(np.linalg.norm(x[seg_j] - x[seg_i], axis=1) - SEG).max()
        glaze_ok = glaze_clearance(profile, x)[0].min() >= radius + glaze_gap - 1e-6
        if not len(ii) and seg_err < 0.05 * SEG and glaze_ok:
            break
        if len(ii):
            dd = dist[ii, jj][:, None] + 1e-12
            push = 0.5 * (D - dd) / dd * diff[ii, jj]
            np.add.at(x, ii, push)
            np.add.at(x, jj, -push)
        rr = np.hypot(x[:, 0], x[:, 1])
        floor = support(rr) + radius
        x[:, 2] = np.maximum(x[:, 2], floor)
        rmax = inner_radius(profile, x[:, 2]) - radius - wall_margin
        rr = np.hypot(x[:, 0], x[:, 1])
        out = rr > rmax
        x[out, :2] *= (np.maximum(rmax[out], 0) / (rr[out] + 1e-12))[:, None]
        push_off_glaze(profile, x, radius + glaze_gap)

    out, k = [], 0
    for s in sizes:
        out.append(x[k:k + s].copy())
        k += s
    return out
