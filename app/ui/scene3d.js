// 3D preview of a two-seat desk and its LED strip (three.js, fully offline)
import * as THREE from 'three';
import { OrbitControls } from './vendor/three/addons/controls/OrbitControls.js';
import { RoundedBoxGeometry } from './vendor/three/addons/geometries/RoundedBoxGeometry.js';
import { EffectComposer } from './vendor/three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from './vendor/three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './vendor/three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from './vendor/three/addons/postprocessing/OutputPass.js';

export const LED_COUNT = 96;

const DESK = { w: 2.7, d: 0.72, h: 0.75, t: 0.035 };
const WALL_Z = -DESK.d / 2 - 0.012;  // desk pushed against the back wall

function mat(color, rough = 0.55, metal = 0, extra = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
}
function box(w, h, d, m, r = 0.01) {
  const g = r > 0 ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2, h / 2, d / 2)) : new THREE.BoxGeometry(w, h, d);
  const o = new THREE.Mesh(g, m); o.castShadow = o.receiveShadow = true; return o;
}

/* ---------- mobilier ---------- */
function monitor({ dark, curved, w, h }) {
  const g = new THREE.Group();
  const bodyM = mat(dark ? 0x1a1a1f : 0xf2f2f4, 0.4, 0.1);
  const screenM = new THREE.MeshStandardMaterial({ color: 0x050507, roughness: 0.12, metalness: 0.35 });  // screen off (glossy black)
  if (curved) {
    // cylinder arc centred in front of the screen: edges closer to the viewer (curved monitor)
    const Rr = 1.0, a = w / Rr;
    screenM.side = THREE.DoubleSide;
    const scr = new THREE.Mesh(new THREE.CylinderGeometry(Rr, Rr, h, 48, 1, true, Math.PI - a / 2, a), screenM);
    scr.position.z = Rr + 0.004;
    const backM = bodyM.clone(); backM.side = THREE.DoubleSide;
    const back = new THREE.Mesh(new THREE.CylinderGeometry(Rr + 0.012, Rr + 0.012, h + 0.024, 48, 1, true, Math.PI - a / 2 - 0.006, a + 0.012), backM);
    back.position.z = Rr + 0.004;
    g.add(scr, back);
  } else {
    const panel = box(w + 0.02, h + 0.02, 0.03, bodyM, 0.008); g.add(panel);
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(w, h), screenM); scr.position.z = 0.0155; g.add(scr);
  }
  const neck = box(0.05, 0.16, 0.03, bodyM, 0.005); neck.position.set(0, -h / 2 - 0.08, -0.03); g.add(neck);
  const foot = box(0.26, 0.012, 0.17, bodyM, 0.005); foot.position.set(0, -h / 2 - 0.16, 0.0); g.add(foot);
  g.userData.bottom = h / 2 + 0.166;
  return g;
}

