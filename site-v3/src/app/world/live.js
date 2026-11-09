// The app pages' world: one canvas behind the words, in the home page's language, driven by what the customer is doing.
// Nothing here is invented: where a value is not known, the picture says less. It is atmosphere, never a progress meter:
// the owner keeps how a mix is made private, so no stage, step or percent of the mix appears here (owner, 9 Nov 2026).
//
//   Lanes  (Lock)   one lane per song the customer picked, its waveform read in this browser (peaks.js). Create, confirm, and
//                   the upload: each lane fills as its own bytes go and locks when they are all there; while the server checks
//                   the files, one line of light scans every lane. Afterwards ("your songs are in") the locked lanes rest.
//   Range           a landscape. On the Ready page, the finished mix itself (GET /api/jobs/{id}/shape: 24 bands across its
//                   length); on the calm pages (sign up, account, My mixes, documents), the home page's measured mix.
import * as THREE from 'three';
import { makeEnv, grainTexture, smooth, clamp } from '../../../concepts/lib/core.js';
import { peaks, decodable } from './peaks.js';

const MAXL = 64, COLS = 1024;
const LW = 2.4, GAP = 1.1, PITCH = 2 * LW + GAP;          // lane half width, gap, lane pitch (world units)
const S = 0.3;                                           // world units per second of song
const ZIP_BPS = 40000;                                   // bytes per second used to draw a sealed .zip's length from its size
const SHAPES = { lanes: [0, 0], range: [0, 0] };         // the cut's light: both stations open on a horizontal line

