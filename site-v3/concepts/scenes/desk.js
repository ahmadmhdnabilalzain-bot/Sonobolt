// The Desk: a DJ mixer whose motorised faders, EQ knobs and level meters are moved by a real mix's measured numbers.
// Fader = deck's measured one-bar level. EQ knobs = deck's measured band levels against that band's own norm. Meter = 30 ms level.
// Those are honest readings of what the mix did, shown on a desk. The engine itself has no fader.
import * as THREE from 'three';
// In the page: the hero and "Your songs. One mix.", then the camera drops onto channel 1's lit meter, which becomes the line of the first cut.
import { breathe, grainTexture, makeEnv, cameraPath, disposeScene, clamp, lerp, smooth } from '../lib/core.js';
import { M, at } from '../lib/data.js';
import lvA from 'mix:lvA';
import lvB from 'mix:lvB';
import rdA from 'mix:rdA';
import rdB from 'mix:rdB';
import spec40 from 'mix:spec40';

// dB in the meter's range, deck 0 or 1.
const level = (d, t) => at(d ? lvB : lvA, t * M.lvRate) * 60 - 60;
// One-bar measured level, dB. band 0 full, 1 low, 2 mid, 3 high.
const ride = (d, band, t) => at(d ? rdB : rdA, t * M.rdRate, 4, band) * 60 - 60;
// The analyser's 40 bands, 0..1.
const bridgeAt = (t, c) => { const m = spec40.length / 40 | 0, i = Math.min(m - 1, Math.max(0, t * M.specRate | 0)); return spec40[i * 40 + c] / 255; };

const SLIT = 'M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z';
const CH = [-10.5, -3.5, 3.5, 10.5];
const PANEL = { x0: -16, x1: 16, z0: -25, z1: 18 };
const PX = 64; // silkscreen pixels per cm
const KZ = [-20.4, -15.6, -11.4, -7.2], KX = -0.5;
const FADER = { z0: -1.2, z1: 10.4 };
const XF = { z: 14.6, x0: -6, x1: 6 };
const LED = { x: 2.55, z0: -1.1, z1: 10.3, n: 16 };