function keyboard(dark) {
  const g = new THREE.Group();
  const b = box(0.44, 0.022, 0.14, mat(dark ? 0x2a2a30 : 0xf4f4f6, 0.5), 0.008); g.add(b);
  const keys = box(0.41, 0.008, 0.11, mat(dark ? 0x3a3a42 : 0xe6e6ea, 0.6), 0.003); keys.position.y = 0.014; g.add(keys);
  return g;
}
function mouse(dark) {
  const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.03, 0.05, 6, 12), mat(dark ? 0x18181c : 0xf4f4f6, 0.35));
  m.rotation.x = Math.PI / 2; m.scale.y = 1; m.scale.z = 0.55; return m;
}
function chair(dark) {
  const g = new THREE.Group();
  const c = mat(dark ? 0x2b2b31 : 0xf3f3f5, 0.7), base = mat(0x2a2a2e, 0.4, 0.4);
  const seat = box(0.52, 0.09, 0.5, c, 0.04); seat.position.y = 0.48; g.add(seat);
  const back = box(0.5, 0.62, 0.08, c, 0.05); back.position.set(0, 0.86, 0.24); back.rotation.x = -0.1; g.add(back);
  const head = box(0.32, 0.16, 0.08, c, 0.04); head.position.set(0, 1.25, 0.28); head.rotation.x = -0.12; g.add(head);
  for (const s of [-1, 1]) {
    const arm = box(0.06, 0.05, 0.3, c, 0.02); arm.position.set(s * 0.3, 0.68, 0.02); g.add(arm);
    const post = box(0.04, 0.2, 0.04, base, 0.01); post.position.set(s * 0.3, 0.56, 0.08); g.add(post);
  }
  const col = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.035, 0.36, 16), base); col.position.y = 0.25; g.add(col);
  for (let i = 0; i < 5; i++) {
    const a = i / 5 * Math.PI * 2, leg = box(0.32, 0.03, 0.04, base, 0.01);
    leg.position.set(Math.cos(a) * 0.16, 0.06, Math.sin(a) * 0.16); leg.rotation.y = -a; g.add(leg);
    const wh = new THREE.Mesh(new THREE.SphereGeometry(0.03, 12, 8), base); wh.position.set(Math.cos(a) * 0.31, 0.03, Math.sin(a) * 0.31); g.add(wh);
  }
  return g;
}
function tower(dark) {
  const g = new THREE.Group();
  const b = box(0.22, 0.46, 0.44, mat(dark ? 0x1d1d22 : 0xf1f1f3, 0.45, 0.1), 0.015); b.position.y = 0.23; g.add(b);
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 0.4), new THREE.MeshStandardMaterial({ color: 0x111116, roughness: 0.05, metalness: 0.2, transparent: true, opacity: 0.85 }));
  glass.rotation.y = Math.PI / 2; glass.position.set(0.111, 0.23, 0); g.add(glass);
  const ringM = new THREE.MeshBasicMaterial({ color: 0xff9be8 });
  for (const y of [0.33, 0.21]) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.008, 8, 32), ringM); r.rotation.y = Math.PI / 2; r.position.set(0.113, y, 0.13); g.add(r);
  }
  return g;
}

