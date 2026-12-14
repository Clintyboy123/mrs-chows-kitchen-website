/* =========================================================================
   Hero noodle bowl, live 3D (three.js r170, vendored in assets/vendor/three).

   The beef noodle soup model: an AI-generated mesh cleaned in Blender (welded,
   watertight, 60k triangles), with PBR maps made from its colour texture
   (black glaze, wet broth and beef, satin noodles, wood chopsticks) and a
   normal map baked from the 400k render mesh. Lit like the Cycles render:
   the Poly Haven studio HDRI, a softbox key from the front left and a warm rim.

   motion.js owns where the bowl sits, the desktop pin and the zoom; it calls
   box.__gl(p) with the scroll progress (0 → 1) and this turns the bowl.
   Renders only when something changed. Falls back to the poster image when
   WebGL, the model or the network is not up to it.
   ========================================================================= */
import * as THREE from 'three';
import { GLTFLoader } from '../vendor/three/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from '../vendor/three/jsm/loaders/DRACOLoader.js';
import { RGBELoader } from '../vendor/three/jsm/loaders/RGBELoader.js';

const box = document.querySelector('[data-noodle-seq]');
const ROOT = new URL('../', import.meta.url).href;          // …/assets/
const V = (box && box.getAttribute('data-v')) || '';
const MODEL = ROOT + 'models/noodle-bowl.glb' + (V ? '?v=' + V : '');
const HDRI = ROOT + 'models/studio_small_09_512.hdr' + (V ? '?v=' + V : '');

const FOV = 2 * Math.atan(18 / 85) * 180 / Math.PI;           // 85 mm on a 36 mm square frame, as rendered
const ELEV = 30;                                              // degrees above the table, as rendered
const FILL = 1.45;                                            // framing: >1 because the sphere is mostly empty around the sticks
// Scroll turn, degrees: a slow quarter-turn about the bowl's own axis with a slight tip towards you.
const TURN = { spin: [-26, 30], tip: [-4, 9], roll: [-3, 3] };

function lerp(a, b, t) { return a + (b - a) * t; }
function deg(d) { return d * Math.PI / 180; }

function slow() {
  const c = navigator.connection;
  // Data Saver or a 2G link: poster only. (3G is not excluded: browsers report it on fast Wi-Fi too,
  // and the model only loads once the page is idle.)
  return !!(c && (c.saveData || /(^|-)2g$/.test(c.effectiveType || '')));
}

async function start() {
  const canvas = box.querySelector('.noodle-canvas');
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;             // keeps the broth's red; AgX here washes it out
  renderer.toneMappingExposure = 1.2;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.01, 10);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const draco = new DRACOLoader().setDecoderPath(ROOT + 'vendor/three/draco/');
  const gltfLoader = new GLTFLoader().setDRACOLoader(draco);
  const [hdr, gltf] = await Promise.all([
    new RGBELoader().loadAsync(HDRI),
    gltfLoader.loadAsync(MODEL),
  ]);
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  scene.environment = pmrem.fromEquirectangular(hdr).texture;
  scene.environmentRotation.y = deg(110);                       // HDRI turned as in Blender
  scene.environmentIntensity = 0.9;
  hdr.dispose(); pmrem.dispose(); draco.dispose();

  // Softbox key front-left and a warm rim back-right (Blender positions, Z-up → Y-up).
  const key = new THREE.DirectionalLight(0xfff4e8, 3.0);
  key.position.set(-0.45, 0.55, 0.35);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xffd9ad, 1.8);
  rim.position.set(0.40, 0.30, -0.45);
  scene.add(rim);

  // Rig turns about the bowl's own centre.
  const model = gltf.scene;
  const bounds = new THREE.Box3().setFromObject(model);
  const sphere = bounds.getBoundingSphere(new THREE.Sphere());
  const rig = new THREE.Group();
  rig.position.copy(sphere.center);
  model.position.sub(sphere.center);
  rig.add(model);
  scene.add(rig);
  model.traverse((o) => {
    if (!o.isMesh) return;
    const m = o.material;
    m.side = THREE.FrontSide;                                   // the mesh is watertight now
    if (m.normalMap) m.normalScale.set(0.8, 0.8);
    m.envMapIntensity = 1;
  });

  // Camera: 30° above the table, in front of the bowl (Blender −Y = glTF +Z), framing the sphere.
  const dist = sphere.radius / Math.sin(deg(FOV / 2)) / FILL;
  camera.position.set(0, Math.sin(deg(ELEV)), Math.cos(deg(ELEV))).multiplyScalar(dist).add(sphere.center);
  camera.lookAt(sphere.center);

  let p = 0, dirty = true, size = [0, 0];
  function pose(t) {
    rig.rotation.set(deg(lerp(TURN.tip[0], TURN.tip[1], t)), deg(lerp(TURN.spin[0], TURN.spin[1], t)),
                     deg(lerp(TURN.roll[0], TURN.roll[1], t)), 'YXZ');
  }
  function fit() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h || (w === size[0] && h === size[1])) return;
    size = [w, h];
    const small = Math.min(w, h) < 700;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, small ? 1.5 : 1.75));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    dirty = true;
  }
  function frame() {
    fit();
    if (dirty) {
      pose(p);
      renderer.render(scene, camera);
      dirty = false;
    }
  }
  let raf = 0;
  function request() { if (!raf) raf = requestAnimationFrame(() => { raf = 0; frame(); }); }

  box.__gl = (t) => { if (t !== p) { p = t; dirty = true; request(); } };
  if (typeof box.__glP === 'number') p = box.__glP;
  new ResizeObserver(request).observe(box);

  // First frame: compile everything off-screen, then show it in place of the poster.
  fit();
  await renderer.compileAsync(scene, camera);
  pose(p);
  renderer.render(scene, camera);
  box.classList.add('is-live', 'is-gl');

  // Build tool only (?poster-shot): renders the start pose at a set size for the poster image.
  if (/[?&]poster-shot/.test(location.search)) {
    window.__noodlePoster = (px) => {
      renderer.setPixelRatio(1); renderer.setSize(px, px, false);
      camera.aspect = 1; camera.updateProjectionMatrix();
      pose(0); renderer.render(scene, camera);
      return canvas.toDataURL('image/png');
    };
  }
}

if (box && !window.matchMedia('(prefers-reduced-motion: reduce)').matches && !slow()) {
  const test = document.createElement('canvas');
  if (test.getContext('webgl2')) {
    const go = () => start().catch((e) => {
      console.warn('[noodle-3d] staying on the poster:', e && e.message);
      box.classList.remove('is-live', 'is-gl');
    });
    // Lazy: let the page paint and settle first.
    const idle = window.requestIdleCallback || ((f) => setTimeout(f, 200));
    if (document.readyState === 'complete') idle(go, { timeout: 1500 });
    else window.addEventListener('load', () => idle(go, { timeout: 1500 }), { once: true });
  }
}
