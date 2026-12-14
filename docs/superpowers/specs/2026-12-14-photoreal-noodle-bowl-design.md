# Photoreal noodle bowl — design (2026-12-14)

## Intent
The hero's 3D noodle bowl reads as computer-generated. Clint wants it to read as a
photograph: realistic textures, believable studio lighting, and physically plausible
contact — nothing passing through anything else. It sells the restaurant's food, so it
has to look appetising, not "3D".

## Goals
- Real, scanned PBR textures (Poly Haven, CC0) where they fit: chopstick wood, ceramic,
  surfaces; a real studio HDRI for lighting and reflections.
- Noodles simulated as strands that fall and settle into a tangle: resting on each other
  and on the broth/bowl, no interpenetration.
- Toppings (soft egg, char siu, bok choy, spring onion) modelled properly and dropped with
  rigid-body physics so they settle on the noodles.
- Chopsticks resting on the rim and noodles, touching, not intersecting.
- Food-photography lighting: soft key behind for broth/glaze speculars, fill, rim.

## Non-goals / keep as is
- The approved motion stays: transparent floating bowl, turn + tilt + roll over the scroll,
  1x → 1.4x zoom, desktop pin, phone mask, no fade, CSS shadow + idle bob.
- Same framing contract with the site: 60 frames, square, bowl centre at ~42.5% / 68% of
  the frame and chopstick tips ~51% of the width above it (the site positions the bowl from
  these numbers) — if the composition changes, update `BOWL_X/BOWL_Y/STICK_UP` in motion.js.

## Anti-goals
- Clipping/intersections anywhere in any of the 60 frames.
- Plastic-looking glaze, CG-looking noodles, flat lighting.
- Huge payload: keep web frames roughly at today's size (~3 MB desktop, ~1.6 MB phone).

## Approaches
1. **Physics + scanned assets (picked by Clint).** Blender cloth/hair-style strand sim for
   noodles, rigid bodies for toppings and chopsticks, Poly Haven textures + HDRI. Most real.
2. Procedural-only materials, physics as above. No downloads; still reads slightly CG.
3. Keep geometry, only relight/retexture. Fast, but doesn't fix the intersections.

## Calls left to the builder
Exact Poly Haven assets, simulation method per object, sample counts, test-frame review
before the 1–2 h final render. Project moves to `/Volumes/Zet/Work/WEBSITES TO DO/Mrs Chows Kitchen`.