const POST_V = 'in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}';
const LANES_GLSL = `
uniform sampler2D tW;uniform vec4 uL[${MAXL}];uniform vec4 uB[${MAXL}];uniform float uN,uT,uRake,uCheck,uGain;varying vec3 vW;
const vec3 C_L=vec3(.018,.1,.7),C_M=vec3(.95,.33,.035),C_H=vec3(1.,.95,.86);
vec3 amps(vec3 w){vec3 a=pow(max(w-.1,0.)/.9,vec3(2.2,2.,1.7));return a*vec3(.98,.7,.4);}`;
// uL: length, reveal 0..1, kind (1 being read, 2 read, 3 sealed), share of its bytes sent. uB: lock flash, locked.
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
 else{float slab=1.-smoothstep(.5,.5+aa,d);float edge=(1.-smoothstep(0.,aa*2.5,abs(d-.5)))+(1.-smoothstep(0.,.004,abs(u-1.)))*slab+(1.-smoothstep(0.,.004,u))*slab;c=(vec3(.1,.11,.16)*slab*(1.+rk*1.2)+vec3(.6,.66,.95)*edge*1.8)*inL;}
 float core=1.-smoothstep(0.,1.15,d);
 // upload: the bytes sent so far run up the lane as a band of light, with a bright edge at the front
 float sw=step(u,L.w)*(1.-B.y);c+=vec3(.85,.9,1.)*sw*inL*.32*core+vec3(1.)*exp(-pow((u-L.w)*L.x*.6,2.))*step(.001,L.w)*(1.-B.y)*inL*core*1.2;
 // locked: every byte is there. A flash down the lane, then it rests a little brighter, sealed at both ends
 c=c*(1.+B.y*.35)+vec3(.95,.97,1.)*B.x*inL*core*1.4+vec3(.8,.85,1.)*B.y*inL*(1.-smoothstep(0.,.006,min(u,1.-u)))*core*1.5;
 // checking: one line of light scans every lane together
 float sc=exp(-pow((u-fract(uT*.42))*L.x*.25,2.));c=c*(1.-uCheck*.4)+vec3(.9,.94,1.)*sc*uCheck*inL*1.4*core;
}
float wid=max(uN,3.)*${(PITCH / 2).toFixed(2)};
float nowL=(exp(-vW.z*vW.z*1.6)*1.6+exp(-vW.z*vW.z*12.)*1.4+exp(-abs(vW.z)*.4)*.04)*(1.-smoothstep(wid,wid+14.,abs(vW.x)));
float far=smoothstep(-300.,-60.,vW.z);
totalEmissiveRadiance=(c*far*.6+vec3(.95,.97,1.)*nowL)*uGain;`;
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
  const T = { t: 0, dt: 1 / 60, px: 0 };

  // ------------------------------------------------------------ lanes (Lock language)
  const wData = new Uint8Array(COLS * MAXL * 4), tW = new THREE.DataTexture(wData, COLS, MAXL, THREE.RGBAFormat);
  tW.magFilter = tW.minFilter = THREE.LinearFilter; tW.needsUpdate = true;
  const uL = { value: Array.from({ length: MAXL }, () => new THREE.Vector4()) }, uB = { value: Array.from({ length: MAXL }, () => new THREE.Vector4()) };
  const uN = { value: 0 }, uT = { value: 0 }, uRake = { value: 34 }, uCheck = { value: 0 }, uGain = { value: 1 };
  const lanesG = new THREE.Group();
  {
    const g = new THREE.PlaneGeometry(MAXL * PITCH + 80, 330); g.rotateX(-Math.PI / 2); g.translate(0, 0, -150);
    const m = new THREE.MeshStandardMaterial({ color: 0x060607, metalness: .3, roughness: .2, dithering: true, side: rtl ? THREE.DoubleSide : THREE.FrontSide });
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, { tW: { value: tW }, tGrain: { value: grain }, uL, uB, uN, uT, uRake, uCheck, uGain });
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform sampler2D tGrain;${LANES_GLSL}`)
        .replace('#include <normal_fragment_maps>', 'vec4 gr=texture2D(tGrain,vW.xz*.05);normal=normalize(normal+(viewMatrix*vec4((gr.b-.5)*.006,0.,(gr.r-.5)*.006,0.)).xyz);')
        .replace('#include <emissivemap_fragment>', LANES_EMISSIVE).replace('#include <fog_fragment>', LANES_FOG);
    };
    lanesG.add(new THREE.Mesh(g, m));
  }
  // Arabic reads right to left, so the first song's lane sits on the right (a mirrored group, drawn from both sides).
  if (rtl) lanesG.scale.x = -1;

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
  let refTex = null, mixTex = null, mixFor = '';
  const key = new THREE.DirectionalLight(0xe8ecff, 1.6); key.position.set(-20, 40, 60);
  scene.add(lanesG, terrainG, key);
  const groups = { lanes: lanesG, range: terrainG };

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
  const lanes = [];          // { key, file, kind 1 being read | 2 read | 3 sealed, dur, pk, readyAt, lockAt }
  const cache = new Map();   // key -> peaks, for this page's life: the upload and "your songs are in" reuse what create read
  const keyOf = (f) => `${f.name}\u0000${f.size}\u0000${f.lastModified}`;
  let queue = Promise.resolve(), view = 'calm', job = null, sent = [], checking = false;

  function sync() {
    const s = window.__sbw || {};
    view = s.view || 'calm'; job = s.job || null; sent = s.sent || []; checking = !!s.checking && view === 'upload';
    root.classList.toggle("w-hero", view === "upload" || (view === "job" && job?.state !== "ready"));          // the upload and its end: a lighter scrim, the world is the subject
    if (s.files) {
      const next = s.files.slice(0, MAXL).map((f) => {
        const key = keyOf(f), old = lanes.find((l) => l.key === key);
        if (old) return old;
        const pk = cache.get(key);
        const l = { key, file: f, kind: pk ? 2 : decodable(f) ? 1 : 3, dur: pk ? pk.dur : f.size / ZIP_BPS, pk, readyAt: pk ? -9 : 0, lockAt: -1 };
        if (l.kind === 1) queue = queue.then(() => read(l));
        return l;
      });
      lanes.splice(0, lanes.length, ...next);
    }
    if (view !== 'upload') for (const l of lanes) l.lockAt = view === 'job' ? -9 : -1;          // after the upload every lane stays locked
    else lanes.forEach((l, i) => { if ((sent[i] ?? 0) >= 1 && l.lockAt === -1) l.lockAt = T.t; });
    paintLanes(); want(); if (still) draw();
  }
  async function read(l) {
    if (!lanes.includes(l)) return;
    try { l.pk = await peaks(l.file); l.dur = l.pk.dur; l.kind = 2; cache.set(l.key, l.pk); } catch { l.kind = 3; }
    l.readyAt = T.t; paintLanes(); if (still) draw();
  }
  // The waveform texture is redrawn and uploaded only when the lanes themselves change, not on every upload tick.
  let painted = null;
  function paintLanes() {
    const sig = lanes.map((l) => `${l.key}:${l.kind}`).join('|');
    if (sig === painted) return;
    painted = sig; wData.fill(0);
    lanes.forEach((l, i) => {
      if (!l.pk) return;
      const { lo, mid, hi } = l.pk, m = lo.length;
      for (let c = 0; c < COLS; c++) {
        const a = Math.floor(c * m / COLS), b = Math.max(a + 1, Math.floor((c + 1) * m / COLS)); let x = 0, y = 0, z = 0;
        for (let j = a; j < b && j < m; j++) { if (lo[j] > x) x = lo[j]; if (mid[j] > y) y = mid[j]; if (hi[j] > z) z = hi[j]; }
        const o = (i * COLS + c) * 4; wData[o] = x; wData[o + 1] = y; wData[o + 2] = z; wData[o + 3] = 255;
      }
    });
    tW.needsUpdate = true; uN.value = lanes.length;
  }
  // The finished mix, from the server: 24 bands (lows first) across 1024 columns of its length, 0..255. Fetched once.
  async function loadMix(id) {
    mixFor = id;
    try {
      const r = await fetch(`/api/jobs/${id}/shape`, { credentials: 'same-origin' });
      if (!r.ok) return;
      const s = await r.json(), raw = Uint8Array.from(atob(s.data), (ch) => ch.charCodeAt(0)), d = new Uint8Array(s.bands * s.columns * 2);
      for (let c = 0; c < s.columns; c++) for (let b = 0; b < s.bands; b++) d[(c * s.bands + b) * 2] = raw[c * s.bands + b];
      for (let b = 0; b < s.bands; b++) {          // each band between its own quiet and loud: the mix's shape, not its loudness
        const hist = new Uint32Array(256); for (let c = 0; c < s.columns; c++) hist[d[(c * s.bands + b) * 2]]++;
        const at = (qq) => { let n = 0; for (let k = 0; k < 256; k++) { n += hist[k]; if (n > s.columns * qq) return k; } return 255; };
        const lo = at(.05), hi = Math.max(lo + 1, at(.99));
        for (let c = 0; c < s.columns; c++) { const i = (c * s.bands + b) * 2; d[i] = Math.round(255 * clamp((d[i] - lo) / (hi - lo)) ** 1.5 * (1 - .3 * b / s.bands)); }
      }
      mixTex = new THREE.DataTexture(d, s.bands, s.columns, THREE.RGFormat); mixTex.magFilter = mixTex.minFilter = THREE.LinearFilter; mixTex.wrapT = THREE.RepeatWrapping; mixTex.needsUpdate = true;
      mixTex.userData.dur = s.duration_s; renderer.initTexture(mixTex);
      if (still) draw();
    } catch { /* the landscape stays on the reference mix: says less */ }
  }
  async function loadRef() {          // the home page's measured mix (concepts/data/mix.js), no audio
    if (refTex) return;
    const [{ M, beats }, { default: spec }] = await Promise.all([import('../../../concepts/lib/data.js'), import('mix:spec')]);
    const nb = M.specBands, m = spec.length / nb | 0, d = new Uint8Array(m * nb * 2), mask = new Uint8Array(m);
    beats.forEach((b, i) => { const c = Math.round(b * M.specRate); if (c < m) mask[c] = i % 16 === 0 ? 255 : i % 4 === 0 ? 150 : 70; });
    for (let i = 0; i < m * nb; i++) { d[i * 2] = spec[i]; d[i * 2 + 1] = mask[i / nb | 0]; }
    refTex = new THREE.DataTexture(d, nb, m, THREE.RGFormat); refTex.magFilter = refTex.minFilter = THREE.LinearFilter; refTex.wrapT = THREE.RepeatWrapping; refTex.needsUpdate = true;
    refTex.userData.dur = M.dur; renderer.initTexture(refTex); if (still) draw();
  }

  // Which station: lanes while there are songs on this page (create, confirm, upload, and "your songs are in"); a landscape
  // otherwise. Ready: the mix itself.
  const ready = () => view === 'job' && job?.state === 'ready' && !job.expired;
  function want() {
    const s = (view === 'create' || view === 'confirm' || view === 'upload' || (view === 'job' && lanes.length && !ready())) ? 'lanes' : 'range';
    if (s === 'range') { loadRef(); if (ready() && mixFor !== job.id) loadMix(job.id); }
    if (s !== station) { if (station && !still) { cutFrom = station; cutAt = T.t; } station = s; }
  }

  // ------------------------------------------------------------ camera: a pose per moment, eased
  const P = new THREE.Vector3(0, 30, 60), Tg = new THREE.Vector3(), wantP = new THREE.Vector3(), wantT = new THREE.Vector3();
  let fov = 40, aspect = 1, portrait = true, upP = 0;
  function pose() {
    const n = Math.max(1, lanes.length), wid = n * PITCH, len = Math.max(30, ...lanes.map((l) => l.dur * S)), k = portrait ? 1.55 : 1;
    if (station === 'lanes') {
      // low over the glass, the lanes running to the horizon (the home page's Lock hero); the phone frame is centred, full screen
      const D = portrait ? Math.max(32, wid * 2.9) : Math.max(44, wid * 1.5), h = D / (portrait ? 5 : 3.6);
      const low = [[portrait ? 0 : -wid * .15, h, D], [0, 0, D - h * (portrait ? 9 : 6.5)], 42];
      // above: the whole set at once. The upload rises from low to above with the share of bytes sent (real), then holds there
      const high = [[0, (14 + wid * .5 + len * .25) * k, 34 + wid * .5 * k], [0, 0, -len * .45], 36];
      // phone: always from above (low over the glass, the lanes would sit under the form); the upload moves in on the set
      // as its bytes go (real), so the lanes grow as they fill
      if (portrait || view !== 'create') {
        const g = view === 'upload' ? upP : view === 'job' ? 1 : 0;
        return [[high[0][0], high[0][1] * (1 - .22 * g), high[0][2] - len * .12 * g], high[1], high[2] - 4 * g];
      }
      return low;
    }
    if (view === 'calm' || !mixTex) return portrait ? [[0, 24, 36], [0, 0, TNOW - 4], 42] : [[-20, 20, 34], [2, 0, TNOW - 8], 36];
    return portrait ? [[10, 17, 34], [0, 1, TNOW - 22], 42] : [[-26, 24, 40], [6, 2, TNOW - 12], 34];
  }
  // Where the picture's centre sits. Desktop: on the side away from the words. Phone: full screen behind the words; the lanes
  // below the title (the upload's subject), a landscape up behind the title, where the page above the long form is open.
  let framed = null;
  function frameFor(s) {
    const y = portrait ? (s === 'lanes' ? -.2 : .2) : 0, key = `${W_}x${H_}:${y}`;
    if (key === framed) return; framed = key;
    camera.setViewOffset(W_, H_, portrait ? 0 : (rtl ? 1 : -1) * W_ * .2, y * H_, W_, H_); camera.updateProjectionMatrix();
    cutU.uC.value.set(portrait ? .5 : rtl ? .3 : .7, .5 - y);
  }
  let W_ = 0, H_ = 0, level = +(q.get('level') ?? 0), baseDpr = 1;
  const DPR = [1, .8, .66];
  function resize() {
    const w = innerWidth, h = canvas.clientHeight || innerHeight;
    if (w === W_ && h === H_) return; W_ = w; H_ = h;
    baseDpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt((w < 900 ? 1.6e6 : 2.6e6) / (w * h)));
    renderer.setPixelRatio(baseDpr * DPR[level]); renderer.setSize(w, h, false);
    aspect = w / h; portrait = aspect < 1; camera.aspect = aspect;
    // Desktop: the picture's centre on the side away from the words. Phone: full screen, centred, behind the words.
    frameFor(''); cutU.uRes.value.set(w, h);

    if (still) draw();
  }

  // ------------------------------------------------------------ one frame
  let shown = false, calls = 0, tris = 0, lastShown = '';
  function update(snap) {
    const t = T.t, dt = T.dt, a = snap ? 1 : 1 - Math.exp(-dt * 7);
    lanes.forEach((l, i) => {
      const lit = l.kind === 2 ? (still || l.readyAt < 0 ? 1 : smooth((t - l.readyAt) / .45)) : 0;
      const locked = l.lockAt !== -1, flash = locked && l.lockAt >= 0 && !still ? Math.exp(-(t - l.lockAt) * 5) : 0;
      uL.value[i].set(l.dur * S, lit, l.kind, view === 'upload' ? sent[i] ?? 0 : 0); uB.value[i].set(flash, locked ? 1 : 0, 0, 0);
    });
    uT.value = still ? 3 : t;
    uGain.value = !portrait ? 1 : view === 'upload' || view === 'job' ? .85 : .5;          // phone: quieter behind a form
    uCheck.value += ((checking ? 1 : 0) - uCheck.value) * (still ? 1 : 1 - Math.exp(-dt * 10));
    const total = lanes.reduce((x, l) => x + (l.file?.size || 0), 0), got = lanes.reduce((x, l, i) => x + (l.file?.size || 0) * Math.min(1, sent[i] ?? 0), 0);
    upP += ((checking ? 1 : total ? got / total : 0) - upP) * (snap ? 1 : 1 - Math.exp(-dt * 3));
    // range: the mix (Ready), else the reference; about 150 s of it in view, the slit moving through the whole mix in 60 s
    const tex = view !== 'calm' && mixTex ? mixTex : refTex, dur = tex?.userData.dur ?? 1, isMix = tex === mixTex;
    uS.value = tex; uDur.value = dur; uLs.value = isMix ? 194 / Math.min(dur, 150) : 22;
    const speed = isMix ? Math.max(1, dur / 60) : 1;
    const rowSec = (Z0 - Z1) / TROWS / uLs.value, kk = Math.floor(t * speed / rowSec), frac = t * speed / rowSec - kk;
    uTT.value = still ? dur * .3 : kk * rowSec; land.position.z = still ? 0 : frac * rowSec * uLs.value;
    const [p, tg, f] = pose(); wantP.set(...p); wantT.set(...tg);
    P.lerp(wantP, a); Tg.lerp(wantT, a); fov += (f - fov) * a;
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
    lastShown = showing; frameFor(showing);
    renderer.toneMappingExposure = view === 'calm' ? 1 : 1.05;
    renderer.render(scene, camera); calls = renderer.info.render.calls; tris = renderer.info.render.triangles;
    if (cutK < 1) {
      const fade = smooth(1 - Math.abs(cutK - .5) * 2.2), A = SHAPES[cutFrom], B = SHAPES[station];
      cutU.uFade.value = clamp(fade); cutU.uX.value = clamp(cutK);
      cutU.uA.value.set(A[0], A[1], .4, 0); cutU.uB.value.set(B[0], B[1], .4, 0);
      renderer.autoClear = false; renderer.render(cutScene, flat); renderer.autoClear = true;
    } else cutAt = -1;
    if (!shown) { shown = true; root.classList.add('w-live'); dimmed = -1; dim(); }
  }

  // ------------------------------------------------------------ loop, quality ladder, stats
  const log = new Float32Array(240); let logN = 0, last = 0, settle = 0, lastScroll = 0; const all = [], js = [];
  // Phone: the world runs full screen behind the words and quietens as the page scrolls into the reading.
  // Set on the canvas itself, and only when it changes: a custom property on <html> would restyle the whole page each scroll.
  let dimmed = -1;
  const dim = () => { const v = portrait ? Math.round(Math.min(1, scrollY / (innerHeight * .35)) * 40) / 40 : 0; if (v !== dimmed) { dimmed = v; canvas.style.opacity = shown ? String(1 - v * .55) : ''; } };
  addEventListener('scroll', () => { lastScroll = performance.now(); dim(); }, { passive: true });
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
  window.__stats = () => { const s = [...all].sort((a, b) => a - b), j = [...js].sort((a, b) => a - b); return { frames: s.length, rafHz: s.length ? Math.round(1000 / pct(s, .5)) : 0, p50: pct(s, .5), p95: pct(s, .95), p99: pct(s, .99), worst: +(s[s.length - 1] ?? 0).toFixed(1), over17pct: +(100 * s.filter((v) => v > 17.5).length / (s.length || 1)).toFixed(2), over25pct: +(100 * s.filter((v) => v > 25).length / (s.length || 1)).toFixed(2), jsP50: pct(j, .5), jsP95: pct(j, .95), calls, tris, level, dpr: +renderer.getPixelRatio().toFixed(2), canvas: [canvas.width, canvas.height], station, mix: !!mixTex }; };
  window.__reset = () => { all.length = 0; js.length = 0; };
  const hud = q.has('hud') ? Object.assign(document.body.appendChild(document.createElement('pre')), { style: 'position:fixed;left:8px;bottom:8px;z-index:99;font:11px/1.3 monospace;color:#9f9;background:#000a;padding:6px;pointer-events:none;margin:0' }) : null;
  const statsText = () => { const r = window.__stats(); return `${r.rafHz} Hz  p50 ${r.p50}  p95 ${r.p95}  worst ${r.worst} ms\njs p95 ${r.jsP95} ms  ${r.station}\nlevel ${r.level}  dpr ${r.dpr}  ${r.canvas.join('x')}  draws ${r.calls}  tris ${r.tris}`; };

  addEventListener('sbworld', sync);
  addEventListener('resize', resize);
  resize(); dim();
  for (const t of [grain, tW]) renderer.initTexture(t);
  renderer.compile(scene, camera); renderer.compile(cutScene, flat);          // every program now, not at its first cut
  sync();
  if (capture) {          // deterministic stepping for stills and clips: time is set from outside, one frame per call
    window.__wseek = async (t) => { T.dt = 1 / 60; T.t = t; draw(false); renderer.getContext().finish(); return window.__stats(); };
    window.__wready = () => queue.then(() => true);
  } else if (still) draw(true);
  else requestAnimationFrame(frame);
  window.__world = true;
}
