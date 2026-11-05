// All radiance is one float: the whole film is black, white and silver, so colour would only cost time.
export const VERT = `#version 300 es
void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(p*2.-1.,0,1); }`;

export const SCENE = (steps, bounceSteps) => `#version 300 es
precision highp float;
out vec4 o;
uniform vec2 uRes, uJit, uShift;
uniform float uZoom, uEnvA, uKey, uPortrait, uStep, uRoom, uFront, uSweep, uEps, uFlags, uLights, uFill;
uniform int uA, uB; uniform float uMorph, uFluid;
uniform mat3 uRot;
uniform vec3 uBox;
uniform vec3 uC1, uC2; uniform float uR1, uR2, uK, uNeck, uBounce;
uniform vec4 uSA, uSB, uSM;            // low, mid, high, phase for song A, song B and the joined body
uniform vec2 uRA[3], uRB[3], uRM[3];   // real beats as surface waves: age in seconds, strength
uniform sampler2D uWord, uProfile, uType;
uniform vec2 uWordSize; uniform float uTypeFade;

const float DIST=6., FOCAL=3.;

float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }

// A beat leaves the surface as a travelling ring and dies out.
float ring(float s,vec2 r){ float x=s-r.x*.95; return r.y*exp(-x*x*7.-r.x*.9)*cos(x*11.); }
float rings(float s,vec2 r0,vec2 r1,vec2 r2){ return ring(s,r0)+ring(s,r1)+ring(s,r2); }

// Everything that moves the surface comes from the song; the sines are only where it can go.
float sway(vec3 q,vec4 a){
  float ph=a.w;
  float m=sin(2.1*q.x+ph)*sin(1.8*q.y-ph*.8)*sin(1.9*q.z+ph*.6);
  float h=sin(8.5*q.x+ph*2.6)*sin(9.5*q.y-ph*2.)*sin(8.*q.z+ph*2.2);
  return (.03+.12*a.y)*m+.0065*a.z*h;
}

float blob(vec3 p,vec3 c,float r,vec3 pole,vec4 a,vec2 r0,vec2 r1,vec2 r2){
  vec3 q=p-c;
  float ph=a.w, big=uFluid*(.09+.2*a.y);
  // The song folds the body: mids set how far, their running sum sets where.
  vec3 w=q+big*sin(q.yzx*1.55/max(r,.3)+vec3(ph,ph*.77+1.3,ph*.61+2.1));
  w+=.34*big*sin(w.zxy*3.3/max(r,.3)-vec3(ph*1.2,ph+.6,ph*.9));
  float l=length(w); vec3 n=q/max(length(q),1e-3);
  float s=length(n-pole);
  float hi=sin(8.5*q.x+ph*2.6)*sin(9.5*q.y-ph*2.)*sin(8.*q.z+ph*2.2);
  return l-r*(1.+.055*a.x)+uFluid*(.05*rings(s,r0,r1,r2)+.0045*a.z*hi);
}

float blobs(vec3 p){
  float d1=length(p-uC1)-uR1, d2=length(p-uC2)-uR2;
  float base=smin(d1,d2,uK);
  if(base>.55&&uNeck<=0.) return base-.45;
  vec3 ax=normalize(uC2-uC1+vec3(0,1e-3,0));
  d1=blob(p,uC1,uR1,ax,uSA,uRA[0],uRA[1],uRA[2]);
  d2=blob(p,uC2,uR2,-ax,uSB,uRB[0],uRB[1],uRB[2]);
  float d=smin(d1,d2,uK);
  if(uNeck>0.){ vec3 ba=uC2-uC1; vec3 pa=p-uC1; float h=clamp(dot(pa,ba)/dot(ba,ba),0.,1.); d=smin(d,length(pa-ba*h)-uNeck*(.6+.45*(textureLod(uProfile,vec2(.2+h*.6-.012,.5),0.).r+textureLod(uProfile,vec2(.2+h*.6+.012,.5),0.).r)),.14); }
  return d*.62;
}

// The word, cast: a real distance field of the set type, chamfered and crowned.
float word(vec3 p){
  vec2 uv=p.xy/uWordSize+.5;
  vec2 cl=clamp(uv,0.,1.);
  float d=textureLod(uWord,cl,0.).r*uWordSize.x+length((uv-cl)*uWordSize);
  float z=abs(p.z)-.12;
  float solid=max(max(d,z),(d+z+.034)*.7071);
  return solid-uFluid*.012*sway(p*1.4,uSM);
}

// One song handing to the next, turned on a lathe. The profile is the measured envelope.
float lathe(vec3 p){
  float L=2.1;
  float x=clamp(p.x/L*.5+.5,0.,1.);
  float tx=x*256.-.5, i=floor(tx), f=tx-i;       // cubic B-spline from two bilinear reads
  float w0=(1.-f)*(1.-f)*(1.-f)/6., w1=(4.-6.*f*f+3.*f*f*f)/6., w2=(1.+3.*f+3.*f*f-3.*f*f*f)/6., w3=f*f*f/6.;
  float g0=w0+w1, g1=w2+w3;
  float rho=g0*textureLod(uProfile,vec2((i-1.+w1/g0+.5)/256.,.5),0.).r+g1*textureLod(uProfile,vec2((i+1.+w3/g1+.5)/256.,.5),0.).r;
  float d=length(p.yz)-rho*(1.+.05*uSM.x)-uFluid*.008*sway(p*vec3(3.,1.,1.),uSM);
  return max(d,abs(p.x)-L)*.5;
}

// A platter, liquid on top: every beat rings out from the spindle.
float platter(vec3 p){
  float r=length(p.xz);
  float top=.045+.012*uFluid*rings(r,uRM[0],uRM[1],uRM[2])+.0012*cos(r*70.)*smoothstep(.2,.3,r)*smoothstep(1.,.92,r);
  float d=max(r-1.,abs(p.y)-top);
  return max(d,(.03-r)*.5)*.9;
}

// Four lenses in a stack, each carried by its own part of the sound.
float lens(vec3 p,float y,float R){ vec3 q=p-vec3(0,y,0); float r=length(q.xz); float h=.03+.075*smoothstep(R,0.,r); return max(r-R,abs(q.y)-h)*.85; }
float plates(vec3 p){
  float g=.26+.05*uSM.x;
  float a=lens(p,-1.5*g-.05*uSM.x,.74+.1*uSM.x);
  float b=lens(p,-.5*g,.74+.08*uSM.y);
  float c=lens(p,.5*g+.03*uSM.y,.74+.06*uSM.z);
  float e=lens(p,1.5*g+.06*uSM.z,.72);
  return min(min(a,b),min(c,e));
}

// A string, struck: three real bands, three harmonics.
float string_(vec3 p){
  float L=3.2, x=p.x/L, k=3.14159;
  float y=uSM.x*.2*sin(k*(x+1.))*cos(uSM.w*2.4)+uSM.y*.1*sin(k*(x+1.)*3.)*cos(uSM.w*4.1)+uSM.z*.03*sin(k*(x+1.)*9.)*cos(uSM.w*8.);
  return (length(vec2(p.y-y,p.z))-.03)*.72;
}

float ball(vec3 p){
  vec3 n=p/max(length(p),1e-3);
  float s=length(n-vec3(0,0,1));
  return length(p)-1.-uFluid*(.022*rings(s,uRM[0],uRM[1],uRM[2])+.0023*uSM.z*sin(8.5*p.x+uSM.w*2.6)*sin(9.5*p.y-uSM.w*2.)*sin(8.*p.z));
}

// The Slit symbol, exact: M60 0A48 48 0 0 0 12 48L36 44L60 46Z and its point reflection, 96 units tall.
float seg(vec2 p,vec2 a,vec2 b){ vec2 d=b-a; vec2 n=normalize(vec2(-d.y,d.x)); return dot(p-a,n); }
float piece(vec2 p){
  float disc=length(p-vec2(60,48))-48.;
  float edge=min(seg(p,vec2(12,48),vec2(36,44)),seg(p,vec2(36,44),vec2(60,46)));
  return max(max(disc,p.x-60.),edge);
}
float symbol(vec3 p){
  const float S=80.;                                     // symbol units per world unit: 96 tall = 1.2 world
  vec2 q=vec2(p.x,-p.y)*S+48.;
  float a=piece(q), b=piece(96.-q);
  float d=min(a,b)/S;
  // Each half is polished to a shallow crown. The outline stays exactly the logo's.
  vec2 c=(a<b?q-vec2(44,24):q-vec2(52,72))/S;
  float z=abs(p.z)-(.17-.42*dot(c,c));
  return max(max(d,z),(d+z+.012)*.7071);
}

float shape(int id,vec3 p){
  if(id==0) return blobs(p);
  if(id==1) return word(p);
  if(id==2) return lathe(p);
  if(id==3) return platter(p);
  if(id==4) return plates(p);
  if(id==5) return string_(p);
  if(id==6) return ball(p);
  return symbol(p);
}

float map(vec3 p){
  vec3 q=uRot*p;
  float a=shape(uA,q);
  if(uMorph<=0.) return a;
  return mix(a,shape(uB,q),uMorph);
}

float rect(vec2 p,vec2 c,vec2 h,float e){ vec2 d=abs(p-c)-h; return (1.-smoothstep(-e,e,d.x))*(1.-smoothstep(-e,e,d.y)); }

// The studio: a graded wall meeting a dark floor at one hard line, which is what the eye reads as chrome.
// Then long thin lights, and the page's own headline hung behind the camera.
float env(vec3 r0){
  float c=cos(uEnvA), s=sin(uEnvA);
  vec3 r=vec3(c*r0.x+s*r0.z,r0.y,-s*r0.x+c*r0.z);
  float y=r.y;
  float az=atan(r.x,r.z);
  float flag=mix(1.,smoothstep(.3,.33,.5+.5*sin(az*3.+.6)),uFlags);                       // black flags cut the wall into panels
  float wall=(.012+.85*pow(1.-clamp(y/.8,0.,1.),6.))*mix(.05,1.,flag);
  float floor_=.004+.075*pow(clamp(-y,0.,1.),1.5)*(1.-.7*flag);
  float v=mix(floor_,wall,smoothstep(-.01,.01,y));
  v*=uRoom;
  if(y>.04){
    vec2 a=r.xz/y;
    float g=rect(a,vec2(0,.7),vec2(1.15,.5),.09);
    v+=uKey*.3*g*(.1+.9*smoothstep(1.2,.2,a.y)*smoothstep(1.2,.1,abs(a.x)));
    v+=uKey*rect(a,vec2(-.25,-.5),vec2(1.,.022),.01);
    v+=uKey*.6*rect(a,vec2(.2,-.72),vec2(.75,.012),.008);
  }
  if(abs(r.x)>.04){
    vec2 a=r.yz/abs(r.x);
    float sd=step(0.,r.x);
    v+=(3.+5.*sd)*rect(a,vec2(.15,-1.15),vec2(1.5,.03+.02*sd),.008);
    v+=mix(.5,1.7,sd)*rect(a,vec2(.3,.75),vec2(.75,.05),.012);
    v+=.5*sd*rect(a,vec2(.2,.2),vec2(.7,.26),.08)*smoothstep(-.5,.8,a.x);
  }
  if(y<-.04){
    vec2 a=r.xz/-y;
    v+=.7*rect(a,vec2(0,.45),vec2(1.3,.018),.012);
  }
  v=v*uLights+uFill*smoothstep(.62,.5,r0.z);       // at the end only the bevels catch the room
  if(r0.z>.05){
    vec2 a=r0.xy/r0.z;
    if(uFront>0.){
      float d=dot(a,normalize(vec2(1.,.62)))-uSweep;
      v+=uFront*(exp(-d*d*42.)+.14*exp(-d*d*4.)+.035);
    }
    if(uTypeFade>0.){
      a=vec2(a.x*.62,a.y*1.24)+.5;
      if(all(greaterThan(a,vec2(0.)))&&all(lessThan(a,vec2(1.)))) v+=uTypeFade*2.1*textureLod(uType,a,0.).r;
    }
  }
  return v;
}

vec3 normalAt(vec3 p,float h){
  vec3 n=vec3(0);
  for(int i=0;i<4;i++){
    vec3 e=.5773*(2.*vec3(float(((i+3)>>1)&1),float((i>>1)&1),float(i&1))-1.);
    n+=e*map(p+e*h);
  }
  return normalize(n);
}

bool slab(vec3 ro,vec3 rd,out float t0,out float t1){
  vec3 ird=1./rd, a=(-uBox-ro)*ird, b=(uBox-ro)*ird;
  vec3 lo=min(a,b), hi=max(a,b);
  t0=max(max(lo.x,lo.y),max(lo.z,0.)); t1=min(hi.x,min(hi.y,hi.z));
  return t1>t0;
}

float fres(float c){ float m=1.-c; float m2=m*m; return .6+.4*m2*m2*m; }

void main(){
  float base=mix(uRes.y,uRes.x,uPortrait);
  vec2 uv=(gl_FragCoord.xy+uJit-.5*uRes)/base/uZoom-uShift;
  vec3 ro=vec3(0,0,DIST), rd=normalize(vec3(uv,-FOCAL));
  o=vec4(0,0,0,1);
  float att=1.;
  // One march, run twice: from the camera, then along the mirror ray so the metal can see itself.
  for(int b=0;b<2;b++){
    float t0,t1,t=0.; bool hit=false;
    if(slab(ro,rd,t0,t1)){
      t=max(t0,b==0?0.:.012);
      int cap=b==0?${steps}:${bounceSteps};
      for(int i=0;i<cap;i++){
        float d=map(ro+rd*t);
        if(d<(b==0?.0007:.002)){ hit=true; break; }
        t+=d*(b==0?uStep:.9);
        if(t>t1) break;
      }
    }
    if(!hit){ if(b==0) return; break; }
    vec3 p=ro+rd*t;
    vec3 n=normalAt(p,b==0?uEps:.004);
    att*=fres(max(dot(n,-rd),0.));
    rd=reflect(rd,n);
    ro=p+n*.006;
    if(uBounce<.5) break;
  }
  float v=att*env(rd);
  o=vec4(sqrt(v/(1.+v)),1.,0.,1.);
}`;

