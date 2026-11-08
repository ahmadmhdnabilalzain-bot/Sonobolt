// The Driver: a club sub in macro, moved by the low band of a real mix. Cone excursion = measured low-band envelope plus the
// low-passed signal itself, sampled at the frame. No audio plays; the numbers are measured. Surround, highlights, shadow all follow it.
import * as THREE from 'three';
// In the page: "The stage is still yours." It opens face-on to the wall of drivers, the centre frame on the cut's ring,
// moves in to the cone at its edge, and ends face-on to the dust cap, whose ring the next cut shrinks to a point.
import { breathe, grainTexture, makeEnv, cameraPath, disposeScene, clamp, lerp } from '../lib/core.js';
import { M, at } from '../lib/data.js';
import subEnv from 'mix:subEnv';
import subSig from 'mix:subSig';

const sub = (t) => at(subEnv, t * M.lvRate);
const subRaw = (t) => at(subSig, t * M.lvRate) * 2 - 1;

const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const R = { cap: 7.6, cone: 18.6, sur: 21.6, gasket: 22.6, frame: 25.4 };

// The cross-section of the driver, from the centre out. Each ring: r, z, moving weight, region.
function profile(detail) {
  const rings = [];
  const add = (r, z, w, reg) => rings.push({ r, z, w, reg });
  const capN = Math.ceil(12 * detail), coneN = Math.ceil(30 * detail), surN = Math.ceil(14 * detail);
  const capZ = -9.6, capH = 2.5;
  add(0.001, capZ + capH, 1, 0);
  for (let i = 1; i <= capN; i++) { const r = R.cap * i / capN; add(r, capZ + capH * Math.sqrt(1 - (r / (R.cap * 1.02)) ** 2) - .15, 1, 0); }
  const coneZ = (r) => { const u = (r - R.cap) / (R.cone - R.cap); let z = lerp(capZ - .35, -.5, Math.pow(u, 1.12)); if (u > .62 && detail > 1) z += .1 * Math.sin((u - .62) / .38 * Math.PI * 6) * (1 - Math.abs((u - .81) / .19) ** 3); return z; };
  add(R.cap - .02, capZ - .35 + .22, 1, 1);
  for (let i = 0; i <= coneN; i++) { const r = lerp(R.cap, R.cone, i / coneN); add(r, coneZ(r), 1, 1); }
  for (let i = 0; i <= surN; i++) { const a = i / surN, r = lerp(R.cone, R.sur, a), arc = Math.sin(a * Math.PI); add(r, lerp(-.5, .25, a) + arc * 1.55, Math.cos(a * Math.PI / 2) ** 1.5, 2); }
  add(R.sur, .3, 0, 3); add(R.sur + .14, .62, 0, 3); add(R.gasket - .1, .68, 0, 3); add(R.gasket, .58, 0, 3);
  add(R.gasket, .58, 0, 4); add(R.gasket + .22, 1.0, 0, 4); add(R.gasket + .5, 1.1, 0, 4); add(R.frame - .3, 1.05, 0, 4); add(R.frame, .55, 0, 4); add(R.frame + .1, -.2, 0, 4);
  return rings;
}

function lathe(rings, seg) {
  const n = rings.length, pos = new Float32Array(n * (seg + 1) * 3), d = new Float32Array(n * (seg + 1) * 4), idx = [];
  for (let j = 0; j < n; j++) {
    const a = rings[Math.max(0, j - 1)], b = rings[j], c = rings[Math.min(n - 1, j + 1)];
    const p = a.reg === b.reg ? a : b, q = c.reg === b.reg ? c : b, dr = Math.max(q.r - p.r, 1e-4);
    const slope = q.r > p.r ? (q.z - p.z) / dr : 0, dw = q.r > p.r ? (q.w - p.w) / dr : 0;
    for (let i = 0; i <= seg; i++) { const th = i / seg * Math.PI * 2, o = j * (seg + 1) + i; pos.set([Math.cos(th) * b.r, Math.sin(th) * b.r, b.z], o * 3); d.set([slope, b.w, dw, b.reg], o * 4); }
  }
  for (let j = 0; j < n - 1; j++) { if (rings[j].r === rings[j + 1].r && rings[j].z === rings[j + 1].z) continue; for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + seg + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aD', new THREE.BufferAttribute(d, 4)); g.setIndex(idx);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 30); return g;
}

function capArt() {
  const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 512, 512);
  g.translate(256, 256); g.scale(1.0, 1.0); g.translate(-48, -48); g.fillStyle = '#fff'; g.fill(new Path2D(SLIT));
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; return t;
}

