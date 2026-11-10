// The Lock's glass: one lane per song, in the trade's waveform colours, running away from a now line. One plane, one shader.
// Per lane (uL): drawn length, reveal 0..1, kind (1 being read, 2 read, 3 sealed), share of its bytes sent.
// Per lane (uB): lock flash, locked. A lane's waveform is one row of a data texture (three bands, 1024 columns).
import * as THREE from 'three';

export const MAXL = 64, COLS = 1024;
export const LW = 2.4, GAP = 1.1, PITCH = 2 * LW + GAP;          // lane half width, gap, lane pitch (world units)
export const S = 0.3;                                           // world units per second of song

const GLSL = `
uniform sampler2D tW;uniform vec4 uL[${MAXL}];uniform vec4 uB[${MAXL}];uniform float uN,uT,uRake,uCheck,uGain;varying vec3 vW;
const vec3 C_L=vec3(.018,.1,.7),C_M=vec3(.95,.33,.035),C_H=vec3(1.,.95,.86);
vec3 amps(vec3 w){vec3 a=pow(max(w-.1,0.)/.9,vec3(2.2,2.,1.7));return a*vec3(.98,.7,.4);}`;
const EMISSIVE = `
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
const FOG = 'float fogD=length(vViewPosition);gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.043,.043,.047),smoothstep(140.,330.,fogD));';

// rtl: Arabic reads right to left, so the first song's lane sits on the right (a mirrored group, drawn from both sides).
export function createLanes(grain, rtl) {
  const data = new Uint8Array(COLS * MAXL * 4), texture = new THREE.DataTexture(data, COLS, MAXL, THREE.RGBAFormat);
  texture.magFilter = texture.minFilter = THREE.LinearFilter; texture.needsUpdate = true;
  const vec4s = () => ({ value: Array.from({ length: MAXL }, () => new THREE.Vector4()) });
  const u = { uL: vec4s(), uB: vec4s(), uN: { value: 0 }, uT: { value: 0 }, uRake: { value: 34 }, uCheck: { value: 0 }, uGain: { value: 1 } };
  const geometry = new THREE.PlaneGeometry(MAXL * PITCH + 80, 330); geometry.rotateX(-Math.PI / 2); geometry.translate(0, 0, -150);
  const material = new THREE.MeshStandardMaterial({ color: 0x060607, metalness: .3, roughness: .2, dithering: true, side: rtl ? THREE.DoubleSide : THREE.FrontSide });
  material.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { tW: { value: texture }, tGrain: { value: grain }, ...u });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform sampler2D tGrain;${GLSL}`)
      .replace('#include <normal_fragment_maps>', 'vec4 gr=texture2D(tGrain,vW.xz*.05);normal=normalize(normal+(viewMatrix*vec4((gr.b-.5)*.006,0.,(gr.r-.5)*.006,0.)).xyz);')
      .replace('#include <emissivemap_fragment>', EMISSIVE).replace('#include <fog_fragment>', FOG);
  };
  const group = new THREE.Group(); group.add(new THREE.Mesh(geometry, material));
  if (rtl) group.scale.x = -1;

  // Each read song's peaks, resampled to its row: the loudest of each band in each column.
  function paint(lanes) {
    data.fill(0);
    lanes.forEach((l, i) => {
      if (!l.pk) return;
      const { lo, mid, hi } = l.pk, m = lo.length;
      for (let c = 0; c < COLS; c++) {
        const a = Math.floor(c * m / COLS), b = Math.max(a + 1, Math.floor((c + 1) * m / COLS)); let x = 0, y = 0, z = 0;
        for (let j = a; j < b && j < m; j++) { if (lo[j] > x) x = lo[j]; if (mid[j] > y) y = mid[j]; if (hi[j] > z) z = hi[j]; }
        const o = (i * COLS + c) * 4; data[o] = x; data[o + 1] = y; data[o + 2] = z; data[o + 3] = 255;
      }
    });
    texture.needsUpdate = true; u.uN.value = lanes.length;
  }
  return { group, texture, u, paint };
}