function silkscreen() {
  const W = Math.round((PANEL.x1 - PANEL.x0) * PX), H = Math.round((PANEL.z1 - PANEL.z0) * PX);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  const X = (x) => (x - PANEL.x0) * PX, Z = (z) => (z - PANEL.z0) * PX;
  g.fillStyle = 'rgb(0,255,0)'; g.fillRect(0, 0, W, H);
  // Ambient occlusion, green channel, around everything that stands proud.
  const blob = (x, z, r, a) => { const q = g.createRadialGradient(X(x), Z(z), r * PX * .45, X(x), Z(z), r * PX); q.addColorStop(0, `rgba(0,0,0,${a})`); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(X(x - r), Z(z - r), r * 2 * PX, r * 2 * PX); };
  for (const cx of CH) for (const kz of KZ) blob(cx + KX, kz + .28, kz === KZ[0] ? 1.5 : 2.05, .9);
  // Gloss windows behind the LEDs, blue channel.
  g.globalCompositeOperation = 'lighter'; g.fillStyle = 'rgb(0,0,255)';
  for (const cx of CH) g.fillRect(X(cx + LED.x - .34), Z(LED.z0 - .35), .68 * PX, (LED.z1 - LED.z0 + .7) * PX);
  // Silkscreen, red channel.
  g.fillStyle = 'rgb(255,0,0)'; g.strokeStyle = 'rgb(255,0,0)'; g.textAlign = 'center'; g.textBaseline = 'middle';
  const label = (t, x, z, cm = .3, w = 500) => { g.font = `${w} ${cm * PX}px "Host Grotesk"`; g.fillText(t, X(x), Z(z)); };
  const labels = ['GAIN', 'HI', 'MID', 'LOW'];
  CH.forEach((cx, ci) => {
    label(String(ci + 1), cx + KX, PANEL.z0 + 1.5, .62);
    KZ.forEach((kz, i) => {
      const R = i ? 1.72 : 1.28;
      label(labels[i], cx + KX, kz - R - .42, .29);
      // knob scale: eleven ticks over 300 degrees
      for (let k = 0; k <= 10; k++) { const a = (-150 + 30 * k) * Math.PI / 180, r0 = R, r1 = R + (k % 5 === 0 ? .26 : .15); g.lineWidth = (k === 5 ? .05 : .032) * PX; g.beginPath(); g.moveTo(X(cx + KX + Math.sin(a) * r0), Z(kz - Math.cos(a) * r0)); g.lineTo(X(cx + KX + Math.sin(a) * r1), Z(kz - Math.cos(a) * r1)); g.stroke(); }
    });
    label('CUE', cx + KX, -5.0 + .05, .24);
    // fader scale
    const marks = ['10', '', '8', '', '6', '', '4', '', '2', '', '0'];
    marks.forEach((m, k) => { const z = lerp(FADER.z0 + .3, FADER.z1 - .3, k / 10), big = m !== ''; g.lineWidth = (big ? .045 : .03) * PX; for (const s of [-1, 1]) { g.beginPath(); g.moveTo(X(cx + s * .42), Z(z)); g.lineTo(X(cx + s * (big ? 1.12 : .86)), Z(z)); g.stroke(); } if (m) label(m, cx - 1.62, z, .29); });
    // meter scale
    const db = ['+9', '', '+6', '', '+3', '', '0', '', '-3', '', '-6', '', '-9', '', '-15', '-24'];
    db.forEach((m, k) => { if (m) { const z = lerp(LED.z0, LED.z1, k / (LED.n - 1)); g.textAlign = 'left'; label(m, cx + LED.x + .56, z, .19); g.textAlign = 'center'; } });
  });
  // crossfader
  for (let k = 0; k <= 12; k++) { const x = lerp(XF.x0 + .4, XF.x1 - .4, k / 12); g.lineWidth = (k % 6 === 0 ? .05 : .03) * PX; g.beginPath(); g.moveTo(X(x), Z(XF.z + (k % 6 === 0 ? .55 : .5))); g.lineTo(X(x), Z(XF.z + (k % 6 === 0 ? 1.15 : .82))); g.stroke(); }
  label('A', XF.x0 - .9, XF.z, .42); label('B', XF.x1 + .9, XF.z, .42);
  // the mark, once
  const p = new Path2D(SLIT); g.save(); g.translate(X(11.8), Z(14.0)); g.scale(.027 * PX, .027 * PX); g.fill(p); g.restore();
  const t = new THREE.CanvasTexture(c); t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t;
}

function panelGeometry() {
  const { x0, x1, z0, z1 } = PANEL;
  const s = new THREE.Shape(); s.moveTo(x0, -z1); s.lineTo(x1, -z1); s.lineTo(x1, -z0); s.lineTo(x0, -z0);
  const slot = (ax, az, bx, bz) => { const h = new THREE.Path(); h.moveTo(ax, -bz); h.lineTo(bx, -bz); h.lineTo(bx, -az); h.lineTo(ax, -az); s.holes.push(h); };
  for (const cx of CH) slot(cx - .17, FADER.z0, cx + .17, FADER.z1);
  slot(XF.x0, XF.z - .17, XF.x1, XF.z + .17);
  const g = new THREE.ExtrudeGeometry(s, { depth: 1.2, bevelEnabled: true, bevelThickness: .035, bevelSize: .035, bevelOffset: 0, bevelSegments: 2, curveSegments: 2 });
  g.rotateX(-Math.PI / 2); g.translate(0, -1.2, 0); return g;
}

function capGeometry() {
  // Side profile: a dished top between two lips, the classic long-throw shape. Extruded across the width.
  const L = 1.05, H = 1.42, s = new THREE.Shape();
  s.moveTo(-L, 0); s.lineTo(L, 0); s.lineTo(L * .98, H * .72); s.bezierCurveTo(L * .95, H * 1.02, L * .72, H * 1.04, L * .6, H * .96); s.bezierCurveTo(L * .3, H * .74, -L * .3, H * .74, -L * .6, H * .96); s.bezierCurveTo(-L * .72, H * 1.04, -L * .95, H * 1.02, -L * .98, H * .72);
  const g = new THREE.ExtrudeGeometry(s, { depth: 1.5, bevelEnabled: true, bevelThickness: .07, bevelSize: .06, bevelSegments: 3, curveSegments: 10 });
  g.translate(0, 0, -.75); g.rotateY(Math.PI / 2); g.translate(0, .05, 0); return g;
}

