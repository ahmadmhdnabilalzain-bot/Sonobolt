// The Range: the real spectrogram of a mix, cut as a solid mirrored landscape. Lows run down the spine, highs fall away to the sides,
// every kick is a real ridge across it, and a slit of light is the moment playing now. All 3D from one data texture.
import * as THREE from 'three';
import { app, grainTexture, makeEnv, cameraPath, clamp } from '../lib/core.js';
import { M, spec, beats, DUR } from '../lib/data.js';

const X = 36, COLS = 88, ROWS = 250, Z0 = 44, Z1 = -150, L = 22; // L: world units per second
const NOW = -26;

function dataTexture() {
  const nb = M.specBands, m = spec.length / nb | 0, d = new Uint8Array(m * nb * 2);
  const mask = new Uint8Array(m);
  beats.forEach((b, i) => { const c = Math.round(b * M.specRate); const v = i % 16 === 0 ? 255 : i % 4 === 0 ? 150 : 70; if (c < m) mask[c] = v; });
  for (let i = 0; i < m * nb; i++) { d[i * 2] = spec[i]; d[i * 2 + 1] = mask[i / nb | 0]; }
  const t = new THREE.DataTexture(d, nb, m, THREE.RGFormat, THREE.UnsignedByteType); t.magFilter = t.minFilter = THREE.LinearFilter; t.wrapT = THREE.RepeatWrapping; t.wrapS = THREE.ClampToEdgeWrapping; t.needsUpdate = true; return t;
}

app(async ({ renderer, scene, camera, state }) => {
  scene.environment = makeEnv(renderer, [
    { at: [-46, 18, -18], w: 12, h: 70, i: 16 },     // raking strip, left and low: it draws every ridge
    { at: [46, 10, 26], w: 7, h: 60, i: 4, c: 0xdfe6ff },
    { at: [0, 60, -40], w: 70, h: 26, i: 3.2 },
  ]);
  const tS = dataTexture(), grain = grainTexture(256, 30);
  const uT = { value: 0 }, uFrac = { value: 0 };
  const g = new THREE.PlaneGeometry(X * 2, Z0 - Z1, COLS * 2, ROWS); g.rotateX(-Math.PI / 2); g.translate(0, 0, (Z0 + Z1) / 2); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, -50), 300);
  const mat = new THREE.MeshStandardMaterial({ color: 0x55555b, metalness: .55, roughness: .36, dithering: true });
  mat.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { tS: { value: tS }, uT, tGrain: { value: grain } });
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
uniform sampler2D tS;uniform float uT;varying vec3 vW;varying float vH;varying float vTc;
float hAt(float x,float z){float b=abs(x)/${X.toFixed(1)};float tc=(uT+(${NOW.toFixed(1)}-z)/${L.toFixed(1)})/${DUR.toFixed(3)};float v=texture2D(tS,vec2(pow(b,1.35),tc)).r;v=max(v-.3,0.)/.7;float edge=1.-smoothstep(.72,1.,b);return (v*v*(3.-2.*v))*9.5*mix(.3,1.,1.-b)*edge;}`)
      .replace('#include <beginnormal_vertex>', `float e_=${(X / COLS).toFixed(3)};float hx1=hAt(position.x+e_,position.z),hx0=hAt(position.x-e_,position.z),hz1=hAt(position.x,position.z+.65),hz0=hAt(position.x,position.z-.65);vec3 objectNormal=normalize(vec3(-(hx1-hx0)/(2.*e_),1.,-(hz1-hz0)/1.3));`)
      .replace('#include <begin_vertex>', `float h_=hAt(position.x,position.z);vec3 transformed=position;transformed.y=h_;vH=h_;vW=transformed;vTc=(uT+(${NOW.toFixed(1)}-position.z)/${L.toFixed(1)})/${DUR.toFixed(3)};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D tS,tGrain;varying vec3 vW;varying float vH;varying float vTc;float sA;`)
      .replace('#include <roughnessmap_fragment>', `vec4 gr=texture2D(tGrain,vW.zx*vec2(.012,.32));float roughnessFactor=roughness+(gr.g-.5)*.12;`)
      .replace('#include <normal_fragment_maps>', `normal=normalize(normal+(viewMatrix*vec4((gr.r-.5)*.05,0.,0.,0.)).xyz);`)
      .replace('#include <emissivemap_fragment>', `
float beat=texture2D(tS,vec2(.5,vTc)).g;float zw=vW.z-(${NOW.toFixed(1)});
float past=zw>0.?exp(-zw*.11):0.;float slit=exp(-zw*zw*2.4);
float rb=abs(vW.x)/${X.toFixed(1)};
vec3 band=rb<.2?vec3(.1,.34,1.):rb<.5?mix(vec3(.1,.34,1.),vec3(1.,.52,.14),(rb-.2)/.3):mix(vec3(1.,.52,.14),vec3(1.,.97,.92),clamp((rb-.5)/.25,0.,1.));
float top=smoothstep(.2,8.,vH);
totalEmissiveRadiance=band*(past*top*top*.9+slit*(.3+5.*top));
totalEmissiveRadiance+=vec3(.9,.92,1.)*beat*beat*.7*(1.-smoothstep(.0,1.,vH))*(1.-smoothstep(.6,1.,rb));`)
      .replace('#include <fog_fragment>', `float fogD=length(vViewPosition);float f_=1.-exp(-pow(fogD*.0085,2.4));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.0034),clamp(f_,0.,1.));`);
  };
  const land = new THREE.Mesh(g, mat); scene.add(land);

  const path = cameraPath({
    phone: [
      { p: [13, 60, 66], t: [1, 0, -34], fov: 42, focus: [88, 70, .004] },
      { p: [31, 16, 8], t: [0, 2, -34], fov: 46, focus: [50, 34, .006] },
      { p: [0, 118, -28], t: [0, 0, -30], fov: 34, focus: [118, 120, .0006] },
      { p: [-34, 34, 66], t: [8, 2, -60], fov: 34, focus: [100, 70, .002] },
    ],
    wide: [
      { p: [-34, 28, 56], t: [8, 4, -40], fov: 34, focus: [80, 60, .003] },
      { p: [48, 10, -4], t: [0, 6, -30], fov: 30, focus: [52, 28, .005] },
      { p: [0, 92, -26], t: [0, 0, -27], fov: 40, focus: [92, 80, .0005] },
      { p: [58, 30, 54], t: [-8, 2, -60], fov: 30, focus: [110, 80, .002] },
    ],
  });
  return (s) => {
    const rowSec = (Z0 - Z1) / ROWS / L; // snap the grid to whole rows, then slide it, so the surface never swims
    const k = Math.floor(s.t / rowSec), frac = s.t / rowSec - k;
    uT.value = k * rowSec; land.position.z = frac * rowSec * L;
    path(camera, s, s.portrait ? 1.6 : 2.6);
    scene.environmentRotation.y = s.px * .2;
    void clamp;
  };
}, { dof: true, near: 2, far: 700, exposure: 1.05, vignette: .7 });