const GRID = (() => { const a = []; for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) if (x || y) a.push([x * 60, y * 60]); return a; })().filter(([x, y]) => Math.abs(x) <= 60 || Math.abs(y) <= 60).slice(0, 12);

export default async function create(renderer) {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 4, 800);
  const grain = grainTexture(256, 26), art = capArt(); await breathe();
  const envRT = makeEnv(renderer, [
    { at: [-22, 34, 22], w: 40, h: 7, i: 15 },      // key strip, high and left
    { at: [4, 26, 58], w: 70, h: 30, i: 1.5 },      // broad front-top sheet: the conic sheen on the paper
    { at: [38, -10, 16], w: 7, h: 46, i: 7, c: 0xe6ecff },  // thin rim on the right
    { at: [0, -30, 34], w: 44, h: 6, i: .9 },       // low fill
    { at: [0, 0, 60], w: 18, h: 18, i: .22 },
  ]);
  scene.environment = envRT.texture; await breathe();
  const own = [envRT, grain, art];

  const uX = { value: 0 }, uXn = { value: 0 };
  const coneM = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 0, roughness: .5, dithering: true });
  coneM.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { uX, tGrain: { value: grain }, tArt: { value: art } });
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aD;uniform float uX;varying vec3 vP;varying float vReg;varying float vMove;`)
      .replace('#include <beginnormal_vertex>', `float rr_=length(position.xy)+1e-4;vec2 dir_=position.xy/rr_;float sl_=aD.x+uX*aD.z;vec3 objectNormal=normalize(vec3(-sl_*dir_,1.));`)
      .replace('#include <begin_vertex>', `vec3 transformed=position;transformed.z+=uX*aD.y;vP=transformed;vReg=aD.w;vMove=aD.y;`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D tGrain,tArt;uniform float uX;varying vec3 vP;varying float vReg;varying float vMove;
float rR,thT,fibre,reg,paint,speck;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
rR=length(vP.xy);thT=atan(vP.y,vP.x)/6.28318;reg=vReg;
vec4 gr=texture2D(tGrain,vec2(rR*.018,thT*9.));fibre=gr.r;speck=gr.b;
vec3 base=vec3(.035);paint=0.;
if(reg<.5){base=vec3(.016);vec2 uv=vP.xy/(7.6*2.)+.5;paint=texture2D(tArt,vec2(uv.x,uv.y)).r;base=mix(base,vec3(.8),paint);}
else if(reg<1.5){base=vec3(.055+.05*fibre);}
else if(reg<2.5){base=vec3(.03);}
else if(reg<3.5){base=vec3(.02+.008*speck);}
else{base=vec3(.05+.02*speck);}
diffuseColor.rgb=base;`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor=reg<.5?mix(.3,.5,paint):reg<1.5?.5+.2*fibre:reg<2.5?.36:reg<3.5?.72:.42+.2*speck;`)
      .replace('#include <metalnessmap_fragment>', `float metalnessFactor=reg>3.5?.75:0.;`)
      .replace('#include <normal_fragment_maps>', `if(reg>.5&&reg<1.5){vec2 tn=normalize(vec2(-vP.y,vP.x));normal=normalize(normal+(viewMatrix*vec4(tn*(fibre-.5)*.2,0.,0.)).xyz);}