function knobGeometry(R, H) {
  // Rubber grip with knurling, a skirt, a metal top. Local y up; pointer is along -z.
  const ring = [[0, H], [R * .7, H], [R * .72, H - .03], [R * .78, H - .1], [R * .84, H - .28], [R * .87, H * .34], [R * .9, H * .3], [R * 1.18, H * .15], [R * 1.2, H * .08], [R * 1.17, 0]];
  const seg = 120, rows = ring.length, pos = [], idx = [], kind = [];
  for (let j = 0; j < rows; j++) for (let i = 0; i <= seg; i++) {
    const a = i / seg * Math.PI * 2; let r = ring[j][0]; const y = ring[j][1];
    if (j >= 4 && j <= 5) r *= 1 + .028 * (Math.cos(a * 30) > 0 ? 1 : -1) * .9;
    pos.push(Math.sin(a) * r, y, -Math.cos(a) * r); kind.push(j <= 1 ? 1 : 0);
  }
  for (let j = 0; j < rows - 1; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + seg + 1; idx.push(a, a + 1, b, a + 1, b + 1, b); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('aTop', new THREE.Float32BufferAttribute(kind, 1)); g.setIndex(idx); g.computeVertexNormals(); return g;
}

const addVarying = (shader, decl, vsBody) => {
  shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>\n${decl}`).replace('#include <project_vertex>', `#include <project_vertex>\n${vsBody}`);
  shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\n${decl}`);
};

export default async function create(renderer) {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 1, 300);
  const grain = grainTexture(256, 28); await breathe();
  const envRT = makeEnv(renderer, [
    { at: [0, 24, -34], w: 56, h: 6, i: 7, c: 0xfffaf4 },       // long softbox behind and above: the sheen on the panel
    { at: [-34, 20, 6], w: 6, h: 40, i: 9, c: 0xfff8f0 },        // strip camera left: edges of caps and chamfers
    { at: [30, 12, 12], w: 6, h: 30, i: 4.2, c: 0xbfd0ff },
    { at: [0, 60, 12], w: 34, h: 18, i: .9 },       // top fill
  ]);
  scene.environment = envRT.texture; await breathe(); scene.environmentIntensity = 1;
  scene.environmentRotation.y = 0;

  const silk = silkscreen();
  const own = [grain, envRT, silk];
  const uCaps = { value: new Float32Array(5) };

  // Panel: black anodised brushed metal, silkscreen and gloss windows from one texture.
  const panelM = new THREE.MeshStandardMaterial({ color: 0x151518, metalness: .88, roughness: .38, dithering: true });
  panelM.onBeforeCompile = (s) => {
    s.uniforms.tSilk = { value: silk }; s.uniforms.tGrain = { value: grain }; s.uniforms.uCaps = uCaps;
    addVarying(s, 'varying vec3 vW;', 'vW=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D tSilk,tGrain;uniform float uCaps[5];
vec4 sk;float vz;`)
      .replace('#include <map_fragment>', `#include <map_fragment>
vec2 pu=vec2((vW.x+16.)/32.,(vW.z+25.)/43.);sk=texture2D(tSilk,vec2(pu.x,1.-pu.y));
vec4 gr=texture2D(tGrain,vW.zx*vec2(.02,.95));
vz=1.-smoothstep(-.3,-.02,vW.y);
diffuseColor.rgb=mix(diffuseColor.rgb*(.94+.12*gr.r),vec3(.74),sk.r);`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor=mix(mix(roughness+(gr.g-.5)*.1,.68,sk.r),.08,sk.b*(1.-sk.r));`)
      .replace('#include <metalnessmap_fragment>', `float metalnessFactor=mix(mix(metalness,0.,sk.r),.0,sk.b);`)
      .replace('#include <normal_fragment_maps>', `normal=normalize(normal+(viewMatrix*vec4(0.,0.,(gr.r-.5)*.03*(1.-sk.b),0.)).xyz);`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
float occ=sk.g;occ*=1.-vz;reflectedLight.indirectSpecular*=1.-.86*sk.b*(1.-sk.r);
// Soft analytic shadow under each cap, offset away from the key light. No shadow map.
for(int i=0;i<4;i++){float cx=-10.5+7.*float(i);vec2 d=vec2(vW.x-cx-.22,vW.z-uCaps[i]-.5);vec2 q=abs(d)-vec2(.95,1.35);float sd=length(max(q,0.))+min(max(q.x,q.y),0.);occ*=1.-.82*(1.-smoothstep(-.25,1.05,sd));}
{vec2 d=vec2(vW.x-uCaps[4]-.2,vW.z-14.6-.5);vec2 q=abs(d)-vec2(1.35,.95);float sd=length(max(q,0.))+min(max(q.x,q.y),0.);occ*=1.-.82*(1.-smoothstep(-.25,1.05,sd));}
reflectedLight.indirectDiffuse*=occ;reflectedLight.indirectSpecular*=occ;`);
  };
  const panel = new THREE.Mesh(panelGeometry(), panelM); scene.add(panel);
  const under = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: 0x08080a, metalness: .2, roughness: .75, envMapIntensity: .22, dithering: true }));
  under.rotation.x = -Math.PI / 2; under.position.y = -1.3; scene.add(under);

  // Fader caps, with a white index line in the dish, and the stem into the slot.
  const capM = new THREE.MeshStandardMaterial({ color: 0x18181b, metalness: .05, roughness: .34, dithering: true });
  capM.onBeforeCompile = (s) => {
    addVarying(s, 'varying vec3 vL;', 'vL=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
float ln=(1.-smoothstep(.04,.058,abs(vL.z)))*smoothstep(.22,.26,vL.y);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.9),ln);`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor=mix(roughness,.5,ln);`);
  };
  const caps = new THREE.InstancedMesh(capGeometry(), capM, 5); caps.frustumCulled = false; caps.instanceMatrix.setUsage(THREE.DynamicDrawUsage); scene.add(caps);
  const stemG = new THREE.BoxGeometry(.12, 1.4, .4); stemG.translate(0, -.6, 0);
  const stems = new THREE.InstancedMesh(stemG, new THREE.MeshStandardMaterial({ color: 0x0c0c0d, metalness: .6, roughness: .5 }), 5); stems.frustumCulled = false; stems.instanceMatrix.setUsage(THREE.DynamicDrawUsage); scene.add(stems);

  // Knobs: 4 x 4. Rubber grip, spun metal top, pointer line.
  const knobM = new THREE.MeshStandardMaterial({ color: 0x141416, metalness: 0, roughness: .44, dithering: true });
  knobM.onBeforeCompile = (s) => {
    s.uniforms.tGrain = { value: grain };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float aTop;varying float vT;varying vec3 vL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvT=aTop;vL=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vT;varying vec3 vL;uniform sampler2D tGrain;float ptr,top;')
      .replace('#include <map_fragment>', `#include <map_fragment>
top=step(.5,vT);float rr=length(vL.xz);
ptr=(1.-smoothstep(.042,.062,abs(vL.x)))*step(vL.z,-.1)*smoothstep(.08,.1,-vL.z);
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.34,.34,.36),top);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.95),ptr);`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=mix(mix(roughness,.3,top),.5,ptr);')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor=top*(1.-ptr);')
      .replace('#include <normal_fragment_maps>', `if(top>.5){float ang=atan(vL.x,vL.z);float n=texture2D(tGrain,vec2(ang*7.,rr*.04)).r-.5;vec2 dir=normalize(vL.xz+1e-4);normal=normalize(normal+(viewMatrix*vec4(dir.x*n*.22,0.,dir.y*n*.22,0.)).xyz);}`);
  };
  const knobGBig = knobGeometry(1.32, 1.5), knobGSmall = knobGeometry(.98, 1.3);
  const knobs = new THREE.InstancedMesh(knobGBig, knobM, 12), trims = new THREE.InstancedMesh(knobGSmall, knobM, 4);
  knobs.frustumCulled = trims.frustumCulled = false; knobs.instanceMatrix.setUsage(THREE.DynamicDrawUsage); trims.instanceMatrix.setUsage(THREE.DynamicDrawUsage); scene.add(knobs, trims);

  // Cue buttons: lit rubber, on while the deck is in the mix.
  const cueG = new THREE.BoxGeometry(1.7, .36, .86, 1, 1, 1); cueG.translate(0, .18, 0);
  const cueM = new THREE.MeshStandardMaterial({ color: 0x1a1a1c, roughness: .55, metalness: 0, emissive: 0xffffff, dithering: true });
  cueM.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float aOn;varying float vOn;varying vec3 vCu;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvOn=aOn;vCu=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vOn;varying vec3 vCu;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance=vec3(1.,.5,.12)*vOn*1.8*(1.-smoothstep(.07,.12,abs(vCu.z)))*(1.-smoothstep(.62,.68,abs(vCu.x)))*step(.3,vCu.y);');
  };
  cueG.setAttribute('aOn', new THREE.InstancedBufferAttribute(new Float32Array(4), 1).setUsage(THREE.DynamicDrawUsage));
  const cues = new THREE.InstancedMesh(cueG, cueM, 4); cues.frustumCulled = false; scene.add(cues);

  // LEDs and their own halo in one additive draw. Red only at the top, where red means something.
  const nLed = LED.n * CH.length;
  const ledG = new THREE.InstancedBufferGeometry(); const pl = new THREE.PlaneGeometry(1, 1); pl.rotateX(-Math.PI / 2);
  ledG.index = pl.index; ledG.setAttribute('position', pl.getAttribute('position')); ledG.setAttribute('uv', pl.getAttribute('uv'));
  const ledAt = new Float32Array(nLed * 3), ledOn = new Float32Array(nLed);
  for (let c = 0, n = 0; c < CH.length; c++) for (let k = 0; k < LED.n; k++, n++) { ledAt[n * 3] = CH[c] + LED.x; ledAt[n * 3 + 1] = lerp(LED.z0, LED.z1, k / (LED.n - 1)); ledAt[n * 3 + 2] = k; }
  ledG.setAttribute('aAt', new THREE.InstancedBufferAttribute(ledAt, 3)); ledG.setAttribute('aOn', new THREE.InstancedBufferAttribute(ledOn, 1).setUsage(THREE.DynamicDrawUsage)); ledG.instanceCount = nLed;
  const ledM = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
    vertexShader: `attribute vec3 aAt;attribute float aOn;varying vec2 vU;varying float vOn;varying vec3 vC;
void main(){vU=uv*2.-1.;vOn=aOn;float k=aAt.z;vC=k<2.?vec3(1.,.1,.07):k<6.?vec3(1.,.55,.12):vec3(.96,.97,1.);
vec3 p=vec3(aAt.x+position.x*2.6,.06,aAt.y+position.z*2.6);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
    fragmentShader: `varying vec2 vU;varying float vOn;varying vec3 vC;
