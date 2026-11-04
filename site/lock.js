// The lock: two platters, two tempos. They beatmatch, then on the one they are cut down to the Slit symbol.
// The symbol is two quarter discs, radius 48, centres 24 units apart, so the geometry here IS the mark.
// One fragment shader with analytic ray-disc tests. No mesh, no library, no assets.
const FRAG = `#version 300 es
precision highp float;
uniform vec2 uC, uPhi;
uniform float uS, uZoom, uK, uCut, uFill, uLift;
uniform mat3 uCam;
uniform vec4 uD;
out vec4 o;
const float R=48., TAU=6.28318531, H=5.;
const vec3 INK=vec3(.9569,.9569,.9490), BG=vec3(.0431,.0431,.0471), FACE=vec3(.0824,.0824,.0902), RAISED=vec3(.1216,.1216,.1333);
float hash(float n){return fract(sin(n*127.1)*43758.5453);}
float zigA(float x){return x<-12.?mix(0.,4.,(x+36.)/24.):mix(4.,2.,(x+12.)/24.);}
float zigB(float x){return x<12.?mix(-2.,-4.,(x+12.)/24.):mix(-4.,0.,(x-12.)/24.);}
float cov(float d,float w){return clamp(.5-d/max(w,1e-4),0.,1.);}
float amp(float i,float n,float seed){
  float u=i/n, k=fract(u*4.), e=exp(-4.5*k), h=hash(i+seed);
  float s=exp(-9.*abs(fract(u*8.+.5)-.5))*.25;
  return min(1.,.1+.9*(e*(.8+.2*h)+s*h+.12*h*h));
}
vec4 platter(vec3 ro,vec3 rd,vec2 c,vec2 lock,float z,float phi,float seed,bool isA,float shade){
  float t=(z-ro.z)/rd.z;
  vec2 p=ro.xy+rd.xy*t-c;
  float r=length(p), w=length(vec2(dFdx(r),dFdy(r))), rn=r/R, px=w/R;
  // the blades: at uCut=1 they sit exactly on the symbol's edges
  vec2 q=p+lock;
  float slide=1.-uCut;
  float dx=isA?q.x-12.-64.*slide:-12.-64.*slide-q.x;
  float dy=isA?zigA(q.x)-60.*slide-q.y:q.y-zigB(q.x)-60.*slide;
  float edge=max(r-R,max(dx,dy));
  float a=cov(edge,length(vec2(dFdx(edge),dFdy(edge))));
  // anodised face: machined grooves and the fixed sheen of a spinning disc
  float ang=atan(p.y,p.x), u=fract((ang-phi)/TAU);
  float fade=clamp(1.-px*96.,0.,1.);
  vec3 col=FACE*(1.+.5*(.5+.5*cos(rn*TAU*48.))*fade);
  col+=INK*(pow(abs(cos(ang-1.05)),22.)*.15+pow(abs(cos(ang+.5)),40.)*.05)*smoothstep(.17,.3,rn);
  // the song, as a circular waveform
  float n=168., fi=floor(u*n), fb=fract(u*n);
  float bw=w/max(r,1.)*n/TAU;
  float bar=bw>.8?.6:cov(abs(fb-.5)-.26,bw);
  float rr=abs(rn-.61)-amp(fi,n,seed)*.335;
  col=mix(col,INK,bar*cov(rr,px));
  // beat ticks on the rim, cue line, label, spindle
  float tick=cov(abs(fract(u*16.+.5)-.5)-.035,w/max(r,1.)*16./TAU)*step(.972,rn);
  col=mix(col,INK*.55,tick);
  float ca=ang-phi, cue=abs(r*sin(ca))-.3;
  if(cos(ca)>0.&&rn>.17)col=mix(col,INK,cov(cue,w));
  col=mix(col,RAISED,cov(rn-.17,px));
  col=mix(col,INK*.45,cov(abs(rn-.115)-.002,px));
  if(cos(ca)>0.&&rn<.17&&rn>.04)col=mix(col,INK,cov(cue,w));
  col=mix(col,BG,cov(rn-.022,px));
  col*=shade;
  // on the one the disc floods solid from the centre
  col=mix(col,INK,cov(rn-uFill*1.1,px));
  // the machined rim, only while tilted and uncut
  if(a<1.&&uCut<.001){
    vec2 o0=ro.xy-c;
    float A=dot(rd.xy,rd.xy), B=dot(o0,rd.xy), D=B*B-A*(dot(o0,o0)-R*R);
    if(D>0.){
      float ts=(-B-sqrt(D))/A, zs=ro.z+rd.z*ts;
      float inz=step(z-H,zs)*step(zs,z);
      vec2 nr=(o0+rd.xy*ts)/R;
      vec3 rim=mix(vec3(.09),vec3(.46),pow(max(dot(nr,normalize(vec2(-.5,-.85))),0.),3.));
      if(inz>0.&&a<=0.){col=rim;a=1.;}
    }
  }
  return vec4(col,a);
}
void main(){
  vec2 v=(gl_FragCoord.xy-uC)/(uS*uZoom);
  vec3 rd=normalize(vec3(v*uK,-1.));
  vec3 ro=uCam*(vec3(v,0.)-rd*400.);
  rd=uCam*rd;
  // a hard shadow from A onto B while they are apart
  float tb=-ro.z/rd.z; vec2 sp=ro.xy+rd.xy*tb-uD.xy-vec2(5.,-7.)*uLift;
  float ls=length(sp), shd=mix(1.,.45,cov(ls-R,fwidth(ls))*step(.001,uLift));
  vec4 b=platter(ro,rd,uD.zw,vec2(-12.,0.),0.,uPhi.y,31.,false,shd);
  vec4 a=platter(ro,rd,uD.xy,vec2(12.,0.),12.*uLift,uPhi.x,7.,true,1.);
  o=vec4(mix(mix(BG,b.rgb,b.a),a.rgb,a.a),1.);
}`;
const VERT = `#version 300 es
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}`;

