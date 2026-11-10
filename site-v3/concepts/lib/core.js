// Shared pieces for the four scenes: maths, a grain texture, a baked light studio, the depth-of-field pass, the camera path,
// and one disposer, so a scene that is unloaded gives its GPU memory back. Nothing here allocates inside a frame.
import * as THREE from 'three';

export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
// Lets a frame go by inside a long build, so the page keeps drawing while the next scene is made.
export const breathe = () => new Promise((r) => setTimeout(r, 0));
export const smooth = (x) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };

// A tiled streak noise: R and G across the grain, B fine speckle. Made once, no file to fetch.
export function grainTexture(size = 256, streak = 24) {
  const n = size * size, d = new Uint8Array(n * 4);
  let seed = 7; const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const a = new Float32Array(n), b = new Float32Array(n), c = new Float32Array(n);
  for (let i = 0; i < n; i++) { a[i] = r(); b[i] = r(); c[i] = r(); }
  const blur = (s) => { const o = new Float32Array(n); for (let y = 0; y < size; y++) { let acc = 0; for (let k = 0; k < streak; k++) acc += s[y * size + k]; for (let x = 0; x < size; x++) { o[y * size + x] = acc / streak; acc += s[y * size + (x + streak) % size] - s[y * size + x]; } } return o; };
  const A = blur(a), B = blur(b);
  const norm = (v) => clamp(.5 + (v - .5) * Math.sqrt(streak) * 1.7);
  for (let i = 0; i < n; i++) { d[i * 4] = norm(A[i]) * 255; d[i * 4 + 1] = norm(B[i]) * 255; d[i * 4 + 2] = c[i] * 255; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, size, size, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}

// A studio of light panels, baked once into one prefiltered environment. Returns the render target: use .texture, dispose the target.
export function makeEnv(renderer, panels, ambient = 0x000000) {
  const s = new THREE.Scene(); s.background = new THREE.Color(ambient);
  for (const p of panels) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(p.w, p.h), new THREE.MeshBasicMaterial({ color: new THREE.Color(p.c ?? 0xffffff).multiplyScalar(p.i), side: THREE.DoubleSide }));
    m.position.set(...p.at); m.lookAt(0, 0, 0); s.add(m);
  }
  const g = new THREE.PMREMGenerator(renderer); const rt = g.fromScene(s, 0, .1, 100); g.dispose();
  s.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
  return rt;
}

// Depth of field and vignette, one full-screen pass reading the scene's colour and depth. Up to 13 colour reads where blurred, 1 where sharp.
export const POST_V = 'in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}';
export const POST_F = `precision highp float;in vec2 vU;out vec4 o;uniform sampler2D tC,tD;uniform vec4 uF;uniform vec2 uP;uniform float uV;
const int N=12;
float lin(float d){float z=d*2.-1.;return 2.*uF.x*uF.y/(uF.y+uF.x-z*(uF.y-uF.x));}
void main(){float z=lin(texture(tD,vU).r);float c=(z-uF.z)/uF.w;c=clamp(c,-1.,1.)*uP.x;float a=abs(c);vec3 col=texture(tC,vU).rgb;
if(a>.0012){vec3 s=col;float w=1.;for(int i=1;i<=N;i++){float t=float(i)*2.39996;float r=sqrt(float(i)/float(N))*a;vec2 d=vec2(cos(t),sin(t))*r*vec2(uP.y,1.);s+=texture(tC,vU+d).rgb;w+=1.;}col=s/w;}
vec2 q=vU-.5;col*=1.-uV*dot(q,q)*1.6;float g=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));col+=(g-.5)/170.;o=vec4(col,1.);}`;

// Camera path. Keys per layout, each at u (0..1 of the scene's stretch of page): p position, t target, fov, focus [dist, range, blur].
// Between two keys the move eases, and rests a little at each key so the camera is still while that key's words are read.
const V = new THREE.Vector3(), T = new THREE.Vector3();
// Where the last cameraPath call looked (read by a scene that blends another camera with the path).
export const pathTarget = T;
export function cameraPath(keys) {
  return (camera, u, state, sway = .4) => {
    const set = state.portrait ? keys.phone : keys.wide;
    let i = 0; while (i < set.length - 2 && u > set[i + 1].u) i++;
    const a = set[i], b = set[i + 1], f = smooth((clamp((u - a.u) / (b.u - a.u)) - .1) / .8);
    V.set(lerp(a.p[0], b.p[0], f), lerp(a.p[1], b.p[1], f), lerp(a.p[2], b.p[2], f));
    T.set(lerp(a.t[0], b.t[0], f), lerp(a.t[1], b.t[1], f), lerp(a.t[2], b.t[2], f));
    V.x += state.px * sway + Math.sin(state.abs * .21) * sway * .5; V.y -= state.py * sway * .5 - Math.sin(state.abs * .17) * sway * .25;
    camera.position.copy(V); camera.lookAt(T);
    const fov = lerp(a.fov, b.fov, f); if (fov !== camera.fov) { camera.fov = fov; camera.updateProjectionMatrix(); }
    for (let k = 0; k < 3; k++) state.focus[k] = lerp(a.focus[k], b.focus[k], f);
  };
}

// Frees every geometry and material in a scene, plus the textures and targets the scene lists in `own`.
export function disposeScene(scene, own) {
  scene.traverse((o) => { o.geometry?.dispose(); for (const m of [].concat(o.material || [])) m.dispose(); });
  for (const x of own) x.dispose();
  scene.environment = null;
}
