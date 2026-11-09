// The Range: a mirrored terrain over a data texture of band levels (bands across, time along), lows down the spine, a slit
// of light where "now" is. Two sources: the finished mix (GET /api/jobs/{id}/shape) and the home page's measured mix.
import * as THREE from 'three';
import { clamp } from '../../../concepts/lib/core.js';

const TX = 36, TCOLS = 88, TROWS = 250, Z0 = 44, Z1 = -150;
export const NOW = -26;          // the slit's place along the terrain

const texture = (data, bands, rows, dur) => {
  const t = new THREE.DataTexture(data, bands, rows, THREE.RGFormat);
  t.magFilter = t.minFilter = THREE.LinearFilter; t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; t.userData.dur = dur;
  return t;
};

// The shape answer: bands x columns of 0..255. Each band is stretched between its own quiet and loud parts, so the
// landscape shows the mix's shape, not its loudness. Percentiles by histogram.
export function mixTexture(shape) {
  const { bands, columns } = shape, b64 = atob(shape.data), raw = new Uint8Array(b64.length), d = new Uint8Array(bands * columns * 2);
  for (let i = 0; i < b64.length; i++) raw[i] = b64.charCodeAt(i);
  for (let b = 0; b < bands; b++) {
    const hist = new Uint32Array(256); for (let c = 0; c < columns; c++) hist[raw[c * bands + b]]++;
    const at = (q) => { let n = 0; for (let k = 0; k < 256; k++) { n += hist[k]; if (n > columns * q) return k; } return 255; };
    const lo = at(.05), hi = Math.max(lo + 1, at(.99));
    for (let c = 0; c < columns; c++) d[(c * bands + b) * 2] = Math.round(255 * clamp((raw[c * bands + b] - lo) / (hi - lo)) ** 1.5 * (1 - .3 * b / bands));
  }
  return texture(d, bands, columns, shape.duration_s);
}

// The home page's measured mix (concepts/data/mix.js: numbers only, no audio), with its beats as a second channel.
export async function referenceTexture() {
  const [{ M, beats }, { default: spec }] = await Promise.all([import('../../../concepts/lib/data.js'), import('mix:spec')]);
  const nb = M.specBands, m = spec.length / nb | 0, d = new Uint8Array(m * nb * 2), mask = new Uint8Array(m);
  beats.forEach((b, i) => { const c = Math.round(b * M.specRate); if (c < m) mask[c] = i % 16 === 0 ? 255 : i % 4 === 0 ? 150 : 70; });
  for (let i = 0; i < m * nb; i++) { d[i * 2] = spec[i]; d[i * 2 + 1] = mask[i / nb | 0]; }
  return texture(d, nb, m, M.dur);
}

export function createLandscape(grain) {
  const u = { tS: { value: null }, uT: { value: 0 }, uDur: { value: 1 }, uLs: { value: 22 } };
  const land = new THREE.Mesh(new THREE.PlaneGeometry(TX * 2, Z0 - Z1, TCOLS * 2, TROWS).rotateX(-Math.PI / 2).translate(0, 0, (Z0 + Z1) / 2),
    new THREE.MeshStandardMaterial({ color: 0x55555b, metalness: .55, roughness: .36, dithering: true }));
  land.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, -50), 300);
  land.material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u, { tGrain: { value: grain } });
    const tc = `((uT+(${NOW.toFixed(1)}-z)/uLs)/uDur)`;
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
uniform sampler2D tS;uniform float uT,uDur,uLs;varying vec3 vW;varying float vH;varying float vTc;
float hAt(float x,float z){float b=abs(x)/${TX.toFixed(1)};float v=texture2D(tS,vec2(pow(b,1.35),${tc})).r;v=max(v-.3,0.)/.7;float edge=1.-smoothstep(.72,1.,b);return (v*v*(3.-2.*v))*9.5*mix(.3,1.,1.-b)*edge;}`)
      .replace('#include <beginnormal_vertex>', `float e_=${(TX / TCOLS).toFixed(3)};float hx1=hAt(position.x+e_,position.z),hx0=hAt(position.x-e_,position.z),hz1=hAt(position.x,position.z+.65),hz0=hAt(position.x,position.z-.65);vec3 objectNormal=normalize(vec3(-(hx1-hx0)/(2.*e_),1.,-(hz1-hz0)/1.3));`)
      .replace('#include <begin_vertex>', `float h_=hAt(position.x,position.z);vec3 transformed=position;transformed.y=h_;vH=h_;vW=transformed;float z=position.z;vTc=${tc};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tS,tGrain;varying vec3 vW;varying float vH;varying float vTc;')
      .replace('#include <roughnessmap_fragment>', 'vec4 gr=texture2D(tGrain,vW.zx*vec2(.012,.32));float roughnessFactor=roughness+(gr.g-.5)*.12;')
      .replace('#include <emissivemap_fragment>', `
float beat=texture2D(tS,vec2(.5,vTc)).g;float zw=vW.z-(${NOW.toFixed(1)});
float past=zw>0.?exp(-zw*.22):0.;float slit=exp(-zw*zw*2.4);float rb=abs(vW.x)/${TX.toFixed(1)};
vec3 band=rb<.2?vec3(.1,.34,1.):rb<.5?mix(vec3(.1,.34,1.),vec3(1.,.52,.14),(rb-.2)/.3):mix(vec3(1.,.52,.14),vec3(1.,.97,.92),clamp((rb-.5)/.25,0.,1.));
float top=smoothstep(.2,8.,vH);
totalEmissiveRadiance=band*(past*top*top*.9+slit*(.3+5.*top))+vec3(.9,.92,1.)*beat*beat*.7*(1.-smoothstep(0.,1.,vH))*(1.-smoothstep(.6,1.,rb));`)
      .replace('#include <fog_fragment>', `float fogD=length(vViewPosition);float f_=1.-exp(-pow(fogD*.0085,2.4));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),clamp(f_,0.,1.));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),smoothstep(.78,1.,abs(vW.x)/${TX.toFixed(1)}));`);
  };
  const group = new THREE.Group(); group.add(land);

  // Show `tex` at time t. The mix: about 150 s in view, the slit running through all of it in 60 s (sped up). The reference:
  // real time. The grid snaps to whole rows and slides, so the surface never swims. still: one fixed moment.
  function show(tex, isMix, t, still) {
    const dur = tex?.userData.dur ?? 1;
    u.tS.value = tex; u.uDur.value = dur; u.uLs.value = isMix ? 194 / Math.min(dur, 150) : 22;
    const speed = isMix ? Math.max(1, dur / 60) : 1, rowSec = (Z0 - Z1) / TROWS / u.uLs.value, k = Math.floor(t * speed / rowSec);
    u.uT.value = still ? dur * .3 : k * rowSec; land.position.z = still ? 0 : (t * speed / rowSec - k) * rowSec * u.uLs.value;
  }
  return { group, show };
}