export const RESOLVE = `#version 300 es
precision highp float;
out vec4 o;
uniform sampler2D uCur, uHist; uniform float uAlpha;
void main(){
  ivec2 c=ivec2(gl_FragCoord.xy);
  ivec2 m=textureSize(uCur,0)-1;
  vec2 cur=texelFetch(uCur,c,0).rg, lo=cur, hi=cur;
  for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){
    vec2 s=texelFetch(uCur,clamp(c+ivec2(x,y),ivec2(0),m),0).rg; lo=min(lo,s); hi=max(hi,s);
  }
  vec2 h=clamp(texelFetch(uHist,c,0).rg,lo,hi);
  o=vec4(mix(h,cur,uAlpha),0,1);
}`;

// Bright-pass on the way down, tent filter on the way up.
export const DOWN = `#version 300 es
precision highp float;
out vec4 o;
uniform sampler2D uTex; uniform vec2 uPx; uniform float uPass;
float rd(vec2 uv){ float s=texture(uTex,uv).r; if(uPass<.5){ s=min(s,.985); float v=s*s/(1.-s*s); return max(v-2.2,0.); } return s; }
void main(){
  vec2 uv=gl_FragCoord.xy*uPx;
  o=vec4(.25*(rd(uv+uPx*vec2(-.5,-.5))+rd(uv+uPx*vec2(.5,-.5))+rd(uv+uPx*vec2(-.5,.5))+rd(uv+uPx*vec2(.5,.5))),0,0,1);
}`;

