// The app pages' world: one canvas behind the words, four stations from the home page's journey, driven by what the customer
// is doing and by what the app really reports. Nothing here is invented: where a value is not known, the picture says less.
//
//   Lanes   (Lock)   one lane per song the customer picked, its waveform read in this browser (peaks.js). Create, confirm.
//   Desk             one channel per song; each meter shows its own song's measured level, in turn. Order received, early work.
//   Driver           a sub cone moved by the current song's measured low band. Late work, and "held for a listen".
//   Range            the whole set as a landscape. The finished mix; and, on the calm pages, the home page's measured mix.
//
// Which station a job shows comes only from GET /api/jobs/{id}: state and overall percent (views.public_job). The percent bands
// follow views.STAGE_SHARE, so the camera moves when the work really moves on; the stage names are never shown (the owner keeps
// the process private). Station changes pass through the home page's point of light.
import * as THREE from 'three';
import { makeEnv, grainTexture, smooth, clamp, lerp } from '../../../concepts/lib/core.js';
import { peaks, decodable } from './peaks.js';

const MAXL = 64, COLS = 1024;
const LW = 2.4, GAP = 1.1, PITCH = 2 * LW + GAP;          // lane half width, gap, lane pitch (world units)
const S = 0.3;                                           // world units per second of song
const NOMINAL = 210;                                     // s: drawn length of a lane whose length is not known (server-only)
const ZIP_BPS = 40000;                                   // bytes per second used to draw a sealed .zip's length from its size
const TURN = 6;                                          // s: each channel's turn on the desk and the driver
const SHAPES = { desk: [0, Math.PI / 2], lanes: [0, 0], driver: [1, 0], range: [0, 0] };          // the cut's light per station

const POST_V = 'in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}';
const LANES_GLSL = `
uniform sampler2D tW;uniform vec4 uL[${MAXL}];uniform vec4 uB[${MAXL}];uniform float uN,uT,uRake;varying vec3 vW;
const vec3 C_L=vec3(.018,.1,.7),C_M=vec3(.95,.33,.035),C_H=vec3(1.,.95,.86);
vec3 amps(vec3 w){vec3 a=pow(max(w-.1,0.)/.9,vec3(2.2,2.,1.7));return a*vec3(.98,.7,.4);}`;
const LANES_EMISSIVE = `
vec3 c=vec3(0.);float fl=vW.x/${PITCH.toFixed(2)}+uN*.5;float li=floor(fl);
if(li>=0.&&li<uN){int i=int(li);vec4 L=uL[i];vec4 B=uB[i];
 float d=abs((fract(fl)-.5)*${PITCH.toFixed(2)})/${LW.toFixed(2)};float aa=max(fwidth(d),.002);
 float u=-vW.z/max(L.x,.01);float inL=step(0.,u)*step(u,1.);
 float rk=exp(-pow((vW.z+mod(uT*uRake,320.)-20.)/16.,2.));
 if(L.z<1.5){float line=1.-smoothstep(.05,.05+aa*2.,d);float run=exp(-pow((u-fract(uT*.6+li*.17))*7.,2.));c=vec3(.55,.6,.8)*line*inL*(.12+run*1.3);}
 else if(L.z<2.5){vec3 w=texture2D(tW,vec2(u,(li+.5)/${MAXL}.)).rgb;vec3 a=amps(w);
  vec3 col=vec3(.03,.13,.8)*exp(-max(d-a.r,0.)*5.)*.18*step(.003,a.r);
  col=mix(col,C_L*1.15,1.-smoothstep(a.r-aa,a.r+aa,d));col=mix(col,C_M,1.-smoothstep(a.g-aa,a.g+aa,d));col=mix(col,C_H*1.45,1.-smoothstep(a.b-aa,a.b+aa,d));
  float head=exp(-pow((u-L.y)*L.x*.5,2.))*(1.-step(.999,L.y));
  c=(col*step(u,L.y)*(1.+rk*.9)+vec3(.9,.95,1.)*head*(1.-smoothstep(0.,1.,d))*1.6)*inL;}
 else if(L.z<3.5){float slab=1.-smoothstep(.5,.5+aa,d);float edge=(1.-smoothstep(0.,aa*2.5,abs(d-.5)))+(1.-smoothstep(0.,.004,abs(u-1.)))*slab+(1.-smoothstep(0.,.004,u))*slab;c=(vec3(.1,.11,.16)*slab*(1.+rk*1.2)+vec3(.6,.66,.95)*edge*1.8)*inL;}
 else{float line=1.-smoothstep(.07,.07+aa*2.,d);c=vec3(.3,.4,1.)*(.2+B.y*.9)*line*inL*(1.+rk);}
 c+=vec3(.85,.9,1.)*step(u,L.w)*inL*.22*(1.-smoothstep(0.,1.,d));
 if(B.x>0.){float ph=u*L.x/${S.toFixed(2)}/(960./B.x);float f=abs(fract(ph+.5)-.5);float fw=max(fwidth(ph),1e-4);c+=vec3(.8,.84,.95)*(1.-smoothstep(fw,fw*2.,f))*inL*.5*step(d,1.15)*step(.6,1.-fw*8.);}
}
float wid=max(uN,3.)*${(PITCH / 2).toFixed(2)};
float nowL=(exp(-vW.z*vW.z*1.6)*1.6+exp(-vW.z*vW.z*12.)*1.4+exp(-abs(vW.z)*.4)*.04)*(1.-smoothstep(wid,wid+14.,abs(vW.x)));
float far=smoothstep(-300.,-60.,vW.z);
totalEmissiveRadiance=c*far*.6+vec3(.95,.97,1.)*nowL;`;
const LANES_FOG = 'float fogD=length(vViewPosition);gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),smoothstep(140.,330.,fogD));';

