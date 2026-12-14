/* =========================================================================
   Hero noodle bowl, live 3D (three.js r170, vendored in assets/vendor/three).

   The physically settled Blender scene, exported as a Draco GLB with the
   Cycles colour and contact shading baked into its vertices. Here each part
   gets its real surface back: glazed porcelain with a gold rim, wet noodles,
   glossy char siu, lacquered chopsticks, and a clear, amber broth you can see
   the noodles through. Lit by the same Poly Haven studio HDRI as the render.

   motion.js still owns where the bowl sits, the desktop pin and the zoom; it
   calls box.__gl(p) with the scroll progress (0 → 1) and this turns the bowl.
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

// Same camera and turn as the Blender scene (Blender Z-up → glTF Y-up: (x, y, z) → (x, z, −y)).
const CAM = new THREE.Vector3(0.03, 0.47, 0.74);           // Blender (0.03, −0.74, 0.47): ~30° above the table
const AIM = new THREE.Vector3(0.02, 0.045, 0.0);
const FOV = 2 * Math.atan(18 / 78) * 180 / Math.PI;           // 78 mm lens on a 36 mm square frame
const PIVOT = new THREE.Vector3(0.02, 0.05, 0.0);          // the bowl's own centre
const TURN = { x: [-8, 16], y: [-5, 6], z: [-32, 38] };       // degrees, Blender rig axes

function lerp(a, b, t) { return a + (b - a) * t; }
function deg(d) { return d * Math.PI / 180; }

function slow() {
  const c = navigator.connection;
  // Data Saver or a 2G link: poster only. (3G is not excluded: browsers report it on fast Wi-Fi too,
  // and the model only loads once the page is idle.)
  return !!(c && (c.saveData || /(^|-)2g$/.test(c.effectiveType || '')));
}

// Baked diffuse + live specular. The GLB carries the Cycles lighting per vertex (COLOR_0 → "color")
// and the plain surface colour (COLOR_1 → "color_1"). Here the baked light is shown as it was
// rendered, and only the gloss (glaze, clear coat, gold) is lit live, so reflections slide over
// the surfaces as the bowl turns.
const BAKE = 1.0;                                             // exposure of the baked light
function baked(m, gold) {
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec3 color;
        attribute vec3 color_1;
        varying vec3 vChowLight;
        varying vec3 vChowBase;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vChowLight = color;
        vChowBase = color_1;`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
        varying vec3 vChowLight;
        varying vec3 vChowBase;
        float chowGoldMask(vec3 c) {
          // gold leaf is bright and warm (Blender base 0.78, 0.55, 0.24); lacquer and glaze never are
          return ${gold ? '1.0' : '0.0'} * smoothstep(0.30, 0.38, (c.g - c.b) / max(c.r, 1e-3)) * smoothstep(0.30, 0.45, c.r);
        }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        float chowGold = chowGoldMask(vChowBase);
        diffuseColor.rgb = vChowBase * chowGold;              // dielectrics: no live diffuse (it is baked)`)
      .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
        metalnessFactor = mix(metalnessFactor, 1.0, chowGold);`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
        roughnessFactor = mix(roughnessFactor, 0.3, chowGold);`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += vChowLight * ${BAKE.toFixed(3)} * (1.0 - chowGold)
                               + vChowBase * 0.55 * chowGold;      // gilt keeps its warmth between glints`);
  };
  return m;
}

function surface(name) {
  const role = name.split(/[_.]/)[0];
  // the baked light already holds the soft studio fill; live reflections only add the crisp glints
  const p = { color: 0xffffff, roughness: 0.4, metalness: 0, envMapIntensity: 0.35, specularIntensity: 0.6 };
  switch (role) {
    case 'Bowl':      Object.assign(p, { roughness: 0.12, clearcoat: 0.35, clearcoatRoughness: 0.04 }); break;
    case 'Noodles':   Object.assign(p, { roughness: 0.3, clearcoat: 0.6, clearcoatRoughness: 0.15 }); break;
    case 'Egg':       Object.assign(p, name.includes('Yolk')
                        ? { roughness: 0.12, clearcoat: 1, clearcoatRoughness: 0.03 }
                        : { roughness: 0.26, clearcoat: 0.5, clearcoatRoughness: 0.12 }); break;
    case 'CharSiu':   Object.assign(p, { roughness: 0.34, clearcoat: 0.8, clearcoatRoughness: 0.1 }); break;
    case 'BokChoy':   Object.assign(p, { roughness: 0.32, clearcoat: 0.45, clearcoatRoughness: 0.15 }); break;
    case 'Onion':     Object.assign(p, { roughness: 0.34, clearcoat: 0.4, clearcoatRoughness: 0.2 }); break;
    case 'Chopstick': Object.assign(p, { roughness: 0.22, clearcoat: 0.4, clearcoatRoughness: 0.06 }); break;
    case 'Broth':     return new THREE.MeshPhysicalMaterial({
                        color: 0xffffff, roughness: 0.03, metalness: 0, transmission: 1, ior: 1.335,
                        thickness: 0.02, attenuationColor: new THREE.Color(0.82, 0.52, 0.2), attenuationDistance: 0.035,
                        specularIntensity: 1, envMapIntensity: 1.1 });
  }
  return baked(new THREE.MeshPhysicalMaterial(p), role === 'Bowl' || role === 'Chopstick');
}

async function start() {
  const canvas = box.querySelector('.noodle-canvas');
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;             // keeps the glaze red; three's AgX has no "Medium High Contrast" look
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.01, 10);
  camera.position.copy(CAM);
  camera.lookAt(AIM);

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
  hdr.dispose(); pmrem.dispose(); draco.dispose();

  // Softbox key from upper left, as in the Blender scene: gives the glaze its long highlight.
  const key = new THREE.DirectionalLight(0xfff1e0, 0.9);
  key.position.set(-0.42, 0.58, -0.46);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xffe2c0, 0.4);
  rim.position.set(0.5, 0.35, -0.6);
  scene.add(rim);

  // Rig: everything turns about the same pivot as the render.
  const rig = new THREE.Group();
  rig.position.copy(PIVOT);
  scene.add(rig);
  const model = gltf.scene;
  model.position.sub(PIVOT);
  rig.add(model);
  const broth = [];
  model.traverse((o) => {
    if (!o.isMesh) return;
    const name = o.name || (o.parent && o.parent.name) || '';
    o.material = surface(name);
    if (name.startsWith('Broth')) { o.renderOrder = 2; broth.push(o); }
  });

  // Blender rig rotation, Euler XYZ about Blender axes (X, Y, Z) = glTF (X, −Z, Y).
  const qx = new THREE.Quaternion(), qy = new THREE.Quaternion(), qz = new THREE.Quaternion();
  const AX = new THREE.Vector3(1, 0, 0), AY = new THREE.Vector3(0, 0, -1), AZ = new THREE.Vector3(0, 1, 0);
  let p = 0, dirty = true, size = [0, 0];
  function pose(t) {
    qx.setFromAxisAngle(AX, deg(lerp(TURN.x[0], TURN.x[1], t)));
    qy.setFromAxisAngle(AY, deg(lerp(TURN.y[0], TURN.y[1], t)));
    qz.setFromAxisAngle(AZ, deg(lerp(TURN.z[0], TURN.z[1], t)));
    rig.quaternion.copy(qz).multiply(qy).multiply(qx);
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
