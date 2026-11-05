var _l=0,Ho=1,bl=2;var Ws=1,El=2,$i=3,ni=0,We=1,ln=2,vi=0,ts=1,es=2,Yo=3,Xo=4,Tl=5;var Mi=100,wl=101,Rl=102,Il=103,Cl=104,Ul=200,Fl=201,Ll=202,Nl=203,Zo=204,qo=205,Dl=206,Pl=207,Bl=208,Ol=209,kl=210,Gl=211,Vl=212,zl=213,Wl=214,Fr=0,Lr=1,Nr=2,Vi=3,Dr=4,Pr=5,Br=6,Or=7,Jo=0,Hl=1,Yl=2,wn=0,Ko=1,Qo=2,jo=3,Hs=4,$o=5,tA=6,eA=7;var nA=300,_i=301,ns=302,fa=303,pa=304,zi=1e3,_n=1001,kr=1002,Re=1003,Xl=1004;var Ys=1005;var Ie=1006,ma=1007;var $e=1008;var He=1009,iA=1010,sA=1011,is=1012,ga=1013,tn=1014,cn=1015,yn=1016,xa=1017,ya=1018,bi=1020,rA=35902,aA=35899,oA=1021,AA=1022,en=1023,Bn=1026,Vn=1027,Sa=1028,va=1029,ii=1030,Ma=1031;var _a=1033,Xs=33776,Zs=33777,qs=33778,Js=33779,ba=35840,Ea=35841,Ta=35842,wa=35843,Ra=36196,Ia=37492,Ca=37496,Ua=37488,Fa=37489,Ks=37490,La=37491,Na=37808,Da=37809,Pa=37810,Ba=37811,Oa=37812,ka=37813,Ga=37814,Va=37815,za=37816,Wa=37817,Ha=37818,Ya=37819,Xa=37820,Za=37821,qa=36492,Ja=36494,Ka=36495,Qa=36283,ja=36284,Qs=36285,$a=36286;var Ms=2300,Gr=2301,Cr=2302,No=2303,Do=2400,Po=2401,Bo=2402;var Zl=3200;var to=0,ql=1,Sn="",ke="srgb",_s="srgb-linear",bs="linear",re="srgb";var Ur=7680;var Jl=519,Kl=512,Ql=513,jl=514,lA=515,$l=516,tc=517,cA=518,hA=519,ec=35044,zn=35048;var js="300 es",rn=2e3,Es=2001;function mh(i){for(let t=i.length-1;t>=0;--t)if(i[t]>=65535)return!0;return!1}function gh(i){return ArrayBuffer.isView(i)&&!(i instanceof DataView)}function Ts(i){return document.createElementNS("http://www.w3.org/1999/xhtml",i)}function nc(){let i=Ts("canvas");return i.style.display="block",i}var qA={},Wi=null;function uA(...i){let t="THREE."+i.shift();Wi?Wi("log",t,...i):console.log(t,...i)}function ic(i){let t=i[0];if(typeof t=="string"&&t.startsWith("TSL:")){let e=i[1];e&&e.isStackTrace?i[0]+=" "+e.getLocation():i[1]='Stack trace not available. Enable "THREE.Node.captureStackTrace" to capture stack traces.'}return i}function Vt(...i){i=ic(i);let t="THREE."+i.shift();if(Wi)Wi("warn",t,...i);else{let e=i[0];e&&e.isStackTrace?console.warn(e.getError(t)):console.warn(t,...i)}}function zt(...i){i=ic(i);let t="THREE."+i.shift();if(Wi)Wi("error",t,...i);else{let e=i[0];e&&e.isStackTrace?console.error(e.getError(t)):console.error(t,...i)}}function ys(...i){let t=i.join(" ");t in qA||(qA[t]=!0,Vt(...i))}function sc(i,t,e){return new Promise(function(n,s){function r(){switch(i.clientWaitSync(t,i.SYNC_FLUSH_COMMANDS_BIT,0)){case i.WAIT_FAILED:s();break;case i.TIMEOUT_EXPIRED:setTimeout(r,e);break;default:n()}}setTimeout(r,e)})}var rc={[Fr]:Fr,[Nr]:Br,[Dr]:Dr,[Vi]:Pr,[Lr]:Lr,[Br]:Nr,[Or]:Or,[Pr]:Vi},bn=class{addEventListener(t,e){this._listeners===void 0&&(this._listeners={});let n=this._listeners;n[t]===void 0&&(n[t]=[]),n[t].indexOf(e)===-1&&n[t].push(e)}hasEventListener(t,e){let n=this._listeners;return n===void 0?!1:n[t]!==void 0&&n[t].indexOf(e)!==-1}removeEventListener(t,e){let n=this._listeners;if(n===void 0)return;let s=n[t];if(s!==void 0){let r=s.indexOf(e);r!==-1&&s.splice(r,1)}}dispatchEvent(t){let e=this._listeners;if(e===void 0)return;let n=e[t.type];if(n!==void 0){t.target=this;let s=n.slice(0);for(let r=0,a=s.length;r<a;r++)s[r].call(this,t);t.target=null}}},Ne=["00","01","02","03","04","05","06","07","08","09","0a","0b","0c","0d","0e","0f","10","11","12","13","14","15","16","17","18","19","1a","1b","1c","1d","1e","1f","20","21","22","23","24","25","26","27","28","29","2a","2b","2c","2d","2e","2f","30","31","32","33","34","35","36","37","38","39","3a","3b","3c","3d","3e","3f","40","41","42","43","44","45","46","47","48","49","4a","4b","4c","4d","4e","4f","50","51","52","53","54","55","56","57","58","59","5a","5b","5c","5d","5e","5f","60","61","62","63","64","65","66","67","68","69","6a","6b","6c","6d","6e","6f","70","71","72","73","74","75","76","77","78","79","7a","7b","7c","7d","7e","7f","80","81","82","83","84","85","86","87","88","89","8a","8b","8c","8d","8e","8f","90","91","92","93","94","95","96","97","98","99","9a","9b","9c","9d","9e","9f","a0","a1","a2","a3","a4","a5","a6","a7","a8","a9","aa","ab","ac","ad","ae","af","b0","b1","b2","b3","b4","b5","b6","b7","b8","b9","ba","bb","bc","bd","be","bf","c0","c1","c2","c3","c4","c5","c6","c7","c8","c9","ca","cb","cc","cd","ce","cf","d0","d1","d2","d3","d4","d5","d6","d7","d8","d9","da","db","dc","dd","de","df","e0","e1","e2","e3","e4","e5","e6","e7","e8","e9","ea","eb","ec","ed","ee","ef","f0","f1","f2","f3","f4","f5","f6","f7","f8","f9","fa","fb","fc","fd","fe","ff"];var lo=Math.PI/180,Vr=180/Math.PI;function ss(){let i=Math.random()*4294967295|0,t=Math.random()*4294967295|0,e=Math.random()*4294967295|0,n=Math.random()*4294967295|0;return(Ne[i&255]+Ne[i>>8&255]+Ne[i>>16&255]+Ne[i>>24&255]+"-"+Ne[t&255]+Ne[t>>8&255]+"-"+Ne[t>>16&15|64]+Ne[t>>24&255]+"-"+Ne[e&63|128]+Ne[e>>8&255]+"-"+Ne[e>>16&255]+Ne[e>>24&255]+Ne[n&255]+Ne[n>>8&255]+Ne[n>>16&255]+Ne[n>>24&255]).toLowerCase()}function $t(i,t,e){return Math.max(t,Math.min(e,i))}function xh(i,t){return(i%t+t)%t}function co(i,t,e){return(1-e)*i+e*t}function ac(i){return Math.pow(2,Math.floor(Math.log(i)/Math.LN2))}function dA(i){switch(i.constructor){case Uint32Array:return 4294967295;case Uint16Array:return 65535;case Uint8Array:case Uint8ClampedArray:return 255;case Int32Array:return 2147483647;case Int16Array:return 32767;case Int8Array:return 127;default:return}}function yh(i,t){if(t.constructor===Float32Array)return i;let e=dA(t);if(e===void 0)throw new Error("THREE.MathUtils: Invalid component type.");return Math.max(i/e,-1)}function Sh(i,t){if(t.constructor===Float32Array)return i;let e=dA(t);if(e===void 0)throw new Error("THREE.MathUtils: Invalid component type.");return Math.round(i*e)}var yA=class yA{constructor(t=0,e=0){this.x=t,this.y=e}get width(){return this.x}set width(t){this.x=t}get height(){return this.y}set height(t){this.y=t}set(t,e){return this.x=t,this.y=e,this}setScalar(t){return this.x=t,this.y=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;default:throw new Error("THREE.Vector2: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;default:throw new Error("THREE.Vector2: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y)}copy(t){return this.x=t.x,this.y=t.y,this}add(t){return this.x+=t.x,this.y+=t.y,this}addScalar(t){return this.x+=t,this.y+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this}subScalar(t){return this.x-=t,this.y-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this}multiply(t){return this.x*=t.x,this.y*=t.y,this}multiplyScalar(t){return this.x*=t,this.y*=t,this}divide(t){return this.x/=t.x,this.y/=t.y,this}divideScalar(t){return this.multiplyScalar(1/t)}applyMatrix3(t){let e=this.x,n=this.y,s=t.elements;return this.x=s[0]*e+s[3]*n+s[6],this.y=s[1]*e+s[4]*n+s[7],this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this}clamp(t,e){return this.x=$t(this.x,t.x,e.x),this.y=$t(this.y,t.y,e.y),this}clampScalar(t,e){return this.x=$t(this.x,t,e),this.y=$t(this.y,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar($t(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(t){return this.x*t.x+this.y*t.y}cross(t){return this.x*t.y-this.y*t.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let n=this.dot(t)/e;return Math.acos($t(n,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,n=this.y-t.y;return e*e+n*n}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this}equals(t){return t.x===this.x&&t.y===this.y}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this}rotateAround(t,e){let n=Math.cos(e),s=Math.sin(e),r=this.x-t.x,a=this.y-t.y;return this.x=r*n-a*s+t.x,this.y=r*s+a*n+t.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}};yA.prototype.isVector2=!0;var yt=yA,an=class{constructor(t=0,e=0,n=0,s=1){this.isQuaternion=!0,this._x=t,this._y=e,this._z=n,this._w=s}static slerpFlat(t,e,n,s,r,a,o){let A=n[s+0],l=n[s+1],c=n[s+2],u=n[s+3],h=r[a+0],d=r[a+1],m=r[a+2],S=r[a+3];if(u!==S||A!==h||l!==d||c!==m){let f=A*h+l*d+c*m+u*S;f<0&&(h=-h,d=-d,m=-m,S=-S,f=-f);let p=1-o;if(f<.9995){let M=Math.acos(f),E=Math.sin(M);p=Math.sin(p*M)/E,o=Math.sin(o*M)/E,A=A*p+h*o,l=l*p+d*o,c=c*p+m*o,u=u*p+S*o}else{A=A*p+h*o,l=l*p+d*o,c=c*p+m*o,u=u*p+S*o;let M=1/Math.sqrt(A*A+l*l+c*c+u*u);A*=M,l*=M,c*=M,u*=M}}t[e]=A,t[e+1]=l,t[e+2]=c,t[e+3]=u}static multiplyQuaternionsFlat(t,e,n,s,r,a){let o=n[s],A=n[s+1],l=n[s+2],c=n[s+3],u=r[a],h=r[a+1],d=r[a+2],m=r[a+3];return t[e]=o*m+c*u+A*d-l*h,t[e+1]=A*m+c*h+l*u-o*d,t[e+2]=l*m+c*d+o*h-A*u,t[e+3]=c*m-o*u-A*h-l*d,t}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get w(){return this._w}set w(t){this._w=t,this._onChangeCallback()}set(t,e,n,s){return this._x=t,this._y=e,this._z=n,this._w=s,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(t){return this._x=t.x,this._y=t.y,this._z=t.z,this._w=t.w,this._onChangeCallback(),this}setFromEuler(t,e=!0){let n=t._x,s=t._y,r=t._z,a=t._order,o=Math.cos,A=Math.sin,l=o(n/2),c=o(s/2),u=o(r/2),h=A(n/2),d=A(s/2),m=A(r/2);switch(a){case"XYZ":this._x=h*c*u+l*d*m,this._y=l*d*u-h*c*m,this._z=l*c*m+h*d*u,this._w=l*c*u-h*d*m;break;case"YXZ":this._x=h*c*u+l*d*m,this._y=l*d*u-h*c*m,this._z=l*c*m-h*d*u,this._w=l*c*u+h*d*m;break;case"ZXY":this._x=h*c*u-l*d*m,this._y=l*d*u+h*c*m,this._z=l*c*m+h*d*u,this._w=l*c*u-h*d*m;break;case"ZYX":this._x=h*c*u-l*d*m,this._y=l*d*u+h*c*m,this._z=l*c*m-h*d*u,this._w=l*c*u+h*d*m;break;case"YZX":this._x=h*c*u+l*d*m,this._y=l*d*u+h*c*m,this._z=l*c*m-h*d*u,this._w=l*c*u-h*d*m;break;case"XZY":this._x=h*c*u-l*d*m,this._y=l*d*u-h*c*m,this._z=l*c*m+h*d*u,this._w=l*c*u+h*d*m;break;default:Vt("Quaternion: .setFromEuler() encountered an unknown order: "+a)}return e===!0&&this._onChangeCallback(),this}setFromAxisAngle(t,e){let n=e/2,s=Math.sin(n);return this._x=t.x*s,this._y=t.y*s,this._z=t.z*s,this._w=Math.cos(n),this._onChangeCallback(),this}setFromRotationMatrix(t){let e=t.elements,n=e[0],s=e[4],r=e[8],a=e[1],o=e[5],A=e[9],l=e[2],c=e[6],u=e[10],h=n+o+u;if(h>0){let d=.5/Math.sqrt(h+1);this._w=.25/d,this._x=(c-A)*d,this._y=(r-l)*d,this._z=(a-s)*d}else if(n>o&&n>u){let d=2*Math.sqrt(1+n-o-u);this._w=(c-A)/d,this._x=.25*d,this._y=(s+a)/d,this._z=(r+l)/d}else if(o>u){let d=2*Math.sqrt(1+o-n-u);this._w=(r-l)/d,this._x=(s+a)/d,this._y=.25*d,this._z=(A+c)/d}else{let d=2*Math.sqrt(1+u-n-o);this._w=(a-s)/d,this._x=(r+l)/d,this._y=(A+c)/d,this._z=.25*d}return this._onChangeCallback(),this}setFromUnitVectors(t,e){let n=t.dot(e)+1;return n<1e-8?(n=0,Math.abs(t.x)>Math.abs(t.z)?(this._x=-t.y,this._y=t.x,this._z=0,this._w=n):(this._x=0,this._y=-t.z,this._z=t.y,this._w=n)):(this._x=t.y*e.z-t.z*e.y,this._y=t.z*e.x-t.x*e.z,this._z=t.x*e.y-t.y*e.x,this._w=n),this.normalize()}angleTo(t){return 2*Math.acos(Math.abs($t(this.dot(t),-1,1)))}rotateTowards(t,e){let n=this.angleTo(t);if(n===0)return this;let s=Math.min(1,e/n);return this.slerp(t,s),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(t){return this._x*t._x+this._y*t._y+this._z*t._z+this._w*t._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let t=this.length();return t===0?(this._x=0,this._y=0,this._z=0,this._w=1):(t=1/t,this._x=this._x*t,this._y=this._y*t,this._z=this._z*t,this._w=this._w*t),this._onChangeCallback(),this}multiply(t){return this.multiplyQuaternions(this,t)}premultiply(t){return this.multiplyQuaternions(t,this)}multiplyQuaternions(t,e){let n=t._x,s=t._y,r=t._z,a=t._w,o=e._x,A=e._y,l=e._z,c=e._w;return this._x=n*c+a*o+s*l-r*A,this._y=s*c+a*A+r*o-n*l,this._z=r*c+a*l+n*A-s*o,this._w=a*c-n*o-s*A-r*l,this._onChangeCallback(),this}slerp(t,e){let n=t._x,s=t._y,r=t._z,a=t._w,o=this.dot(t);o<0&&(n=-n,s=-s,r=-r,a=-a,o=-o);let A=1-e;if(o<.9995){let l=Math.acos(o),c=Math.sin(l);A=Math.sin(A*l)/c,e=Math.sin(e*l)/c,this._x=this._x*A+n*e,this._y=this._y*A+s*e,this._z=this._z*A+r*e,this._w=this._w*A+a*e,this._onChangeCallback()}else this._x=this._x*A+n*e,this._y=this._y*A+s*e,this._z=this._z*A+r*e,this._w=this._w*A+a*e,this.normalize();return this}slerpQuaternions(t,e,n){return this.copy(t).slerp(e,n)}random(){let t=2*Math.PI*Math.random(),e=2*Math.PI*Math.random(),n=Math.random(),s=Math.sqrt(1-n),r=Math.sqrt(n);return this.set(s*Math.sin(t),s*Math.cos(t),r*Math.sin(e),r*Math.cos(e))}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._w===this._w}fromArray(t,e=0){return this._x=t[e],this._y=t[e+1],this._z=t[e+2],this._w=t[e+3],this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._w,t}fromBufferAttribute(t,e){return this._x=t.getX(e),this._y=t.getY(e),this._z=t.getZ(e),this._w=t.getW(e),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}},SA=class SA{constructor(t=0,e=0,n=0){this.x=t,this.y=e,this.z=n}set(t,e,n){return n===void 0&&(n=this.z),this.x=t,this.y=e,this.z=n,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;default:throw new Error("THREE.Vector3: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw new Error("THREE.Vector3: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this}multiplyVectors(t,e){return this.x=t.x*e.x,this.y=t.y*e.y,this.z=t.z*e.z,this}applyEuler(t){return this.applyQuaternion(JA.setFromEuler(t))}applyAxisAngle(t,e){return this.applyQuaternion(JA.setFromAxisAngle(t,e))}applyMatrix3(t){let e=this.x,n=this.y,s=this.z,r=t.elements;return this.x=r[0]*e+r[3]*n+r[6]*s,this.y=r[1]*e+r[4]*n+r[7]*s,this.z=r[2]*e+r[5]*n+r[8]*s,this}applyNormalMatrix(t){return this.applyMatrix3(t).normalize()}applyMatrix4(t){let e=this.x,n=this.y,s=this.z,r=t.elements,a=1/(r[3]*e+r[7]*n+r[11]*s+r[15]);return this.x=(r[0]*e+r[4]*n+r[8]*s+r[12])*a,this.y=(r[1]*e+r[5]*n+r[9]*s+r[13])*a,this.z=(r[2]*e+r[6]*n+r[10]*s+r[14])*a,this}applyQuaternion(t){let e=this.x,n=this.y,s=this.z,r=t.x,a=t.y,o=t.z,A=t.w,l=2*(a*s-o*n),c=2*(o*e-r*s),u=2*(r*n-a*e);return this.x=e+A*l+a*u-o*c,this.y=n+A*c+o*l-r*u,this.z=s+A*u+r*c-a*l,this}project(t){return this.applyMatrix4(t.matrixWorldInverse).applyMatrix4(t.projectionMatrix)}unproject(t){return this.applyMatrix4(t.projectionMatrixInverse).applyMatrix4(t.matrixWorld)}transformDirection(t){let e=this.x,n=this.y,s=this.z,r=t.elements;return this.x=r[0]*e+r[4]*n+r[8]*s,this.y=r[1]*e+r[5]*n+r[9]*s,this.z=r[2]*e+r[6]*n+r[10]*s,this.normalize()}divide(t){return this.x/=t.x,this.y/=t.y,this.z/=t.z,this}divideScalar(t){return this.multiplyScalar(1/t)}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this}clamp(t,e){return this.x=$t(this.x,t.x,e.x),this.y=$t(this.y,t.y,e.y),this.z=$t(this.z,t.z,e.z),this}clampScalar(t,e){return this.x=$t(this.x,t,e),this.y=$t(this.y,t,e),this.z=$t(this.z,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar($t(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this.z=t.z+(e.z-t.z)*n,this}cross(t){return this.crossVectors(this,t)}crossVectors(t,e){let n=t.x,s=t.y,r=t.z,a=e.x,o=e.y,A=e.z;return this.x=s*A-r*o,this.y=r*a-n*A,this.z=n*o-s*a,this}projectOnVector(t){let e=t.lengthSq();if(e===0)return this.set(0,0,0);let n=t.dot(this)/e;return this.copy(t).multiplyScalar(n)}projectOnPlane(t){return ho.copy(this).projectOnVector(t),this.sub(ho)}reflect(t){return this.sub(ho.copy(t).multiplyScalar(2*this.dot(t)))}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let n=this.dot(t)/e;return Math.acos($t(n,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,n=this.y-t.y,s=this.z-t.z;return e*e+n*n+s*s}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)+Math.abs(this.z-t.z)}setFromSpherical(t){return this.setFromSphericalCoords(t.radius,t.phi,t.theta)}setFromSphericalCoords(t,e,n){let s=Math.sin(e)*t;return this.x=s*Math.sin(n),this.y=Math.cos(e)*t,this.z=s*Math.cos(n),this}setFromCylindrical(t){return this.setFromCylindricalCoords(t.radius,t.theta,t.y)}setFromCylindricalCoords(t,e,n){return this.x=t*Math.sin(e),this.y=n,this.z=t*Math.cos(e),this}setFromMatrixPosition(t){let e=t.elements;return this.x=e[12],this.y=e[13],this.z=e[14],this}setFromMatrixScale(t){let e=this.setFromMatrixColumn(t,0).length(),n=this.setFromMatrixColumn(t,1).length(),s=this.setFromMatrixColumn(t,2).length();return this.x=e,this.y=n,this.z=s,this}setFromMatrixColumn(t,e){return this.fromArray(t.elements,e*4)}setFromMatrix3Column(t,e){return this.fromArray(t.elements,e*3)}setFromEuler(t){return this.x=t._x,this.y=t._y,this.z=t._z,this}setFromColor(t){return this.x=t.r,this.y=t.g,this.z=t.b,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){let t=Math.random()*Math.PI*2,e=Math.random()*2-1,n=Math.sqrt(1-e*e);return this.x=n*Math.cos(t),this.y=e,this.z=n*Math.sin(t),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}};SA.prototype.isVector3=!0;var N=SA,ho=new N,JA=new an,vA=class vA{constructor(t,e,n,s,r,a,o,A,l){this.elements=[1,0,0,0,1,0,0,0,1],t!==void 0&&this.set(t,e,n,s,r,a,o,A,l)}set(t,e,n,s,r,a,o,A,l){let c=this.elements;return c[0]=t,c[1]=s,c[2]=o,c[3]=e,c[4]=r,c[5]=A,c[6]=n,c[7]=a,c[8]=l,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(t){let e=this.elements,n=t.elements;return e[0]=n[0],e[1]=n[1],e[2]=n[2],e[3]=n[3],e[4]=n[4],e[5]=n[5],e[6]=n[6],e[7]=n[7],e[8]=n[8],this}extractBasis(t,e,n){return t.setFromMatrix3Column(this,0),e.setFromMatrix3Column(this,1),n.setFromMatrix3Column(this,2),this}setFromMatrix4(t){let e=t.elements;return this.set(e[0],e[4],e[8],e[1],e[5],e[9],e[2],e[6],e[10]),this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let n=t.elements,s=e.elements,r=this.elements,a=n[0],o=n[3],A=n[6],l=n[1],c=n[4],u=n[7],h=n[2],d=n[5],m=n[8],S=s[0],f=s[3],p=s[6],M=s[1],E=s[4],v=s[7],R=s[2],T=s[5],g=s[8];return r[0]=a*S+o*M+A*R,r[3]=a*f+o*E+A*T,r[6]=a*p+o*v+A*g,r[1]=l*S+c*M+u*R,r[4]=l*f+c*E+u*T,r[7]=l*p+c*v+u*g,r[2]=h*S+d*M+m*R,r[5]=h*f+d*E+m*T,r[8]=h*p+d*v+m*g,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[3]*=t,e[6]*=t,e[1]*=t,e[4]*=t,e[7]*=t,e[2]*=t,e[5]*=t,e[8]*=t,this}determinant(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],c=t[8];return e*a*c-e*o*l-n*r*c+n*o*A+s*r*l-s*a*A}invert(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],c=t[8],u=c*a-o*l,h=o*A-c*r,d=l*r-a*A,m=e*u+n*h+s*d;if(m===0)return this.set(0,0,0,0,0,0,0,0,0);let S=1/m;return t[0]=u*S,t[1]=(s*l-c*n)*S,t[2]=(o*n-s*a)*S,t[3]=h*S,t[4]=(c*e-s*A)*S,t[5]=(s*r-o*e)*S,t[6]=d*S,t[7]=(n*A-l*e)*S,t[8]=(a*e-n*r)*S,this}transpose(){let t,e=this.elements;return t=e[1],e[1]=e[3],e[3]=t,t=e[2],e[2]=e[6],e[6]=t,t=e[5],e[5]=e[7],e[7]=t,this}getNormalMatrix(t){return this.setFromMatrix4(t).invert().transpose()}transposeIntoArray(t){let e=this.elements;return t[0]=e[0],t[1]=e[3],t[2]=e[6],t[3]=e[1],t[4]=e[4],t[5]=e[7],t[6]=e[2],t[7]=e[5],t[8]=e[8],this}setUvTransform(t,e,n,s,r,a,o){let A=Math.cos(r),l=Math.sin(r);return this.set(n*A,n*l,-n*(A*a+l*o)+a+t,-s*l,s*A,-s*(-l*a+A*o)+o+e,0,0,1),this}scale(t,e){return ys("Matrix3: .scale() is deprecated. Use .makeScale() instead."),this.premultiply(uo.makeScale(t,e)),this}rotate(t){return ys("Matrix3: .rotate() is deprecated. Use .makeRotation() instead."),this.premultiply(uo.makeRotation(-t)),this}translate(t,e){return ys("Matrix3: .translate() is deprecated. Use .makeTranslation() instead."),this.premultiply(uo.makeTranslation(t,e)),this}makeTranslation(t,e){return t.isVector2?this.set(1,0,t.x,0,1,t.y,0,0,1):this.set(1,0,t,0,1,e,0,0,1),this}makeRotation(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,-n,0,n,e,0,0,0,1),this}makeScale(t,e){return this.set(t,0,0,0,e,0,0,0,1),this}equals(t){let e=this.elements,n=t.elements;for(let s=0;s<9;s++)if(e[s]!==n[s])return!1;return!0}fromArray(t,e=0){for(let n=0;n<9;n++)this.elements[n]=t[n+e];return this}toArray(t=[],e=0){let n=this.elements;return t[e]=n[0],t[e+1]=n[1],t[e+2]=n[2],t[e+3]=n[3],t[e+4]=n[4],t[e+5]=n[5],t[e+6]=n[6],t[e+7]=n[7],t[e+8]=n[8],t}clone(){return new this.constructor().fromArray(this.elements)}};vA.prototype.isMatrix3=!0;var Yt=vA,uo=new Yt,KA=new Yt().set(.4123908,.3575843,.1804808,.212639,.7151687,.0721923,.0193308,.1191948,.9505322),QA=new Yt().set(3.2409699,-1.5373832,-.4986108,-.9692436,1.8759675,.0415551,.0556301,-.203977,1.0569715);function vh(){let i={enabled:!0,workingColorSpace:_s,spaces:{},convert:function(s,r,a){return this.enabled===!1||r===a||!r||!a||(this.spaces[r].transfer===re&&(s.r=Pn(s.r),s.g=Pn(s.g),s.b=Pn(s.b)),this.spaces[r].primaries!==this.spaces[a].primaries&&(s.applyMatrix3(this.spaces[r].toXYZ),s.applyMatrix3(this.spaces[a].fromXYZ)),this.spaces[a].transfer===re&&(s.r=Gi(s.r),s.g=Gi(s.g),s.b=Gi(s.b))),s},workingToColorSpace:function(s,r){return this.convert(s,this.workingColorSpace,r)},colorSpaceToWorking:function(s,r){return this.convert(s,r,this.workingColorSpace)},getPrimaries:function(s){return this.spaces[s].primaries},getTransfer:function(s){return s===Sn?bs:this.spaces[s].transfer},getToneMappingMode:function(s){return this.spaces[s].outputColorSpaceConfig.toneMappingMode||"standard"},getLuminanceCoefficients:function(s,r=this.workingColorSpace){return s.fromArray(this.spaces[r].luminanceCoefficients)},define:function(s){Object.assign(this.spaces,s)},_getMatrix:function(s,r,a){return s.copy(this.spaces[a].fromXYZ).multiply(this.spaces[r].toXYZ)},_getDrawingBufferColorSpace:function(s){return this.spaces[s].outputColorSpaceConfig.drawingBufferColorSpace},_getUnpackColorSpace:function(s=this.workingColorSpace){return this.spaces[s].workingColorSpaceConfig.unpackColorSpace}},t=[.64,.33,.3,.6,.15,.06],e=[.2126,.7152,.0722],n=[.3127,.329];return i.define({[_s]:{primaries:t,whitePoint:n,transfer:bs,toXYZ:KA,fromXYZ:QA,luminanceCoefficients:e,workingColorSpaceConfig:{unpackColorSpace:ke},outputColorSpaceConfig:{drawingBufferColorSpace:ke}},[ke]:{primaries:t,whitePoint:n,transfer:re,toXYZ:KA,fromXYZ:QA,luminanceCoefficients:e,outputColorSpaceConfig:{drawingBufferColorSpace:ke}}}),i}var ne=vh();function Pn(i){return i<.04045?i*.0773993808:Math.pow(i*.9478672986+.0521327014,2.4)}function Gi(i){return i<.0031308?i*12.92:1.055*Math.pow(i,.41666)-.055}var Ti,zr=class{static getDataURL(t,e="image/png"){if(/^data:/i.test(t.src)||typeof HTMLCanvasElement>"u")return t.src;let n;if(t instanceof HTMLCanvasElement)n=t;else{Ti===void 0&&(Ti=Ts("canvas")),Ti.width=t.width,Ti.height=t.height;let s=Ti.getContext("2d");t instanceof ImageData?s.putImageData(t,0,0):s.drawImage(t,0,0,t.width,t.height),n=Ti}return n.toDataURL(e)}static sRGBToLinear(t){if(typeof HTMLImageElement<"u"&&t instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&t instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&t instanceof ImageBitmap){let e=Ts("canvas");e.width=t.width,e.height=t.height;let n=e.getContext("2d");n.drawImage(t,0,0,t.width,t.height);let s=n.getImageData(0,0,t.width,t.height),r=s.data;for(let a=0;a<r.length;a++)r[a]=Pn(r[a]/255)*255;return n.putImageData(s,0,0),e}else if(t.data){let e=t.data.slice(0);for(let n=0;n<e.length;n++)e instanceof Uint8Array||e instanceof Uint8ClampedArray?e[n]=Math.floor(Pn(e[n]/255)*255):e[n]=Pn(e[n]);return{data:e,width:t.width,height:t.height}}else return Vt("ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied."),t}},Mh=0,Hi=class{constructor(t=null){this.isTextureSource=!0,Object.defineProperty(this,"id",{value:Mh++}),this.uuid=ss(),this.data=t,this.dataReady=!0,this.version=0}getSize(t){let e=this.data;return typeof HTMLVideoElement<"u"&&e instanceof HTMLVideoElement?t.set(e.videoWidth,e.videoHeight,0):typeof VideoFrame<"u"&&e instanceof VideoFrame?t.set(e.displayWidth,e.displayHeight,0):e!==null?t.set(e.width||0,e.height||0,e.depth||0):t.set(0,0,0),t}set needsUpdate(t){t===!0&&this.version++}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.images[this.uuid]!==void 0)return t.images[this.uuid];let n={uuid:this.uuid,url:""},s=this.data;if(s!==null){let r;if(Array.isArray(s)){r=[];for(let a=0,o=s.length;a<o;a++)s[a].isDataTexture?r.push(fo(s[a].image)):r.push(fo(s[a]))}else r=fo(s);n.url=r}return e||(t.images[this.uuid]=n),n}};function fo(i){return typeof HTMLImageElement<"u"&&i instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&i instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&i instanceof ImageBitmap?zr.getDataURL(i):i.data?{data:Array.from(i.data),width:i.width,height:i.height,type:i.data.constructor.name}:(Vt("Texture: Unable to serialize Texture."),{})}var _h=0,po=new N,Ve=class i extends bn{constructor(t=i.DEFAULT_IMAGE,e=i.DEFAULT_MAPPING,n=_n,s=_n,r=Ie,a=$e,o=en,A=He,l=i.DEFAULT_ANISOTROPY,c=Sn){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:_h++}),this.uuid=ss(),this.name="",this.source=new Hi(t),this.mipmaps=[],this.mapping=e,this.channel=0,this.wrapS=n,this.wrapT=s,this.magFilter=r,this.minFilter=a,this.anisotropy=l,this.format=o,this.internalFormat=null,this.type=A,this.offset=new yt(0,0),this.repeat=new yt(1,1),this.center=new yt(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new Yt,this.generateMipmaps=!0,this.mipmapsAutoUpdate=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,this.colorSpace=c,this.userData={},this.updateRanges=[],this.version=0,this.onUpdate=null,this.renderTarget=null,this.isRenderTargetTexture=!1,this.isArrayTexture=!!(t&&t.depth&&t.depth>1),this.pmremVersion=0,this.isPMREMTexture=!1,this.normalized=!1}get width(){return this.source.getSize(po).x}get height(){return this.source.getSize(po).y}get depth(){return this.source.getSize(po).z}get image(){return this.source.data}set image(t){this.source.data=t}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}addUpdateRange(t,e){this.updateRanges.push({start:t,count:e})}clearUpdateRanges(){this.updateRanges.length=0}clone(){return new this.constructor().copy(this)}copy(t){return this.name=t.name,this.source=t.source,this.mipmaps=t.mipmaps.slice(0),this.mapping=t.mapping,this.channel=t.channel,this.wrapS=t.wrapS,this.wrapT=t.wrapT,this.magFilter=t.magFilter,this.minFilter=t.minFilter,this.anisotropy=t.anisotropy,this.format=t.format,this.internalFormat=t.internalFormat,this.type=t.type,this.normalized=t.normalized,this.offset.copy(t.offset),this.repeat.copy(t.repeat),this.center.copy(t.center),this.rotation=t.rotation,this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrix.copy(t.matrix),this.generateMipmaps=t.generateMipmaps,this.mipmapsAutoUpdate=t.mipmapsAutoUpdate,this.premultiplyAlpha=t.premultiplyAlpha,this.flipY=t.flipY,this.unpackAlignment=t.unpackAlignment,this.colorSpace=t.colorSpace,this.renderTarget=t.renderTarget,this.isRenderTargetTexture=t.isRenderTargetTexture,this.isPMREMTexture=t.isPMREMTexture,this.isArrayTexture=t.isArrayTexture,this.userData=JSON.parse(JSON.stringify(t.userData)),this.needsUpdate=!0,this}setValues(t){for(let e in t){let n=t[e];if(n===void 0){Vt(`Texture.setValues(): parameter '${e}' has value of undefined.`);continue}let s=this[e];if(s===void 0){Vt(`Texture.setValues(): property '${e}' does not exist.`);continue}s&&n&&s.isVector2&&n.isVector2||s&&n&&s.isVector3&&n.isVector3||s&&n&&s.isMatrix3&&n.isMatrix3?s.copy(n):this[e]=n}}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.textures[this.uuid]!==void 0)return t.textures[this.uuid];let n={metadata:{version:4.7,type:"Texture",generator:"Texture.toJSON"},uuid:this.uuid,name:this.name,image:this.source.toJSON(t).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,normalized:this.normalized,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,mipmapsAutoUpdate:this.mipmapsAutoUpdate,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(n.userData=this.userData),e||(t.textures[this.uuid]=n),n}dispose(){this.dispatchEvent({type:"dispose"})}transformUv(t){if(this.mapping!==nA)return t;if(t.applyMatrix3(this.matrix),t.x<0||t.x>1)switch(this.wrapS){case zi:t.x=t.x-Math.floor(t.x);break;case _n:t.x=t.x<0?0:1;break;case kr:Math.abs(Math.floor(t.x)%2)===1?t.x=Math.ceil(t.x)-t.x:t.x=t.x-Math.floor(t.x);break}if(t.y<0||t.y>1)switch(this.wrapT){case zi:t.y=t.y-Math.floor(t.y);break;case _n:t.y=t.y<0?0:1;break;case kr:Math.abs(Math.floor(t.y)%2)===1?t.y=Math.ceil(t.y)-t.y:t.y=t.y-Math.floor(t.y);break}return this.flipY&&(t.y=1-t.y),t}set needsUpdate(t){t===!0&&(this.version++,this.source.needsUpdate=!0)}set needsPMREMUpdate(t){t===!0&&this.pmremVersion++}};Ve.DEFAULT_IMAGE=null;Ve.DEFAULT_MAPPING=nA;Ve.DEFAULT_ANISOTROPY=1;var MA=class MA{constructor(t=0,e=0,n=0,s=1){this.x=t,this.y=e,this.z=n,this.w=s}get width(){return this.z}set width(t){this.z=t}get height(){return this.w}set height(t){this.w=t}set(t,e,n,s){return this.x=t,this.y=e,this.z=n,this.w=s,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this.w=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setW(t){return this.w=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;case 3:this.w=e;break;default:throw new Error("THREE.Vector4: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw new Error("THREE.Vector4: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this.w=t.w!==void 0?t.w:1,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this.w+=t.w,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this.w+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this.w=t.w+e.w,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this.w+=t.w*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this.w-=t.w,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this.w-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this.w=t.w-e.w,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this.w*=t.w,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this.w*=t,this}applyMatrix4(t){let e=this.x,n=this.y,s=this.z,r=this.w,a=t.elements;return this.x=a[0]*e+a[4]*n+a[8]*s+a[12]*r,this.y=a[1]*e+a[5]*n+a[9]*s+a[13]*r,this.z=a[2]*e+a[6]*n+a[10]*s+a[14]*r,this.w=a[3]*e+a[7]*n+a[11]*s+a[15]*r,this}divide(t){return this.x/=t.x,this.y/=t.y,this.z/=t.z,this.w/=t.w,this}divideScalar(t){return this.multiplyScalar(1/t)}setAxisAngleFromQuaternion(t){this.w=2*Math.acos(t.w);let e=Math.sqrt(1-t.w*t.w);return e<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=t.x/e,this.y=t.y/e,this.z=t.z/e),this}setAxisAngleFromRotationMatrix(t){let e,n,s,r,A=t.elements,l=A[0],c=A[4],u=A[8],h=A[1],d=A[5],m=A[9],S=A[2],f=A[6],p=A[10];if(Math.abs(c-h)<.01&&Math.abs(u-S)<.01&&Math.abs(m-f)<.01){if(Math.abs(c+h)<.1&&Math.abs(u+S)<.1&&Math.abs(m+f)<.1&&Math.abs(l+d+p-3)<.1)return this.set(1,0,0,0),this;e=Math.PI;let E=(l+1)/2,v=(d+1)/2,R=(p+1)/2,T=(c+h)/4,g=(u+S)/4,_=(m+f)/4;return E>v&&E>R?E<.01?(n=0,s=.707106781,r=.707106781):(n=Math.sqrt(E),s=T/n,r=g/n):v>R?v<.01?(n=.707106781,s=0,r=.707106781):(s=Math.sqrt(v),n=T/s,r=_/s):R<.01?(n=.707106781,s=.707106781,r=0):(r=Math.sqrt(R),n=g/r,s=_/r),this.set(n,s,r,e),this}let M=Math.sqrt((f-m)*(f-m)+(u-S)*(u-S)+(h-c)*(h-c));return Math.abs(M)<.001&&(M=1),this.x=(f-m)/M,this.y=(u-S)/M,this.z=(h-c)/M,this.w=Math.acos((l+d+p-1)/2),this}setFromMatrixPosition(t){let e=t.elements;return this.x=e[12],this.y=e[13],this.z=e[14],this.w=e[15],this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this.w=Math.min(this.w,t.w),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this.w=Math.max(this.w,t.w),this}clamp(t,e){return this.x=$t(this.x,t.x,e.x),this.y=$t(this.y,t.y,e.y),this.z=$t(this.z,t.z,e.z),this.w=$t(this.w,t.w,e.w),this}clampScalar(t,e){return this.x=$t(this.x,t,e),this.y=$t(this.y,t,e),this.z=$t(this.z,t,e),this.w=$t(this.w,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar($t(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z+this.w*t.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this.w+=(t.w-this.w)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this.z=t.z+(e.z-t.z)*n,this.w=t.w+(e.w-t.w)*n,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z&&t.w===this.w}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this.w=t[e+3],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t[e+3]=this.w,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this.w=t.getW(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}};MA.prototype.isVector4=!0;var fe=MA,Wr=class extends bn{constructor(t=1,e=1,n={}){super(),n=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:Ie,depthBuffer:!0,stencilBuffer:!1,resolveColorBuffer:!0,resolveDepthBuffer:!0,resolveStencilBuffer:!0,storeMultisampledColorBuffer:!0,storeMultisampledDepthBuffer:!0,storeMultisampledStencilBuffer:!0,depthTexture:null,samples:0,count:1,depth:1,multiview:!1,useArrayDepthTexture:!1},n),this.isRenderTarget=!0,this.width=t,this.height=e,this.depth=n.depth,this.scissor=new fe(0,0,t,e),this.scissorTest=!1,this.viewport=new fe(0,0,t,e),this.textures=[];let s=n.count;for(let r=0;r<s;r++)this.textures[r]=new Ve({width:t,height:e,depth:n.depth}),this.textures[r].isRenderTargetTexture=!0,this.textures[r].renderTarget=this;this._setTextureOptions(n),this.depthBuffer=n.depthBuffer,this.stencilBuffer=n.stencilBuffer,this.resolveColorBuffer=n.resolveColorBuffer,this.resolveDepthBuffer=n.resolveDepthBuffer,this.resolveStencilBuffer=n.resolveStencilBuffer,this.storeMultisampledColorBuffer=n.storeMultisampledColorBuffer,this.storeMultisampledDepthBuffer=n.storeMultisampledDepthBuffer,this.storeMultisampledStencilBuffer=n.storeMultisampledStencilBuffer,this._depthTexture=null,this.depthTexture=n.depthTexture,this.samples=n.samples,this.multiview=n.multiview,this.useArrayDepthTexture=n.useArrayDepthTexture}_setTextureOptions(t={}){let e={minFilter:Ie,generateMipmaps:!1,flipY:!1,internalFormat:null};t.mapping!==void 0&&(e.mapping=t.mapping),t.wrapS!==void 0&&(e.wrapS=t.wrapS),t.wrapT!==void 0&&(e.wrapT=t.wrapT),t.wrapR!==void 0&&(e.wrapR=t.wrapR),t.magFilter!==void 0&&(e.magFilter=t.magFilter),t.minFilter!==void 0&&(e.minFilter=t.minFilter),t.format!==void 0&&(e.format=t.format),t.type!==void 0&&(e.type=t.type),t.anisotropy!==void 0&&(e.anisotropy=t.anisotropy),t.colorSpace!==void 0&&(e.colorSpace=t.colorSpace),t.flipY!==void 0&&(e.flipY=t.flipY),t.generateMipmaps!==void 0&&(e.generateMipmaps=t.generateMipmaps),t.mipmapsAutoUpdate!==void 0&&(e.mipmapsAutoUpdate=t.mipmapsAutoUpdate),t.internalFormat!==void 0&&(e.internalFormat=t.internalFormat);for(let n=0;n<this.textures.length;n++)this.textures[n].setValues(e)}get texture(){return this.textures[0]}set texture(t){this.textures[0]=t}set depthTexture(t){this._depthTexture!==null&&this._depthTexture.renderTarget===this&&(this._depthTexture.renderTarget=null),t!==null&&t.renderTarget===null&&(t.renderTarget=this),this._depthTexture=t}get depthTexture(){return this._depthTexture}setSize(t,e,n=1){if(this.width!==t||this.height!==e||this.depth!==n){this.width=t,this.height=e,this.depth=n;for(let s=0,r=this.textures.length;s<r;s++)this.textures[s].image.width=t,this.textures[s].image.height=e,this.textures[s].image.depth=n,this.textures[s].isData3DTexture!==!0&&(this.textures[s].isArrayTexture=this.textures[s].image.depth>1);this.dispose()}this.viewport.set(0,0,t,e),this.scissor.set(0,0,t,e)}clone(){return new this.constructor().copy(this)}copy(t){this.width=t.width,this.height=t.height,this.depth=t.depth,this.scissor.copy(t.scissor),this.scissorTest=t.scissorTest,this.viewport.copy(t.viewport),this.textures.length=0;for(let e=0,n=t.textures.length;e<n;e++){this.textures[e]=t.textures[e].clone(),this.textures[e].isRenderTargetTexture=!0,this.textures[e].renderTarget=this;let s=Object.assign({},t.textures[e].image);this.textures[e].source=new Hi(s)}if(this.depthBuffer=t.depthBuffer,this.stencilBuffer=t.stencilBuffer,this.resolveColorBuffer=t.resolveColorBuffer,this.resolveDepthBuffer=t.resolveDepthBuffer,this.resolveStencilBuffer=t.resolveStencilBuffer,this.storeMultisampledColorBuffer=t.storeMultisampledColorBuffer,this.storeMultisampledDepthBuffer=t.storeMultisampledDepthBuffer,this.storeMultisampledStencilBuffer=t.storeMultisampledStencilBuffer,t.depthTexture!==null)if(t.depthTexture.renderTarget===t){let e=t.depthTexture.clone();e.renderTarget=null,this.depthTexture=e}else this.depthTexture=t.depthTexture;else this.depthTexture=null;return this.samples=t.samples,this.multiview=t.multiview,this.useArrayDepthTexture=t.useArrayDepthTexture,this}dispose(){this.dispatchEvent({type:"dispose"})}},ze=class extends Wr{constructor(t=1,e=1,n={}){super(t,e,n),this.isWebGLRenderTarget=!0}},ws=class extends Ve{constructor(t=null,e=1,n=1,s=1){super(null),this.isDataArrayTexture=!0,this.image={data:t,width:e,height:n,depth:s},this.magFilter=Re,this.minFilter=Re,this.wrapR=_n,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1,this.layerUpdates=new Set}copy(t){return super.copy(t),this.wrapR=t.wrapR,this}addLayerUpdate(t){this.layerUpdates.add(t)}clearLayerUpdates(){this.layerUpdates.clear()}};var Hr=class extends Ve{constructor(t=null,e=1,n=1,s=1){super(null),this.isData3DTexture=!0,this.image={data:t,width:e,height:n,depth:s},this.magFilter=Re,this.minFilter=Re,this.wrapR=_n,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}copy(t){return super.copy(t),this.wrapR=t.wrapR,this}};var da=class da{constructor(t,e,n,s,r,a,o,A,l,c,u,h,d,m,S,f){this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],t!==void 0&&this.set(t,e,n,s,r,a,o,A,l,c,u,h,d,m,S,f)}set(t,e,n,s,r,a,o,A,l,c,u,h,d,m,S,f){let p=this.elements;return p[0]=t,p[4]=e,p[8]=n,p[12]=s,p[1]=r,p[5]=a,p[9]=o,p[13]=A,p[2]=l,p[6]=c,p[10]=u,p[14]=h,p[3]=d,p[7]=m,p[11]=S,p[15]=f,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new da().fromArray(this.elements)}copy(t){let e=this.elements,n=t.elements;return e[0]=n[0],e[1]=n[1],e[2]=n[2],e[3]=n[3],e[4]=n[4],e[5]=n[5],e[6]=n[6],e[7]=n[7],e[8]=n[8],e[9]=n[9],e[10]=n[10],e[11]=n[11],e[12]=n[12],e[13]=n[13],e[14]=n[14],e[15]=n[15],this}copyPosition(t){let e=this.elements,n=t.elements;return e[12]=n[12],e[13]=n[13],e[14]=n[14],this}setFromMatrix3(t){let e=t.elements;return this.set(e[0],e[3],e[6],0,e[1],e[4],e[7],0,e[2],e[5],e[8],0,0,0,0,1),this}extractBasis(t,e,n){return this.determinantAffine()===0?(t.set(1,0,0),e.set(0,1,0),n.set(0,0,1),this):(t.setFromMatrixColumn(this,0),e.setFromMatrixColumn(this,1),n.setFromMatrixColumn(this,2),this)}makeBasis(t,e,n){return this.set(t.x,e.x,n.x,0,t.y,e.y,n.y,0,t.z,e.z,n.z,0,0,0,0,1),this}extractRotation(t){if(t.determinantAffine()===0)return this.identity();let e=this.elements,n=t.elements,s=1/wi.setFromMatrixColumn(t,0).length(),r=1/wi.setFromMatrixColumn(t,1).length(),a=1/wi.setFromMatrixColumn(t,2).length();return e[0]=n[0]*s,e[1]=n[1]*s,e[2]=n[2]*s,e[3]=0,e[4]=n[4]*r,e[5]=n[5]*r,e[6]=n[6]*r,e[7]=0,e[8]=n[8]*a,e[9]=n[9]*a,e[10]=n[10]*a,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromEuler(t){let e=this.elements,n=t.x,s=t.y,r=t.z,a=Math.cos(n),o=Math.sin(n),A=Math.cos(s),l=Math.sin(s),c=Math.cos(r),u=Math.sin(r);if(t.order==="XYZ"){let h=a*c,d=a*u,m=o*c,S=o*u;e[0]=A*c,e[4]=-A*u,e[8]=l,e[1]=d+m*l,e[5]=h-S*l,e[9]=-o*A,e[2]=S-h*l,e[6]=m+d*l,e[10]=a*A}else if(t.order==="YXZ"){let h=A*c,d=A*u,m=l*c,S=l*u;e[0]=h+S*o,e[4]=m*o-d,e[8]=a*l,e[1]=a*u,e[5]=a*c,e[9]=-o,e[2]=d*o-m,e[6]=S+h*o,e[10]=a*A}else if(t.order==="ZXY"){let h=A*c,d=A*u,m=l*c,S=l*u;e[0]=h-S*o,e[4]=-a*u,e[8]=m+d*o,e[1]=d+m*o,e[5]=a*c,e[9]=S-h*o,e[2]=-a*l,e[6]=o,e[10]=a*A}else if(t.order==="ZYX"){let h=a*c,d=a*u,m=o*c,S=o*u;e[0]=A*c,e[4]=m*l-d,e[8]=h*l+S,e[1]=A*u,e[5]=S*l+h,e[9]=d*l-m,e[2]=-l,e[6]=o*A,e[10]=a*A}else if(t.order==="YZX"){let h=a*A,d=a*l,m=o*A,S=o*l;e[0]=A*c,e[4]=S-h*u,e[8]=m*u+d,e[1]=u,e[5]=a*c,e[9]=-o*c,e[2]=-l*c,e[6]=d*u+m,e[10]=h-S*u}else if(t.order==="XZY"){let h=a*A,d=a*l,m=o*A,S=o*l;e[0]=A*c,e[4]=-u,e[8]=l*c,e[1]=h*u+S,e[5]=a*c,e[9]=d*u-m,e[2]=m*u-d,e[6]=o*c,e[10]=S*u+h}return e[3]=0,e[7]=0,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromQuaternion(t){return this.compose(bh,t,Eh)}lookAt(t,e,n){let s=this.elements;return Ze.subVectors(t,e),Ze.lengthSq()===0&&(Ze.z=1),Ze.normalize(),Xn.crossVectors(n,Ze),Xn.lengthSq()===0&&(Math.abs(n.z)===1?Ze.x+=1e-4:Ze.z+=1e-4,Ze.normalize(),Xn.crossVectors(n,Ze)),Xn.normalize(),or.crossVectors(Ze,Xn),s[0]=Xn.x,s[4]=or.x,s[8]=Ze.x,s[1]=Xn.y,s[5]=or.y,s[9]=Ze.y,s[2]=Xn.z,s[6]=or.z,s[10]=Ze.z,this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let n=t.elements,s=e.elements,r=this.elements,a=n[0],o=n[4],A=n[8],l=n[12],c=n[1],u=n[5],h=n[9],d=n[13],m=n[2],S=n[6],f=n[10],p=n[14],M=n[3],E=n[7],v=n[11],R=n[15],T=s[0],g=s[4],_=s[8],D=s[12],w=s[1],U=s[5],O=s[9],z=s[13],I=s[2],G=s[6],q=s[10],V=s[14],nt=s[3],H=s[7],tt=s[11],et=s[15];return r[0]=a*T+o*w+A*I+l*nt,r[4]=a*g+o*U+A*G+l*H,r[8]=a*_+o*O+A*q+l*tt,r[12]=a*D+o*z+A*V+l*et,r[1]=c*T+u*w+h*I+d*nt,r[5]=c*g+u*U+h*G+d*H,r[9]=c*_+u*O+h*q+d*tt,r[13]=c*D+u*z+h*V+d*et,r[2]=m*T+S*w+f*I+p*nt,r[6]=m*g+S*U+f*G+p*H,r[10]=m*_+S*O+f*q+p*tt,r[14]=m*D+S*z+f*V+p*et,r[3]=M*T+E*w+v*I+R*nt,r[7]=M*g+E*U+v*G+R*H,r[11]=M*_+E*O+v*q+R*tt,r[15]=M*D+E*z+v*V+R*et,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[4]*=t,e[8]*=t,e[12]*=t,e[1]*=t,e[5]*=t,e[9]*=t,e[13]*=t,e[2]*=t,e[6]*=t,e[10]*=t,e[14]*=t,e[3]*=t,e[7]*=t,e[11]*=t,e[15]*=t,this}determinant(){let t=this.elements,e=t[0],n=t[4],s=t[8],r=t[12],a=t[1],o=t[5],A=t[9],l=t[13],c=t[2],u=t[6],h=t[10],d=t[14],m=t[3],S=t[7],f=t[11],p=t[15],M=A*d-l*h,E=o*d-l*u,v=o*h-A*u,R=a*d-l*c,T=a*h-A*c,g=a*u-o*c;return e*(S*M-f*E+p*v)-n*(m*M-f*R+p*T)+s*(m*E-S*R+p*g)-r*(m*v-S*T+f*g)}determinantAffine(){let t=this.elements,e=t[0],n=t[4],s=t[8],r=t[1],a=t[5],o=t[9],A=t[2],l=t[6],c=t[10];return e*(a*c-o*l)-n*(r*c-o*A)+s*(r*l-a*A)}transpose(){let t=this.elements,e;return e=t[1],t[1]=t[4],t[4]=e,e=t[2],t[2]=t[8],t[8]=e,e=t[6],t[6]=t[9],t[9]=e,e=t[3],t[3]=t[12],t[12]=e,e=t[7],t[7]=t[13],t[13]=e,e=t[11],t[11]=t[14],t[14]=e,this}setPosition(t,e,n){let s=this.elements;return t.isVector3?(s[12]=t.x,s[13]=t.y,s[14]=t.z):(s[12]=t,s[13]=e,s[14]=n),this}invert(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],c=t[8],u=t[9],h=t[10],d=t[11],m=t[12],S=t[13],f=t[14],p=t[15],M=e*o-n*a,E=e*A-s*a,v=e*l-r*a,R=n*A-s*o,T=n*l-r*o,g=s*l-r*A,_=c*S-u*m,D=c*f-h*m,w=c*p-d*m,U=u*f-h*S,O=u*p-d*S,z=h*p-d*f,I=M*z-E*O+v*U+R*w-T*D+g*_;if(I===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);let G=1/I;return t[0]=(o*z-A*O+l*U)*G,t[1]=(s*O-n*z-r*U)*G,t[2]=(S*g-f*T+p*R)*G,t[3]=(h*T-u*g-d*R)*G,t[4]=(A*w-a*z-l*D)*G,t[5]=(e*z-s*w+r*D)*G,t[6]=(f*v-m*g-p*E)*G,t[7]=(c*g-h*v+d*E)*G,t[8]=(a*O-o*w+l*_)*G,t[9]=(n*w-e*O-r*_)*G,t[10]=(m*T-S*v+p*M)*G,t[11]=(u*v-c*T-d*M)*G,t[12]=(o*D-a*U-A*_)*G,t[13]=(e*U-n*D+s*_)*G,t[14]=(S*E-m*R-f*M)*G,t[15]=(c*R-u*E+h*M)*G,this}scale(t){let e=this.elements,n=t.x,s=t.y,r=t.z;return e[0]*=n,e[4]*=s,e[8]*=r,e[1]*=n,e[5]*=s,e[9]*=r,e[2]*=n,e[6]*=s,e[10]*=r,e[3]*=n,e[7]*=s,e[11]*=r,this}getMaxScaleOnAxis(){let t=this.elements,e=t[0]*t[0]+t[1]*t[1]+t[2]*t[2],n=t[4]*t[4]+t[5]*t[5]+t[6]*t[6],s=t[8]*t[8]+t[9]*t[9]+t[10]*t[10];return Math.sqrt(Math.max(e,n,s))}makeTranslation(t,e,n){return t.isVector3?this.set(1,0,0,t.x,0,1,0,t.y,0,0,1,t.z,0,0,0,1):this.set(1,0,0,t,0,1,0,e,0,0,1,n,0,0,0,1),this}makeRotationX(t){let e=Math.cos(t),n=Math.sin(t);return this.set(1,0,0,0,0,e,-n,0,0,n,e,0,0,0,0,1),this}makeRotationY(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,0,n,0,0,1,0,0,-n,0,e,0,0,0,0,1),this}makeRotationZ(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,-n,0,0,n,e,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(t,e){let n=Math.cos(e),s=Math.sin(e),r=1-n,a=t.x,o=t.y,A=t.z,l=r*a,c=r*o;return this.set(l*a+n,l*o-s*A,l*A+s*o,0,l*o+s*A,c*o+n,c*A-s*a,0,l*A-s*o,c*A+s*a,r*A*A+n,0,0,0,0,1),this}makeScale(t,e,n){return this.set(t,0,0,0,0,e,0,0,0,0,n,0,0,0,0,1),this}makeShear(t,e,n,s,r,a){return this.set(1,n,r,0,t,1,a,0,e,s,1,0,0,0,0,1),this}compose(t,e,n){let s=this.elements,r=e._x,a=e._y,o=e._z,A=e._w,l=r+r,c=a+a,u=o+o,h=r*l,d=r*c,m=r*u,S=a*c,f=a*u,p=o*u,M=A*l,E=A*c,v=A*u,R=n.x,T=n.y,g=n.z;return s[0]=(1-(S+p))*R,s[1]=(d+v)*R,s[2]=(m-E)*R,s[3]=0,s[4]=(d-v)*T,s[5]=(1-(h+p))*T,s[6]=(f+M)*T,s[7]=0,s[8]=(m+E)*g,s[9]=(f-M)*g,s[10]=(1-(h+S))*g,s[11]=0,s[12]=t.x,s[13]=t.y,s[14]=t.z,s[15]=1,this}decompose(t,e,n){let s=this.elements;t.x=s[12],t.y=s[13],t.z=s[14];let r=this.determinantAffine();if(r===0)return n.set(1,1,1),e.identity(),this;let a=wi.set(s[0],s[1],s[2]).length(),o=wi.set(s[4],s[5],s[6]).length(),A=wi.set(s[8],s[9],s[10]).length();r<0&&(a=-a),un.copy(this);let l=1/a,c=1/o,u=1/A;return un.elements[0]*=l,un.elements[1]*=l,un.elements[2]*=l,un.elements[4]*=c,un.elements[5]*=c,un.elements[6]*=c,un.elements[8]*=u,un.elements[9]*=u,un.elements[10]*=u,e.setFromRotationMatrix(un),n.x=a,n.y=o,n.z=A,this}makePerspective(t,e,n,s,r,a,o=rn,A=!1){let l=this.elements,c=2*r/(e-t),u=2*r/(n-s),h=(e+t)/(e-t),d=(n+s)/(n-s),m,S;if(A)m=r/(a-r),S=a*r/(a-r);else if(o===rn)m=-(a+r)/(a-r),S=-2*a*r/(a-r);else if(o===Es)m=-a/(a-r),S=-a*r/(a-r);else throw new Error("THREE.Matrix4.makePerspective(): Invalid coordinate system: "+o);return l[0]=c,l[4]=0,l[8]=h,l[12]=0,l[1]=0,l[5]=u,l[9]=d,l[13]=0,l[2]=0,l[6]=0,l[10]=m,l[14]=S,l[3]=0,l[7]=0,l[11]=-1,l[15]=0,this}makeOrthographic(t,e,n,s,r,a,o=rn,A=!1){let l=this.elements,c=2/(e-t),u=2/(n-s),h=-(e+t)/(e-t),d=-(n+s)/(n-s),m,S;if(A)m=1/(a-r),S=a/(a-r);else if(o===rn)m=-2/(a-r),S=-(a+r)/(a-r);else if(o===Es)m=-1/(a-r),S=-r/(a-r);else throw new Error("THREE.Matrix4.makeOrthographic(): Invalid coordinate system: "+o);return l[0]=c,l[4]=0,l[8]=0,l[12]=h,l[1]=0,l[5]=u,l[9]=0,l[13]=d,l[2]=0,l[6]=0,l[10]=m,l[14]=S,l[3]=0,l[7]=0,l[11]=0,l[15]=1,this}equals(t){let e=this.elements,n=t.elements;for(let s=0;s<16;s++)if(e[s]!==n[s])return!1;return!0}fromArray(t,e=0){for(let n=0;n<16;n++)this.elements[n]=t[n+e];return this}toArray(t=[],e=0){let n=this.elements;return t[e]=n[0],t[e+1]=n[1],t[e+2]=n[2],t[e+3]=n[3],t[e+4]=n[4],t[e+5]=n[5],t[e+6]=n[6],t[e+7]=n[7],t[e+8]=n[8],t[e+9]=n[9],t[e+10]=n[10],t[e+11]=n[11],t[e+12]=n[12],t[e+13]=n[13],t[e+14]=n[14],t[e+15]=n[15],t}};da.prototype.isMatrix4=!0;var ce=da,wi=new N,un=new ce,bh=new N(0,0,0),Eh=new N(1,1,1),Xn=new N,or=new N,Ze=new N,jA=new ce,$A=new an,On=class i{constructor(t=0,e=0,n=0,s=i.DEFAULT_ORDER){this.isEuler=!0,this._x=t,this._y=e,this._z=n,this._order=s}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get order(){return this._order}set order(t){this._order=t,this._onChangeCallback()}set(t,e,n,s=this._order){return this._x=t,this._y=e,this._z=n,this._order=s,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(t){return this._x=t._x,this._y=t._y,this._z=t._z,this._order=t._order,this._onChangeCallback(),this}setFromRotationMatrix(t,e=this._order,n=!0){let s=t.elements,r=s[0],a=s[4],o=s[8],A=s[1],l=s[5],c=s[9],u=s[2],h=s[6],d=s[10];switch(e){case"XYZ":this._y=Math.asin($t(o,-1,1)),Math.abs(o)<.9999999?(this._x=Math.atan2(-c,d),this._z=Math.atan2(-a,r)):(this._x=Math.atan2(h,l),this._z=0);break;case"YXZ":this._x=Math.asin(-$t(c,-1,1)),Math.abs(c)<.9999999?(this._y=Math.atan2(o,d),this._z=Math.atan2(A,l)):(this._y=Math.atan2(-u,r),this._z=0);break;case"ZXY":this._x=Math.asin($t(h,-1,1)),Math.abs(h)<.9999999?(this._y=Math.atan2(-u,d),this._z=Math.atan2(-a,l)):(this._y=0,this._z=Math.atan2(A,r));break;case"ZYX":this._y=Math.asin(-$t(u,-1,1)),Math.abs(u)<.9999999?(this._x=Math.atan2(h,d),this._z=Math.atan2(A,r)):(this._x=0,this._z=Math.atan2(-a,l));break;case"YZX":this._z=Math.asin($t(A,-1,1)),Math.abs(A)<.9999999?(this._x=Math.atan2(-c,l),this._y=Math.atan2(-u,r)):(this._x=0,this._y=Math.atan2(o,d));break;case"XZY":this._z=Math.asin(-$t(a,-1,1)),Math.abs(a)<.9999999?(this._x=Math.atan2(h,l),this._y=Math.atan2(o,r)):(this._x=Math.atan2(-c,d),this._y=0);break;default:Vt("Euler: .setFromRotationMatrix() encountered an unknown order: "+e)}return this._order=e,n===!0&&this._onChangeCallback(),this}setFromQuaternion(t,e,n){return jA.makeRotationFromQuaternion(t),this.setFromRotationMatrix(jA,e,n)}setFromVector3(t,e=this._order){return this.set(t.x,t.y,t.z,e)}reorder(t){return $A.setFromEuler(this),this.setFromQuaternion($A,t)}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._order===this._order}fromArray(t){return this._x=t[0],this._y=t[1],this._z=t[2],t[3]!==void 0&&(this._order=t[3]),this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._order,t}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}};On.DEFAULT_ORDER="XYZ";var Rs=class{constructor(){this.mask=1}set(t){this.mask=(1<<t|0)>>>0}enable(t){this.mask|=1<<t|0}enableAll(){this.mask=-1}toggle(t){this.mask^=1<<t|0}disable(t){this.mask&=~(1<<t|0)}disableAll(){this.mask=0}test(t){return(this.mask&t.mask)!==0}isEnabled(t){return(this.mask&(1<<t|0))!==0}},Th=0,tl=new N,Ri=new an,Un=new ce,Ar=new N,us=new N,wh=new N,Rh=new an,el=new N(1,0,0),nl=new N(0,1,0),il=new N(0,0,1),sl={type:"added"},Ih={type:"removed"},Ii={type:"childadded",child:null},mo={type:"childremoved",child:null},on=class i extends bn{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:Th++}),this.uuid=ss(),this.name="",this.type="Object3D",this.parent=null,this.children=[],this.up=i.DEFAULT_UP.clone();let t=new N,e=new On,n=new an,s=new N(1,1,1);function r(){n.setFromEuler(e,!1)}function a(){e.setFromQuaternion(n,void 0,!1)}e._onChange(r),n._onChange(a),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:t},rotation:{configurable:!0,enumerable:!0,value:e},quaternion:{configurable:!0,enumerable:!0,value:n},scale:{configurable:!0,enumerable:!0,value:s},modelViewMatrix:{value:new ce},normalMatrix:{value:new Yt}}),this.matrix=new ce,this.matrixWorld=new ce,this.matrixAutoUpdate=i.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=i.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new Rs,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.customDepthMaterial=void 0,this.customDistanceMaterial=void 0,this.static=!1,this.userData={},this.pivot=null}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(t){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(t),this.matrix.decompose(this.position,this.quaternion,this.scale),this.pivot!==null&&this.position.copy(this.pivot).applyMatrix4(this.matrix).sub(this.pivot)}applyQuaternion(t){return this.quaternion.premultiply(t),this}setRotationFromAxisAngle(t,e){this.quaternion.setFromAxisAngle(t,e)}setRotationFromEuler(t){this.quaternion.setFromEuler(t,!0)}setRotationFromMatrix(t){this.quaternion.setFromRotationMatrix(t)}setRotationFromQuaternion(t){this.quaternion.copy(t)}rotateOnAxis(t,e){return Ri.setFromAxisAngle(t,e),this.quaternion.multiply(Ri),this}rotateOnWorldAxis(t,e){return Ri.setFromAxisAngle(t,e),this.quaternion.premultiply(Ri),this}rotateX(t){return this.rotateOnAxis(el,t)}rotateY(t){return this.rotateOnAxis(nl,t)}rotateZ(t){return this.rotateOnAxis(il,t)}translateOnAxis(t,e){return tl.copy(t).applyQuaternion(this.quaternion),this.position.add(tl.multiplyScalar(e)),this}translateX(t){return this.translateOnAxis(el,t)}translateY(t){return this.translateOnAxis(nl,t)}translateZ(t){return this.translateOnAxis(il,t)}localToWorld(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(this.matrixWorld)}worldToLocal(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(Un.copy(this.matrixWorld).invert())}lookAt(t,e,n){t.isVector3?Ar.copy(t):Ar.set(t,e,n);let s=this.parent;this.updateWorldMatrix(!0,!1),us.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?Un.lookAt(us,Ar,this.up):Un.lookAt(Ar,us,this.up),this.quaternion.setFromRotationMatrix(Un),s&&(Un.extractRotation(s.matrixWorld),Ri.setFromRotationMatrix(Un),this.quaternion.premultiply(Ri.invert()))}add(t){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.add(arguments[e]);return this}return t===this?(zt("Object3D.add: object can't be added as a child of itself.",t),this):(t&&t.isObject3D?(t.removeFromParent(),t.parent=this,this.children.push(t),t.dispatchEvent(sl),Ii.child=t,this.dispatchEvent(Ii),Ii.child=null):zt("Object3D.add: object not an instance of THREE.Object3D.",t),this)}remove(t){if(arguments.length>1){for(let n=0;n<arguments.length;n++)this.remove(arguments[n]);return this}let e=this.children.indexOf(t);return e!==-1&&(t.parent=null,this.children.splice(e,1),t.dispatchEvent(Ih),mo.child=t,this.dispatchEvent(mo),mo.child=null),this}removeFromParent(){let t=this.parent;return t!==null&&t.remove(this),this}clear(){return this.remove(...this.children)}attach(t){return this.updateWorldMatrix(!0,!1),Un.copy(this.matrixWorld).invert(),t.parent!==null&&(t.parent.updateWorldMatrix(!0,!1),Un.multiply(t.parent.matrixWorld)),t.applyMatrix4(Un),t.removeFromParent(),t.parent=this,this.children.push(t),t.updateWorldMatrix(!1,!0),t.dispatchEvent(sl),Ii.child=t,this.dispatchEvent(Ii),Ii.child=null,this}getObjectById(t){return this.getObjectByProperty("id",t)}getObjectByName(t){return this.getObjectByProperty("name",t)}getObjectByProperty(t,e){if(this[t]===e)return this;for(let n=0,s=this.children.length;n<s;n++){let a=this.children[n].getObjectByProperty(t,e);if(a!==void 0)return a}}getObjectsByProperty(t,e,n=[]){this[t]===e&&n.push(this);let s=this.children;for(let r=0,a=s.length;r<a;r++)s[r].getObjectsByProperty(t,e,n);return n}getWorldPosition(t){return this.updateWorldMatrix(!0,!1),t.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(us,t,wh),t}getWorldScale(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(us,Rh,t),t}getWorldDirection(t){this.updateWorldMatrix(!0,!1);let e=this.matrixWorld.elements;return t.set(e[8],e[9],e[10]).normalize()}raycast(){}intersectsFrustum(){return!0}traverse(t){t(this);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].traverse(t)}traverseVisible(t){if(this.visible===!1)return;t(this);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].traverseVisible(t)}traverseAncestors(t){let e=this.parent;e!==null&&(t(e),e.traverseAncestors(t))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale);let t=this.pivot;if(t!==null){let e=t.x,n=t.y,s=t.z,r=this.matrix.elements;r[12]+=e-r[0]*e-r[4]*n-r[8]*s,r[13]+=n-r[1]*e-r[5]*n-r[9]*s,r[14]+=s-r[2]*e-r[6]*n-r[10]*s}this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(t){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||t)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,t=!0);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].updateMatrixWorld(t)}updateWorldMatrix(t,e,n=!1){let s=this.parent;if(t===!0&&s!==null&&s.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||n)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,n=!0),e===!0){let r=this.children;for(let a=0,o=r.length;a<o;a++)r[a].updateWorldMatrix(!1,!0,n)}}toJSON(t){let e=t===void 0||typeof t=="string",n={};e&&(t={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},n.metadata={version:4.7,type:"Object",generator:"Object3D.toJSON"});let s={};s.uuid=this.uuid,s.type=this.type,s.name=this.name,s.castShadow=this.castShadow,s.receiveShadow=this.receiveShadow,s.visible=this.visible,s.frustumCulled=this.frustumCulled,s.renderOrder=this.renderOrder,s.static=this.static,s.matrixAutoUpdate=this.matrixAutoUpdate,Object.keys(this.userData).length>0&&(s.userData=this.userData),s.layers=this.layers.mask,s.matrix=this.matrix.toArray(),s.up=this.up.toArray(),this.pivot!==null&&(s.pivot=this.pivot.toArray()),this.morphTargetDictionary!==void 0&&(s.morphTargetDictionary=Object.assign({},this.morphTargetDictionary)),this.morphTargetInfluences!==void 0&&(s.morphTargetInfluences=this.morphTargetInfluences.slice()),this.isInstancedMesh&&(s.type="InstancedMesh",s.count=this.count,s.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(s.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(s.type="BatchedMesh",s.perObjectFrustumCulled=this.perObjectFrustumCulled,s.sortObjects=this.sortObjects,s.drawRanges=this._drawRanges,s.reservedRanges=this._reservedRanges,s.geometryInfo=this._geometryInfo.map(o=>({...o,boundingBox:o.boundingBox?o.boundingBox.toJSON():void 0,boundingSphere:o.boundingSphere?o.boundingSphere.toJSON():void 0})),s.instanceInfo=this._instanceInfo.map(o=>({...o})),s.availableInstanceIds=this._availableInstanceIds.slice(),s.availableGeometryIds=this._availableGeometryIds.slice(),s.nextIndexStart=this._nextIndexStart,s.nextVertexStart=this._nextVertexStart,s.geometryCount=this._geometryCount,s.maxInstanceCount=this._maxInstanceCount,s.maxVertexCount=this._maxVertexCount,s.maxIndexCount=this._maxIndexCount,s.geometryInitialized=this._geometryInitialized,s.matricesTexture=this._matricesTexture.toJSON(t),s.indirectTexture=this._indirectTexture.toJSON(t),this._colorsTexture!==null&&(s.colorsTexture=this._colorsTexture.toJSON(t)),this.boundingSphere!==null&&(s.boundingSphere=this.boundingSphere.toJSON()),this.boundingBox!==null&&(s.boundingBox=this.boundingBox.toJSON()));function r(o,A){return o[A.uuid]===void 0&&(o[A.uuid]=A.toJSON(t)),A.uuid}if(this.isScene)this.background&&(this.background.isColor?s.background=this.background.toJSON():this.background.isTexture&&(s.background=this.background.toJSON(t).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(s.environment=this.environment.toJSON(t).uuid);else if(this.isMesh||this.isLine||this.isPoints){s.geometry=r(t.geometries,this.geometry);let o=this.geometry.parameters;if(o!==void 0&&o.shapes!==void 0){let A=o.shapes;if(Array.isArray(A))for(let l=0,c=A.length;l<c;l++){let u=A[l];r(t.shapes,u)}else r(t.shapes,A)}}if(this.isSkinnedMesh&&(s.bindMode=this.bindMode,s.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(r(t.skeletons,this.skeleton),s.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){let o=[];for(let A=0,l=this.material.length;A<l;A++)o.push(r(t.materials,this.material[A]));s.material=o}else s.material=r(t.materials,this.material);if(this.children.length>0){s.children=[];for(let o=0;o<this.children.length;o++)s.children.push(this.children[o].toJSON(t).object)}if(this.animations.length>0){s.animations=[];for(let o=0;o<this.animations.length;o++){let A=this.animations[o];s.animations.push(r(t.animations,A))}}if(e){let o=a(t.geometries),A=a(t.materials),l=a(t.textures),c=a(t.images),u=a(t.shapes),h=a(t.skeletons),d=a(t.animations),m=a(t.nodes);o.length>0&&(n.geometries=o),A.length>0&&(n.materials=A),l.length>0&&(n.textures=l),c.length>0&&(n.images=c),u.length>0&&(n.shapes=u),h.length>0&&(n.skeletons=h),d.length>0&&(n.animations=d),m.length>0&&(n.nodes=m)}return n.object=s,n;function a(o){let A=[];for(let l in o){let c=o[l];delete c.metadata,A.push(c)}return A}}clone(t){return new this.constructor().copy(this,t)}copy(t,e=!0){if(this.name=t.name,this.up.copy(t.up),this.position.copy(t.position),this.rotation.order=t.rotation.order,this.quaternion.copy(t.quaternion),this.scale.copy(t.scale),this.pivot=t.pivot!==null?t.pivot.clone():null,this.matrix.copy(t.matrix),this.matrixWorld.copy(t.matrixWorld),this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrixWorldAutoUpdate=t.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=t.matrixWorldNeedsUpdate,this.layers.mask=t.layers.mask,this.visible=t.visible,this.castShadow=t.castShadow,this.receiveShadow=t.receiveShadow,this.frustumCulled=t.frustumCulled,this.renderOrder=t.renderOrder,this.static=t.static,this.animations=t.animations.slice(),this.userData=JSON.parse(JSON.stringify(t.userData)),e===!0)for(let n=0;n<t.children.length;n++){let s=t.children[n];this.add(s.clone())}return this}dispose(){this.dispatchEvent({type:"dispose"})}};on.DEFAULT_UP=new N(0,1,0);on.DEFAULT_MATRIX_AUTO_UPDATE=!0;on.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;var ui=class extends on{constructor(){super(),this.isGroup=!0,this.type="Group"}},Ch={type:"move"},Yi=class{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new ui,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new ui,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new N,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new N),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new ui,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new N,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new N,this._grip.eventsEnabled=!1),this._grip}dispatchEvent(t){return this._targetRay!==null&&this._targetRay.dispatchEvent(t),this._grip!==null&&this._grip.dispatchEvent(t),this._hand!==null&&this._hand.dispatchEvent(t),this}connect(t){if(t&&t.hand){let e=this._hand;if(e)for(let n of t.hand.values())this._getHandJoint(e,n)}return this.dispatchEvent({type:"connected",data:t}),this}disconnect(t){return this.dispatchEvent({type:"disconnected",data:t}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(t,e,n){let s=null,r=null,a=null,o=this._targetRay,A=this._grip,l=this._hand;if(t&&e.session.visibilityState!=="visible-blurred"){if(l&&t.hand){a=!0;for(let S of t.hand.values()){let f=e.getJointPose(S,n),p=this._getHandJoint(l,S);f!==null&&(p.matrix.fromArray(f.transform.matrix),p.matrix.decompose(p.position,p.quaternion,p.scale),p.matrixWorldNeedsUpdate=!0,p.jointRadius=f.radius),p.visible=f!==null}let c=l.joints["index-finger-tip"],u=l.joints["thumb-tip"],h=c.position.distanceTo(u.position),d=.02,m=.005;l.inputState.pinching&&h>d+m?(l.inputState.pinching=!1,this.dispatchEvent({type:"pinchend",handedness:t.handedness,target:this})):!l.inputState.pinching&&h<=d-m&&(l.inputState.pinching=!0,this.dispatchEvent({type:"pinchstart",handedness:t.handedness,target:this}))}else A!==null&&t.gripSpace&&(r=e.getPose(t.gripSpace,n),r!==null&&(A.matrix.fromArray(r.transform.matrix),A.matrix.decompose(A.position,A.quaternion,A.scale),A.matrixWorldNeedsUpdate=!0,r.linearVelocity?(A.hasLinearVelocity=!0,A.linearVelocity.copy(r.linearVelocity)):A.hasLinearVelocity=!1,r.angularVelocity?(A.hasAngularVelocity=!0,A.angularVelocity.copy(r.angularVelocity)):A.hasAngularVelocity=!1,A.eventsEnabled&&A.dispatchEvent({type:"gripUpdated",data:t,target:this})));o!==null&&(s=e.getPose(t.targetRaySpace,n),s===null&&r!==null&&(s=r),s!==null&&(o.matrix.fromArray(s.transform.matrix),o.matrix.decompose(o.position,o.quaternion,o.scale),o.matrixWorldNeedsUpdate=!0,s.linearVelocity?(o.hasLinearVelocity=!0,o.linearVelocity.copy(s.linearVelocity)):o.hasLinearVelocity=!1,s.angularVelocity?(o.hasAngularVelocity=!0,o.angularVelocity.copy(s.angularVelocity)):o.hasAngularVelocity=!1,this.dispatchEvent(Ch)))}return o!==null&&(o.visible=s!==null),A!==null&&(A.visible=r!==null),l!==null&&(l.visible=a!==null),this}_getHandJoint(t,e){if(t.joints[e.jointName]===void 0){let n=new ui;n.matrixAutoUpdate=!1,n.visible=!1,t.joints[e.jointName]=n,t.add(n)}return t.joints[e.jointName]}},oc={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},Zn={h:0,s:0,l:0},lr={h:0,s:0,l:0};function go(i,t,e){return e<0&&(e+=1),e>1&&(e-=1),e<1/6?i+(t-i)*6*e:e<1/2?t:e<2/3?i+(t-i)*6*(2/3-e):i}var jt=class{constructor(t,e,n){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(t,e,n)}set(t,e,n){if(e===void 0&&n===void 0){let s=t;s&&s.isColor?this.copy(s):typeof s=="number"?this.setHex(s):typeof s=="string"&&this.setStyle(s)}else this.setRGB(t,e,n);return this}setScalar(t){return this.r=t,this.g=t,this.b=t,this}setHex(t,e=ke){return t=Math.floor(t),this.r=(t>>16&255)/255,this.g=(t>>8&255)/255,this.b=(t&255)/255,ne.colorSpaceToWorking(this,e),this}setRGB(t,e,n,s=ne.workingColorSpace){return this.r=t,this.g=e,this.b=n,ne.colorSpaceToWorking(this,s),this}setHSL(t,e,n,s=ne.workingColorSpace){if(t=xh(t,1),e=$t(e,0,1),n=$t(n,0,1),e===0)this.r=this.g=this.b=n;else{let r=n<=.5?n*(1+e):n+e-n*e,a=2*n-r;this.r=go(a,r,t+1/3),this.g=go(a,r,t),this.b=go(a,r,t-1/3)}return ne.colorSpaceToWorking(this,s),this}setStyle(t,e=ke){function n(r){r!==void 0&&parseFloat(r)<1&&Vt("Color: Alpha component of "+t+" will be ignored.")}let s;if(s=/^(\w+)\(([^\)]*)\)/.exec(t)){let r,a=s[1],o=s[2];switch(a){case"rgb":case"rgba":if(r=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setRGB(Math.min(255,parseInt(r[1],10))/255,Math.min(255,parseInt(r[2],10))/255,Math.min(255,parseInt(r[3],10))/255,e);if(r=/^\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setRGB(Math.min(100,parseFloat(r[1]))/100,Math.min(100,parseFloat(r[2]))/100,Math.min(100,parseFloat(r[3]))/100,e);break;case"hsl":case"hsla":if(r=/^\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setHSL(parseFloat(r[1])/360,parseFloat(r[2])/100,parseFloat(r[3])/100,e);break;default:Vt("Color: Unknown color model "+t)}}else if(s=/^\#([A-Fa-f\d]+)$/.exec(t)){let r=s[1],a=r.length;if(a===3)return this.setRGB(parseInt(r.charAt(0),16)/15,parseInt(r.charAt(1),16)/15,parseInt(r.charAt(2),16)/15,e);if(a===6)return this.setHex(parseInt(r,16),e);Vt("Color: Invalid hex color "+t)}else if(t&&t.length>0)return this.setColorName(t,e);return this}setColorName(t,e=ke){let n=oc[t.toLowerCase()];return n!==void 0?this.setHex(n,e):Vt("Color: Unknown color "+t),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(t){return this.r=t.r,this.g=t.g,this.b=t.b,this}copySRGBToLinear(t){return this.r=Pn(t.r),this.g=Pn(t.g),this.b=Pn(t.b),this}copyLinearToSRGB(t){return this.r=Gi(t.r),this.g=Gi(t.g),this.b=Gi(t.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(t=ke){return ne.workingToColorSpace(De.copy(this),t),Math.round($t(De.r*255,0,255))*65536+Math.round($t(De.g*255,0,255))*256+Math.round($t(De.b*255,0,255))}getHexString(t=ke){return("000000"+this.getHex(t).toString(16)).slice(-6)}getHSL(t,e=ne.workingColorSpace){ne.workingToColorSpace(De.copy(this),e);let n=De.r,s=De.g,r=De.b,a=Math.max(n,s,r),o=Math.min(n,s,r),A,l,c=(o+a)/2;if(o===a)A=0,l=0;else{let u=a-o;switch(l=c<=.5?u/(a+o):u/(2-a-o),a){case n:A=(s-r)/u+(s<r?6:0);break;case s:A=(r-n)/u+2;break;case r:A=(n-s)/u+4;break}A/=6}return t.h=A,t.s=l,t.l=c,t}getRGB(t,e=ne.workingColorSpace){return ne.workingToColorSpace(De.copy(this),e),t.r=De.r,t.g=De.g,t.b=De.b,t}getStyle(t=ke){ne.workingToColorSpace(De.copy(this),t);let e=De.r,n=De.g,s=De.b;return t!==ke?`color(${t} ${e.toFixed(3)} ${n.toFixed(3)} ${s.toFixed(3)})`:`rgb(${Math.round(e*255)},${Math.round(n*255)},${Math.round(s*255)})`}offsetHSL(t,e,n){return this.getHSL(Zn),this.setHSL(Zn.h+t,Zn.s+e,Zn.l+n)}add(t){return this.r+=t.r,this.g+=t.g,this.b+=t.b,this}addColors(t,e){return this.r=t.r+e.r,this.g=t.g+e.g,this.b=t.b+e.b,this}addScalar(t){return this.r+=t,this.g+=t,this.b+=t,this}sub(t){return this.r=Math.max(0,this.r-t.r),this.g=Math.max(0,this.g-t.g),this.b=Math.max(0,this.b-t.b),this}multiply(t){return this.r*=t.r,this.g*=t.g,this.b*=t.b,this}multiplyScalar(t){return this.r*=t,this.g*=t,this.b*=t,this}lerp(t,e){return this.r+=(t.r-this.r)*e,this.g+=(t.g-this.g)*e,this.b+=(t.b-this.b)*e,this}lerpColors(t,e,n){return this.r=t.r+(e.r-t.r)*n,this.g=t.g+(e.g-t.g)*n,this.b=t.b+(e.b-t.b)*n,this}lerpHSL(t,e){this.getHSL(Zn),t.getHSL(lr);let n=co(Zn.h,lr.h,e),s=co(Zn.s,lr.s,e),r=co(Zn.l,lr.l,e);return this.setHSL(n,s,r),this}setFromVector3(t){return this.r=t.x,this.g=t.y,this.b=t.z,this}applyMatrix3(t){let e=this.r,n=this.g,s=this.b,r=t.elements;return this.r=r[0]*e+r[3]*n+r[6]*s,this.g=r[1]*e+r[4]*n+r[7]*s,this.b=r[2]*e+r[5]*n+r[8]*s,this}equals(t){return t.r===this.r&&t.g===this.g&&t.b===this.b}fromArray(t,e=0){return this.r=t[e],this.g=t[e+1],this.b=t[e+2],this}toArray(t=[],e=0){return t[e]=this.r,t[e+1]=this.g,t[e+2]=this.b,t}fromBufferAttribute(t,e){return this.r=t.getX(e),this.g=t.getY(e),this.b=t.getZ(e),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}},De=new jt;jt.NAMES=oc;var fi=class extends on{constructor(){super(),this.isScene=!0,this.type="Scene",this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.backgroundRotation=new On,this.environmentIntensity=1,this.environmentRotation=new On,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}copy(t,e){return super.copy(t,e),this.background=t.background!==null?t.background.clone():null,this.environment=t.environment!==null?t.environment.clone():null,this.fog=t.fog!==null?t.fog.clone():null,this.backgroundBlurriness=t.backgroundBlurriness,this.backgroundIntensity=t.backgroundIntensity,this.backgroundRotation.copy(t.backgroundRotation),this.environmentIntensity=t.environmentIntensity,this.environmentRotation.copy(t.environmentRotation),this.overrideMaterial=t.overrideMaterial!==null?t.overrideMaterial.clone():null,this.matrixAutoUpdate=t.matrixAutoUpdate,this}toJSON(t){let e=super.toJSON(t);return this.fog!==null&&(e.object.fog=this.fog.toJSON()),e.object.backgroundBlurriness=this.backgroundBlurriness,e.object.backgroundIntensity=this.backgroundIntensity,e.object.backgroundRotation=this.backgroundRotation.toArray(),e.object.environmentIntensity=this.environmentIntensity,e.object.environmentRotation=this.environmentRotation.toArray(),e}},dn=new N,Fn=new N,xo=new N,Ln=new N,Ci=new N,Ui=new N,rl=new N,yo=new N,So=new N,vo=new N,Mo=new fe,_o=new fe,bo=new fe,Qn=class i{constructor(t=new N,e=new N,n=new N){this.a=t,this.b=e,this.c=n}static getNormal(t,e,n,s){s.subVectors(n,e),dn.subVectors(t,e),s.cross(dn);let r=s.lengthSq();return r>0?s.multiplyScalar(1/Math.sqrt(r)):s.set(0,0,0)}static getBarycoord(t,e,n,s,r){dn.subVectors(s,e),Fn.subVectors(n,e),xo.subVectors(t,e);let a=dn.dot(dn),o=dn.dot(Fn),A=dn.dot(xo),l=Fn.dot(Fn),c=Fn.dot(xo),u=a*l-o*o;if(u===0)return r.set(0,0,0),null;let h=1/u,d=(l*A-o*c)*h,m=(a*c-o*A)*h;return r.set(1-d-m,m,d)}static containsPoint(t,e,n,s){return this.getBarycoord(t,e,n,s,Ln)===null?!1:Ln.x>=0&&Ln.y>=0&&Ln.x+Ln.y<=1}static getInterpolation(t,e,n,s,r,a,o,A){return this.getBarycoord(t,e,n,s,Ln)===null?(A.x=0,A.y=0,"z"in A&&(A.z=0),"w"in A&&(A.w=0),null):(A.setScalar(0),A.addScaledVector(r,Ln.x),A.addScaledVector(a,Ln.y),A.addScaledVector(o,Ln.z),A)}static getInterpolatedAttribute(t,e,n,s,r,a){return Mo.setScalar(0),_o.setScalar(0),bo.setScalar(0),Mo.fromBufferAttribute(t,e),_o.fromBufferAttribute(t,n),bo.fromBufferAttribute(t,s),a.setScalar(0),a.addScaledVector(Mo,r.x),a.addScaledVector(_o,r.y),a.addScaledVector(bo,r.z),a}static isFrontFacing(t,e,n,s){return dn.subVectors(n,e),Fn.subVectors(t,e),dn.cross(Fn).dot(s)<0}set(t,e,n){return this.a.copy(t),this.b.copy(e),this.c.copy(n),this}setFromPointsAndIndices(t,e,n,s){return this.a.copy(t[e]),this.b.copy(t[n]),this.c.copy(t[s]),this}setFromAttributeAndIndices(t,e,n,s){return this.a.fromBufferAttribute(t,e),this.b.fromBufferAttribute(t,n),this.c.fromBufferAttribute(t,s),this}clone(){return new this.constructor().copy(this)}copy(t){return this.a.copy(t.a),this.b.copy(t.b),this.c.copy(t.c),this}getArea(){return dn.subVectors(this.c,this.b),Fn.subVectors(this.a,this.b),dn.cross(Fn).length()*.5}getMidpoint(t){return t.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(t){return i.getNormal(this.a,this.b,this.c,t)}getPlane(t){return t.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(t,e){return i.getBarycoord(t,this.a,this.b,this.c,e)}getInterpolation(t,e,n,s,r){return i.getInterpolation(t,this.a,this.b,this.c,e,n,s,r)}containsPoint(t){return i.containsPoint(t,this.a,this.b,this.c)}isFrontFacing(t){return i.isFrontFacing(this.a,this.b,this.c,t)}intersectsBox(t){return t.intersectsTriangle(this)}closestPointToPoint(t,e){let n=this.a,s=this.b,r=this.c,a,o;Ci.subVectors(s,n),Ui.subVectors(r,n),yo.subVectors(t,n);let A=Ci.dot(yo),l=Ui.dot(yo);if(A<=0&&l<=0)return e.copy(n);So.subVectors(t,s);let c=Ci.dot(So),u=Ui.dot(So);if(c>=0&&u<=c)return e.copy(s);let h=A*u-c*l;if(h<=0&&A>=0&&c<=0&&A-c>0)return a=A/(A-c),e.copy(n).addScaledVector(Ci,a);vo.subVectors(t,r);let d=Ci.dot(vo),m=Ui.dot(vo);if(m>=0&&d<=m)return e.copy(r);let S=d*l-A*m;if(S<=0&&l>=0&&m<=0)return o=l/(l-m),e.copy(n).addScaledVector(Ui,o);let f=c*m-d*u;if(f<=0&&u-c>=0&&d-m>=0)return rl.subVectors(r,s),o=(u-c)/(u-c+(d-m)),e.copy(s).addScaledVector(rl,o);let p=1/(f+S+h);return a=S*p,o=h*p,e.copy(n).addScaledVector(Ci,a).addScaledVector(Ui,o)}equals(t){return t.a.equals(this.a)&&t.b.equals(this.b)&&t.c.equals(this.c)}},En=class{constructor(t=new N(1/0,1/0,1/0),e=new N(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=t,this.max=e}set(t,e){return this.min.copy(t),this.max.copy(e),this}setFromArray(t){this.makeEmpty();for(let e=0,n=t.length;e<n;e+=3)this.expandByPoint(fn.fromArray(t,e));return this}setFromBufferAttribute(t){this.makeEmpty();for(let e=0,n=t.count;e<n;e++)this.expandByPoint(fn.fromBufferAttribute(t,e));return this}setFromPoints(t){this.makeEmpty();for(let e=0,n=t.length;e<n;e++)this.expandByPoint(t[e]);return this}setFromCenterAndSize(t,e){let n=fn.copy(e).multiplyScalar(.5);return this.min.copy(t).sub(n),this.max.copy(t).add(n),this}setFromObject(t,e=!1){return this.makeEmpty(),this.expandByObject(t,e)}clone(){return new this.constructor().copy(this)}copy(t){return this.min.copy(t.min),this.max.copy(t.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(t){return this.isEmpty()?t.set(0,0,0):t.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(t){return this.isEmpty()?t.set(0,0,0):t.subVectors(this.max,this.min)}expandByPoint(t){return this.min.min(t),this.max.max(t),this}expandByVector(t){return this.min.sub(t),this.max.add(t),this}expandByScalar(t){return this.min.addScalar(-t),this.max.addScalar(t),this}expandByObject(t,e=!1){t.updateWorldMatrix(!1,!1);let n=t.geometry;if(n!==void 0){let r=n.getAttribute("position");if(e===!0&&r!==void 0&&t.isInstancedMesh!==!0&&t.isBatchedMesh!==!0)for(let a=0,o=r.count;a<o;a++)t.isMesh===!0?t.getVertexPosition(a,fn):fn.fromBufferAttribute(r,a),fn.applyMatrix4(t.matrixWorld),this.expandByPoint(fn);else t.boundingBox!==void 0?(t.boundingBox===null&&t.computeBoundingBox(),cr.copy(t.boundingBox)):(n.boundingBox===null&&n.computeBoundingBox(),cr.copy(n.boundingBox)),cr.applyMatrix4(t.matrixWorld),this.union(cr)}let s=t.children;for(let r=0,a=s.length;r<a;r++)this.expandByObject(s[r],e);return this}containsPoint(t){return t.x>=this.min.x&&t.x<=this.max.x&&t.y>=this.min.y&&t.y<=this.max.y&&t.z>=this.min.z&&t.z<=this.max.z}containsBox(t){return this.min.x<=t.min.x&&t.max.x<=this.max.x&&this.min.y<=t.min.y&&t.max.y<=this.max.y&&this.min.z<=t.min.z&&t.max.z<=this.max.z}getParameter(t,e){return e.set((t.x-this.min.x)/(this.max.x-this.min.x),(t.y-this.min.y)/(this.max.y-this.min.y),(t.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(t){return t.max.x>=this.min.x&&t.min.x<=this.max.x&&t.max.y>=this.min.y&&t.min.y<=this.max.y&&t.max.z>=this.min.z&&t.min.z<=this.max.z}intersectsSphere(t){return this.clampPoint(t.center,fn),fn.distanceToSquared(t.center)<=t.radius*t.radius}intersectsPlane(t){let e,n;return t.normal.x>0?(e=t.normal.x*this.min.x,n=t.normal.x*this.max.x):(e=t.normal.x*this.max.x,n=t.normal.x*this.min.x),t.normal.y>0?(e+=t.normal.y*this.min.y,n+=t.normal.y*this.max.y):(e+=t.normal.y*this.max.y,n+=t.normal.y*this.min.y),t.normal.z>0?(e+=t.normal.z*this.min.z,n+=t.normal.z*this.max.z):(e+=t.normal.z*this.max.z,n+=t.normal.z*this.min.z),e<=-t.constant&&n>=-t.constant}intersectsTriangle(t){if(this.isEmpty())return!1;this.getCenter(ds),hr.subVectors(this.max,ds),Fi.subVectors(t.a,ds),Li.subVectors(t.b,ds),Ni.subVectors(t.c,ds),qn.subVectors(Li,Fi),Jn.subVectors(Ni,Li),Ai.subVectors(Fi,Ni);let e=[0,-qn.z,qn.y,0,-Jn.z,Jn.y,0,-Ai.z,Ai.y,qn.z,0,-qn.x,Jn.z,0,-Jn.x,Ai.z,0,-Ai.x,-qn.y,qn.x,0,-Jn.y,Jn.x,0,-Ai.y,Ai.x,0];return!Eo(e,Fi,Li,Ni,hr)||(e=[1,0,0,0,1,0,0,0,1],!Eo(e,Fi,Li,Ni,hr))?!1:(ur.crossVectors(qn,Jn),e=[ur.x,ur.y,ur.z],Eo(e,Fi,Li,Ni,hr))}clampPoint(t,e){return e.copy(t).clamp(this.min,this.max)}distanceToPoint(t){return this.clampPoint(t,fn).distanceTo(t)}getBoundingSphere(t){return this.isEmpty()?t.makeEmpty():(this.getCenter(t.center),t.radius=this.getSize(fn).length()*.5),t}intersect(t){return this.min.max(t.min),this.max.min(t.max),this.isEmpty()&&this.makeEmpty(),this}union(t){return this.min.min(t.min),this.max.max(t.max),this}applyMatrix4(t){return this.isEmpty()?this:(Nn[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(t),Nn[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(t),Nn[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(t),Nn[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(t),Nn[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(t),Nn[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(t),Nn[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(t),Nn[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(t),this.setFromPoints(Nn),this)}translate(t){return this.min.add(t),this.max.add(t),this}equals(t){return t.min.equals(this.min)&&t.max.equals(this.max)}toJSON(){return{min:this.min.toArray(),max:this.max.toArray()}}fromJSON(t){return this.min.fromArray(t.min),this.max.fromArray(t.max),this}},Nn=[new N,new N,new N,new N,new N,new N,new N,new N],fn=new N,cr=new En,Fi=new N,Li=new N,Ni=new N,qn=new N,Jn=new N,Ai=new N,ds=new N,hr=new N,ur=new N,li=new N;function Eo(i,t,e,n,s){for(let r=0,a=i.length-3;r<=a;r+=3){li.fromArray(i,r);let o=s.x*Math.abs(li.x)+s.y*Math.abs(li.y)+s.z*Math.abs(li.z),A=t.dot(li),l=e.dot(li),c=n.dot(li);if(Math.max(-Math.max(A,l,c),Math.min(A,l,c))>o)return!1}return!0}var Se=new N,dr=new yt,Uh=0,Je=class extends bn{constructor(t,e,n=!1){if(super(),Array.isArray(t))throw new TypeError("THREE.BufferAttribute: array should be a Typed Array.");this.isBufferAttribute=!0,Object.defineProperty(this,"id",{value:Uh++}),this.name="",this.array=t,this.itemSize=e,this.count=t!==void 0?t.length/e:0,this.normalized=n,this.usage=ec,this.updateRanges=[],this.gpuType=cn,this.version=0,this._normalizationScale=t!==void 0?dA(t):void 0}onUploadCallback(){}set needsUpdate(t){t===!0&&this.version++}setUsage(t){return this.usage=t,this}addUpdateRange(t,e){this.updateRanges.push({start:t,count:e})}clearUpdateRanges(){this.updateRanges.length=0}copy(t){return this.name=t.name,this.array=new t.array.constructor(t.array),this.itemSize=t.itemSize,this.count=t.count,this.normalized=t.normalized,this.usage=t.usage,this.gpuType=t.gpuType,this._normalizationScale=t._normalizationScale,this}copyAt(t,e,n){t*=this.itemSize,n*=e.itemSize;for(let s=0,r=this.itemSize;s<r;s++)this.array[t+s]=e.array[n+s];return this}copyArray(t){return this.array.set(t),this}applyMatrix3(t){if(this.itemSize===2)for(let e=0,n=this.count;e<n;e++)dr.fromBufferAttribute(this,e),dr.applyMatrix3(t),this.setXY(e,dr.x,dr.y);else if(this.itemSize===3)for(let e=0,n=this.count;e<n;e++)Se.fromBufferAttribute(this,e),Se.applyMatrix3(t),this.setXYZ(e,Se.x,Se.y,Se.z);return this}applyMatrix4(t){for(let e=0,n=this.count;e<n;e++)Se.fromBufferAttribute(this,e),Se.applyMatrix4(t),this.setXYZ(e,Se.x,Se.y,Se.z);return this}applyNormalMatrix(t){for(let e=0,n=this.count;e<n;e++)Se.fromBufferAttribute(this,e),Se.applyNormalMatrix(t),this.setXYZ(e,Se.x,Se.y,Se.z);return this}transformDirection(t){for(let e=0,n=this.count;e<n;e++)Se.fromBufferAttribute(this,e),Se.transformDirection(t),this.setXYZ(e,Se.x,Se.y,Se.z);return this}set(t,e=0){return this.array.set(t,e),this}getComponent(t,e){let n=this.array[t*this.itemSize+e];return this.normalized&&(n=this._denormalize(n)),n}setComponent(t,e,n){return this.normalized&&(n=this._normalize(n)),this.array[t*this.itemSize+e]=n,this}getX(t){let e=this.array[t*this.itemSize];return this.normalized&&(e=this._denormalize(e)),e}setX(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize]=e,this}getY(t){let e=this.array[t*this.itemSize+1];return this.normalized&&(e=this._denormalize(e)),e}setY(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+1]=e,this}getZ(t){let e=this.array[t*this.itemSize+2];return this.normalized&&(e=this._denormalize(e)),e}setZ(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+2]=e,this}getW(t){let e=this.array[t*this.itemSize+3];return this.normalized&&(e=this._denormalize(e)),e}setW(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+3]=e,this}setXY(t,e,n){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n)),this.array[t+0]=e,this.array[t+1]=n,this}setXYZ(t,e,n,s){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n),s=this._normalize(s)),this.array[t+0]=e,this.array[t+1]=n,this.array[t+2]=s,this}setXYZW(t,e,n,s,r){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n),s=this._normalize(s),r=this._normalize(r)),this.array[t+0]=e,this.array[t+1]=n,this.array[t+2]=s,this.array[t+3]=r,this}onUpload(t){return this.onUploadCallback=t,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){let t={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return t.name=this.name,t.usage=this.usage,t.gpuType=this.gpuType,t}dispose(){this.dispatchEvent({type:"dispose"})}_denormalize(t){let e=this._normalizationScale;return e!==void 0?Math.max(t/e,-1):yh(t,this.array)}_normalize(t){let e=this._normalizationScale;return e!==void 0?Math.round(t*e):Sh(t,this.array)}};var Is=class extends Je{constructor(t,e,n){super(new Uint16Array(t),e,n)}};var Cs=class extends Je{constructor(t,e,n){super(new Uint32Array(t),e,n)}};var Ue=class extends Je{constructor(t,e,n){super(new Float32Array(t),e,n)}},Fh=new En,fs=new N,To=new N,Tn=class{constructor(t=new N,e=-1){this.isSphere=!0,this.center=t,this.radius=e}set(t,e){return this.center.copy(t),this.radius=e,this}setFromPoints(t,e){let n=this.center;e!==void 0?n.copy(e):Fh.setFromPoints(t).getCenter(n);let s=0;for(let r=0,a=t.length;r<a;r++)s=Math.max(s,n.distanceToSquared(t[r]));return this.radius=Math.sqrt(s),this}copy(t){return this.center.copy(t.center),this.radius=t.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(t){return t.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(t){return t.distanceTo(this.center)-this.radius}intersectsSphere(t){let e=this.radius+t.radius;return t.center.distanceToSquared(this.center)<=e*e}intersectsBox(t){return t.intersectsSphere(this)}intersectsPlane(t){return Math.abs(t.distanceToPoint(this.center))<=this.radius}clampPoint(t,e){let n=this.center.distanceToSquared(t);return e.copy(t),n>this.radius*this.radius&&(e.sub(this.center).normalize(),e.multiplyScalar(this.radius).add(this.center)),e}getBoundingBox(t){return this.isEmpty()?(t.makeEmpty(),t):(t.set(this.center,this.center),t.expandByScalar(this.radius),t)}applyMatrix4(t){return this.center.applyMatrix4(t),this.radius=this.radius*t.getMaxScaleOnAxis(),this}translate(t){return this.center.add(t),this}expandByPoint(t){if(this.isEmpty())return this.center.copy(t),this.radius=0,this;fs.subVectors(t,this.center);let e=fs.lengthSq();if(e>this.radius*this.radius){let n=Math.sqrt(e),s=(n-this.radius)*.5;this.center.addScaledVector(fs,s/n),this.radius+=s}return this}union(t){return t.isEmpty()?this:this.isEmpty()?(this.copy(t),this):(this.center.equals(t.center)===!0?this.radius=Math.max(this.radius,t.radius):(To.subVectors(t.center,this.center).setLength(t.radius),this.expandByPoint(fs.copy(t.center).add(To)),this.expandByPoint(fs.copy(t.center).sub(To))),this)}equals(t){return t.center.equals(this.center)&&t.radius===this.radius}clone(){return new this.constructor().copy(this)}toJSON(){return{radius:this.radius,center:this.center.toArray()}}fromJSON(t){return this.radius=t.radius,this.center.fromArray(t.center),this}},Lh=0,sn=new ce,wo=new on,Di=new N,qe=new En,ps=new En,we=new N,Xe=class i extends bn{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:Lh++}),this.uuid=ss(),this.name="",this.type="BufferGeometry",this.index=null,this.indirect=null,this.indirectOffset=0,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={},this._transformed=!1}getIndex(){return this.index}setIndex(t){return Array.isArray(t)?this.index=new(mh(t)?Cs:Is)(t,1):this.index=t,this}setIndirect(t,e=0){return this.indirect=t,this.indirectOffset=e,this}getIndirect(){return this.indirect}getAttribute(t){return this.attributes[t]}setAttribute(t,e){return this.attributes[t]=e,this}deleteAttribute(t){return delete this.attributes[t],this}hasAttribute(t){return this.attributes[t]!==void 0}addGroup(t,e,n=0){this.groups.push({start:t,count:e,materialIndex:n})}clearGroups(){this.groups=[]}setDrawRange(t,e){this.drawRange.start=t,this.drawRange.count=e}applyMatrix4(t){let e=this.attributes.position;e!==void 0&&(e.applyMatrix4(t),e.needsUpdate=!0);let n=this.attributes.normal;if(n!==void 0){let r=new Yt().getNormalMatrix(t);n.applyNormalMatrix(r),n.needsUpdate=!0}let s=this.attributes.tangent;return s!==void 0&&(s.transformDirection(t),s.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this._transformed=!0,this}applyQuaternion(t){return sn.makeRotationFromQuaternion(t),this.applyMatrix4(sn),this}rotateX(t){return sn.makeRotationX(t),this.applyMatrix4(sn),this}rotateY(t){return sn.makeRotationY(t),this.applyMatrix4(sn),this}rotateZ(t){return sn.makeRotationZ(t),this.applyMatrix4(sn),this}translate(t,e,n){return sn.makeTranslation(t,e,n),this.applyMatrix4(sn),this}scale(t,e,n){return sn.makeScale(t,e,n),this.applyMatrix4(sn),this}lookAt(t){return wo.lookAt(t),wo.updateMatrix(),this.applyMatrix4(wo.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(Di).negate(),this.translate(Di.x,Di.y,Di.z),this}setFromPoints(t){let e=this.getAttribute("position");if(e===void 0){let n=[];for(let s=0,r=t.length;s<r;s++){let a=t[s];n.push(a.x,a.y,a.z||0)}this.setAttribute("position",new Ue(n,3))}else{let n=Math.min(t.length,e.count);for(let s=0;s<n;s++){let r=t[s];e.setXYZ(s,r.x,r.y,r.z||0)}t.length>e.count&&Vt("BufferGeometry: Buffer size too small for points data. Use .dispose() and create a new geometry."),e.needsUpdate=!0}return this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new En);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){zt("BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box.",this),this.boundingBox.set(new N(-1/0,-1/0,-1/0),new N(1/0,1/0,1/0));return}if(t!==void 0){if(this.boundingBox.setFromBufferAttribute(t),e)for(let n=0,s=e.length;n<s;n++){let r=e[n];qe.setFromBufferAttribute(r),this.morphTargetsRelative?(we.addVectors(this.boundingBox.min,qe.min),this.boundingBox.expandByPoint(we),we.addVectors(this.boundingBox.max,qe.max),this.boundingBox.expandByPoint(we)):(this.boundingBox.expandByPoint(qe.min),this.boundingBox.expandByPoint(qe.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&zt('BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.',this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new Tn);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){zt("BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere.",this),this.boundingSphere.set(new N,1/0);return}if(t){let n=this.boundingSphere.center;if(qe.setFromBufferAttribute(t),e)for(let r=0,a=e.length;r<a;r++){let o=e[r];ps.setFromBufferAttribute(o),this.morphTargetsRelative?(we.addVectors(qe.min,ps.min),qe.expandByPoint(we),we.addVectors(qe.max,ps.max),qe.expandByPoint(we)):(qe.expandByPoint(ps.min),qe.expandByPoint(ps.max))}qe.getCenter(n);let s=0;for(let r=0,a=t.count;r<a;r++)we.fromBufferAttribute(t,r),s=Math.max(s,n.distanceToSquared(we));if(e)for(let r=0,a=e.length;r<a;r++){let o=e[r],A=this.morphTargetsRelative;for(let l=0,c=o.count;l<c;l++)we.fromBufferAttribute(o,l),A&&(Di.fromBufferAttribute(t,l),we.add(Di)),s=Math.max(s,n.distanceToSquared(we))}this.boundingSphere.radius=Math.sqrt(s),isNaN(this.boundingSphere.radius)&&zt('BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.',this)}}computeTangents(){let t=this.index,e=this.attributes;if(t===null||e.position===void 0||e.normal===void 0||e.uv===void 0){zt("BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)");return}let n=e.position,s=e.normal,r=e.uv,a=this.getAttribute("tangent");(a===void 0||a.count!==n.count)&&(a=new Je(new Float32Array(4*n.count),4),this.setAttribute("tangent",a));let o=[],A=[],l=new Uint8Array(n.count);for(let D=0;D<n.count;D++)o[D]=new N,A[D]=new N;let c=new N,u=new N,h=new N,d=new yt,m=new yt,S=new yt,f=new N,p=new N;function M(D,w,U){l[D]=l[w]=l[U]=1,c.fromBufferAttribute(n,D),u.fromBufferAttribute(n,w),h.fromBufferAttribute(n,U),d.fromBufferAttribute(r,D),m.fromBufferAttribute(r,w),S.fromBufferAttribute(r,U),u.sub(c),h.sub(c),m.sub(d),S.sub(d);let O=1/(m.x*S.y-S.x*m.y);isFinite(O)&&(f.copy(u).multiplyScalar(S.y).addScaledVector(h,-m.y).multiplyScalar(O),p.copy(h).multiplyScalar(m.x).addScaledVector(u,-S.x).multiplyScalar(O),o[D].add(f),o[w].add(f),o[U].add(f),A[D].add(p),A[w].add(p),A[U].add(p))}let E=this.groups;E.length===0&&(E=[{start:0,count:t.count}]);for(let D=0,w=E.length;D<w;++D){let U=E[D],O=U.start,z=U.count;for(let I=O,G=O+z;I<G;I+=3)M(t.getX(I+0),t.getX(I+1),t.getX(I+2))}let v=new N,R=new N,T=new N,g=new N;function _(D){T.fromBufferAttribute(s,D),g.copy(T);let w=o[D];v.copy(w),v.sub(T.multiplyScalar(T.dot(w))).normalize(),R.crossVectors(g,w);let O=R.dot(A[D])<0?-1:1;a.setXYZW(D,v.x,v.y,v.z,O)}for(let D=0,w=n.count;D<w;++D)l[D]&&_(D);this._transformed=!0}computeVertexNormals(){let t=this.index,e=this.getAttribute("position");if(e!==void 0){let n=this.getAttribute("normal");if(n===void 0||n.count!==e.count)n=new Je(new Float32Array(e.count*3),3),this.setAttribute("normal",n);else for(let h=0,d=n.count;h<d;h++)n.setXYZ(h,0,0,0);let s=new N,r=new N,a=new N,o=new N,A=new N,l=new N,c=new N,u=new N;if(t)for(let h=0,d=t.count;h<d;h+=3){let m=t.getX(h+0),S=t.getX(h+1),f=t.getX(h+2);s.fromBufferAttribute(e,m),r.fromBufferAttribute(e,S),a.fromBufferAttribute(e,f),c.subVectors(a,r),u.subVectors(s,r),c.cross(u),o.fromBufferAttribute(n,m),A.fromBufferAttribute(n,S),l.fromBufferAttribute(n,f),o.add(c),A.add(c),l.add(c),n.setXYZ(m,o.x,o.y,o.z),n.setXYZ(S,A.x,A.y,A.z),n.setXYZ(f,l.x,l.y,l.z)}else for(let h=0,d=e.count;h<d;h+=3)s.fromBufferAttribute(e,h+0),r.fromBufferAttribute(e,h+1),a.fromBufferAttribute(e,h+2),c.subVectors(a,r),u.subVectors(s,r),c.cross(u),n.setXYZ(h+0,c.x,c.y,c.z),n.setXYZ(h+1,c.x,c.y,c.z),n.setXYZ(h+2,c.x,c.y,c.z);this.normalizeNormals(),n.needsUpdate=!0}}normalizeNormals(){let t=this.attributes.normal;for(let e=0,n=t.count;e<n;e++)we.fromBufferAttribute(t,e),we.normalize(),t.setXYZ(e,we.x,we.y,we.z)}toNonIndexed(){function t(o,A){let l=o.array,c=o.itemSize,u=o.normalized,h=new l.constructor(A.length*c),d=0,m=0;for(let S=0,f=A.length;S<f;S++){o.isInterleavedBufferAttribute?d=A[S]*o.data.stride+o.offset:d=A[S]*c;for(let p=0;p<c;p++)h[m++]=l[d++]}return new Je(h,c,u)}if(this.index===null)return Vt("BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed."),this;let e=new i,n=this.index.array,s=this.attributes;for(let o in s){let A=s[o],l=t(A,n);e.setAttribute(o,l)}let r=this.morphAttributes;for(let o in r){let A=[],l=r[o];for(let c=0,u=l.length;c<u;c++){let h=l[c],d=t(h,n);A.push(d)}e.morphAttributes[o]=A}e.morphTargetsRelative=this.morphTargetsRelative;let a=this.groups;for(let o=0,A=a.length;o<A;o++){let l=a[o];e.addGroup(l.start,l.count,l.materialIndex)}return e}toJSON(){let t={metadata:{version:4.7,type:"BufferGeometry",generator:"BufferGeometry.toJSON"}};if(t.uuid=this.uuid,t.type=this.parameters!==void 0&&this._transformed===!0?"BufferGeometry":this.type,t.name=this.name,Object.keys(this.userData).length>0&&(t.userData=this.userData),this.parameters!==void 0&&this._transformed!==!0){let A=this.parameters;for(let l in A)A[l]!==void 0&&(t[l]=A[l]);return t}t.data={attributes:{}};let e=this.index;e!==null&&(t.data.index={type:e.array.constructor.name,array:Array.prototype.slice.call(e.array)});let n=this.attributes;for(let A in n){let l=n[A];t.data.attributes[A]=l.toJSON(t.data)}let s={},r=!1;for(let A in this.morphAttributes){let l=this.morphAttributes[A],c=[];for(let u=0,h=l.length;u<h;u++){let d=l[u];c.push(d.toJSON(t.data))}c.length>0&&(s[A]=c,r=!0)}r&&(t.data.morphAttributes=s,t.data.morphTargetsRelative=this.morphTargetsRelative);let a=this.groups;a.length>0&&(t.data.groups=JSON.parse(JSON.stringify(a)));let o=this.boundingSphere;return o!==null&&(t.data.boundingSphere=o.toJSON()),t}clone(){return new this.constructor().copy(this)}copy(t){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;let e={};this.name=t.name;let n=t.index;n!==null&&this.setIndex(n.clone());let s=t.attributes;for(let l in s){let c=s[l];this.setAttribute(l,c.clone(e))}let r=t.morphAttributes;for(let l in r){let c=[],u=r[l];for(let h=0,d=u.length;h<d;h++)c.push(u[h].clone(e));this.morphAttributes[l]=c}this.morphTargetsRelative=t.morphTargetsRelative;let a=t.groups;for(let l=0,c=a.length;l<c;l++){let u=a[l];this.addGroup(u.start,u.count,u.materialIndex)}let o=t.boundingBox;o!==null&&(this.boundingBox=o.clone());let A=t.boundingSphere;return A!==null&&(this.boundingSphere=A.clone()),this.drawRange.start=t.drawRange.start,this.drawRange.count=t.drawRange.count,this.userData=t.userData,this._transformed=t._transformed,this}dispose(){this.dispatchEvent({type:"dispose"})}};var Ro=new N,Nh=new N,Dh=new Yt,pn=class{constructor(t=new N(1,0,0),e=0){this.isPlane=!0,this.normal=t,this.constant=e}set(t,e){return this.normal.copy(t),this.constant=e,this}setComponents(t,e,n,s){return this.normal.set(t,e,n),this.constant=s,this}setFromNormalAndCoplanarPoint(t,e){return this.normal.copy(t),this.constant=-e.dot(this.normal),this}setFromCoplanarPoints(t,e,n){let s=Ro.subVectors(n,e).cross(Nh.subVectors(t,e)).normalize();return this.setFromNormalAndCoplanarPoint(s,t),this}copy(t){return this.normal.copy(t.normal),this.constant=t.constant,this}normalize(){let t=1/this.normal.length();return this.normal.multiplyScalar(t),this.constant*=t,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(t){return this.normal.dot(t)+this.constant}distanceToSphere(t){return this.distanceToPoint(t.center)-t.radius}projectPoint(t,e){return e.copy(t).addScaledVector(this.normal,-this.distanceToPoint(t))}intersectLine(t,e,n=!0){let s=t.delta(Ro),r=this.normal.dot(s);if(r===0)return this.distanceToPoint(t.start)===0?e.copy(t.start):null;let a=-(t.start.dot(this.normal)+this.constant)/r;return n===!0&&(a<0||a>1)?null:e.copy(t.start).addScaledVector(s,a)}intersectsLine(t){let e=this.distanceToPoint(t.start),n=this.distanceToPoint(t.end);return e<0&&n>0||n<0&&e>0}intersectsBox(t){return t.intersectsPlane(this)}intersectsSphere(t){return t.intersectsPlane(this)}coplanarPoint(t){return t.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(t,e){let n=e||Dh.getNormalMatrix(t),s=this.coplanarPoint(Ro).applyMatrix4(t),r=this.normal.applyMatrix3(n).normalize();return this.constant=-s.dot(r),this}translate(t){return this.constant-=t.dot(this.normal),this}equals(t){return t.normal.equals(this.normal)&&t.constant===this.constant}clone(){return new this.constructor().copy(this)}toJSON(){return{normal:this.normal.toArray(),constant:this.constant}}fromJSON(t){return this.normal.fromArray(t.normal),this.constant=t.constant,this}},Ph=0,jn=class extends bn{constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:Ph++}),this.uuid=ss(),this.name="",this.type="Material",this.blending=ts,this.side=ni,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=Zo,this.blendDst=qo,this.blendEquation=Mi,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new jt(0,0,0),this.blendAlpha=0,this.depthFunc=Vi,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=Jl,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=Ur,this.stencilZFail=Ur,this.stencilZPass=Ur,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.allowOverride=!0,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(t){this._alphaTest>0!=t>0&&this.version++,this._alphaTest=t}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(t){if(t!==void 0)for(let e in t){let n=t[e];if(n===void 0){Vt(`Material: parameter '${e}' has value of undefined.`);continue}let s=this[e];if(s===void 0){Vt(`Material: '${e}' is not a property of THREE.${this.type}.`);continue}s&&s.isColor?s.set(n):s&&s.isVector2&&n&&n.isVector2||s&&s.isEuler&&n&&n.isEuler||s&&s.isVector3&&n&&n.isVector3?s.copy(n):this[e]=n}}toJSON(t){let e=t===void 0||typeof t=="string";e&&(t={textures:{},images:{}});let n={metadata:{version:4.7,type:"Material",generator:"Material.toJSON"}};n.uuid=this.uuid,n.type=this.type,n.blending=this.blending,n.side=this.side,n.shadowSide=this.shadowSide,n.vertexColors=this.vertexColors,n.opacity=this.opacity,n.transparent=this.transparent,n.blendSrc=this.blendSrc,n.blendDst=this.blendDst,n.blendEquation=this.blendEquation,n.blendSrcAlpha=this.blendSrcAlpha,n.blendDstAlpha=this.blendDstAlpha,n.blendEquationAlpha=this.blendEquationAlpha,n.blendColor=this.blendColor.getHex(),n.blendAlpha=this.blendAlpha,n.depthFunc=this.depthFunc,n.depthTest=this.depthTest,n.depthWrite=this.depthWrite,n.colorWrite=this.colorWrite,n.clipIntersection=this.clipIntersection,n.clipShadows=this.clipShadows,n.stencilWriteMask=this.stencilWriteMask,n.stencilFunc=this.stencilFunc,n.stencilRef=this.stencilRef,n.stencilFuncMask=this.stencilFuncMask,n.stencilFail=this.stencilFail,n.stencilZFail=this.stencilZFail,n.stencilZPass=this.stencilZPass,n.stencilWrite=this.stencilWrite,n.polygonOffset=this.polygonOffset,n.polygonOffsetFactor=this.polygonOffsetFactor,n.polygonOffsetUnits=this.polygonOffsetUnits,n.dithering=this.dithering,n.alphaTest=this.alphaTest,n.alphaHash=this.alphaHash,n.alphaToCoverage=this.alphaToCoverage,n.premultipliedAlpha=this.premultipliedAlpha,n.forceSinglePass=this.forceSinglePass,n.allowOverride=this.allowOverride,n.visible=this.visible,n.toneMapped=this.toneMapped,n.name=this.name,this.color&&this.color.isColor&&(n.color=this.color.getHex()),this.roughness!==void 0&&(n.roughness=this.roughness),this.metalness!==void 0&&(n.metalness=this.metalness),this.sheen!==void 0&&(n.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(n.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(n.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(n.emissive=this.emissive.getHex()),this.emissiveIntensity!==void 0&&(n.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(n.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(n.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(n.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(n.shininess=this.shininess),this.clearcoat!==void 0&&(n.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(n.clearcoatRoughness=this.clearcoatRoughness),this.diffuseRoughness!==void 0&&(n.diffuseRoughness=this.diffuseRoughness),this.diffuseRoughnessMap&&this.diffuseRoughnessMap.isTexture&&(n.diffuseRoughnessMap=this.diffuseRoughnessMap.toJSON(t).uuid),this.clearcoatMap&&this.clearcoatMap.isTexture&&(n.clearcoatMap=this.clearcoatMap.toJSON(t).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(n.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(t).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(n.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(t).uuid,n.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.sheenColorMap&&this.sheenColorMap.isTexture&&(n.sheenColorMap=this.sheenColorMap.toJSON(t).uuid),this.sheenRoughnessMap&&this.sheenRoughnessMap.isTexture&&(n.sheenRoughnessMap=this.sheenRoughnessMap.toJSON(t).uuid),this.dispersion!==void 0&&(n.dispersion=this.dispersion),this.retroreflectivity!==void 0&&(n.retroreflectivity=this.retroreflectivity),this.iridescence!==void 0&&(n.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(n.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessMinimum!==void 0&&(n.iridescenceThicknessMinimum=this.iridescenceThicknessMinimum),this.iridescenceThicknessMaximum!==void 0&&(n.iridescenceThicknessMaximum=this.iridescenceThicknessMaximum),this.iridescenceMap&&this.iridescenceMap.isTexture&&(n.iridescenceMap=this.iridescenceMap.toJSON(t).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(n.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(t).uuid),this.anisotropy!==void 0&&(n.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(n.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(n.anisotropyMap=this.anisotropyMap.toJSON(t).uuid),this.map&&this.map.isTexture&&(n.map=this.map.toJSON(t).uuid),this.matcap&&this.matcap.isTexture&&(n.matcap=this.matcap.toJSON(t).uuid),this.alphaMap&&this.alphaMap.isTexture&&(n.alphaMap=this.alphaMap.toJSON(t).uuid),this.lightMap&&this.lightMap.isTexture&&(n.lightMap=this.lightMap.toJSON(t).uuid,n.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(n.aoMap=this.aoMap.toJSON(t).uuid,n.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(n.bumpMap=this.bumpMap.toJSON(t).uuid,n.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(n.normalMap=this.normalMap.toJSON(t).uuid,n.normalMapType=this.normalMapType,n.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(n.displacementMap=this.displacementMap.toJSON(t).uuid,n.displacementScale=this.displacementScale,n.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(n.roughnessMap=this.roughnessMap.toJSON(t).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(n.metalnessMap=this.metalnessMap.toJSON(t).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(n.emissiveMap=this.emissiveMap.toJSON(t).uuid),this.specularMap&&this.specularMap.isTexture&&(n.specularMap=this.specularMap.toJSON(t).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(n.specularIntensityMap=this.specularIntensityMap.toJSON(t).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(n.specularColorMap=this.specularColorMap.toJSON(t).uuid),this.envMap&&this.envMap.isTexture&&(n.envMap=this.envMap.toJSON(t).uuid,this.combine!==void 0&&(n.combine=this.combine)),this.envMapRotation!==void 0&&(n.envMapRotation=this.envMapRotation.toArray()),this.envMapIntensity!==void 0&&(n.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(n.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(n.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(n.gradientMap=this.gradientMap.toJSON(t).uuid),this.transmission!==void 0&&(n.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(n.transmissionMap=this.transmissionMap.toJSON(t).uuid),this.thickness!==void 0&&(n.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(n.thicknessMap=this.thicknessMap.toJSON(t).uuid),this.attenuationDistance!==void 0&&(n.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(n.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(n.size=this.size),this.sizeAttenuation!==void 0&&(n.sizeAttenuation=this.sizeAttenuation),Array.isArray(this.clippingPlanes)&&this.clippingPlanes.length>0&&(n.clippingPlanes=this.clippingPlanes.map(r=>r.toJSON())),this.rotation!==void 0&&(n.rotation=this.rotation),this.depthPacking!==void 0&&(n.depthPacking=this.depthPacking),this.linewidth!==void 0&&(n.linewidth=this.linewidth),this.linecap!==void 0&&(n.linecap=this.linecap),this.linejoin!==void 0&&(n.linejoin=this.linejoin),this.dashSize!==void 0&&(n.dashSize=this.dashSize),this.gapSize!==void 0&&(n.gapSize=this.gapSize),this.scale!==void 0&&(n.scale=this.scale),this.wireframe!==void 0&&(n.wireframe=this.wireframe),this.wireframeLinewidth!==void 0&&(n.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!==void 0&&(n.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!==void 0&&(n.wireframeLinejoin=this.wireframeLinejoin),this.flatShading!==void 0&&(n.flatShading=this.flatShading),this.fog!==void 0&&(n.fog=this.fog),Object.keys(this.userData).length>0&&(n.userData=this.userData);function s(r){let a=[];for(let o in r){let A=r[o];delete A.metadata,a.push(A)}return a}if(e){let r=s(t.textures),a=s(t.images);r.length>0&&(n.textures=r),a.length>0&&(n.images=a)}return n}fromJSON(t,e){if(t.uuid!==void 0&&(this.uuid=t.uuid),t.name!==void 0&&(this.name=t.name),t.color!==void 0&&this.color!==void 0&&this.color.setHex(t.color),t.roughness!==void 0&&(this.roughness=t.roughness),t.metalness!==void 0&&(this.metalness=t.metalness),t.sheen!==void 0&&(this.sheen=t.sheen),t.sheenColor!==void 0&&(this.sheenColor=new jt().setHex(t.sheenColor)),t.sheenRoughness!==void 0&&(this.sheenRoughness=t.sheenRoughness),t.emissive!==void 0&&this.emissive!==void 0&&this.emissive.setHex(t.emissive),t.specular!==void 0&&this.specular!==void 0&&this.specular.setHex(t.specular),t.specularIntensity!==void 0&&(this.specularIntensity=t.specularIntensity),t.specularColor!==void 0&&this.specularColor!==void 0&&this.specularColor.setHex(t.specularColor),t.shininess!==void 0&&(this.shininess=t.shininess),t.clearcoat!==void 0&&(this.clearcoat=t.clearcoat),t.clearcoatRoughness!==void 0&&(this.clearcoatRoughness=t.clearcoatRoughness),t.diffuseRoughness!==void 0&&(this.diffuseRoughness=t.diffuseRoughness),t.dispersion!==void 0&&(this.dispersion=t.dispersion),t.retroreflectivity!==void 0&&(this.retroreflectivity=t.retroreflectivity),t.iridescence!==void 0&&(this.iridescence=t.iridescence),t.iridescenceIOR!==void 0&&(this.iridescenceIOR=t.iridescenceIOR),t.iridescenceThicknessMinimum!==void 0&&(this.iridescenceThicknessMinimum=t.iridescenceThicknessMinimum),t.iridescenceThicknessMaximum!==void 0&&(this.iridescenceThicknessMaximum=t.iridescenceThicknessMaximum),t.iridescenceThicknessRange!==void 0&&(this.iridescenceThicknessMinimum=t.iridescenceThicknessRange[0],this.iridescenceThicknessMaximum=t.iridescenceThicknessRange[1]),t.transmission!==void 0&&(this.transmission=t.transmission),t.thickness!==void 0&&(this.thickness=t.thickness),t.attenuationDistance!==void 0&&(this.attenuationDistance=t.attenuationDistance),t.attenuationColor!==void 0&&this.attenuationColor!==void 0&&this.attenuationColor.setHex(t.attenuationColor),t.anisotropy!==void 0&&(this.anisotropy=t.anisotropy),t.anisotropyRotation!==void 0&&(this.anisotropyRotation=t.anisotropyRotation),t.fog!==void 0&&(this.fog=t.fog),t.flatShading!==void 0&&(this.flatShading=t.flatShading),t.blending!==void 0&&(this.blending=t.blending),t.combine!==void 0&&(this.combine=t.combine),t.side!==void 0&&(this.side=t.side),t.shadowSide!==void 0&&(this.shadowSide=t.shadowSide),t.opacity!==void 0&&(this.opacity=t.opacity),t.transparent!==void 0&&(this.transparent=t.transparent),t.alphaTest!==void 0&&(this.alphaTest=t.alphaTest),t.alphaHash!==void 0&&(this.alphaHash=t.alphaHash),t.depthFunc!==void 0&&(this.depthFunc=t.depthFunc),t.depthTest!==void 0&&(this.depthTest=t.depthTest),t.depthWrite!==void 0&&(this.depthWrite=t.depthWrite),t.colorWrite!==void 0&&(this.colorWrite=t.colorWrite),t.clippingPlanes!==void 0&&(this.clippingPlanes=t.clippingPlanes.map(n=>new pn().fromJSON(n))),t.clipIntersection!==void 0&&(this.clipIntersection=t.clipIntersection),t.clipShadows!==void 0&&(this.clipShadows=t.clipShadows),t.depthPacking!==void 0&&(this.depthPacking=t.depthPacking),t.blendSrc!==void 0&&(this.blendSrc=t.blendSrc),t.blendDst!==void 0&&(this.blendDst=t.blendDst),t.blendEquation!==void 0&&(this.blendEquation=t.blendEquation),t.blendSrcAlpha!==void 0&&(this.blendSrcAlpha=t.blendSrcAlpha),t.blendDstAlpha!==void 0&&(this.blendDstAlpha=t.blendDstAlpha),t.blendEquationAlpha!==void 0&&(this.blendEquationAlpha=t.blendEquationAlpha),t.blendColor!==void 0&&this.blendColor!==void 0&&this.blendColor.setHex(t.blendColor),t.blendAlpha!==void 0&&(this.blendAlpha=t.blendAlpha),t.stencilWriteMask!==void 0&&(this.stencilWriteMask=t.stencilWriteMask),t.stencilFunc!==void 0&&(this.stencilFunc=t.stencilFunc),t.stencilRef!==void 0&&(this.stencilRef=t.stencilRef),t.stencilFuncMask!==void 0&&(this.stencilFuncMask=t.stencilFuncMask),t.stencilFail!==void 0&&(this.stencilFail=t.stencilFail),t.stencilZFail!==void 0&&(this.stencilZFail=t.stencilZFail),t.stencilZPass!==void 0&&(this.stencilZPass=t.stencilZPass),t.stencilWrite!==void 0&&(this.stencilWrite=t.stencilWrite),t.wireframe!==void 0&&(this.wireframe=t.wireframe),t.wireframeLinewidth!==void 0&&(this.wireframeLinewidth=t.wireframeLinewidth),t.wireframeLinecap!==void 0&&(this.wireframeLinecap=t.wireframeLinecap),t.wireframeLinejoin!==void 0&&(this.wireframeLinejoin=t.wireframeLinejoin),t.rotation!==void 0&&(this.rotation=t.rotation),t.linewidth!==void 0&&(this.linewidth=t.linewidth),t.linecap!==void 0&&(this.linecap=t.linecap),t.linejoin!==void 0&&(this.linejoin=t.linejoin),t.dashSize!==void 0&&(this.dashSize=t.dashSize),t.gapSize!==void 0&&(this.gapSize=t.gapSize),t.scale!==void 0&&(this.scale=t.scale),t.polygonOffset!==void 0&&(this.polygonOffset=t.polygonOffset),t.polygonOffsetFactor!==void 0&&(this.polygonOffsetFactor=t.polygonOffsetFactor),t.polygonOffsetUnits!==void 0&&(this.polygonOffsetUnits=t.polygonOffsetUnits),t.dithering!==void 0&&(this.dithering=t.dithering),t.alphaToCoverage!==void 0&&(this.alphaToCoverage=t.alphaToCoverage),t.premultipliedAlpha!==void 0&&(this.premultipliedAlpha=t.premultipliedAlpha),t.forceSinglePass!==void 0&&(this.forceSinglePass=t.forceSinglePass),t.allowOverride!==void 0&&(this.allowOverride=t.allowOverride),t.visible!==void 0&&(this.visible=t.visible),t.toneMapped!==void 0&&(this.toneMapped=t.toneMapped),t.userData!==void 0&&(this.userData=t.userData),t.vertexColors!==void 0&&(typeof t.vertexColors=="number"?this.vertexColors=t.vertexColors>0:this.vertexColors=t.vertexColors),t.size!==void 0&&(this.size=t.size),t.sizeAttenuation!==void 0&&(this.sizeAttenuation=t.sizeAttenuation),t.map!==void 0&&(this.map=e[t.map]||null),t.matcap!==void 0&&(this.matcap=e[t.matcap]||null),t.alphaMap!==void 0&&(this.alphaMap=e[t.alphaMap]||null),t.bumpMap!==void 0&&(this.bumpMap=e[t.bumpMap]||null),t.bumpScale!==void 0&&(this.bumpScale=t.bumpScale),t.normalMap!==void 0&&(this.normalMap=e[t.normalMap]||null),t.normalMapType!==void 0&&(this.normalMapType=t.normalMapType),t.normalScale!==void 0){let n=t.normalScale;Array.isArray(n)===!1&&(n=[n,n]),this.normalScale=new yt().fromArray(n)}return t.displacementMap!==void 0&&(this.displacementMap=e[t.displacementMap]||null),t.displacementScale!==void 0&&(this.displacementScale=t.displacementScale),t.displacementBias!==void 0&&(this.displacementBias=t.displacementBias),t.roughnessMap!==void 0&&(this.roughnessMap=e[t.roughnessMap]||null),t.metalnessMap!==void 0&&(this.metalnessMap=e[t.metalnessMap]||null),t.emissiveMap!==void 0&&(this.emissiveMap=e[t.emissiveMap]||null),t.emissiveIntensity!==void 0&&(this.emissiveIntensity=t.emissiveIntensity),t.specularMap!==void 0&&(this.specularMap=e[t.specularMap]||null),t.specularIntensityMap!==void 0&&(this.specularIntensityMap=e[t.specularIntensityMap]||null),t.specularColorMap!==void 0&&(this.specularColorMap=e[t.specularColorMap]||null),t.envMap!==void 0&&(this.envMap=e[t.envMap]||null),t.envMapRotation!==void 0&&this.envMapRotation.fromArray(t.envMapRotation),t.envMapIntensity!==void 0&&(this.envMapIntensity=t.envMapIntensity),t.reflectivity!==void 0&&(this.reflectivity=t.reflectivity),t.refractionRatio!==void 0&&(this.refractionRatio=t.refractionRatio),t.lightMap!==void 0&&(this.lightMap=e[t.lightMap]||null),t.lightMapIntensity!==void 0&&(this.lightMapIntensity=t.lightMapIntensity),t.aoMap!==void 0&&(this.aoMap=e[t.aoMap]||null),t.aoMapIntensity!==void 0&&(this.aoMapIntensity=t.aoMapIntensity),t.gradientMap!==void 0&&(this.gradientMap=e[t.gradientMap]||null),t.clearcoatMap!==void 0&&(this.clearcoatMap=e[t.clearcoatMap]||null),t.clearcoatRoughnessMap!==void 0&&(this.clearcoatRoughnessMap=e[t.clearcoatRoughnessMap]||null),t.clearcoatNormalMap!==void 0&&(this.clearcoatNormalMap=e[t.clearcoatNormalMap]||null),t.clearcoatNormalScale!==void 0&&(this.clearcoatNormalScale=new yt().fromArray(t.clearcoatNormalScale)),t.diffuseRoughnessMap!==void 0&&(this.diffuseRoughnessMap=e[t.diffuseRoughnessMap]||null),t.iridescenceMap!==void 0&&(this.iridescenceMap=e[t.iridescenceMap]||null),t.iridescenceThicknessMap!==void 0&&(this.iridescenceThicknessMap=e[t.iridescenceThicknessMap]||null),t.transmissionMap!==void 0&&(this.transmissionMap=e[t.transmissionMap]||null),t.thicknessMap!==void 0&&(this.thicknessMap=e[t.thicknessMap]||null),t.anisotropyMap!==void 0&&(this.anisotropyMap=e[t.anisotropyMap]||null),t.sheenColorMap!==void 0&&(this.sheenColorMap=e[t.sheenColorMap]||null),t.sheenRoughnessMap!==void 0&&(this.sheenRoughnessMap=e[t.sheenRoughnessMap]||null),this}clone(){return new this.constructor().copy(this)}copy(t){this.name=t.name,this.blending=t.blending,this.side=t.side,this.vertexColors=t.vertexColors,this.opacity=t.opacity,this.transparent=t.transparent,this.blendSrc=t.blendSrc,this.blendDst=t.blendDst,this.blendEquation=t.blendEquation,this.blendSrcAlpha=t.blendSrcAlpha,this.blendDstAlpha=t.blendDstAlpha,this.blendEquationAlpha=t.blendEquationAlpha,this.blendColor.copy(t.blendColor),this.blendAlpha=t.blendAlpha,this.depthFunc=t.depthFunc,this.depthTest=t.depthTest,this.depthWrite=t.depthWrite,this.stencilWriteMask=t.stencilWriteMask,this.stencilFunc=t.stencilFunc,this.stencilRef=t.stencilRef,this.stencilFuncMask=t.stencilFuncMask,this.stencilFail=t.stencilFail,this.stencilZFail=t.stencilZFail,this.stencilZPass=t.stencilZPass,this.stencilWrite=t.stencilWrite;let e=t.clippingPlanes,n=null;if(e!==null){let s=e.length;n=new Array(s);for(let r=0;r!==s;++r)n[r]=e[r].clone()}return this.clippingPlanes=n,this.clipIntersection=t.clipIntersection,this.clipShadows=t.clipShadows,this.shadowSide=t.shadowSide,this.colorWrite=t.colorWrite,this.precision=t.precision,this.polygonOffset=t.polygonOffset,this.polygonOffsetFactor=t.polygonOffsetFactor,this.polygonOffsetUnits=t.polygonOffsetUnits,this.dithering=t.dithering,this.alphaTest=t.alphaTest,this.alphaHash=t.alphaHash,this.alphaToCoverage=t.alphaToCoverage,this.premultipliedAlpha=t.premultipliedAlpha,this.forceSinglePass=t.forceSinglePass,this.allowOverride=t.allowOverride,this.visible=t.visible,this.toneMapped=t.toneMapped,this.userData=JSON.parse(JSON.stringify(t.userData)),this}dispose(){this.dispatchEvent({type:"dispose"})}set needsUpdate(t){t===!0&&this.version++}};var Dn=new N,Io=new N,fr=new N,pr=new N,Yr=class{constructor(t=new N,e=new N(0,0,-1)){this.origin=t,this.direction=e}set(t,e){return this.origin.copy(t),this.direction.copy(e),this}copy(t){return this.origin.copy(t.origin),this.direction.copy(t.direction),this}at(t,e){return e.copy(this.origin).addScaledVector(this.direction,t)}lookAt(t){return this.direction.copy(t).sub(this.origin).normalize(),this}recast(t){return this.origin.copy(this.at(t,Dn)),this}closestPointToPoint(t,e){e.subVectors(t,this.origin);let n=e.dot(this.direction);return n<0?e.copy(this.origin):e.copy(this.origin).addScaledVector(this.direction,n)}distanceToPoint(t){return Math.sqrt(this.distanceSqToPoint(t))}distanceSqToPoint(t){let e=Dn.subVectors(t,this.origin).dot(this.direction);return e<0?this.origin.distanceToSquared(t):(Dn.copy(this.origin).addScaledVector(this.direction,e),Dn.distanceToSquared(t))}distanceSqToSegment(t,e,n,s){Io.copy(t).add(e).multiplyScalar(.5),fr.copy(e).sub(t).normalize(),pr.copy(this.origin).sub(Io);let r=t.distanceTo(e)*.5,a=-this.direction.dot(fr),o=pr.dot(this.direction),A=-pr.dot(fr),l=pr.lengthSq(),c=Math.abs(1-a*a),u,h,d,m;if(c>0)if(u=a*A-o,h=a*o-A,m=r*c,u>=0)if(h>=-m)if(h<=m){let S=1/c;u*=S,h*=S,d=u*(u+a*h+2*o)+h*(a*u+h+2*A)+l}else h=r,u=Math.max(0,-(a*h+o)),d=-u*u+h*(h+2*A)+l;else h=-r,u=Math.max(0,-(a*h+o)),d=-u*u+h*(h+2*A)+l;else h<=-m?(u=Math.max(0,-(-a*r+o)),h=u>0?-r:Math.min(Math.max(-r,-A),r),d=-u*u+h*(h+2*A)+l):h<=m?(u=0,h=Math.min(Math.max(-r,-A),r),d=h*(h+2*A)+l):(u=Math.max(0,-(a*r+o)),h=u>0?r:Math.min(Math.max(-r,-A),r),d=-u*u+h*(h+2*A)+l);else h=a>0?-r:r,u=Math.max(0,-(a*h+o)),d=-u*u+h*(h+2*A)+l;return n&&n.copy(this.origin).addScaledVector(this.direction,u),s&&s.copy(Io).addScaledVector(fr,h),d}intersectSphere(t,e){if(t.radius<0)return null;Dn.subVectors(t.center,this.origin);let n=Dn.dot(this.direction),s=Dn.dot(Dn)-n*n,r=t.radius*t.radius;if(s>r)return null;let a=Math.sqrt(r-s),o=n-a,A=n+a;return A<0?null:o<0?this.at(A,e):this.at(o,e)}intersectsSphere(t){return t.radius<0?!1:this.distanceSqToPoint(t.center)<=t.radius*t.radius}distanceToPlane(t){let e=t.normal.dot(this.direction);if(e===0)return t.distanceToPoint(this.origin)===0?0:null;let n=-(this.origin.dot(t.normal)+t.constant)/e;return n>=0?n:null}intersectPlane(t,e){let n=this.distanceToPlane(t);return n===null?null:this.at(n,e)}intersectsPlane(t){let e=t.distanceToPoint(this.origin);return e===0||t.normal.dot(this.direction)*e<0}intersectBox(t,e){let n,s,r,a,o,A,l=1/this.direction.x,c=1/this.direction.y,u=1/this.direction.z,h=this.origin;return l>=0?(n=(t.min.x-h.x)*l,s=(t.max.x-h.x)*l):(n=(t.max.x-h.x)*l,s=(t.min.x-h.x)*l),c>=0?(r=(t.min.y-h.y)*c,a=(t.max.y-h.y)*c):(r=(t.max.y-h.y)*c,a=(t.min.y-h.y)*c),n>a||r>s||((r>n||isNaN(n))&&(n=r),(a<s||isNaN(s))&&(s=a),u>=0?(o=(t.min.z-h.z)*u,A=(t.max.z-h.z)*u):(o=(t.max.z-h.z)*u,A=(t.min.z-h.z)*u),n>A||o>s)||((o>n||n!==n)&&(n=o),(A<s||s!==s)&&(s=A),s<0)?null:this.at(n>=0?n:s,e)}intersectsBox(t){return this.intersectBox(t,Dn)!==null}intersectTriangle(t,e,n,s,r){let a=this.origin,o=this.direction,A=o.x,l=o.y,c=o.z,u=t.x-a.x,h=t.y-a.y,d=t.z-a.z,m=e.x-a.x,S=e.y-a.y,f=e.z-a.z,p=n.x-a.x,M=n.y-a.y,E=n.z-a.z,v=Math.abs(A),R=Math.abs(l),T=Math.abs(c),g,_,D,w,U,O,z,I,G,q,V,nt;if(v>=R&&v>=T?(D=A,O=u,G=m,nt=p,A>=0?(g=l,_=c,w=h,U=d,z=S,I=f,q=M,V=E):(g=c,_=l,w=d,U=h,z=f,I=S,q=E,V=M)):R>=T?(D=l,O=h,G=S,nt=M,l>=0?(g=c,_=A,w=d,U=u,z=f,I=m,q=E,V=p):(g=A,_=c,w=u,U=d,z=m,I=f,q=p,V=E)):(D=c,O=d,G=f,nt=E,c>=0?(g=A,_=l,w=u,U=h,z=m,I=S,q=p,V=M):(g=l,_=A,w=h,U=u,z=S,I=m,q=M,V=p)),D===0)return null;let H=g/D,tt=_/D,et=1/D,Et=w-H*O,Lt=U-tt*O,Y=z-H*G,ht=I-tt*G,bt=q-H*nt,Nt=V-tt*nt,gt=bt*ht-Nt*Y,Dt=Et*Nt-Lt*bt,ae=Y*Lt-ht*Et;if(s){if(gt<0||Dt<0||ae<0)return null}else if((gt<0||Dt<0||ae<0)&&(gt>0||Dt>0||ae>0))return null;let Bt=gt+Dt+ae;if(Bt===0)return null;let Wt=et*(gt*O+Dt*G+ae*nt);return(Bt>0?Wt<0:Wt>0)?null:this.at(Wt/Bt,r)}applyMatrix4(t){return this.origin.applyMatrix4(t),this.direction.transformDirection(t),this}equals(t){return t.origin.equals(this.origin)&&t.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}},Xi=class extends jn{constructor(t){super(),this.isMeshBasicMaterial=!0,this.type="MeshBasicMaterial",this.color=new jt(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new On,this.combine=Jo,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.color.copy(t.color),this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.specularMap=t.specularMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.envMapRotation.copy(t.envMapRotation),this.combine=t.combine,this.reflectivity=t.reflectivity,this.refractionRatio=t.refractionRatio,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.fog=t.fog,this}},al=new ce,ci=new Yr,mr=new Tn,ol=new N,gr=new N,xr=new N,yr=new N,Co=new N,Sr=new N,Al=new N,vr=new N,xe=class extends on{constructor(t=new Xe,e=new Xi){super(),this.isMesh=!0,this.type="Mesh",this.geometry=t,this.material=e,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.count=1,this.updateMorphTargets()}copy(t,e){return super.copy(t,e),t.morphTargetInfluences!==void 0?this.morphTargetInfluences=t.morphTargetInfluences.slice():this.morphTargetInfluences=void 0,t.morphTargetDictionary!==void 0?this.morphTargetDictionary=Object.assign({},t.morphTargetDictionary):this.morphTargetDictionary=void 0,this.material=Array.isArray(t.material)?t.material.slice():t.material,this.geometry=t.geometry,this}updateMorphTargets(){let e=this.geometry.morphAttributes,n=Object.keys(e);if(n.length>0){let s=e[n[0]];if(s!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let r=0,a=s.length;r<a;r++){let o=s[r].name||String(r);this.morphTargetInfluences.push(0),this.morphTargetDictionary[o]=r}}}}getVertexPosition(t,e){let n=this.geometry,s=n.attributes.position,r=n.morphAttributes.position,a=n.morphTargetsRelative;e.fromBufferAttribute(s,t);let o=this.morphTargetInfluences;if(r&&o){Sr.set(0,0,0);for(let A=0,l=r.length;A<l;A++){let c=o[A],u=r[A];c!==0&&(Co.fromBufferAttribute(u,t),a?Sr.addScaledVector(Co,c):Sr.addScaledVector(Co.sub(e),c))}e.add(Sr)}return e}intersectsFrustum(t){return t.intersectsObject(this)}raycast(t,e){let n=this.geometry,s=this.material,r=this.matrixWorld;s!==void 0&&(n.boundingSphere===null&&n.computeBoundingSphere(),mr.copy(n.boundingSphere),mr.applyMatrix4(r),ci.copy(t.ray).recast(t.near),!(mr.containsPoint(ci.origin)===!1&&(ci.intersectSphere(mr,ol)===null||ci.origin.distanceToSquared(ol)>(t.far-t.near)**2))&&(al.copy(r).invert(),ci.copy(t.ray).applyMatrix4(al),!(n.boundingBox!==null&&ci.intersectsBox(n.boundingBox)===!1)&&this._computeIntersections(t,e,ci)))}_computeIntersections(t,e,n){let s,r=this.geometry,a=this.material,o=r.index,A=r.attributes.position,l=r.attributes.uv,c=r.attributes.uv1,u=r.attributes.normal,h=r.groups,d=r.drawRange;if(o!==null)if(Array.isArray(a))for(let m=0,S=h.length;m<S;m++){let f=h[m],p=a[f.materialIndex],M=Math.max(f.start,d.start),E=Math.min(o.count,Math.min(f.start+f.count,d.start+d.count));for(let v=M,R=E;v<R;v+=3){let T=o.getX(v),g=o.getX(v+1),_=o.getX(v+2);s=Mr(this,p,t,n,l,c,u,T,g,_),s&&(s.faceIndex=Math.floor(v/3),s.face.materialIndex=f.materialIndex,e.push(s))}}else{let m=Math.max(0,d.start),S=Math.min(o.count,d.start+d.count);for(let f=m,p=S;f<p;f+=3){let M=o.getX(f),E=o.getX(f+1),v=o.getX(f+2);s=Mr(this,a,t,n,l,c,u,M,E,v),s&&(s.faceIndex=Math.floor(f/3),e.push(s))}}else if(A!==void 0)if(Array.isArray(a))for(let m=0,S=h.length;m<S;m++){let f=h[m],p=a[f.materialIndex],M=Math.max(f.start,d.start),E=Math.min(A.count,Math.min(f.start+f.count,d.start+d.count));for(let v=M,R=E;v<R;v+=3){let T=v,g=v+1,_=v+2;s=Mr(this,p,t,n,l,c,u,T,g,_),s&&(s.faceIndex=Math.floor(v/3),s.face.materialIndex=f.materialIndex,e.push(s))}}else{let m=Math.max(0,d.start),S=Math.min(A.count,d.start+d.count);for(let f=m,p=S;f<p;f+=3){let M=f,E=f+1,v=f+2;s=Mr(this,a,t,n,l,c,u,M,E,v),s&&(s.faceIndex=Math.floor(f/3),e.push(s))}}}};function Bh(i,t,e,n,s,r,a,o){let A;if(t.side===We?A=n.intersectTriangle(a,r,s,!0,o):A=n.intersectTriangle(s,r,a,t.side===ni,o),A===null)return null;vr.copy(o),vr.applyMatrix4(i.matrixWorld);let l=e.ray.origin.distanceTo(vr);return l<e.near||l>e.far?null:{distance:l,point:vr.clone(),object:i}}function Mr(i,t,e,n,s,r,a,o,A,l){i.getVertexPosition(o,gr),i.getVertexPosition(A,xr),i.getVertexPosition(l,yr);let c=Bh(i,t,e,n,gr,xr,yr,Al);if(c){let u=new N;Qn.getBarycoord(Al,gr,xr,yr,u),s&&(c.uv=Qn.getInterpolatedAttribute(s,o,A,l,u,new yt)),r&&(c.uv1=Qn.getInterpolatedAttribute(r,o,A,l,u,new yt)),a&&(c.normal=Qn.getInterpolatedAttribute(a,o,A,l,u,new N),c.normal.dot(n.direction)>0&&c.normal.multiplyScalar(-1));let h={a:o,b:A,c:l,normal:new N,materialIndex:0};Qn.getNormal(gr,xr,yr,h.normal),c.face=h,c.barycoord=u}return c}var pi=class extends Ve{constructor(t=null,e=1,n=1,s,r,a,o,A,l=Re,c=Re,u,h){super(null,a,o,A,l,c,s,r,u,h),this.isDataTexture=!0,this.image={data:t,width:e,height:n},this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}};var mn=class extends Je{constructor(t,e,n,s=1){super(t,e,n),this.isInstancedBufferAttribute=!0,this.meshPerAttribute=s}copy(t){return super.copy(t),this.meshPerAttribute=t.meshPerAttribute,this}toJSON(){let t=super.toJSON();return t.meshPerAttribute=this.meshPerAttribute,t.isInstancedBufferAttribute=!0,t}},Pi=new ce,ll=new ce,_r=[],cl=new En,Oh=new ce,ms=new xe,gs=new Tn,kn=class extends xe{constructor(t,e,n){super(t,e),this.isInstancedMesh=!0,this.instanceMatrix=new mn(new Float32Array(n*16),16),this.instanceColor=null,this.morphTexture=null,this.count=n,this.boundingBox=null,this.boundingSphere=null;for(let s=0;s<n;s++)this.setMatrixAt(s,Oh)}computeBoundingBox(){let t=this.geometry,e=this.count;this.boundingBox===null&&(this.boundingBox=new En),t.boundingBox===null&&t.computeBoundingBox(),this.boundingBox.makeEmpty();for(let n=0;n<e;n++)this.getMatrixAt(n,Pi),cl.copy(t.boundingBox).applyMatrix4(Pi),this.boundingBox.union(cl)}computeBoundingSphere(){let t=this.geometry,e=this.count;this.boundingSphere===null&&(this.boundingSphere=new Tn),t.boundingSphere===null&&t.computeBoundingSphere(),this.boundingSphere.makeEmpty();for(let n=0;n<e;n++)this.getMatrixAt(n,Pi),gs.copy(t.boundingSphere).applyMatrix4(Pi),this.boundingSphere.union(gs)}copy(t,e){return super.copy(t,e),this.instanceMatrix.copy(t.instanceMatrix),this.morphTexture=t.morphTexture!==null?t.morphTexture.clone():null,this.instanceColor=t.instanceColor!==null?t.instanceColor.clone():null,this.count=t.count,this.boundingBox=t.boundingBox!==null?t.boundingBox.clone():null,this.boundingSphere=t.boundingSphere!==null?t.boundingSphere.clone():null,this}getColorAt(t,e){return this.instanceColor===null?e.setRGB(1,1,1):e.fromArray(this.instanceColor.array,t*3)}getMatrixAt(t,e){return e.fromArray(this.instanceMatrix.array,t*16)}getMorphAt(t,e){let n=e.morphTargetInfluences,s=this.morphTexture.source.data.data,r=n.length+1,a=t*r+1;for(let o=0;o<n.length;o++)n[o]=s[a+o]}raycast(t,e){let n=this.matrixWorld,s=this.count;if(ms.geometry=this.geometry,ms.material=this.material,ms.material!==void 0&&(this.boundingSphere===null&&this.computeBoundingSphere(),gs.copy(this.boundingSphere),gs.applyMatrix4(n),t.ray.intersectsSphere(gs)!==!1))for(let r=0;r<s;r++){this.getMatrixAt(r,Pi),ll.multiplyMatrices(n,Pi),ms.matrixWorld=ll,ms.raycast(t,_r);for(let a=0,o=_r.length;a<o;a++){let A=_r[a];A.instanceId=r,A.object=this,e.push(A)}_r.length=0}}setColorAt(t,e){return this.instanceColor===null&&(this.instanceColor=new mn(new Float32Array(this.instanceMatrix.count*3).fill(1),3)),e.toArray(this.instanceColor.array,t*3),this}setMatrixAt(t,e){return e.toArray(this.instanceMatrix.array,t*16),this}setMorphAt(t,e){let n=e.morphTargetInfluences,s=n.length+1;this.morphTexture===null&&(this.morphTexture=new pi(new Float32Array(s*this.count),s,this.count,Sa,cn));let r=this.morphTexture.source.data.data,a=0;for(let l=0;l<n.length;l++)a+=n[l];let o=this.geometry.morphTargetsRelative?1:1-a,A=s*t;return r[A]=o,r.set(n,A+1),this}updateMorphTargets(){}dispose(){super.dispose(),this.instanceMatrix.dispose(),this.instanceColor!==null&&this.instanceColor.dispose(),this.morphTexture!==null&&(this.morphTexture.dispose(),this.morphTexture=null)}},hi=new Tn,kh=new yt(.5,.5),br=new N,mi=class{constructor(t=new pn,e=new pn,n=new pn,s=new pn,r=new pn,a=new pn){this.planes=[t,e,n,s,r,a]}set(t,e,n,s,r,a){let o=this.planes;return o[0].copy(t),o[1].copy(e),o[2].copy(n),o[3].copy(s),o[4].copy(r),o[5].copy(a),this}copy(t){let e=this.planes;for(let n=0;n<6;n++)e[n].copy(t.planes[n]);return this}setFromProjectionMatrix(t,e=rn,n=!1){let s=this.planes,r=t.elements,a=r[0],o=r[1],A=r[2],l=r[3],c=r[4],u=r[5],h=r[6],d=r[7],m=r[8],S=r[9],f=r[10],p=r[11],M=r[12],E=r[13],v=r[14],R=r[15];if(s[0].setComponents(l-a,d-c,p-m,R-M).normalize(),s[1].setComponents(l+a,d+c,p+m,R+M).normalize(),s[2].setComponents(l+o,d+u,p+S,R+E).normalize(),s[3].setComponents(l-o,d-u,p-S,R-E).normalize(),n)s[4].setComponents(A,h,f,v).normalize(),s[5].setComponents(l-A,d-h,p-f,R-v).normalize();else if(s[4].setComponents(l-A,d-h,p-f,R-v).normalize(),e===rn)s[5].setComponents(l+A,d+h,p+f,R+v).normalize();else if(e===Es)s[5].setComponents(A,h,f,v).normalize();else throw new Error("THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: "+e);return this}intersectsObject(t){if(t.boundingSphere!==void 0)t.boundingSphere===null&&t.computeBoundingSphere(),hi.copy(t.boundingSphere).applyMatrix4(t.matrixWorld);else{let e=t.geometry;e.boundingSphere===null&&e.computeBoundingSphere(),hi.copy(e.boundingSphere).applyMatrix4(t.matrixWorld)}return this.intersectsSphere(hi)}intersectsSprite(t){hi.center.set(0,0,0);let e=kh.distanceTo(t.center);return hi.radius=.7071067811865476+e,hi.applyMatrix4(t.matrixWorld),this.intersectsSphere(hi)}intersectsSphere(t){let e=this.planes,n=t.center,s=-t.radius;for(let r=0;r<6;r++)if(e[r].distanceToPoint(n)<s)return!1;return!0}intersectsBox(t){let e=this.planes;for(let n=0;n<6;n++){let s=e[n];if(br.x=s.normal.x>0?t.max.x:t.min.x,br.y=s.normal.y>0?t.max.y:t.min.y,br.z=s.normal.z>0?t.max.z:t.min.z,s.distanceToPoint(br)<0)return!1}return!0}containsPoint(t){let e=this.planes;for(let n=0;n<6;n++)if(e[n].distanceToPoint(t)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}},hl=new ce,Xr=class i{constructor(){this.coordinateSystem=rn,this._frustums=[],this._count=0}setFromArrayCamera(t){let e=t.cameras,n=this._frustums;for(let s=0;s<e.length;s++){let r=e[s];hl.multiplyMatrices(r.projectionMatrix,r.matrixWorldInverse),n[s]===void 0&&(n[s]=new mi),n[s].setFromProjectionMatrix(hl,r.coordinateSystem,r.reversedDepth)}return this._count=e.length,this}getFrustum(t){return this._frustums[t]}intersectsObject(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsObject(t))return!0;return!1}intersectsSprite(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsSprite(t))return!0;return!1}intersectsSphere(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsSphere(t))return!0;return!1}intersectsBox(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsBox(t))return!0;return!1}containsPoint(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].containsPoint(t))return!0;return!1}copy(t){this.coordinateSystem=t.coordinateSystem;let e=this._frustums,n=t._frustums;for(let s=0;s<t._count;s++)e[s]===void 0&&(e[s]=new mi),e[s].copy(n[s]);return this._count=t._count,this}clone(){return new i().copy(this)}};var Us=class extends Ve{constructor(t=[],e=_i,n,s,r,a,o,A,l,c){super(t,e,n,s,r,a,o,A,l,c),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(t){this.image=t}},Fs=class extends Ve{constructor(t,e,n,s,r,a,o,A,l){super(t,e,n,s,r,a,o,A,l),this.isCanvasTexture=!0,this.needsUpdate=!0}};var gn=class extends Ve{constructor(t,e,n=tn,s,r,a,o=Re,A=Re,l,c=Bn,u=1){if(c!==Bn&&c!==Vn)throw new Error("THREE.DepthTexture: format must be either THREE.DepthFormat or THREE.DepthStencilFormat");let h={width:t,height:e,depth:u};super(h,s,r,a,o,A,c,n,l),this.isDepthTexture=!0,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(t){return super.copy(t),this.source=new Hi(Object.assign({},t.image)),this.compareFunction=t.compareFunction,this}toJSON(t){let e=super.toJSON(t);return e.compareFunction=this.compareFunction,e}},Ls=class extends gn{constructor(t,e=tn,n=_i,s,r,a=Re,o=Re,A,l=Bn){let c={width:t,height:t,depth:1},u=[c,c,c,c,c,c];super(t,t,e,n,s,r,a,o,A,l),this.image=u,this.isCubeDepthTexture=!0,this.isCubeTexture=!0}get images(){return this.image}set images(t){this.image=t}},Ns=class extends Ve{constructor(t=null){super(),this.sourceTexture=t,this.isExternalTexture=!0}copy(t){return super.copy(t),this.sourceTexture=t.sourceTexture,this}},Gn=class i extends Xe{constructor(t=1,e=1,n=1,s=1,r=1,a=1){super(),this.type="BoxGeometry",this.parameters={width:t,height:e,depth:n,widthSegments:s,heightSegments:r,depthSegments:a};let o=this;s=Math.floor(s),r=Math.floor(r),a=Math.floor(a);let A=[],l=[],c=[],u=[],h=0,d=0;m("z","y","x",-1,-1,n,e,t,a,r,0),m("z","y","x",1,-1,n,e,-t,a,r,1),m("x","z","y",1,1,t,n,e,s,a,2),m("x","z","y",1,-1,t,n,-e,s,a,3),m("x","y","z",1,-1,t,e,n,s,r,4),m("x","y","z",-1,-1,t,e,-n,s,r,5),this.setIndex(A),this.setAttribute("position",new Ue(l,3)),this.setAttribute("normal",new Ue(c,3)),this.setAttribute("uv",new Ue(u,2));function m(S,f,p,M,E,v,R,T,g,_,D){let w=v/g,U=R/_,O=v/2,z=R/2,I=T/2,G=g+1,q=_+1,V=0,nt=0,H=new N;for(let tt=0;tt<q;tt++){let et=tt*U-z;for(let Et=0;Et<G;Et++){let Lt=Et*w-O;H[S]=Lt*M,H[f]=et*E,H[p]=I,l.push(H.x,H.y,H.z),H[S]=0,H[f]=0,H[p]=T>0?1:-1,c.push(H.x,H.y,H.z),u.push(Et/g),u.push(1-tt/_),V+=1}}for(let tt=0;tt<_;tt++)for(let et=0;et<g;et++){let Et=h+et+G*tt,Lt=h+et+G*(tt+1),Y=h+(et+1)+G*(tt+1),ht=h+(et+1)+G*tt;A.push(Et,Lt,ht),A.push(Lt,Y,ht),nt+=6}o.addGroup(d,nt,D),d+=nt,h+=V}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new i(t.width,t.height,t.depth,t.widthSegments,t.heightSegments,t.depthSegments)}};var Ke=class{constructor(){this.type="Curve",this.arcLengthDivisions=200,this.needsUpdate=!1,this.cacheArcLengths=null}getPoint(){Vt("Curve: .getPoint() not implemented.")}getPointAt(t,e){let n=this.getUtoTmapping(t);return this.getPoint(n,e)}getPoints(t=5){let e=[];for(let n=0;n<=t;n++)e.push(this.getPoint(n/t));return e}getSpacedPoints(t=5){let e=[];for(let n=0;n<=t;n++)e.push(this.getPointAt(n/t));return e}getLength(){let t=this.getLengths();return t[t.length-1]}getLengths(t=this.arcLengthDivisions){if(this.cacheArcLengths&&this.cacheArcLengths.length===t+1&&!this.needsUpdate)return this.cacheArcLengths;this.needsUpdate=!1;let e=[],n,s=this.getPoint(0),r=0;e.push(0);for(let a=1;a<=t;a++)n=this.getPoint(a/t),r+=n.distanceTo(s),e.push(r),s=n;return this.cacheArcLengths=e,e}updateArcLengths(){this.needsUpdate=!0,this.getLengths()}getUtoTmapping(t,e=null){let n=this.getLengths(),s=0,r=n.length,a;e?a=e:a=t*n[r-1];let o=0,A=r-1,l;for(;o<=A;)if(s=Math.floor(o+(A-o)/2),l=n[s]-a,l<0)o=s+1;else if(l>0)A=s-1;else{A=s;break}if(s=A,n[s]===a)return s/(r-1);let c=n[s],h=n[s+1]-c,d=(a-c)/h;return(s+d)/(r-1)}getTangent(t,e){let s=t-1e-4,r=t+1e-4;s<0&&(s=0),r>1&&(r=1);let a=this.getPoint(s),o=this.getPoint(r),A=e||(a.isVector2?new yt:new N);return A.copy(o).sub(a).normalize(),A}getTangentAt(t,e){let n=this.getUtoTmapping(t);return this.getTangent(n,e)}computeFrenetFrames(t,e=!1){let n=new N,s=[],r=[],a=[],o=new N,A=new ce;for(let d=0;d<=t;d++){let m=d/t;s[d]=this.getTangentAt(m,new N)}r[0]=new N,a[0]=new N;let l=Number.MAX_VALUE,c=Math.abs(s[0].x),u=Math.abs(s[0].y),h=Math.abs(s[0].z);c<=l&&(l=c,n.set(1,0,0)),u<=l&&(l=u,n.set(0,1,0)),h<=l&&n.set(0,0,1),o.crossVectors(s[0],n).normalize(),r[0].crossVectors(s[0],o),a[0].crossVectors(s[0],r[0]);for(let d=1;d<=t;d++){if(r[d]=r[d-1].clone(),a[d]=a[d-1].clone(),o.crossVectors(s[d-1],s[d]),o.length()>Number.EPSILON){o.normalize();let m=Math.acos($t(s[d-1].dot(s[d]),-1,1));r[d].applyMatrix4(A.makeRotationAxis(o,m))}a[d].crossVectors(s[d],r[d])}if(e===!0){let d=Math.acos($t(r[0].dot(r[t]),-1,1));d/=t,s[0].dot(o.crossVectors(r[0],r[t]))>0&&(d=-d);for(let m=1;m<=t;m++)r[m].applyMatrix4(A.makeRotationAxis(s[m],d*m)),a[m].crossVectors(s[m],r[m])}return{tangents:s,normals:r,binormals:a}}clone(){return new this.constructor().copy(this)}copy(t){return this.arcLengthDivisions=t.arcLengthDivisions,this.cacheArcLengths=null,this}toJSON(){let t={metadata:{version:4.7,type:"Curve",generator:"Curve.toJSON"}};return t.arcLengthDivisions=this.arcLengthDivisions,t.type=this.type,t}fromJSON(t){return this.arcLengthDivisions=t.arcLengthDivisions,this.cacheArcLengths=null,this}},Zi=class extends Ke{constructor(t=0,e=0,n=1,s=1,r=0,a=Math.PI*2,o=!1,A=0){super(),this.isEllipseCurve=!0,this.type="EllipseCurve",this.aX=t,this.aY=e,this.xRadius=n,this.yRadius=s,this.aStartAngle=r,this.aEndAngle=a,this.aClockwise=o,this.aRotation=A}getPoint(t,e=new yt){let n=e,s=Math.PI*2,r=this.aEndAngle-this.aStartAngle,a=Math.abs(r)<Number.EPSILON;for(;r<0;)r+=s;for(;r>s;)r-=s;r<Number.EPSILON&&(a?r=0:r=s),this.aClockwise===!0&&!a&&(r===s?r=-s:r=r-s);let o=this.aStartAngle+t*r,A=this.aX+this.xRadius*Math.cos(o),l=this.aY+this.yRadius*Math.sin(o);if(this.aRotation!==0){let c=Math.cos(this.aRotation),u=Math.sin(this.aRotation),h=A-this.aX,d=l-this.aY;A=h*c-d*u+this.aX,l=h*u+d*c+this.aY}return n.set(A,l)}copy(t){return super.copy(t),this.aX=t.aX,this.aY=t.aY,this.xRadius=t.xRadius,this.yRadius=t.yRadius,this.aStartAngle=t.aStartAngle,this.aEndAngle=t.aEndAngle,this.aClockwise=t.aClockwise,this.aRotation=t.aRotation,this}toJSON(){let t=super.toJSON();return t.aX=this.aX,t.aY=this.aY,t.xRadius=this.xRadius,t.yRadius=this.yRadius,t.aStartAngle=this.aStartAngle,t.aEndAngle=this.aEndAngle,t.aClockwise=this.aClockwise,t.aRotation=this.aRotation,t}fromJSON(t){return super.fromJSON(t),this.aX=t.aX,this.aY=t.aY,this.xRadius=t.xRadius,this.yRadius=t.yRadius,this.aStartAngle=t.aStartAngle,this.aEndAngle=t.aEndAngle,this.aClockwise=t.aClockwise,this.aRotation=t.aRotation,this}},Zr=class extends Zi{constructor(t,e,n,s,r,a){super(t,e,n,n,s,r,a),this.isArcCurve=!0,this.type="ArcCurve"}};function fA(){let i=0,t=0,e=0,n=0;function s(r,a,o,A){i=r,t=o,e=-3*r+3*a-2*o-A,n=2*r-2*a+o+A}return{initCatmullRom:function(r,a,o,A,l){s(a,o,l*(o-r),l*(A-a))},initNonuniformCatmullRom:function(r,a,o,A,l,c,u){let h=(a-r)/l-(o-r)/(l+c)+(o-a)/c,d=(o-a)/c-(A-a)/(c+u)+(A-o)/u;h*=c,d*=c,s(a,o,h,d)},calc:function(r){let a=r*r,o=a*r;return i+t*r+e*a+n*o}}}var ul=new N,dl=new N,Uo=new fA,Fo=new fA,Lo=new fA,qr=class extends Ke{constructor(t=[],e=!1,n="centripetal",s=.5){super(),this.isCatmullRomCurve3=!0,this.type="CatmullRomCurve3",this.points=t,this.closed=e,this.curveType=n,this.tension=s}getPoint(t,e=new N){let n=e,s=this.points,r=s.length,a=(r-(this.closed?0:1))*t,o=Math.floor(a),A=a-o;this.closed?o+=o>0?0:(Math.floor(Math.abs(o)/r)+1)*r:A===0&&o===r-1&&(o=r-2,A=1);let l,c;this.closed||o>0?l=s[(o-1)%r]:(dl.subVectors(s[0],s[1]).add(s[0]),l=dl);let u=s[o%r],h=s[(o+1)%r];if(this.closed||o+2<r?c=s[(o+2)%r]:(ul.subVectors(s[r-1],s[r-2]).add(s[r-1]),c=ul),this.curveType==="centripetal"||this.curveType==="chordal"){let d=this.curveType==="chordal"?.5:.25,m=Math.pow(l.distanceToSquared(u),d),S=Math.pow(u.distanceToSquared(h),d),f=Math.pow(h.distanceToSquared(c),d);S<1e-4&&(S=1),m<1e-4&&(m=S),f<1e-4&&(f=S),Uo.initNonuniformCatmullRom(l.x,u.x,h.x,c.x,m,S,f),Fo.initNonuniformCatmullRom(l.y,u.y,h.y,c.y,m,S,f),Lo.initNonuniformCatmullRom(l.z,u.z,h.z,c.z,m,S,f)}else this.curveType==="catmullrom"&&(Uo.initCatmullRom(l.x,u.x,h.x,c.x,this.tension),Fo.initCatmullRom(l.y,u.y,h.y,c.y,this.tension),Lo.initCatmullRom(l.z,u.z,h.z,c.z,this.tension));return n.set(Uo.calc(A),Fo.calc(A),Lo.calc(A)),n}copy(t){super.copy(t),this.points=[];for(let e=0,n=t.points.length;e<n;e++){let s=t.points[e];this.points.push(s.clone())}return this.closed=t.closed,this.curveType=t.curveType,this.tension=t.tension,this}toJSON(){let t=super.toJSON();t.points=[];for(let e=0,n=this.points.length;e<n;e++){let s=this.points[e];t.points.push(s.toArray())}return t.closed=this.closed,t.curveType=this.curveType,t.tension=this.tension,t}fromJSON(t){super.fromJSON(t),this.points=[];for(let e=0,n=t.points.length;e<n;e++){let s=t.points[e];this.points.push(new N().fromArray(s))}return this.closed=t.closed,this.curveType=t.curveType,this.tension=t.tension,this}};function fl(i,t,e,n,s){let r=(n-t)*.5,a=(s-e)*.5,o=i*i,A=i*o;return(2*e-2*n+r+a)*A+(-3*e+3*n-2*r-a)*o+r*i+e}function Gh(i,t){let e=1-i;return e*e*t}function Vh(i,t){return 2*(1-i)*i*t}function zh(i,t){return i*i*t}function Ss(i,t,e,n){return Gh(i,t)+Vh(i,e)+zh(i,n)}function Wh(i,t){let e=1-i;return e*e*e*t}function Hh(i,t){let e=1-i;return 3*e*e*i*t}function Yh(i,t){return 3*(1-i)*i*i*t}function Xh(i,t){return i*i*i*t}function vs(i,t,e,n,s){return Wh(i,t)+Hh(i,e)+Yh(i,n)+Xh(i,s)}var Ds=class extends Ke{constructor(t=new yt,e=new yt,n=new yt,s=new yt){super(),this.isCubicBezierCurve=!0,this.type="CubicBezierCurve",this.v0=t,this.v1=e,this.v2=n,this.v3=s}getPoint(t,e=new yt){let n=e,s=this.v0,r=this.v1,a=this.v2,o=this.v3;return n.set(vs(t,s.x,r.x,a.x,o.x),vs(t,s.y,r.y,a.y,o.y)),n}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this.v3.copy(t.v3),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t.v3=this.v3.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this.v3.fromArray(t.v3),this}},Jr=class extends Ke{constructor(t=new N,e=new N,n=new N,s=new N){super(),this.isCubicBezierCurve3=!0,this.type="CubicBezierCurve3",this.v0=t,this.v1=e,this.v2=n,this.v3=s}getPoint(t,e=new N){let n=e,s=this.v0,r=this.v1,a=this.v2,o=this.v3;return n.set(vs(t,s.x,r.x,a.x,o.x),vs(t,s.y,r.y,a.y,o.y),vs(t,s.z,r.z,a.z,o.z)),n}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this.v3.copy(t.v3),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t.v3=this.v3.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this.v3.fromArray(t.v3),this}},Ps=class extends Ke{constructor(t=new yt,e=new yt){super(),this.isLineCurve=!0,this.type="LineCurve",this.v1=t,this.v2=e}getPoint(t,e=new yt){let n=e;return t===1?n.copy(this.v2):(n.copy(this.v2).sub(this.v1),n.multiplyScalar(t).add(this.v1)),n}getPointAt(t,e){return this.getPoint(t,e)}getTangent(t,e=new yt){return e.subVectors(this.v2,this.v1).normalize()}getTangentAt(t,e){return this.getTangent(t,e)}copy(t){return super.copy(t),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Kr=class extends Ke{constructor(t=new N,e=new N){super(),this.isLineCurve3=!0,this.type="LineCurve3",this.v1=t,this.v2=e}getPoint(t,e=new N){let n=e;return t===1?n.copy(this.v2):(n.copy(this.v2).sub(this.v1),n.multiplyScalar(t).add(this.v1)),n}getPointAt(t,e){return this.getPoint(t,e)}getTangent(t,e=new N){return e.subVectors(this.v2,this.v1).normalize()}getTangentAt(t,e){return this.getTangent(t,e)}copy(t){return super.copy(t),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Bs=class extends Ke{constructor(t=new yt,e=new yt,n=new yt){super(),this.isQuadraticBezierCurve=!0,this.type="QuadraticBezierCurve",this.v0=t,this.v1=e,this.v2=n}getPoint(t,e=new yt){let n=e,s=this.v0,r=this.v1,a=this.v2;return n.set(Ss(t,s.x,r.x,a.x),Ss(t,s.y,r.y,a.y)),n}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Qr=class extends Ke{constructor(t=new N,e=new N,n=new N){super(),this.isQuadraticBezierCurve3=!0,this.type="QuadraticBezierCurve3",this.v0=t,this.v1=e,this.v2=n}getPoint(t,e=new N){let n=e,s=this.v0,r=this.v1,a=this.v2;return n.set(Ss(t,s.x,r.x,a.x),Ss(t,s.y,r.y,a.y),Ss(t,s.z,r.z,a.z)),n}copy(t){return super.copy(t),this.v0.copy(t.v0),this.v1.copy(t.v1),this.v2.copy(t.v2),this}toJSON(){let t=super.toJSON();return t.v0=this.v0.toArray(),t.v1=this.v1.toArray(),t.v2=this.v2.toArray(),t}fromJSON(t){return super.fromJSON(t),this.v0.fromArray(t.v0),this.v1.fromArray(t.v1),this.v2.fromArray(t.v2),this}},Os=class extends Ke{constructor(t=[]){super(),this.isSplineCurve=!0,this.type="SplineCurve",this.points=t}getPoint(t,e=new yt){let n=e,s=this.points,r=(s.length-1)*t,a=Math.floor(r),o=r-a,A=s[a===0?a:a-1],l=s[a],c=s[a>s.length-2?s.length-1:a+1],u=s[a>s.length-3?s.length-1:a+2];return n.set(fl(o,A.x,l.x,c.x,u.x),fl(o,A.y,l.y,c.y,u.y)),n}copy(t){super.copy(t),this.points=[];for(let e=0,n=t.points.length;e<n;e++){let s=t.points[e];this.points.push(s.clone())}return this}toJSON(){let t=super.toJSON();t.points=[];for(let e=0,n=this.points.length;e<n;e++){let s=this.points[e];t.points.push(s.toArray())}return t}fromJSON(t){super.fromJSON(t),this.points=[];for(let e=0,n=t.points.length;e<n;e++){let s=t.points[e];this.points.push(new yt().fromArray(s))}return this}},Oo=Object.freeze({__proto__:null,ArcCurve:Zr,CatmullRomCurve3:qr,CubicBezierCurve:Ds,CubicBezierCurve3:Jr,EllipseCurve:Zi,LineCurve:Ps,LineCurve3:Kr,QuadraticBezierCurve:Bs,QuadraticBezierCurve3:Qr,SplineCurve:Os}),jr=class extends Ke{constructor(){super(),this.type="CurvePath",this.curves=[],this.autoClose=!1,this.cacheLengths=null}add(t){this.curves.push(t)}closePath(){let t=this.curves[0].getPoint(0),e=this.curves[this.curves.length-1].getPoint(1);if(!t.equals(e)){let n=t.isVector2===!0?"LineCurve":"LineCurve3";this.curves.push(new Oo[n](e,t))}return this}getPoint(t,e){let n=t*this.getLength(),s=this.getCurveLengths(),r=0;for(;r<s.length;){if(s[r]>=n){let a=s[r]-n,o=this.curves[r],A=o.getLength(),l=A===0?0:1-a/A;return o.getPointAt(l,e)}r++}return null}getLength(){let t=this.getCurveLengths();return t[t.length-1]}updateArcLengths(){this.needsUpdate=!0,this.cacheLengths=null,this.getCurveLengths()}getCurveLengths(){if(this.cacheLengths&&this.cacheLengths.length===this.curves.length)return this.cacheLengths;let t=[],e=0;for(let n=0,s=this.curves.length;n<s;n++)e+=this.curves[n].getLength(),t.push(e);return this.cacheLengths=t,t}getSpacedPoints(t=40){let e=[];for(let n=0;n<=t;n++)e.push(this.getPoint(n/t));return this.autoClose&&e.push(e[0]),e}getPoints(t=12){let e=[],n;for(let s=0,r=this.curves;s<r.length;s++){let a=r[s],o=a.isEllipseCurve?t*2:a.isLineCurve||a.isLineCurve3?1:a.isSplineCurve?t*a.points.length:t,A=a.getPoints(o);for(let l=0;l<A.length;l++){let c=A[l];n&&n.equals(c)||(e.push(c),n=c)}}return this.autoClose&&e.length>1&&!e[e.length-1].equals(e[0])&&e.push(e[0]),e}copy(t){super.copy(t),this.curves=[];for(let e=0,n=t.curves.length;e<n;e++){let s=t.curves[e];this.curves.push(s.clone())}return this.autoClose=t.autoClose,this.cacheLengths=null,this}toJSON(){let t=super.toJSON();t.autoClose=this.autoClose,t.curves=[];for(let e=0,n=this.curves.length;e<n;e++){let s=this.curves[e];t.curves.push(s.toJSON())}return t}fromJSON(t){super.fromJSON(t),this.autoClose=t.autoClose,this.curves=[];for(let e=0,n=t.curves.length;e<n;e++){let s=t.curves[e];this.curves.push(new Oo[s.type]().fromJSON(s))}return this.cacheLengths=null,this}},gi=class extends jr{constructor(t){super(),this.type="Path",this.currentPoint=new yt,t&&this.setFromPoints(t)}setFromPoints(t){this.moveTo(t[0].x,t[0].y);for(let e=1,n=t.length;e<n;e++)this.lineTo(t[e].x,t[e].y);return this}moveTo(t,e){return this.currentPoint.set(t,e),this}lineTo(t,e){let n=new Ps(this.currentPoint.clone(),new yt(t,e));return this.curves.push(n),this.currentPoint.set(t,e),this}quadraticCurveTo(t,e,n,s){let r=new Bs(this.currentPoint.clone(),new yt(t,e),new yt(n,s));return this.curves.push(r),this.currentPoint.set(n,s),this}bezierCurveTo(t,e,n,s,r,a){let o=new Ds(this.currentPoint.clone(),new yt(t,e),new yt(n,s),new yt(r,a));return this.curves.push(o),this.currentPoint.set(r,a),this}splineThru(t){let e=[this.currentPoint.clone()].concat(t),n=new Os(e);return this.curves.push(n),this.currentPoint.copy(t[t.length-1]),this}arc(t,e,n,s,r,a){let o=this.currentPoint.x,A=this.currentPoint.y;return this.absarc(t+o,e+A,n,s,r,a),this}absarc(t,e,n,s,r,a){return this.absellipse(t,e,n,n,s,r,a),this}ellipse(t,e,n,s,r,a,o,A){let l=this.currentPoint.x,c=this.currentPoint.y;return this.absellipse(t+l,e+c,n,s,r,a,o,A),this}absellipse(t,e,n,s,r,a,o,A){let l=new Zi(t,e,n,s,r,a,o,A);if(this.curves.length>0){let u=l.getPoint(0);u.equals(this.currentPoint)||this.lineTo(u.x,u.y)}this.curves.push(l);let c=l.getPoint(1);return this.currentPoint.copy(c),this}copy(t){return super.copy(t),this.currentPoint.copy(t.currentPoint),this}toJSON(){let t=super.toJSON();return t.currentPoint=this.currentPoint.toArray(),t}fromJSON(t){return super.fromJSON(t),this.currentPoint.fromArray(t.currentPoint),this}},xi=class extends gi{constructor(t){super(t),this.uuid=ss(),this.type="Shape",this.holes=[]}getPointsHoles(t){let e=[];for(let n=0,s=this.holes.length;n<s;n++)e[n]=this.holes[n].getPoints(t);return e}extractPoints(t){return{shape:this.getPoints(t),holes:this.getPointsHoles(t)}}copy(t){super.copy(t),this.holes=[];for(let e=0,n=t.holes.length;e<n;e++){let s=t.holes[e];this.holes.push(s.clone())}return this}toJSON(){let t=super.toJSON();t.uuid=this.uuid,t.holes=[];for(let e=0,n=this.holes.length;e<n;e++){let s=this.holes[e];t.holes.push(s.toJSON())}return t}fromJSON(t){super.fromJSON(t),this.uuid=t.uuid,this.holes=[];for(let e=0,n=t.holes.length;e<n;e++){let s=t.holes[e];this.holes.push(new gi().fromJSON(s))}return this}};function Zh(i,t,e=2){let n=t&&t.length,s=n?t[0]*e:i.length,r=Ac(i,0,s,e,!0),a=[];if(!r||r.next===r.prev)return a;let o,A,l;if(n&&(r=jh(i,t,r,e)),i.length>80*e){o=i[0],A=i[1];let c=o,u=A;for(let h=e;h<s;h+=e){let d=i[h],m=i[h+1];d<o&&(o=d),m<A&&(A=m),d>c&&(c=d),m>u&&(u=m)}l=Math.max(c-o,u-A),l=l!==0?32767/l:0}return ks(r,a,e,o,A,l,0),a}function Ac(i,t,e,n,s){let r;if(s===lu(i,t,e,n)>0)for(let a=t;a<e;a+=n)r=pl(a/n|0,i[a],i[a+1],r);else for(let a=e-n;a>=t;a-=n)r=pl(a/n|0,i[a],i[a+1],r);return r&&qi(r,r.next)&&(Vs(r),r=r.next),r}function yi(i,t){if(!i)return i;t||(t=i);let e=i,n;do if(n=!1,!e.steiner&&(qi(e,e.next)||me(e.prev,e,e.next)===0)){if(Vs(e),e=t=e.prev,e===e.next)break;n=!0}else e=e.next;while(n||e!==t);return t}function ks(i,t,e,n,s,r,a){if(!i)return;!a&&r&&iu(i,n,s,r);let o=i;for(;i.prev!==i.next;){let A=i.prev,l=i.next;if(r?Jh(i,n,s,r):qh(i)){t.push(A.i,i.i,l.i),Vs(i),i=l.next,o=l.next;continue}if(i=l,i===o){a?a===1?(i=Kh(yi(i),t),ks(i,t,e,n,s,r,2)):a===2&&Qh(i,t,e,n,s,r):ks(yi(i),t,e,n,s,r,1);break}}}function qh(i){let t=i.prev,e=i,n=i.next;if(me(t,e,n)>=0)return!1;let s=t.x,r=e.x,a=n.x,o=t.y,A=e.y,l=n.y,c=Math.min(s,r,a),u=Math.min(o,A,l),h=Math.max(s,r,a),d=Math.max(o,A,l),m=n.next;for(;m!==t;){if(m.x>=c&&m.x<=h&&m.y>=u&&m.y<=d&&xs(s,o,r,A,a,l,m.x,m.y)&&me(m.prev,m,m.next)>=0)return!1;m=m.next}return!0}function Jh(i,t,e,n){let s=i.prev,r=i,a=i.next;if(me(s,r,a)>=0)return!1;let o=s.x,A=r.x,l=a.x,c=s.y,u=r.y,h=a.y,d=Math.min(o,A,l),m=Math.min(c,u,h),S=Math.max(o,A,l),f=Math.max(c,u,h),p=ko(d,m,t,e,n),M=ko(S,f,t,e,n),E=i.prevZ,v=i.nextZ;for(;E&&E.z>=p&&v&&v.z<=M;){if(E.x>=d&&E.x<=S&&E.y>=m&&E.y<=f&&E!==s&&E!==a&&xs(o,c,A,u,l,h,E.x,E.y)&&me(E.prev,E,E.next)>=0||(E=E.prevZ,v.x>=d&&v.x<=S&&v.y>=m&&v.y<=f&&v!==s&&v!==a&&xs(o,c,A,u,l,h,v.x,v.y)&&me(v.prev,v,v.next)>=0))return!1;v=v.nextZ}for(;E&&E.z>=p;){if(E.x>=d&&E.x<=S&&E.y>=m&&E.y<=f&&E!==s&&E!==a&&xs(o,c,A,u,l,h,E.x,E.y)&&me(E.prev,E,E.next)>=0)return!1;E=E.prevZ}for(;v&&v.z<=M;){if(v.x>=d&&v.x<=S&&v.y>=m&&v.y<=f&&v!==s&&v!==a&&xs(o,c,A,u,l,h,v.x,v.y)&&me(v.prev,v,v.next)>=0)return!1;v=v.nextZ}return!0}function Kh(i,t){let e=i;do{let n=e.prev,s=e.next.next;!qi(n,s)&&cc(n,e,e.next,s)&&Gs(n,s)&&Gs(s,n)&&(t.push(n.i,e.i,s.i),Vs(e),Vs(e.next),e=i=s),e=e.next}while(e!==i);return yi(e)}function Qh(i,t,e,n,s,r){let a=i;do{let o=a.next.next;for(;o!==a.prev;){if(a.i!==o.i&&au(a,o)){let A=hc(a,o);a=yi(a,a.next),A=yi(A,A.next),ks(a,t,e,n,s,r,0),ks(A,t,e,n,s,r,0);return}o=o.next}a=a.next}while(a!==i)}function jh(i,t,e,n){let s=[];for(let r=0,a=t.length;r<a;r++){let o=t[r]*n,A=r<a-1?t[r+1]*n:i.length,l=Ac(i,o,A,n,!1);l===l.next&&(l.steiner=!0),s.push(ru(l))}s.sort($h);for(let r=0;r<s.length;r++)e=tu(s[r],e);return e}function $h(i,t){let e=i.x-t.x;if(e===0&&(e=i.y-t.y,e===0)){let n=(i.next.y-i.y)/(i.next.x-i.x),s=(t.next.y-t.y)/(t.next.x-t.x);e=n-s}return e}function tu(i,t){let e=eu(i,t);if(!e)return t;let n=hc(e,i);return yi(n,n.next),yi(e,e.next)}function eu(i,t){let e=t,n=i.x,s=i.y,r=-1/0,a;if(qi(i,e))return e;do{if(qi(i,e.next))return e.next;if(s<=e.y&&s>=e.next.y&&e.next.y!==e.y){let u=e.x+(s-e.y)*(e.next.x-e.x)/(e.next.y-e.y);if(u<=n&&u>r&&(r=u,a=e.x<e.next.x?e:e.next,u===n))return a}e=e.next}while(e!==t);if(!a)return null;let o=a,A=a.x,l=a.y,c=1/0;e=a;do{if(n>=e.x&&e.x>=A&&n!==e.x&&lc(s<l?n:r,s,A,l,s<l?r:n,s,e.x,e.y)){let u=Math.abs(s-e.y)/(n-e.x);Gs(e,i)&&(u<c||u===c&&(e.x>a.x||e.x===a.x&&nu(a,e)))&&(a=e,c=u)}e=e.next}while(e!==o);return a}function nu(i,t){return me(i.prev,i,t.prev)<0&&me(t.next,i,i.next)<0}function iu(i,t,e,n){let s=i;do s.z===0&&(s.z=ko(s.x,s.y,t,e,n)),s.prevZ=s.prev,s.nextZ=s.next,s=s.next;while(s!==i);s.prevZ.nextZ=null,s.prevZ=null,su(s)}function su(i){let t,e=1;do{let n=i,s;i=null;let r=null;for(t=0;n;){t++;let a=n,o=0;for(let l=0;l<e&&(o++,a=a.nextZ,!!a);l++);let A=e;for(;o>0||A>0&&a;)o!==0&&(A===0||!a||n.z<=a.z)?(s=n,n=n.nextZ,o--):(s=a,a=a.nextZ,A--),r?r.nextZ=s:i=s,s.prevZ=r,r=s;n=a}r.nextZ=null,e*=2}while(t>1);return i}function ko(i,t,e,n,s){return i=(i-e)*s|0,t=(t-n)*s|0,i=(i|i<<8)&16711935,i=(i|i<<4)&252645135,i=(i|i<<2)&858993459,i=(i|i<<1)&1431655765,t=(t|t<<8)&16711935,t=(t|t<<4)&252645135,t=(t|t<<2)&858993459,t=(t|t<<1)&1431655765,i|t<<1}function ru(i){let t=i,e=i;do(t.x<e.x||t.x===e.x&&t.y<e.y)&&(e=t),t=t.next;while(t!==i);return e}function lc(i,t,e,n,s,r,a,o){return(s-a)*(t-o)>=(i-a)*(r-o)&&(i-a)*(n-o)>=(e-a)*(t-o)&&(e-a)*(r-o)>=(s-a)*(n-o)}function xs(i,t,e,n,s,r,a,o){return!(i===a&&t===o)&&lc(i,t,e,n,s,r,a,o)}function au(i,t){return i.next.i!==t.i&&i.prev.i!==t.i&&!ou(i,t)&&(Gs(i,t)&&Gs(t,i)&&Au(i,t)&&(me(i.prev,i,t.prev)||me(i,t.prev,t))||qi(i,t)&&me(i.prev,i,i.next)>0&&me(t.prev,t,t.next)>0)}function me(i,t,e){return(t.y-i.y)*(e.x-t.x)-(t.x-i.x)*(e.y-t.y)}function qi(i,t){return i.x===t.x&&i.y===t.y}function cc(i,t,e,n){let s=Tr(me(i,t,e)),r=Tr(me(i,t,n)),a=Tr(me(e,n,i)),o=Tr(me(e,n,t));return!!(s!==r&&a!==o||s===0&&Er(i,e,t)||r===0&&Er(i,n,t)||a===0&&Er(e,i,n)||o===0&&Er(e,t,n))}function Er(i,t,e){return t.x<=Math.max(i.x,e.x)&&t.x>=Math.min(i.x,e.x)&&t.y<=Math.max(i.y,e.y)&&t.y>=Math.min(i.y,e.y)}function Tr(i){return i>0?1:i<0?-1:0}function ou(i,t){let e=i;do{if(e.i!==i.i&&e.next.i!==i.i&&e.i!==t.i&&e.next.i!==t.i&&cc(e,e.next,i,t))return!0;e=e.next}while(e!==i);return!1}function Gs(i,t){return me(i.prev,i,i.next)<0?me(i,t,i.next)>=0&&me(i,i.prev,t)>=0:me(i,t,i.prev)<0||me(i,i.next,t)<0}function Au(i,t){let e=i,n=!1,s=(i.x+t.x)/2,r=(i.y+t.y)/2;do e.y>r!=e.next.y>r&&e.next.y!==e.y&&s<(e.next.x-e.x)*(r-e.y)/(e.next.y-e.y)+e.x&&(n=!n),e=e.next;while(e!==i);return n}function hc(i,t){let e=Go(i.i,i.x,i.y),n=Go(t.i,t.x,t.y),s=i.next,r=t.prev;return i.next=t,t.prev=i,e.next=s,s.prev=e,n.next=e,e.prev=n,r.next=n,n.prev=r,n}function pl(i,t,e,n){let s=Go(i,t,e);return n?(s.next=n.next,s.prev=n,n.next.prev=s,n.next=s):(s.prev=s,s.next=s),s}function Vs(i){i.next.prev=i.prev,i.prev.next=i.next,i.prevZ&&(i.prevZ.nextZ=i.nextZ),i.nextZ&&(i.nextZ.prevZ=i.prevZ)}function Go(i,t,e){return{i,x:t,y:e,prev:null,next:null,z:0,prevZ:null,nextZ:null,steiner:!1}}function lu(i,t,e,n){let s=0;for(let r=t,a=e-n;r<e;r+=n)s+=(i[a]-i[r])*(i[r+1]+i[a+1]),a=r;return s}var Vo=class{static triangulate(t,e,n=2){return Zh(t,e,n)}},di=class i{static area(t){let e=t.length,n=0;for(let s=e-1,r=0;r<e;s=r++)n+=t[s].x*t[r].y-t[r].x*t[s].y;return n*.5}static isClockWise(t){return i.area(t)<0}static triangulateShape(t,e){let n=[],s=[],r=[];ml(t),gl(n,t);let a=t.length;e.forEach(ml);for(let A=0;A<e.length;A++)s.push(a),a+=e[A].length,gl(n,e[A]);let o=Vo.triangulate(n,s);for(let A=0;A<o.length;A+=3)r.push(o.slice(A,A+3));return r}};function ml(i){let t=i.length;t>2&&i[t-1].equals(i[0])&&i.pop()}function gl(i,t){for(let e=0;e<t.length;e++)i.push(t[e].x),i.push(t[e].y)}var Ji=class i extends Xe{constructor(t=new xi([new yt(.5,.5),new yt(-.5,.5),new yt(-.5,-.5),new yt(.5,-.5)]),e={}){super(),this.type="ExtrudeGeometry",this.parameters={shapes:t,options:e},t=Array.isArray(t)?t:[t];let n=this,s=[],r=[];for(let o=0,A=t.length;o<A;o++){let l=t[o];a(l)}this.setAttribute("position",new Ue(s,3)),this.setAttribute("uv",new Ue(r,2)),this.computeVertexNormals();function a(o){let A=[],l=e.curveSegments!==void 0?e.curveSegments:12,c=e.steps!==void 0?e.steps:1,u=e.depth!==void 0?e.depth:1,h=e.bevelEnabled!==void 0?e.bevelEnabled:!0,d=e.bevelThickness!==void 0?e.bevelThickness:.2,m=e.bevelSize!==void 0?e.bevelSize:d-.1,S=e.bevelOffset!==void 0?e.bevelOffset:0,f=e.bevelSegments!==void 0?e.bevelSegments:3,p=e.extrudePath,M=e.UVGenerator!==void 0?e.UVGenerator:cu,E,v=!1,R,T,g,_;if(p){E=p.getSpacedPoints(c),v=!0,h=!1;let $=p.isCatmullRomCurve3?p.closed:!1;R=p.computeFrenetFrames(c,$),T=new N,g=new N,_=new N}h||(f=0,d=0,m=0,S=0);let D=o.extractPoints(l),w=D.shape,U=D.holes;if(!di.isClockWise(w)){w=w.reverse();for(let $=0,At=U.length;$<At;$++){let lt=U[$];di.isClockWise(lt)&&(U[$]=lt.reverse())}}function z($){let lt=10000000000000001e-36,Mt=$[0];for(let xt=1;xt<=$.length;xt++){let Ht=xt%$.length,Ct=$[Ht],at=Ct.x-Mt.x,wt=Ct.y-Mt.y,Gt=at*at+wt*wt,L=Math.max(Math.abs(Ct.x),Math.abs(Ct.y),Math.abs(Mt.x),Math.abs(Mt.y)),ge=lt*L*L;if(Gt<=ge){$.splice(Ht,1),xt--;continue}Mt=Ct}}z(w),U.forEach(z);let I=U.length,G=w;for(let $=0;$<I;$++){let At=U[$];w=w.concat(At)}function q($,At,lt){return At||zt("ExtrudeGeometry: vec does not exist"),$.clone().addScaledVector(At,lt)}let V=w.length;function nt($,At,lt){let Mt,xt,Ht,Ct=$.x-At.x,at=$.y-At.y,wt=lt.x-$.x,Gt=lt.y-$.y,L=Ct*Ct+at*at,ge=Ct*Gt-at*wt;if(Math.abs(ge)>Number.EPSILON){let qt=Math.sqrt(L),oe=Math.sqrt(wt*wt+Gt*Gt),X=At.x-at/qt,le=At.y+Ct/qt,Ft=lt.x-Gt/oe,Ot=lt.y+wt/oe,b=((Ft-X)*Gt-(Ot-le)*wt)/(Ct*Gt-at*wt);Mt=X+Ct*b-$.x,xt=le+at*b-$.y;let x=Mt*Mt+xt*xt;if(x<=2)return new yt(Mt,xt);Ht=Math.sqrt(x/2)}else{let qt=!1;Ct>Number.EPSILON?wt>Number.EPSILON&&(qt=!0):Ct<-Number.EPSILON?wt<-Number.EPSILON&&(qt=!0):Math.sign(at)===Math.sign(Gt)&&(qt=!0),qt?(Mt=-at,xt=Ct,Ht=Math.sqrt(L)):(Mt=Ct,xt=at,Ht=Math.sqrt(L/2))}return new yt(Mt/Ht,xt/Ht)}let H=[];for(let $=0,At=G.length,lt=At-1,Mt=$+1;$<At;$++,lt++,Mt++)lt===At&&(lt=0),Mt===At&&(Mt=0),H[$]=nt(G[$],G[lt],G[Mt]);let tt=[],et,Et=H.concat();for(let $=0,At=I;$<At;$++){let lt=U[$];et=[];for(let Mt=0,xt=lt.length,Ht=xt-1,Ct=Mt+1;Mt<xt;Mt++,Ht++,Ct++)Ht===xt&&(Ht=0),Ct===xt&&(Ct=0),et[Mt]=nt(lt[Mt],lt[Ht],lt[Ct]);tt.push(et),Et=Et.concat(et)}let Lt;if(f===0)Lt=di.triangulateShape(G,U);else{let $=[],At=[];for(let lt=0;lt<f;lt++){let Mt=lt/f,xt=d*Math.cos(Mt*Math.PI/2),Ht=m*Math.sin(Mt*Math.PI/2)+S;for(let Ct=0,at=G.length;Ct<at;Ct++){let wt=q(G[Ct],H[Ct],Ht);Dt(wt.x,wt.y,-xt),Mt===0&&$.push(wt)}for(let Ct=0,at=I;Ct<at;Ct++){let wt=U[Ct];et=tt[Ct];let Gt=[];for(let L=0,ge=wt.length;L<ge;L++){let qt=q(wt[L],et[L],Ht);Dt(qt.x,qt.y,-xt),Mt===0&&Gt.push(qt)}Mt===0&&At.push(Gt)}}Lt=di.triangulateShape($,At)}let Y=Lt.length,ht=m+S;for(let $=0;$<V;$++){let At=h?q(w[$],Et[$],ht):w[$];v?(g.copy(R.normals[0]).multiplyScalar(At.x),T.copy(R.binormals[0]).multiplyScalar(At.y),_.copy(E[0]).add(g).add(T),Dt(_.x,_.y,_.z)):Dt(At.x,At.y,0)}for(let $=1;$<=c;$++)for(let At=0;At<V;At++){let lt=h?q(w[At],Et[At],ht):w[At];v?(g.copy(R.normals[$]).multiplyScalar(lt.x),T.copy(R.binormals[$]).multiplyScalar(lt.y),_.copy(E[$]).add(g).add(T),Dt(_.x,_.y,_.z)):Dt(lt.x,lt.y,u/c*$)}for(let $=f-1;$>=0;$--){let At=$/f,lt=d*Math.cos(At*Math.PI/2),Mt=m*Math.sin(At*Math.PI/2)+S;for(let xt=0,Ht=G.length;xt<Ht;xt++){let Ct=q(G[xt],H[xt],Mt);Dt(Ct.x,Ct.y,u+lt)}for(let xt=0,Ht=U.length;xt<Ht;xt++){let Ct=U[xt];et=tt[xt];for(let at=0,wt=Ct.length;at<wt;at++){let Gt=q(Ct[at],et[at],Mt);v?Dt(Gt.x,Gt.y+E[c-1].y,E[c-1].x+lt):Dt(Gt.x,Gt.y,u+lt)}}}bt(),Nt();function bt(){let $=s.length/3;if(h){let At=0,lt=V*At;for(let Mt=0;Mt<Y;Mt++){let xt=Lt[Mt];ae(xt[2]+lt,xt[1]+lt,xt[0]+lt)}At=c+f*2,lt=V*At;for(let Mt=0;Mt<Y;Mt++){let xt=Lt[Mt];ae(xt[0]+lt,xt[1]+lt,xt[2]+lt)}}else{for(let At=0;At<Y;At++){let lt=Lt[At];ae(lt[2],lt[1],lt[0])}for(let At=0;At<Y;At++){let lt=Lt[At];ae(lt[0]+V*c,lt[1]+V*c,lt[2]+V*c)}}n.addGroup($,s.length/3-$,0)}function Nt(){let $=s.length/3,At=0;gt(G,At),At+=G.length;for(let lt=0,Mt=U.length;lt<Mt;lt++){let xt=U[lt];gt(xt,At),At+=xt.length}n.addGroup($,s.length/3-$,1)}function gt($,At){let lt=$.length;for(;--lt>=0;){let Mt=lt,xt=lt-1;xt<0&&(xt=$.length-1);for(let Ht=0,Ct=c+f*2;Ht<Ct;Ht++){let at=V*Ht,wt=V*(Ht+1),Gt=At+Mt+at,L=At+xt+at,ge=At+xt+wt,qt=At+Mt+wt;Bt(Gt,L,ge,qt)}}}function Dt($,At,lt){A.push($),A.push(At),A.push(lt)}function ae($,At,lt){Wt($),Wt(At),Wt(lt);let Mt=s.length/3,xt=M.generateTopUV(n,s,Mt-3,Mt-2,Mt-1);Xt(xt[0]),Xt(xt[1]),Xt(xt[2])}function Bt($,At,lt,Mt){Wt($),Wt(At),Wt(Mt),Wt(At),Wt(lt),Wt(Mt);let xt=s.length/3,Ht=M.generateSideWallUV(n,s,xt-6,xt-3,xt-2,xt-1);Xt(Ht[0]),Xt(Ht[1]),Xt(Ht[3]),Xt(Ht[1]),Xt(Ht[2]),Xt(Ht[3])}function Wt($){s.push(A[$*3+0]),s.push(A[$*3+1]),s.push(A[$*3+2])}function Xt($){r.push($.x),r.push($.y)}}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}toJSON(){let t=super.toJSON(),e=this.parameters.shapes,n=this.parameters.options;return hu(e,n,t)}static fromJSON(t,e){let n=[];for(let r=0,a=t.shapes.length;r<a;r++){let o=e[t.shapes[r]];n.push(o)}let s=t.options.extrudePath;return s!==void 0&&(t.options.extrudePath=new Oo[s.type]().fromJSON(s)),new i(n,t.options)}},cu={generateTopUV:function(i,t,e,n,s){let r=t[e*3],a=t[e*3+1],o=t[n*3],A=t[n*3+1],l=t[s*3],c=t[s*3+1];return[new yt(r,a),new yt(o,A),new yt(l,c)]},generateSideWallUV:function(i,t,e,n,s,r){let a=t[e*3],o=t[e*3+1],A=t[e*3+2],l=t[n*3],c=t[n*3+1],u=t[n*3+2],h=t[s*3],d=t[s*3+1],m=t[s*3+2],S=t[r*3],f=t[r*3+1],p=t[r*3+2];return Math.abs(o-c)<Math.abs(a-l)?[new yt(a,1-A),new yt(l,1-u),new yt(h,1-m),new yt(S,1-p)]:[new yt(o,1-A),new yt(c,1-u),new yt(d,1-m),new yt(f,1-p)]}};function hu(i,t,e){if(e.shapes=[],Array.isArray(i))for(let n=0,s=i.length;n<s;n++){let r=i[n];e.shapes.push(r.uuid)}else e.shapes.push(i.uuid);return e.options=Object.assign({},t),t.extrudePath!==void 0&&(e.options.extrudePath=t.extrudePath.toJSON()),e}var An=class i extends Xe{constructor(t=1,e=1,n=1,s=1){super(),this.type="PlaneGeometry",this.parameters={width:t,height:e,widthSegments:n,heightSegments:s};let r=t/2,a=e/2,o=Math.floor(n),A=Math.floor(s),l=o+1,c=A+1,u=t/o,h=e/A,d=[],m=[],S=[],f=[];for(let p=0;p<c;p++){let M=p*h-a;for(let E=0;E<l;E++){let v=E*u-r;m.push(v,-M,0),S.push(0,0,1),f.push(E/o),f.push(1-p/A)}}for(let p=0;p<A;p++)for(let M=0;M<o;M++){let E=M+l*p,v=M+l*(p+1),R=M+1+l*(p+1),T=M+1+l*p;d.push(E,v,T),d.push(v,R,T)}this.setIndex(d),this.setAttribute("position",new Ue(m,3)),this.setAttribute("normal",new Ue(S,3)),this.setAttribute("uv",new Ue(f,2))}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new i(t.width,t.height,t.widthSegments,t.heightSegments)}};function Ei(i){let t={};for(let e in i){t[e]={};for(let n in i[e]){let s=i[e][n];if(xl(s))s.isRenderTargetTexture?(Vt("UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms()."),t[e][n]=null):t[e][n]=s.clone();else if(Array.isArray(s))if(xl(s[0])){let r=[];for(let a=0,o=s.length;a<o;a++)r[a]=s[a].clone();t[e][n]=r}else t[e][n]=s.slice();else t[e][n]=s}}return t}function Pe(i){let t={};for(let e=0;e<i.length;e++){let n=Ei(i[e]);for(let s in n)t[s]=n[s]}return t}function xl(i){return i&&(i.isColor||i.isMatrix3||i.isMatrix4||i.isVector2||i.isVector3||i.isVector4||i.isTexture||i.isQuaternion)}function uu(i){let t=[];for(let e=0;e<i.length;e++)t.push(i[e].clone());return t}function pA(i){let t=i.getRenderTarget();return t===null?i.outputColorSpace:t.isXRRenderTarget===!0?t.texture.colorSpace:ne.workingColorSpace}var uc={clone:Ei,merge:Pe},du=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,fu=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`,Qe=class extends jn{constructor(t){super(),this.isShaderMaterial=!0,this.type="ShaderMaterial",this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=du,this.fragmentShader=fu,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,t!==void 0&&this.setValues(t)}copy(t){return super.copy(t),this.fragmentShader=t.fragmentShader,this.vertexShader=t.vertexShader,this.uniforms=Ei(t.uniforms),this.uniformsGroups=uu(t.uniformsGroups),this.defines=Object.assign({},t.defines),this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.fog=t.fog,this.lights=t.lights,this.clipping=t.clipping,this.extensions=Object.assign({},t.extensions),this.glslVersion=t.glslVersion,this.defaultAttributeValues=Object.assign({},t.defaultAttributeValues),this.index0AttributeName=t.index0AttributeName,this.uniformsNeedUpdate=t.uniformsNeedUpdate,this}toJSON(t){let e=super.toJSON(t);e.glslVersion=this.glslVersion,e.uniforms={};for(let s in this.uniforms){let a=this.uniforms[s].value;a&&a.isTexture?e.uniforms[s]={type:"t",value:a.toJSON(t).uuid}:a&&a.isColor?e.uniforms[s]={type:"c",value:a.getHex()}:a&&a.isVector2?e.uniforms[s]={type:"v2",value:a.toArray()}:a&&a.isVector3?e.uniforms[s]={type:"v3",value:a.toArray()}:a&&a.isVector4?e.uniforms[s]={type:"v4",value:a.toArray()}:a&&a.isMatrix3?e.uniforms[s]={type:"m3",value:a.toArray()}:a&&a.isMatrix4?e.uniforms[s]={type:"m4",value:a.toArray()}:e.uniforms[s]={value:a}}Object.keys(this.defines).length>0&&(e.defines=this.defines),e.vertexShader=this.vertexShader,e.fragmentShader=this.fragmentShader,e.lights=this.lights,e.clipping=this.clipping;let n={};for(let s in this.extensions)this.extensions[s]===!0&&(n[s]=!0);return Object.keys(n).length>0&&(e.extensions=n),e}fromJSON(t,e){if(super.fromJSON(t,e),t.uniforms!==void 0)for(let n in t.uniforms){let s=t.uniforms[n];switch(this.uniforms[n]={},s.type){case"t":this.uniforms[n].value=e[s.value]||null;break;case"c":this.uniforms[n].value=new jt().setHex(s.value);break;case"v2":this.uniforms[n].value=new yt().fromArray(s.value);break;case"v3":this.uniforms[n].value=new N().fromArray(s.value);break;case"v4":this.uniforms[n].value=new fe().fromArray(s.value);break;case"m3":this.uniforms[n].value=new Yt().fromArray(s.value);break;case"m4":this.uniforms[n].value=new ce().fromArray(s.value);break;default:this.uniforms[n].value=s.value}}if(t.defines!==void 0&&(this.defines=t.defines),t.vertexShader!==void 0&&(this.vertexShader=t.vertexShader),t.fragmentShader!==void 0&&(this.fragmentShader=t.fragmentShader),t.glslVersion!==void 0&&(this.glslVersion=t.glslVersion),t.extensions!==void 0)for(let n in t.extensions)this.extensions[n]=t.extensions[n];return t.lights!==void 0&&(this.lights=t.lights),t.clipping!==void 0&&(this.clipping=t.clipping),this}},Ki=class extends Qe{constructor(t){super(t),this.isRawShaderMaterial=!0,this.type="RawShaderMaterial"}},xn=class extends jn{constructor(t){super(),this.isMeshStandardMaterial=!0,this.type="MeshStandardMaterial",this.defines={STANDARD:""},this.color=new jt(16777215),this.roughness=1,this.metalness=0,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new jt(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=to,this.normalScale=new yt(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.roughnessMap=null,this.metalnessMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new On,this.envMapIntensity=1,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.flatShading=!1,this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.defines={STANDARD:""},this.color.copy(t.color),this.roughness=t.roughness,this.metalness=t.metalness,this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.emissive.copy(t.emissive),this.emissiveMap=t.emissiveMap,this.emissiveIntensity=t.emissiveIntensity,this.bumpMap=t.bumpMap,this.bumpScale=t.bumpScale,this.normalMap=t.normalMap,this.normalMapType=t.normalMapType,this.normalScale.copy(t.normalScale),this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.roughnessMap=t.roughnessMap,this.metalnessMap=t.metalnessMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.envMapRotation.copy(t.envMapRotation),this.envMapIntensity=t.envMapIntensity,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.flatShading=t.flatShading,this.fog=t.fog,this}};var $r=class extends jn{constructor(t){super(),this.isMeshDepthMaterial=!0,this.type="MeshDepthMaterial",this.depthPacking=Zl,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(t)}copy(t){return super.copy(t),this.depthPacking=t.depthPacking,this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this}},ta=class extends jn{constructor(t){super(),this.isMeshDistanceMaterial=!0,this.type="MeshDistanceMaterial",this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(t)}copy(t){return super.copy(t),this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this}};function Bi(i,t){return!i||i.constructor===t?i:typeof t.BYTES_PER_ELEMENT=="number"?new t(i):Array.prototype.slice.call(i)}function wr(i){return i!==void 0&&i.inTangents!==void 0&&i.outTangents!==void 0}var $n=class{constructor(t,e,n,s){this.parameterPositions=t,this._cachedIndex=0,this.resultBuffer=s!==void 0?s:new e.constructor(n),this.sampleValues=e,this.valueSize=n,this.settings=null,this.DefaultSettings_={}}evaluate(t){let e=this.parameterPositions,n=this._cachedIndex,s=e[n],r=e[n-1];n:{t:{let a;e:{i:if(!(t<s)){for(let o=n+2;;){if(s===void 0){if(t<r)break i;return n=e.length,this._cachedIndex=n,this.copySampleValue_(n-1)}if(n===o)break;if(r=s,s=e[++n],t<s)break t}a=e.length;break e}if(!(t>=r)){let o=e[1];t<o&&(n=2,r=o);for(let A=n-2;;){if(r===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(n===A)break;if(s=r,r=e[--n-1],t>=r)break t}a=n,n=0;break e}break n}for(;n<a;){let o=n+a>>>1;t<e[o]?a=o:n=o+1}if(s=e[n],r=e[n-1],r===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(s===void 0)return n=e.length,this._cachedIndex=n,this.copySampleValue_(n-1)}this._cachedIndex=n,this.intervalChanged_(n,r,s)}return this.interpolate_(n,r,t,s)}getSettings_(){return this.settings||this.DefaultSettings_}copySampleValue_(t){let e=this.resultBuffer,n=this.sampleValues,s=this.valueSize,r=t*s;for(let a=0;a!==s;++a)e[a]=n[r+a];return e}interpolate_(){throw new Error("THREE.Interpolant: Call to abstract method.")}intervalChanged_(){}},ea=class extends $n{constructor(t,e,n,s){super(t,e,n,s),this._weightPrev=-0,this._offsetPrev=-0,this._weightNext=-0,this._offsetNext=-0,this.DefaultSettings_={endingStart:Do,endingEnd:Do}}intervalChanged_(t,e,n){let s=this.parameterPositions,r=t-2,a=t+1,o=s[r],A=s[a];if(o===void 0)switch(this.getSettings_().endingStart){case Po:r=t,o=2*e-n;break;case Bo:r=s.length-2,o=e+s[r]-s[r+1];break;default:r=t,o=n}if(A===void 0)switch(this.getSettings_().endingEnd){case Po:a=t,A=2*n-e;break;case Bo:a=1,A=n+s[1]-s[0];break;default:a=t-1,A=e}let l=(n-e)*.5,c=this.valueSize;this._weightPrev=l/(e-o),this._weightNext=l/(A-n),this._offsetPrev=r*c,this._offsetNext=a*c}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,c=this._offsetPrev,u=this._offsetNext,h=this._weightPrev,d=this._weightNext,m=(n-e)/(s-e),S=m*m,f=S*m,p=-h*f+2*h*S-h*m,M=(1+h)*f+(-1.5-2*h)*S+(-.5+h)*m+1,E=(-1-d)*f+(1.5+d)*S+.5*m,v=d*f-d*S;for(let R=0;R!==o;++R)r[R]=p*a[c+R]+M*a[l+R]+E*a[A+R]+v*a[u+R];return r}},na=class extends $n{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,c=(n-e)/(s-e),u=1-c;for(let h=0;h!==o;++h)r[h]=a[l+h]*u+a[A+h]*c;return r}},ia=class extends $n{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t){return this.copySampleValue_(t-1)}},sa=class extends $n{interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,c=this.inTangents,u=this.outTangents;if(!c||!u){let m=(n-e)/(s-e),S=1-m;for(let f=0;f!==o;++f)r[f]=a[l+f]*S+a[A+f]*m;return r}let h=o*2,d=t-1;for(let m=0;m!==o;++m){let S=a[l+m],f=a[A+m],p=d*h+m*2,M=u[p],E=u[p+1],v=t*h+m*2,R=c[v],T=c[v+1],g=mu(n,e,M,R,s);r[m]=dc(g,S,E,T,f)}return r}};function dc(i,t,e,n,s){let r=1-i;return r*r*r*t+3*r*r*i*e+3*r*i*i*n+i*i*i*s}function pu(i,t,e,n,s){let r=1-i;return 3*r*r*(e-t)+6*r*i*(n-e)+3*i*i*(s-n)}function mu(i,t,e,n,s){let r=(i-t)/(s-t);for(let a=0;a<8;a++){let o=dc(r,t,e,n,s)-i;if(Math.abs(o)<1e-10)break;let A=pu(r,t,e,n,s);if(Math.abs(A)<1e-10)break;r=Math.max(0,Math.min(1,r-o/A))}return r}var je=class{constructor(t,e,n,s){if(t===void 0)throw new Error("THREE.KeyframeTrack: track name is undefined");if(e===void 0||e.length===0)throw new Error("THREE.KeyframeTrack: no keyframes in track named "+t);this.name=t,this.times=Bi(e,this.TimeBufferType),this.values=Bi(n,this.ValueBufferType),this.setInterpolation(s||this.DefaultInterpolation)}static toJSON(t){let e=t.constructor,n;if(e.toJSON!==this.toJSON)n=e.toJSON(t);else{n={name:t.name,times:Bi(t.times,Array),values:Bi(t.values,Array)};let s=t.getInterpolation();s!==t.DefaultInterpolation&&(n.interpolation=s),wr(t.settings)&&(n.settings={inTangents:Bi(t.settings.inTangents,Array),outTangents:Bi(t.settings.outTangents,Array)})}return n.type=t.ValueTypeName,n}InterpolantFactoryMethodDiscrete(t){return new ia(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodLinear(t){return new na(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodSmooth(t){return new ea(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodBezier(t){let e=new sa(this.times,this.values,this.getValueSize(),t);return this.settings&&(e.inTangents=this.settings.inTangents,e.outTangents=this.settings.outTangents),e}setInterpolation(t){let e;switch(t){case Ms:e=this.InterpolantFactoryMethodDiscrete;break;case Gr:e=this.InterpolantFactoryMethodLinear;break;case Cr:e=this.InterpolantFactoryMethodSmooth;break;case No:e=this.InterpolantFactoryMethodBezier;break}if(e===void 0){let n="unsupported interpolation for "+this.ValueTypeName+" keyframe track named "+this.name;if(this.createInterpolant===void 0)if(t!==this.DefaultInterpolation)this.setInterpolation(this.DefaultInterpolation);else throw new Error(n);return Vt("KeyframeTrack:",n),this}return this.createInterpolant=e,this}getInterpolation(){switch(this.createInterpolant){case this.InterpolantFactoryMethodDiscrete:return Ms;case this.InterpolantFactoryMethodLinear:return Gr;case this.InterpolantFactoryMethodSmooth:return Cr;case this.InterpolantFactoryMethodBezier:return No}}getValueSize(){return this.values.length/this.times.length}shift(t){if(t!==0){let e=this.times;for(let n=0,s=e.length;n!==s;++n)e[n]+=t;wr(this.settings)&&(yl(this.settings.inTangents,t),yl(this.settings.outTangents,t))}return this}scale(t){if(t!==1){let e=this.times;for(let n=0,s=e.length;n!==s;++n)e[n]*=t;wr(this.settings)&&(Sl(this.settings.inTangents,t),Sl(this.settings.outTangents,t))}return this}trim(t,e){let n=this.times,s=n.length,r=0,a=s-1;for(;r!==s&&n[r]<t;)++r;for(;a!==-1&&n[a]>e;)--a;if(++a,r!==0||a!==s){r>=a&&(a=Math.max(a,1),r=a-1);let o=this.getValueSize();this.times=n.slice(r,a),this.values=this.values.slice(r*o,a*o)}return this}validate(){let t=!0,e=this.getValueSize();e-Math.floor(e)!==0&&(zt("KeyframeTrack: Invalid value size in track.",this),t=!1);let n=this.times,s=this.values,r=n.length;r===0&&(zt("KeyframeTrack: Track is empty.",this),t=!1);let a=null;for(let o=0;o!==r;o++){let A=n[o];if(typeof A=="number"&&isNaN(A)){zt("KeyframeTrack: Time is not a valid number.",this,o,A),t=!1;break}if(a!==null&&a>A){zt("KeyframeTrack: Out of order keys.",this,o,A,a),t=!1;break}a=A}if(s!==void 0&&gh(s))for(let o=0,A=s.length;o!==A;++o){let l=s[o];if(isNaN(l)){zt("KeyframeTrack: Value is not a valid number.",this,o,l),t=!1;break}}return t}optimize(){let t=this.times.slice(),e=this.values.slice(),n=this.getValueSize(),s=this.getInterpolation()===Cr,r=t.length-1,a=1;for(let o=1;o<r;++o){let A=!1,l=t[o],c=t[o+1];if(l!==c&&(o!==1||l!==t[0]))if(s)A=!0;else{let u=o*n,h=u-n,d=u+n;for(let m=0;m!==n;++m){let S=e[u+m];if(S!==e[h+m]||S!==e[d+m]){A=!0;break}}}if(A){if(o!==a){t[a]=t[o];let u=o*n,h=a*n;for(let d=0;d!==n;++d)e[h+d]=e[u+d]}++a}}if(r>0){t[a]=t[r];for(let o=r*n,A=a*n,l=0;l!==n;++l)e[A+l]=e[o+l];++a}return a!==t.length?(this.times=t.slice(0,a),this.values=e.slice(0,a*n)):(this.times=t,this.values=e),this}clone(){let t=this.times.slice(),e=this.values.slice(),n=this.constructor,s=new n(this.name,t,e);return s.createInterpolant=this.createInterpolant,wr(this.settings)&&(s.settings={inTangents:this.settings.inTangents.slice(),outTangents:this.settings.outTangents.slice()}),s}};function yl(i,t){for(let e=0,n=i.length;e!==n;e+=2)i[e]+=t}function Sl(i,t){for(let e=0,n=i.length;e!==n;e+=2)i[e]*=t}je.prototype.ValueTypeName="";je.prototype.TimeBufferType=Float32Array;je.prototype.ValueBufferType=Float32Array;je.prototype.DefaultInterpolation=Gr;var ti=class extends je{constructor(t,e,n){super(t,e,n)}};ti.prototype.ValueTypeName="bool";ti.prototype.ValueBufferType=Array;ti.prototype.DefaultInterpolation=Ms;ti.prototype.InterpolantFactoryMethodLinear=void 0;ti.prototype.InterpolantFactoryMethodSmooth=void 0;var ra=class extends je{constructor(t,e,n,s){super(t,e,n,s)}};ra.prototype.ValueTypeName="color";var aa=class extends je{constructor(t,e,n,s){super(t,e,n,s)}};aa.prototype.ValueTypeName="number";var oa=class extends $n{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=(n-e)/(s-e),l=t*o;for(let c=l+o;l!==c;l+=4)an.slerpFlat(r,0,a,l-o,a,l,A);return r}},zs=class extends je{constructor(t,e,n,s){super(t,e,n,s)}InterpolantFactoryMethodLinear(t){return new oa(this.times,this.values,this.getValueSize(),t)}};zs.prototype.ValueTypeName="quaternion";zs.prototype.InterpolantFactoryMethodSmooth=void 0;var ei=class extends je{constructor(t,e,n){super(t,e,n)}};ei.prototype.ValueTypeName="string";ei.prototype.ValueBufferType=Array;ei.prototype.DefaultInterpolation=Ms;ei.prototype.InterpolantFactoryMethodLinear=void 0;ei.prototype.InterpolantFactoryMethodSmooth=void 0;var Aa=class extends je{constructor(t,e,n,s){super(t,e,n,s)}};Aa.prototype.ValueTypeName="vector";var la=class{constructor(t,e,n){let s=this,r=!1,a=0,o=0,A,l=[];this.onStart=void 0,this.onLoad=t,this.onProgress=e,this.onError=n,this._abortController=null,this.itemStart=function(c){o++,r===!1&&s.onStart!==void 0&&s.onStart(c,a,o),r=!0},this.itemEnd=function(c){a++,s.onProgress!==void 0&&s.onProgress(c,a,o),a===o&&(r=!1,s.onLoad!==void 0&&s.onLoad())},this.itemError=function(c){s.onError!==void 0&&s.onError(c)},this.resolveURL=function(c){return c=c.normalize("NFC"),A?A(c):c},this.setURLModifier=function(c){return A=c,this},this.addHandler=function(c,u){return l.push(c,u),this},this.removeHandler=function(c){let u=l.indexOf(c);return u!==-1&&l.splice(u,2),this},this.getHandler=function(c){for(let u=0,h=l.length;u<h;u+=2){let d=l[u],m=l[u+1];if(d.global&&(d.lastIndex=0),d.test(c))return m}return null},this.abort=function(){return this.abortController.abort(),this._abortController=null,this}}get abortController(){return this._abortController||(this._abortController=new AbortController),this._abortController}},fc=new la,ca=class{constructor(t){this.manager=t!==void 0?t:fc,this.crossOrigin="anonymous",this.withCredentials=!1,this.path="",this.resourcePath="",this.requestHeader={},this.priority="auto",this.cache="default",typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}load(){}loadAsync(t,e){let n=this;return new Promise(function(s,r){n.load(t,s,e,r)})}parse(){}setCrossOrigin(t){return this.crossOrigin=t,this}setWithCredentials(t){return this.withCredentials=t,this}setPath(t){return this.path=t,this}setResourcePath(t){return this.resourcePath=t,this}setRequestHeader(t){return this.requestHeader=t,this}setPriority(t){return this.priority=t,this}setCache(t){return this.cache=t,this}abort(){return this}};ca.DEFAULT_MATERIAL_NAME="__DEFAULT";var Rr=new N,Ir=new an,Mn=new N,Si=class extends on{constructor(){super(),this.isCamera=!0,this.type="Camera",this.matrixWorldInverse=new ce,this.projectionMatrix=new ce,this.projectionMatrixInverse=new ce,this.coordinateSystem=rn,this._reversedDepth=!1}get reversedDepth(){return this._reversedDepth}copy(t,e){return super.copy(t,e),this.matrixWorldInverse.copy(t.matrixWorldInverse),this.projectionMatrix.copy(t.projectionMatrix),this.projectionMatrixInverse.copy(t.projectionMatrixInverse),this.coordinateSystem=t.coordinateSystem,this}getWorldDirection(t){return super.getWorldDirection(t).negate()}updateMatrixWorld(t){super.updateMatrixWorld(t),this.matrixWorld.decompose(Rr,Ir,Mn),Mn.x===1&&Mn.y===1&&Mn.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Rr,Ir,Mn.set(1,1,1)).invert()}updateWorldMatrix(t,e,n=!1){super.updateWorldMatrix(t,e,n),this.matrixWorld.decompose(Rr,Ir,Mn),Mn.x===1&&Mn.y===1&&Mn.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Rr,Ir,Mn.set(1,1,1)).invert()}clone(){return new this.constructor().copy(this)}},Kn=new N,vl=new yt,Ml=new yt,Ge=class extends Si{constructor(t=50,e=1,n=.1,s=2e3){super(),this.isPerspectiveCamera=!0,this.type="PerspectiveCamera",this.fov=t,this.zoom=1,this.near=n,this.far=s,this.focus=10,this.aspect=e,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.fov=t.fov,this.zoom=t.zoom,this.near=t.near,this.far=t.far,this.focus=t.focus,this.aspect=t.aspect,this.view=t.view===null?null:Object.assign({},t.view),this.filmGauge=t.filmGauge,this.filmOffset=t.filmOffset,this}setFocalLength(t){let e=.5*this.getFilmHeight()/t;this.fov=Vr*2*Math.atan(e),this.updateProjectionMatrix()}getFocalLength(){let t=Math.tan(lo*.5*this.fov);return .5*this.getFilmHeight()/t}getEffectiveFOV(){return Vr*2*Math.atan(Math.tan(lo*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(t,e,n){Kn.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),e.set(Kn.x,Kn.y).multiplyScalar(-t/Kn.z),Kn.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),n.set(Kn.x,Kn.y).multiplyScalar(-t/Kn.z)}getViewSize(t,e){return this.getViewBounds(t,vl,Ml),e.subVectors(Ml,vl)}setViewOffset(t,e,n,s,r,a){this.aspect=t/e,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=n,this.view.offsetY=s,this.view.width=r,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=this.near,e=t*Math.tan(lo*.5*this.fov)/this.zoom,n=2*e,s=this.aspect*n,r=-.5*s,a=this.view;if(this.view!==null&&this.view.enabled){let A=a.fullWidth,l=a.fullHeight;r+=a.offsetX*s/A,e-=a.offsetY*n/l,s*=a.width/A,n*=a.height/l}let o=this.filmOffset;o!==0&&(r+=t*o/this.getFilmWidth()),this.projectionMatrix.makePerspective(r,r+s,e,e-n,t,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.fov=this.fov,e.object.zoom=this.zoom,e.object.near=this.near,e.object.far=this.far,e.object.focus=this.focus,e.object.aspect=this.aspect,this.view!==null&&(e.object.view=Object.assign({},this.view)),e.object.filmGauge=this.filmGauge,e.object.filmOffset=this.filmOffset,e}};var ha=class extends Si{constructor(t=-1,e=1,n=1,s=-1,r=.1,a=2e3){super(),this.isOrthographicCamera=!0,this.type="OrthographicCamera",this.zoom=1,this.view=null,this.left=t,this.right=e,this.top=n,this.bottom=s,this.near=r,this.far=a,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.left=t.left,this.right=t.right,this.top=t.top,this.bottom=t.bottom,this.near=t.near,this.far=t.far,this.zoom=t.zoom,this.view=t.view===null?null:Object.assign({},t.view),this}setViewOffset(t,e,n,s,r,a){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=n,this.view.offsetY=s,this.view.width=r,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=(this.right-this.left)/(2*this.zoom),e=(this.top-this.bottom)/(2*this.zoom),n=(this.right+this.left)/2,s=(this.top+this.bottom)/2,r=n-t,a=n+t,o=s+e,A=s-e;if(this.view!==null&&this.view.enabled){let l=(this.right-this.left)/this.view.fullWidth/this.zoom,c=(this.top-this.bottom)/this.view.fullHeight/this.zoom;r+=l*this.view.offsetX,a=r+l*this.view.width,o-=c*this.view.offsetY,A=o-c*this.view.height}this.projectionMatrix.makeOrthographic(r,a,o,A,this.near,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.zoom=this.zoom,e.object.left=this.left,e.object.right=this.right,e.object.top=this.top,e.object.bottom=this.bottom,e.object.near=this.near,e.object.far=this.far,this.view!==null&&(e.object.view=Object.assign({},this.view)),e}};var Qi=class extends Xe{constructor(){super(),this.isInstancedBufferGeometry=!0,this.type="InstancedBufferGeometry",this.instanceCount=1/0}copy(t){return super.copy(t),this.instanceCount=t.instanceCount,this}toJSON(){let t=super.toJSON();return t.instanceCount=this.instanceCount,t.isInstancedBufferGeometry=!0,t}};var Oi=-90,ki=1,ji=class extends on{constructor(t,e,n){super(),this.type="CubeCamera",this.renderTarget=n,this.coordinateSystem=null,this.activeMipmapLevel=0;let s=new Ge(Oi,ki,t,e);s.layers=this.layers,this.add(s);let r=new Ge(Oi,ki,t,e);r.layers=this.layers,this.add(r);let a=new Ge(Oi,ki,t,e);a.layers=this.layers,this.add(a);let o=new Ge(Oi,ki,t,e);o.layers=this.layers,this.add(o);let A=new Ge(Oi,ki,t,e);A.layers=this.layers,this.add(A);let l=new Ge(Oi,ki,t,e);l.layers=this.layers,this.add(l)}updateCoordinateSystem(){let t=this.coordinateSystem,e=this.children.concat(),[n,s,r,a,o,A]=e;for(let l of e)this.remove(l);if(t===rn)n.up.set(0,1,0),n.lookAt(1,0,0),s.up.set(0,1,0),s.lookAt(-1,0,0),r.up.set(0,0,-1),r.lookAt(0,1,0),a.up.set(0,0,1),a.lookAt(0,-1,0),o.up.set(0,1,0),o.lookAt(0,0,1),A.up.set(0,1,0),A.lookAt(0,0,-1);else if(t===Es)n.up.set(0,-1,0),n.lookAt(-1,0,0),s.up.set(0,-1,0),s.lookAt(1,0,0),r.up.set(0,0,1),r.lookAt(0,1,0),a.up.set(0,0,-1),a.lookAt(0,-1,0),o.up.set(0,-1,0),o.lookAt(0,0,1),A.up.set(0,-1,0),A.lookAt(0,0,-1);else throw new Error("THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: "+t);for(let l of e)this.add(l),l.updateMatrixWorld()}update(t,e){this.parent===null&&this.updateMatrixWorld();let{renderTarget:n,activeMipmapLevel:s}=this;this.coordinateSystem!==t.coordinateSystem&&(this.coordinateSystem=t.coordinateSystem,this.updateCoordinateSystem());let[r,a,o,A,l,c]=this.children,u=t.getRenderTarget(),h=t.getActiveCubeFace(),d=t.getActiveMipmapLevel(),m=t.xr.enabled;t.xr.enabled=!1;let S=n.texture.mipmapsAutoUpdate;n.texture.mipmapsAutoUpdate=!1;let f=!1;t.isWebGLRenderer===!0?f=t.state.buffers.depth.getReversed():f=t.reversedDepthBuffer,t.setRenderTarget(n,0,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,r),t.setRenderTarget(n,1,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,a),t.setRenderTarget(n,2,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,o),t.setRenderTarget(n,3,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,A),t.setRenderTarget(n,4,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,l),n.texture.mipmapsAutoUpdate=S,t.setRenderTarget(n,5,s),f&&t.autoClear===!1&&t.clearDepth(),t.render(e,c),t.setRenderTarget(u,h,d),t.xr.enabled=m,n.texture.needsPMREMUpdate=!0}},ua=class extends Ge{constructor(t=[]){super(),this.isArrayCamera=!0,this.isMultiViewCamera=!1,this.cameras=t,this.perCameraFrustumCulled=!1}};var mA="\\[\\]\\.:\\/",gu=new RegExp("["+mA+"]","g"),gA="[^"+mA+"]",xu="[^"+mA.replace("\\.","")+"]",yu=/((?:WC+[\/:])*)/.source.replace("WC",gA),Su=/(WCOD+)?/.source.replace("WCOD",xu),vu=/(?:\.(WC+)(?:\[(.+)\])?)?/.source.replace("WC",gA),Mu=/\.(WC+)(?:\[(.+)\])?/.source.replace("WC",gA),_u=new RegExp("^"+yu+Su+vu+Mu+"$"),bu=["material","materials","bones","map"],zo=class{constructor(t,e,n){let s=n||de.parseTrackName(e);this._targetGroup=t,this._bindings=t.subscribe_(e,s)}getValue(t,e){this.bind();let n=this._targetGroup.nCachedObjects_,s=this._bindings[n];s!==void 0&&s.getValue(t,e)}setValue(t,e){let n=this._bindings;for(let s=this._targetGroup.nCachedObjects_,r=n.length;s!==r;++s)n[s].setValue(t,e)}bind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,n=t.length;e!==n;++e)t[e].bind()}unbind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,n=t.length;e!==n;++e)t[e].unbind()}},de=class i{constructor(t,e,n){this.path=e,this.parsedPath=n||i.parseTrackName(e),this.node=i.findNode(t,this.parsedPath.nodeName),this.rootNode=t,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}static create(t,e,n){return t&&t.isAnimationObjectGroup?new i.Composite(t,e,n):new i(t,e,n)}static sanitizeNodeName(t){return t.replace(/\s/g,"_").replace(gu,"")}static parseTrackName(t){let e=_u.exec(t);if(e===null)throw new Error("THREE.PropertyBinding: Cannot parse trackName: "+t);let n={nodeName:e[2],objectName:e[3],objectIndex:e[4],propertyName:e[5],propertyIndex:e[6]},s=n.nodeName&&n.nodeName.lastIndexOf(".");if(s!==void 0&&s!==-1){let r=n.nodeName.substring(s+1);bu.indexOf(r)!==-1&&(n.nodeName=n.nodeName.substring(0,s),n.objectName=r)}if(n.propertyName===null||n.propertyName.length===0)throw new Error("THREE.PropertyBinding: can not parse propertyName from trackName: "+t);return n}static findNode(t,e){if(e===void 0||e===""||e==="."||e===-1||e===t.name||e===t.uuid)return t;if(t.skeleton){let n=t.skeleton.getBoneByName(e);if(n!==void 0)return n}if(t.children){let n=function(r){for(let a=0;a<r.length;a++){let o=r[a];if(o.name===e||o.uuid===e)return o;let A=n(o.children);if(A)return A}return null},s=n(t.children);if(s)return s}return null}_getValue_unavailable(){}_setValue_unavailable(){}_getValue_direct(t,e){t[e]=this.targetObject[this.propertyName]}_getValue_array(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)t[e++]=n[s]}_getValue_arrayElement(t,e){t[e]=this.resolvedProperty[this.propertyIndex]}_getValue_toArray(t,e){this.resolvedProperty.toArray(t,e)}_setValue_direct(t,e){this.targetObject[this.propertyName]=t[e]}_setValue_direct_setNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.needsUpdate=!0}_setValue_direct_setMatrixWorldNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_array(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++]}_setValue_array_setNeedsUpdate(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++];this.targetObject.needsUpdate=!0}_setValue_array_setMatrixWorldNeedsUpdate(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++];this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_arrayElement(t,e){this.resolvedProperty[this.propertyIndex]=t[e]}_setValue_arrayElement_setNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.needsUpdate=!0}_setValue_arrayElement_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_fromArray(t,e){this.resolvedProperty.fromArray(t,e)}_setValue_fromArray_setNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.needsUpdate=!0}_setValue_fromArray_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.matrixWorldNeedsUpdate=!0}_getValue_unbound(t,e){this.bind(),this.getValue(t,e)}_setValue_unbound(t,e){this.bind(),this.setValue(t,e)}bind(){let t=this.node,e=this.parsedPath,n=e.objectName,s=e.propertyName,r=e.propertyIndex;if(t||(t=i.findNode(this.rootNode,e.nodeName),this.node=t),this.getValue=this._getValue_unavailable,this.setValue=this._setValue_unavailable,!t){Vt("PropertyBinding: No target node found for track: "+this.path+".");return}if(n){let l=e.objectIndex;switch(n){case"materials":if(!t.material){zt("PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.materials){zt("PropertyBinding: Can not bind to material.materials as node.material does not have a materials array.",this);return}t=t.material.materials;break;case"bones":if(!t.skeleton){zt("PropertyBinding: Can not bind to bones as node does not have a skeleton.",this);return}t=t.skeleton.bones;for(let c=0;c<t.length;c++)if(t[c].name===l){l=c;break}break;case"map":if("map"in t){t=t.map;break}if(!t.material){zt("PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.map){zt("PropertyBinding: Can not bind to material.map as node.material does not have a map.",this);return}t=t.material.map;break;default:if(t[n]===void 0){zt("PropertyBinding: Can not bind to objectName of node undefined.",this);return}t=t[n]}if(l!==void 0){if(t[l]===void 0){zt("PropertyBinding: Trying to bind to objectIndex of objectName, but is undefined.",this,t);return}t=t[l]}}let a=t[s];if(a===void 0){let l=e.nodeName;zt("PropertyBinding: Trying to update property for track: "+l+"."+s+" but it wasn't found.",t);return}let o=this.Versioning.None;this.targetObject=t,t.isMaterial===!0?o=this.Versioning.NeedsUpdate:t.isObject3D===!0&&(o=this.Versioning.MatrixWorldNeedsUpdate);let A=this.BindingType.Direct;if(r!==void 0){if(s==="morphTargetInfluences"){if(!t.geometry){zt("PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.",this);return}if(!t.geometry.morphAttributes){zt("PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.morphAttributes.",this);return}t.morphTargetDictionary[r]!==void 0&&(r=t.morphTargetDictionary[r])}A=this.BindingType.ArrayElement,this.resolvedProperty=a,this.propertyIndex=r}else a.fromArray!==void 0&&a.toArray!==void 0?(A=this.BindingType.HasFromToArray,this.resolvedProperty=a):Array.isArray(a)?(A=this.BindingType.EntireArray,this.resolvedProperty=a):this.propertyName=s;this.getValue=this.GetterByBindingType[A],this.setValue=this.SetterByBindingTypeAndVersioning[A][o]}unbind(){this.node=null,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}};de.Composite=zo;de.prototype.BindingType={Direct:0,EntireArray:1,ArrayElement:2,HasFromToArray:3};de.prototype.Versioning={None:0,NeedsUpdate:1,MatrixWorldNeedsUpdate:2};de.prototype.GetterByBindingType=[de.prototype._getValue_direct,de.prototype._getValue_array,de.prototype._getValue_arrayElement,de.prototype._getValue_toArray];de.prototype.SetterByBindingTypeAndVersioning=[[de.prototype._setValue_direct,de.prototype._setValue_direct_setNeedsUpdate,de.prototype._setValue_direct_setMatrixWorldNeedsUpdate],[de.prototype._setValue_array,de.prototype._setValue_array_setNeedsUpdate,de.prototype._setValue_array_setMatrixWorldNeedsUpdate],[de.prototype._setValue_arrayElement,de.prototype._setValue_arrayElement_setNeedsUpdate,de.prototype._setValue_arrayElement_setMatrixWorldNeedsUpdate],[de.prototype._setValue_fromArray,de.prototype._setValue_fromArray_setNeedsUpdate,de.prototype._setValue_fromArray_setMatrixWorldNeedsUpdate]];var Eg=new Float32Array(1);var _A=class _A{constructor(t,e,n,s){this.elements=[1,0,0,1],t!==void 0&&this.set(t,e,n,s)}identity(){return this.set(1,0,0,1),this}fromArray(t,e=0){for(let n=0;n<4;n++)this.elements[n]=t[n+e];return this}set(t,e,n,s){let r=this.elements;return r[0]=t,r[2]=e,r[1]=n,r[3]=s,this}};_A.prototype.isMatrix2=!0;var Wo=_A;function xA(i,t,e,n){let s=Eu(n);switch(e){case oA:return i*t;case Sa:return i*t/s.components*s.byteLength;case va:return i*t/s.components*s.byteLength;case ii:return i*t*2/s.components*s.byteLength;case Ma:return i*t*2/s.components*s.byteLength;case AA:return i*t*3/s.components*s.byteLength;case en:return i*t*4/s.components*s.byteLength;case _a:return i*t*4/s.components*s.byteLength;case Xs:case Zs:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*8;case qs:case Js:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case Ea:case wa:return Math.max(i,16)*Math.max(t,8)/4;case ba:case Ta:return Math.max(i,8)*Math.max(t,8)/2;case Ra:case Ia:case Ua:case Fa:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*8;case Ca:case Ks:case La:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case Na:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case Da:return Math.floor((i+4)/5)*Math.floor((t+3)/4)*16;case Pa:return Math.floor((i+4)/5)*Math.floor((t+4)/5)*16;case Ba:return Math.floor((i+5)/6)*Math.floor((t+4)/5)*16;case Oa:return Math.floor((i+5)/6)*Math.floor((t+5)/6)*16;case ka:return Math.floor((i+7)/8)*Math.floor((t+4)/5)*16;case Ga:return Math.floor((i+7)/8)*Math.floor((t+5)/6)*16;case Va:return Math.floor((i+7)/8)*Math.floor((t+7)/8)*16;case za:return Math.floor((i+9)/10)*Math.floor((t+4)/5)*16;case Wa:return Math.floor((i+9)/10)*Math.floor((t+5)/6)*16;case Ha:return Math.floor((i+9)/10)*Math.floor((t+7)/8)*16;case Ya:return Math.floor((i+9)/10)*Math.floor((t+9)/10)*16;case Xa:return Math.floor((i+11)/12)*Math.floor((t+9)/10)*16;case Za:return Math.floor((i+11)/12)*Math.floor((t+11)/12)*16;case qa:case Ja:case Ka:return Math.ceil(i/4)*Math.ceil(t/4)*16;case Qa:case ja:return Math.ceil(i/4)*Math.ceil(t/4)*8;case Qs:case $a:return Math.ceil(i/4)*Math.ceil(t/4)*16}throw new Error(`Unable to determine texture byte length for ${e} format.`)}function Eu(i){switch(i){case He:case iA:return{byteLength:1,components:1};case is:case sA:case yn:return{byteLength:2,components:1};case xa:case ya:return{byteLength:2,components:4};case tn:case ga:case cn:return{byteLength:4,components:1};case rA:case aA:return{byteLength:4,components:3}}throw new Error(`THREE.TextureUtils: Unknown texture type ${i}.`)}typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("register",{detail:{revision:"187"}}));typeof window<"u"&&(window.__THREE__?Vt("WARNING: Multiple instances of Three.js being imported."):window.__THREE__="187");function Pc(){let i=null,t=!1,e=null,n=null;function s(r,a){n=i.requestAnimationFrame(s),e(r,a)}return{start:function(){t!==!0&&e!==null&&i!==null&&(n=i.requestAnimationFrame(s),t=!0)},stop:function(){i!==null&&i.cancelAnimationFrame(n),t=!1},setAnimationLoop:function(r){e=r},setContext:function(r){i=r}}}function wu(i){let t=new WeakMap;function e(o,A){let l=o.array,c=o.usage,u=l.byteLength,h=i.createBuffer();i.bindBuffer(A,h),i.bufferData(A,l,c),o.onUploadCallback();let d;if(l instanceof Float32Array)d=i.FLOAT;else if(typeof Float16Array<"u"&&l instanceof Float16Array)d=i.HALF_FLOAT;else if(l instanceof Uint16Array)o.isFloat16BufferAttribute?d=i.HALF_FLOAT:d=i.UNSIGNED_SHORT;else if(l instanceof Int16Array)d=i.SHORT;else if(l instanceof Uint32Array)d=i.UNSIGNED_INT;else if(l instanceof Int32Array)d=i.INT;else if(l instanceof Int8Array)d=i.BYTE;else if(l instanceof Uint8Array)d=i.UNSIGNED_BYTE;else if(l instanceof Uint8ClampedArray)d=i.UNSIGNED_BYTE;else throw new Error("THREE.WebGLAttributes: Unsupported buffer data format: "+l);return{buffer:h,type:d,bytesPerElement:l.BYTES_PER_ELEMENT,version:o.version,size:u}}function n(o,A,l){let c=A.array,u=A.updateRanges;if(i.bindBuffer(l,o),u.length===0)i.bufferSubData(l,0,c);else{u.sort((d,m)=>d.start-m.start);let h=0;for(let d=1;d<u.length;d++){let m=u[h],S=u[d];S.start<=m.start+m.count+1?m.count=Math.max(m.count,S.start+S.count-m.start):(++h,u[h]=S)}u.length=h+1;for(let d=0,m=u.length;d<m;d++){let S=u[d];i.bufferSubData(l,S.start*c.BYTES_PER_ELEMENT,c,S.start,S.count)}A.clearUpdateRanges()}A.onUploadCallback()}function s(o){return o.isInterleavedBufferAttribute&&(o=o.data),t.get(o)}function r(o){o.isInterleavedBufferAttribute&&(o=o.data);let A=t.get(o);A&&(i.deleteBuffer(A.buffer),t.delete(o))}function a(o,A){if(o.isInterleavedBufferAttribute&&(o=o.data),o.isGLBufferAttribute){let c=t.get(o);(!c||c.version<o.version)&&t.set(o,{buffer:o.buffer,type:o.type,bytesPerElement:o.elementSize,version:o.version});return}let l=t.get(o);if(l===void 0)t.set(o,e(o,A));else if(l.version<o.version){if(l.size!==o.array.byteLength)throw new Error("THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.");n(l.buffer,o,A),l.version=o.version}}return{get:s,remove:r,update:a}}var Ru=`#ifdef USE_ALPHAHASH
	if ( diffuseColor.a < getAlphaHashThreshold( vPosition ) ) discard;
#endif`,Iu=`#ifdef USE_ALPHAHASH
	const float ALPHA_HASH_SCALE = 0.05;
	float hash2D( vec2 value ) {
		return fract( 1.0e4 * sin( 17.0 * value.x + 0.1 * value.y ) * ( 0.1 + abs( sin( 13.0 * value.y + value.x ) ) ) );
	}
	float hash3D( vec3 value ) {
		return hash2D( vec2( hash2D( value.xy ), value.z ) );
	}
	float getAlphaHashThreshold( vec3 position ) {
		float maxDeriv = max(
			length( dFdx( position.xyz ) ),
			length( dFdy( position.xyz ) )
		);
		float pixScale = 1.0 / ( ALPHA_HASH_SCALE * maxDeriv );
		vec2 pixScales = vec2(
			exp2( floor( log2( pixScale ) ) ),
			exp2( ceil( log2( pixScale ) ) )
		);
		vec2 alpha = vec2(
			hash3D( floor( pixScales.x * position.xyz ) ),
			hash3D( floor( pixScales.y * position.xyz ) )
		);
		float lerpFactor = fract( log2( pixScale ) );
		float x = ( 1.0 - lerpFactor ) * alpha.x + lerpFactor * alpha.y;
		float a = min( lerpFactor, 1.0 - lerpFactor );
		vec3 cases = vec3(
			x * x / ( 2.0 * a * ( 1.0 - a ) ),
			( x - 0.5 * a ) / ( 1.0 - a ),
			1.0 - ( ( 1.0 - x ) * ( 1.0 - x ) / ( 2.0 * a * ( 1.0 - a ) ) )
		);
		float threshold = ( x < ( 1.0 - a ) )
			? ( ( x < a ) ? cases.x : cases.y )
			: cases.z;
		return clamp( threshold , 1.0e-6, 1.0 );
	}
#endif`,Cu=`#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).g;
#endif`,Uu=`#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,Fu=`#ifdef USE_ALPHATEST
	#ifdef ALPHA_TO_COVERAGE
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`,Lu=`#ifdef USE_ALPHATEST
	uniform float alphaTest;
#endif`,Nu=`#ifdef USE_AOMAP
	float ambientOcclusion = ( texture2D( aoMap, vAoMapUv ).r - 1.0 ) * aoMapIntensity + 1.0;
	reflectedLight.indirectDiffuse *= ambientOcclusion;
	#if defined( USE_CLEARCOAT ) 
		clearcoatSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_SHEEN ) 
		sheenSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD )
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		reflectedLight.indirectSpecular *= computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness );
	#endif
#endif`,Du=`#ifdef USE_AOMAP
	uniform sampler2D aoMap;
	uniform float aoMapIntensity;
#endif`,Pu=`#ifdef USE_BATCHING
	#if ! defined( GL_ANGLE_multi_draw )
	#define gl_DrawID _gl_DrawID
	uniform int _gl_DrawID;
	#endif
	uniform highp sampler2D batchingTexture;
	uniform highp usampler2D batchingIdTexture;
	mat4 getBatchingMatrix( const in float i ) {
		int size = textureSize( batchingTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( batchingTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( batchingTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( batchingTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( batchingTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
	float getIndirectIndex( const in int i ) {
		int size = textureSize( batchingIdTexture, 0 ).x;
		int x = i % size;
		int y = i / size;
		return float( texelFetch( batchingIdTexture, ivec2( x, y ), 0 ).r );
	}
#endif
#ifdef USE_BATCHING_COLOR
	uniform sampler2D batchingColorTexture;
	vec4 getBatchingColor( const in float i ) {
		int size = textureSize( batchingColorTexture, 0 ).x;
		int j = int( i );
		int x = j % size;
		int y = j / size;
		return texelFetch( batchingColorTexture, ivec2( x, y ), 0 );
	}
#endif`,Bu=`#ifdef USE_BATCHING
	mat4 batchingMatrix = getBatchingMatrix( getIndirectIndex( gl_DrawID ) );
#endif`,Ou=`vec3 transformed = vec3( position );
#ifdef USE_ALPHAHASH
	vPosition = vec3( position );
#endif`,ku=`vec3 objectNormal = vec3( normal );
#ifdef USE_TANGENT
	vec3 objectTangent = vec3( tangent.xyz );
#endif`,Gu=`float G_BlinnPhong_Implicit( ) {
	return 0.25;
}
float D_BlinnPhong( const in float shininess, const in float dotNH ) {
	return RECIPROCAL_PI * ( shininess * 0.5 + 1.0 ) * pow( dotNH, shininess );
}
vec3 BRDF_BlinnPhong( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in vec3 specularColor, const in float shininess ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( specularColor, 1.0, dotVH );
	float G = G_BlinnPhong_Implicit( );
	float D = D_BlinnPhong( shininess, dotNH );
	return F * ( G * D );
} // validated`,Vu=`#ifdef USE_IRIDESCENCE
	const mat3 XYZ_TO_REC709 = mat3(
		 3.2404542, -0.9692660,  0.0556434,
		-1.5371385,  1.8760108, -0.2040259,
		-0.4985314,  0.0415560,  1.0572252
	);
	vec3 Fresnel0ToIor( vec3 fresnel0 ) {
		vec3 sqrtF0 = sqrt( fresnel0 );
		return ( vec3( 1.0 ) + sqrtF0 ) / ( vec3( 1.0 ) - sqrtF0 );
	}
	vec3 IorToFresnel0( vec3 transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - vec3( incidentIor ) ) / ( transmittedIor + vec3( incidentIor ) ) );
	}
	float IorToFresnel0( float transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - incidentIor ) / ( transmittedIor + incidentIor ));
	}
	vec3 evalSensitivity( float OPD, vec3 shift ) {
		float phase = 2.0 * PI * OPD * 1.0e-9;
		vec3 val = vec3( 5.4856e-13, 4.4201e-13, 5.2481e-13 );
		vec3 pos = vec3( 1.6810e+06, 1.7953e+06, 2.2084e+06 );
		vec3 var = vec3( 4.3278e+09, 9.3046e+09, 6.6121e+09 );
		vec3 xyz = val * sqrt( 2.0 * PI * var ) * cos( pos * phase + shift ) * exp( - pow2( phase ) * var );
		xyz.x += 9.7470e-14 * sqrt( 2.0 * PI * 4.5282e+09 ) * cos( 2.2399e+06 * phase + shift[ 0 ] ) * exp( - 4.5282e+09 * pow2( phase ) );
		xyz /= 1.0685e-7;
		vec3 rgb = XYZ_TO_REC709 * xyz;
		return rgb;
	}
	vec3 evalIridescence( float outsideIOR, float eta2, float cosTheta1, float thinFilmThickness, vec3 baseF0 ) {
		vec3 I;
		float iridescenceIOR = mix( outsideIOR, eta2, smoothstep( 0.0, 0.03, thinFilmThickness ) );
		float sinTheta2Sq = pow2( outsideIOR / iridescenceIOR ) * ( 1.0 - pow2( cosTheta1 ) );
		float cosTheta2Sq = 1.0 - sinTheta2Sq;
		if ( cosTheta2Sq < 0.0 ) {
			return vec3( 1.0 );
		}
		float cosTheta2 = sqrt( cosTheta2Sq );
		float R0 = IorToFresnel0( iridescenceIOR, outsideIOR );
		float R12 = F_Schlick( R0, 1.0, cosTheta1 );
		float T121 = 1.0 - R12;
		float phi12 = 0.0;
		if ( iridescenceIOR < outsideIOR ) phi12 = PI;
		float phi21 = PI - phi12;
		vec3 baseIOR = Fresnel0ToIor( clamp( baseF0, 0.0, 0.9999 ) );		vec3 R1 = IorToFresnel0( baseIOR, iridescenceIOR );
		vec3 R23 = F_Schlick( R1, 1.0, cosTheta2 );
		vec3 phi23 = vec3( 0.0 );
		if ( baseIOR[ 0 ] < iridescenceIOR ) phi23[ 0 ] = PI;
		if ( baseIOR[ 1 ] < iridescenceIOR ) phi23[ 1 ] = PI;
		if ( baseIOR[ 2 ] < iridescenceIOR ) phi23[ 2 ] = PI;
		float OPD = 2.0 * iridescenceIOR * thinFilmThickness * cosTheta2;
		vec3 phi = vec3( phi21 ) + phi23;
		vec3 R123 = clamp( R12 * R23, 1e-5, 0.9999 );
		vec3 r123 = sqrt( R123 );
		vec3 Rs = pow2( T121 ) * R23 / ( vec3( 1.0 ) - R123 );
		vec3 C0 = R12 + Rs;
		I = C0;
		vec3 Cm = Rs - T121;
		for ( int m = 1; m <= 2; ++ m ) {
			Cm *= r123;
			vec3 Sm = 2.0 * evalSensitivity( float( m ) * OPD, float( m ) * phi );
			I += Cm * Sm;
		}
		return max( I, vec3( 0.0 ) );
	}
#endif`,zu=`#ifdef USE_BUMPMAP
	uniform sampler2D bumpMap;
	uniform float bumpScale;
	vec2 dHdxy_fwd() {
		vec2 dSTdx = dFdx( vBumpMapUv );
		vec2 dSTdy = dFdy( vBumpMapUv );
		float Hll = bumpScale * texture2D( bumpMap, vBumpMapUv ).x;
		float dBx = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdx ).x - Hll;
		float dBy = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdy ).x - Hll;
		return vec2( dBx, dBy );
	}
	vec3 perturbNormalArb( vec3 surf_pos, vec3 surf_norm, vec2 dHdxy, float faceDirection ) {
		vec3 vSigmaX = normalize( dFdx( surf_pos.xyz ) );
		vec3 vSigmaY = normalize( dFdy( surf_pos.xyz ) );
		vec3 vN = surf_norm;
		vec3 R1 = cross( vSigmaY, vN );
		vec3 R2 = cross( vN, vSigmaX );
		float fDet = dot( vSigmaX, R1 ) * faceDirection;
		vec3 vGrad = sign( fDet ) * ( dHdxy.x * R1 + dHdxy.y * R2 );
		return normalize( abs( fDet ) * surf_norm - vGrad );
	}
#endif`,Wu=`#if NUM_CLIPPING_PLANES > 0
	vec4 plane;
	#ifdef ALPHA_TO_COVERAGE
		float distanceToPlane, distanceGradient;
		float clipOpacity = 1.0;
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
			distanceGradient = fwidth( distanceToPlane ) / 2.0;
			clipOpacity *= smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			if ( clipOpacity == 0.0 ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			float unionClipOpacity = 1.0;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
				distanceGradient = fwidth( distanceToPlane ) / 2.0;
				unionClipOpacity *= 1.0 - smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			}
			#pragma unroll_loop_end
			clipOpacity *= 1.0 - unionClipOpacity;
		#endif
		diffuseColor.a *= clipOpacity;
		if ( diffuseColor.a == 0.0 ) discard;
	#else
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			if ( dot( vClipPosition, plane.xyz ) > plane.w ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			bool clipped = true;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				clipped = ( dot( vClipPosition, plane.xyz ) > plane.w ) && clipped;
			}
			#pragma unroll_loop_end
			if ( clipped ) discard;
		#endif
	#endif
#endif`,Hu=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
	uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];
#endif`,Yu=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
#endif`,Xu=`#if NUM_CLIPPING_PLANES > 0
	vClipPosition = - mvPosition.xyz;
#endif`,Zu=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	diffuseColor *= vColor;
#endif`,qu=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#endif`,Ju=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	varying vec4 vColor;
#endif`,Ku=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	vColor = vec4( 1.0 );
#endif
#ifdef USE_COLOR_ALPHA
	vColor *= color;
#elif defined( USE_COLOR )
	vColor.rgb *= color;
#endif
#ifdef USE_INSTANCING_COLOR
	vColor.rgb *= instanceColor.rgb;
#endif
#ifdef USE_BATCHING_COLOR
	vColor *= getBatchingColor( getIndirectIndex( gl_DrawID ) );
#endif`,Qu=`#define PI 3.141592653589793
#define PI2 6.283185307179586
#define PI_HALF 1.5707963267948966
#define RECIPROCAL_PI 0.3183098861837907
#define RECIPROCAL_PI2 0.15915494309189535
#define EPSILON 1e-6
#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
#define whiteComplement( a ) ( 1.0 - saturate( a ) )
float pow2( const in float x ) { return x*x; }
vec3 pow2( const in vec3 x ) { return x*x; }
float pow3( const in float x ) { return x*x*x; }
float pow4( const in float x ) { float x2 = x*x; return x2*x2; }
float max3( const in vec3 v ) { return max( max( v.x, v.y ), v.z ); }
float average( const in vec3 v ) { return dot( v, vec3( 0.3333333 ) ); }
highp float rand( const in vec2 uv ) {
	const highp float a = 12.9898, b = 78.233, c = 43758.5453;
	highp float dt = dot( uv.xy, vec2( a,b ) ), sn = mod( dt, PI );
	return fract( sin( sn ) * c );
}
#ifdef HIGH_PRECISION
	float precisionSafeLength( vec3 v ) { return length( v ); }
#else
	float precisionSafeLength( vec3 v ) {
		float maxComponent = max3( abs( v ) );
		return length( v / maxComponent ) * maxComponent;
	}
#endif
struct IncidentLight {
	vec3 color;
	vec3 direction;
	bool visible;
};
struct ReflectedLight {
	vec3 directDiffuse;
	vec3 directSpecular;
	vec3 indirectDiffuse;
	vec3 indirectSpecular;
};
#ifdef USE_ALPHAHASH
	varying vec3 vPosition;
#endif
vec3 transformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );
}
#define inverseTransformDirection transformDirectionByInverseViewMatrix
vec3 transformNormalByInverseViewMatrix( in vec3 normal, in mat4 viewMatrix ) {
	return normalize( ( vec4( normal, 0.0 ) * viewMatrix ).xyz );
}
vec3 transformDirectionByInverseViewMatrix( in vec3 dir, in mat4 viewMatrix ) {
	return normalize( ( vec4( dir, 0.0 ) * viewMatrix ).xyz );
}
bool isPerspectiveMatrix( mat4 m ) {
	return m[ 2 ][ 3 ] == - 1.0;
}
vec2 equirectUv( in vec3 dir ) {
	float u = atan( dir.z, dir.x ) * RECIPROCAL_PI2 + 0.5;
	float v = asin( clamp( dir.y, - 1.0, 1.0 ) ) * RECIPROCAL_PI + 0.5;
	return vec2( u, v );
}
vec3 BRDF_Lambert( const in vec3 diffuseColor ) {
	return RECIPROCAL_PI * diffuseColor;
}
vec3 F_Schlick( const in vec3 f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
}
float F_Schlick( const in float f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
} // validated`,ju=`vec3 transformedNormal = objectNormal;
#ifdef USE_TANGENT
	vec3 transformedTangent = objectTangent;
#endif
#ifdef USE_BATCHING
	mat3 bm = mat3( batchingMatrix );
	transformedNormal /= vec3( dot( bm[ 0 ], bm[ 0 ] ), dot( bm[ 1 ], bm[ 1 ] ), dot( bm[ 2 ], bm[ 2 ] ) );
	transformedNormal = bm * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = bm * transformedTangent;
	#endif
#endif
#ifdef USE_INSTANCING
	mat3 im = mat3( instanceMatrix );
	transformedNormal /= vec3( dot( im[ 0 ], im[ 0 ] ), dot( im[ 1 ], im[ 1 ] ), dot( im[ 2 ], im[ 2 ] ) );
	transformedNormal = im * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = im * transformedTangent;
	#endif
#endif
transformedNormal = normalMatrix * transformedNormal;
#ifdef FLIP_SIDED
	transformedNormal = - transformedNormal;
#endif
#ifdef USE_TANGENT
	transformedTangent = ( modelViewMatrix * vec4( transformedTangent, 0.0 ) ).xyz;
#endif`,$u=`#ifdef USE_DISPLACEMENTMAP
	uniform sampler2D displacementMap;
	uniform float displacementScale;
	uniform float displacementBias;
#endif`,td=`#ifdef USE_DISPLACEMENTMAP
	transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );
#endif`,ed=`#ifdef USE_EMISSIVEMAP
	vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
	#ifdef DECODE_VIDEO_TEXTURE_EMISSIVE
		emissiveColor = sRGBTransferEOTF( emissiveColor );
	#endif
	totalEmissiveRadiance *= emissiveColor.rgb;
#endif`,nd=`#ifdef USE_EMISSIVEMAP
	uniform sampler2D emissiveMap;
#endif`,id="gl_FragColor = linearToOutputTexel( gl_FragColor );",sd=`vec4 LinearTransferOETF( in vec4 value ) {
	return value;
}
vec4 sRGBTransferEOTF( in vec4 value ) {
	return vec4( mix( pow( value.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), value.rgb * 0.0773993808, vec3( lessThanEqual( value.rgb, vec3( 0.04045 ) ) ) ), value.a );
}
vec4 sRGBTransferOETF( in vec4 value ) {
	return vec4( mix( pow( value.rgb, vec3( 0.41666 ) ) * 1.055 - vec3( 0.055 ), value.rgb * 12.92, vec3( lessThanEqual( value.rgb, vec3( 0.0031308 ) ) ) ), value.a );
}`,rd=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vec3 cameraToFrag;
		if ( isOrthographic ) {
			cameraToFrag = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToFrag = normalize( vWorldPosition - cameraPosition );
		}
		vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vec3 reflectVec = reflect( cameraToFrag, worldNormal );
		#else
			vec3 reflectVec = refract( cameraToFrag, worldNormal, refractionRatio );
		#endif
	#else
		vec3 reflectVec = vReflect;
	#endif
	#ifdef ENVMAP_TYPE_CUBE
		vec4 envColor = textureCube( envMap, envMapRotation * reflectVec );
		#ifdef ENVMAP_BLENDING_MULTIPLY
			outgoingLight = mix( outgoingLight, outgoingLight * envColor.xyz, specularStrength * reflectivity );
		#elif defined( ENVMAP_BLENDING_MIX )
			outgoingLight = mix( outgoingLight, envColor.xyz, specularStrength * reflectivity );
		#elif defined( ENVMAP_BLENDING_ADD )
			outgoingLight += envColor.xyz * specularStrength * reflectivity;
		#endif
	#endif
#endif`,ad=`#ifdef USE_ENVMAP
	uniform float envMapIntensity;
	uniform mat3 envMapRotation;
	uniform samplerCube envMap;
	#ifdef ENVMAP_TYPE_PMREM
		float roughnessToMip( const in float roughness ) {
			float r = clamp( roughness, 0.0, 1.0 );
			return ENVMAP_MAX_LOD * r * ( 2.0 - r );
		}
	#endif
#endif`,od=`#ifdef USE_ENVMAP
	uniform float reflectivity;
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		varying vec3 vWorldPosition;
		uniform float refractionRatio;
	#else
		varying vec3 vReflect;
	#endif
#endif`,Ad=`#ifdef USE_ENVMAP
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		
		varying vec3 vWorldPosition;
	#else
		varying vec3 vReflect;
		uniform float refractionRatio;
	#endif
#endif`,ld=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vWorldPosition = worldPosition.xyz;
	#else
		vec3 cameraToVertex;
		if ( isOrthographic ) {
			cameraToVertex = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToVertex = normalize( worldPosition.xyz - cameraPosition );
		}
		vec3 worldNormal = transformNormalByInverseViewMatrix( transformedNormal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vReflect = reflect( cameraToVertex, worldNormal );
		#else
			vReflect = refract( cameraToVertex, worldNormal, refractionRatio );
		#endif
	#endif
#endif`,cd=`#ifdef USE_FOG
	vFogDepth = - mvPosition.z;
#endif`,hd=`#ifdef USE_FOG
	varying float vFogDepth;
#endif`,ud=`#ifdef USE_FOG
	#ifdef FOG_EXP2
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
	#else
		float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
	#endif
	gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`,dd=`#ifdef USE_FOG
	uniform vec3 fogColor;
	varying float vFogDepth;
	#ifdef FOG_EXP2
		uniform float fogDensity;
	#else
		uniform float fogNear;
		uniform float fogFar;
	#endif
#endif`,fd=`#ifdef USE_GRADIENTMAP
	uniform sampler2D gradientMap;
#endif
vec3 getGradientIrradiance( vec3 normal, vec3 lightDirection ) {
	float dotNL = dot( normal, lightDirection );
	vec2 coord = vec2( dotNL * 0.5 + 0.5, 0.0 );
	#ifdef USE_GRADIENTMAP
		return vec3( texture2D( gradientMap, coord ).r );
	#else
		vec2 fw = fwidth( coord ) * 0.5;
		return mix( vec3( 0.7 ), vec3( 1.0 ), smoothstep( 0.7 - fw.x, 0.7 + fw.x, coord.x ) );
	#endif
}`,pd=`#ifdef USE_LIGHTMAP
	uniform sampler2D lightMap;
	uniform float lightMapIntensity;
#endif`,md=`LambertMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularStrength = specularStrength;`,gd=`varying vec3 vViewPosition;
struct LambertMaterial {
	vec3 diffuseColor;
	float specularStrength;
};
void RE_Direct_Lambert( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Lambert( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Lambert
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Lambert`,xd=`uniform bool receiveShadow;
uniform vec3 ambientLightColor;
#if defined( USE_LIGHT_PROBES )
	uniform vec3 lightProbe[ 9 ];
#endif
vec3 shGetIrradianceAt( in vec3 normal, in vec3 shCoefficients[ 9 ] ) {
	float x = normal.x, y = normal.y, z = normal.z;
	vec3 result = shCoefficients[ 0 ] * 0.886227;
	result += shCoefficients[ 1 ] * 2.0 * 0.511664 * y;
	result += shCoefficients[ 2 ] * 2.0 * 0.511664 * z;
	result += shCoefficients[ 3 ] * 2.0 * 0.511664 * x;
	result += shCoefficients[ 4 ] * 2.0 * 0.429043 * x * y;
	result += shCoefficients[ 5 ] * 2.0 * 0.429043 * y * z;
	result += shCoefficients[ 6 ] * ( 0.743125 * z * z - 0.247708 );
	result += shCoefficients[ 7 ] * 2.0 * 0.429043 * x * z;
	result += shCoefficients[ 8 ] * 0.429043 * ( x * x - y * y );
	return result;
}
vec3 getLightProbeIrradiance( const in vec3 lightProbe[ 9 ], const in vec3 normal ) {
	vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
	vec3 irradiance = shGetIrradianceAt( worldNormal, lightProbe );
	return irradiance;
}
vec3 getAmbientLightIrradiance( const in vec3 ambientLightColor ) {
	vec3 irradiance = ambientLightColor;
	return irradiance;
}
float getDistanceAttenuation( const in float lightDistance, const in float cutoffDistance, const in float decayExponent ) {
	float distanceFalloff = 1.0 / max( pow( lightDistance, decayExponent ), 0.01 );
	if ( cutoffDistance > 0.0 ) {
		distanceFalloff *= pow2( saturate( 1.0 - pow4( lightDistance / cutoffDistance ) ) );
	}
	return distanceFalloff;
}
float getSpotAttenuation( const in float coneCosine, const in float penumbraCosine, const in float angleCosine ) {
	return smoothstep( coneCosine, penumbraCosine, angleCosine );
}
#if NUM_SUN_LIGHTS > 0
	struct SunLight {
		vec3 direction;
		vec3 color;
	};
	uniform SunLight sunLights[ NUM_SUN_LIGHTS ];
	void getSunLightInfo( const in SunLight sunLight, out IncidentLight light ) {
		light.color = sunLight.color;
		light.direction = sunLight.direction;
		light.visible = true;
	}
#endif
#if NUM_DIR_LIGHTS > 0
	struct DirectionalLight {
		vec3 direction;
		vec3 color;
	};
	uniform DirectionalLight directionalLights[ NUM_DIR_LIGHTS ];
	void getDirectionalLightInfo( const in DirectionalLight directionalLight, out IncidentLight light ) {
		light.color = directionalLight.color;
		light.direction = directionalLight.direction;
		light.visible = true;
	}
#endif
#if NUM_POINT_LIGHTS > 0
	struct PointLight {
		vec3 position;
		vec3 color;
		float distance;
		float decay;
	};
	uniform PointLight pointLights[ NUM_POINT_LIGHTS ];
	void getPointLightInfo( const in PointLight pointLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = pointLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float lightDistance = length( lVector );
		light.color = pointLight.color;
		light.color *= getDistanceAttenuation( lightDistance, pointLight.distance, pointLight.decay );
		light.visible = ( light.color != vec3( 0.0 ) );
	}
#endif
#if NUM_SPOT_LIGHTS > 0
	struct SpotLight {
		vec3 position;
		vec3 direction;
		vec3 color;
		float distance;
		float decay;
		float coneCos;
		float penumbraCos;
	};
	uniform SpotLight spotLights[ NUM_SPOT_LIGHTS ];
	void getSpotLightInfo( const in SpotLight spotLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = spotLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float angleCos = dot( light.direction, spotLight.direction );
		float spotAttenuation = getSpotAttenuation( spotLight.coneCos, spotLight.penumbraCos, angleCos );
		if ( spotAttenuation > 0.0 ) {
			float lightDistance = length( lVector );
			light.color = spotLight.color * spotAttenuation;
			light.color *= getDistanceAttenuation( lightDistance, spotLight.distance, spotLight.decay );
			light.visible = ( light.color != vec3( 0.0 ) );
		} else {
			light.color = vec3( 0.0 );
			light.visible = false;
		}
	}
#endif
#if NUM_RECT_AREA_LIGHTS > 0
	struct RectAreaLight {
		vec3 color;
		vec3 position;
		vec3 halfWidth;
		vec3 halfHeight;
	};
	uniform sampler2D ltc_1;	uniform sampler2D ltc_2;
	uniform RectAreaLight rectAreaLights[ NUM_RECT_AREA_LIGHTS ];
#endif
#if NUM_HEMI_LIGHTS > 0
	struct HemisphereLight {
		vec3 direction;
		vec3 skyColor;
		vec3 groundColor;
	};
	uniform HemisphereLight hemisphereLights[ NUM_HEMI_LIGHTS ];
	vec3 getHemisphereLightIrradiance( const in HemisphereLight hemiLight, const in vec3 normal ) {
		float dotNL = dot( normal, hemiLight.direction );
		float hemiDiffuseWeight = 0.5 * dotNL + 0.5;
		vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );
		return irradiance;
	}
#endif
#include <lightprobes_pars_fragment>`,yd=`#ifdef USE_ENVMAP
	vec3 getIBLIrradiance( const in vec3 normal ) {
		#ifdef ENVMAP_TYPE_PMREM
			vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
			vec4 envMapColor = textureLod( envMap, envMapRotation * worldNormal, ENVMAP_MAX_LOD );
			return PI * envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {
		#ifdef ENVMAP_TYPE_PMREM
			vec3 reflectVec = reflect( - viewDir, normal );
			reflectVec = normalize( mix( reflectVec, normal, pow4( roughness ) ) );
			reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );
			vec4 envMapColor = textureLod( envMap, envMapRotation * reflectVec, roughnessToMip( roughness ) );
			return envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	#ifdef USE_RETROREFLECTION
		vec3 getIBLRetroRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {
			#ifdef ENVMAP_TYPE_PMREM
				vec3 retroVec = normalize( mix( viewDir, normal, pow4( roughness ) ) );
				retroVec = transformDirectionByInverseViewMatrix( retroVec, viewMatrix );
				vec4 envMapColor = textureLod( envMap, envMapRotation * retroVec, roughnessToMip( roughness ) );
				return envMapColor.rgb * envMapIntensity;
			#else
				return vec3( 0.0 );
			#endif
		}
	#endif
	#ifdef USE_ANISOTROPY
		vec3 getIBLAnisotropyRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness, const in vec3 bitangent, const in float anisotropy ) {
			#ifdef ENVMAP_TYPE_PMREM
				vec3 bentNormal = cross( bitangent, viewDir );
				bentNormal = normalize( cross( bentNormal, bitangent ) );
				bentNormal = normalize( mix( bentNormal, normal, pow2( pow2( 1.0 - anisotropy * ( 1.0 - roughness ) ) ) ) );
				return getIBLRadiance( viewDir, bentNormal, roughness );
			#else
				return vec3( 0.0 );
			#endif
		}
		#ifdef USE_RETROREFLECTION
			vec3 getIBLAnisotropyRetroRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness, const in vec3 bitangent, const in float anisotropy ) {
				#ifdef ENVMAP_TYPE_PMREM
					vec3 bentNormal = cross( bitangent, viewDir );
					bentNormal = normalize( cross( bentNormal, bitangent ) );
					bentNormal = normalize( mix( bentNormal, normal, pow2( pow2( 1.0 - anisotropy * ( 1.0 - roughness ) ) ) ) );
					return getIBLRetroRadiance( viewDir, bentNormal, roughness );
				#else
					return vec3( 0.0 );
				#endif
			}
		#endif
	#endif
#endif`,Sd=`ToonMaterial material;
material.diffuseColor = diffuseColor.rgb;`,vd=`varying vec3 vViewPosition;
struct ToonMaterial {
	vec3 diffuseColor;
};
void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 irradiance = getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Toon
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon`,Md=`BlinnPhongMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularColor = specular;
material.specularShininess = shininess;
material.specularStrength = specularStrength;`,_d=`varying vec3 vViewPosition;
struct BlinnPhongMaterial {
	vec3 diffuseColor;
	vec3 specularColor;
	float specularShininess;
	float specularStrength;
};
void RE_Direct_BlinnPhong( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
	reflectedLight.directSpecular += irradiance * BRDF_BlinnPhong( directLight.direction, geometryViewDir, geometryNormal, material.specularColor, material.specularShininess ) * material.specularStrength;
}
void RE_IndirectDiffuse_BlinnPhong( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_BlinnPhong
#define RE_IndirectDiffuse		RE_IndirectDiffuse_BlinnPhong`,bd=`PhysicalMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.diffuseContribution = diffuseColor.rgb * ( 1.0 - metalnessFactor );
material.metalness = metalnessFactor;
vec3 dxy = max( abs( dFdx( nonPerturbedNormal ) ), abs( dFdy( nonPerturbedNormal ) ) );
float geometryRoughness = max( max( dxy.x, dxy.y ), dxy.z );
material.roughness = max( roughnessFactor, 0.045 );
material.roughness += geometryRoughness;
material.roughness = min( material.roughness, 1.0 );
#ifdef USE_DIFFUSE_ROUGHNESS
	float diffuseRoughnessFactor = diffuseRoughness;
	#ifdef USE_DIFFUSE_ROUGHNESSMAP
		diffuseRoughnessFactor *= texture2D( diffuseRoughnessMap, vDiffuseRoughnessMapUv ).r;
	#endif
	material.diffuseRoughness = saturate( diffuseRoughnessFactor );
#endif
#ifdef IOR
	material.ior = ior;
	#ifdef USE_SPECULAR
		float specularIntensityFactor = specularIntensity;
		vec3 specularColorFactor = specularColor;
		#ifdef USE_SPECULAR_COLORMAP
			specularColorFactor *= texture2D( specularColorMap, vSpecularColorMapUv ).rgb;
		#endif
		#ifdef USE_SPECULAR_INTENSITYMAP
			specularIntensityFactor *= texture2D( specularIntensityMap, vSpecularIntensityMapUv ).a;
		#endif
		material.specularF90 = mix( specularIntensityFactor, 1.0, metalnessFactor );
	#else
		float specularIntensityFactor = 1.0;
		vec3 specularColorFactor = vec3( 1.0 );
		material.specularF90 = 1.0;
	#endif
	material.specularColor = min( pow2( ( material.ior - 1.0 ) / ( material.ior + 1.0 ) ) * specularColorFactor, vec3( 1.0 ) ) * specularIntensityFactor;
	material.specularColorBlended = mix( material.specularColor, diffuseColor.rgb, metalnessFactor );
#else
	material.specularColor = vec3( 0.04 );
	material.specularColorBlended = mix( material.specularColor, diffuseColor.rgb, metalnessFactor );
	material.specularF90 = 1.0;
#endif
#ifdef USE_CLEARCOAT
	material.clearcoat = clearcoat;
	material.clearcoatRoughness = clearcoatRoughness;
	material.clearcoatF0 = vec3( 0.04 );
	material.clearcoatF90 = 1.0;
	#ifdef USE_CLEARCOATMAP
		material.clearcoat *= texture2D( clearcoatMap, vClearcoatMapUv ).x;
	#endif
	#ifdef USE_CLEARCOAT_ROUGHNESSMAP
		material.clearcoatRoughness *= texture2D( clearcoatRoughnessMap, vClearcoatRoughnessMapUv ).y;
	#endif
	material.clearcoat = saturate( material.clearcoat );	material.clearcoatRoughness = max( material.clearcoatRoughness, 0.045 );
	material.clearcoatRoughness += geometryRoughness;
	material.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );
#endif
#ifdef USE_DISPERSION
	material.dispersion = dispersion;
#endif
#ifdef USE_RETROREFLECTION
	material.retroreflectivity = retroreflectivity;
#endif
#ifdef USE_IRIDESCENCE
	material.iridescence = iridescence;
	material.iridescenceIOR = iridescenceIOR;
	#ifdef USE_IRIDESCENCEMAP
		material.iridescence *= texture2D( iridescenceMap, vIridescenceMapUv ).r;
	#endif
	#ifdef USE_IRIDESCENCE_THICKNESSMAP
		material.iridescenceThickness = (iridescenceThicknessMaximum - iridescenceThicknessMinimum) * texture2D( iridescenceThicknessMap, vIridescenceThicknessMapUv ).g + iridescenceThicknessMinimum;
	#else
		material.iridescenceThickness = iridescenceThicknessMaximum;
	#endif
#endif
#ifdef USE_SHEEN
	material.sheenColor = sheenColor;
	#ifdef USE_SHEEN_COLORMAP
		material.sheenColor *= texture2D( sheenColorMap, vSheenColorMapUv ).rgb;
	#endif
	material.sheenRoughness = clamp( sheenRoughness, 0.0001, 1.0 );
	#ifdef USE_SHEEN_ROUGHNESSMAP
		material.sheenRoughness *= texture2D( sheenRoughnessMap, vSheenRoughnessMapUv ).a;
	#endif
#endif
#ifdef USE_ANISOTROPY
	#ifdef USE_ANISOTROPYMAP
		mat2 anisotropyMat = mat2( anisotropyVector.x, anisotropyVector.y, - anisotropyVector.y, anisotropyVector.x );
		vec3 anisotropyPolar = texture2D( anisotropyMap, vAnisotropyMapUv ).rgb;
		vec2 anisotropyV = anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b;
	#else
		vec2 anisotropyV = anisotropyVector;
	#endif
	material.anisotropy = length( anisotropyV );
	if( material.anisotropy == 0.0 ) {
		anisotropyV = vec2( 1.0, 0.0 );
	} else {
		anisotropyV /= material.anisotropy;
		material.anisotropy = saturate( material.anisotropy );
	}
	material.alphaT = mix( pow2( material.roughness ), 1.0, pow2( material.anisotropy ) );
	material.anisotropyT = tbn[ 0 ] * anisotropyV.x + tbn[ 1 ] * anisotropyV.y;
	material.anisotropyB = tbn[ 1 ] * anisotropyV.x - tbn[ 0 ] * anisotropyV.y;
#endif`,Ed=`uniform sampler2D dfgLUT;
struct PhysicalMaterial {
	vec3 diffuseColor;
	vec3 diffuseContribution;
	vec3 specularColor;
	vec3 specularColorBlended;
	float roughness;
	float metalness;
	float specularF90;
	float dispersion;
	vec2 dfg;
	vec3 multiScatteringCompensation;
	#ifdef USE_DIFFUSE_ROUGHNESS
		float diffuseRoughness;
	#endif
	#ifdef USE_RETROREFLECTION
		float retroreflectivity;
	#endif
	#ifdef USE_CLEARCOAT
		float clearcoat;
		float clearcoatRoughness;
		vec3 clearcoatF0;
		float clearcoatF90;
	#endif
	#ifdef USE_IRIDESCENCE
		float iridescence;
		float iridescenceIOR;
		float iridescenceThickness;
		vec3 iridescenceFresnel;
		vec3 iridescenceF0Dielectric;
		vec3 iridescenceF0Metallic;
	#endif
	#ifdef USE_SHEEN
		vec3 sheenColor;
		float sheenRoughness;
	#endif
	#ifdef IOR
		float ior;
	#endif
	#ifdef USE_TRANSMISSION
		float transmission;
		float transmissionAlpha;
		float thickness;
		float attenuationDistance;
		vec3 attenuationColor;
	#endif
	#ifdef USE_ANISOTROPY
		float anisotropy;
		float alphaT;
		vec3 anisotropyT;
		vec3 anisotropyB;
	#endif
};
vec3 clearcoatSpecularDirect = vec3( 0.0 );
vec3 clearcoatSpecularIndirect = vec3( 0.0 );
vec3 sheenSpecularDirect = vec3( 0.0 );
vec3 sheenSpecularIndirect = vec3(0.0 );
vec3 Schlick_to_F0( const in vec3 f, const in float f90, const in float dotVH ) {
    float x = clamp( 1.0 - dotVH, 0.0, 1.0 );
    float x2 = x * x;
    float x5 = clamp( x * x2 * x2, 0.0, 0.9999 );
    return ( f - vec3( f90 ) * x5 ) / ( 1.0 - x5 );
}
#ifdef USE_DIFFUSE_ROUGHNESS
	const float EON_EPSILON = 1e-7;
	float FON_DirectionalAlbedo( const in float mu, const in float roughness, const in float A ) {
		float muComp = 1.0 - mu;
		float gOverPi = muComp * ( 0.0571085289 + muComp * ( 0.491881867 + muComp * ( - 0.332181442 + muComp * 0.0714429953 ) ) );
		return A * ( 1.0 + roughness * gOverPi );
	}
	vec3 BRDF_EON( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in vec3 diffuseColor, const in float roughness ) {
		vec3 rho = saturate( diffuseColor );
		if ( roughness <= EON_EPSILON ) return BRDF_Lambert( rho );
		float dotNL = saturate( dot( normal, lightDir ) );
		float dotNV = saturate( dot( normal, viewDir ) );
		float s = dot( lightDir, viewDir ) - dotNL * dotNV;
		float sOverT = ( s > 0.0 ) ? s / max( max( dotNL, dotNV ), EON_EPSILON ) : s;
		float A = 1.0 / ( 1.0 + ( 0.5 - 2.0 / ( 3.0 * PI ) ) * roughness );
		vec3 singleScatter = rho * RECIPROCAL_PI * A * ( 1.0 + roughness * sOverT );
		float averageAlbedo = A * ( 1.0 + ( 2.0 / 3.0 - 28.0 / ( 15.0 * PI ) ) * roughness );
		float albedoV = FON_DirectionalAlbedo( dotNV, roughness, A );
		float albedoL = FON_DirectionalAlbedo( dotNL, roughness, A );
		vec3 rhoMultiScatter = rho * rho * averageAlbedo / max( vec3( EON_EPSILON ), vec3( 1.0 ) - rho * ( 1.0 - averageAlbedo ) );
		vec3 multiScatter = rhoMultiScatter * RECIPROCAL_PI
			* max( EON_EPSILON, 1.0 - albedoV )
			* max( EON_EPSILON, 1.0 - albedoL )
			/ max( EON_EPSILON, 1.0 - averageAlbedo );
		return singleScatter + multiScatter;
	}
	vec3 EON_DirectionalAlbedo( const in vec3 diffuseColor, const in float roughness, const in float dotNV ) {
		vec3 rho = saturate( diffuseColor );
		if ( roughness <= EON_EPSILON ) return rho;
		float A = 1.0 / ( 1.0 + ( 0.5 - 2.0 / ( 3.0 * PI ) ) * roughness );
		float directionalAlbedo = FON_DirectionalAlbedo( dotNV, roughness, A );
		float averageAlbedo = A * ( 1.0 + ( 2.0 / 3.0 - 28.0 / ( 15.0 * PI ) ) * roughness );
		vec3 rhoMultiScatter = rho * rho * averageAlbedo / max( vec3( EON_EPSILON ), vec3( 1.0 ) - rho * ( 1.0 - averageAlbedo ) );
		return rho * directionalAlbedo + rhoMultiScatter * ( 1.0 - directionalAlbedo );
	}
#endif
float V_GGX_SmithCorrelated( const in float alpha, const in float dotNL, const in float dotNV ) {
	float a2 = pow2( alpha );
	float gv = dotNL * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNV ) );
	float gl = dotNV * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNL ) );
	return 0.5 / max( gv + gl, EPSILON );
}
float D_GGX( const in float alpha, const in float dotNH ) {
	float a2 = pow2( alpha );
	float denom = pow2( dotNH ) * ( a2 - 1.0 ) + 1.0;
	return RECIPROCAL_PI * a2 / pow2( denom );
}
#ifdef USE_ANISOTROPY
	float V_GGX_SmithCorrelated_Anisotropic( const in float alphaT, const in float alphaB, const in float dotTV, const in float dotBV, const in float dotTL, const in float dotBL, const in float dotNV, const in float dotNL ) {
		float gv = dotNL * length( vec3( alphaT * dotTV, alphaB * dotBV, dotNV ) );
		float gl = dotNV * length( vec3( alphaT * dotTL, alphaB * dotBL, dotNL ) );
		return 0.5 / max( gv + gl, EPSILON );
	}
	float D_GGX_Anisotropic( const in float alphaT, const in float alphaB, const in float dotNH, const in float dotTH, const in float dotBH ) {
		float a2 = alphaT * alphaB;
		highp vec3 v = vec3( alphaB * dotTH, alphaT * dotBH, a2 * dotNH );
		highp float v2 = dot( v, v );
		float w2 = a2 / v2;
		return RECIPROCAL_PI * a2 * pow2 ( w2 );
	}
#endif
#ifdef USE_CLEARCOAT
	vec3 BRDF_GGX_Clearcoat( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material) {
		vec3 f0 = material.clearcoatF0;
		float f90 = material.clearcoatF90;
		float roughness = max( material.clearcoatRoughness, 0.045 );
		float alpha = pow2( roughness );
		vec3 halfDir = normalize( lightDir + viewDir );
		float dotNL = saturate( dot( normal, lightDir ) );
		float dotNV = saturate( dot( normal, viewDir ) );
		float dotNH = saturate( dot( normal, halfDir ) );
		float dotVH = saturate( dot( viewDir, halfDir ) );
		vec3 F = F_Schlick( f0, f90, dotVH );
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
		return F * ( V * D );
	}
#endif
vec3 BRDF_GGX( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material ) {
	vec3 f0 = material.specularColorBlended;
	float f90 = material.specularF90;
	float roughness = max( material.roughness, 0.045 );
	float alpha = pow2( roughness );
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( f0, f90, dotVH );
	#ifdef USE_IRIDESCENCE
		F = mix( F, material.iridescenceFresnel, material.iridescence );
	#endif
	#ifdef USE_ANISOTROPY
		float dotTL = dot( material.anisotropyT, lightDir );
		float dotTV = dot( material.anisotropyT, viewDir );
		float dotTH = dot( material.anisotropyT, halfDir );
		float dotBL = dot( material.anisotropyB, lightDir );
		float dotBV = dot( material.anisotropyB, viewDir );
		float dotBH = dot( material.anisotropyB, halfDir );
		float alphaT = max( material.alphaT, alpha );
		float V = V_GGX_SmithCorrelated_Anisotropic( alphaT, alpha, dotTV, dotBV, dotTL, dotBL, dotNV, dotNL );
		float D = D_GGX_Anisotropic( alphaT, alpha, dotNH, dotTH, dotBH );
	#else
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
	#endif
	return F * ( V * D );
}
vec2 LTC_Uv( const in vec3 N, const in vec3 V, const in float roughness ) {
	const float LUT_SIZE = 64.0;
	const float LUT_SCALE = ( LUT_SIZE - 1.0 ) / LUT_SIZE;
	const float LUT_BIAS = 0.5 / LUT_SIZE;
	float dotNV = saturate( dot( N, V ) );
	vec2 uv = vec2( roughness, sqrt( 1.0 - dotNV ) );
	uv = uv * LUT_SCALE + LUT_BIAS;
	return uv;
}
float LTC_ClippedSphereFormFactor( const in vec3 f ) {
	float l = length( f );
	return max( ( l * l + f.z ) / ( l + 1.0 ), 0.0 );
}
vec3 LTC_EdgeVectorFormFactor( const in vec3 v1, const in vec3 v2 ) {
	float x = dot( v1, v2 );
	float y = abs( x );
	float a = 0.8543985 + ( 0.4965155 + 0.0145206 * y ) * y;
	float b = 3.4175940 + ( 4.1616724 + y ) * y;
	float v = a / b;
	float theta_sintheta = ( x > 0.0 ) ? v : 0.5 * inversesqrt( max( 1.0 - x * x, 1e-7 ) ) - v;
	return cross( v1, v2 ) * theta_sintheta;
}
vec3 LTC_Evaluate( const in vec3 N, const in vec3 V, const in vec3 P, const in mat3 mInv, const in vec3 rectCoords[ 4 ] ) {
	vec3 v1 = rectCoords[ 1 ] - rectCoords[ 0 ];
	vec3 v2 = rectCoords[ 3 ] - rectCoords[ 0 ];
	vec3 lightNormal = cross( v1, v2 );
	if( dot( lightNormal, P - rectCoords[ 0 ] ) < 0.0 ) return vec3( 0.0 );
	vec3 T1, T2;
	T1 = normalize( V - N * dot( V, N ) );
	T2 = - cross( N, T1 );
	mat3 mat = mInv * transpose( mat3( T1, T2, N ) );
	vec3 coords[ 4 ];
	coords[ 0 ] = mat * ( rectCoords[ 0 ] - P );
	coords[ 1 ] = mat * ( rectCoords[ 1 ] - P );
	coords[ 2 ] = mat * ( rectCoords[ 2 ] - P );
	coords[ 3 ] = mat * ( rectCoords[ 3 ] - P );
	coords[ 0 ] = normalize( coords[ 0 ] );
	coords[ 1 ] = normalize( coords[ 1 ] );
	coords[ 2 ] = normalize( coords[ 2 ] );
	coords[ 3 ] = normalize( coords[ 3 ] );
	vec3 vectorFormFactor = vec3( 0.0 );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 0 ], coords[ 1 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 1 ], coords[ 2 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 2 ], coords[ 3 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 3 ], coords[ 0 ] );
	float result = LTC_ClippedSphereFormFactor( vectorFormFactor );
	return vec3( result );
}
#if defined( USE_SHEEN )
float D_Charlie( float roughness, float dotNH ) {
	float alpha = pow2( roughness );
	float invAlpha = 1.0 / alpha;
	float cos2h = dotNH * dotNH;
	float sin2h = max( 1.0 - cos2h, 0.0078125 );
	return ( 2.0 + invAlpha ) * pow( sin2h, invAlpha * 0.5 ) / ( 2.0 * PI );
}
float V_Neubelt( float dotNV, float dotNL ) {
	return saturate( 1.0 / ( 4.0 * ( dotNL + dotNV - dotNL * dotNV ) ) );
}
vec3 BRDF_Sheen( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, vec3 sheenColor, const in float sheenRoughness ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float D = D_Charlie( sheenRoughness, dotNH );
	float V = V_Neubelt( dotNV, dotNL );
	return sheenColor * ( D * V );
}
#endif
float IBLSheenBRDF( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	float r2 = roughness * roughness;
	float rInv = 1.0 / ( roughness + 0.1 );
	float a = -1.9362 + 1.0678 * roughness + 0.4573 * r2 - 0.8469 * rInv;
	float b = -0.6014 + 0.5538 * roughness - 0.4670 * r2 - 0.1255 * rInv;
	float DG = exp( a * dotNV + b );
	return saturate( DG );
}
vec3 EnvironmentBRDF( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	vec2 fab = texture2D( dfgLUT, vec2( roughness, dotNV ) ).rg;
	return specularColor * fab.x + specularF90 * fab.y;
}
#ifdef USE_IRIDESCENCE
void computeMultiscatteringIridescence( const in vec2 fab, const in vec3 specularColor, const in float specularF90, const in float iridescence, const in vec3 iridescenceF0, inout vec3 singleScatter, inout vec3 multiScatter ) {
#else
void computeMultiscattering( const in vec2 fab, const in vec3 specularColor, const in float specularF90, inout vec3 singleScatter, inout vec3 multiScatter ) {
#endif
	#ifdef USE_IRIDESCENCE
		vec3 Fr = mix( specularColor, iridescenceF0, iridescence );
	#else
		vec3 Fr = specularColor;
	#endif
	vec3 FssEss = Fr * fab.x + specularF90 * fab.y;
	float Ess = fab.x + fab.y;
	float Ems = 1.0 - Ess;
	vec3 Favg = Fr + ( 1.0 - Fr ) * 0.047619;	vec3 Fms = FssEss * Favg / ( 1.0 - Ems * Favg );
	singleScatter += FssEss;
	multiScatter += Fms * Ems;
}
#if NUM_RECT_AREA_LIGHTS > 0
	void RE_Direct_RectArea_Physical( const in RectAreaLight rectAreaLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
		vec3 normal = geometryNormal;
		vec3 viewDir = geometryViewDir;
		vec3 position = geometryPosition;
		vec3 lightPos = rectAreaLight.position;
		vec3 halfWidth = rectAreaLight.halfWidth;
		vec3 halfHeight = rectAreaLight.halfHeight;
		vec3 lightColor = rectAreaLight.color;
		float roughness = material.roughness;
		vec3 rectCoords[ 4 ];
		rectCoords[ 0 ] = lightPos + halfWidth - halfHeight;		rectCoords[ 1 ] = lightPos - halfWidth - halfHeight;
		rectCoords[ 2 ] = lightPos - halfWidth + halfHeight;
		rectCoords[ 3 ] = lightPos + halfWidth + halfHeight;
		vec2 uv = LTC_Uv( normal, viewDir, roughness );
		vec4 t1 = texture2D( ltc_1, uv );
		vec4 t2 = texture2D( ltc_2, uv );
		mat3 mInv = mat3(
			vec3( t1.x, 0, t1.y ),
			vec3(    0, 1,    0 ),
			vec3( t1.z, 0, t1.w )
		);
		vec3 fresnel = ( material.specularColorBlended * t2.x + ( material.specularF90 - material.specularColorBlended ) * t2.y );
		reflectedLight.directSpecular += lightColor * fresnel * LTC_Evaluate( normal, viewDir, position, mInv, rectCoords );
		reflectedLight.directDiffuse += lightColor * material.diffuseContribution * LTC_Evaluate( normal, viewDir, position, mat3( 1.0 ), rectCoords );
		#ifdef USE_CLEARCOAT
			vec3 Ncc = geometryClearcoatNormal;
			vec2 uvClearcoat = LTC_Uv( Ncc, viewDir, material.clearcoatRoughness );
			vec4 t1Clearcoat = texture2D( ltc_1, uvClearcoat );
			vec4 t2Clearcoat = texture2D( ltc_2, uvClearcoat );
			mat3 mInvClearcoat = mat3(
				vec3( t1Clearcoat.x, 0, t1Clearcoat.y ),
				vec3(             0, 1,             0 ),
				vec3( t1Clearcoat.z, 0, t1Clearcoat.w )
			);
			vec3 fresnelClearcoat = material.clearcoatF0 * t2Clearcoat.x + ( material.clearcoatF90 - material.clearcoatF0 ) * t2Clearcoat.y;
			clearcoatSpecularDirect += lightColor * fresnelClearcoat * LTC_Evaluate( Ncc, viewDir, position, mInvClearcoat, rectCoords );
		#endif
	}
#endif
void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	#ifdef USE_CLEARCOAT
		float dotNLcc = saturate( dot( geometryClearcoatNormal, directLight.direction ) );
		vec3 ccIrradiance = dotNLcc * directLight.color;
		clearcoatSpecularDirect += ccIrradiance * BRDF_GGX_Clearcoat( directLight.direction, geometryViewDir, geometryClearcoatNormal, material );
	#endif
	#ifdef USE_SHEEN
 
 		sheenSpecularDirect += irradiance * BRDF_Sheen( directLight.direction, geometryViewDir, geometryNormal, material.sheenColor, material.sheenRoughness );
 
 		float sheenAlbedoV = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
 		float sheenAlbedoL = IBLSheenBRDF( geometryNormal, directLight.direction, material.sheenRoughness );
 
 		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * max( sheenAlbedoV, sheenAlbedoL );
 
 		irradiance *= sheenEnergyComp;
 
 	#endif
	vec3 specularBRDF = BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );
	#ifdef USE_RETROREFLECTION
		vec3 retroViewDir = reflect( - geometryViewDir, geometryNormal );
		vec3 retroSpecularBRDF = BRDF_GGX( directLight.direction, retroViewDir, geometryNormal, material );
		specularBRDF = mix( specularBRDF, retroSpecularBRDF, saturate( material.retroreflectivity ) );
	#endif
	reflectedLight.directSpecular += irradiance * specularBRDF * material.multiScatteringCompensation;
	vec3 halfDir = normalize( directLight.direction + geometryViewDir );
	float dotVH = saturate( dot( geometryViewDir, halfDir ) );
	vec3 F = F_Schlick( material.specularColor, material.specularF90, dotVH );
	#ifdef USE_RETROREFLECTION
		vec3 retroHalfDir = normalize( directLight.direction + retroViewDir );
		float dotRetroVH = saturate( dot( retroViewDir, retroHalfDir ) );
		vec3 retroF = F_Schlick( material.specularColor, material.specularF90, dotRetroVH );
		F = mix( F, retroF, saturate( material.retroreflectivity ) );
	#endif
	#ifdef USE_DIFFUSE_ROUGHNESS
		vec3 diffuseBRDF = BRDF_EON( directLight.direction, geometryViewDir, geometryNormal, material.diffuseColor, material.diffuseRoughness ) * ( 1.0 - material.metalness );
	#else
		vec3 diffuseBRDF = BRDF_Lambert( material.diffuseContribution );
	#endif
	reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 singleScattering = vec3( 0.0 );
	vec3 multiScattering = vec3( 0.0 );
	#ifdef USE_IRIDESCENCE
		computeMultiscatteringIridescence( material.dfg, material.specularColor, material.specularF90, material.iridescence, material.iridescenceF0Dielectric, singleScattering, multiScattering );
	#else
		computeMultiscattering( material.dfg, material.specularColor, material.specularF90, singleScattering, multiScattering );
	#endif
	#ifdef USE_DIFFUSE_ROUGHNESS
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		vec3 diffuseAlbedo = EON_DirectionalAlbedo( material.diffuseColor, material.diffuseRoughness, dotNV ) * ( 1.0 - material.metalness );
		vec3 diffuse = irradiance * RECIPROCAL_PI * diffuseAlbedo * ( 1.0 - singleScattering - multiScattering );
	#else
		vec3 diffuse = irradiance * BRDF_Lambert( material.diffuseContribution ) * ( 1.0 - singleScattering - multiScattering );
	#endif
	#ifdef USE_SHEEN
		float sheenAlbedo = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
		sheenSpecularIndirect += irradiance * material.sheenColor * sheenAlbedo * RECIPROCAL_PI;
		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * sheenAlbedo;
		diffuse *= sheenEnergyComp;
	#endif
	reflectedLight.indirectDiffuse += diffuse;
}
void RE_IndirectSpecular_Physical( const in vec3 radiance, const in vec3 irradiance, const in vec3 clearcoatRadiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect += clearcoatRadiance * EnvironmentBRDF( geometryClearcoatNormal, geometryViewDir, material.clearcoatF0, material.clearcoatF90, material.clearcoatRoughness );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularIndirect += irradiance * material.sheenColor * IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness ) * RECIPROCAL_PI;
 	#endif
	vec3 singleScatteringDielectric = vec3( 0.0 );
	vec3 multiScatteringDielectric = vec3( 0.0 );
	vec3 singleScatteringMetallic = vec3( 0.0 );
	vec3 multiScatteringMetallic = vec3( 0.0 );
	#ifdef USE_IRIDESCENCE
		computeMultiscatteringIridescence( material.dfg, material.specularColor, material.specularF90, material.iridescence, material.iridescenceF0Dielectric, singleScatteringDielectric, multiScatteringDielectric );
		computeMultiscatteringIridescence( material.dfg, material.diffuseColor, material.specularF90, material.iridescence, material.iridescenceF0Metallic, singleScatteringMetallic, multiScatteringMetallic );
	#else
		computeMultiscattering( material.dfg, material.specularColor, material.specularF90, singleScatteringDielectric, multiScatteringDielectric );
		computeMultiscattering( material.dfg, material.diffuseColor, material.specularF90, singleScatteringMetallic, multiScatteringMetallic );
	#endif
	vec3 singleScattering = mix( singleScatteringDielectric, singleScatteringMetallic, material.metalness );
	vec3 multiScattering = mix( multiScatteringDielectric, multiScatteringMetallic, material.metalness );
	vec3 totalScatteringDielectric = singleScatteringDielectric + multiScatteringDielectric;
	#ifdef USE_DIFFUSE_ROUGHNESS
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		vec3 diffuse = EON_DirectionalAlbedo( material.diffuseColor, material.diffuseRoughness, dotNV ) * ( 1.0 - material.metalness ) * ( 1.0 - totalScatteringDielectric );
	#else
		vec3 diffuse = material.diffuseContribution * ( 1.0 - totalScatteringDielectric );
	#endif
	vec3 cosineWeightedIrradiance = irradiance * RECIPROCAL_PI;
	vec3 indirectSpecular = radiance * singleScattering;
	indirectSpecular += multiScattering * cosineWeightedIrradiance;
	vec3 indirectDiffuse = diffuse * cosineWeightedIrradiance;
	#ifdef USE_SHEEN
		float sheenAlbedo = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * sheenAlbedo;
		indirectSpecular *= sheenEnergyComp;
		indirectDiffuse *= sheenEnergyComp;
	#endif
	reflectedLight.indirectSpecular += indirectSpecular;
	reflectedLight.indirectDiffuse += indirectDiffuse;
}
#define RE_Direct				RE_Direct_Physical
#define RE_Direct_RectArea		RE_Direct_RectArea_Physical
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Physical
#define RE_IndirectSpecular		RE_IndirectSpecular_Physical
float computeSpecularOcclusion( const in float dotNV, const in float ambientOcclusion, const in float roughness ) {
	return saturate( pow( dotNV + ambientOcclusion, exp2( - 16.0 * roughness - 1.0 ) ) - 1.0 + ambientOcclusion );
}`,Td=`
vec3 geometryPosition = - vViewPosition;
vec3 geometryNormal = normal;
vec3 geometryViewDir = ( isOrthographic ) ? vec3( 0, 0, 1 ) : normalize( vViewPosition );
vec3 geometryClearcoatNormal = vec3( 0.0 );
#ifdef USE_CLEARCOAT
	geometryClearcoatNormal = clearcoatNormal;
#endif
#ifdef USE_IRIDESCENCE
	float dotNVi = saturate( dot( normal, geometryViewDir ) );
	if ( material.iridescenceThickness == 0.0 ) {
		material.iridescence = 0.0;
	} else {
		material.iridescence = saturate( material.iridescence );
	}
	if ( material.iridescence > 0.0 ) {
		vec3 iridescenceFresnelDielectric = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.specularColor );
		vec3 iridescenceFresnelMetallic = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.diffuseColor );
		material.iridescenceFresnel = mix( iridescenceFresnelDielectric, iridescenceFresnelMetallic, material.metalness );
		material.iridescenceF0Dielectric = Schlick_to_F0( iridescenceFresnelDielectric, 1.0, dotNVi );
		material.iridescenceF0Metallic = Schlick_to_F0( iridescenceFresnelMetallic, 1.0, dotNVi );
	}
#endif
#ifdef STANDARD
	float dotNVms = saturate( dot( geometryNormal, geometryViewDir ) );
	material.dfg = texture2D( dfgLUT, vec2( material.roughness, dotNVms ) ).rg;
	#if ( NUM_SUN_LIGHTS > 0 || NUM_DIR_LIGHTS > 0 || NUM_POINT_LIGHTS > 0 || NUM_SPOT_LIGHTS > 0 )
		float EssMs = material.dfg.x + material.dfg.y;
		material.multiScatteringCompensation = 1.0 + material.specularColorBlended * ( 1.0 / EssMs - 1.0 );
	#endif
#endif
IncidentLight directLight;
#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )
	PointLight pointLight;
	#if defined( USE_SHADOWMAP ) && NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHTS; i ++ ) {
		pointLight = pointLights[ i ];
		getPointLightInfo( pointLight, geometryPosition, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_POINT_LIGHT_SHADOWS ) && ( defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_BASIC ) )
		pointLightShadow = pointLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getPointShadow( pointShadowMap[ i ], pointLightShadow.shadowMapSize, pointLightShadow.shadowIntensity, pointLightShadow.shadowBias, pointLightShadow.shadowRadius, vPointShadowCoord[ i ], pointLightShadow.shadowCameraNear, pointLightShadow.shadowCameraFar ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_SPOT_LIGHTS > 0 ) && defined( RE_Direct )
	SpotLight spotLight;
	vec4 spotColor;
	vec3 spotLightCoord;
	bool inSpotLightMap;
	#if defined( USE_SHADOWMAP ) && NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHTS; i ++ ) {
		spotLight = spotLights[ i ];
		getSpotLightInfo( spotLight, geometryPosition, directLight );
		#if ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#define SPOT_LIGHT_MAP_INDEX UNROLLED_LOOP_INDEX
		#elif ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		#define SPOT_LIGHT_MAP_INDEX NUM_SPOT_LIGHT_MAPS
		#else
		#define SPOT_LIGHT_MAP_INDEX ( UNROLLED_LOOP_INDEX - NUM_SPOT_LIGHT_SHADOWS + NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#endif
		#if ( SPOT_LIGHT_MAP_INDEX < NUM_SPOT_LIGHT_MAPS )
			spotLightCoord = vSpotLightCoord[ i ].xyz / vSpotLightCoord[ i ].w;
			inSpotLightMap = all( lessThan( abs( spotLightCoord * 2. - 1. ), vec3( 1.0 ) ) );
			spotColor = texture2D( spotLightMap[ SPOT_LIGHT_MAP_INDEX ], spotLightCoord.xy );
			directLight.color = inSpotLightMap ? directLight.color * spotColor.rgb : directLight.color;
		#endif
		#undef SPOT_LIGHT_MAP_INDEX
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		spotLightShadow = spotLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( spotShadowMap[ i ], spotLightShadow.shadowMapSize, spotLightShadow.shadowIntensity, spotLightShadow.shadowBias, spotLightShadow.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_SUN_LIGHTS > 0 ) && defined( RE_Direct )
	SunLight sunLight;
	#if defined( USE_SHADOWMAP ) && NUM_SUN_LIGHT_SHADOWS > 0
	SunLightShadow sunLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SUN_LIGHTS; i ++ ) {
		sunLight = sunLights[ i ];
		getSunLightInfo( sunLight, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SUN_LIGHT_SHADOWS )
		sunLightShadow = sunLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getSunShadow( sunShadowMap[ i ], sunLightShadow, UNROLLED_LOOP_INDEX ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
	DirectionalLight directionalLight;
	#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) {
		directionalLight = directionalLights[ i ];
		getDirectionalLightInfo( directionalLight, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )
		directionalLightShadow = directionalLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )
	RectAreaLight rectAreaLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_RECT_AREA_LIGHTS; i ++ ) {
		rectAreaLight = rectAreaLights[ i ];
		RE_Direct_RectArea( rectAreaLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if defined( RE_IndirectDiffuse )
	vec3 iblIrradiance = vec3( 0.0 );
	vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );
	#if defined( USE_LIGHT_PROBES )
		irradiance += getLightProbeIrradiance( lightProbe, geometryNormal );
	#endif
	#if ( NUM_HEMI_LIGHTS > 0 )
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_HEMI_LIGHTS; i ++ ) {
			irradiance += getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal );
		}
		#pragma unroll_loop_end
	#endif
	#if NUM_LIGHT_PROBE_GRIDS > 0
		vec3 probeWorldPos = ( ( vec4( geometryPosition, 1.0 ) - viewMatrix[ 3 ] ) * viewMatrix ).xyz;
		vec3 probeWorldNormal = transformNormalByInverseViewMatrix( geometryNormal, viewMatrix );
		int probeGrid = - 1;
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_LIGHT_PROBE_GRIDS; i ++ ) {
			if ( isInsideLightProbeGrid( probeWorldPos, probeWorldNormal, probesMin[ i ], probesMax[ i ], probesResolution[ i ] ) ) probeGrid = UNROLLED_LOOP_INDEX;
		}
		#pragma unroll_loop_end
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_LIGHT_PROBE_GRIDS; i ++ ) {
			if ( probeGrid == UNROLLED_LOOP_INDEX ) irradiance += getLightProbeGridIrradiance( probesSH[ i ], probesMin[ i ], probesMax[ i ], probesResolution[ i ], probeWorldPos, probeWorldNormal );
		}
		#pragma unroll_loop_end
	#endif
#endif
#if defined( RE_IndirectSpecular )
	vec3 radiance = vec3( 0.0 );
	vec3 clearcoatRadiance = vec3( 0.0 );
#endif`,wd=`#if defined( RE_IndirectDiffuse )
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;
		irradiance += lightMapIrradiance;
	#endif
	#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_PMREM )
		#if defined( STANDARD ) || defined( LAMBERT ) || defined( PHONG )
			iblIrradiance += getIBLIrradiance( geometryNormal );
		#endif
	#endif
#endif
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
	#ifdef USE_ANISOTROPY
		vec3 iblRadiance = getIBLAnisotropyRadiance( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy );
	#else
		vec3 iblRadiance = getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );
	#endif
	#ifdef USE_RETROREFLECTION
		#ifdef USE_ANISOTROPY
			vec3 retroIBLRadiance = getIBLAnisotropyRetroRadiance( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy );
		#else
			vec3 retroIBLRadiance = getIBLRetroRadiance( geometryViewDir, geometryNormal, material.roughness );
		#endif
		iblRadiance = mix( iblRadiance, retroIBLRadiance, saturate( material.retroreflectivity ) );
	#endif
	radiance += iblRadiance;
	#ifdef USE_CLEARCOAT
		clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );
	#endif
#endif`,Rd=`#if defined( RE_IndirectDiffuse )
	#if defined( LAMBERT ) || defined( PHONG )
		irradiance += iblIrradiance;
	#endif
	RE_IndirectDiffuse( irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif
#if defined( RE_IndirectSpecular )
	RE_IndirectSpecular( radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif`,Id=`#if NUM_LIGHT_PROBE_GRIDS > 0
uniform highp sampler3D probesSH[ NUM_LIGHT_PROBE_GRIDS ];
uniform vec3 probesMin[ NUM_LIGHT_PROBE_GRIDS ];
uniform vec3 probesMax[ NUM_LIGHT_PROBE_GRIDS ];
uniform vec3 probesResolution[ NUM_LIGHT_PROBE_GRIDS ];
bool isInsideLightProbeGrid( vec3 worldPos, vec3 worldNormal, vec3 probesMin, vec3 probesMax, vec3 probesResolution ) {
	vec3 spacing = ( probesMax - probesMin ) / probesResolution;
	vec3 samplePos = worldPos + worldNormal * spacing * 0.5;
	vec3 margin = spacing * 0.01;
	return all( greaterThanEqual( samplePos, probesMin - margin ) ) && all( lessThanEqual( samplePos, probesMax + margin ) );
}
vec3 getLightProbeGridIrradiance( highp sampler3D probesSH, vec3 probesMin, vec3 probesMax, vec3 probesResolution, vec3 worldPos, vec3 worldNormal ) {
	vec3 res = probesResolution;
	vec3 gridRange = probesMax - probesMin;
	vec3 probeSpacing = gridRange / res;
	vec3 samplePos = worldPos + worldNormal * probeSpacing * 0.5;
	vec3 uvw = clamp( ( samplePos - probesMin ) / gridRange, 0.5 / res, 1.0 - 0.5 / res );
	float nz          = res.z;
	float paddedSlices = nz + 2.0;
	float atlasDepth  = 7.0 * paddedSlices;
	float uvZBase     = uvw.z * nz + 1.0;
	vec4 s0 = texture( probesSH, vec3( uvw.xy, ( uvZBase                       ) / atlasDepth ) );
	vec4 s1 = texture( probesSH, vec3( uvw.xy, ( uvZBase +       paddedSlices   ) / atlasDepth ) );
	vec4 s2 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 2.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s3 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 3.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s4 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 4.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s5 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 5.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s6 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 6.0 * paddedSlices   ) / atlasDepth ) );
	vec3 c0 = s0.xyz;
	vec3 c1 = vec3( s0.w, s1.xy );
	vec3 c2 = vec3( s1.zw, s2.x );
	vec3 c3 = s2.yzw;
	vec3 c4 = s3.xyz;
	vec3 c5 = vec3( s3.w, s4.xy );
	vec3 c6 = vec3( s4.zw, s5.x );
	vec3 c7 = s5.yzw;
	vec3 c8 = s6.xyz;
	float x = worldNormal.x, y = worldNormal.y, z = worldNormal.z;
	vec3 result = c0 * 0.886227;
	result += c1 * 2.0 * 0.511664 * y;
	result += c2 * 2.0 * 0.511664 * z;
	result += c3 * 2.0 * 0.511664 * x;
	result += c4 * 2.0 * 0.429043 * x * y;
	result += c5 * 2.0 * 0.429043 * y * z;
	result += c6 * ( 0.743125 * z * z - 0.247708 );
	result += c7 * 2.0 * 0.429043 * x * z;
	result += c8 * 0.429043 * ( x * x - y * y );
	return max( result, vec3( 0.0 ) );
}
#endif`,Cd=`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	gl_FragDepth = vIsPerspective == 0.0 ? gl_FragCoord.z : log2( vFragDepth ) * logDepthBufFC * 0.5;
#endif`,Ud=`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	uniform float logDepthBufFC;
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,Fd=`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,Ld=`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	vFragDepth = 1.0 + gl_Position.w;
	vIsPerspective = float( isPerspectiveMatrix( projectionMatrix ) );
#endif`,Nd=`#ifdef USE_MAP
	vec4 sampledDiffuseColor = texture2D( map, vMapUv );
	#ifdef DECODE_VIDEO_TEXTURE
		sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
	#endif
	diffuseColor *= sampledDiffuseColor;
#endif`,Dd=`#ifdef USE_MAP
	uniform sampler2D map;
#endif`,Pd=`#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
	#if defined( USE_POINTS_UV )
		vec2 uv = vUv;
	#else
		vec2 uv = ( uvTransform * vec3( gl_PointCoord.x, 1.0 - gl_PointCoord.y, 1 ) ).xy;
	#endif
#endif
#ifdef USE_MAP
	diffuseColor *= texture2D( map, uv );
#endif
#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, uv ).g;
#endif`,Bd=`#if defined( USE_POINTS_UV )
	varying vec2 vUv;
#else
	#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
		uniform mat3 uvTransform;
	#endif
#endif
#ifdef USE_MAP
	uniform sampler2D map;
#endif
#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,Od=`float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
	vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv );
	metalnessFactor *= texelMetalness.b;
#endif`,kd=`#ifdef USE_METALNESSMAP
	uniform sampler2D metalnessMap;
#endif`,Gd=`#ifdef USE_INSTANCING_MORPH
	float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	float morphTargetBaseInfluence = texelFetch( morphTexture, ivec2( 0, gl_InstanceID ), 0 ).r;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		morphTargetInfluences[i] =  texelFetch( morphTexture, ivec2( i + 1, gl_InstanceID ), 0 ).r;
	}
#endif`,Vd=`#if defined( USE_MORPHCOLORS )
	#if defined( USE_COLOR_ALPHA )
		vColor *= morphTargetBaseInfluence;
	#elif defined( USE_COLOR )
		vColor.rgb *= morphTargetBaseInfluence;
	#endif
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		#if defined( USE_COLOR_ALPHA )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ) * morphTargetInfluences[ i ];
		#elif defined( USE_COLOR )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor.rgb += getMorph( gl_VertexID, i, 2 ).rgb * morphTargetInfluences[ i ];
		#endif
	}
#endif`,zd=`#ifdef USE_MORPHNORMALS
	objectNormal *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) objectNormal += getMorph( gl_VertexID, i, 1 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,Wd=`#ifdef USE_MORPHTARGETS
	#ifndef USE_INSTANCING_MORPH
		uniform float morphTargetBaseInfluence;
		uniform float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	#endif
	uniform sampler2DArray morphTargetsTexture;
	uniform ivec2 morphTargetsTextureSize;
	vec4 getMorph( const in int vertexIndex, const in int morphTargetIndex, const in int offset ) {
		int texelIndex = vertexIndex * MORPHTARGETS_TEXTURE_STRIDE + offset;
		int y = texelIndex / morphTargetsTextureSize.x;
		int x = texelIndex - y * morphTargetsTextureSize.x;
		ivec3 morphUV = ivec3( x, y, morphTargetIndex );
		return texelFetch( morphTargetsTexture, morphUV, 0 );
	}
#endif`,Hd=`#ifdef USE_MORPHTARGETS
	transformed *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) transformed += getMorph( gl_VertexID, i, 0 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,Yd=`float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef FLAT_SHADED
	vec3 fdx = dFdx( vViewPosition );
	vec3 fdy = dFdy( vViewPosition );
	vec3 normal = normalize( cross( fdx, fdy ) );
#else
	vec3 normal = normalize( vNormal );
	#ifdef DOUBLE_SIDED
		normal *= faceDirection;
	#endif
#endif
#if defined( USE_NORMALMAP_TANGENTSPACE ) || defined( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY )
	#ifdef USE_TANGENT
		mat3 tbn = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn = getTangentFrame( - vViewPosition, normal,
		#if defined( USE_NORMALMAP )
			vNormalMapUv
		#elif defined( USE_CLEARCOAT_NORMALMAP )
			vClearcoatNormalMapUv
		#else
			vUv
		#endif
		);
	#endif
	#ifdef DOUBLE_SIDED
		tbn[0] *= faceDirection;
		tbn[1] *= faceDirection;
	#endif
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	#ifdef USE_TANGENT
		mat3 tbn2 = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn2 = getTangentFrame( - vViewPosition, normal, vClearcoatNormalMapUv );
	#endif
	#ifdef DOUBLE_SIDED
		tbn2[0] *= faceDirection;
		tbn2[1] *= faceDirection;
	#endif
#endif
vec3 nonPerturbedNormal = normal;`,Xd=`#ifdef USE_NORMALMAP_OBJECTSPACE
	normal = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#ifdef FLIP_SIDED
		normal = - normal;
	#endif
	#ifdef DOUBLE_SIDED
		normal = normal * faceDirection;
	#endif
	normal = normalize( normalMatrix * normal );
#elif defined( USE_NORMALMAP_TANGENTSPACE )
	vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#if defined( USE_PACKED_NORMALMAP )
		mapN = vec3( mapN.xy, sqrt( saturate( 1.0 - dot( mapN.xy, mapN.xy ) ) ) );
	#endif
	mapN.xy *= normalScale;
	normal = normalize( tbn * mapN );
#elif defined( USE_BUMPMAP )
	normal = perturbNormalArb( - vViewPosition, normal, dHdxy_fwd(), faceDirection );
#endif`,Zd=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,qd=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,Jd=`#ifndef FLAT_SHADED
	vNormal = normalize( transformedNormal );
	#ifdef USE_TANGENT
		vTangent = normalize( transformedTangent );
		vBitangent = normalize( cross( vNormal, vTangent ) * tangent.w );
		#ifdef FLIP_SIDED
			vBitangent = - vBitangent;
		#endif
	#endif
#endif`,Kd=`#ifdef USE_NORMALMAP
	uniform sampler2D normalMap;
	uniform vec2 normalScale;
#endif
#ifdef USE_NORMALMAP_OBJECTSPACE
	uniform mat3 normalMatrix;
#endif
#if ! defined ( USE_TANGENT ) && ( defined ( USE_NORMALMAP_TANGENTSPACE ) || defined ( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY ) )
	mat3 getTangentFrame( vec3 eye_pos, vec3 surf_norm, vec2 uv ) {
		vec3 q0 = dFdx( eye_pos.xyz );
		vec3 q1 = dFdy( eye_pos.xyz );
		vec2 st0 = dFdx( uv.st );
		vec2 st1 = dFdy( uv.st );
		vec3 N = surf_norm;
		vec3 q1perp = cross( q1, N );
		vec3 q0perp = cross( N, q0 );
		vec3 T = q1perp * st0.x + q0perp * st1.x;
		vec3 B = q1perp * st0.y + q0perp * st1.y;
		float det = max( dot( T, T ), dot( B, B ) );
		float scale = ( det == 0.0 ) ? 0.0 : inversesqrt( det );
		return mat3( T * scale, B * scale, N );
	}
#endif`,Qd=`#ifdef USE_CLEARCOAT
	vec3 clearcoatNormal = nonPerturbedNormal;
#endif`,jd=`#ifdef USE_CLEARCOAT_NORMALMAP
	vec3 clearcoatMapN = texture2D( clearcoatNormalMap, vClearcoatNormalMapUv ).xyz * 2.0 - 1.0;
	clearcoatMapN.xy *= clearcoatNormalScale;
	clearcoatNormal = normalize( tbn2 * clearcoatMapN );
#endif`,$d=`#ifdef USE_CLEARCOATMAP
	uniform sampler2D clearcoatMap;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform sampler2D clearcoatNormalMap;
	uniform vec2 clearcoatNormalScale;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform sampler2D clearcoatRoughnessMap;
#endif`,tf=`#ifdef USE_IRIDESCENCEMAP
	uniform sampler2D iridescenceMap;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform sampler2D iridescenceThicknessMap;
#endif`,ef=`#ifdef OPAQUE
diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
diffuseColor.a *= material.transmissionAlpha;
#endif
gl_FragColor = vec4( outgoingLight, diffuseColor.a );`,nf=`vec3 packNormalToRGB( const in vec3 normal ) {
	return normalize( normal ) * 0.5 + 0.5;
}
vec3 unpackRGBToNormal( const in vec3 rgb ) {
	return 2.0 * rgb.xyz - 1.0;
}
const float PackUpscale = 256. / 255.;const float UnpackDownscale = 255. / 256.;const float ShiftRight8 = 1. / 256.;
const float Inv255 = 1. / 255.;
const vec4 PackFactors = vec4( 1.0, 256.0, 256.0 * 256.0, 256.0 * 256.0 * 256.0 );
const vec2 UnpackFactors2 = vec2( UnpackDownscale, 1.0 / PackFactors.g );
const vec3 UnpackFactors3 = vec3( UnpackDownscale / PackFactors.rg, 1.0 / PackFactors.b );
const vec4 UnpackFactors4 = vec4( UnpackDownscale / PackFactors.rgb, 1.0 / PackFactors.a );
vec4 packDepthToRGBA( const in float v ) {
	if( v <= 0.0 )
		return vec4( 0., 0., 0., 0. );
	if( v >= 1.0 )
		return vec4( 1., 1., 1., 1. );
	float vuf;
	float af = modf( v * PackFactors.a, vuf );
	float bf = modf( vuf * ShiftRight8, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec4( vuf * Inv255, gf * PackUpscale, bf * PackUpscale, af );
}
vec3 packDepthToRGB( const in float v ) {
	if( v <= 0.0 )
		return vec3( 0., 0., 0. );
	if( v >= 1.0 )
		return vec3( 1., 1., 1. );
	float vuf;
	float bf = modf( v * PackFactors.b, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec3( vuf * Inv255, gf * PackUpscale, bf );
}
vec2 packDepthToRG( const in float v ) {
	if( v <= 0.0 )
		return vec2( 0., 0. );
	if( v >= 1.0 )
		return vec2( 1., 1. );
	float vuf;
	float gf = modf( v * 256., vuf );
	return vec2( vuf * Inv255, gf );
}
float unpackRGBAToDepth( const in vec4 v ) {
	return dot( v, UnpackFactors4 );
}
float unpackRGBToDepth( const in vec3 v ) {
	return dot( v, UnpackFactors3 );
}
float unpackRGToDepth( const in vec2 v ) {
	return v.r * UnpackFactors2.r + v.g * UnpackFactors2.g;
}
vec4 pack2HalfToRGBA( const in vec2 v ) {
	vec4 r = vec4( v.x, fract( v.x * 255.0 ), v.y, fract( v.y * 255.0 ) );
	return vec4( r.x - r.y / 255.0, r.y, r.z - r.w / 255.0, r.w );
}
vec2 unpackRGBATo2Half( const in vec4 v ) {
	return vec2( v.x + ( v.y / 255.0 ), v.z + ( v.w / 255.0 ) );
}
float viewZToOrthographicDepth( const in float viewZ, const in float near, const in float far ) {
	return ( viewZ + near ) / ( near - far );
}
float orthographicDepthToViewZ( const in float depth, const in float near, const in float far ) {
	#ifdef USE_REVERSED_DEPTH_BUFFER
	
		return depth * ( far - near ) - far;
	#else
		return depth * ( near - far ) - near;
	#endif
}
float viewZToPerspectiveDepth( const in float viewZ, const in float near, const in float far ) {
	return ( ( near + viewZ ) * far ) / ( ( far - near ) * viewZ );
}
float perspectiveDepthToViewZ( const in float depth, const in float near, const in float far ) {
	
	#ifdef USE_REVERSED_DEPTH_BUFFER
		return ( near * far ) / ( ( near - far ) * depth - near );
	#else
		return ( near * far ) / ( ( far - near ) * depth - far );
	#endif
}`,sf=`#ifdef PREMULTIPLIED_ALPHA
	gl_FragColor.rgb *= gl_FragColor.a;
#endif`,rf=`vec4 mvPosition = vec4( transformed, 1.0 );
#ifdef USE_BATCHING
	mvPosition = batchingMatrix * mvPosition;
#endif
#ifdef USE_INSTANCING
	mvPosition = instanceMatrix * mvPosition;
#endif
mvPosition = modelViewMatrix * mvPosition;
gl_Position = projectionMatrix * mvPosition;`,af=`#ifdef DITHERING
	gl_FragColor.rgb = dithering( gl_FragColor.rgb );
#endif`,of=`#ifdef DITHERING
	vec3 dithering( vec3 color ) {
		float grid_position = rand( gl_FragCoord.xy );
		vec3 dither_shift_RGB = vec3( 0.25 / 255.0, -0.25 / 255.0, 0.25 / 255.0 );
		dither_shift_RGB = mix( 2.0 * dither_shift_RGB, -2.0 * dither_shift_RGB, grid_position );
		return color + dither_shift_RGB;
	}
#endif`,Af=`float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
	vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
	roughnessFactor *= texelRoughness.g;
#endif`,lf=`#ifdef USE_ROUGHNESSMAP
	uniform sampler2D roughnessMap;
#endif`,cf=`#if NUM_SPOT_LIGHT_COORDS > 0
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#if NUM_SPOT_LIGHT_MAPS > 0
	uniform sampler2D spotLightMap[ NUM_SPOT_LIGHT_MAPS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_SUN_LIGHT_SHADOWS > 0
		#define SUN_LIGHT_CASCADES 2
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform sampler2DShadow sunShadowMap[ NUM_SUN_LIGHT_SHADOWS ];
		#else
			uniform sampler2D sunShadowMap[ NUM_SUN_LIGHT_SHADOWS ];
		#endif
		uniform mat4 sunShadowMatrix[ NUM_SUN_LIGHT_SHADOWS * SUN_LIGHT_CASCADES ];
		uniform vec4 sunShadowCascade[ NUM_SUN_LIGHT_SHADOWS * SUN_LIGHT_CASCADES ];
		varying vec4 vSunShadowWorldPosition;
		varying vec3 vSunShadowWorldNormal;
		struct SunLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SunLightShadow sunLightShadows[ NUM_SUN_LIGHT_SHADOWS ];
	#endif
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform sampler2DShadow directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		#else
			uniform sampler2D directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		#endif
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform sampler2DShadow spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		#else
			uniform sampler2D spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		#endif
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform samplerCubeShadow pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		#elif defined( SHADOWMAP_TYPE_BASIC )
			uniform samplerCube pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		#endif
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
	#if defined( SHADOWMAP_TYPE_PCF )
		float interleavedGradientNoise( vec2 position ) {
			return fract( 52.9829189 * fract( dot( position, vec2( 0.06711056, 0.00583715 ) ) ) );
		}
		vec2 vogelDiskSample( int sampleIndex, int samplesCount, float phi ) {
			const float goldenAngle = 2.399963229728653;
			float r = sqrt( ( float( sampleIndex ) + 0.5 ) / float( samplesCount ) );
			float theta = float( sampleIndex ) * goldenAngle + phi;
			return vec2( cos( theta ), sin( theta ) ) * r;
		}
	#endif
	#if defined( SHADOWMAP_TYPE_PCF )
		float getShadow( sampler2DShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				shadowCoord.z -= shadowBias;
			#else
				shadowCoord.z += shadowBias;
			#endif
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
				vec2 radius = shadowRadius * texelSize;
				float phi = interleavedGradientNoise( gl_FragCoord.xy ) * PI2;
				shadow = (
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 0, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 1, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 2, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 3, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 4, 5, phi ) * radius, shadowCoord.z ) )
				) * 0.2;
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#elif defined( SHADOWMAP_TYPE_VSM )
		float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				shadowCoord.z -= shadowBias;
			#else
				shadowCoord.z += shadowBias;
			#endif
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				vec2 distribution = texture2D( shadowMap, shadowCoord.xy ).rg;
				float mean = distribution.x;
				float variance = distribution.y * distribution.y;
				#ifdef USE_REVERSED_DEPTH_BUFFER
					float hard_shadow = step( mean, shadowCoord.z );
				#else
					float hard_shadow = step( shadowCoord.z, mean );
				#endif
				
				if ( hard_shadow == 1.0 ) {
					shadow = 1.0;
				} else {
					variance = max( variance, 0.0000001 );
					float d = shadowCoord.z - mean;
					float p_max = variance / ( variance + d * d );
					p_max = clamp( ( p_max - 0.3 ) / 0.65, 0.0, 1.0 );
					shadow = max( hard_shadow, p_max );
				}
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#else
		float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				shadowCoord.z -= shadowBias;
			#else
				shadowCoord.z += shadowBias;
			#endif
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				float depth = texture2D( shadowMap, shadowCoord.xy ).r;
				#ifdef USE_REVERSED_DEPTH_BUFFER
					shadow = step( depth, shadowCoord.z );
				#else
					shadow = step( shadowCoord.z, depth );
				#endif
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#endif
	#if NUM_SUN_LIGHT_SHADOWS > 0
		float getSunShadow(
			#if defined( SHADOWMAP_TYPE_PCF )
				sampler2DShadow shadowMap,
			#else
				sampler2D shadowMap,
			#endif
			SunLightShadow sunLightShadow,
			int shadowIndex
		) {
			vec4 shadowWorldPosition = vec4( vSunShadowWorldPosition.xyz + vSunShadowWorldNormal * sunLightShadow.shadowNormalBias, 1.0 );
			float viewDepth = vSunShadowWorldPosition.w;
			int cascadeOffset = shadowIndex * SUN_LIGHT_CASCADES;
			float shadow = 1.0;
			for ( int i = SUN_LIGHT_CASCADES - 1; i >= 0; i -- ) {
				vec4 cascade = sunShadowCascade[ cascadeOffset + i ];
				if ( viewDepth >= cascade.x && viewDepth < cascade.y ) {
					float cascadeShadow = getShadow(
						shadowMap,
						sunLightShadow.shadowMapSize,
						sunLightShadow.shadowIntensity,
						sunLightShadow.shadowBias,
						sunLightShadow.shadowRadius,
						sunShadowMatrix[ cascadeOffset + i ] * shadowWorldPosition
					);
					shadow = mix( cascadeShadow, shadow, smoothstep( cascade.z, cascade.y, viewDepth ) );
				}
			}
			return shadow;
		}
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
	#if defined( SHADOWMAP_TYPE_PCF )
	float getPointShadow( samplerCubeShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		float shadow = 1.0;
		vec3 lightToPosition = shadowCoord.xyz;
		vec3 bd3D = normalize( lightToPosition );
		vec3 absVec = abs( lightToPosition );
		float viewSpaceZ = max( max( absVec.x, absVec.y ), absVec.z );
		if ( viewSpaceZ - shadowCameraFar <= 0.0 && viewSpaceZ - shadowCameraNear >= 0.0 ) {
			float lightDistance = length( lightToPosition );
			float depthRange = shadowCameraFar - shadowCameraNear;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				float depthA = - shadowCameraNear / depthRange - shadowBias;
				float depthB = shadowCameraNear * shadowCameraFar / ( depthRange * lightDistance );
			#else
				float depthA = shadowCameraFar / depthRange + shadowBias;
				float depthB = - shadowCameraNear * shadowCameraFar / ( depthRange * lightDistance );
			#endif
			float texelSize = shadowRadius / shadowMapSize.x;
			vec3 absDir = abs( bd3D );
			vec3 tangent = absDir.x > absDir.z ? vec3( 0.0, 1.0, 0.0 ) : vec3( 1.0, 0.0, 0.0 );
			tangent = normalize( cross( bd3D, tangent ) );
			vec3 bitangent = cross( bd3D, tangent );
			float phi = interleavedGradientNoise( gl_FragCoord.xy ) * PI2;
			shadow = 0.0;
			for ( int i = 0; i < 5; i ++ ) {
				vec2 offset = vogelDiskSample( i, 5, phi );
				vec3 direction = bd3D + ( tangent * offset.x + bitangent * offset.y ) * texelSize;
				vec3 absDirection = abs( direction );
				float dp = depthA + depthB / max( max( absDirection.x, absDirection.y ), absDirection.z );
				shadow += texture( shadowMap, vec4( direction, dp ) );
			}
			shadow *= 0.2;
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
	#elif defined( SHADOWMAP_TYPE_BASIC )
	float getPointShadow( samplerCube shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		float shadow = 1.0;
		vec3 lightToPosition = shadowCoord.xyz;
		vec3 absVec = abs( lightToPosition );
		float viewSpaceZ = max( max( absVec.x, absVec.y ), absVec.z );
		if ( viewSpaceZ - shadowCameraFar <= 0.0 && viewSpaceZ - shadowCameraNear >= 0.0 ) {
			float dp = ( shadowCameraFar * ( viewSpaceZ - shadowCameraNear ) ) / ( viewSpaceZ * ( shadowCameraFar - shadowCameraNear ) );
			dp += shadowBias;
			vec3 bd3D = normalize( lightToPosition );
			float depth = textureCube( shadowMap, bd3D ).r;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				depth = 1.0 - depth;
			#endif
			shadow = step( dp, depth );
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
	#endif
	#endif
#endif`,hf=`#if NUM_SPOT_LIGHT_COORDS > 0
	uniform mat4 spotLightMatrix[ NUM_SPOT_LIGHT_COORDS ];
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_SUN_LIGHT_SHADOWS > 0
		varying vec4 vSunShadowWorldPosition;
		varying vec3 vSunShadowWorldNormal;
	#endif
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform mat4 pointShadowMatrix[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
#endif`,uf=`#if ( defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 0 || NUM_SUN_LIGHT_SHADOWS > 0 || NUM_POINT_LIGHT_SHADOWS > 0 ) ) || ( NUM_SPOT_LIGHT_COORDS > 0 )
	#ifdef HAS_NORMAL
		vec3 shadowWorldNormal = transformNormalByInverseViewMatrix( transformedNormal, viewMatrix );
	#else
		vec3 shadowWorldNormal = vec3( 0.0 );
	#endif
	vec4 shadowWorldPosition;
#endif
#if defined( USE_SHADOWMAP )
	#if NUM_SUN_LIGHT_SHADOWS > 0
		vSunShadowWorldPosition = vec4( worldPosition.xyz, - mvPosition.z );
		vSunShadowWorldNormal = shadowWorldNormal;
	#endif
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * directionalLightShadows[ i ].shadowNormalBias, 0 );
			vDirectionalShadowCoord[ i ] = directionalShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * pointLightShadows[ i ].shadowNormalBias, 0 );
			vPointShadowCoord[ i ] = pointShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
#endif
#if NUM_SPOT_LIGHT_COORDS > 0
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_COORDS; i ++ ) {
		shadowWorldPosition = worldPosition;
		#if ( defined( USE_SHADOWMAP ) && UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
			shadowWorldPosition.xyz += shadowWorldNormal * spotLightShadows[ i ].shadowNormalBias;
		#endif
		vSpotLightCoord[ i ] = spotLightMatrix[ i ] * shadowWorldPosition;
	}
	#pragma unroll_loop_end
#endif`,df=`float getShadowMask() {
	float shadow = 1.0;
	#ifdef USE_SHADOWMAP
	#if NUM_SUN_LIGHT_SHADOWS > 0
	SunLightShadow sunLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SUN_LIGHT_SHADOWS; i ++ ) {
		sunLight = sunLightShadows[ i ];
		shadow *= receiveShadow ? getSunShadow( sunShadowMap[ i ], sunLight, UNROLLED_LOOP_INDEX ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
		directionalLight = directionalLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( directionalShadowMap[ i ], directionalLight.shadowMapSize, directionalLight.shadowIntensity, directionalLight.shadowBias, directionalLight.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_SHADOWS; i ++ ) {
		spotLight = spotLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( spotShadowMap[ i ], spotLight.shadowMapSize, spotLight.shadowIntensity, spotLight.shadowBias, spotLight.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0 && ( defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_BASIC ) )
	PointLightShadow pointLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
		pointLight = pointLightShadows[ i ];
		shadow *= receiveShadow ? getPointShadow( pointShadowMap[ i ], pointLight.shadowMapSize, pointLight.shadowIntensity, pointLight.shadowBias, pointLight.shadowRadius, vPointShadowCoord[ i ], pointLight.shadowCameraNear, pointLight.shadowCameraFar ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#endif
	return shadow;
}`,ff=`#ifdef USE_SKINNING
	mat4 boneMatX = getBoneMatrix( skinIndex.x );
	mat4 boneMatY = getBoneMatrix( skinIndex.y );
	mat4 boneMatZ = getBoneMatrix( skinIndex.z );
	mat4 boneMatW = getBoneMatrix( skinIndex.w );
#endif`,pf=`#ifdef USE_SKINNING
	uniform mat4 bindMatrix;
	uniform mat4 bindMatrixInverse;
	uniform highp sampler2D boneTexture;
	mat4 getBoneMatrix( const in float i ) {
		int size = textureSize( boneTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( boneTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( boneTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( boneTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( boneTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
#endif`,mf=`#ifdef USE_SKINNING
	vec4 skinVertex = bindMatrix * vec4( transformed, 1.0 );
	vec4 skinned = vec4( 0.0 );
	skinned += boneMatX * skinVertex * skinWeight.x;
	skinned += boneMatY * skinVertex * skinWeight.y;
	skinned += boneMatZ * skinVertex * skinWeight.z;
	skinned += boneMatW * skinVertex * skinWeight.w;
	transformed = ( bindMatrixInverse * skinned ).xyz;
#endif`,gf=`#ifdef USE_SKINNING
	mat4 skinMatrix = mat4( 0.0 );
	skinMatrix += skinWeight.x * boneMatX;
	skinMatrix += skinWeight.y * boneMatY;
	skinMatrix += skinWeight.z * boneMatZ;
	skinMatrix += skinWeight.w * boneMatW;
	skinMatrix = bindMatrixInverse * skinMatrix * bindMatrix;
	objectNormal = vec4( skinMatrix * vec4( objectNormal, 0.0 ) ).xyz;
	#ifdef USE_TANGENT
		objectTangent = vec4( skinMatrix * vec4( objectTangent, 0.0 ) ).xyz;
	#endif
#endif`,xf=`float specularStrength;
#ifdef USE_SPECULARMAP
	vec4 texelSpecular = texture2D( specularMap, vSpecularMapUv );
	specularStrength = texelSpecular.r;
#else
	specularStrength = 1.0;
#endif`,yf=`#ifdef USE_SPECULARMAP
	uniform sampler2D specularMap;
#endif`,Sf=`#if defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif`,vf=`#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
uniform float toneMappingExposure;
vec3 LinearToneMapping( vec3 color ) {
	return saturate( toneMappingExposure * color );
}
vec3 ReinhardToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	return saturate( color / ( vec3( 1.0 ) + color ) );
}
vec3 CineonToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	color = max( vec3( 0.0 ), color - 0.004 );
	return pow( ( color * ( 6.2 * color + 0.5 ) ) / ( color * ( 6.2 * color + 1.7 ) + 0.06 ), vec3( 2.2 ) );
}
vec3 RRTAndODTFit( vec3 v ) {
	vec3 a = v * ( v + 0.0245786 ) - 0.000090537;
	vec3 b = v * ( 0.983729 * v + 0.4329510 ) + 0.238081;
	return a / b;
}
vec3 ACESFilmicToneMapping( vec3 color ) {
	const mat3 ACESInputMat = mat3(
		vec3( 0.59719, 0.07600, 0.02840 ),		vec3( 0.35458, 0.90834, 0.13383 ),
		vec3( 0.04823, 0.01566, 0.83777 )
	);
	const mat3 ACESOutputMat = mat3(
		vec3(  1.60475, -0.10208, -0.00327 ),		vec3( -0.53108,  1.10813, -0.07276 ),
		vec3( -0.07367, -0.00605,  1.07602 )
	);
	color *= toneMappingExposure / 0.6;
	color = ACESInputMat * color;
	color = RRTAndODTFit( color );
	color = ACESOutputMat * color;
	return saturate( color );
}
const mat3 LINEAR_REC2020_TO_LINEAR_SRGB = mat3(
	vec3( 1.6605, - 0.1246, - 0.0182 ),
	vec3( - 0.5876, 1.1329, - 0.1006 ),
	vec3( - 0.0728, - 0.0083, 1.1187 )
);
const mat3 LINEAR_SRGB_TO_LINEAR_REC2020 = mat3(
	vec3( 0.6274, 0.0691, 0.0164 ),
	vec3( 0.3293, 0.9195, 0.0880 ),
	vec3( 0.0433, 0.0113, 0.8956 )
);
vec3 agxDefaultContrastApprox( vec3 x ) {
	vec3 x2 = x * x;
	vec3 x4 = x2 * x2;
	return + 15.5 * x4 * x2
		- 40.14 * x4 * x
		+ 31.96 * x4
		- 6.868 * x2 * x
		+ 0.4298 * x2
		+ 0.1191 * x
		- 0.00232;
}
vec3 AgXToneMapping( vec3 color ) {
	const mat3 AgXInsetMatrix = mat3(
		vec3( 0.856627153315983, 0.137318972929847, 0.11189821299995 ),
		vec3( 0.0951212405381588, 0.761241990602591, 0.0767994186031903 ),
		vec3( 0.0482516061458583, 0.101439036467562, 0.811302368396859 )
	);
	const mat3 AgXOutsetMatrix = mat3(
		vec3( 1.1271005818144368, - 0.1413297634984383, - 0.14132976349843826 ),
		vec3( - 0.11060664309660323, 1.157823702216272, - 0.11060664309660294 ),
		vec3( - 0.016493938717834573, - 0.016493938717834257, 1.2519364065950405 )
	);
	const float AgxMinEv = - 12.47393;	const float AgxMaxEv = 4.026069;
	color *= toneMappingExposure;
	color = LINEAR_SRGB_TO_LINEAR_REC2020 * color;
	color = AgXInsetMatrix * color;
	color = max( color, 1e-10 );	color = log2( color );
	color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );
	color = clamp( color, 0.0, 1.0 );
	color = agxDefaultContrastApprox( color );
	color = AgXOutsetMatrix * color;
	color = pow( max( vec3( 0.0 ), color ), vec3( 2.2 ) );
	color = LINEAR_REC2020_TO_LINEAR_SRGB * color;
	color = clamp( color, 0.0, 1.0 );
	return color;
}
vec3 NeutralToneMapping( vec3 color ) {
	const float StartCompression = 0.8 - 0.04;
	const float Desaturation = 0.15;
	color *= toneMappingExposure;
	float x = min( color.r, min( color.g, color.b ) );
	float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
	color -= offset;
	float peak = max( color.r, max( color.g, color.b ) );
	if ( peak < StartCompression ) return color;
	float d = 1. - StartCompression;
	float newPeak = 1. - d * d / ( peak + d - StartCompression );
	color *= newPeak / peak;
	float g = 1. - 1. / ( Desaturation * ( peak - newPeak ) + 1. );
	return mix( color, vec3( newPeak ), g );
}
vec3 CustomToneMapping( vec3 color ) { return color; }`,Mf=`#ifdef USE_TRANSMISSION
	material.transmission = transmission;
	material.transmissionAlpha = 1.0;
	material.thickness = thickness;
	material.attenuationDistance = attenuationDistance;
	material.attenuationColor = attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		material.transmission *= texture2D( transmissionMap, vTransmissionMapUv ).r;
	#endif
	#ifdef USE_THICKNESSMAP
		material.thickness *= texture2D( thicknessMap, vThicknessMapUv ).g;
	#endif
	vec3 pos = vWorldPosition;
	vec3 v = normalize( cameraPosition - pos );
	vec3 n = transformNormalByInverseViewMatrix( normal, viewMatrix );
	vec4 transmitted = getIBLVolumeRefraction(
		n, v, material.roughness, material.diffuseContribution, material.specularColorBlended, material.specularF90,
		pos, modelMatrix, viewMatrix, projectionMatrix, material.dispersion, material.ior, material.thickness,
		material.attenuationColor, material.attenuationDistance );
	material.transmissionAlpha = mix( material.transmissionAlpha, transmitted.a, material.transmission );
	totalDiffuse = mix( totalDiffuse, transmitted.rgb, material.transmission );
#endif`,_f=`#ifdef USE_TRANSMISSION
	uniform float transmission;
	uniform float thickness;
	uniform float attenuationDistance;
	uniform vec3 attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		uniform sampler2D transmissionMap;
	#endif
	#ifdef USE_THICKNESSMAP
		uniform sampler2D thicknessMap;
	#endif
	uniform vec2 transmissionSamplerSize;
	uniform sampler2D transmissionSamplerMap;
	uniform mat4 modelMatrix;
	uniform mat4 projectionMatrix;
	varying vec3 vWorldPosition;
	float w0( float a ) {
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - a + 3.0 ) - 3.0 ) + 1.0 );
	}
	float w1( float a ) {
		return ( 1.0 / 6.0 ) * ( a *  a * ( 3.0 * a - 6.0 ) + 4.0 );
	}
	float w2( float a ){
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - 3.0 * a + 3.0 ) + 3.0 ) + 1.0 );
	}
	float w3( float a ) {
		return ( 1.0 / 6.0 ) * ( a * a * a );
	}
	float g0( float a ) {
		return w0( a ) + w1( a );
	}
	float g1( float a ) {
		return w2( a ) + w3( a );
	}
	float h0( float a ) {
		return - 1.0 + w1( a ) / ( w0( a ) + w1( a ) );
	}
	float h1( float a ) {
		return 1.0 + w3( a ) / ( w2( a ) + w3( a ) );
	}
	vec4 bicubic( sampler2D tex, vec2 uv, vec4 texelSize, float lod ) {
		uv = uv * texelSize.zw + 0.5;
		vec2 iuv = floor( uv );
		vec2 fuv = fract( uv );
		float g0x = g0( fuv.x );
		float g1x = g1( fuv.x );
		float h0x = h0( fuv.x );
		float h1x = h1( fuv.x );
		float h0y = h0( fuv.y );
		float h1y = h1( fuv.y );
		vec2 p0 = ( vec2( iuv.x + h0x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p1 = ( vec2( iuv.x + h1x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p2 = ( vec2( iuv.x + h0x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		vec2 p3 = ( vec2( iuv.x + h1x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		return g0( fuv.y ) * ( g0x * textureLod( tex, p0, lod ) + g1x * textureLod( tex, p1, lod ) ) +
			g1( fuv.y ) * ( g0x * textureLod( tex, p2, lod ) + g1x * textureLod( tex, p3, lod ) );
	}
	vec4 textureBicubic( sampler2D sampler, vec2 uv, float lod ) {
		vec2 fLodSize = vec2( textureSize( sampler, int( lod ) ) );
		vec2 cLodSize = vec2( textureSize( sampler, int( lod + 1.0 ) ) );
		vec2 fLodSizeInv = 1.0 / fLodSize;
		vec2 cLodSizeInv = 1.0 / cLodSize;
		vec4 fSample = bicubic( sampler, uv, vec4( fLodSizeInv, fLodSize ), floor( lod ) );
		vec4 cSample = bicubic( sampler, uv, vec4( cLodSizeInv, cLodSize ), ceil( lod ) );
		return mix( fSample, cSample, fract( lod ) );
	}
	vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix ) {
		vec3 refractionVector = refract( - v, normalize( n ), 1.0 / ior );
		vec3 modelScale;
		modelScale.x = length( vec3( modelMatrix[ 0 ].xyz ) );
		modelScale.y = length( vec3( modelMatrix[ 1 ].xyz ) );
		modelScale.z = length( vec3( modelMatrix[ 2 ].xyz ) );
		return normalize( refractionVector ) * thickness * modelScale;
	}
	float applyIorToRoughness( const in float roughness, const in float ior ) {
		return roughness * clamp( ior * 2.0 - 2.0, 0.0, 1.0 );
	}
	vec4 getTransmissionSample( const in vec2 fragCoord, const in float roughness, const in float ior ) {
		float lod = log2( transmissionSamplerSize.x ) * applyIorToRoughness( roughness, ior );
		return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );
	}
	vec3 volumeAttenuation( const in float transmissionDistance, const in vec3 attenuationColor, const in float attenuationDistance ) {
		if ( isinf( attenuationDistance ) ) {
			return vec3( 1.0 );
		} else {
			vec3 attenuationCoefficient = -log( attenuationColor ) / attenuationDistance;
			vec3 transmittance = exp( - attenuationCoefficient * transmissionDistance );			return transmittance;
		}
	}
	vec4 getIBLVolumeRefraction( const in vec3 n, const in vec3 v, const in float roughness, const in vec3 diffuseColor,
		const in vec3 specularColor, const in float specularF90, const in vec3 position, const in mat4 modelMatrix,
		const in mat4 viewMatrix, const in mat4 projMatrix, const in float dispersion, const in float ior, const in float thickness,
		const in vec3 attenuationColor, const in float attenuationDistance ) {
		vec4 transmittedLight;
		vec3 transmittance;
		#ifdef USE_DISPERSION
			float halfSpread = ( ior - 1.0 ) * 0.025 * dispersion;
			vec3 iors = vec3( ior - halfSpread, ior, ior + halfSpread );
			for ( int i = 0; i < 3; i ++ ) {
				vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, iors[ i ], modelMatrix );
				vec3 refractedRayExit = position + transmissionRay;
				vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
				vec2 refractionCoords = ndcPos.xy / ndcPos.w;
				refractionCoords += 1.0;
				refractionCoords /= 2.0;
				vec4 transmissionSample = getTransmissionSample( refractionCoords, roughness, iors[ i ] );
				transmittedLight[ i ] = transmissionSample[ i ];
				transmittedLight.a += transmissionSample.a;
				transmittance[ i ] = diffuseColor[ i ] * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance )[ i ];
			}
			transmittedLight.a /= 3.0;
		#else
			vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, ior, modelMatrix );
			vec3 refractedRayExit = position + transmissionRay;
			vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
			vec2 refractionCoords = ndcPos.xy / ndcPos.w;
			refractionCoords += 1.0;
			refractionCoords /= 2.0;
			transmittedLight = getTransmissionSample( refractionCoords, roughness, ior );
			transmittance = diffuseColor * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance );
		#endif
		vec3 attenuatedColor = transmittance * transmittedLight.rgb;
		vec3 F = EnvironmentBRDF( n, v, specularColor, specularF90, roughness );
		float transmittanceFactor = ( transmittance.r + transmittance.g + transmittance.b ) / 3.0;
		return vec4( ( 1.0 - F ) * attenuatedColor, 1.0 - ( 1.0 - transmittedLight.a ) * transmittanceFactor );
	}
#endif`,bf=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_DIFFUSE_ROUGHNESSMAP
	varying vec2 vDiffuseRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_SPECULARMAP
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,Ef=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	uniform mat3 mapTransform;
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	uniform mat3 alphaMapTransform;
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	uniform mat3 lightMapTransform;
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	uniform mat3 aoMapTransform;
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	uniform mat3 bumpMapTransform;
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	uniform mat3 normalMapTransform;
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_DISPLACEMENTMAP
	uniform mat3 displacementMapTransform;
	varying vec2 vDisplacementMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	uniform mat3 emissiveMapTransform;
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	uniform mat3 metalnessMapTransform;
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	uniform mat3 roughnessMapTransform;
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_DIFFUSE_ROUGHNESSMAP
	uniform mat3 diffuseRoughnessMapTransform;
	varying vec2 vDiffuseRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	uniform mat3 anisotropyMapTransform;
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	uniform mat3 clearcoatMapTransform;
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform mat3 clearcoatNormalMapTransform;
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform mat3 clearcoatRoughnessMapTransform;
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	uniform mat3 sheenColorMapTransform;
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	uniform mat3 sheenRoughnessMapTransform;
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	uniform mat3 iridescenceMapTransform;
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform mat3 iridescenceThicknessMapTransform;
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SPECULARMAP
	uniform mat3 specularMapTransform;
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	uniform mat3 specularColorMapTransform;
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	uniform mat3 specularIntensityMapTransform;
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,Tf=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	vUv = vec3( uv, 1 ).xy;
#endif
#ifdef USE_MAP
	vMapUv = ( mapTransform * vec3( MAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ALPHAMAP
	vAlphaMapUv = ( alphaMapTransform * vec3( ALPHAMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_LIGHTMAP
	vLightMapUv = ( lightMapTransform * vec3( LIGHTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_AOMAP
	vAoMapUv = ( aoMapTransform * vec3( AOMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_BUMPMAP
	vBumpMapUv = ( bumpMapTransform * vec3( BUMPMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_NORMALMAP
	vNormalMapUv = ( normalMapTransform * vec3( NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_DISPLACEMENTMAP
	vDisplacementMapUv = ( displacementMapTransform * vec3( DISPLACEMENTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_EMISSIVEMAP
	vEmissiveMapUv = ( emissiveMapTransform * vec3( EMISSIVEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_METALNESSMAP
	vMetalnessMapUv = ( metalnessMapTransform * vec3( METALNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ROUGHNESSMAP
	vRoughnessMapUv = ( roughnessMapTransform * vec3( ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_DIFFUSE_ROUGHNESSMAP
	vDiffuseRoughnessMapUv = ( diffuseRoughnessMapTransform * vec3( DIFFUSE_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ANISOTROPYMAP
	vAnisotropyMapUv = ( anisotropyMapTransform * vec3( ANISOTROPYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOATMAP
	vClearcoatMapUv = ( clearcoatMapTransform * vec3( CLEARCOATMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	vClearcoatNormalMapUv = ( clearcoatNormalMapTransform * vec3( CLEARCOAT_NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	vClearcoatRoughnessMapUv = ( clearcoatRoughnessMapTransform * vec3( CLEARCOAT_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCEMAP
	vIridescenceMapUv = ( iridescenceMapTransform * vec3( IRIDESCENCEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	vIridescenceThicknessMapUv = ( iridescenceThicknessMapTransform * vec3( IRIDESCENCE_THICKNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_COLORMAP
	vSheenColorMapUv = ( sheenColorMapTransform * vec3( SHEEN_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	vSheenRoughnessMapUv = ( sheenRoughnessMapTransform * vec3( SHEEN_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULARMAP
	vSpecularMapUv = ( specularMapTransform * vec3( SPECULARMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_COLORMAP
	vSpecularColorMapUv = ( specularColorMapTransform * vec3( SPECULAR_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	vSpecularIntensityMapUv = ( specularIntensityMapTransform * vec3( SPECULAR_INTENSITYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_TRANSMISSIONMAP
	vTransmissionMapUv = ( transmissionMapTransform * vec3( TRANSMISSIONMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_THICKNESSMAP
	vThicknessMapUv = ( thicknessMapTransform * vec3( THICKNESSMAP_UV, 1 ) ).xy;
#endif`,wf=`#if defined( USE_ENVMAP ) || defined( DISTANCE ) || defined ( USE_SHADOWMAP ) || defined ( USE_TRANSMISSION ) || NUM_SPOT_LIGHT_COORDS > 0
	vec4 worldPosition = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING
		worldPosition = batchingMatrix * worldPosition;
	#endif
	#ifdef USE_INSTANCING
		worldPosition = instanceMatrix * worldPosition;
	#endif
	worldPosition = modelMatrix * worldPosition;
#endif`,Rf=`varying vec2 vUv;
uniform mat3 uvTransform;
void main() {
	vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,If=`uniform sampler2D t2D;
uniform float backgroundIntensity;
varying vec2 vUv;
void main() {
	vec4 texColor = texture2D( t2D, vUv );
	#ifdef DECODE_VIDEO_TEXTURE
		texColor = vec4( mix( pow( texColor.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), texColor.rgb * 0.0773993808, vec3( lessThanEqual( texColor.rgb, vec3( 0.04045 ) ) ) ), texColor.w );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Cf=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,Uf=`uniform float backgroundBlurriness;
uniform float backgroundIntensity;
uniform mat3 backgroundRotation;
varying vec3 vWorldDirection;
#include <envmap_common_pars_fragment>
void main() {
	#ifdef ENVMAP_TYPE_PMREM
		vec4 texColor = textureLod( envMap, backgroundRotation * vWorldDirection, roughnessToMip( backgroundBlurriness ) );
	#else
		vec4 texColor = textureCube( envMap, backgroundRotation * vWorldDirection );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Ff=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,Lf=`uniform samplerCube tCube;
uniform float tFlip;
uniform float opacity;
varying vec3 vWorldDirection;
void main() {
	vec4 texColor = textureCube( tCube, vec3( tFlip * vWorldDirection.x, vWorldDirection.yz ) );
	gl_FragColor = texColor;
	gl_FragColor.a *= opacity;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Nf=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
varying vec2 vHighPrecisionZW;
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vHighPrecisionZW = gl_Position.zw;
}`,Df=`#if DEPTH_PACKING == 3200
	uniform float opacity;
#endif
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
varying vec2 vHighPrecisionZW;
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#if DEPTH_PACKING == 3200
		diffuseColor.a = opacity;
	#endif
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <logdepthbuf_fragment>
	#ifdef USE_REVERSED_DEPTH_BUFFER
		float fragCoordZ = vHighPrecisionZW[ 0 ] / vHighPrecisionZW[ 1 ];
	#else
		float fragCoordZ = 0.5 * vHighPrecisionZW[ 0 ] / vHighPrecisionZW[ 1 ] + 0.5;
	#endif
	#if DEPTH_PACKING == 3200
		gl_FragColor = vec4( vec3( 1.0 - fragCoordZ ), opacity );
	#elif DEPTH_PACKING == 3201
		gl_FragColor = packDepthToRGBA( fragCoordZ );
	#elif DEPTH_PACKING == 3202
		gl_FragColor = vec4( packDepthToRGB( fragCoordZ ), 1.0 );
	#elif DEPTH_PACKING == 3203
		gl_FragColor = vec4( packDepthToRG( fragCoordZ ), 0.0, 1.0 );
	#endif
}`,Pf=`#define DISTANCE
varying vec3 vWorldPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <worldpos_vertex>
	#include <clipping_planes_vertex>
	vWorldPosition = worldPosition.xyz;
}`,Bf=`#define DISTANCE
uniform vec3 referencePosition;
uniform float nearDistance;
uniform float farDistance;
varying vec3 vWorldPosition;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	float dist = length( vWorldPosition - referencePosition );
	dist = ( dist - nearDistance ) / ( farDistance - nearDistance );
	dist = saturate( dist );
	gl_FragColor = vec4( dist, 0.0, 0.0, 1.0 );
}`,Of=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
}`,kf=`uniform sampler2D tEquirect;
varying vec3 vWorldDirection;
#include <common>
void main() {
	vec3 direction = normalize( vWorldDirection );
	vec2 sampleUV = equirectUv( direction );
	gl_FragColor = texture2D( tEquirect, sampleUV );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Gf=`uniform float scale;
attribute float lineDistance;
varying float vLineDistance;
#include <common>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	vLineDistance = scale * lineDistance;
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,Vf=`uniform vec3 diffuse;
uniform float opacity;
uniform float dashSize;
uniform float totalSize;
varying float vLineDistance;
#include <common>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	if ( mod( vLineDistance, totalSize ) > dashSize ) {
		discard;
	}
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,zf=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#if defined ( USE_ENVMAP ) || defined ( USE_SKINNING )
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinbase_vertex>
		#include <skinnormal_vertex>
		#include <defaultnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <fog_vertex>
}`,Wf=`uniform vec3 diffuse;
uniform float opacity;
#ifndef FLAT_SHADED
	varying vec3 vNormal;
#endif
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;
	#else
		reflectedLight.indirectDiffuse += vec3( 1.0 );
	#endif
	#include <aomap_fragment>
	reflectedLight.indirectDiffuse *= diffuseColor.rgb;
	vec3 outgoingLight = reflectedLight.indirectDiffuse;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,Hf=`#define LAMBERT
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,Yf=`#define LAMBERT
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_lambert_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_lambert_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,Xf=`#define MATCAP
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <displacementmap_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
	vViewPosition = - mvPosition.xyz;
}`,Zf=`#define MATCAP
uniform vec3 diffuse;
uniform float opacity;
uniform sampler2D matcap;
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	vec3 viewDir = normalize( vViewPosition );
	vec3 x = normalize( vec3( viewDir.z, 0.0, - viewDir.x ) );
	vec3 y = cross( viewDir, x );
	vec2 uv = vec2( dot( x, normal ), dot( y, normal ) ) * 0.495 + 0.5;
	#ifdef USE_MATCAP
		vec4 matcapColor = texture2D( matcap, uv );
	#else
		vec4 matcapColor = vec4( vec3( mix( 0.2, 0.8, uv.y ) ), 1.0 );
	#endif
	vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,qf=`#define NORMAL
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	vViewPosition = - mvPosition.xyz;
#endif
}`,Jf=`#define NORMAL
uniform float opacity;
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <uv_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 0.0, 0.0, 0.0, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	gl_FragColor = vec4( normalize( normal ) * 0.5 + 0.5, diffuseColor.a );
	#ifdef OPAQUE
		gl_FragColor.a = 1.0;
	#endif
}`,Kf=`#define PHONG
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,Qf=`#define PHONG
uniform vec3 diffuse;
uniform vec3 emissive;
uniform vec3 specular;
uniform float shininess;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_phong_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_phong_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + reflectedLight.directSpecular + reflectedLight.indirectSpecular + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,jf=`#define STANDARD
varying vec3 vViewPosition;
#ifdef USE_TRANSMISSION
	varying vec3 vWorldPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
#ifdef USE_TRANSMISSION
	vWorldPosition = worldPosition.xyz;
#endif
}`,$f=`#define STANDARD
#ifdef PHYSICAL
	#define IOR
	#define USE_SPECULAR
#endif
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float roughness;
uniform float metalness;
uniform float opacity;
#ifdef IOR
	uniform float ior;
#endif
#ifdef USE_SPECULAR
	uniform float specularIntensity;
	uniform vec3 specularColor;
	#ifdef USE_SPECULAR_COLORMAP
		uniform sampler2D specularColorMap;
	#endif
	#ifdef USE_SPECULAR_INTENSITYMAP
		uniform sampler2D specularIntensityMap;
	#endif
#endif
#ifdef USE_CLEARCOAT
	uniform float clearcoat;
	uniform float clearcoatRoughness;
#endif
#ifdef USE_DIFFUSE_ROUGHNESS
	uniform float diffuseRoughness;
	#ifdef USE_DIFFUSE_ROUGHNESSMAP
		uniform sampler2D diffuseRoughnessMap;
	#endif
#endif
#ifdef USE_DISPERSION
	uniform float dispersion;
#endif
#ifdef USE_RETROREFLECTION
	uniform float retroreflectivity;
#endif
#ifdef USE_IRIDESCENCE
	uniform float iridescence;
	uniform float iridescenceIOR;
	uniform float iridescenceThicknessMinimum;
	uniform float iridescenceThicknessMaximum;
#endif
#ifdef USE_SHEEN
	uniform vec3 sheenColor;
	uniform float sheenRoughness;
	#ifdef USE_SHEEN_COLORMAP
		uniform sampler2D sheenColorMap;
	#endif
	#ifdef USE_SHEEN_ROUGHNESSMAP
		uniform sampler2D sheenRoughnessMap;
	#endif
#endif
#ifdef USE_ANISOTROPY
	uniform vec2 anisotropyVector;
	#ifdef USE_ANISOTROPYMAP
		uniform sampler2D anisotropyMap;
	#endif
#endif
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <iridescence_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_physical_pars_fragment>
#include <transmission_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <clearcoat_pars_fragment>
#include <iridescence_pars_fragment>
#include <roughnessmap_pars_fragment>
#include <metalnessmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <roughnessmap_fragment>
	#include <metalnessmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <clearcoat_normal_fragment_begin>
	#include <clearcoat_normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_physical_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 totalDiffuse = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse;
	vec3 totalSpecular = reflectedLight.directSpecular + reflectedLight.indirectSpecular;
	#include <transmission_fragment>
	vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;
	#ifdef USE_SHEEN
 
		outgoingLight = outgoingLight + sheenSpecularDirect + sheenSpecularIndirect;
 
 	#endif
	#ifdef USE_CLEARCOAT
		float dotNVcc = saturate( dot( geometryClearcoatNormal, geometryViewDir ) );
		vec3 Fcc = F_Schlick( material.clearcoatF0, material.clearcoatF90, dotNVcc );
		outgoingLight = outgoingLight * ( 1.0 - material.clearcoat * Fcc ) + ( clearcoatSpecularDirect + clearcoatSpecularIndirect ) * material.clearcoat;
	#endif
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,tp=`#define TOON
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,ep=`#define TOON
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <gradientmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_toon_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_toon_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,np=`uniform float size;
uniform float scale;
#include <common>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
#ifdef USE_POINTS_UV
	varying vec2 vUv;
	uniform mat3 uvTransform;
#endif
void main() {
	#ifdef USE_POINTS_UV
		vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	#endif
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	gl_PointSize = size;
	#ifdef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) gl_PointSize *= ( scale / - mvPosition.z );
	#endif
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <fog_vertex>
}`,ip=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <color_pars_fragment>
#include <map_particle_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_particle_fragment>
	#include <color_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,sp=`#include <common>
#include <batching_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <shadowmap_pars_vertex>
void main() {
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,rp=`uniform vec3 color;
uniform float opacity;
#include <common>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <logdepthbuf_pars_fragment>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
void main() {
	#include <logdepthbuf_fragment>
	gl_FragColor = vec4( color, opacity * ( 1.0 - getShadowMask() ) );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,ap=`uniform float rotation;
uniform vec2 center;
#include <common>
#include <uv_pars_vertex>
#include <fog_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	vec4 mvPosition = modelViewMatrix[ 3 ];
	vec2 scale = vec2( length( modelMatrix[ 0 ].xyz ), length( modelMatrix[ 1 ].xyz ) );
	#ifndef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) scale *= - mvPosition.z;
	#endif
	vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;
	vec2 rotatedPosition;
	rotatedPosition.x = cos( rotation ) * alignedPosition.x - sin( rotation ) * alignedPosition.y;
	rotatedPosition.y = sin( rotation ) * alignedPosition.x + cos( rotation ) * alignedPosition.y;
	mvPosition.xy += rotatedPosition;
	gl_Position = projectionMatrix * mvPosition;
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,op=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`,Qt={alphahash_fragment:Ru,alphahash_pars_fragment:Iu,alphamap_fragment:Cu,alphamap_pars_fragment:Uu,alphatest_fragment:Fu,alphatest_pars_fragment:Lu,aomap_fragment:Nu,aomap_pars_fragment:Du,batching_pars_vertex:Pu,batching_vertex:Bu,begin_vertex:Ou,beginnormal_vertex:ku,bsdfs:Gu,iridescence_fragment:Vu,bumpmap_pars_fragment:zu,clipping_planes_fragment:Wu,clipping_planes_pars_fragment:Hu,clipping_planes_pars_vertex:Yu,clipping_planes_vertex:Xu,color_fragment:Zu,color_pars_fragment:qu,color_pars_vertex:Ju,color_vertex:Ku,common:Qu,defaultnormal_vertex:ju,displacementmap_pars_vertex:$u,displacementmap_vertex:td,emissivemap_fragment:ed,emissivemap_pars_fragment:nd,colorspace_fragment:id,colorspace_pars_fragment:sd,envmap_fragment:rd,envmap_common_pars_fragment:ad,envmap_pars_fragment:od,envmap_pars_vertex:Ad,envmap_physical_pars_fragment:yd,envmap_vertex:ld,fog_vertex:cd,fog_pars_vertex:hd,fog_fragment:ud,fog_pars_fragment:dd,gradientmap_pars_fragment:fd,lightmap_pars_fragment:pd,lights_lambert_fragment:md,lights_lambert_pars_fragment:gd,lights_pars_begin:xd,lights_toon_fragment:Sd,lights_toon_pars_fragment:vd,lights_phong_fragment:Md,lights_phong_pars_fragment:_d,lights_physical_fragment:bd,lights_physical_pars_fragment:Ed,lights_fragment_begin:Td,lights_fragment_maps:wd,lights_fragment_end:Rd,lightprobes_pars_fragment:Id,logdepthbuf_fragment:Cd,logdepthbuf_pars_fragment:Ud,logdepthbuf_pars_vertex:Fd,logdepthbuf_vertex:Ld,map_fragment:Nd,map_pars_fragment:Dd,map_particle_fragment:Pd,map_particle_pars_fragment:Bd,metalnessmap_fragment:Od,metalnessmap_pars_fragment:kd,morphinstance_vertex:Gd,morphcolor_vertex:Vd,morphnormal_vertex:zd,morphtarget_pars_vertex:Wd,morphtarget_vertex:Hd,normal_fragment_begin:Yd,normal_fragment_maps:Xd,normal_pars_fragment:Zd,normal_pars_vertex:qd,normal_vertex:Jd,normalmap_pars_fragment:Kd,clearcoat_normal_fragment_begin:Qd,clearcoat_normal_fragment_maps:jd,clearcoat_pars_fragment:$d,iridescence_pars_fragment:tf,opaque_fragment:ef,packing:nf,premultiplied_alpha_fragment:sf,project_vertex:rf,dithering_fragment:af,dithering_pars_fragment:of,roughnessmap_fragment:Af,roughnessmap_pars_fragment:lf,shadowmap_pars_fragment:cf,shadowmap_pars_vertex:hf,shadowmap_vertex:uf,shadowmask_pars_fragment:df,skinbase_vertex:ff,skinning_pars_vertex:pf,skinning_vertex:mf,skinnormal_vertex:gf,specularmap_fragment:xf,specularmap_pars_fragment:yf,tonemapping_fragment:Sf,tonemapping_pars_fragment:vf,transmission_fragment:Mf,transmission_pars_fragment:_f,uv_pars_fragment:bf,uv_pars_vertex:Ef,uv_vertex:Tf,worldpos_vertex:wf,background_vert:Rf,background_frag:If,backgroundCube_vert:Cf,backgroundCube_frag:Uf,cube_vert:Ff,cube_frag:Lf,depth_vert:Nf,depth_frag:Df,distance_vert:Pf,distance_frag:Bf,equirect_vert:Of,equirect_frag:kf,linedashed_vert:Gf,linedashed_frag:Vf,meshbasic_vert:zf,meshbasic_frag:Wf,meshlambert_vert:Hf,meshlambert_frag:Yf,meshmatcap_vert:Xf,meshmatcap_frag:Zf,meshnormal_vert:qf,meshnormal_frag:Jf,meshphong_vert:Kf,meshphong_frag:Qf,meshphysical_vert:jf,meshphysical_frag:$f,meshtoon_vert:tp,meshtoon_frag:ep,points_vert:np,points_frag:ip,shadow_vert:sp,shadow_frag:rp,sprite_vert:ap,sprite_frag:op},vt={common:{diffuse:{value:new jt(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new Yt},alphaMap:{value:null},alphaMapTransform:{value:new Yt},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new Yt}},envmap:{envMap:{value:null},envMapRotation:{value:new Yt},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98},dfgLUT:{value:null}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new Yt}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new Yt}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new Yt},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new Yt},normalScale:{value:new yt(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new Yt},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new Yt}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new Yt}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new Yt}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new jt(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},sunLights:{value:[],properties:{direction:{},color:{}}},sunLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},sunShadowMatrix:{value:[]},sunShadowCascade:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null},probesSH:{value:[]},probesMin:{value:[]},probesMax:{value:[]},probesResolution:{value:[]}},points:{diffuse:{value:new jt(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new Yt},alphaTest:{value:0},uvTransform:{value:new Yt}},sprite:{diffuse:{value:new jt(16777215)},opacity:{value:1},center:{value:new yt(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new Yt},alphaMap:{value:null},alphaMapTransform:{value:new Yt},alphaTest:{value:0}}},In={basic:{uniforms:Pe([vt.common,vt.specularmap,vt.envmap,vt.aomap,vt.lightmap,vt.fog]),vertexShader:Qt.meshbasic_vert,fragmentShader:Qt.meshbasic_frag},lambert:{uniforms:Pe([vt.common,vt.specularmap,vt.envmap,vt.aomap,vt.lightmap,vt.emissivemap,vt.bumpmap,vt.normalmap,vt.displacementmap,vt.fog,vt.lights,{emissive:{value:new jt(0)},envMapIntensity:{value:1}}]),vertexShader:Qt.meshlambert_vert,fragmentShader:Qt.meshlambert_frag},phong:{uniforms:Pe([vt.common,vt.specularmap,vt.envmap,vt.aomap,vt.lightmap,vt.emissivemap,vt.bumpmap,vt.normalmap,vt.displacementmap,vt.fog,vt.lights,{emissive:{value:new jt(0)},specular:{value:new jt(1118481)},shininess:{value:30},envMapIntensity:{value:1}}]),vertexShader:Qt.meshphong_vert,fragmentShader:Qt.meshphong_frag},standard:{uniforms:Pe([vt.common,vt.envmap,vt.aomap,vt.lightmap,vt.emissivemap,vt.bumpmap,vt.normalmap,vt.displacementmap,vt.roughnessmap,vt.metalnessmap,vt.fog,vt.lights,{emissive:{value:new jt(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:Qt.meshphysical_vert,fragmentShader:Qt.meshphysical_frag},toon:{uniforms:Pe([vt.common,vt.aomap,vt.lightmap,vt.emissivemap,vt.bumpmap,vt.normalmap,vt.displacementmap,vt.gradientmap,vt.fog,vt.lights,{emissive:{value:new jt(0)}}]),vertexShader:Qt.meshtoon_vert,fragmentShader:Qt.meshtoon_frag},matcap:{uniforms:Pe([vt.common,vt.bumpmap,vt.normalmap,vt.displacementmap,vt.fog,{matcap:{value:null}}]),vertexShader:Qt.meshmatcap_vert,fragmentShader:Qt.meshmatcap_frag},points:{uniforms:Pe([vt.points,vt.fog]),vertexShader:Qt.points_vert,fragmentShader:Qt.points_frag},dashed:{uniforms:Pe([vt.common,vt.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:Qt.linedashed_vert,fragmentShader:Qt.linedashed_frag},depth:{uniforms:Pe([vt.common,vt.displacementmap]),vertexShader:Qt.depth_vert,fragmentShader:Qt.depth_frag},normal:{uniforms:Pe([vt.common,vt.bumpmap,vt.normalmap,vt.displacementmap,{opacity:{value:1}}]),vertexShader:Qt.meshnormal_vert,fragmentShader:Qt.meshnormal_frag},sprite:{uniforms:Pe([vt.sprite,vt.fog]),vertexShader:Qt.sprite_vert,fragmentShader:Qt.sprite_frag},background:{uniforms:{uvTransform:{value:new Yt},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:Qt.background_vert,fragmentShader:Qt.background_frag},backgroundCube:{uniforms:{envMap:{value:null},backgroundBlurriness:{value:0},backgroundIntensity:{value:1},backgroundRotation:{value:new Yt}},vertexShader:Qt.backgroundCube_vert,fragmentShader:Qt.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:Qt.cube_vert,fragmentShader:Qt.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:Qt.equirect_vert,fragmentShader:Qt.equirect_frag},distance:{uniforms:Pe([vt.common,vt.displacementmap,{referencePosition:{value:new N},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:Qt.distance_vert,fragmentShader:Qt.distance_frag},shadow:{uniforms:Pe([vt.lights,vt.fog,{color:{value:new jt(0)},opacity:{value:1}}]),vertexShader:Qt.shadow_vert,fragmentShader:Qt.shadow_frag}};In.physical={uniforms:Pe([In.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new Yt},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new Yt},clearcoatNormalScale:{value:new yt(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new Yt},diffuseRoughness:{value:0},diffuseRoughnessMap:{value:null},diffuseRoughnessMapTransform:{value:new Yt},dispersion:{value:0},retroreflectivity:{value:0},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new Yt},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new Yt},sheen:{value:0},sheenColor:{value:new jt(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new Yt},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new Yt},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new Yt},transmissionSamplerSize:{value:new yt},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new Yt},attenuationDistance:{value:0},attenuationColor:{value:new jt(0)},specularColor:{value:new jt(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new Yt},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new Yt},anisotropyVector:{value:new yt},anisotropyMap:{value:null},anisotropyMapTransform:{value:new Yt}}]),vertexShader:Qt.meshphysical_vert,fragmentShader:Qt.meshphysical_frag};var eo={r:0,b:0,g:0},Ap=new ce,Bc=new Yt;Bc.set(-1,0,0,0,1,0,0,0,1);function lp(i,t,e,n,s,r){let a=new jt(0),o=s===!0?0:1,A,l,c=null,u=0,h=null;function d(M){let E=M.isScene===!0?M.background:null;if(E&&E.isTexture){let v=M.backgroundBlurriness>0;E=t.get(E,v)}return E}function m(M){let E=!1,v=d(M);v===null?f(a,o):v&&v.isColor&&(f(v,1),E=!0);let R=i.xr.getEnvironmentBlendMode();R==="additive"?e.buffers.color.setClear(0,0,0,1,r):R==="alpha-blend"&&e.buffers.color.setClear(0,0,0,0,r),(i.autoClear||E)&&(e.buffers.depth.setTest(!0),e.buffers.depth.setMask(!0),e.buffers.color.setMask(!0),i.clear(i.autoClearColor,i.autoClearDepth,i.autoClearStencil))}function S(M,E){let v=d(E);v&&v.isCubeTexture?(l===void 0&&(l=new xe(new Gn(1,1,1),new Qe({name:"BackgroundCubeMaterial",uniforms:Ei(In.backgroundCube.uniforms),vertexShader:In.backgroundCube.vertexShader,fragmentShader:In.backgroundCube.fragmentShader,side:We,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),l.geometry.deleteAttribute("normal"),l.geometry.deleteAttribute("uv"),l.onBeforeRender=function(R,T,g){this.matrixWorld.copyPosition(g.matrixWorld)},Object.defineProperty(l.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),n.update(l)),l.material.uniforms.envMap.value=v,l.material.uniforms.backgroundBlurriness.value=E.backgroundBlurriness,l.material.uniforms.backgroundIntensity.value=E.backgroundIntensity,l.material.uniforms.backgroundRotation.value.setFromMatrix4(Ap.makeRotationFromEuler(E.backgroundRotation)).transpose(),v.isRenderTargetTexture===!1&&l.material.uniforms.backgroundRotation.value.premultiply(Bc),l.material.toneMapped=ne.getTransfer(v.colorSpace)!==re,(c!==v||u!==v.version||h!==i.toneMapping)&&(l.material.needsUpdate=!0,c=v,u=v.version,h=i.toneMapping),l.layers.enableAll(),M.unshift(l,l.geometry,l.material,0,0,null)):v&&v.isTexture&&(A===void 0&&(A=new xe(new An(2,2),new Qe({name:"BackgroundMaterial",uniforms:Ei(In.background.uniforms),vertexShader:In.background.vertexShader,fragmentShader:In.background.fragmentShader,side:ni,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),A.geometry.deleteAttribute("normal"),Object.defineProperty(A.material,"map",{get:function(){return this.uniforms.t2D.value}}),n.update(A)),A.material.uniforms.t2D.value=v,A.material.uniforms.backgroundIntensity.value=E.backgroundIntensity,A.material.toneMapped=ne.getTransfer(v.colorSpace)!==re,v.matrixAutoUpdate===!0&&v.updateMatrix(),A.material.uniforms.uvTransform.value.copy(v.matrix),(c!==v||u!==v.version||h!==i.toneMapping)&&(A.material.needsUpdate=!0,c=v,u=v.version,h=i.toneMapping),A.layers.enableAll(),M.unshift(A,A.geometry,A.material,0,0,null))}function f(M,E){M.getRGB(eo,pA(i)),e.buffers.color.setClear(eo.r,eo.g,eo.b,E,r)}function p(){l!==void 0&&(l.geometry.dispose(),l.material.dispose(),l=void 0),A!==void 0&&(A.geometry.dispose(),A.material.dispose(),A=void 0)}return{getClearColor:function(){return a},setClearColor:function(M,E=1){a.set(M),o=E,f(a,o)},getClearAlpha:function(){return o},setClearAlpha:function(M){o=M,f(a,o)},render:m,addToRenderList:S,dispose:p}}function cp(i,t){let e=i.getParameter(i.MAX_VERTEX_ATTRIBS),n={},s=h(null),r=s,a=!1;function o(U,O,z,I,G){let q=!1,V=u(U,I,z,O);r!==V&&(r=V,l(r.object)),q=d(U,I,z,G),q&&m(U,I,z,G),G!==null&&t.update(G,i.ELEMENT_ARRAY_BUFFER),(q||a)&&(a=!1,v(U,O,z,I),G!==null&&i.bindBuffer(i.ELEMENT_ARRAY_BUFFER,t.get(G).buffer))}function A(){return i.createVertexArray()}function l(U){return i.bindVertexArray(U)}function c(U){return i.deleteVertexArray(U)}function u(U,O,z,I){let G=I.wireframe===!0,q=n[O.id];q===void 0&&(q={},n[O.id]=q);let V=U.isInstancedMesh===!0?U.id:0,nt=q[V];nt===void 0&&(nt={},q[V]=nt);let H=nt[z.id];H===void 0&&(H={},nt[z.id]=H);let tt=H[G];return tt===void 0&&(tt=h(A()),H[G]=tt),tt}function h(U){let O=[],z=[],I=[];for(let G=0;G<e;G++)O[G]=0,z[G]=0,I[G]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:O,enabledAttributes:z,attributeDivisors:I,object:U,attributes:{},index:null}}function d(U,O,z,I){let G=r.attributes,q=O.attributes,V=0,nt=z.getAttributes();for(let H in nt)if(nt[H].location>=0){let et=G[H],Et=q[H];if(Et===void 0&&(H==="instanceMatrix"&&U.instanceMatrix&&(Et=U.instanceMatrix),H==="instanceColor"&&U.instanceColor&&(Et=U.instanceColor)),et===void 0||et.attribute!==Et||Et&&et.data!==Et.data)return!0;V++}return r.attributesNum!==V||r.index!==I}function m(U,O,z,I){let G={},q=O.attributes,V=0,nt=z.getAttributes();for(let H in nt)if(nt[H].location>=0){let et=q[H];et===void 0&&(H==="instanceMatrix"&&U.instanceMatrix&&(et=U.instanceMatrix),H==="instanceColor"&&U.instanceColor&&(et=U.instanceColor));let Et={};Et.attribute=et,et&&et.data&&(Et.data=et.data),G[H]=Et,V++}r.attributes=G,r.attributesNum=V,r.index=I}function S(){let U=r.newAttributes;for(let O=0,z=U.length;O<z;O++)U[O]=0}function f(U){p(U,0)}function p(U,O){let z=r.newAttributes,I=r.enabledAttributes,G=r.attributeDivisors;z[U]=1,I[U]===0&&(i.enableVertexAttribArray(U),I[U]=1),G[U]!==O&&(i.vertexAttribDivisor(U,O),G[U]=O)}function M(){let U=r.newAttributes,O=r.enabledAttributes;for(let z=0,I=O.length;z<I;z++)O[z]!==U[z]&&(i.disableVertexAttribArray(z),O[z]=0)}function E(U,O,z,I,G,q,V){V===!0?i.vertexAttribIPointer(U,O,z,G,q):i.vertexAttribPointer(U,O,z,I,G,q)}function v(U,O,z,I){S();let G=I.attributes,q=z.getAttributes(),V=O.defaultAttributeValues;for(let nt in q){let H=q[nt];if(H.location>=0){let tt=G[nt];if(tt===void 0&&(nt==="instanceMatrix"&&U.instanceMatrix&&(tt=U.instanceMatrix),nt==="instanceColor"&&U.instanceColor&&(tt=U.instanceColor)),tt!==void 0){let et=tt.normalized,Et=tt.itemSize,Lt=t.get(tt);if(Lt===void 0)continue;let Y=Lt.buffer,ht=Lt.type,bt=Lt.bytesPerElement,Nt=ht===i.INT||ht===i.UNSIGNED_INT||tt.gpuType===ga;if(tt.isInterleavedBufferAttribute){let gt=tt.data,Dt=gt.isInterleavedBuffer===!0?gt.stride:gt.itemSize,ae=tt.offset;if(gt.isInstancedInterleavedBuffer||gt.isInstancedBufferAttribute){for(let Bt=0;Bt<H.locationSize;Bt++)p(H.location+Bt,gt.meshPerAttribute);U.isInstancedMesh!==!0&&I._maxInstanceCount===void 0&&(I._maxInstanceCount=gt.meshPerAttribute*gt.count)}else for(let Bt=0;Bt<H.locationSize;Bt++)f(H.location+Bt);i.bindBuffer(i.ARRAY_BUFFER,Y);for(let Bt=0;Bt<H.locationSize;Bt++)E(H.location+Bt,Et/H.locationSize,ht,et,Dt*bt,(ae+Et/H.locationSize*Bt)*bt,Nt)}else{if(tt.isInstancedBufferAttribute){for(let gt=0;gt<H.locationSize;gt++)p(H.location+gt,tt.meshPerAttribute);U.isInstancedMesh!==!0&&I._maxInstanceCount===void 0&&(I._maxInstanceCount=tt.meshPerAttribute*tt.count)}else for(let gt=0;gt<H.locationSize;gt++)f(H.location+gt);i.bindBuffer(i.ARRAY_BUFFER,Y);for(let gt=0;gt<H.locationSize;gt++)E(H.location+gt,Et/H.locationSize,ht,et,Et*bt,Et/H.locationSize*gt*bt,Nt)}}else if(V!==void 0){let et=V[nt];if(et!==void 0)switch(et.length){case 2:i.vertexAttrib2fv(H.location,et);break;case 3:i.vertexAttrib3fv(H.location,et);break;case 4:i.vertexAttrib4fv(H.location,et);break;default:i.vertexAttrib1fv(H.location,et)}}}}M()}function R(){D();for(let U in n){let O=n[U];for(let z in O){let I=O[z];for(let G in I){let q=I[G];for(let V in q)c(q[V].object),delete q[V];delete I[G]}}delete n[U]}}function T(U){if(n[U.id]===void 0)return;let O=n[U.id];for(let z in O){let I=O[z];for(let G in I){let q=I[G];for(let V in q)c(q[V].object),delete q[V];delete I[G]}}delete n[U.id]}function g(U){for(let O in n){let z=n[O];for(let I in z){let G=z[I];if(G[U.id]===void 0)continue;let q=G[U.id];for(let V in q)c(q[V].object),delete q[V];delete G[U.id]}}}function _(U){for(let O in n){let z=n[O],I=U.isInstancedMesh===!0?U.id:0,G=z[I];if(G!==void 0){for(let q in G){let V=G[q];for(let nt in V)c(V[nt].object),delete V[nt];delete G[q]}delete z[I],Object.keys(z).length===0&&delete n[O]}}}function D(){w(),a=!0,r!==s&&(r=s,l(r.object))}function w(){s.geometry=null,s.program=null,s.wireframe=!1}return{setup:o,reset:D,resetDefaultState:w,dispose:R,releaseStatesOfGeometry:T,releaseStatesOfObject:_,releaseStatesOfProgram:g,initAttributes:S,enableAttribute:f,disableUnusedAttributes:M}}function hp(i,t,e){let n;function s(A){n=A}function r(A,l){i.drawArrays(n,A,l),e.update(l,n,1)}function a(A,l,c){c!==0&&(i.drawArraysInstanced(n,A,l,c),e.update(l,n,c))}function o(A,l,c){if(c===0)return;t.get("WEBGL_multi_draw").multiDrawArraysWEBGL(n,A,0,l,0,c);let h=0;for(let d=0;d<c;d++)h+=l[d];e.update(h,n,1)}this.setMode=s,this.render=r,this.renderInstances=a,this.renderMultiDraw=o}function up(i,t,e,n){let s;function r(){if(s!==void 0)return s;if(t.has("EXT_texture_filter_anisotropic")===!0){let g=t.get("EXT_texture_filter_anisotropic");s=i.getParameter(g.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else s=0;return s}function a(g){return!(g!==en&&n.convert(g)!==i.getParameter(i.IMPLEMENTATION_COLOR_READ_FORMAT))}function o(g){let _=g===yn&&(t.has("EXT_color_buffer_half_float")||t.has("EXT_color_buffer_float"));return!(g!==He&&g!==cn&&!_&&n.convert(g)!==i.getParameter(i.IMPLEMENTATION_COLOR_READ_TYPE))}function A(g){if(g==="highp"){if(i.getShaderPrecisionFormat(i.VERTEX_SHADER,i.HIGH_FLOAT).precision>0&&i.getShaderPrecisionFormat(i.FRAGMENT_SHADER,i.HIGH_FLOAT).precision>0)return"highp";g="mediump"}return g==="mediump"&&i.getShaderPrecisionFormat(i.VERTEX_SHADER,i.MEDIUM_FLOAT).precision>0&&i.getShaderPrecisionFormat(i.FRAGMENT_SHADER,i.MEDIUM_FLOAT).precision>0?"mediump":"lowp"}let l=e.precision!==void 0?e.precision:"highp",c=A(l);c!==l&&(Vt("WebGLRenderer:",l,"not supported, using",c,"instead."),l=c);let u=e.reversedDepthBuffer===!0&&t.has("EXT_clip_control"),h=e.logarithmicDepthBuffer===!0&&u===!1;e.reversedDepthBuffer===!0&&u===!1&&Vt("WebGLRenderer: Unable to use reversed depth buffer due to missing EXT_clip_control extension. Fallback to default depth buffer."),e.logarithmicDepthBuffer===!0&&u===!0&&Vt("WebGLRenderer: Logarithmic depth buffer is ignored when reversed depth buffer is enabled.");let d=i.getParameter(i.MAX_TEXTURE_IMAGE_UNITS),m=i.getParameter(i.MAX_VERTEX_TEXTURE_IMAGE_UNITS),S=i.getParameter(i.MAX_TEXTURE_SIZE),f=i.getParameter(i.MAX_CUBE_MAP_TEXTURE_SIZE),p=i.getParameter(i.MAX_VERTEX_ATTRIBS),M=i.getParameter(i.MAX_VERTEX_UNIFORM_VECTORS),E=i.getParameter(i.MAX_VARYING_VECTORS),v=i.getParameter(i.MAX_FRAGMENT_UNIFORM_VECTORS),R=i.getParameter(i.MAX_SAMPLES),T=i.getParameter(i.SAMPLES);return{isWebGL2:!0,getMaxAnisotropy:r,getMaxPrecision:A,textureFormatReadable:a,textureTypeReadable:o,precision:l,logarithmicDepthBuffer:h,reversedDepthBuffer:u,maxTextures:d,maxVertexTextures:m,maxTextureSize:S,maxCubemapSize:f,maxAttributes:p,maxVertexUniforms:M,maxVaryings:E,maxFragmentUniforms:v,maxSamples:R,samples:T}}function dp(i){let t=this,e=null,n=0,s=!1,r=!1,a=new pn,o=new Yt,A={value:null,needsUpdate:!1};this.uniform=A,this.numPlanes=0,this.numIntersection=0,this.init=function(u,h){let d=u.length!==0||h||n!==0||s;return s=h,n=u.length,d},this.beginShadows=function(){r=!0,c(null)},this.endShadows=function(){r=!1},this.setGlobalState=function(u,h){e=c(u,h,0)},this.setState=function(u,h,d){let m=u.clippingPlanes,S=u.clipIntersection,f=u.clipShadows,p=i.get(u);if(!s||m===null||m.length===0||r&&!f)r?c(null):l();else{let M=r?0:n,E=M*4,v=p.clippingState||null;A.value=v,v=c(m,h,E,d);for(let R=0;R!==E;++R)v[R]=e[R];p.clippingState=v,this.numIntersection=S?this.numPlanes:0,this.numPlanes+=M}};function l(){A.value!==e&&(A.value=e,A.needsUpdate=n>0),t.numPlanes=n,t.numIntersection=0}function c(u,h,d,m){let S=u!==null?u.length:0,f=null;if(S!==0){if(f=A.value,m!==!0||f===null){let p=d+S*4,M=h.matrixWorldInverse;o.getNormalMatrix(M),(f===null||f.length<p)&&(f=new Float32Array(p));for(let E=0,v=d;E!==S;++E,v+=4)a.copy(u[E]).applyMatrix4(M,o),a.normal.toArray(f,v),f[v+3]=a.constant}A.value=f,A.needsUpdate=!0}return t.numPlanes=S,t.numIntersection=0,f}}var er=class extends ze{constructor(t=1,e={}){super(t,t,e),this.isWebGLCubeRenderTarget=!0;let n={width:t,height:t,depth:1},s=[n,n,n,n,n,n];this.texture=new Us(s),this._setTextureOptions(e),this.texture.isRenderTargetTexture=!0}fromEquirectangularTexture(t,e){this.texture.type=e.type,this.texture.colorSpace=e.colorSpace,this.texture.generateMipmaps=e.generateMipmaps,this.texture.minFilter=e.minFilter,this.texture.magFilter=e.magFilter;let n={uniforms:{tEquirect:{value:null}},vertexShader:`

				varying vec3 vWorldDirection;

				vec3 transformDirection( in vec3 dir, in mat4 matrix ) {

					return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );

				}

				void main() {

					vWorldDirection = transformDirection( position, modelMatrix );

					#include <begin_vertex>
					#include <project_vertex>

				}
			`,fragmentShader:`

				uniform sampler2D tEquirect;

				varying vec3 vWorldDirection;

				#include <common>

				void main() {

					vec3 direction = normalize( vWorldDirection );

					vec2 sampleUV = equirectUv( direction );

					gl_FragColor = texture2D( tEquirect, sampleUV );

				}
			`},s=new Gn(5,5,5),r=new Qe({name:"CubemapFromEquirect",uniforms:Ei(n.uniforms),vertexShader:n.vertexShader,fragmentShader:n.fragmentShader,side:We,blending:vi});r.uniforms.tEquirect.value=e;let a=new xe(s,r),o=e.minFilter;return e.minFilter===$e&&(e.minFilter=Ie),new ji(1,10,this).update(t,a),e.minFilter=o,a.geometry.dispose(),a.material.dispose(),this}clear(t,e=!0,n=!0,s=!0){let r=t.getRenderTarget();for(let a=0;a<6;a++)t.setRenderTarget(this,a),t.clear(e,n,s);t.setRenderTarget(r)}},pc=256,fp=3,pp=20,Oc=256,kc=16,mp=3,gp=new N,xp=new jt,as=class i{constructor(t){this._renderer=t,this._cubeSize=0,this._sourceTarget=null,this._cubeCamera=new ji(1,10,null),this._boxMesh=new xe(new Gn(5,5,5),null),this._cubemapMaterial=null,this._equirectMaterial=null,this._blurMaterial=null,this._ggxMaterial=null,this._integrationMaterial=null}fromScene(t,e=0,n=.1,s=100,r={}){let{size:a=256,position:o=gp}=r,A=this._renderer;this._setSize(a);let l=this._allocateTarget(),c=this._getSourceTarget(!0);e>0&&(c.texture.mipmapsAutoUpdate=!1);let u=A.autoClear,h=A.autoClearColor,d=A.autoClearDepth,m=A.autoClearStencil,S=t.background;A.autoClear=!0,A.autoClearColor=!0,A.autoClearDepth=!0,A.autoClearStencil=!0,S===null&&(t.background=A.getClearColor(xp));let f=new ji(n,s,c);return f.position.copy(o),f.update(A,t),A.autoClear=u,A.autoClearColor=h,A.autoClearDepth=d,A.autoClearStencil=m,t.background=S,e>0&&(c.texture.mipmapsAutoUpdate=!0,this._blur(l,e)),this._applyPMREM(l),l}fromEquirectangular(t,e=null){return this._fromTexture(t,e)}fromCubemap(t,e=null){return this._fromTexture(t,e)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=xc(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=gc(),this._compileMaterial(this._equirectMaterial))}dispose(){this._sourceTarget!==null&&this._sourceTarget.dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose(),this._blurMaterial!==null&&this._blurMaterial.dispose(),this._ggxMaterial!==null&&this._ggxMaterial.dispose(),this._integrationMaterial!==null&&this._integrationMaterial.dispose(),this._boxMesh.geometry.dispose()}static lodToRoughness(t,e){return e>0?1-Math.sqrt(1-t/e):0}_setSize(t){this._cubeSize=Math.max(pc,ac(t))}_fromTexture(t,e){t.mapping===_i||t.mapping===ns?this._setSize(t.image.length===0?pc:t.image[0].width||t.image[0].image.width):this._setSize(t.image.width/4);let n=e||this._allocateTarget();return this._textureToCubemap(t),this._applyPMREM(n),n}_allocateTarget(){let t=this._cubeSize,e=mc(t,!1,!1),n=Math.log2(t)-fp;for(let s=0;s<=n;s++)e.texture.mipmaps.push({width:t>>s,height:t>>s});return e.texture.name="PMREM",e.texture.isPMREMTexture=!0,e}_getSourceTarget(t=!1){let e=this._cubeSize,n=this._sourceTarget;return(n===null||n.width!==e||t&&n.depthBuffer===!1)&&(n!==null&&n.dispose(),this._sourceTarget=mc(e,!0,t)),this._sourceTarget}_compileMaterial(t){this._boxMesh.material=t,this._renderer.compile(this._boxMesh,this._cubeCamera.children[0])}_renderCube(t,e,n){let s=this._boxMesh,r=this._cubeCamera;s.material=n,r.renderTarget=t,r.activeMipmapLevel=e;let a=t.width>>e;t.viewport.set(0,0,a,a),r.update(this._renderer,s),t.viewport.set(0,0,t.width,t.height)}_textureToCubemap(t){let e;t.mapping===_i||t.mapping===ns?(this._cubemapMaterial===null&&(this._cubemapMaterial=xc()),e=this._cubemapMaterial,e.uniforms.flipEnvMap.value=t.isRenderTargetTexture===!1?-1:1):(this._equirectMaterial===null&&(this._equirectMaterial=gc()),e=this._equirectMaterial),e.uniforms.envMap.value=t,this._renderCube(this._getSourceTarget(),0,e)}_applyPMREM(t){this._ggxMaterial===null&&(this._ggxMaterial=yp(),this._integrationMaterial=Sp());let e=this._cubeSize,n=t.texture.mipmaps.length-1,s=this._ggxMaterial.uniforms;s.envMap.value=this._sourceTarget.texture;let r=this._integrationMaterial.uniforms;r.envMap.value=this._sourceTarget.texture,r.sourceLod.value=Math.log2(e/kc);for(let a=0;a<=n;a++){let o=i.lodToRoughness(a,n);if(a>n-mp)r.roughness.value=o,this._renderCube(t,a,this._integrationMaterial);else{let A=o>0?Math.log2(e)+.5*Math.log2(6/(Oc*Math.pow(o,4)))+.5:0;s.roughness.value=o,s.lodBias.value=A,this._renderCube(t,a,this._ggxMaterial)}}}_blur(t,e){this._blurMaterial===null&&(this._blurMaterial=vp());let n=this._blurMaterial,s=n.uniforms,r=this._sourceTarget;s.sigma.value=Math.min(e,Math.PI)/Math.SQRT2,s.envMap.value=r.texture,this._renderCube(t,0,n),s.envMap.value=t.texture,this._renderCube(r,0,n)}};function mc(i,t,e){return new er(i,{minFilter:$e,generateMipmaps:t,type:yn,colorSpace:_s,depthBuffer:e})}function nr(i,t,e){return new Qe({name:i,uniforms:t,vertexShader:Qt.cube_vert,fragmentShader:e,side:We,blending:vi,depthTest:!1,depthWrite:!1})}function yp(){return nr("PMREMGGXConvolution",{envMap:{value:null},roughness:{value:0},lodBias:{value:0}},`

		#define GGX_SAMPLES ${Oc}u

		varying vec3 vWorldDirection;

		uniform samplerCube envMap;
		uniform float roughness;
		uniform float lodBias;

		#include <common>

		// Van der Corput radical inverse
		float radicalInverse_VdC( uint bits ) {

			bits = ( bits << 16u ) | ( bits >> 16u );
			bits = ( ( bits & 0x55555555u ) << 1u ) | ( ( bits & 0xAAAAAAAAu ) >> 1u );
			bits = ( ( bits & 0x33333333u ) << 2u ) | ( ( bits & 0xCCCCCCCCu ) >> 2u );
			bits = ( ( bits & 0x0F0F0F0Fu ) << 4u ) | ( ( bits & 0xF0F0F0F0u ) >> 4u );
			bits = ( ( bits & 0x00FF00FFu ) << 8u ) | ( ( bits & 0xFF00FF00u ) >> 8u );
			return float( bits ) * 2.3283064365386963e-10; // / 0x100000000

		}

		// Hammersley sequence
		vec2 hammersley( uint i, uint N ) {

			return vec2( float( i ) / float( N ), radicalInverse_VdC( i ) );

		}

		void main() {

			vec3 N = normalize( vWorldDirection );

			// For very low roughness, just sample the environment directly
			if ( roughness < 0.001 ) {

				gl_FragColor = vec4( textureLod( envMap, N, 0.0 ).rgb, 1.0 );
				return;

			}

			float alpha = roughness * roughness;
			float alpha2 = alpha * alpha;

			// Tangent space basis for VNDF sampling
			vec3 up = abs( N.z ) < 0.999 ? vec3( 0.0, 0.0, 1.0 ) : vec3( 1.0, 0.0, 0.0 );
			vec3 tangent = normalize( cross( up, N ) );
			vec3 bitangent = cross( N, tangent );

			vec3 prefilteredColor = vec3( 0.0 );
			float totalWeight = 0.0;

			for ( uint i = 0u; i < GGX_SAMPLES; i ++ ) {

				vec2 Xi = hammersley( i, GGX_SAMPLES );

				// With V = N, sample the reflected direction directly.
				float invQ = 1.0 / ( 1.0 - Xi.x + alpha2 * Xi.x );
				float NdotL = ( 1.0 - Xi.x - alpha2 * Xi.x ) * invQ;

				if ( NdotL > 0.0 ) {

					float phi = 2.0 * PI * Xi.y;
					float sinTheta = 2.0 * alpha * sqrt( Xi.x * ( 1.0 - Xi.x ) ) * invQ;
					vec3 L = N * NdotL + ( tangent * cos( phi ) + bitangent * sin( phi ) ) * sinTheta;

					// Match the source mip to the sample's solid angle. The terms
					// independent of the sample are precomputed in lodBias.
					float d = alpha2 * invQ;
					float lod = max( log2( d ) + lodBias, 0.0 );

					// Weight by NdotL for the split-sum approximation
					prefilteredColor += textureLod( envMap, L, lod ).rgb * NdotL;
					totalWeight += NdotL;

				}

			}

			gl_FragColor = vec4( prefilteredColor / totalWeight, 1.0 );

		}
	`)}function Sp(){return nr("PMREMGGXIntegration",{envMap:{value:null},roughness:{value:0},sourceLod:{value:0},sourceSize:{value:kc}},`

		varying vec3 vWorldDirection;

		uniform samplerCube envMap;
		uniform float roughness;
		uniform float sourceLod;
		uniform int sourceSize;

		void main() {

			vec3 N = normalize( vWorldDirection );

			float alpha = roughness * roughness;
			float alpha2 = alpha * alpha;

			float texelSize = 2.0 / float( sourceSize );

			vec3 prefilteredColor = vec3( 0.0 );
			float totalWeight = 0.0;

			// Pair opposite texels: only the one in N's hemisphere contributes.
			for ( int face = 0; face < 3; face ++ ) {

				for ( int y = 0; y < sourceSize; y ++ ) {

					for ( int x = 0; x < sourceSize; x ++ ) {

						vec2 uv = ( vec2( x, y ) + 0.5 ) * texelSize - 1.0;
						vec3 texelDirection = face == 0 ? vec3( 1.0, uv ) : ( face == 1 ? vec3( uv.x, 1.0, uv.y ) : vec3( uv, 1.0 ) );

						float invDistance = inversesqrt( 1.0 + dot( uv, uv ) );
						float NdotL = dot( N, texelDirection );
						texelDirection *= NdotL < 0.0 ? - 1.0 : 1.0;
						NdotL = abs( NdotL ) * invDistance;

						// With V = N, NdotH squared is ( 1 + NdotL ) / 2. Common factors
						// in the GGX distribution and texel solid angle cancel when normalized.
						float d = 1.0 + alpha2 + ( alpha2 - 1.0 ) * NdotL;
						float weight = NdotL * invDistance * invDistance * invDistance / ( d * d );

						prefilteredColor += textureLod( envMap, texelDirection, sourceLod ).rgb * weight;
						totalWeight += weight;

					}

				}

			}

			gl_FragColor = vec4( prefilteredColor / totalWeight, 1.0 );

		}
	`)}function vp(){return nr("PMREMSphericalGaussianBlur",{envMap:{value:null},sigma:{value:0}},`

		#define SAMPLES ${pp}
		#define GOLDEN_ANGLE 2.39996322973

		varying vec3 vWorldDirection;

		uniform samplerCube envMap;
		uniform float sigma;

		#include <common>

		void main() {

			vec3 outputDirection = normalize( vWorldDirection );

			vec3 up = abs( outputDirection.z ) < 0.999 ? vec3( 0.0, 0.0, 1.0 ) : vec3( 1.0, 0.0, 0.0 );
			vec3 tangent = normalize( cross( up, outputDirection ) );
			vec3 bitangent = cross( outputDirection, tangent );

			// Truncate the kernel at three standard deviations or at the antipode.
			float thetaMax = min( 3.0 * sigma, PI );
			float truncation = 1.0 - exp( - 0.5 * thetaMax * thetaMax / ( sigma * sigma ) );

			vec3 accumColor = vec3( 0.0 );
			float accumWeight = 0.0;

			for ( int i = 0; i < SAMPLES; i ++ ) {

				// Stratified inverse-CDF sampling of the Gaussian, placed on a golden-angle spiral.
				float stratum = ( float( i ) + 0.5 ) / float( SAMPLES );
				float theta = sigma * sqrt( - 2.0 * log( 1.0 - stratum * truncation ) );
				float phi = float( i ) * GOLDEN_ANGLE;

				vec3 offset = cos( phi ) * tangent + sin( phi ) * bitangent;
				vec3 sampleDirection = cos( theta ) * outputDirection + sin( theta ) * offset;

				// Correct the planar sample density to solid angle.
				float weight = sin( theta ) / theta;

				accumColor += weight * textureLod( envMap, sampleDirection, 0.0 ).rgb;
				accumWeight += weight;

			}

			gl_FragColor = vec4( accumColor / accumWeight, 1.0 );

		}
	`)}function gc(){return nr("PMREMEquirectangularToCubemap",{envMap:{value:null}},`

		varying vec3 vWorldDirection;

		uniform sampler2D envMap;

		#include <common>

		void main() {

			// Average four subpixel samples to preserve small, bright features.
			vec3 direction = normalize( vWorldDirection );
			vec3 dx = dFdx( direction ) * 0.25;
			vec3 dy = dFdy( direction ) * 0.25;

			vec3 color = textureLod( envMap, equirectUv( normalize( direction - dx - dy ) ), 0.0 ).rgb;
			color += textureLod( envMap, equirectUv( normalize( direction + dx - dy ) ), 0.0 ).rgb;
			color += textureLod( envMap, equirectUv( normalize( direction - dx + dy ) ), 0.0 ).rgb;
			color += textureLod( envMap, equirectUv( normalize( direction + dx + dy ) ), 0.0 ).rgb;
			gl_FragColor = vec4( color * 0.25, 1.0 );

		}
	`)}function xc(){return nr("PMREMCubemapToCubemap",{envMap:{value:null},flipEnvMap:{value:-1}},`

		varying vec3 vWorldDirection;

		uniform samplerCube envMap;
		uniform float flipEnvMap;

		void main() {

			gl_FragColor = vec4( textureCube( envMap, vec3( flipEnvMap * vWorldDirection.x, vWorldDirection.yz ) ).rgb, 1.0 );

		}
	`)}function Mp(i){let t=new WeakMap,e=new WeakMap,n=null;function s(h,d=!1){return h==null?null:d?a(h):r(h)}function r(h){if(h&&h.isTexture){let d=h.mapping;if(d===fa||d===pa)if(t.has(h)){let m=t.get(h).texture;return o(m,h.mapping)}else{let m=h.image;if(m&&m.height>0){let S=new er(m.height);return S.fromEquirectangularTexture(i,h),t.set(h,S),h.addEventListener("dispose",l),o(S.texture,h.mapping)}else return null}}return h}function a(h){if(h&&h.isTexture&&h.isPMREMTexture!==!0){let d=h.mapping,m=d===fa||d===pa,S=d===_i||d===ns;if(m||S){let f=e.get(h),p=f!==void 0?f.texture.pmremVersion:0;if(h.isRenderTargetTexture&&h.pmremVersion!==p)return n===null&&(n=new as(i)),f=m?n.fromEquirectangular(h,f):n.fromCubemap(h,f),f.texture.pmremVersion=h.pmremVersion,e.set(h,f),f.texture;if(f!==void 0)return f.texture;{let M=h.image;return m&&M&&M.height>0||S&&M&&A(M)?(n===null&&(n=new as(i)),f=m?n.fromEquirectangular(h):n.fromCubemap(h),f.texture.pmremVersion=h.pmremVersion,e.set(h,f),h.addEventListener("dispose",c),f.texture):null}}}return h}function o(h,d){return d===fa?h.mapping=_i:d===pa&&(h.mapping=ns),h}function A(h){let d=0,m=6;for(let S=0;S<m;S++)h[S]!==void 0&&d++;return d===m}function l(h){let d=h.target;d.removeEventListener("dispose",l);let m=t.get(d);m!==void 0&&(t.delete(d),m.dispose())}function c(h){let d=h.target;d.removeEventListener("dispose",c);let m=e.get(d);m!==void 0&&(e.delete(d),m.dispose())}function u(){t=new WeakMap,e=new WeakMap,n!==null&&(n.dispose(),n=null)}return{get:s,dispose:u}}function _p(i){let t={};function e(n){if(t[n]!==void 0)return t[n];let s=i.getExtension(n);return t[n]=s,s}return{has:function(n){return e(n)!==null},init:function(){e("EXT_color_buffer_float"),e("WEBGL_clip_cull_distance"),e("OES_texture_float_linear"),e("EXT_color_buffer_half_float"),e("WEBGL_multisampled_render_to_texture"),e("WEBGL_render_shared_exponent")},get:function(n){let s=e(n);return s===null&&ys("WebGLRenderer: "+n+" extension not supported."),s}}}function bp(i,t,e,n){let s={},r=new WeakMap,a=new FinalizationRegistry(m=>delete s[m]);function o(m){A(m.target)}function A(m){m.index!==null&&t.remove(m.index);for(let f in m.attributes)t.remove(m.attributes[f]);m.removeEventListener("dispose",o),delete s[m.id],a.unregister(m);let S=r.get(m);S&&(t.remove(S),r.delete(m)),n.releaseStatesOfGeometry(m),m.isInstancedBufferGeometry===!0&&delete m._maxInstanceCount,e.memory.geometries--}function l(m,S){return s[S.id]!==void 0||(S.addEventListener("dispose",o),s[S.id]=new WeakRef(S),a.register(S,S.id,S),e.memory.geometries++),S}function c(m){let S=m.attributes;for(let f in S)t.update(S[f],i.ARRAY_BUFFER)}function u(m){let S=m.index,f=m.attributes.position,p=0;if(f===void 0)return;let M=S!==null?S.array.length:f.array.length/3-1,E=f.count>=65535?Cs:Is,v=new E(Math.ceil(M/3)*6,1),R=v.array;if(S!==null){let g=S.array;p=S.version;for(let _=0,D=0;_<M;_+=3){let w=g[_+0],U=g[_+1],O=g[_+2];R[D++]=w,R[D++]=U,R[D++]=U,R[D++]=O,R[D++]=O,R[D++]=w}}else{p=f.version;for(let g=0,_=0;g<M;g+=3){let D=g+0,w=g+1,U=g+2;R[_++]=D,R[_++]=w,R[_++]=w,R[_++]=U,R[_++]=U,R[_++]=D}}v.version=p;let T=r.get(m);T&&t.remove(T),r.set(m,v)}function h(m){let S=r.get(m);if(S){let f=m.index;f!==null&&S.version<f.version&&u(m)}else u(m);return r.get(m)}function d(){for(let m in s){let S=s[m].deref();S!==void 0&&A(S)}}return{get:l,update:c,getWireframeAttribute:h,dispose:d}}function Ep(i,t,e){let n;function s(u){n=u}let r,a;function o(u){r=u.type,a=u.bytesPerElement}function A(u,h){i.drawElements(n,h,r,u*a),e.update(h,n,1)}function l(u,h,d){d!==0&&(i.drawElementsInstanced(n,h,r,u*a,d),e.update(h,n,d))}function c(u,h,d){if(d===0)return;t.get("WEBGL_multi_draw").multiDrawElementsWEBGL(n,h,0,r,u,0,d);let S=0;for(let f=0;f<d;f++)S+=h[f];e.update(S,n,1)}this.setMode=s,this.setIndex=o,this.render=A,this.renderInstances=l,this.renderMultiDraw=c}function Tp(i){let t={geometries:0,textures:0},e={frame:0,calls:0,triangles:0,points:0,lines:0};function n(r,a,o){switch(e.calls++,a){case i.TRIANGLES:e.triangles+=o*(r/3);break;case i.LINES:e.lines+=o*(r/2);break;case i.LINE_STRIP:e.lines+=o*(r-1);break;case i.LINE_LOOP:e.lines+=o*r;break;case i.POINTS:e.points+=o*r;break;default:zt("WebGLInfo: Unknown draw mode:",a);break}}function s(){e.calls=0,e.triangles=0,e.points=0,e.lines=0}return{memory:t,render:e,programs:null,autoReset:!0,reset:s,update:n}}function wp(i,t,e){let n=new WeakMap,s=new fe;function r(a,o,A){let l=a.morphTargetInfluences,c=o.morphAttributes.position||o.morphAttributes.normal||o.morphAttributes.color,u=c!==void 0?c.length:0,h=n.get(o);if(h===void 0||h.count!==u){let D=function(){g.dispose(),n.delete(o),o.removeEventListener("dispose",D)};h!==void 0&&h.texture.dispose();let d=o.morphAttributes.position!==void 0,m=o.morphAttributes.normal!==void 0,S=o.morphAttributes.color!==void 0,f=o.morphAttributes.position||[],p=o.morphAttributes.normal||[],M=o.morphAttributes.color||[],E=0;d===!0&&(E=1),m===!0&&(E=2),S===!0&&(E=3);let v=o.attributes.position.count*E,R=1;v>t.maxTextureSize&&(R=Math.ceil(v/t.maxTextureSize),v=t.maxTextureSize);let T=new Float32Array(v*R*4*u),g=new ws(T,v,R,u);g.type=cn,g.needsUpdate=!0;let _=E*4;for(let w=0;w<u;w++){let U=f[w],O=p[w],z=M[w],I=v*R*4*w;for(let G=0;G<U.count;G++){let q=G*_;d===!0&&(s.fromBufferAttribute(U,G),T[I+q+0]=s.x,T[I+q+1]=s.y,T[I+q+2]=s.z,T[I+q+3]=0),m===!0&&(s.fromBufferAttribute(O,G),T[I+q+4]=s.x,T[I+q+5]=s.y,T[I+q+6]=s.z,T[I+q+7]=0),S===!0&&(s.fromBufferAttribute(z,G),T[I+q+8]=s.x,T[I+q+9]=s.y,T[I+q+10]=s.z,T[I+q+11]=z.itemSize===4?s.w:1)}}h={count:u,texture:g,size:new yt(v,R)},n.set(o,h),o.addEventListener("dispose",D)}if(a.isInstancedMesh===!0&&a.morphTexture!==null)A.getUniforms().setValue(i,"morphTexture",a.morphTexture,e);else{let d=0;for(let S=0;S<l.length;S++)d+=l[S];let m=o.morphTargetsRelative?1:1-d;A.getUniforms().setValue(i,"morphTargetBaseInfluence",m),A.getUniforms().setValue(i,"morphTargetInfluences",l)}A.getUniforms().setValue(i,"morphTargetsTexture",h.texture,e),A.getUniforms().setValue(i,"morphTargetsTextureSize",h.size)}return{update:r}}function Rp(i,t,e,n,s){let r=new WeakMap;function a(l){let c=s.render.frame,u=l.geometry,h=t.get(l,u);if(r.get(h)!==c&&(t.update(h),r.set(h,c)),l.isInstancedMesh&&(l.hasEventListener("dispose",A)===!1&&l.addEventListener("dispose",A),r.get(l)!==c&&(e.update(l.instanceMatrix,i.ARRAY_BUFFER),l.instanceColor!==null&&e.update(l.instanceColor,i.ARRAY_BUFFER),r.set(l,c))),l.isSkinnedMesh){let d=l.skeleton;r.get(d)!==c&&(d.update(),r.set(d,c))}return h}function o(){r=new WeakMap}function A(l){let c=l.target;c.removeEventListener("dispose",A),n.releaseStatesOfObject(c),e.remove(c.instanceMatrix),c.instanceColor!==null&&e.remove(c.instanceColor)}return{update:a,dispose:o}}var Ip={[Ko]:"LINEAR_TONE_MAPPING",[Qo]:"REINHARD_TONE_MAPPING",[jo]:"CINEON_TONE_MAPPING",[Hs]:"ACES_FILMIC_TONE_MAPPING",[tA]:"AGX_TONE_MAPPING",[eA]:"NEUTRAL_TONE_MAPPING",[$o]:"CUSTOM_TONE_MAPPING"};function Cp(i,t,e,n,s,r){let a=new ze(t,e,{type:i,depthBuffer:s,stencilBuffer:r,samples:n?4:0,storeMultisampledDepthBuffer:!1,storeMultisampledStencilBuffer:!1,resolveDepthBuffer:!1,resolveStencilBuffer:!1}),o=null,A=null,l=null,c=new Xe;c.setAttribute("position",new Ue([-1,3,0,-1,-1,0,3,-1,0],3)),c.setAttribute("uv",new Ue([0,2,0,0,2,0],2));let u=new Ki({uniforms:{tDiffuse:{value:null}},vertexShader:`
			precision highp float;

			uniform mat4 modelViewMatrix;
			uniform mat4 projectionMatrix;

			attribute vec3 position;
			attribute vec2 uv;

			varying vec2 vUv;

			void main() {
				vUv = uv;
				gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
			}`,fragmentShader:`
			precision highp float;

			uniform sampler2D tDiffuse;

			varying vec2 vUv;

			#include <tonemapping_pars_fragment>
			#include <colorspace_pars_fragment>

			void main() {
				gl_FragColor = texture2D( tDiffuse, vUv );

				#ifdef LINEAR_TONE_MAPPING
					gl_FragColor.rgb = LinearToneMapping( gl_FragColor.rgb );
				#elif defined( REINHARD_TONE_MAPPING )
					gl_FragColor.rgb = ReinhardToneMapping( gl_FragColor.rgb );
				#elif defined( CINEON_TONE_MAPPING )
					gl_FragColor.rgb = CineonToneMapping( gl_FragColor.rgb );
				#elif defined( ACES_FILMIC_TONE_MAPPING )
					gl_FragColor.rgb = ACESFilmicToneMapping( gl_FragColor.rgb );
				#elif defined( AGX_TONE_MAPPING )
					gl_FragColor.rgb = AgXToneMapping( gl_FragColor.rgb );
				#elif defined( NEUTRAL_TONE_MAPPING )
					gl_FragColor.rgb = NeutralToneMapping( gl_FragColor.rgb );
				#elif defined( CUSTOM_TONE_MAPPING )
					gl_FragColor.rgb = CustomToneMapping( gl_FragColor.rgb );
				#endif

				#ifdef SRGB_TRANSFER
					gl_FragColor = sRGBTransferOETF( gl_FragColor );
				#endif
			}`,depthTest:!1,depthWrite:!1}),h=new xe(c,u),d=new ha(-1,1,1,-1,0,1),m=null,S=null,f=!1,p,M=null,E=[],v=!1;this.setSize=function(R,T){a.setSize(R,T),o!==null&&o.setSize(R,T),A!==null&&A.setSize(R,T);for(let g=0;g<E.length;g++){let _=E[g];_.setSize&&_.setSize(R,T)}},this.setEffects=function(R){E=R,v=E.length>0&&E[0].isRenderPass===!0;let T=a.width,g=a.height;E.length>0&&o===null&&(o=new ze(T,g,{type:yn,depthBuffer:!1,stencilBuffer:!1}),A=new ze(T,g,{type:yn,depthBuffer:!1,stencilBuffer:!1}));let _=s===!0&&E.some(D=>D.needsDepthTexture===!0);_!==(a.depthTexture!==null)&&(_===!0&&l===null&&(l=new gn(T,g),r===!0&&(l.format=Vn,l.type=bi)),a.dispose(),a.depthTexture=_?l:null,a.resolveDepthBuffer=_,a.storeMultisampledDepthBuffer=_);for(let D=0;D<E.length;D++){let w=E[D];w.setSize&&w.setSize(T,g),_&&w.needsDepthTexture===!0&&w.setDepthTexture&&w.setDepthTexture(l)}},this.begin=function(R,T){if(f||R.toneMapping===wn&&E.length===0)return!1;if(M=T,T!==null){let g=T.width,_=T.height;(a.width!==g||a.height!==_)&&this.setSize(g,_)}return v===!1&&R.setRenderTarget(a),p=R.toneMapping,R.toneMapping=wn,!0},this.hasRenderPass=function(){return v},this.end=function(R,T){R.toneMapping=p,f=!0;let g=a,_=o;for(let D=0;D<E.length;D++){let w=E[D];w.enabled!==!1&&(w.render(R,_,g,T),w.needsSwap!==!1&&(g=_,_=_===o?A:o))}if(m!==R.outputColorSpace||S!==R.toneMapping){m=R.outputColorSpace,S=R.toneMapping,u.defines={},ne.getTransfer(m)===re&&(u.defines.SRGB_TRANSFER="");let D=Ip[S];D&&(u.defines[D]=""),u.needsUpdate=!0}u.uniforms.tDiffuse.value=g.texture,R.setRenderTarget(M),R.render(h,d),M=null,f=!1},this.isCompositing=function(){return f},this.dispose=function(){a.dispose(),o!==null&&o.dispose(),A!==null&&A.dispose(),c.dispose(),u.dispose()}}var Gc=new Ve,Vc=new gn(1,1),zc=new Ls(1),Wc=new ws,Hc=new Hr,Yc=new Us,yc=[],Sc=[],vc=new Float32Array(16),Mc=new Float32Array(9),_c=new Float32Array(4);function os(i,t,e){let n=i[0];if(n<=0||n>0)return i;let s=t*e,r=yc[s];if(r===void 0&&(r=new Float32Array(s),yc[s]=r),t!==0){n.toArray(r,0);for(let a=1,o=0;a!==t;++a)o+=e,i[a].toArray(r,o)}return r}function ve(i,t){if(i.length!==t.length)return!1;for(let e=0,n=i.length;e<n;e++)if(i[e]!==t[e])return!1;return!0}function Me(i,t){for(let e=0,n=t.length;e<n;e++)i[e]=t[e]}function so(i,t){let e=Sc[t];e===void 0&&(e=new Int32Array(t),Sc[t]=e);for(let n=0;n!==t;++n)e[n]=i.allocateTextureUnit();return e}function Up(i,t){let e=this.cache;e[0]!==t&&(i.uniform1f(this.addr,t),e[0]=t)}function Fp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2f(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ve(e,t))return;i.uniform2fv(this.addr,t),Me(e,t)}}function Lp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3f(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else if(t.r!==void 0)(e[0]!==t.r||e[1]!==t.g||e[2]!==t.b)&&(i.uniform3f(this.addr,t.r,t.g,t.b),e[0]=t.r,e[1]=t.g,e[2]=t.b);else{if(ve(e,t))return;i.uniform3fv(this.addr,t),Me(e,t)}}function Np(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4f(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ve(e,t))return;i.uniform4fv(this.addr,t),Me(e,t)}}function Dp(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ve(e,t))return;i.uniformMatrix2fv(this.addr,!1,t),Me(e,t)}else{if(ve(e,n))return;_c.set(n),i.uniformMatrix2fv(this.addr,!1,_c),Me(e,n)}}function Pp(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ve(e,t))return;i.uniformMatrix3fv(this.addr,!1,t),Me(e,t)}else{if(ve(e,n))return;Mc.set(n),i.uniformMatrix3fv(this.addr,!1,Mc),Me(e,n)}}function Bp(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ve(e,t))return;i.uniformMatrix4fv(this.addr,!1,t),Me(e,t)}else{if(ve(e,n))return;vc.set(n),i.uniformMatrix4fv(this.addr,!1,vc),Me(e,n)}}function Op(i,t){let e=this.cache;e[0]!==t&&(i.uniform1i(this.addr,t),e[0]=t)}function kp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2i(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ve(e,t))return;i.uniform2iv(this.addr,t),Me(e,t)}}function Gp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3i(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(ve(e,t))return;i.uniform3iv(this.addr,t),Me(e,t)}}function Vp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4i(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ve(e,t))return;i.uniform4iv(this.addr,t),Me(e,t)}}function zp(i,t){let e=this.cache;e[0]!==t&&(i.uniform1ui(this.addr,t),e[0]=t)}function Wp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2ui(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ve(e,t))return;i.uniform2uiv(this.addr,t),Me(e,t)}}function Hp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3ui(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(ve(e,t))return;i.uniform3uiv(this.addr,t),Me(e,t)}}function Yp(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4ui(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ve(e,t))return;i.uniform4uiv(this.addr,t),Me(e,t)}}function ro(i){return i.version===0&&(i.compareFunction=hA,i.needsUpdate=!0),i}function Xp(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s);let r;this.type===i.SAMPLER_2D_SHADOW?r=ro(Vc):r=Gc,e.setTexture2D(t||r,s)}function Zp(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s),e.setTexture3D(t||Hc,s)}function qp(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s);let r;this.type===i.SAMPLER_CUBE_SHADOW?r=ro(zc):r=Yc,e.setTextureCube(t||r,s)}function Jp(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s),e.setTexture2DArray(t||Wc,s)}function Kp(i){switch(i){case 5126:return Up;case 35664:return Fp;case 35665:return Lp;case 35666:return Np;case 35674:return Dp;case 35675:return Pp;case 35676:return Bp;case 5124:case 35670:return Op;case 35667:case 35671:return kp;case 35668:case 35672:return Gp;case 35669:case 35673:return Vp;case 5125:return zp;case 36294:return Wp;case 36295:return Hp;case 36296:return Yp;case 35678:case 36198:case 36298:case 36306:case 35682:return Xp;case 35679:case 36299:case 36307:return Zp;case 35680:case 36300:case 36308:case 36293:return qp;case 36289:case 36303:case 36311:case 36292:return Jp}}function Qp(i,t){i.uniform1fv(this.addr,t)}function jp(i,t){let e=os(t,this.size,2);i.uniform2fv(this.addr,e)}function $p(i,t){let e=os(t,this.size,3);i.uniform3fv(this.addr,e)}function tm(i,t){let e=os(t,this.size,4);i.uniform4fv(this.addr,e)}function em(i,t){let e=os(t,this.size,4);i.uniformMatrix2fv(this.addr,!1,e)}function nm(i,t){let e=os(t,this.size,9);i.uniformMatrix3fv(this.addr,!1,e)}function im(i,t){let e=os(t,this.size,16);i.uniformMatrix4fv(this.addr,!1,e)}function sm(i,t){i.uniform1iv(this.addr,t)}function rm(i,t){i.uniform2iv(this.addr,t)}function am(i,t){i.uniform3iv(this.addr,t)}function om(i,t){i.uniform4iv(this.addr,t)}function Am(i,t){i.uniform1uiv(this.addr,t)}function lm(i,t){i.uniform2uiv(this.addr,t)}function cm(i,t){i.uniform3uiv(this.addr,t)}function hm(i,t){i.uniform4uiv(this.addr,t)}function um(i,t,e){let n=this.cache,s=t.length,r=so(e,s);ve(n,r)||(i.uniform1iv(this.addr,r),Me(n,r));let a;this.type===i.SAMPLER_2D_SHADOW?a=ro(Vc):a=Gc;for(let o=0;o!==s;++o)e.setTexture2D(t[o]||a,r[o])}function dm(i,t,e){let n=this.cache,s=t.length,r=so(e,s);ve(n,r)||(i.uniform1iv(this.addr,r),Me(n,r));for(let a=0;a!==s;++a)e.setTexture3D(t[a]||Hc,r[a])}function fm(i,t,e){let n=this.cache,s=t.length,r=so(e,s);ve(n,r)||(i.uniform1iv(this.addr,r),Me(n,r));let a;this.type===i.SAMPLER_CUBE_SHADOW?a=ro(zc):a=Yc;for(let o=0;o!==s;++o)e.setTextureCube(t[o]||a,r[o])}function pm(i,t,e){let n=this.cache,s=t.length,r=so(e,s);ve(n,r)||(i.uniform1iv(this.addr,r),Me(n,r));for(let a=0;a!==s;++a)e.setTexture2DArray(t[a]||Wc,r[a])}function mm(i){switch(i){case 5126:return Qp;case 35664:return jp;case 35665:return $p;case 35666:return tm;case 35674:return em;case 35675:return nm;case 35676:return im;case 5124:case 35670:return sm;case 35667:case 35671:return rm;case 35668:case 35672:return am;case 35669:case 35673:return om;case 5125:return Am;case 36294:return lm;case 36295:return cm;case 36296:return hm;case 35678:case 36198:case 36298:case 36306:case 35682:return um;case 35679:case 36299:case 36307:return dm;case 35680:case 36300:case 36308:case 36293:return fm;case 36289:case 36303:case 36311:case 36292:return pm}}var TA=class{constructor(t,e,n){this.id=t,this.addr=n,this.cache=[],this.type=e.type,this.setValue=Kp(e.type)}},wA=class{constructor(t,e,n){this.id=t,this.addr=n,this.cache=[],this.type=e.type,this.size=e.size,this.setValue=mm(e.type)}},RA=class{constructor(t){this.id=t,this.seq=[],this.map={}}setValue(t,e,n){let s=this.seq;for(let r=0,a=s.length;r!==a;++r){let o=s[r];o.setValue(t,e[o.id],n)}}},bA=/(\w+)(\])?(\[|\.)?/g;function bc(i,t){i.seq.push(t),i.map[t.id]=t}function gm(i,t,e){let n=i.name,s=n.length;for(bA.lastIndex=0;;){let r=bA.exec(n),a=bA.lastIndex,o=r[1],A=r[2]==="]",l=r[3];if(A&&(o=o|0),l===void 0||l==="["&&a+2===s){bc(e,l===void 0?new TA(o,i,t):new wA(o,i,t));break}else{let u=e.map[o];u===void 0&&(u=new RA(o),bc(e,u)),e=u}}}var rs=class{constructor(t,e){this.seq=[],this.map={};let n=t.getProgramParameter(e,t.ACTIVE_UNIFORMS);for(let a=0;a<n;++a){let o=t.getActiveUniform(e,a),A=t.getUniformLocation(e,o.name);gm(o,A,this)}let s=[],r=[];for(let a of this.seq)a.type===t.SAMPLER_2D_SHADOW||a.type===t.SAMPLER_CUBE_SHADOW||a.type===t.SAMPLER_2D_ARRAY_SHADOW?s.push(a):r.push(a);s.length>0&&(this.seq=s.concat(r))}setValue(t,e,n,s){let r=this.map[e];r!==void 0&&r.setValue(t,n,s)}setOptional(t,e,n){let s=e[n];s!==void 0&&this.setValue(t,n,s)}static upload(t,e,n,s){for(let r=0,a=e.length;r!==a;++r){let o=e[r],A=n[o.id];A.needsUpdate!==!1&&o.setValue(t,A.value,s)}}static seqWithValue(t,e){let n=[];for(let s=0,r=t.length;s!==r;++s){let a=t[s];a.id in e&&n.push(a)}return n}};function Ec(i,t,e){let n=i.createShader(t);return i.shaderSource(n,e),i.compileShader(n),n}var xm=37297,ym=0;function Sm(i,t){let e=i.split(`
`),n=[],s=Math.max(t-6,0),r=Math.min(t+6,e.length);for(let a=s;a<r;a++){let o=a+1;n.push(`${o===t?">":" "} ${o}: ${e[a]}`)}return n.join(`
`)}var Tc=new Yt;function vm(i){ne._getMatrix(Tc,ne.workingColorSpace,i);let t=`mat3( ${Tc.elements.map(e=>e.toFixed(4))} )`;switch(ne.getTransfer(i)){case bs:return[t,"LinearTransferOETF"];case re:return[t,"sRGBTransferOETF"];default:return Vt("WebGLProgram: Unsupported color space: ",i),[t,"LinearTransferOETF"]}}function wc(i,t,e){let n=i.getShaderParameter(t,i.COMPILE_STATUS),r=(i.getShaderInfoLog(t)||"").trim();if(n&&r==="")return"";let a=/ERROR: 0:(\d+)/.exec(r);if(a){let o=parseInt(a[1]);return e.toUpperCase()+`

`+r+`

`+Sm(i.getShaderSource(t),o)}else return r}function Mm(i,t){let e=vm(t);return[`vec4 ${i}( vec4 value ) {`,`	return ${e[1]}( vec4( ${e[0]} * value.rgb, value.a ) );`,"}"].join(`
`)}var _m={[Ko]:"Linear",[Qo]:"Reinhard",[jo]:"Cineon",[Hs]:"ACESFilmic",[tA]:"AgX",[eA]:"Neutral",[$o]:"Custom"};function bm(i,t){let e=_m[t];return e===void 0?(Vt("WebGLProgram: Unsupported toneMapping:",t),"vec3 "+i+"( vec3 color ) { return LinearToneMapping( color ); }"):"vec3 "+i+"( vec3 color ) { return "+e+"ToneMapping( color ); }"}var no=new N;function Em(){ne.getLuminanceCoefficients(no);let i=no.x.toFixed(4),t=no.y.toFixed(4),e=no.z.toFixed(4);return["float luminance( const in vec3 rgb ) {",`	const vec3 weights = vec3( ${i}, ${t}, ${e} );`,"	return dot( weights, rgb );","}"].join(`
`)}function Tm(i){return[i.extensionClipCullDistance?"#extension GL_ANGLE_clip_cull_distance : require":"",i.extensionMultiDraw?"#extension GL_ANGLE_multi_draw : require":""].filter(tr).join(`
`)}function wm(i){let t=[];for(let e in i){let n=i[e];n!==!1&&t.push("#define "+e+" "+n)}return t.join(`
`)}function Rm(i,t){let e={},n=i.getProgramParameter(t,i.ACTIVE_ATTRIBUTES);for(let s=0;s<n;s++){let r=i.getActiveAttrib(t,s),a=r.name,o=1;r.type===i.FLOAT_MAT2&&(o=2),r.type===i.FLOAT_MAT3&&(o=3),r.type===i.FLOAT_MAT4&&(o=4),e[a]={type:r.type,location:i.getAttribLocation(t,a),locationSize:o}}return e}function tr(i){return i!==""}function Rc(i,t){let e=t.numSpotLightShadows+t.numSpotLightMaps-t.numSpotLightShadowsWithMaps;return i.replace(/NUM_SUN_LIGHTS/g,t.numSunLights).replace(/NUM_DIR_LIGHTS/g,t.numDirLights).replace(/NUM_SPOT_LIGHTS/g,t.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,t.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,e).replace(/NUM_RECT_AREA_LIGHTS/g,t.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,t.numPointLights).replace(/NUM_HEMI_LIGHTS/g,t.numHemiLights).replace(/NUM_SUN_LIGHT_SHADOWS/g,t.numSunLightShadows).replace(/NUM_DIR_LIGHT_SHADOWS/g,t.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,t.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,t.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,t.numPointLightShadows).replace(/NUM_LIGHT_PROBE_GRIDS/g,t.numLightProbeGrids)}function Ic(i,t){return i.replace(/NUM_CLIPPING_PLANES/g,t.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,t.numClippingPlanes-t.numClipIntersection)}var Im=/^[ \t]*#include +<([\w\d./]+)>/gm;function IA(i){return i.replace(Im,Cm)}function Cm(i,t){let e=Qt[t];if(e===void 0)throw new Error("THREE.WebGLProgram: Can not resolve #include <"+t+">");return IA(e)}var Um=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function Cc(i){return i.replace(Um,Fm)}function Fm(i,t,e,n){let s="";for(let r=parseInt(t);r<parseInt(e);r++)s+=n.replace(/\[\s*i\s*\]/g,"[ "+r+" ]").replace(/UNROLLED_LOOP_INDEX/g,r);return s}function Uc(i){let t=`precision ${i.precision} float;
	precision ${i.precision} int;
	precision ${i.precision} sampler2D;
	precision ${i.precision} samplerCube;
	precision ${i.precision} sampler3D;
	precision ${i.precision} sampler2DArray;
	precision ${i.precision} sampler2DShadow;
	precision ${i.precision} samplerCubeShadow;
	precision ${i.precision} sampler2DArrayShadow;
	precision ${i.precision} isampler2D;
	precision ${i.precision} isampler3D;
	precision ${i.precision} isamplerCube;
	precision ${i.precision} isampler2DArray;
	precision ${i.precision} usampler2D;
	precision ${i.precision} usampler3D;
	precision ${i.precision} usamplerCube;
	precision ${i.precision} usampler2DArray;
	`;return i.precision==="highp"?t+=`
#define HIGH_PRECISION`:i.precision==="mediump"?t+=`
#define MEDIUM_PRECISION`:i.precision==="lowp"&&(t+=`
#define LOW_PRECISION`),t}var Lm={[Ws]:"SHADOWMAP_TYPE_PCF",[$i]:"SHADOWMAP_TYPE_VSM"};function Nm(i){return Lm[i.shadowMapType]||"SHADOWMAP_TYPE_BASIC"}var Dm={[ns]:"ENVMAP_MODE_REFRACTION"};function Pm(i){return i.envMap===!1?"ENVMAP_MODE_REFLECTION":Dm[i.envMapMode]||"ENVMAP_MODE_REFLECTION"}var Bm={[Jo]:"ENVMAP_BLENDING_MULTIPLY",[Hl]:"ENVMAP_BLENDING_MIX",[Yl]:"ENVMAP_BLENDING_ADD"};function Om(i){return i.envMap===!1?"ENVMAP_BLENDING_NONE":Bm[i.combine]||"ENVMAP_BLENDING_NONE"}function km(i,t,e,n){let s=i.getContext(),r=e.defines,a=e.vertexShader,o=e.fragmentShader,A=Nm(e),l=e.envMapPMREM===!0?"ENVMAP_TYPE_PMREM":"ENVMAP_TYPE_CUBE",c=Pm(e),u=Om(e),h=Tm(e),d=wm(r),m=s.createProgram(),S,f,p=e.glslVersion?"#version "+e.glslVersion+`
`:"";e.isRawShaderMaterial?(S=["#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,d].filter(tr).join(`
`),S.length>0&&(S+=`
`),f=["#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,d].filter(tr).join(`
`),f.length>0&&(f+=`
`)):(S=[Uc(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,d,e.extensionClipCullDistance?"#define USE_CLIP_DISTANCE":"",e.batching?"#define USE_BATCHING":"",e.batchingColor?"#define USE_BATCHING_COLOR":"",e.instancing?"#define USE_INSTANCING":"",e.instancingColor?"#define USE_INSTANCING_COLOR":"",e.instancingMorph?"#define USE_INSTANCING_MORPH":"",e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.map?"#define USE_MAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+c:"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.displacementMap?"#define USE_DISPLACEMENTMAP":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.diffuseRoughnessMap?"#define USE_DIFFUSE_ROUGHNESSMAP":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.mapUv?"#define MAP_UV "+e.mapUv:"",e.alphaMapUv?"#define ALPHAMAP_UV "+e.alphaMapUv:"",e.lightMapUv?"#define LIGHTMAP_UV "+e.lightMapUv:"",e.aoMapUv?"#define AOMAP_UV "+e.aoMapUv:"",e.emissiveMapUv?"#define EMISSIVEMAP_UV "+e.emissiveMapUv:"",e.bumpMapUv?"#define BUMPMAP_UV "+e.bumpMapUv:"",e.normalMapUv?"#define NORMALMAP_UV "+e.normalMapUv:"",e.displacementMapUv?"#define DISPLACEMENTMAP_UV "+e.displacementMapUv:"",e.metalnessMapUv?"#define METALNESSMAP_UV "+e.metalnessMapUv:"",e.roughnessMapUv?"#define ROUGHNESSMAP_UV "+e.roughnessMapUv:"",e.anisotropyMapUv?"#define ANISOTROPYMAP_UV "+e.anisotropyMapUv:"",e.clearcoatMapUv?"#define CLEARCOATMAP_UV "+e.clearcoatMapUv:"",e.clearcoatNormalMapUv?"#define CLEARCOAT_NORMALMAP_UV "+e.clearcoatNormalMapUv:"",e.clearcoatRoughnessMapUv?"#define CLEARCOAT_ROUGHNESSMAP_UV "+e.clearcoatRoughnessMapUv:"",e.diffuseRoughnessMapUv?"#define DIFFUSE_ROUGHNESSMAP_UV "+e.diffuseRoughnessMapUv:"",e.iridescenceMapUv?"#define IRIDESCENCEMAP_UV "+e.iridescenceMapUv:"",e.iridescenceThicknessMapUv?"#define IRIDESCENCE_THICKNESSMAP_UV "+e.iridescenceThicknessMapUv:"",e.sheenColorMapUv?"#define SHEEN_COLORMAP_UV "+e.sheenColorMapUv:"",e.sheenRoughnessMapUv?"#define SHEEN_ROUGHNESSMAP_UV "+e.sheenRoughnessMapUv:"",e.specularMapUv?"#define SPECULARMAP_UV "+e.specularMapUv:"",e.specularColorMapUv?"#define SPECULAR_COLORMAP_UV "+e.specularColorMapUv:"",e.specularIntensityMapUv?"#define SPECULAR_INTENSITYMAP_UV "+e.specularIntensityMapUv:"",e.transmissionMapUv?"#define TRANSMISSIONMAP_UV "+e.transmissionMapUv:"",e.thicknessMapUv?"#define THICKNESSMAP_UV "+e.thicknessMapUv:"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexNormals?"#define HAS_NORMAL":"",e.vertexColors?"#define USE_COLOR":"",e.vertexAlphas?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.flatShading?"#define FLAT_SHADED":"",e.skinning?"#define USE_SKINNING":"",e.morphTargets?"#define USE_MORPHTARGETS":"",e.morphNormals&&e.flatShading===!1?"#define USE_MORPHNORMALS":"",e.morphColors?"#define USE_MORPHCOLORS":"",e.morphTargetsCount>0?"#define MORPHTARGETS_TEXTURE_STRIDE "+e.morphTextureStride:"",e.morphTargetsCount>0?"#define MORPHTARGETS_COUNT "+e.morphTargetsCount:"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+A:"",e.sizeAttenuation?"#define USE_SIZEATTENUATION":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.logarithmicDepthBuffer?"#define USE_LOGARITHMIC_DEPTH_BUFFER":"",e.reversedDepthBuffer?"#define USE_REVERSED_DEPTH_BUFFER":"","uniform mat4 modelMatrix;","uniform mat4 modelViewMatrix;","uniform mat4 projectionMatrix;","uniform mat4 viewMatrix;","uniform mat3 normalMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;","#ifdef USE_INSTANCING","	attribute mat4 instanceMatrix;","#endif","#ifdef USE_INSTANCING_COLOR","	attribute vec3 instanceColor;","#endif","#ifdef USE_INSTANCING_MORPH","	uniform sampler2D morphTexture;","#endif","attribute vec3 position;","attribute vec3 normal;","attribute vec2 uv;","#ifdef USE_UV1","	attribute vec2 uv1;","#endif","#ifdef USE_UV2","	attribute vec2 uv2;","#endif","#ifdef USE_UV3","	attribute vec2 uv3;","#endif","#ifdef USE_TANGENT","	attribute vec4 tangent;","#endif","#if defined( USE_COLOR_ALPHA )","	attribute vec4 color;","#elif defined( USE_COLOR )","	attribute vec3 color;","#endif","#ifdef USE_SKINNING","	attribute vec4 skinIndex;","	attribute vec4 skinWeight;","#endif",`
`].filter(tr).join(`
`),f=[Uc(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,d,e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.alphaToCoverage?"#define ALPHA_TO_COVERAGE":"",e.map?"#define USE_MAP":"",e.matcap?"#define USE_MATCAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+l:"",e.envMap?"#define "+c:"",e.envMap?"#define "+u:"",e.envMapPMREM?"#define ENVMAP_MAX_LOD "+e.envMapMaxLod+".0":"",e.envMapPMREM?"#define ENVMAP_SIZE "+e.envMapSize+".0":"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.packedNormalMap?"#define USE_PACKED_NORMALMAP":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoat?"#define USE_CLEARCOAT":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.diffuseRoughness?"#define USE_DIFFUSE_ROUGHNESS":"",e.diffuseRoughnessMap?"#define USE_DIFFUSE_ROUGHNESSMAP":"",e.dispersion?"#define USE_DISPERSION":"",e.retroreflection?"#define USE_RETROREFLECTION":"",e.iridescence?"#define USE_IRIDESCENCE":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaTest?"#define USE_ALPHATEST":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.sheen?"#define USE_SHEEN":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexColors||e.instancingColor?"#define USE_COLOR":"",e.vertexAlphas||e.batchingColor?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.gradientMap?"#define USE_GRADIENTMAP":"",e.flatShading?"#define FLAT_SHADED":"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+A:"",e.premultipliedAlpha?"#define PREMULTIPLIED_ALPHA":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.decodeVideoTexture?"#define DECODE_VIDEO_TEXTURE":"",e.decodeVideoTextureEmissive?"#define DECODE_VIDEO_TEXTURE_EMISSIVE":"",e.logarithmicDepthBuffer?"#define USE_LOGARITHMIC_DEPTH_BUFFER":"",e.reversedDepthBuffer?"#define USE_REVERSED_DEPTH_BUFFER":"","uniform mat4 viewMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;",e.toneMapping!==wn?"#define TONE_MAPPING":"",e.toneMapping!==wn?Qt.tonemapping_pars_fragment:"",e.toneMapping!==wn?bm("toneMapping",e.toneMapping):"",e.dithering?"#define DITHERING":"",e.opaque?"#define OPAQUE":"",Qt.colorspace_pars_fragment,Mm("linearToOutputTexel",e.outputColorSpace),Em(),e.useDepthPacking?"#define DEPTH_PACKING "+e.depthPacking:"",`
`].filter(tr).join(`
`)),a=IA(a),a=Rc(a,e),a=Ic(a,e),o=IA(o),o=Rc(o,e),o=Ic(o,e),a=Cc(a),o=Cc(o),e.isRawShaderMaterial!==!0&&(p=`#version 300 es
`,S=[h,"#define attribute in","#define varying out","#define texture2D texture"].join(`
`)+`
`+S,f=["#define varying in",e.glslVersion===js?"":"layout(location = 0) out highp vec4 pc_fragColor;",e.glslVersion===js?"":"#define gl_FragColor pc_fragColor","#define gl_FragDepthEXT gl_FragDepth","#define texture2D texture","#define textureCube texture","#define texture2DProj textureProj","#define texture2DLodEXT textureLod","#define texture2DProjLodEXT textureProjLod","#define textureCubeLodEXT textureLod","#define texture2DGradEXT textureGrad","#define texture2DProjGradEXT textureProjGrad","#define textureCubeGradEXT textureGrad"].join(`
`)+`
`+f);let M=p+S+a,E=p+f+o,v=Ec(s,s.VERTEX_SHADER,M),R=Ec(s,s.FRAGMENT_SHADER,E);s.attachShader(m,v),s.attachShader(m,R),e.index0AttributeName!==void 0?s.bindAttribLocation(m,0,e.index0AttributeName):e.hasPositionAttribute===!0&&s.bindAttribLocation(m,0,"position"),s.linkProgram(m);function T(w){if(i.debug.checkShaderErrors){let U=s.getProgramInfoLog(m)||"",O=s.getShaderInfoLog(v)||"",z=s.getShaderInfoLog(R)||"",I=U.trim(),G=O.trim(),q=z.trim(),V=!0,nt=!0;if(s.getProgramParameter(m,s.LINK_STATUS)===!1)if(V=!1,typeof i.debug.onShaderError=="function")i.debug.onShaderError(s,m,v,R);else{let H=wc(s,v,"vertex"),tt=wc(s,R,"fragment");zt("WebGLProgram: Shader Error "+s.getError()+" - VALIDATE_STATUS "+s.getProgramParameter(m,s.VALIDATE_STATUS)+`

Material Name: `+w.name+`
Material Type: `+w.type+`

Program Info Log: `+I+`
`+H+`
`+tt)}else I!==""?Vt("WebGLProgram: Program Info Log:",I):(G===""||q==="")&&(nt=!1);nt&&(w.diagnostics={runnable:V,programLog:I,vertexShader:{log:G,prefix:S},fragmentShader:{log:q,prefix:f}})}s.deleteShader(v),s.deleteShader(R),g=new rs(s,m),_=Rm(s,m)}let g;this.getUniforms=function(){return g===void 0&&T(this),g};let _;this.getAttributes=function(){return _===void 0&&T(this),_};let D=e.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return D===!1&&(D=s.getProgramParameter(m,xm)),D},this.destroy=function(){n.releaseStatesOfProgram(this),s.deleteProgram(m),this.program=void 0},this.type=e.shaderType,this.name=e.shaderName,this.id=ym++,this.cacheKey=t,this.usedTimes=1,this.program=m,this.vertexShader=v,this.fragmentShader=R,this}var Gm=0,CA=class{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(t,e,n){let s=this._getShaderCacheForMaterial(t);return s.has(e)===!1&&(s.add(e),e.usedTimes++),s.has(n)===!1&&(s.add(n),n.usedTimes++),this}remove(t){let e=this.materialCache.get(t);for(let n of e)n.usedTimes--,n.usedTimes===0&&this.shaderCache.delete(n.code);return this.materialCache.delete(t),this}getVertexShaderStage(t){return this._getShaderStage(t.vertexShader)}getFragmentShaderStage(t){return this._getShaderStage(t.fragmentShader)}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(t){let e=this.materialCache,n=e.get(t);return n===void 0&&(n=new Set,e.set(t,n)),n}_getShaderStage(t){let e=this.shaderCache,n=e.get(t);return n===void 0&&(n=new UA(t),e.set(t,n)),n}},UA=class{constructor(t){this.id=Gm++,this.code=t,this.usedTimes=0}};function Vm(i){return i===ii||i===Ks||i===Qs}function zm(i,t,e,n,s,r){let a=new Rs,o=new CA,A=new Set,l=[],c=new Map,u=n.logarithmicDepthBuffer,h={MeshDepthMaterial:"depth",MeshDistanceMaterial:"distance",MeshNormalMaterial:"normal",MeshBasicMaterial:"basic",MeshLambertMaterial:"lambert",MeshPhongMaterial:"phong",MeshToonMaterial:"toon",MeshStandardMaterial:"physical",MeshPhysicalMaterial:"physical",MeshMatcapMaterial:"matcap",LineBasicMaterial:"basic",LineDashedMaterial:"dashed",PointsMaterial:"points",ShadowMaterial:"shadow",SpriteMaterial:"sprite"};function d(g){return A.add(g),g===0?"uv":`uv${g}`}function m(g,_,D,w,U,O){let z=w.fog,I=U.geometry,G=g.isMeshStandardMaterial||g.isMeshLambertMaterial||g.isMeshPhongMaterial?w.environment:null,q=g.isMeshStandardMaterial||g.isMeshLambertMaterial&&!g.envMap||g.isMeshPhongMaterial&&!g.envMap,V=t.get(g.envMap||G,q),nt=h[g.type],H=n.precision;g.precision!==null&&(H=n.getMaxPrecision(g.precision),H!==g.precision&&Vt("WebGLProgram.getParameters:",g.precision,"not supported, using",H,"instead."));let tt=I.morphAttributes.position||I.morphAttributes.normal||I.morphAttributes.color,et=tt!==void 0?tt.length:0,Et=0;I.morphAttributes.position!==void 0&&(Et=1),I.morphAttributes.normal!==void 0&&(Et=2),I.morphAttributes.color!==void 0&&(Et=3);let Lt,Y,ht,bt;if(nt){let St=In[nt];Lt=St.vertexShader,Y=St.fragmentShader}else{Lt=g.vertexShader,Y=g.fragmentShader;let St=o.getVertexShaderStage(g),Ae=o.getFragmentShaderStage(g);o.update(g,St,Ae),ht=St.id,bt=Ae.id}let Nt=i.getRenderTarget(),gt=i.state.buffers.depth.getReversed(),Dt=U.isInstancedMesh===!0,ae=U.isBatchedMesh===!0,Bt=!!g.map,Wt=!!g.matcap,Xt=!!V,$=Xt&&V.isPMREMTexture===!0,At=!!g.aoMap,lt=!!g.lightMap,Mt=!!g.bumpMap&&g.wireframe===!1,xt=!!g.normalMap,Ht=!!g.displacementMap,Ct=!!g.emissiveMap,at=!!g.metalnessMap,wt=!!g.roughnessMap,Gt=g.anisotropy>0,L=g.clearcoat>0,ge=g.diffuseRoughness>0,qt=g.dispersion>0,oe=g.retroreflectivity>0,X=g.iridescence>0,le=g.sheen>0,Ft=g.transmission>0,Ot=Gt&&!!g.anisotropyMap,b=L&&!!g.clearcoatMap,x=L&&!!g.clearcoatNormalMap,P=L&&!!g.clearcoatRoughnessMap,it=ge&&!!g.diffuseRoughnessMap,J=X&&!!g.iridescenceMap,st=X&&!!g.iridescenceThicknessMap,ct=le&&!!g.sheenColorMap,K=le&&!!g.sheenRoughnessMap,Q=!!g.specularMap,dt=!!g.specularColorMap,C=!!g.specularIntensityMap,j=Ft&&!!g.transmissionMap,Z=Ft&&!!g.thicknessMap,ft=!!g.gradientMap,ot=!!g.alphaMap,ut=g.alphaTest>0,Pt=!!g.alphaHash,Kt=!!g.extensions,rt=wn;g.toneMapped&&(Nt===null||Nt.isXRRenderTarget===!0)&&(rt=i.toneMapping);let kt=$?V.isCompressedCubeTexture?V.image[0].mipmaps:V.mipmaps:null,Jt={shaderID:nt,shaderType:g.type,shaderName:g.name,vertexShader:Lt,fragmentShader:Y,defines:g.defines,customVertexShaderID:ht,customFragmentShaderID:bt,isRawShaderMaterial:g.isRawShaderMaterial===!0,glslVersion:g.glslVersion,precision:H,batching:ae,batchingColor:ae&&U._colorsTexture!==null,instancing:Dt,instancingColor:Dt&&U.instanceColor!==null,instancingMorph:Dt&&U.morphTexture!==null,outputColorSpace:Nt===null?i.outputColorSpace:Nt.isXRRenderTarget===!0?Nt.texture.colorSpace:ne.workingColorSpace,alphaToCoverage:!!g.alphaToCoverage,map:Bt,matcap:Wt,envMap:Xt,envMapMode:Xt&&V.mapping,envMapPMREM:$,envMapMaxLod:$?kt.length-1:null,envMapSize:$?kt[0].width:null,aoMap:At,lightMap:lt,bumpMap:Mt,normalMap:xt,displacementMap:Ht,emissiveMap:Ct,normalMapObjectSpace:xt&&g.normalMapType===ql,normalMapTangentSpace:xt&&g.normalMapType===to,packedNormalMap:xt&&g.normalMapType===to&&Vm(g.normalMap.format),metalnessMap:at,roughnessMap:wt,anisotropy:Gt,anisotropyMap:Ot,clearcoat:L,clearcoatMap:b,clearcoatNormalMap:x,clearcoatRoughnessMap:P,diffuseRoughness:ge,diffuseRoughnessMap:it,dispersion:qt,retroreflection:oe,iridescence:X,iridescenceMap:J,iridescenceThicknessMap:st,sheen:le,sheenColorMap:ct,sheenRoughnessMap:K,specularMap:Q,specularColorMap:dt,specularIntensityMap:C,transmission:Ft,transmissionMap:j,thicknessMap:Z,gradientMap:ft,opaque:g.transparent===!1&&g.blending===ts&&g.alphaToCoverage===!1,alphaMap:ot,alphaTest:ut,alphaHash:Pt,combine:g.combine,mapUv:Bt&&d(g.map.channel),aoMapUv:At&&d(g.aoMap.channel),lightMapUv:lt&&d(g.lightMap.channel),bumpMapUv:Mt&&d(g.bumpMap.channel),normalMapUv:xt&&d(g.normalMap.channel),displacementMapUv:Ht&&d(g.displacementMap.channel),emissiveMapUv:Ct&&d(g.emissiveMap.channel),metalnessMapUv:at&&d(g.metalnessMap.channel),roughnessMapUv:wt&&d(g.roughnessMap.channel),anisotropyMapUv:Ot&&d(g.anisotropyMap.channel),clearcoatMapUv:b&&d(g.clearcoatMap.channel),clearcoatNormalMapUv:x&&d(g.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:P&&d(g.clearcoatRoughnessMap.channel),diffuseRoughnessMapUv:it&&d(g.diffuseRoughnessMap.channel),iridescenceMapUv:J&&d(g.iridescenceMap.channel),iridescenceThicknessMapUv:st&&d(g.iridescenceThicknessMap.channel),sheenColorMapUv:ct&&d(g.sheenColorMap.channel),sheenRoughnessMapUv:K&&d(g.sheenRoughnessMap.channel),specularMapUv:Q&&d(g.specularMap.channel),specularColorMapUv:dt&&d(g.specularColorMap.channel),specularIntensityMapUv:C&&d(g.specularIntensityMap.channel),transmissionMapUv:j&&d(g.transmissionMap.channel),thicknessMapUv:Z&&d(g.thicknessMap.channel),alphaMapUv:ot&&d(g.alphaMap.channel),vertexTangents:!!I.attributes.tangent&&(xt||Gt),vertexNormals:!!I.attributes.normal,vertexColors:g.vertexColors,vertexAlphas:g.vertexColors===!0&&!!I.attributes.color&&I.attributes.color.itemSize===4,pointsUvs:U.isPoints===!0&&!!I.attributes.uv&&(Bt||ot),fog:!!z,useFog:g.fog===!0,fogExp2:!!z&&z.isFogExp2,flatShading:g.wireframe===!1&&(g.flatShading===!0||I.attributes.normal===void 0&&xt===!1&&(g.isMeshLambertMaterial||g.isMeshPhongMaterial||g.isMeshStandardMaterial||g.isMeshPhysicalMaterial)),sizeAttenuation:g.sizeAttenuation===!0,logarithmicDepthBuffer:u,reversedDepthBuffer:gt,skinning:U.isSkinnedMesh===!0,hasPositionAttribute:I.attributes.position!==void 0,morphTargets:I.morphAttributes.position!==void 0,morphNormals:I.morphAttributes.normal!==void 0,morphColors:I.morphAttributes.color!==void 0,morphTargetsCount:et,morphTextureStride:Et,numSunLights:_.sun.length,numDirLights:_.directional.length,numPointLights:_.point.length,numSpotLights:_.spot.length,numSpotLightMaps:_.spotLightMap.length,numRectAreaLights:_.rectArea.length,numHemiLights:_.hemi.length,numSunLightShadows:_.sunShadowMap.length,numDirLightShadows:_.directionalShadowMap.length,numPointLightShadows:_.pointShadowMap.length,numSpotLightShadows:_.spotShadowMap.length,numSpotLightShadowsWithMaps:_.numSpotLightShadowsWithMaps,numLightProbes:_.numLightProbes,numLightProbeGrids:O.filter(St=>St.texture!==null).length,numClippingPlanes:r.numPlanes,numClipIntersection:r.numIntersection,dithering:g.dithering,shadowMapEnabled:i.shadowMap.enabled&&D.length>0,shadowMapType:i.shadowMap.type,toneMapping:rt,decodeVideoTexture:Bt&&g.map.isVideoTexture===!0&&ne.getTransfer(g.map.colorSpace)===re,decodeVideoTextureEmissive:Ct&&g.emissiveMap.isVideoTexture===!0&&ne.getTransfer(g.emissiveMap.colorSpace)===re,premultipliedAlpha:g.premultipliedAlpha,doubleSided:g.side===ln,flipSided:g.side===We,useDepthPacking:g.depthPacking>=0,depthPacking:g.depthPacking||0,index0AttributeName:g.index0AttributeName,extensionClipCullDistance:Kt&&g.extensions.clipCullDistance===!0&&e.has("WEBGL_clip_cull_distance"),extensionMultiDraw:(Kt&&g.extensions.multiDraw===!0||ae)&&e.has("WEBGL_multi_draw"),rendererExtensionParallelShaderCompile:e.has("KHR_parallel_shader_compile"),customProgramCacheKey:g.customProgramCacheKey()};return Jt.vertexUv1s=A.has(1),Jt.vertexUv2s=A.has(2),Jt.vertexUv3s=A.has(3),A.clear(),Jt}function S(g){let _=[];if(g.shaderID?_.push(g.shaderID):(_.push(g.customVertexShaderID),_.push(g.customFragmentShaderID)),g.defines!==void 0)for(let D in g.defines)_.push(D),_.push(g.defines[D]);return g.isRawShaderMaterial===!1&&(f(_,g),p(_,g),_.push(i.outputColorSpace)),_.push(g.customProgramCacheKey),_.join()}function f(g,_){g.push(_.precision),g.push(_.outputColorSpace),g.push(_.envMapMode),g.push(_.envMapPMREM),g.push(_.envMapMaxLod),g.push(_.envMapSize),g.push(_.mapUv),g.push(_.alphaMapUv),g.push(_.lightMapUv),g.push(_.aoMapUv),g.push(_.bumpMapUv),g.push(_.normalMapUv),g.push(_.displacementMapUv),g.push(_.emissiveMapUv),g.push(_.metalnessMapUv),g.push(_.roughnessMapUv),g.push(_.anisotropyMapUv),g.push(_.clearcoatMapUv),g.push(_.clearcoatNormalMapUv),g.push(_.clearcoatRoughnessMapUv),g.push(_.diffuseRoughnessMapUv),g.push(_.iridescenceMapUv),g.push(_.iridescenceThicknessMapUv),g.push(_.sheenColorMapUv),g.push(_.sheenRoughnessMapUv),g.push(_.specularMapUv),g.push(_.specularColorMapUv),g.push(_.specularIntensityMapUv),g.push(_.transmissionMapUv),g.push(_.thicknessMapUv),g.push(_.combine),g.push(_.fogExp2),g.push(_.sizeAttenuation),g.push(_.morphTargetsCount),g.push(_.numSunLights),g.push(_.numDirLights),g.push(_.numPointLights),g.push(_.numSpotLights),g.push(_.numSpotLightMaps),g.push(_.numHemiLights),g.push(_.numRectAreaLights),g.push(_.numSunLightShadows),g.push(_.numDirLightShadows),g.push(_.numPointLightShadows),g.push(_.numSpotLightShadows),g.push(_.numSpotLightShadowsWithMaps),g.push(_.numLightProbes),g.push(_.numLightProbeGrids),g.push(_.shadowMapType),g.push(_.toneMapping),g.push(_.numClippingPlanes),g.push(_.numClipIntersection),g.push(_.depthPacking)}function p(g,_){a.disableAll(),_.instancing&&a.enable(0),_.instancingColor&&a.enable(1),_.instancingMorph&&a.enable(2),_.matcap&&a.enable(3),_.envMap&&a.enable(4),_.normalMapObjectSpace&&a.enable(5),_.normalMapTangentSpace&&a.enable(6),_.clearcoat&&a.enable(7),_.iridescence&&a.enable(8),_.alphaTest&&a.enable(9),_.vertexColors&&a.enable(10),_.vertexAlphas&&a.enable(11),_.vertexUv1s&&a.enable(12),_.vertexUv2s&&a.enable(13),_.vertexUv3s&&a.enable(14),_.vertexTangents&&a.enable(15),_.anisotropy&&a.enable(16),_.alphaHash&&a.enable(17),_.batching&&a.enable(18),_.dispersion&&a.enable(19),_.retroreflection&&a.enable(24),_.diffuseRoughness&&a.enable(25),_.batchingColor&&a.enable(20),_.gradientMap&&a.enable(21),_.packedNormalMap&&a.enable(22),_.vertexNormals&&a.enable(23),g.push(a.mask),a.disableAll(),_.fog&&a.enable(0),_.useFog&&a.enable(1),_.flatShading&&a.enable(2),_.logarithmicDepthBuffer&&a.enable(3),_.reversedDepthBuffer&&a.enable(4),_.skinning&&a.enable(5),_.morphTargets&&a.enable(6),_.morphNormals&&a.enable(7),_.morphColors&&a.enable(8),_.premultipliedAlpha&&a.enable(9),_.shadowMapEnabled&&a.enable(10),_.doubleSided&&a.enable(11),_.flipSided&&a.enable(12),_.useDepthPacking&&a.enable(13),_.dithering&&a.enable(14),_.transmission&&a.enable(15),_.sheen&&a.enable(16),_.opaque&&a.enable(17),_.pointsUvs&&a.enable(18),_.decodeVideoTexture&&a.enable(19),_.decodeVideoTextureEmissive&&a.enable(20),_.alphaToCoverage&&a.enable(21),_.numLightProbeGrids>0&&a.enable(22),_.hasPositionAttribute&&a.enable(23),g.push(a.mask)}function M(g){let _=h[g.type],D;if(_){let w=In[_];D=uc.clone(w.uniforms)}else D=g.uniforms;return D}function E(g,_){let D=c.get(_);return D!==void 0?++D.usedTimes:(D=new km(i,_,g,s),l.push(D),c.set(_,D)),D}function v(g){if(--g.usedTimes===0){let _=l.indexOf(g);l[_]=l[l.length-1],l.pop(),c.delete(g.cacheKey),g.destroy()}}function R(g){o.remove(g)}function T(){o.dispose()}return{getParameters:m,getProgramCacheKey:S,getUniforms:M,acquireProgram:E,releaseProgram:v,releaseShaderCache:R,programs:l,dispose:T}}function Wm(){let i=new WeakMap;function t(a){return i.has(a)}function e(a){let o=i.get(a);return o===void 0&&(o={},i.set(a,o)),o}function n(a){i.delete(a)}function s(a,o,A){i.get(a)[o]=A}function r(){i=new WeakMap}return{has:t,get:e,remove:n,update:s,dispose:r}}function Hm(i,t){return i.groupOrder!==t.groupOrder?i.groupOrder-t.groupOrder:i.renderOrder!==t.renderOrder?i.renderOrder-t.renderOrder:i.material.id!==t.material.id?i.material.id-t.material.id:i.materialVariant!==t.materialVariant?i.materialVariant-t.materialVariant:i.z!==t.z?i.z-t.z:i.id-t.id}function Fc(i,t){return i.groupOrder!==t.groupOrder?i.groupOrder-t.groupOrder:i.renderOrder!==t.renderOrder?i.renderOrder-t.renderOrder:i.z!==t.z?t.z-i.z:i.id-t.id}function Lc(){let i=[],t=0,e=[],n=[],s=[];function r(){t=0,e.length=0,n.length=0,s.length=0}function a(h){let d=0;return h.isInstancedMesh&&(d+=2),h.isSkinnedMesh&&(d+=1),d}function o(h,d,m,S,f,p){let M=i[t];return M===void 0?(M={id:h.id,object:h,geometry:d,material:m,materialVariant:a(h),groupOrder:S,renderOrder:h.renderOrder,z:f,group:p},i[t]=M):(M.id=h.id,M.object=h,M.geometry=d,M.material=m,M.materialVariant=a(h),M.groupOrder=S,M.renderOrder=h.renderOrder,M.z=f,M.group=p),t++,M}function A(h,d,m,S,f,p,M){M.reversedDepth===!0&&(f=-f);let E=o(h,d,m,S,f,p);m.transmission>0?n.push(E):m.transparent===!0?s.push(E):e.push(E)}function l(h,d,m,S,f,p){let M=o(h,d,m,S,f,p);m.transmission>0?n.unshift(M):m.transparent===!0?s.unshift(M):e.unshift(M)}function c(h,d){e.length>1&&e.sort(h||Hm),n.length>1&&n.sort(d||Fc),s.length>1&&s.sort(d||Fc)}function u(){for(let h=t,d=i.length;h<d;h++){let m=i[h];if(m.id===null)break;m.id=null,m.object=null,m.geometry=null,m.material=null,m.group=null}}return{opaque:e,transmissive:n,transparent:s,init:r,push:A,unshift:l,finish:u,sort:c}}function Ym(){let i=new WeakMap;function t(n,s){let r=i.get(n),a;return r===void 0?(a=new Lc,i.set(n,[a])):s>=r.length?(a=new Lc,r.push(a)):a=r[s],a}function e(){i=new WeakMap}return{get:t,dispose:e}}function Xm(){let i={};return{get:function(t){if(i[t.id]!==void 0)return i[t.id];let e;switch(t.type){case"SunLight":case"DirectionalLight":e={direction:new N,color:new jt};break;case"SpotLight":e={position:new N,direction:new N,color:new jt,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case"PointLight":e={position:new N,color:new jt,distance:0,decay:0};break;case"HemisphereLight":e={direction:new N,skyColor:new jt,groundColor:new jt};break;case"RectAreaLight":e={color:new jt,position:new N,halfWidth:new N,halfHeight:new N};break}return i[t.id]=e,e}}}function Zm(){let i={};return{get:function(t){if(i[t.id]!==void 0)return i[t.id];let e;switch(t.type){case"SunLight":case"DirectionalLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new yt};break;case"SpotLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new yt};break;case"PointLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new yt,shadowCameraNear:1,shadowCameraFar:1e3};break}return i[t.id]=e,e}}}var qm=0;function Jm(i,t){return(t.castShadow?2:0)-(i.castShadow?2:0)+(t.map?1:0)-(i.map?1:0)}function Km(i){let t=new Xm,e=Zm(),n={version:0,hash:{sunLength:-1,directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numSunShadows:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],sun:[],sunShadow:[],sunShadowMap:[],sunShadowMatrix:[],sunShadowCascade:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let l=0;l<9;l++)n.probe.push(new N);let s=new N,r=new ce,a=new ce;function o(l){let c=0,u=0,h=0;for(let O=0;O<9;O++)n.probe[O].set(0,0,0);let d=0,m=0,S=0,f=0,p=0,M=0,E=0,v=0,R=0,T=0,g=0,_=0,D=0,w=0;l.sort(Jm);for(let O=0,z=l.length;O<z;O++){let I=l[O],G=I.color,q=I.intensity,V=I.distance,nt=null;if(I.shadow&&I.shadow.map&&(I.shadow.map.texture.format===ii?nt=I.shadow.map.texture:nt=I.shadow.map.depthTexture||I.shadow.map.texture),I.isAmbientLight)c+=G.r*q,u+=G.g*q,h+=G.b*q;else if(I.isLightProbe){for(let H=0;H<9;H++)n.probe[H].addScaledVector(I.sh.coefficients[H],q);w++}else if(I.isSunLight){let H=t.get(I);if(H.color.copy(I.color).multiplyScalar(I.intensity),I.castShadow){let tt=I.shadow,et=e.get(I);et.shadowIntensity=tt.intensity,et.shadowBias=tt.bias,et.shadowNormalBias=tt.normalBias,et.shadowRadius=tt.radius,et.shadowMapSize.copy(tt.mapSize).multiply(tt.getFrameExtents()),n.sunShadow[m]=et,n.sunShadowMap[m]=nt;let Et=tt.getViewportCount();for(let Lt=0;Lt<Et;Lt++)n.sunShadowMatrix[S+Lt]=tt.getMatrix(Lt),n.sunShadowCascade[S+Lt]=tt._cascadeData[Lt];S+=Et,m++}n.sun[d]=H,d++}else if(I.isDirectionalLight){let H=t.get(I);if(H.color.copy(I.color).multiplyScalar(I.intensity),I.castShadow){let tt=I.shadow,et=e.get(I);et.shadowIntensity=tt.intensity,et.shadowBias=tt.bias,et.shadowNormalBias=tt.normalBias,et.shadowRadius=tt.radius,et.shadowMapSize=tt.mapSize,n.directionalShadow[f]=et,n.directionalShadowMap[f]=nt,n.directionalShadowMatrix[f]=I.shadow.matrix,R++}n.directional[f]=H,f++}else if(I.isSpotLight){let H=t.get(I);H.position.setFromMatrixPosition(I.matrixWorld),H.color.copy(G).multiplyScalar(q),H.distance=V,H.coneCos=Math.cos(I.angle),H.penumbraCos=Math.cos(I.angle*(1-I.penumbra)),H.decay=I.decay,n.spot[M]=H;let tt=I.shadow;if(I.map&&(n.spotLightMap[_]=I.map,_++,tt.updateMatrices(I),I.castShadow&&D++),n.spotLightMatrix[M]=tt.matrix,I.castShadow){let et=e.get(I);et.shadowIntensity=tt.intensity,et.shadowBias=tt.bias,et.shadowNormalBias=tt.normalBias,et.shadowRadius=tt.radius,et.shadowMapSize=tt.mapSize,n.spotShadow[M]=et,n.spotShadowMap[M]=nt,g++}M++}else if(I.isRectAreaLight){let H=t.get(I);H.color.copy(G).multiplyScalar(q),H.halfWidth.set(I.width*.5,0,0),H.halfHeight.set(0,I.height*.5,0),n.rectArea[E]=H,E++}else if(I.isPointLight){let H=t.get(I);if(H.color.copy(I.color).multiplyScalar(I.intensity),H.distance=I.distance,H.decay=I.decay,I.castShadow){let tt=I.shadow,et=e.get(I);et.shadowIntensity=tt.intensity,et.shadowBias=tt.bias,et.shadowNormalBias=tt.normalBias,et.shadowRadius=tt.radius,et.shadowMapSize=tt.mapSize,et.shadowCameraNear=tt.camera.near,et.shadowCameraFar=tt.camera.far,n.pointShadow[p]=et,n.pointShadowMap[p]=nt,n.pointShadowMatrix[p]=I.shadow.matrix,T++}n.point[p]=H,p++}else if(I.isHemisphereLight){let H=t.get(I);H.skyColor.copy(I.color).multiplyScalar(q),H.groundColor.copy(I.groundColor).multiplyScalar(q),n.hemi[v]=H,v++}}E>0&&(i.has("OES_texture_float_linear")===!0?(n.rectAreaLTC1=vt.LTC_FLOAT_1,n.rectAreaLTC2=vt.LTC_FLOAT_2):(n.rectAreaLTC1=vt.LTC_HALF_1,n.rectAreaLTC2=vt.LTC_HALF_2)),n.ambient[0]=c,n.ambient[1]=u,n.ambient[2]=h;let U=n.hash;(U.sunLength!==d||U.directionalLength!==f||U.pointLength!==p||U.spotLength!==M||U.rectAreaLength!==E||U.hemiLength!==v||U.numSunShadows!==m||U.numDirectionalShadows!==R||U.numPointShadows!==T||U.numSpotShadows!==g||U.numSpotMaps!==_||U.numLightProbes!==w)&&(n.sun.length=d,n.directional.length=f,n.spot.length=M,n.rectArea.length=E,n.point.length=p,n.hemi.length=v,n.sunShadow.length=m,n.sunShadowMap.length=m,n.sunShadowMatrix.length=S,n.sunShadowCascade.length=S,n.directionalShadow.length=R,n.directionalShadowMap.length=R,n.directionalShadowMatrix.length=R,n.pointShadow.length=T,n.pointShadowMap.length=T,n.pointShadowMatrix.length=T,n.spotShadow.length=g,n.spotShadowMap.length=g,n.spotLightMatrix.length=g+_-D,n.spotLightMap.length=_,n.numSpotLightShadowsWithMaps=D,n.numLightProbes=w,U.sunLength=d,U.directionalLength=f,U.pointLength=p,U.spotLength=M,U.rectAreaLength=E,U.hemiLength=v,U.numSunShadows=m,U.numDirectionalShadows=R,U.numPointShadows=T,U.numSpotShadows=g,U.numSpotMaps=_,U.numLightProbes=w,n.version=qm++)}function A(l,c){let u=0,h=0,d=0,m=0,S=0,f=0,p=c.matrixWorldInverse;for(let M=0,E=l.length;M<E;M++){let v=l[M];if(v.isSunLight){let R=n.sun[u];R.direction.setFromMatrixPosition(v.matrixWorld),R.direction.transformDirection(p),u++}else if(v.isDirectionalLight){let R=n.directional[h];R.direction.setFromMatrixPosition(v.matrixWorld),s.setFromMatrixPosition(v.target.matrixWorld),R.direction.sub(s),R.direction.transformDirection(p),h++}else if(v.isSpotLight){let R=n.spot[m];R.position.setFromMatrixPosition(v.matrixWorld),R.position.applyMatrix4(p),R.direction.setFromMatrixPosition(v.matrixWorld),s.setFromMatrixPosition(v.target.matrixWorld),R.direction.sub(s),R.direction.transformDirection(p),m++}else if(v.isRectAreaLight){let R=n.rectArea[S];R.position.setFromMatrixPosition(v.matrixWorld),R.position.applyMatrix4(p),a.identity(),r.copy(v.matrixWorld),r.premultiply(p),a.extractRotation(r),R.halfWidth.set(v.width*.5,0,0),R.halfHeight.set(0,v.height*.5,0),R.halfWidth.applyMatrix4(a),R.halfHeight.applyMatrix4(a),S++}else if(v.isPointLight){let R=n.point[d];R.position.setFromMatrixPosition(v.matrixWorld),R.position.applyMatrix4(p),d++}else if(v.isHemisphereLight){let R=n.hemi[f];R.direction.setFromMatrixPosition(v.matrixWorld),R.direction.transformDirection(p),f++}}}return{setup:o,setupView:A,state:n}}function Nc(i){let t=new Km(i),e=[],n=[],s=[];function r(u){c.camera=u,e.length=0,n.length=0,s.length=0}function a(u){u.isLightProbeGrid?s.push(u):e.push(u)}function o(u){n.push(u)}function A(){t.setup(e),s.sort((u,h)=>u.priority-h.priority||u.id-h.id)}function l(u){t.setupView(e,u)}let c={lightsArray:e,shadowsArray:n,lightProbeGridArray:s,camera:null,lights:t,transmissionRenderTarget:{},textureUnits:0};return{init:r,state:c,setupLights:A,setupLightsView:l,pushLight:a,pushShadow:o}}function Qm(i){let t=new WeakMap;function e(s,r=0){let a=t.get(s),o;return a===void 0?(o=new Nc(i),t.set(s,[o])):r>=a.length?(o=new Nc(i),a.push(o)):o=a[r],o}function n(){t=new WeakMap}return{get:e,dispose:n}}var jm=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,$m=`uniform sampler2D shadow_pass;
uniform vec2 resolution;
uniform float radius;
void main() {
	const float samples = float( VSM_SAMPLES );
	float mean = 0.0;
	float squared_mean = 0.0;
	float uvStride = samples <= 1.0 ? 0.0 : 2.0 / ( samples - 1.0 );
	float uvStart = samples <= 1.0 ? 0.0 : - 1.0;
	for ( float i = 0.0; i < samples; i ++ ) {
		float uvOffset = uvStart + i * uvStride;
		#ifdef HORIZONTAL_PASS
			vec2 distribution = texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( uvOffset, 0.0 ) * radius ) / resolution ).rg;
			mean += distribution.x;
			squared_mean += distribution.y * distribution.y + distribution.x * distribution.x;
		#else
			float depth = texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( 0.0, uvOffset ) * radius ) / resolution ).r;
			mean += depth;
			squared_mean += depth * depth;
		#endif
	}
	mean = mean / samples;
	squared_mean = squared_mean / samples;
	float std_dev = sqrt( max( 0.0, squared_mean - mean * mean ) );
	gl_FragColor = vec4( mean, std_dev, 0.0, 1.0 );
}`,tg=[new N(1,0,0),new N(-1,0,0),new N(0,1,0),new N(0,-1,0),new N(0,0,1),new N(0,0,-1)],eg=[new N(0,-1,0),new N(0,-1,0),new N(0,0,1),new N(0,0,-1),new N(0,-1,0),new N(0,-1,0)],Dc=new ce,$s=new N,EA=new N;function ng(i,t,e){let n=new mi,s=new yt,r=new yt,a=new fe,o=new $r,A=new ta,l={},c=e.maxTextureSize,u={[ni]:We,[We]:ni,[ln]:ln},h=new Qe({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new yt},radius:{value:4}},vertexShader:jm,fragmentShader:$m}),d=h.clone();d.defines.HORIZONTAL_PASS=1;let m=new Xe;m.setAttribute("position",new Je(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));let S=new xe(m,h),f=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=Ws;let p=this.type;this.render=function(T,g,_){if(f.enabled===!1||f.autoUpdate===!1&&f.needsUpdate===!1||T.length===0)return;this.type===El&&(Vt("WebGLShadowMap: PCFSoftShadowMap has been removed. Using PCFShadowMap instead."),this.type=Ws);let D=i.getRenderTarget(),w=i.getActiveCubeFace(),U=i.getActiveMipmapLevel(),O=i.state;O.setBlending(vi),O.buffers.depth.getReversed()===!0?O.buffers.color.setClear(0,0,0,0):O.buffers.color.setClear(1,1,1,1),O.buffers.depth.setTest(!0),O.setScissorTest(!1);let z=p!==this.type;z&&g.traverse(function(I){I.material&&(Array.isArray(I.material)?I.material.forEach(G=>G.needsUpdate=!0):I.material.needsUpdate=!0)});for(let I=0,G=T.length;I<G;I++){let q=T[I],V=q.shadow;if(V===void 0){Vt("WebGLShadowMap:",q,"has no shadow.");continue}if(V.autoUpdate===!1&&V.needsUpdate===!1)continue;s.copy(V.mapSize);let nt=V.getFrameExtents();s.multiply(nt),r.copy(V.mapSize),(s.x>c||s.y>c)&&(s.x>c&&(r.x=Math.floor(c/nt.x),s.x=r.x*nt.x,V.mapSize.x=r.x),s.y>c&&(r.y=Math.floor(c/nt.y),s.y=r.y*nt.y,V.mapSize.y=r.y));let H=i.state.buffers.depth.getReversed();if(V.camera._reversedDepth=H,V.map===null||z===!0){if(V.map!==null&&(V.map.depthTexture!==null&&(V.map.depthTexture.dispose(),V.map.depthTexture=null),V.map.dispose()),this.type===$i){if(q.isPointLight){Vt("WebGLShadowMap: VSM shadow maps are not supported for PointLights. Use PCF or BasicShadowMap instead.");continue}V.map=new ze(s.x,s.y,{format:ii,type:yn,minFilter:Ie,magFilter:Ie,generateMipmaps:!1}),V.map.texture.name=q.name+".shadowMap",V.map.depthTexture=new gn(s.x,s.y,cn),V.map.depthTexture.name=q.name+".shadowMapDepth",V.map.depthTexture.format=Bn,V.map.depthTexture.compareFunction=null,V.map.depthTexture.minFilter=Re,V.map.depthTexture.magFilter=Re}else q.isPointLight?(V.map=new er(s.x),V.map.depthTexture=new Ls(s.x,tn)):(V.map=new ze(s.x,s.y),V.map.depthTexture=new gn(s.x,s.y,tn)),V.map.depthTexture.name=q.name+".shadowMap",V.map.depthTexture.format=Bn,this.type===Ws?(V.map.depthTexture.compareFunction=H?cA:lA,V.map.depthTexture.minFilter=Ie,V.map.depthTexture.magFilter=Ie):(V.map.depthTexture.compareFunction=null,V.map.depthTexture.minFilter=Re,V.map.depthTexture.magFilter=Re);V.camera.updateProjectionMatrix()}V.map.isWebGLCubeRenderTarget!==!0&&(V.map.width!==s.x||V.map.height!==s.y)&&V.map.setSize(s.x,s.y);let tt=V.map.isWebGLCubeRenderTarget?6:V.getViewportCount();q.isPointLight!==!0&&V.updateMatrices(q,_);let et=(V.camera.layers.mask&4294967294)!==0?V.camera.layers:_.layers;for(let Et=0;Et<tt;Et++){let Lt=V.getCamera(Et);if(q.isPointLight){let Y=V.camera,ht=V.matrix,bt=q.distance||Y.far;bt!==Y.far&&(Y.far=bt,Y.updateProjectionMatrix()),$s.setFromMatrixPosition(q.matrixWorld),Y.position.copy($s),EA.copy(Y.position),EA.add(tg[Et]),Y.up.copy(eg[Et]),Y.lookAt(EA),Y.updateMatrixWorld(),ht.makeTranslation(-$s.x,-$s.y,-$s.z),Dc.multiplyMatrices(Y.projectionMatrix,Y.matrixWorldInverse),V._frustum.setFromProjectionMatrix(Dc,Y.coordinateSystem,Y.reversedDepth)}if(V.map.isWebGLCubeRenderTarget)i.setRenderTarget(V.map,Et),i.clear();else{Et===0&&(i.setRenderTarget(V.map),i.clear());let Y=V.getViewport(Et);a.set(r.x*Y.x,r.y*Y.y,r.x*Y.z,r.y*Y.w),O.viewport(a)}n=V.getFrustum(Et),v(g,_,Lt,q,et,this.type)}V.isPointLightShadow!==!0&&this.type===$i&&M(V,_),V.needsUpdate=!1}p=this.type,f.needsUpdate=!1,i.setRenderTarget(D,w,U)};function M(T,g){let _=t.update(S);h.defines.VSM_SAMPLES!==T.blurSamples&&(h.defines.VSM_SAMPLES=T.blurSamples,d.defines.VSM_SAMPLES=T.blurSamples,h.needsUpdate=!0,d.needsUpdate=!0),T.mapPass===null?T.mapPass=new ze(s.x,s.y,{format:ii,type:yn}):(T.mapPass.width!==T.map.width||T.mapPass.height!==T.map.height)&&T.mapPass.setSize(T.map.width,T.map.height),h.uniforms.shadow_pass.value=T.map.depthTexture,h.uniforms.resolution.value.set(T.map.width,T.map.height),h.uniforms.radius.value=T.radius,i.setRenderTarget(T.mapPass),i.clear(),i.renderBufferDirect(g,null,_,h,S,null),d.uniforms.shadow_pass.value=T.mapPass.texture,d.uniforms.resolution.value.set(T.map.width,T.map.height),d.uniforms.radius.value=T.radius,i.setRenderTarget(T.map),i.clear(),i.renderBufferDirect(g,null,_,d,S,null)}function E(T,g,_,D){let w=null,U=_.isPointLight===!0?T.customDistanceMaterial:T.customDepthMaterial;if(U!==void 0)w=U;else if(w=_.isPointLight===!0?A:o,i.localClippingEnabled&&g.clipShadows===!0&&Array.isArray(g.clippingPlanes)&&g.clippingPlanes.length!==0||g.displacementMap&&g.displacementScale!==0||g.alphaMap&&g.alphaTest>0||g.map&&g.alphaTest>0||g.alphaToCoverage===!0){let O=w.uuid,z=g.uuid,I=l[O];I===void 0&&(I={},l[O]=I);let G=I[z];G===void 0&&(G=w.clone(),I[z]=G,g.addEventListener("dispose",R)),w=G}if(w.visible=g.visible,w.wireframe=g.wireframe,D===$i?w.side=g.shadowSide!==null?g.shadowSide:g.side:w.side=g.shadowSide!==null?g.shadowSide:u[g.side],w.alphaMap=g.alphaMap,w.alphaTest=g.alphaToCoverage===!0?.5:g.alphaTest,w.map=g.map,w.clipShadows=g.clipShadows,w.clippingPlanes=g.clippingPlanes,w.clipIntersection=g.clipIntersection,w.displacementMap=g.displacementMap,w.displacementScale=g.displacementScale,w.displacementBias=g.displacementBias,w.wireframeLinewidth=g.wireframeLinewidth,w.linewidth=g.linewidth,_.isPointLight===!0&&w.isMeshDistanceMaterial===!0){let O=i.properties.get(w);O.light=_}return w}function v(T,g,_,D,w,U){if(T.visible===!1)return;if(T.layers.test(w)&&(T.isMesh||T.isLine||T.isPoints)&&(T.castShadow||T.receiveShadow&&U===$i)&&(!T.frustumCulled||T.intersectsFrustum(n))){T.modelViewMatrix.multiplyMatrices(_.matrixWorldInverse,T.matrixWorld);let I=t.update(T),G=T.material;if(Array.isArray(G)){let q=I.groups;for(let V=0,nt=q.length;V<nt;V++){let H=q[V],tt=G[H.materialIndex];if(tt&&tt.visible){let et=E(T,tt,D,U);T.onBeforeShadow(i,T,g,_,I,et,H),i.renderBufferDirect(_,null,I,et,T,H),T.onAfterShadow(i,T,g,_,I,et,H)}}}else if(G.visible){let q=E(T,G,D,U);T.onBeforeShadow(i,T,g,_,I,q,null),i.renderBufferDirect(_,null,I,q,T,null),T.onAfterShadow(i,T,g,_,I,q,null)}}let z=T.children;for(let I=0,G=z.length;I<G;I++)v(z[I],g,_,D,w,U)}function R(T){T.target.removeEventListener("dispose",R);for(let _ in l){let D=l[_],w=T.target.uuid;w in D&&(D[w].dispose(),delete D[w])}}}function ig(i,t){function e(){let C=!1,j=new fe,Z=null,ft=new fe(0,0,0,0);return{setMask:function(ot){Z!==ot&&!C&&(i.colorMask(ot,ot,ot,ot),Z=ot)},setLocked:function(ot){C=ot},setClear:function(ot,ut,Pt,Kt,rt){rt===!0&&(ot*=Kt,ut*=Kt,Pt*=Kt),j.set(ot,ut,Pt,Kt),ft.equals(j)===!1&&(i.clearColor(ot,ut,Pt,Kt),ft.copy(j))},reset:function(){C=!1,Z=null,ft.set(-1,0,0,0)}}}function n(){let C=!1,j=!1,Z=null,ft=null,ot=null;return{setReversed:function(ut){if(j!==ut){let Pt=t.get("EXT_clip_control");ut?Pt.clipControlEXT(Pt.LOWER_LEFT_EXT,Pt.ZERO_TO_ONE_EXT):Pt.clipControlEXT(Pt.LOWER_LEFT_EXT,Pt.NEGATIVE_ONE_TO_ONE_EXT),j=ut;let Kt=ot;ot=null,this.setClear(Kt)}},getReversed:function(){return j},setTest:function(ut){ut?gt(i.DEPTH_TEST):Dt(i.DEPTH_TEST)},setMask:function(ut){Z!==ut&&!C&&(i.depthMask(ut),Z=ut)},setFunc:function(ut){if(j&&(ut=rc[ut]),ft!==ut){switch(ut){case Fr:i.depthFunc(i.NEVER);break;case Lr:i.depthFunc(i.ALWAYS);break;case Nr:i.depthFunc(i.LESS);break;case Vi:i.depthFunc(i.LEQUAL);break;case Dr:i.depthFunc(i.EQUAL);break;case Pr:i.depthFunc(i.GEQUAL);break;case Br:i.depthFunc(i.GREATER);break;case Or:i.depthFunc(i.NOTEQUAL);break;default:i.depthFunc(i.LEQUAL)}ft=ut}},setLocked:function(ut){C=ut},setClear:function(ut){ot!==ut&&(ot=ut,j&&(ut=1-ut),i.clearDepth(ut))},reset:function(){C=!1,Z=null,ft=null,ot=null,j=!1}}}function s(){let C=!1,j=null,Z=null,ft=null,ot=null,ut=null,Pt=null,Kt=null,rt=null;return{setTest:function(kt){C||(kt?gt(i.STENCIL_TEST):Dt(i.STENCIL_TEST))},setMask:function(kt){j!==kt&&!C&&(i.stencilMask(kt),j=kt)},setFunc:function(kt,Jt,St){(Z!==kt||ft!==Jt||ot!==St)&&(i.stencilFunc(kt,Jt,St),Z=kt,ft=Jt,ot=St)},setOp:function(kt,Jt,St){(ut!==kt||Pt!==Jt||Kt!==St)&&(i.stencilOp(kt,Jt,St),ut=kt,Pt=Jt,Kt=St)},setLocked:function(kt){C=kt},setClear:function(kt){rt!==kt&&(i.clearStencil(kt),rt=kt)},reset:function(){C=!1,j=null,Z=null,ft=null,ot=null,ut=null,Pt=null,Kt=null,rt=null}}}let r=new e,a=new n,o=new s,A={},l=new WeakMap,c={},u={},h={},d=new WeakMap,m=[],S=null,f=!1,p=null,M=null,E=null,v=null,R=null,T=null,g=null,_=new jt(0,0,0),D=0,w=!1,U=null,O=null,z=null,I=null,G=null,q=i.getParameter(i.MAX_COMBINED_TEXTURE_IMAGE_UNITS),V=!1,nt=0,H=i.getParameter(i.VERSION);H.indexOf("WebGL")!==-1?(nt=parseFloat(/^WebGL (\d)/.exec(H)[1]),V=nt>=1):H.indexOf("OpenGL ES")!==-1&&(nt=parseFloat(/^OpenGL ES (\d)/.exec(H)[1]),V=nt>=2);let tt=null,et={},Et=i.getParameter(i.SCISSOR_BOX),Lt=i.getParameter(i.VIEWPORT),Y=new fe().fromArray(Et),ht=new fe().fromArray(Lt);function bt(C,j,Z,ft){let ot=new Uint8Array(4),ut=i.createTexture();i.bindTexture(C,ut),i.texParameteri(C,i.TEXTURE_MIN_FILTER,i.NEAREST),i.texParameteri(C,i.TEXTURE_MAG_FILTER,i.NEAREST);for(let Pt=0;Pt<Z;Pt++)C===i.TEXTURE_3D||C===i.TEXTURE_2D_ARRAY?i.texImage3D(j,0,i.RGBA,1,1,ft,0,i.RGBA,i.UNSIGNED_BYTE,ot):i.texImage2D(j+Pt,0,i.RGBA,1,1,0,i.RGBA,i.UNSIGNED_BYTE,ot);return ut}let Nt={};Nt[i.TEXTURE_2D]=bt(i.TEXTURE_2D,i.TEXTURE_2D,1),Nt[i.TEXTURE_CUBE_MAP]=bt(i.TEXTURE_CUBE_MAP,i.TEXTURE_CUBE_MAP_POSITIVE_X,6),Nt[i.TEXTURE_2D_ARRAY]=bt(i.TEXTURE_2D_ARRAY,i.TEXTURE_2D_ARRAY,1,1),Nt[i.TEXTURE_3D]=bt(i.TEXTURE_3D,i.TEXTURE_3D,1,1),r.setClear(0,0,0,1),a.setClear(1),o.setClear(0),gt(i.DEPTH_TEST),a.setFunc(Vi),Mt(!1),xt(Ho),gt(i.CULL_FACE),At(vi);function gt(C){c[C]!==!0&&(i.enable(C),c[C]=!0)}function Dt(C){c[C]!==!1&&(i.disable(C),c[C]=!1)}function ae(C,j){return h[C]!==j?(i.bindFramebuffer(C,j),h[C]=j,C===i.DRAW_FRAMEBUFFER&&(h[i.FRAMEBUFFER]=j),C===i.FRAMEBUFFER&&(h[i.DRAW_FRAMEBUFFER]=j),!0):!1}function Bt(C,j){let Z=m,ft=!1;if(C){Z=d.get(j),Z===void 0&&(Z=[],d.set(j,Z));let ot=C.textures;if(Z.length!==ot.length||Z[0]!==i.COLOR_ATTACHMENT0){for(let ut=0,Pt=ot.length;ut<Pt;ut++)Z[ut]=i.COLOR_ATTACHMENT0+ut;Z.length=ot.length,ft=!0}}else Z[0]!==i.BACK&&(Z[0]=i.BACK,ft=!0);ft&&i.drawBuffers(Z)}function Wt(C){return S!==C?(i.useProgram(C),S=C,!0):!1}let Xt={[Mi]:i.FUNC_ADD,[wl]:i.FUNC_SUBTRACT,[Rl]:i.FUNC_REVERSE_SUBTRACT};Xt[Il]=i.MIN,Xt[Cl]=i.MAX;let $={[Ul]:i.ZERO,[Fl]:i.ONE,[Ll]:i.SRC_COLOR,[Zo]:i.SRC_ALPHA,[kl]:i.SRC_ALPHA_SATURATE,[Bl]:i.DST_COLOR,[Dl]:i.DST_ALPHA,[Nl]:i.ONE_MINUS_SRC_COLOR,[qo]:i.ONE_MINUS_SRC_ALPHA,[Ol]:i.ONE_MINUS_DST_COLOR,[Pl]:i.ONE_MINUS_DST_ALPHA,[Gl]:i.CONSTANT_COLOR,[Vl]:i.ONE_MINUS_CONSTANT_COLOR,[zl]:i.CONSTANT_ALPHA,[Wl]:i.ONE_MINUS_CONSTANT_ALPHA};function At(C,j,Z,ft,ot,ut,Pt,Kt,rt,kt){if(C===vi){f===!0&&(Dt(i.BLEND),f=!1);return}if(f===!1&&(gt(i.BLEND),f=!0),C!==Tl){if(C!==p||kt!==w){if((M!==Mi||R!==Mi)&&(i.blendEquation(i.FUNC_ADD),M=Mi,R=Mi),kt)switch(C){case ts:i.blendFuncSeparate(i.ONE,i.ONE_MINUS_SRC_ALPHA,i.ONE,i.ONE_MINUS_SRC_ALPHA);break;case es:i.blendFunc(i.ONE,i.ONE);break;case Yo:i.blendFuncSeparate(i.ZERO,i.ONE_MINUS_SRC_COLOR,i.ZERO,i.ONE);break;case Xo:i.blendFuncSeparate(i.DST_COLOR,i.ONE_MINUS_SRC_ALPHA,i.ZERO,i.ONE);break;default:zt("WebGLState: Invalid blending: ",C);break}else switch(C){case ts:i.blendFuncSeparate(i.SRC_ALPHA,i.ONE_MINUS_SRC_ALPHA,i.ONE,i.ONE_MINUS_SRC_ALPHA);break;case es:i.blendFuncSeparate(i.SRC_ALPHA,i.ONE,i.ONE,i.ONE);break;case Yo:zt("WebGLState: SubtractiveBlending requires material.premultipliedAlpha = true");break;case Xo:zt("WebGLState: MultiplyBlending requires material.premultipliedAlpha = true");break;default:zt("WebGLState: Invalid blending: ",C);break}E=null,v=null,T=null,g=null,_.set(0,0,0),D=0,p=C,w=kt}return}ot=ot||j,ut=ut||Z,Pt=Pt||ft,(j!==M||ot!==R)&&(i.blendEquationSeparate(Xt[j],Xt[ot]),M=j,R=ot),(Z!==E||ft!==v||ut!==T||Pt!==g)&&(i.blendFuncSeparate($[Z],$[ft],$[ut],$[Pt]),E=Z,v=ft,T=ut,g=Pt),(Kt.equals(_)===!1||rt!==D)&&(i.blendColor(Kt.r,Kt.g,Kt.b,rt),_.copy(Kt),D=rt),p=C,w=!1}function lt(C,j){C.side===ln?Dt(i.CULL_FACE):gt(i.CULL_FACE);let Z=C.side===We;j&&(Z=!Z),Mt(Z),C.blending===ts&&C.transparent===!1?At(vi):At(C.blending,C.blendEquation,C.blendSrc,C.blendDst,C.blendEquationAlpha,C.blendSrcAlpha,C.blendDstAlpha,C.blendColor,C.blendAlpha,C.premultipliedAlpha),a.setFunc(C.depthFunc),a.setTest(C.depthTest),a.setMask(C.depthWrite),r.setMask(C.colorWrite);let ft=C.stencilWrite;o.setTest(ft),ft&&(o.setMask(C.stencilWriteMask),o.setFunc(C.stencilFunc,C.stencilRef,C.stencilFuncMask),o.setOp(C.stencilFail,C.stencilZFail,C.stencilZPass)),Ct(C.polygonOffset,C.polygonOffsetFactor,C.polygonOffsetUnits),C.alphaToCoverage===!0?gt(i.SAMPLE_ALPHA_TO_COVERAGE):Dt(i.SAMPLE_ALPHA_TO_COVERAGE)}function Mt(C){U!==C&&(C?i.frontFace(i.CW):i.frontFace(i.CCW),U=C)}function xt(C){C!==_l?(gt(i.CULL_FACE),C!==O&&(C===Ho?i.cullFace(i.BACK):C===bl?i.cullFace(i.FRONT):i.cullFace(i.FRONT_AND_BACK))):Dt(i.CULL_FACE),O=C}function Ht(C){C!==z&&(V&&i.lineWidth(C),z=C)}function Ct(C,j,Z){C?(gt(i.POLYGON_OFFSET_FILL),(I!==j||G!==Z)&&(I=j,G=Z,a.getReversed()&&(j=-j,Z=-Z),i.polygonOffset(j,Z))):Dt(i.POLYGON_OFFSET_FILL)}function at(C){C?gt(i.SCISSOR_TEST):Dt(i.SCISSOR_TEST)}function wt(C){C===void 0&&(C=i.TEXTURE0+q-1),tt!==C&&(i.activeTexture(C),tt=C)}function Gt(C,j,Z){Z===void 0&&(tt===null?Z=i.TEXTURE0+q-1:Z=tt);let ft=et[Z];ft===void 0&&(ft={type:void 0,texture:void 0},et[Z]=ft),(ft.type!==C||ft.texture!==j)&&(tt!==Z&&(i.activeTexture(Z),tt=Z),i.bindTexture(C,j||Nt[C]),ft.type=C,ft.texture=j)}function L(){let C=et[tt];C!==void 0&&C.type!==void 0&&(i.bindTexture(C.type,null),C.type=void 0,C.texture=void 0)}function ge(){try{i.compressedTexImage2D(...arguments)}catch(C){zt("WebGLState:",C)}}function qt(){try{i.compressedTexImage3D(...arguments)}catch(C){zt("WebGLState:",C)}}function oe(){try{i.texSubImage2D(...arguments)}catch(C){zt("WebGLState:",C)}}function X(){try{i.texSubImage3D(...arguments)}catch(C){zt("WebGLState:",C)}}function le(){try{i.compressedTexSubImage2D(...arguments)}catch(C){zt("WebGLState:",C)}}function Ft(){try{i.compressedTexSubImage3D(...arguments)}catch(C){zt("WebGLState:",C)}}function Ot(){try{i.texStorage2D(...arguments)}catch(C){zt("WebGLState:",C)}}function b(){try{i.texStorage3D(...arguments)}catch(C){zt("WebGLState:",C)}}function x(){try{i.texImage2D(...arguments)}catch(C){zt("WebGLState:",C)}}function P(){try{i.texImage3D(...arguments)}catch(C){zt("WebGLState:",C)}}function it(C){return u[C]!==void 0?u[C]:i.getParameter(C)}function J(C,j){u[C]!==j&&(i.pixelStorei(C,j),u[C]=j)}function st(C){Y.equals(C)===!1&&(i.scissor(C.x,C.y,C.z,C.w),Y.copy(C))}function ct(C){ht.equals(C)===!1&&(i.viewport(C.x,C.y,C.z,C.w),ht.copy(C))}function K(C,j){let Z=l.get(j);Z===void 0&&(Z=new WeakMap,l.set(j,Z));let ft=Z.get(C);ft===void 0&&(ft=i.getUniformBlockIndex(j,C.name),i.uniformBlockBinding(j,ft,ft),Z.set(C,ft))}function Q(C,j,Z){let ot=l.get(j).get(C);A[ot]!==Z&&(i.bindBufferBase(i.UNIFORM_BUFFER,ot,Z),A[ot]=Z)}function dt(){i.disable(i.BLEND),i.disable(i.CULL_FACE),i.disable(i.DEPTH_TEST),i.disable(i.POLYGON_OFFSET_FILL),i.disable(i.SCISSOR_TEST),i.disable(i.STENCIL_TEST),i.disable(i.SAMPLE_ALPHA_TO_COVERAGE),i.blendEquation(i.FUNC_ADD),i.blendFunc(i.ONE,i.ZERO),i.blendFuncSeparate(i.ONE,i.ZERO,i.ONE,i.ZERO),i.blendColor(0,0,0,0),i.colorMask(!0,!0,!0,!0),i.clearColor(0,0,0,0),i.depthMask(!0),i.depthFunc(i.LESS),a.setReversed(!1),i.clearDepth(1),i.stencilMask(4294967295),i.stencilFunc(i.ALWAYS,0,4294967295),i.stencilOp(i.KEEP,i.KEEP,i.KEEP),i.clearStencil(0),i.cullFace(i.BACK),i.frontFace(i.CCW),i.polygonOffset(0,0),i.activeTexture(i.TEXTURE0),i.bindFramebuffer(i.FRAMEBUFFER,null),i.bindFramebuffer(i.DRAW_FRAMEBUFFER,null),i.bindFramebuffer(i.READ_FRAMEBUFFER,null),i.useProgram(null),i.lineWidth(1),i.scissor(0,0,i.canvas.width,i.canvas.height),i.viewport(0,0,i.canvas.width,i.canvas.height),i.pixelStorei(i.PACK_ALIGNMENT,4),i.pixelStorei(i.UNPACK_ALIGNMENT,4),i.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,!1),i.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,!1),i.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,i.BROWSER_DEFAULT_WEBGL),i.pixelStorei(i.PACK_ROW_LENGTH,0),i.pixelStorei(i.PACK_SKIP_PIXELS,0),i.pixelStorei(i.PACK_SKIP_ROWS,0),i.pixelStorei(i.UNPACK_ROW_LENGTH,0),i.pixelStorei(i.UNPACK_IMAGE_HEIGHT,0),i.pixelStorei(i.UNPACK_SKIP_PIXELS,0),i.pixelStorei(i.UNPACK_SKIP_ROWS,0),i.pixelStorei(i.UNPACK_SKIP_IMAGES,0),c={},u={},tt=null,et={},h={},A={},d=new WeakMap,m=[],S=null,f=!1,p=null,M=null,E=null,v=null,R=null,T=null,g=null,_=new jt(0,0,0),D=0,w=!1,U=null,O=null,z=null,I=null,G=null,Y.set(0,0,i.canvas.width,i.canvas.height),ht.set(0,0,i.canvas.width,i.canvas.height),r.reset(),a.reset(),o.reset()}return{buffers:{color:r,depth:a,stencil:o},enable:gt,disable:Dt,bindFramebuffer:ae,drawBuffers:Bt,useProgram:Wt,setBlending:At,setMaterial:lt,setFlipSided:Mt,setCullFace:xt,setLineWidth:Ht,setPolygonOffset:Ct,setScissorTest:at,activeTexture:wt,bindTexture:Gt,unbindTexture:L,compressedTexImage2D:ge,compressedTexImage3D:qt,texImage2D:x,texImage3D:P,pixelStorei:J,getParameter:it,updateUBOMapping:K,uniformBlockBinding:Q,texStorage2D:Ot,texStorage3D:b,texSubImage2D:oe,texSubImage3D:X,compressedTexSubImage2D:le,compressedTexSubImage3D:Ft,scissor:st,viewport:ct,reset:dt}}function sg(i,t,e,n,s,r,a){let o=t.has("WEBGL_multisampled_render_to_texture")?t.get("WEBGL_multisampled_render_to_texture"):null,A=typeof navigator>"u"?!1:/OculusBrowser/g.test(navigator.userAgent),l=new yt,c=new WeakMap,u=new Set,h,d=new WeakMap,m=new Set,S=new FinalizationRegistry(b=>m.delete(b)),f=!1;try{f=typeof OffscreenCanvas<"u"&&new OffscreenCanvas(1,1).getContext("2d")!==null}catch{}function p(b,x){return f?new OffscreenCanvas(b,x):Ts("canvas")}function M(b,x,P){let it=1,J=Ot(b);if((J.width>P||J.height>P)&&(it=P/Math.max(J.width,J.height)),it<1)if(typeof HTMLImageElement<"u"&&b instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&b instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&b instanceof ImageBitmap||typeof VideoFrame<"u"&&b instanceof VideoFrame){let st=Math.floor(it*J.width),ct=Math.floor(it*J.height);h===void 0&&(h=p(st,ct));let K=x?p(st,ct):h;return K.width=st,K.height=ct,K.getContext("2d").drawImage(b,0,0,st,ct),Vt("WebGLRenderer: Texture has been resized from ("+J.width+"x"+J.height+") to ("+st+"x"+ct+")."),K}else return"data"in b&&Vt("WebGLRenderer: Image in DataTexture is too big ("+J.width+"x"+J.height+")."),b;return b}function E(b){return b.generateMipmaps}function v(b){i.generateMipmap(b)}function R(b){return b.isWebGLCubeRenderTarget?i.TEXTURE_CUBE_MAP:b.isWebGL3DRenderTarget?i.TEXTURE_3D:b.isWebGLArrayRenderTarget||b.isCompressedArrayTexture?i.TEXTURE_2D_ARRAY:i.TEXTURE_2D}function T(b,x,P,it,J,st=!1){if(b!==null){if(i[b]!==void 0)return i[b];Vt("WebGLRenderer: Attempt to use non-existing WebGL internal format '"+b+"'")}let ct;it&&(ct=t.get("EXT_texture_norm16"),ct||Vt("WebGLRenderer: Unable to use normalized textures without EXT_texture_norm16 extension"));let K=x;if(x===i.RED&&(P===i.FLOAT&&(K=i.R32F),P===i.HALF_FLOAT&&(K=i.R16F),P===i.UNSIGNED_BYTE&&(K=i.R8),P===i.UNSIGNED_SHORT&&ct&&(K=ct.R16_EXT),P===i.SHORT&&ct&&(K=ct.R16_SNORM_EXT)),x===i.RED_INTEGER&&(P===i.UNSIGNED_BYTE&&(K=i.R8UI),P===i.UNSIGNED_SHORT&&(K=i.R16UI),P===i.UNSIGNED_INT&&(K=i.R32UI),P===i.BYTE&&(K=i.R8I),P===i.SHORT&&(K=i.R16I),P===i.INT&&(K=i.R32I)),x===i.RG&&(P===i.FLOAT&&(K=i.RG32F),P===i.HALF_FLOAT&&(K=i.RG16F),P===i.UNSIGNED_BYTE&&(K=i.RG8),P===i.UNSIGNED_SHORT&&ct&&(K=ct.RG16_EXT),P===i.SHORT&&ct&&(K=ct.RG16_SNORM_EXT)),x===i.RG_INTEGER&&(P===i.UNSIGNED_BYTE&&(K=i.RG8UI),P===i.UNSIGNED_SHORT&&(K=i.RG16UI),P===i.UNSIGNED_INT&&(K=i.RG32UI),P===i.BYTE&&(K=i.RG8I),P===i.SHORT&&(K=i.RG16I),P===i.INT&&(K=i.RG32I)),x===i.RGB_INTEGER&&(P===i.UNSIGNED_BYTE&&(K=i.RGB8UI),P===i.UNSIGNED_SHORT&&(K=i.RGB16UI),P===i.UNSIGNED_INT&&(K=i.RGB32UI),P===i.BYTE&&(K=i.RGB8I),P===i.SHORT&&(K=i.RGB16I),P===i.INT&&(K=i.RGB32I)),x===i.RGBA_INTEGER&&(P===i.UNSIGNED_BYTE&&(K=i.RGBA8UI),P===i.UNSIGNED_SHORT&&(K=i.RGBA16UI),P===i.UNSIGNED_INT&&(K=i.RGBA32UI),P===i.BYTE&&(K=i.RGBA8I),P===i.SHORT&&(K=i.RGBA16I),P===i.INT&&(K=i.RGBA32I)),x===i.RGB&&(P===i.UNSIGNED_SHORT&&ct&&(K=ct.RGB16_EXT),P===i.SHORT&&ct&&(K=ct.RGB16_SNORM_EXT),P===i.UNSIGNED_INT_5_9_9_9_REV&&(K=i.RGB9_E5),P===i.UNSIGNED_INT_10F_11F_11F_REV&&(K=i.R11F_G11F_B10F)),x===i.RGBA){let Q=st?bs:ne.getTransfer(J);P===i.FLOAT&&(K=i.RGBA32F),P===i.HALF_FLOAT&&(K=i.RGBA16F),P===i.UNSIGNED_BYTE&&(K=Q===re?i.SRGB8_ALPHA8:i.RGBA8),P===i.UNSIGNED_SHORT&&ct&&(K=ct.RGBA16_EXT),P===i.SHORT&&ct&&(K=ct.RGBA16_SNORM_EXT),P===i.UNSIGNED_SHORT_4_4_4_4&&(K=i.RGBA4),P===i.UNSIGNED_SHORT_5_5_5_1&&(K=i.RGB5_A1)}return(K===i.R16F||K===i.R32F||K===i.RG16F||K===i.RG32F||K===i.RGBA16F||K===i.RGBA32F)&&t.get("EXT_color_buffer_float"),K}function g(b,x){let P;return b?x===null||x===tn||x===bi?P=i.DEPTH24_STENCIL8:x===cn?P=i.DEPTH32F_STENCIL8:x===is&&(P=i.DEPTH24_STENCIL8,Vt("DepthTexture: 16 bit depth attachment is not supported with stencil. Using 24-bit attachment.")):x===null||x===tn||x===bi?P=i.DEPTH_COMPONENT24:x===cn?P=i.DEPTH_COMPONENT32F:x===is&&(P=i.DEPTH_COMPONENT16),P}function _(b,x){return E(b)===!0||b.isFramebufferTexture&&b.minFilter!==Re&&b.minFilter!==Ie?Math.log2(Math.max(x.width,x.height))+1:b.mipmaps.length>0?b.mipmaps.length:b.isCompressedTexture&&Array.isArray(b.image)?x.mipmaps.length:1}function D(b){let x=new WeakRef(b);n.get(b).__ref=x,m.add(x),S.register(b,x,x)}function w(b){let x=n.get(b).__ref;x!==void 0&&(m.delete(x),S.unregister(x))}function U(b){z(b.target)}function O(b){I(b.target)}function z(b){b.removeEventListener("dispose",U),w(b),q(b),b.isVideoTexture&&c.delete(b),b.isHTMLTexture&&u.delete(b)}function I(b){b.removeEventListener("dispose",O),w(b),nt(b)}function G(){for(let b of m){let x=b.deref();x!==void 0&&(x.isRenderTarget===!0?I(x):z(x))}m.clear(),u.clear()}function q(b){let x=n.get(b);if(x.__webglInit===void 0)return;let P=b.source,it=d.get(P);if(it){let J=it[x.__cacheKey];J.usedTimes--,J.usedTimes===0&&V(b),Object.keys(it).length===0&&d.delete(P)}n.remove(b)}function V(b){let x=n.get(b);i.deleteTexture(x.__webglTexture);let P=b.source,it=d.get(P);delete it[x.__cacheKey],a.memory.textures--}function nt(b){let x=n.get(b);x.__depthDisposeCallback&&x.__depthDisposeCallback();let P=b.depthTexture;if(P&&P.renderTarget===b&&z(P),b.isWebGLCubeRenderTarget)for(let J=0;J<6;J++){if(Array.isArray(x.__webglFramebuffer[J]))for(let st=0;st<x.__webglFramebuffer[J].length;st++)i.deleteFramebuffer(x.__webglFramebuffer[J][st]);else i.deleteFramebuffer(x.__webglFramebuffer[J]);x.__webglDepthbuffer&&i.deleteRenderbuffer(x.__webglDepthbuffer[J])}else{if(Array.isArray(x.__webglFramebuffer))for(let J=0;J<x.__webglFramebuffer.length;J++)i.deleteFramebuffer(x.__webglFramebuffer[J]);else i.deleteFramebuffer(x.__webglFramebuffer);if(x.__webglDepthbuffer&&i.deleteRenderbuffer(x.__webglDepthbuffer),x.__webglMultisampledFramebuffer&&i.deleteFramebuffer(x.__webglMultisampledFramebuffer),x.__webglColorRenderbuffer)for(let J=0;J<x.__webglColorRenderbuffer.length;J++)x.__webglColorRenderbuffer[J]&&i.deleteRenderbuffer(x.__webglColorRenderbuffer[J]);x.__webglDepthRenderbuffer&&i.deleteRenderbuffer(x.__webglDepthRenderbuffer)}let it=b.textures;for(let J=0,st=it.length;J<st;J++){let ct=n.get(it[J]);ct.__webglTexture&&(i.deleteTexture(ct.__webglTexture),a.memory.textures--),n.remove(it[J])}n.remove(b)}let H=0;function tt(){H=0}function et(){return H}function Et(b){H=b}function Lt(){let b=H;return b>=s.maxTextures&&Vt("WebGLTextures: Trying to use "+(b+1)+" texture units while this GPU supports only "+s.maxTextures),H+=1,b}function Y(b){let x=[];return x.push(b.wrapS),x.push(b.wrapT),x.push(b.wrapR||0),x.push(b.magFilter),x.push(b.minFilter),x.push(b.anisotropy),x.push(b.internalFormat),x.push(b.format),x.push(b.type),x.push(b.generateMipmaps),x.push(b.mipmapsAutoUpdate),x.push(b.premultiplyAlpha),x.push(b.flipY),x.push(b.unpackAlignment),x.push(b.colorSpace),x.join()}function ht(b,x){let P=n.get(b);if(b.isVideoTexture&&le(b),b.isRenderTargetTexture===!1&&b.isExternalTexture!==!0&&b.version>0&&P.__version!==b.version){let it=b.image;if(it===null)Vt("WebGLRenderer: Texture marked for update but no image data found.");else if(it.complete===!1)Vt("WebGLRenderer: Texture marked for update but image is incomplete");else{lt(P,b,x);return}}else b.isExternalTexture&&(P.__webglTexture=b.sourceTexture?b.sourceTexture:null);e.bindTexture(i.TEXTURE_2D,P.__webglTexture,i.TEXTURE0+x)}function bt(b,x){let P=n.get(b);if(b.isRenderTargetTexture===!1&&b.version>0&&P.__version!==b.version){lt(P,b,x);return}else b.isExternalTexture&&(P.__webglTexture=b.sourceTexture?b.sourceTexture:null);e.bindTexture(i.TEXTURE_2D_ARRAY,P.__webglTexture,i.TEXTURE0+x)}function Nt(b,x){let P=n.get(b);if(b.isRenderTargetTexture===!1&&b.version>0&&P.__version!==b.version){lt(P,b,x);return}e.bindTexture(i.TEXTURE_3D,P.__webglTexture,i.TEXTURE0+x)}function gt(b,x){let P=n.get(b);if(b.version>0&&P.__version!==b.version){Mt(P,b,x);return}e.bindTexture(i.TEXTURE_CUBE_MAP,P.__webglTexture,i.TEXTURE0+x)}let Dt={[zi]:i.REPEAT,[_n]:i.CLAMP_TO_EDGE,[kr]:i.MIRRORED_REPEAT},ae={[Re]:i.NEAREST,[Xl]:i.NEAREST_MIPMAP_NEAREST,[Ys]:i.NEAREST_MIPMAP_LINEAR,[Ie]:i.LINEAR,[ma]:i.LINEAR_MIPMAP_NEAREST,[$e]:i.LINEAR_MIPMAP_LINEAR},Bt={[Kl]:i.NEVER,[hA]:i.ALWAYS,[Ql]:i.LESS,[lA]:i.LEQUAL,[jl]:i.EQUAL,[cA]:i.GEQUAL,[$l]:i.GREATER,[tc]:i.NOTEQUAL};function Wt(b,x){if(x.type===cn&&t.has("OES_texture_float_linear")===!1&&(x.magFilter===Ie||x.magFilter===ma||x.magFilter===Ys||x.magFilter===$e||x.minFilter===Ie||x.minFilter===ma||x.minFilter===Ys||x.minFilter===$e)&&Vt("WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device."),i.texParameteri(b,i.TEXTURE_WRAP_S,Dt[x.wrapS]),i.texParameteri(b,i.TEXTURE_WRAP_T,Dt[x.wrapT]),(b===i.TEXTURE_3D||b===i.TEXTURE_2D_ARRAY)&&i.texParameteri(b,i.TEXTURE_WRAP_R,Dt[x.wrapR]),i.texParameteri(b,i.TEXTURE_MAG_FILTER,ae[x.magFilter]),i.texParameteri(b,i.TEXTURE_MIN_FILTER,ae[x.minFilter]),x.compareFunction&&(i.texParameteri(b,i.TEXTURE_COMPARE_MODE,i.COMPARE_REF_TO_TEXTURE),i.texParameteri(b,i.TEXTURE_COMPARE_FUNC,Bt[x.compareFunction])),t.has("EXT_texture_filter_anisotropic")===!0){if(x.magFilter===Re||x.minFilter!==Ys&&x.minFilter!==$e||x.type===cn&&t.has("OES_texture_float_linear")===!1)return;if(x.anisotropy>1||n.get(x).__currentAnisotropy){let P=t.get("EXT_texture_filter_anisotropic");i.texParameterf(b,P.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(x.anisotropy,s.getMaxAnisotropy())),n.get(x).__currentAnisotropy=x.anisotropy}}}function Xt(b,x){let P=!1;b.__webglInit===void 0&&(b.__webglInit=!0,x.addEventListener("dispose",U),D(x));let it=x.source,J=d.get(it);J===void 0&&(J={},d.set(it,J));let st=Y(x);if(st!==b.__cacheKey){J[st]===void 0&&(J[st]={texture:i.createTexture(),usedTimes:0},a.memory.textures++,P=!0),J[st].usedTimes++;let ct=J[b.__cacheKey];ct!==void 0&&(J[b.__cacheKey].usedTimes--,ct.usedTimes===0&&V(x)),b.__cacheKey=st,b.__webglTexture=J[st].texture}return P}function $(b,x,P){return Math.floor(Math.floor(b/P)/x)}function At(b,x,P,it){let st=b.updateRanges;if(st.length===0)e.texSubImage2D(i.TEXTURE_2D,0,0,0,x.width,x.height,P,it,x.data);else{st.sort((C,j)=>C.start-j.start);let ct=0;for(let C=1;C<st.length;C++){let j=st[ct],Z=st[C],ft=j.start+j.count,ot=$(Z.start,x.width,4),ut=$(j.start,x.width,4);Z.start<=ft+1&&ot===ut&&$(Z.start+Z.count-1,x.width,4)===ot?j.count=Math.max(j.count,Z.start+Z.count-j.start):(++ct,st[ct]=Z)}st.length=ct+1;let K=e.getParameter(i.UNPACK_ROW_LENGTH),Q=e.getParameter(i.UNPACK_SKIP_PIXELS),dt=e.getParameter(i.UNPACK_SKIP_ROWS);e.pixelStorei(i.UNPACK_ROW_LENGTH,x.width);for(let C=0,j=st.length;C<j;C++){let Z=st[C],ft=Math.floor(Z.start/4),ot=Math.ceil(Z.count/4),ut=ft%x.width,Pt=Math.floor(ft/x.width),Kt=ot,rt=1;e.pixelStorei(i.UNPACK_SKIP_PIXELS,ut),e.pixelStorei(i.UNPACK_SKIP_ROWS,Pt),e.texSubImage2D(i.TEXTURE_2D,0,ut,Pt,Kt,rt,P,it,x.data)}b.clearUpdateRanges(),e.pixelStorei(i.UNPACK_ROW_LENGTH,K),e.pixelStorei(i.UNPACK_SKIP_PIXELS,Q),e.pixelStorei(i.UNPACK_SKIP_ROWS,dt)}}function lt(b,x,P){let it=i.TEXTURE_2D;(x.isDataArrayTexture||x.isCompressedArrayTexture)&&(it=i.TEXTURE_2D_ARRAY),x.isData3DTexture&&(it=i.TEXTURE_3D);let J=Xt(b,x),st=x.source;e.bindTexture(it,b.__webglTexture,i.TEXTURE0+P);let ct=n.get(st);if(st.version!==ct.__version||J===!0){if(e.activeTexture(i.TEXTURE0+P),(typeof ImageBitmap<"u"&&x.image instanceof ImageBitmap)===!1){let rt=ne.getPrimaries(ne.workingColorSpace),kt=x.colorSpace===Sn?null:ne.getPrimaries(x.colorSpace),Jt=x.colorSpace===Sn||rt===kt?i.NONE:i.BROWSER_DEFAULT_WEBGL;e.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,x.flipY),e.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,x.premultiplyAlpha),e.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,Jt)}e.pixelStorei(i.UNPACK_ALIGNMENT,x.unpackAlignment);let Q=M(x.image,!1,s.maxTextureSize);Q=Ft(x,Q);let dt=r.convert(x.format,x.colorSpace),C=r.convert(x.type),j=T(x.internalFormat,dt,C,x.normalized,x.colorSpace,x.isVideoTexture);Wt(it,x);let Z,ft=x.mipmaps,ot=x.isVideoTexture!==!0,ut=ct.__version===void 0||J===!0,Pt=st.dataReady,Kt=_(x,Q);if(x.isDepthTexture)j=g(x.format===Vn,x.type),ut&&(ot?e.texStorage2D(i.TEXTURE_2D,1,j,Q.width,Q.height):e.texImage2D(i.TEXTURE_2D,0,j,Q.width,Q.height,0,dt,C,null));else if(x.isDataTexture)if(ft.length>0){ot&&ut&&e.texStorage2D(i.TEXTURE_2D,Kt,j,ft[0].width,ft[0].height);for(let rt=0,kt=ft.length;rt<kt;rt++)Z=ft[rt],ot?Pt&&e.texSubImage2D(i.TEXTURE_2D,rt,0,0,Z.width,Z.height,dt,C,Z.data):e.texImage2D(i.TEXTURE_2D,rt,j,Z.width,Z.height,0,dt,C,Z.data);x.generateMipmaps=!1}else ot?(ut&&e.texStorage2D(i.TEXTURE_2D,Kt,j,Q.width,Q.height),Pt&&At(x,Q,dt,C)):e.texImage2D(i.TEXTURE_2D,0,j,Q.width,Q.height,0,dt,C,Q.data);else if(x.isCompressedTexture)if(x.isCompressedArrayTexture){ot&&ut&&e.texStorage3D(i.TEXTURE_2D_ARRAY,Kt,j,ft[0].width,ft[0].height,Q.depth);for(let rt=0,kt=ft.length;rt<kt;rt++)if(Z=ft[rt],x.format!==en)if(dt!==null)if(ot){if(Pt)if(x.layerUpdates.size>0){let Jt=xA(Z.width,Z.height,x.format,x.type);for(let St of x.layerUpdates){let Ae=Z.data.subarray(St*Jt/Z.data.BYTES_PER_ELEMENT,(St+1)*Jt/Z.data.BYTES_PER_ELEMENT);e.compressedTexSubImage3D(i.TEXTURE_2D_ARRAY,rt,0,0,St,Z.width,Z.height,1,dt,Ae)}}else e.compressedTexSubImage3D(i.TEXTURE_2D_ARRAY,rt,0,0,0,Z.width,Z.height,Q.depth,dt,Z.data)}else e.compressedTexImage3D(i.TEXTURE_2D_ARRAY,rt,j,Z.width,Z.height,Q.depth,0,Z.data,0,0);else Vt("WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()");else ot?Pt&&e.texSubImage3D(i.TEXTURE_2D_ARRAY,rt,0,0,0,Z.width,Z.height,Q.depth,dt,C,Z.data):e.texImage3D(i.TEXTURE_2D_ARRAY,rt,j,Z.width,Z.height,Q.depth,0,dt,C,Z.data);x.layerUpdates.size>0&&x.clearLayerUpdates()}else{ot&&ut&&e.texStorage2D(i.TEXTURE_2D,Kt,j,ft[0].width,ft[0].height);for(let rt=0,kt=ft.length;rt<kt;rt++)Z=ft[rt],x.format!==en?dt!==null?ot?Pt&&e.compressedTexSubImage2D(i.TEXTURE_2D,rt,0,0,Z.width,Z.height,dt,Z.data):e.compressedTexImage2D(i.TEXTURE_2D,rt,j,Z.width,Z.height,0,Z.data):Vt("WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()"):ot?Pt&&e.texSubImage2D(i.TEXTURE_2D,rt,0,0,Z.width,Z.height,dt,C,Z.data):e.texImage2D(i.TEXTURE_2D,rt,j,Z.width,Z.height,0,dt,C,Z.data)}else if(x.isDataArrayTexture)if(ot){if(ut&&e.texStorage3D(i.TEXTURE_2D_ARRAY,Kt,j,Q.width,Q.height,Q.depth),Pt)if(x.layerUpdates.size>0){let rt=xA(Q.width,Q.height,x.format,x.type);for(let kt of x.layerUpdates){let Jt=Q.data.subarray(kt*rt/Q.data.BYTES_PER_ELEMENT,(kt+1)*rt/Q.data.BYTES_PER_ELEMENT);e.texSubImage3D(i.TEXTURE_2D_ARRAY,0,0,0,kt,Q.width,Q.height,1,dt,C,Jt)}x.clearLayerUpdates()}else e.texSubImage3D(i.TEXTURE_2D_ARRAY,0,0,0,0,Q.width,Q.height,Q.depth,dt,C,Q.data)}else e.texImage3D(i.TEXTURE_2D_ARRAY,0,j,Q.width,Q.height,Q.depth,0,dt,C,Q.data);else if(x.isData3DTexture)ot?(ut&&e.texStorage3D(i.TEXTURE_3D,Kt,j,Q.width,Q.height,Q.depth),Pt&&e.texSubImage3D(i.TEXTURE_3D,0,0,0,0,Q.width,Q.height,Q.depth,dt,C,Q.data)):e.texImage3D(i.TEXTURE_3D,0,j,Q.width,Q.height,Q.depth,0,dt,C,Q.data);else if(x.isFramebufferTexture){if(ut)if(ot)e.texStorage2D(i.TEXTURE_2D,Kt,j,Q.width,Q.height);else{let rt=Q.width,kt=Q.height;for(let Jt=0;Jt<Kt;Jt++)e.texImage2D(i.TEXTURE_2D,Jt,j,rt,kt,0,dt,C,null),rt>>=1,kt>>=1}}else if(x.isHTMLTexture){if("texElementImage2D"in i){let rt=i.canvas;if(rt.hasAttribute("layoutsubtree")||rt.setAttribute("layoutsubtree","true"),Q.parentNode!==rt){rt.appendChild(Q),u.add(x),rt.onpaint=kt=>{let Jt=kt.changedElements;for(let St of u)Jt.includes(St.image)&&(St.needsUpdate=!0)},rt.requestPaint();return}if(i.texElementImage2D.length===3)i.texElementImage2D(i.TEXTURE_2D,i.RGBA8,Q);else{let Jt=i.RGBA,St=i.RGBA,Ae=i.UNSIGNED_BYTE;i.texElementImage2D(i.TEXTURE_2D,0,Jt,St,Ae,Q)}i.texParameteri(i.TEXTURE_2D,i.TEXTURE_MIN_FILTER,i.LINEAR),i.texParameteri(i.TEXTURE_2D,i.TEXTURE_WRAP_S,i.CLAMP_TO_EDGE),i.texParameteri(i.TEXTURE_2D,i.TEXTURE_WRAP_T,i.CLAMP_TO_EDGE)}}else if(ft.length>0){if(ot&&ut){let rt=Ot(ft[0]);e.texStorage2D(i.TEXTURE_2D,Kt,j,rt.width,rt.height)}for(let rt=0,kt=ft.length;rt<kt;rt++)Z=ft[rt],ot?Pt&&e.texSubImage2D(i.TEXTURE_2D,rt,0,0,dt,C,Z):e.texImage2D(i.TEXTURE_2D,rt,j,dt,C,Z);x.generateMipmaps=!1}else if(ot){if(ut){let rt=Ot(Q);e.texStorage2D(i.TEXTURE_2D,Kt,j,rt.width,rt.height)}Pt&&e.texSubImage2D(i.TEXTURE_2D,0,0,0,dt,C,Q)}else e.texImage2D(i.TEXTURE_2D,0,j,dt,C,Q);E(x)&&x.mipmapsAutoUpdate===!0&&v(it),ct.__version=st.version,x.onUpdate&&x.onUpdate(x)}b.__version=x.version}function Mt(b,x,P){if(x.image.length!==6)return;let it=Xt(b,x),J=x.source;e.bindTexture(i.TEXTURE_CUBE_MAP,b.__webglTexture,i.TEXTURE0+P);let st=n.get(J);if(J.version!==st.__version||it===!0){e.activeTexture(i.TEXTURE0+P);let ct=ne.getPrimaries(ne.workingColorSpace),K=x.colorSpace===Sn?null:ne.getPrimaries(x.colorSpace),Q=x.colorSpace===Sn||ct===K?i.NONE:i.BROWSER_DEFAULT_WEBGL;e.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,x.flipY),e.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,x.premultiplyAlpha),e.pixelStorei(i.UNPACK_ALIGNMENT,x.unpackAlignment),e.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,Q);let dt=x.isCompressedTexture||x.image[0].isCompressedTexture,C=x.image[0]&&x.image[0].isDataTexture,j=[];for(let St=0;St<6;St++)!dt&&!C?j[St]=M(x.image[St],!0,s.maxCubemapSize):j[St]=C?x.image[St].image:x.image[St],j[St]=Ft(x,j[St]);let Z=j[0],ft=r.convert(x.format,x.colorSpace),ot=r.convert(x.type),ut=T(x.internalFormat,ft,ot,x.normalized,x.colorSpace),Pt=x.isVideoTexture!==!0,Kt=st.__version===void 0||it===!0,rt=J.dataReady,kt=_(x,Z);Wt(i.TEXTURE_CUBE_MAP,x);let Jt;if(x.isDepthTexture){if(ut=g(x.format===Vn,x.type),Kt)if(Pt)e.texStorage2D(i.TEXTURE_CUBE_MAP,1,ut,Z.width,Z.height);else for(let St=0;St<6;St++)e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,0,ut,Z.width,Z.height,0,ft,ot,null)}else if(dt){Pt&&Kt&&e.texStorage2D(i.TEXTURE_CUBE_MAP,kt,ut,Z.width,Z.height);for(let St=0;St<6;St++){Jt=j[St].mipmaps;for(let Ae=0;Ae<Jt.length;Ae++){let Ee=Jt[Ae];x.format!==en?ft!==null?Pt?rt&&e.compressedTexSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae,0,0,Ee.width,Ee.height,ft,Ee.data):e.compressedTexImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae,ut,Ee.width,Ee.height,0,Ee.data):Vt("WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()"):Pt?rt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae,0,0,Ee.width,Ee.height,ft,ot,Ee.data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae,ut,Ee.width,Ee.height,0,ft,ot,Ee.data)}}}else{if(Jt=x.mipmaps,Pt&&Kt){Jt.length>0&&kt++;let St=Ot(j[0]);e.texStorage2D(i.TEXTURE_CUBE_MAP,kt,ut,St.width,St.height)}for(let St=0;St<6;St++)if(C){Pt?rt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,0,0,0,j[St].width,j[St].height,ft,ot,j[St].data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,0,ut,j[St].width,j[St].height,0,ft,ot,j[St].data);for(let Ae=0;Ae<Jt.length;Ae++){let Hn=Jt[Ae].image[St].image;Pt?rt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae+1,0,0,Hn.width,Hn.height,ft,ot,Hn.data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae+1,ut,Hn.width,Hn.height,0,ft,ot,Hn.data)}}else{Pt?rt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,0,0,0,ft,ot,j[St]):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,0,ut,ft,ot,j[St]);for(let Ae=0;Ae<Jt.length;Ae++){let Ee=Jt[Ae];Pt?rt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae+1,0,0,ft,ot,Ee.image[St]):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+St,Ae+1,ut,ft,ot,Ee.image[St])}}}E(x)&&x.mipmapsAutoUpdate===!0&&v(i.TEXTURE_CUBE_MAP),st.__version=J.version,x.onUpdate&&x.onUpdate(x)}b.__version=x.version}function xt(b,x,P,it,J,st){let ct=r.convert(P.format,P.colorSpace),K=r.convert(P.type),Q=T(P.internalFormat,ct,K,P.normalized,P.colorSpace),dt=n.get(x),C=n.get(P);if(C.__renderTarget=x,!dt.__hasExternalTextures){let j=Math.max(1,x.width>>st),Z=Math.max(1,x.height>>st);J===i.TEXTURE_3D||J===i.TEXTURE_2D_ARRAY?e.texImage3D(J,st,Q,j,Z,x.depth,0,ct,K,null):e.texImage2D(J,st,Q,j,Z,0,ct,K,null)}e.bindFramebuffer(i.FRAMEBUFFER,b),X(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,it,J,C.__webglTexture,0,oe(x)):(J===i.TEXTURE_2D||J>=i.TEXTURE_CUBE_MAP_POSITIVE_X&&J<=i.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&i.framebufferTexture2D(i.FRAMEBUFFER,it,J,C.__webglTexture,st),e.bindFramebuffer(i.FRAMEBUFFER,null)}function Ht(b,x,P){if(i.bindRenderbuffer(i.RENDERBUFFER,b),x.depthBuffer){let it=x.depthTexture,J=it&&it.isDepthTexture?it.type:null,st=g(x.stencilBuffer,J),ct=x.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;X(x)?o.renderbufferStorageMultisampleEXT(i.RENDERBUFFER,oe(x),st,x.width,x.height):P?i.renderbufferStorageMultisample(i.RENDERBUFFER,oe(x),st,x.width,x.height):i.renderbufferStorage(i.RENDERBUFFER,st,x.width,x.height),i.framebufferRenderbuffer(i.FRAMEBUFFER,ct,i.RENDERBUFFER,b)}else{let it=x.textures;for(let J=0;J<it.length;J++){let st=it[J],ct=r.convert(st.format,st.colorSpace),K=r.convert(st.type),Q=T(st.internalFormat,ct,K,st.normalized,st.colorSpace);X(x)?o.renderbufferStorageMultisampleEXT(i.RENDERBUFFER,oe(x),Q,x.width,x.height):P?i.renderbufferStorageMultisample(i.RENDERBUFFER,oe(x),Q,x.width,x.height):i.renderbufferStorage(i.RENDERBUFFER,Q,x.width,x.height)}}i.bindRenderbuffer(i.RENDERBUFFER,null)}function Ct(b,x,P){let it=x.isWebGLCubeRenderTarget===!0;if(e.bindFramebuffer(i.FRAMEBUFFER,b),!(x.depthTexture&&x.depthTexture.isDepthTexture))throw new Error("THREE.WebGLTextures: renderTarget.depthTexture must be an instance of THREE.DepthTexture.");let J=n.get(x.depthTexture);J.__renderTarget=x;let st=it?x.depthTexture.image[0]:x.depthTexture.image;(!J.__webglTexture||st.width!==x.width||st.height!==x.height)&&(st.width=x.width,st.height=x.height,x.depthTexture.needsUpdate=!0),it?gt(x.depthTexture,0):ht(x.depthTexture,0);let ct=J.__webglTexture,K=oe(x),Q=it?i.TEXTURE_CUBE_MAP_POSITIVE_X+P:i.TEXTURE_2D,dt=x.depthTexture.format===Vn?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;if(x.depthTexture.format===Bn)X(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,dt,Q,ct,0,K):i.framebufferTexture2D(i.FRAMEBUFFER,dt,Q,ct,0);else if(x.depthTexture.format===Vn)X(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,dt,Q,ct,0,K):i.framebufferTexture2D(i.FRAMEBUFFER,dt,Q,ct,0);else throw new Error("THREE.WebGLTextures: Unknown depthTexture format.")}function at(b){let x=n.get(b),P=b.isWebGLCubeRenderTarget===!0;if(x.__boundDepthTexture!==b.depthTexture){let it=b.depthTexture;if(x.__depthDisposeCallback&&x.__depthDisposeCallback(),it){let J=()=>{delete x.__boundDepthTexture,delete x.__depthDisposeCallback,it.removeEventListener("dispose",J)};it.addEventListener("dispose",J),x.__depthDisposeCallback=J}x.__boundDepthTexture=it}if(b.depthTexture&&!x.__autoAllocateDepthBuffer)if(P)for(let it=0;it<6;it++)Ct(x.__webglFramebuffer[it],b,it);else b.texture.mipmaps.length>0?Ct(x.__webglFramebuffer[0],b,0):Ct(x.__webglFramebuffer,b,0);else if(P){x.__webglDepthbuffer=[];for(let it=0;it<6;it++)if(e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer[it]),x.__webglDepthbuffer[it]===void 0)x.__webglDepthbuffer[it]=i.createRenderbuffer(),Ht(x.__webglDepthbuffer[it],b,!1);else{let J=b.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,st=x.__webglDepthbuffer[it];i.bindRenderbuffer(i.RENDERBUFFER,st),i.framebufferRenderbuffer(i.FRAMEBUFFER,J,i.RENDERBUFFER,st)}}else if(b.texture.mipmaps.length>0?e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer[0]):e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer),x.__webglDepthbuffer===void 0)x.__webglDepthbuffer=i.createRenderbuffer(),Ht(x.__webglDepthbuffer,b,!1);else{let J=b.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,st=x.__webglDepthbuffer;i.bindRenderbuffer(i.RENDERBUFFER,st),i.framebufferRenderbuffer(i.FRAMEBUFFER,J,i.RENDERBUFFER,st)}e.bindFramebuffer(i.FRAMEBUFFER,null)}function wt(b,x,P){let it=n.get(b);x!==void 0&&xt(it.__webglFramebuffer,b,b.texture,i.COLOR_ATTACHMENT0,i.TEXTURE_2D,0),P!==void 0&&at(b)}function Gt(b){let x=b.texture,P=n.get(b),it=n.get(x);b.addEventListener("dispose",O),D(b);let J=b.textures,st=b.isWebGLCubeRenderTarget===!0,ct=J.length>1;if(ct||(it.__webglTexture===void 0&&(it.__webglTexture=i.createTexture()),it.__version=x.version,a.memory.textures++),st){P.__webglFramebuffer=[];for(let K=0;K<6;K++)if(x.mipmaps.length>0){P.__webglFramebuffer[K]=[];for(let Q=0;Q<x.mipmaps.length;Q++)P.__webglFramebuffer[K][Q]=i.createFramebuffer()}else P.__webglFramebuffer[K]=i.createFramebuffer()}else{if(x.mipmaps.length>0){P.__webglFramebuffer=[];for(let K=0;K<x.mipmaps.length;K++)P.__webglFramebuffer[K]=i.createFramebuffer()}else P.__webglFramebuffer=i.createFramebuffer();if(ct)for(let K=0,Q=J.length;K<Q;K++){let dt=n.get(J[K]);dt.__webglTexture===void 0&&(dt.__webglTexture=i.createTexture(),a.memory.textures++)}if(b.samples>0&&X(b)===!1){P.__webglMultisampledFramebuffer=i.createFramebuffer(),P.__webglColorRenderbuffer=[],e.bindFramebuffer(i.FRAMEBUFFER,P.__webglMultisampledFramebuffer);for(let K=0;K<J.length;K++){let Q=J[K];P.__webglColorRenderbuffer[K]=i.createRenderbuffer(),i.bindRenderbuffer(i.RENDERBUFFER,P.__webglColorRenderbuffer[K]);let dt=r.convert(Q.format,Q.colorSpace),C=r.convert(Q.type),j=T(Q.internalFormat,dt,C,Q.normalized,Q.colorSpace,b.isXRRenderTarget===!0),Z=oe(b);i.renderbufferStorageMultisample(i.RENDERBUFFER,Z,j,b.width,b.height),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+K,i.RENDERBUFFER,P.__webglColorRenderbuffer[K])}i.bindRenderbuffer(i.RENDERBUFFER,null),b.depthBuffer&&(P.__webglDepthRenderbuffer=i.createRenderbuffer(),Ht(P.__webglDepthRenderbuffer,b,!0)),e.bindFramebuffer(i.FRAMEBUFFER,null)}}if(st){e.bindTexture(i.TEXTURE_CUBE_MAP,it.__webglTexture),Wt(i.TEXTURE_CUBE_MAP,x);for(let K=0;K<6;K++)if(x.mipmaps.length>0)for(let Q=0;Q<x.mipmaps.length;Q++)xt(P.__webglFramebuffer[K][Q],b,x,i.COLOR_ATTACHMENT0,i.TEXTURE_CUBE_MAP_POSITIVE_X+K,Q);else xt(P.__webglFramebuffer[K],b,x,i.COLOR_ATTACHMENT0,i.TEXTURE_CUBE_MAP_POSITIVE_X+K,0);E(x)?v(i.TEXTURE_CUBE_MAP):x.mipmaps.length>0&&i.texParameteri(i.TEXTURE_CUBE_MAP,i.TEXTURE_MAX_LEVEL,x.mipmaps.length-1),e.unbindTexture()}else if(ct){for(let K=0,Q=J.length;K<Q;K++){let dt=J[K],C=n.get(dt),j=i.TEXTURE_2D;(b.isWebGL3DRenderTarget||b.isWebGLArrayRenderTarget)&&(j=b.isWebGL3DRenderTarget?i.TEXTURE_3D:i.TEXTURE_2D_ARRAY),e.bindTexture(j,C.__webglTexture),Wt(j,dt),xt(P.__webglFramebuffer,b,dt,i.COLOR_ATTACHMENT0+K,j,0),E(dt)&&v(j)}e.unbindTexture()}else{let K=i.TEXTURE_2D;if((b.isWebGL3DRenderTarget||b.isWebGLArrayRenderTarget)&&(K=b.isWebGL3DRenderTarget?i.TEXTURE_3D:i.TEXTURE_2D_ARRAY),e.bindTexture(K,it.__webglTexture),Wt(K,x),x.mipmaps.length>0)for(let Q=0;Q<x.mipmaps.length;Q++)xt(P.__webglFramebuffer[Q],b,x,i.COLOR_ATTACHMENT0,K,Q);else xt(P.__webglFramebuffer,b,x,i.COLOR_ATTACHMENT0,K,0);E(x)?v(K):x.mipmaps.length>0&&i.texParameteri(K,i.TEXTURE_MAX_LEVEL,x.mipmaps.length-1),e.unbindTexture()}b.depthBuffer&&at(b)}function L(b){let x=b.textures;for(let P=0,it=x.length;P<it;P++){let J=x[P];if(E(J)&&J.mipmapsAutoUpdate===!0){let st=R(b),ct=n.get(J).__webglTexture;e.bindTexture(st,ct),v(st),e.unbindTexture()}}}let ge=[];function qt(b){if(b.samples>0){if(X(b)===!1){let x=b.textures,P=b.width,it=b.height,J=i.COLOR_BUFFER_BIT,st=b.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,ct=n.get(b),K=x.length>1;if(K)for(let dt=0;dt<x.length;dt++)e.bindFramebuffer(i.FRAMEBUFFER,ct.__webglMultisampledFramebuffer),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+dt,i.RENDERBUFFER,null),e.bindFramebuffer(i.FRAMEBUFFER,ct.__webglFramebuffer),i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0+dt,i.TEXTURE_2D,null,0);e.bindFramebuffer(i.READ_FRAMEBUFFER,ct.__webglMultisampledFramebuffer),b.texture.mipmaps.length>0?e.bindFramebuffer(i.DRAW_FRAMEBUFFER,ct.__webglFramebuffer[0]):e.bindFramebuffer(i.DRAW_FRAMEBUFFER,ct.__webglFramebuffer);for(let dt=0;dt<x.length;dt++){if(b.resolveDepthBuffer&&(b.depthBuffer&&(J|=i.DEPTH_BUFFER_BIT),b.stencilBuffer&&b.resolveStencilBuffer&&(J|=i.STENCIL_BUFFER_BIT)),K){i.framebufferRenderbuffer(i.READ_FRAMEBUFFER,i.COLOR_ATTACHMENT0,i.RENDERBUFFER,ct.__webglColorRenderbuffer[dt]);let C=n.get(x[dt]).__webglTexture;i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0,i.TEXTURE_2D,C,0)}i.blitFramebuffer(0,0,P,it,0,0,P,it,J,i.NEAREST),A===!0&&(ge.length=0,ge.push(i.COLOR_ATTACHMENT0+dt),b.depthBuffer&&b.storeMultisampledDepthBuffer===!1&&ge.push(st),i.invalidateFramebuffer(i.READ_FRAMEBUFFER,ge))}if(e.bindFramebuffer(i.READ_FRAMEBUFFER,null),e.bindFramebuffer(i.DRAW_FRAMEBUFFER,null),K)for(let dt=0;dt<x.length;dt++){e.bindFramebuffer(i.FRAMEBUFFER,ct.__webglMultisampledFramebuffer),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+dt,i.RENDERBUFFER,ct.__webglColorRenderbuffer[dt]);let C=n.get(x[dt]).__webglTexture;e.bindFramebuffer(i.FRAMEBUFFER,ct.__webglFramebuffer),i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0+dt,i.TEXTURE_2D,C,0)}e.bindFramebuffer(i.DRAW_FRAMEBUFFER,ct.__webglMultisampledFramebuffer)}else if(b.depthBuffer&&b.storeMultisampledDepthBuffer===!1&&A){let x=b.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;i.invalidateFramebuffer(i.DRAW_FRAMEBUFFER,[x])}}}function oe(b){return Math.min(s.maxSamples,b.samples)}function X(b){let x=n.get(b);return b.samples>0&&t.has("WEBGL_multisampled_render_to_texture")===!0&&x.__useRenderToTexture!==!1}function le(b){let x=a.render.frame;c.get(b)!==x&&(c.set(b,x),b.update())}function Ft(b,x){let P=b.colorSpace,it=b.format,J=b.type;return b.isCompressedTexture===!0||b.isVideoTexture===!0||P!==_s&&P!==Sn&&(ne.getTransfer(P)===re?(it!==en||J!==He)&&Vt("WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType."):zt("WebGLTextures: Unsupported texture color space:",P)),x}function Ot(b){return typeof HTMLImageElement<"u"&&b instanceof HTMLImageElement?(l.width=b.naturalWidth||b.width,l.height=b.naturalHeight||b.height):typeof VideoFrame<"u"&&b instanceof VideoFrame?(l.width=b.displayWidth,l.height=b.displayHeight):(l.width=b.width,l.height=b.height),l}this.allocateTextureUnit=Lt,this.resetTextureUnits=tt,this.getTextureUnits=et,this.setTextureUnits=Et,this.setTexture2D=ht,this.setTexture2DArray=bt,this.setTexture3D=Nt,this.setTextureCube=gt,this.rebindTextures=wt,this.setupRenderTarget=Gt,this.updateRenderTargetMipmap=L,this.updateMultisampleRenderTarget=qt,this.setupDepthRenderbuffer=at,this.setupFrameBufferTexture=xt,this.useMultisampledRTT=X,this.dispose=G}function rg(i,t){function e(n,s=Sn){let r,a=ne.getTransfer(s);if(n===He)return i.UNSIGNED_BYTE;if(n===xa)return i.UNSIGNED_SHORT_4_4_4_4;if(n===ya)return i.UNSIGNED_SHORT_5_5_5_1;if(n===rA)return i.UNSIGNED_INT_5_9_9_9_REV;if(n===aA)return i.UNSIGNED_INT_10F_11F_11F_REV;if(n===iA)return i.BYTE;if(n===sA)return i.SHORT;if(n===is)return i.UNSIGNED_SHORT;if(n===ga)return i.INT;if(n===tn)return i.UNSIGNED_INT;if(n===cn)return i.FLOAT;if(n===yn)return i.HALF_FLOAT;if(n===oA)return i.ALPHA;if(n===AA)return i.RGB;if(n===en)return i.RGBA;if(n===Bn)return i.DEPTH_COMPONENT;if(n===Vn)return i.DEPTH_STENCIL;if(n===Sa)return i.RED;if(n===va)return i.RED_INTEGER;if(n===ii)return i.RG;if(n===Ma)return i.RG_INTEGER;if(n===_a)return i.RGBA_INTEGER;if(n===Xs||n===Zs||n===qs||n===Js)if(a===re)if(r=t.get("WEBGL_compressed_texture_s3tc_srgb"),r!==null){if(n===Xs)return r.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(n===Zs)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(n===qs)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(n===Js)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(r=t.get("WEBGL_compressed_texture_s3tc"),r!==null){if(n===Xs)return r.COMPRESSED_RGB_S3TC_DXT1_EXT;if(n===Zs)return r.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(n===qs)return r.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(n===Js)return r.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(n===ba||n===Ea||n===Ta||n===wa)if(r=t.get("WEBGL_compressed_texture_pvrtc"),r!==null){if(n===ba)return r.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(n===Ea)return r.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(n===Ta)return r.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(n===wa)return r.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(n===Ra||n===Ia||n===Ca||n===Ua||n===Fa||n===Ks||n===La)if(r=t.get("WEBGL_compressed_texture_etc"),r!==null){if(n===Ra||n===Ia)return a===re?r.COMPRESSED_SRGB8_ETC2:r.COMPRESSED_RGB8_ETC2;if(n===Ca)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:r.COMPRESSED_RGBA8_ETC2_EAC;if(n===Ua)return r.COMPRESSED_R11_EAC;if(n===Fa)return r.COMPRESSED_SIGNED_R11_EAC;if(n===Ks)return r.COMPRESSED_RG11_EAC;if(n===La)return r.COMPRESSED_SIGNED_RG11_EAC}else return null;if(n===Na||n===Da||n===Pa||n===Ba||n===Oa||n===ka||n===Ga||n===Va||n===za||n===Wa||n===Ha||n===Ya||n===Xa||n===Za)if(r=t.get("WEBGL_compressed_texture_astc"),r!==null){if(n===Na)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:r.COMPRESSED_RGBA_ASTC_4x4_KHR;if(n===Da)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:r.COMPRESSED_RGBA_ASTC_5x4_KHR;if(n===Pa)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:r.COMPRESSED_RGBA_ASTC_5x5_KHR;if(n===Ba)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:r.COMPRESSED_RGBA_ASTC_6x5_KHR;if(n===Oa)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:r.COMPRESSED_RGBA_ASTC_6x6_KHR;if(n===ka)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:r.COMPRESSED_RGBA_ASTC_8x5_KHR;if(n===Ga)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:r.COMPRESSED_RGBA_ASTC_8x6_KHR;if(n===Va)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:r.COMPRESSED_RGBA_ASTC_8x8_KHR;if(n===za)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:r.COMPRESSED_RGBA_ASTC_10x5_KHR;if(n===Wa)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:r.COMPRESSED_RGBA_ASTC_10x6_KHR;if(n===Ha)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:r.COMPRESSED_RGBA_ASTC_10x8_KHR;if(n===Ya)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:r.COMPRESSED_RGBA_ASTC_10x10_KHR;if(n===Xa)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:r.COMPRESSED_RGBA_ASTC_12x10_KHR;if(n===Za)return a===re?r.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:r.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(n===qa||n===Ja||n===Ka)if(r=t.get("EXT_texture_compression_bptc"),r!==null){if(n===qa)return a===re?r.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:r.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(n===Ja)return r.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(n===Ka)return r.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(n===Qa||n===ja||n===Qs||n===$a)if(r=t.get("EXT_texture_compression_rgtc"),r!==null){if(n===Qa)return r.COMPRESSED_RED_RGTC1_EXT;if(n===ja)return r.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(n===Qs)return r.COMPRESSED_RED_GREEN_RGTC2_EXT;if(n===$a)return r.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return n===bi?i.UNSIGNED_INT_24_8:i[n]!==void 0?i[n]:null}return{convert:e}}var ag=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,og=`
uniform sampler2DArray depthColor;
uniform float depthWidth;
uniform float depthHeight;

void main() {

	vec2 coord = vec2( gl_FragCoord.x / depthWidth, gl_FragCoord.y / depthHeight );

	if ( coord.x >= 1.0 ) {

		gl_FragDepth = texture( depthColor, vec3( coord.x - 1.0, coord.y, 1 ) ).r;

	} else {

		gl_FragDepth = texture( depthColor, vec3( coord.x, coord.y, 0 ) ).r;

	}

}`,FA=class{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(t,e){if(this.texture===null){let n=new Ns(t.texture);(t.depthNear!==e.depthNear||t.depthFar!==e.depthFar)&&(this.depthNear=t.depthNear,this.depthFar=t.depthFar),this.texture=n}}getMesh(t){if(this.texture!==null&&this.mesh===null){let e=t.cameras[0].viewport,n=new Qe({vertexShader:ag,fragmentShader:og,uniforms:{depthColor:{value:this.texture},depthWidth:{value:e.z},depthHeight:{value:e.w}}});this.mesh=new xe(new An(20,20),n)}return this.mesh}reset(){this.texture=null,this.mesh=null}getDepthTexture(){return this.texture}},LA=class extends bn{constructor(t,e){super();let n=this,s=null,r=1,a=null,o="local-floor",A=1,l=null,c=null,u=null,h=null,d=null,m=null,S=typeof XRWebGLBinding<"u",f=new FA,p={},M=e.getContextAttributes(),E=null,v=null,R=[],T=[],g=new yt,_=null,D=null,w=new Ge;w.viewport=new fe;let U=new Ge;U.viewport=new fe;let O=[w,U],z=new ua,I=null,G=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(Y){let ht=R[Y];return ht===void 0&&(ht=new Yi,R[Y]=ht),ht.getTargetRaySpace()},this.getControllerGrip=function(Y){let ht=R[Y];return ht===void 0&&(ht=new Yi,R[Y]=ht),ht.getGripSpace()},this.getHand=function(Y){let ht=R[Y];return ht===void 0&&(ht=new Yi,R[Y]=ht),ht.getHandSpace()};function q(Y){let ht=T.indexOf(Y.inputSource);if(ht===-1)return;let bt=R[ht];bt!==void 0&&(bt.update(Y.inputSource,Y.frame,l||a),bt.dispatchEvent({type:Y.type,data:Y.inputSource}))}function V(){s.removeEventListener("select",q),s.removeEventListener("selectstart",q),s.removeEventListener("selectend",q),s.removeEventListener("squeeze",q),s.removeEventListener("squeezestart",q),s.removeEventListener("squeezeend",q),s.removeEventListener("end",V),s.removeEventListener("inputsourceschange",nt);for(let Y=0;Y<R.length;Y++){let ht=T[Y];ht!==null&&(T[Y]=null,R[Y].disconnect(ht))}I=null,G=null,f.reset();for(let Y in p)delete p[Y];if(t.setRenderTarget(E),d=null,h=null,u=null,s=null,v=null,Lt.stop(),n.isPresenting=!1,t.setPixelRatio(_),t.setSize(g.width,g.height,!1),D!==null){let Y=D.camera;Y.fov=D.fov,Y.zoom=D.zoom,Y.updateProjectionMatrix(),D=null}n.dispatchEvent({type:"sessionend"})}this.setFramebufferScaleFactor=function(Y){r=Y,n.isPresenting===!0&&Vt("WebXRManager: Cannot change framebuffer scale while presenting.")},this.setReferenceSpaceType=function(Y){o=Y,n.isPresenting===!0&&Vt("WebXRManager: Cannot change reference space type while presenting.")},this.getReferenceSpace=function(){return l||a},this.setReferenceSpace=function(Y){l=Y},this.getBaseLayer=function(){return h!==null?h:d},this.getBinding=function(){return u===null&&S&&(u=new XRWebGLBinding(s,e)),u},this.getFrame=function(){return m},this.getSession=function(){return s},this.setSession=async function(Y){if(s=Y,s!==null){if(E=t.getRenderTarget(),s.addEventListener("select",q),s.addEventListener("selectstart",q),s.addEventListener("selectend",q),s.addEventListener("squeeze",q),s.addEventListener("squeezestart",q),s.addEventListener("squeezeend",q),s.addEventListener("end",V),s.addEventListener("inputsourceschange",nt),M.xrCompatible!==!0&&await e.makeXRCompatible(),_=t.getPixelRatio(),t.getSize(g),S&&"createProjectionLayer"in XRWebGLBinding.prototype){let bt=null,Nt=null,gt=null;M.depth&&(gt=M.stencil?e.DEPTH24_STENCIL8:e.DEPTH_COMPONENT24,bt=M.stencil?Vn:Bn,Nt=M.stencil?bi:tn);let Dt={colorFormat:e.RGBA8,depthFormat:gt,scaleFactor:r};u=this.getBinding(),h=u.createProjectionLayer(Dt),s.updateRenderState({layers:[h]}),t.setPixelRatio(1),t.setSize(h.textureWidth,h.textureHeight,!1),v=new ze(h.textureWidth,h.textureHeight,{format:en,type:He,depthTexture:new gn(h.textureWidth,h.textureHeight,Nt,void 0,void 0,void 0,void 0,void 0,void 0,bt),stencilBuffer:M.stencil,colorSpace:t.outputColorSpace,samples:M.antialias?4:0,resolveDepthBuffer:h.ignoreDepthValues===!1,resolveStencilBuffer:h.ignoreDepthValues===!1,storeMultisampledDepthBuffer:h.ignoreDepthValues===!1,storeMultisampledStencilBuffer:h.ignoreDepthValues===!1})}else{let bt={antialias:M.antialias,alpha:!0,depth:M.depth,stencil:M.stencil,framebufferScaleFactor:r};d=new XRWebGLLayer(s,e,bt),s.updateRenderState({baseLayer:d}),t.setPixelRatio(1),t.setSize(d.framebufferWidth,d.framebufferHeight,!1),v=new ze(d.framebufferWidth,d.framebufferHeight,{format:en,type:He,colorSpace:t.outputColorSpace,stencilBuffer:M.stencil,resolveDepthBuffer:d.ignoreDepthValues===!1,resolveStencilBuffer:d.ignoreDepthValues===!1,storeMultisampledDepthBuffer:d.ignoreDepthValues===!1,storeMultisampledStencilBuffer:d.ignoreDepthValues===!1})}v.isXRRenderTarget=!0,this.setFoveation(A),l=null,a=await s.requestReferenceSpace(o),Lt.setContext(s),Lt.start(),n.isPresenting=!0,n.dispatchEvent({type:"sessionstart"})}},this.getEnvironmentBlendMode=function(){if(s!==null)return s.environmentBlendMode},this.getDepthTexture=function(){return f.getDepthTexture()};function nt(Y){for(let ht=0;ht<Y.removed.length;ht++){let bt=Y.removed[ht],Nt=T.indexOf(bt);Nt>=0&&(T[Nt]=null,R[Nt].disconnect(bt))}for(let ht=0;ht<Y.added.length;ht++){let bt=Y.added[ht],Nt=T.indexOf(bt);if(Nt===-1){for(let Dt=0;Dt<R.length;Dt++)if(Dt>=T.length){T.push(bt),Nt=Dt;break}else if(T[Dt]===null){T[Dt]=bt,Nt=Dt;break}if(Nt===-1)break}let gt=R[Nt];gt&&gt.connect(bt)}}function H(Y,ht){ht===null?Y.matrixWorld.copy(Y.matrix):Y.matrixWorld.multiplyMatrices(ht.matrixWorld,Y.matrix),Y.matrixWorldInverse.copy(Y.matrixWorld).invert()}this.updateCamera=function(Y){if(s===null)return;let ht=Y.near,bt=Y.far;f.texture!==null&&(f.depthNear>0&&(ht=f.depthNear),f.depthFar>0&&(bt=f.depthFar)),z.near=U.near=w.near=ht,z.far=U.far=w.far=bt,(I!==z.near||G!==z.far)&&(s.updateRenderState({depthNear:z.near,depthFar:z.far}),I=z.near,G=z.far),z.layers.mask=Y.layers.mask|6,w.layers.mask=z.layers.mask&-5,U.layers.mask=z.layers.mask&-3;let Nt=Y.parent,gt=z.cameras;H(z,Nt);for(let Dt=0;Dt<gt.length;Dt++)H(gt[Dt],Nt);z.projectionMatrix.copy(w.projectionMatrix),z.projectionMatrixInverse.copy(w.projectionMatrixInverse),D===null&&Y.isPerspectiveCamera&&(D={camera:Y,fov:Y.fov,zoom:Y.zoom}),tt(Y,z,Nt)};function tt(Y,ht,bt){bt===null?Y.matrix.copy(ht.matrixWorld):(Y.matrix.copy(bt.matrixWorld),Y.matrix.invert(),Y.matrix.multiply(ht.matrixWorld)),Y.matrix.decompose(Y.position,Y.quaternion,Y.scale),Y.updateMatrixWorld(!0),Y.projectionMatrix.copy(ht.projectionMatrix),Y.projectionMatrixInverse.copy(ht.projectionMatrixInverse),Y.isPerspectiveCamera&&(Y.fov=Vr*2*Math.atan(1/Y.projectionMatrix.elements[5]),Y.zoom=1)}this.getCamera=function(){return z},this.getFoveation=function(){if(!(h===null&&d===null))return A},this.setFoveation=function(Y){A=Y,h!==null&&(h.fixedFoveation=Y),d!==null&&d.fixedFoveation!==void 0&&(d.fixedFoveation=Y)},this.hasDepthSensing=function(){return f.texture!==null},this.getDepthSensingMesh=function(){return f.getMesh(z)},this.getCameraTexture=function(Y){return p[Y]};let et=null;function Et(Y,ht){if(c=ht.getViewerPose(l||a),m=ht,c!==null){let bt=c.views;d!==null&&(t.setRenderTargetFramebuffer(v,d.framebuffer),t.setRenderTarget(v));let Nt=!1;bt.length!==z.cameras.length&&(z.cameras.length=0,Nt=!0);for(let Bt=0;Bt<bt.length;Bt++){let Wt=bt[Bt],Xt=null;if(d!==null)Xt=d.getViewport(Wt);else{let At=u.getViewSubImage(h,Wt);Xt=At.viewport,Bt===0&&(t.setRenderTargetTextures(v,At.colorTexture,At.depthStencilTexture),t.setRenderTarget(v))}let $=O[Bt];$===void 0&&($=new Ge,$.layers.enable(Bt),$.viewport=new fe,O[Bt]=$),$.matrix.fromArray(Wt.transform.matrix),$.matrix.decompose($.position,$.quaternion,$.scale),$.projectionMatrix.fromArray(Wt.projectionMatrix),$.projectionMatrixInverse.copy($.projectionMatrix).invert(),$.viewport.set(Xt.x,Xt.y,Xt.width,Xt.height),Bt===0&&(z.matrix.copy($.matrix),z.matrix.decompose(z.position,z.quaternion,z.scale)),Nt===!0&&z.cameras.push($)}let gt=s.enabledFeatures;if(gt&&gt.includes("depth-sensing")&&s.depthUsage=="gpu-optimized"&&S){u=n.getBinding();let Bt=u.getDepthInformation(bt[0]);Bt&&Bt.isValid&&Bt.texture&&f.init(Bt,s.renderState)}if(gt&&gt.includes("camera-access")&&S){t.state.unbindTexture(),u=n.getBinding();for(let Bt=0;Bt<bt.length;Bt++){let Wt=bt[Bt].camera;if(Wt){let Xt=p[Wt];Xt||(Xt=new Ns,p[Wt]=Xt);let $=u.getCameraImage(Wt);Xt.sourceTexture=$}}}}for(let bt=0;bt<R.length;bt++){let Nt=T[bt],gt=R[bt];Nt!==null&&gt!==void 0&&gt.update(Nt,ht,l||a)}et&&et(Y,ht),ht.detectedPlanes&&n.dispatchEvent({type:"planesdetected",data:ht}),m=null}let Lt=new Pc;Lt.setAnimationLoop(Et),this.setAnimationLoop=function(Y){et=Y},this.dispose=function(){}}},Ag=new ce,Xc=new Yt;Xc.set(-1,0,0,0,1,0,0,0,1);function lg(i,t){function e(f,p){f.matrixAutoUpdate===!0&&f.updateMatrix(),p.value.copy(f.matrix)}function n(f,p){p.color.getRGB(f.fogColor.value,pA(i)),p.isFog?(f.fogNear.value=p.near,f.fogFar.value=p.far):p.isFogExp2&&(f.fogDensity.value=p.density)}function s(f,p,M,E,v){p.isNodeMaterial?p.uniformsNeedUpdate=!1:p.isMeshBasicMaterial?r(f,p):p.isMeshLambertMaterial?(r(f,p),p.envMap&&(f.envMapIntensity.value=p.envMapIntensity)):p.isMeshToonMaterial?(r(f,p),u(f,p)):p.isMeshPhongMaterial?(r(f,p),c(f,p),p.envMap&&(f.envMapIntensity.value=p.envMapIntensity)):p.isMeshStandardMaterial?(r(f,p),h(f,p),p.isMeshPhysicalMaterial&&d(f,p,v)):p.isMeshMatcapMaterial?(r(f,p),m(f,p)):p.isMeshDepthMaterial?r(f,p):p.isMeshDistanceMaterial?(r(f,p),S(f,p)):p.isMeshNormalMaterial?r(f,p):p.isLineBasicMaterial?(a(f,p),p.isLineDashedMaterial&&o(f,p)):p.isPointsMaterial?A(f,p,M,E):p.isSpriteMaterial?l(f,p):p.isShadowMaterial?(f.color.value.copy(p.color),f.opacity.value=p.opacity):p.isShaderMaterial&&(p.uniformsNeedUpdate=!1)}function r(f,p){f.opacity.value=p.opacity,p.color&&f.diffuse.value.copy(p.color),p.emissive&&f.emissive.value.copy(p.emissive).multiplyScalar(p.emissiveIntensity),p.map&&(f.map.value=p.map,e(p.map,f.mapTransform)),p.alphaMap&&(f.alphaMap.value=p.alphaMap,e(p.alphaMap,f.alphaMapTransform)),p.bumpMap&&(f.bumpMap.value=p.bumpMap,e(p.bumpMap,f.bumpMapTransform),f.bumpScale.value=p.bumpScale,p.side===We&&(f.bumpScale.value*=-1)),p.normalMap&&(f.normalMap.value=p.normalMap,e(p.normalMap,f.normalMapTransform),f.normalScale.value.copy(p.normalScale),p.side===We&&f.normalScale.value.negate()),p.displacementMap&&(f.displacementMap.value=p.displacementMap,e(p.displacementMap,f.displacementMapTransform),f.displacementScale.value=p.displacementScale,f.displacementBias.value=p.displacementBias),p.emissiveMap&&(f.emissiveMap.value=p.emissiveMap,e(p.emissiveMap,f.emissiveMapTransform)),p.specularMap&&(f.specularMap.value=p.specularMap,e(p.specularMap,f.specularMapTransform)),p.alphaTest>0&&(f.alphaTest.value=p.alphaTest);let M=t.get(p),E=M.envMap,v=M.envMapRotation;E&&(f.envMap.value=E,f.envMapRotation.value.setFromMatrix4(Ag.makeRotationFromEuler(v)).transpose(),E.isCubeTexture&&E.isRenderTargetTexture===!1&&f.envMapRotation.value.premultiply(Xc),f.reflectivity.value=p.reflectivity,f.ior.value=p.ior,f.refractionRatio.value=p.refractionRatio),p.lightMap&&(f.lightMap.value=p.lightMap,f.lightMapIntensity.value=p.lightMapIntensity,e(p.lightMap,f.lightMapTransform)),p.aoMap&&(f.aoMap.value=p.aoMap,f.aoMapIntensity.value=p.aoMapIntensity,e(p.aoMap,f.aoMapTransform))}function a(f,p){f.diffuse.value.copy(p.color),f.opacity.value=p.opacity,p.map&&(f.map.value=p.map,e(p.map,f.mapTransform))}function o(f,p){f.dashSize.value=p.dashSize,f.totalSize.value=p.dashSize+p.gapSize,f.scale.value=p.scale}function A(f,p,M,E){f.diffuse.value.copy(p.color),f.opacity.value=p.opacity,f.size.value=p.size*M,f.scale.value=E*.5,p.map&&(f.map.value=p.map,e(p.map,f.uvTransform)),p.alphaMap&&(f.alphaMap.value=p.alphaMap,e(p.alphaMap,f.alphaMapTransform)),p.alphaTest>0&&(f.alphaTest.value=p.alphaTest)}function l(f,p){f.diffuse.value.copy(p.color),f.opacity.value=p.opacity,f.rotation.value=p.rotation,p.map&&(f.map.value=p.map,e(p.map,f.mapTransform)),p.alphaMap&&(f.alphaMap.value=p.alphaMap,e(p.alphaMap,f.alphaMapTransform)),p.alphaTest>0&&(f.alphaTest.value=p.alphaTest)}function c(f,p){f.specular.value.copy(p.specular),f.shininess.value=Math.max(p.shininess,1e-4)}function u(f,p){p.gradientMap&&(f.gradientMap.value=p.gradientMap)}function h(f,p){f.metalness.value=p.metalness,p.metalnessMap&&(f.metalnessMap.value=p.metalnessMap,e(p.metalnessMap,f.metalnessMapTransform)),f.roughness.value=p.roughness,p.roughnessMap&&(f.roughnessMap.value=p.roughnessMap,e(p.roughnessMap,f.roughnessMapTransform)),p.envMap&&(f.envMapIntensity.value=p.envMapIntensity)}function d(f,p,M){f.ior.value=p.ior,p.diffuseRoughness>0&&(f.diffuseRoughness.value=p.diffuseRoughness,p.diffuseRoughnessMap&&(f.diffuseRoughnessMap.value=p.diffuseRoughnessMap,e(p.diffuseRoughnessMap,f.diffuseRoughnessMapTransform))),p.sheen>0&&(f.sheenColor.value.copy(p.sheenColor).multiplyScalar(p.sheen),f.sheenRoughness.value=p.sheenRoughness,p.sheenColorMap&&(f.sheenColorMap.value=p.sheenColorMap,e(p.sheenColorMap,f.sheenColorMapTransform)),p.sheenRoughnessMap&&(f.sheenRoughnessMap.value=p.sheenRoughnessMap,e(p.sheenRoughnessMap,f.sheenRoughnessMapTransform))),p.clearcoat>0&&(f.clearcoat.value=p.clearcoat,f.clearcoatRoughness.value=p.clearcoatRoughness,p.clearcoatMap&&(f.clearcoatMap.value=p.clearcoatMap,e(p.clearcoatMap,f.clearcoatMapTransform)),p.clearcoatRoughnessMap&&(f.clearcoatRoughnessMap.value=p.clearcoatRoughnessMap,e(p.clearcoatRoughnessMap,f.clearcoatRoughnessMapTransform)),p.clearcoatNormalMap&&(f.clearcoatNormalMap.value=p.clearcoatNormalMap,e(p.clearcoatNormalMap,f.clearcoatNormalMapTransform),f.clearcoatNormalScale.value.copy(p.clearcoatNormalScale),p.side===We&&f.clearcoatNormalScale.value.negate())),p.dispersion>0&&(f.dispersion.value=p.dispersion),p.retroreflectivity>0&&(f.retroreflectivity.value=p.retroreflectivity),p.iridescence>0&&(f.iridescence.value=p.iridescence,f.iridescenceIOR.value=p.iridescenceIOR,f.iridescenceThicknessMinimum.value=p.iridescenceThicknessMinimum,f.iridescenceThicknessMaximum.value=p.iridescenceThicknessMaximum,p.iridescenceMap&&(f.iridescenceMap.value=p.iridescenceMap,e(p.iridescenceMap,f.iridescenceMapTransform)),p.iridescenceThicknessMap&&(f.iridescenceThicknessMap.value=p.iridescenceThicknessMap,e(p.iridescenceThicknessMap,f.iridescenceThicknessMapTransform))),p.transmission>0&&(f.transmission.value=p.transmission,f.transmissionSamplerMap.value=M.texture,f.transmissionSamplerSize.value.set(M.width,M.height),p.transmissionMap&&(f.transmissionMap.value=p.transmissionMap,e(p.transmissionMap,f.transmissionMapTransform)),f.thickness.value=p.thickness,p.thicknessMap&&(f.thicknessMap.value=p.thicknessMap,e(p.thicknessMap,f.thicknessMapTransform)),f.attenuationDistance.value=p.attenuationDistance,f.attenuationColor.value.copy(p.attenuationColor)),p.anisotropy>0&&(f.anisotropyVector.value.set(p.anisotropy*Math.cos(p.anisotropyRotation),p.anisotropy*Math.sin(p.anisotropyRotation)),p.anisotropyMap&&(f.anisotropyMap.value=p.anisotropyMap,e(p.anisotropyMap,f.anisotropyMapTransform))),f.specularIntensity.value=p.specularIntensity,f.specularColor.value.copy(p.specularColor),p.specularColorMap&&(f.specularColorMap.value=p.specularColorMap,e(p.specularColorMap,f.specularColorMapTransform)),p.specularIntensityMap&&(f.specularIntensityMap.value=p.specularIntensityMap,e(p.specularIntensityMap,f.specularIntensityMapTransform))}function m(f,p){p.matcap&&(f.matcap.value=p.matcap)}function S(f,p){let M=t.get(p).light;f.referencePosition.value.setFromMatrixPosition(M.matrixWorld),f.nearDistance.value=M.shadow.camera.near,f.farDistance.value=M.shadow.camera.far}return{refreshFogUniforms:n,refreshMaterialUniforms:s}}function cg(i,t,e,n){let s={},r={};function a(M,E){let v=E.program;n.uniformBlockBinding(M,v,s[M.id])}function o(M,E){let v=s[M.id];v===void 0&&(m(M),v=A(M),s[M.id]=v,M.addEventListener("dispose",f));let R=E.program;n.updateUBOMapping(M,R);let T=t.render.frame;r[M.id]!==T&&(l(M),r[M.id]=T)}function A(M){let E=i.createBuffer(),v=M.__size,R=M.usage;return i.bindBuffer(i.UNIFORM_BUFFER,E),i.bufferData(i.UNIFORM_BUFFER,v,R),i.bindBuffer(i.UNIFORM_BUFFER,null),E}function l(M){let E=s[M.id],v=M.uniforms,R=M.__cache;i.bindBuffer(i.UNIFORM_BUFFER,E);for(let T=0,g=v.length;T<g;T++){let _=v[T];if(Array.isArray(_))for(let D=0,w=_.length;D<w;D++)c(_[D],T,D,R);else c(_,T,0,R)}i.bindBuffer(i.UNIFORM_BUFFER,null)}function c(M,E,v,R){if(h(M,E,v,R)===!0){let T=M.__offset,g=M.value;if(Array.isArray(g)){let _=0;for(let D=0;D<g.length;D++){let w=g[D],U=S(w,!0);u(w,M.__data,_),_+=U.storage/Float32Array.BYTES_PER_ELEMENT}}else u(g,M.__data,0);i.bufferSubData(i.UNIFORM_BUFFER,T,M.__data)}}function u(M,E,v){typeof M=="number"||typeof M=="boolean"?E[v]=M:M.isMatrix3?(E[v]=M.elements[0],E[v+1]=M.elements[1],E[v+2]=M.elements[2],E[v+3]=0,E[v+4]=M.elements[3],E[v+5]=M.elements[4],E[v+6]=M.elements[5],E[v+7]=0,E[v+8]=M.elements[6],E[v+9]=M.elements[7],E[v+10]=M.elements[8],E[v+11]=0):ArrayBuffer.isView(M)?E.set(M.subarray(0,E.length-v),v):M.toArray(E,v)}function h(M,E,v,R){let T=M.value,g=E+"_"+v;if(Array.isArray(T)){R[g]===void 0&&(R[g]=[]);let _=R[g],D=!1;for(let w=0;w<T.length;w++)d(T[w],_,w)===!0&&(D=!0);return D}return d(T,R,g)}function d(M,E,v){if(E[v]===void 0)return typeof M=="number"||typeof M=="boolean"?E[v]=M:ArrayBuffer.isView(M)?E[v]=M.slice():E[v]=M.clone(),!0;{let R=E[v];if(typeof M=="number"||typeof M=="boolean"){if(R!==M)return E[v]=M,!0}else{if(ArrayBuffer.isView(M))return!0;if(R.equals(M)===!1)return R.copy(M),!0}}return!1}function m(M){let E=M.uniforms,v=0,R=16;for(let g=0,_=E.length;g<_;g++){let D=Array.isArray(E[g])?E[g]:[E[g]];for(let w=0,U=D.length;w<U;w++){let O=D[w],z=Array.isArray(O.value)?O.value:[O.value],I=Array.isArray(E[g])||Array.isArray(O.value),G=v;for(let V=0,nt=z.length;V<nt;V++){let H=z[V],tt=S(H,I),et=v%R,Et=et%tt.boundary,Lt=et+Et;v+=Et,Lt!==0&&R-Lt<tt.storage&&(v+=R-Lt),V===0&&(G=v),v+=tt.storage}let q=O.type==="int"?Int32Array:O.type==="uint"?Uint32Array:Float32Array;O.__data=new q((v-G)/Float32Array.BYTES_PER_ELEMENT),O.__offset=G}}let T=v%R;return T>0&&(v+=R-T),M.__size=v,M.__cache={},this}function S(M,E){let v={boundary:0,storage:0};return typeof M=="number"||typeof M=="boolean"?(v.boundary=4,v.storage=4):M.isVector2?(v.boundary=8,v.storage=8):M.isVector3||M.isColor?(v.boundary=16,v.storage=12):M.isVector4?(v.boundary=16,v.storage=16):M.isMatrix3?(v.boundary=16,v.storage=48):M.isMatrix4?(v.boundary=16,v.storage=64):M.isTexture?Vt("WebGLRenderer: Texture samplers can not be part of an uniforms group."):ArrayBuffer.isView(M)?(v.boundary=16,v.storage=M.byteLength):Vt("WebGLRenderer: Unsupported uniform value type.",M),E===!0&&(v.boundary=16,v.storage=Math.ceil(v.storage/16)*16),v}function f(M){let E=M.target;E.removeEventListener("dispose",f),i.deleteBuffer(s[E.id]),delete s[E.id],delete r[E.id]}function p(){for(let M in s)i.deleteBuffer(s[M]);s={},r={}}return{bind:a,update:o,dispose:p}}var hg=new Uint16Array([12469,15057,12620,14925,13266,14620,13807,14376,14323,13990,14545,13625,14713,13328,14840,12882,14931,12528,14996,12233,15039,11829,15066,11525,15080,11295,15085,10976,15082,10705,15073,10495,13880,14564,13898,14542,13977,14430,14158,14124,14393,13732,14556,13410,14702,12996,14814,12596,14891,12291,14937,11834,14957,11489,14958,11194,14943,10803,14921,10506,14893,10278,14858,9960,14484,14039,14487,14025,14499,13941,14524,13740,14574,13468,14654,13106,14743,12678,14818,12344,14867,11893,14889,11509,14893,11180,14881,10751,14852,10428,14812,10128,14765,9754,14712,9466,14764,13480,14764,13475,14766,13440,14766,13347,14769,13070,14786,12713,14816,12387,14844,11957,14860,11549,14868,11215,14855,10751,14825,10403,14782,10044,14729,9651,14666,9352,14599,9029,14967,12835,14966,12831,14963,12804,14954,12723,14936,12564,14917,12347,14900,11958,14886,11569,14878,11247,14859,10765,14828,10401,14784,10011,14727,9600,14660,9289,14586,8893,14508,8533,15111,12234,15110,12234,15104,12216,15092,12156,15067,12010,15028,11776,14981,11500,14942,11205,14902,10752,14861,10393,14812,9991,14752,9570,14682,9252,14603,8808,14519,8445,14431,8145,15209,11449,15208,11451,15202,11451,15190,11438,15163,11384,15117,11274,15055,10979,14994,10648,14932,10343,14871,9936,14803,9532,14729,9218,14645,8742,14556,8381,14461,8020,14365,7603,15273,10603,15272,10607,15267,10619,15256,10631,15231,10614,15182,10535,15118,10389,15042,10167,14963,9787,14883,9447,14800,9115,14710,8665,14615,8318,14514,7911,14411,7507,14279,7198,15314,9675,15313,9683,15309,9712,15298,9759,15277,9797,15229,9773,15166,9668,15084,9487,14995,9274,14898,8910,14800,8539,14697,8234,14590,7790,14479,7409,14367,7067,14178,6621,15337,8619,15337,8631,15333,8677,15325,8769,15305,8871,15264,8940,15202,8909,15119,8775,15022,8565,14916,8328,14804,8009,14688,7614,14569,7287,14448,6888,14321,6483,14088,6171,15350,7402,15350,7419,15347,7480,15340,7613,15322,7804,15287,7973,15229,8057,15148,8012,15046,7846,14933,7611,14810,7357,14682,7069,14552,6656,14421,6316,14251,5948,14007,5528,15356,5942,15356,5977,15353,6119,15348,6294,15332,6551,15302,6824,15249,7044,15171,7122,15070,7050,14949,6861,14818,6611,14679,6349,14538,6067,14398,5651,14189,5311,13935,4958,15359,4123,15359,4153,15356,4296,15353,4646,15338,5160,15311,5508,15263,5829,15188,6042,15088,6094,14966,6001,14826,5796,14678,5543,14527,5287,14377,4985,14133,4586,13869,4257,15360,1563,15360,1642,15358,2076,15354,2636,15341,3350,15317,4019,15273,4429,15203,4732,15105,4911,14981,4932,14836,4818,14679,4621,14517,4386,14359,4156,14083,3795,13808,3437,15360,122,15360,137,15358,285,15355,636,15344,1274,15322,2177,15281,2765,15215,3223,15120,3451,14995,3569,14846,3567,14681,3466,14511,3305,14344,3121,14037,2800,13753,2467,15360,0,15360,1,15359,21,15355,89,15346,253,15325,479,15287,796,15225,1148,15133,1492,15008,1749,14856,1882,14685,1886,14506,1783,14324,1608,13996,1398,13702,1183]),Rn=null;function ug(){return Rn===null&&(Rn=new pi(hg,16,16,ii,yn),Rn.name="DFG_LUT",Rn.minFilter=Ie,Rn.magFilter=Ie,Rn.wrapS=_n,Rn.wrapT=_n,Rn.generateMipmaps=!1,Rn.needsUpdate=!0),Rn}var io=class{constructor(t={}){let{canvas:e=nc(),context:n=null,depth:s=!0,stencil:r=!1,alpha:a=!1,antialias:o=!1,premultipliedAlpha:A=!0,preserveDrawingBuffer:l=!1,powerPreference:c="default",failIfMajorPerformanceCaveat:u=!1,reversedDepthBuffer:h=!1,outputBufferType:d=He}=t;this.isWebGLRenderer=!0;let m;if(n!==null){if(typeof WebGLRenderingContext<"u"&&n instanceof WebGLRenderingContext)throw new Error("THREE.WebGLRenderer: WebGL 1 is not supported since r163.");m=n.getContextAttributes().alpha}else m=a;let S=d,f=new Set([_a,Ma,va]),p=new Set([He,tn,is,bi,xa,ya]),M=new Uint32Array(4),E=new Int32Array(4),v={textures:[],min:[],max:[],resolution:[]},R=null,T=null,g=[],_=[],D=null;this.domElement=e,this.debug={checkShaderErrors:!0,diagnostics:{keywords:!1},onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this.toneMapping=wn,this.toneMappingExposure=1,this.transmissionResolutionScale=1;let w=this,U=!1,O=null,z=null,I=null,G=null;this._outputColorSpace=ke;let q=0,V=0,nt=null,H=-1,tt=null,et=new fe,Et=new fe,Lt=null,Y=new jt(0),ht=0,bt=e.width,Nt=e.height,gt=1,Dt=null,ae=null,Bt=new fe(0,0,bt,Nt),Wt=new fe(0,0,bt,Nt),Xt=!1,$=new mi,At=new Xr,lt=!1,Mt=!1,xt=new ce,Ht=new N,Ct=new fe,at={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0},wt=!1;function Gt(){return nt===null?gt:1}let L=n;function ge(y,F){return e.getContext(y,F)}let qt,oe,X,le,Ft,Ot,b,x,P,it,J,st,ct,K,Q,dt,C,j,Z,ft,ot,ut,Pt;try{let y={alpha:!0,depth:s,stencil:r,antialias:o,premultipliedAlpha:A,preserveDrawingBuffer:l,powerPreference:c,failIfMajorPerformanceCaveat:u};if("setAttribute"in e&&e.setAttribute("data-engine",`three.js r${"187"}`),e.addEventListener("webglcontextlost",kt,!1),e.addEventListener("webglcontextrestored",Jt,!1),e.addEventListener("webglcontextcreationerror",St,!1),L===null){let F="webgl2";if(L=ge(F,y),L===null)throw ge(F)?new Error("THREE.WebGLRenderer: Error creating WebGL context with your selected attributes."):new Error("THREE.WebGLRenderer: Error creating WebGL context.")}Kt()}catch(y){throw e.removeEventListener("webglcontextlost",kt,!1),e.removeEventListener("webglcontextrestored",Jt,!1),e.removeEventListener("webglcontextcreationerror",St,!1),zt("WebGLRenderer: "+y.message),y}function Kt(){qt=new _p(L),qt.init(),ot=new rg(L,qt),oe=new up(L,qt,t,ot),X=new ig(L,qt),oe.reversedDepthBuffer&&h&&X.buffers.depth.setReversed(!0),z=L.createFramebuffer(),I=L.createFramebuffer(),G=L.createFramebuffer(),le=new Tp(L),Ft=new Wm,Ot=new sg(L,qt,X,Ft,oe,ot,le),b=new Mp(w),x=new wu(L),ut=new cp(L,x),P=new bp(L,x,le,ut),it=new Rp(L,P,x,ut,le),j=new wp(L,oe,Ot),Q=new dp(Ft),J=new zm(w,b,qt,oe,ut,Q),st=new lg(w,Ft),ct=new Ym,K=new Qm(qt),C=new lp(w,b,X,it,m,A),dt=new ng(w,it,oe),Pt=new cg(L,le,oe,X),Z=new hp(L,qt,le),ft=new Ep(L,qt,le),le.programs=J.programs,w.capabilities=oe,w.extensions=qt,w.properties=Ft,w.renderLists=ct,w.shadowMap=dt,w.state=X,w.info=le}S!==He&&(D=new Cp(S,e.width,e.height,o,s,r));let rt=new LA(w,L);this.xr=rt,this.getContext=function(){return L},this.getContextAttributes=function(){return L.getContextAttributes()},this.forceContextLoss=function(){let y=qt.get("WEBGL_lose_context");y&&y.loseContext()},this.forceContextRestore=function(){let y=qt.get("WEBGL_lose_context");y&&y.restoreContext()},this.getPixelRatio=function(){return gt},this.setPixelRatio=function(y){y!==void 0&&(gt=y,this.setSize(bt,Nt,!1))},this.getSize=function(y){return y.set(bt,Nt)},this.setSize=function(y,F,W=!0){if(rt.isPresenting){Vt("WebGLRenderer: Can't change size while VR device is presenting.");return}bt=y,Nt=F,e.width=Math.floor(y*gt),e.height=Math.floor(F*gt),W===!0&&(e.style.width=y+"px",e.style.height=F+"px"),D!==null&&D.setSize(e.width,e.height),this.setViewport(0,0,y,F)},this.getDrawingBufferSize=function(y){return y.set(bt*gt,Nt*gt).floor()},this.setDrawingBufferSize=function(y,F,W){bt=y,Nt=F,gt=W,e.width=Math.floor(y*W),e.height=Math.floor(F*W),this.setViewport(0,0,y,F)},this.setEffects=function(y){if(S===He){zt("WebGLRenderer: setEffects() requires outputBufferType set to HalfFloatType or FloatType.");return}if(y){for(let F=0;F<y.length;F++)if(y[F].isOutputPass===!0){Vt("WebGLRenderer: OutputPass is not needed in setEffects(). Tone mapping and color space conversion are applied automatically.");break}}D.setEffects(y||[])},this.getCurrentViewport=function(y){return y.copy(et)},this.getViewport=function(y){return y.copy(Bt)},this.setViewport=function(y,F,W,B){y.isVector4?Bt.set(y.x,y.y,y.z,y.w):Bt.set(y,F,W,B),X.viewport(et.copy(Bt).multiplyScalar(Gt()).round())},this.getScissor=function(y){return y.copy(Wt)},this.setScissor=function(y,F,W,B){y.isVector4?Wt.set(y.x,y.y,y.z,y.w):Wt.set(y,F,W,B),X.scissor(Et.copy(Wt).multiplyScalar(Gt()).round())},this.getScissorTest=function(){return Xt},this.setScissorTest=function(y){X.setScissorTest(Xt=y)},this.setOpaqueSort=function(y){Dt=y},this.setTransparentSort=function(y){ae=y},this.getClearColor=function(y){return y.copy(C.getClearColor())},this.setClearColor=function(){C.setClearColor(...arguments)},this.getClearAlpha=function(){return C.getClearAlpha()},this.setClearAlpha=function(){C.setClearAlpha(...arguments)},this.clear=function(y=!0,F=!0,W=!0){let B=0;if(y){let k=!1;if(nt!==null){let mt=nt.texture.format;k=f.has(mt)}if(k){let mt=nt.texture.type,Tt=p.has(mt),pt=C.getClearColor(),_t=C.getClearAlpha(),Ut=pt.r,Zt=pt.g,te=pt.b;Tt?(M[0]=Ut,M[1]=Zt,M[2]=te,M[3]=_t,L.clearBufferuiv(L.COLOR,0,M)):(E[0]=Ut,E[1]=Zt,E[2]=te,E[3]=_t,L.clearBufferiv(L.COLOR,0,E))}else B|=L.COLOR_BUFFER_BIT}F&&(B|=L.DEPTH_BUFFER_BIT,this.state.buffers.depth.setMask(!0)),W&&(B|=L.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),B!==0&&L.clear(B)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.setNodesHandler=function(y){y.setRenderer(this),O=y},this.dispose=function(){e.removeEventListener("webglcontextlost",kt,!1),e.removeEventListener("webglcontextrestored",Jt,!1),e.removeEventListener("webglcontextcreationerror",St,!1),C.dispose(),ct.dispose(),K.dispose(),Ot.dispose(),Ft.dispose(),b.dispose(),it.dispose(),P.dispose(),ut.dispose(),Pt.dispose(),J.dispose(),rt.dispose(),rt.removeEventListener("sessionstart",OA),rt.removeEventListener("sessionend",kA),ri.stop()};function kt(y){y.preventDefault(),uA("WebGLRenderer: Context Lost."),U=!0}function Jt(){uA("WebGLRenderer: Context Restored."),U=!1;let y=le.autoReset,F=dt.enabled,W=dt.autoUpdate,B=dt.needsUpdate,k=dt.type;Kt(),le.autoReset=y,dt.enabled=F,dt.autoUpdate=W,dt.needsUpdate=B,dt.type=k}function St(y){zt("WebGLRenderer: A WebGL context could not be created. Reason: ",y.statusMessage)}function Ae(y){let F=y.target;F.removeEventListener("dispose",Ae),Ee(F)}function Ee(y){Hn(y),Ft.remove(y)}function Hn(y){let F=Ft.get(y).programs;F!==void 0&&(F.forEach(function(W){J.releaseProgram(W)}),y.isShaderMaterial&&J.releaseShaderCache(y))}this.renderBufferDirect=function(y,F,W,B,k,mt){F===null&&(F=at);let Tt=k.isMesh&&k.matrixWorld.determinantAffine()<0,pt=dh(y,F,W,B,k);X.setMaterial(B,Tt);let _t=W.index,Ut=1;if(B.wireframe===!0){if(_t=P.getWireframeAttribute(W),_t===void 0)return;Ut=2}let Zt=W.drawRange,te=W.attributes.position,Rt=Zt.start*Ut,ee=(Zt.start+Zt.count)*Ut;mt!==null&&(Rt=Math.max(Rt,mt.start*Ut),ee=Math.min(ee,(mt.start+mt.count)*Ut)),_t!==null?(Rt=Math.max(Rt,0),ee=Math.min(ee,_t.count)):te!=null&&(Rt=Math.max(Rt,0),ee=Math.min(ee,te.count));let ye=ee-Rt;if(ye<0||ye===1/0)return;ut.setup(k,B,pt,W,_t);let ue,he=Z;if(_t!==null&&(ue=x.get(_t),he=ft,he.setIndex(ue)),k.isMesh)B.wireframe===!0?(X.setLineWidth(B.wireframeLinewidth*Gt()),he.setMode(L.LINES)):he.setMode(L.TRIANGLES);else if(k.isLine){let Fe=B.linewidth;Fe===void 0&&(Fe=1),X.setLineWidth(Fe*Gt()),k.isLineSegments?he.setMode(L.LINES):k.isLineLoop?he.setMode(L.LINE_LOOP):he.setMode(L.LINE_STRIP)}else k.isPoints?he.setMode(L.POINTS):k.isSprite&&he.setMode(L.TRIANGLES);if(k.isBatchedMesh)if(qt.get("WEBGL_multi_draw"))he.renderMultiDraw(k._multiDrawStarts,k._multiDrawCounts,k._multiDrawCount);else{let Fe=k._multiDrawStarts,It=k._multiDrawCounts,Oe=k._multiDrawCount,se=_t?x.get(_t).bytesPerElement:1,ai=Ft.get(B).currentProgram.getUniforms();for(let Le=0;Le<Oe;Le++)ai.setValue(L,"_gl_DrawID",Le),he.render(Fe[Le]/se,It[Le])}else if(k.isInstancedMesh)he.renderInstances(Rt,ye,k.count);else if(W.isInstancedBufferGeometry){let Fe=W._maxInstanceCount!==void 0?W._maxInstanceCount:1/0,It=Math.min(W.instanceCount,Fe);he.renderInstances(Rt,ye,It)}else he.render(Rt,ye)};function BA(y,F,W,B){O!==null&&y.isNodeMaterial&&O.setObject(B,y),lt===!0&&Q.setState(y,W,!1),y.transparent===!0&&y.side===ln&&y.forceSinglePass===!1?(y.side=We,y.needsUpdate=!0,hs(y,F,B),y.side=ni,y.needsUpdate=!0,hs(y,F,B),y.side=ln):hs(y,F,B)}this.compile=function(y,F,W=null){W===null&&(W=y),O!==null&&O.renderStart(y,F,W),T=K.get(W),T.init(F),_.push(T),W.traverseVisible(function(k){k.isLight&&k.layers.test(F.layers)&&(T.pushLight(k),k.castShadow&&T.pushShadow(k))}),y!==W&&y.traverseVisible(function(k){k.isLight&&k.layers.test(F.layers)&&(T.pushLight(k),k.castShadow&&T.pushShadow(k))}),T.setupLights(),O!==null&&O.updateLights(T.state.lightsArray),Mt=this.localClippingEnabled,lt=Q.init(this.clippingPlanes,Mt),lt===!0&&Q.setGlobalState(this.clippingPlanes,F),O!==null&&dt.render(T.state.shadowsArray,W,F);let B=new Set;return y.traverse(function(k){if(!(k.isMesh||k.isPoints||k.isLine||k.isSprite))return;let mt=k.material;if(mt)if(Array.isArray(mt))for(let Tt=0;Tt<mt.length;Tt++){let pt=mt[Tt];BA(pt,W,F,k),B.add(pt)}else BA(mt,W,F,k),B.add(mt)}),T=_.pop(),O!==null&&O.renderEnd(),B},this.compileAsync=function(y,F,W=null){let B=this.compile(y,F,W);return new Promise(k=>{function mt(){if(B.forEach(function(Tt){let _t=Ft.get(Tt).currentProgram;(_t===void 0||_t.isReady())&&B.delete(Tt)}),B.size===0){k(y);return}setTimeout(mt,10)}qt.get("KHR_parallel_shader_compile")!==null?mt():setTimeout(mt,10)})};let oo=null;function hh(y){oo&&oo(y)}function OA(){ri.stop()}function kA(){ri.start()}let ri=new Pc;ri.setAnimationLoop(hh),typeof self<"u"&&ri.setContext(self),this.setAnimationLoop=function(y){oo=y,rt.setAnimationLoop(y),y===null?ri.stop():ri.start()},rt.addEventListener("sessionstart",OA),rt.addEventListener("sessionend",kA),this.render=function(y,F){if(F!==void 0&&F.isCamera!==!0){zt("WebGLRenderer.render: camera is not an instance of THREE.Camera.");return}if(U===!0)return;O!==null&&O.renderStart(y,F);let W=rt.enabled===!0&&rt.isPresenting===!0,B=D!==null&&(nt===null||W)&&D.begin(w,nt);if(y.matrixWorldAutoUpdate===!0&&y.updateMatrixWorld(),F.parent===null&&F.matrixWorldAutoUpdate===!0&&F.updateMatrixWorld(),rt.enabled===!0&&rt.isPresenting===!0&&(D===null||D.isCompositing()===!1)&&(rt.cameraAutoUpdate===!0&&rt.updateCamera(F),F=rt.getCamera()),y.isScene===!0&&y.onBeforeRender(w,y,F,nt),T=K.get(y,_.length),T.init(F),T.state.textureUnits=Ot.getTextureUnits(),_.push(T),xt.multiplyMatrices(F.projectionMatrix,F.matrixWorldInverse),F.isArrayCamera?At.setFromArrayCamera(F):$.setFromProjectionMatrix(xt,rn,F.reversedDepth),Mt=this.localClippingEnabled,lt=Q.init(this.clippingPlanes,Mt),R=ct.get(y,g.length),R.init(),g.push(R),this.info.render.frame++,rt.enabled===!0&&rt.isPresenting===!0){let Tt=w.xr.getDepthSensingMesh();Tt!==null&&Ao(Tt,F,-1/0,w.sortObjects)}Ao(y,F,0,w.sortObjects),R.finish(),O!==null&&O.updateLights(T.state.lightsArray),w.sortObjects===!0&&R.sort(Dt,ae),wt=rt.enabled===!1||rt.isPresenting===!1||rt.hasDepthSensing()===!1,wt&&C.addToRenderList(R,y),this.info.autoReset===!0&&this.info.reset(),lt===!0&&Q.beginShadows();let k=T.state.shadowsArray;if(dt.render(k,y,F),lt===!0&&Q.endShadows(),(B&&D.hasRenderPass())===!1){let Tt=R.opaque,pt=R.transmissive;if(T.setupLights(),F.isArrayCamera){let _t=F.cameras;if(pt.length>0)for(let Ut=0,Zt=_t.length;Ut<Zt;Ut++){let te=_t[Ut];VA(Tt,pt,y,te)}wt&&C.render(y);for(let Ut=0,Zt=_t.length;Ut<Zt;Ut++){let te=_t[Ut];GA(R,y,te,te.viewport)}}else pt.length>0&&VA(Tt,pt,y,F),wt&&C.render(y),GA(R,y,F)}nt!==null&&V===0&&(Ot.updateMultisampleRenderTarget(nt),Ot.updateRenderTargetMipmap(nt)),B&&D.end(w),y.isScene===!0&&y.onAfterRender(w,y,F),ut.resetDefaultState(),H=-1,tt=null,_.pop(),_.length>0?(T=_[_.length-1],Ot.setTextureUnits(T.state.textureUnits),lt===!0&&Q.setGlobalState(w.clippingPlanes,T.state.camera)):T=null,g.pop(),g.length>0?R=g[g.length-1]:R=null,O!==null&&O.renderEnd()};function Ao(y,F,W,B){if(y.visible===!1)return;if(y.layers.test(F.layers)){if(y.isGroup)W=y.renderOrder;else if(y.isLOD)y.autoUpdate===!0&&y.update(F);else if(y.isLight)T.pushLight(y),y.castShadow&&T.pushShadow(y);else if(y.isSprite){let Tt=F.isArrayCamera?At:$;if(!y.frustumCulled||y.intersectsFrustum(Tt)){B&&Ct.setFromMatrixPosition(y.matrixWorld).applyMatrix4(xt);let pt=it.update(y),_t=y.material;_t.visible&&R.push(y,pt,_t,W,Ct.z,null,F)}}else if(y.isMesh||y.isLine||y.isPoints){let Tt=F.isArrayCamera?At:$;if(!y.frustumCulled||y.intersectsFrustum(Tt)){let pt=it.update(y),_t=y.material;if(B&&(y.boundingSphere!==void 0?(y.boundingSphere===null&&y.computeBoundingSphere(),Ct.copy(y.boundingSphere.center)):(pt.boundingSphere===null&&pt.computeBoundingSphere(),Ct.copy(pt.boundingSphere.center)),Ct.applyMatrix4(y.matrixWorld).applyMatrix4(xt)),Array.isArray(_t)){let Ut=pt.groups;for(let Zt=0,te=Ut.length;Zt<te;Zt++){let Rt=Ut[Zt],ee=_t[Rt.materialIndex];ee&&ee.visible&&R.push(y,pt,ee,W,Ct.z,Rt,F)}}else _t.visible&&R.push(y,pt,_t,W,Ct.z,null,F)}}}let mt=y.children;for(let Tt=0,pt=mt.length;Tt<pt;Tt++)Ao(mt[Tt],F,W,B)}function GA(y,F,W,B){let{opaque:k,transmissive:mt,transparent:Tt}=y;T.setupLightsView(W),lt===!0&&Q.setGlobalState(w.clippingPlanes,W),B&&X.viewport(et.copy(B)),k.length>0&&rr(k,F,W),mt.length>0&&rr(mt,F,W),Tt.length>0&&rr(Tt,F,W),X.buffers.depth.setTest(!0),X.buffers.depth.setMask(!0),X.buffers.color.setMask(!0),X.setPolygonOffset(!1)}function VA(y,F,W,B){if((W.isScene===!0?W.overrideMaterial:null)!==null)return;if(T.state.transmissionRenderTarget[B.id]===void 0){let Rt=qt.has("EXT_color_buffer_half_float")||qt.has("EXT_color_buffer_float");T.state.transmissionRenderTarget[B.id]=new ze(1,1,{generateMipmaps:!0,type:Rt?yn:He,minFilter:$e,samples:Math.max(4,oe.samples),stencilBuffer:r,resolveDepthBuffer:!1,resolveStencilBuffer:!1,storeMultisampledDepthBuffer:!1,storeMultisampledStencilBuffer:!1,colorSpace:ne.workingColorSpace})}let mt=T.state.transmissionRenderTarget[B.id],Tt=B.viewport||et;mt.setSize(Tt.z*w.transmissionResolutionScale,Tt.w*w.transmissionResolutionScale);let pt=w.getRenderTarget(),_t=w.getActiveCubeFace(),Ut=w.getActiveMipmapLevel();w.setRenderTarget(mt),w.getClearColor(Y),ht=w.getClearAlpha(),ht<1&&w.setClearColor(16777215,.5),w.clear(),wt&&C.render(W);let Zt=w.toneMapping;w.toneMapping=wn;let te=B.viewport;if(B.viewport!==void 0&&(B.viewport=void 0),T.setupLightsView(B),lt===!0&&Q.setGlobalState(w.clippingPlanes,B),rr(y,W,B),Ot.updateMultisampleRenderTarget(mt),Ot.updateRenderTargetMipmap(mt),qt.has("WEBGL_multisampled_render_to_texture")===!1){let Rt=!1;for(let ee=0,ye=F.length;ee<ye;ee++){let ue=F[ee],{object:he,geometry:Fe,material:It,group:Oe}=ue;if(It.side===ln&&he.layers.test(B.layers)){let se=It.side;It.side=We,It.needsUpdate=!0,zA(he,W,B,Fe,It,Oe),It.side=se,It.needsUpdate=!0,Rt=!0}}Rt===!0&&(Ot.updateMultisampleRenderTarget(mt),Ot.updateRenderTargetMipmap(mt))}w.setRenderTarget(pt,_t,Ut),w.setClearColor(Y,ht),te!==void 0&&(B.viewport=te),w.toneMapping=Zt}function rr(y,F,W){let B=F.isScene===!0?F.overrideMaterial:null;for(let k=0,mt=y.length;k<mt;k++){let Tt=y[k],{object:pt,geometry:_t,group:Ut}=Tt,Zt=Tt.material;Zt.allowOverride===!0&&B!==null&&(Zt=B),pt.layers.test(W.layers)&&zA(pt,F,W,_t,Zt,Ut)}}function zA(y,F,W,B,k,mt){O!==null&&k.isNodeMaterial&&O.setObject(y,k),y.onBeforeRender(w,F,W,B,k,mt),y.modelViewMatrix.multiplyMatrices(W.matrixWorldInverse,y.matrixWorld),y.normalMatrix.getNormalMatrix(y.modelViewMatrix),k.onBeforeRender(w,F,W,B,y,mt),k.transparent===!0&&k.side===ln&&k.forceSinglePass===!1?(k.side=We,k.needsUpdate=!0,w.renderBufferDirect(W,F,B,k,y,mt),k.side=ni,k.needsUpdate=!0,w.renderBufferDirect(W,F,B,k,y,mt),k.side=ln):w.renderBufferDirect(W,F,B,k,y,mt),y.onAfterRender(w,F,W,B,k,mt)}function WA(y){let F=0;for(let W of y)W.texture!==null&&F++;return F}function hs(y,F,W){F.isScene!==!0&&(F=at);let B=Ft.get(y),k=T.state.lights,mt=T.state.shadowsArray,Tt=k.state.version,pt=J.getParameters(y,k.state,mt,F,W,T.state.lightProbeGridArray),_t=J.getProgramCacheKey(pt),Ut=B.programs;B.environment=y.isMeshStandardMaterial||y.isMeshLambertMaterial||y.isMeshPhongMaterial?F.environment:null,B.fog=F.fog;let Zt=y.isMeshStandardMaterial||y.isMeshLambertMaterial&&!y.envMap||y.isMeshPhongMaterial&&!y.envMap;B.envMap=b.get(y.envMap||B.environment,Zt),B.envMapRotation=B.environment!==null&&y.envMap===null?F.environmentRotation:y.envMapRotation,Ut===void 0&&(y.addEventListener("dispose",Ae),Ut=new Map,B.programs=Ut,B.programVariants=new Map);let te=Ut.get(_t);if(te!==void 0){if(B.currentProgram===te&&B.lightsStateVersion===Tt)return YA(y,pt),te}else pt.uniforms=J.getUniforms(y),O!==null&&y.isNodeMaterial&&O.build(y,W,pt),y.onBeforeCompile(pt,w),te=J.acquireProgram(pt,_t),Ut.set(_t,te),B.uniforms=pt.uniforms;let Rt=B.uniforms;return(!y.isShaderMaterial&&!y.isRawShaderMaterial||y.clipping===!0)&&(Rt.clippingPlanes=Q.uniform),YA(y,pt),B.needsLights=ph(y),B.lightsStateVersion=Tt,B.needsLights&&(Rt.ambientLightColor.value=k.state.ambient,Rt.lightProbe.value=k.state.probe,Rt.sunLights.value=k.state.sun,Rt.sunLightShadows.value=k.state.sunShadow,Rt.directionalLights.value=k.state.directional,Rt.directionalLightShadows.value=k.state.directionalShadow,Rt.spotLights.value=k.state.spot,Rt.spotLightShadows.value=k.state.spotShadow,Rt.rectAreaLights.value=k.state.rectArea,Rt.ltc_1.value=k.state.rectAreaLTC1,Rt.ltc_2.value=k.state.rectAreaLTC2,Rt.pointLights.value=k.state.point,Rt.pointLightShadows.value=k.state.pointShadow,Rt.hemisphereLights.value=k.state.hemi,Rt.sunShadowMatrix.value=k.state.sunShadowMatrix,Rt.sunShadowCascade.value=k.state.sunShadowCascade,Rt.directionalShadowMatrix.value=k.state.directionalShadowMatrix,Rt.spotLightMatrix.value=k.state.spotLightMatrix,Rt.spotLightMap.value=k.state.spotLightMap,Rt.pointShadowMatrix.value=k.state.pointShadowMatrix),B.numLightProbeGrids=WA(T.state.lightProbeGridArray),B.currentProgram=te,B.uniformsList=null,te}function uh(y,F,W,B,k){let mt=Ft.get(y),Tt=mt.currentProgram.id+","+B+","+k,pt=mt.programVariants.get(Tt);return pt===void 0?(pt=hs(y,F,W),mt.programVariants.set(Tt,pt)):(mt.currentProgram=pt,mt.uniformsList=null,mt.outputColorSpace=B,mt.toneMapping=k),pt}function HA(y){if(y.uniformsList===null){let F=y.currentProgram.getUniforms();y.uniformsList=rs.seqWithValue(F.seq,y.uniforms)}return y.uniformsList}function YA(y,F){let W=Ft.get(y);W.outputColorSpace=F.outputColorSpace,W.batching=F.batching,W.batchingColor=F.batchingColor,W.instancing=F.instancing,W.instancingColor=F.instancingColor,W.instancingMorph=F.instancingMorph,W.skinning=F.skinning,W.morphTargets=F.morphTargets,W.morphNormals=F.morphNormals,W.morphColors=F.morphColors,W.morphTargetsCount=F.morphTargetsCount,W.numClippingPlanes=F.numClippingPlanes,W.numIntersection=F.numClipIntersection,W.vertexAlphas=F.vertexAlphas,W.vertexTangents=F.vertexTangents,W.toneMapping=F.toneMapping}function dh(y,F,W,B,k){F.isScene!==!0&&(F=at),Ot.resetTextureUnits();let mt=F.fog,Tt=B.isMeshStandardMaterial||B.isMeshLambertMaterial||B.isMeshPhongMaterial?F.environment:null,pt=nt===null?w.outputColorSpace:nt.isXRRenderTarget===!0?nt.texture.colorSpace:ne.workingColorSpace,_t=B.isMeshStandardMaterial||B.isMeshLambertMaterial&&!B.envMap||B.isMeshPhongMaterial&&!B.envMap,Ut=b.get(B.envMap||Tt,_t),Zt=B.vertexColors===!0&&!!W.attributes.color&&W.attributes.color.itemSize===4,te=!!W.attributes.tangent&&(!!B.normalMap||B.anisotropy>0),Rt=!!W.morphAttributes.position,ee=!!W.morphAttributes.normal,ye=!!W.morphAttributes.color,ue=wn;B.toneMapped&&(nt===null||nt.isXRRenderTarget===!0)&&(ue=w.toneMapping);let he=W.morphAttributes.position||W.morphAttributes.normal||W.morphAttributes.color,Fe=he!==void 0?he.length:0,It=Ft.get(B),Oe=T.state.lights;if(lt===!0&&(Mt===!0||y!==tt)){let pe=y===tt&&B.id===H;Q.setState(B,y,pe)}let se=!1,ai=!1;B.version===It.__version?It.needsLights&&It.lightsStateVersion!==Oe.state.version||k.isBatchedMesh&&It.batching===!1||!k.isBatchedMesh&&It.batching===!0||k.isBatchedMesh&&It.batchingColor===!0&&k._colorsTexture===null||k.isBatchedMesh&&It.batchingColor===!1&&k._colorsTexture!==null||k.isInstancedMesh&&It.instancing===!1||!k.isInstancedMesh&&It.instancing===!0||k.isSkinnedMesh&&It.skinning===!1||!k.isSkinnedMesh&&It.skinning===!0||k.isInstancedMesh&&It.instancingColor===!0&&k.instanceColor===null||k.isInstancedMesh&&It.instancingColor===!1&&k.instanceColor!==null||k.isInstancedMesh&&It.instancingMorph===!0&&k.morphTexture===null||k.isInstancedMesh&&It.instancingMorph===!1&&k.morphTexture!==null||It.envMap!==Ut||B.fog===!0&&It.fog!==mt||It.numClippingPlanes!==void 0&&(It.numClippingPlanes!==Q.numPlanes||It.numIntersection!==Q.numIntersection)||It.vertexAlphas!==Zt||It.vertexTangents!==te||It.morphTargets!==Rt||It.morphNormals!==ee||It.morphColors!==ye||It.morphTargetsCount!==Fe||It.numLightProbeGrids!==WA(T.state.lightProbeGridArray)?se=!0:(It.outputColorSpace!==pt||It.toneMapping!==ue)&&(ai=!0):(se=!0,It.__version=B.version);let Le=It.currentProgram;(se===!0||ai===!0)&&(Le=ai===!0?uh(B,F,k,pt,ue):hs(B,F,k),O&&B.isNodeMaterial&&O.onUpdateProgram(B,Le,It));let ar=!1,Yn=!1,oi=!1,ie=Le.getUniforms(),Ce=It.uniforms;if(X.useProgram(Le.program)&&(ar=!0,Yn=!0,oi=!0),B.id!==H&&(H=B.id,Yn=!0),ar||tt!==y){X.buffers.depth.getReversed()&&y.reversedDepth!==!0&&(y._reversedDepth=!0,y.updateProjectionMatrix()),ie.setValue(L,"projectionMatrix",y.projectionMatrix),ie.setValue(L,"viewMatrix",y.matrixWorldInverse);let Te=ie.map.cameraPosition;Te!==void 0&&Te.setValue(L,Ht.setFromMatrixPosition(y.matrixWorld)),oe.logarithmicDepthBuffer&&ie.setValue(L,"logDepthBufFC",2/(Math.log(y.far+1)/Math.LN2)),(B.isMeshPhongMaterial||B.isMeshToonMaterial||B.isMeshLambertMaterial||B.isMeshBasicMaterial||B.isMeshStandardMaterial||B.isShaderMaterial)&&ie.setValue(L,"isOrthographic",y.isOrthographicCamera===!0),tt!==y&&(tt=y,Yn=!0,oi=!0)}if(It.needsLights&&(Oe.state.sunShadowMap.length>0&&ie.setValue(L,"sunShadowMap",Oe.state.sunShadowMap,Ot),Oe.state.directionalShadowMap.length>0&&ie.setValue(L,"directionalShadowMap",Oe.state.directionalShadowMap,Ot),Oe.state.spotShadowMap.length>0&&ie.setValue(L,"spotShadowMap",Oe.state.spotShadowMap,Ot),Oe.state.pointShadowMap.length>0&&ie.setValue(L,"pointShadowMap",Oe.state.pointShadowMap,Ot)),k.isSkinnedMesh){ie.setOptional(L,k,"bindMatrix"),ie.setOptional(L,k,"bindMatrixInverse");let pe=k.skeleton;pe&&(pe.boneTexture===null&&pe.computeBoneTexture(),ie.setValue(L,"boneTexture",pe.boneTexture,Ot))}k.isBatchedMesh&&(ie.setOptional(L,k,"batchingTexture"),ie.setValue(L,"batchingTexture",k._matricesTexture,Ot),ie.setOptional(L,k,"batchingIdTexture"),ie.setValue(L,"batchingIdTexture",k._indirectTexture,Ot),ie.setOptional(L,k,"batchingColorTexture"),k._colorsTexture!==null&&ie.setValue(L,"batchingColorTexture",k._colorsTexture,Ot));let hn=W.morphAttributes;if((hn.position!==void 0||hn.normal!==void 0||hn.color!==void 0)&&j.update(k,W,Le),(Yn||It.receiveShadow!==k.receiveShadow)&&(It.receiveShadow=k.receiveShadow,ie.setValue(L,"receiveShadow",k.receiveShadow)),(B.isMeshStandardMaterial||B.isMeshLambertMaterial||B.isMeshPhongMaterial)&&B.envMap===null&&F.environment!==null&&(Ce.envMapIntensity.value=F.environmentIntensity),Ce.dfgLUT!==void 0&&(Ce.dfgLUT.value=ug()),Yn){if(ie.setValue(L,"toneMappingExposure",w.toneMappingExposure),It.needsLights&&fh(Ce,oi),mt&&B.fog===!0&&st.refreshFogUniforms(Ce,mt),st.refreshMaterialUniforms(Ce,B,gt,Nt,T.state.transmissionRenderTarget[y.id]),It.needsLights&&It.numLightProbeGrids>0){let pe=v,Te=0;for(let Cn of T.state.lightProbeGridArray)Cn.texture!==null&&(pe.textures[Te]=Cn.texture,pe.min[Te]=Cn.boundingBox.min,pe.max[Te]=Cn.boundingBox.max,pe.resolution[Te]=Cn.resolution,Te++);for(let Cn in pe)pe[Cn].length=Te;Ce.probesSH.value=pe.textures,Ce.probesMin.value=pe.min,Ce.probesMax.value=pe.max,Ce.probesResolution.value=pe.resolution}rs.upload(L,HA(It),Ce,Ot)}if(B.isShaderMaterial&&B.uniformsNeedUpdate===!0&&(rs.upload(L,HA(It),Ce,Ot),B.uniformsNeedUpdate=!1),B.isSpriteMaterial&&ie.setValue(L,"center",k.center),ie.setValue(L,"modelViewMatrix",k.modelViewMatrix),ie.setValue(L,"normalMatrix",k.normalMatrix),ie.setValue(L,"modelMatrix",k.matrixWorld),B.uniformsGroups!==void 0){let pe=B.uniformsGroups;for(let Te=0,Cn=pe.length;Te<Cn;Te++){let ZA=pe[Te];Pt.update(ZA,Le),Pt.bind(ZA,Le)}}return Le}function fh(y,F){y.ambientLightColor.needsUpdate=F,y.lightProbe.needsUpdate=F,y.sunLights.needsUpdate=F,y.sunLightShadows.needsUpdate=F,y.directionalLights.needsUpdate=F,y.directionalLightShadows.needsUpdate=F,y.pointLights.needsUpdate=F,y.pointLightShadows.needsUpdate=F,y.spotLights.needsUpdate=F,y.spotLightShadows.needsUpdate=F,y.rectAreaLights.needsUpdate=F,y.hemisphereLights.needsUpdate=F}function ph(y){return y.isMeshLambertMaterial||y.isMeshToonMaterial||y.isMeshPhongMaterial||y.isMeshStandardMaterial||y.isShadowMaterial||y.isShaderMaterial&&y.lights===!0}this.getActiveCubeFace=function(){return q},this.getActiveMipmapLevel=function(){return V},this.getRenderTarget=function(){return nt},this.setRenderTargetTextures=function(y,F,W){let B=Ft.get(y);B.__autoAllocateDepthBuffer=y.resolveDepthBuffer===!1,B.__autoAllocateDepthBuffer===!1&&(B.__useRenderToTexture=!1),Ft.get(y.texture).__webglTexture=F,Ft.get(y.depthTexture).__webglTexture=B.__autoAllocateDepthBuffer?void 0:W,B.__hasExternalTextures=!0},this.setRenderTargetFramebuffer=function(y,F){let W=Ft.get(y);W.__webglFramebuffer=F,W.__useDefaultFramebuffer=F===void 0},this.setRenderTarget=function(y,F=0,W=0){nt=y,q=F,V=W;let B=null,k=!1,mt=!1;if(y){let pt=Ft.get(y);if(pt.__useDefaultFramebuffer!==void 0){X.bindFramebuffer(L.FRAMEBUFFER,pt.__webglFramebuffer),et.copy(y.viewport),Et.copy(y.scissor),Lt=y.scissorTest,X.viewport(et),X.scissor(Et),X.setScissorTest(Lt),H=-1;return}else if(pt.__webglFramebuffer===void 0)Ot.setupRenderTarget(y);else if(pt.__hasExternalTextures)Ot.rebindTextures(y,Ft.get(y.texture).__webglTexture,Ft.get(y.depthTexture).__webglTexture);else if(y.depthBuffer){let Zt=y.depthTexture;if(pt.__boundDepthTexture!==Zt){if(Zt!==null&&Ft.has(Zt)&&(y.width!==Zt.image.width||y.height!==Zt.image.height))throw new Error("THREE.WebGLRenderer: Attached DepthTexture is initialized to the incorrect size.");Ot.setupDepthRenderbuffer(y)}}let _t=y.texture;(_t.isData3DTexture||_t.isDataArrayTexture||_t.isCompressedArrayTexture)&&(mt=!0);let Ut=Ft.get(y).__webglFramebuffer;y.isWebGLCubeRenderTarget?(Array.isArray(Ut[F])?B=Ut[F][W]:B=Ut[F],k=!0):y.samples>0&&Ot.useMultisampledRTT(y)===!1?B=Ft.get(y).__webglMultisampledFramebuffer:Array.isArray(Ut)?B=Ut[W]:B=Ut,et.copy(y.viewport),Et.copy(y.scissor),Lt=y.scissorTest}else et.copy(Bt).multiplyScalar(gt).floor(),Et.copy(Wt).multiplyScalar(gt).floor(),Lt=Xt;if(W!==0&&(B=z),X.bindFramebuffer(L.FRAMEBUFFER,B)&&X.drawBuffers(y,B),X.viewport(et),X.scissor(Et),X.setScissorTest(Lt),k){let pt=Ft.get(y.texture);L.framebufferTexture2D(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_CUBE_MAP_POSITIVE_X+F,pt.__webglTexture,W)}else if(mt){let pt=F;for(let _t=0;_t<y.textures.length;_t++){let Ut=Ft.get(y.textures[_t]);L.framebufferTextureLayer(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0+_t,Ut.__webglTexture,W,pt)}}else if(y!==null&&W!==0){let pt=Ft.get(y.texture);L.framebufferTexture2D(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,pt.__webglTexture,W)}H=-1};function XA(y){let F=Ft.get(y);return(F.__readFormat!==y.format||F.__readType!==y.type)&&(F.__readFormat=y.format,F.__readType=y.type,F.__formatReadable=oe.textureFormatReadable(y.format),F.__typeReadable=oe.textureTypeReadable(y.type)),F}this.readRenderTargetPixels=function(y,F,W,B,k,mt,Tt,pt=0){if(!(y&&y.isWebGLRenderTarget)){zt("WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");return}let _t=Ft.get(y).__webglFramebuffer;if(y.isWebGLCubeRenderTarget&&Tt!==void 0&&(_t=_t[Tt],Array.isArray(_t)&&(_t=_t[0])),_t){X.bindFramebuffer(L.FRAMEBUFFER,_t);try{let Ut=y.textures[pt],Zt=Ut.format,te=Ut.type;y.textures.length>1&&L.readBuffer(L.COLOR_ATTACHMENT0+pt);let Rt=XA(Ut);if(Rt.__formatReadable===!1){zt("WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.");return}if(Rt.__typeReadable===!1){zt("WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.");return}F>=0&&F<=y.width-B&&W>=0&&W<=y.height-k&&L.readPixels(F,W,B,k,ot.convert(Zt),ot.convert(te),mt)}finally{let Ut=nt!==null?Ft.get(nt).__webglFramebuffer:null;X.bindFramebuffer(L.FRAMEBUFFER,Ut)}}},this.readRenderTargetPixelsAsync=async function(y,F,W,B,k,mt,Tt,pt=0){if(!(y&&y.isWebGLRenderTarget))throw new Error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");let _t=Ft.get(y).__webglFramebuffer;if(y.isWebGLCubeRenderTarget&&Tt!==void 0&&(_t=_t[Tt],Array.isArray(_t)&&(_t=_t[0])),_t)if(F>=0&&F<=y.width-B&&W>=0&&W<=y.height-k){X.bindFramebuffer(L.FRAMEBUFFER,_t);let Ut=y.textures[pt],Zt=Ut.format,te=Ut.type;y.textures.length>1&&L.readBuffer(L.COLOR_ATTACHMENT0+pt);let Rt=XA(Ut);if(Rt.__formatReadable===!1)throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in RGBA or implementation defined format.");if(Rt.__typeReadable===!1)throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in UnsignedByteType or implementation defined type.");let ee=L.createBuffer();L.bindBuffer(L.PIXEL_PACK_BUFFER,ee),L.bufferData(L.PIXEL_PACK_BUFFER,mt.byteLength,L.STREAM_READ),L.readPixels(F,W,B,k,ot.convert(Zt),ot.convert(te),0),L.bindBuffer(L.PIXEL_PACK_BUFFER,null);let ye=nt!==null?Ft.get(nt).__webglFramebuffer:null;X.bindFramebuffer(L.FRAMEBUFFER,ye);let ue=L.fenceSync(L.SYNC_GPU_COMMANDS_COMPLETE,0);return L.flush(),await sc(L,ue,4),L.bindBuffer(L.PIXEL_PACK_BUFFER,ee),L.getBufferSubData(L.PIXEL_PACK_BUFFER,0,mt),L.bindBuffer(L.PIXEL_PACK_BUFFER,null),L.deleteBuffer(ee),L.deleteSync(ue),mt}else throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: requested read bounds are out of range.")},this.copyFramebufferToTexture=function(y,F=null,W=0){let B=Math.pow(2,-W),k=Math.floor(y.image.width*B),mt=Math.floor(y.image.height*B),Tt=F!==null?F.x:0,pt=F!==null?F.y:0;Ot.setTexture2D(y,0),L.copyTexSubImage2D(L.TEXTURE_2D,W,0,0,Tt,pt,k,mt),X.unbindTexture()},this.copyTextureToTexture=function(y,F,W=null,B=null,k=0,mt=0){let Tt,pt,_t,Ut,Zt,te,Rt,ee,ye,ue=y.isCompressedTexture?y.mipmaps[mt]:y.image;if(W!==null)Tt=W.max.x-W.min.x,pt=W.max.y-W.min.y,_t=W.isBox3?W.max.z-W.min.z:1,Ut=W.min.x,Zt=W.min.y,te=W.isBox3?W.min.z:0;else{let ie=Math.pow(2,-k);Tt=Math.floor(ue.width*ie),pt=Math.floor(ue.height*ie),y.isDataArrayTexture?_t=ue.depth:y.isData3DTexture?_t=Math.floor(ue.depth*ie):_t=1,Ut=0,Zt=0,te=0}B!==null?(Rt=B.x,ee=B.y,ye=B.z):(Rt=0,ee=0,ye=0);let he=ot.convert(F.format),Fe=ot.convert(F.type),It;F.isData3DTexture?(Ot.setTexture3D(F,0),It=L.TEXTURE_3D):F.isDataArrayTexture||F.isCompressedArrayTexture?(Ot.setTexture2DArray(F,0),It=L.TEXTURE_2D_ARRAY):(Ot.setTexture2D(F,0),It=L.TEXTURE_2D),X.activeTexture(L.TEXTURE0),X.pixelStorei(L.UNPACK_FLIP_Y_WEBGL,F.flipY),X.pixelStorei(L.UNPACK_PREMULTIPLY_ALPHA_WEBGL,F.premultiplyAlpha),X.pixelStorei(L.UNPACK_ALIGNMENT,F.unpackAlignment);let Oe=X.getParameter(L.UNPACK_ROW_LENGTH),se=X.getParameter(L.UNPACK_IMAGE_HEIGHT),ai=X.getParameter(L.UNPACK_SKIP_PIXELS),Le=X.getParameter(L.UNPACK_SKIP_ROWS),ar=X.getParameter(L.UNPACK_SKIP_IMAGES);X.pixelStorei(L.UNPACK_ROW_LENGTH,ue.width),X.pixelStorei(L.UNPACK_IMAGE_HEIGHT,ue.height),X.pixelStorei(L.UNPACK_SKIP_PIXELS,Ut),X.pixelStorei(L.UNPACK_SKIP_ROWS,Zt),X.pixelStorei(L.UNPACK_SKIP_IMAGES,te);let Yn=y.isDataArrayTexture||y.isData3DTexture,oi=F.isDataArrayTexture||F.isData3DTexture;if(y.isDepthTexture){let ie=Ft.get(y),Ce=Ft.get(F),hn=Ft.get(ie.__renderTarget),pe=Ft.get(Ce.__renderTarget);X.bindFramebuffer(L.READ_FRAMEBUFFER,hn.__webglFramebuffer),X.bindFramebuffer(L.DRAW_FRAMEBUFFER,pe.__webglFramebuffer);for(let Te=0;Te<_t;Te++)Yn&&(L.framebufferTextureLayer(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,Ft.get(y).__webglTexture,k,te+Te),L.framebufferTextureLayer(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,Ft.get(F).__webglTexture,mt,ye+Te)),L.blitFramebuffer(Ut,Zt,Ut+Tt,Zt+pt,Rt,ee,Rt+Tt,ee+pt,L.DEPTH_BUFFER_BIT,L.NEAREST);X.bindFramebuffer(L.READ_FRAMEBUFFER,null),X.bindFramebuffer(L.DRAW_FRAMEBUFFER,null)}else if(k!==0||y.isRenderTargetTexture||Ft.has(y)){let ie=Ft.get(y),Ce=Ft.get(F);X.bindFramebuffer(L.READ_FRAMEBUFFER,I),X.bindFramebuffer(L.DRAW_FRAMEBUFFER,G);for(let hn=0;hn<_t;hn++)Yn?L.framebufferTextureLayer(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,ie.__webglTexture,k,te+hn):L.framebufferTexture2D(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,ie.__webglTexture,k),oi?L.framebufferTextureLayer(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,Ce.__webglTexture,mt,ye+hn):L.framebufferTexture2D(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,Ce.__webglTexture,mt),k!==0?L.blitFramebuffer(Ut,Zt,Ut+Tt,Zt+pt,Rt,ee,Rt+Tt,ee+pt,L.COLOR_BUFFER_BIT,L.NEAREST):oi?L.copyTexSubImage3D(It,mt,Rt,ee,ye+hn,Ut,Zt,Tt,pt):L.copyTexSubImage2D(It,mt,Rt,ee,Ut,Zt,Tt,pt);X.bindFramebuffer(L.READ_FRAMEBUFFER,null),X.bindFramebuffer(L.DRAW_FRAMEBUFFER,null)}else oi?y.isDataTexture||y.isData3DTexture?L.texSubImage3D(It,mt,Rt,ee,ye,Tt,pt,_t,he,Fe,ue.data):F.isCompressedArrayTexture?L.compressedTexSubImage3D(It,mt,Rt,ee,ye,Tt,pt,_t,he,ue.data):L.texSubImage3D(It,mt,Rt,ee,ye,Tt,pt,_t,he,Fe,ue):y.isDataTexture?L.texSubImage2D(L.TEXTURE_2D,mt,Rt,ee,Tt,pt,he,Fe,ue.data):y.isCompressedTexture?L.compressedTexSubImage2D(L.TEXTURE_2D,mt,Rt,ee,ue.width,ue.height,he,ue.data):L.texSubImage2D(L.TEXTURE_2D,mt,Rt,ee,Tt,pt,he,Fe,ue);X.pixelStorei(L.UNPACK_ROW_LENGTH,Oe),X.pixelStorei(L.UNPACK_IMAGE_HEIGHT,se),X.pixelStorei(L.UNPACK_SKIP_PIXELS,ai),X.pixelStorei(L.UNPACK_SKIP_ROWS,Le),X.pixelStorei(L.UNPACK_SKIP_IMAGES,ar),mt===0&&F.generateMipmaps===!0&&F.mipmapsAutoUpdate===!0&&L.generateMipmap(It),X.unbindTexture()},this.initRenderTarget=function(y){Ft.get(y).__webglFramebuffer===void 0&&Ot.setupRenderTarget(y)},this.initTexture=function(y){y.isCubeTexture?Ot.setTextureCube(y,0):y.isData3DTexture?Ot.setTexture3D(y,0):y.isDataArrayTexture||y.isCompressedArrayTexture?Ot.setTexture2DArray(y,0):Ot.setTexture2D(y,0),X.unbindTexture()},this.resetState=function(){q=0,V=0,nt=null,X.reset(),ut.reset()},typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}get coordinateSystem(){return rn}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(t){this._outputColorSpace=t;let e=this.getContext();e.drawingBufferColorSpace=ne._getDrawingBufferColorSpace(t),e.unpackColorSpace=ne._getUnpackColorSpace()}};var qc={t0:175.568,dur:27.042,bars:[0,2.452,4.907,7.366,9.825,12.284,14.743,17.202,19.661,22.12,24.579,27.042],wfRate:120,lvRate:60,rdRate:10,swap:[14.743,19.661],echo:22.12,handover:24.579,overlap:4.907,bpmA:100,bpmB:95.21,meetBpm:97.602,alignMs:-8.005,truePeak:-3.1,spreadLu:1.41,specRate:30,specBands:96};var Jc="y8O+wcS/s7S5t7a3t7e4t7e3tKqytra3t7a2t7W2t7a1tKuytrW1tra1t7a1tra1tba1ta2twdDHua+grrm0sLKztLW2tbKrtLi3trW2tbS1tbS0tbS0tbSztbSztLWztLSzs7SysLGztLOztLOxsbO0s7O0s7O0s7Kzs7Csr7KwqqyssK6vr66wrq+vr7CpprO+zMjAxcC3t7eysbKzs7GysbCxsKersbKxsbKxsbGxsLGxr6issLGxsLGxsLCxq6uvsLGwr66vu7/AwLmnrqujq6ypqKipqaifpaytsK+urq6urq+tra6tra6ura2tpqOsraytrqytraysra2srayrp6KqrK2rrKyrq6yrq6yrq6ysq6Ohqqusq6qsq6ipq6ynnoxqv87IysfGvLKwrqqssaysq7GysbGtq6yusbGxrqqsrLCxsK+nqrGvqaursLGwsKuqq66xsLCmssXLwMXGuquvrKyvqqmor7GuqKqxtLGvrrKxsK6oqqqvsK6uqayqnpejrKysr62qrq6rrq+srLCtqqCstri5ubm5urm5urm5urm5ubSttrm5uLm5uLm5uLm5t7e0ys7DvsHFvrK1uLe2t7a3t7e3t7Wtrre2tre2tra2tba2tbWrrra2tbW2tLW2tbW1tLS1tbStq77Pyrezn6y2tbCvsrOztLSxqLC3tLS0s7OzsrKzsrKzsrKzsrGys7GxsrGxsrKxsrCvsrGxsrGwr6uvsLCxsLCxsK+wsK+wsK+vraegoaysrK2rrausrKutqqGntcTIvsG+trO1rquur66srq2sra2no6uurK2trKytrKytrKynoqqsrKusrKurrKurrKuqrKOdqaq1vbmyrammlqOlpKOjpKSjnZmkpqipqKipqKioqKenqKanp6emp6ScoKempqempaampaampaWmpaSbnKSlpaSkpaSkpaSkpaWjpKKXnKSjo6Sjo6SjoqOjoqOdl7K+uLGyq6mgnZiUkJKTlZSUkoaPlpWUjpCQlJWUlY+Oj5GUiouPk5WUlJCNjo+UlJOSjI2NjZKquriwtK6lpKWenKCfnp6enJObm5CWmpydnZ6cnJ2dnJ2dnJ2emZSWkpSbm5ubm5qam5uampqbl4mIlpqZmZmZmJiYmJmZmZmZmJKIhIuVlZeXlpabqLG2ur7AwMLP0snKx8W9r7Gur6yprauvs7KxraurrbGxsK+pq6uwsbCwqqimrqmqqq+wr6+qqaqssK+vrKWrwsi+wMS4p6ysqKipp6qurauhqq6vrquwr62spaemq6yqqqWkqamdjZykp6eqp6appqanp6SmqaSjm6KwsbGxsrGxsrGxsbGwsbCvrKWtr6+urq+urK2trKytq6a9w7q0tLazpqSqqaanp6enqKamppudpaWkpKSjo6OioaKioJeaoKGgnp+fnZ2enJycm5qbmpGSorWyoJmIjpmXkpCRk5SSkpCGmaCXlJSVk5GPjYyNi4qKiYiIiIaFhoWDg4GAgH9+fnt7e3l4eHZ0cnZ4dXJxbm1sa2hoZ2RjY2BkZVlbW1lYVlVOUVBPS0ZGRnCRmIx1bl5nY1ZPSEhIRklHRkdIR0hLS0hJSEZGRUNEQkJBPz8+QEpOS0U+OzY1NjI0My8zMTI3ho+DcF9eZV9CP0VAOz9BPzo3Pn11cm9pamhnZV5WWFdRUE1KREdIPj9ISEE/Pjw7Ozo6OTk4ODw/Pz06OTs7NjMyNDUxMTAxMDAwMDA9TU1EPDUxMi4tLCoqKjJZf39xZ11SUkxFOzYyMjYyKywrMzU2PTc0NjQxLSkqLS8xLiwrKDdAPjkzJycoJignIx0eHBwfTWptV0pCQT4sJRwNDwoGCwUDAFBVQDo4ODQqIhYOFRADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",Kc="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",Qc="uLd6Sbi3e0u3tnpLt7Z5S7e2eEq3tnhJt7Z3SLa2dki2tXZHtrV1Rra1dUW1tXRFtrV1RbW1c0G1tHNBtbRyQbW0ckG1tHFBtLRxQbSzcUC0s3BAtLNwQLOzcD+zsnA/s7JvPbKybz2ysW48srFuPLKxbjuxsW47sbBuO7GwbjqwsG06sLBtOrCvbTuwr208sK9uPLCvbD2wr2w9sK9sPbCvaz2wr2s+sK9rPrCvaz+wr2s/r69qP7CvakCwsGpAsLBpQLGwaEKxsGdDsbBnRLCwZkSwsGZEsLBlRLGwZUSxsGVFsrFlRbKxZUWzsmRFs7NjRLSzZ0S0s2ZGtLNmRrSzZka0tGVGtbRlRrW0ZUa1tGVFtbVkRbW1Y0W1tGJFtbViRbW1YkW1tWREtrVlQ7a1ZUK2tmVCtrZkQra2ZEK2tmRCtrZkQra1Y0K1tWNCtbRjQbS0YkG0s18/s7NePrOzXj6zsl4+srJePrKyXj6ysV09sbFdPbGxXT2wsFo8sK9aPK+vWjyvr1g5r65WOK6uVjiurVY3ra1WN62sVTesrFU3rKtVNaurVTWrq1U1q6pVNquqVTaqqlQ1qalSNqioUjanp1I2p6ZSNqalUjalpVI2pKRSNqOjUjajolI2oqJQNaKiUDWiolA1oqFOMaGhTS2hoE0soKBNK6CfTSufn00rn55NLJ6eTSyenU0snZ1NK52cTSqenU0qo6JTLqalVS2nplUtp6dWLqioVzCpqFcwqqlYMqqqWTOrqlkzrKtdNa2sXjetrF44rq1fPq6tXj+url9Cr65fQ6+uX0Svrl9Er65fRLCvX0Swr19EsbBgRLGwYEWysWBFsbBhRa+uYEaurWBGrq1gRq6tYEatrV9FraxfRa2sX0Wsq19FrKteRaqpXUSpqF1EqKhcRKinXkOnpl9BpqZfQKalX0ClpF9ApKRfQKSjX0CioV9AoJ9fQJ+eX0CdnF4/m5peP5iXXT+Vk108kpFcPJCOXDyOjFw7jIlcO4mHXDuHhFw6hIFcOoJ+XDp8d1k5eXNZOXZvWTVya1Uyb2ZUMmxhVDFpXFMwZldTMGRRUzBiTFMuYEdTLl9DUy5fQVMuXkBSLl4/Ui5YOEwuWDdLLlg3Sy5YN0suVzdKLlc3Si5XN0ouVzhKLlc4Si5RMkIsUC9CK1AuQitMLj8kSC45H0cuOBpGLTgYRS03FkUtNxZELDYWRCw2FUQsNhVDLDUVQyw1EUIsNBE8JywRMB0cBC8bGwIuGRsCLRgaACwXGQArFhkAKhQXACkTFwAnEhUAEQAAAA4AAAAOAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",jc="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAHAAAAHg8EAC8eFwA5KCEAOSghADkoIQA5KCEAOSghAHZJall3TWtZeE9rWX9cb2V/Xm9mf19vZoBgb2aAYHBmgGBwZoVidW2HZ3ZuiGx2bo1we3OPdH1zkHZ9c5N5f3iTen94k3t/eJR7f3iUe394l3yEfJh8hX6ZfoV/mX6Ff5l+hX+af4V/mn+Ff5p/hX+af4aAmn+GgJp/hoCaf4aAnICHgpyAh4KcgYeDnICHg5t/h4ObfYeDm3yHg5p7h4OaeoeDmnqHg5p6h4OaeoeDmnqHg5l5hoOZeYaDmXmGg5l5hoOYeIWDmHiFg5h4hYOYeIWCmHiFgph4hYKYeIWCmHiFgpl4h4KZeIeCmXiHgpl6h4Kae4eCm32Hgpt/h4KbgIeCm3+HgZt/h4Gbf4eBm3+Hgpt/iIKbf4iCm3+IgZt/iIGbf4iBm3+IgZt/iIGbf4iBm3+HgZt/h4Gbf4eBm3+HgZl/hYCYfoN/ln2CfJZ+gnyWfoJ8k3x9epN8fXqSe316knt9epJ7fXqSe316knt9epJ7fXmPend1i3lzcIt4c2+LeHNvi3h0cIt4dXCLeHVwjHl1cY15dXGNeXVxjXp1cY16dXGNenVxjnl3c5F7fHaSe3x2knx8d5V9gXmWfoF5ln+BeZeBgXuYgoF7mIOBe5iDgXuahIR+m4WFfp2IhoGdiYaBnYmGgZ2JhYGdioWBnoqFgZ+NhYGfjoWBn46FgZ+PhYGgkIaBoZGHg6GShYKhk4WCoZOFgqGThIKhk4SCoJOEgqCUhIGhlYSBoZWEgaKWhIGiloSBopaDgaKXg4GjmIOCo5iDgqOZhIKkmYOCpJmDgqSag4KkmoOBpJqDgaSag4GkmoOBpZuEgaWbhIGlm4SBpZyFgaachYGmnYSCp52EgqeehYKnnoWCqJ6FgqiehYKonoWCqJ+EgqifhIKnnoOCqJ+Dgqifg4Kon4OBqJ+Dgaigg4GooYOBqaGDgamig4GpooOBqqKCgamifn+oon19qKJ9faiifX2nonl5p6J4eKeieHimoXV2pJ94daSfenWknnt1o558daKdem6inXttoZt9Z6CafmefmX5nnph9W52Xf1udloBbmZGARZeOgkWWjINFlYqDPJSHhDqThYQ6koGGLZJ9iSyReIkskG+LHo5fixyMKYsbjBCMGowRixqMEosbjBKMHIwPjB2MDowdjAyMHowMix+MDIwgjAuMHY0LjB2MA4wd";var $c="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fHZydGxwZWRVU0Y7hYaHiKWnqKm+v8CztKmqq7WwsbPU1fTz3LeqlGtNRkpEcXY+gmpOeJc9KzBGPEJhWEI7TUVRMkRCTzdAW05TX1xMYmNWZmFlb29zdnNzfoCFioKMgoiBe3d4dnFkYVxKm5ydnoSFhoesra7Awbu8vaCJipOrrOT82m9Hb1FMSSwybGFJbFRCa4U9RhhJHTliTzhDNUdFTj1LRk5ZXlVNV19cW2RfZmFzc257hn+GfH2JiJKPi4+Ki399fXNtYk9EgoOFhp6foKGUlZaJipqbnImWl3dwcej83HB1ZWtXRz0bYV9QWEE5eYk+PSo9JDRwXihKHzw5O1FHTUxBNkZSUVVYTFheZVhkaW9zbm5+gH+Dg4F5g4KDeHdzb2RaU0tCh4iJipaXmZqcnZ6foIeIiXiXmLLU1eXc68eSOThRSBM9ZWFaYz48e4dASCxDGCliTywyHzRFS0ZJT05GSVBNXVdYXl5jdG1ybnyFdXx9h4iGioeIiIiDe4VycmpeWlBJjI2Oj56foKGpqqyfoKChooRxcp+2t+z34raXZzRuY3J5WVd/cGxeiIlfbUVyZFeNdmBzPliMbn9zfH9xhIdsc2pjam54cXiBd2F7jI12goeHf4KBhYV3doB2bmxmY1xQp6ipqoGCg4Sur7CfoKKjpLivsJa5uvb/46aVbW9olZyLZlmej1VUhXqAXlRsWoCWbXSEcouynpeBlZ2MiIx3k4RzeHuEfoSMgoOUl5uKjJyYj42VjpCJg42HgX52dWllmZqbnL/AwcLLzM3Cw6epqpipqrGlpvT8xUWZYVFid1NLQVetkHhFjH9hVkNHWF2GXWR9cHl7jX9+kol9d2ZxdnJzcXVwdnt6bnd/bHt/e3h8fYGBgH2DeHlucGJhWk5CpaanqKipqqu5urvX2L6/wIF/gIjQ0fr1tn6YhmEmeVpeZHKsjm5XhmljWx5XXFp+c2Z7gIZcd2h4b3pwa2ZudHFRcHRscYB6cHp6hHiJhISEjYmEiZF9hHt5c2xiWVNEQ0RFRo+QkZKztLXR0r/AwZWam7PP0PXqxKGThDJVgGhsP1tsjHJYnFhSTy1TWmhwd1xjd3VmdGhXcXdZW2hVa2ZRYmRscXN6eXB8dYJ/g4+FiYqJjIZ9hYB/dHZmZVZLe3x9fp2eoKG6u7y+v7Cxsqmys9Dy8+7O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";var As=qc,ir=i=>Uint8Array.from(atob(i),t=>t.charCodeAt(0)),NA=As;var fg=ir(Jc),pg=ir(Kc),mg=ir(Qc),gg=ir(jc);var th=ir($c),eh=(i,t,e=1,n=0)=>{let s=i.length/e|0,r=Math.max(0,Math.min(s-1.001,t)),a=r|0,o=r-a;return(i[a*e+n]*(1-o)+i[(a+1)*e+n]*o)/255},DA=As.dur,PA=(i,t)=>eh(i?pg:fg,t*As.lvRate)*60-60,ls=(i,t,e)=>eh(i?gg:mg,e*As.rdRate,4,t)*60-60;var nh=(i,t)=>{let e=As.specBands,n=th.length/e|0,s=Math.min(n-1,Math.max(0,i*As.specRate|0));return th[s*e+t]/255};var ih=new URLSearchParams(location.search),_e=(i,t,e)=>i+(t-i)*e,nn=(i,t=0,e=1)=>Math.min(e,Math.max(t,i)),xg=i=>(i=nn(i),i*i*i*(i*(6*i-15)+10));function rh(i=256,t=24){let e=i*i,n=new Uint8Array(e*4),s=7,r=()=>(s=s*16807%2147483647)/2147483647,a=new Float32Array(e),o=new Float32Array(e),A=new Float32Array(e);for(let m=0;m<e;m++)a[m]=r(),o[m]=r(),A[m]=r();let l=m=>{let S=new Float32Array(e);for(let f=0;f<i;f++){let p=0;for(let M=0;M<t;M++)p+=m[f*i+M];for(let M=0;M<i;M++)S[f*i+M]=p/t,p+=m[f*i+(M+t)%i]-m[f*i+M]}return S},c=l(a),u=l(o),h=m=>nn(.5+(m-.5)*Math.sqrt(t)*1.7);for(let m=0;m<e;m++)n[m*4]=h(c[m])*255,n[m*4+1]=h(u[m])*255,n[m*4+2]=A[m]*255,n[m*4+3]=255;let d=new pi(n,i,i,en);return d.wrapS=d.wrapT=zi,d.magFilter=Ie,d.minFilter=$e,d.generateMipmaps=!0,d.anisotropy=4,d.needsUpdate=!0,d}function ah(i,t,e=0){let n=new fi;n.background=new jt(e);for(let a of t){let o=new xe(new An(a.w,a.h),new Xi({color:new jt(a.c??16777215).multiplyScalar(a.i),side:ln}));o.position.set(...a.at),o.lookAt(0,0,0),n.add(o)}let s=new as(i),r=s.fromScene(n,0,.1,100);return s.dispose(),r.texture}var yg="in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}",Sg=`precision highp float;in vec2 vU;out vec4 o;uniform sampler2D tC,tD;uniform vec4 uF;uniform vec2 uP;uniform float uV;
const int N=12;
float lin(float d){float z=d*2.-1.;return 2.*uF.x*uF.y/(uF.y+uF.x-z*(uF.y-uF.x));}
void main(){float z=lin(texture(tD,vU).r);float c=(z-uF.z)/uF.w;c=clamp(c,-1.,1.)*uP.x;float a=abs(c);vec3 col=texture(tC,vU).rgb;
if(a>.0012){vec3 s=col;float w=1.;for(int i=1;i<=N;i++){float t=float(i)*2.39996;float r=sqrt(float(i)/float(N))*a;vec2 d=vec2(cos(t),sin(t))*r*vec2(uP.y,1.);s+=texture(tC,vU+d).rgb;w+=1.;}col=s/w;}
vec2 q=vU-.5;col*=1.-uV*dot(q,q)*1.6;float g=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));col+=(g-.5)/170.;o=vec4(col,1.);}`;function oh(i,t={}){let e=document.getElementById("gl"),n=t.dof&&!ih.has("nodof"),s=new io({canvas:e,antialias:!n,alpha:!1,stencil:!1,powerPreference:"high-performance"});s.toneMapping=t.tone??Hs,s.toneMappingExposure=t.exposure??1,s.setClearColor(723724,1),s.info.autoReset=!1;let r=new fi,a=new Ge(30,1,t.near??1,t.far??400),o={t:0,abs:0,dt:1/60,scroll:0,px:0,py:0,aspect:1,portrait:!0},A=null,l=null,c=null,u=null;if(n){A=new ze(4,4,{type:He,samples:4,depthTexture:new gn(4,4,tn),colorSpace:ke}),A.texture.internalFormat="RGBA8",A.isXRRenderTarget=!0,A.texture.minFilter=A.texture.magFilter=Ie,l=new Ki({glslVersion:js,vertexShader:yg,fragmentShader:Sg,depthTest:!1,depthWrite:!1,uniforms:{tC:{value:A.texture},tD:{value:A.depthTexture},uF:{value:new fe(1,100,10,10)},uP:{value:new yt(.01,1)},uV:{value:t.vignette??.5}}});let w=new Xe;w.setAttribute("position",new Je(new Float32Array([-1,-1,3,-1,-1,3]),2)),c=new fi,w.boundingSphere=new Tn(new N,1e3);let U=new xe(w,l);U.frustumCulled=!1,c.add(U),u=new Si}let h=0;function d(w){let U=innerWidth,O=Math.max(innerHeight,document.documentElement.clientHeight);if(!w&&U===h)return;h=U;let z=e.clientHeight||O,I=U<900?16e5:26e5,G=Math.min(devicePixelRatio||1,2,Math.sqrt(I/(U*z)));s.setPixelRatio(G),s.setSize(U,z,!1),a.aspect=U/z,a.updateProjectionMatrix(),o.aspect=a.aspect,o.portrait=a.aspect<1,A&&A.setSize(Math.round(U*G),Math.round(z*G)),S()}let m=[];function S(){m=[...document.querySelectorAll("[data-screen]")].map((w,U)=>w.offsetTop+(U===0?0:w.offsetHeight-innerHeight)*.5)}let f=()=>{let w=scrollY,U=0;for(;U<m.length-2&&w>m[U+1];)U++;let O=m[U],z=m[U+1]??O+1;return U+nn((w-O)/(z-O))},p={x:0,y:0};addEventListener("pointermove",w=>{p.x=w.clientX/innerWidth*2-1,p.y=w.clientY/innerHeight*2-1},{passive:!0}),addEventListener("touchmove",w=>{let U=w.touches[0];U&&(p.x=U.clientX/innerWidth*2-1,p.y=U.clientY/innerHeight*2-1)},{passive:!0});let M=matchMedia("(prefers-reduced-motion:reduce)").matches,E=[],v=[],R=0,T=!0,g=null;function _(){let w=performance.now();if(s.info.reset(),g(o),n){let U=o.focus??[10,10,.006];l.uniforms.uF.value.set(a.near,a.far,U[0],U[1]),l.uniforms.uP.value.set(U[2],1/a.aspect),s.setRenderTarget(A),s.clear(),s.render(r,a),s.setRenderTarget(null),o.calls=s.info.render.calls,o.tris=s.info.render.triangles,s.render(c,u)}else s.render(r,a),o.calls=s.info.render.calls,o.tris=s.info.render.triangles;v.push(performance.now()-w),E.length>2e4&&(E.length=0,v.length=0)}function D(w){if(!T)return;requestAnimationFrame(D);let U=R?Math.min(.1,(w-R)/1e3):1/60;R&&E.push(w-R),R=w,o.dt=U,M||(o.abs+=U,o.t=o.abs%DA),o.scroll=f();let O=1-Math.exp(-U*6);o.px+=(p.x-o.px)*O,o.py+=(p.y-o.py)*O,_()}document.addEventListener("visibilitychange",()=>{R=0}),(async()=>(await document.fonts.load('500 40px "Host Grotesk"').catch(()=>{}),g=await i({renderer:s,scene:r,camera:a,state:o}),d(!0),addEventListener("resize",()=>d(!1)),ih.has("capture")?(T=!1,document.documentElement.style.scrollBehavior="auto",window.__seek=(w,U)=>(U!=null&&scrollTo(0,U),o.dt=1/60,o.abs=w,o.t=w%DA,o.scroll=f(),_(),s.getContext().finish(),{calls:o.calls,tris:o.tris}),window.__measure=()=>(S(),m),window.__seek(0,0),window.__ready=!0):(requestAnimationFrame(D),window.__ready=!0),window.__tops=()=>(S(),m),window.__stats=()=>{let w=[...E].sort((z,I)=>z-I),U=[...v].sort((z,I)=>z-I),O=(z,I)=>+(z[Math.floor(z.length*I)]??0).toFixed(1);return{frames:w.length,rafHz:w.length?Math.round(1e3/O(w,.5)):0,p50:O(w,.5),p95:O(w,.95),p99:O(w,.99),worst:+(w[w.length-1]??0).toFixed(1),over25pct:+(100*w.filter(z=>z>25).length/(w.length||1)).toFixed(2),jsP50:O(U,.5),jsP95:O(U,.95),calls:o.calls,tris:o.tris,dpr:s.getPixelRatio(),passes:n?2:1,canvas:[e.width,e.height]}},window.__reset=()=>{E.length=0,v.length=0}))()}var ao=new N,sh=new N;function Ah(i){return(t,e,n=.4)=>{let s=e.portrait?i.phone:i.wide,r=Math.min(s.length-2,Math.floor(e.scroll)),a=xg((e.scroll-r-.12)/.76),o=s[r],A=s[r+1];ao.set(_e(o.p[0],A.p[0],a),_e(o.p[1],A.p[1],a),_e(o.p[2],A.p[2],a)),sh.set(_e(o.t[0],A.t[0],a),_e(o.t[1],A.t[1],a),_e(o.t[2],A.t[2],a)),ao.x+=e.px*n+Math.sin(e.abs*.21)*n*.5,ao.y-=e.py*n*.5-Math.sin(e.abs*.17)*n*.25,t.position.copy(ao),t.lookAt(sh);let l=_e(o.fov,A.fov,a);l!==t.fov&&(t.fov=l,t.updateProjectionMatrix()),o.focus&&(e.focus=[_e(o.focus[0],A.focus[0],a),_e(o.focus[1],A.focus[1],a),_e(o.focus[2],A.focus[2],a)])}}var vg="M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z",vn=[-10.5,-3.5,3.5,10.5],si={x0:-16,x1:16,z0:-25,z1:18},Be=64,sr=[-20.4,-15.6,-11.4,-7.2],Wn=-.5,cs={z0:-1.2,z1:10.4},Ye={z:14.6,x0:-6,x1:6},be={x:2.55,z0:-1.1,z1:10.3,n:16};function Mg(){let i=Math.round((si.x1-si.x0)*Be),t=Math.round((si.z1-si.z0)*Be),e=document.createElement("canvas");e.width=i,e.height=t;let n=e.getContext("2d"),s=u=>(u-si.x0)*Be,r=u=>(u-si.z0)*Be;n.fillStyle="rgb(0,255,0)",n.fillRect(0,0,i,t);let a=(u,h,d,m)=>{let S=n.createRadialGradient(s(u),r(h),d*Be*.45,s(u),r(h),d*Be);S.addColorStop(0,`rgba(0,0,0,${m})`),S.addColorStop(1,"rgba(0,0,0,0)"),n.fillStyle=S,n.fillRect(s(u-d),r(h-d),d*2*Be,d*2*Be)};for(let u of vn)for(let h of sr)a(u+Wn,h+.28,h===sr[0]?1.5:2.05,.9);n.globalCompositeOperation="lighter",n.fillStyle="rgb(0,0,255)";for(let u of vn)n.fillRect(s(u+be.x-.34),r(be.z0-.35),.68*Be,(be.z1-be.z0+.7)*Be);n.fillStyle="rgb(255,0,0)",n.strokeStyle="rgb(255,0,0)",n.textAlign="center",n.textBaseline="middle";let o=(u,h,d,m=.3,S=500)=>{n.font=`${S} ${m*Be}px "Host Grotesk"`,n.fillText(u,s(h),r(d))},A=["GAIN","HI","MID","LOW"];vn.forEach((u,h)=>{o(String(h+1),u+Wn,si.z0+1.5,.62),sr.forEach((S,f)=>{let p=f?1.72:1.28;o(A[f],u+Wn,S-p-.42,.29);for(let M=0;M<=10;M++){let E=(-150+30*M)*Math.PI/180,v=p,R=p+(M%5===0?.26:.15);n.lineWidth=(M===5?.05:.032)*Be,n.beginPath(),n.moveTo(s(u+Wn+Math.sin(E)*v),r(S-Math.cos(E)*v)),n.lineTo(s(u+Wn+Math.sin(E)*R),r(S-Math.cos(E)*R)),n.stroke()}}),o("CUE",u+Wn,-5+.05,.24),["10","","8","","6","","4","","2","","0"].forEach((S,f)=>{let p=_e(cs.z0+.3,cs.z1-.3,f/10),M=S!=="";n.lineWidth=(M?.045:.03)*Be;for(let E of[-1,1])n.beginPath(),n.moveTo(s(u+E*.42),r(p)),n.lineTo(s(u+E*(M?1.12:.86)),r(p)),n.stroke();S&&o(S,u-1.62,p,.29)}),["+9","","+6","","+3","","0","","-3","","-6","","-9","","-15","-24"].forEach((S,f)=>{if(S){let p=_e(be.z0,be.z1,f/(be.n-1));n.textAlign="left",o(S,u+be.x+.56,p,.19),n.textAlign="center"}})});for(let u=0;u<=12;u++){let h=_e(Ye.x0+.4,Ye.x1-.4,u/12);n.lineWidth=(u%6===0?.05:.03)*Be,n.beginPath(),n.moveTo(s(h),r(Ye.z+(u%6===0?.55:.5))),n.lineTo(s(h),r(Ye.z+(u%6===0?1.15:.82))),n.stroke()}o("A",Ye.x0-.9,Ye.z,.42),o("B",Ye.x1+.9,Ye.z,.42);let l=new Path2D(vg);n.save(),n.translate(s(11.8),r(14)),n.scale(.027*Be,.027*Be),n.fill(l),n.restore();let c=new Fs(e);return c.anisotropy=8,c.colorSpace=Sn,c.generateMipmaps=!0,c.minFilter=$e,c}function _g(){let{x0:i,x1:t,z0:e,z1:n}=si,s=new xi;s.moveTo(i,-n),s.lineTo(t,-n),s.lineTo(t,-e),s.lineTo(i,-e);let r=(o,A,l,c)=>{let u=new gi;u.moveTo(o,-c),u.lineTo(l,-c),u.lineTo(l,-A),u.lineTo(o,-A),s.holes.push(u)};for(let o of vn)r(o-.17,cs.z0,o+.17,cs.z1);r(Ye.x0,Ye.z-.17,Ye.x1,Ye.z+.17);let a=new Ji(s,{depth:1.2,bevelEnabled:!0,bevelThickness:.035,bevelSize:.035,bevelOffset:0,bevelSegments:2,curveSegments:2});return a.rotateX(-Math.PI/2),a.translate(0,-1.2,0),a}function bg(){let e=new xi;e.moveTo(-1.05,0),e.lineTo(1.05,0),e.lineTo(1.05*.98,1.42*.72),e.bezierCurveTo(1.05*.95,1.42*1.02,1.05*.72,1.42*1.04,1.05*.6,1.42*.96),e.bezierCurveTo(1.05*.3,1.42*.74,-1.05*.3,1.42*.74,-1.05*.6,1.42*.96),e.bezierCurveTo(-1.05*.72,1.42*1.04,-1.05*.95,1.42*1.02,-1.05*.98,1.42*.72);let n=new Ji(e,{depth:1.5,bevelEnabled:!0,bevelThickness:.07,bevelSize:.06,bevelSegments:3,curveSegments:10});return n.translate(0,0,-.75),n.rotateY(Math.PI/2),n.translate(0,.05,0),n}function lh(i,t){let e=[[0,t],[i*.7,t],[i*.72,t-.03],[i*.78,t-.1],[i*.84,t-.28],[i*.87,t*.34],[i*.9,t*.3],[i*1.18,t*.15],[i*1.2,t*.08],[i*1.17,0]],n=120,s=e.length,r=[],a=[],o=[];for(let l=0;l<s;l++)for(let c=0;c<=n;c++){let u=c/n*Math.PI*2,h=e[l][0],d=e[l][1];l>=4&&l<=5&&(h*=1+.028*(Math.cos(u*30)>0?1:-1)*.9),r.push(Math.sin(u)*h,d,-Math.cos(u)*h),o.push(l<=1?1:0)}for(let l=0;l<s-1;l++)for(let c=0;c<n;c++){let u=l*(n+1)+c,h=u+n+1;a.push(u,u+1,h,u+1,h+1,h)}let A=new Xe;return A.setAttribute("position",new Ue(r,3)),A.setAttribute("aTop",new Ue(o,1)),A.setIndex(a),A.computeVertexNormals(),A}var ch=(i,t,e)=>{i.vertexShader=i.vertexShader.replace("#include <common>",`#include <common>
${t}`).replace("#include <project_vertex>",`#include <project_vertex>
${e}`),i.fragmentShader=i.fragmentShader.replace("#include <common>",`#include <common>
${t}`)};oh(async({renderer:i,scene:t,camera:e,state:n})=>{let s=rh(256,28),r=ah(i,[{at:[0,24,-34],w:56,h:6,i:7,c:16775924},{at:[-34,20,6],w:6,h:40,i:9,c:16775408},{at:[30,12,12],w:6,h:30,i:4.2,c:12570879},{at:[0,60,12],w:34,h:18,i:.9}]);t.environment=r,t.environmentIntensity=1,t.environmentRotation.y=0;let a=Mg(),o={value:new Float32Array(5)},A=new xn({color:1381656,metalness:.88,roughness:.38,dithering:!0});A.onBeforeCompile=at=>{at.uniforms.tSilk={value:a},at.uniforms.tGrain={value:s},at.uniforms.uCaps=o,ch(at,"varying vec3 vW;","vW=(modelMatrix*vec4(transformed,1.)).xyz;"),at.fragmentShader=at.fragmentShader.replace("#include <common>",`#include <common>
uniform sampler2D tSilk,tGrain;uniform float uCaps[5];
vec4 sk;float vz;`).replace("#include <map_fragment>",`#include <map_fragment>
vec2 pu=vec2((vW.x+16.)/32.,(vW.z+25.)/43.);sk=texture2D(tSilk,vec2(pu.x,1.-pu.y));
vec4 gr=texture2D(tGrain,vW.zx*vec2(.02,.95));
vz=1.-smoothstep(-.3,-.02,vW.y);
diffuseColor.rgb=mix(diffuseColor.rgb*(.94+.12*gr.r),vec3(.74),sk.r);`).replace("#include <roughnessmap_fragment>","float roughnessFactor=mix(mix(roughness+(gr.g-.5)*.1,.68,sk.r),.08,sk.b*(1.-sk.r));").replace("#include <metalnessmap_fragment>","float metalnessFactor=mix(mix(metalness,0.,sk.r),.0,sk.b);").replace("#include <normal_fragment_maps>","normal=normalize(normal+(viewMatrix*vec4(0.,0.,(gr.r-.5)*.03*(1.-sk.b),0.)).xyz);").replace("#include <lights_fragment_end>",`#include <lights_fragment_end>
float occ=sk.g;occ*=1.-vz;reflectedLight.indirectSpecular*=1.-.86*sk.b*(1.-sk.r);
// Soft analytic shadow under each cap, offset away from the key light. No shadow map.
for(int i=0;i<4;i++){float cx=-10.5+7.*float(i);vec2 d=vec2(vW.x-cx-.22,vW.z-uCaps[i]-.5);vec2 q=abs(d)-vec2(.95,1.35);float sd=length(max(q,0.))+min(max(q.x,q.y),0.);occ*=1.-.82*(1.-smoothstep(-.25,1.05,sd));}
{vec2 d=vec2(vW.x-uCaps[4]-.2,vW.z-14.6-.5);vec2 q=abs(d)-vec2(1.35,.95);float sd=length(max(q,0.))+min(max(q.x,q.y),0.);occ*=1.-.82*(1.-smoothstep(-.25,1.05,sd));}
reflectedLight.indirectDiffuse*=occ;reflectedLight.indirectSpecular*=occ;`)};let l=new xe(_g(),A);t.add(l);let c=new xe(new An(400,400),new xn({color:526346,metalness:.2,roughness:.75,envMapIntensity:.22,dithering:!0}));c.rotation.x=-Math.PI/2,c.position.y=-1.3,t.add(c);let u=new xn({color:1579035,metalness:.05,roughness:.34,dithering:!0});u.onBeforeCompile=at=>{ch(at,"varying vec3 vL;","vL=position;"),at.fragmentShader=at.fragmentShader.replace("#include <map_fragment>",`#include <map_fragment>
float ln=(1.-smoothstep(.04,.058,abs(vL.z)))*smoothstep(.22,.26,vL.y);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.9),ln);`).replace("#include <roughnessmap_fragment>","float roughnessFactor=mix(roughness,.5,ln);")};let h=new kn(bg(),u,5);h.frustumCulled=!1,h.instanceMatrix.setUsage(zn),t.add(h);let d=new Gn(.12,1.4,.4);d.translate(0,-.6,0);let m=new kn(d,new xn({color:789517,metalness:.6,roughness:.5}),5);m.frustumCulled=!1,m.instanceMatrix.setUsage(zn),t.add(m);let S=new xn({color:1315862,metalness:0,roughness:.44,dithering:!0});S.onBeforeCompile=at=>{at.uniforms.tGrain={value:s},at.vertexShader=at.vertexShader.replace("#include <common>",`#include <common>
attribute float aTop;varying float vT;varying vec3 vL;`).replace("#include <begin_vertex>",`#include <begin_vertex>
vT=aTop;vL=position;`),at.fragmentShader=at.fragmentShader.replace("#include <common>",`#include <common>
varying float vT;varying vec3 vL;uniform sampler2D tGrain;float ptr,top;`).replace("#include <map_fragment>",`#include <map_fragment>
top=step(.5,vT);float rr=length(vL.xz);
ptr=(1.-smoothstep(.042,.062,abs(vL.x)))*step(vL.z,-.1)*smoothstep(.08,.1,-vL.z);
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.34,.34,.36),top);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.95),ptr);`).replace("#include <roughnessmap_fragment>","float roughnessFactor=mix(mix(roughness,.3,top),.5,ptr);").replace("#include <metalnessmap_fragment>","float metalnessFactor=top*(1.-ptr);").replace("#include <normal_fragment_maps>","if(top>.5){float ang=atan(vL.x,vL.z);float n=texture2D(tGrain,vec2(ang*7.,rr*.04)).r-.5;vec2 dir=normalize(vL.xz+1e-4);normal=normalize(normal+(viewMatrix*vec4(dir.x*n*.22,0.,dir.y*n*.22,0.)).xyz);}")};let f=lh(1.32,1.5),p=lh(.98,1.3),M=new kn(f,S,12),E=new kn(p,S,4);M.frustumCulled=E.frustumCulled=!1,M.instanceMatrix.setUsage(zn),E.instanceMatrix.setUsage(zn),t.add(M,E);let v=new Gn(1.7,.36,.86,1,1,1);v.translate(0,.18,0);let R=new xn({color:1710620,roughness:.55,metalness:0,emissive:16777215,dithering:!0});R.onBeforeCompile=at=>{at.vertexShader=at.vertexShader.replace("#include <common>",`#include <common>
attribute float aOn;varying float vOn;varying vec3 vCu;`).replace("#include <begin_vertex>",`#include <begin_vertex>
vOn=aOn;vCu=position;`),at.fragmentShader=at.fragmentShader.replace("#include <common>",`#include <common>
varying float vOn;varying vec3 vCu;`).replace("#include <emissivemap_fragment>","totalEmissiveRadiance=vec3(1.,.5,.12)*vOn*1.8*(1.-smoothstep(.07,.12,abs(vCu.z)))*(1.-smoothstep(.62,.68,abs(vCu.x)))*step(.3,vCu.y);")},v.setAttribute("aOn",new mn(new Float32Array(4),1).setUsage(zn));let T=new kn(v,R,4);T.frustumCulled=!1,t.add(T);let g=be.n*vn.length,_=new Qi,D=new An(1,1);D.rotateX(-Math.PI/2),_.index=D.index,_.setAttribute("position",D.getAttribute("position")),_.setAttribute("uv",D.getAttribute("uv"));let w=new Float32Array(g*3),U=new Float32Array(g);for(let at=0,wt=0;at<vn.length;at++)for(let Gt=0;Gt<be.n;Gt++,wt++)w[wt*3]=vn[at]+be.x,w[wt*3+1]=_e(be.z0,be.z1,Gt/(be.n-1)),w[wt*3+2]=Gt;_.setAttribute("aAt",new mn(w,3)),_.setAttribute("aOn",new mn(U,1).setUsage(zn)),_.instanceCount=g;let O=new Qe({transparent:!0,depthWrite:!1,blending:es,toneMapped:!1,vertexShader:`attribute vec3 aAt;attribute float aOn;varying vec2 vU;varying float vOn;varying vec3 vC;
void main(){vU=uv*2.-1.;vOn=aOn;float k=aAt.z;vC=k<2.?vec3(1.,.1,.07):k<6.?vec3(1.,.55,.12):vec3(.96,.97,1.);
vec3 p=vec3(aAt.x+position.x*2.6,.06,aAt.y+position.z*2.6);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,fragmentShader:`varying vec2 vU;varying float vOn;varying vec3 vC;
void main(){vec2 a=abs(vU)*1.3*vec2(3.,5.)*.5;float b=length(max(a-vec2(.5,.2),0.));float core=1.-smoothstep(.0,.06,b);float halo=exp(-b*1.15)*.5;
vec3 lit=vC*(core*1.6+halo)*vOn;vec3 off=vC*core*.06;gl_FragColor=vec4(lit+off,1.);}`}),z=new xe(_,O);z.frustumCulled=!1,t.add(z);let I={n:40,h:18,x0:-26,x1:26,y0:1.4,y1:20,z:-31},G=new Qi,q=new An(1,1);G.index=q.index,G.setAttribute("position",q.getAttribute("position")),G.setAttribute("uv",q.getAttribute("uv"));let V=I.n*I.h,nt=new Float32Array(V*3),H=new Float32Array(V);for(let at=0,wt=0;at<I.n;at++)for(let Gt=0;Gt<I.h;Gt++,wt++)nt[wt*3]=_e(I.x0,I.x1,(at+.5)/I.n),nt[wt*3+1]=_e(I.y0,I.y1,Gt/(I.h-1)),nt[wt*3+2]=Gt/(I.h-1);G.setAttribute("aAt",new mn(nt,3)),G.setAttribute("aOn",new mn(H,1).setUsage(zn)),G.instanceCount=V;let tt=new Qe({transparent:!0,depthWrite:!1,blending:es,toneMapped:!1,vertexShader:`attribute vec3 aAt;attribute float aOn;varying vec2 vU;varying vec3 vC;void main(){vU=uv*2.-1.;float k=aAt.z;vC=(k>.86?vec3(1.,.16,.1):k>.68?vec3(1.,.62,.22):vec3(.92,.94,1.))*(.012+aOn*.32);gl_Position=projectionMatrix*modelViewMatrix*vec4(aAt.x+position.x*1.15,aAt.y+position.y*.8,${I.z}.,1.);}`,fragmentShader:"varying vec2 vU;varying vec3 vC;void main(){vec2 a=abs(vU);float b=max(a.x,a.y);gl_FragColor=vec4(vC*(1.-smoothstep(.72,.98,b)),1.);}"}),et=new xe(G,tt);et.frustumCulled=!1,t.add(et);let Et=new xe(new An(90,40),new xn({color:855311,metalness:.7,roughness:.5,envMapIntensity:.35,dithering:!0}));Et.position.set(0,18,I.z-.2),t.add(Et);let Lt=new Float32Array(I.n),Y=new ce,ht=new an,bt=new N(0,1,0),Nt=new N(1,1,1),gt=new N,Dt=[-60,-60,-60,-60],ae=[0,0,0,0],Bt=[0],Wt=[0,0,0,0],Xt=[0,0,0,0],$=[0,0,0,0],At=new Float32Array(16),lt=at=>at<=-50?0:nn(.08+(at+34)/30*.8),Mt=(at,wt,Gt,L=7)=>at+(wt-at)*(1-Math.exp(-Gt*L)),xt=at=>at<=-48?0:nn(1-Math.pow(nn((-at-6)/42),.8)*.92),Ht=-1,Ct=Ah({phone:[{p:[-12.6,4.5,16.5],t:[-7.9,1.3,-3.5],fov:37,focus:[13,12,.012]},{p:[-2.6,3.5,13],t:[-8.8,1,2.2],fov:38,focus:[11,8,.012]},{p:[-8.2,5.4,1.5],t:[-2.2,.4,-9.5],fov:40,focus:[11.5,8,.01]},{p:[-3,44,25],t:[-3,0,3.5],fov:44,focus:[46,40,.0016]}],wide:[{p:[-16,6.4,19],t:[-1,0,1.5],fov:28,focus:[24,15,.007]},{p:[-1,2.8,10.5],t:[-6.6,.9,2.6],fov:26,focus:[9,6,.007]},{p:[-14,5.5,-2],t:[-3,.5,-11.5],fov:32,focus:[14,9,.006]},{p:[34,40,40],t:[12,0,-5],fov:30,focus:[60,40,8e-4]}]});return at=>{let wt=at.t,Gt=wt<Ht||wt-Ht>.5;Ht=wt;let L=Gt?1:at.dt;for(let X=0;X<4;X++){let le=X<2?ls(X,0,wt):-60,Ft=X<2?PA(X,wt):-60;Dt[X]=Gt?Ft:Mt(Dt[X],Ft,at.dt,7),ae[X]=Mt(ae[X],lt(Dt[X]),Gt?1e3:at.dt,12);let Ot=_e(cs.z1-.3,cs.z0+.3,ae[X]);o.value[X]=Ot,h.setMatrixAt(X,Y.makeTranslation(vn[X],0,Ot)),m.setMatrixAt(X,Y);let b=X<2?PA(X,wt):-60,x=nn((b+31)/23);Wt[X]=x>Wt[X]?x:Math.max(x,Wt[X]-at.dt*.9),Wt[X]>=Xt[X]?(Xt[X]=Wt[X],$[X]=wt):(wt-$[X]>.9||wt<$[X])&&(Xt[X]=Math.max(Wt[X],Xt[X]-at.dt*.5));for(let J=0;J<be.n;J++){let st=1-J/(be.n-1),ct=X*be.n+J,K=nn((Wt[X]-st)*be.n+1),Q=Math.abs(Xt[X]-st)<.5/(be.n-1)&&Xt[X]>.05?1:0;U[ct]=Math.max(K,Q)}let P=J=>X<2&&le>-48?nn((ls(X,J,wt)-ls(X,0,wt)+[0,1,12,26][J])/12,-1,1):-1;for(let J=0;J<3;J++){let st=X*3+J;At[st]=Mt(At[st],P([3,2,1][J])*2.6,Gt?1e3:at.dt,5);let ct=-At[st];ht.setFromAxisAngle(bt,ct),Y.compose(gt.set(vn[X]+Wn,0,sr[J+1]),ht,Nt),M.setMatrixAt(st,Y)}ht.setFromAxisAngle(bt,X<2?-.35+X*.3:2.6),Y.compose(gt.set(vn[X]+Wn,0,sr[0]),ht,Nt),E.setMatrixAt(X,Y);let it=X<2&&le>-45?1:0;v.attributes.aOn.array[X]=it,T.setMatrixAt(X,Y.makeTranslation(vn[X]+Wn,0,-3.7))}let ge=Math.pow(10,ls(0,0,wt)/20),qt=Math.pow(10,ls(1,0,wt)/20),oe=_e(Ye.x0+1.5,Ye.x1-1.5,nn(qt/(ge+qt+1e-4)));Bt[0]=Mt(Bt[0],oe,Gt?1e3:at.dt,5),o.value[4]=Bt[0],ht.setFromAxisAngle(bt,Math.PI/2),Y.compose(gt.set(Bt[0],0,Ye.z),ht,Nt),h.setMatrixAt(4,Y),m.setMatrixAt(4,Y),h.instanceMatrix.needsUpdate=m.instanceMatrix.needsUpdate=M.instanceMatrix.needsUpdate=E.instanceMatrix.needsUpdate=T.instanceMatrix.needsUpdate=!0,v.attributes.aOn.needsUpdate=!0,_.attributes.aOn.needsUpdate=!0;for(let X=0,le=0;X<I.n;X++){let Ft=nh(wt,Math.min(NA.specBands-1,Math.round(X*(NA.specBands-1)/(I.n-1)))),Ot=nn((Ft-.3)/.62);Lt[X]=Ot>Lt[X]?Ot:Math.max(Ot,Lt[X]-at.dt*1.4);for(let b=0;b<I.h;b++,le++)H[le]=nn((Lt[X]-b/(I.h-1))*I.h+1)}G.attributes.aOn.needsUpdate=!0,Ct(e,at,at.portrait?.35:.9),t.environmentRotation.y=at.px*.14}},{dof:!0,near:1,far:300,exposure:1.05,vignette:.9});
/*! Bundled license information:

three/build/three.core.js:
three/build/three.module.js:
  (**
   * @license
   * Copyright 2010-2026 Three.js Authors
   * SPDX-License-Identifier: MIT
   *)
*/
