# Archived 2026-12-14: depth-photo hero bowl (v2.8)

Replaced the same day by the live GLB of the cleaned AI bowl (`assets/js/noodle-3d.js`, v2.9),
after Clint: "yes put the glb on the website".

Contents: `noodle-photo.js` (cut-out photo on a depth-displaced plane, ±7° turn on scroll).
Its images (`assets/img/bowl/`, Magnific cut-out of the Space's Spicy Beef Noodle Soup
image, 720 px) stay in the site folder, gitignored; prep script `_source/noodle-bowl/photo/prep_photo.py`.

To restore: move `noodle-photo.js` back to `assets/js/`, load it instead of `noodle-3d.js` in
index.html, point the poster at `assets/img/bowl/bowl-photo*.webp` and set
`data-anchor="0.50,0.58,0.58,0.89"` on `[data-noodle-seq]`.