else if(reg>3.5){normal=normalize(normal+(viewMatrix*vec4((speck-.5)*.06,(fibre-.5)*.06,0.,0.)).xyz);}`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
// Baked-in-the-shader light: the frame's rim throws a crescent onto the cone, and it moves as the cone moves. No shadow map.
float rec=max(0.,.4-vP.z);vec2 sp=vP.xy+vec2(.56,-.62)*rec*.95;float sh=1.-smoothstep(19.,21.5,length(sp));
float ao=reg<.5?mix(.5,1.,(1.-smoothstep(5.5,7.8,rR))):reg<1.5?mix(.3,1.,smoothstep(7.6,12.5,rR)):1.;
float valley=reg>1.5&&reg<2.5?mix(.55,1.,sin(clamp((rR-18.6)/3.,0.,1.)*3.1416)):1.;
float lit=(.3+.7*sh)*ao*valley;reflectedLight.indirectDiffuse*=lit;reflectedLight.indirectSpecular*=lit;`);
  };
  const hi = new THREE.Mesh(lathe(profile(2), 128), coneM); scene.add(hi);
  const lo = new THREE.InstancedMesh(lathe(profile(.4), 40), coneM, GRID.length); lo.frustumCulled = false;
  const m4 = new THREE.Matrix4(); GRID.forEach(([x, y], i) => lo.setMatrixAt(i, m4.makeTranslation(x, y, 0))); scene.add(lo);

  // The cabinet front: one sheet with a hole for each driver. Sprayed black, the way real boxes are.
  const sh = new THREE.Shape(); sh.moveTo(-400, -400); sh.lineTo(400, -400); sh.lineTo(400, 400); sh.lineTo(-400, 400);
  for (const [x, y] of [[0, 0], ...GRID]) { const h = new THREE.Path(); h.absarc(x, y, R.frame - .4, 0, Math.PI * 2, true); sh.holes.push(h); }
  const baffleM = new THREE.MeshStandardMaterial({ color: 0x0b0b0c, metalness: 0, roughness: .62, dithering: true });
  baffleM.onBeforeCompile = (s) => {
    s.uniforms.tGrain = { value: grain };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vB;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvB=position.xy;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tGrain;varying vec2 vB;')
      .replace('#include <normal_fragment_maps>', `vec4 g2=texture2D(tGrain,vB*.17);normal=normalize(normal+vec3(g2.b-.5,g2.g-.5,0.)*.3);`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
vec2 c_=vB-floor(vB/60.+.5)*60.;float d_=length(c_);float rg=smoothstep(26.,28.5,d_);reflectedLight.indirectSpecular*=.45+.55*rg;reflectedLight.indirectDiffuse*=.45+.55*rg;`);
  };
  const baffle = new THREE.Mesh(new THREE.ShapeGeometry(sh, 40), baffleM); baffle.position.z = -.2; scene.add(baffle);

  // Bolts on every frame: socket heads, 8 per driver.
  const boltG = new THREE.CylinderGeometry(.62, .68, .42, 18, 1); boltG.rotateX(Math.PI / 2); boltG.translate(0, 0, 1.25);
  const boltM = new THREE.MeshStandardMaterial({ color: 0x4a4a4e, metalness: 1, roughness: .32 });
  boltM.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvO=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;').replace('#include <map_fragment>', `#include <map_fragment>
float hexd=max(abs(vO.x)*.866+abs(vO.y)*.5,abs(vO.y));diffuseColor.rgb*=vO.z>1.44?mix(.02,1.,smoothstep(.27,.31,hexd)):1.;`); };
  const nB = 8 * (GRID.length + 1), bolts = new THREE.InstancedMesh(boltG, boltM, nB); bolts.frustumCulled = false;
  { let n = 0; for (const [x, y] of [[0, 0], ...GRID]) for (let k = 0; k < 8; k++) { const a = (k + .5) / 8 * Math.PI * 2; bolts.setMatrixAt(n++, m4.makeTranslation(x + Math.cos(a) * 24.05, y + Math.sin(a) * 24.05, 0)); } }
  scene.add(bolts);

  // Dust in the air in front of the cone. The air moves with it.
  const nD = 140, dP = new Float32Array(nD * 4); for (let i = 0, s = 11; i < nD; i++) { const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647; const a = rnd() * 6.283, r = Math.sqrt(rnd()) * 26; dP.set([Math.cos(a) * r, Math.sin(a) * r, 2 + rnd() * 26, rnd()], i * 4); }
  const dG = new THREE.BufferGeometry(); dG.setAttribute('position', new THREE.BufferAttribute(dP, 4)); dG.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 90);
  const uT = { value: 0 }, uPx = { value: 2 };
  const dust = new THREE.Points(dG, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, uniforms: { uX, uT, uPx },
    vertexShader: `uniform float uX,uT,uPx;varying float vA;attribute vec4 position4;void main(){vec4 p0=vec4(position,1.);float s=fract(float(gl_VertexID)*.137);vec3 p=p0.xyz;p.xy+=vec2(sin(uT*.13+s*40.),cos(uT*.11+s*23.))*2.2;p.z+=uX*(1.6-p.z*.03)+sin(uT*.2+s*11.)*1.5;
vec4 mv=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*mv;float d=-mv.z;gl_PointSize=clamp(uPx*(1.+s*2.)*70./d,1.,18.);float key=smoothstep(-30.,16.,-p.x*.5+p.y);vA=(.1+.5*s)*key*smoothstep(4.,16.,d);}`,
    fragmentShader: `varying float vA;void main(){vec2 c=gl_PointCoord*2.-1.;float a=exp(-dot(c,c)*3.2)*vA;gl_FragColor=vec4(vec3(.92,.94,1.)*a,1.);}` }));
  dust.material.vertexShader = dust.material.vertexShader.replace('attribute vec4 position4;', ''); dG.setAttribute('position', new THREE.BufferAttribute(dP.filter((_, i) => i % 4 !== 3), 3)); scene.add(dust);

  // Face-on at both ends. Distances put the centre frame (radius 25.4) and the dust cap (7.6) at the cut's ring: 0.26 of the short side.
  const path = cameraPath({
    phone: [
      { u: 0, p: [0, 0, 309], t: [0, 0, 0], fov: 38, focus: [309, 220, .0012] },
      { u: .5, p: [19, -38, 50], t: [2, 7, -4], fov: 38, focus: [60, 34, .009] },
      { u: 1, p: [0, 0, 92], t: [0, 0, -7], fov: 38, focus: [99, 40, .004] },
    ],
    wide: [
      { u: 0, p: [0, 0, 142], t: [0, 0, 0], fov: 38, focus: [142, 120, .0012] },
      { u: .5, p: [34, -24, 42], t: [-13, 1, -3], fov: 34, focus: [60, 30, .007] },
      { u: 1, p: [0, 0, 42.5], t: [0, 0, -7], fov: 38, focus: [49, 25, .004] },
    ],
  });

  // Cone: a fast forward kick from the envelope, and the signal itself on top, as a camera sees a real sub.
  let env = 0;
  const update = (s, u) => {
    const e = sub(s.t), r = subRaw(s.t);
    env = e > env ? e : Math.max(e, env - s.dt * 3.6);
    uX.value = 2.9 * Math.pow(env, 1.5) + .75 * r * env - .35; uT.value = s.abs; uPx.value = renderer.getPixelRatio();
    path(camera, u, s, s.portrait ? .9 : 1.6);
    scene.environmentRotation.z = -s.px * .22; scene.environmentRotation.x = s.py * .08;
  };
  return { scene, camera, exposure: 1.1, vignette: .8, update, own, dispose: () => disposeScene(scene, own) };
}
