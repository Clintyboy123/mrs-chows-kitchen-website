# Archived 2026-12-14: live 3D GLB noodle bowl (v2.7)

Replaced the same day by the depth-photo hero (`assets/js/noodle-photo.js`, v2.8) after Clint
sent a photographic reference ("this is what i want").

Contents: `noodle-3d.js` (three.js player: baked Cycles light + live gloss), the Draco GLB and
512 px studio HDRI, and its two poster images. Source scene: `_source/noodle-bowl/`
(`noodle_bowl.py` → `export_glb.py`).

To restore: move `noodle-3d.js` back to `mrs-chows-kitchen-website/assets/js/`, `models/` to
`assets/models/`, the posters to `assets/img/noodles/`; in index.html load `noodle-3d.js`
instead of `noodle-photo.js`, point the poster at `poster-*.webp` and set
`data-anchor="0.456,0.49,0.17,0.63"` on `[data-noodle-seq]`.
