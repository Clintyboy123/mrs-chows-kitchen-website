# Archived 2026-12-14: "facts" row in Our Story ([YEAR] · 100+ · Daily)

Clint: "remove this". Removed from the homepage and the admin template. The CSS (`.facts`, `.fact-n`, `.fact-l` in style.css) is left in place, unused.
To restore: paste each snippet back right after the second `<p class="lede">` in the story section.

## mrs-chows-kitchen-website/index.html

```html
<div class="facts"><div><div class="fact-n">[YEAR]</div><div class="label fact-l">The year we<br>first opened</div></div><div><div class="fact-n">100+</div><div class="label fact-l">Dishes on<br>our menu</div></div><div><div class="fact-n">Daily</div><div class="label fact-l">Fresh prep,<br>every morning</div></div></div>
```

## mrs-chows-kitchen-website/admin/template.php

```html
<div class="facts"><div><div class="fact-n"><?= e(f($s, 'year')) ?></div><div class="label fact-l">The year we<br>first opened</div></div><div><div class="fact-n"><?= e(dish_count_text($s)) ?>+</div><div class="label fact-l">Dishes on<br>our menu</div></div><div><div class="fact-n">Daily</div><div class="label fact-l">Fresh prep,<br>every morning</div></div></div>
```