/* ---------- scene ---------- */
export function createScene(host) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x0b0b10, 5, 11);
  const cam = new THREE.PerspectiveCamera(38, 1, 0.05, 50);
  cam.position.set(-1.55, 2.45, 3.0);

  const controls = new OrbitControls(cam, renderer.domElement);
  controls.target.set(0.15, 0.8, -0.05); controls.enableDamping = true; controls.dampingFactor = 0.08;
  controls.minDistance = 1.6; controls.maxDistance = 4.2; controls.minPolarAngle = 0.35; controls.maxPolarAngle = 1.32;
  controls.minAzimuthAngle = -1.15; controls.maxAzimuthAngle = 0.55; controls.enablePan = false;  // stays in front of the desk, never goes through walls
  controls.autoRotate = false; controls.autoRotateSpeed = 0.6;

  // ambient light (dark room: the strip is the show)
  scene.add(new THREE.HemisphereLight(0xb8c0ff, 0x101014, 0.35));
  const key = new THREE.DirectionalLight(0xffffff, 0.55); key.position.set(2.5, 4, 3); key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024); key.shadow.camera.left = -3; key.shadow.camera.right = 3; key.shadow.camera.top = 3; key.shadow.camera.bottom = -3;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xdfe4ff, 0.35); fill.position.set(-3, 2.5, 2); scene.add(fill);

  // tiled floor
  const tc = document.createElement('canvas'); tc.width = tc.height = 256; const tx = tc.getContext('2d');
  tx.fillStyle = '#3a3b42'; tx.fillRect(0, 0, 256, 256); tx.strokeStyle = '#2a2b30'; tx.lineWidth = 6; tx.strokeRect(0, 0, 256, 256);
  const tTex = new THREE.CanvasTexture(tc); tTex.wrapS = tTex.wrapT = THREE.RepeatWrapping; tTex.repeat.set(10, 10); tTex.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.MeshStandardMaterial({ map: tTex, roughness: 0.85 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

  // walls: back + right side
  const wallM = mat(0xc9c9cd, 0.95);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(8, 3.2), wallM); wall.position.set(0, 1.6, WALL_Z); wall.receiveShadow = true; scene.add(wall);
  const side = new THREE.Mesh(new THREE.PlaneGeometry(5, 3.2), wallM); side.rotation.y = -Math.PI / 2; side.position.set(DESK.w / 2 + 0.012, 1.6, 2.5 + WALL_Z); side.receiveShadow = true; scene.add(side);  // side wall on the right, against the desk

  // desk
  const white = mat(0xf5f5f7, 0.5);
  const top = box(DESK.w, DESK.t, DESK.d, white, 0.012); top.position.set(0, DESK.h, 0); scene.add(top);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    const leg = box(0.05, DESK.h - DESK.t / 2, 0.05, white, 0.008); leg.position.set(sx * (DESK.w / 2 - 0.08), (DESK.h - DESK.t / 2) / 2, sz * (DESK.d / 2 - 0.07)); scene.add(leg);
  }
  const deskY = DESK.h + DESK.t / 2;

  // --- LEFT seat (dark) ---
  const L = -DESK.w / 4 - 0.05;
  const matD = box(0.95, 0.006, 0.42, mat(0x4a4a52, 0.95), 0.004); matD.position.set(L + 0.05, deskY + 0.003, 0.08); scene.add(matD);
  const mD = monitor({ dark: true, curved: false, w: 1.05, h: 0.45 }); mD.position.set(L, deskY + mD.userData.bottom, -0.18); scene.add(mD);
  const kD = keyboard(true); kD.position.set(L - 0.05, deskY + 0.017, 0.12); scene.add(kD);
  const muD = mouse(true); muD.position.set(L + 0.32, deskY + 0.02, 0.1); scene.add(muD);
  const cD = chair(true); cD.position.set(L, 0, 0.95); cD.rotation.y = 0.12; scene.add(cD);
  const tD = tower(true); tD.position.set(0, 0, -0.08); tD.rotation.y = -Math.PI / 2; scene.add(tD);

  // --- RIGHT seat (white) ---
  const R = DESK.w / 4 + 0.05;
  const matW = box(0.85, 0.006, 0.42, mat(0xe9e9ec, 0.9), 0.004); matW.position.set(R, deskY + 0.003, 0.08); scene.add(matW);
  const mW = monitor({ dark: false, curved: true, w: 0.68, h: 0.38 }); mW.position.set(R - 0.02, deskY + mW.userData.bottom, -0.16); scene.add(mW);
  const kW = keyboard(false); kW.position.set(R - 0.06, deskY + 0.017, 0.12); scene.add(kW);
  const muW = mouse(false); muW.position.set(R + 0.27, deskY + 0.02, 0.1); scene.add(muW);
  const cW = chair(false); cW.position.set(R - 0.05, 0, 0.98); cW.rotation.y = -0.2; scene.add(cW);
  const tW = tower(false); tW.position.set(R + 0.5, 0, 0.0); scene.add(tW);

  /* ---------- LED strip (hidden under the back edge of the desk, lights the wall) ---------- */
  // path: starts at the front-right corner -> right edge -> back edge to the left end
  const yS = DESK.h - DESK.t / 2 - 0.006;
  const xR = DESK.w / 2 - 0.004, xL = -DESK.w / 2 + 0.01, zB = -DESK.d / 2 + 0.004;
  const p = (x, y, z) => new THREE.Vector3(x, y, z);
  const path = new THREE.CurvePath();
  path.add(new THREE.LineCurve3(p(xR, yS, DESK.d / 2 - 0.03), p(xR, yS, zB + 0.03)));
  path.add(new THREE.QuadraticBezierCurve3(p(xR, yS, zB + 0.03), p(xR, yS, zB), p(xR - 0.03, yS, zB)));
  path.add(new THREE.LineCurve3(p(xR - 0.03, yS, zB), p(xL, yS, zB)));
  const pathLen = path.getLength();

  // wall wash: light comes from behind the edge and fades upwards (additive shader)
  const washVS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }';
  const washFS = `uniform vec3 uColor; uniform float uUp; varying vec2 vUv;
    void main(){
      float y = uUp > 0.5 ? vUv.y : 1.0 - vUv.y;          // 0 = at the desk edge
      float a = pow(1.0 - y, 2.6) * 0.75 + exp(-y * 22.0) * 0.55;
      float fx = exp(-pow((vUv.x - 0.5) / 0.30, 2.0));
      gl_FragColor = vec4(uColor * a * fx, 1.0);
    }`;
  const SEG = 44, washes = [];
  const addWash = (pt, side, up, w, h, gain) => {
    const m = new THREE.ShaderMaterial({ uniforms: { uColor: { value: new THREE.Color(0) }, uUp: { value: up ? 1 : 0 } }, vertexShader: washVS, fragmentShader: washFS,
      transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false });
    const pl = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
    const y0 = DESK.h - DESK.t / 2;                          // ligne du rebord
    const yc = up ? y0 + h / 2 : y0 - h / 2;
    if (side) { pl.rotation.y = -Math.PI / 2; pl.position.set(DESK.w / 2 + 0.010, yc, pt.z); }
    else pl.position.set(pt.x, yc, WALL_Z + 0.002);
    scene.add(pl); return { m, gain };
  };
  for (let k = 0; k < SEG; k++) {
    const u = (k + 0.5) / SEG, pt = path.getPointAt(u), tg = path.getTangentAt(u);
    const side = Math.abs(tg.z) > Math.abs(tg.x), w = pathLen / SEG * 4.0;
    washes.push({ u, ...addWash(pt, side, true, w, 1.25, 0.6) });   // vers le haut
    washes.push({ u, ...addWash(pt, side, false, w, 0.5, 0.22) });  // a little downwards, under the desk
  }
  // real light (slightly lights the desk, monitors and floor)
  const GLOWS = 7, glows = [];
  for (let k = 0; k < GLOWS; k++) {
    const l = new THREE.PointLight(0xffffff, 0, 1.4, 1.8);
    const pt = path.getPointAt((k + 0.5) / GLOWS); l.position.set(pt.x, pt.y - 0.04, Math.min(pt.z, zB) - 0.005);
    scene.add(l); glows.push(l);
  }

  // everything goes into one group so the whole room can be mirrored (left/right swap)
  const world = new THREE.Group();
  while (scene.children.length) world.add(scene.children[0]);
  scene.add(world);
  let reversed = false;

  // post-processing: bloom for the neon look
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, cam));
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.35, 0.4, 0.85);
  composer.addPass(bloom); composer.addPass(new OutputPass());

  function resize() {
    const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return;
    renderer.setSize(w, h, false); composer.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(host); resize();

  const tmp = new THREE.Color();
  let colors = new Array(LED_COUNT).fill([0, 0, 0]);
  function setLeds(arr) { colors = reversed ? arr.slice().reverse() : arr; }

  let visible = true;
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });
  function frame() {
    requestAnimationFrame(frame);
    if (!visible) return;
    for (const w of washes) {
      const c = colors[Math.min(LED_COUNT - 1, Math.round(w.u * (LED_COUNT - 1)))] || [0, 0, 0];
      w.m.uniforms.uColor.value.setRGB(c[0] / 255 * w.gain, c[1] / 255 * w.gain, c[2] / 255 * w.gain, THREE.SRGBColorSpace);
    }
    const per = LED_COUNT / GLOWS;
    for (let k = 0; k < GLOWS; k++) {
      let r = 0, g = 0, b = 0;
      for (let i = Math.floor(k * per); i < Math.floor((k + 1) * per); i++) { const c = colors[i] || [0, 0, 0]; r += c[0]; g += c[1]; b += c[2]; }
      const n = per * 255; tmp.setRGB(r / n, g / n, b / n, THREE.SRGBColorSpace);
      const lum = (r + g + b) / (n * 3);
      glows[k].color.copy(tmp); glows[k].intensity = 0.35 * Math.min(1, lum * 1.5);
    }
    controls.update();
    composer.render();
  }
  frame();

  return {
    setLeds,
    setAutoRotate(v) { controls.autoRotate = v; },
    setLayout({ mirror = false, reverse = false } = {}) {
      world.scale.x = mirror ? -1 : 1; reversed = reverse;
      controls.minAzimuthAngle = mirror ? -0.55 : -1.15; controls.maxAzimuthAngle = mirror ? 1.15 : 0.55;
      this.resetView();
    },
    resetView() { const m = world.scale.x < 0 ? -1 : 1; cam.position.set(-1.55 * m, 2.45, 3.0); controls.target.set(0.15 * m, 0.8, -0.05); },
  };
}
