# AI noodle bowl → clean mesh, PBR, render, GLB (2026-12-14)

Source: the Tripo/Meshy "Spicy Beef Noodle Soup" mesh Clint had open in Blender
(saved untouched as `noodle_bowl_ai_original.blend`).

| Step | Script | Result |
|---|---|---|
| Topology | `clean_mesh.py` | welded 1.5M-tri soup (305,614 open edges → 0, watertight), real size (bowl 19 cm), HIGH 400k / LOW 60k tris, UVs kept → `noodle_bowl_ai_clean.blend` |
| Textures | `make_maps.py` | from the colour atlas: albedo (black glaze lifted to real ceramic), roughness, subsurface, height, glTF ORM → `maps/` |
| Look-dev + render | `render_scene.py` | Cycles, Poly Haven studio_small_09 HDRI + softbox key, warm rim, black flags, cream sweep → `noodle_bowl_ai_lookdev.blend`, `render/` |
| Web GLB | `export_ai_glb.py` | 60k-tri LOW, normal map baked from HIGH, albedo + ORM + normal (2K JPEG), Draco → `noodle-bowl-ai.glb` (3.3 MB) |

Run any step: `Blender -b --factory-startup <blend> -P <script>` (always `--factory-startup`).
Deliverables: `deliverables/`.
