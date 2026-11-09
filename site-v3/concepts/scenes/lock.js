// The Lock: two real tracks as 3-band waveforms in the colours every DJ reads, running side by side to a now line on black glass.
// Beat lines cross both lanes and meet, because the mix really did line them up. Outgoing fades, incoming rises: measured, not animated.
// One plane, one waveform read per pixel, crisp at any distance.
// Numbers on the glass are the run's own: bar count, meeting tempo, measured beat offset.
import * as THREE from 'three';
// In the page: "Then comes the hard part." It opens on the now line, rises to look straight down the lanes, and ends back on the line.
import { breathe, makeEnv, cameraPath, grainTexture, disposeScene } from '../lib/core.js';
import { beats, M, DUR } from '../lib/data.js';
import wfA from 'mix:wfA';
import wfB from 'mix:wfB';

const S2Z = 32, NOW = 30, LW = 7.4, GAP = 1.5; // S2Z world units per second; LW half width of a lane; H tallest terrace
const LANES = 2 * LW + GAP + .4;

function wfTexture() {
  const n = wfA.length / 3 | 0, d = new Uint8Array(n * 2 * 4), mask = new Uint8Array(n);
  beats.forEach((b, i) => { const c = Math.round(b * M.wfRate); if (c < n) mask[c] = i % 16 === 0 ? 255 : i % 4 === 0 ? 170 : 80; });
  for (let i = 0; i < n; i++) for (let k = 0; k < 2; k++) { const a = k ? wfB : wfA, o = (k * n + i) * 4; d[o] = a[i * 3]; d[o + 1] = a[i * 3 + 1]; d[o + 2] = a[i * 3 + 2]; d[o + 3] = mask[i]; }
  const t = new THREE.DataTexture(d, n, 2, THREE.RGBAFormat); t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearFilter; t.wrapS = THREE.RepeatWrapping; t.needsUpdate = true; return t;
}

function glassText(lines, w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, w, h); lines(g);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; return t;
}

export default async function create(renderer) {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 2, 800);
  await document.fonts.load('500 40px "Martian Mono"').catch(() => {});
  const envRT = makeEnv(renderer, [{ at: [0, 30, -70], w: 90, h: 6, i: 1.5 }, { at: [-50, 16, 10], w: 4, h: 60, i: .5 }]);
  scene.environment = envRT.texture; await breathe();
  const tW = wfTexture(), grain = grainTexture(256, 40), uT = { value: 0 }; await breathe();
  const g = new THREE.PlaneGeometry(420, 640); g.rotateX(-Math.PI / 2); g.translate(0, 0, -230);
  const mat = new THREE.MeshStandardMaterial({ color: 0x060607, metalness: .3, roughness: .2, dithering: true });
  mat.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { tW: { value: tW }, tGrain: { value: grain }, uT });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D tW,tGrain;uniform float uT;varying vec3 vW;
const vec3 C_L=vec3(.018,.1,.7),C_M=vec3(.95,.33,.035),C_H=vec3(1.,.95,.86);
vec3 amps(vec3 w){vec3 a=pow(max(w-.1,0.)/.9,vec3(2.2,2.,1.7));return a*vec3(.98,.7,.4);}
float tcAt(float z){return (uT+(${NOW.toFixed(1)}-z)/${S2Z.toFixed(1)})/${DUR.toFixed(3)};}
float dAt(float x){return abs(abs(x)-${(LW + GAP).toFixed(2)})/${LW.toFixed(2)};}`)
      .replace('#include <normal_fragment_maps>', `vec4 gr=texture2D(tGrain,vW.xz*.05);normal=normalize(normal+(viewMatrix*vec4((gr.b-.5)*.006,0.,(gr.r-.5)*.006,0.)).xyz);`)
      .replace('#include <emissivemap_fragment>', `
