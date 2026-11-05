// Renderer, procedural studio, post pipeline and frame loop. Lazy-loaded after first paint.
import * as THREE from 'three';
import { buildDeck, updateStack, ringSlip, drumLevel, headRate, F } from './deck.js';
import { poseAt } from './film.js';

const VERT = 'varying vec2 vUv; void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }';

/* ---------- the studio: an HDR room of soft boxes, built on the spot ---------- */
function buildStudio(renderer) {
  const room = new THREE.Scene();
  room.background = new THREE.Color(0, 0, 0);
  const box = (w, h, pos, look, I, feather = 0.18) => {
    const m = new THREE.ShaderMaterial({
      side: THREE.DoubleSide,
      uniforms: { I: { value: I }, F: { value: feather } },
      vertexShader: 'varying vec2 vP; void main(){ vP = uv * 2.0 - 1.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'varying vec2 vP; uniform float I, F; void main(){ vec2 a = smoothstep(vec2(1.0), vec2(1.0 - F), abs(vP)); gl_FragColor = vec4(vec3(I) * a.x * a.y, 1.0); }',
    });
    const q = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
    q.position.set(...pos);
    q.lookAt(...look);
    room.add(q);
  };
  // A vast overhead silk, dim: this is the gradient that rolls across the obsidian.
  box(15, 9, [0, 12, -3], [0, 0, 0], 0.55, 0.8);
  // Two tall strips: long hard highlights on chamfers and metal.
  box(0.7, 14, [-11, 3, 3], [0, 0.5, 0], 26, 0.25);
  box(0.4, 12, [10, 2.5, -5], [0, 0.5, 0], 34, 0.25);
  // A low horizon line behind: the rim that draws the silhouette.
  box(26, 0.5, [0, 1.1, -13], [0, 0.5, 0], 13, 0.3);
  // Front-low fill, faint.
  box(16, 1.4, [0, 2.4, 13], [0, 0.5, 0], 0.7, 0.6);
  const pm = new THREE.PMREMGenerator(renderer);
  const rt = pm.fromScene(room, 0, 0.1, 60, { size: 512 });
  pm.dispose();
  return rt.texture;
}

/* ---------- post ---------- */
const DOF = /* glsl */ `
  varying vec2 vUv;
  uniform sampler2D tC, tD;
  uniform vec2 uPx;
  uniform float uFocus, uAp, uNear, uFar, uMax;
  const float GOLD = 2.39996323;
  float dist(vec2 uv) { float d = texture2D(tD, uv).x; return uNear * uFar / (uFar - d * (uFar - uNear)); }
  float coc(float z) { return clamp(abs(1.0 / uFocus - 1.0 / z) * uAp, 0.0, uMax); }
  void main() {
    float cz = dist(vUv);
    float cs = coc(cz);
    vec3 col = min(texture2D(tC, vUv).rgb, vec3(24.0));
    float tot = 1.0;
    float rad = RAD;
    float ang = 0.0;
    for (int i = 0; i < TAPS; i++) {
      if (rad > uMax) break;
      ang += GOLD;
      vec2 tc = vUv + vec2(cos(ang), sin(ang)) * uPx * rad;
      vec3 sc = min(texture2D(tC, tc).rgb, vec3(24.0));
      float sz = dist(tc);
      float ss = coc(sz);
      if (sz > cz) ss = clamp(ss, 0.0, cs * 2.0);
      float m = smoothstep(rad - 0.5, rad + 0.5, ss);
      col += mix(col / tot, sc, m);
      tot += 1.0;
      rad += RAD / rad;
    }
    gl_FragColor = vec4(col / tot, cs / uMax);
  }
`;

