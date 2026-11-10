// The cut between two scenes, as on the home page: ink over the picture, the old scene closing into a point of light and the
// new one opening out of it, along a horizontal line. One full-screen triangle, drawn only while a cut is on screen.
import * as THREE from 'three';
import { smooth, clamp } from '../../../concepts/lib/core.js';

export const CUT = 0.62;          // s, the whole cut

export function createCut() {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2));
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3);
  const u = { uFade: { value: 0 }, uX: { value: 0 }, uRes: { value: new THREE.Vector2(1, 1) }, uC: { value: new THREE.Vector2(.5, .5) } };
  const mesh = new THREE.Mesh(g, new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: u,
    vertexShader: 'in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}',
    fragmentShader: `precision highp float;in vec2 vU;out vec4 o;uniform float uFade,uX;uniform vec2 uRes,uC;
void main(){float m=min(uRes.x,uRes.y);vec2 p=(vU-uC)*uRes/m;float px=1./m;float k=uX<.5?1.-uX*2.:uX*2.-1.;float half_=.4*smoothstep(0.,1.,k);
float d=length(vec2(p.x-clamp(p.x,-half_,half_),p.y));float core=1.-smoothstep(px*.6,px*2.2,d);float glow=exp(-d*m*.045)*.38+exp(-d*m*.006)*.1;
float pt=exp(-length(p)*m*.05)*(1.-k)*(1.-k);float e=uFade*(core*.95+glow+pt*1.2);o=vec4(vec3(.96,.965,1.)*e+vec3(.043,.043,.047)*uFade*(1.-e),uFade);}` }));
  mesh.frustumCulled = false;
  const scene = new THREE.Scene(), camera = new THREE.Camera(); scene.add(mesh);
  return {
    scene, camera,
    size(w, h) { u.uRes.value.set(w, h); },
    centre(x, y) { u.uC.value.set(x, y); },          // where the light sits, in 0..1 of the canvas (GL: y from the bottom)
    // k: 0..1 through the cut. Draws over what the renderer has just drawn.
    draw(renderer, k) {
      u.uFade.value = clamp(smooth(1 - Math.abs(k - .5) * 2.2)); u.uX.value = clamp(k);
      renderer.autoClear = false; renderer.render(scene, camera); renderer.autoClear = true;
    },
  };
}