vec4 W=texture2D(tW,vec2(tcAt(vW.z),vW.x<0.?.25:.75));
float ax=abs(vW.x);
vec3 a0=amps(W.rgb);float d0=dAt(vW.x);float aa=max(fwidth(d0),.0025);
vec3 c=vec3(.03,.13,.8)*exp(-max(d0-a0.r,0.)*5.)*.2*step(.003,a0.r)*(1.-smoothstep(${LANES.toFixed(1)},${(LANES * 1.5).toFixed(1)},ax));
c=mix(c,C_L*1.15,1.-smoothstep(a0.r-aa,a0.r+aa,d0));c=mix(c,C_M,1.-smoothstep(a0.g-aa,a0.g+aa,d0));c=mix(c,C_H*1.45,1.-smoothstep(a0.b-aa,a0.b+aa,d0));
float zd=vW.z-${NOW.toFixed(1)};float past=zd>0.?.5:1.;float far=smoothstep(-470.,-70.,vW.z);
// Beat lines: across the whole floor, stronger on bars. The same in both lanes, because the mix locked them.
float bm=W.a;float bFade=(1.-smoothstep(${(LW * 2.6).toFixed(1)},${(LW * 7.).toFixed(1)},ax));
vec3 tick=vec3(.8,.84,.95)*bm*bm*.8*bFade;
float nowL=exp(-zd*zd*14.)*2.2+exp(-abs(zd)*.5)*.05;
totalEmissiveRadiance=(c*past+tick*(zd>0.?.3:1.))*far+vec3(.95,.97,1.)*nowL*(1.-smoothstep(${(LW * 3.).toFixed(1)},${(LW * 9.).toFixed(1)},ax));`);
  };
  scene.add(new THREE.Mesh(g, mat));

  // Bar numbers down the centre, on the glass: one shared timeline, because both decks sit on it.
  const nBars = M.bars.length, cell = 128;
  const atlas = glassText((c) => { c.fillStyle = '#fff'; c.font = `500 ${cell * .62}px "Martian Mono", "Host Grotesk", monospace`; c.textAlign = 'center'; c.textBaseline = 'middle'; for (let i = 0; i < nBars; i++) c.fillText(String(i + 1), cell * (i + .5), cell * .55); }, cell * nBars, cell);
  const qG = new THREE.InstancedBufferGeometry(); const qp = new THREE.PlaneGeometry(1, 1); qp.rotateX(-Math.PI / 2); qG.index = qp.index; qG.setAttribute('position', qp.getAttribute('position')); qG.setAttribute('uv', qp.getAttribute('uv'));
  const qZ = new Float32Array(nBars * 2); for (let i = 0; i < nBars; i++) qZ[i * 2 + 1] = i;
  qG.setAttribute('aI', new THREE.InstancedBufferAttribute(qZ, 2).setUsage(THREE.DynamicDrawUsage)); qG.instanceCount = nBars;
  const nums = new THREE.Mesh(qG, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, uniforms: { tA: { value: atlas } },
    vertexShader: `attribute vec2 aI;varying vec2 vU;varying float vA;void main(){vU=vec2((uv.x+aI.y)/${nBars}.,uv.y);vec3 p=position*vec3(1.5,1.,1.5);p.z+=aI.x-1.1;p.y=.05;vA=.72*smoothstep(-130.,-20.,aI.x)*(aI.x>${NOW.toFixed(1)}?.3:1.);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
    fragmentShader: `uniform sampler2D tA;varying vec2 vU;varying float vA;void main(){gl_FragColor=vec4(vec3(.9,.92,1.)*texture2D(tA,vU).r*vA,1.);}` })); nums.frustumCulled = false; scene.add(nums);

  // The two measured facts of this join, printed by the now line.
  const facts = glassText((c) => { c.fillStyle = '#fff'; c.textBaseline = 'middle'; c.font = '500 58px "Martian Mono", "Host Grotesk", monospace'; c.textAlign = 'left'; c.fillText(M.meetBpm.toFixed(2), 16, 56); const w1 = c.measureText(M.meetBpm.toFixed(2)).width; c.textAlign = 'right'; const s2 = M.alignMs.toFixed(1); c.fillText(s2, 930, 56); c.font = '500 34px "Host Grotesk"'; c.textAlign = 'left'; c.fillText('BPM', 28 + w1, 60); c.fillText('ms', 944, 60); }, 1024, 112);
  const factQ = new THREE.Mesh(new THREE.PlaneGeometry(15, 1.66).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, toneMapped: false, uniforms: { t: { value: facts } }, vertexShader: 'varying vec2 vU;void main(){vU=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'uniform sampler2D t;varying vec2 vU;void main(){float m=texture2D(t,vU).r;vec2 e=abs(vU-.5)*2.;float pl=(1.-smoothstep(.86,1.,e.x))*(1.-smoothstep(.6,1.,e.y));gl_FragColor=vec4(vec3(.95)*m,max(m,pl*.72));}' })); factQ.position.set(0, .06, NOW - 3.4); scene.add(factQ);

  const own = [envRT, tW, grain, atlas, facts];
  // The now line sits on the screen's centre at both ends, where the cut's line takes over.
  const path = cameraPath({
    phone: [
      { u: 0, p: [0, 13, 58], t: [0, 0, NOW], fov: 44, focus: [31, 60, .003] },
      { u: .5, p: [0, 104, 0], t: [0, 0, -3], fov: 34, focus: [104, 90, .0003] },
      { u: 1, p: [0, 9, 44], t: [0, 0, NOW], fov: 50, focus: [17, 40, .004] },
    ],
    wide: [
      { u: 0, p: [0, 13, 58], t: [0, 0, NOW], fov: 36, focus: [31, 60, .002] },
      { u: .5, p: [0, 46, 3], t: [0, 0, 2], fov: 46, focus: [46, 90, .0002] },
      { u: 1, p: [0, 7, 46], t: [0, 0, NOW], fov: 40, focus: [17, 40, .003] },
    ],
  });
  const update = (s, u) => {
    uT.value = s.t;
    for (let i = 0; i < nBars; i++) qZ[i * 2] = NOW - (M.bars[i] - s.t) * S2Z;
    qG.attributes.aI.needsUpdate = true;
    path(camera, u, s, s.portrait ? .9 : 1.6);
    scene.environmentRotation.y = s.px * .2;
  };
  return { scene, camera, exposure: 1, vignette: .7, update, own, dispose: () => disposeScene(scene, own) };
}
