/* =========================================================================
   Hero noodle bowl, "depth photo" (three.js r170, vendored in assets/vendor/three).

   A cut-out photograph of the bowl, laid on a finely divided plane and pushed into
   relief by its depth map (white = near). Turning that relief a few degrees as you
   scroll gives real parallax: the chopsticks and front rim move against the back of
   the bowl, so it reads as a solid object while every pixel stays photographic.

   motion.js still owns placement, the desktop pin and the zoom; it calls box.__gl(p)
   with the scroll progress (0 → 1). Renders only when the progress changes.
   Falls back to the plain photo (the <img> poster) without WebGL, on Data Saver/2G
   or with reduced motion.
   ========================================================================= */
import * as THREE from 'three';

const box = document.querySelector('[data-noodle-seq]');
const ROOT = new URL('../', import.meta.url).href;          // …/assets/
const V = (box && box.getAttribute('data-v')) || '';
const q = V ? '?v=' + V : '';
const PHOTO = ROOT + 'img/bowl/bowl-photo.webp' + q;
const DEPTH = ROOT + 'img/bowl/bowl-depth.webp' + q;

const RELIEF = 0.16;                 // depth of the relief, as a share of the photo's width
const TURN_Y = [-7, 7];              // degrees, left → right as you scroll
const TILT_X = [-2, 5];              // degrees, tips towards you as you scroll
const FOV = 18;                      // long lens: little perspective distortion, like the photo

function lerp(a, b, t) { return a + (b - a) * t; }
function slow() {
  const c = navigator.connection;
  return !!(c && (c.saveData || /(^|-)2g$/.test(c.effectiveType || '')));
}

const VERT = /* glsl */`
  uniform sampler2D uDepth;
  uniform float uRelief;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    float d = texture2D(uDepth, uv).r;
    vec3 p = position + vec3(0.0, 0.0, (d - 0.5) * uRelief);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  }`;
const FRAG = /* glsl */`
  uniform sampler2D uPhoto;
  varying vec2 vUv;
  void main() {
    vec4 c = texture2D(uPhoto, vUv);
    if (c.a < 0.004) discard;
    gl_FragColor = vec4(c.rgb * c.a, c.a);          // premultiplied: clean edge on the transparent canvas
    #include <colorspace_fragment>
  }`;

async function start() {
  const canvas = box.querySelector('.noodle-canvas');
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, premultipliedAlpha: true });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const loader = new THREE.TextureLoader();
  const [photo, depth] = await Promise.all([loader.loadAsync(PHOTO), loader.loadAsync(DEPTH)]);
  photo.colorSpace = THREE.SRGBColorSpace;
  photo.anisotropy = renderer.capabilities.getMaxAnisotropy();
  photo.generateMipmaps = true;
  depth.colorSpace = THREE.NoColorSpace;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.1, 20);
  const dist = 0.5 / Math.tan(THREE.MathUtils.degToRad(FOV / 2));   // the photo exactly fills the square at rest
  camera.position.set(0, 0, dist);

  const mat = new THREE.ShaderMaterial({
    uniforms: { uPhoto: { value: photo }, uDepth: { value: depth }, uRelief: { value: RELIEF } },
    vertexShader: VERT, fragmentShader: FRAG,
    transparent: true, depthWrite: true, premultipliedAlpha: true,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1, 256, 256), mat);
  scene.add(mesh);

  let p = typeof box.__glP === 'number' ? box.__glP : 0, dirty = true, size = [0, 0], raf = 0;
  function pose(t) {
    mesh.rotation.y = THREE.MathUtils.degToRad(lerp(TURN_Y[0], TURN_Y[1], t));
    mesh.rotation.x = THREE.MathUtils.degToRad(lerp(TILT_X[0], TILT_X[1], t));
  }
  function fit() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h || (w === size[0] && h === size[1])) return;
    size = [w, h];
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, Math.min(w, h) < 700 ? 1.5 : 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    dirty = true;
  }
  function frame() {
    fit();
    if (!dirty) return;
    pose(p);
    renderer.render(scene, camera);
    dirty = false;
  }
  function request() { if (!raf) raf = requestAnimationFrame(() => { raf = 0; frame(); }); }

  box.__gl = (t) => { if (t !== p) { p = t; dirty = true; request(); } };
  new ResizeObserver(request).observe(box);
  fit(); pose(p); renderer.render(scene, camera);
  box.classList.add('is-live', 'is-gl');
}

if (box && !window.matchMedia('(prefers-reduced-motion: reduce)').matches && !slow()) {
  if (document.createElement('canvas').getContext('webgl2')) {
    const go = () => start().catch((e) => {
      console.warn('[noodle-photo] staying on the photo:', e && e.message);
      box.classList.remove('is-live', 'is-gl');
    });
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 200));
    if (document.readyState === 'complete') idle(go, { timeout: 1200 });
    else window.addEventListener('load', () => idle(go, { timeout: 1200 }), { once: true });
  }
}