void main(){vec2 a=abs(vU)*1.3*vec2(3.,5.)*.5;float b=length(max(a-vec2(.5,.2),0.));float core=1.-smoothstep(.0,.06,b);float halo=exp(-b*1.15)*.5;
vec3 lit=vC*(core*1.6+halo)*vOn;vec3 off=vC*core*.06;gl_FragColor=vec4(lit+off,1.);}`,
  });
  const leds = new THREE.Mesh(ledG, ledM); leds.frustumCulled = false; scene.add(leds);

  // The meter bridge behind the desk: 40 bands x 18 LEDs, a real analyser of the mix, out of focus behind the words.
  const BR = { n: 40, h: 18, x0: -26, x1: 26, y0: 1.4, y1: 20, z: -31 };
  const bG = new THREE.InstancedBufferGeometry(); const bP = new THREE.PlaneGeometry(1, 1); bG.index = bP.index; bG.setAttribute('position', bP.getAttribute('position')); bG.setAttribute('uv', bP.getAttribute('uv'));
  const nB = BR.n * BR.h, bAt = new Float32Array(nB * 3), bOn = new Float32Array(nB);
  for (let c = 0, i = 0; c < BR.n; c++) for (let k = 0; k < BR.h; k++, i++) { bAt[i * 3] = lerp(BR.x0, BR.x1, (c + .5) / BR.n); bAt[i * 3 + 1] = lerp(BR.y0, BR.y1, k / (BR.h - 1)); bAt[i * 3 + 2] = k / (BR.h - 1); }
  bG.setAttribute('aAt', new THREE.InstancedBufferAttribute(bAt, 3)); bG.setAttribute('aOn', new THREE.InstancedBufferAttribute(bOn, 1).setUsage(THREE.DynamicDrawUsage)); bG.instanceCount = nB;
  const bM = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
    vertexShader: `attribute vec3 aAt;attribute float aOn;varying vec2 vU;varying vec3 vC;void main(){vU=uv*2.-1.;float k=aAt.z;vC=(k>.86?vec3(1.,.16,.1):k>.68?vec3(1.,.62,.22):vec3(.92,.94,1.))*(.012+aOn*.32);gl_Position=projectionMatrix*modelViewMatrix*vec4(aAt.x+position.x*1.15,aAt.y+position.y*.8,${BR.z}.,1.);}`,
    fragmentShader: `varying vec2 vU;varying vec3 vC;void main(){vec2 a=abs(vU);float b=max(a.x,a.y);gl_FragColor=vec4(vC*(1.-smoothstep(.72,.98,b)),1.);}` });
  const bridge = new THREE.Mesh(bG, bM); bridge.frustumCulled = false; scene.add(bridge);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(90, 40), new THREE.MeshStandardMaterial({ color: 0x0d0d0f, metalness: .7, roughness: .5, envMapIntensity: .35, dithering: true })); wall.position.set(0, 18, BR.z - .2); scene.add(wall);
  const bLevel = new Float32Array(BR.n);

  // Motors with a touch of servo lag, so moves look driven and not scripted.
  const mt = new THREE.Matrix4(), qt = new THREE.Quaternion(), yUp = new THREE.Vector3(0, 1, 0), one = new THREE.Vector3(1, 1, 1), v = new THREE.Vector3();
  const beatLv = [-60, -60, -60, -60], faderPos = [0, 0, 0, 0], xfPos = [0], meter = [0, 0, 0, 0], peak = [0, 0, 0, 0], peakT = [0, 0, 0, 0];
  const kn = new Float32Array(16);
  const faderMap = (db) => db <= -50 ? 0 : clamp(.08 + (db + 34) / 30 * .8);   // -34 dB near the bottom, -4 dB near the top
  const servo = (cur, target, dt, rate = 7) => cur + (target - cur) * (1 - Math.exp(-dt * rate));
  const dbToFader = (db) => db <= -48 ? 0 : clamp(1 - Math.pow(clamp((-db - 6) / 42), .8) * .92);   // 1 at -6 dB, near 0 at -48
  let lastT = -1;

  // Hero, then along channel 1's meter, then straight over that meter: its lit column is the line the cut starts from.
  const path = cameraPath({
    phone: [
      { u: 0, p: [-12.6, 4.5, 16.5], t: [-7.9, 1.3, -3.5], fov: 37, focus: [13, 12, .012] },
      { u: .62, p: [-2.6, 3.5, 13], t: [-8.8, 1.0, 2.2], fov: 38, focus: [11, 8, .012] },
      { u: 1, p: [-7.95, 10.5, 8.4], t: [-7.95, 0, 4.2], fov: 46, focus: [11.3, 7, .008] },
    ],
    wide: [
      { u: 0, p: [-16, 6.4, 19], t: [-1, 0, 1.5], fov: 28, focus: [24, 15, .007] },
      { u: .62, p: [-1, 2.8, 10.5], t: [-6.6, .9, 2.6], fov: 26, focus: [9, 6, .007] },
      { u: 1, p: [-7.95, 11, 6.8], t: [-7.95, 0, 4.4], fov: 64, focus: [11.2, 7, .006] },
    ],
  });

  const update = (s, u) => {
    const t = s.t, jump = t < lastT || t - lastT > .5; lastT = t; const dt = jump ? 1 : s.dt;
    // Faders and crossfader
    for (let d = 0; d < 4; d++) {
      const db = d < 2 ? ride(d, 0, t) : -60;
      const fast = d < 2 ? level(d, t) : -60; beatLv[d] = jump ? fast : servo(beatLv[d], fast, s.dt, 7);
      faderPos[d] = servo(faderPos[d], faderMap(beatLv[d]), jump ? 1e3 : s.dt, 12);
      const z = lerp(FADER.z1 - .3, FADER.z0 + .3, faderPos[d]); uCaps.value[d] = z;
      caps.setMatrixAt(d, mt.makeTranslation(CH[d], 0, z)); stems.setMatrixAt(d, mt);
      // Meters
      const lv = d < 2 ? level(d, t) : -60; const target = clamp((lv + 31) / 23);
      meter[d] = target > meter[d] ? target : Math.max(target, meter[d] - s.dt * .9);
      if (meter[d] >= peak[d]) { peak[d] = meter[d]; peakT[d] = t; } else if (t - peakT[d] > .9 || t < peakT[d]) peak[d] = Math.max(meter[d], peak[d] - s.dt * .5);
      for (let k = 0; k < LED.n; k++) {
        const pos = 1 - k / (LED.n - 1), n = d * LED.n + k; // k=0 is the top
        const on = clamp((meter[d] - pos) * LED.n + 1), pk = Math.abs(peak[d] - pos) < .5 / (LED.n - 1) && peak[d] > .05 ? 1 : 0;
        ledOn[n] = Math.max(on, pk);
      }
      // EQ knobs: measured band level minus that deck's own full level, 0 centre, +-12 dB across the sweep. Gain follows nothing and stays put.
      const rel = (band) => d < 2 && db > -48 ? clamp((ride(d, band, t) - ride(d, 0, t) + [0, 1, 12, 26][band]) / 12, -1, 1) : -1;
      for (let i = 0; i < 3; i++) {
        const k = d * 3 + i; kn[k] = servo(kn[k], rel([3, 2, 1][i]) * 2.6, jump ? 1e3 : s.dt, 5);
        const ang = -kn[k]; qt.setFromAxisAngle(yUp, ang); mt.compose(v.set(CH[d] + KX, 0, KZ[i + 1]), qt, one); knobs.setMatrixAt(k, mt);
      }
      qt.setFromAxisAngle(yUp, d < 2 ? -.35 + d * .3 : 2.6); mt.compose(v.set(CH[d] + KX, 0, KZ[0]), qt, one); trims.setMatrixAt(d, mt);
      const on = d < 2 && db > -45 ? 1 : 0; cueG.attributes.aOn.array[d] = on; cues.setMatrixAt(d, mt.makeTranslation(CH[d] + KX, 0, -3.7));
    }
    // Crossfader: the measured share of the two decks.
    const a = Math.pow(10, ride(0, 0, t) / 20), b = Math.pow(10, ride(1, 0, t) / 20), x = lerp(XF.x0 + 1.5, XF.x1 - 1.5, clamp(b / (a + b + 1e-4)));
    xfPos[0] = servo(xfPos[0], x, jump ? 1e3 : s.dt, 5); uCaps.value[4] = xfPos[0];
    qt.setFromAxisAngle(yUp, Math.PI / 2); mt.compose(v.set(xfPos[0], 0, XF.z), qt, one); caps.setMatrixAt(4, mt); stems.setMatrixAt(4, mt);
    caps.instanceMatrix.needsUpdate = stems.instanceMatrix.needsUpdate = knobs.instanceMatrix.needsUpdate = trims.instanceMatrix.needsUpdate = cues.instanceMatrix.needsUpdate = true;
    cueG.attributes.aOn.needsUpdate = true; ledG.attributes.aOn.needsUpdate = true;
    // Bridge: fast attack, slower fall, like a real analyser.
    for (let c = 0, i = 0; c < BR.n; c++) { const v2 = bridgeAt(t, c); const tg = clamp((v2 - .3) / .62); bLevel[c] = tg > bLevel[c] ? tg : Math.max(tg, bLevel[c] - s.dt * 1.4); for (let k = 0; k < BR.h; k++, i++) bOn[i] = clamp((bLevel[c] - k / (BR.h - 1)) * BR.h + 1); }
    bG.attributes.aOn.needsUpdate = true;
    path(camera, u, s, s.portrait ? .35 : .9);
    // Arrival: from the first frame the camera settles in from a little further back. A scroll finishes it at once.
    // The dive out of the intro (s.dive) starts six times as far back and above, fast and then settling.
    if (s.arrive < 1) { const e = s.dive ? Math.pow(1 - s.arrive, 3) : 1 - smooth(s.arrive), k = s.dive ? 6 : 1; camera.translateZ(e * 5.5 * k); camera.translateY(e * 1.4 * k); }
    scene.environmentRotation.y = s.px * .14;
  };
  return { scene, camera, exposure: 1.05, vignette: .9, update, own, dispose: () => disposeScene(scene, own) };
}
