# Archived 2026-12-14: live GLB of the cleaned AI beef noodle bowl (v2.9.1)

Clint: "it looks shit. rather remove it and just give me cut out image of the bowl that floats
on the hero page". Replaced by the static Magnific cut-out (v2.10.0), no three.js on the page.

Contents: `noodle-3d.js` (three.js player), `models/` (Draco GLB + 512 px HDRI), the posters.
Source pipeline: `_source/noodle-bowl/ai-mesh/` (README there).

To restore: move the files back under `mrs-chows-kitchen-website/assets/`, put back in index.html
the importmap `{"imports":{"three":"./assets/vendor/three/three.module.min.js"}}`, the module
script `assets/js/noodle-3d.js`, `<canvas class="noodle-canvas" aria-hidden="true">` inside
`[data-noodle-seq]`, poster `assets/img/noodles/poster-*.webp`, `data-anchor="0.463,0.660,0.498,0.932"`.