export default function live(canvas, q) {
  const root = document.documentElement, capture = q.has('capture');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches && !capture;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: capture }); } catch { return; }
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.setClearColor(0x0B0B0C, 1); renderer.info.autoReset = false;
  const rtl = root.dir === 'rtl';
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 1, 1, 900);
  const envRT = makeEnv(renderer, [{ at: [0, 30, -70], w: 90, h: 6, i: 1.5 }, { at: [-50, 16, 10], w: 4, h: 60, i: .6 }, { at: [46, 12, 30], w: 8, h: 50, i: 2.2, c: 0xdfe6ff }, { at: [0, 55, 45], w: 70, h: 26, i: .55 }]);
  scene.environment = envRT.texture;
  const grain = grainTexture(256, 30);
  const T = { t: 0, dt: 1 / 60, px: 0, py: 0 };

  // ------------------------------------------------------------ lanes (Lock language)
  const wData = new Uint8Array(COLS * MAXL * 4), tW = new THREE.DataTexture(wData, COLS, MAXL, THREE.RGBAFormat);
  tW.magFilter = tW.minFilter = THREE.LinearFilter; tW.needsUpdate = true;
  const uL = { value: Array.from({ length: MAXL }, () => new THREE.Vector4()) }, uB = { value: Array.from({ length: MAXL }, () => new THREE.Vector4()) };
  const uN = { value: 0 }, uT = { value: 0 }, uRake = { value: 34 };
  const lanesG = new THREE.Group();
  {
    const g = new THREE.PlaneGeometry(MAXL * PITCH + 80, 330); g.rotateX(-Math.PI / 2); g.translate(0, 0, -150);
    const m = new THREE.MeshStandardMaterial({ color: 0x060607, metalness: .3, roughness: .2, dithering: true });
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, { tW: { value: tW }, tGrain: { value: grain }, uL, uB, uN, uT, uRake });
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform sampler2D tGrain;${LANES_GLSL}`)
        .replace('#include <normal_fragment_maps>', 'vec4 gr=texture2D(tGrain,vW.xz*.05);normal=normalize(normal+(viewMatrix*vec4((gr.b-.5)*.006,0.,(gr.r-.5)*.006,0.)).xyz);')
        .replace('#include <emissivemap_fragment>', LANES_EMISSIVE).replace('#include <fog_fragment>', LANES_FOG);
    };
    lanesG.add(new THREE.Mesh(g, m));
  }

  // ------------------------------------------------------------ desk: a panel, one channel per song (slot, fader, 16 LEDs)
  const deskG = new THREE.Group(), CHP = 3.4, NLED = 16;
  const uLv = { value: new Float32Array(MAXL) };
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(MAXL * CHP + 60, 80).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x26262b, metalness: .7, roughness: .38, roughnessMap: grain, dithering: true }));
  deskG.add(panel);
  const slots = new THREE.InstancedMesh(new THREE.BoxGeometry(.32, .2, 13), new THREE.MeshStandardMaterial({ color: 0x020203, roughness: .9 }), MAXL);
  const caps = new THREE.InstancedMesh(new THREE.BoxGeometry(1.7, 1.1, .9), new THREE.MeshStandardMaterial({ color: 0x9a9aa2, metalness: .45, roughness: .28 }), MAXL);
  const ledGeo = new THREE.InstancedBufferGeometry().copy(new THREE.BoxGeometry(.62, .12, .5));
  const aCS = new Float32Array(MAXL * NLED * 2); for (let c = 0; c < MAXL; c++) for (let k = 0; k < NLED; k++) aCS.set([c, k], (c * NLED + k) * 2);
  ledGeo.setAttribute('aCS', new THREE.InstancedBufferAttribute(aCS, 2)); ledGeo.instanceCount = 0;
  const leds = new THREE.Mesh(ledGeo, new THREE.ShaderMaterial({ uniforms: { uLv, uN, uP: { value: CHP } }, toneMapped: false,
    vertexShader: `attribute vec2 aCS;uniform float uLv[${MAXL}];uniform float uN,uP;varying vec3 vC;