const DOWN = /* glsl */ `
  varying vec2 vUv; uniform sampler2D t; uniform vec2 uPx; uniform float uClamp;
  vec3 s(vec2 o){ return min(texture2D(t, vUv + o * uPx).rgb, vec3(uClamp)); }
  void main(){
    vec3 c = s(vec2(0.0))*0.125;
    c += (s(vec2(-2,-2))+s(vec2(2,-2))+s(vec2(-2,2))+s(vec2(2,2)))*0.03125;
    c += (s(vec2(-2,0))+s(vec2(2,0))+s(vec2(0,-2))+s(vec2(0,2)))*0.0625;
    c += (s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1)))*0.125;
    gl_FragColor = vec4(c, 1.0);
  }
`;

const UP = /* glsl */ `
  varying vec2 vUv; uniform sampler2D t; uniform vec2 uPx;
  vec3 s(vec2 o){ return texture2D(t, vUv + o * uPx).rgb; }
  void main(){
    vec3 c = s(vec2(0.0))*0.25;
    c += (s(vec2(-1,0))+s(vec2(1,0))+s(vec2(0,-1))+s(vec2(0,1)))*0.125;
    c += (s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1)))*0.0625;
    gl_FragColor = vec4(c * 0.8, 1.0);
  }
`;

const FINAL = /* glsl */ `
  varying vec2 vUv;
  uniform sampler2D tC, tDof, tD, tB;
  uniform float uDof, uBloom, uEx, uSeed, uFocus, uAp, uNear, uFar, uMax, uLift, uAspect, uClrA;
  uniform vec4 uClr;
  uniform vec2 uRes;
  vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0); }
  float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  void main(){
    vec3 c = texture2D(tC, vUv).rgb;
    if (uDof > 0.5) {
      float d = texture2D(tD, vUv).x;
      float z = uNear * uFar / (uFar - d * (uFar - uNear));
      float cs = clamp(abs(1.0 / uFocus - 1.0 / z) * uAp, 0.0, uMax);
      vec4 b = texture2D(tDof, vUv);
      c = mix(c, b.rgb, smoothstep(0.5, 2.0, max(cs, b.a * uMax * 0.7)));
    }
    c += texture2D(tB, vUv).rgb * uBloom;
    c *= uEx;
    // The light falls away behind the type, from its measured box, and a little under the header always.
    vec2 sp = vec2(vUv.x, 1.0 - vUv.y);
    vec2 out2 = max(uClr.xy - sp, sp - uClr.zw) * vec2(uAspect, 1.0);
    float away = smoothstep(0.0, 0.14, length(max(out2, vec2(0.0))));
    c *= mix(1.0, away, uClrA) * smoothstep(0.075, 0.17, sp.y);
    vec2 q = (vUv - 0.5) * vec2(min(uAspect, 1.0), 1.0);
    c *= 1.0 - 0.28 * smoothstep(0.34, 1.0, dot(q, q) * 2.2);
    c = aces(c);
    c = pow(c, vec3(1.0 / 2.2));
    // Near-black ground from the brand, and enough grain that the darks never band.
    vec3 base = vec3(0.0431, 0.0431, 0.0471);
    c = base + c * (1.0 - base);
    float g = hash(gl_FragCoord.xy + uSeed) + hash(gl_FragCoord.xy * 1.3 + uSeed + 7.0) - 1.0;
    c += g * 1.7 / 255.0;
    gl_FragColor = vec4(c, 1.0);
  }
`;

