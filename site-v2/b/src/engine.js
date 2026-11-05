// The light. One instanced line draw, no geometry buffers: every vertex is computed from gl_VertexID and gl_InstanceID.
// Lines add up in a half-float buffer and are exposed once, like a long-exposure photograph. All amplitude and
// brightness comes from public/sound.json (see tools/derive-sound.mjs). Nothing here is driven by random numbers
// except where each hair sits inside the shape the music draws.

const LINE_VS = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
uniform mat4 uVP; uniform sampler2D uD;
uniform float uFar,uSmear,uM,uW0,uT,uTip,uAlign,uFuse,uBeatA,uBeatB,uBeatC,uFlat,uWidth,uKick,uSplit,uLaneGap,uLaneW,uOver;
uniform float uShockR,uShockA,uSym,uGain,uSymGain,uFog,uFocus;
uniform vec2 uLambda; uniform vec4 uSymBox;
out float vA; out vec2 vS;
const float TAU=6.2831853;
float R(uint i,uint k){uint x=i*1664525u+k*2654435769u+1013904223u;x^=x>>15;x*=2246822519u;x^=x>>13;x*=3266489917u;x^=x>>16;return float(x)/4294967295.;}
vec4 row(float s,float r){return textureLod(uD,vec2(s,(r+.5)/5.),0.);}
void main(){
  uint id=uint(gl_InstanceID);
  float t=float(gl_VertexID)/(uM-1.);
  float r0=R(id,0u),r1=R(id,1u),r2=R(id,2u),r3=R(id,3u),r4=R(id,4u);
  float side=(id&1u)==0u?-1.:1.;
  // Low-discrepancy position across the ribbon, so fewer strands still cover it evenly on a weaker device.
  float v=fract(float(id>>1)*.61803398875+(side>0.?.5:0.));
  float q0=v-.5;
  float q=sign(q0)*pow(max(abs(q0)*2.,1e-5),1.28)*.5;
  uint band=(id>>1)%3u; float fb=float(band);

  // Along the ribbon. Each ribbon runs from off-frame to its own tip; once fused, across the whole frame.
  float x=mix(side*uW0,side*uTip,t);
  float tEnd=1.-.42*r1*r1*(1.-uFuse);
  float fade=smoothstep(tEnd,tEnd-.12,t)*smoothstep(0.,.02,t);
  fade*=1.-uFar*smoothstep(3.5,11.,x);
  float taper=mix(mix(.2,1.,smoothstep(1.,.66,t)),1.,uFuse);

  // Where this point sits in the music. Column 0 of the data is a real downbeat.
  float lam=mix(side<0.?uLambda.x:uLambda.y,.5*(uLambda.x+uLambda.y),uAlign);
  // A long exposure: each hair is the same music caught a moment later, so one kick sweeps across the sheet as a crease.
  float beat=x/lam+mix(side<0.?uBeatA:uBeatB,uBeatC,uAlign)+(q0+(r3-.5)*.22)*uSmear;
  float s=beat/64.;
  float r=side<0.?0.:2.;
  vec4 bands=row(s,r), parts=row(s,r+1.);
  vec4 whole=row(clamp((x+uW0)/(2.*uW0),0.,1.),4.);
  bands.rgb=mix(bands.rgb,whole.rgb,uOver);

  float e=band==0u?bands.r:band==1u?bands.g:bands.b;
  float scale=band==0u?1.:band==1u?.68:.42;

  // Path: slow, large, and quiet.
  float T=uT;
  float cy=(1.-uFlat)*(.75*sin(x*.31+T*.05+side*(1.-uFuse)*1.1)+.28*sin(x*.73-T*.04+1.7));
  float cz=(1.-uFlat)*(1.5*cos(x*.26+T*.04+.6));
  float a=x*.42+(side<0.?.88:.66)*(1.-uFuse)+T*.035+.8+q*1.75;
  a=mix(a,TAU*.25,uFlat);
  vec3 d=vec3(0.,sin(a),cos(a));

  float w=uWidth*taper*(.05+uKick*2.15*e*scale);
  float shock=uShockA*exp(-(abs(x)-uShockR)*(abs(x)-uShockR)*1.4);
  w+=shock*(.12+1.5*e);                 // the downbeat runs outward as the music itself, not as a shape
  vec3 p=vec3(x,cy,cz)+d*2.*q*w;
  // Each hair wanders inside the shape, by how much high-frequency energy is here.
  float wander=(.02+.05*bands.b)*smoothstep(0.,.25,uWidth);
  p.yz+=wander*vec2(sin(x*(2.+r2*5.)+r3*TAU+T*.1),cos(x*(1.5+r3*4.)+r2*TAU-T*.08));

  float light=(.12+2.4*e*e*e)*(.18+1.15*r4*r4*r4*r4+step(.985,r4)*2.4);
  light*=mix(.75,1.15,bands.a*(1.-uOver));          // the beat grid: downbeats print brighter
  light*=mix(.1,1.,smoothstep(0.,.6,uWidth));       // a collapsed ribbon must not blow out
  light*=1.+shock*2.5;

  // The three layers: their own envelope, measured from each separated part.
  if(uSplit>0.){
    float k=smoothstep(r0*.25,r0*.25+.75,uSplit);
    float laneY,lw,l=1.;
    if(band==0u){float f=parts.r*parts.r;laneY=uLaneGap;lw=.012+1.05*f;l=.14+1.9*f;}
    else if(band==1u){laneY=0.;lw=.012+.82*parts.g;l=.16+1.3*parts.g*parts.g;}
    else{laneY=-uLaneGap+(parts.a-.5)*1.25*uLaneW;lw=.016+.2*parts.b;l=(.5+.9*parts.b);}
    vec3 lp=vec3(x,laneY+2.*q*lw*uLaneW,0.);
    p=mix(p,lp,k);
    light=mix(light,l*(.25+1.1*r4*r4*r4+step(.985,r4)*1.8),k);
  }

  vec4 c=uVP*vec4(p,1.);
  float depth=exp(-max(c.w-uFocus,0.)*uFog)*smoothstep(.2,2.6,c.w);
  float lit=mix(1.,smoothstep(-3.2,2.6,p.z)*1.2+.16,1.-uFlat);
  vA=uGain*light*fade*depth*lit;
  gl_Position=c;
  vS=vec2(-1.);

  if(uSym>0.){
    // The symbol's own geometry: two quarter discs, row by row. docs/brand/kit/src/symbol.svg
    // First the line draws in to the symbol's width. Then the symbol opens from its own slit, like a shutter.
    float kx=smoothstep(0.,.55,uSym),ky=smoothstep(.45,1.,uSym);
    float y96=v*96.;
    float yu=y96<48.?y96:96.-y96;
    float xL=60.-sqrt(max(2304.-(48.-yu)*(48.-yu),0.)),xR=60.;
    if(y96>=48.){float a0=xL;xL=96.-xR;xR=96.-a0;}
    float xs=mix(xL,xR,t);
    vec2 sn=uSymBox.xy+vec2((xs-48.)/48.*uSymBox.z,-(y96-48.)/48.*uSymBox.w*ky);
    vec2 ndc=c.xy/max(c.w,.05);
    gl_Position=vec4(mix(ndc,sn,kx),0.,1.);
    vS=vec2(xs,y96);
    // Each row of the symbol is lit by the set's measured energy at that height: real strata, printed in light.
    vec4 sh=row(v,4.);
    float lightS=uSymGain*mix(.6,1.4,r2)*(.5+.95*dot(sh.rgb,vec3(.45,.4,.15)))*(.62+.62*pow(max(1.-abs(y96-48.)/48.,1e-4),1.4));
    vA=mix(vA,lightS*mix(.03,1.,ky*ky),kx);
    if(!(vA>=0.&&vA<1e3)) vA=0.;
  }
}`;

const LINE_FS = `#version 300 es
precision highp float;
uniform float uSymMask; in float vA; in vec2 vS; out vec4 o;
bool piece(vec2 s){
  if(s.x>60.||s.x<12.) return false;
  float d=length(s-vec2(60.,48.)); if(d>48.) return false;
  float edge=s.x<36.?48.-(s.x-12.)/6.:44.+(s.x-36.)/12.;
  return s.y<=edge;
}
void main(){
  float a=vA;
  if(uSymMask>0.&&vS.y>=0.){ bool on=piece(vS)||piece(vec2(96.)-vS); a*=mix(1.,on?1.:0.,uSymMask); }
  o=vec4(a,a,a,1.);
}`;

const QUAD_VS = `#version 300 es
out vec2 uv; void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); uv=p; gl_Position=vec4(p*2.-1.,0.,1.);}`;

const TEMPORAL_FS = `#version 300 es
precision highp float; uniform sampler2D a,b; uniform float k; in vec2 uv; out vec4 o;
void main(){ float p=texture(a,uv).r,c=texture(b,uv).r; if(!(p<1e4))p=0.; if(!(c<1e4))c=0.; o=vec4(mix(p,c,k)); }`;

const DOWN_FS = `#version 300 es
precision highp float; uniform sampler2D a; uniform vec2 px; in vec2 uv; out vec4 o;
void main(){ vec4 c=texture(a,uv)*4.;
  c+=texture(a,uv+px*vec2(-1,-1))+texture(a,uv+px*vec2(1,-1))+texture(a,uv+px*vec2(-1,1))+texture(a,uv+px*vec2(1,1));
  o=c/8.; }`;

const UP_FS = `#version 300 es
precision highp float; uniform sampler2D a; uniform vec2 px; in vec2 uv; out vec4 o;
void main(){ vec4 c=vec4(0.);
  c+=texture(a,uv+px*vec2(-2,0))+texture(a,uv+px*vec2(2,0))+texture(a,uv+px*vec2(0,-2))+texture(a,uv+px*vec2(0,2));
  c+=(texture(a,uv+px*vec2(-1,1))+texture(a,uv+px*vec2(1,1))+texture(a,uv+px*vec2(-1,-1))+texture(a,uv+px*vec2(1,-1)))*2.;
  o=c/12.; }`;

const COMP_FS = `#version 300 es
precision highp float; uniform sampler2D a,g; uniform float bloom,expo,time; uniform vec4 scrim; uniform float scrimK,topBand,dpx; uniform vec2 res;
in vec2 uv; out vec4 o;
float box(vec2 p,vec4 r,vec2 f){ vec2 m=smoothstep(r.xy-f,r.xy,p)*(1.-smoothstep(r.zw,r.zw+f,p)); return m.x*m.y; }
float n(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
void main(){
  vec3 c=vec3(texture(a,uv).r+texture(g,uv).r*bloom);
  c=max(c-.0016,0.);                                    // toe: faint hairs fall to true black, not to grey
  c=1.-exp(-c*expo);                                    // the exposure
  c=mix(c,c*c*(3.-2.*c),.55);                           // print contrast
  float f=max(min(res.x,res.y)*.16,res.y*.09);
  float m=1.-scrimK*box(uv*res,scrim,vec2(f));
  m*=1.-topBand*smoothstep(res.y-190.*dpx,res.y-52.*dpx,uv.y*res.y);
  c*=m;
  c=pow(c,vec3(1./2.2))*vec3(.957,.957,.949);           // never whiter than the brand's white
  float L=c.r;
  c+=(n(gl_FragCoord.xy)-.5)/255.*step(.004,L);         // removes banding; true black stays true black
  o=vec4(c,1.);
}`;

function program(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [t, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(t);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {};
  for (let i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i < n; i++) {
    const name = gl.getActiveUniform(p, i).name;
    u[name] = gl.getUniformLocation(p, name);
  }
  return { p, u };
}

// ---- The score. s is scene index + progress through that scene. Every track eases between its keys.
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * t * (t * (t * 6 - 15) + 10); };
function key(track, s, linear) {
  if (s <= track[0][0]) return track[0][1];
  for (let i = 1; i < track.length; i++) {
    if (s <= track[i][0]) {
      const [a, va] = track[i - 1], [b, vb] = track[i];
      const t = linear ? (s - a) / (b - a) : ss(a, b, s);
      return va + (vb - va) * t;
    }
  }
  return track[track.length - 1][1];
}

// The downbeat lands at s = FUSE. Beat tracks reach a whole bar there, so column 0 of both songs meets at x = 0.
const FUSE = 3.04;
const SCORE = {
  tip:   [[0, 1.75], [1, 1.45], [2, .75], [2.6, -.5], [3, -1.4], [FUSE + .02, -13]],
  align: [[1.1, 0], [2.5, 1]],
  fuse:  [[2.86, 0], [FUSE, 1]],
  flat:  [[0, .12], [1.2, .55], [2.2, 1], [3.5, 1], [3.86, .06], [4.2, .06], [4.44, 1], [5.2, 1], [5.6, .06], [5.86, .06], [6.34, .96], [9, 1]],
  width: [[0, 1.5], [1.2, 1.25], [2.86, .92], [FUSE, .006], [3.5, .006], [3.88, 1.36], [4.2, 1.25], [4.44, 1], [5.7, 1], [6.34, 1.05], [6.72, 1.05], [7.05, .62], [8.04, .62], [8.26, .24], [9, .24]],
  split: [[4.22, 0], [4.52, 1], [4.96, 1], [5.34, 0]],
  smear: [[0, 1.3], [1.5, 1.2], [2.7, .3], [3.5, .3], [3.9, 1.3], [4.24, 1.3], [4.5, .55], [5, .55], [5.4, 1.3], [5.86, 1.3], [6.34, .45], [7.05, .9]],
  over:  [[6.72, 0], [7.05, 1]],
  gain:  [[0, 1.55], [1.4, 1.4], [2.9, 1.3], [FUSE, 4.4], [3.22, 1.5], [3.5, 1.5], [3.88, 1.05], [6.6, 1.1], [7.05, 1.5], [8, 1.5], [8.2, .42], [9, .42]],
  shockR: [[FUSE, 0], [3.3, 13]],
  shockA: [[FUSE - .01, 0], [FUSE + .01, 1], [3.27, 1], [3.31, 0]],
  sym:   [[8.04, 0], [8.4, 1]],
  mask:  [[8.2, 0], [8.22, 1]],
  breath: [[8.4, .88], [8.53, 1.14], [8.66, .92], [8.76, 0]],
  bloom: [[0, .1], [2.9, .1], [FUSE, .5], [3.25, .16], [3.9, .1], [8.2, .1], [8.38, 0], [9, 0]],
};

const TIP_PORTRAIT = [[0, 3.3], [1, 1.9], [2, .85], [2.6, -.4], [3, -1.2], [FUSE + .02, -13]];

// Camera per orientation: [s, eye, target, roll in degrees]. A long lens: flat, photographic.
const LAND = [
  [0, [0, -1.75, 12.5], [0, -1.75, 0], -8],
  [1.2, [0, -1.15, 15.5], [0, -1.15, 0], -3],
  [2.6, [0, -1.15, 15], [0, -1.15, 0], 0],
  [FUSE, [0, 0, 18], [0, 0, 0], 0],
  [3.5, [0, 0, 18], [0, 0, 0], 0],
  [3.88, [1.5, .4, 10.5], [1.5, 0, 0], -11],
  [4.2, [1.2, .3, 10], [1.2, 0, 0], -9],
  [4.46, [0, -1.5, 18], [0, -1.5, 0], 0],
  [5.3, [0, -1.5, 18], [0, -1.5, 0], 0],
  [5.75, [-3, 1.4, 15], [1.8, 0, 0], 5],
  [6.45, [-12.8, 1.5, 4.3], [2.4, .15, .1], 4],
  [6.72, [-12.4, 1.5, 4.3], [2.4, .15, .1], 4],
  [7.05, [0, 6.3, 30], [0, 6.3, 0], 0],
  [7.96, [0, 6.3, 30], [0, 6.3, 0], 0],
  [8.2, [0, 0, 22], [0, 0, 0], 0],
];
const PORT = [
  [0, [0, 0, 25], [0, 0, 0], 90],
  [1.2, [0, 0, 22], [1, 0, 0], 90],
  [2.6, [0, 0, 19], [2.2, 0, 0], 90],
  [FUSE, [0, 0, 25], [2, 0, 0], 90],
  [3.5, [0, 0, 25], [2, 0, 0], 90],
  [3.88, [.5, .3, 13], [.5, 0, 0], 74],
  [4.2, [.4, .3, 12.5], [.4, 0, 0], 72],
  [4.46, [0, 0, 25], [1.9, 0, 0], 90],
  [5.3, [0, 0, 25], [1.9, 0, 0], 90],
  [5.75, [-3, 1, 21], [1.8, 0, 0], 82],
  [6.45, [-13, 2, 6.6], [2.2, .9, .1], 8],
  [6.72, [-12.6, 2, 6.6], [2.2, .9, .1], 8],
  [7.05, [0, -3.95, 34], [0, -3.95, 0], 90],
  [7.96, [0, -3.95, 34], [0, -3.95, 0], 90],
  [8.2, [0, 0, 26], [0, 0, 0], 90],
];
function camera(table, s) {
  let i = 1;
  while (i < table.length - 1 && s > table[i][0]) i++;
  const a = table[i - 1], b = table[i], t = ss(a[0], b[0], s);
  const lerp = (u, v) => u + (v - u) * t;
  return { eye: a[1].map((v, n) => lerp(v, b[1][n])), target: a[2].map((v, n) => lerp(v, b[2][n])), roll: lerp(a[3], b[3]) };
}
function viewProj(aspect, cam, fovY) {
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const r = cam.roll * Math.PI / 180;
  const f = norm(sub(cam.target, cam.eye));
  const s0 = norm(cross(f, [0, 1, 0])), u0 = cross(s0, f);
  const side = s0.map((v, i) => v * Math.cos(r) + u0[i] * Math.sin(r));
  const up = u0.map((v, i) => v * Math.cos(r) - s0[i] * Math.sin(r));
  const e = cam.eye;
  const y = 1 / Math.tan(fovY / 2), x = y / aspect, n = .1, fr = 200;
  const A = (fr + n) / (n - fr), B = 2 * fr * n / (n - fr);
  const V = [side[0], up[0], -f[0], 0, side[1], up[1], -f[1], 0, side[2], up[2], -f[2], 0, -dot(side, e), -dot(up, e), dot(f, e), 1];
  const m = new Float32Array(16);
  for (let c = 0; c < 4; c++) {
    const v = [V[c * 4], V[c * 4 + 1], V[c * 4 + 2], V[c * 4 + 3]];
    m[c * 4] = v[0] * x; m[c * 4 + 1] = v[1] * y; m[c * 4 + 2] = v[2] * A + v[3] * B; m[c * 4 + 3] = -v[2];
  }
  return m;
}

export const TIERS = [
  { n: 36000, m: 220 },
  { n: 24000, m: 180 },
  { n: 14000, m: 130 },
  { n: 8000, m: 100 },
];

export async function createEngine(canvas, { tier = 1, dataUrl = 'sound.json' } = {}) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: false });
  if (!gl) throw new Error('No WebGL2');
  if (!gl.getExtension('EXT_color_buffer_float') && !gl.getExtension('EXT_color_buffer_half_float')) throw new Error('No float render targets');
  gl.getExtension('OES_texture_float_linear');

  const data = await (await fetch(dataUrl)).json();
  const rows = data.rows.map((b) => Uint8Array.from(atob(b), (c) => c.charCodeAt(0)));
  const tex = new Uint8Array(rows.length * data.cols * 4);
  rows.forEach((r, i) => tex.set(r.subarray(0, data.cols * 4), i * data.cols * 4));
  const dataTex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, dataTex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, data.cols, rows.length, 0, gl.RGBA, gl.UNSIGNED_BYTE, tex);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  const line = program(gl, LINE_VS, LINE_FS);
  const temporal = program(gl, QUAD_VS, TEMPORAL_FS);
  const down = program(gl, QUAD_VS, DOWN_FS);
  const up = program(gl, QUAD_VS, UP_FS);
  const comp = program(gl, QUAD_VS, COMP_FS);
  const vao = gl.createVertexArray();
  gl.bindVertexArray(vao);

  const target = (w, h) => {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16F, w, h, 0, gl.RED, gl.HALF_FLOAT, null); // one channel: the light is white, and blending is far cheaper
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('Float target incomplete');
    return { t, f, w, h };
  };
  const free = (r) => { if (r) { gl.deleteTexture(r.t); gl.deleteFramebuffer(r.f); } };

  let rt = {}, W = 0, H = 0, rtScale = 1, cssW = 1, cssH = 1, first = true;
  let scaleCap = 1;
  function resize(w, h, dpr) {
    cssW = w; cssH = h;
    const d = Math.min(dpr, 2);
    const cw = Math.round(w * d), ch = Math.round(h * d);
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    // At 1x, supersample: a line one target-pixel wide lands below one screen pixel, which is what makes it a hair.
    rtScale = (d < 1.5 ? 1.33 : 1) * scaleCap;
    const rw = Math.round(cw * rtScale), rh = Math.round(ch * rtScale);
    if (rw === W && rh === H) return;
    W = rw; H = rh;
    Object.values(rt).flat().forEach(free);
    rt = {
      scene: target(W, H), acc: [target(W, H), target(W, H)],
      glow: [target(W >> 2, H >> 2), target(W >> 3, H >> 3), target(W >> 4, H >> 4)],
    };
    first = true;
  }

  const quad = () => gl.drawArrays(gl.TRIANGLES, 0, 3);
  const bind = (unit, t) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); };
  let flip = 0, frame = 0;
  let idleA = 0, idleC = 0;

  function render({ s, time, dt, scrim, scrimK, frozen }) {
    const k = (name, lin) => key(SCORE[name], s, lin);
    const portrait = cssH > cssW * 1.05;
    const aspect = cssW / cssH;
    const fovY = 30 * Math.PI / 180;
    const cam = camera(portrait ? PORT : LAND, s);
    const VP = viewProj(aspect, cam, fovY);

    const sym = k('sym'), breath = s > 8.4 ? k('breath') : 1;
    const ended = s > 8.76;

    // Beats. Scrolling plays the music: the first ribbon runs right, the second left, then one direction together.
    const scrollBeat = key([[0, 0], [FUSE, 32], [5.4, 64], [9, 96]], s, true);
    if (!frozen) {
      idleA += dt * .1 * (1 - ss(1, 2.4, s));
      idleC += dt * .1 * ss(3.5, 4, s);
    }
    const al = k('align');
    const lamC = 2;                                   // world units per beat once they share a tempo
    const [bpmA, bpmB] = data.bpm, mid = (bpmA + bpmB) / 2;
    const lamA = lamC * mid / bpmA, lamB = lamC * mid / bpmB;

    const P = line.p, u = line.u;
    gl.bindFramebuffer(gl.FRAMEBUFFER, rt.scene.f);
    gl.viewport(0, 0, W, H);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const tierNow = TIERS[tier];
    if (!ended) {
      gl.useProgram(P);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      bind(0, dataTex); gl.uniform1i(u.uD, 0);
      gl.uniformMatrix4fv(u.uVP, false, VP);
      const W0 = portrait ? 10 : 13;
      gl.uniform1f(u.uSmear, k('smear')); gl.uniform1f(u.uM, tierNow.m); gl.uniform1f(u.uW0, W0); gl.uniform1f(u.uT, time);
      gl.uniform1f(u.uTip, key(portrait ? TIP_PORTRAIT : SCORE.tip, s));
      gl.uniform1f(u.uAlign, al); gl.uniform1f(u.uFuse, k('fuse'));
      gl.uniform1f(u.uBeatA, -scrollBeat - idleA); gl.uniform1f(u.uBeatB, scrollBeat + idleA + 21.5);
      gl.uniform1f(u.uBeatC, -scrollBeat - idleC);
      gl.uniform2f(u.uLambda, lamA, lamB);
      gl.uniform1f(u.uFlat, k('flat')); gl.uniform1f(u.uWidth, k('width') * (portrait ? .8 : 1)); gl.uniform1f(u.uKick, 1);
      gl.uniform1f(u.uSplit, k('split'));
      const h = cam.eye[2] * Math.tan(fovY / 2);
      gl.uniform1f(u.uLaneGap, portrait ? h * aspect * .62 : h * .4);
      gl.uniform1f(u.uLaneW, portrait ? .54 : 1);
      gl.uniform1f(u.uOver, k('over'));
      gl.uniform1f(u.uShockR, k('shockR')); gl.uniform1f(u.uShockA, k('shockA'));
      gl.uniform1f(u.uFar, key([[5.86, 0], [6.3, 1], [6.8, 1], [7.05, 0]], s));
      gl.uniform1f(u.uFog, key([[5.8, .05], [6.3, .3], [6.8, .3], [7.05, .05]], s)); gl.uniform1f(u.uFocus, Math.hypot(...cam.eye.map((v, i) => v - cam.target[i])) + 2);
      gl.uniform1f(u.uSym, sym);
      // Exposure holds still across tiers: fewer lines, each brighter. Thinner lines on a denser target, each brighter.
      const cover = key([[FUSE - .012, 1], [FUSE - .004, .72], [7.9, .72], [8.04, 1]], s);
      const drawn = Math.round(tierNow.n * cover);
      const lineGain = (36000 / drawn) * cover * (H / 1350) * .0058 * (cover < 1 ? 1.2 : 1);
      gl.uniform1f(u.uGain, lineGain * k('gain'));
      const symPx = Math.min(cssW * .23, cssH * .17, 170);
      gl.uniform4f(u.uSymBox, 0, 0, symPx / (cssW / 2), symPx / (cssH / 2));
      // One target-pixel row holds n/rows lines. Solve for a pixel value of about 1.1 before exposure.
      const rowsPx = (symPx * 2) * (canvas.height / cssH) * rtScale;
      gl.uniform1f(u.uSymGain, 1.9 * rowsPx / tierNow.n * breath);
      gl.uniform1f(line.u.uSymMask, k('mask'));
      gl.drawArraysInstanced(gl.LINE_STRIP, 0, tierNow.m, drawn);
      gl.disable(gl.BLEND);
    }

    // Persistence of light: a short trail while the scroll moves, and sub-pixel resolve at rest.
    const prev = rt.acc[flip], next = rt.acc[1 - flip]; flip = 1 - flip;
    gl.bindFramebuffer(gl.FRAMEBUFFER, next.f);
    gl.useProgram(temporal.p);
    bind(0, prev.t); bind(1, rt.scene.t);
    gl.uniform1i(temporal.u.a, 0); gl.uniform1i(temporal.u.b, 1);
    gl.uniform1f(temporal.u.k, first ? 1 : 1 - Math.exp(-Math.max(dt, .001) / .05));
    first = false;
    quad();

    // Halation.
    let src = next, glow = rt.glow;
    gl.useProgram(down.p); gl.uniform1i(down.u.a, 0);
    for (const g of glow) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, g.f); gl.viewport(0, 0, g.w, g.h);
      bind(0, src.t);
      gl.uniform2f(down.u.px, 1 / src.w, 1 / src.h);
      quad(); src = g;
    }
    gl.useProgram(up.p); gl.uniform1i(up.u.a, 0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = glow.length - 1; i > 0; i--) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, glow[i - 1].f); gl.viewport(0, 0, glow[i - 1].w, glow[i - 1].h);
      bind(0, glow[i].t);
      gl.uniform2f(up.u.px, 1 / glow[i].w, 1 / glow[i].h);
      quad();
    }
    gl.disable(gl.BLEND);

    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.useProgram(comp.p);
    bind(0, next.t); bind(1, glow[0].t);
    gl.uniform1i(comp.u.a, 0); gl.uniform1i(comp.u.g, 1);
    gl.uniform1f(comp.u.bloom, k('bloom')); gl.uniform1f(comp.u.expo, 1.5);
    const d = canvas.width / cssW;
    gl.uniform2f(comp.u.res, canvas.width, canvas.height);
    gl.uniform4f(comp.u.scrim, scrim[0] * d, canvas.height - scrim[3] * d, scrim[2] * d, canvas.height - scrim[1] * d);
    gl.uniform1f(comp.u.scrimK, scrimK);
    gl.uniform1f(comp.u.topBand, 1 - ss(8.04, 8.2, s)); gl.uniform1f(comp.u.dpx, d);
    quad();
    frame++;
  }

  return {
    resize,
    render,
    get gl() { return gl; },
    get tier() { return tier; },
    setTier(t) { tier = t; },
    setScaleCap(c) { scaleCap = c; W = 0; },
    renderer() { const e = gl.getExtension('WEBGL_debug_renderer_info'); return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'unknown'; },
  };
}
