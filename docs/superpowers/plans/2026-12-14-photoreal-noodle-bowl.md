# Photoreal Noodle Bowl Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the hero bowl render so it reads as a photograph: settled, non-intersecting noodles and toppings, real textures, studio lighting — then re-render the 60-frame scroll sequence for the site.

**Architecture:** Split the one big Blender script into focused modules under `_source/noodle-bowl/scene/`: geometry (bowl, toppings, chopsticks), a strand solver that settles the noodles, rigid-body settling for toppings, materials, lighting/camera, and a contact checker. `noodle_bowl.py` stays the entry point (same CLI: `--frames --samples --res --count --save`). A checker script fails the build if any two solids intersect.

**Tech Stack:** Blender 5.3 (headless, Cycles/Metal), Python + numpy inside Blender, Poly Haven CC0 assets, ImageMagick for WebP.

**Spec:** `docs/superpowers/specs/2026-12-14-photoreal-noodle-bowl-design.md`

## Global Constraints
- Project root: `/Volumes/Zet/Work/WEBSITES TO DO/Mrs Chows Kitchen` (exFAT: run `find . -name '._*' -delete` before git/zip).
- Keep the approved motion: transparent background, rig turn −32°→38°, tilt −8°→16°, roll −5°→6° over 60 frames, chopsticks resting (no lift).
- Site contract: square frames, `lg` 1600 px / `sm` 900 px WebP in `mrs-chows-kitchen-website/assets/img/noodles/`; bowl centre ≈ (42.5%, 68.25%), stick tips ≈ 51.4% of width above it — if the new render moves these, update `BOWL_X/BOWL_Y/STICK_UP` in `assets/js/motion.js`.
- Web payload ≈ today's (~3.2 MB lg, ~1.6 MB sm); no frame may touch the edge (alpha 0 within 2% of every side).
- Textures: `_source/noodle-bowl/assets/polyhaven/` (studio_small_09 HDRI, black_walnut_veneer_02, clay_plaster).
- Show Clint test frames before the full render; ask before any push.

## Review Focus
1. Noodles poking through the bowl wall or each other at a glancing camera angle → checker samples all strand pairs, not just the visible top.
2. A topping resting half inside a noodle or floating above it after settling → checker asserts contact gap ≤ 1.5 mm and penetration ≤ 0.3 mm.
3. Chopstick tips sinking into noodles or shaft passing through the rim at the far turn angles → check at frames 0, 30, 59 (rig rotation doesn't change contacts, but verify once).
4. Glaze reading as plastic under the new HDRI → compare test frame against a real glazed-bowl reference look; roughness 0.12–0.2 with micro-bump.
5. Composition shift breaking the site's bowl placement → re-measure bowl centre from frame_000 alpha and update motion.js constants.

---

### Task 1: Contact checker (the failing test)
**Files:** Create `_source/noodle-bowl/scene/check.py`
**Interfaces:** Produces `check_scene(objs) -> list[str]` (list of violations; empty = pass) and CLI `Blender -b noodle_bowl.blend -P scene/check.py`.
- [ ] Implement: pairwise BVH-tree overlap between all solid meshes (bowl, egg, yolk, char siu ×3, bok choy, onions, sesame, chopsticks, noodle mesh); noodle self-overlap via min centre-line distance ≥ 2×radius − 0.1 mm using a numpy spatial grid; stick-vs-rim min distance ≥ 0.
- [ ] Run against the current `noodle_bowl.blend` → expect FAIL (noodles cross each other and toppings overlap).

### Task 2: Settled noodles (strand solver)
**Files:** Create `scene/noodles.py`; Modify `noodle_bowl.py` to call it.
**Interfaces:** `settle_noodles(bowl_profile, broth_z, n_strands=34, radius=0.0016, seed=7) -> list[np.ndarray]` (strand centre-lines, metres).
- [ ] Position-based dynamics: particles 3 mm apart, distance + bending constraints, gravity, drag/buoyancy below `broth_z`, collision with the bowl's inner profile (radial lookup from `INNER`), self-collision via spatial hash (min 2r). Drop strands in loose coils from above, 400 sub-steps, freeze.
- [ ] Mesh the result as curves (bevel = radius) and convert to mesh for the checker.
- [ ] Run checker → noodle self/bowl violations = 0.

### Task 3: Toppings modelled and settled
**Files:** Create `scene/toppings.py`
**Interfaces:** `build_toppings(noodle_mesh, seed) -> list[bpy.types.Object]`.
- [ ] Model: halved soft egg (white with sharp cut face, jammy yolk recessed), 3 char siu slices (curved, fat seam, glazed edge), halved baby bok choy (stem + leaf with veins), hollow spring-onion rings, sesame.
- [ ] Settle with Blender rigid body (bowl + noodle mesh passive, toppings active, 120 frames), then apply transforms.
- [ ] Run checker → topping violations = 0.

### Task 4: Chopsticks at rest
**Files:** Create `scene/chopsticks.py`
**Interfaces:** `place_chopsticks(noodle_mesh, bowl_obj) -> (obj_a, obj_b)`.
- [ ] Tips on the noodle surface (raycast down), shafts tangent to the rim; keep the brand look (black lacquer, red tops, gold bands).
- [ ] Run checker → 0 violations total.

### Task 5: Materials and lighting
**Files:** Create `scene/materials.py`, `scene/lighting.py`
- [ ] Glaze (red exterior / cream interior) with micro-bump + roughness variation; unglazed foot from clay_plaster; broth with transmission + volume absorption + oil droplets; noodles SSS + oily coat; lacquer chopsticks with walnut grain under clear coat; studio_small_09 HDRI + soft key behind, fill, rim.
- [ ] Render test frames 0/30/59 at 800 px → send to Clint; iterate until approved.

### Task 6: Final render and site update
**Files:** Modify `mrs-chows-kitchen-website/assets/img/noodles/{lg,sm}/`, maybe `assets/js/motion.js`, README, zip.
- [ ] Render 60 frames at 1600 px (background), edge check all frames, convert WebP, measure bowl centre → update constants if moved, bump `?v=`, test site desktop + phone, rebuild zip, commit locally, ask Clint before pushing.