class Post {
  constructor(renderer, q) {
    this.r = renderer;
    this.tri = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)));
    this.tri.frustumCulled = false;
    this.cam = new THREE.Camera();
    this.scene = new THREE.Scene();
    this.scene.add(this.tri);
    const mat = (frag, uniforms, defines = {}) => new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: frag, uniforms, defines, depthTest: false, depthWrite: false });
    this.mDof = mat(DOF, { tC: { value: null }, tD: { value: null }, uPx: { value: new THREE.Vector2() }, uFocus: { value: 1 }, uAp: { value: 0 }, uNear: { value: 0.1 }, uFar: { value: 100 }, uMax: { value: 12 } }, { RAD: q.dofRad.toFixed(2), TAPS: q.dofTaps });
    this.mDown = mat(DOWN, { t: { value: null }, uPx: { value: new THREE.Vector2() }, uClamp: { value: 1000 } });
    this.mUp = mat(UP, { t: { value: null }, uPx: { value: new THREE.Vector2() } });
    this.mUp.blending = THREE.CustomBlending;
    this.mUp.blendSrc = THREE.OneFactor;
    this.mUp.blendDst = THREE.OneFactor;
    this.mFinal = mat(FINAL, { tC: { value: null }, tDof: { value: null }, tD: { value: null }, tB: { value: null }, uDof: { value: 0 }, uBloom: { value: 0.05 }, uEx: { value: 1 }, uSeed: { value: 0 }, uFocus: { value: 1 }, uAp: { value: 0 }, uNear: { value: 0.1 }, uFar: { value: 100 }, uMax: { value: 12 }, uLift: { value: 0 }, uAspect: { value: 1 }, uRes: { value: new THREE.Vector2() }, uClr: { value: new THREE.Vector4() }, uClrA: { value: 0 } });
    this.samples = q.msaa;
    this.w = 0;
  }

  setSize(w, h) {
    if (w === this.w && h === this.h) return;
    this.w = w;
    this.h = h;
    this.dispose();
    const opt = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
    this.rt = new THREE.WebGLRenderTarget(w, h, { ...opt, depthBuffer: true, samples: this.samples });
    this.rt.depthTexture = new THREE.DepthTexture(w, h, THREE.UnsignedIntType);
    this.rt.depthTexture.minFilter = this.rt.depthTexture.magFilter = THREE.NearestFilter;
    const hw = Math.max(2, w >> 1);
    const hh = Math.max(2, h >> 1);
    this.dof = new THREE.WebGLRenderTarget(hw, hh, opt);
    this.mips = [];
    let mw = hw;
    let mh = hh;
    for (let i = 0; i < 6; i++) {
      this.mips.push(new THREE.WebGLRenderTarget(Math.max(2, mw), Math.max(2, mh), opt));
      mw >>= 1;
      mh >>= 1;
    }
    this.maxCoc = Math.max(5, hh / 42);
  }

  dispose() {
    if (!this.rt) return;
    this.rt.depthTexture.dispose();
    this.rt.dispose();
    this.dof.dispose();
    this.mips.forEach((m) => m.dispose());
  }

  pass(mat, target) {
    this.tri.material = mat;
    this.r.setRenderTarget(target);
    this.r.render(this.scene, this.cam);
  }

  render(scene, camera, o) {
    const r = this.r;
    r.setRenderTarget(this.rt);
    r.clear();
    r.render(scene, camera);

    const near = camera.near;
    const far = camera.far;
    const useDof = o.ap > 0.002;
    if (useDof) {
      const u = this.mDof.uniforms;
      u.tC.value = this.rt.texture;
      u.tD.value = this.rt.depthTexture;
      u.uPx.value.set(1 / this.dof.width, 1 / this.dof.height);
      u.uFocus.value = o.focus;
      u.uAp.value = o.ap * this.h * 0.012;
      u.uNear.value = near;
      u.uFar.value = far;
      u.uMax.value = this.maxCoc;
      this.pass(this.mDof, this.dof);
    }

    // Bloom chain.
    let src = useDof ? this.dof.texture : this.rt.texture;
    let sw = useDof ? this.dof.width : this.w;
    let sh = useDof ? this.dof.height : this.h;
    this.mDown.uniforms.uClamp.value = 6;
    for (let i = 0; i < this.mips.length; i++) {
      const u = this.mDown.uniforms;
      u.t.value = src;
      u.uPx.value.set(1 / sw, 1 / sh);
      this.pass(this.mDown, this.mips[i]);
      src = this.mips[i].texture;
      sw = this.mips[i].width;
      sh = this.mips[i].height;
    }
    const a = r.autoClear;
    r.autoClear = false;
    for (let i = this.mips.length - 1; i > 0; i--) {
      const u = this.mUp.uniforms;
      u.t.value = this.mips[i].texture;
      u.uPx.value.set(1 / this.mips[i].width, 1 / this.mips[i].height);
      this.pass(this.mUp, this.mips[i - 1]);
    }
    r.autoClear = a;

    const f = this.mFinal.uniforms;
    f.tC.value = this.rt.texture;
    f.tDof.value = this.dof.texture;
    f.tD.value = this.rt.depthTexture;
    f.tB.value = this.mips[0].texture;
    f.uDof.value = useDof ? 1 : 0;
    f.uBloom.value = o.bloom;
    f.uEx.value = o.ex;
    f.uSeed.value = o.seed;
    f.uFocus.value = o.focus;
    f.uAp.value = o.ap * this.h * 0.012;
    f.uNear.value = near;
    f.uFar.value = far;
    f.uMax.value = this.maxCoc;
    f.uAspect.value = this.w / this.h;
    if (o.clear) { f.uClr.value.set(o.clear.x0, o.clear.y0, o.clear.x1, o.clear.y1); f.uClrA.value = o.clear.a; }
    this.pass(this.mFinal, null);
  }
}