void main(){float c=aCS.x,k=aCS.y;vec3 p=position+vec3((c-(uN-1.)*.5)*uP+1.15,.08,3.4-k*.72);
float on=step(k/${NLED}.,uLv[int(c)]-.001);vec3 col=k<11.?vec3(.85,.9,1.):k<14.?vec3(1.,.55,.12):vec3(1.,.16,.08);
vC=mix(vec3(.025,.026,.03),col*1.6,on);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
    fragmentShader: 'varying vec3 vC;void main(){gl_FragColor=vec4(vC,1.);}' }));
  leds.frustumCulled = false;
  deskG.add(slots, caps, leds); slots.count = caps.count = 0;
  const M4 = new THREE.Matrix4(), fader = new Float32Array(MAXL);

  // ------------------------------------------------------------ driver: a sub cone, moved by the current song's low band
  const driverG = new THREE.Group(), uExc = { value: 0 };
  {
    const pts = []; const cap = 6.5, cone = 17, sur = 20, frame = 24;
    for (let i = 0; i <= 10; i++) { const r = cap * i / 10; pts.push(new THREE.Vector2(r, -8 + 2.2 * Math.sqrt(1 - (r / (cap * 1.02)) ** 2))); }
    for (let i = 0; i <= 18; i++) { const u = i / 18, r = lerp(cap, cone, u); pts.push(new THREE.Vector2(r, lerp(-8.4, -.4, Math.pow(u, 1.1)))); }
    for (let i = 0; i <= 10; i++) { const a = i / 10; pts.push(new THREE.Vector2(lerp(cone, sur, a), lerp(-.4, .2, a) + Math.sin(a * Math.PI) * 1.5)); }
    pts.push(new THREE.Vector2(sur + .5, .6), new THREE.Vector2(frame, 1), new THREE.Vector2(frame + .6, -1));
    const g = new THREE.LatheGeometry(pts.map((p) => new THREE.Vector2(p.x, p.y)), 96); g.rotateX(Math.PI / 2);
    const m = new THREE.MeshStandardMaterial({ color: 0x34343a, metalness: .25, roughness: .52, dithering: true, side: THREE.DoubleSide });
    m.onBeforeCompile = (s) => {
      s.uniforms.uExc = uExc;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uExc;')
        .replace('#include <begin_vertex>', `#include <begin_vertex>\nfloat r_=length(position.xy);float w_=1.-smoothstep(${cone}.,${sur}.,r_);transformed.z+=uExc*w_;`);
    };
    driverG.add(new THREE.Mesh(g, m));
    const ring = new THREE.Mesh(new THREE.TorusGeometry(cap * .98, .05, 8, 96), new THREE.MeshBasicMaterial({ color: new THREE.Color(.9, .93, 1).multiplyScalar(2.2), toneMapped: false }));
    ring.position.z = -5.7; driverG.add(ring); driverG.userData.ring = ring;
  }

  // ------------------------------------------------------------ range: a mirrored terrain over a data texture (bands x time)
  const terrainG = new THREE.Group();
  const TX = 36, TCOLS = 88, TROWS = 250, Z0 = 44, Z1 = -150, TNOW = -26;
  const uS = { value: null }, uTT = { value: 0 }, uDur = { value: 1 }, uLs = { value: 22 };
  const land = new THREE.Mesh(new THREE.PlaneGeometry(TX * 2, Z0 - Z1, TCOLS * 2, TROWS).rotateX(-Math.PI / 2).translate(0, 0, (Z0 + Z1) / 2),
    new THREE.MeshStandardMaterial({ color: 0x55555b, metalness: .55, roughness: .36, dithering: true }));
  land.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, -50), 300);
  land.material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { tS: uS, uT: uTT, uDur, uLs, tGrain: { value: grain } });
    const tc = `((uT+(${TNOW.toFixed(1)}-z)/uLs)/uDur)`;
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
uniform sampler2D tS;uniform float uT,uDur,uLs;varying vec3 vW;varying float vH;varying float vTc;
float hAt(float x,float z){float b=abs(x)/${TX.toFixed(1)};float v=texture2D(tS,vec2(pow(b,1.35),${tc})).r;v=max(v-.3,0.)/.7;float edge=1.-smoothstep(.72,1.,b);return (v*v*(3.-2.*v))*9.5*mix(.3,1.,1.-b)*edge;}`)
      .replace('#include <beginnormal_vertex>', `float e_=${(TX / TCOLS).toFixed(3)};float hx1=hAt(position.x+e_,position.z),hx0=hAt(position.x-e_,position.z),hz1=hAt(position.x,position.z+.65),hz0=hAt(position.x,position.z-.65);vec3 objectNormal=normalize(vec3(-(hx1-hx0)/(2.*e_),1.,-(hz1-hz0)/1.3));`)
      .replace('#include <begin_vertex>', `float h_=hAt(position.x,position.z);vec3 transformed=position;transformed.y=h_;vH=h_;vW=transformed;float z=position.z;vTc=${tc};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tS,tGrain;varying vec3 vW;varying float vH;varying float vTc;')
      .replace('#include <roughnessmap_fragment>', 'vec4 gr=texture2D(tGrain,vW.zx*vec2(.012,.32));float roughnessFactor=roughness+(gr.g-.5)*.12;')
      .replace('#include <emissivemap_fragment>', `
float beat=texture2D(tS,vec2(.5,vTc)).g;float zw=vW.z-(${TNOW.toFixed(1)});
float past=zw>0.?exp(-zw*.22):0.;float slit=exp(-zw*zw*2.4);float rb=abs(vW.x)/${TX.toFixed(1)};
vec3 band=rb<.2?vec3(.1,.34,1.):rb<.5?mix(vec3(.1,.34,1.),vec3(1.,.52,.14),(rb-.2)/.3):mix(vec3(1.,.52,.14),vec3(1.,.97,.92),clamp((rb-.5)/.25,0.,1.));
float top=smoothstep(.2,8.,vH);
totalEmissiveRadiance=band*(past*top*top*.9+slit*(.3+5.*top))+vec3(.9,.92,1.)*beat*beat*.7*(1.-smoothstep(0.,1.,vH))*(1.-smoothstep(.6,1.,rb));`)
      .replace('#include <fog_fragment>', `float fogD=length(vViewPosition);float f_=1.-exp(-pow(fogD*.0085,2.4));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),clamp(f_,0.,1.));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),smoothstep(.78,1.,abs(vW.x)/${TX.toFixed(1)}));`);
  };
  terrainG.add(land);
  let refTex = null, setDur = 1, setDirty = true;
  // The set's texture: 32 columns across the bands, 2048 rows along the set; made once, refilled when the songs change.
  const NB = 32, ROWS = 2048, setData = new Uint8Array(NB * ROWS * 2);
  const setTex = new THREE.DataTexture(setData, NB, ROWS, THREE.RGFormat); setTex.magFilter = setTex.minFilter = THREE.LinearFilter; setTex.wrapT = THREE.RepeatWrapping; setTex.needsUpdate = true;
  const BW = Array.from({ length: NB }, (_, b) => { const x = b / (NB - 1), w = [x / .16, (x - .42) / .16, (x - .85) / .16].map((v) => Math.exp(-v * v)), sum = w[0] + w[1] + w[2]; return w.map((v) => v / sum); });

  const key = new THREE.DirectionalLight(0xe8ecff, 1.6); key.position.set(-20, 40, 60);
  scene.add(lanesG, deskG, driverG, terrainG, key);
  const groups = { lanes: lanesG, desk: deskG, driver: driverG, range: terrainG };
  // Arabic reads right to left, so the first song's lane and channel sit on the right. A mirrored group turns its faces
  // inside out, so those materials draw both sides.
  if (rtl) for (const g of [lanesG, deskG]) { g.scale.x = -1; g.traverse((o) => { if (o.material) o.material.side = THREE.DoubleSide; }); }

  // ------------------------------------------------------------ the cut: ink, and one shape of light (as the home page)
  const tri = () => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3); return g; };
  const cutU = { uFade: { value: 0 }, uA: { value: new THREE.Vector4() }, uB: { value: new THREE.Vector4() }, uX: { value: 0 }, uRes: { value: new THREE.Vector2(1, 1) }, uC: { value: new THREE.Vector2(.5, .5) } };
  const cutScene = new THREE.Scene(), flat = new THREE.Camera();
  const cutMesh = new THREE.Mesh(tri(), new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: cutU, vertexShader: POST_V,
    fragmentShader: `precision highp float;in vec2 vU;out vec4 o;uniform float uFade,uX;uniform vec4 uA,uB;uniform vec2 uRes,uC;
float sd(vec2 p,vec4 s){float c=cos(s.y),n=sin(s.y);vec2 d=vec2(c,n);float along=dot(p,d);vec2 q=p-d*clamp(along,-s.z,s.z);return mix(length(q),abs(length(p)-s.z),s.x);}
void main(){float m=min(uRes.x,uRes.y);vec2 p=(vU-uC)*uRes/m;float px=1./m;vec4 s=uX<.5?uA:uB;float k=uX<.5?1.-uX*2.:uX*2.-1.;s.z*=smoothstep(0.,1.,k);
float d=sd(p,s);float core=1.-smoothstep(px*.6,px*2.2,d);float glow=exp(-d*m*.045)*.38+exp(-d*m*.006)*.1;float pt=exp(-length(p)*m*.05)*(1.-k)*(1.-k);
float e=uFade*(core*.95+glow+pt*1.2);o=vec4(vec3(.96,.965,1.)*e+vec3(.043,.043,.047)*uFade*(1.-e),uFade);}` }));
  cutMesh.frustumCulled = false; cutScene.add(cutMesh);
  const CUT = 0.62;          // s, the whole cut: the old station closes into the point, the new one opens out of it
  let station = '', cutFrom = '', cutAt = -1;

  // ------------------------------------------------------------ what the page says (window.__sbw)
  const lanes = [];          // { key, file, kind 1 pending | 2 read | 3 sealed | 4 server-only, dur, pk, readyAt }
  const cache = new Map();   // key -> peaks, for this page's life: the progress view reuses what the create view read
  const keyOf = (f) => `${f.name}\u0000${f.size}\u0000${f.lastModified}`;
  let queue = Promise.resolve(), view = 'calm', job = null, sent = [], dirty = true;

  function sync() {
    const s = window.__sbw || {};
    view = s.view || 'calm'; job = s.job || null; sent = s.sent || [];
    root.classList.toggle('w-calm', view === 'calm');
    root.classList.toggle('w-window', view !== 'calm');
    if (s.files) {
      const next = s.files.slice(0, MAXL).map((f) => {
        const key = keyOf(f), old = lanes.find((l) => l.key === key);
        if (old) return old;
        const pk = cache.get(key);
        const l = { key, file: f, kind: pk ? 2 : decodable(f) ? 1 : 3, dur: pk ? pk.dur : f.size / ZIP_BPS, pk, readyAt: pk ? -9 : 0 };
        if (l.kind === 1) queue = queue.then(() => read(l));
        return l;
      });
      lanes.splice(0, lanes.length, ...next);
    }
    if (view === 'job' && job && !lanes.length && job.tracks?.length) {          // a reload or a return from Stripe: only the server's facts
      for (const t of job.tracks.slice(0, MAXL)) lanes.push({ key: t.title, kind: 4, dur: NOMINAL, readyAt: -9 });
    }
    paintLanes(); want(); dirty = true; if (still) draw();
  }
  async function read(l) {
    if (!lanes.includes(l)) return;
    try { l.pk = await peaks(l.file); l.dur = l.pk.dur; l.kind = 2; cache.set(l.key, l.pk); } catch { l.kind = 3; }
    l.readyAt = T.t; paintLanes(); dirty = true; if (still) draw();
  }
  let painted = null;
  function paintLanes() {
    // The waveform texture is redrawn and uploaded only when the lanes themselves change, not on every upload or poll tick.
    const sig = lanes.map((l) => `${l.key}:${l.kind}`).join('|');
    if (sig !== painted) { painted = sig; drawWaves(); }
    const tr = job?.tracks || [], aligned = tr.length === lanes.length;          // tempo and energy only when the server's list lines up
    lanes.forEach((l, i) => { uB.value[i].set(aligned && tr[i].bpm ? tr[i].bpm : 0, aligned ? tr[i].energy ?? 0 : 0, 0, 0); });
  }
  function drawWaves() {
    wData.fill(0);
    lanes.forEach((l, i) => {
      if (!l.pk) return;
      const { lo, mid, hi } = l.pk, m = lo.length;
      for (let c = 0; c < COLS; c++) {
        const a = Math.floor(c * m / COLS), b = Math.max(a + 1, Math.floor((c + 1) * m / COLS)); let x = 0, y = 0, z = 0;
        for (let j = a; j < b && j < m; j++) { if (lo[j] > x) x = lo[j]; if (mid[j] > y) y = mid[j]; if (hi[j] > z) z = hi[j]; }
        const o = (i * COLS + c) * 4; wData[o] = x; wData[o + 1] = y; wData[o + 2] = z; wData[o + 3] = 255;
      }
    });
    tW.needsUpdate = true;
    uN.value = lanes.length;
    slots.count = caps.count = lanes.length; ledGeo.instanceCount = lanes.length * NLED;
    for (let i = 0; i < lanes.length; i++) { M4.makeTranslation((i - (lanes.length - 1) / 2) * CHP, .1, -1.5); slots.setMatrixAt(i, M4); }
    slots.instanceMatrix.needsUpdate = true;
    setDirty = true;          // the set is rebuilt only when Range is shown (a 2048-row pass)
  }
  // The set for Range: the songs in order, end to end, each by its own length. Three measured bands, spread across 32 columns
  // by a smooth blend (lows on the spine): a picture of the bands, not a spectrogram. Without peaks: the server's energy per song.
  function buildSet() {
    const d = setData, total = lanes.reduce((a, l) => a + l.dur, 0);
    d.fill(0);
    setDur = Math.max(1, total);
    if (lanes.length) {
      let i = 0, start = 0;
      for (let r = 0; r < ROWS; r++) {
        const t = (r + .5) / ROWS * total; while (i < lanes.length - 1 && t > start + lanes[i].dur) { start += lanes[i].dur; i++; }
        const l = lanes[i], u = clamp((t - start) / l.dur), span = total / ROWS;
        let L = 0, Mi = 0, H = 0;
        if (l.pk) { const n0 = l.pk.lo.length, j0 = Math.min(n0 - 1, Math.floor(u * n0)), j1 = Math.min(n0, j0 + Math.max(1, Math.round(span * l.pk.rate))); for (let j = j0; j < j1; j++) { L = Math.max(L, l.pk.lo[j]); Mi = Math.max(Mi, l.pk.mid[j]); H = Math.max(H, l.pk.hi[j]); } }
        else if (l.kind === 4) { const e = (uB.value[lanes.indexOf(l)].y || .3) * 220; L = e; Mi = e * .8; H = e * .6; }
        for (let b = 0; b < NB; b++) { const w = BW[b]; d[(r * NB + b) * 2] = L * w[0] + Mi * w[1] + H * w[2]; }
        if (u < .004 && r) for (let b = 0; b < NB; b++) d[(r * NB + b) * 2 + 1] = 255;          // a ridge of light where one song meets the next
      }
    }
    if (lanes.length) {
      for (let b = 0; b < NB; b++) {          // per column, so the loud lows do not flatten into one plateau
        const hist = new Uint32Array(256); for (let r = 0; r < ROWS; r++) hist[d[(r * NB + b) * 2]]++;          // percentiles by histogram: no sort
        const at = (q) => { let n = 0; for (let k = 0; k < 256; k++) { n += hist[k]; if (n > ROWS * q) return k; } return 255; };
        const lo = at(.05), hi = Math.max(lo + 1, at(.99));
        for (let r = 0; r < ROWS; r++) { const i = (r * NB + b) * 2; d[i] = Math.round(255 * clamp((d[i] - lo) / (hi - lo)) ** 1.6 * (1 - .35 * b / NB)); }
      }
    }
    setTex.needsUpdate = true;
  }
  async function loadRef() {          // the calm pages: the home page's measured mix (concepts/data/mix.js), no audio
    if (refTex) return;
    const [{ M, beats }, { default: spec }] = await Promise.all([import('../../../concepts/lib/data.js'), import('mix:spec')]);
    const nb = M.specBands, m = spec.length / nb | 0, d = new Uint8Array(m * nb * 2), mask = new Uint8Array(m);
    beats.forEach((b, i) => { const c = Math.round(b * M.specRate); if (c < m) mask[c] = i % 16 === 0 ? 255 : i % 4 === 0 ? 150 : 70; });
    for (let i = 0; i < m * nb; i++) { d[i * 2] = spec[i]; d[i * 2 + 1] = mask[i / nb | 0]; }
    refTex = new THREE.DataTexture(d, nb, m, THREE.RGFormat); refTex.magFilter = refTex.minFilter = THREE.LinearFilter; refTex.wrapT = THREE.RepeatWrapping; refTex.needsUpdate = true;
    refTex.userData.dur = M.dur; dirty = true; if (still) draw();
  }

  // Which station: only the view and the job's state and percent (STAGE_SHARE: upload .01, stems .20, analysis .57,
  // planning .01, rendering .21, so 21 % and 79 % are where the work really changes).
  function want() {
    let s = 'range';
    if (view === 'create' || view === 'confirm') s = 'lanes';
    else if (view === 'job') {
      const st = job?.expired ? 'gone' : job?.state, p = job?.percent || 0;
      s = st === 'ready' ? 'range' : st === 'held' ? 'driver' : st === 'composing' ? (p >= 79 ? 'driver' : p >= 21 ? 'lanes' : 'desk') : 'desk';
    }
    if (s === 'range' && view === 'calm') loadRef();
    if (s !== station) { if (station && !still) { cutFrom = station; cutAt = T.t; } station = s; }
  }

  // ------------------------------------------------------------ camera: a pose per station, eased; the page side is kept clear
  const P = new THREE.Vector3(0, 30, 60), Tg = new THREE.Vector3(), wantP = new THREE.Vector3(), wantT = new THREE.Vector3();
  let fov = 38, wantFov = 38, aspect = 1, portrait = true;
  function pose(s) {
    const n = Math.max(1, lanes.length), wid = n * PITCH, len = Math.max(30, ...lanes.map((l) => l.dur * S), 30), k = portrait ? 1.55 : 1;
    // create: low over the glass from the now line, the lanes running away to the horizon (the home page's Lock hero);
    // confirm: higher and further back, the whole set at once; job: close on the now line, where the tempo lines show
    if (s === 'lanes' && view === 'confirm') return [[0, (14 + wid * .5 + len * .25) * k, 34 + wid * .5 * k], [0, 0, -len * .45], 36];
    if (s === 'lanes') {          // phone: the horizon near the top of the window, the now line at its foot. Desktop: higher, fuller
      if (!portrait) { const D = Math.max(44, wid * 1.5), h = D / 3.6; return [[-wid * .15, h, D], [0, 0, D - h * 6.5], 40]; }
      const D = Math.max(30, wid * 2.9), h = D / 8.5;
      return [[0, h, D], [0, 0, D - h * 13.6], 42];
    }
    if (s === 'desk') { const w = n * CHP; return [[w * .12, (7 + w * .22) * k, 13 + w * .42 * k], [0, 0, -3], 40]; }
    if (s === 'driver') return [[portrait ? 0 : -14, 14, portrait ? 78 : 58], [0, 0, -3], 38];
    if (view === 'calm') return portrait ? [[0, 24, 36], [0, 0, TNOW - 4], 42] : [[-20, 20, 34], [2, 0, TNOW - 8], 36];
    return portrait ? [[10, 17, 34], [0, 1, TNOW - 22], 42] : [[-26, 24, 40], [6, 2, TNOW - 12], 34];
  }
  let W_ = 0, H_ = 0, level = +(q.get('level') ?? 0), baseDpr = 1;
  const DPR = [1, .8, .66];
  function resize() {
    const w = innerWidth, h = canvas.clientHeight || innerHeight;
    if (w === W_ && h === H_) return; W_ = w; H_ = h;
    baseDpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt((w < 900 ? 1.6e6 : 2.6e6) / (w * h)));
    renderer.setPixelRatio(baseDpr * DPR[level]); renderer.setSize(w, h, false);
    aspect = w / h; portrait = aspect < 1; camera.aspect = aspect;
    // Phone: the picture's centre sits in the window above the words. Desktop: on the side away from the words.
    if (portrait) camera.setViewOffset(w, h, 0, h * .3, w, h); else camera.setViewOffset(w, h, (rtl ? 1 : -1) * w * .2, 0, w, h);
    camera.updateProjectionMatrix(); cutU.uRes.value.set(w, h);
    cutU.uC.value.set(portrait ? .5 : rtl ? .3 : .7, portrait ? .8 : .5);
    dirty = true; if (still) draw();
  }

  // ------------------------------------------------------------ one frame
  const level01 = (l, t) => { if (!l?.pk) return 0; const { lo, mid, hi, rate } = l.pk, j = Math.floor(((t % l.dur) + l.dur) % l.dur * rate); return Math.max(lo[j] || 0, mid[j] || 0, hi[j] || 0) / 255; };
  let shown = false, calls = 0, tris = 0, lastShown = '';
  function update(snap) {
    const t = T.t, dt = T.dt, a = snap ? 1 : 1 - Math.exp(-dt * 7);
    // lanes: reveal each read lane in 0.45 s, from the now line out; upload share per file
    lanes.forEach((l, i) => { const lit = l.kind === 2 ? (still || l.readyAt < 0 ? 1 : smooth((t - l.readyAt) / .45)) : 0; uL.value[i].set(l.dur * S, lit, l.kind, sent[i] ?? 0); });
    uT.value = still ? 3 : t;
    // desk and driver: the songs take turns, TURN s each; each turn reads its own song at real speed from 40 % in
    const n = lanes.length, turn = n ? Math.floor(t / TURN) % n : 0, inTurn = t % TURN, cur = lanes[turn];
    const at = cur ? cur.dur * .4 + inTurn : 0, tr = job?.tracks || [], aligned = tr.length === n;
    for (let i = 0; i < n; i++) {
      const lv = i === turn ? level01(lanes[i], lanes[i].dur * .4 + inTurn) * Math.min(1, inTurn * 3, (TURN - inTurn) * 3) : 0;
      uLv.value[i] += (lv - uLv.value[i]) * (lv > uLv.value[i] ? 1 : 1 - Math.exp(-dt * 9));          // meter ballistics: fast up, slow down
      fader[i] += ((aligned ? tr[i].energy ?? 0 : 0) - fader[i]) * a;          // the server's energy for that song, once known
      M4.makeTranslation((i - (n - 1) / 2) * CHP, .6, lerp(4.2, -7.2, fader[i])); caps.setMatrixAt(i, M4);
    }
    caps.instanceMatrix.needsUpdate = true;
    const low = cur?.pk ? cur.pk.lo[Math.floor(at * cur.pk.rate) % cur.pk.lo.length] / 255 : 0;
    uExc.value = still ? 0 : (low * low) * 1.6 * Math.min(1, inTurn * 3) * (job?.state === 'held' ? 0 : 1);
    driverG.userData.ring.material.color.setScalar(job?.state === 'held' ? .9 : 2.2);
    // range
    const ref = view === 'calm';
    if (!ref && setDirty && station === 'range') { setDirty = false; buildSet(); }
    uS.value = ref ? refTex : setTex; uDur.value = ref ? refTex?.userData.dur ?? 1 : setDur; uLs.value = ref ? 22 : 194 / Math.min(setDur, 150);
    const speed = ref ? 1 : Math.max(1, setDur / 60);          // the set passes in 60 s: sped up, and said so
    const rowSec = (Z0 - Z1) / TROWS / uLs.value, k = Math.floor(t * speed / rowSec), frac = t * speed / rowSec - k;
    uTT.value = still ? setDur * .3 : k * rowSec; land.position.z = still ? 0 : frac * rowSec * uLs.value;
    // camera
    const [p, tg, f] = pose(station); wantP.set(...p); wantT.set(...tg); wantFov = f;
    P.lerp(wantP, a); Tg.lerp(wantT, a); fov += (wantFov - fov) * a;
    const sw = still ? 0 : 1;
    camera.position.copy(P); camera.position.x += (T.px * .8 + Math.sin(t * .21) * .5) * sw; camera.position.y += Math.sin(t * .17) * .3 * sw;
    camera.lookAt(Tg); if (camera.fov !== fov) { camera.fov = fov; camera.updateProjectionMatrix(); }
  }
  function draw(snap = still) {
    renderer.info.reset();
    const cutK = cutAt >= 0 ? (T.t - cutAt) / CUT : 2;
    const showing = cutK < .5 ? cutFrom : station;
    for (const [k, g] of Object.entries(groups)) g.visible = k === showing;
    update(snap || showing !== lastShown);          // a new station opens on its own pose, not on a flight from the last one
    lastShown = showing;
    renderer.toneMappingExposure = view === 'calm' ? 1 : 1.05;
    renderer.render(scene, camera); calls = renderer.info.render.calls; tris = renderer.info.render.triangles;
    if (cutK < 1) {
      const fade = smooth(1 - Math.abs(cutK - .5) * 2.2), A = SHAPES[cutFrom], B = SHAPES[station];
      cutU.uFade.value = clamp(fade); cutU.uX.value = clamp(cutK);
      cutU.uA.value.set(A[0], A[1], A[0] ? .22 : .4, 0); cutU.uB.value.set(B[0], B[1], B[0] ? .22 : .4, 0);
      renderer.autoClear = false; renderer.render(cutScene, flat); renderer.autoClear = true;
    } else cutAt = -1;
    if (!shown) { shown = true; root.classList.add('w-live'); }
    dirty = false;
  }

  // ------------------------------------------------------------ loop, quality ladder, stats
  const log = new Float32Array(240); let logN = 0, last = 0, settle = 0, lastScroll = 0; const all = [], js = [];
  addEventListener('scroll', () => { lastScroll = performance.now(); }, { passive: true });
  addEventListener('pointermove', (e) => { T.px = e.clientX / innerWidth * 2 - 1; }, { passive: true });
  function govern(now) {          // only at rest, one step at a time: a smaller canvas. A steady 30 Hz (Low Power Mode) is left alone.
    if (now < settle || now - lastScroll < 300 || level >= 2 || q.has('level') || logN < log.length) return;
    const s = [...log].sort((x, y) => x - y), p50 = s[120], p90 = s[216];
    if (!(p50 > 30 && p50 < 36 && p90 < 40) && p90 > 18.5) { level++; W_ = 0; resize(); logN = 0; settle = now + 1500; }
  }
  function frame(now) {
    requestAnimationFrame(frame);
    const dt = last ? Math.min(.1, (now - last) / 1000) : 1 / 60;
    if (last) { const ms = now - last; log[logN++ % log.length] = ms; if (logN > log.length * 2) logN = log.length; all.push(ms); if (all.length > 20000) { all.length = 0; js.length = 0; } }
    last = now; T.dt = dt; T.t += dt;
    const t0 = performance.now(); draw(false); js.push(performance.now() - t0);
    govern(now);
    if (hud && (now | 0) % 500 < 17) hud.textContent = statsText();
  }
  document.addEventListener('visibilitychange', () => { last = 0; });
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); root.classList.remove('w-live'); }, { once: true });
  const pct = (a, x) => +(a[Math.floor(a.length * x)] ?? 0).toFixed(1);
  window.__stats = () => { const s = [...all].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b); return { frames: s.length, rafHz: s.length ? Math.round(1000 / pct(s, .5)) : 0, p50: pct(s, .5), p95: pct(s, .95), p99: pct(s, .99), worst: +(s[s.length - 1] ?? 0).toFixed(1), over17pct: +(100 * s.filter((v) => v > 17.5).length / (s.length || 1)).toFixed(2), over25pct: +(100 * s.filter((v) => v > 25).length / (s.length || 1)).toFixed(2), jsP50: pct(j, .5), jsP95: pct(j, .95), calls, tris, level, dpr: +renderer.getPixelRatio().toFixed(2), canvas: [canvas.width, canvas.height], station }; };
  window.__reset = () => { all.length = 0; js.length = 0; };
  const hud = q.has('hud') ? Object.assign(document.body.appendChild(document.createElement('pre')), { style: 'position:fixed;left:8px;bottom:8px;z-index:99;font:11px/1.3 monospace;color:#9f9;background:#000a;padding:6px;pointer-events:none;margin:0' }) : null;
  const statsText = () => { const r = window.__stats(); return `${r.rafHz} Hz  p50 ${r.p50}  p95 ${r.p95}  worst ${r.worst} ms\njs p95 ${r.jsP95} ms  ${r.station}\nlevel ${r.level}  dpr ${r.dpr}  ${r.canvas.join('x')}  draws ${r.calls}  tris ${r.tris}`; };

  addEventListener('sbworld', sync);
  addEventListener('resize', resize);
  resize(); for (const t of [grain, tW, setTex]) renderer.initTexture(t);
  slots.count = caps.count = 1; ledGeo.instanceCount = 1; renderer.compile(scene, camera);          // every program now, not at its first cut
  sync();
  if (capture) {          // deterministic stepping for stills and clips: time is set from outside, one frame per call
    window.__wseek = async (t) => { T.dt = 1 / 60; T.t = t; draw(false); renderer.getContext().finish(); return window.__stats(); };
    window.__wready = () => queue.then(() => true);
  } else if (still) draw(true);
  else requestAnimationFrame(frame);
  window.__world = true;
}