export const COMPOSITE = `#version 300 es
precision highp float;
out vec4 o;
uniform sampler2D uTex, uB0, uB1, uB2;
uniform vec2 uRes, uSrc; uniform float uBloom, uExposure, uSeed;
uniform vec4 uDim; uniform float uDimAmt, uTopPx;

// Catmull-Rom from five bilinear reads: keeps the metal's edges hard when it is rendered small.
vec2 sharp(vec2 uv){
  vec2 p=uv*uSrc-.5, f=fract(p), i=(floor(p)+.5)/uSrc;
  vec2 w0=f*(-.5+f*(1.-.5*f)), w1=1.+f*f*(-2.5+1.5*f), w2=f*(.5+f*(2.-1.5*f)), w3=f*f*(-.5+.5*f);
  vec2 g=w1+w2, d=w2/g;
  vec2 a=i-1./uSrc, b=i+d/uSrc, c=i+2./uSrc;
  vec2 s=vec2(0); float tot=0.;
  #define T(x,y,w) s+=texture(uTex,vec2(x,y)).rg*(w); tot+=(w);
  T(b.x,a.y,g.x*w0.y) T(a.x,b.y,w0.x*g.y) T(b.x,b.y,g.x*g.y) T(c.x,b.y,w3.x*g.y) T(b.x,c.y,g.x*w3.y)
  return s/tot;
}
float film(float x){ return clamp(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14),0.,1.); }
float hash(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
void main(){
  vec2 uv=gl_FragCoord.xy/uRes;
  vec2 tex=sharp(uv);
  float cov=clamp(tex.g,0.,1.);
  float s=clamp(tex.r,0.,.985);
  float bl=.5*texture(uB0,uv).r+.3*texture(uB1,uv).r+.2*texture(uB2,uv).r;
  float v=s*s/max(1.-s*s,.01);
  float l=film(v*uExposure);
  float glow=film(bl*uBloom*uExposure);
  const float BG=.0033;                     // #0B0B0C in linear light
  float c=mix(BG,l,cov)+glow;
  if(uDimAmt>0.){ vec2 q=abs(uv-uDim.xy)-uDim.zw; float dd=length(max(q,0.))+min(max(q.x,q.y),0.); c=mix(BG,c,mix(1.,smoothstep(-.02,.16,dd),uDimAmt)); }
  float topY=(1.-uv.y)*uRes.y; if(uTopPx>.5) c=mix(BG,c,smoothstep(uTopPx*.55,uTopPx*2.4,topY));
  float e=c<=.0031308?c*12.92:1.055*pow(c,1./2.4)-.055;
  float n=hash(gl_FragCoord.xy+uSeed)+hash(gl_FragCoord.yx+uSeed*1.7)-1.;
  o=vec4(vec3(e+n/255.*step(.002,cov+glow*20.)),1);
}`;