/* ---------- quality ---------- */
const TIERS = [
  { scale: 1.0, msaa: 4, dofTaps: 48, dofRad: 1.6 },
  { scale: 0.82, msaa: 4, dofTaps: 32, dofRad: 2.0 },
  { scale: 0.66, msaa: 2, dofTaps: 24, dofRad: 2.4 },
  { scale: 0.52, msaa: 0, dofTaps: 16, dofRad: 3.0 },
];

const breathe = () => new Promise((r) => setTimeout(r));

export async function startEngine({ canvas, getP, getReveal, tall, onGiveUp, onFirstFrame, onFrame, getClear, freeze, startTier = 0 }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false, depth: false });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0, 0, 0);
  scene.environment = buildStudio(renderer);
  await breathe(); // keep the first paint and the first scroll responsive while the studio and object are built

  const camera = new THREE.PerspectiveCamera(20, 1, 0.1, 80);

  // Key, with shadows. The two others are what draw the fans on spun metal.
  const key = new THREE.SpotLight(0xffffff, 1, 0, 0.42, 1, 0);
  key.position.set(-4.5, 11, 5);
  key.target.position.set(0, 0.5, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 4;
  key.shadow.camera.far = 22;
  key.shadow.radius = 5;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.01;
  scene.add(key, key.target);
  const rim = new THREE.SpotLight(0xffffff, 1, 0, 0.5, 1, 0);
  rim.position.set(3, 3.6, -11);
  rim.target.position.set(0, 0.5, 0);
  scene.add(rim, rim.target);
  const kick = new THREE.PointLight(0xffffff, 1, 0, 0);
  kick.position.set(6, 5.5, 2.5);
  scene.add(kick);

  const deck = buildDeck();
  scene.add(deck.rig, deck.mirror);
  await breathe();

  // The black floor: a dark mirror, with a contact shadow, that dissolves away from the object.
  const floorMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { uHalf: { value: deck.HALF }, uFloor: { value: 1 }, uKey: { value: 1 } },
    vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: /* glsl */ `
      varying vec3 vW; uniform float uHalf, uFloor, uKey;
      void main(){
        vec2 q = abs(vW.xz) / uHalf;
        float sd = (pow(pow(q.x, 5.2) + pow(q.y, 5.2), 1.0 / 5.2) - 1.0) * uHalf; // distance outside the object
        float reach = exp(-max(sd, 0.0) * 1.1);
        float refl = 0.2 * reach * uFloor;
        float a = 1.0 - refl;
        float pool = 0.0025 * uKey * exp(-dot(vW.xz, vW.xz) * 0.03);
        gl_FragColor = vec4(vec3(pool), a);
      }`,
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.renderOrder = 1;
  scene.add(floor);

  let tier = startTier;
  let post;
  let dpr = 1;
  const setTier = (t) => {
    tier = t;
    if (post) post.dispose();
    const q = TIERS[t];
    post = new Post(renderer, q);
    resize();
  };
  const maxDpr = tall ? 2 : 1.5;
  function resize() {
    const w = canvas.clientWidth || innerWidth;
    const h = canvas.clientHeight || innerHeight;
    dpr = Math.min(devicePixelRatio || 1, maxDpr) * TIERS[tier].scale;
    renderer.setPixelRatio(dpr);
    renderer.setSize(w, h, false);
    post.setSize(Math.round(w * dpr), Math.round(h * dpr));
    camera.userData.w = w;
    camera.userData.h = h;
    shadowDirty = true;
  }
  let shadowDirty = true;
  setTier(startTier);
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);

  const pose = {};
  let angle = 0.6;
  let t = 0;
  let last = performance.now();
  let lastExp = -1;
  let seed = 0;
  let smoothed = getP();
  const frames = [];
  const stats = { frames: 0, avg: 0, tier: startTier, gaveUp: false };
  let beatEnv = 0;
  let winStart = 0;
  let winFrames = 0;
  let prevAvg = 0;
  let firstWindow = true;
  let running = true;
  let visible = true;
  let first = true;

  const q0 = new THREE.Vector3();

  function frame(now, manual) {
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!freeze) t += dt;
    const target = getP();
    smoothed = manual ? target : smoothed + (target - smoothed) * (1 - Math.exp(-dt * 7));
    // A jump (nav link, End key) is a cut, never a whip through every scene.
    if (Math.abs(target - smoothed) < 1e-4 || Math.abs(target - smoothed) > 1.2) smoothed = target;
    onFrame?.(smoothed);

    const aspect = (camera.userData.w || 1) / (camera.userData.h || 1);
    poseAt(smoothed, tall, pose);
    if (!freeze) angle += pose.spin * Math.PI * 2 * dt;

    // Camera. Distance grows in narrow windows, so the composition holds.
    const refAspect = tall ? 0.462 : 1.6;
    const fit = aspect < refAspect ? refAspect / aspect : 1;
    const d = pose.d * fit;
    const az = (pose.az * Math.PI) / 180;
    const el = (pose.el * Math.PI) / 180;
    q0.set(pose.tx, pose.ty, pose.tz);
    camera.position.set(q0.x + d * Math.cos(el) * Math.sin(az), q0.y + d * Math.sin(el), q0.z + d * Math.cos(el) * Math.cos(az));
    camera.up.set(0, 1, 0);
    camera.fov = pose.fov;
    camera.aspect = aspect;
    camera.near = Math.max(0.05, d * 0.12);
    camera.far = d + 45;
    camera.lookAt(q0);
    const W = camera.userData.w;
    const H = camera.userData.h;
    camera.setViewOffset(W, H, -pose.sx * W, pose.sy * H, W, H);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();

    // Light. From darkness: the rim draws first, then the room comes up.
    const rv = getReveal(now);
    const ss = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
    const rimUp = ss(0.0, 0.5, rv);
    const roomUp = ss(0.2, 1.0, rv);
    scene.environmentIntensity = pose.env * (0.04 + 0.96 * roomUp) * (rv > 0 ? 1 : 0);
    scene.environmentRotation.y = (pose.envR * Math.PI) / 180;
    key.intensity = pose.key * 2.6 * roomUp;
    rim.intensity = pose.rim * 14 * rimUp;
    kick.intensity = pose.kick * 11 * roomUp;

    // The object.
    if (Math.abs(lastExp - pose.exp) > 1e-4) { shadowDirty = true; lastExp = pose.exp; }
    updateStack(deck, pose.exp, angle);
    F.uSig.value = pose.sig;
    F.uField.value = pose.field;
    F.uLock.value = pose.lock;
    F.uSlip.value = ringSlip(t, pose.lock);
    F.uScan.value = pose.scan;
    F.uScanA.value = pose.scanA;
    F.uPick.value = pose.pick;
    F.uHeadA.value = (t * headRate[0]) % 1;
    F.uHeadB.value = (t * headRate[1]) % 1;
    F.uLayers.value = pose.lay;
    const beat = drumLevel(t);
    deck.glow.color.setScalar((0.1 + 2.4 * beat * beat) * pose.pulse * roomUp);
    // The rings breathe with the same real drum part: a follower, so it swells and never strobes.
    beatEnv = freeze ? 0.35 : Math.max(beat * beat, beatEnv * Math.exp(-dt * 5.5));
    F.uBeat.value = beatEnv;

    const fl = pose.floor;
    deck.mirror.visible = fl > 0.01 && pose.el < 60;
    floorMat.uniforms.uFloor.value = fl;
    floorMat.uniforms.uKey.value = pose.key + pose.rim * 0.2;

    if (shadowDirty) { renderer.shadowMap.needsUpdate = true; shadowDirty = false; }
    seed = (seed + 1) % 1024;
    post.render(scene, camera, { ap: pose.ap, focus: d * pose.fo, bloom: pose.bloom, ex: pose.ex, seed: freeze ? 3 : seed, clear: getClear?.() });

    if (first) { first = false; onFirstFrame?.(); }
    stats.frames++;

    // Adaptive quality, decided on the clock so a slow device leaves in a second, not after 45 slow frames.
    if (!manual && !freeze) {
      const clock = performance.now();
      if (!winStart) { winStart = clock; winFrames = 0; return; }
      winFrames++;
      const span = clock - winStart;
      if (span >= 1000) {
        const avg = span / winFrames;
        winStart = clock;
        winFrames = 0;
        stats.avg = avg;
        // A locked 30 Hz (a phone in low-power mode) does not improve with fewer pixels: stop stepping.
        const locked = tier > startTier && Math.abs(avg - prevAvg) < 2.5;
        prevAvg = avg;
        if ((firstWindow && avg > 120) || (avg > 42 && tier === TIERS.length - 1)) giveUp();
        else if (avg > 23 && tier < TIERS.length - 1 && !locked) { setTier(tier + 1); stats.tier = tier; winStart = 0; }
        firstWindow = false;
      }
    }
  }

  function loop(now) {
    if (!running) return;
    if (visible) frame(now);
    requestAnimationFrame(loop);
  }
  function stop() { running = false; ro.disconnect(); }
  function giveUp() {
    if (stats.gaveUp) return;
    stats.gaveUp = true;
    stop();
    onGiveUp?.();
    renderer.dispose();
    renderer.forceContextLoss();
  }
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); giveUp(); });
  document.addEventListener('visibilitychange', () => {
    visible = !document.hidden;
    last = performance.now();
    winStart = 0;
  });
  // Compile off the main thread where the driver allows it, so the first frame does not freeze the page.
  poseAt(getP(), tall, pose);
  camera.aspect = (camera.userData.w || 1) / (camera.userData.h || 1);
  camera.updateProjectionMatrix();
  await renderer.compileAsync(scene, camera);
  for (const m of [post.mDof, post.mDown, post.mUp, post.mFinal]) {
    post.tri.material = m;
    await renderer.compileAsync(post.scene, post.cam);
  }
  await breathe();
  last = performance.now();
  if (!freeze) requestAnimationFrame(loop);
  else frame(performance.now(), true);

  return {
    stats,
    stop,
    renderAt() { frame(performance.now(), true); },
    setTime(x, a) { t = x; if (a !== undefined) angle = a; },
    setTier,
    info: () => ({ renderer: renderer.getContext().getParameter(renderer.getContext().VERSION), dpr, tier, w: post.w, h: post.h, calls: renderer.info.render.calls, tris: renderer.info.render.triangles }),
  };
}
