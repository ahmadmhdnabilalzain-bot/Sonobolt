var Dt="CQ0OKCkqLy8yPTM0Mzg6NEw2LVNHOzQwMDw1Ni85sefkzeS94dD23eTZ8dPi2f7m6sjgvODJ8d7l0O7Q5dn93Wuai6venNro4bLmru+i4+bjq/Ks2qjh6N648bvnnerp4M7p1vTa7e3f1P/V6Nfn6enL5Nv/0fTO4NTw3OLX5fvky+K629Dx4eXT78/i1f/n6cXivN/K8t3h0+7Q3dr+3ZJ7g6vhr+Lr6drv1+LO8+Tj1ujU4tfg5t3W6dbkuu/r6snt79vt/+Lm3e7l6dfv5erP7e/b8vDk5c3x4OnW/+9ZppmQhYp9h4WNgZCKhI2PWJqTkoqZgZSSnImKh5CPxNrRvM/9783Q19bO3OL0x+DT1rrQ+PHI09nUz93b6Mff0smavOLIhrOrqHKQi5NSc3RsR1VlUzRBPjYiIyEbDAYJDQ4oKSovLzI9MzQzODo0TDYtU0c7NDAwPDU2Lzmx5+TN5L3h0Pbd5Nnx0+LZ/ubqyOC84Mnx3uXQ7tDl2f3da5qLq96c2ujhsuau76Lj5uOr8qzaqOHo3rjxu+ed6ungzunW9Nrt7d/U/9Xo1+fp6cvk2//R9M7g1PDc4tfl++TL4rrb0PHh5dPvz+LV/+fpxeK838ry3eHT7tDd2v7dknuDq+Gv4uvp2u/X4s7z5OPW6NTi1+Dm3dbp1uS67+s=",qt="TVNRUkRWXm9RV0lXUUhdhJCIjYGOjZaOrbe5yMWKwrzRxN672djVx/Kz3fLV7Onc6Lno5NnR7N7g2N7L3NTmy+7I1cjuxNrq8bva3ujU/NzjvvnO6sjs0/u1287px8nZ47vc7fa99+Xswc7f4NHh8fCy8sv/zODK88bj1uzT7M7uxf/g7Mbp4ObK7evrxtTX7bnd4vHK2vD10d3/6q3b4uXD4szzyOPs8b7u2uzb2szgv+za6tLg4u+z4vDl1dXn4Kjk3Ny35+Dj0+Xi3rvu0emXu8npwL7p6au26ei/2OPnsvDZ1s/u2+yw7/Toytz86sP75+/K29zsy/DV5M3K5vjQ7tztxuDn+MjZ0963497qyNnj6dTX6+q77OLi7sbiy4phQEBUTkNZU1tTP0pQen2Sl7nEudLd2tXf3OPm3Nbe39Ln8N7e2dzo1ujd5sXW3N7q5tnh3e/e6+nc4uzb2t211eHlx+Pe5rXc5OrR8/DmqeTt3rTs1Nq01tX0ssPu4/bQ4eD24efv4OTf3N/d5tvk7+Hp9/jk4ujT2O7Y2Nbq4+Pj6872/+Px7uDV3+rk2//v1uLi3+Lj5+Pi4PDZ69GtpYlyTCgRAwBNU1FSRFZeb1FXSVdRSF2EkIiNgY6Nlo6tt7nIxYrCvNHE3rvZ2NXH8rPd8tXs6dzouejk2dE=",It="dWR0Zbmfpq/EsLy2a3F+jI5/hGptd3aJho6LVGi4tbe82cXdzNzRt6aSl9rZyc3SyLOyrarNrbuzuL2koqSZoJuqnK+lsqaglZqBhIeFhHRzfmp2aJKvdXNcWZKWmoGFfZeRg4qEf47DqqqviHaPkKmRn5KCgoSCfomJlqd5nKKlkXO2sLOt2cqwucCiq6OtoKdsYWyBeonH0sPAqai7s7G8s7Gyl5efnI2gqqy/v6WrrMacmJGwuK+3vKzLx9HVuL6o2NHO0azIwcXCbcvFx9KxnqeEfY6fjo+Ch4OEhIF0n5u2wal1XmWOnZCZs6q9uaqtrZmpqaemlpyXjYdVmrC6//rrz9rPy8e5x9fOzcElKFtVXliQeJe5eVJFSGxsdm+Ylp/Lq6mkjqGdkrOZqauNhZyRh4yAdYSMm6Whm4O4t6GTpJSVlYODjZSjrNLBYFdGNktffndvo4qRiYp9eHONvLajqqyorISffHFtaWpgVVFzQUZJQERBQEhRXX6GtOHk7e//////cW92c9LKxMOamJ+ViYaFe39+gpmWh4eRgpBQgXySfIaQn6ScndPp3Jbl5eL218jA2M6zxMyqo6K7w9DS0s/NoYNzs7KutreshFlSjWdzfOPg5LWqpFE8R1RPS4B4aU6DpZuagHxcTlF4c298gHz09e/6//Osm6s=";var ut=170;var Pt=o=>Uint8Array.from(atob(o),r=>r.charCodeAt(0)),Ht=`#version 300 es
precision highp float;
uniform mat4 uVP;
uniform vec2 uShift;
uniform float uFeed, uSlider, uApart, uLean, uLiftIn, uMScale, uSide, uFlare, uCut, uAmp;
uniform vec3 uTouch;
uniform sampler2D uData;

// The open sides leave the slider along a circular arc, then run straight.
// d is the arc length below the slider. Exact arc length, so teeth keep their spacing.
const float K = 0.058;
void spine(float y, float s, out vec3 p, out vec2 U, out vec2 T, out float d) {
  d = min(uSlider - y, uCut);
  y = uSlider - d;
  float e = max(d + 1.6, 0.0);
  float th0 = uFlare;
  float th = min(K * e, th0);
  float st = sin(th), ct = cos(th);
  float rest = e - th / K;
  float x = (1.0 - ct) / K + rest * sin(th0);
  float yy = -st / K - rest * cos(th0);
  float sep = 0.72 * smoothstep(-1.6, 1.8, d);
  float out_ = sep + x;
  p = vec3(s * out_, uSlider + 1.6 + yy, 0.0);
  if (e <= 0.0) p.y = y;
  // A live ribbon, not a ruler: the sides lift and fall gently as they leave.
  float wave = smoothstep(2.0, 16.0, d);
  p.z = wave * (0.55 * sin(d * 0.21 + s * 1.1) + 0.0035 * d * d);
  p.z -= 0.00035 * max(-d, 0.0) * max(-d, 0.0);
  // Lean with scroll speed. Decoration, may trail.
  float lean = uLean * smoothstep(0.0, 22.0, d) * s;
  p.x += lean * d * 0.035;
  // Arrival: the sides lift in from the bottom corners.
  float lift = uLiftIn * smoothstep(-2.0, 12.0, d);
  p.xy += vec2(s * 0.7, -1.0) * lift;
  U = vec2(-s * ct, -st);
  T = vec2(-s * st, ct);
}
float lookupW(float l, float s, float sym) {
  vec4 t = texture(uData, vec2((l + 0.5) / ${512}.0, 0.5));
  vec4 m = texture(uData, vec2((l * uMScale + 0.5) / ${512}.0, 0.5));
  float side = s < 0.0 ? t.r : t.g;
  return mix(side, m.b, sym);
}
`,ee=Ht+`
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase;
void main() {
  float i = float(gl_InstanceID) - ${ut/2}.0;
  float f = fract(uFeed);
  float y = i + f + (uSide > 0.0 ? 0.5 : 0.0);
  float l = i - floor(uFeed);
  float dd = uSlider - y;
  // Scene 4: this side arrives out of step until it locks.
  float off = uApart * 0.5 * smoothstep(-0.8, 1.2, dd) * (uSide > 0.0 ? 1.0 : 0.0);
  vec3 p; vec2 U, T; float d;
  spine(y + off, uSide, p, U, T, d);
  // The teeth that hit instead of entering.
  float rattle = uApart * (uSide > 0.0 ? 1.0 : 0.0) * exp(-max(d, 0.0) * 0.2) * 0.62 * (0.5 + 0.5 * sin(6.2832 * y));
  p.xy += vec2(uSide, 0.0) * rattle;
  vec3 q = aPos, n = aNor;
  // Touch: nearby teeth lift, in a short ripple.
  float t = (y - uTouch.x) / uTouch.y;
  float tl = uTouch.z * exp(-t * t);
  vec3 w = p + vec3(U * q.x + T * q.y, q.z + tl);
  vP = w;
  vN = vec3(U * n.x + T * n.y, n.z);
  vAO = aAO;
  vOpen = smoothstep(-1.5, 3.0, d);
  vBase = q.z;
  gl_Position = uVP * vec4(w, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
}`,oe=Ht+`
in vec3 aR; // row index, across 0..1, lip 0/1
out vec3 vP; out vec3 vN; flat out float vD; out vec3 vTape; out float vOpen;
void main() {
  float f = fract(uFeed);
  float y = (aR.x * 0.5 - ${ut/2}.0) + f + (uSide > 0.0 ? 0.5 : 0.0);
  float l = aR.x * 0.5 - ${ut/2}.0 - floor(uFeed);
  float dd = uSlider - y;
  float off = uApart * 0.5 * smoothstep(-0.8, 1.2, dd) * (uSide > 0.0 ? 1.0 : 0.0);
  vec3 p; vec2 U, T; float d;
  spine(y + off, uSide, p, U, T, d);
  float sym = smoothstep(0.0, 8.0, y - uSlider);
  float loud = lookupW(l, uSide, sym);
  float W = 3.1 + 2.0 * loud * uAmp;
  float a = mix(0.02, W, aR.y);
  vec3 w = p + vec3(-U * a, -0.09 - 0.14 * aR.z);
  // Fabric rises a hair where the teeth grip it.
  w.z += 0.05 * smoothstep(1.5, 1.0, a);
  vP = w;
  vN = normalize(vec3(-U * (0.25 * sin(d * 0.21 + uSide * 1.1) * smoothstep(2.0, 16.0, d)) + vec2(0.0, 0.0), 1.0));
  vN = mix(vN, vec3(-U, 0.0), aR.z);
  vD = d;
  vTape = vec3(l, a, W);
  vOpen = smoothstep(-1.5, 3.0, d);
  gl_Position = uVP * vec4(w, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
}`,kt=`#version 300 es
precision highp float;
uniform mat4 uVP; uniform mat4 uModel; uniform vec2 uShift;
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase;
void main() {
  vec4 w = uModel * vec4(aPos, 1.0);
  vP = w.xyz;
  vN = mat3(uModel) * aNor;
  vAO = aAO; vOpen = 0.0; vBase = 1.0;
  gl_Position = uVP * w;
  gl_Position.xy += uShift * gl_Position.w;
}`,Gt=`#version 300 es
precision highp float;
uniform vec3 uEye; uniform vec2 uLightC; uniform float uSweep, uFadeY, uFadeH, uFade, uRes;
uniform vec4 uSlRect; // slider centre, half size, for its contact shadow
uniform vec4 uTabRect; uniform vec2 uTabAxis;
uniform vec3 uSideA, uSideB;
const vec3 GROUND = vec3(0.04314, 0.04314, 0.04706);

float box(vec2 q, vec2 h, float s) {
  vec2 d = abs(q) - h;
  return (1.0 - smoothstep(-s, s, d.x)) * (1.0 - smoothstep(-s, s, d.y));
}
// One dark studio, computed and not sampled. Panels sit on a plane above the focus, so a highlight
// travels along the teeth as they rise, the way light moves on real metal.
vec3 studio(vec3 P, vec3 R, float rough) {
  vec3 c = vec3(0.0035, 0.0036, 0.004) + vec3(0.012) * max(R.y, 0.0);
  if (R.z > 0.02) {
    float t = (24.0 - P.z) / R.z;
    vec2 q = P.xy + R.xy * t - uLightC;
    float s = 0.25 + rough * t * 0.55;
    c += vec3(5.6, 5.55, 5.5) * box(q - vec2(-9.0, 13.0), vec2(13.0, 6.0), s);
    c += vec3(1.5) * box(q - vec2(15.0, 3.0), vec2(2.0, 22.0), s);
    c += vec3(0.5, 0.52, 0.56) * box(q - vec2(-2.0, -18.0), vec2(26.0, 5.0), s * 1.4);
    c += vec3(7.0) * box(q - vec2(uSweep, 6.0), vec2(1.8, 44.0), s);
  }
  // A long low strip, so chamfers and bevels catch one hard line.
  float low = smoothstep(0.62, 0.42, R.z) * smoothstep(0.0, 0.3, R.z);
  c += vec3(1.25) * low * smoothstep(-0.4, 0.5, -R.x * 0.7 + R.y);
  return c;
}
float shadowAt(vec2 p) {
  vec2 d = abs(p - uSlRect.xy) - uSlRect.zw;
  float a = 1.0 - smoothstep(-0.2, 1.3, max(d.x, d.y));
  vec2 q = p - uTabRect.xy - vec2(0.35, -0.5);
  q = vec2(q.x * uTabAxis.x - q.y * uTabAxis.y, q.x * uTabAxis.y + q.y * uTabAxis.x);
  vec2 e = abs(q) - uTabRect.zw;
  float b = 1.0 - smoothstep(-0.5, 1.6, max(e.x, e.y));
  return 1.0 - max(a * 0.86, b * 0.72);
}
vec3 finish(vec3 c, float noise) {
  c = c / (c + 0.72) * 1.42; // soft shoulder, so highlights hold their edge
  c = pow(max(c, vec3(0.0)), vec3(1.0 / 2.2));
  c += (noise - 0.5) / 255.0 * 1.6; // no post pass to dither for us
  float y = gl_FragCoord.y;
  float light = smoothstep(uFadeY - uFadeH, uFadeY, y);
  return mix(GROUND, c, light * uFade);
}
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
`,Ct=Gt+`
uniform vec3 uF0; uniform float uRough, uUseSide, uSideNow, uGlow;
in vec3 vP; in vec3 vN; in float vAO; in float vOpen; in float vBase;
out vec4 o;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(uEye - vP);
  float fw = length(fwidth(N));
  float rough = clamp(uRough + fw * 0.55, 0.0, 1.0);
  vec3 R = reflect(-V, N);
  vec3 F0 = uF0;
  if (uUseSide > 0.5) F0 = mix(F0, uSideNow < 0.0 ? uSideA : uSideB, vOpen);
  float NV = max(dot(N, V), 0.0);
  vec3 F = F0 + (1.0 - F0) * pow(1.0 - NV, 5.0) * (1.0 - rough * 0.6);
  vec3 c = F * studio(vP, R, rough);
  // A breath of diffuse so anodised colour reads even out of the highlights.
  float dif = max(dot(N, normalize(vec3(-0.35, 0.5, 0.8))), 0.0);
  c += (uUseSide > 0.5 ? F0 * 0.085 : F0 * 0.05) * dif * dif;
  c += F0 * uGlow;
  c *= vAO * mix(1.0, shadowAt(vP.xy), step(vBase, 0.9) * uUseSide);
  o = vec4(finish(c, ign(gl_FragCoord.xy)), 1.0);
}`,ae=Gt+`
uniform float uSideNow;
in vec3 vP; in vec3 vN; flat in float vD; in vec3 vTape; in float vOpen;
out vec4 o;
void main() {
  float l = vTape.x, a = vTape.y, W = vTape.z;
  vec2 dl = vec2(fwidth(l), fwidth(a));
  float px = max(dl.x, dl.y);
  // Woven: fine warp and weft, fading out before it can alias.
  float wv = 1.0 - smoothstep(0.05, 0.16, px);
  float warp = sin(a * 31.0), weft = sin(l * 37.0);
  float cell = warp * weft;
  vec3 N = normalize(vN + vec3(0.32 * cos(a * 31.0) * weft, 0.32 * cos(l * 37.0) * warp, 0.0) * wv);
  vec3 V = normalize(uEye - vP);
  vec3 L = normalize(vec3(-0.45, 0.55, 0.72));
  float dif = max(dot(N, L), 0.0);
  float sheen = pow(1.0 - max(dot(N, V), 0.0), 3.0);
  vec3 cloth = vec3(0.0042, 0.0042, 0.0047) * (0.75 + 0.5 * cell * wv);
  // Falls off from the focus: the studio light is a pool, not a floodlight.
  float pool = 1.0 / (1.0 + dot(vP.xy - uLightC, vP.xy - uLightC) * 0.0024);
  vec3 c = cloth * (0.3 + 3.3 * dif * pool) + vec3(0.012) * sheen * pool;
  // A soft reflection of the key panel, faint on cloth.
  vec3 R = reflect(-V, N);
  if (R.z > 0.02) { vec2 kq = vP.xy + R.xy * (24.0 - vP.z) / R.z - uLightC; c += 0.024 * box(kq - vec2(-9.0, 13.0), vec2(13.0, 6.0), 9.0); }
  // Contact: the teeth darken the tape they sit on.
  float contact = smoothstep(0.76, 1.3, a);
  float tooth = 0.5 + 0.5 * cos(l * 6.2832);
  c *= mix(0.1 + 0.25 * tooth, 1.0, contact);
  // Outer edge: a cut edge, with one fine lit line of frayed thread.
  float ed = W - a;
  c += vec3(0.018) * (1.0 - smoothstep(0.0, 0.06 + px, ed)) * pool;
  // Stitching along the teeth.
  float st = smoothstep(0.1 + px, 0.05, abs(a - 1.42));
  float dash = smoothstep(0.1, 0.2, abs(fract(l * 2.5) - 0.5));
  float stWv = 1.0 - smoothstep(0.1, 0.34, px);
  c += vec3(0.022, 0.022, 0.024) * st * dash * stWv * pool * (0.55 + dif);
  c *= 1.0 - 0.35 * smoothstep(0.16 + px, 0.06, abs(a - 1.42)) * (1.0 - dash) * stWv;
  // Lit bars: one per beat, inside the tape and never past it. The song's real loudness.
  float b0 = 1.78, b1 = max(W - 0.3, b0 + 0.05);
  float along = abs(fract(l + 0.5) - 0.5);
  float halfW = max(0.024, dl.x * 0.52);
  float bar = 1.0 - smoothstep(halfW - dl.x * 0.5, halfW + dl.x * 0.5, along);
  bar *= smoothstep(b0 - dl.y, b0 + dl.y, a) * (1.0 - smoothstep(b1 - dl.y, b1 + dl.y, a));
  bar *= 0.72 + 0.28 * min(1.0, 0.024 / max(halfW, 0.0001));
  vec3 tint = mix(vec3(0.905), uSideNow < 0.0 ? uSideA : uSideB, vOpen);
  c = mix(c, tint * 1.05, bar * 0.92);
  c *= shadowAt(vP.xy);
  o = vec4(finish(c, ign(gl_FragCoord.xy)), 1.0);
}`,ne=`#version 300 es
precision mediump float;
uniform float uFade;
out vec4 o;
void main() { o = vec4(mix(vec3(0.04314, 0.04314, 0.04706), vec3(0.9569, 0.9569, 0.9490), uFade), 1.0); }`;function Mt(o,r,t){let c=t.p.length/3;for(let e of o)for(let i of e)t.p.push(i[0],i[1],i[2]),t.a.push(i[3]===void 0?1:i[3]);let n=o[0].length;for(let e=0;e<o.length-1;e++)for(let i=0;i<(r?n:n-1);i++){let s=c+e*n+i,l=c+e*n+(i+1)%n,h=s+n,d=l+n;t.i.push(s,l,d,s,d,h)}}function St(o,r){let t=o.p,c=r?o.i.slice():o.i,n=new Float32Array(t.length);if(r)for(let e=0;e<c.length;e+=3){let i=c[e+1];c[e+1]=c[e+2],c[e+2]=i}for(let e=0;e<c.length;e+=3){let i=c[e]*3,s=c[e+1]*3,l=c[e+2]*3,h=t[s]-t[i],d=t[s+1]-t[i+1],y=t[s+2]-t[i+2],m=t[l]-t[i],v=t[l+1]-t[i+1],p=t[l+2]-t[i+2],T=d*p-y*v,M=y*m-h*p,E=h*v-d*m;for(let S of[i,s,l])n[S]+=T,n[S+1]+=M,n[S+2]+=E}for(let e=0;e<n.length;e+=3){let i=Math.hypot(n[e],n[e+1],n[e+2])||1;n[e]/=i,n[e+1]/=i,n[e+2]/=i}return{p:new Float32Array(t),n,a:new Float32Array(o.a),i:new Uint16Array(c)}}function re(o,r){let t=[],c=o.length;for(let n=0;n<c;n++){let e=o[(n-1+c)%c],i=o[n],s=o[(n+1)%c],l=o[(n+2)%c];for(let h=0;h<r;h++){let d=h/r,y=d*d,m=y*d;t.push([0,1].map(v=>.5*(2*i[v]+(s[v]-e[v])*d+(2*e[v]-5*i[v]+4*s[v]-l[v])*y+(3*i[v]-e[v]-3*s[v]+l[v])*m)))}}return t}function ie(){let o=[[-.98,0],[-.95,.27],[-.82,.41],[-.46,.425],[-.36,.29],[-.14,.245],[.12,.24],[.3,.2],[.38,.11],[.395,0]],r=o.concat(o.slice(1,-1).reverse().map(([p,T])=>[p,-T])),t=re(r.reverse(),1).map((p,T,M)=>p),c=t.length,n=t.map((p,T)=>{let M=t[(T+1)%c],E=t[(T-1+c)%c],S=M[0]-E[0],O=M[1]-E[1],z=Math.hypot(S,O)||1;return[-O/z,S/z]}),i=[[0,0,.2],[0,.17,.6],[.045,.245,1],[.115,.285,1]].map(([p,T,M])=>t.map((E,S)=>[E[0]+n[S][0]*p,E[1]+n[S][1]*p,T,M])),s={p:[],a:[],i:[]};Mt(i,!0,s);let l=i[i.length-1],h=(i.length-1)*c,d=[-.68,-.34,0,.2],y=s.p.length/3;for(let p of d)s.p.push(p,0,.312),s.a.push(1);let m=p=>{let T=0;for(let M=1;M<d.length;M++)Math.abs(d[M]-p)<Math.abs(d[T]-p)&&(T=M);return T};for(let p=0;p<c;p++){let T=m(l[p][0]),M=m(l[(p+1)%c][0]);s.i.push(h+p,h+(p+1)%c,y+M),T!==M&&s.i.push(h+p,y+M,y+T)}let v=St(s);for(let p=0;p<v.p.length;p+=3){if(v.p[p+2]<.27)continue;let T=v.p[p],M=v.p[p+1],E=(T+.28)*.34,S=M*.72,O=Math.hypot(E,S,1);v.n[p]=E/O,v.n[p+1]=S/O,v.n[p+2]=1/O}return v}function Yt(o,r,t,c,n,e,i){let s=[];for(let l=0;l<=n;l++){let h=Math.PI*(1-l/n),d=Math.cos(h),y=Math.sin(h);s.push([r*Math.sign(d)*Math.abs(d)**(2/e),o,c+t*Math.abs(y)**(2/e),i])}return s}function se(){let o={p:[],a:[],i:[]},r=-2.2,t=2,c=18,n=[];for(let l=0;l<=c;l++){let h=l/c,d=r+(t-r)*h,y=h*h*(3-2*h),m=3.05+(1.58-3.05)*y,v=.9+.34*Math.sin(Math.PI*Math.min(1,h*1.15)),p=Math.min(1,Math.min(h,1-h)*14),T=Yt(d,m*(.965+.035*p),v*(.55+.45*Math.sqrt(p)),-.06,22,3.2,1);for(let M of T){let E=M[0]/m;M[2]+=.2*Math.exp(-E*E*14)*Math.sin(Math.PI*h)*p}n.push(T)}Mt(n,!1,o);let e=(l,h)=>{let d=l.reduce((m,v)=>[m[0]+v[0],m[1]+v[1],m[2]+v[2]],[0,0,0]).map(m=>m/l.length),y=o.p.length/3;o.p.push(d[0],d[1],-.06),o.a.push(.1);for(let m of l)o.p.push(m[0],m[1],m[2]),o.a.push(.25);for(let m=0;m<l.length-1;m++)h?o.i.push(y,y+2+m,y+1+m):o.i.push(y,y+1+m,y+2+m)};e(n[0],!0),e(n[c],!1);let i=12,s=[];for(let l=0;l<=i;l++){let h=l/i,d=-1.05+2.1*h,y=Math.sin(Math.PI*h)**.55,m=Yt(d,.5-.06*Math.sin(Math.PI*h),.26,1+1*y,10,3,1);s.push(m)}return Mt(s,!1,o),St(o)}function Vt(o,r,t,c,n,e){let i=0,s=40,l=Math.cos(o),h=Math.sin(o);for(let d=0;d<26;d++){let y=(i+s)/2,m=Math.abs(y*l-r)-c+e,v=Math.abs(y*h-t)-n+e;Math.hypot(Math.max(m,0),Math.max(v,0))+Math.min(Math.max(m,v),0)-e<0?i=y:s=y}return[i*l,i*h]}var tt={w:3.5,h:8.8,topOver:1.25};function ce(){let o={p:[],a:[],i:[]},{w:r,h:t,topOver:c}=tt,n=r/2,e=c-t/2,i=t/2,s=64,l=(d,y,m,v)=>Array.from({length:s},(p,T)=>{let M=-(T/s*Math.PI*2);if(v===void 0){let S=Vt(M,0,e,n-d,i-d,.58-d*.6);return[S[0],S[1],y,m]}let E=Vt(M,0,.12,.74+v,.56+v,.22+v*.6);return[E[0],E[1],y,m]}),h=[l(0,-.3,.55),l(0,-.06,1),l(.05,0,1),l(.14,.05,1),l(.14,.05,1,.14),l(0,0,1,.05),l(0,-.3,.3,0)];return Mt(h,!0,o),St(o,!0)}function le(o,r,t,c){let n={p:[],a:[],i:[]},e=(l,h)=>[(l-48)*o+r,-(h-48)*o+t,c],i=(l,h,d,y,m)=>Array.from({length:m+1},(v,p)=>{let T=d+(y-d)*(p/m);return[l+48*Math.cos(T),h+48*Math.sin(T)]}),s=(l,h)=>{let d=n.p.length/3;for(let[y,m]of[l,...h]){let v=e(y,m);n.p.push(v[0],v[1],v[2]),n.a.push(1)}for(let y=0;y<h.length-1;y++)n.i.push(d,d+1+y,d+2+y)};return s([60,0],[...i(60,48,-Math.PI/2,-Math.PI,48).slice(1),[36,44],[60,46]]),s([36,96],[...i(36,48,Math.PI/2,0,48).slice(1),[60,52],[36,50]]),St(n)}function fe(){let o=ut*2+1,r=[0,.18,.4,1,1],t=new Float32Array(o*r.length*3),c=[],n=0;for(let e=0;e<o;e++)for(let i=0;i<r.length;i++)t[n++]=e,t[n++]=r[i],t[n++]=i===r.length-1?1:0;for(let e=0;e<o-1;e++)for(let i=0;i<r.length-1;i++){let s=e*r.length+i,l=s+1,h=s+r.length,d=h+1;c.push(s,h,d,s,d,l)}return{r:t,i:new Uint16Array(c)}}var $=(o,r)=>{let t=new Float32Array(16);for(let c=0;c<4;c++)for(let n=0;n<4;n++)t[c*4+n]=o[n]*r[c*4]+o[n+4]*r[c*4+1]+o[n+8]*r[c*4+2]+o[n+12]*r[c*4+3];return t},Bt=o=>{let r=Math.cos(o),t=Math.sin(o);return[1,0,0,0,0,r,t,0,0,-t,r,0,0,0,0,1]},Wt=o=>{let r=Math.cos(o),t=Math.sin(o);return[r,0,-t,0,0,1,0,0,t,0,r,0,0,0,0,1]},Xt=o=>{let r=Math.cos(o),t=Math.sin(o);return[r,t,0,0,-t,r,0,0,0,0,1,0,0,0,0,1]},At=(o,r,t)=>[1,0,0,0,0,1,0,0,0,0,1,0,o,r,t,1],ue=(o,r,t,c)=>{let n=1/Math.tan(o/2);return[n/r,0,0,0,0,n,0,0,0,0,(c+t)/(t-c),-1,0,0,2*c*t/(t-c),0]};function Kt(o,r={}){let t=o.getContext("webgl2",{antialias:!0,alpha:!1,depth:!0,stencil:!1,powerPreference:"high-performance",preserveDrawingBuffer:!!r.preserve,desynchronized:!1});if(!t)return null;let c=(a,F)=>{let A=t.createShader(a);if(t.shaderSource(A,F),t.compileShader(A),!t.getShaderParameter(A,t.COMPILE_STATUS))throw new Error(t.getShaderInfoLog(A));return A},n=(a,F,A)=>{let R=t.createProgram();if(t.attachShader(R,c(t.VERTEX_SHADER,a)),t.attachShader(R,c(t.FRAGMENT_SHADER,F)),A.forEach((L,w)=>t.bindAttribLocation(R,w,L)),t.linkProgram(R),!t.getProgramParameter(R,t.LINK_STATUS))throw new Error(t.getProgramInfoLog(R));let b={},V=t.getProgramParameter(R,t.ACTIVE_UNIFORMS);for(let L=0;L<V;L++){let w=t.getActiveUniform(R,L).name;b[w]=t.getUniformLocation(R,w)}return{p:R,u:b}},e=["aPos","aNor","aAO"],i={tooth:n(ee,Ct,e),tape:n(oe,ae,["aR"]),rigid:n(kt,Ct,e),flat:n(kt,ne,e)},s=a=>{let F=t.createVertexArray();return t.bindVertexArray(F),[[a.p,3],[a.n,3],[a.a,1]].forEach(([A,R],b)=>{t.bindBuffer(t.ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ARRAY_BUFFER,A,t.STATIC_DRAW),t.enableVertexAttribArray(b),t.vertexAttribPointer(b,R,t.FLOAT,!1,0,0)}),t.bindBuffer(t.ELEMENT_ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ELEMENT_ARRAY_BUFFER,a.i,t.STATIC_DRAW),{v:F,count:a.i.length}},l=s(ie()),h=s(se()),d=s(ce()),y=3.1/96,m=-tt.h+tt.topOver+tt.w*.62+.2,v=s(le(y,0,m,.062)),p=fe(),T=t.createVertexArray();t.bindVertexArray(T),t.bindBuffer(t.ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ARRAY_BUFFER,p.r,t.STATIC_DRAW),t.enableVertexAttribArray(0),t.vertexAttribPointer(0,3,t.FLOAT,!1,0,0),t.bindBuffer(t.ELEMENT_ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ELEMENT_ARRAY_BUFFER,p.i,t.STATIC_DRAW),t.bindVertexArray(null);let M=Pt(Dt),E=Pt(qt),S=Pt(It),O=new Uint8Array(512*4);for(let a=0;a<512;a++)O[a*4]=M[a],O[a*4+1]=E[a],O[a*4+2]=S[a],O[a*4+3]=255;t.bindTexture(t.TEXTURE_2D,t.createTexture()),t.texImage2D(t.TEXTURE_2D,0,t.RGBA8,512,1,0,t.RGBA,t.UNSIGNED_BYTE,O),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_MIN_FILTER,t.LINEAR),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_MAG_FILTER,t.LINEAR),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_WRAP_S,t.REPEAT),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_WRAP_T,t.CLAMP_TO_EDGE),t.enable(t.DEPTH_TEST),t.enable(t.CULL_FACE),t.clearColor(11/255,11/255,12/255,1);let z=1,D=1,P={calls:0,tris:0,w:1,h:1,dpr:1},J=a=>a<=.04045?a/12.92:((a+.055)/1.055)**2.4,et=a=>[J((a>>16&255)/255),J((a>>8&255)/255),J((a&255)/255)],it=et(r.sideA??14717274),G=et(r.sideB??7248880),W=r.gpuTimer?t.getExtension("EXT_disjoint_timer_query_webgl2"):null,X=null,ht=0;function ot(a,F,A){let R=Math.round(a*A),b=Math.round(F*A);R===z&&b===D||(z=R,D=b,o.width=z,o.height=D,P.w=z,P.h=D,P.dpr=A)}function dt(a){let F=W&&!X&&ht++%20===0?t.createQuery():null;F&&(t.beginQuery(W.TIME_ELAPSED_EXT,F),X=F);let A=z/D,R=ue(a.fov,A,1,900),b=$($(Xt(a.roll),Bt(a.pitch)),Wt(a.yaw)),V=$(At(0,0,-a.dist),$(b,At(-a.tx,-a.ty,0))),L=$(R,V),w=[a.tx+b[2]*a.dist,a.ty+b[6]*a.dist,b[10]*a.dist];t.viewport(0,0,z,D),t.clear(t.COLOR_BUFFER_BIT|t.DEPTH_BUFFER_BIT),P.calls=0,P.tris=0;let K=(1-a.fadeY)*D,Z=a.fadeH*D,k=[a.chatter+a.tabX+b[1]*a.tabUp,a.slider+b[5]*a.tabUp,1.72],at=g=>{t.useProgram(g.p);let u=g.u;if(t.uniformMatrix4fv(u.uVP,!1,L),t.uniform2f(u.uShift,a.shx,a.shy),u.uFade&&t.uniform1f(u.uFade,a.fade),u.uEye){t.uniform3fv(u.uEye,w),t.uniform2f(u.uLightC,a.tx,a.ty),t.uniform1f(u.uSweep,a.sweep),t.uniform1f(u.uFadeY,K),t.uniform1f(u.uFadeH,Z),t.uniform3fv(u.uSideA,it),t.uniform3fv(u.uSideB,G),t.uniform4f(u.uSlRect,a.chatter,a.slider,3*a.slOn,2.1*a.slOn);let x=b[0],N=b[4],H=tt.h/2-tt.topOver;t.uniform4f(u.uTabRect,k[0]-b[1]*H,k[1]-b[5]*H,tt.w/2*a.tabOn,tt.h/2*a.tabOn),t.uniform2f(u.uTabAxis,x,N)}},Q=(g,u)=>{let x=g.u;t.uniform1f(x.uFeed,a.feed),t.uniform1f(x.uSlider,a.slider),t.uniform1f(x.uApart,a.apart),t.uniform1f(x.uLean,a.lean),t.uniform1f(x.uLiftIn,a.liftIn),t.uniform1f(x.uMScale,a.mScale),t.uniform1f(x.uFlare,a.flare),t.uniform1f(x.uCut,a.cut),t.uniform1f(x.uAmp,a.amp),t.uniform1f(x.uSide,u),t.uniform3f(x.uTouch,a.touch[0],a.touch[1],a.touch[2]),x.uSideNow&&t.uniform1f(x.uSideNow,u)},C=i.rigid;at(C),t.uniform1f(C.u.uUseSide,0),t.uniform1f(C.u.uGlow,0),t.uniform1f(C.u.uSideNow,1),t.frontFace(t.CCW);let ct=Math.hypot(b[1],b[5],.07),xt=Math.hypot(b[0],b[4]),Y=[b[1]/ct,b[5]/ct,-.07/ct],B=[b[0]/xt,b[4]/xt,0],U=[B[1]*Y[2]-B[2]*Y[1],B[2]*Y[0]-B[0]*Y[2],B[0]*Y[1]-B[1]*Y[0]],gt=[B[0],B[1],B[2],0,Y[0],Y[1],Y[2],0,U[0],U[1],U[2],0,0,0,0,1],nt=a.tabOn>0?$(At(k[0],k[1],k[2]),gt):null;nt&&(t.uniformMatrix4fv(C.u.uModel,!1,nt),t.uniform3f(C.u.uF0,.05,.05,.052),t.uniform1f(C.u.uRough,.36),t.bindVertexArray(d.v),t.drawElements(t.TRIANGLES,d.count,t.UNSIGNED_SHORT,0),P.calls++,P.tris+=d.count/3),a.slOn>0&&(t.uniformMatrix4fv(C.u.uModel,!1,At(a.chatter,a.slider,.1)),t.uniform3f(C.u.uF0,.3,.3,.31),t.uniform1f(C.u.uRough,.34),t.bindVertexArray(h.v),t.drawElements(t.TRIANGLES,h.count,t.UNSIGNED_SHORT,0),P.calls++,P.tris+=h.count/3);let j=i.tooth;at(j),t.uniform1f(j.u.uUseSide,1),t.uniform1f(j.u.uGlow,a.glow),t.uniform3f(j.u.uF0,.82,.82,.8),t.uniform1f(j.u.uRough,.17),t.bindVertexArray(l.v);for(let g of[-1,1])Q(j,g),t.frontFace(g<0?t.CCW:t.CW),t.drawElementsInstanced(t.TRIANGLES,l.count,t.UNSIGNED_SHORT,0,ut),P.calls++,P.tris+=l.count/3*ut;let f=i.tape;at(f),t.bindVertexArray(T);for(let g of[-1,1])Q(f,g),t.frontFace(g<0?t.CCW:t.CW),t.drawElements(t.TRIANGLES,p.i.length,t.UNSIGNED_SHORT,0),P.calls++,P.tris+=p.i.length/3;if(nt){t.frontFace(t.CCW);let g=i.flat;t.useProgram(g.p),t.uniformMatrix4fv(g.u.uVP,!1,L),t.uniform2f(g.u.uShift,a.shx,a.shy),t.uniformMatrix4fv(g.u.uModel,!1,nt),t.uniform1f(g.u.uFade,a.fade),t.bindVertexArray(v.v),t.drawElements(t.TRIANGLES,v.count,t.UNSIGNED_SHORT,0),P.calls++,P.tris+=v.count/3}t.bindVertexArray(null),F&&t.endQuery(W.TIME_ELAPSED_EXT),X&&t.getQueryParameter(X,t.QUERY_RESULT_AVAILABLE)&&(t.getParameter(W.GPU_DISJOINT_EXT)||(P.gpuMs=+(t.getQueryParameter(X,t.QUERY_RESULT)/1e6).toFixed(2)),t.deleteQuery(X),X=null)}function st(a,F,A){let R=z/D,b=Math.tan(A.fov/2),V=(a-A.shx)*R*b,L=(F-A.shy)*b,w=$($(Xt(A.roll),Bt(A.pitch)),Wt(A.yaw)),K=[w[0]*V+w[1]*L-w[2],w[4]*V+w[5]*L-w[6],w[8]*V+w[9]*L-w[10]],Z=[A.tx+w[2]*A.dist,A.ty+w[6]*A.dist,w[10]*A.dist],k=-Z[2]/K[2];return[Z[0]+K[0]*k,Z[1]+K[1]*k]}return{gl:t,render:dt,resize:ot,pick:st,info:P,canvas:o,lost:()=>t.isContextLost()}}var mt=30*Math.PI/180,_=(o,r=0,t=1)=>Math.min(t,Math.max(r,o)),yt=o=>o*o*o*(o*(6*o-15)+10),Rt=o=>o>=1?1:1-2**(-10*o),I=(o,r,t)=>o+(r-o)*t;function jt(o){let r=o?-.31:.31;return[{s:0,ppu:o?17:19,yaw:0,pitch:-.27,roll:r,ax:o?.6:.69,ay:o?.27:.34,ty:0,flare:o?.72:.6},{s:.45,ppu:o?21:23,yaw:0,pitch:-.42,roll:r,ax:o?.58:.69,ay:o?.22:.28,ty:0,flare:o?.62:.56},{s:1.2,ppu:o?34:38,yaw:.42,pitch:-.62,roll:r*.5,ax:o?.56:.745,ay:o?.2:.24,ty:0,flare:.42},{s:2.05,ppu:o?38:42,yaw:.46,pitch:-.66,roll:r*.45,ax:o?.56:.745,ay:o?.22:.26,ty:0,flare:.42},{s:2.45,ppu:40,yaw:.34,pitch:-.5,roll:r*.3,ax:o?.56:.72,ay:.36,ty:9,flare:.42},{s:3.1,ppu:o?34:36,yaw:.3,pitch:-.48,roll:r*.25,ax:o?.56:.72,ay:.44,ty:24,flare:.42},{s:3.4,ppu:o?26:30,yaw:.2,pitch:-.34,roll:r*.15,ax:o?.54:.68,ay:.46,ty:18,flare:.42},{s:4,vhTeeth:172,yaw:0,pitch:0,roll:0,ax:.5,ay:.5,ty:0,flare:.42}]}function xe(o,r={}){let t=Kt(o,r);if(!t)return null;let c=f=>document.querySelector(f),n={readout:c("[data-readout]"),lockWord:c("[data-lockword]"),lockBtn:c("[data-lockbtn]"),hero:c("[data-hero-words]")},e={fov:mt,dist:100,yaw:0,pitch:0,roll:0,tx:0,ty:0,shx:0,shy:0,feed:0,slider:0,apart:0,lean:0,liftIn:0,glow:0,mScale:1,fade:1,fadeY:2,fadeH:.2,sweep:-999,touch:[0,3,0],chatter:0,tabUp:0,tabX:0,tabOn:1,slOn:1,flare:.72,cut:1e4,amp:1},i=1,s=1,l=!0,h=jt(!0),d=1,y=2,m={solid:5.2,closeAt:1e9},v=[.42,.18];function p(){i=innerWidth,s=o.clientHeight||innerHeight,l=i<900,h=jt(l);let f=l?16e5:26e5;d=Math.min(devicePixelRatio||1,y),d=Math.min(d,Math.sqrt(f/(i*s))),t.resize(i,s,d);let g=u=>{let x=c(u);return x?(x.getBoundingClientRect().top+scrollY)/s:null};if(m.solid=g("[data-solid]")??5.2,m.closeAt=g("[data-scene=close]")??1e9,n.hero){let u=n.hero.getBoundingClientRect().top+scrollY;v=l?[Math.max(.34,u/s-.2),.17]:[.8,.24]}else v=[2,.1]}function T(f){let g=0;for(;g<h.length-2&&f>h[g+1].s;)g++;let u=h[g],x=h[g+1],N=yt(_((f-u.s)/(x.s-u.s))),H=lt=>lt.vhTeeth?s/lt.vhTeeth:lt.ppu*Math.min(1,s/860),bt=Math.exp(I(Math.log(H(u)),Math.log(H(x)),N));e.dist=s/(2*Math.tan(mt/2))/bt,e.yaw=I(u.yaw,x.yaw,N),e.pitch=I(u.pitch,x.pitch,N),e.roll=I(u.roll,x.roll,N),e.shx=2*(I(u.ax,x.ax,N)-.5),e.shy=2*(.5-I(u.ay,x.ay,N)),e.ty=I(u.ty,x.ty,N),e.flare=I(u.flare,x.flare,N),E=e.flare,e.tx=0}function M(f){let g=.9*s/26,u=.35*.9*s/50,x=.9*s/32,N=g*Math.min(f,1.2);return f>1.2&&(N+=u*(Math.min(f,2.05)-1.2)),f>2.05&&(N+=x*(f-2.05)),N}let E=.5,S=r.skipArrival||scrollY>8?2:0,O=0,z=0,D=-1,P=0,J=!1,et=0,it=0,G=!1,W=0,X=0,ht=-1e9,ot=0,dt=-1e9,st=!1,a=performance.now()+6e3,F=-1e9,A=-1e9,R=0,b=3,V=0,L=0,w=0,K=0,Z=0,k=0,at=0,Q=!1,C=0,ct=r.onFrame;function xt(f){let g=scrollY,u=g/s;T(u);let x=!1,N=0,H=0,bt=-999,lt=0;if(S<1.4){O||(O=f),S=(f-O)/1e3;let q=S*1e3;if(H=2.6*(1-Rt(_(q/500))),N=54*(1-Rt(_((q-300)/750))),q>1050){let ft=(q-1050)/240,te=s/(2*Math.tan(mt/2))/e.dist;lt=ft<1?-(6/te)*Math.exp(-3*ft)*Math.sin(ft*Math.PI):0}q>1100&&q<1500&&(bt=I(-46,46,(q-1100)/400)),x=!0}e.liftIn=H,e.sweep=bt;let Zt=u>1.05&&u<2.05;u<1.02&&G&&Y(!1,f),u>=2.04&&!G&&Y(!0,f);let Nt=Zt&&!G?1:0;Nt!==ot&&(X=W,ot=Nt,ht=f);let Ft=_((f-ht)/(ot?260:140));W=I(X,ot,Rt(Ft)),Ft<1&&(x=!0),e.apart=W,e.flare=E+W*.2;let Ot=_((f-dt)/460);G&&Ot<1&&u<2.2&&(e.sweep=I(-34,34,Ot),x=!0);let Tt=M(u),Lt=_((f-dt)/420);G&&(Tt+=7*Rt(Lt)),Lt<1&&(x=!0),!st&&u<.05&&f>a&&S>=1.4&&(F=f,a=f+6e3);let _t=_((f-F)/500);_t<1&&(Tt+=Math.sin(_t*Math.PI)**2,x=!0),e.feed=Tt;let wt=s/(2*Math.tan(mt/2))/e.dist;e.chatter=W*(1.5/wt)*Math.sin(Tt*Math.PI*2);let zt=yt(_((u-.42)/.5));e.tabUp=lt+zt*34,e.tabOn=zt>=1?0:1,e.tabX=0;let Et=u>=m.closeAt-1.02;e.slider=N,e.slOn=1,e.cut=1e4,!Et&&u>2.95&&(e.slider=-105,e.slOn=0),e.mScale=u<3.4?1:I(1,3,_((u-3.4)/.5)),e.amp=I(1,l?5:8,yt(_((u-3.4)/.55)));let Qt=1;if(e.glow=.34*yt(_((u-3.4)/.5)),e.fadeY=I(v[0],1.4,yt(_(u/.5))),e.fadeH=v[1],Et){e.glow=0,e.mScale=1,e.amp=1,e.cut=4.6,e.slider=-4,e.slOn=1,e.tabOn=1,e.tabUp=0,e.apart=0,e.chatter=0;let q=l?{ppu:22*Math.min(1,s/860),ax:.56,ay:.24}:{ppu:23,ax:.7,ay:.32};e.dist=s/(2*Math.tan(mt/2))/q.ppu,e.yaw=0,e.pitch=-.22,e.roll=l?-.31:.31,e.ty=e.slider,e.shx=2*(q.ax-.5),e.shy=2*(.5-q.ay)+2*(u-m.closeAt),e.feed=.25,e.fadeY=1.4}e.fade=Qt;let pt=Math.max(1,f-z),Jt=D<0?0:(g-D)/pt;it+=(Jt-it)*(1-Math.exp(-pt/80)),e.lean=Et?0:_(it*.75,-1,1),Math.abs(it)>.01&&(x=!0);let rt=(f-A)/420,Ut=0;rt<1&&(Ut=Math.sin(_(rt*3.2)*Math.PI/2)*(1-_((rt-.3)/.7)),x=!0),V+=(L-V)*(1-Math.exp(-pt/90)),Math.abs(L-V)>.002&&(x=!0);let $t=2/wt*1.6;if(e.touch[0]=rt<1?R:w,e.touch[1]=rt<1?b*(1+rt):120/wt,e.touch[2]=(rt<1?Ut:V)*$t,K+=(Z-K)*(1-Math.exp(-pt/90)),k+=(at-k)*(1-Math.exp(-pt/90)),Math.abs(Z-K)+Math.abs(at-k)>.02&&(x=!0),e.shx+=K*2/i,e.shy-=k*2/s,n.readout){let q=Math.floor(_((u-2.5)/1.5)*2443),ft=String(Math.floor(q/60)).padStart(2,"0")+":"+String(q%60).padStart(2,"0");n.readout.textContent!==ft&&(n.readout.textContent=ft)}return x}function Y(f,g){f!==G&&(G=f,f&&(dt=g,X=W,ot=0,ht=g),n.lockWord&&(n.lockWord.textContent=f?"Locked":"Apart"),n.lockBtn&&n.lockBtn.classList.toggle("is-done",f))}function B(f){if(et=0,document.hidden){J=!1;return}let g=performance.now(),u=scrollY/s,x=u>=m.solid&&u+1<=m.closeAt;x!==Q&&(Q=x,o.style.visibility=Q?"hidden":"");let N=scrollY!==D,H=!1;Q||(H=xt(f),t.render(e),C++,C===1&&r.onFirstDraw&&r.onFirstDraw()),z=f,D=scrollY,(N||H)&&(P=f),ct&&ct(f,performance.now()-g,t.info),f-P<300||r.alwaysOn?et=requestAnimationFrame(B):J=!1}function U(){J||(J=!0,z=performance.now(),P=z),et||(et=requestAnimationFrame(B))}addEventListener("scroll",()=>{S<1.4&&scrollY>8&&(S=2),U()},{passive:!0});let gt=0;addEventListener("resize",()=>{clearTimeout(gt),gt=setTimeout(()=>{p(),U()},180)},{passive:!0}),document.addEventListener("visibilitychange",()=>{document.hidden||(a=performance.now()+6e3,U())}),o.addEventListener("webglcontextlost",f=>{f.preventDefault(),r.onLost&&r.onLost()},{once:!0});let nt=f=>t.pick(f.clientX/i*2-1,1-f.clientY/s*2,e);addEventListener("pointerdown",f=>{if(Q||f.target.closest("a,button,input,label,summary,[data-menu]"))return;st=!0;let[g,u]=nt(f);if(scrollY/s>1.05&&scrollY/s<2.05&&!G){j();return}Math.abs(g)<9&&(R=u,b=2.6,A=performance.now(),U())},{passive:!0});function j(){if(Y(!0,performance.now()),navigator.vibrate)try{navigator.vibrate(10)}catch{}U()}if(n.lockBtn&&n.lockBtn.addEventListener("click",j),matchMedia("(hover:hover) and (pointer:fine)").matches&&addEventListener("pointermove",f=>{if(Q||i<900)return;Z=(f.clientX/i-.5)*-16,at=(f.clientY/s-.5)*-16;let[g,u]=nt(f);L=Math.abs(g)<7?1:0,w=u,st=!0,U()},{passive:!0}),"ResizeObserver"in window){let f=c("[data-solid]");f&&new ResizeObserver(()=>p()).observe(f)}return p(),document.fonts&&document.fonts.ready&&document.fonts.ready.then(()=>{p(),U()}),U(),setInterval(()=>{!st&&scrollY/s<.05&&!document.hidden&&performance.now()>a-20&&U()},1e3),{zip:t,st:e,kick:U,measure:p,setDprCap(f){y=f,p(),U()},get dpr(){return d},finishArrival(){S=2},lockNow:j,setScrollOverride(f){}}}export{xe as a};
