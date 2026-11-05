var zt="CQ0OKCkqLy8yPTM0Mzg6NEw2LVNHOzQwMDw1Ni85sefkzeS94dD23eTZ8dPi2f7m6sjgvODJ8d7l0O7Q5dn93Wuai6venNro4bLmru+i4+bjq/Ks2qjh6N648bvnnerp4M7p1vTa7e3f1P/V6Nfn6enL5Nv/0fTO4NTw3OLX5fvky+K629Dx4eXT78/i1f/n6cXivN/K8t3h0+7Q3dr+3ZJ7g6vhr+Lr6drv1+LO8+Tj1ujU4tfg5t3W6dbkuu/r6snt79vt/+Lm3e7l6dfv5erP7e/b8vDk5c3x4OnW/+9ZppmQhYp9h4WNgZCKhI2PWJqTkoqZgZSSnImKh5CPxNrRvM/9783Q19bO3OL0x+DT1rrQ+PHI09nUz93b6Mff0smavOLIhrOrqHKQi5NSc3RsR1VlUzRBPjYiIyEbDAYJDQ4oKSovLzI9MzQzODo0TDYtU0c7NDAwPDU2Lzmx5+TN5L3h0Pbd5Nnx0+LZ/ubqyOC84Mnx3uXQ7tDl2f3da5qLq96c2ujhsuau76Lj5uOr8qzaqOHo3rjxu+ed6ungzunW9Nrt7d/U/9Xo1+fp6cvk2//R9M7g1PDc4tfl++TL4rrb0PHh5dPvz+LV/+fpxeK838ry3eHT7tDd2v7dknuDq+Gv4uvp2u/X4s7z5OPW6NTi1+Dm3dbp1uS67+s=",Ut="TVNRUkRWXm9RV0lXUUhdhJCIjYGOjZaOrbe5yMWKwrzRxN672djVx/Kz3fLV7Onc6Lno5NnR7N7g2N7L3NTmy+7I1cjuxNrq8bva3ujU/NzjvvnO6sjs0/u1287px8nZ47vc7fa99+Xswc7f4NHh8fCy8sv/zODK88bj1uzT7M7uxf/g7Mbp4ObK7evrxtTX7bnd4vHK2vD10d3/6q3b4uXD4szzyOPs8b7u2uzb2szgv+za6tLg4u+z4vDl1dXn4Kjk3Ny35+Dj0+Xi3rvu0emXu8npwL7p6au26ei/2OPnsvDZ1s/u2+yw7/Toytz86sP75+/K29zsy/DV5M3K5vjQ7tztxuDn+MjZ0963497qyNnj6dTX6+q77OLi7sbiy4phQEBUTkNZU1tTP0pQen2Sl7nEudLd2tXf3OPm3Nbe39Ln8N7e2dzo1ujd5sXW3N7q5tnh3e/e6+nc4uzb2t211eHlx+Pe5rXc5OrR8/DmqeTt3rTs1Nq01tX0ssPu4/bQ4eD24efv4OTf3N/d5tvk7+Hp9/jk4ujT2O7Y2Nbq4+Pj6872/+Px7uDV3+rk2//v1uLi3+Lj5+Pi4PDZ69GtpYlyTCgRAwBNU1FSRFZeb1FXSVdRSF2EkIiNgY6Nlo6tt7nIxYrCvNHE3rvZ2NXH8rPd8tXs6dzouejk2dE=",Dt="dWR0Zbmfpq/EsLy2a3F+jI5/hGptd3aJho6LVGi4tbe82cXdzNzRt6aSl9rZyc3SyLOyrarNrbuzuL2koqSZoJuqnK+lsqaglZqBhIeFhHRzfmp2aJKvdXNcWZKWmoGFfZeRg4qEf47DqqqviHaPkKmRn5KCgoSCfomJlqd5nKKlkXO2sLOt2cqwucCiq6OtoKdsYWyBeonH0sPAqai7s7G8s7Gyl5efnI2gqqy/v6WrrMacmJGwuK+3vKzLx9HVuL6o2NHO0azIwcXCbcvFx9KxnqeEfY6fjo+Ch4OEhIF0n5u2wal1XmWOnZCZs6q9uaqtrZmpqaemlpyXjYdVmrC6//rrz9rPy8e5x9fOzcElKFtVXliQeJe5eVJFSGxsdm+Ylp/Lq6mkjqGdkrOZqauNhZyRh4yAdYSMm6Whm4O4t6GTpJSVlYODjZSjrNLBYFdGNktffndvo4qRiYp9eHONvLajqqyorISffHFtaWpgVVFzQUZJQERBQEhRXX6GtOHk7e//////cW92c9LKxMOamJ+ViYaFe39+gpmWh4eRgpBQgXySfIaQn6ScndPp3Jbl5eL218jA2M6zxMyqo6K7w9DS0s/NoYNzs7KutreshFlSjWdzfOPg5LWqpFE8R1RPS4B4aU6DpZuagHxcTlF4c298gHz09e/6//Osm6s=";var ut=170;var Et=o=>Uint8Array.from(atob(o),r=>r.charCodeAt(0)),Xt=`#version 300 es
precision highp float;
uniform mat4 uVP;
uniform vec2 uShift;
uniform float uFeed, uSlider, uApart, uLean, uSeamY, uLiftIn, uMScale, uSide, uFlare, uCut, uAmp;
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
`,$t=Xt+`
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase; out float vSeam;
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
  float rattle = uApart * (uSide > 0.0 ? 1.0 : 0.0) * exp(-max(d, 0.0) * 0.32) * 0.34 * (0.5 + 0.5 * sin(6.2832 * (y * 1.0)));
  p.xy += vec2(uSide, 0.0) * rattle;
  // Scene 5: past uSeamY the teeth widen until the gaps close and the seam is gone.
  float seam = smoothstep(uSeamY, uSeamY + 12.0, y);
  vec3 q = aPos;
  q.y = mix(q.y, sign(q.y) * 0.52, seam * smoothstep(0.0, 0.05, abs(q.y)));
  q.x = mix(q.x, q.x < -0.3 ? -0.98 : q.x > 0.1 ? 0.5 : q.x, seam);
  q.z *= 1.0 - 0.0015 * step(0.0, uSide) * seam;
  vec3 n = mix(aNor, normalize(aNor * vec3(0.3, 0.3, 1.0)), seam);
  // Touch: nearby teeth lift, in a short ripple.
  float t = (y - uTouch.x) / uTouch.y;
  float tl = uTouch.z * exp(-t * t);
  vec3 w = p + vec3(U * q.x + T * q.y, q.z + tl);
  vP = w;
  vN = vec3(U * n.x + T * n.y, n.z);
  vAO = aAO;
  vOpen = smoothstep(-1.5, 3.0, d);
  vBase = q.z;
  vSeam = seam;
  gl_Position = uVP * vec4(w, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
}`,te=Xt+`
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
}`,It=`#version 300 es
precision highp float;
uniform mat4 uVP; uniform mat4 uModel; uniform vec2 uShift;
in vec3 aPos; in vec3 aNor; in float aAO;
out vec3 vP; out vec3 vN; out float vAO; out float vOpen; out float vBase; out float vSeam;
void main() {
  vSeam = 0.0;
  vec4 w = uModel * vec4(aPos, 1.0);
  vP = w.xyz;
  vN = mat3(uModel) * aNor;
  vAO = aAO; vOpen = 0.0; vBase = 1.0;
  gl_Position = uVP * w;
  gl_Position.xy += uShift * gl_Position.w;
}`,Ht=`#version 300 es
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
`,Yt=Ht+`
uniform vec3 uF0; uniform float uRough, uUseSide, uSideNow, uSat;
in vec3 vP; in vec3 vN; in float vAO; in float vOpen; in float vBase; in float vSeam;
out vec4 o;
void main() {
  vec3 N = normalize(vN);
  vec3 V = normalize(uEye - vP);
  float fw = length(fwidth(N));
  float rough = clamp(mix(uRough, 0.62, vSeam) + fw * 0.55, 0.0, 1.0);
  vec3 R = reflect(-V, N);
  vec3 F0 = uF0;
  if (uUseSide > 0.5) F0 = mix(F0, uSideNow < 0.0 ? uSideA : uSideB, vOpen);
  float NV = max(dot(N, V), 0.0);
  F0 *= 1.0 - 0.35 * vSeam;
  vec3 F = F0 + (1.0 - F0) * pow(1.0 - NV, 5.0) * (1.0 - rough * 0.6);
  vec3 c = F * studio(vP, R, rough);
  // A breath of diffuse so anodised colour reads even out of the highlights.
  float dif = max(dot(N, normalize(vec3(-0.35, 0.5, 0.8))), 0.0);
  c += (uUseSide > 0.5 ? F0 * 0.085 : F0 * 0.05) * dif * dif;
  c *= vAO * mix(1.0, shadowAt(vP.xy), step(vBase, 0.9) * uUseSide);
  o = vec4(finish(c, ign(gl_FragCoord.xy)), 1.0);
}`,ee=Ht+`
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
}`,oe=`#version 300 es
precision mediump float;
uniform float uFade;
out vec4 o;
void main() { o = vec4(mix(vec3(0.04314, 0.04314, 0.04706), vec3(0.9569, 0.9569, 0.9490), uFade), 1.0); }`;function St(o,r,t){let c=t.p.length/3;for(let e of o)for(let i of e)t.p.push(i[0],i[1],i[2]),t.a.push(i[3]===void 0?1:i[3]);let n=o[0].length;for(let e=0;e<o.length-1;e++)for(let i=0;i<(r?n:n-1);i++){let s=c+e*n+i,f=c+e*n+(i+1)%n,h=s+n,d=f+n;t.i.push(s,f,d,s,d,h)}}function At(o,r){let t=o.p,c=r?o.i.slice():o.i,n=new Float32Array(t.length);if(r)for(let e=0;e<c.length;e+=3){let i=c[e+1];c[e+1]=c[e+2],c[e+2]=i}for(let e=0;e<c.length;e+=3){let i=c[e]*3,s=c[e+1]*3,f=c[e+2]*3,h=t[s]-t[i],d=t[s+1]-t[i+1],x=t[s+2]-t[i+2],m=t[f]-t[i],v=t[f+1]-t[i+1],p=t[f+2]-t[i+2],T=d*p-x*v,A=x*m-h*p,M=h*v-d*m;for(let P of[i,s,f])n[P]+=T,n[P+1]+=A,n[P+2]+=M}for(let e=0;e<n.length;e+=3){let i=Math.hypot(n[e],n[e+1],n[e+2])||1;n[e]/=i,n[e+1]/=i,n[e+2]/=i}return{p:new Float32Array(t),n,a:new Float32Array(o.a),i:new Uint16Array(c)}}function ae(o,r){let t=[],c=o.length;for(let n=0;n<c;n++){let e=o[(n-1+c)%c],i=o[n],s=o[(n+1)%c],f=o[(n+2)%c];for(let h=0;h<r;h++){let d=h/r,x=d*d,m=x*d;t.push([0,1].map(v=>.5*(2*i[v]+(s[v]-e[v])*d+(2*e[v]-5*i[v]+4*s[v]-f[v])*x+(3*i[v]-e[v]-3*s[v]+f[v])*m)))}}return t}function ne(){let o=[[-.98,0],[-.95,.27],[-.82,.41],[-.46,.425],[-.36,.29],[-.14,.245],[.12,.24],[.3,.2],[.38,.11],[.395,0]],r=o.concat(o.slice(1,-1).reverse().map(([p,T])=>[p,-T])),t=ae(r.reverse(),1).map((p,T,A)=>p),c=t.length,n=t.map((p,T)=>{let A=t[(T+1)%c],M=t[(T-1+c)%c],P=A[0]-M[0],L=A[1]-M[1],q=Math.hypot(P,L)||1;return[-L/q,P/q]}),i=[[0,0,.2],[0,.17,.6],[.045,.245,1],[.115,.285,1]].map(([p,T,A])=>t.map((M,P)=>[M[0]+n[P][0]*p,M[1]+n[P][1]*p,T,A])),s={p:[],a:[],i:[]};St(i,!0,s);let f=i[i.length-1],h=(i.length-1)*c,d=[-.68,-.34,0,.2],x=s.p.length/3;for(let p of d)s.p.push(p,0,.312),s.a.push(1);let m=p=>{let T=0;for(let A=1;A<d.length;A++)Math.abs(d[A]-p)<Math.abs(d[T]-p)&&(T=A);return T};for(let p=0;p<c;p++){let T=m(f[p][0]),A=m(f[(p+1)%c][0]);s.i.push(h+p,h+(p+1)%c,x+A),T!==A&&s.i.push(h+p,x+A,x+T)}let v=At(s);for(let p=0;p<v.p.length;p+=3){if(v.p[p+2]<.27)continue;let T=v.p[p],A=v.p[p+1],M=(T+.28)*.34,P=A*.72,L=Math.hypot(M,P,1);v.n[p]=M/L,v.n[p+1]=P/L,v.n[p+2]=1/L}return v}function kt(o,r,t,c,n,e,i){let s=[];for(let f=0;f<=n;f++){let h=Math.PI*(1-f/n),d=Math.cos(h),x=Math.sin(h);s.push([r*Math.sign(d)*Math.abs(d)**(2/e),o,c+t*Math.abs(x)**(2/e),i])}return s}function re(){let o={p:[],a:[],i:[]},r=-2.2,t=2,c=18,n=[];for(let f=0;f<=c;f++){let h=f/c,d=r+(t-r)*h,x=h*h*(3-2*h),m=3.05+(1.58-3.05)*x,v=.9+.34*Math.sin(Math.PI*Math.min(1,h*1.15)),p=Math.min(1,Math.min(h,1-h)*14),T=kt(d,m*(.965+.035*p),v*(.55+.45*Math.sqrt(p)),-.06,22,3.2,1);for(let A of T){let M=A[0]/m;A[2]+=.2*Math.exp(-M*M*14)*Math.sin(Math.PI*h)*p}n.push(T)}St(n,!1,o);let e=(f,h)=>{let d=f.reduce((m,v)=>[m[0]+v[0],m[1]+v[1],m[2]+v[2]],[0,0,0]).map(m=>m/f.length),x=o.p.length/3;o.p.push(d[0],d[1],-.06),o.a.push(.1);for(let m of f)o.p.push(m[0],m[1],m[2]),o.a.push(.25);for(let m=0;m<f.length-1;m++)h?o.i.push(x,x+2+m,x+1+m):o.i.push(x,x+1+m,x+2+m)};e(n[0],!0),e(n[c],!1);let i=12,s=[];for(let f=0;f<=i;f++){let h=f/i,d=-1.05+2.1*h,x=Math.sin(Math.PI*h)**.55,m=kt(d,.5-.06*Math.sin(Math.PI*h),.26,1+1*x,10,3,1);s.push(m)}return St(s,!1,o),At(o)}function Ct(o,r,t,c,n,e){let i=0,s=40,f=Math.cos(o),h=Math.sin(o);for(let d=0;d<26;d++){let x=(i+s)/2,m=Math.abs(x*f-r)-c+e,v=Math.abs(x*h-t)-n+e;Math.hypot(Math.max(m,0),Math.max(v,0))+Math.min(Math.max(m,v),0)-e<0?i=x:s=x}return[i*f,i*h]}var $={w:3.5,h:8.8,topOver:1.25};function ie(){let o={p:[],a:[],i:[]},{w:r,h:t,topOver:c}=$,n=r/2,e=c-t/2,i=t/2,s=64,f=(d,x,m,v)=>Array.from({length:s},(p,T)=>{let A=-(T/s*Math.PI*2);if(v===void 0){let P=Ct(A,0,e,n-d,i-d,.58-d*.6);return[P[0],P[1],x,m]}let M=Ct(A,0,.12,.74+v,.56+v,.22+v*.6);return[M[0],M[1],x,m]}),h=[f(0,-.3,.55),f(0,-.06,1),f(.05,0,1),f(.14,.05,1),f(.14,.05,1,.14),f(0,0,1,.05),f(0,-.3,.3,0)];return St(h,!0,o),At(o,!0)}function se(o,r,t,c){let n={p:[],a:[],i:[]},e=(f,h)=>[(f-48)*o+r,-(h-48)*o+t,c],i=(f,h,d,x,m)=>Array.from({length:m+1},(v,p)=>{let T=d+(x-d)*(p/m);return[f+48*Math.cos(T),h+48*Math.sin(T)]}),s=(f,h)=>{let d=n.p.length/3;for(let[x,m]of[f,...h]){let v=e(x,m);n.p.push(v[0],v[1],v[2]),n.a.push(1)}for(let x=0;x<h.length-1;x++)n.i.push(d,d+1+x,d+2+x)};return s([60,0],[...i(60,48,-Math.PI/2,-Math.PI,48).slice(1),[36,44],[60,46]]),s([36,96],[...i(36,48,Math.PI/2,0,48).slice(1),[60,52],[36,50]]),At(n)}function ce(){let o=ut*2+1,r=[0,.18,.4,1,1],t=new Float32Array(o*r.length*3),c=[],n=0;for(let e=0;e<o;e++)for(let i=0;i<r.length;i++)t[n++]=e,t[n++]=r[i],t[n++]=i===r.length-1?1:0;for(let e=0;e<o-1;e++)for(let i=0;i<r.length-1;i++){let s=e*r.length+i,f=s+1,h=s+r.length,d=h+1;c.push(s,h,d,s,d,f)}return{r:t,i:new Uint16Array(c)}}var J=(o,r)=>{let t=new Float32Array(16);for(let c=0;c<4;c++)for(let n=0;n<4;n++)t[c*4+n]=o[n]*r[c*4]+o[n+4]*r[c*4+1]+o[n+8]*r[c*4+2]+o[n+12]*r[c*4+3];return t},Vt=o=>{let r=Math.cos(o),t=Math.sin(o);return[1,0,0,0,0,r,t,0,0,-t,r,0,0,0,0,1]},Bt=o=>{let r=Math.cos(o),t=Math.sin(o);return[r,0,-t,0,0,1,0,0,t,0,r,0,0,0,0,1]},Wt=o=>{let r=Math.cos(o),t=Math.sin(o);return[r,t,0,0,-t,r,0,0,0,0,1,0,0,0,0,1]},Tt=(o,r,t)=>[1,0,0,0,0,1,0,0,0,0,1,0,o,r,t,1],le=(o,r,t,c)=>{let n=1/Math.tan(o/2);return[n/r,0,0,0,0,n,0,0,0,0,(c+t)/(t-c),-1,0,0,2*c*t/(t-c),0]};function Kt(o,r={}){let t=o.getContext("webgl2",{antialias:!0,alpha:!1,depth:!0,stencil:!1,powerPreference:"high-performance",preserveDrawingBuffer:!!r.preserve,desynchronized:!1});if(!t)return null;let c=(a,O)=>{let S=t.createShader(a);if(t.shaderSource(S,O),t.compileShader(S),!t.getShaderParameter(S,t.COMPILE_STATUS))throw new Error(t.getShaderInfoLog(S));return S},n=(a,O,S)=>{let N=t.createProgram();if(t.attachShader(N,c(t.VERTEX_SHADER,a)),t.attachShader(N,c(t.FRAGMENT_SHADER,O)),S.forEach((z,w)=>t.bindAttribLocation(N,w,z)),t.linkProgram(N),!t.getProgramParameter(N,t.LINK_STATUS))throw new Error(t.getProgramInfoLog(N));let g={},B=t.getProgramParameter(N,t.ACTIVE_UNIFORMS);for(let z=0;z<B;z++){let w=t.getActiveUniform(N,z).name;g[w]=t.getUniformLocation(N,w)}return{p:N,u:g}},e=["aPos","aNor","aAO"],i={tooth:n($t,Yt,e),tape:n(te,ee,["aR"]),rigid:n(It,Yt,e),flat:n(It,oe,e)},s=a=>{let O=t.createVertexArray();return t.bindVertexArray(O),[[a.p,3],[a.n,3],[a.a,1]].forEach(([S,N],g)=>{t.bindBuffer(t.ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ARRAY_BUFFER,S,t.STATIC_DRAW),t.enableVertexAttribArray(g),t.vertexAttribPointer(g,N,t.FLOAT,!1,0,0)}),t.bindBuffer(t.ELEMENT_ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ELEMENT_ARRAY_BUFFER,a.i,t.STATIC_DRAW),{v:O,count:a.i.length}},f=s(ne()),h=s(re()),d=s(ie()),x=3.1/96,m=-$.h+$.topOver+$.w*.62+.2,v=s(se(x,0,m,.062)),p=ce(),T=t.createVertexArray();t.bindVertexArray(T),t.bindBuffer(t.ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ARRAY_BUFFER,p.r,t.STATIC_DRAW),t.enableVertexAttribArray(0),t.vertexAttribPointer(0,3,t.FLOAT,!1,0,0),t.bindBuffer(t.ELEMENT_ARRAY_BUFFER,t.createBuffer()),t.bufferData(t.ELEMENT_ARRAY_BUFFER,p.i,t.STATIC_DRAW),t.bindVertexArray(null);let A=Et(zt),M=Et(Ut),P=Et(Dt),L=new Uint8Array(512*4);for(let a=0;a<512;a++)L[a*4]=A[a],L[a*4+1]=M[a],L[a*4+2]=P[a],L[a*4+3]=255;t.bindTexture(t.TEXTURE_2D,t.createTexture()),t.texImage2D(t.TEXTURE_2D,0,t.RGBA8,512,1,0,t.RGBA,t.UNSIGNED_BYTE,L),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_MIN_FILTER,t.LINEAR),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_MAG_FILTER,t.LINEAR),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_WRAP_S,t.REPEAT),t.texParameteri(t.TEXTURE_2D,t.TEXTURE_WRAP_T,t.CLAMP_TO_EDGE),t.enable(t.DEPTH_TEST),t.enable(t.CULL_FACE),t.clearColor(11/255,11/255,12/255,1);let q=1,I=1,E={calls:0,tris:0,w:1,h:1,dpr:1},j=a=>a<=.04045?a/12.92:((a+.055)/1.055)**2.4,tt=a=>[j((a>>16&255)/255),j((a>>8&255)/255),j((a&255)/255)],K=tt(r.sideA??14717274),et=tt(r.sideB??7248880),Z=r.gpuTimer?t.getExtension("EXT_disjoint_timer_query_webgl2"):null,V=null,ot=0;function xt(a,O,S){let N=Math.round(a*S),g=Math.round(O*S);N===q&&g===I||(q=N,I=g,o.width=q,o.height=I,E.w=q,E.h=I,E.dpr=S)}function rt(a){let O=Z&&!V&&ot++%20===0?t.createQuery():null;O&&(t.beginQuery(Z.TIME_ELAPSED_EXT,O),V=O);let S=q/I,N=le(a.fov,S,1,900),g=J(J(Wt(a.roll),Vt(a.pitch)),Bt(a.yaw)),B=J(Tt(0,0,-a.dist),J(g,Tt(-a.tx,-a.ty,0))),z=J(N,B),w=[a.tx+g[2]*a.dist,a.ty+g[6]*a.dist,g[10]*a.dist];t.viewport(0,0,q,I),t.clear(t.COLOR_BUFFER_BIT|t.DEPTH_BUFFER_BIT),E.calls=0,E.tris=0;let G=(1-a.fadeY)*I,W=a.fadeH*I,Y=[a.chatter+a.tabX+g[1]*a.tabUp,a.slider+g[5]*a.tabUp,1.72],X=u=>{t.useProgram(u.p);let y=u.u;if(t.uniformMatrix4fv(y.uVP,!1,z),t.uniform2f(y.uShift,a.shx,a.shy),y.uFade&&t.uniform1f(y.uFade,a.fade),y.uEye){t.uniform3fv(y.uEye,w),t.uniform2f(y.uLightC,a.tx,a.ty),t.uniform1f(y.uSweep,a.sweep),t.uniform1f(y.uFadeY,G),t.uniform1f(y.uFadeH,W),t.uniform3fv(y.uSideA,K),t.uniform3fv(y.uSideB,et),t.uniform4f(y.uSlRect,a.chatter,a.slider,3*a.slOn,2.1*a.slOn);let b=g[0],H=g[4],at=$.h/2-$.topOver;t.uniform4f(y.uTabRect,Y[0]-g[1]*at,Y[1]-g[5]*at,$.w/2*a.tabOn,$.h/2*a.tabOn),t.uniform2f(y.uTabAxis,b,H)}},ht=(u,y)=>{let b=u.u;t.uniform1f(b.uFeed,a.feed),t.uniform1f(b.uSlider,a.slider),t.uniform1f(b.uApart,a.apart),t.uniform1f(b.uLean,a.lean),t.uniform1f(b.uSeamY,a.seamY),t.uniform1f(b.uLiftIn,a.liftIn),t.uniform1f(b.uMScale,a.mScale),t.uniform1f(b.uFlare,a.flare),t.uniform1f(b.uCut,a.cut),t.uniform1f(b.uAmp,a.amp),t.uniform1f(b.uSide,y),t.uniform3f(b.uTouch,a.touch[0],a.touch[1],a.touch[2]),b.uSideNow&&t.uniform1f(b.uSideNow,y)},k=i.rigid;X(k),t.uniform1f(k.u.uUseSide,0),t.uniform1f(k.u.uSideNow,1),t.frontFace(t.CCW);let dt=Math.hypot(g[1],g[5],.07),st=Math.hypot(g[0],g[4]),C=[g[1]/dt,g[5]/dt,-.07/dt],F=[g[0]/st,g[4]/st,0],ct=[F[1]*C[2]-F[2]*C[1],F[2]*C[0]-F[0]*C[2],F[0]*C[1]-F[1]*C[0]],gt=[F[0],F[1],F[2],0,C[0],C[1],C[2],0,ct[0],ct[1],ct[2],0,0,0,0,1],Q=a.tabOn>0?J(Tt(Y[0],Y[1],Y[2]),gt):null;Q&&(t.uniformMatrix4fv(k.u.uModel,!1,Q),t.uniform3f(k.u.uF0,.05,.05,.052),t.uniform1f(k.u.uRough,.36),t.bindVertexArray(d.v),t.drawElements(t.TRIANGLES,d.count,t.UNSIGNED_SHORT,0),E.calls++,E.tris+=d.count/3),a.slOn>0&&(t.uniformMatrix4fv(k.u.uModel,!1,Tt(a.chatter,a.slider,.1)),t.uniform3f(k.u.uF0,.3,.3,.31),t.uniform1f(k.u.uRough,.34),t.bindVertexArray(h.v),t.drawElements(t.TRIANGLES,h.count,t.UNSIGNED_SHORT,0),E.calls++,E.tris+=h.count/3);let l=i.tooth;X(l),t.uniform1f(l.u.uUseSide,1),t.uniform3f(l.u.uF0,.82,.82,.8),t.uniform1f(l.u.uRough,.17),t.bindVertexArray(f.v);for(let u of[-1,1])ht(l,u),t.frontFace(u<0?t.CCW:t.CW),t.drawElementsInstanced(t.TRIANGLES,f.count,t.UNSIGNED_SHORT,0,ut),E.calls++,E.tris+=f.count/3*ut;let R=i.tape;X(R),t.bindVertexArray(T);for(let u of[-1,1])ht(R,u),t.frontFace(u<0?t.CCW:t.CW),t.drawElements(t.TRIANGLES,p.i.length,t.UNSIGNED_SHORT,0),E.calls++,E.tris+=p.i.length/3;if(Q){t.frontFace(t.CCW);let u=i.flat;t.useProgram(u.p),t.uniformMatrix4fv(u.u.uVP,!1,z),t.uniform2f(u.u.uShift,a.shx,a.shy),t.uniformMatrix4fv(u.u.uModel,!1,Q),t.uniform1f(u.u.uFade,a.fade),t.bindVertexArray(v.v),t.drawElements(t.TRIANGLES,v.count,t.UNSIGNED_SHORT,0),E.calls++,E.tris+=v.count/3}t.bindVertexArray(null),O&&t.endQuery(Z.TIME_ELAPSED_EXT),V&&t.getQueryParameter(V,t.QUERY_RESULT_AVAILABLE)&&(t.getParameter(Z.GPU_DISJOINT_EXT)||(E.gpuMs=+(t.getQueryParameter(V,t.QUERY_RESULT)/1e6).toFixed(2)),t.deleteQuery(V),V=null)}function it(a,O,S){let N=q/I,g=Math.tan(S.fov/2),B=(a-S.shx)*N*g,z=(O-S.shy)*g,w=J(J(Wt(S.roll),Vt(S.pitch)),Bt(S.yaw)),G=[w[0]*B+w[1]*z-w[2],w[4]*B+w[5]*z-w[6],w[8]*B+w[9]*z-w[10]],W=[S.tx+w[2]*S.dist,S.ty+w[6]*S.dist,w[10]*S.dist],Y=-W[2]/G[2];return[W[0]+G[0]*Y,W[1]+G[1]*Y]}return{gl:t,render:rt,resize:xt,pick:it,info:E,canvas:o,lost:()=>t.isContextLost()}}var mt=30*Math.PI/180,_=(o,r=0,t=1)=>Math.min(t,Math.max(r,o)),yt=o=>o*o*o*(o*(6*o-15)+10),Mt=o=>o>=1?1:1-2**(-10*o),D=(o,r,t)=>o+(r-o)*t;function Gt(o){let r=o?-.31:.31;return[{s:0,ppu:o?17:19,yaw:0,pitch:-.27,roll:r,ax:o?.6:.69,ay:o?.27:.34,ty:0,flare:o?.72:.6},{s:.45,ppu:o?21:23,yaw:0,pitch:-.42,roll:r,ax:o?.58:.69,ay:o?.22:.28,ty:0,flare:o?.62:.56},{s:1.2,ppu:o?34:38,yaw:.42,pitch:-.62,roll:r*.5,ax:o?.56:.745,ay:o?.2:.24,ty:0,flare:.42},{s:2.05,ppu:o?38:42,yaw:.46,pitch:-.66,roll:r*.45,ax:o?.56:.745,ay:o?.22:.26,ty:0,flare:.42},{s:2.45,ppu:40,yaw:.34,pitch:-.5,roll:r*.3,ax:o?.56:.72,ay:.36,ty:9,flare:.42},{s:3.1,ppu:o?34:36,yaw:.05,pitch:-.12,roll:-.04,ax:o?.5:.72,ay:.46,ty:24,flare:.42},{s:3.4,ppu:o?26:30,yaw:0,pitch:0,roll:0,ax:o?.5:.72,ay:.5,ty:18,flare:.42},{s:4,vhTeeth:172,yaw:0,pitch:0,roll:0,ax:o?.5:.72,ay:.5,ty:0,flare:.42}]}function me(o,r={}){let t=Kt(o,r);if(!t)return null;let c=l=>document.querySelector(l),n={readout:c("[data-readout]"),lockWord:c("[data-lockword]"),lockBtn:c("[data-lockbtn]"),hero:c("[data-hero-words]")},e={fov:mt,dist:100,yaw:0,pitch:0,roll:0,tx:0,ty:0,shx:0,shy:0,feed:0,slider:0,apart:0,lean:0,seamY:1e4,liftIn:0,mScale:1,fade:1,fadeY:2,fadeH:.2,sweep:-999,touch:[0,3,0],chatter:0,tabUp:0,tabX:0,tabOn:1,slOn:1,flare:.72,cut:1e4,amp:1},i=1,s=1,f=!0,h=Gt(!0),d=1,x=2,m={solid:5.2,closeAt:1e9},v=[.42,.18];function p(){i=innerWidth,s=o.clientHeight||innerHeight,f=i<900,h=Gt(f);let l=f?16e5:26e5;d=Math.min(devicePixelRatio||1,x),d=Math.min(d,Math.sqrt(l/(i*s))),t.resize(i,s,d);let R=u=>{let y=c(u);return y?(y.getBoundingClientRect().top+scrollY)/s:null};if(m.solid=R("[data-solid]")??5.2,m.closeAt=R("[data-scene=close]")??1e9,n.hero){let u=n.hero.getBoundingClientRect().top+scrollY;v=f?[Math.max(.34,u/s-.2),.17]:[.8,.24]}else v=[2,.1]}function T(l){let R=0;for(;R<h.length-2&&l>h[R+1].s;)R++;let u=h[R],y=h[R+1],b=yt(_((l-u.s)/(y.s-u.s))),H=lt=>lt.vhTeeth?s/lt.vhTeeth:lt.ppu*Math.min(1,s/860),at=Math.exp(D(Math.log(H(u)),Math.log(H(y)),b));e.dist=s/(2*Math.tan(mt/2))/at,e.yaw=D(u.yaw,y.yaw,b),e.pitch=D(u.pitch,y.pitch,b),e.roll=D(u.roll,y.roll,b),e.shx=2*(D(u.ax,y.ax,b)-.5),e.shy=2*(.5-D(u.ay,y.ay,b)),e.ty=D(u.ty,y.ty,b),e.flare=D(u.flare,y.flare,b),e.tx=0}function A(l){let R=.9*s/26,u=.35*.9*s/50,y=.9*s/32,b=R*Math.min(l,1.2);return l>1.2&&(b+=u*(Math.min(l,2.05)-1.2)),l>2.05&&(b+=y*(l-2.05)),b}let M=r.skipArrival||scrollY>8?2:0,P=0,L=0,q=-1,I=0,E=!1,j=0,tt=0,K=!1,et=0,Z=0,V=-1e9,ot=0,xt=-1e9,rt=!1,it=performance.now()+6e3,a=-1e9,O=-1e9,S=0,N=3,g=0,B=0,z=0,w=0,G=0,W=0,Y=0,X=!1,ht=0,k=r.onFrame;function dt(l){let R=scrollY,u=R/s;T(u);let y=!1,b=0,H=0,at=-999,lt=0;if(M<1.4){P||(P=l),M=(l-P)/1e3;let U=M*1e3;if(H=2.6*(1-Mt(_(U/500))),b=54*(1-Mt(_((U-300)/750))),U>1050){let ft=(U-1050)/240,Jt=s/(2*Math.tan(mt/2))/e.dist;lt=ft<1?-(6/Jt)*Math.exp(-3*ft)*Math.sin(ft*Math.PI):0}U>1100&&U<1500&&(at=D(-46,46,(U-1100)/400)),y=!0}e.liftIn=H,e.sweep=at;let jt=u>1.05&&u<2.05;u<1.02&&K&&st(!1,l),u>=2.04&&!K&&st(!0,l);let Nt=jt&&!K?1:0;Nt!==ot&&(Z=et,ot=Nt,V=l);let Pt=_((l-V)/(ot?260:140));et=D(Z,ot,Mt(Pt)),Pt<1&&(y=!0),e.apart=et;let bt=A(u),Ft=_((l-xt)/260);K&&(bt+=2*Mt(Ft)),Ft<1&&(y=!0),!rt&&u<.05&&l>it&&M>=1.4&&(a=l,it=l+6e3);let Ot=_((l-a)/500);Ot<1&&(bt+=Math.sin(Ot*Math.PI)**2,y=!0),e.feed=bt;let Rt=s/(2*Math.tan(mt/2))/e.dist;e.chatter=et*(1.5/Rt)*Math.sin(bt*Math.PI*2);let Lt=yt(_((u-.42)/.5));e.tabUp=lt+Lt*34,e.tabOn=Lt>=1?0:1,e.tabX=0;let wt=u>=m.closeAt-1.02;e.slider=b,e.slOn=1,e.cut=1e4,!wt&&u>2.95&&(e.slider=-105,e.slOn=0),e.seamY=u<2.5?1e4:D(40,-40,_((u-2.72)/.55)),u>3.3&&(e.seamY=-120),e.mScale=u<3.4?1:D(1,3,_((u-3.4)/.5)),e.amp=D(1,f?3.6:3,yt(_((u-3.4)/.55)));let _t=1-yt(_((u-(m.solid-1-.12))/.12));if(e.fadeY=D(v[0],1.4,yt(_(u/.5))),e.fadeH=v[1],wt){_t=1,e.seamY=1e4,e.mScale=1,e.amp=1,e.cut=1.2,e.slider=-4,e.slOn=1,e.tabOn=1,e.tabUp=0,e.apart=0,e.chatter=0;let U=f?{ppu:19*Math.min(1,s/860),ax:.5,ay:.3}:{ppu:20,ax:.72,ay:.36};e.dist=s/(2*Math.tan(mt/2))/U.ppu,e.yaw=0,e.pitch=-.22,e.roll=f?-.31:.31,e.ty=e.slider,e.shx=2*(U.ax-.5),e.shy=2*(.5-U.ay)+2*(u-m.closeAt),e.feed=.25,e.fadeY=1.4}e.fade=_t;let pt=Math.max(1,l-L),Zt=q<0?0:(R-q)/pt;tt+=(Zt-tt)*(1-Math.exp(-pt/80)),e.lean=wt?0:_(tt*.75,-1,1),Math.abs(tt)>.01&&(y=!0);let nt=(l-O)/420,qt=0;nt<1&&(qt=Math.sin(_(nt*3.2)*Math.PI/2)*(1-_((nt-.3)/.7)),y=!0),g+=(B-g)*(1-Math.exp(-pt/90)),Math.abs(B-g)>.002&&(y=!0);let Qt=2/Rt*1.6;if(e.touch[0]=nt<1?S:z,e.touch[1]=nt<1?N*(1+nt):120/Rt,e.touch[2]=(nt<1?qt:g)*Qt,w+=(G-w)*(1-Math.exp(-pt/90)),W+=(Y-W)*(1-Math.exp(-pt/90)),Math.abs(G-w)+Math.abs(Y-W)>.02&&(y=!0),e.shx+=w*2/i,e.shy-=W*2/s,n.readout){let U=Math.floor(_((u-2.5)/1.5)*2443),ft=String(Math.floor(U/60)).padStart(2,"0")+":"+String(U%60).padStart(2,"0");n.readout.textContent!==ft&&(n.readout.textContent=ft)}return y}function st(l,R){l!==K&&(K=l,l&&(xt=R,Z=et,ot=0,V=R),n.lockWord&&(n.lockWord.textContent=l?"Locked":"Apart"),n.lockBtn&&n.lockBtn.classList.toggle("is-done",l))}function C(l){if(j=0,document.hidden){E=!1;return}let R=performance.now(),u=scrollY/s,y=u>=m.solid&&u+1<=m.closeAt;y!==X&&(X=y,o.style.visibility=X?"hidden":"");let b=scrollY!==q,H=!1;X||(H=dt(l),t.render(e),ht++,ht===1&&r.onFirstDraw&&r.onFirstDraw()),L=l,q=scrollY,(b||H)&&(I=l),k&&k(l,performance.now()-R,t.info),l-I<300||r.alwaysOn?j=requestAnimationFrame(C):E=!1}function F(){E||(E=!0,L=performance.now(),I=L),j||(j=requestAnimationFrame(C))}addEventListener("scroll",()=>{M<1.4&&scrollY>8&&(M=2),F()},{passive:!0});let ct=0;addEventListener("resize",()=>{clearTimeout(ct),ct=setTimeout(()=>{p(),F()},180)},{passive:!0}),document.addEventListener("visibilitychange",()=>{document.hidden||(it=performance.now()+6e3,F())}),o.addEventListener("webglcontextlost",l=>{l.preventDefault(),r.onLost&&r.onLost()},{once:!0});let gt=l=>t.pick(l.clientX/i*2-1,1-l.clientY/s*2,e);addEventListener("pointerdown",l=>{if(X||l.target.closest("a,button,input,label,summary,[data-menu]"))return;rt=!0;let[R,u]=gt(l);if(scrollY/s>1.05&&scrollY/s<2.05&&!K){Q();return}Math.abs(R)<9&&(S=u,N=2.6,O=performance.now(),F())},{passive:!0});function Q(){if(st(!0,performance.now()),navigator.vibrate)try{navigator.vibrate(10)}catch{}F()}if(n.lockBtn&&n.lockBtn.addEventListener("click",Q),matchMedia("(hover:hover) and (pointer:fine)").matches&&addEventListener("pointermove",l=>{if(X||i<900)return;G=(l.clientX/i-.5)*-16,Y=(l.clientY/s-.5)*-16;let[R,u]=gt(l);B=Math.abs(R)<7?1:0,z=u,rt=!0,F()},{passive:!0}),"ResizeObserver"in window){let l=c("[data-solid]");l&&new ResizeObserver(()=>p()).observe(l)}return p(),document.fonts&&document.fonts.ready&&document.fonts.ready.then(()=>{p(),F()}),F(),setInterval(()=>{!rt&&scrollY/s<.05&&!document.hidden&&performance.now()>it-20&&F()},1e3),{zip:t,st:e,kick:F,measure:p,setDprCap(l){x=l,p(),F()},get dpr(){return d},finishArrival(){M=2},lockNow:Q,setScrollOverride(l){}}}export{me as a};