const BEAT = .48, LOOP = 32; // 125 BPM; one platter turn per bar
const clamp = (x) => Math.min(1, Math.max(0, x));
const mix = (a, b, t) => a + (b - a) * t;
const snap = (x) => 1 - Math.pow(1 - clamp(x), 4);
const smooth = (x) => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };

// All choreography lives here, in beats. Beats 21 to 32 are the symbol at rest: nothing is drawn.
function pose(b) {
  const s = b < 12 ? 1 - smooth((b - .5) / 4.5) : smooth((b - 12) / 8); // 0 free, 1 locked
  const cut = b < 1 ? 1 - snap(b) : snap(b - 20);
  const fill = b < 1 ? 1 - snap(b * 1.5) : snap((b - 20) * 1.5);
  return { s, cut, fill };
}

export function start(stage, poster, q) {
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'low-power' });
  if (!gl) return;
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  const gpu = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : '';
  if (!q.has('gl') && /swiftshader|llvmpipe|basic render|software/i.test(gpu)) return;

  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const pr = gl.createProgram();
  const fs = sh(gl.FRAGMENT_SHADER, FRAG);
  gl.attachShader(pr, sh(gl.VERTEX_SHADER, VERT));
  gl.attachShader(pr, fs);
  gl.linkProgram(pr);

  // Compile off the main thread where the browser can, so the page never hitches for the 3D.
  const par = gl.getExtension('KHR_parallel_shader_compile');
  const ready = () => {
    if (par && !gl.getProgramParameter(pr, par.COMPLETION_STATUS_KHR)) return void setTimeout(ready, 50);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return console.warn(gl.getShaderInfoLog(fs));
    run();
  };
  ready();

  function run() {
    gl.useProgram(pr);
    gl.bindVertexArray(gl.createVertexArray());
    const u = {};
    for (const n of ['uC', 'uS', 'uZoom', 'uK', 'uCut', 'uFill', 'uLift', 'uCam', 'uD', 'uPhi']) u[n] = gl.getUniformLocation(pr, n);
    stage.prepend(canvas);

    let dpr = Math.min(devicePixelRatio || 1, (navigator.hardwareConcurrency ?? 8) <= 4 ? 1.5 : 2);
    let box = 1, ox = 0, oy = 0, view = [1, 24, 42, 7, 0, 0], dirty = true; // view: free-state zoom, dx, dy, deck lift, then screen shift in symbol widths
    const size = () => {
      const r = canvas.getBoundingClientRect(), p = poster.getBoundingClientRect();
      canvas.width = Math.round(r.width * dpr);
      canvas.height = Math.round(r.height * dpr);
      gl.viewport(0, 0, canvas.width, canvas.height);
      const sx = canvas.width / r.width, sy = canvas.height / r.height;
      ox = (p.left + p.width / 2 - r.left) * sx;
      oy = (r.bottom - p.top - p.height / 2) * sy;
      box = p.width * sx / 96;
      view = r.width >= 1000 ? [.68, 27, 30, 26, .22, .06] : r.height >= r.width * .9 ? [1.02, 24, 42, 7, 0, 0] : [.95, 30, 30, 8, 0, 0];
      dirty = true;
    };

    const roA = document.getElementById('ro-a'), roB = document.getElementById('ro-b'), roS = document.getElementById('ro-state');
    const text = (el, v) => { if (el.textContent !== v) el.textContent = v; };

    function draw(b, t) {
      const { s, cut, fill } = pose(b);
      const f = 1 - s;
      const pitch = 1.0 * f, roll = -.4 * f + .03 * f * Math.sin(t * .7), yaw = .06 * f * Math.sin(t * .43);
      const cp = Math.cos(pitch), sp = Math.sin(pitch), cr = Math.cos(roll), sr = Math.sin(roll), cy = Math.cos(yaw), sy = Math.sin(yaw);
      // camera = Rz(roll) Rx(pitch) Ry(yaw), column-major
      gl.uniformMatrix3fv(u.uCam, false, [
        cr * cy + sr * sp * sy, sr * cy - cr * sp * sy, -cp * sy,
        -sr * cp, cr * cp, sp,
        cr * sy - sr * sp * cy, sr * sy + cr * sp * cy, cp * cy,
      ]);
      gl.uniform1f(u.uS, box);
      gl.uniform2f(u.uC, ox + f * view[5] * box * 96, oy + f * view[4] * box * 96);
      gl.uniform1f(u.uZoom, mix(1, view[0], f));
      gl.uniform1f(u.uK, mix(0, 1 / 260, f));
      gl.uniform1f(u.uCut, cut);
      gl.uniform1f(u.uFill, fill);
      gl.uniform1f(u.uLift, f);
      const [, dx, dy, up] = view;
      gl.uniform4f(u.uD, 12 - dx * f, (dy + up) * f, -12 + dx * f, (up - dy) * f);
      // Speed follows tempo: A runs at 121, B at 129, and they meet in the middle at 125.
      const w = Math.PI * 2 / (4 * BEAT);
      const away = (b - 12) * BEAT;
      const pa = Math.PI / 2 + w * t + f * (.55 - .032 * w * away);
      const pb = Math.PI / 2 + w * t + f * (-.45 + .032 * w * away);
      gl.uniform2f(u.uPhi, pa, pb);
      gl.drawArrays(gl.TRIANGLES, 0, 3);

      text(roA, mix(121, 125, s).toFixed(1));
      text(roB, mix(129, 125, s).toFixed(1));
      if (s >= 1) text(roS, 'Locked');
      else {
        let ms = (((pa - pb) / (Math.PI * 2)) * 1920) % 480;
        if (ms > 240) ms -= 480;
        if (ms < -240) ms += 480;
        text(roS, 'Drift ' + Math.abs(ms).toFixed(0) + ' ms');
      }
    }

    let clock = 31 * BEAT, last = 0, raf = 0, onscreen = true, userPaused = false;
    let slow = 0, frames = 0;
    const beat = () => clock / BEAT % LOOP;

    function frame(now) {
      raf = requestAnimationFrame(frame);
      const dt = Math.min((now - last) / 1000, .1);
      last = now;
      clock += dt;
      const b = beat();
      if (b >= 21) { // at rest on the symbol: spend nothing
        if (dirty) { draw(21, clock); dirty = false; }
        return;
      }
      dirty = true;
      draw(b, clock);
      // Weak GPU: drop resolution, then give the hero back to the static symbol.
      if (dt > .042) slow++; // under 24 fps; a 30 fps cap (phone low-power mode) is left alone
      if (++frames === 60) {
        if (slow > 30) {
          if (dpr > 1) { dpr = Math.max(1, dpr - .5); size(); } else stop();
        }
        slow = frames = 0;
      }
    }
    const play = () => { if (!raf && onscreen && !userPaused && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(frame); } };
    const halt = () => { cancelAnimationFrame(raf); raf = 0; };
    const pause = document.getElementById('pause');
    const stop = () => { halt(); canvas.remove(); pause.hidden = true; text(roA, '125.0'); text(roB, '125.0'); text(roS, 'Locked'); };

    pause.hidden = false;
    pause.addEventListener('click', () => {
      userPaused = !userPaused;
      pause.setAttribute('aria-pressed', userPaused);
      pause.setAttribute('aria-label', userPaused ? 'Play animation' : 'Pause animation');
      if (userPaused) halt(); else play();
    });
    new IntersectionObserver(([e]) => { onscreen = e.isIntersecting; if (onscreen) play(); else halt(); }).observe(stage);
    document.addEventListener('visibilitychange', () => { if (document.hidden) halt(); else play(); });
    matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', (e) => { if (e.matches) { userPaused = true; stop(); } });
    new ResizeObserver(() => { size(); if (!raf) draw(Math.min(beat(), 21), clock); }).observe(stage);

    size();
    canvas.dataset.ready = '1';
    if (q.has('beat')) { // ?beat=N holds one pose, for previews and screenshots
      clock = +q.get('beat') * BEAT;
      draw(beat(), clock);
      pause.hidden = true;
      userPaused = true;
      return;
    }
    play();
  }
}
