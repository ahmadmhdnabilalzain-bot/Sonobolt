var SA=0,Ya=1,vA=2;var as=1,MA=2,Ui=3,Xn=0,Fe=1,Ke=2,si=0,Fi=1,Xa=2,Za=3,qa=4,_A=5;var ri=100,bA=101,EA=102,TA=103,wA=104,RA=200,IA=201,CA=202,UA=203,Ja=204,Ka=205,FA=206,NA=207,LA=208,DA=209,PA=210,BA=211,OA=212,GA=213,kA=214,Xs=0,Zs=1,qs=2,_i=3,Js=4,Ks=5,Qs=6,js=7,Qa=0,VA=1,zA=2,fn=0,ja=1,$a=2,to=3,os=4,eo=5,no=6,io=7;var so=300,ai=301,Ni=302,Mr=303,_r=304,Gn=1e3,Ye=1001,$s=1002,xe=1003,WA=1004;var As=1005;var le=1006,br=1007;var sn=1008;var ve=1009,ro=1010,ao=1011,Li=1012,Er=1013,Oe=1014,rn=1015,an=1016,Tr=1017,wr=1018,oi=1020,oo=35902,Ao=35899,lo=1021,co=1022,Ge=1023,Tn=1026,In=1027,ho=1028,Rr=1029,pn=1030,Ir=1031;var Cr=1033,ls=33776,cs=33777,hs=33778,us=33779,Ur=35840,Fr=35841,Nr=35842,Lr=35843,Dr=36196,Pr=37492,Br=37496,Or=37488,Gr=37489,ds=37490,kr=37491,Vr=37808,zr=37809,Wr=37810,Hr=37811,Yr=37812,Xr=37813,Zr=37814,qr=37815,Jr=37816,Kr=37817,Qr=37818,jr=37819,$r=37820,ta=37821,ea=36492,na=36494,ia=36495,sa=36283,ra=36284,fs=36285,aa=36286;var Xi=2300,tr=2301,Hs=2302,Ga=2303,ka=2400,Va=2401,za=2402;var HA=3200;var oa=0,YA=1,Cn="",Re="srgb",Zi="srgb-linear",qi="linear",Zt="srgb";var Ys=7680;var XA=519,ZA=512,qA=513,JA=514,uo=515,KA=516,QA=517,fo=518,po=519,jA=35044;var ps="300 es",Xe=2e3,Ji=2001;function ic(i){for(let t=i.length-1;t>=0;--t)if(i[t]>=65535)return!0;return!1}function sc(i){return ArrayBuffer.isView(i)&&!(i instanceof DataView)}function Ki(i){return document.createElementNS("http://www.w3.org/1999/xhtml",i)}function $A(){let i=Ki("canvas");return i.style.display="block",i}var $o={},bi=null;function mo(...i){let t="THREE."+i.shift();bi?bi("log",t,...i):console.log(t,...i)}function tl(i){let t=i[0];if(typeof t=="string"&&t.startsWith("TSL:")){let e=i[1];e&&e.isStackTrace?i[0]+=" "+e.getLocation():i[1]='Stack trace not available. Enable "THREE.Node.captureStackTrace" to capture stack traces.'}return i}function Rt(...i){i=tl(i);let t="THREE."+i.shift();if(bi)bi("warn",t,...i);else{let e=i[0];e&&e.isStackTrace?console.warn(e.getError(t)):console.warn(t,...i)}}function It(...i){i=tl(i);let t="THREE."+i.shift();if(bi)bi("error",t,...i);else{let e=i[0];e&&e.isStackTrace?console.error(e.getError(t)):console.error(t,...i)}}function Yi(...i){let t=i.join(" ");t in $o||($o[t]=!0,Rt(...i))}function el(i,t,e){return new Promise(function(n,s){function r(){switch(i.clientWaitSync(t,i.SYNC_FLUSH_COMMANDS_BIT,0)){case i.WAIT_FAILED:s();break;case i.TIMEOUT_EXPIRED:setTimeout(r,e);break;default:n()}}setTimeout(r,e)})}var nl={[Xs]:Xs,[qs]:Qs,[Js]:Js,[_i]:Ks,[Zs]:Zs,[Qs]:qs,[js]:js,[Ks]:_i},ln=class{addEventListener(t,e){this._listeners===void 0&&(this._listeners={});let n=this._listeners;n[t]===void 0&&(n[t]=[]),n[t].indexOf(e)===-1&&n[t].push(e)}hasEventListener(t,e){let n=this._listeners;return n===void 0?!1:n[t]!==void 0&&n[t].indexOf(e)!==-1}removeEventListener(t,e){let n=this._listeners;if(n===void 0)return;let s=n[t];if(s!==void 0){let r=s.indexOf(e);r!==-1&&s.splice(r,1)}}dispatchEvent(t){let e=this._listeners;if(e===void 0)return;let n=e[t.type];if(n!==void 0){t.target=this;let s=n.slice(0);for(let r=0,a=s.length;r<a;r++)s[r].call(this,t);t.target=null}}},be=["00","01","02","03","04","05","06","07","08","09","0a","0b","0c","0d","0e","0f","10","11","12","13","14","15","16","17","18","19","1a","1b","1c","1d","1e","1f","20","21","22","23","24","25","26","27","28","29","2a","2b","2c","2d","2e","2f","30","31","32","33","34","35","36","37","38","39","3a","3b","3c","3d","3e","3f","40","41","42","43","44","45","46","47","48","49","4a","4b","4c","4d","4e","4f","50","51","52","53","54","55","56","57","58","59","5a","5b","5c","5d","5e","5f","60","61","62","63","64","65","66","67","68","69","6a","6b","6c","6d","6e","6f","70","71","72","73","74","75","76","77","78","79","7a","7b","7c","7d","7e","7f","80","81","82","83","84","85","86","87","88","89","8a","8b","8c","8d","8e","8f","90","91","92","93","94","95","96","97","98","99","9a","9b","9c","9d","9e","9f","a0","a1","a2","a3","a4","a5","a6","a7","a8","a9","aa","ab","ac","ad","ae","af","b0","b1","b2","b3","b4","b5","b6","b7","b8","b9","ba","bb","bc","bd","be","bf","c0","c1","c2","c3","c4","c5","c6","c7","c8","c9","ca","cb","cc","cd","ce","cf","d0","d1","d2","d3","d4","d5","d6","d7","d8","d9","da","db","dc","dd","de","df","e0","e1","e2","e3","e4","e5","e6","e7","e8","e9","ea","eb","ec","ed","ee","ef","f0","f1","f2","f3","f4","f5","f6","f7","f8","f9","fa","fb","fc","fd","fe","ff"];var xa=Math.PI/180,er=180/Math.PI;function ms(){let i=Math.random()*4294967295|0,t=Math.random()*4294967295|0,e=Math.random()*4294967295|0,n=Math.random()*4294967295|0;return(be[i&255]+be[i>>8&255]+be[i>>16&255]+be[i>>24&255]+"-"+be[t&255]+be[t>>8&255]+"-"+be[t>>16&15|64]+be[t>>24&255]+"-"+be[e&63|128]+be[e>>8&255]+"-"+be[e>>16&255]+be[e>>24&255]+be[n&255]+be[n>>8&255]+be[n>>16&255]+be[n>>24&255]).toLowerCase()}function Wt(i,t,e){return Math.max(t,Math.min(e,i))}function rc(i,t){return(i%t+t)%t}function ya(i,t,e){return(1-e)*i+e*t}function il(i){return Math.pow(2,Math.floor(Math.log(i)/Math.LN2))}function go(i){switch(i.constructor){case Uint32Array:return 4294967295;case Uint16Array:return 65535;case Uint8Array:case Uint8ClampedArray:return 255;case Int32Array:return 2147483647;case Int16Array:return 32767;case Int8Array:return 127;default:return}}function ac(i,t){if(t.constructor===Float32Array)return i;let e=go(t);if(e===void 0)throw new Error("THREE.MathUtils: Invalid component type.");return Math.max(i/e,-1)}function oc(i,t){if(t.constructor===Float32Array)return i;let e=go(t);if(e===void 0)throw new Error("THREE.MathUtils: Invalid component type.");return Math.round(i*e)}var Mo=class Mo{constructor(t=0,e=0){this.x=t,this.y=e}get width(){return this.x}set width(t){this.x=t}get height(){return this.y}set height(t){this.y=t}set(t,e){return this.x=t,this.y=e,this}setScalar(t){return this.x=t,this.y=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;default:throw new Error("THREE.Vector2: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;default:throw new Error("THREE.Vector2: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y)}copy(t){return this.x=t.x,this.y=t.y,this}add(t){return this.x+=t.x,this.y+=t.y,this}addScalar(t){return this.x+=t,this.y+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this}subScalar(t){return this.x-=t,this.y-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this}multiply(t){return this.x*=t.x,this.y*=t.y,this}multiplyScalar(t){return this.x*=t,this.y*=t,this}divide(t){return this.x/=t.x,this.y/=t.y,this}divideScalar(t){return this.multiplyScalar(1/t)}applyMatrix3(t){let e=this.x,n=this.y,s=t.elements;return this.x=s[0]*e+s[3]*n+s[6],this.y=s[1]*e+s[4]*n+s[7],this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this}clamp(t,e){return this.x=Wt(this.x,t.x,e.x),this.y=Wt(this.y,t.y,e.y),this}clampScalar(t,e){return this.x=Wt(this.x,t,e),this.y=Wt(this.y,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar(Wt(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(t){return this.x*t.x+this.y*t.y}cross(t){return this.x*t.y-this.y*t.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let n=this.dot(t)/e;return Math.acos(Wt(n,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,n=this.y-t.y;return e*e+n*n}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this}equals(t){return t.x===this.x&&t.y===this.y}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this}rotateAround(t,e){let n=Math.cos(e),s=Math.sin(e),r=this.x-t.x,a=this.y-t.y;return this.x=r*n-a*s+t.x,this.y=r*s+a*n+t.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}};Mo.prototype.isVector2=!0;var Ht=Mo,cn=class{constructor(t=0,e=0,n=0,s=1){this.isQuaternion=!0,this._x=t,this._y=e,this._z=n,this._w=s}static slerpFlat(t,e,n,s,r,a,o){let A=n[s+0],l=n[s+1],h=n[s+2],p=n[s+3],c=r[a+0],f=r[a+1],g=r[a+2],v=r[a+3];if(p!==v||A!==c||l!==f||h!==g){let d=A*c+l*f+h*g+p*v;d<0&&(c=-c,f=-f,g=-g,v=-v,d=-d);let u=1-o;if(d<.9995){let S=Math.acos(d),I=Math.sin(S);u=Math.sin(u*S)/I,o=Math.sin(o*S)/I,A=A*u+c*o,l=l*u+f*o,h=h*u+g*o,p=p*u+v*o}else{A=A*u+c*o,l=l*u+f*o,h=h*u+g*o,p=p*u+v*o;let S=1/Math.sqrt(A*A+l*l+h*h+p*p);A*=S,l*=S,h*=S,p*=S}}t[e]=A,t[e+1]=l,t[e+2]=h,t[e+3]=p}static multiplyQuaternionsFlat(t,e,n,s,r,a){let o=n[s],A=n[s+1],l=n[s+2],h=n[s+3],p=r[a],c=r[a+1],f=r[a+2],g=r[a+3];return t[e]=o*g+h*p+A*f-l*c,t[e+1]=A*g+h*c+l*p-o*f,t[e+2]=l*g+h*f+o*c-A*p,t[e+3]=h*g-o*p-A*c-l*f,t}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get w(){return this._w}set w(t){this._w=t,this._onChangeCallback()}set(t,e,n,s){return this._x=t,this._y=e,this._z=n,this._w=s,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(t){return this._x=t.x,this._y=t.y,this._z=t.z,this._w=t.w,this._onChangeCallback(),this}setFromEuler(t,e=!0){let n=t._x,s=t._y,r=t._z,a=t._order,o=Math.cos,A=Math.sin,l=o(n/2),h=o(s/2),p=o(r/2),c=A(n/2),f=A(s/2),g=A(r/2);switch(a){case"XYZ":this._x=c*h*p+l*f*g,this._y=l*f*p-c*h*g,this._z=l*h*g+c*f*p,this._w=l*h*p-c*f*g;break;case"YXZ":this._x=c*h*p+l*f*g,this._y=l*f*p-c*h*g,this._z=l*h*g-c*f*p,this._w=l*h*p+c*f*g;break;case"ZXY":this._x=c*h*p-l*f*g,this._y=l*f*p+c*h*g,this._z=l*h*g+c*f*p,this._w=l*h*p-c*f*g;break;case"ZYX":this._x=c*h*p-l*f*g,this._y=l*f*p+c*h*g,this._z=l*h*g-c*f*p,this._w=l*h*p+c*f*g;break;case"YZX":this._x=c*h*p+l*f*g,this._y=l*f*p+c*h*g,this._z=l*h*g-c*f*p,this._w=l*h*p-c*f*g;break;case"XZY":this._x=c*h*p-l*f*g,this._y=l*f*p-c*h*g,this._z=l*h*g+c*f*p,this._w=l*h*p+c*f*g;break;default:Rt("Quaternion: .setFromEuler() encountered an unknown order: "+a)}return e===!0&&this._onChangeCallback(),this}setFromAxisAngle(t,e){let n=e/2,s=Math.sin(n);return this._x=t.x*s,this._y=t.y*s,this._z=t.z*s,this._w=Math.cos(n),this._onChangeCallback(),this}setFromRotationMatrix(t){let e=t.elements,n=e[0],s=e[4],r=e[8],a=e[1],o=e[5],A=e[9],l=e[2],h=e[6],p=e[10],c=n+o+p;if(c>0){let f=.5/Math.sqrt(c+1);this._w=.25/f,this._x=(h-A)*f,this._y=(r-l)*f,this._z=(a-s)*f}else if(n>o&&n>p){let f=2*Math.sqrt(1+n-o-p);this._w=(h-A)/f,this._x=.25*f,this._y=(s+a)/f,this._z=(r+l)/f}else if(o>p){let f=2*Math.sqrt(1+o-n-p);this._w=(r-l)/f,this._x=(s+a)/f,this._y=.25*f,this._z=(A+h)/f}else{let f=2*Math.sqrt(1+p-n-o);this._w=(a-s)/f,this._x=(r+l)/f,this._y=(A+h)/f,this._z=.25*f}return this._onChangeCallback(),this}setFromUnitVectors(t,e){let n=t.dot(e)+1;return n<1e-8?(n=0,Math.abs(t.x)>Math.abs(t.z)?(this._x=-t.y,this._y=t.x,this._z=0,this._w=n):(this._x=0,this._y=-t.z,this._z=t.y,this._w=n)):(this._x=t.y*e.z-t.z*e.y,this._y=t.z*e.x-t.x*e.z,this._z=t.x*e.y-t.y*e.x,this._w=n),this.normalize()}angleTo(t){return 2*Math.acos(Math.abs(Wt(this.dot(t),-1,1)))}rotateTowards(t,e){let n=this.angleTo(t);if(n===0)return this;let s=Math.min(1,e/n);return this.slerp(t,s),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(t){return this._x*t._x+this._y*t._y+this._z*t._z+this._w*t._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let t=this.length();return t===0?(this._x=0,this._y=0,this._z=0,this._w=1):(t=1/t,this._x=this._x*t,this._y=this._y*t,this._z=this._z*t,this._w=this._w*t),this._onChangeCallback(),this}multiply(t){return this.multiplyQuaternions(this,t)}premultiply(t){return this.multiplyQuaternions(t,this)}multiplyQuaternions(t,e){let n=t._x,s=t._y,r=t._z,a=t._w,o=e._x,A=e._y,l=e._z,h=e._w;return this._x=n*h+a*o+s*l-r*A,this._y=s*h+a*A+r*o-n*l,this._z=r*h+a*l+n*A-s*o,this._w=a*h-n*o-s*A-r*l,this._onChangeCallback(),this}slerp(t,e){let n=t._x,s=t._y,r=t._z,a=t._w,o=this.dot(t);o<0&&(n=-n,s=-s,r=-r,a=-a,o=-o);let A=1-e;if(o<.9995){let l=Math.acos(o),h=Math.sin(l);A=Math.sin(A*l)/h,e=Math.sin(e*l)/h,this._x=this._x*A+n*e,this._y=this._y*A+s*e,this._z=this._z*A+r*e,this._w=this._w*A+a*e,this._onChangeCallback()}else this._x=this._x*A+n*e,this._y=this._y*A+s*e,this._z=this._z*A+r*e,this._w=this._w*A+a*e,this.normalize();return this}slerpQuaternions(t,e,n){return this.copy(t).slerp(e,n)}random(){let t=2*Math.PI*Math.random(),e=2*Math.PI*Math.random(),n=Math.random(),s=Math.sqrt(1-n),r=Math.sqrt(n);return this.set(s*Math.sin(t),s*Math.cos(t),r*Math.sin(e),r*Math.cos(e))}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._w===this._w}fromArray(t,e=0){return this._x=t[e],this._y=t[e+1],this._z=t[e+2],this._w=t[e+3],this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._w,t}fromBufferAttribute(t,e){return this._x=t.getX(e),this._y=t.getY(e),this._z=t.getZ(e),this._w=t.getW(e),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}},_o=class _o{constructor(t=0,e=0,n=0){this.x=t,this.y=e,this.z=n}set(t,e,n){return n===void 0&&(n=this.z),this.x=t,this.y=e,this.z=n,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;default:throw new Error("THREE.Vector3: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw new Error("THREE.Vector3: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this}multiplyVectors(t,e){return this.x=t.x*e.x,this.y=t.y*e.y,this.z=t.z*e.z,this}applyEuler(t){return this.applyQuaternion(tA.setFromEuler(t))}applyAxisAngle(t,e){return this.applyQuaternion(tA.setFromAxisAngle(t,e))}applyMatrix3(t){let e=this.x,n=this.y,s=this.z,r=t.elements;return this.x=r[0]*e+r[3]*n+r[6]*s,this.y=r[1]*e+r[4]*n+r[7]*s,this.z=r[2]*e+r[5]*n+r[8]*s,this}applyNormalMatrix(t){return this.applyMatrix3(t).normalize()}applyMatrix4(t){let e=this.x,n=this.y,s=this.z,r=t.elements,a=1/(r[3]*e+r[7]*n+r[11]*s+r[15]);return this.x=(r[0]*e+r[4]*n+r[8]*s+r[12])*a,this.y=(r[1]*e+r[5]*n+r[9]*s+r[13])*a,this.z=(r[2]*e+r[6]*n+r[10]*s+r[14])*a,this}applyQuaternion(t){let e=this.x,n=this.y,s=this.z,r=t.x,a=t.y,o=t.z,A=t.w,l=2*(a*s-o*n),h=2*(o*e-r*s),p=2*(r*n-a*e);return this.x=e+A*l+a*p-o*h,this.y=n+A*h+o*l-r*p,this.z=s+A*p+r*h-a*l,this}project(t){return this.applyMatrix4(t.matrixWorldInverse).applyMatrix4(t.projectionMatrix)}unproject(t){return this.applyMatrix4(t.projectionMatrixInverse).applyMatrix4(t.matrixWorld)}transformDirection(t){let e=this.x,n=this.y,s=this.z,r=t.elements;return this.x=r[0]*e+r[4]*n+r[8]*s,this.y=r[1]*e+r[5]*n+r[9]*s,this.z=r[2]*e+r[6]*n+r[10]*s,this.normalize()}divide(t){return this.x/=t.x,this.y/=t.y,this.z/=t.z,this}divideScalar(t){return this.multiplyScalar(1/t)}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this}clamp(t,e){return this.x=Wt(this.x,t.x,e.x),this.y=Wt(this.y,t.y,e.y),this.z=Wt(this.z,t.z,e.z),this}clampScalar(t,e){return this.x=Wt(this.x,t,e),this.y=Wt(this.y,t,e),this.z=Wt(this.z,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar(Wt(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this.z=t.z+(e.z-t.z)*n,this}cross(t){return this.crossVectors(this,t)}crossVectors(t,e){let n=t.x,s=t.y,r=t.z,a=e.x,o=e.y,A=e.z;return this.x=s*A-r*o,this.y=r*a-n*A,this.z=n*o-s*a,this}projectOnVector(t){let e=t.lengthSq();if(e===0)return this.set(0,0,0);let n=t.dot(this)/e;return this.copy(t).multiplyScalar(n)}projectOnPlane(t){return Sa.copy(this).projectOnVector(t),this.sub(Sa)}reflect(t){return this.sub(Sa.copy(t).multiplyScalar(2*this.dot(t)))}angleTo(t){let e=Math.sqrt(this.lengthSq()*t.lengthSq());if(e===0)return Math.PI/2;let n=this.dot(t)/e;return Math.acos(Wt(n,-1,1))}distanceTo(t){return Math.sqrt(this.distanceToSquared(t))}distanceToSquared(t){let e=this.x-t.x,n=this.y-t.y,s=this.z-t.z;return e*e+n*n+s*s}manhattanDistanceTo(t){return Math.abs(this.x-t.x)+Math.abs(this.y-t.y)+Math.abs(this.z-t.z)}setFromSpherical(t){return this.setFromSphericalCoords(t.radius,t.phi,t.theta)}setFromSphericalCoords(t,e,n){let s=Math.sin(e)*t;return this.x=s*Math.sin(n),this.y=Math.cos(e)*t,this.z=s*Math.cos(n),this}setFromCylindrical(t){return this.setFromCylindricalCoords(t.radius,t.theta,t.y)}setFromCylindricalCoords(t,e,n){return this.x=t*Math.sin(e),this.y=n,this.z=t*Math.cos(e),this}setFromMatrixPosition(t){let e=t.elements;return this.x=e[12],this.y=e[13],this.z=e[14],this}setFromMatrixScale(t){let e=this.setFromMatrixColumn(t,0).length(),n=this.setFromMatrixColumn(t,1).length(),s=this.setFromMatrixColumn(t,2).length();return this.x=e,this.y=n,this.z=s,this}setFromMatrixColumn(t,e){return this.fromArray(t.elements,e*4)}setFromMatrix3Column(t,e){return this.fromArray(t.elements,e*3)}setFromEuler(t){return this.x=t._x,this.y=t._y,this.z=t._z,this}setFromColor(t){return this.x=t.r,this.y=t.g,this.z=t.b,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){let t=Math.random()*Math.PI*2,e=Math.random()*2-1,n=Math.sqrt(1-e*e);return this.x=n*Math.cos(t),this.y=e,this.z=n*Math.sin(t),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}};_o.prototype.isVector3=!0;var G=_o,Sa=new G,tA=new cn,bo=class bo{constructor(t,e,n,s,r,a,o,A,l){this.elements=[1,0,0,0,1,0,0,0,1],t!==void 0&&this.set(t,e,n,s,r,a,o,A,l)}set(t,e,n,s,r,a,o,A,l){let h=this.elements;return h[0]=t,h[1]=s,h[2]=o,h[3]=e,h[4]=r,h[5]=A,h[6]=n,h[7]=a,h[8]=l,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(t){let e=this.elements,n=t.elements;return e[0]=n[0],e[1]=n[1],e[2]=n[2],e[3]=n[3],e[4]=n[4],e[5]=n[5],e[6]=n[6],e[7]=n[7],e[8]=n[8],this}extractBasis(t,e,n){return t.setFromMatrix3Column(this,0),e.setFromMatrix3Column(this,1),n.setFromMatrix3Column(this,2),this}setFromMatrix4(t){let e=t.elements;return this.set(e[0],e[4],e[8],e[1],e[5],e[9],e[2],e[6],e[10]),this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let n=t.elements,s=e.elements,r=this.elements,a=n[0],o=n[3],A=n[6],l=n[1],h=n[4],p=n[7],c=n[2],f=n[5],g=n[8],v=s[0],d=s[3],u=s[6],S=s[1],I=s[4],b=s[7],T=s[2],E=s[5],m=s[8];return r[0]=a*v+o*S+A*T,r[3]=a*d+o*I+A*E,r[6]=a*u+o*b+A*m,r[1]=l*v+h*S+p*T,r[4]=l*d+h*I+p*E,r[7]=l*u+h*b+p*m,r[2]=c*v+f*S+g*T,r[5]=c*d+f*I+g*E,r[8]=c*u+f*b+g*m,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[3]*=t,e[6]*=t,e[1]*=t,e[4]*=t,e[7]*=t,e[2]*=t,e[5]*=t,e[8]*=t,this}determinant(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],h=t[8];return e*a*h-e*o*l-n*r*h+n*o*A+s*r*l-s*a*A}invert(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],h=t[8],p=h*a-o*l,c=o*A-h*r,f=l*r-a*A,g=e*p+n*c+s*f;if(g===0)return this.set(0,0,0,0,0,0,0,0,0);let v=1/g;return t[0]=p*v,t[1]=(s*l-h*n)*v,t[2]=(o*n-s*a)*v,t[3]=c*v,t[4]=(h*e-s*A)*v,t[5]=(s*r-o*e)*v,t[6]=f*v,t[7]=(n*A-l*e)*v,t[8]=(a*e-n*r)*v,this}transpose(){let t,e=this.elements;return t=e[1],e[1]=e[3],e[3]=t,t=e[2],e[2]=e[6],e[6]=t,t=e[5],e[5]=e[7],e[7]=t,this}getNormalMatrix(t){return this.setFromMatrix4(t).invert().transpose()}transposeIntoArray(t){let e=this.elements;return t[0]=e[0],t[1]=e[3],t[2]=e[6],t[3]=e[1],t[4]=e[4],t[5]=e[7],t[6]=e[2],t[7]=e[5],t[8]=e[8],this}setUvTransform(t,e,n,s,r,a,o){let A=Math.cos(r),l=Math.sin(r);return this.set(n*A,n*l,-n*(A*a+l*o)+a+t,-s*l,s*A,-s*(-l*a+A*o)+o+e,0,0,1),this}scale(t,e){return Yi("Matrix3: .scale() is deprecated. Use .makeScale() instead."),this.premultiply(va.makeScale(t,e)),this}rotate(t){return Yi("Matrix3: .rotate() is deprecated. Use .makeRotation() instead."),this.premultiply(va.makeRotation(-t)),this}translate(t,e){return Yi("Matrix3: .translate() is deprecated. Use .makeTranslation() instead."),this.premultiply(va.makeTranslation(t,e)),this}makeTranslation(t,e){return t.isVector2?this.set(1,0,t.x,0,1,t.y,0,0,1):this.set(1,0,t,0,1,e,0,0,1),this}makeRotation(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,-n,0,n,e,0,0,0,1),this}makeScale(t,e){return this.set(t,0,0,0,e,0,0,0,1),this}equals(t){let e=this.elements,n=t.elements;for(let s=0;s<9;s++)if(e[s]!==n[s])return!1;return!0}fromArray(t,e=0){for(let n=0;n<9;n++)this.elements[n]=t[n+e];return this}toArray(t=[],e=0){let n=this.elements;return t[e]=n[0],t[e+1]=n[1],t[e+2]=n[2],t[e+3]=n[3],t[e+4]=n[4],t[e+5]=n[5],t[e+6]=n[6],t[e+7]=n[7],t[e+8]=n[8],t}clone(){return new this.constructor().fromArray(this.elements)}};bo.prototype.isMatrix3=!0;var Ct=bo,va=new Ct,eA=new Ct().set(.4123908,.3575843,.1804808,.212639,.7151687,.0721923,.0193308,.1191948,.9505322),nA=new Ct().set(3.2409699,-1.5373832,-.4986108,-.9692436,1.8759675,.0415551,.0556301,-.203977,1.0569715);function Ac(){let i={enabled:!0,workingColorSpace:Zi,spaces:{},convert:function(s,r,a){return this.enabled===!1||r===a||!r||!a||(this.spaces[r].transfer===Zt&&(s.r=En(s.r),s.g=En(s.g),s.b=En(s.b)),this.spaces[r].primaries!==this.spaces[a].primaries&&(s.applyMatrix3(this.spaces[r].toXYZ),s.applyMatrix3(this.spaces[a].fromXYZ)),this.spaces[a].transfer===Zt&&(s.r=Mi(s.r),s.g=Mi(s.g),s.b=Mi(s.b))),s},workingToColorSpace:function(s,r){return this.convert(s,this.workingColorSpace,r)},colorSpaceToWorking:function(s,r){return this.convert(s,r,this.workingColorSpace)},getPrimaries:function(s){return this.spaces[s].primaries},getTransfer:function(s){return s===Cn?qi:this.spaces[s].transfer},getToneMappingMode:function(s){return this.spaces[s].outputColorSpaceConfig.toneMappingMode||"standard"},getLuminanceCoefficients:function(s,r=this.workingColorSpace){return s.fromArray(this.spaces[r].luminanceCoefficients)},define:function(s){Object.assign(this.spaces,s)},_getMatrix:function(s,r,a){return s.copy(this.spaces[a].fromXYZ).multiply(this.spaces[r].toXYZ)},_getDrawingBufferColorSpace:function(s){return this.spaces[s].outputColorSpaceConfig.drawingBufferColorSpace},_getUnpackColorSpace:function(s=this.workingColorSpace){return this.spaces[s].workingColorSpaceConfig.unpackColorSpace}},t=[.64,.33,.3,.6,.15,.06],e=[.2126,.7152,.0722],n=[.3127,.329];return i.define({[Zi]:{primaries:t,whitePoint:n,transfer:qi,toXYZ:eA,fromXYZ:nA,luminanceCoefficients:e,workingColorSpaceConfig:{unpackColorSpace:Re},outputColorSpaceConfig:{drawingBufferColorSpace:Re}},[Re]:{primaries:t,whitePoint:n,transfer:Zt,toXYZ:eA,fromXYZ:nA,luminanceCoefficients:e,outputColorSpaceConfig:{drawingBufferColorSpace:Re}}}),i}var zt=Ac();function En(i){return i<.04045?i*.0773993808:Math.pow(i*.9478672986+.0521327014,2.4)}function Mi(i){return i<.0031308?i*12.92:1.055*Math.pow(i,.41666)-.055}var li,nr=class{static getDataURL(t,e="image/png"){if(/^data:/i.test(t.src)||typeof HTMLCanvasElement>"u")return t.src;let n;if(t instanceof HTMLCanvasElement)n=t;else{li===void 0&&(li=Ki("canvas")),li.width=t.width,li.height=t.height;let s=li.getContext("2d");t instanceof ImageData?s.putImageData(t,0,0):s.drawImage(t,0,0,t.width,t.height),n=li}return n.toDataURL(e)}static sRGBToLinear(t){if(typeof HTMLImageElement<"u"&&t instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&t instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&t instanceof ImageBitmap){let e=Ki("canvas");e.width=t.width,e.height=t.height;let n=e.getContext("2d");n.drawImage(t,0,0,t.width,t.height);let s=n.getImageData(0,0,t.width,t.height),r=s.data;for(let a=0;a<r.length;a++)r[a]=En(r[a]/255)*255;return n.putImageData(s,0,0),e}else if(t.data){let e=t.data.slice(0);for(let n=0;n<e.length;n++)e instanceof Uint8Array||e instanceof Uint8ClampedArray?e[n]=Math.floor(En(e[n]/255)*255):e[n]=En(e[n]);return{data:e,width:t.width,height:t.height}}else return Rt("ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied."),t}},lc=0,Ei=class{constructor(t=null){this.isTextureSource=!0,Object.defineProperty(this,"id",{value:lc++}),this.uuid=ms(),this.data=t,this.dataReady=!0,this.version=0}getSize(t){let e=this.data;return typeof HTMLVideoElement<"u"&&e instanceof HTMLVideoElement?t.set(e.videoWidth,e.videoHeight,0):typeof VideoFrame<"u"&&e instanceof VideoFrame?t.set(e.displayWidth,e.displayHeight,0):e!==null?t.set(e.width||0,e.height||0,e.depth||0):t.set(0,0,0),t}set needsUpdate(t){t===!0&&this.version++}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.images[this.uuid]!==void 0)return t.images[this.uuid];let n={uuid:this.uuid,url:""},s=this.data;if(s!==null){let r;if(Array.isArray(s)){r=[];for(let a=0,o=s.length;a<o;a++)s[a].isDataTexture?r.push(Ma(s[a].image)):r.push(Ma(s[a]))}else r=Ma(s);n.url=r}return e||(t.images[this.uuid]=n),n}};function Ma(i){return typeof HTMLImageElement<"u"&&i instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&i instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&i instanceof ImageBitmap?nr.getDataURL(i):i.data?{data:Array.from(i.data),width:i.width,height:i.height,type:i.data.constructor.name}:(Rt("Texture: Unable to serialize Texture."),{})}var cc=0,_a=new G,Le=class i extends ln{constructor(t=i.DEFAULT_IMAGE,e=i.DEFAULT_MAPPING,n=Ye,s=Ye,r=le,a=sn,o=Ge,A=ve,l=i.DEFAULT_ANISOTROPY,h=Cn){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:cc++}),this.uuid=ms(),this.name="",this.source=new Ei(t),this.mipmaps=[],this.mapping=e,this.channel=0,this.wrapS=n,this.wrapT=s,this.magFilter=r,this.minFilter=a,this.anisotropy=l,this.format=o,this.internalFormat=null,this.type=A,this.offset=new Ht(0,0),this.repeat=new Ht(1,1),this.center=new Ht(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new Ct,this.generateMipmaps=!0,this.mipmapsAutoUpdate=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,this.colorSpace=h,this.userData={},this.updateRanges=[],this.version=0,this.onUpdate=null,this.renderTarget=null,this.isRenderTargetTexture=!1,this.isArrayTexture=!!(t&&t.depth&&t.depth>1),this.pmremVersion=0,this.isPMREMTexture=!1,this.normalized=!1}get width(){return this.source.getSize(_a).x}get height(){return this.source.getSize(_a).y}get depth(){return this.source.getSize(_a).z}get image(){return this.source.data}set image(t){this.source.data=t}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}addUpdateRange(t,e){this.updateRanges.push({start:t,count:e})}clearUpdateRanges(){this.updateRanges.length=0}clone(){return new this.constructor().copy(this)}copy(t){return this.name=t.name,this.source=t.source,this.mipmaps=t.mipmaps.slice(0),this.mapping=t.mapping,this.channel=t.channel,this.wrapS=t.wrapS,this.wrapT=t.wrapT,this.magFilter=t.magFilter,this.minFilter=t.minFilter,this.anisotropy=t.anisotropy,this.format=t.format,this.internalFormat=t.internalFormat,this.type=t.type,this.normalized=t.normalized,this.offset.copy(t.offset),this.repeat.copy(t.repeat),this.center.copy(t.center),this.rotation=t.rotation,this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrix.copy(t.matrix),this.generateMipmaps=t.generateMipmaps,this.mipmapsAutoUpdate=t.mipmapsAutoUpdate,this.premultiplyAlpha=t.premultiplyAlpha,this.flipY=t.flipY,this.unpackAlignment=t.unpackAlignment,this.colorSpace=t.colorSpace,this.renderTarget=t.renderTarget,this.isRenderTargetTexture=t.isRenderTargetTexture,this.isPMREMTexture=t.isPMREMTexture,this.isArrayTexture=t.isArrayTexture,this.userData=JSON.parse(JSON.stringify(t.userData)),this.needsUpdate=!0,this}setValues(t){for(let e in t){let n=t[e];if(n===void 0){Rt(`Texture.setValues(): parameter '${e}' has value of undefined.`);continue}let s=this[e];if(s===void 0){Rt(`Texture.setValues(): property '${e}' does not exist.`);continue}s&&n&&s.isVector2&&n.isVector2||s&&n&&s.isVector3&&n.isVector3||s&&n&&s.isMatrix3&&n.isMatrix3?s.copy(n):this[e]=n}}toJSON(t){let e=t===void 0||typeof t=="string";if(!e&&t.textures[this.uuid]!==void 0)return t.textures[this.uuid];let n={metadata:{version:4.7,type:"Texture",generator:"Texture.toJSON"},uuid:this.uuid,name:this.name,image:this.source.toJSON(t).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,normalized:this.normalized,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,mipmapsAutoUpdate:this.mipmapsAutoUpdate,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(n.userData=this.userData),e||(t.textures[this.uuid]=n),n}dispose(){this.dispatchEvent({type:"dispose"})}transformUv(t){if(this.mapping!==so)return t;if(t.applyMatrix3(this.matrix),t.x<0||t.x>1)switch(this.wrapS){case Gn:t.x=t.x-Math.floor(t.x);break;case Ye:t.x=t.x<0?0:1;break;case $s:Math.abs(Math.floor(t.x)%2)===1?t.x=Math.ceil(t.x)-t.x:t.x=t.x-Math.floor(t.x);break}if(t.y<0||t.y>1)switch(this.wrapT){case Gn:t.y=t.y-Math.floor(t.y);break;case Ye:t.y=t.y<0?0:1;break;case $s:Math.abs(Math.floor(t.y)%2)===1?t.y=Math.ceil(t.y)-t.y:t.y=t.y-Math.floor(t.y);break}return this.flipY&&(t.y=1-t.y),t}set needsUpdate(t){t===!0&&(this.version++,this.source.needsUpdate=!0)}set needsPMREMUpdate(t){t===!0&&this.pmremVersion++}};Le.DEFAULT_IMAGE=null;Le.DEFAULT_MAPPING=so;Le.DEFAULT_ANISOTROPY=1;var Eo=class Eo{constructor(t=0,e=0,n=0,s=1){this.x=t,this.y=e,this.z=n,this.w=s}get width(){return this.z}set width(t){this.z=t}get height(){return this.w}set height(t){this.w=t}set(t,e,n,s){return this.x=t,this.y=e,this.z=n,this.w=s,this}setScalar(t){return this.x=t,this.y=t,this.z=t,this.w=t,this}setX(t){return this.x=t,this}setY(t){return this.y=t,this}setZ(t){return this.z=t,this}setW(t){return this.w=t,this}setComponent(t,e){switch(t){case 0:this.x=e;break;case 1:this.y=e;break;case 2:this.z=e;break;case 3:this.w=e;break;default:throw new Error("THREE.Vector4: index is out of range: "+t)}return this}getComponent(t){switch(t){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw new Error("THREE.Vector4: index is out of range: "+t)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(t){return this.x=t.x,this.y=t.y,this.z=t.z,this.w=t.w!==void 0?t.w:1,this}add(t){return this.x+=t.x,this.y+=t.y,this.z+=t.z,this.w+=t.w,this}addScalar(t){return this.x+=t,this.y+=t,this.z+=t,this.w+=t,this}addVectors(t,e){return this.x=t.x+e.x,this.y=t.y+e.y,this.z=t.z+e.z,this.w=t.w+e.w,this}addScaledVector(t,e){return this.x+=t.x*e,this.y+=t.y*e,this.z+=t.z*e,this.w+=t.w*e,this}sub(t){return this.x-=t.x,this.y-=t.y,this.z-=t.z,this.w-=t.w,this}subScalar(t){return this.x-=t,this.y-=t,this.z-=t,this.w-=t,this}subVectors(t,e){return this.x=t.x-e.x,this.y=t.y-e.y,this.z=t.z-e.z,this.w=t.w-e.w,this}multiply(t){return this.x*=t.x,this.y*=t.y,this.z*=t.z,this.w*=t.w,this}multiplyScalar(t){return this.x*=t,this.y*=t,this.z*=t,this.w*=t,this}applyMatrix4(t){let e=this.x,n=this.y,s=this.z,r=this.w,a=t.elements;return this.x=a[0]*e+a[4]*n+a[8]*s+a[12]*r,this.y=a[1]*e+a[5]*n+a[9]*s+a[13]*r,this.z=a[2]*e+a[6]*n+a[10]*s+a[14]*r,this.w=a[3]*e+a[7]*n+a[11]*s+a[15]*r,this}divide(t){return this.x/=t.x,this.y/=t.y,this.z/=t.z,this.w/=t.w,this}divideScalar(t){return this.multiplyScalar(1/t)}setAxisAngleFromQuaternion(t){this.w=2*Math.acos(t.w);let e=Math.sqrt(1-t.w*t.w);return e<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=t.x/e,this.y=t.y/e,this.z=t.z/e),this}setAxisAngleFromRotationMatrix(t){let e,n,s,r,A=t.elements,l=A[0],h=A[4],p=A[8],c=A[1],f=A[5],g=A[9],v=A[2],d=A[6],u=A[10];if(Math.abs(h-c)<.01&&Math.abs(p-v)<.01&&Math.abs(g-d)<.01){if(Math.abs(h+c)<.1&&Math.abs(p+v)<.1&&Math.abs(g+d)<.1&&Math.abs(l+f+u-3)<.1)return this.set(1,0,0,0),this;e=Math.PI;let I=(l+1)/2,b=(f+1)/2,T=(u+1)/2,E=(h+c)/4,m=(p+v)/4,_=(g+d)/4;return I>b&&I>T?I<.01?(n=0,s=.707106781,r=.707106781):(n=Math.sqrt(I),s=E/n,r=m/n):b>T?b<.01?(n=.707106781,s=0,r=.707106781):(s=Math.sqrt(b),n=E/s,r=_/s):T<.01?(n=.707106781,s=.707106781,r=0):(r=Math.sqrt(T),n=m/r,s=_/r),this.set(n,s,r,e),this}let S=Math.sqrt((d-g)*(d-g)+(p-v)*(p-v)+(c-h)*(c-h));return Math.abs(S)<.001&&(S=1),this.x=(d-g)/S,this.y=(p-v)/S,this.z=(c-h)/S,this.w=Math.acos((l+f+u-1)/2),this}setFromMatrixPosition(t){let e=t.elements;return this.x=e[12],this.y=e[13],this.z=e[14],this.w=e[15],this}min(t){return this.x=Math.min(this.x,t.x),this.y=Math.min(this.y,t.y),this.z=Math.min(this.z,t.z),this.w=Math.min(this.w,t.w),this}max(t){return this.x=Math.max(this.x,t.x),this.y=Math.max(this.y,t.y),this.z=Math.max(this.z,t.z),this.w=Math.max(this.w,t.w),this}clamp(t,e){return this.x=Wt(this.x,t.x,e.x),this.y=Wt(this.y,t.y,e.y),this.z=Wt(this.z,t.z,e.z),this.w=Wt(this.w,t.w,e.w),this}clampScalar(t,e){return this.x=Wt(this.x,t,e),this.y=Wt(this.y,t,e),this.z=Wt(this.z,t,e),this.w=Wt(this.w,t,e),this}clampLength(t,e){let n=this.length();return this.divideScalar(n||1).multiplyScalar(Wt(n,t,e))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(t){return this.x*t.x+this.y*t.y+this.z*t.z+this.w*t.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(t){return this.normalize().multiplyScalar(t)}lerp(t,e){return this.x+=(t.x-this.x)*e,this.y+=(t.y-this.y)*e,this.z+=(t.z-this.z)*e,this.w+=(t.w-this.w)*e,this}lerpVectors(t,e,n){return this.x=t.x+(e.x-t.x)*n,this.y=t.y+(e.y-t.y)*n,this.z=t.z+(e.z-t.z)*n,this.w=t.w+(e.w-t.w)*n,this}equals(t){return t.x===this.x&&t.y===this.y&&t.z===this.z&&t.w===this.w}fromArray(t,e=0){return this.x=t[e],this.y=t[e+1],this.z=t[e+2],this.w=t[e+3],this}toArray(t=[],e=0){return t[e]=this.x,t[e+1]=this.y,t[e+2]=this.z,t[e+3]=this.w,t}fromBufferAttribute(t,e){return this.x=t.getX(e),this.y=t.getY(e),this.z=t.getZ(e),this.w=t.getW(e),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}};Eo.prototype.isVector4=!0;var te=Eo,ir=class extends ln{constructor(t=1,e=1,n={}){super(),n=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:le,depthBuffer:!0,stencilBuffer:!1,resolveColorBuffer:!0,resolveDepthBuffer:!0,resolveStencilBuffer:!0,storeMultisampledColorBuffer:!0,storeMultisampledDepthBuffer:!0,storeMultisampledStencilBuffer:!0,depthTexture:null,samples:0,count:1,depth:1,multiview:!1,useArrayDepthTexture:!1},n),this.isRenderTarget=!0,this.width=t,this.height=e,this.depth=n.depth,this.scissor=new te(0,0,t,e),this.scissorTest=!1,this.viewport=new te(0,0,t,e),this.textures=[];let s=n.count;for(let r=0;r<s;r++)this.textures[r]=new Le({width:t,height:e,depth:n.depth}),this.textures[r].isRenderTargetTexture=!0,this.textures[r].renderTarget=this;this._setTextureOptions(n),this.depthBuffer=n.depthBuffer,this.stencilBuffer=n.stencilBuffer,this.resolveColorBuffer=n.resolveColorBuffer,this.resolveDepthBuffer=n.resolveDepthBuffer,this.resolveStencilBuffer=n.resolveStencilBuffer,this.storeMultisampledColorBuffer=n.storeMultisampledColorBuffer,this.storeMultisampledDepthBuffer=n.storeMultisampledDepthBuffer,this.storeMultisampledStencilBuffer=n.storeMultisampledStencilBuffer,this._depthTexture=null,this.depthTexture=n.depthTexture,this.samples=n.samples,this.multiview=n.multiview,this.useArrayDepthTexture=n.useArrayDepthTexture}_setTextureOptions(t={}){let e={minFilter:le,generateMipmaps:!1,flipY:!1,internalFormat:null};t.mapping!==void 0&&(e.mapping=t.mapping),t.wrapS!==void 0&&(e.wrapS=t.wrapS),t.wrapT!==void 0&&(e.wrapT=t.wrapT),t.wrapR!==void 0&&(e.wrapR=t.wrapR),t.magFilter!==void 0&&(e.magFilter=t.magFilter),t.minFilter!==void 0&&(e.minFilter=t.minFilter),t.format!==void 0&&(e.format=t.format),t.type!==void 0&&(e.type=t.type),t.anisotropy!==void 0&&(e.anisotropy=t.anisotropy),t.colorSpace!==void 0&&(e.colorSpace=t.colorSpace),t.flipY!==void 0&&(e.flipY=t.flipY),t.generateMipmaps!==void 0&&(e.generateMipmaps=t.generateMipmaps),t.mipmapsAutoUpdate!==void 0&&(e.mipmapsAutoUpdate=t.mipmapsAutoUpdate),t.internalFormat!==void 0&&(e.internalFormat=t.internalFormat);for(let n=0;n<this.textures.length;n++)this.textures[n].setValues(e)}get texture(){return this.textures[0]}set texture(t){this.textures[0]=t}set depthTexture(t){this._depthTexture!==null&&this._depthTexture.renderTarget===this&&(this._depthTexture.renderTarget=null),t!==null&&t.renderTarget===null&&(t.renderTarget=this),this._depthTexture=t}get depthTexture(){return this._depthTexture}setSize(t,e,n=1){if(this.width!==t||this.height!==e||this.depth!==n){this.width=t,this.height=e,this.depth=n;for(let s=0,r=this.textures.length;s<r;s++)this.textures[s].image.width=t,this.textures[s].image.height=e,this.textures[s].image.depth=n,this.textures[s].isData3DTexture!==!0&&(this.textures[s].isArrayTexture=this.textures[s].image.depth>1);this.dispose()}this.viewport.set(0,0,t,e),this.scissor.set(0,0,t,e)}clone(){return new this.constructor().copy(this)}copy(t){this.width=t.width,this.height=t.height,this.depth=t.depth,this.scissor.copy(t.scissor),this.scissorTest=t.scissorTest,this.viewport.copy(t.viewport),this.textures.length=0;for(let e=0,n=t.textures.length;e<n;e++){this.textures[e]=t.textures[e].clone(),this.textures[e].isRenderTargetTexture=!0,this.textures[e].renderTarget=this;let s=Object.assign({},t.textures[e].image);this.textures[e].source=new Ei(s)}if(this.depthBuffer=t.depthBuffer,this.stencilBuffer=t.stencilBuffer,this.resolveColorBuffer=t.resolveColorBuffer,this.resolveDepthBuffer=t.resolveDepthBuffer,this.resolveStencilBuffer=t.resolveStencilBuffer,this.storeMultisampledColorBuffer=t.storeMultisampledColorBuffer,this.storeMultisampledDepthBuffer=t.storeMultisampledDepthBuffer,this.storeMultisampledStencilBuffer=t.storeMultisampledStencilBuffer,t.depthTexture!==null)if(t.depthTexture.renderTarget===t){let e=t.depthTexture.clone();e.renderTarget=null,this.depthTexture=e}else this.depthTexture=t.depthTexture;else this.depthTexture=null;return this.samples=t.samples,this.multiview=t.multiview,this.useArrayDepthTexture=t.useArrayDepthTexture,this}dispose(){this.dispatchEvent({type:"dispose"})}},Ce=class extends ir{constructor(t=1,e=1,n={}){super(t,e,n),this.isWebGLRenderTarget=!0}},Qi=class extends Le{constructor(t=null,e=1,n=1,s=1){super(null),this.isDataArrayTexture=!0,this.image={data:t,width:e,height:n,depth:s},this.magFilter=xe,this.minFilter=xe,this.wrapR=Ye,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1,this.layerUpdates=new Set}copy(t){return super.copy(t),this.wrapR=t.wrapR,this}addLayerUpdate(t){this.layerUpdates.add(t)}clearLayerUpdates(){this.layerUpdates.clear()}};var sr=class extends Le{constructor(t=null,e=1,n=1,s=1){super(null),this.isData3DTexture=!0,this.image={data:t,width:e,height:n,depth:s},this.magFilter=xe,this.minFilter=xe,this.wrapR=Ye,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}copy(t){return super.copy(t),this.wrapR=t.wrapR,this}};var vr=class vr{constructor(t,e,n,s,r,a,o,A,l,h,p,c,f,g,v,d){this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],t!==void 0&&this.set(t,e,n,s,r,a,o,A,l,h,p,c,f,g,v,d)}set(t,e,n,s,r,a,o,A,l,h,p,c,f,g,v,d){let u=this.elements;return u[0]=t,u[4]=e,u[8]=n,u[12]=s,u[1]=r,u[5]=a,u[9]=o,u[13]=A,u[2]=l,u[6]=h,u[10]=p,u[14]=c,u[3]=f,u[7]=g,u[11]=v,u[15]=d,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new vr().fromArray(this.elements)}copy(t){let e=this.elements,n=t.elements;return e[0]=n[0],e[1]=n[1],e[2]=n[2],e[3]=n[3],e[4]=n[4],e[5]=n[5],e[6]=n[6],e[7]=n[7],e[8]=n[8],e[9]=n[9],e[10]=n[10],e[11]=n[11],e[12]=n[12],e[13]=n[13],e[14]=n[14],e[15]=n[15],this}copyPosition(t){let e=this.elements,n=t.elements;return e[12]=n[12],e[13]=n[13],e[14]=n[14],this}setFromMatrix3(t){let e=t.elements;return this.set(e[0],e[3],e[6],0,e[1],e[4],e[7],0,e[2],e[5],e[8],0,0,0,0,1),this}extractBasis(t,e,n){return this.determinantAffine()===0?(t.set(1,0,0),e.set(0,1,0),n.set(0,0,1),this):(t.setFromMatrixColumn(this,0),e.setFromMatrixColumn(this,1),n.setFromMatrixColumn(this,2),this)}makeBasis(t,e,n){return this.set(t.x,e.x,n.x,0,t.y,e.y,n.y,0,t.z,e.z,n.z,0,0,0,0,1),this}extractRotation(t){if(t.determinantAffine()===0)return this.identity();let e=this.elements,n=t.elements,s=1/ci.setFromMatrixColumn(t,0).length(),r=1/ci.setFromMatrixColumn(t,1).length(),a=1/ci.setFromMatrixColumn(t,2).length();return e[0]=n[0]*s,e[1]=n[1]*s,e[2]=n[2]*s,e[3]=0,e[4]=n[4]*r,e[5]=n[5]*r,e[6]=n[6]*r,e[7]=0,e[8]=n[8]*a,e[9]=n[9]*a,e[10]=n[10]*a,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromEuler(t){let e=this.elements,n=t.x,s=t.y,r=t.z,a=Math.cos(n),o=Math.sin(n),A=Math.cos(s),l=Math.sin(s),h=Math.cos(r),p=Math.sin(r);if(t.order==="XYZ"){let c=a*h,f=a*p,g=o*h,v=o*p;e[0]=A*h,e[4]=-A*p,e[8]=l,e[1]=f+g*l,e[5]=c-v*l,e[9]=-o*A,e[2]=v-c*l,e[6]=g+f*l,e[10]=a*A}else if(t.order==="YXZ"){let c=A*h,f=A*p,g=l*h,v=l*p;e[0]=c+v*o,e[4]=g*o-f,e[8]=a*l,e[1]=a*p,e[5]=a*h,e[9]=-o,e[2]=f*o-g,e[6]=v+c*o,e[10]=a*A}else if(t.order==="ZXY"){let c=A*h,f=A*p,g=l*h,v=l*p;e[0]=c-v*o,e[4]=-a*p,e[8]=g+f*o,e[1]=f+g*o,e[5]=a*h,e[9]=v-c*o,e[2]=-a*l,e[6]=o,e[10]=a*A}else if(t.order==="ZYX"){let c=a*h,f=a*p,g=o*h,v=o*p;e[0]=A*h,e[4]=g*l-f,e[8]=c*l+v,e[1]=A*p,e[5]=v*l+c,e[9]=f*l-g,e[2]=-l,e[6]=o*A,e[10]=a*A}else if(t.order==="YZX"){let c=a*A,f=a*l,g=o*A,v=o*l;e[0]=A*h,e[4]=v-c*p,e[8]=g*p+f,e[1]=p,e[5]=a*h,e[9]=-o*h,e[2]=-l*h,e[6]=f*p+g,e[10]=c-v*p}else if(t.order==="XZY"){let c=a*A,f=a*l,g=o*A,v=o*l;e[0]=A*h,e[4]=-p,e[8]=l*h,e[1]=c*p+v,e[5]=a*h,e[9]=f*p-g,e[2]=g*p-f,e[6]=o*h,e[10]=v*p+c}return e[3]=0,e[7]=0,e[11]=0,e[12]=0,e[13]=0,e[14]=0,e[15]=1,this}makeRotationFromQuaternion(t){return this.compose(hc,t,uc)}lookAt(t,e,n){let s=this.elements;return De.subVectors(t,e),De.lengthSq()===0&&(De.z=1),De.normalize(),Nn.crossVectors(n,De),Nn.lengthSq()===0&&(Math.abs(n.z)===1?De.x+=1e-4:De.z+=1e-4,De.normalize(),Nn.crossVectors(n,De)),Nn.normalize(),bs.crossVectors(De,Nn),s[0]=Nn.x,s[4]=bs.x,s[8]=De.x,s[1]=Nn.y,s[5]=bs.y,s[9]=De.y,s[2]=Nn.z,s[6]=bs.z,s[10]=De.z,this}multiply(t){return this.multiplyMatrices(this,t)}premultiply(t){return this.multiplyMatrices(t,this)}multiplyMatrices(t,e){let n=t.elements,s=e.elements,r=this.elements,a=n[0],o=n[4],A=n[8],l=n[12],h=n[1],p=n[5],c=n[9],f=n[13],g=n[2],v=n[6],d=n[10],u=n[14],S=n[3],I=n[7],b=n[11],T=n[15],E=s[0],m=s[4],_=s[8],O=s[12],R=s[1],U=s[5],B=s[9],V=s[13],C=s[2],W=s[6],K=s[10],z=s[14],et=s[3],Y=s[7],j=s[11],$=s[15];return r[0]=a*E+o*R+A*C+l*et,r[4]=a*m+o*U+A*W+l*Y,r[8]=a*_+o*B+A*K+l*j,r[12]=a*O+o*V+A*z+l*$,r[1]=h*E+p*R+c*C+f*et,r[5]=h*m+p*U+c*W+f*Y,r[9]=h*_+p*B+c*K+f*j,r[13]=h*O+p*V+c*z+f*$,r[2]=g*E+v*R+d*C+u*et,r[6]=g*m+v*U+d*W+u*Y,r[10]=g*_+v*B+d*K+u*j,r[14]=g*O+v*V+d*z+u*$,r[3]=S*E+I*R+b*C+T*et,r[7]=S*m+I*U+b*W+T*Y,r[11]=S*_+I*B+b*K+T*j,r[15]=S*O+I*V+b*z+T*$,this}multiplyScalar(t){let e=this.elements;return e[0]*=t,e[4]*=t,e[8]*=t,e[12]*=t,e[1]*=t,e[5]*=t,e[9]*=t,e[13]*=t,e[2]*=t,e[6]*=t,e[10]*=t,e[14]*=t,e[3]*=t,e[7]*=t,e[11]*=t,e[15]*=t,this}determinant(){let t=this.elements,e=t[0],n=t[4],s=t[8],r=t[12],a=t[1],o=t[5],A=t[9],l=t[13],h=t[2],p=t[6],c=t[10],f=t[14],g=t[3],v=t[7],d=t[11],u=t[15],S=A*f-l*c,I=o*f-l*p,b=o*c-A*p,T=a*f-l*h,E=a*c-A*h,m=a*p-o*h;return e*(v*S-d*I+u*b)-n*(g*S-d*T+u*E)+s*(g*I-v*T+u*m)-r*(g*b-v*E+d*m)}determinantAffine(){let t=this.elements,e=t[0],n=t[4],s=t[8],r=t[1],a=t[5],o=t[9],A=t[2],l=t[6],h=t[10];return e*(a*h-o*l)-n*(r*h-o*A)+s*(r*l-a*A)}transpose(){let t=this.elements,e;return e=t[1],t[1]=t[4],t[4]=e,e=t[2],t[2]=t[8],t[8]=e,e=t[6],t[6]=t[9],t[9]=e,e=t[3],t[3]=t[12],t[12]=e,e=t[7],t[7]=t[13],t[13]=e,e=t[11],t[11]=t[14],t[14]=e,this}setPosition(t,e,n){let s=this.elements;return t.isVector3?(s[12]=t.x,s[13]=t.y,s[14]=t.z):(s[12]=t,s[13]=e,s[14]=n),this}invert(){let t=this.elements,e=t[0],n=t[1],s=t[2],r=t[3],a=t[4],o=t[5],A=t[6],l=t[7],h=t[8],p=t[9],c=t[10],f=t[11],g=t[12],v=t[13],d=t[14],u=t[15],S=e*o-n*a,I=e*A-s*a,b=e*l-r*a,T=n*A-s*o,E=n*l-r*o,m=s*l-r*A,_=h*v-p*g,O=h*d-c*g,R=h*u-f*g,U=p*d-c*v,B=p*u-f*v,V=c*u-f*d,C=S*V-I*B+b*U+T*R-E*O+m*_;if(C===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);let W=1/C;return t[0]=(o*V-A*B+l*U)*W,t[1]=(s*B-n*V-r*U)*W,t[2]=(v*m-d*E+u*T)*W,t[3]=(c*E-p*m-f*T)*W,t[4]=(A*R-a*V-l*O)*W,t[5]=(e*V-s*R+r*O)*W,t[6]=(d*b-g*m-u*I)*W,t[7]=(h*m-c*b+f*I)*W,t[8]=(a*B-o*R+l*_)*W,t[9]=(n*R-e*B-r*_)*W,t[10]=(g*E-v*b+u*S)*W,t[11]=(p*b-h*E-f*S)*W,t[12]=(o*O-a*U-A*_)*W,t[13]=(e*U-n*O+s*_)*W,t[14]=(v*I-g*T-d*S)*W,t[15]=(h*T-p*I+c*S)*W,this}scale(t){let e=this.elements,n=t.x,s=t.y,r=t.z;return e[0]*=n,e[4]*=s,e[8]*=r,e[1]*=n,e[5]*=s,e[9]*=r,e[2]*=n,e[6]*=s,e[10]*=r,e[3]*=n,e[7]*=s,e[11]*=r,this}getMaxScaleOnAxis(){let t=this.elements,e=t[0]*t[0]+t[1]*t[1]+t[2]*t[2],n=t[4]*t[4]+t[5]*t[5]+t[6]*t[6],s=t[8]*t[8]+t[9]*t[9]+t[10]*t[10];return Math.sqrt(Math.max(e,n,s))}makeTranslation(t,e,n){return t.isVector3?this.set(1,0,0,t.x,0,1,0,t.y,0,0,1,t.z,0,0,0,1):this.set(1,0,0,t,0,1,0,e,0,0,1,n,0,0,0,1),this}makeRotationX(t){let e=Math.cos(t),n=Math.sin(t);return this.set(1,0,0,0,0,e,-n,0,0,n,e,0,0,0,0,1),this}makeRotationY(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,0,n,0,0,1,0,0,-n,0,e,0,0,0,0,1),this}makeRotationZ(t){let e=Math.cos(t),n=Math.sin(t);return this.set(e,-n,0,0,n,e,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(t,e){let n=Math.cos(e),s=Math.sin(e),r=1-n,a=t.x,o=t.y,A=t.z,l=r*a,h=r*o;return this.set(l*a+n,l*o-s*A,l*A+s*o,0,l*o+s*A,h*o+n,h*A-s*a,0,l*A-s*o,h*A+s*a,r*A*A+n,0,0,0,0,1),this}makeScale(t,e,n){return this.set(t,0,0,0,0,e,0,0,0,0,n,0,0,0,0,1),this}makeShear(t,e,n,s,r,a){return this.set(1,n,r,0,t,1,a,0,e,s,1,0,0,0,0,1),this}compose(t,e,n){let s=this.elements,r=e._x,a=e._y,o=e._z,A=e._w,l=r+r,h=a+a,p=o+o,c=r*l,f=r*h,g=r*p,v=a*h,d=a*p,u=o*p,S=A*l,I=A*h,b=A*p,T=n.x,E=n.y,m=n.z;return s[0]=(1-(v+u))*T,s[1]=(f+b)*T,s[2]=(g-I)*T,s[3]=0,s[4]=(f-b)*E,s[5]=(1-(c+u))*E,s[6]=(d+S)*E,s[7]=0,s[8]=(g+I)*m,s[9]=(d-S)*m,s[10]=(1-(c+v))*m,s[11]=0,s[12]=t.x,s[13]=t.y,s[14]=t.z,s[15]=1,this}decompose(t,e,n){let s=this.elements;t.x=s[12],t.y=s[13],t.z=s[14];let r=this.determinantAffine();if(r===0)return n.set(1,1,1),e.identity(),this;let a=ci.set(s[0],s[1],s[2]).length(),o=ci.set(s[4],s[5],s[6]).length(),A=ci.set(s[8],s[9],s[10]).length();r<0&&(a=-a),je.copy(this);let l=1/a,h=1/o,p=1/A;return je.elements[0]*=l,je.elements[1]*=l,je.elements[2]*=l,je.elements[4]*=h,je.elements[5]*=h,je.elements[6]*=h,je.elements[8]*=p,je.elements[9]*=p,je.elements[10]*=p,e.setFromRotationMatrix(je),n.x=a,n.y=o,n.z=A,this}makePerspective(t,e,n,s,r,a,o=Xe,A=!1){let l=this.elements,h=2*r/(e-t),p=2*r/(n-s),c=(e+t)/(e-t),f=(n+s)/(n-s),g,v;if(A)g=r/(a-r),v=a*r/(a-r);else if(o===Xe)g=-(a+r)/(a-r),v=-2*a*r/(a-r);else if(o===Ji)g=-a/(a-r),v=-a*r/(a-r);else throw new Error("THREE.Matrix4.makePerspective(): Invalid coordinate system: "+o);return l[0]=h,l[4]=0,l[8]=c,l[12]=0,l[1]=0,l[5]=p,l[9]=f,l[13]=0,l[2]=0,l[6]=0,l[10]=g,l[14]=v,l[3]=0,l[7]=0,l[11]=-1,l[15]=0,this}makeOrthographic(t,e,n,s,r,a,o=Xe,A=!1){let l=this.elements,h=2/(e-t),p=2/(n-s),c=-(e+t)/(e-t),f=-(n+s)/(n-s),g,v;if(A)g=1/(a-r),v=a/(a-r);else if(o===Xe)g=-2/(a-r),v=-(a+r)/(a-r);else if(o===Ji)g=-1/(a-r),v=-r/(a-r);else throw new Error("THREE.Matrix4.makeOrthographic(): Invalid coordinate system: "+o);return l[0]=h,l[4]=0,l[8]=0,l[12]=c,l[1]=0,l[5]=p,l[9]=0,l[13]=f,l[2]=0,l[6]=0,l[10]=g,l[14]=v,l[3]=0,l[7]=0,l[11]=0,l[15]=1,this}equals(t){let e=this.elements,n=t.elements;for(let s=0;s<16;s++)if(e[s]!==n[s])return!1;return!0}fromArray(t,e=0){for(let n=0;n<16;n++)this.elements[n]=t[n+e];return this}toArray(t=[],e=0){let n=this.elements;return t[e]=n[0],t[e+1]=n[1],t[e+2]=n[2],t[e+3]=n[3],t[e+4]=n[4],t[e+5]=n[5],t[e+6]=n[6],t[e+7]=n[7],t[e+8]=n[8],t[e+9]=n[9],t[e+10]=n[10],t[e+11]=n[11],t[e+12]=n[12],t[e+13]=n[13],t[e+14]=n[14],t[e+15]=n[15],t}};vr.prototype.isMatrix4=!0;var re=vr,ci=new G,je=new re,hc=new G(0,0,0),uc=new G(1,1,1),Nn=new G,bs=new G,De=new G,iA=new re,sA=new cn,wn=class i{constructor(t=0,e=0,n=0,s=i.DEFAULT_ORDER){this.isEuler=!0,this._x=t,this._y=e,this._z=n,this._order=s}get x(){return this._x}set x(t){this._x=t,this._onChangeCallback()}get y(){return this._y}set y(t){this._y=t,this._onChangeCallback()}get z(){return this._z}set z(t){this._z=t,this._onChangeCallback()}get order(){return this._order}set order(t){this._order=t,this._onChangeCallback()}set(t,e,n,s=this._order){return this._x=t,this._y=e,this._z=n,this._order=s,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(t){return this._x=t._x,this._y=t._y,this._z=t._z,this._order=t._order,this._onChangeCallback(),this}setFromRotationMatrix(t,e=this._order,n=!0){let s=t.elements,r=s[0],a=s[4],o=s[8],A=s[1],l=s[5],h=s[9],p=s[2],c=s[6],f=s[10];switch(e){case"XYZ":this._y=Math.asin(Wt(o,-1,1)),Math.abs(o)<.9999999?(this._x=Math.atan2(-h,f),this._z=Math.atan2(-a,r)):(this._x=Math.atan2(c,l),this._z=0);break;case"YXZ":this._x=Math.asin(-Wt(h,-1,1)),Math.abs(h)<.9999999?(this._y=Math.atan2(o,f),this._z=Math.atan2(A,l)):(this._y=Math.atan2(-p,r),this._z=0);break;case"ZXY":this._x=Math.asin(Wt(c,-1,1)),Math.abs(c)<.9999999?(this._y=Math.atan2(-p,f),this._z=Math.atan2(-a,l)):(this._y=0,this._z=Math.atan2(A,r));break;case"ZYX":this._y=Math.asin(-Wt(p,-1,1)),Math.abs(p)<.9999999?(this._x=Math.atan2(c,f),this._z=Math.atan2(A,r)):(this._x=0,this._z=Math.atan2(-a,l));break;case"YZX":this._z=Math.asin(Wt(A,-1,1)),Math.abs(A)<.9999999?(this._x=Math.atan2(-h,l),this._y=Math.atan2(-p,r)):(this._x=0,this._y=Math.atan2(o,f));break;case"XZY":this._z=Math.asin(-Wt(a,-1,1)),Math.abs(a)<.9999999?(this._x=Math.atan2(c,l),this._y=Math.atan2(o,r)):(this._x=Math.atan2(-h,f),this._y=0);break;default:Rt("Euler: .setFromRotationMatrix() encountered an unknown order: "+e)}return this._order=e,n===!0&&this._onChangeCallback(),this}setFromQuaternion(t,e,n){return iA.makeRotationFromQuaternion(t),this.setFromRotationMatrix(iA,e,n)}setFromVector3(t,e=this._order){return this.set(t.x,t.y,t.z,e)}reorder(t){return sA.setFromEuler(this),this.setFromQuaternion(sA,t)}equals(t){return t._x===this._x&&t._y===this._y&&t._z===this._z&&t._order===this._order}fromArray(t){return this._x=t[0],this._y=t[1],this._z=t[2],t[3]!==void 0&&(this._order=t[3]),this._onChangeCallback(),this}toArray(t=[],e=0){return t[e]=this._x,t[e+1]=this._y,t[e+2]=this._z,t[e+3]=this._order,t}_onChange(t){return this._onChangeCallback=t,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}};wn.DEFAULT_ORDER="XYZ";var ji=class{constructor(){this.mask=1}set(t){this.mask=(1<<t|0)>>>0}enable(t){this.mask|=1<<t|0}enableAll(){this.mask=-1}toggle(t){this.mask^=1<<t|0}disable(t){this.mask&=~(1<<t|0)}disableAll(){this.mask=0}test(t){return(this.mask&t.mask)!==0}isEnabled(t){return(this.mask&(1<<t|0))!==0}},dc=0,rA=new G,hi=new cn,Sn=new re,Es=new G,Vi=new G,fc=new G,pc=new cn,aA=new G(1,0,0),oA=new G(0,1,0),AA=new G(0,0,1),lA={type:"added"},mc={type:"removed"},ui={type:"childadded",child:null},ba={type:"childremoved",child:null},Je=class i extends ln{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:dc++}),this.uuid=ms(),this.name="",this.type="Object3D",this.parent=null,this.children=[],this.up=i.DEFAULT_UP.clone();let t=new G,e=new wn,n=new cn,s=new G(1,1,1);function r(){n.setFromEuler(e,!1)}function a(){e.setFromQuaternion(n,void 0,!1)}e._onChange(r),n._onChange(a),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:t},rotation:{configurable:!0,enumerable:!0,value:e},quaternion:{configurable:!0,enumerable:!0,value:n},scale:{configurable:!0,enumerable:!0,value:s},modelViewMatrix:{value:new re},normalMatrix:{value:new Ct}}),this.matrix=new re,this.matrixWorld=new re,this.matrixAutoUpdate=i.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=i.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new ji,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.customDepthMaterial=void 0,this.customDistanceMaterial=void 0,this.static=!1,this.userData={},this.pivot=null}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(t){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(t),this.matrix.decompose(this.position,this.quaternion,this.scale),this.pivot!==null&&this.position.copy(this.pivot).applyMatrix4(this.matrix).sub(this.pivot)}applyQuaternion(t){return this.quaternion.premultiply(t),this}setRotationFromAxisAngle(t,e){this.quaternion.setFromAxisAngle(t,e)}setRotationFromEuler(t){this.quaternion.setFromEuler(t,!0)}setRotationFromMatrix(t){this.quaternion.setFromRotationMatrix(t)}setRotationFromQuaternion(t){this.quaternion.copy(t)}rotateOnAxis(t,e){return hi.setFromAxisAngle(t,e),this.quaternion.multiply(hi),this}rotateOnWorldAxis(t,e){return hi.setFromAxisAngle(t,e),this.quaternion.premultiply(hi),this}rotateX(t){return this.rotateOnAxis(aA,t)}rotateY(t){return this.rotateOnAxis(oA,t)}rotateZ(t){return this.rotateOnAxis(AA,t)}translateOnAxis(t,e){return rA.copy(t).applyQuaternion(this.quaternion),this.position.add(rA.multiplyScalar(e)),this}translateX(t){return this.translateOnAxis(aA,t)}translateY(t){return this.translateOnAxis(oA,t)}translateZ(t){return this.translateOnAxis(AA,t)}localToWorld(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(this.matrixWorld)}worldToLocal(t){return this.updateWorldMatrix(!0,!1),t.applyMatrix4(Sn.copy(this.matrixWorld).invert())}lookAt(t,e,n){t.isVector3?Es.copy(t):Es.set(t,e,n);let s=this.parent;this.updateWorldMatrix(!0,!1),Vi.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?Sn.lookAt(Vi,Es,this.up):Sn.lookAt(Es,Vi,this.up),this.quaternion.setFromRotationMatrix(Sn),s&&(Sn.extractRotation(s.matrixWorld),hi.setFromRotationMatrix(Sn),this.quaternion.premultiply(hi.invert()))}add(t){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.add(arguments[e]);return this}return t===this?(It("Object3D.add: object can't be added as a child of itself.",t),this):(t&&t.isObject3D?(t.removeFromParent(),t.parent=this,this.children.push(t),t.dispatchEvent(lA),ui.child=t,this.dispatchEvent(ui),ui.child=null):It("Object3D.add: object not an instance of THREE.Object3D.",t),this)}remove(t){if(arguments.length>1){for(let n=0;n<arguments.length;n++)this.remove(arguments[n]);return this}let e=this.children.indexOf(t);return e!==-1&&(t.parent=null,this.children.splice(e,1),t.dispatchEvent(mc),ba.child=t,this.dispatchEvent(ba),ba.child=null),this}removeFromParent(){let t=this.parent;return t!==null&&t.remove(this),this}clear(){return this.remove(...this.children)}attach(t){return this.updateWorldMatrix(!0,!1),Sn.copy(this.matrixWorld).invert(),t.parent!==null&&(t.parent.updateWorldMatrix(!0,!1),Sn.multiply(t.parent.matrixWorld)),t.applyMatrix4(Sn),t.removeFromParent(),t.parent=this,this.children.push(t),t.updateWorldMatrix(!1,!0),t.dispatchEvent(lA),ui.child=t,this.dispatchEvent(ui),ui.child=null,this}getObjectById(t){return this.getObjectByProperty("id",t)}getObjectByName(t){return this.getObjectByProperty("name",t)}getObjectByProperty(t,e){if(this[t]===e)return this;for(let n=0,s=this.children.length;n<s;n++){let a=this.children[n].getObjectByProperty(t,e);if(a!==void 0)return a}}getObjectsByProperty(t,e,n=[]){this[t]===e&&n.push(this);let s=this.children;for(let r=0,a=s.length;r<a;r++)s[r].getObjectsByProperty(t,e,n);return n}getWorldPosition(t){return this.updateWorldMatrix(!0,!1),t.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(Vi,t,fc),t}getWorldScale(t){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(Vi,pc,t),t}getWorldDirection(t){this.updateWorldMatrix(!0,!1);let e=this.matrixWorld.elements;return t.set(e[8],e[9],e[10]).normalize()}raycast(){}intersectsFrustum(){return!0}traverse(t){t(this);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].traverse(t)}traverseVisible(t){if(this.visible===!1)return;t(this);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].traverseVisible(t)}traverseAncestors(t){let e=this.parent;e!==null&&(t(e),e.traverseAncestors(t))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale);let t=this.pivot;if(t!==null){let e=t.x,n=t.y,s=t.z,r=this.matrix.elements;r[12]+=e-r[0]*e-r[4]*n-r[8]*s,r[13]+=n-r[1]*e-r[5]*n-r[9]*s,r[14]+=s-r[2]*e-r[6]*n-r[10]*s}this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(t){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||t)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,t=!0);let e=this.children;for(let n=0,s=e.length;n<s;n++)e[n].updateMatrixWorld(t)}updateWorldMatrix(t,e,n=!1){let s=this.parent;if(t===!0&&s!==null&&s.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||n)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,n=!0),e===!0){let r=this.children;for(let a=0,o=r.length;a<o;a++)r[a].updateWorldMatrix(!1,!0,n)}}toJSON(t){let e=t===void 0||typeof t=="string",n={};e&&(t={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},n.metadata={version:4.7,type:"Object",generator:"Object3D.toJSON"});let s={};s.uuid=this.uuid,s.type=this.type,s.name=this.name,s.castShadow=this.castShadow,s.receiveShadow=this.receiveShadow,s.visible=this.visible,s.frustumCulled=this.frustumCulled,s.renderOrder=this.renderOrder,s.static=this.static,s.matrixAutoUpdate=this.matrixAutoUpdate,Object.keys(this.userData).length>0&&(s.userData=this.userData),s.layers=this.layers.mask,s.matrix=this.matrix.toArray(),s.up=this.up.toArray(),this.pivot!==null&&(s.pivot=this.pivot.toArray()),this.morphTargetDictionary!==void 0&&(s.morphTargetDictionary=Object.assign({},this.morphTargetDictionary)),this.morphTargetInfluences!==void 0&&(s.morphTargetInfluences=this.morphTargetInfluences.slice()),this.isInstancedMesh&&(s.type="InstancedMesh",s.count=this.count,s.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(s.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(s.type="BatchedMesh",s.perObjectFrustumCulled=this.perObjectFrustumCulled,s.sortObjects=this.sortObjects,s.drawRanges=this._drawRanges,s.reservedRanges=this._reservedRanges,s.geometryInfo=this._geometryInfo.map(o=>({...o,boundingBox:o.boundingBox?o.boundingBox.toJSON():void 0,boundingSphere:o.boundingSphere?o.boundingSphere.toJSON():void 0})),s.instanceInfo=this._instanceInfo.map(o=>({...o})),s.availableInstanceIds=this._availableInstanceIds.slice(),s.availableGeometryIds=this._availableGeometryIds.slice(),s.nextIndexStart=this._nextIndexStart,s.nextVertexStart=this._nextVertexStart,s.geometryCount=this._geometryCount,s.maxInstanceCount=this._maxInstanceCount,s.maxVertexCount=this._maxVertexCount,s.maxIndexCount=this._maxIndexCount,s.geometryInitialized=this._geometryInitialized,s.matricesTexture=this._matricesTexture.toJSON(t),s.indirectTexture=this._indirectTexture.toJSON(t),this._colorsTexture!==null&&(s.colorsTexture=this._colorsTexture.toJSON(t)),this.boundingSphere!==null&&(s.boundingSphere=this.boundingSphere.toJSON()),this.boundingBox!==null&&(s.boundingBox=this.boundingBox.toJSON()));function r(o,A){return o[A.uuid]===void 0&&(o[A.uuid]=A.toJSON(t)),A.uuid}if(this.isScene)this.background&&(this.background.isColor?s.background=this.background.toJSON():this.background.isTexture&&(s.background=this.background.toJSON(t).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(s.environment=this.environment.toJSON(t).uuid);else if(this.isMesh||this.isLine||this.isPoints){s.geometry=r(t.geometries,this.geometry);let o=this.geometry.parameters;if(o!==void 0&&o.shapes!==void 0){let A=o.shapes;if(Array.isArray(A))for(let l=0,h=A.length;l<h;l++){let p=A[l];r(t.shapes,p)}else r(t.shapes,A)}}if(this.isSkinnedMesh&&(s.bindMode=this.bindMode,s.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(r(t.skeletons,this.skeleton),s.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){let o=[];for(let A=0,l=this.material.length;A<l;A++)o.push(r(t.materials,this.material[A]));s.material=o}else s.material=r(t.materials,this.material);if(this.children.length>0){s.children=[];for(let o=0;o<this.children.length;o++)s.children.push(this.children[o].toJSON(t).object)}if(this.animations.length>0){s.animations=[];for(let o=0;o<this.animations.length;o++){let A=this.animations[o];s.animations.push(r(t.animations,A))}}if(e){let o=a(t.geometries),A=a(t.materials),l=a(t.textures),h=a(t.images),p=a(t.shapes),c=a(t.skeletons),f=a(t.animations),g=a(t.nodes);o.length>0&&(n.geometries=o),A.length>0&&(n.materials=A),l.length>0&&(n.textures=l),h.length>0&&(n.images=h),p.length>0&&(n.shapes=p),c.length>0&&(n.skeletons=c),f.length>0&&(n.animations=f),g.length>0&&(n.nodes=g)}return n.object=s,n;function a(o){let A=[];for(let l in o){let h=o[l];delete h.metadata,A.push(h)}return A}}clone(t){return new this.constructor().copy(this,t)}copy(t,e=!0){if(this.name=t.name,this.up.copy(t.up),this.position.copy(t.position),this.rotation.order=t.rotation.order,this.quaternion.copy(t.quaternion),this.scale.copy(t.scale),this.pivot=t.pivot!==null?t.pivot.clone():null,this.matrix.copy(t.matrix),this.matrixWorld.copy(t.matrixWorld),this.matrixAutoUpdate=t.matrixAutoUpdate,this.matrixWorldAutoUpdate=t.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=t.matrixWorldNeedsUpdate,this.layers.mask=t.layers.mask,this.visible=t.visible,this.castShadow=t.castShadow,this.receiveShadow=t.receiveShadow,this.frustumCulled=t.frustumCulled,this.renderOrder=t.renderOrder,this.static=t.static,this.animations=t.animations.slice(),this.userData=JSON.parse(JSON.stringify(t.userData)),e===!0)for(let n=0;n<t.children.length;n++){let s=t.children[n];this.add(s.clone())}return this}dispose(){this.dispatchEvent({type:"dispose"})}};Je.DEFAULT_UP=new G(0,1,0);Je.DEFAULT_MATRIX_AUTO_UPDATE=!0;Je.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;var ti=class extends Je{constructor(){super(),this.isGroup=!0,this.type="Group"}},gc={type:"move"},Ti=class{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new ti,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new ti,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new G,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new G),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new ti,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new G,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new G,this._grip.eventsEnabled=!1),this._grip}dispatchEvent(t){return this._targetRay!==null&&this._targetRay.dispatchEvent(t),this._grip!==null&&this._grip.dispatchEvent(t),this._hand!==null&&this._hand.dispatchEvent(t),this}connect(t){if(t&&t.hand){let e=this._hand;if(e)for(let n of t.hand.values())this._getHandJoint(e,n)}return this.dispatchEvent({type:"connected",data:t}),this}disconnect(t){return this.dispatchEvent({type:"disconnected",data:t}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(t,e,n){let s=null,r=null,a=null,o=this._targetRay,A=this._grip,l=this._hand;if(t&&e.session.visibilityState!=="visible-blurred"){if(l&&t.hand){a=!0;for(let v of t.hand.values()){let d=e.getJointPose(v,n),u=this._getHandJoint(l,v);d!==null&&(u.matrix.fromArray(d.transform.matrix),u.matrix.decompose(u.position,u.quaternion,u.scale),u.matrixWorldNeedsUpdate=!0,u.jointRadius=d.radius),u.visible=d!==null}let h=l.joints["index-finger-tip"],p=l.joints["thumb-tip"],c=h.position.distanceTo(p.position),f=.02,g=.005;l.inputState.pinching&&c>f+g?(l.inputState.pinching=!1,this.dispatchEvent({type:"pinchend",handedness:t.handedness,target:this})):!l.inputState.pinching&&c<=f-g&&(l.inputState.pinching=!0,this.dispatchEvent({type:"pinchstart",handedness:t.handedness,target:this}))}else A!==null&&t.gripSpace&&(r=e.getPose(t.gripSpace,n),r!==null&&(A.matrix.fromArray(r.transform.matrix),A.matrix.decompose(A.position,A.quaternion,A.scale),A.matrixWorldNeedsUpdate=!0,r.linearVelocity?(A.hasLinearVelocity=!0,A.linearVelocity.copy(r.linearVelocity)):A.hasLinearVelocity=!1,r.angularVelocity?(A.hasAngularVelocity=!0,A.angularVelocity.copy(r.angularVelocity)):A.hasAngularVelocity=!1,A.eventsEnabled&&A.dispatchEvent({type:"gripUpdated",data:t,target:this})));o!==null&&(s=e.getPose(t.targetRaySpace,n),s===null&&r!==null&&(s=r),s!==null&&(o.matrix.fromArray(s.transform.matrix),o.matrix.decompose(o.position,o.quaternion,o.scale),o.matrixWorldNeedsUpdate=!0,s.linearVelocity?(o.hasLinearVelocity=!0,o.linearVelocity.copy(s.linearVelocity)):o.hasLinearVelocity=!1,s.angularVelocity?(o.hasAngularVelocity=!0,o.angularVelocity.copy(s.angularVelocity)):o.hasAngularVelocity=!1,this.dispatchEvent(gc)))}return o!==null&&(o.visible=s!==null),A!==null&&(A.visible=r!==null),l!==null&&(l.visible=a!==null),this}_getHandJoint(t,e){if(t.joints[e.jointName]===void 0){let n=new ti;n.matrixAutoUpdate=!1,n.visible=!1,t.joints[e.jointName]=n,t.add(n)}return t.joints[e.jointName]}},sl={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},Ln={h:0,s:0,l:0},Ts={h:0,s:0,l:0};function Ea(i,t,e){return e<0&&(e+=1),e>1&&(e-=1),e<1/6?i+(t-i)*6*e:e<1/2?t:e<2/3?i+(t-i)*6*(2/3-e):i}var Ot=class{constructor(t,e,n){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(t,e,n)}set(t,e,n){if(e===void 0&&n===void 0){let s=t;s&&s.isColor?this.copy(s):typeof s=="number"?this.setHex(s):typeof s=="string"&&this.setStyle(s)}else this.setRGB(t,e,n);return this}setScalar(t){return this.r=t,this.g=t,this.b=t,this}setHex(t,e=Re){return t=Math.floor(t),this.r=(t>>16&255)/255,this.g=(t>>8&255)/255,this.b=(t&255)/255,zt.colorSpaceToWorking(this,e),this}setRGB(t,e,n,s=zt.workingColorSpace){return this.r=t,this.g=e,this.b=n,zt.colorSpaceToWorking(this,s),this}setHSL(t,e,n,s=zt.workingColorSpace){if(t=rc(t,1),e=Wt(e,0,1),n=Wt(n,0,1),e===0)this.r=this.g=this.b=n;else{let r=n<=.5?n*(1+e):n+e-n*e,a=2*n-r;this.r=Ea(a,r,t+1/3),this.g=Ea(a,r,t),this.b=Ea(a,r,t-1/3)}return zt.colorSpaceToWorking(this,s),this}setStyle(t,e=Re){function n(r){r!==void 0&&parseFloat(r)<1&&Rt("Color: Alpha component of "+t+" will be ignored.")}let s;if(s=/^(\w+)\(([^\)]*)\)/.exec(t)){let r,a=s[1],o=s[2];switch(a){case"rgb":case"rgba":if(r=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setRGB(Math.min(255,parseInt(r[1],10))/255,Math.min(255,parseInt(r[2],10))/255,Math.min(255,parseInt(r[3],10))/255,e);if(r=/^\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setRGB(Math.min(100,parseFloat(r[1]))/100,Math.min(100,parseFloat(r[2]))/100,Math.min(100,parseFloat(r[3]))/100,e);break;case"hsl":case"hsla":if(r=/^\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*,\s*(\d+(?:\.\d+)?|\.\d+)\%\s*(?:,\s*(\d+(?:\.\d+)?|\.\d+)\s*)?$/.exec(o))return n(r[4]),this.setHSL(parseFloat(r[1])/360,parseFloat(r[2])/100,parseFloat(r[3])/100,e);break;default:Rt("Color: Unknown color model "+t)}}else if(s=/^\#([A-Fa-f\d]+)$/.exec(t)){let r=s[1],a=r.length;if(a===3)return this.setRGB(parseInt(r.charAt(0),16)/15,parseInt(r.charAt(1),16)/15,parseInt(r.charAt(2),16)/15,e);if(a===6)return this.setHex(parseInt(r,16),e);Rt("Color: Invalid hex color "+t)}else if(t&&t.length>0)return this.setColorName(t,e);return this}setColorName(t,e=Re){let n=sl[t.toLowerCase()];return n!==void 0?this.setHex(n,e):Rt("Color: Unknown color "+t),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(t){return this.r=t.r,this.g=t.g,this.b=t.b,this}copySRGBToLinear(t){return this.r=En(t.r),this.g=En(t.g),this.b=En(t.b),this}copyLinearToSRGB(t){return this.r=Mi(t.r),this.g=Mi(t.g),this.b=Mi(t.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(t=Re){return zt.workingToColorSpace(Ee.copy(this),t),Math.round(Wt(Ee.r*255,0,255))*65536+Math.round(Wt(Ee.g*255,0,255))*256+Math.round(Wt(Ee.b*255,0,255))}getHexString(t=Re){return("000000"+this.getHex(t).toString(16)).slice(-6)}getHSL(t,e=zt.workingColorSpace){zt.workingToColorSpace(Ee.copy(this),e);let n=Ee.r,s=Ee.g,r=Ee.b,a=Math.max(n,s,r),o=Math.min(n,s,r),A,l,h=(o+a)/2;if(o===a)A=0,l=0;else{let p=a-o;switch(l=h<=.5?p/(a+o):p/(2-a-o),a){case n:A=(s-r)/p+(s<r?6:0);break;case s:A=(r-n)/p+2;break;case r:A=(n-s)/p+4;break}A/=6}return t.h=A,t.s=l,t.l=h,t}getRGB(t,e=zt.workingColorSpace){return zt.workingToColorSpace(Ee.copy(this),e),t.r=Ee.r,t.g=Ee.g,t.b=Ee.b,t}getStyle(t=Re){zt.workingToColorSpace(Ee.copy(this),t);let e=Ee.r,n=Ee.g,s=Ee.b;return t!==Re?`color(${t} ${e.toFixed(3)} ${n.toFixed(3)} ${s.toFixed(3)})`:`rgb(${Math.round(e*255)},${Math.round(n*255)},${Math.round(s*255)})`}offsetHSL(t,e,n){return this.getHSL(Ln),this.setHSL(Ln.h+t,Ln.s+e,Ln.l+n)}add(t){return this.r+=t.r,this.g+=t.g,this.b+=t.b,this}addColors(t,e){return this.r=t.r+e.r,this.g=t.g+e.g,this.b=t.b+e.b,this}addScalar(t){return this.r+=t,this.g+=t,this.b+=t,this}sub(t){return this.r=Math.max(0,this.r-t.r),this.g=Math.max(0,this.g-t.g),this.b=Math.max(0,this.b-t.b),this}multiply(t){return this.r*=t.r,this.g*=t.g,this.b*=t.b,this}multiplyScalar(t){return this.r*=t,this.g*=t,this.b*=t,this}lerp(t,e){return this.r+=(t.r-this.r)*e,this.g+=(t.g-this.g)*e,this.b+=(t.b-this.b)*e,this}lerpColors(t,e,n){return this.r=t.r+(e.r-t.r)*n,this.g=t.g+(e.g-t.g)*n,this.b=t.b+(e.b-t.b)*n,this}lerpHSL(t,e){this.getHSL(Ln),t.getHSL(Ts);let n=ya(Ln.h,Ts.h,e),s=ya(Ln.s,Ts.s,e),r=ya(Ln.l,Ts.l,e);return this.setHSL(n,s,r),this}setFromVector3(t){return this.r=t.x,this.g=t.y,this.b=t.z,this}applyMatrix3(t){let e=this.r,n=this.g,s=this.b,r=t.elements;return this.r=r[0]*e+r[3]*n+r[6]*s,this.g=r[1]*e+r[4]*n+r[7]*s,this.b=r[2]*e+r[5]*n+r[8]*s,this}equals(t){return t.r===this.r&&t.g===this.g&&t.b===this.b}fromArray(t,e=0){return this.r=t[e],this.g=t[e+1],this.b=t[e+2],this}toArray(t=[],e=0){return t[e]=this.r,t[e+1]=this.g,t[e+2]=this.b,t}fromBufferAttribute(t,e){return this.r=t.getX(e),this.g=t.getY(e),this.b=t.getZ(e),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}},Ee=new Ot;Ot.NAMES=sl;var ei=class extends Je{constructor(){super(),this.isScene=!0,this.type="Scene",this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.backgroundRotation=new wn,this.environmentIntensity=1,this.environmentRotation=new wn,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}copy(t,e){return super.copy(t,e),this.background=t.background!==null?t.background.clone():null,this.environment=t.environment!==null?t.environment.clone():null,this.fog=t.fog!==null?t.fog.clone():null,this.backgroundBlurriness=t.backgroundBlurriness,this.backgroundIntensity=t.backgroundIntensity,this.backgroundRotation.copy(t.backgroundRotation),this.environmentIntensity=t.environmentIntensity,this.environmentRotation.copy(t.environmentRotation),this.overrideMaterial=t.overrideMaterial!==null?t.overrideMaterial.clone():null,this.matrixAutoUpdate=t.matrixAutoUpdate,this}toJSON(t){let e=super.toJSON(t);return this.fog!==null&&(e.object.fog=this.fog.toJSON()),e.object.backgroundBlurriness=this.backgroundBlurriness,e.object.backgroundIntensity=this.backgroundIntensity,e.object.backgroundRotation=this.backgroundRotation.toArray(),e.object.environmentIntensity=this.environmentIntensity,e.object.environmentRotation=this.environmentRotation.toArray(),e}},$e=new G,vn=new G,Ta=new G,Mn=new G,di=new G,fi=new G,cA=new G,wa=new G,Ra=new G,Ia=new G,Ca=new te,Ua=new te,Fa=new te,On=class i{constructor(t=new G,e=new G,n=new G){this.a=t,this.b=e,this.c=n}static getNormal(t,e,n,s){s.subVectors(n,e),$e.subVectors(t,e),s.cross($e);let r=s.lengthSq();return r>0?s.multiplyScalar(1/Math.sqrt(r)):s.set(0,0,0)}static getBarycoord(t,e,n,s,r){$e.subVectors(s,e),vn.subVectors(n,e),Ta.subVectors(t,e);let a=$e.dot($e),o=$e.dot(vn),A=$e.dot(Ta),l=vn.dot(vn),h=vn.dot(Ta),p=a*l-o*o;if(p===0)return r.set(0,0,0),null;let c=1/p,f=(l*A-o*h)*c,g=(a*h-o*A)*c;return r.set(1-f-g,g,f)}static containsPoint(t,e,n,s){return this.getBarycoord(t,e,n,s,Mn)===null?!1:Mn.x>=0&&Mn.y>=0&&Mn.x+Mn.y<=1}static getInterpolation(t,e,n,s,r,a,o,A){return this.getBarycoord(t,e,n,s,Mn)===null?(A.x=0,A.y=0,"z"in A&&(A.z=0),"w"in A&&(A.w=0),null):(A.setScalar(0),A.addScaledVector(r,Mn.x),A.addScaledVector(a,Mn.y),A.addScaledVector(o,Mn.z),A)}static getInterpolatedAttribute(t,e,n,s,r,a){return Ca.setScalar(0),Ua.setScalar(0),Fa.setScalar(0),Ca.fromBufferAttribute(t,e),Ua.fromBufferAttribute(t,n),Fa.fromBufferAttribute(t,s),a.setScalar(0),a.addScaledVector(Ca,r.x),a.addScaledVector(Ua,r.y),a.addScaledVector(Fa,r.z),a}static isFrontFacing(t,e,n,s){return $e.subVectors(n,e),vn.subVectors(t,e),$e.cross(vn).dot(s)<0}set(t,e,n){return this.a.copy(t),this.b.copy(e),this.c.copy(n),this}setFromPointsAndIndices(t,e,n,s){return this.a.copy(t[e]),this.b.copy(t[n]),this.c.copy(t[s]),this}setFromAttributeAndIndices(t,e,n,s){return this.a.fromBufferAttribute(t,e),this.b.fromBufferAttribute(t,n),this.c.fromBufferAttribute(t,s),this}clone(){return new this.constructor().copy(this)}copy(t){return this.a.copy(t.a),this.b.copy(t.b),this.c.copy(t.c),this}getArea(){return $e.subVectors(this.c,this.b),vn.subVectors(this.a,this.b),$e.cross(vn).length()*.5}getMidpoint(t){return t.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(t){return i.getNormal(this.a,this.b,this.c,t)}getPlane(t){return t.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(t,e){return i.getBarycoord(t,this.a,this.b,this.c,e)}getInterpolation(t,e,n,s,r){return i.getInterpolation(t,this.a,this.b,this.c,e,n,s,r)}containsPoint(t){return i.containsPoint(t,this.a,this.b,this.c)}isFrontFacing(t){return i.isFrontFacing(this.a,this.b,this.c,t)}intersectsBox(t){return t.intersectsTriangle(this)}closestPointToPoint(t,e){let n=this.a,s=this.b,r=this.c,a,o;di.subVectors(s,n),fi.subVectors(r,n),wa.subVectors(t,n);let A=di.dot(wa),l=fi.dot(wa);if(A<=0&&l<=0)return e.copy(n);Ra.subVectors(t,s);let h=di.dot(Ra),p=fi.dot(Ra);if(h>=0&&p<=h)return e.copy(s);let c=A*p-h*l;if(c<=0&&A>=0&&h<=0&&A-h>0)return a=A/(A-h),e.copy(n).addScaledVector(di,a);Ia.subVectors(t,r);let f=di.dot(Ia),g=fi.dot(Ia);if(g>=0&&f<=g)return e.copy(r);let v=f*l-A*g;if(v<=0&&l>=0&&g<=0)return o=l/(l-g),e.copy(n).addScaledVector(fi,o);let d=h*g-f*p;if(d<=0&&p-h>=0&&f-g>=0)return cA.subVectors(r,s),o=(p-h)/(p-h+(f-g)),e.copy(s).addScaledVector(cA,o);let u=1/(d+v+c);return a=v*u,o=c*u,e.copy(n).addScaledVector(di,a).addScaledVector(fi,o)}equals(t){return t.a.equals(this.a)&&t.b.equals(this.b)&&t.c.equals(this.c)}},kn=class{constructor(t=new G(1/0,1/0,1/0),e=new G(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=t,this.max=e}set(t,e){return this.min.copy(t),this.max.copy(e),this}setFromArray(t){this.makeEmpty();for(let e=0,n=t.length;e<n;e+=3)this.expandByPoint(tn.fromArray(t,e));return this}setFromBufferAttribute(t){this.makeEmpty();for(let e=0,n=t.count;e<n;e++)this.expandByPoint(tn.fromBufferAttribute(t,e));return this}setFromPoints(t){this.makeEmpty();for(let e=0,n=t.length;e<n;e++)this.expandByPoint(t[e]);return this}setFromCenterAndSize(t,e){let n=tn.copy(e).multiplyScalar(.5);return this.min.copy(t).sub(n),this.max.copy(t).add(n),this}setFromObject(t,e=!1){return this.makeEmpty(),this.expandByObject(t,e)}clone(){return new this.constructor().copy(this)}copy(t){return this.min.copy(t.min),this.max.copy(t.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(t){return this.isEmpty()?t.set(0,0,0):t.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(t){return this.isEmpty()?t.set(0,0,0):t.subVectors(this.max,this.min)}expandByPoint(t){return this.min.min(t),this.max.max(t),this}expandByVector(t){return this.min.sub(t),this.max.add(t),this}expandByScalar(t){return this.min.addScalar(-t),this.max.addScalar(t),this}expandByObject(t,e=!1){t.updateWorldMatrix(!1,!1);let n=t.geometry;if(n!==void 0){let r=n.getAttribute("position");if(e===!0&&r!==void 0&&t.isInstancedMesh!==!0&&t.isBatchedMesh!==!0)for(let a=0,o=r.count;a<o;a++)t.isMesh===!0?t.getVertexPosition(a,tn):tn.fromBufferAttribute(r,a),tn.applyMatrix4(t.matrixWorld),this.expandByPoint(tn);else t.boundingBox!==void 0?(t.boundingBox===null&&t.computeBoundingBox(),ws.copy(t.boundingBox)):(n.boundingBox===null&&n.computeBoundingBox(),ws.copy(n.boundingBox)),ws.applyMatrix4(t.matrixWorld),this.union(ws)}let s=t.children;for(let r=0,a=s.length;r<a;r++)this.expandByObject(s[r],e);return this}containsPoint(t){return t.x>=this.min.x&&t.x<=this.max.x&&t.y>=this.min.y&&t.y<=this.max.y&&t.z>=this.min.z&&t.z<=this.max.z}containsBox(t){return this.min.x<=t.min.x&&t.max.x<=this.max.x&&this.min.y<=t.min.y&&t.max.y<=this.max.y&&this.min.z<=t.min.z&&t.max.z<=this.max.z}getParameter(t,e){return e.set((t.x-this.min.x)/(this.max.x-this.min.x),(t.y-this.min.y)/(this.max.y-this.min.y),(t.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(t){return t.max.x>=this.min.x&&t.min.x<=this.max.x&&t.max.y>=this.min.y&&t.min.y<=this.max.y&&t.max.z>=this.min.z&&t.min.z<=this.max.z}intersectsSphere(t){return this.clampPoint(t.center,tn),tn.distanceToSquared(t.center)<=t.radius*t.radius}intersectsPlane(t){let e,n;return t.normal.x>0?(e=t.normal.x*this.min.x,n=t.normal.x*this.max.x):(e=t.normal.x*this.max.x,n=t.normal.x*this.min.x),t.normal.y>0?(e+=t.normal.y*this.min.y,n+=t.normal.y*this.max.y):(e+=t.normal.y*this.max.y,n+=t.normal.y*this.min.y),t.normal.z>0?(e+=t.normal.z*this.min.z,n+=t.normal.z*this.max.z):(e+=t.normal.z*this.max.z,n+=t.normal.z*this.min.z),e<=-t.constant&&n>=-t.constant}intersectsTriangle(t){if(this.isEmpty())return!1;this.getCenter(zi),Rs.subVectors(this.max,zi),pi.subVectors(t.a,zi),mi.subVectors(t.b,zi),gi.subVectors(t.c,zi),Dn.subVectors(mi,pi),Pn.subVectors(gi,mi),Kn.subVectors(pi,gi);let e=[0,-Dn.z,Dn.y,0,-Pn.z,Pn.y,0,-Kn.z,Kn.y,Dn.z,0,-Dn.x,Pn.z,0,-Pn.x,Kn.z,0,-Kn.x,-Dn.y,Dn.x,0,-Pn.y,Pn.x,0,-Kn.y,Kn.x,0];return!Na(e,pi,mi,gi,Rs)||(e=[1,0,0,0,1,0,0,0,1],!Na(e,pi,mi,gi,Rs))?!1:(Is.crossVectors(Dn,Pn),e=[Is.x,Is.y,Is.z],Na(e,pi,mi,gi,Rs))}clampPoint(t,e){return e.copy(t).clamp(this.min,this.max)}distanceToPoint(t){return this.clampPoint(t,tn).distanceTo(t)}getBoundingSphere(t){return this.isEmpty()?t.makeEmpty():(this.getCenter(t.center),t.radius=this.getSize(tn).length()*.5),t}intersect(t){return this.min.max(t.min),this.max.min(t.max),this.isEmpty()&&this.makeEmpty(),this}union(t){return this.min.min(t.min),this.max.max(t.max),this}applyMatrix4(t){return this.isEmpty()?this:(_n[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(t),_n[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(t),_n[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(t),_n[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(t),_n[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(t),_n[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(t),_n[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(t),_n[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(t),this.setFromPoints(_n),this)}translate(t){return this.min.add(t),this.max.add(t),this}equals(t){return t.min.equals(this.min)&&t.max.equals(this.max)}toJSON(){return{min:this.min.toArray(),max:this.max.toArray()}}fromJSON(t){return this.min.fromArray(t.min),this.max.fromArray(t.max),this}},_n=[new G,new G,new G,new G,new G,new G,new G,new G],tn=new G,ws=new kn,pi=new G,mi=new G,gi=new G,Dn=new G,Pn=new G,Kn=new G,zi=new G,Rs=new G,Is=new G,Qn=new G;function Na(i,t,e,n,s){for(let r=0,a=i.length-3;r<=a;r+=3){Qn.fromArray(i,r);let o=s.x*Math.abs(Qn.x)+s.y*Math.abs(Qn.y)+s.z*Math.abs(Qn.z),A=t.dot(Qn),l=e.dot(Qn),h=n.dot(Qn);if(Math.max(-Math.max(A,l,h),Math.min(A,l,h))>o)return!1}return!0}var Ae=new G,Cs=new Ht,xc=0,Ze=class extends ln{constructor(t,e,n=!1){if(super(),Array.isArray(t))throw new TypeError("THREE.BufferAttribute: array should be a Typed Array.");this.isBufferAttribute=!0,Object.defineProperty(this,"id",{value:xc++}),this.name="",this.array=t,this.itemSize=e,this.count=t!==void 0?t.length/e:0,this.normalized=n,this.usage=jA,this.updateRanges=[],this.gpuType=rn,this.version=0,this._normalizationScale=t!==void 0?go(t):void 0}onUploadCallback(){}set needsUpdate(t){t===!0&&this.version++}setUsage(t){return this.usage=t,this}addUpdateRange(t,e){this.updateRanges.push({start:t,count:e})}clearUpdateRanges(){this.updateRanges.length=0}copy(t){return this.name=t.name,this.array=new t.array.constructor(t.array),this.itemSize=t.itemSize,this.count=t.count,this.normalized=t.normalized,this.usage=t.usage,this.gpuType=t.gpuType,this._normalizationScale=t._normalizationScale,this}copyAt(t,e,n){t*=this.itemSize,n*=e.itemSize;for(let s=0,r=this.itemSize;s<r;s++)this.array[t+s]=e.array[n+s];return this}copyArray(t){return this.array.set(t),this}applyMatrix3(t){if(this.itemSize===2)for(let e=0,n=this.count;e<n;e++)Cs.fromBufferAttribute(this,e),Cs.applyMatrix3(t),this.setXY(e,Cs.x,Cs.y);else if(this.itemSize===3)for(let e=0,n=this.count;e<n;e++)Ae.fromBufferAttribute(this,e),Ae.applyMatrix3(t),this.setXYZ(e,Ae.x,Ae.y,Ae.z);return this}applyMatrix4(t){for(let e=0,n=this.count;e<n;e++)Ae.fromBufferAttribute(this,e),Ae.applyMatrix4(t),this.setXYZ(e,Ae.x,Ae.y,Ae.z);return this}applyNormalMatrix(t){for(let e=0,n=this.count;e<n;e++)Ae.fromBufferAttribute(this,e),Ae.applyNormalMatrix(t),this.setXYZ(e,Ae.x,Ae.y,Ae.z);return this}transformDirection(t){for(let e=0,n=this.count;e<n;e++)Ae.fromBufferAttribute(this,e),Ae.transformDirection(t),this.setXYZ(e,Ae.x,Ae.y,Ae.z);return this}set(t,e=0){return this.array.set(t,e),this}getComponent(t,e){let n=this.array[t*this.itemSize+e];return this.normalized&&(n=this._denormalize(n)),n}setComponent(t,e,n){return this.normalized&&(n=this._normalize(n)),this.array[t*this.itemSize+e]=n,this}getX(t){let e=this.array[t*this.itemSize];return this.normalized&&(e=this._denormalize(e)),e}setX(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize]=e,this}getY(t){let e=this.array[t*this.itemSize+1];return this.normalized&&(e=this._denormalize(e)),e}setY(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+1]=e,this}getZ(t){let e=this.array[t*this.itemSize+2];return this.normalized&&(e=this._denormalize(e)),e}setZ(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+2]=e,this}getW(t){let e=this.array[t*this.itemSize+3];return this.normalized&&(e=this._denormalize(e)),e}setW(t,e){return this.normalized&&(e=this._normalize(e)),this.array[t*this.itemSize+3]=e,this}setXY(t,e,n){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n)),this.array[t+0]=e,this.array[t+1]=n,this}setXYZ(t,e,n,s){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n),s=this._normalize(s)),this.array[t+0]=e,this.array[t+1]=n,this.array[t+2]=s,this}setXYZW(t,e,n,s,r){return t*=this.itemSize,this.normalized&&(e=this._normalize(e),n=this._normalize(n),s=this._normalize(s),r=this._normalize(r)),this.array[t+0]=e,this.array[t+1]=n,this.array[t+2]=s,this.array[t+3]=r,this}onUpload(t){return this.onUploadCallback=t,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){let t={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return t.name=this.name,t.usage=this.usage,t.gpuType=this.gpuType,t}dispose(){this.dispatchEvent({type:"dispose"})}_denormalize(t){let e=this._normalizationScale;return e!==void 0?Math.max(t/e,-1):ac(t,this.array)}_normalize(t){let e=this._normalizationScale;return e!==void 0?Math.round(t*e):oc(t,this.array)}};var $i=class extends Ze{constructor(t,e,n){super(new Uint16Array(t),e,n)}};var ts=class extends Ze{constructor(t,e,n){super(new Uint32Array(t),e,n)}};var qe=class extends Ze{constructor(t,e,n){super(new Float32Array(t),e,n)}},yc=new kn,Wi=new G,La=new G,hn=class{constructor(t=new G,e=-1){this.isSphere=!0,this.center=t,this.radius=e}set(t,e){return this.center.copy(t),this.radius=e,this}setFromPoints(t,e){let n=this.center;e!==void 0?n.copy(e):yc.setFromPoints(t).getCenter(n);let s=0;for(let r=0,a=t.length;r<a;r++)s=Math.max(s,n.distanceToSquared(t[r]));return this.radius=Math.sqrt(s),this}copy(t){return this.center.copy(t.center),this.radius=t.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(t){return t.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(t){return t.distanceTo(this.center)-this.radius}intersectsSphere(t){let e=this.radius+t.radius;return t.center.distanceToSquared(this.center)<=e*e}intersectsBox(t){return t.intersectsSphere(this)}intersectsPlane(t){return Math.abs(t.distanceToPoint(this.center))<=this.radius}clampPoint(t,e){let n=this.center.distanceToSquared(t);return e.copy(t),n>this.radius*this.radius&&(e.sub(this.center).normalize(),e.multiplyScalar(this.radius).add(this.center)),e}getBoundingBox(t){return this.isEmpty()?(t.makeEmpty(),t):(t.set(this.center,this.center),t.expandByScalar(this.radius),t)}applyMatrix4(t){return this.center.applyMatrix4(t),this.radius=this.radius*t.getMaxScaleOnAxis(),this}translate(t){return this.center.add(t),this}expandByPoint(t){if(this.isEmpty())return this.center.copy(t),this.radius=0,this;Wi.subVectors(t,this.center);let e=Wi.lengthSq();if(e>this.radius*this.radius){let n=Math.sqrt(e),s=(n-this.radius)*.5;this.center.addScaledVector(Wi,s/n),this.radius+=s}return this}union(t){return t.isEmpty()?this:this.isEmpty()?(this.copy(t),this):(this.center.equals(t.center)===!0?this.radius=Math.max(this.radius,t.radius):(La.subVectors(t.center,this.center).setLength(t.radius),this.expandByPoint(Wi.copy(t.center).add(La)),this.expandByPoint(Wi.copy(t.center).sub(La))),this)}equals(t){return t.center.equals(this.center)&&t.radius===this.radius}clone(){return new this.constructor().copy(this)}toJSON(){return{radius:this.radius,center:this.center.toArray()}}fromJSON(t){return this.radius=t.radius,this.center.fromArray(t.center),this}},Sc=0,He=new re,Da=new Je,xi=new G,Pe=new kn,Hi=new kn,ge=new G,un=class i extends ln{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:Sc++}),this.uuid=ms(),this.name="",this.type="BufferGeometry",this.index=null,this.indirect=null,this.indirectOffset=0,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={},this._transformed=!1}getIndex(){return this.index}setIndex(t){return Array.isArray(t)?this.index=new(ic(t)?ts:$i)(t,1):this.index=t,this}setIndirect(t,e=0){return this.indirect=t,this.indirectOffset=e,this}getIndirect(){return this.indirect}getAttribute(t){return this.attributes[t]}setAttribute(t,e){return this.attributes[t]=e,this}deleteAttribute(t){return delete this.attributes[t],this}hasAttribute(t){return this.attributes[t]!==void 0}addGroup(t,e,n=0){this.groups.push({start:t,count:e,materialIndex:n})}clearGroups(){this.groups=[]}setDrawRange(t,e){this.drawRange.start=t,this.drawRange.count=e}applyMatrix4(t){let e=this.attributes.position;e!==void 0&&(e.applyMatrix4(t),e.needsUpdate=!0);let n=this.attributes.normal;if(n!==void 0){let r=new Ct().getNormalMatrix(t);n.applyNormalMatrix(r),n.needsUpdate=!0}let s=this.attributes.tangent;return s!==void 0&&(s.transformDirection(t),s.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this._transformed=!0,this}applyQuaternion(t){return He.makeRotationFromQuaternion(t),this.applyMatrix4(He),this}rotateX(t){return He.makeRotationX(t),this.applyMatrix4(He),this}rotateY(t){return He.makeRotationY(t),this.applyMatrix4(He),this}rotateZ(t){return He.makeRotationZ(t),this.applyMatrix4(He),this}translate(t,e,n){return He.makeTranslation(t,e,n),this.applyMatrix4(He),this}scale(t,e,n){return He.makeScale(t,e,n),this.applyMatrix4(He),this}lookAt(t){return Da.lookAt(t),Da.updateMatrix(),this.applyMatrix4(Da.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(xi).negate(),this.translate(xi.x,xi.y,xi.z),this}setFromPoints(t){let e=this.getAttribute("position");if(e===void 0){let n=[];for(let s=0,r=t.length;s<r;s++){let a=t[s];n.push(a.x,a.y,a.z||0)}this.setAttribute("position",new qe(n,3))}else{let n=Math.min(t.length,e.count);for(let s=0;s<n;s++){let r=t[s];e.setXYZ(s,r.x,r.y,r.z||0)}t.length>e.count&&Rt("BufferGeometry: Buffer size too small for points data. Use .dispose() and create a new geometry."),e.needsUpdate=!0}return this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new kn);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){It("BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box.",this),this.boundingBox.set(new G(-1/0,-1/0,-1/0),new G(1/0,1/0,1/0));return}if(t!==void 0){if(this.boundingBox.setFromBufferAttribute(t),e)for(let n=0,s=e.length;n<s;n++){let r=e[n];Pe.setFromBufferAttribute(r),this.morphTargetsRelative?(ge.addVectors(this.boundingBox.min,Pe.min),this.boundingBox.expandByPoint(ge),ge.addVectors(this.boundingBox.max,Pe.max),this.boundingBox.expandByPoint(ge)):(this.boundingBox.expandByPoint(Pe.min),this.boundingBox.expandByPoint(Pe.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&It('BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.',this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new hn);let t=this.attributes.position,e=this.morphAttributes.position;if(t&&t.isGLBufferAttribute){It("BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere.",this),this.boundingSphere.set(new G,1/0);return}if(t){let n=this.boundingSphere.center;if(Pe.setFromBufferAttribute(t),e)for(let r=0,a=e.length;r<a;r++){let o=e[r];Hi.setFromBufferAttribute(o),this.morphTargetsRelative?(ge.addVectors(Pe.min,Hi.min),Pe.expandByPoint(ge),ge.addVectors(Pe.max,Hi.max),Pe.expandByPoint(ge)):(Pe.expandByPoint(Hi.min),Pe.expandByPoint(Hi.max))}Pe.getCenter(n);let s=0;for(let r=0,a=t.count;r<a;r++)ge.fromBufferAttribute(t,r),s=Math.max(s,n.distanceToSquared(ge));if(e)for(let r=0,a=e.length;r<a;r++){let o=e[r],A=this.morphTargetsRelative;for(let l=0,h=o.count;l<h;l++)ge.fromBufferAttribute(o,l),A&&(xi.fromBufferAttribute(t,l),ge.add(xi)),s=Math.max(s,n.distanceToSquared(ge))}this.boundingSphere.radius=Math.sqrt(s),isNaN(this.boundingSphere.radius)&&It('BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.',this)}}computeTangents(){let t=this.index,e=this.attributes;if(t===null||e.position===void 0||e.normal===void 0||e.uv===void 0){It("BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)");return}let n=e.position,s=e.normal,r=e.uv,a=this.getAttribute("tangent");(a===void 0||a.count!==n.count)&&(a=new Ze(new Float32Array(4*n.count),4),this.setAttribute("tangent",a));let o=[],A=[],l=new Uint8Array(n.count);for(let O=0;O<n.count;O++)o[O]=new G,A[O]=new G;let h=new G,p=new G,c=new G,f=new Ht,g=new Ht,v=new Ht,d=new G,u=new G;function S(O,R,U){l[O]=l[R]=l[U]=1,h.fromBufferAttribute(n,O),p.fromBufferAttribute(n,R),c.fromBufferAttribute(n,U),f.fromBufferAttribute(r,O),g.fromBufferAttribute(r,R),v.fromBufferAttribute(r,U),p.sub(h),c.sub(h),g.sub(f),v.sub(f);let B=1/(g.x*v.y-v.x*g.y);isFinite(B)&&(d.copy(p).multiplyScalar(v.y).addScaledVector(c,-g.y).multiplyScalar(B),u.copy(c).multiplyScalar(g.x).addScaledVector(p,-v.x).multiplyScalar(B),o[O].add(d),o[R].add(d),o[U].add(d),A[O].add(u),A[R].add(u),A[U].add(u))}let I=this.groups;I.length===0&&(I=[{start:0,count:t.count}]);for(let O=0,R=I.length;O<R;++O){let U=I[O],B=U.start,V=U.count;for(let C=B,W=B+V;C<W;C+=3)S(t.getX(C+0),t.getX(C+1),t.getX(C+2))}let b=new G,T=new G,E=new G,m=new G;function _(O){E.fromBufferAttribute(s,O),m.copy(E);let R=o[O];b.copy(R),b.sub(E.multiplyScalar(E.dot(R))).normalize(),T.crossVectors(m,R);let B=T.dot(A[O])<0?-1:1;a.setXYZW(O,b.x,b.y,b.z,B)}for(let O=0,R=n.count;O<R;++O)l[O]&&_(O);this._transformed=!0}computeVertexNormals(){let t=this.index,e=this.getAttribute("position");if(e!==void 0){let n=this.getAttribute("normal");if(n===void 0||n.count!==e.count)n=new Ze(new Float32Array(e.count*3),3),this.setAttribute("normal",n);else for(let c=0,f=n.count;c<f;c++)n.setXYZ(c,0,0,0);let s=new G,r=new G,a=new G,o=new G,A=new G,l=new G,h=new G,p=new G;if(t)for(let c=0,f=t.count;c<f;c+=3){let g=t.getX(c+0),v=t.getX(c+1),d=t.getX(c+2);s.fromBufferAttribute(e,g),r.fromBufferAttribute(e,v),a.fromBufferAttribute(e,d),h.subVectors(a,r),p.subVectors(s,r),h.cross(p),o.fromBufferAttribute(n,g),A.fromBufferAttribute(n,v),l.fromBufferAttribute(n,d),o.add(h),A.add(h),l.add(h),n.setXYZ(g,o.x,o.y,o.z),n.setXYZ(v,A.x,A.y,A.z),n.setXYZ(d,l.x,l.y,l.z)}else for(let c=0,f=e.count;c<f;c+=3)s.fromBufferAttribute(e,c+0),r.fromBufferAttribute(e,c+1),a.fromBufferAttribute(e,c+2),h.subVectors(a,r),p.subVectors(s,r),h.cross(p),n.setXYZ(c+0,h.x,h.y,h.z),n.setXYZ(c+1,h.x,h.y,h.z),n.setXYZ(c+2,h.x,h.y,h.z);this.normalizeNormals(),n.needsUpdate=!0}}normalizeNormals(){let t=this.attributes.normal;for(let e=0,n=t.count;e<n;e++)ge.fromBufferAttribute(t,e),ge.normalize(),t.setXYZ(e,ge.x,ge.y,ge.z)}toNonIndexed(){function t(o,A){let l=o.array,h=o.itemSize,p=o.normalized,c=new l.constructor(A.length*h),f=0,g=0;for(let v=0,d=A.length;v<d;v++){o.isInterleavedBufferAttribute?f=A[v]*o.data.stride+o.offset:f=A[v]*h;for(let u=0;u<h;u++)c[g++]=l[f++]}return new Ze(c,h,p)}if(this.index===null)return Rt("BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed."),this;let e=new i,n=this.index.array,s=this.attributes;for(let o in s){let A=s[o],l=t(A,n);e.setAttribute(o,l)}let r=this.morphAttributes;for(let o in r){let A=[],l=r[o];for(let h=0,p=l.length;h<p;h++){let c=l[h],f=t(c,n);A.push(f)}e.morphAttributes[o]=A}e.morphTargetsRelative=this.morphTargetsRelative;let a=this.groups;for(let o=0,A=a.length;o<A;o++){let l=a[o];e.addGroup(l.start,l.count,l.materialIndex)}return e}toJSON(){let t={metadata:{version:4.7,type:"BufferGeometry",generator:"BufferGeometry.toJSON"}};if(t.uuid=this.uuid,t.type=this.parameters!==void 0&&this._transformed===!0?"BufferGeometry":this.type,t.name=this.name,Object.keys(this.userData).length>0&&(t.userData=this.userData),this.parameters!==void 0&&this._transformed!==!0){let A=this.parameters;for(let l in A)A[l]!==void 0&&(t[l]=A[l]);return t}t.data={attributes:{}};let e=this.index;e!==null&&(t.data.index={type:e.array.constructor.name,array:Array.prototype.slice.call(e.array)});let n=this.attributes;for(let A in n){let l=n[A];t.data.attributes[A]=l.toJSON(t.data)}let s={},r=!1;for(let A in this.morphAttributes){let l=this.morphAttributes[A],h=[];for(let p=0,c=l.length;p<c;p++){let f=l[p];h.push(f.toJSON(t.data))}h.length>0&&(s[A]=h,r=!0)}r&&(t.data.morphAttributes=s,t.data.morphTargetsRelative=this.morphTargetsRelative);let a=this.groups;a.length>0&&(t.data.groups=JSON.parse(JSON.stringify(a)));let o=this.boundingSphere;return o!==null&&(t.data.boundingSphere=o.toJSON()),t}clone(){return new this.constructor().copy(this)}copy(t){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;let e={};this.name=t.name;let n=t.index;n!==null&&this.setIndex(n.clone());let s=t.attributes;for(let l in s){let h=s[l];this.setAttribute(l,h.clone(e))}let r=t.morphAttributes;for(let l in r){let h=[],p=r[l];for(let c=0,f=p.length;c<f;c++)h.push(p[c].clone(e));this.morphAttributes[l]=h}this.morphTargetsRelative=t.morphTargetsRelative;let a=t.groups;for(let l=0,h=a.length;l<h;l++){let p=a[l];this.addGroup(p.start,p.count,p.materialIndex)}let o=t.boundingBox;o!==null&&(this.boundingBox=o.clone());let A=t.boundingSphere;return A!==null&&(this.boundingSphere=A.clone()),this.drawRange.start=t.drawRange.start,this.drawRange.count=t.drawRange.count,this.userData=t.userData,this._transformed=t._transformed,this}dispose(){this.dispatchEvent({type:"dispose"})}};var Pa=new G,vc=new G,Mc=new Ct,en=class{constructor(t=new G(1,0,0),e=0){this.isPlane=!0,this.normal=t,this.constant=e}set(t,e){return this.normal.copy(t),this.constant=e,this}setComponents(t,e,n,s){return this.normal.set(t,e,n),this.constant=s,this}setFromNormalAndCoplanarPoint(t,e){return this.normal.copy(t),this.constant=-e.dot(this.normal),this}setFromCoplanarPoints(t,e,n){let s=Pa.subVectors(n,e).cross(vc.subVectors(t,e)).normalize();return this.setFromNormalAndCoplanarPoint(s,t),this}copy(t){return this.normal.copy(t.normal),this.constant=t.constant,this}normalize(){let t=1/this.normal.length();return this.normal.multiplyScalar(t),this.constant*=t,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(t){return this.normal.dot(t)+this.constant}distanceToSphere(t){return this.distanceToPoint(t.center)-t.radius}projectPoint(t,e){return e.copy(t).addScaledVector(this.normal,-this.distanceToPoint(t))}intersectLine(t,e,n=!0){let s=t.delta(Pa),r=this.normal.dot(s);if(r===0)return this.distanceToPoint(t.start)===0?e.copy(t.start):null;let a=-(t.start.dot(this.normal)+this.constant)/r;return n===!0&&(a<0||a>1)?null:e.copy(t.start).addScaledVector(s,a)}intersectsLine(t){let e=this.distanceToPoint(t.start),n=this.distanceToPoint(t.end);return e<0&&n>0||n<0&&e>0}intersectsBox(t){return t.intersectsPlane(this)}intersectsSphere(t){return t.intersectsPlane(this)}coplanarPoint(t){return t.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(t,e){let n=e||Mc.getNormalMatrix(t),s=this.coplanarPoint(Pa).applyMatrix4(t),r=this.normal.applyMatrix3(n).normalize();return this.constant=-s.dot(r),this}translate(t){return this.constant-=t.dot(this.normal),this}equals(t){return t.normal.equals(this.normal)&&t.constant===this.constant}clone(){return new this.constructor().copy(this)}toJSON(){return{normal:this.normal.toArray(),constant:this.constant}}fromJSON(t){return this.normal.fromArray(t.normal),this.constant=t.constant,this}},_c=0,Vn=class extends ln{constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:_c++}),this.uuid=ms(),this.name="",this.type="Material",this.blending=Fi,this.side=Xn,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=Ja,this.blendDst=Ka,this.blendEquation=ri,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new Ot(0,0,0),this.blendAlpha=0,this.depthFunc=_i,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=XA,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=Ys,this.stencilZFail=Ys,this.stencilZPass=Ys,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.allowOverride=!0,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(t){this._alphaTest>0!=t>0&&this.version++,this._alphaTest=t}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(t){if(t!==void 0)for(let e in t){let n=t[e];if(n===void 0){Rt(`Material: parameter '${e}' has value of undefined.`);continue}let s=this[e];if(s===void 0){Rt(`Material: '${e}' is not a property of THREE.${this.type}.`);continue}s&&s.isColor?s.set(n):s&&s.isVector2&&n&&n.isVector2||s&&s.isEuler&&n&&n.isEuler||s&&s.isVector3&&n&&n.isVector3?s.copy(n):this[e]=n}}toJSON(t){let e=t===void 0||typeof t=="string";e&&(t={textures:{},images:{}});let n={metadata:{version:4.7,type:"Material",generator:"Material.toJSON"}};n.uuid=this.uuid,n.type=this.type,n.blending=this.blending,n.side=this.side,n.shadowSide=this.shadowSide,n.vertexColors=this.vertexColors,n.opacity=this.opacity,n.transparent=this.transparent,n.blendSrc=this.blendSrc,n.blendDst=this.blendDst,n.blendEquation=this.blendEquation,n.blendSrcAlpha=this.blendSrcAlpha,n.blendDstAlpha=this.blendDstAlpha,n.blendEquationAlpha=this.blendEquationAlpha,n.blendColor=this.blendColor.getHex(),n.blendAlpha=this.blendAlpha,n.depthFunc=this.depthFunc,n.depthTest=this.depthTest,n.depthWrite=this.depthWrite,n.colorWrite=this.colorWrite,n.clipIntersection=this.clipIntersection,n.clipShadows=this.clipShadows,n.stencilWriteMask=this.stencilWriteMask,n.stencilFunc=this.stencilFunc,n.stencilRef=this.stencilRef,n.stencilFuncMask=this.stencilFuncMask,n.stencilFail=this.stencilFail,n.stencilZFail=this.stencilZFail,n.stencilZPass=this.stencilZPass,n.stencilWrite=this.stencilWrite,n.polygonOffset=this.polygonOffset,n.polygonOffsetFactor=this.polygonOffsetFactor,n.polygonOffsetUnits=this.polygonOffsetUnits,n.dithering=this.dithering,n.alphaTest=this.alphaTest,n.alphaHash=this.alphaHash,n.alphaToCoverage=this.alphaToCoverage,n.premultipliedAlpha=this.premultipliedAlpha,n.forceSinglePass=this.forceSinglePass,n.allowOverride=this.allowOverride,n.visible=this.visible,n.toneMapped=this.toneMapped,n.name=this.name,this.color&&this.color.isColor&&(n.color=this.color.getHex()),this.roughness!==void 0&&(n.roughness=this.roughness),this.metalness!==void 0&&(n.metalness=this.metalness),this.sheen!==void 0&&(n.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(n.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(n.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(n.emissive=this.emissive.getHex()),this.emissiveIntensity!==void 0&&(n.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(n.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(n.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(n.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(n.shininess=this.shininess),this.clearcoat!==void 0&&(n.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(n.clearcoatRoughness=this.clearcoatRoughness),this.diffuseRoughness!==void 0&&(n.diffuseRoughness=this.diffuseRoughness),this.diffuseRoughnessMap&&this.diffuseRoughnessMap.isTexture&&(n.diffuseRoughnessMap=this.diffuseRoughnessMap.toJSON(t).uuid),this.clearcoatMap&&this.clearcoatMap.isTexture&&(n.clearcoatMap=this.clearcoatMap.toJSON(t).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(n.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(t).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(n.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(t).uuid,n.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.sheenColorMap&&this.sheenColorMap.isTexture&&(n.sheenColorMap=this.sheenColorMap.toJSON(t).uuid),this.sheenRoughnessMap&&this.sheenRoughnessMap.isTexture&&(n.sheenRoughnessMap=this.sheenRoughnessMap.toJSON(t).uuid),this.dispersion!==void 0&&(n.dispersion=this.dispersion),this.retroreflectivity!==void 0&&(n.retroreflectivity=this.retroreflectivity),this.iridescence!==void 0&&(n.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(n.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessMinimum!==void 0&&(n.iridescenceThicknessMinimum=this.iridescenceThicknessMinimum),this.iridescenceThicknessMaximum!==void 0&&(n.iridescenceThicknessMaximum=this.iridescenceThicknessMaximum),this.iridescenceMap&&this.iridescenceMap.isTexture&&(n.iridescenceMap=this.iridescenceMap.toJSON(t).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(n.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(t).uuid),this.anisotropy!==void 0&&(n.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(n.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(n.anisotropyMap=this.anisotropyMap.toJSON(t).uuid),this.map&&this.map.isTexture&&(n.map=this.map.toJSON(t).uuid),this.matcap&&this.matcap.isTexture&&(n.matcap=this.matcap.toJSON(t).uuid),this.alphaMap&&this.alphaMap.isTexture&&(n.alphaMap=this.alphaMap.toJSON(t).uuid),this.lightMap&&this.lightMap.isTexture&&(n.lightMap=this.lightMap.toJSON(t).uuid,n.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(n.aoMap=this.aoMap.toJSON(t).uuid,n.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(n.bumpMap=this.bumpMap.toJSON(t).uuid,n.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(n.normalMap=this.normalMap.toJSON(t).uuid,n.normalMapType=this.normalMapType,n.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(n.displacementMap=this.displacementMap.toJSON(t).uuid,n.displacementScale=this.displacementScale,n.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(n.roughnessMap=this.roughnessMap.toJSON(t).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(n.metalnessMap=this.metalnessMap.toJSON(t).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(n.emissiveMap=this.emissiveMap.toJSON(t).uuid),this.specularMap&&this.specularMap.isTexture&&(n.specularMap=this.specularMap.toJSON(t).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(n.specularIntensityMap=this.specularIntensityMap.toJSON(t).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(n.specularColorMap=this.specularColorMap.toJSON(t).uuid),this.envMap&&this.envMap.isTexture&&(n.envMap=this.envMap.toJSON(t).uuid,this.combine!==void 0&&(n.combine=this.combine)),this.envMapRotation!==void 0&&(n.envMapRotation=this.envMapRotation.toArray()),this.envMapIntensity!==void 0&&(n.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(n.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(n.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(n.gradientMap=this.gradientMap.toJSON(t).uuid),this.transmission!==void 0&&(n.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(n.transmissionMap=this.transmissionMap.toJSON(t).uuid),this.thickness!==void 0&&(n.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(n.thicknessMap=this.thicknessMap.toJSON(t).uuid),this.attenuationDistance!==void 0&&(n.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(n.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(n.size=this.size),this.sizeAttenuation!==void 0&&(n.sizeAttenuation=this.sizeAttenuation),Array.isArray(this.clippingPlanes)&&this.clippingPlanes.length>0&&(n.clippingPlanes=this.clippingPlanes.map(r=>r.toJSON())),this.rotation!==void 0&&(n.rotation=this.rotation),this.depthPacking!==void 0&&(n.depthPacking=this.depthPacking),this.linewidth!==void 0&&(n.linewidth=this.linewidth),this.linecap!==void 0&&(n.linecap=this.linecap),this.linejoin!==void 0&&(n.linejoin=this.linejoin),this.dashSize!==void 0&&(n.dashSize=this.dashSize),this.gapSize!==void 0&&(n.gapSize=this.gapSize),this.scale!==void 0&&(n.scale=this.scale),this.wireframe!==void 0&&(n.wireframe=this.wireframe),this.wireframeLinewidth!==void 0&&(n.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!==void 0&&(n.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!==void 0&&(n.wireframeLinejoin=this.wireframeLinejoin),this.flatShading!==void 0&&(n.flatShading=this.flatShading),this.fog!==void 0&&(n.fog=this.fog),Object.keys(this.userData).length>0&&(n.userData=this.userData);function s(r){let a=[];for(let o in r){let A=r[o];delete A.metadata,a.push(A)}return a}if(e){let r=s(t.textures),a=s(t.images);r.length>0&&(n.textures=r),a.length>0&&(n.images=a)}return n}fromJSON(t,e){if(t.uuid!==void 0&&(this.uuid=t.uuid),t.name!==void 0&&(this.name=t.name),t.color!==void 0&&this.color!==void 0&&this.color.setHex(t.color),t.roughness!==void 0&&(this.roughness=t.roughness),t.metalness!==void 0&&(this.metalness=t.metalness),t.sheen!==void 0&&(this.sheen=t.sheen),t.sheenColor!==void 0&&(this.sheenColor=new Ot().setHex(t.sheenColor)),t.sheenRoughness!==void 0&&(this.sheenRoughness=t.sheenRoughness),t.emissive!==void 0&&this.emissive!==void 0&&this.emissive.setHex(t.emissive),t.specular!==void 0&&this.specular!==void 0&&this.specular.setHex(t.specular),t.specularIntensity!==void 0&&(this.specularIntensity=t.specularIntensity),t.specularColor!==void 0&&this.specularColor!==void 0&&this.specularColor.setHex(t.specularColor),t.shininess!==void 0&&(this.shininess=t.shininess),t.clearcoat!==void 0&&(this.clearcoat=t.clearcoat),t.clearcoatRoughness!==void 0&&(this.clearcoatRoughness=t.clearcoatRoughness),t.diffuseRoughness!==void 0&&(this.diffuseRoughness=t.diffuseRoughness),t.dispersion!==void 0&&(this.dispersion=t.dispersion),t.retroreflectivity!==void 0&&(this.retroreflectivity=t.retroreflectivity),t.iridescence!==void 0&&(this.iridescence=t.iridescence),t.iridescenceIOR!==void 0&&(this.iridescenceIOR=t.iridescenceIOR),t.iridescenceThicknessMinimum!==void 0&&(this.iridescenceThicknessMinimum=t.iridescenceThicknessMinimum),t.iridescenceThicknessMaximum!==void 0&&(this.iridescenceThicknessMaximum=t.iridescenceThicknessMaximum),t.iridescenceThicknessRange!==void 0&&(this.iridescenceThicknessMinimum=t.iridescenceThicknessRange[0],this.iridescenceThicknessMaximum=t.iridescenceThicknessRange[1]),t.transmission!==void 0&&(this.transmission=t.transmission),t.thickness!==void 0&&(this.thickness=t.thickness),t.attenuationDistance!==void 0&&(this.attenuationDistance=t.attenuationDistance),t.attenuationColor!==void 0&&this.attenuationColor!==void 0&&this.attenuationColor.setHex(t.attenuationColor),t.anisotropy!==void 0&&(this.anisotropy=t.anisotropy),t.anisotropyRotation!==void 0&&(this.anisotropyRotation=t.anisotropyRotation),t.fog!==void 0&&(this.fog=t.fog),t.flatShading!==void 0&&(this.flatShading=t.flatShading),t.blending!==void 0&&(this.blending=t.blending),t.combine!==void 0&&(this.combine=t.combine),t.side!==void 0&&(this.side=t.side),t.shadowSide!==void 0&&(this.shadowSide=t.shadowSide),t.opacity!==void 0&&(this.opacity=t.opacity),t.transparent!==void 0&&(this.transparent=t.transparent),t.alphaTest!==void 0&&(this.alphaTest=t.alphaTest),t.alphaHash!==void 0&&(this.alphaHash=t.alphaHash),t.depthFunc!==void 0&&(this.depthFunc=t.depthFunc),t.depthTest!==void 0&&(this.depthTest=t.depthTest),t.depthWrite!==void 0&&(this.depthWrite=t.depthWrite),t.colorWrite!==void 0&&(this.colorWrite=t.colorWrite),t.clippingPlanes!==void 0&&(this.clippingPlanes=t.clippingPlanes.map(n=>new en().fromJSON(n))),t.clipIntersection!==void 0&&(this.clipIntersection=t.clipIntersection),t.clipShadows!==void 0&&(this.clipShadows=t.clipShadows),t.depthPacking!==void 0&&(this.depthPacking=t.depthPacking),t.blendSrc!==void 0&&(this.blendSrc=t.blendSrc),t.blendDst!==void 0&&(this.blendDst=t.blendDst),t.blendEquation!==void 0&&(this.blendEquation=t.blendEquation),t.blendSrcAlpha!==void 0&&(this.blendSrcAlpha=t.blendSrcAlpha),t.blendDstAlpha!==void 0&&(this.blendDstAlpha=t.blendDstAlpha),t.blendEquationAlpha!==void 0&&(this.blendEquationAlpha=t.blendEquationAlpha),t.blendColor!==void 0&&this.blendColor!==void 0&&this.blendColor.setHex(t.blendColor),t.blendAlpha!==void 0&&(this.blendAlpha=t.blendAlpha),t.stencilWriteMask!==void 0&&(this.stencilWriteMask=t.stencilWriteMask),t.stencilFunc!==void 0&&(this.stencilFunc=t.stencilFunc),t.stencilRef!==void 0&&(this.stencilRef=t.stencilRef),t.stencilFuncMask!==void 0&&(this.stencilFuncMask=t.stencilFuncMask),t.stencilFail!==void 0&&(this.stencilFail=t.stencilFail),t.stencilZFail!==void 0&&(this.stencilZFail=t.stencilZFail),t.stencilZPass!==void 0&&(this.stencilZPass=t.stencilZPass),t.stencilWrite!==void 0&&(this.stencilWrite=t.stencilWrite),t.wireframe!==void 0&&(this.wireframe=t.wireframe),t.wireframeLinewidth!==void 0&&(this.wireframeLinewidth=t.wireframeLinewidth),t.wireframeLinecap!==void 0&&(this.wireframeLinecap=t.wireframeLinecap),t.wireframeLinejoin!==void 0&&(this.wireframeLinejoin=t.wireframeLinejoin),t.rotation!==void 0&&(this.rotation=t.rotation),t.linewidth!==void 0&&(this.linewidth=t.linewidth),t.linecap!==void 0&&(this.linecap=t.linecap),t.linejoin!==void 0&&(this.linejoin=t.linejoin),t.dashSize!==void 0&&(this.dashSize=t.dashSize),t.gapSize!==void 0&&(this.gapSize=t.gapSize),t.scale!==void 0&&(this.scale=t.scale),t.polygonOffset!==void 0&&(this.polygonOffset=t.polygonOffset),t.polygonOffsetFactor!==void 0&&(this.polygonOffsetFactor=t.polygonOffsetFactor),t.polygonOffsetUnits!==void 0&&(this.polygonOffsetUnits=t.polygonOffsetUnits),t.dithering!==void 0&&(this.dithering=t.dithering),t.alphaToCoverage!==void 0&&(this.alphaToCoverage=t.alphaToCoverage),t.premultipliedAlpha!==void 0&&(this.premultipliedAlpha=t.premultipliedAlpha),t.forceSinglePass!==void 0&&(this.forceSinglePass=t.forceSinglePass),t.allowOverride!==void 0&&(this.allowOverride=t.allowOverride),t.visible!==void 0&&(this.visible=t.visible),t.toneMapped!==void 0&&(this.toneMapped=t.toneMapped),t.userData!==void 0&&(this.userData=t.userData),t.vertexColors!==void 0&&(typeof t.vertexColors=="number"?this.vertexColors=t.vertexColors>0:this.vertexColors=t.vertexColors),t.size!==void 0&&(this.size=t.size),t.sizeAttenuation!==void 0&&(this.sizeAttenuation=t.sizeAttenuation),t.map!==void 0&&(this.map=e[t.map]||null),t.matcap!==void 0&&(this.matcap=e[t.matcap]||null),t.alphaMap!==void 0&&(this.alphaMap=e[t.alphaMap]||null),t.bumpMap!==void 0&&(this.bumpMap=e[t.bumpMap]||null),t.bumpScale!==void 0&&(this.bumpScale=t.bumpScale),t.normalMap!==void 0&&(this.normalMap=e[t.normalMap]||null),t.normalMapType!==void 0&&(this.normalMapType=t.normalMapType),t.normalScale!==void 0){let n=t.normalScale;Array.isArray(n)===!1&&(n=[n,n]),this.normalScale=new Ht().fromArray(n)}return t.displacementMap!==void 0&&(this.displacementMap=e[t.displacementMap]||null),t.displacementScale!==void 0&&(this.displacementScale=t.displacementScale),t.displacementBias!==void 0&&(this.displacementBias=t.displacementBias),t.roughnessMap!==void 0&&(this.roughnessMap=e[t.roughnessMap]||null),t.metalnessMap!==void 0&&(this.metalnessMap=e[t.metalnessMap]||null),t.emissiveMap!==void 0&&(this.emissiveMap=e[t.emissiveMap]||null),t.emissiveIntensity!==void 0&&(this.emissiveIntensity=t.emissiveIntensity),t.specularMap!==void 0&&(this.specularMap=e[t.specularMap]||null),t.specularIntensityMap!==void 0&&(this.specularIntensityMap=e[t.specularIntensityMap]||null),t.specularColorMap!==void 0&&(this.specularColorMap=e[t.specularColorMap]||null),t.envMap!==void 0&&(this.envMap=e[t.envMap]||null),t.envMapRotation!==void 0&&this.envMapRotation.fromArray(t.envMapRotation),t.envMapIntensity!==void 0&&(this.envMapIntensity=t.envMapIntensity),t.reflectivity!==void 0&&(this.reflectivity=t.reflectivity),t.refractionRatio!==void 0&&(this.refractionRatio=t.refractionRatio),t.lightMap!==void 0&&(this.lightMap=e[t.lightMap]||null),t.lightMapIntensity!==void 0&&(this.lightMapIntensity=t.lightMapIntensity),t.aoMap!==void 0&&(this.aoMap=e[t.aoMap]||null),t.aoMapIntensity!==void 0&&(this.aoMapIntensity=t.aoMapIntensity),t.gradientMap!==void 0&&(this.gradientMap=e[t.gradientMap]||null),t.clearcoatMap!==void 0&&(this.clearcoatMap=e[t.clearcoatMap]||null),t.clearcoatRoughnessMap!==void 0&&(this.clearcoatRoughnessMap=e[t.clearcoatRoughnessMap]||null),t.clearcoatNormalMap!==void 0&&(this.clearcoatNormalMap=e[t.clearcoatNormalMap]||null),t.clearcoatNormalScale!==void 0&&(this.clearcoatNormalScale=new Ht().fromArray(t.clearcoatNormalScale)),t.diffuseRoughnessMap!==void 0&&(this.diffuseRoughnessMap=e[t.diffuseRoughnessMap]||null),t.iridescenceMap!==void 0&&(this.iridescenceMap=e[t.iridescenceMap]||null),t.iridescenceThicknessMap!==void 0&&(this.iridescenceThicknessMap=e[t.iridescenceThicknessMap]||null),t.transmissionMap!==void 0&&(this.transmissionMap=e[t.transmissionMap]||null),t.thicknessMap!==void 0&&(this.thicknessMap=e[t.thicknessMap]||null),t.anisotropyMap!==void 0&&(this.anisotropyMap=e[t.anisotropyMap]||null),t.sheenColorMap!==void 0&&(this.sheenColorMap=e[t.sheenColorMap]||null),t.sheenRoughnessMap!==void 0&&(this.sheenRoughnessMap=e[t.sheenRoughnessMap]||null),this}clone(){return new this.constructor().copy(this)}copy(t){this.name=t.name,this.blending=t.blending,this.side=t.side,this.vertexColors=t.vertexColors,this.opacity=t.opacity,this.transparent=t.transparent,this.blendSrc=t.blendSrc,this.blendDst=t.blendDst,this.blendEquation=t.blendEquation,this.blendSrcAlpha=t.blendSrcAlpha,this.blendDstAlpha=t.blendDstAlpha,this.blendEquationAlpha=t.blendEquationAlpha,this.blendColor.copy(t.blendColor),this.blendAlpha=t.blendAlpha,this.depthFunc=t.depthFunc,this.depthTest=t.depthTest,this.depthWrite=t.depthWrite,this.stencilWriteMask=t.stencilWriteMask,this.stencilFunc=t.stencilFunc,this.stencilRef=t.stencilRef,this.stencilFuncMask=t.stencilFuncMask,this.stencilFail=t.stencilFail,this.stencilZFail=t.stencilZFail,this.stencilZPass=t.stencilZPass,this.stencilWrite=t.stencilWrite;let e=t.clippingPlanes,n=null;if(e!==null){let s=e.length;n=new Array(s);for(let r=0;r!==s;++r)n[r]=e[r].clone()}return this.clippingPlanes=n,this.clipIntersection=t.clipIntersection,this.clipShadows=t.clipShadows,this.shadowSide=t.shadowSide,this.colorWrite=t.colorWrite,this.precision=t.precision,this.polygonOffset=t.polygonOffset,this.polygonOffsetFactor=t.polygonOffsetFactor,this.polygonOffsetUnits=t.polygonOffsetUnits,this.dithering=t.dithering,this.alphaTest=t.alphaTest,this.alphaHash=t.alphaHash,this.alphaToCoverage=t.alphaToCoverage,this.premultipliedAlpha=t.premultipliedAlpha,this.forceSinglePass=t.forceSinglePass,this.allowOverride=t.allowOverride,this.visible=t.visible,this.toneMapped=t.toneMapped,this.userData=JSON.parse(JSON.stringify(t.userData)),this}dispose(){this.dispatchEvent({type:"dispose"})}set needsUpdate(t){t===!0&&this.version++}};var bn=new G,Ba=new G,Us=new G,Fs=new G,rr=class{constructor(t=new G,e=new G(0,0,-1)){this.origin=t,this.direction=e}set(t,e){return this.origin.copy(t),this.direction.copy(e),this}copy(t){return this.origin.copy(t.origin),this.direction.copy(t.direction),this}at(t,e){return e.copy(this.origin).addScaledVector(this.direction,t)}lookAt(t){return this.direction.copy(t).sub(this.origin).normalize(),this}recast(t){return this.origin.copy(this.at(t,bn)),this}closestPointToPoint(t,e){e.subVectors(t,this.origin);let n=e.dot(this.direction);return n<0?e.copy(this.origin):e.copy(this.origin).addScaledVector(this.direction,n)}distanceToPoint(t){return Math.sqrt(this.distanceSqToPoint(t))}distanceSqToPoint(t){let e=bn.subVectors(t,this.origin).dot(this.direction);return e<0?this.origin.distanceToSquared(t):(bn.copy(this.origin).addScaledVector(this.direction,e),bn.distanceToSquared(t))}distanceSqToSegment(t,e,n,s){Ba.copy(t).add(e).multiplyScalar(.5),Us.copy(e).sub(t).normalize(),Fs.copy(this.origin).sub(Ba);let r=t.distanceTo(e)*.5,a=-this.direction.dot(Us),o=Fs.dot(this.direction),A=-Fs.dot(Us),l=Fs.lengthSq(),h=Math.abs(1-a*a),p,c,f,g;if(h>0)if(p=a*A-o,c=a*o-A,g=r*h,p>=0)if(c>=-g)if(c<=g){let v=1/h;p*=v,c*=v,f=p*(p+a*c+2*o)+c*(a*p+c+2*A)+l}else c=r,p=Math.max(0,-(a*c+o)),f=-p*p+c*(c+2*A)+l;else c=-r,p=Math.max(0,-(a*c+o)),f=-p*p+c*(c+2*A)+l;else c<=-g?(p=Math.max(0,-(-a*r+o)),c=p>0?-r:Math.min(Math.max(-r,-A),r),f=-p*p+c*(c+2*A)+l):c<=g?(p=0,c=Math.min(Math.max(-r,-A),r),f=c*(c+2*A)+l):(p=Math.max(0,-(a*r+o)),c=p>0?r:Math.min(Math.max(-r,-A),r),f=-p*p+c*(c+2*A)+l);else c=a>0?-r:r,p=Math.max(0,-(a*c+o)),f=-p*p+c*(c+2*A)+l;return n&&n.copy(this.origin).addScaledVector(this.direction,p),s&&s.copy(Ba).addScaledVector(Us,c),f}intersectSphere(t,e){if(t.radius<0)return null;bn.subVectors(t.center,this.origin);let n=bn.dot(this.direction),s=bn.dot(bn)-n*n,r=t.radius*t.radius;if(s>r)return null;let a=Math.sqrt(r-s),o=n-a,A=n+a;return A<0?null:o<0?this.at(A,e):this.at(o,e)}intersectsSphere(t){return t.radius<0?!1:this.distanceSqToPoint(t.center)<=t.radius*t.radius}distanceToPlane(t){let e=t.normal.dot(this.direction);if(e===0)return t.distanceToPoint(this.origin)===0?0:null;let n=-(this.origin.dot(t.normal)+t.constant)/e;return n>=0?n:null}intersectPlane(t,e){let n=this.distanceToPlane(t);return n===null?null:this.at(n,e)}intersectsPlane(t){let e=t.distanceToPoint(this.origin);return e===0||t.normal.dot(this.direction)*e<0}intersectBox(t,e){let n,s,r,a,o,A,l=1/this.direction.x,h=1/this.direction.y,p=1/this.direction.z,c=this.origin;return l>=0?(n=(t.min.x-c.x)*l,s=(t.max.x-c.x)*l):(n=(t.max.x-c.x)*l,s=(t.min.x-c.x)*l),h>=0?(r=(t.min.y-c.y)*h,a=(t.max.y-c.y)*h):(r=(t.max.y-c.y)*h,a=(t.min.y-c.y)*h),n>a||r>s||((r>n||isNaN(n))&&(n=r),(a<s||isNaN(s))&&(s=a),p>=0?(o=(t.min.z-c.z)*p,A=(t.max.z-c.z)*p):(o=(t.max.z-c.z)*p,A=(t.min.z-c.z)*p),n>A||o>s)||((o>n||n!==n)&&(n=o),(A<s||s!==s)&&(s=A),s<0)?null:this.at(n>=0?n:s,e)}intersectsBox(t){return this.intersectBox(t,bn)!==null}intersectTriangle(t,e,n,s,r){let a=this.origin,o=this.direction,A=o.x,l=o.y,h=o.z,p=t.x-a.x,c=t.y-a.y,f=t.z-a.z,g=e.x-a.x,v=e.y-a.y,d=e.z-a.z,u=n.x-a.x,S=n.y-a.y,I=n.z-a.z,b=Math.abs(A),T=Math.abs(l),E=Math.abs(h),m,_,O,R,U,B,V,C,W,K,z,et;if(b>=T&&b>=E?(O=A,B=p,W=g,et=u,A>=0?(m=l,_=h,R=c,U=f,V=v,C=d,K=S,z=I):(m=h,_=l,R=f,U=c,V=d,C=v,K=I,z=S)):T>=E?(O=l,B=c,W=v,et=S,l>=0?(m=h,_=A,R=f,U=p,V=d,C=g,K=I,z=u):(m=A,_=h,R=p,U=f,V=g,C=d,K=u,z=I)):(O=h,B=f,W=d,et=I,h>=0?(m=A,_=l,R=p,U=c,V=g,C=v,K=u,z=S):(m=l,_=A,R=c,U=p,V=v,C=g,K=S,z=u)),O===0)return null;let Y=m/O,j=_/O,$=1/O,vt=R-Y*B,Ft=U-j*B,q=V-Y*W,ft=C-j*W,xt=K-Y*et,Et=z-j*et,pt=xt*ft-Et*q,Lt=vt*Et-Ft*xt,ae=q*Ft-ft*vt;if(s){if(pt<0||Lt<0||ae<0)return null}else if((pt<0||Lt<0||ae<0)&&(pt>0||Lt>0||ae>0))return null;let wt=pt+Lt+ae;if(wt===0)return null;let qt=$*(pt*B+Lt*W+ae*et);return(wt>0?qt<0:qt>0)?null:this.at(qt/wt,r)}applyMatrix4(t){return this.origin.applyMatrix4(t),this.direction.transformDirection(t),this}equals(t){return t.origin.equals(this.origin)&&t.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}},wi=class extends Vn{constructor(t){super(),this.isMeshBasicMaterial=!0,this.type="MeshBasicMaterial",this.color=new Ot(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new wn,this.combine=Qa,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.color.copy(t.color),this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.specularMap=t.specularMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.envMapRotation.copy(t.envMapRotation),this.combine=t.combine,this.reflectivity=t.reflectivity,this.refractionRatio=t.refractionRatio,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.fog=t.fog,this}},hA=new re,jn=new rr,Ns=new hn,uA=new G,Ls=new G,Ds=new G,Ps=new G,Oa=new G,Bs=new G,dA=new G,Os=new G,Ue=class extends Je{constructor(t=new un,e=new wi){super(),this.isMesh=!0,this.type="Mesh",this.geometry=t,this.material=e,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.count=1,this.updateMorphTargets()}copy(t,e){return super.copy(t,e),t.morphTargetInfluences!==void 0?this.morphTargetInfluences=t.morphTargetInfluences.slice():this.morphTargetInfluences=void 0,t.morphTargetDictionary!==void 0?this.morphTargetDictionary=Object.assign({},t.morphTargetDictionary):this.morphTargetDictionary=void 0,this.material=Array.isArray(t.material)?t.material.slice():t.material,this.geometry=t.geometry,this}updateMorphTargets(){let e=this.geometry.morphAttributes,n=Object.keys(e);if(n.length>0){let s=e[n[0]];if(s!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let r=0,a=s.length;r<a;r++){let o=s[r].name||String(r);this.morphTargetInfluences.push(0),this.morphTargetDictionary[o]=r}}}}getVertexPosition(t,e){let n=this.geometry,s=n.attributes.position,r=n.morphAttributes.position,a=n.morphTargetsRelative;e.fromBufferAttribute(s,t);let o=this.morphTargetInfluences;if(r&&o){Bs.set(0,0,0);for(let A=0,l=r.length;A<l;A++){let h=o[A],p=r[A];h!==0&&(Oa.fromBufferAttribute(p,t),a?Bs.addScaledVector(Oa,h):Bs.addScaledVector(Oa.sub(e),h))}e.add(Bs)}return e}intersectsFrustum(t){return t.intersectsObject(this)}raycast(t,e){let n=this.geometry,s=this.material,r=this.matrixWorld;s!==void 0&&(n.boundingSphere===null&&n.computeBoundingSphere(),Ns.copy(n.boundingSphere),Ns.applyMatrix4(r),jn.copy(t.ray).recast(t.near),!(Ns.containsPoint(jn.origin)===!1&&(jn.intersectSphere(Ns,uA)===null||jn.origin.distanceToSquared(uA)>(t.far-t.near)**2))&&(hA.copy(r).invert(),jn.copy(t.ray).applyMatrix4(hA),!(n.boundingBox!==null&&jn.intersectsBox(n.boundingBox)===!1)&&this._computeIntersections(t,e,jn)))}_computeIntersections(t,e,n){let s,r=this.geometry,a=this.material,o=r.index,A=r.attributes.position,l=r.attributes.uv,h=r.attributes.uv1,p=r.attributes.normal,c=r.groups,f=r.drawRange;if(o!==null)if(Array.isArray(a))for(let g=0,v=c.length;g<v;g++){let d=c[g],u=a[d.materialIndex],S=Math.max(d.start,f.start),I=Math.min(o.count,Math.min(d.start+d.count,f.start+f.count));for(let b=S,T=I;b<T;b+=3){let E=o.getX(b),m=o.getX(b+1),_=o.getX(b+2);s=Gs(this,u,t,n,l,h,p,E,m,_),s&&(s.faceIndex=Math.floor(b/3),s.face.materialIndex=d.materialIndex,e.push(s))}}else{let g=Math.max(0,f.start),v=Math.min(o.count,f.start+f.count);for(let d=g,u=v;d<u;d+=3){let S=o.getX(d),I=o.getX(d+1),b=o.getX(d+2);s=Gs(this,a,t,n,l,h,p,S,I,b),s&&(s.faceIndex=Math.floor(d/3),e.push(s))}}else if(A!==void 0)if(Array.isArray(a))for(let g=0,v=c.length;g<v;g++){let d=c[g],u=a[d.materialIndex],S=Math.max(d.start,f.start),I=Math.min(A.count,Math.min(d.start+d.count,f.start+f.count));for(let b=S,T=I;b<T;b+=3){let E=b,m=b+1,_=b+2;s=Gs(this,u,t,n,l,h,p,E,m,_),s&&(s.faceIndex=Math.floor(b/3),s.face.materialIndex=d.materialIndex,e.push(s))}}else{let g=Math.max(0,f.start),v=Math.min(A.count,f.start+f.count);for(let d=g,u=v;d<u;d+=3){let S=d,I=d+1,b=d+2;s=Gs(this,a,t,n,l,h,p,S,I,b),s&&(s.faceIndex=Math.floor(d/3),e.push(s))}}}};function bc(i,t,e,n,s,r,a,o){let A;if(t.side===Fe?A=n.intersectTriangle(a,r,s,!0,o):A=n.intersectTriangle(s,r,a,t.side===Xn,o),A===null)return null;Os.copy(o),Os.applyMatrix4(i.matrixWorld);let l=e.ray.origin.distanceTo(Os);return l<e.near||l>e.far?null:{distance:l,point:Os.clone(),object:i}}function Gs(i,t,e,n,s,r,a,o,A,l){i.getVertexPosition(o,Ls),i.getVertexPosition(A,Ds),i.getVertexPosition(l,Ps);let h=bc(i,t,e,n,Ls,Ds,Ps,dA);if(h){let p=new G;On.getBarycoord(dA,Ls,Ds,Ps,p),s&&(h.uv=On.getInterpolatedAttribute(s,o,A,l,p,new Ht)),r&&(h.uv1=On.getInterpolatedAttribute(r,o,A,l,p,new Ht)),a&&(h.normal=On.getInterpolatedAttribute(a,o,A,l,p,new G),h.normal.dot(n.direction)>0&&h.normal.multiplyScalar(-1));let c={a:o,b:A,c:l,normal:new G,materialIndex:0};On.getNormal(Ls,Ds,Ps,c.normal),h.face=c,h.barycoord=p}return h}var zn=class extends Le{constructor(t=null,e=1,n=1,s,r,a,o,A,l=xe,h=xe,p,c){super(null,a,o,A,l,h,s,r,p,c),this.isDataTexture=!0,this.image={data:t,width:e,height:n},this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}};var $n=new hn,Ec=new Ht(.5,.5),ks=new G,ni=class{constructor(t=new en,e=new en,n=new en,s=new en,r=new en,a=new en){this.planes=[t,e,n,s,r,a]}set(t,e,n,s,r,a){let o=this.planes;return o[0].copy(t),o[1].copy(e),o[2].copy(n),o[3].copy(s),o[4].copy(r),o[5].copy(a),this}copy(t){let e=this.planes;for(let n=0;n<6;n++)e[n].copy(t.planes[n]);return this}setFromProjectionMatrix(t,e=Xe,n=!1){let s=this.planes,r=t.elements,a=r[0],o=r[1],A=r[2],l=r[3],h=r[4],p=r[5],c=r[6],f=r[7],g=r[8],v=r[9],d=r[10],u=r[11],S=r[12],I=r[13],b=r[14],T=r[15];if(s[0].setComponents(l-a,f-h,u-g,T-S).normalize(),s[1].setComponents(l+a,f+h,u+g,T+S).normalize(),s[2].setComponents(l+o,f+p,u+v,T+I).normalize(),s[3].setComponents(l-o,f-p,u-v,T-I).normalize(),n)s[4].setComponents(A,c,d,b).normalize(),s[5].setComponents(l-A,f-c,u-d,T-b).normalize();else if(s[4].setComponents(l-A,f-c,u-d,T-b).normalize(),e===Xe)s[5].setComponents(l+A,f+c,u+d,T+b).normalize();else if(e===Ji)s[5].setComponents(A,c,d,b).normalize();else throw new Error("THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: "+e);return this}intersectsObject(t){if(t.boundingSphere!==void 0)t.boundingSphere===null&&t.computeBoundingSphere(),$n.copy(t.boundingSphere).applyMatrix4(t.matrixWorld);else{let e=t.geometry;e.boundingSphere===null&&e.computeBoundingSphere(),$n.copy(e.boundingSphere).applyMatrix4(t.matrixWorld)}return this.intersectsSphere($n)}intersectsSprite(t){$n.center.set(0,0,0);let e=Ec.distanceTo(t.center);return $n.radius=.7071067811865476+e,$n.applyMatrix4(t.matrixWorld),this.intersectsSphere($n)}intersectsSphere(t){let e=this.planes,n=t.center,s=-t.radius;for(let r=0;r<6;r++)if(e[r].distanceToPoint(n)<s)return!1;return!0}intersectsBox(t){let e=this.planes;for(let n=0;n<6;n++){let s=e[n];if(ks.x=s.normal.x>0?t.max.x:t.min.x,ks.y=s.normal.y>0?t.max.y:t.min.y,ks.z=s.normal.z>0?t.max.z:t.min.z,s.distanceToPoint(ks)<0)return!1}return!0}containsPoint(t){let e=this.planes;for(let n=0;n<6;n++)if(e[n].distanceToPoint(t)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}},fA=new re,ar=class i{constructor(){this.coordinateSystem=Xe,this._frustums=[],this._count=0}setFromArrayCamera(t){let e=t.cameras,n=this._frustums;for(let s=0;s<e.length;s++){let r=e[s];fA.multiplyMatrices(r.projectionMatrix,r.matrixWorldInverse),n[s]===void 0&&(n[s]=new ni),n[s].setFromProjectionMatrix(fA,r.coordinateSystem,r.reversedDepth)}return this._count=e.length,this}getFrustum(t){return this._frustums[t]}intersectsObject(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsObject(t))return!0;return!1}intersectsSprite(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsSprite(t))return!0;return!1}intersectsSphere(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsSphere(t))return!0;return!1}intersectsBox(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].intersectsBox(t))return!0;return!1}containsPoint(t){let e=this._frustums;for(let n=0;n<this._count;n++)if(e[n].containsPoint(t))return!0;return!1}copy(t){this.coordinateSystem=t.coordinateSystem;let e=this._frustums,n=t._frustums;for(let s=0;s<t._count;s++)e[s]===void 0&&(e[s]=new ni),e[s].copy(n[s]);return this._count=t._count,this}clone(){return new i().copy(this)}};var es=class extends Le{constructor(t=[],e=ai,n,s,r,a,o,A,l,h){super(t,e,n,s,r,a,o,A,l,h),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(t){this.image=t}};var nn=class extends Le{constructor(t,e,n=Oe,s,r,a,o=xe,A=xe,l,h=Tn,p=1){if(h!==Tn&&h!==In)throw new Error("THREE.DepthTexture: format must be either THREE.DepthFormat or THREE.DepthStencilFormat");let c={width:t,height:e,depth:p};super(c,s,r,a,o,A,h,n,l),this.isDepthTexture=!0,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(t){return super.copy(t),this.source=new Ei(Object.assign({},t.image)),this.compareFunction=t.compareFunction,this}toJSON(t){let e=super.toJSON(t);return e.compareFunction=this.compareFunction,e}},ns=class extends nn{constructor(t,e=Oe,n=ai,s,r,a=xe,o=xe,A,l=Tn){let h={width:t,height:t,depth:1},p=[h,h,h,h,h,h];super(t,t,e,n,s,r,a,o,A,l),this.image=p,this.isCubeDepthTexture=!0,this.isCubeTexture=!0}get images(){return this.image}set images(t){this.image=t}},is=class extends Le{constructor(t=null){super(),this.sourceTexture=t,this.isExternalTexture=!0}copy(t){return super.copy(t),this.sourceTexture=t.sourceTexture,this}},Ri=class i extends un{constructor(t=1,e=1,n=1,s=1,r=1,a=1){super(),this.type="BoxGeometry",this.parameters={width:t,height:e,depth:n,widthSegments:s,heightSegments:r,depthSegments:a};let o=this;s=Math.floor(s),r=Math.floor(r),a=Math.floor(a);let A=[],l=[],h=[],p=[],c=0,f=0;g("z","y","x",-1,-1,n,e,t,a,r,0),g("z","y","x",1,-1,n,e,-t,a,r,1),g("x","z","y",1,1,t,n,e,s,a,2),g("x","z","y",1,-1,t,n,-e,s,a,3),g("x","y","z",1,-1,t,e,n,s,r,4),g("x","y","z",-1,-1,t,e,-n,s,r,5),this.setIndex(A),this.setAttribute("position",new qe(l,3)),this.setAttribute("normal",new qe(h,3)),this.setAttribute("uv",new qe(p,2));function g(v,d,u,S,I,b,T,E,m,_,O){let R=b/m,U=T/_,B=b/2,V=T/2,C=E/2,W=m+1,K=_+1,z=0,et=0,Y=new G;for(let j=0;j<K;j++){let $=j*U-V;for(let vt=0;vt<W;vt++){let Ft=vt*R-B;Y[v]=Ft*S,Y[d]=$*I,Y[u]=C,l.push(Y.x,Y.y,Y.z),Y[v]=0,Y[d]=0,Y[u]=E>0?1:-1,h.push(Y.x,Y.y,Y.z),p.push(vt/m),p.push(1-j/_),z+=1}}for(let j=0;j<_;j++)for(let $=0;$<m;$++){let vt=c+$+W*j,Ft=c+$+W*(j+1),q=c+($+1)+W*(j+1),ft=c+($+1)+W*j;A.push(vt,Ft,ft),A.push(Ft,q,ft),et+=6}o.addGroup(f,et,O),f+=et,c+=z}}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new i(t.width,t.height,t.depth,t.widthSegments,t.heightSegments,t.depthSegments)}};var Rn=class i extends un{constructor(t=1,e=1,n=1,s=1){super(),this.type="PlaneGeometry",this.parameters={width:t,height:e,widthSegments:n,heightSegments:s};let r=t/2,a=e/2,o=Math.floor(n),A=Math.floor(s),l=o+1,h=A+1,p=t/o,c=e/A,f=[],g=[],v=[],d=[];for(let u=0;u<h;u++){let S=u*c-a;for(let I=0;I<l;I++){let b=I*p-r;g.push(b,-S,0),v.push(0,0,1),d.push(I/o),d.push(1-u/A)}}for(let u=0;u<A;u++)for(let S=0;S<o;S++){let I=S+l*u,b=S+l*(u+1),T=S+1+l*(u+1),E=S+1+l*u;f.push(I,b,E),f.push(b,T,E)}this.setIndex(f),this.setAttribute("position",new qe(g,3)),this.setAttribute("normal",new qe(v,3)),this.setAttribute("uv",new qe(d,2))}copy(t){return super.copy(t),this.parameters=Object.assign({},t.parameters),this}static fromJSON(t){return new i(t.width,t.height,t.widthSegments,t.heightSegments)}};function Ai(i){let t={};for(let e in i){t[e]={};for(let n in i[e]){let s=i[e][n];if(pA(s))s.isRenderTargetTexture?(Rt("UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms()."),t[e][n]=null):t[e][n]=s.clone();else if(Array.isArray(s))if(pA(s[0])){let r=[];for(let a=0,o=s.length;a<o;a++)r[a]=s[a].clone();t[e][n]=r}else t[e][n]=s.slice();else t[e][n]=s}}return t}function Te(i){let t={};for(let e=0;e<i.length;e++){let n=Ai(i[e]);for(let s in n)t[s]=n[s]}return t}function pA(i){return i&&(i.isColor||i.isMatrix3||i.isMatrix4||i.isVector2||i.isVector3||i.isVector4||i.isTexture||i.isQuaternion)}function Tc(i){let t=[];for(let e=0;e<i.length;e++)t.push(i[e].clone());return t}function xo(i){let t=i.getRenderTarget();return t===null?i.outputColorSpace:t.isXRRenderTarget===!0?t.texture.colorSpace:zt.workingColorSpace}var rl={clone:Ai,merge:Te},wc=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,Rc=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`,dn=class extends Vn{constructor(t){super(),this.isShaderMaterial=!0,this.type="ShaderMaterial",this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=wc,this.fragmentShader=Rc,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,t!==void 0&&this.setValues(t)}copy(t){return super.copy(t),this.fragmentShader=t.fragmentShader,this.vertexShader=t.vertexShader,this.uniforms=Ai(t.uniforms),this.uniformsGroups=Tc(t.uniformsGroups),this.defines=Object.assign({},t.defines),this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.fog=t.fog,this.lights=t.lights,this.clipping=t.clipping,this.extensions=Object.assign({},t.extensions),this.glslVersion=t.glslVersion,this.defaultAttributeValues=Object.assign({},t.defaultAttributeValues),this.index0AttributeName=t.index0AttributeName,this.uniformsNeedUpdate=t.uniformsNeedUpdate,this}toJSON(t){let e=super.toJSON(t);e.glslVersion=this.glslVersion,e.uniforms={};for(let s in this.uniforms){let a=this.uniforms[s].value;a&&a.isTexture?e.uniforms[s]={type:"t",value:a.toJSON(t).uuid}:a&&a.isColor?e.uniforms[s]={type:"c",value:a.getHex()}:a&&a.isVector2?e.uniforms[s]={type:"v2",value:a.toArray()}:a&&a.isVector3?e.uniforms[s]={type:"v3",value:a.toArray()}:a&&a.isVector4?e.uniforms[s]={type:"v4",value:a.toArray()}:a&&a.isMatrix3?e.uniforms[s]={type:"m3",value:a.toArray()}:a&&a.isMatrix4?e.uniforms[s]={type:"m4",value:a.toArray()}:e.uniforms[s]={value:a}}Object.keys(this.defines).length>0&&(e.defines=this.defines),e.vertexShader=this.vertexShader,e.fragmentShader=this.fragmentShader,e.lights=this.lights,e.clipping=this.clipping;let n={};for(let s in this.extensions)this.extensions[s]===!0&&(n[s]=!0);return Object.keys(n).length>0&&(e.extensions=n),e}fromJSON(t,e){if(super.fromJSON(t,e),t.uniforms!==void 0)for(let n in t.uniforms){let s=t.uniforms[n];switch(this.uniforms[n]={},s.type){case"t":this.uniforms[n].value=e[s.value]||null;break;case"c":this.uniforms[n].value=new Ot().setHex(s.value);break;case"v2":this.uniforms[n].value=new Ht().fromArray(s.value);break;case"v3":this.uniforms[n].value=new G().fromArray(s.value);break;case"v4":this.uniforms[n].value=new te().fromArray(s.value);break;case"m3":this.uniforms[n].value=new Ct().fromArray(s.value);break;case"m4":this.uniforms[n].value=new re().fromArray(s.value);break;default:this.uniforms[n].value=s.value}}if(t.defines!==void 0&&(this.defines=t.defines),t.vertexShader!==void 0&&(this.vertexShader=t.vertexShader),t.fragmentShader!==void 0&&(this.fragmentShader=t.fragmentShader),t.glslVersion!==void 0&&(this.glslVersion=t.glslVersion),t.extensions!==void 0)for(let n in t.extensions)this.extensions[n]=t.extensions[n];return t.lights!==void 0&&(this.lights=t.lights),t.clipping!==void 0&&(this.clipping=t.clipping),this}},Ii=class extends dn{constructor(t){super(t),this.isRawShaderMaterial=!0,this.type="RawShaderMaterial"}},ss=class extends Vn{constructor(t){super(),this.isMeshStandardMaterial=!0,this.type="MeshStandardMaterial",this.defines={STANDARD:""},this.color=new Ot(16777215),this.roughness=1,this.metalness=0,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new Ot(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=oa,this.normalScale=new Ht(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.roughnessMap=null,this.metalnessMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new wn,this.envMapIntensity=1,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.flatShading=!1,this.fog=!0,this.setValues(t)}copy(t){return super.copy(t),this.defines={STANDARD:""},this.color.copy(t.color),this.roughness=t.roughness,this.metalness=t.metalness,this.map=t.map,this.lightMap=t.lightMap,this.lightMapIntensity=t.lightMapIntensity,this.aoMap=t.aoMap,this.aoMapIntensity=t.aoMapIntensity,this.emissive.copy(t.emissive),this.emissiveMap=t.emissiveMap,this.emissiveIntensity=t.emissiveIntensity,this.bumpMap=t.bumpMap,this.bumpScale=t.bumpScale,this.normalMap=t.normalMap,this.normalMapType=t.normalMapType,this.normalScale.copy(t.normalScale),this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.roughnessMap=t.roughnessMap,this.metalnessMap=t.metalnessMap,this.alphaMap=t.alphaMap,this.envMap=t.envMap,this.envMapRotation.copy(t.envMapRotation),this.envMapIntensity=t.envMapIntensity,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this.wireframeLinecap=t.wireframeLinecap,this.wireframeLinejoin=t.wireframeLinejoin,this.flatShading=t.flatShading,this.fog=t.fog,this}};var or=class extends Vn{constructor(t){super(),this.isMeshDepthMaterial=!0,this.type="MeshDepthMaterial",this.depthPacking=HA,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(t)}copy(t){return super.copy(t),this.depthPacking=t.depthPacking,this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this.wireframe=t.wireframe,this.wireframeLinewidth=t.wireframeLinewidth,this}},Ar=class extends Vn{constructor(t){super(),this.isMeshDistanceMaterial=!0,this.type="MeshDistanceMaterial",this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(t)}copy(t){return super.copy(t),this.map=t.map,this.alphaMap=t.alphaMap,this.displacementMap=t.displacementMap,this.displacementScale=t.displacementScale,this.displacementBias=t.displacementBias,this}};function yi(i,t){return!i||i.constructor===t?i:typeof t.BYTES_PER_ELEMENT=="number"?new t(i):Array.prototype.slice.call(i)}function Vs(i){return i!==void 0&&i.inTangents!==void 0&&i.outTangents!==void 0}var Wn=class{constructor(t,e,n,s){this.parameterPositions=t,this._cachedIndex=0,this.resultBuffer=s!==void 0?s:new e.constructor(n),this.sampleValues=e,this.valueSize=n,this.settings=null,this.DefaultSettings_={}}evaluate(t){let e=this.parameterPositions,n=this._cachedIndex,s=e[n],r=e[n-1];n:{t:{let a;e:{i:if(!(t<s)){for(let o=n+2;;){if(s===void 0){if(t<r)break i;return n=e.length,this._cachedIndex=n,this.copySampleValue_(n-1)}if(n===o)break;if(r=s,s=e[++n],t<s)break t}a=e.length;break e}if(!(t>=r)){let o=e[1];t<o&&(n=2,r=o);for(let A=n-2;;){if(r===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(n===A)break;if(s=r,r=e[--n-1],t>=r)break t}a=n,n=0;break e}break n}for(;n<a;){let o=n+a>>>1;t<e[o]?a=o:n=o+1}if(s=e[n],r=e[n-1],r===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(s===void 0)return n=e.length,this._cachedIndex=n,this.copySampleValue_(n-1)}this._cachedIndex=n,this.intervalChanged_(n,r,s)}return this.interpolate_(n,r,t,s)}getSettings_(){return this.settings||this.DefaultSettings_}copySampleValue_(t){let e=this.resultBuffer,n=this.sampleValues,s=this.valueSize,r=t*s;for(let a=0;a!==s;++a)e[a]=n[r+a];return e}interpolate_(){throw new Error("THREE.Interpolant: Call to abstract method.")}intervalChanged_(){}},lr=class extends Wn{constructor(t,e,n,s){super(t,e,n,s),this._weightPrev=-0,this._offsetPrev=-0,this._weightNext=-0,this._offsetNext=-0,this.DefaultSettings_={endingStart:ka,endingEnd:ka}}intervalChanged_(t,e,n){let s=this.parameterPositions,r=t-2,a=t+1,o=s[r],A=s[a];if(o===void 0)switch(this.getSettings_().endingStart){case Va:r=t,o=2*e-n;break;case za:r=s.length-2,o=e+s[r]-s[r+1];break;default:r=t,o=n}if(A===void 0)switch(this.getSettings_().endingEnd){case Va:a=t,A=2*n-e;break;case za:a=1,A=n+s[1]-s[0];break;default:a=t-1,A=e}let l=(n-e)*.5,h=this.valueSize;this._weightPrev=l/(e-o),this._weightNext=l/(A-n),this._offsetPrev=r*h,this._offsetNext=a*h}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,h=this._offsetPrev,p=this._offsetNext,c=this._weightPrev,f=this._weightNext,g=(n-e)/(s-e),v=g*g,d=v*g,u=-c*d+2*c*v-c*g,S=(1+c)*d+(-1.5-2*c)*v+(-.5+c)*g+1,I=(-1-f)*d+(1.5+f)*v+.5*g,b=f*d-f*v;for(let T=0;T!==o;++T)r[T]=u*a[h+T]+S*a[l+T]+I*a[A+T]+b*a[p+T];return r}},cr=class extends Wn{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,h=(n-e)/(s-e),p=1-h;for(let c=0;c!==o;++c)r[c]=a[l+c]*p+a[A+c]*h;return r}},hr=class extends Wn{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t){return this.copySampleValue_(t-1)}},ur=class extends Wn{interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=t*o,l=A-o,h=this.inTangents,p=this.outTangents;if(!h||!p){let g=(n-e)/(s-e),v=1-g;for(let d=0;d!==o;++d)r[d]=a[l+d]*v+a[A+d]*g;return r}let c=o*2,f=t-1;for(let g=0;g!==o;++g){let v=a[l+g],d=a[A+g],u=f*c+g*2,S=p[u],I=p[u+1],b=t*c+g*2,T=h[b],E=h[b+1],m=Cc(n,e,S,T,s);r[g]=al(m,v,I,E,d)}return r}};function al(i,t,e,n,s){let r=1-i;return r*r*r*t+3*r*r*i*e+3*r*i*i*n+i*i*i*s}function Ic(i,t,e,n,s){let r=1-i;return 3*r*r*(e-t)+6*r*i*(n-e)+3*i*i*(s-n)}function Cc(i,t,e,n,s){let r=(i-t)/(s-t);for(let a=0;a<8;a++){let o=al(r,t,e,n,s)-i;if(Math.abs(o)<1e-10)break;let A=Ic(r,t,e,n,s);if(Math.abs(A)<1e-10)break;r=Math.max(0,Math.min(1,r-o/A))}return r}var Be=class{constructor(t,e,n,s){if(t===void 0)throw new Error("THREE.KeyframeTrack: track name is undefined");if(e===void 0||e.length===0)throw new Error("THREE.KeyframeTrack: no keyframes in track named "+t);this.name=t,this.times=yi(e,this.TimeBufferType),this.values=yi(n,this.ValueBufferType),this.setInterpolation(s||this.DefaultInterpolation)}static toJSON(t){let e=t.constructor,n;if(e.toJSON!==this.toJSON)n=e.toJSON(t);else{n={name:t.name,times:yi(t.times,Array),values:yi(t.values,Array)};let s=t.getInterpolation();s!==t.DefaultInterpolation&&(n.interpolation=s),Vs(t.settings)&&(n.settings={inTangents:yi(t.settings.inTangents,Array),outTangents:yi(t.settings.outTangents,Array)})}return n.type=t.ValueTypeName,n}InterpolantFactoryMethodDiscrete(t){return new hr(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodLinear(t){return new cr(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodSmooth(t){return new lr(this.times,this.values,this.getValueSize(),t)}InterpolantFactoryMethodBezier(t){let e=new ur(this.times,this.values,this.getValueSize(),t);return this.settings&&(e.inTangents=this.settings.inTangents,e.outTangents=this.settings.outTangents),e}setInterpolation(t){let e;switch(t){case Xi:e=this.InterpolantFactoryMethodDiscrete;break;case tr:e=this.InterpolantFactoryMethodLinear;break;case Hs:e=this.InterpolantFactoryMethodSmooth;break;case Ga:e=this.InterpolantFactoryMethodBezier;break}if(e===void 0){let n="unsupported interpolation for "+this.ValueTypeName+" keyframe track named "+this.name;if(this.createInterpolant===void 0)if(t!==this.DefaultInterpolation)this.setInterpolation(this.DefaultInterpolation);else throw new Error(n);return Rt("KeyframeTrack:",n),this}return this.createInterpolant=e,this}getInterpolation(){switch(this.createInterpolant){case this.InterpolantFactoryMethodDiscrete:return Xi;case this.InterpolantFactoryMethodLinear:return tr;case this.InterpolantFactoryMethodSmooth:return Hs;case this.InterpolantFactoryMethodBezier:return Ga}}getValueSize(){return this.values.length/this.times.length}shift(t){if(t!==0){let e=this.times;for(let n=0,s=e.length;n!==s;++n)e[n]+=t;Vs(this.settings)&&(mA(this.settings.inTangents,t),mA(this.settings.outTangents,t))}return this}scale(t){if(t!==1){let e=this.times;for(let n=0,s=e.length;n!==s;++n)e[n]*=t;Vs(this.settings)&&(gA(this.settings.inTangents,t),gA(this.settings.outTangents,t))}return this}trim(t,e){let n=this.times,s=n.length,r=0,a=s-1;for(;r!==s&&n[r]<t;)++r;for(;a!==-1&&n[a]>e;)--a;if(++a,r!==0||a!==s){r>=a&&(a=Math.max(a,1),r=a-1);let o=this.getValueSize();this.times=n.slice(r,a),this.values=this.values.slice(r*o,a*o)}return this}validate(){let t=!0,e=this.getValueSize();e-Math.floor(e)!==0&&(It("KeyframeTrack: Invalid value size in track.",this),t=!1);let n=this.times,s=this.values,r=n.length;r===0&&(It("KeyframeTrack: Track is empty.",this),t=!1);let a=null;for(let o=0;o!==r;o++){let A=n[o];if(typeof A=="number"&&isNaN(A)){It("KeyframeTrack: Time is not a valid number.",this,o,A),t=!1;break}if(a!==null&&a>A){It("KeyframeTrack: Out of order keys.",this,o,A,a),t=!1;break}a=A}if(s!==void 0&&sc(s))for(let o=0,A=s.length;o!==A;++o){let l=s[o];if(isNaN(l)){It("KeyframeTrack: Value is not a valid number.",this,o,l),t=!1;break}}return t}optimize(){let t=this.times.slice(),e=this.values.slice(),n=this.getValueSize(),s=this.getInterpolation()===Hs,r=t.length-1,a=1;for(let o=1;o<r;++o){let A=!1,l=t[o],h=t[o+1];if(l!==h&&(o!==1||l!==t[0]))if(s)A=!0;else{let p=o*n,c=p-n,f=p+n;for(let g=0;g!==n;++g){let v=e[p+g];if(v!==e[c+g]||v!==e[f+g]){A=!0;break}}}if(A){if(o!==a){t[a]=t[o];let p=o*n,c=a*n;for(let f=0;f!==n;++f)e[c+f]=e[p+f]}++a}}if(r>0){t[a]=t[r];for(let o=r*n,A=a*n,l=0;l!==n;++l)e[A+l]=e[o+l];++a}return a!==t.length?(this.times=t.slice(0,a),this.values=e.slice(0,a*n)):(this.times=t,this.values=e),this}clone(){let t=this.times.slice(),e=this.values.slice(),n=this.constructor,s=new n(this.name,t,e);return s.createInterpolant=this.createInterpolant,Vs(this.settings)&&(s.settings={inTangents:this.settings.inTangents.slice(),outTangents:this.settings.outTangents.slice()}),s}};function mA(i,t){for(let e=0,n=i.length;e!==n;e+=2)i[e]+=t}function gA(i,t){for(let e=0,n=i.length;e!==n;e+=2)i[e]*=t}Be.prototype.ValueTypeName="";Be.prototype.TimeBufferType=Float32Array;Be.prototype.ValueBufferType=Float32Array;Be.prototype.DefaultInterpolation=tr;var Hn=class extends Be{constructor(t,e,n){super(t,e,n)}};Hn.prototype.ValueTypeName="bool";Hn.prototype.ValueBufferType=Array;Hn.prototype.DefaultInterpolation=Xi;Hn.prototype.InterpolantFactoryMethodLinear=void 0;Hn.prototype.InterpolantFactoryMethodSmooth=void 0;var dr=class extends Be{constructor(t,e,n,s){super(t,e,n,s)}};dr.prototype.ValueTypeName="color";var fr=class extends Be{constructor(t,e,n,s){super(t,e,n,s)}};fr.prototype.ValueTypeName="number";var pr=class extends Wn{constructor(t,e,n,s){super(t,e,n,s)}interpolate_(t,e,n,s){let r=this.resultBuffer,a=this.sampleValues,o=this.valueSize,A=(n-e)/(s-e),l=t*o;for(let h=l+o;l!==h;l+=4)cn.slerpFlat(r,0,a,l-o,a,l,A);return r}},rs=class extends Be{constructor(t,e,n,s){super(t,e,n,s)}InterpolantFactoryMethodLinear(t){return new pr(this.times,this.values,this.getValueSize(),t)}};rs.prototype.ValueTypeName="quaternion";rs.prototype.InterpolantFactoryMethodSmooth=void 0;var Yn=class extends Be{constructor(t,e,n){super(t,e,n)}};Yn.prototype.ValueTypeName="string";Yn.prototype.ValueBufferType=Array;Yn.prototype.DefaultInterpolation=Xi;Yn.prototype.InterpolantFactoryMethodLinear=void 0;Yn.prototype.InterpolantFactoryMethodSmooth=void 0;var mr=class extends Be{constructor(t,e,n,s){super(t,e,n,s)}};mr.prototype.ValueTypeName="vector";var gr=class{constructor(t,e,n){let s=this,r=!1,a=0,o=0,A,l=[];this.onStart=void 0,this.onLoad=t,this.onProgress=e,this.onError=n,this._abortController=null,this.itemStart=function(h){o++,r===!1&&s.onStart!==void 0&&s.onStart(h,a,o),r=!0},this.itemEnd=function(h){a++,s.onProgress!==void 0&&s.onProgress(h,a,o),a===o&&(r=!1,s.onLoad!==void 0&&s.onLoad())},this.itemError=function(h){s.onError!==void 0&&s.onError(h)},this.resolveURL=function(h){return h=h.normalize("NFC"),A?A(h):h},this.setURLModifier=function(h){return A=h,this},this.addHandler=function(h,p){return l.push(h,p),this},this.removeHandler=function(h){let p=l.indexOf(h);return p!==-1&&l.splice(p,2),this},this.getHandler=function(h){for(let p=0,c=l.length;p<c;p+=2){let f=l[p],g=l[p+1];if(f.global&&(f.lastIndex=0),f.test(h))return g}return null},this.abort=function(){return this.abortController.abort(),this._abortController=null,this}}get abortController(){return this._abortController||(this._abortController=new AbortController),this._abortController}},ol=new gr,xr=class{constructor(t){this.manager=t!==void 0?t:ol,this.crossOrigin="anonymous",this.withCredentials=!1,this.path="",this.resourcePath="",this.requestHeader={},this.priority="auto",this.cache="default",typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}load(){}loadAsync(t,e){let n=this;return new Promise(function(s,r){n.load(t,s,e,r)})}parse(){}setCrossOrigin(t){return this.crossOrigin=t,this}setWithCredentials(t){return this.withCredentials=t,this}setPath(t){return this.path=t,this}setResourcePath(t){return this.resourcePath=t,this}setRequestHeader(t){return this.requestHeader=t,this}setPriority(t){return this.priority=t,this}setCache(t){return this.cache=t,this}abort(){return this}};xr.DEFAULT_MATERIAL_NAME="__DEFAULT";var zs=new G,Ws=new cn,An=new G,ii=class extends Je{constructor(){super(),this.isCamera=!0,this.type="Camera",this.matrixWorldInverse=new re,this.projectionMatrix=new re,this.projectionMatrixInverse=new re,this.coordinateSystem=Xe,this._reversedDepth=!1}get reversedDepth(){return this._reversedDepth}copy(t,e){return super.copy(t,e),this.matrixWorldInverse.copy(t.matrixWorldInverse),this.projectionMatrix.copy(t.projectionMatrix),this.projectionMatrixInverse.copy(t.projectionMatrixInverse),this.coordinateSystem=t.coordinateSystem,this}getWorldDirection(t){return super.getWorldDirection(t).negate()}updateMatrixWorld(t){super.updateMatrixWorld(t),this.matrixWorld.decompose(zs,Ws,An),An.x===1&&An.y===1&&An.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(zs,Ws,An.set(1,1,1)).invert()}updateWorldMatrix(t,e,n=!1){super.updateWorldMatrix(t,e,n),this.matrixWorld.decompose(zs,Ws,An),An.x===1&&An.y===1&&An.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(zs,Ws,An.set(1,1,1)).invert()}clone(){return new this.constructor().copy(this)}},Bn=new G,xA=new Ht,yA=new Ht,Ie=class extends ii{constructor(t=50,e=1,n=.1,s=2e3){super(),this.isPerspectiveCamera=!0,this.type="PerspectiveCamera",this.fov=t,this.zoom=1,this.near=n,this.far=s,this.focus=10,this.aspect=e,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.fov=t.fov,this.zoom=t.zoom,this.near=t.near,this.far=t.far,this.focus=t.focus,this.aspect=t.aspect,this.view=t.view===null?null:Object.assign({},t.view),this.filmGauge=t.filmGauge,this.filmOffset=t.filmOffset,this}setFocalLength(t){let e=.5*this.getFilmHeight()/t;this.fov=er*2*Math.atan(e),this.updateProjectionMatrix()}getFocalLength(){let t=Math.tan(xa*.5*this.fov);return .5*this.getFilmHeight()/t}getEffectiveFOV(){return er*2*Math.atan(Math.tan(xa*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(t,e,n){Bn.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),e.set(Bn.x,Bn.y).multiplyScalar(-t/Bn.z),Bn.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),n.set(Bn.x,Bn.y).multiplyScalar(-t/Bn.z)}getViewSize(t,e){return this.getViewBounds(t,xA,yA),e.subVectors(yA,xA)}setViewOffset(t,e,n,s,r,a){this.aspect=t/e,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=n,this.view.offsetY=s,this.view.width=r,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=this.near,e=t*Math.tan(xa*.5*this.fov)/this.zoom,n=2*e,s=this.aspect*n,r=-.5*s,a=this.view;if(this.view!==null&&this.view.enabled){let A=a.fullWidth,l=a.fullHeight;r+=a.offsetX*s/A,e-=a.offsetY*n/l,s*=a.width/A,n*=a.height/l}let o=this.filmOffset;o!==0&&(r+=t*o/this.getFilmWidth()),this.projectionMatrix.makePerspective(r,r+s,e,e-n,t,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.fov=this.fov,e.object.zoom=this.zoom,e.object.near=this.near,e.object.far=this.far,e.object.focus=this.focus,e.object.aspect=this.aspect,this.view!==null&&(e.object.view=Object.assign({},this.view)),e.object.filmGauge=this.filmGauge,e.object.filmOffset=this.filmOffset,e}};var yr=class extends ii{constructor(t=-1,e=1,n=1,s=-1,r=.1,a=2e3){super(),this.isOrthographicCamera=!0,this.type="OrthographicCamera",this.zoom=1,this.view=null,this.left=t,this.right=e,this.top=n,this.bottom=s,this.near=r,this.far=a,this.updateProjectionMatrix()}copy(t,e){return super.copy(t,e),this.left=t.left,this.right=t.right,this.top=t.top,this.bottom=t.bottom,this.near=t.near,this.far=t.far,this.zoom=t.zoom,this.view=t.view===null?null:Object.assign({},t.view),this}setViewOffset(t,e,n,s,r,a){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=t,this.view.fullHeight=e,this.view.offsetX=n,this.view.offsetY=s,this.view.width=r,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let t=(this.right-this.left)/(2*this.zoom),e=(this.top-this.bottom)/(2*this.zoom),n=(this.right+this.left)/2,s=(this.top+this.bottom)/2,r=n-t,a=n+t,o=s+e,A=s-e;if(this.view!==null&&this.view.enabled){let l=(this.right-this.left)/this.view.fullWidth/this.zoom,h=(this.top-this.bottom)/this.view.fullHeight/this.zoom;r+=l*this.view.offsetX,a=r+l*this.view.width,o-=h*this.view.offsetY,A=o-h*this.view.height}this.projectionMatrix.makeOrthographic(r,a,o,A,this.near,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(t){let e=super.toJSON(t);return e.object.zoom=this.zoom,e.object.left=this.left,e.object.right=this.right,e.object.top=this.top,e.object.bottom=this.bottom,e.object.near=this.near,e.object.far=this.far,this.view!==null&&(e.object.view=Object.assign({},this.view)),e}};var Si=-90,vi=1,Ci=class extends Je{constructor(t,e,n){super(),this.type="CubeCamera",this.renderTarget=n,this.coordinateSystem=null,this.activeMipmapLevel=0;let s=new Ie(Si,vi,t,e);s.layers=this.layers,this.add(s);let r=new Ie(Si,vi,t,e);r.layers=this.layers,this.add(r);let a=new Ie(Si,vi,t,e);a.layers=this.layers,this.add(a);let o=new Ie(Si,vi,t,e);o.layers=this.layers,this.add(o);let A=new Ie(Si,vi,t,e);A.layers=this.layers,this.add(A);let l=new Ie(Si,vi,t,e);l.layers=this.layers,this.add(l)}updateCoordinateSystem(){let t=this.coordinateSystem,e=this.children.concat(),[n,s,r,a,o,A]=e;for(let l of e)this.remove(l);if(t===Xe)n.up.set(0,1,0),n.lookAt(1,0,0),s.up.set(0,1,0),s.lookAt(-1,0,0),r.up.set(0,0,-1),r.lookAt(0,1,0),a.up.set(0,0,1),a.lookAt(0,-1,0),o.up.set(0,1,0),o.lookAt(0,0,1),A.up.set(0,1,0),A.lookAt(0,0,-1);else if(t===Ji)n.up.set(0,-1,0),n.lookAt(-1,0,0),s.up.set(0,-1,0),s.lookAt(1,0,0),r.up.set(0,0,1),r.lookAt(0,1,0),a.up.set(0,0,-1),a.lookAt(0,-1,0),o.up.set(0,-1,0),o.lookAt(0,0,1),A.up.set(0,-1,0),A.lookAt(0,0,-1);else throw new Error("THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: "+t);for(let l of e)this.add(l),l.updateMatrixWorld()}update(t,e){this.parent===null&&this.updateMatrixWorld();let{renderTarget:n,activeMipmapLevel:s}=this;this.coordinateSystem!==t.coordinateSystem&&(this.coordinateSystem=t.coordinateSystem,this.updateCoordinateSystem());let[r,a,o,A,l,h]=this.children,p=t.getRenderTarget(),c=t.getActiveCubeFace(),f=t.getActiveMipmapLevel(),g=t.xr.enabled;t.xr.enabled=!1;let v=n.texture.mipmapsAutoUpdate;n.texture.mipmapsAutoUpdate=!1;let d=!1;t.isWebGLRenderer===!0?d=t.state.buffers.depth.getReversed():d=t.reversedDepthBuffer,t.setRenderTarget(n,0,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,r),t.setRenderTarget(n,1,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,a),t.setRenderTarget(n,2,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,o),t.setRenderTarget(n,3,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,A),t.setRenderTarget(n,4,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,l),n.texture.mipmapsAutoUpdate=v,t.setRenderTarget(n,5,s),d&&t.autoClear===!1&&t.clearDepth(),t.render(e,h),t.setRenderTarget(p,c,f),t.xr.enabled=g,n.texture.needsPMREMUpdate=!0}},Sr=class extends Ie{constructor(t=[]){super(),this.isArrayCamera=!0,this.isMultiViewCamera=!1,this.cameras=t,this.perCameraFrustumCulled=!1}};var yo="\\[\\]\\.:\\/",Uc=new RegExp("["+yo+"]","g"),So="[^"+yo+"]",Fc="[^"+yo.replace("\\.","")+"]",Nc=/((?:WC+[\/:])*)/.source.replace("WC",So),Lc=/(WCOD+)?/.source.replace("WCOD",Fc),Dc=/(?:\.(WC+)(?:\[(.+)\])?)?/.source.replace("WC",So),Pc=/\.(WC+)(?:\[(.+)\])?/.source.replace("WC",So),Bc=new RegExp("^"+Nc+Lc+Dc+Pc+"$"),Oc=["material","materials","bones","map"],Wa=class{constructor(t,e,n){let s=n||$t.parseTrackName(e);this._targetGroup=t,this._bindings=t.subscribe_(e,s)}getValue(t,e){this.bind();let n=this._targetGroup.nCachedObjects_,s=this._bindings[n];s!==void 0&&s.getValue(t,e)}setValue(t,e){let n=this._bindings;for(let s=this._targetGroup.nCachedObjects_,r=n.length;s!==r;++s)n[s].setValue(t,e)}bind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,n=t.length;e!==n;++e)t[e].bind()}unbind(){let t=this._bindings;for(let e=this._targetGroup.nCachedObjects_,n=t.length;e!==n;++e)t[e].unbind()}},$t=class i{constructor(t,e,n){this.path=e,this.parsedPath=n||i.parseTrackName(e),this.node=i.findNode(t,this.parsedPath.nodeName),this.rootNode=t,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}static create(t,e,n){return t&&t.isAnimationObjectGroup?new i.Composite(t,e,n):new i(t,e,n)}static sanitizeNodeName(t){return t.replace(/\s/g,"_").replace(Uc,"")}static parseTrackName(t){let e=Bc.exec(t);if(e===null)throw new Error("THREE.PropertyBinding: Cannot parse trackName: "+t);let n={nodeName:e[2],objectName:e[3],objectIndex:e[4],propertyName:e[5],propertyIndex:e[6]},s=n.nodeName&&n.nodeName.lastIndexOf(".");if(s!==void 0&&s!==-1){let r=n.nodeName.substring(s+1);Oc.indexOf(r)!==-1&&(n.nodeName=n.nodeName.substring(0,s),n.objectName=r)}if(n.propertyName===null||n.propertyName.length===0)throw new Error("THREE.PropertyBinding: can not parse propertyName from trackName: "+t);return n}static findNode(t,e){if(e===void 0||e===""||e==="."||e===-1||e===t.name||e===t.uuid)return t;if(t.skeleton){let n=t.skeleton.getBoneByName(e);if(n!==void 0)return n}if(t.children){let n=function(r){for(let a=0;a<r.length;a++){let o=r[a];if(o.name===e||o.uuid===e)return o;let A=n(o.children);if(A)return A}return null},s=n(t.children);if(s)return s}return null}_getValue_unavailable(){}_setValue_unavailable(){}_getValue_direct(t,e){t[e]=this.targetObject[this.propertyName]}_getValue_array(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)t[e++]=n[s]}_getValue_arrayElement(t,e){t[e]=this.resolvedProperty[this.propertyIndex]}_getValue_toArray(t,e){this.resolvedProperty.toArray(t,e)}_setValue_direct(t,e){this.targetObject[this.propertyName]=t[e]}_setValue_direct_setNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.needsUpdate=!0}_setValue_direct_setMatrixWorldNeedsUpdate(t,e){this.targetObject[this.propertyName]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_array(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++]}_setValue_array_setNeedsUpdate(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++];this.targetObject.needsUpdate=!0}_setValue_array_setMatrixWorldNeedsUpdate(t,e){let n=this.resolvedProperty;for(let s=0,r=n.length;s!==r;++s)n[s]=t[e++];this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_arrayElement(t,e){this.resolvedProperty[this.propertyIndex]=t[e]}_setValue_arrayElement_setNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.needsUpdate=!0}_setValue_arrayElement_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty[this.propertyIndex]=t[e],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_fromArray(t,e){this.resolvedProperty.fromArray(t,e)}_setValue_fromArray_setNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.needsUpdate=!0}_setValue_fromArray_setMatrixWorldNeedsUpdate(t,e){this.resolvedProperty.fromArray(t,e),this.targetObject.matrixWorldNeedsUpdate=!0}_getValue_unbound(t,e){this.bind(),this.getValue(t,e)}_setValue_unbound(t,e){this.bind(),this.setValue(t,e)}bind(){let t=this.node,e=this.parsedPath,n=e.objectName,s=e.propertyName,r=e.propertyIndex;if(t||(t=i.findNode(this.rootNode,e.nodeName),this.node=t),this.getValue=this._getValue_unavailable,this.setValue=this._setValue_unavailable,!t){Rt("PropertyBinding: No target node found for track: "+this.path+".");return}if(n){let l=e.objectIndex;switch(n){case"materials":if(!t.material){It("PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.materials){It("PropertyBinding: Can not bind to material.materials as node.material does not have a materials array.",this);return}t=t.material.materials;break;case"bones":if(!t.skeleton){It("PropertyBinding: Can not bind to bones as node does not have a skeleton.",this);return}t=t.skeleton.bones;for(let h=0;h<t.length;h++)if(t[h].name===l){l=h;break}break;case"map":if("map"in t){t=t.map;break}if(!t.material){It("PropertyBinding: Can not bind to material as node does not have a material.",this);return}if(!t.material.map){It("PropertyBinding: Can not bind to material.map as node.material does not have a map.",this);return}t=t.material.map;break;default:if(t[n]===void 0){It("PropertyBinding: Can not bind to objectName of node undefined.",this);return}t=t[n]}if(l!==void 0){if(t[l]===void 0){It("PropertyBinding: Trying to bind to objectIndex of objectName, but is undefined.",this,t);return}t=t[l]}}let a=t[s];if(a===void 0){let l=e.nodeName;It("PropertyBinding: Trying to update property for track: "+l+"."+s+" but it wasn't found.",t);return}let o=this.Versioning.None;this.targetObject=t,t.isMaterial===!0?o=this.Versioning.NeedsUpdate:t.isObject3D===!0&&(o=this.Versioning.MatrixWorldNeedsUpdate);let A=this.BindingType.Direct;if(r!==void 0){if(s==="morphTargetInfluences"){if(!t.geometry){It("PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.",this);return}if(!t.geometry.morphAttributes){It("PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.morphAttributes.",this);return}t.morphTargetDictionary[r]!==void 0&&(r=t.morphTargetDictionary[r])}A=this.BindingType.ArrayElement,this.resolvedProperty=a,this.propertyIndex=r}else a.fromArray!==void 0&&a.toArray!==void 0?(A=this.BindingType.HasFromToArray,this.resolvedProperty=a):Array.isArray(a)?(A=this.BindingType.EntireArray,this.resolvedProperty=a):this.propertyName=s;this.getValue=this.GetterByBindingType[A],this.setValue=this.SetterByBindingTypeAndVersioning[A][o]}unbind(){this.node=null,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}};$t.Composite=Wa;$t.prototype.BindingType={Direct:0,EntireArray:1,ArrayElement:2,HasFromToArray:3};$t.prototype.Versioning={None:0,NeedsUpdate:1,MatrixWorldNeedsUpdate:2};$t.prototype.GetterByBindingType=[$t.prototype._getValue_direct,$t.prototype._getValue_array,$t.prototype._getValue_arrayElement,$t.prototype._getValue_toArray];$t.prototype.SetterByBindingTypeAndVersioning=[[$t.prototype._setValue_direct,$t.prototype._setValue_direct_setNeedsUpdate,$t.prototype._setValue_direct_setMatrixWorldNeedsUpdate],[$t.prototype._setValue_array,$t.prototype._setValue_array_setNeedsUpdate,$t.prototype._setValue_array_setMatrixWorldNeedsUpdate],[$t.prototype._setValue_arrayElement,$t.prototype._setValue_arrayElement_setNeedsUpdate,$t.prototype._setValue_arrayElement_setMatrixWorldNeedsUpdate],[$t.prototype._setValue_fromArray,$t.prototype._setValue_fromArray_setNeedsUpdate,$t.prototype._setValue_fromArray_setMatrixWorldNeedsUpdate]];var Np=new Float32Array(1);var To=class To{constructor(t,e,n,s){this.elements=[1,0,0,1],t!==void 0&&this.set(t,e,n,s)}identity(){return this.set(1,0,0,1),this}fromArray(t,e=0){for(let n=0;n<4;n++)this.elements[n]=t[n+e];return this}set(t,e,n,s){let r=this.elements;return r[0]=t,r[2]=e,r[1]=n,r[3]=s,this}};To.prototype.isMatrix2=!0;var Ha=To;function vo(i,t,e,n){let s=Gc(n);switch(e){case lo:return i*t;case ho:return i*t/s.components*s.byteLength;case Rr:return i*t/s.components*s.byteLength;case pn:return i*t*2/s.components*s.byteLength;case Ir:return i*t*2/s.components*s.byteLength;case co:return i*t*3/s.components*s.byteLength;case Ge:return i*t*4/s.components*s.byteLength;case Cr:return i*t*4/s.components*s.byteLength;case ls:case cs:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*8;case hs:case us:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case Fr:case Lr:return Math.max(i,16)*Math.max(t,8)/4;case Ur:case Nr:return Math.max(i,8)*Math.max(t,8)/2;case Dr:case Pr:case Or:case Gr:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*8;case Br:case ds:case kr:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case Vr:return Math.floor((i+3)/4)*Math.floor((t+3)/4)*16;case zr:return Math.floor((i+4)/5)*Math.floor((t+3)/4)*16;case Wr:return Math.floor((i+4)/5)*Math.floor((t+4)/5)*16;case Hr:return Math.floor((i+5)/6)*Math.floor((t+4)/5)*16;case Yr:return Math.floor((i+5)/6)*Math.floor((t+5)/6)*16;case Xr:return Math.floor((i+7)/8)*Math.floor((t+4)/5)*16;case Zr:return Math.floor((i+7)/8)*Math.floor((t+5)/6)*16;case qr:return Math.floor((i+7)/8)*Math.floor((t+7)/8)*16;case Jr:return Math.floor((i+9)/10)*Math.floor((t+4)/5)*16;case Kr:return Math.floor((i+9)/10)*Math.floor((t+5)/6)*16;case Qr:return Math.floor((i+9)/10)*Math.floor((t+7)/8)*16;case jr:return Math.floor((i+9)/10)*Math.floor((t+9)/10)*16;case $r:return Math.floor((i+11)/12)*Math.floor((t+9)/10)*16;case ta:return Math.floor((i+11)/12)*Math.floor((t+11)/12)*16;case ea:case na:case ia:return Math.ceil(i/4)*Math.ceil(t/4)*16;case sa:case ra:return Math.ceil(i/4)*Math.ceil(t/4)*8;case fs:case aa:return Math.ceil(i/4)*Math.ceil(t/4)*16}throw new Error(`Unable to determine texture byte length for ${e} format.`)}function Gc(i){switch(i){case ve:case ro:return{byteLength:1,components:1};case Li:case ao:case an:return{byteLength:2,components:1};case Tr:case wr:return{byteLength:2,components:4};case Oe:case Er:case rn:return{byteLength:4,components:1};case oo:case Ao:return{byteLength:4,components:3}}throw new Error(`THREE.TextureUtils: Unknown texture type ${i}.`)}typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("register",{detail:{revision:"187"}}));typeof window<"u"&&(window.__THREE__?Rt("WARNING: Multiple instances of Three.js being imported."):window.__THREE__="187");function Il(){let i=null,t=!1,e=null,n=null;function s(r,a){n=i.requestAnimationFrame(s),e(r,a)}return{start:function(){t!==!0&&e!==null&&i!==null&&(n=i.requestAnimationFrame(s),t=!0)},stop:function(){i!==null&&i.cancelAnimationFrame(n),t=!1},setAnimationLoop:function(r){e=r},setContext:function(r){i=r}}}function Vc(i){let t=new WeakMap;function e(o,A){let l=o.array,h=o.usage,p=l.byteLength,c=i.createBuffer();i.bindBuffer(A,c),i.bufferData(A,l,h),o.onUploadCallback();let f;if(l instanceof Float32Array)f=i.FLOAT;else if(typeof Float16Array<"u"&&l instanceof Float16Array)f=i.HALF_FLOAT;else if(l instanceof Uint16Array)o.isFloat16BufferAttribute?f=i.HALF_FLOAT:f=i.UNSIGNED_SHORT;else if(l instanceof Int16Array)f=i.SHORT;else if(l instanceof Uint32Array)f=i.UNSIGNED_INT;else if(l instanceof Int32Array)f=i.INT;else if(l instanceof Int8Array)f=i.BYTE;else if(l instanceof Uint8Array)f=i.UNSIGNED_BYTE;else if(l instanceof Uint8ClampedArray)f=i.UNSIGNED_BYTE;else throw new Error("THREE.WebGLAttributes: Unsupported buffer data format: "+l);return{buffer:c,type:f,bytesPerElement:l.BYTES_PER_ELEMENT,version:o.version,size:p}}function n(o,A,l){let h=A.array,p=A.updateRanges;if(i.bindBuffer(l,o),p.length===0)i.bufferSubData(l,0,h);else{p.sort((f,g)=>f.start-g.start);let c=0;for(let f=1;f<p.length;f++){let g=p[c],v=p[f];v.start<=g.start+g.count+1?g.count=Math.max(g.count,v.start+v.count-g.start):(++c,p[c]=v)}p.length=c+1;for(let f=0,g=p.length;f<g;f++){let v=p[f];i.bufferSubData(l,v.start*h.BYTES_PER_ELEMENT,h,v.start,v.count)}A.clearUpdateRanges()}A.onUploadCallback()}function s(o){return o.isInterleavedBufferAttribute&&(o=o.data),t.get(o)}function r(o){o.isInterleavedBufferAttribute&&(o=o.data);let A=t.get(o);A&&(i.deleteBuffer(A.buffer),t.delete(o))}function a(o,A){if(o.isInterleavedBufferAttribute&&(o=o.data),o.isGLBufferAttribute){let h=t.get(o);(!h||h.version<o.version)&&t.set(o,{buffer:o.buffer,type:o.type,bytesPerElement:o.elementSize,version:o.version});return}let l=t.get(o);if(l===void 0)t.set(o,e(o,A));else if(l.version<o.version){if(l.size!==o.array.byteLength)throw new Error("THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.");n(l.buffer,o,A),l.version=o.version}}return{get:s,remove:r,update:a}}var zc=`#ifdef USE_ALPHAHASH
	if ( diffuseColor.a < getAlphaHashThreshold( vPosition ) ) discard;
#endif`,Wc=`#ifdef USE_ALPHAHASH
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
#endif`,Hc=`#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).g;
#endif`,Yc=`#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,Xc=`#ifdef USE_ALPHATEST
	#ifdef ALPHA_TO_COVERAGE
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`,Zc=`#ifdef USE_ALPHATEST
	uniform float alphaTest;
#endif`,qc=`#ifdef USE_AOMAP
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
#endif`,Jc=`#ifdef USE_AOMAP
	uniform sampler2D aoMap;
	uniform float aoMapIntensity;
#endif`,Kc=`#ifdef USE_BATCHING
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
#endif`,Qc=`#ifdef USE_BATCHING
	mat4 batchingMatrix = getBatchingMatrix( getIndirectIndex( gl_DrawID ) );
#endif`,jc=`vec3 transformed = vec3( position );
#ifdef USE_ALPHAHASH
	vPosition = vec3( position );
#endif`,$c=`vec3 objectNormal = vec3( normal );
#ifdef USE_TANGENT
	vec3 objectTangent = vec3( tangent.xyz );
#endif`,th=`float G_BlinnPhong_Implicit( ) {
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
} // validated`,eh=`#ifdef USE_IRIDESCENCE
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
#endif`,nh=`#ifdef USE_BUMPMAP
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
#endif`,ih=`#if NUM_CLIPPING_PLANES > 0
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
#endif`,sh=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
	uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];
#endif`,rh=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
#endif`,ah=`#if NUM_CLIPPING_PLANES > 0
	vClipPosition = - mvPosition.xyz;
#endif`,oh=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	diffuseColor *= vColor;
#endif`,Ah=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#endif`,lh=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	varying vec4 vColor;
#endif`,ch=`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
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
#endif`,hh=`#define PI 3.141592653589793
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
} // validated`,uh=`vec3 transformedNormal = objectNormal;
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
#endif`,dh=`#ifdef USE_DISPLACEMENTMAP
	uniform sampler2D displacementMap;
	uniform float displacementScale;
	uniform float displacementBias;
#endif`,fh=`#ifdef USE_DISPLACEMENTMAP
	transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );
#endif`,ph=`#ifdef USE_EMISSIVEMAP
	vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
	#ifdef DECODE_VIDEO_TEXTURE_EMISSIVE
		emissiveColor = sRGBTransferEOTF( emissiveColor );
	#endif
	totalEmissiveRadiance *= emissiveColor.rgb;
#endif`,mh=`#ifdef USE_EMISSIVEMAP
	uniform sampler2D emissiveMap;
#endif`,gh="gl_FragColor = linearToOutputTexel( gl_FragColor );",xh=`vec4 LinearTransferOETF( in vec4 value ) {
	return value;
}
vec4 sRGBTransferEOTF( in vec4 value ) {
	return vec4( mix( pow( value.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), value.rgb * 0.0773993808, vec3( lessThanEqual( value.rgb, vec3( 0.04045 ) ) ) ), value.a );
}
vec4 sRGBTransferOETF( in vec4 value ) {
	return vec4( mix( pow( value.rgb, vec3( 0.41666 ) ) * 1.055 - vec3( 0.055 ), value.rgb * 12.92, vec3( lessThanEqual( value.rgb, vec3( 0.0031308 ) ) ) ), value.a );
}`,yh=`#ifdef USE_ENVMAP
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
#endif`,Sh=`#ifdef USE_ENVMAP
	uniform float envMapIntensity;
	uniform mat3 envMapRotation;
	uniform samplerCube envMap;
	#ifdef ENVMAP_TYPE_PMREM
		float roughnessToMip( const in float roughness ) {
			float r = clamp( roughness, 0.0, 1.0 );
			return ENVMAP_MAX_LOD * r * ( 2.0 - r );
		}
	#endif
#endif`,vh=`#ifdef USE_ENVMAP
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
#endif`,Mh=`#ifdef USE_ENVMAP
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		
		varying vec3 vWorldPosition;
	#else
		varying vec3 vReflect;
		uniform float refractionRatio;
	#endif
#endif`,_h=`#ifdef USE_ENVMAP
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
#endif`,bh=`#ifdef USE_FOG
	vFogDepth = - mvPosition.z;
#endif`,Eh=`#ifdef USE_FOG
	varying float vFogDepth;
#endif`,Th=`#ifdef USE_FOG
	#ifdef FOG_EXP2
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
	#else
		float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
	#endif
	gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`,wh=`#ifdef USE_FOG
	uniform vec3 fogColor;
	varying float vFogDepth;
	#ifdef FOG_EXP2
		uniform float fogDensity;
	#else
		uniform float fogNear;
		uniform float fogFar;
	#endif
#endif`,Rh=`#ifdef USE_GRADIENTMAP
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
}`,Ih=`#ifdef USE_LIGHTMAP
	uniform sampler2D lightMap;
	uniform float lightMapIntensity;
#endif`,Ch=`LambertMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularStrength = specularStrength;`,Uh=`varying vec3 vViewPosition;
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
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Lambert`,Fh=`uniform bool receiveShadow;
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
#include <lightprobes_pars_fragment>`,Nh=`#ifdef USE_ENVMAP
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
#endif`,Lh=`ToonMaterial material;
material.diffuseColor = diffuseColor.rgb;`,Dh=`varying vec3 vViewPosition;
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
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon`,Ph=`BlinnPhongMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularColor = specular;
material.specularShininess = shininess;
material.specularStrength = specularStrength;`,Bh=`varying vec3 vViewPosition;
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
#define RE_IndirectDiffuse		RE_IndirectDiffuse_BlinnPhong`,Oh=`PhysicalMaterial material;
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
#endif`,Gh=`uniform sampler2D dfgLUT;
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
}`,kh=`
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
#endif`,Vh=`#if defined( RE_IndirectDiffuse )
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
#endif`,zh=`#if defined( RE_IndirectDiffuse )
	#if defined( LAMBERT ) || defined( PHONG )
		irradiance += iblIrradiance;
	#endif
	RE_IndirectDiffuse( irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif
#if defined( RE_IndirectSpecular )
	RE_IndirectSpecular( radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif`,Wh=`#if NUM_LIGHT_PROBE_GRIDS > 0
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
#endif`,Hh=`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	gl_FragDepth = vIsPerspective == 0.0 ? gl_FragCoord.z : log2( vFragDepth ) * logDepthBufFC * 0.5;
#endif`,Yh=`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	uniform float logDepthBufFC;
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,Xh=`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,Zh=`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	vFragDepth = 1.0 + gl_Position.w;
	vIsPerspective = float( isPerspectiveMatrix( projectionMatrix ) );
#endif`,qh=`#ifdef USE_MAP
	vec4 sampledDiffuseColor = texture2D( map, vMapUv );
	#ifdef DECODE_VIDEO_TEXTURE
		sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
	#endif
	diffuseColor *= sampledDiffuseColor;
#endif`,Jh=`#ifdef USE_MAP
	uniform sampler2D map;
#endif`,Kh=`#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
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
#endif`,Qh=`#if defined( USE_POINTS_UV )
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
#endif`,jh=`float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
	vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv );
	metalnessFactor *= texelMetalness.b;
#endif`,$h=`#ifdef USE_METALNESSMAP
	uniform sampler2D metalnessMap;
#endif`,tu=`#ifdef USE_INSTANCING_MORPH
	float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	float morphTargetBaseInfluence = texelFetch( morphTexture, ivec2( 0, gl_InstanceID ), 0 ).r;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		morphTargetInfluences[i] =  texelFetch( morphTexture, ivec2( i + 1, gl_InstanceID ), 0 ).r;
	}
#endif`,eu=`#if defined( USE_MORPHCOLORS )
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
#endif`,nu=`#ifdef USE_MORPHNORMALS
	objectNormal *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) objectNormal += getMorph( gl_VertexID, i, 1 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,iu=`#ifdef USE_MORPHTARGETS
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
#endif`,su=`#ifdef USE_MORPHTARGETS
	transformed *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) transformed += getMorph( gl_VertexID, i, 0 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,ru=`float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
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
vec3 nonPerturbedNormal = normal;`,au=`#ifdef USE_NORMALMAP_OBJECTSPACE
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
#endif`,ou=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,Au=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,lu=`#ifndef FLAT_SHADED
	vNormal = normalize( transformedNormal );
	#ifdef USE_TANGENT
		vTangent = normalize( transformedTangent );
		vBitangent = normalize( cross( vNormal, vTangent ) * tangent.w );
		#ifdef FLIP_SIDED
			vBitangent = - vBitangent;
		#endif
	#endif
#endif`,cu=`#ifdef USE_NORMALMAP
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
#endif`,hu=`#ifdef USE_CLEARCOAT
	vec3 clearcoatNormal = nonPerturbedNormal;
#endif`,uu=`#ifdef USE_CLEARCOAT_NORMALMAP
	vec3 clearcoatMapN = texture2D( clearcoatNormalMap, vClearcoatNormalMapUv ).xyz * 2.0 - 1.0;
	clearcoatMapN.xy *= clearcoatNormalScale;
	clearcoatNormal = normalize( tbn2 * clearcoatMapN );
#endif`,du=`#ifdef USE_CLEARCOATMAP
	uniform sampler2D clearcoatMap;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform sampler2D clearcoatNormalMap;
	uniform vec2 clearcoatNormalScale;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform sampler2D clearcoatRoughnessMap;
#endif`,fu=`#ifdef USE_IRIDESCENCEMAP
	uniform sampler2D iridescenceMap;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform sampler2D iridescenceThicknessMap;
#endif`,pu=`#ifdef OPAQUE
diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
diffuseColor.a *= material.transmissionAlpha;
#endif
gl_FragColor = vec4( outgoingLight, diffuseColor.a );`,mu=`vec3 packNormalToRGB( const in vec3 normal ) {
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
}`,gu=`#ifdef PREMULTIPLIED_ALPHA
	gl_FragColor.rgb *= gl_FragColor.a;
#endif`,xu=`vec4 mvPosition = vec4( transformed, 1.0 );
#ifdef USE_BATCHING
	mvPosition = batchingMatrix * mvPosition;
#endif
#ifdef USE_INSTANCING
	mvPosition = instanceMatrix * mvPosition;
#endif
mvPosition = modelViewMatrix * mvPosition;
gl_Position = projectionMatrix * mvPosition;`,yu=`#ifdef DITHERING
	gl_FragColor.rgb = dithering( gl_FragColor.rgb );
#endif`,Su=`#ifdef DITHERING
	vec3 dithering( vec3 color ) {
		float grid_position = rand( gl_FragCoord.xy );
		vec3 dither_shift_RGB = vec3( 0.25 / 255.0, -0.25 / 255.0, 0.25 / 255.0 );
		dither_shift_RGB = mix( 2.0 * dither_shift_RGB, -2.0 * dither_shift_RGB, grid_position );
		return color + dither_shift_RGB;
	}
#endif`,vu=`float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
	vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
	roughnessFactor *= texelRoughness.g;
#endif`,Mu=`#ifdef USE_ROUGHNESSMAP
	uniform sampler2D roughnessMap;
#endif`,_u=`#if NUM_SPOT_LIGHT_COORDS > 0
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
#endif`,bu=`#if NUM_SPOT_LIGHT_COORDS > 0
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
#endif`,Eu=`#if ( defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 0 || NUM_SUN_LIGHT_SHADOWS > 0 || NUM_POINT_LIGHT_SHADOWS > 0 ) ) || ( NUM_SPOT_LIGHT_COORDS > 0 )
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
#endif`,Tu=`float getShadowMask() {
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
}`,wu=`#ifdef USE_SKINNING
	mat4 boneMatX = getBoneMatrix( skinIndex.x );
	mat4 boneMatY = getBoneMatrix( skinIndex.y );
	mat4 boneMatZ = getBoneMatrix( skinIndex.z );
	mat4 boneMatW = getBoneMatrix( skinIndex.w );
#endif`,Ru=`#ifdef USE_SKINNING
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
#endif`,Iu=`#ifdef USE_SKINNING
	vec4 skinVertex = bindMatrix * vec4( transformed, 1.0 );
	vec4 skinned = vec4( 0.0 );
	skinned += boneMatX * skinVertex * skinWeight.x;
	skinned += boneMatY * skinVertex * skinWeight.y;
	skinned += boneMatZ * skinVertex * skinWeight.z;
	skinned += boneMatW * skinVertex * skinWeight.w;
	transformed = ( bindMatrixInverse * skinned ).xyz;
#endif`,Cu=`#ifdef USE_SKINNING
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
#endif`,Uu=`float specularStrength;
#ifdef USE_SPECULARMAP
	vec4 texelSpecular = texture2D( specularMap, vSpecularMapUv );
	specularStrength = texelSpecular.r;
#else
	specularStrength = 1.0;
#endif`,Fu=`#ifdef USE_SPECULARMAP
	uniform sampler2D specularMap;
#endif`,Nu=`#if defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif`,Lu=`#ifndef saturate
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
vec3 CustomToneMapping( vec3 color ) { return color; }`,Du=`#ifdef USE_TRANSMISSION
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
#endif`,Pu=`#ifdef USE_TRANSMISSION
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
#endif`,Bu=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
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
#endif`,Ou=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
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
#endif`,Gu=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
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
#endif`,ku=`#if defined( USE_ENVMAP ) || defined( DISTANCE ) || defined ( USE_SHADOWMAP ) || defined ( USE_TRANSMISSION ) || NUM_SPOT_LIGHT_COORDS > 0
	vec4 worldPosition = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING
		worldPosition = batchingMatrix * worldPosition;
	#endif
	#ifdef USE_INSTANCING
		worldPosition = instanceMatrix * worldPosition;
	#endif
	worldPosition = modelMatrix * worldPosition;
#endif`,Vu=`varying vec2 vUv;
uniform mat3 uvTransform;
void main() {
	vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,zu=`uniform sampler2D t2D;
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
}`,Wu=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,Hu=`uniform float backgroundBlurriness;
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
}`,Yu=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,Xu=`uniform samplerCube tCube;
uniform float tFlip;
uniform float opacity;
varying vec3 vWorldDirection;
void main() {
	vec4 texColor = textureCube( tCube, vec3( tFlip * vWorldDirection.x, vWorldDirection.yz ) );
	gl_FragColor = texColor;
	gl_FragColor.a *= opacity;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,Zu=`#include <common>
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
}`,qu=`#if DEPTH_PACKING == 3200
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
}`,Ju=`#define DISTANCE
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
}`,Ku=`#define DISTANCE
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
}`,Qu=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
}`,ju=`uniform sampler2D tEquirect;
varying vec3 vWorldDirection;
#include <common>
void main() {
	vec3 direction = normalize( vWorldDirection );
	vec2 sampleUV = equirectUv( direction );
	gl_FragColor = texture2D( tEquirect, sampleUV );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,$u=`uniform float scale;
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
}`,td=`uniform vec3 diffuse;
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
}`,ed=`#include <common>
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
}`,nd=`uniform vec3 diffuse;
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
}`,id=`#define LAMBERT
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
}`,sd=`#define LAMBERT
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
}`,rd=`#define MATCAP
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
}`,ad=`#define MATCAP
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
}`,od=`#define NORMAL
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
}`,Ad=`#define NORMAL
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
}`,ld=`#define PHONG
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
}`,cd=`#define PHONG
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
}`,hd=`#define STANDARD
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
}`,ud=`#define STANDARD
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
}`,dd=`#define TOON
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
}`,fd=`#define TOON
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
}`,pd=`uniform float size;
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
}`,md=`uniform vec3 diffuse;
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
}`,gd=`#include <common>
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
}`,xd=`uniform vec3 color;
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
}`,yd=`uniform float rotation;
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
}`,Sd=`uniform vec3 diffuse;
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
}`,Bt={alphahash_fragment:zc,alphahash_pars_fragment:Wc,alphamap_fragment:Hc,alphamap_pars_fragment:Yc,alphatest_fragment:Xc,alphatest_pars_fragment:Zc,aomap_fragment:qc,aomap_pars_fragment:Jc,batching_pars_vertex:Kc,batching_vertex:Qc,begin_vertex:jc,beginnormal_vertex:$c,bsdfs:th,iridescence_fragment:eh,bumpmap_pars_fragment:nh,clipping_planes_fragment:ih,clipping_planes_pars_fragment:sh,clipping_planes_pars_vertex:rh,clipping_planes_vertex:ah,color_fragment:oh,color_pars_fragment:Ah,color_pars_vertex:lh,color_vertex:ch,common:hh,defaultnormal_vertex:uh,displacementmap_pars_vertex:dh,displacementmap_vertex:fh,emissivemap_fragment:ph,emissivemap_pars_fragment:mh,colorspace_fragment:gh,colorspace_pars_fragment:xh,envmap_fragment:yh,envmap_common_pars_fragment:Sh,envmap_pars_fragment:vh,envmap_pars_vertex:Mh,envmap_physical_pars_fragment:Nh,envmap_vertex:_h,fog_vertex:bh,fog_pars_vertex:Eh,fog_fragment:Th,fog_pars_fragment:wh,gradientmap_pars_fragment:Rh,lightmap_pars_fragment:Ih,lights_lambert_fragment:Ch,lights_lambert_pars_fragment:Uh,lights_pars_begin:Fh,lights_toon_fragment:Lh,lights_toon_pars_fragment:Dh,lights_phong_fragment:Ph,lights_phong_pars_fragment:Bh,lights_physical_fragment:Oh,lights_physical_pars_fragment:Gh,lights_fragment_begin:kh,lights_fragment_maps:Vh,lights_fragment_end:zh,lightprobes_pars_fragment:Wh,logdepthbuf_fragment:Hh,logdepthbuf_pars_fragment:Yh,logdepthbuf_pars_vertex:Xh,logdepthbuf_vertex:Zh,map_fragment:qh,map_pars_fragment:Jh,map_particle_fragment:Kh,map_particle_pars_fragment:Qh,metalnessmap_fragment:jh,metalnessmap_pars_fragment:$h,morphinstance_vertex:tu,morphcolor_vertex:eu,morphnormal_vertex:nu,morphtarget_pars_vertex:iu,morphtarget_vertex:su,normal_fragment_begin:ru,normal_fragment_maps:au,normal_pars_fragment:ou,normal_pars_vertex:Au,normal_vertex:lu,normalmap_pars_fragment:cu,clearcoat_normal_fragment_begin:hu,clearcoat_normal_fragment_maps:uu,clearcoat_pars_fragment:du,iridescence_pars_fragment:fu,opaque_fragment:pu,packing:mu,premultiplied_alpha_fragment:gu,project_vertex:xu,dithering_fragment:yu,dithering_pars_fragment:Su,roughnessmap_fragment:vu,roughnessmap_pars_fragment:Mu,shadowmap_pars_fragment:_u,shadowmap_pars_vertex:bu,shadowmap_vertex:Eu,shadowmask_pars_fragment:Tu,skinbase_vertex:wu,skinning_pars_vertex:Ru,skinning_vertex:Iu,skinnormal_vertex:Cu,specularmap_fragment:Uu,specularmap_pars_fragment:Fu,tonemapping_fragment:Nu,tonemapping_pars_fragment:Lu,transmission_fragment:Du,transmission_pars_fragment:Pu,uv_pars_fragment:Bu,uv_pars_vertex:Ou,uv_vertex:Gu,worldpos_vertex:ku,background_vert:Vu,background_frag:zu,backgroundCube_vert:Wu,backgroundCube_frag:Hu,cube_vert:Yu,cube_frag:Xu,depth_vert:Zu,depth_frag:qu,distance_vert:Ju,distance_frag:Ku,equirect_vert:Qu,equirect_frag:ju,linedashed_vert:$u,linedashed_frag:td,meshbasic_vert:ed,meshbasic_frag:nd,meshlambert_vert:id,meshlambert_frag:sd,meshmatcap_vert:rd,meshmatcap_frag:ad,meshnormal_vert:od,meshnormal_frag:Ad,meshphong_vert:ld,meshphong_frag:cd,meshphysical_vert:hd,meshphysical_frag:ud,meshtoon_vert:dd,meshtoon_frag:fd,points_vert:pd,points_frag:md,shadow_vert:gd,shadow_frag:xd,sprite_vert:yd,sprite_frag:Sd},dt={common:{diffuse:{value:new Ot(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new Ct},alphaMap:{value:null},alphaMapTransform:{value:new Ct},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new Ct}},envmap:{envMap:{value:null},envMapRotation:{value:new Ct},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98},dfgLUT:{value:null}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new Ct}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new Ct}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new Ct},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new Ct},normalScale:{value:new Ht(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new Ct},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new Ct}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new Ct}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new Ct}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new Ot(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},sunLights:{value:[],properties:{direction:{},color:{}}},sunLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},sunShadowMatrix:{value:[]},sunShadowCascade:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null},probesSH:{value:[]},probesMin:{value:[]},probesMax:{value:[]},probesResolution:{value:[]}},points:{diffuse:{value:new Ot(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new Ct},alphaTest:{value:0},uvTransform:{value:new Ct}},sprite:{diffuse:{value:new Ot(16777215)},opacity:{value:1},center:{value:new Ht(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new Ct},alphaMap:{value:null},alphaMapTransform:{value:new Ct},alphaTest:{value:0}}},gn={basic:{uniforms:Te([dt.common,dt.specularmap,dt.envmap,dt.aomap,dt.lightmap,dt.fog]),vertexShader:Bt.meshbasic_vert,fragmentShader:Bt.meshbasic_frag},lambert:{uniforms:Te([dt.common,dt.specularmap,dt.envmap,dt.aomap,dt.lightmap,dt.emissivemap,dt.bumpmap,dt.normalmap,dt.displacementmap,dt.fog,dt.lights,{emissive:{value:new Ot(0)},envMapIntensity:{value:1}}]),vertexShader:Bt.meshlambert_vert,fragmentShader:Bt.meshlambert_frag},phong:{uniforms:Te([dt.common,dt.specularmap,dt.envmap,dt.aomap,dt.lightmap,dt.emissivemap,dt.bumpmap,dt.normalmap,dt.displacementmap,dt.fog,dt.lights,{emissive:{value:new Ot(0)},specular:{value:new Ot(1118481)},shininess:{value:30},envMapIntensity:{value:1}}]),vertexShader:Bt.meshphong_vert,fragmentShader:Bt.meshphong_frag},standard:{uniforms:Te([dt.common,dt.envmap,dt.aomap,dt.lightmap,dt.emissivemap,dt.bumpmap,dt.normalmap,dt.displacementmap,dt.roughnessmap,dt.metalnessmap,dt.fog,dt.lights,{emissive:{value:new Ot(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:Bt.meshphysical_vert,fragmentShader:Bt.meshphysical_frag},toon:{uniforms:Te([dt.common,dt.aomap,dt.lightmap,dt.emissivemap,dt.bumpmap,dt.normalmap,dt.displacementmap,dt.gradientmap,dt.fog,dt.lights,{emissive:{value:new Ot(0)}}]),vertexShader:Bt.meshtoon_vert,fragmentShader:Bt.meshtoon_frag},matcap:{uniforms:Te([dt.common,dt.bumpmap,dt.normalmap,dt.displacementmap,dt.fog,{matcap:{value:null}}]),vertexShader:Bt.meshmatcap_vert,fragmentShader:Bt.meshmatcap_frag},points:{uniforms:Te([dt.points,dt.fog]),vertexShader:Bt.points_vert,fragmentShader:Bt.points_frag},dashed:{uniforms:Te([dt.common,dt.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:Bt.linedashed_vert,fragmentShader:Bt.linedashed_frag},depth:{uniforms:Te([dt.common,dt.displacementmap]),vertexShader:Bt.depth_vert,fragmentShader:Bt.depth_frag},normal:{uniforms:Te([dt.common,dt.bumpmap,dt.normalmap,dt.displacementmap,{opacity:{value:1}}]),vertexShader:Bt.meshnormal_vert,fragmentShader:Bt.meshnormal_frag},sprite:{uniforms:Te([dt.sprite,dt.fog]),vertexShader:Bt.sprite_vert,fragmentShader:Bt.sprite_frag},background:{uniforms:{uvTransform:{value:new Ct},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:Bt.background_vert,fragmentShader:Bt.background_frag},backgroundCube:{uniforms:{envMap:{value:null},backgroundBlurriness:{value:0},backgroundIntensity:{value:1},backgroundRotation:{value:new Ct}},vertexShader:Bt.backgroundCube_vert,fragmentShader:Bt.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:Bt.cube_vert,fragmentShader:Bt.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:Bt.equirect_vert,fragmentShader:Bt.equirect_frag},distance:{uniforms:Te([dt.common,dt.displacementmap,{referencePosition:{value:new G},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:Bt.distance_vert,fragmentShader:Bt.distance_frag},shadow:{uniforms:Te([dt.lights,dt.fog,{color:{value:new Ot(0)},opacity:{value:1}}]),vertexShader:Bt.shadow_vert,fragmentShader:Bt.shadow_frag}};gn.physical={uniforms:Te([gn.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new Ct},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new Ct},clearcoatNormalScale:{value:new Ht(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new Ct},diffuseRoughness:{value:0},diffuseRoughnessMap:{value:null},diffuseRoughnessMapTransform:{value:new Ct},dispersion:{value:0},retroreflectivity:{value:0},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new Ct},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new Ct},sheen:{value:0},sheenColor:{value:new Ot(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new Ct},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new Ct},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new Ct},transmissionSamplerSize:{value:new Ht},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new Ct},attenuationDistance:{value:0},attenuationColor:{value:new Ot(0)},specularColor:{value:new Ot(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new Ct},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new Ct},anisotropyVector:{value:new Ht},anisotropyMap:{value:null},anisotropyMapTransform:{value:new Ct}}]),vertexShader:Bt.meshphysical_vert,fragmentShader:Bt.meshphysical_frag};var Aa={r:0,b:0,g:0},vd=new re,Cl=new Ct;Cl.set(-1,0,0,0,1,0,0,0,1);function Md(i,t,e,n,s,r){let a=new Ot(0),o=s===!0?0:1,A,l,h=null,p=0,c=null;function f(S){let I=S.isScene===!0?S.background:null;if(I&&I.isTexture){let b=S.backgroundBlurriness>0;I=t.get(I,b)}return I}function g(S){let I=!1,b=f(S);b===null?d(a,o):b&&b.isColor&&(d(b,1),I=!0);let T=i.xr.getEnvironmentBlendMode();T==="additive"?e.buffers.color.setClear(0,0,0,1,r):T==="alpha-blend"&&e.buffers.color.setClear(0,0,0,0,r),(i.autoClear||I)&&(e.buffers.depth.setTest(!0),e.buffers.depth.setMask(!0),e.buffers.color.setMask(!0),i.clear(i.autoClearColor,i.autoClearDepth,i.autoClearStencil))}function v(S,I){let b=f(I);b&&b.isCubeTexture?(l===void 0&&(l=new Ue(new Ri(1,1,1),new dn({name:"BackgroundCubeMaterial",uniforms:Ai(gn.backgroundCube.uniforms),vertexShader:gn.backgroundCube.vertexShader,fragmentShader:gn.backgroundCube.fragmentShader,side:Fe,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),l.geometry.deleteAttribute("normal"),l.geometry.deleteAttribute("uv"),l.onBeforeRender=function(T,E,m){this.matrixWorld.copyPosition(m.matrixWorld)},Object.defineProperty(l.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),n.update(l)),l.material.uniforms.envMap.value=b,l.material.uniforms.backgroundBlurriness.value=I.backgroundBlurriness,l.material.uniforms.backgroundIntensity.value=I.backgroundIntensity,l.material.uniforms.backgroundRotation.value.setFromMatrix4(vd.makeRotationFromEuler(I.backgroundRotation)).transpose(),b.isRenderTargetTexture===!1&&l.material.uniforms.backgroundRotation.value.premultiply(Cl),l.material.toneMapped=zt.getTransfer(b.colorSpace)!==Zt,(h!==b||p!==b.version||c!==i.toneMapping)&&(l.material.needsUpdate=!0,h=b,p=b.version,c=i.toneMapping),l.layers.enableAll(),S.unshift(l,l.geometry,l.material,0,0,null)):b&&b.isTexture&&(A===void 0&&(A=new Ue(new Rn(2,2),new dn({name:"BackgroundMaterial",uniforms:Ai(gn.background.uniforms),vertexShader:gn.background.vertexShader,fragmentShader:gn.background.fragmentShader,side:Xn,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),A.geometry.deleteAttribute("normal"),Object.defineProperty(A.material,"map",{get:function(){return this.uniforms.t2D.value}}),n.update(A)),A.material.uniforms.t2D.value=b,A.material.uniforms.backgroundIntensity.value=I.backgroundIntensity,A.material.toneMapped=zt.getTransfer(b.colorSpace)!==Zt,b.matrixAutoUpdate===!0&&b.updateMatrix(),A.material.uniforms.uvTransform.value.copy(b.matrix),(h!==b||p!==b.version||c!==i.toneMapping)&&(A.material.needsUpdate=!0,h=b,p=b.version,c=i.toneMapping),A.layers.enableAll(),S.unshift(A,A.geometry,A.material,0,0,null))}function d(S,I){S.getRGB(Aa,xo(i)),e.buffers.color.setClear(Aa.r,Aa.g,Aa.b,I,r)}function u(){l!==void 0&&(l.geometry.dispose(),l.material.dispose(),l=void 0),A!==void 0&&(A.geometry.dispose(),A.material.dispose(),A=void 0)}return{getClearColor:function(){return a},setClearColor:function(S,I=1){a.set(S),o=I,d(a,o)},getClearAlpha:function(){return o},setClearAlpha:function(S){o=S,d(a,o)},render:g,addToRenderList:v,dispose:u}}function _d(i,t){let e=i.getParameter(i.MAX_VERTEX_ATTRIBS),n={},s=c(null),r=s,a=!1;function o(U,B,V,C,W){let K=!1,z=p(U,C,V,B);r!==z&&(r=z,l(r.object)),K=f(U,C,V,W),K&&g(U,C,V,W),W!==null&&t.update(W,i.ELEMENT_ARRAY_BUFFER),(K||a)&&(a=!1,b(U,B,V,C),W!==null&&i.bindBuffer(i.ELEMENT_ARRAY_BUFFER,t.get(W).buffer))}function A(){return i.createVertexArray()}function l(U){return i.bindVertexArray(U)}function h(U){return i.deleteVertexArray(U)}function p(U,B,V,C){let W=C.wireframe===!0,K=n[B.id];K===void 0&&(K={},n[B.id]=K);let z=U.isInstancedMesh===!0?U.id:0,et=K[z];et===void 0&&(et={},K[z]=et);let Y=et[V.id];Y===void 0&&(Y={},et[V.id]=Y);let j=Y[W];return j===void 0&&(j=c(A()),Y[W]=j),j}function c(U){let B=[],V=[],C=[];for(let W=0;W<e;W++)B[W]=0,V[W]=0,C[W]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:B,enabledAttributes:V,attributeDivisors:C,object:U,attributes:{},index:null}}function f(U,B,V,C){let W=r.attributes,K=B.attributes,z=0,et=V.getAttributes();for(let Y in et)if(et[Y].location>=0){let $=W[Y],vt=K[Y];if(vt===void 0&&(Y==="instanceMatrix"&&U.instanceMatrix&&(vt=U.instanceMatrix),Y==="instanceColor"&&U.instanceColor&&(vt=U.instanceColor)),$===void 0||$.attribute!==vt||vt&&$.data!==vt.data)return!0;z++}return r.attributesNum!==z||r.index!==C}function g(U,B,V,C){let W={},K=B.attributes,z=0,et=V.getAttributes();for(let Y in et)if(et[Y].location>=0){let $=K[Y];$===void 0&&(Y==="instanceMatrix"&&U.instanceMatrix&&($=U.instanceMatrix),Y==="instanceColor"&&U.instanceColor&&($=U.instanceColor));let vt={};vt.attribute=$,$&&$.data&&(vt.data=$.data),W[Y]=vt,z++}r.attributes=W,r.attributesNum=z,r.index=C}function v(){let U=r.newAttributes;for(let B=0,V=U.length;B<V;B++)U[B]=0}function d(U){u(U,0)}function u(U,B){let V=r.newAttributes,C=r.enabledAttributes,W=r.attributeDivisors;V[U]=1,C[U]===0&&(i.enableVertexAttribArray(U),C[U]=1),W[U]!==B&&(i.vertexAttribDivisor(U,B),W[U]=B)}function S(){let U=r.newAttributes,B=r.enabledAttributes;for(let V=0,C=B.length;V<C;V++)B[V]!==U[V]&&(i.disableVertexAttribArray(V),B[V]=0)}function I(U,B,V,C,W,K,z){z===!0?i.vertexAttribIPointer(U,B,V,W,K):i.vertexAttribPointer(U,B,V,C,W,K)}function b(U,B,V,C){v();let W=C.attributes,K=V.getAttributes(),z=B.defaultAttributeValues;for(let et in K){let Y=K[et];if(Y.location>=0){let j=W[et];if(j===void 0&&(et==="instanceMatrix"&&U.instanceMatrix&&(j=U.instanceMatrix),et==="instanceColor"&&U.instanceColor&&(j=U.instanceColor)),j!==void 0){let $=j.normalized,vt=j.itemSize,Ft=t.get(j);if(Ft===void 0)continue;let q=Ft.buffer,ft=Ft.type,xt=Ft.bytesPerElement,Et=ft===i.INT||ft===i.UNSIGNED_INT||j.gpuType===Er;if(j.isInterleavedBufferAttribute){let pt=j.data,Lt=pt.isInterleavedBuffer===!0?pt.stride:pt.itemSize,ae=j.offset;if(pt.isInstancedInterleavedBuffer||pt.isInstancedBufferAttribute){for(let wt=0;wt<Y.locationSize;wt++)u(Y.location+wt,pt.meshPerAttribute);U.isInstancedMesh!==!0&&C._maxInstanceCount===void 0&&(C._maxInstanceCount=pt.meshPerAttribute*pt.count)}else for(let wt=0;wt<Y.locationSize;wt++)d(Y.location+wt);i.bindBuffer(i.ARRAY_BUFFER,q);for(let wt=0;wt<Y.locationSize;wt++)I(Y.location+wt,vt/Y.locationSize,ft,$,Lt*xt,(ae+vt/Y.locationSize*wt)*xt,Et)}else{if(j.isInstancedBufferAttribute){for(let pt=0;pt<Y.locationSize;pt++)u(Y.location+pt,j.meshPerAttribute);U.isInstancedMesh!==!0&&C._maxInstanceCount===void 0&&(C._maxInstanceCount=j.meshPerAttribute*j.count)}else for(let pt=0;pt<Y.locationSize;pt++)d(Y.location+pt);i.bindBuffer(i.ARRAY_BUFFER,q);for(let pt=0;pt<Y.locationSize;pt++)I(Y.location+pt,vt/Y.locationSize,ft,$,vt*xt,vt/Y.locationSize*pt*xt,Et)}}else if(z!==void 0){let $=z[et];if($!==void 0)switch($.length){case 2:i.vertexAttrib2fv(Y.location,$);break;case 3:i.vertexAttrib3fv(Y.location,$);break;case 4:i.vertexAttrib4fv(Y.location,$);break;default:i.vertexAttrib1fv(Y.location,$)}}}}S()}function T(){O();for(let U in n){let B=n[U];for(let V in B){let C=B[V];for(let W in C){let K=C[W];for(let z in K)h(K[z].object),delete K[z];delete C[W]}}delete n[U]}}function E(U){if(n[U.id]===void 0)return;let B=n[U.id];for(let V in B){let C=B[V];for(let W in C){let K=C[W];for(let z in K)h(K[z].object),delete K[z];delete C[W]}}delete n[U.id]}function m(U){for(let B in n){let V=n[B];for(let C in V){let W=V[C];if(W[U.id]===void 0)continue;let K=W[U.id];for(let z in K)h(K[z].object),delete K[z];delete W[U.id]}}}function _(U){for(let B in n){let V=n[B],C=U.isInstancedMesh===!0?U.id:0,W=V[C];if(W!==void 0){for(let K in W){let z=W[K];for(let et in z)h(z[et].object),delete z[et];delete W[K]}delete V[C],Object.keys(V).length===0&&delete n[B]}}}function O(){R(),a=!0,r!==s&&(r=s,l(r.object))}function R(){s.geometry=null,s.program=null,s.wireframe=!1}return{setup:o,reset:O,resetDefaultState:R,dispose:T,releaseStatesOfGeometry:E,releaseStatesOfObject:_,releaseStatesOfProgram:m,initAttributes:v,enableAttribute:d,disableUnusedAttributes:S}}function bd(i,t,e){let n;function s(A){n=A}function r(A,l){i.drawArrays(n,A,l),e.update(l,n,1)}function a(A,l,h){h!==0&&(i.drawArraysInstanced(n,A,l,h),e.update(l,n,h))}function o(A,l,h){if(h===0)return;t.get("WEBGL_multi_draw").multiDrawArraysWEBGL(n,A,0,l,0,h);let c=0;for(let f=0;f<h;f++)c+=l[f];e.update(c,n,1)}this.setMode=s,this.render=r,this.renderInstances=a,this.renderMultiDraw=o}function Ed(i,t,e,n){let s;function r(){if(s!==void 0)return s;if(t.has("EXT_texture_filter_anisotropic")===!0){let m=t.get("EXT_texture_filter_anisotropic");s=i.getParameter(m.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else s=0;return s}function a(m){return!(m!==Ge&&n.convert(m)!==i.getParameter(i.IMPLEMENTATION_COLOR_READ_FORMAT))}function o(m){let _=m===an&&(t.has("EXT_color_buffer_half_float")||t.has("EXT_color_buffer_float"));return!(m!==ve&&m!==rn&&!_&&n.convert(m)!==i.getParameter(i.IMPLEMENTATION_COLOR_READ_TYPE))}function A(m){if(m==="highp"){if(i.getShaderPrecisionFormat(i.VERTEX_SHADER,i.HIGH_FLOAT).precision>0&&i.getShaderPrecisionFormat(i.FRAGMENT_SHADER,i.HIGH_FLOAT).precision>0)return"highp";m="mediump"}return m==="mediump"&&i.getShaderPrecisionFormat(i.VERTEX_SHADER,i.MEDIUM_FLOAT).precision>0&&i.getShaderPrecisionFormat(i.FRAGMENT_SHADER,i.MEDIUM_FLOAT).precision>0?"mediump":"lowp"}let l=e.precision!==void 0?e.precision:"highp",h=A(l);h!==l&&(Rt("WebGLRenderer:",l,"not supported, using",h,"instead."),l=h);let p=e.reversedDepthBuffer===!0&&t.has("EXT_clip_control"),c=e.logarithmicDepthBuffer===!0&&p===!1;e.reversedDepthBuffer===!0&&p===!1&&Rt("WebGLRenderer: Unable to use reversed depth buffer due to missing EXT_clip_control extension. Fallback to default depth buffer."),e.logarithmicDepthBuffer===!0&&p===!0&&Rt("WebGLRenderer: Logarithmic depth buffer is ignored when reversed depth buffer is enabled.");let f=i.getParameter(i.MAX_TEXTURE_IMAGE_UNITS),g=i.getParameter(i.MAX_VERTEX_TEXTURE_IMAGE_UNITS),v=i.getParameter(i.MAX_TEXTURE_SIZE),d=i.getParameter(i.MAX_CUBE_MAP_TEXTURE_SIZE),u=i.getParameter(i.MAX_VERTEX_ATTRIBS),S=i.getParameter(i.MAX_VERTEX_UNIFORM_VECTORS),I=i.getParameter(i.MAX_VARYING_VECTORS),b=i.getParameter(i.MAX_FRAGMENT_UNIFORM_VECTORS),T=i.getParameter(i.MAX_SAMPLES),E=i.getParameter(i.SAMPLES);return{isWebGL2:!0,getMaxAnisotropy:r,getMaxPrecision:A,textureFormatReadable:a,textureTypeReadable:o,precision:l,logarithmicDepthBuffer:c,reversedDepthBuffer:p,maxTextures:f,maxVertexTextures:g,maxTextureSize:v,maxCubemapSize:d,maxAttributes:u,maxVertexUniforms:S,maxVaryings:I,maxFragmentUniforms:b,maxSamples:T,samples:E}}function Td(i){let t=this,e=null,n=0,s=!1,r=!1,a=new en,o=new Ct,A={value:null,needsUpdate:!1};this.uniform=A,this.numPlanes=0,this.numIntersection=0,this.init=function(p,c){let f=p.length!==0||c||n!==0||s;return s=c,n=p.length,f},this.beginShadows=function(){r=!0,h(null)},this.endShadows=function(){r=!1},this.setGlobalState=function(p,c){e=h(p,c,0)},this.setState=function(p,c,f){let g=p.clippingPlanes,v=p.clipIntersection,d=p.clipShadows,u=i.get(p);if(!s||g===null||g.length===0||r&&!d)r?h(null):l();else{let S=r?0:n,I=S*4,b=u.clippingState||null;A.value=b,b=h(g,c,I,f);for(let T=0;T!==I;++T)b[T]=e[T];u.clippingState=b,this.numIntersection=v?this.numPlanes:0,this.numPlanes+=S}};function l(){A.value!==e&&(A.value=e,A.needsUpdate=n>0),t.numPlanes=n,t.numIntersection=0}function h(p,c,f,g){let v=p!==null?p.length:0,d=null;if(v!==0){if(d=A.value,g!==!0||d===null){let u=f+v*4,S=c.matrixWorldInverse;o.getNormalMatrix(S),(d===null||d.length<u)&&(d=new Float32Array(u));for(let I=0,b=f;I!==v;++I,b+=4)a.copy(p[I]).applyMatrix4(S,o),a.normal.toArray(d,b),d[b+3]=a.constant}A.value=d,A.needsUpdate=!0}return t.numPlanes=v,t.numIntersection=0,d}}var ys=class extends Ce{constructor(t=1,e={}){super(t,t,e),this.isWebGLCubeRenderTarget=!0;let n={width:t,height:t,depth:1},s=[n,n,n,n,n,n];this.texture=new es(s),this._setTextureOptions(e),this.texture.isRenderTargetTexture=!0}fromEquirectangularTexture(t,e){this.texture.type=e.type,this.texture.colorSpace=e.colorSpace,this.texture.generateMipmaps=e.generateMipmaps,this.texture.minFilter=e.minFilter,this.texture.magFilter=e.magFilter;let n={uniforms:{tEquirect:{value:null}},vertexShader:`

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
			`},s=new Ri(5,5,5),r=new dn({name:"CubemapFromEquirect",uniforms:Ai(n.uniforms),vertexShader:n.vertexShader,fragmentShader:n.fragmentShader,side:Fe,blending:si});r.uniforms.tEquirect.value=e;let a=new Ue(s,r),o=e.minFilter;return e.minFilter===sn&&(e.minFilter=le),new Ci(1,10,this).update(t,a),e.minFilter=o,a.geometry.dispose(),a.material.dispose(),this}clear(t,e=!0,n=!0,s=!0){let r=t.getRenderTarget();for(let a=0;a<6;a++)t.setRenderTarget(this,a),t.clear(e,n,s);t.setRenderTarget(r)}},Al=256,wd=3,Rd=20,Ul=256,Fl=16,Id=3,Cd=new G,Ud=new Ot,Pi=class i{constructor(t){this._renderer=t,this._cubeSize=0,this._sourceTarget=null,this._cubeCamera=new Ci(1,10,null),this._boxMesh=new Ue(new Ri(5,5,5),null),this._cubemapMaterial=null,this._equirectMaterial=null,this._blurMaterial=null,this._ggxMaterial=null,this._integrationMaterial=null}fromScene(t,e=0,n=.1,s=100,r={}){let{size:a=256,position:o=Cd}=r,A=this._renderer;this._setSize(a);let l=this._allocateTarget(),h=this._getSourceTarget(!0);e>0&&(h.texture.mipmapsAutoUpdate=!1);let p=A.autoClear,c=A.autoClearColor,f=A.autoClearDepth,g=A.autoClearStencil,v=t.background;A.autoClear=!0,A.autoClearColor=!0,A.autoClearDepth=!0,A.autoClearStencil=!0,v===null&&(t.background=A.getClearColor(Ud));let d=new Ci(n,s,h);return d.position.copy(o),d.update(A,t),A.autoClear=p,A.autoClearColor=c,A.autoClearDepth=f,A.autoClearStencil=g,t.background=v,e>0&&(h.texture.mipmapsAutoUpdate=!0,this._blur(l,e)),this._applyPMREM(l),l}fromEquirectangular(t,e=null){return this._fromTexture(t,e)}fromCubemap(t,e=null){return this._fromTexture(t,e)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=hl(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=cl(),this._compileMaterial(this._equirectMaterial))}dispose(){this._sourceTarget!==null&&this._sourceTarget.dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose(),this._blurMaterial!==null&&this._blurMaterial.dispose(),this._ggxMaterial!==null&&this._ggxMaterial.dispose(),this._integrationMaterial!==null&&this._integrationMaterial.dispose(),this._boxMesh.geometry.dispose()}static lodToRoughness(t,e){return e>0?1-Math.sqrt(1-t/e):0}_setSize(t){this._cubeSize=Math.max(Al,il(t))}_fromTexture(t,e){t.mapping===ai||t.mapping===Ni?this._setSize(t.image.length===0?Al:t.image[0].width||t.image[0].image.width):this._setSize(t.image.width/4);let n=e||this._allocateTarget();return this._textureToCubemap(t),this._applyPMREM(n),n}_allocateTarget(){let t=this._cubeSize,e=ll(t,!1,!1),n=Math.log2(t)-wd;for(let s=0;s<=n;s++)e.texture.mipmaps.push({width:t>>s,height:t>>s});return e.texture.name="PMREM",e.texture.isPMREMTexture=!0,e}_getSourceTarget(t=!1){let e=this._cubeSize,n=this._sourceTarget;return(n===null||n.width!==e||t&&n.depthBuffer===!1)&&(n!==null&&n.dispose(),this._sourceTarget=ll(e,!0,t)),this._sourceTarget}_compileMaterial(t){this._boxMesh.material=t,this._renderer.compile(this._boxMesh,this._cubeCamera.children[0])}_renderCube(t,e,n){let s=this._boxMesh,r=this._cubeCamera;s.material=n,r.renderTarget=t,r.activeMipmapLevel=e;let a=t.width>>e;t.viewport.set(0,0,a,a),r.update(this._renderer,s),t.viewport.set(0,0,t.width,t.height)}_textureToCubemap(t){let e;t.mapping===ai||t.mapping===Ni?(this._cubemapMaterial===null&&(this._cubemapMaterial=hl()),e=this._cubemapMaterial,e.uniforms.flipEnvMap.value=t.isRenderTargetTexture===!1?-1:1):(this._equirectMaterial===null&&(this._equirectMaterial=cl()),e=this._equirectMaterial),e.uniforms.envMap.value=t,this._renderCube(this._getSourceTarget(),0,e)}_applyPMREM(t){this._ggxMaterial===null&&(this._ggxMaterial=Fd(),this._integrationMaterial=Nd());let e=this._cubeSize,n=t.texture.mipmaps.length-1,s=this._ggxMaterial.uniforms;s.envMap.value=this._sourceTarget.texture;let r=this._integrationMaterial.uniforms;r.envMap.value=this._sourceTarget.texture,r.sourceLod.value=Math.log2(e/Fl);for(let a=0;a<=n;a++){let o=i.lodToRoughness(a,n);if(a>n-Id)r.roughness.value=o,this._renderCube(t,a,this._integrationMaterial);else{let A=o>0?Math.log2(e)+.5*Math.log2(6/(Ul*Math.pow(o,4)))+.5:0;s.roughness.value=o,s.lodBias.value=A,this._renderCube(t,a,this._ggxMaterial)}}}_blur(t,e){this._blurMaterial===null&&(this._blurMaterial=Ld());let n=this._blurMaterial,s=n.uniforms,r=this._sourceTarget;s.sigma.value=Math.min(e,Math.PI)/Math.SQRT2,s.envMap.value=r.texture,this._renderCube(t,0,n),s.envMap.value=t.texture,this._renderCube(r,0,n)}};function ll(i,t,e){return new ys(i,{minFilter:sn,generateMipmaps:t,type:an,colorSpace:Zi,depthBuffer:e})}function Ss(i,t,e){return new dn({name:i,uniforms:t,vertexShader:Bt.cube_vert,fragmentShader:e,side:Fe,blending:si,depthTest:!1,depthWrite:!1})}function Fd(){return Ss("PMREMGGXConvolution",{envMap:{value:null},roughness:{value:0},lodBias:{value:0}},`

		#define GGX_SAMPLES ${Ul}u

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
	`)}function Nd(){return Ss("PMREMGGXIntegration",{envMap:{value:null},roughness:{value:0},sourceLod:{value:0},sourceSize:{value:Fl}},`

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
	`)}function Ld(){return Ss("PMREMSphericalGaussianBlur",{envMap:{value:null},sigma:{value:0}},`

		#define SAMPLES ${Rd}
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
	`)}function cl(){return Ss("PMREMEquirectangularToCubemap",{envMap:{value:null}},`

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
	`)}function hl(){return Ss("PMREMCubemapToCubemap",{envMap:{value:null},flipEnvMap:{value:-1}},`

		varying vec3 vWorldDirection;

		uniform samplerCube envMap;
		uniform float flipEnvMap;

		void main() {

			gl_FragColor = vec4( textureCube( envMap, vec3( flipEnvMap * vWorldDirection.x, vWorldDirection.yz ) ).rgb, 1.0 );

		}
	`)}function Dd(i){let t=new WeakMap,e=new WeakMap,n=null;function s(c,f=!1){return c==null?null:f?a(c):r(c)}function r(c){if(c&&c.isTexture){let f=c.mapping;if(f===Mr||f===_r)if(t.has(c)){let g=t.get(c).texture;return o(g,c.mapping)}else{let g=c.image;if(g&&g.height>0){let v=new ys(g.height);return v.fromEquirectangularTexture(i,c),t.set(c,v),c.addEventListener("dispose",l),o(v.texture,c.mapping)}else return null}}return c}function a(c){if(c&&c.isTexture&&c.isPMREMTexture!==!0){let f=c.mapping,g=f===Mr||f===_r,v=f===ai||f===Ni;if(g||v){let d=e.get(c),u=d!==void 0?d.texture.pmremVersion:0;if(c.isRenderTargetTexture&&c.pmremVersion!==u)return n===null&&(n=new Pi(i)),d=g?n.fromEquirectangular(c,d):n.fromCubemap(c,d),d.texture.pmremVersion=c.pmremVersion,e.set(c,d),d.texture;if(d!==void 0)return d.texture;{let S=c.image;return g&&S&&S.height>0||v&&S&&A(S)?(n===null&&(n=new Pi(i)),d=g?n.fromEquirectangular(c):n.fromCubemap(c),d.texture.pmremVersion=c.pmremVersion,e.set(c,d),c.addEventListener("dispose",h),d.texture):null}}}return c}function o(c,f){return f===Mr?c.mapping=ai:f===_r&&(c.mapping=Ni),c}function A(c){let f=0,g=6;for(let v=0;v<g;v++)c[v]!==void 0&&f++;return f===g}function l(c){let f=c.target;f.removeEventListener("dispose",l);let g=t.get(f);g!==void 0&&(t.delete(f),g.dispose())}function h(c){let f=c.target;f.removeEventListener("dispose",h);let g=e.get(f);g!==void 0&&(e.delete(f),g.dispose())}function p(){t=new WeakMap,e=new WeakMap,n!==null&&(n.dispose(),n=null)}return{get:s,dispose:p}}function Pd(i){let t={};function e(n){if(t[n]!==void 0)return t[n];let s=i.getExtension(n);return t[n]=s,s}return{has:function(n){return e(n)!==null},init:function(){e("EXT_color_buffer_float"),e("WEBGL_clip_cull_distance"),e("OES_texture_float_linear"),e("EXT_color_buffer_half_float"),e("WEBGL_multisampled_render_to_texture"),e("WEBGL_render_shared_exponent")},get:function(n){let s=e(n);return s===null&&Yi("WebGLRenderer: "+n+" extension not supported."),s}}}function Bd(i,t,e,n){let s={},r=new WeakMap,a=new FinalizationRegistry(g=>delete s[g]);function o(g){A(g.target)}function A(g){g.index!==null&&t.remove(g.index);for(let d in g.attributes)t.remove(g.attributes[d]);g.removeEventListener("dispose",o),delete s[g.id],a.unregister(g);let v=r.get(g);v&&(t.remove(v),r.delete(g)),n.releaseStatesOfGeometry(g),g.isInstancedBufferGeometry===!0&&delete g._maxInstanceCount,e.memory.geometries--}function l(g,v){return s[v.id]!==void 0||(v.addEventListener("dispose",o),s[v.id]=new WeakRef(v),a.register(v,v.id,v),e.memory.geometries++),v}function h(g){let v=g.attributes;for(let d in v)t.update(v[d],i.ARRAY_BUFFER)}function p(g){let v=g.index,d=g.attributes.position,u=0;if(d===void 0)return;let S=v!==null?v.array.length:d.array.length/3-1,I=d.count>=65535?ts:$i,b=new I(Math.ceil(S/3)*6,1),T=b.array;if(v!==null){let m=v.array;u=v.version;for(let _=0,O=0;_<S;_+=3){let R=m[_+0],U=m[_+1],B=m[_+2];T[O++]=R,T[O++]=U,T[O++]=U,T[O++]=B,T[O++]=B,T[O++]=R}}else{u=d.version;for(let m=0,_=0;m<S;m+=3){let O=m+0,R=m+1,U=m+2;T[_++]=O,T[_++]=R,T[_++]=R,T[_++]=U,T[_++]=U,T[_++]=O}}b.version=u;let E=r.get(g);E&&t.remove(E),r.set(g,b)}function c(g){let v=r.get(g);if(v){let d=g.index;d!==null&&v.version<d.version&&p(g)}else p(g);return r.get(g)}function f(){for(let g in s){let v=s[g].deref();v!==void 0&&A(v)}}return{get:l,update:h,getWireframeAttribute:c,dispose:f}}function Od(i,t,e){let n;function s(p){n=p}let r,a;function o(p){r=p.type,a=p.bytesPerElement}function A(p,c){i.drawElements(n,c,r,p*a),e.update(c,n,1)}function l(p,c,f){f!==0&&(i.drawElementsInstanced(n,c,r,p*a,f),e.update(c,n,f))}function h(p,c,f){if(f===0)return;t.get("WEBGL_multi_draw").multiDrawElementsWEBGL(n,c,0,r,p,0,f);let v=0;for(let d=0;d<f;d++)v+=c[d];e.update(v,n,1)}this.setMode=s,this.setIndex=o,this.render=A,this.renderInstances=l,this.renderMultiDraw=h}function Gd(i){let t={geometries:0,textures:0},e={frame:0,calls:0,triangles:0,points:0,lines:0};function n(r,a,o){switch(e.calls++,a){case i.TRIANGLES:e.triangles+=o*(r/3);break;case i.LINES:e.lines+=o*(r/2);break;case i.LINE_STRIP:e.lines+=o*(r-1);break;case i.LINE_LOOP:e.lines+=o*r;break;case i.POINTS:e.points+=o*r;break;default:It("WebGLInfo: Unknown draw mode:",a);break}}function s(){e.calls=0,e.triangles=0,e.points=0,e.lines=0}return{memory:t,render:e,programs:null,autoReset:!0,reset:s,update:n}}function kd(i,t,e){let n=new WeakMap,s=new te;function r(a,o,A){let l=a.morphTargetInfluences,h=o.morphAttributes.position||o.morphAttributes.normal||o.morphAttributes.color,p=h!==void 0?h.length:0,c=n.get(o);if(c===void 0||c.count!==p){let O=function(){m.dispose(),n.delete(o),o.removeEventListener("dispose",O)};c!==void 0&&c.texture.dispose();let f=o.morphAttributes.position!==void 0,g=o.morphAttributes.normal!==void 0,v=o.morphAttributes.color!==void 0,d=o.morphAttributes.position||[],u=o.morphAttributes.normal||[],S=o.morphAttributes.color||[],I=0;f===!0&&(I=1),g===!0&&(I=2),v===!0&&(I=3);let b=o.attributes.position.count*I,T=1;b>t.maxTextureSize&&(T=Math.ceil(b/t.maxTextureSize),b=t.maxTextureSize);let E=new Float32Array(b*T*4*p),m=new Qi(E,b,T,p);m.type=rn,m.needsUpdate=!0;let _=I*4;for(let R=0;R<p;R++){let U=d[R],B=u[R],V=S[R],C=b*T*4*R;for(let W=0;W<U.count;W++){let K=W*_;f===!0&&(s.fromBufferAttribute(U,W),E[C+K+0]=s.x,E[C+K+1]=s.y,E[C+K+2]=s.z,E[C+K+3]=0),g===!0&&(s.fromBufferAttribute(B,W),E[C+K+4]=s.x,E[C+K+5]=s.y,E[C+K+6]=s.z,E[C+K+7]=0),v===!0&&(s.fromBufferAttribute(V,W),E[C+K+8]=s.x,E[C+K+9]=s.y,E[C+K+10]=s.z,E[C+K+11]=V.itemSize===4?s.w:1)}}c={count:p,texture:m,size:new Ht(b,T)},n.set(o,c),o.addEventListener("dispose",O)}if(a.isInstancedMesh===!0&&a.morphTexture!==null)A.getUniforms().setValue(i,"morphTexture",a.morphTexture,e);else{let f=0;for(let v=0;v<l.length;v++)f+=l[v];let g=o.morphTargetsRelative?1:1-f;A.getUniforms().setValue(i,"morphTargetBaseInfluence",g),A.getUniforms().setValue(i,"morphTargetInfluences",l)}A.getUniforms().setValue(i,"morphTargetsTexture",c.texture,e),A.getUniforms().setValue(i,"morphTargetsTextureSize",c.size)}return{update:r}}function Vd(i,t,e,n,s){let r=new WeakMap;function a(l){let h=s.render.frame,p=l.geometry,c=t.get(l,p);if(r.get(c)!==h&&(t.update(c),r.set(c,h)),l.isInstancedMesh&&(l.hasEventListener("dispose",A)===!1&&l.addEventListener("dispose",A),r.get(l)!==h&&(e.update(l.instanceMatrix,i.ARRAY_BUFFER),l.instanceColor!==null&&e.update(l.instanceColor,i.ARRAY_BUFFER),r.set(l,h))),l.isSkinnedMesh){let f=l.skeleton;r.get(f)!==h&&(f.update(),r.set(f,h))}return c}function o(){r=new WeakMap}function A(l){let h=l.target;h.removeEventListener("dispose",A),n.releaseStatesOfObject(h),e.remove(h.instanceMatrix),h.instanceColor!==null&&e.remove(h.instanceColor)}return{update:a,dispose:o}}var zd={[ja]:"LINEAR_TONE_MAPPING",[$a]:"REINHARD_TONE_MAPPING",[to]:"CINEON_TONE_MAPPING",[os]:"ACES_FILMIC_TONE_MAPPING",[no]:"AGX_TONE_MAPPING",[io]:"NEUTRAL_TONE_MAPPING",[eo]:"CUSTOM_TONE_MAPPING"};function Wd(i,t,e,n,s,r){let a=new Ce(t,e,{type:i,depthBuffer:s,stencilBuffer:r,samples:n?4:0,storeMultisampledDepthBuffer:!1,storeMultisampledStencilBuffer:!1,resolveDepthBuffer:!1,resolveStencilBuffer:!1}),o=null,A=null,l=null,h=new un;h.setAttribute("position",new qe([-1,3,0,-1,-1,0,3,-1,0],3)),h.setAttribute("uv",new qe([0,2,0,0,2,0],2));let p=new Ii({uniforms:{tDiffuse:{value:null}},vertexShader:`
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
			}`,depthTest:!1,depthWrite:!1}),c=new Ue(h,p),f=new yr(-1,1,1,-1,0,1),g=null,v=null,d=!1,u,S=null,I=[],b=!1;this.setSize=function(T,E){a.setSize(T,E),o!==null&&o.setSize(T,E),A!==null&&A.setSize(T,E);for(let m=0;m<I.length;m++){let _=I[m];_.setSize&&_.setSize(T,E)}},this.setEffects=function(T){I=T,b=I.length>0&&I[0].isRenderPass===!0;let E=a.width,m=a.height;I.length>0&&o===null&&(o=new Ce(E,m,{type:an,depthBuffer:!1,stencilBuffer:!1}),A=new Ce(E,m,{type:an,depthBuffer:!1,stencilBuffer:!1}));let _=s===!0&&I.some(O=>O.needsDepthTexture===!0);_!==(a.depthTexture!==null)&&(_===!0&&l===null&&(l=new nn(E,m),r===!0&&(l.format=In,l.type=oi)),a.dispose(),a.depthTexture=_?l:null,a.resolveDepthBuffer=_,a.storeMultisampledDepthBuffer=_);for(let O=0;O<I.length;O++){let R=I[O];R.setSize&&R.setSize(E,m),_&&R.needsDepthTexture===!0&&R.setDepthTexture&&R.setDepthTexture(l)}},this.begin=function(T,E){if(d||T.toneMapping===fn&&I.length===0)return!1;if(S=E,E!==null){let m=E.width,_=E.height;(a.width!==m||a.height!==_)&&this.setSize(m,_)}return b===!1&&T.setRenderTarget(a),u=T.toneMapping,T.toneMapping=fn,!0},this.hasRenderPass=function(){return b},this.end=function(T,E){T.toneMapping=u,d=!0;let m=a,_=o;for(let O=0;O<I.length;O++){let R=I[O];R.enabled!==!1&&(R.render(T,_,m,E),R.needsSwap!==!1&&(m=_,_=_===o?A:o))}if(g!==T.outputColorSpace||v!==T.toneMapping){g=T.outputColorSpace,v=T.toneMapping,p.defines={},zt.getTransfer(g)===Zt&&(p.defines.SRGB_TRANSFER="");let O=zd[v];O&&(p.defines[O]=""),p.needsUpdate=!0}p.uniforms.tDiffuse.value=m.texture,T.setRenderTarget(S),T.render(c,f),S=null,d=!1},this.isCompositing=function(){return d},this.dispose=function(){a.dispose(),o!==null&&o.dispose(),A!==null&&A.dispose(),h.dispose(),p.dispose()}}var Nl=new Le,Ll=new nn(1,1),Dl=new ns(1),Pl=new Qi,Bl=new sr,Ol=new es,ul=[],dl=[],fl=new Float32Array(16),pl=new Float32Array(9),ml=new Float32Array(4);function Bi(i,t,e){let n=i[0];if(n<=0||n>0)return i;let s=t*e,r=ul[s];if(r===void 0&&(r=new Float32Array(s),ul[s]=r),t!==0){n.toArray(r,0);for(let a=1,o=0;a!==t;++a)o+=e,i[a].toArray(r,o)}return r}function ue(i,t){if(i.length!==t.length)return!1;for(let e=0,n=i.length;e<n;e++)if(i[e]!==t[e])return!1;return!0}function de(i,t){for(let e=0,n=t.length;e<n;e++)i[e]=t[e]}function ha(i,t){let e=dl[t];e===void 0&&(e=new Int32Array(t),dl[t]=e);for(let n=0;n!==t;++n)e[n]=i.allocateTextureUnit();return e}function Hd(i,t){let e=this.cache;e[0]!==t&&(i.uniform1f(this.addr,t),e[0]=t)}function Yd(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2f(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ue(e,t))return;i.uniform2fv(this.addr,t),de(e,t)}}function Xd(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3f(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else if(t.r!==void 0)(e[0]!==t.r||e[1]!==t.g||e[2]!==t.b)&&(i.uniform3f(this.addr,t.r,t.g,t.b),e[0]=t.r,e[1]=t.g,e[2]=t.b);else{if(ue(e,t))return;i.uniform3fv(this.addr,t),de(e,t)}}function Zd(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4f(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ue(e,t))return;i.uniform4fv(this.addr,t),de(e,t)}}function qd(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ue(e,t))return;i.uniformMatrix2fv(this.addr,!1,t),de(e,t)}else{if(ue(e,n))return;ml.set(n),i.uniformMatrix2fv(this.addr,!1,ml),de(e,n)}}function Jd(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ue(e,t))return;i.uniformMatrix3fv(this.addr,!1,t),de(e,t)}else{if(ue(e,n))return;pl.set(n),i.uniformMatrix3fv(this.addr,!1,pl),de(e,n)}}function Kd(i,t){let e=this.cache,n=t.elements;if(n===void 0){if(ue(e,t))return;i.uniformMatrix4fv(this.addr,!1,t),de(e,t)}else{if(ue(e,n))return;fl.set(n),i.uniformMatrix4fv(this.addr,!1,fl),de(e,n)}}function Qd(i,t){let e=this.cache;e[0]!==t&&(i.uniform1i(this.addr,t),e[0]=t)}function jd(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2i(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ue(e,t))return;i.uniform2iv(this.addr,t),de(e,t)}}function $d(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3i(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(ue(e,t))return;i.uniform3iv(this.addr,t),de(e,t)}}function tf(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4i(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ue(e,t))return;i.uniform4iv(this.addr,t),de(e,t)}}function ef(i,t){let e=this.cache;e[0]!==t&&(i.uniform1ui(this.addr,t),e[0]=t)}function nf(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y)&&(i.uniform2ui(this.addr,t.x,t.y),e[0]=t.x,e[1]=t.y);else{if(ue(e,t))return;i.uniform2uiv(this.addr,t),de(e,t)}}function sf(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z)&&(i.uniform3ui(this.addr,t.x,t.y,t.z),e[0]=t.x,e[1]=t.y,e[2]=t.z);else{if(ue(e,t))return;i.uniform3uiv(this.addr,t),de(e,t)}}function rf(i,t){let e=this.cache;if(t.x!==void 0)(e[0]!==t.x||e[1]!==t.y||e[2]!==t.z||e[3]!==t.w)&&(i.uniform4ui(this.addr,t.x,t.y,t.z,t.w),e[0]=t.x,e[1]=t.y,e[2]=t.z,e[3]=t.w);else{if(ue(e,t))return;i.uniform4uiv(this.addr,t),de(e,t)}}function ua(i){return i.version===0&&(i.compareFunction=po,i.needsUpdate=!0),i}function af(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s);let r;this.type===i.SAMPLER_2D_SHADOW?r=ua(Ll):r=Nl,e.setTexture2D(t||r,s)}function of(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s),e.setTexture3D(t||Bl,s)}function Af(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s);let r;this.type===i.SAMPLER_CUBE_SHADOW?r=ua(Dl):r=Ol,e.setTextureCube(t||r,s)}function lf(i,t,e){let n=this.cache,s=e.allocateTextureUnit();n[0]!==s&&(i.uniform1i(this.addr,s),n[0]=s),e.setTexture2DArray(t||Pl,s)}function cf(i){switch(i){case 5126:return Hd;case 35664:return Yd;case 35665:return Xd;case 35666:return Zd;case 35674:return qd;case 35675:return Jd;case 35676:return Kd;case 5124:case 35670:return Qd;case 35667:case 35671:return jd;case 35668:case 35672:return $d;case 35669:case 35673:return tf;case 5125:return ef;case 36294:return nf;case 36295:return sf;case 36296:return rf;case 35678:case 36198:case 36298:case 36306:case 35682:return af;case 35679:case 36299:case 36307:return of;case 35680:case 36300:case 36308:case 36293:return Af;case 36289:case 36303:case 36311:case 36292:return lf}}function hf(i,t){i.uniform1fv(this.addr,t)}function uf(i,t){let e=Bi(t,this.size,2);i.uniform2fv(this.addr,e)}function df(i,t){let e=Bi(t,this.size,3);i.uniform3fv(this.addr,e)}function ff(i,t){let e=Bi(t,this.size,4);i.uniform4fv(this.addr,e)}function pf(i,t){let e=Bi(t,this.size,4);i.uniformMatrix2fv(this.addr,!1,e)}function mf(i,t){let e=Bi(t,this.size,9);i.uniformMatrix3fv(this.addr,!1,e)}function gf(i,t){let e=Bi(t,this.size,16);i.uniformMatrix4fv(this.addr,!1,e)}function xf(i,t){i.uniform1iv(this.addr,t)}function yf(i,t){i.uniform2iv(this.addr,t)}function Sf(i,t){i.uniform3iv(this.addr,t)}function vf(i,t){i.uniform4iv(this.addr,t)}function Mf(i,t){i.uniform1uiv(this.addr,t)}function _f(i,t){i.uniform2uiv(this.addr,t)}function bf(i,t){i.uniform3uiv(this.addr,t)}function Ef(i,t){i.uniform4uiv(this.addr,t)}function Tf(i,t,e){let n=this.cache,s=t.length,r=ha(e,s);ue(n,r)||(i.uniform1iv(this.addr,r),de(n,r));let a;this.type===i.SAMPLER_2D_SHADOW?a=ua(Ll):a=Nl;for(let o=0;o!==s;++o)e.setTexture2D(t[o]||a,r[o])}function wf(i,t,e){let n=this.cache,s=t.length,r=ha(e,s);ue(n,r)||(i.uniform1iv(this.addr,r),de(n,r));for(let a=0;a!==s;++a)e.setTexture3D(t[a]||Bl,r[a])}function Rf(i,t,e){let n=this.cache,s=t.length,r=ha(e,s);ue(n,r)||(i.uniform1iv(this.addr,r),de(n,r));let a;this.type===i.SAMPLER_CUBE_SHADOW?a=ua(Dl):a=Ol;for(let o=0;o!==s;++o)e.setTextureCube(t[o]||a,r[o])}function If(i,t,e){let n=this.cache,s=t.length,r=ha(e,s);ue(n,r)||(i.uniform1iv(this.addr,r),de(n,r));for(let a=0;a!==s;++a)e.setTexture2DArray(t[a]||Pl,r[a])}function Cf(i){switch(i){case 5126:return hf;case 35664:return uf;case 35665:return df;case 35666:return ff;case 35674:return pf;case 35675:return mf;case 35676:return gf;case 5124:case 35670:return xf;case 35667:case 35671:return yf;case 35668:case 35672:return Sf;case 35669:case 35673:return vf;case 5125:return Mf;case 36294:return _f;case 36295:return bf;case 36296:return Ef;case 35678:case 36198:case 36298:case 36306:case 35682:return Tf;case 35679:case 36299:case 36307:return wf;case 35680:case 36300:case 36308:case 36293:return Rf;case 36289:case 36303:case 36311:case 36292:return If}}var Io=class{constructor(t,e,n){this.id=t,this.addr=n,this.cache=[],this.type=e.type,this.setValue=cf(e.type)}},Co=class{constructor(t,e,n){this.id=t,this.addr=n,this.cache=[],this.type=e.type,this.size=e.size,this.setValue=Cf(e.type)}},Uo=class{constructor(t){this.id=t,this.seq=[],this.map={}}setValue(t,e,n){let s=this.seq;for(let r=0,a=s.length;r!==a;++r){let o=s[r];o.setValue(t,e[o.id],n)}}},wo=/(\w+)(\])?(\[|\.)?/g;function gl(i,t){i.seq.push(t),i.map[t.id]=t}function Uf(i,t,e){let n=i.name,s=n.length;for(wo.lastIndex=0;;){let r=wo.exec(n),a=wo.lastIndex,o=r[1],A=r[2]==="]",l=r[3];if(A&&(o=o|0),l===void 0||l==="["&&a+2===s){gl(e,l===void 0?new Io(o,i,t):new Co(o,i,t));break}else{let p=e.map[o];p===void 0&&(p=new Uo(o),gl(e,p)),e=p}}}var Di=class{constructor(t,e){this.seq=[],this.map={};let n=t.getProgramParameter(e,t.ACTIVE_UNIFORMS);for(let a=0;a<n;++a){let o=t.getActiveUniform(e,a),A=t.getUniformLocation(e,o.name);Uf(o,A,this)}let s=[],r=[];for(let a of this.seq)a.type===t.SAMPLER_2D_SHADOW||a.type===t.SAMPLER_CUBE_SHADOW||a.type===t.SAMPLER_2D_ARRAY_SHADOW?s.push(a):r.push(a);s.length>0&&(this.seq=s.concat(r))}setValue(t,e,n,s){let r=this.map[e];r!==void 0&&r.setValue(t,n,s)}setOptional(t,e,n){let s=e[n];s!==void 0&&this.setValue(t,n,s)}static upload(t,e,n,s){for(let r=0,a=e.length;r!==a;++r){let o=e[r],A=n[o.id];A.needsUpdate!==!1&&o.setValue(t,A.value,s)}}static seqWithValue(t,e){let n=[];for(let s=0,r=t.length;s!==r;++s){let a=t[s];a.id in e&&n.push(a)}return n}};function xl(i,t,e){let n=i.createShader(t);return i.shaderSource(n,e),i.compileShader(n),n}var Ff=37297,Nf=0;function Lf(i,t){let e=i.split(`
`),n=[],s=Math.max(t-6,0),r=Math.min(t+6,e.length);for(let a=s;a<r;a++){let o=a+1;n.push(`${o===t?">":" "} ${o}: ${e[a]}`)}return n.join(`
`)}var yl=new Ct;function Df(i){zt._getMatrix(yl,zt.workingColorSpace,i);let t=`mat3( ${yl.elements.map(e=>e.toFixed(4))} )`;switch(zt.getTransfer(i)){case qi:return[t,"LinearTransferOETF"];case Zt:return[t,"sRGBTransferOETF"];default:return Rt("WebGLProgram: Unsupported color space: ",i),[t,"LinearTransferOETF"]}}function Sl(i,t,e){let n=i.getShaderParameter(t,i.COMPILE_STATUS),r=(i.getShaderInfoLog(t)||"").trim();if(n&&r==="")return"";let a=/ERROR: 0:(\d+)/.exec(r);if(a){let o=parseInt(a[1]);return e.toUpperCase()+`

`+r+`

`+Lf(i.getShaderSource(t),o)}else return r}function Pf(i,t){let e=Df(t);return[`vec4 ${i}( vec4 value ) {`,`	return ${e[1]}( vec4( ${e[0]} * value.rgb, value.a ) );`,"}"].join(`
`)}var Bf={[ja]:"Linear",[$a]:"Reinhard",[to]:"Cineon",[os]:"ACESFilmic",[no]:"AgX",[io]:"Neutral",[eo]:"Custom"};function Of(i,t){let e=Bf[t];return e===void 0?(Rt("WebGLProgram: Unsupported toneMapping:",t),"vec3 "+i+"( vec3 color ) { return LinearToneMapping( color ); }"):"vec3 "+i+"( vec3 color ) { return "+e+"ToneMapping( color ); }"}var la=new G;function Gf(){zt.getLuminanceCoefficients(la);let i=la.x.toFixed(4),t=la.y.toFixed(4),e=la.z.toFixed(4);return["float luminance( const in vec3 rgb ) {",`	const vec3 weights = vec3( ${i}, ${t}, ${e} );`,"	return dot( weights, rgb );","}"].join(`
`)}function kf(i){return[i.extensionClipCullDistance?"#extension GL_ANGLE_clip_cull_distance : require":"",i.extensionMultiDraw?"#extension GL_ANGLE_multi_draw : require":""].filter(xs).join(`
`)}function Vf(i){let t=[];for(let e in i){let n=i[e];n!==!1&&t.push("#define "+e+" "+n)}return t.join(`
`)}function zf(i,t){let e={},n=i.getProgramParameter(t,i.ACTIVE_ATTRIBUTES);for(let s=0;s<n;s++){let r=i.getActiveAttrib(t,s),a=r.name,o=1;r.type===i.FLOAT_MAT2&&(o=2),r.type===i.FLOAT_MAT3&&(o=3),r.type===i.FLOAT_MAT4&&(o=4),e[a]={type:r.type,location:i.getAttribLocation(t,a),locationSize:o}}return e}function xs(i){return i!==""}function vl(i,t){let e=t.numSpotLightShadows+t.numSpotLightMaps-t.numSpotLightShadowsWithMaps;return i.replace(/NUM_SUN_LIGHTS/g,t.numSunLights).replace(/NUM_DIR_LIGHTS/g,t.numDirLights).replace(/NUM_SPOT_LIGHTS/g,t.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,t.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,e).replace(/NUM_RECT_AREA_LIGHTS/g,t.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,t.numPointLights).replace(/NUM_HEMI_LIGHTS/g,t.numHemiLights).replace(/NUM_SUN_LIGHT_SHADOWS/g,t.numSunLightShadows).replace(/NUM_DIR_LIGHT_SHADOWS/g,t.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,t.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,t.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,t.numPointLightShadows).replace(/NUM_LIGHT_PROBE_GRIDS/g,t.numLightProbeGrids)}function Ml(i,t){return i.replace(/NUM_CLIPPING_PLANES/g,t.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,t.numClippingPlanes-t.numClipIntersection)}var Wf=/^[ \t]*#include +<([\w\d./]+)>/gm;function Fo(i){return i.replace(Wf,Hf)}function Hf(i,t){let e=Bt[t];if(e===void 0)throw new Error("THREE.WebGLProgram: Can not resolve #include <"+t+">");return Fo(e)}var Yf=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function _l(i){return i.replace(Yf,Xf)}function Xf(i,t,e,n){let s="";for(let r=parseInt(t);r<parseInt(e);r++)s+=n.replace(/\[\s*i\s*\]/g,"[ "+r+" ]").replace(/UNROLLED_LOOP_INDEX/g,r);return s}function bl(i){let t=`precision ${i.precision} float;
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
#define LOW_PRECISION`),t}var Zf={[as]:"SHADOWMAP_TYPE_PCF",[Ui]:"SHADOWMAP_TYPE_VSM"};function qf(i){return Zf[i.shadowMapType]||"SHADOWMAP_TYPE_BASIC"}var Jf={[Ni]:"ENVMAP_MODE_REFRACTION"};function Kf(i){return i.envMap===!1?"ENVMAP_MODE_REFLECTION":Jf[i.envMapMode]||"ENVMAP_MODE_REFLECTION"}var Qf={[Qa]:"ENVMAP_BLENDING_MULTIPLY",[VA]:"ENVMAP_BLENDING_MIX",[zA]:"ENVMAP_BLENDING_ADD"};function jf(i){return i.envMap===!1?"ENVMAP_BLENDING_NONE":Qf[i.combine]||"ENVMAP_BLENDING_NONE"}function $f(i,t,e,n){let s=i.getContext(),r=e.defines,a=e.vertexShader,o=e.fragmentShader,A=qf(e),l=e.envMapPMREM===!0?"ENVMAP_TYPE_PMREM":"ENVMAP_TYPE_CUBE",h=Kf(e),p=jf(e),c=kf(e),f=Vf(r),g=s.createProgram(),v,d,u=e.glslVersion?"#version "+e.glslVersion+`
`:"";e.isRawShaderMaterial?(v=["#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,f].filter(xs).join(`
`),v.length>0&&(v+=`
`),d=["#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,f].filter(xs).join(`
`),d.length>0&&(d+=`
`)):(v=[bl(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,f,e.extensionClipCullDistance?"#define USE_CLIP_DISTANCE":"",e.batching?"#define USE_BATCHING":"",e.batchingColor?"#define USE_BATCHING_COLOR":"",e.instancing?"#define USE_INSTANCING":"",e.instancingColor?"#define USE_INSTANCING_COLOR":"",e.instancingMorph?"#define USE_INSTANCING_MORPH":"",e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.map?"#define USE_MAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+h:"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.displacementMap?"#define USE_DISPLACEMENTMAP":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.diffuseRoughnessMap?"#define USE_DIFFUSE_ROUGHNESSMAP":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.mapUv?"#define MAP_UV "+e.mapUv:"",e.alphaMapUv?"#define ALPHAMAP_UV "+e.alphaMapUv:"",e.lightMapUv?"#define LIGHTMAP_UV "+e.lightMapUv:"",e.aoMapUv?"#define AOMAP_UV "+e.aoMapUv:"",e.emissiveMapUv?"#define EMISSIVEMAP_UV "+e.emissiveMapUv:"",e.bumpMapUv?"#define BUMPMAP_UV "+e.bumpMapUv:"",e.normalMapUv?"#define NORMALMAP_UV "+e.normalMapUv:"",e.displacementMapUv?"#define DISPLACEMENTMAP_UV "+e.displacementMapUv:"",e.metalnessMapUv?"#define METALNESSMAP_UV "+e.metalnessMapUv:"",e.roughnessMapUv?"#define ROUGHNESSMAP_UV "+e.roughnessMapUv:"",e.anisotropyMapUv?"#define ANISOTROPYMAP_UV "+e.anisotropyMapUv:"",e.clearcoatMapUv?"#define CLEARCOATMAP_UV "+e.clearcoatMapUv:"",e.clearcoatNormalMapUv?"#define CLEARCOAT_NORMALMAP_UV "+e.clearcoatNormalMapUv:"",e.clearcoatRoughnessMapUv?"#define CLEARCOAT_ROUGHNESSMAP_UV "+e.clearcoatRoughnessMapUv:"",e.diffuseRoughnessMapUv?"#define DIFFUSE_ROUGHNESSMAP_UV "+e.diffuseRoughnessMapUv:"",e.iridescenceMapUv?"#define IRIDESCENCEMAP_UV "+e.iridescenceMapUv:"",e.iridescenceThicknessMapUv?"#define IRIDESCENCE_THICKNESSMAP_UV "+e.iridescenceThicknessMapUv:"",e.sheenColorMapUv?"#define SHEEN_COLORMAP_UV "+e.sheenColorMapUv:"",e.sheenRoughnessMapUv?"#define SHEEN_ROUGHNESSMAP_UV "+e.sheenRoughnessMapUv:"",e.specularMapUv?"#define SPECULARMAP_UV "+e.specularMapUv:"",e.specularColorMapUv?"#define SPECULAR_COLORMAP_UV "+e.specularColorMapUv:"",e.specularIntensityMapUv?"#define SPECULAR_INTENSITYMAP_UV "+e.specularIntensityMapUv:"",e.transmissionMapUv?"#define TRANSMISSIONMAP_UV "+e.transmissionMapUv:"",e.thicknessMapUv?"#define THICKNESSMAP_UV "+e.thicknessMapUv:"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexNormals?"#define HAS_NORMAL":"",e.vertexColors?"#define USE_COLOR":"",e.vertexAlphas?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.flatShading?"#define FLAT_SHADED":"",e.skinning?"#define USE_SKINNING":"",e.morphTargets?"#define USE_MORPHTARGETS":"",e.morphNormals&&e.flatShading===!1?"#define USE_MORPHNORMALS":"",e.morphColors?"#define USE_MORPHCOLORS":"",e.morphTargetsCount>0?"#define MORPHTARGETS_TEXTURE_STRIDE "+e.morphTextureStride:"",e.morphTargetsCount>0?"#define MORPHTARGETS_COUNT "+e.morphTargetsCount:"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+A:"",e.sizeAttenuation?"#define USE_SIZEATTENUATION":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.logarithmicDepthBuffer?"#define USE_LOGARITHMIC_DEPTH_BUFFER":"",e.reversedDepthBuffer?"#define USE_REVERSED_DEPTH_BUFFER":"","uniform mat4 modelMatrix;","uniform mat4 modelViewMatrix;","uniform mat4 projectionMatrix;","uniform mat4 viewMatrix;","uniform mat3 normalMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;","#ifdef USE_INSTANCING","	attribute mat4 instanceMatrix;","#endif","#ifdef USE_INSTANCING_COLOR","	attribute vec3 instanceColor;","#endif","#ifdef USE_INSTANCING_MORPH","	uniform sampler2D morphTexture;","#endif","attribute vec3 position;","attribute vec3 normal;","attribute vec2 uv;","#ifdef USE_UV1","	attribute vec2 uv1;","#endif","#ifdef USE_UV2","	attribute vec2 uv2;","#endif","#ifdef USE_UV3","	attribute vec2 uv3;","#endif","#ifdef USE_TANGENT","	attribute vec4 tangent;","#endif","#if defined( USE_COLOR_ALPHA )","	attribute vec4 color;","#elif defined( USE_COLOR )","	attribute vec3 color;","#endif","#ifdef USE_SKINNING","	attribute vec4 skinIndex;","	attribute vec4 skinWeight;","#endif",`
`].filter(xs).join(`
`),d=[bl(e),"#define SHADER_TYPE "+e.shaderType,"#define SHADER_NAME "+e.shaderName,f,e.useFog&&e.fog?"#define USE_FOG":"",e.useFog&&e.fogExp2?"#define FOG_EXP2":"",e.alphaToCoverage?"#define ALPHA_TO_COVERAGE":"",e.map?"#define USE_MAP":"",e.matcap?"#define USE_MATCAP":"",e.envMap?"#define USE_ENVMAP":"",e.envMap?"#define "+l:"",e.envMap?"#define "+h:"",e.envMap?"#define "+p:"",e.envMapPMREM?"#define ENVMAP_MAX_LOD "+e.envMapMaxLod+".0":"",e.envMapPMREM?"#define ENVMAP_SIZE "+e.envMapSize+".0":"",e.lightMap?"#define USE_LIGHTMAP":"",e.aoMap?"#define USE_AOMAP":"",e.bumpMap?"#define USE_BUMPMAP":"",e.normalMap?"#define USE_NORMALMAP":"",e.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",e.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",e.packedNormalMap?"#define USE_PACKED_NORMALMAP":"",e.emissiveMap?"#define USE_EMISSIVEMAP":"",e.anisotropy?"#define USE_ANISOTROPY":"",e.anisotropyMap?"#define USE_ANISOTROPYMAP":"",e.clearcoat?"#define USE_CLEARCOAT":"",e.clearcoatMap?"#define USE_CLEARCOATMAP":"",e.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",e.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",e.diffuseRoughness?"#define USE_DIFFUSE_ROUGHNESS":"",e.diffuseRoughnessMap?"#define USE_DIFFUSE_ROUGHNESSMAP":"",e.dispersion?"#define USE_DISPERSION":"",e.retroreflection?"#define USE_RETROREFLECTION":"",e.iridescence?"#define USE_IRIDESCENCE":"",e.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",e.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",e.specularMap?"#define USE_SPECULARMAP":"",e.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",e.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",e.roughnessMap?"#define USE_ROUGHNESSMAP":"",e.metalnessMap?"#define USE_METALNESSMAP":"",e.alphaMap?"#define USE_ALPHAMAP":"",e.alphaTest?"#define USE_ALPHATEST":"",e.alphaHash?"#define USE_ALPHAHASH":"",e.sheen?"#define USE_SHEEN":"",e.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",e.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",e.transmission?"#define USE_TRANSMISSION":"",e.transmissionMap?"#define USE_TRANSMISSIONMAP":"",e.thicknessMap?"#define USE_THICKNESSMAP":"",e.vertexTangents&&e.flatShading===!1?"#define USE_TANGENT":"",e.vertexColors||e.instancingColor?"#define USE_COLOR":"",e.vertexAlphas||e.batchingColor?"#define USE_COLOR_ALPHA":"",e.vertexUv1s?"#define USE_UV1":"",e.vertexUv2s?"#define USE_UV2":"",e.vertexUv3s?"#define USE_UV3":"",e.pointsUvs?"#define USE_POINTS_UV":"",e.gradientMap?"#define USE_GRADIENTMAP":"",e.flatShading?"#define FLAT_SHADED":"",e.doubleSided?"#define DOUBLE_SIDED":"",e.flipSided?"#define FLIP_SIDED":"",e.shadowMapEnabled?"#define USE_SHADOWMAP":"",e.shadowMapEnabled?"#define "+A:"",e.premultipliedAlpha?"#define PREMULTIPLIED_ALPHA":"",e.numLightProbes>0?"#define USE_LIGHT_PROBES":"",e.decodeVideoTexture?"#define DECODE_VIDEO_TEXTURE":"",e.decodeVideoTextureEmissive?"#define DECODE_VIDEO_TEXTURE_EMISSIVE":"",e.logarithmicDepthBuffer?"#define USE_LOGARITHMIC_DEPTH_BUFFER":"",e.reversedDepthBuffer?"#define USE_REVERSED_DEPTH_BUFFER":"","uniform mat4 viewMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;",e.toneMapping!==fn?"#define TONE_MAPPING":"",e.toneMapping!==fn?Bt.tonemapping_pars_fragment:"",e.toneMapping!==fn?Of("toneMapping",e.toneMapping):"",e.dithering?"#define DITHERING":"",e.opaque?"#define OPAQUE":"",Bt.colorspace_pars_fragment,Pf("linearToOutputTexel",e.outputColorSpace),Gf(),e.useDepthPacking?"#define DEPTH_PACKING "+e.depthPacking:"",`
`].filter(xs).join(`
`)),a=Fo(a),a=vl(a,e),a=Ml(a,e),o=Fo(o),o=vl(o,e),o=Ml(o,e),a=_l(a),o=_l(o),e.isRawShaderMaterial!==!0&&(u=`#version 300 es
`,v=[c,"#define attribute in","#define varying out","#define texture2D texture"].join(`
`)+`
`+v,d=["#define varying in",e.glslVersion===ps?"":"layout(location = 0) out highp vec4 pc_fragColor;",e.glslVersion===ps?"":"#define gl_FragColor pc_fragColor","#define gl_FragDepthEXT gl_FragDepth","#define texture2D texture","#define textureCube texture","#define texture2DProj textureProj","#define texture2DLodEXT textureLod","#define texture2DProjLodEXT textureProjLod","#define textureCubeLodEXT textureLod","#define texture2DGradEXT textureGrad","#define texture2DProjGradEXT textureProjGrad","#define textureCubeGradEXT textureGrad"].join(`
`)+`
`+d);let S=u+v+a,I=u+d+o,b=xl(s,s.VERTEX_SHADER,S),T=xl(s,s.FRAGMENT_SHADER,I);s.attachShader(g,b),s.attachShader(g,T),e.index0AttributeName!==void 0?s.bindAttribLocation(g,0,e.index0AttributeName):e.hasPositionAttribute===!0&&s.bindAttribLocation(g,0,"position"),s.linkProgram(g);function E(R){if(i.debug.checkShaderErrors){let U=s.getProgramInfoLog(g)||"",B=s.getShaderInfoLog(b)||"",V=s.getShaderInfoLog(T)||"",C=U.trim(),W=B.trim(),K=V.trim(),z=!0,et=!0;if(s.getProgramParameter(g,s.LINK_STATUS)===!1)if(z=!1,typeof i.debug.onShaderError=="function")i.debug.onShaderError(s,g,b,T);else{let Y=Sl(s,b,"vertex"),j=Sl(s,T,"fragment");It("WebGLProgram: Shader Error "+s.getError()+" - VALIDATE_STATUS "+s.getProgramParameter(g,s.VALIDATE_STATUS)+`

Material Name: `+R.name+`
Material Type: `+R.type+`

Program Info Log: `+C+`
`+Y+`
`+j)}else C!==""?Rt("WebGLProgram: Program Info Log:",C):(W===""||K==="")&&(et=!1);et&&(R.diagnostics={runnable:z,programLog:C,vertexShader:{log:W,prefix:v},fragmentShader:{log:K,prefix:d}})}s.deleteShader(b),s.deleteShader(T),m=new Di(s,g),_=zf(s,g)}let m;this.getUniforms=function(){return m===void 0&&E(this),m};let _;this.getAttributes=function(){return _===void 0&&E(this),_};let O=e.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return O===!1&&(O=s.getProgramParameter(g,Ff)),O},this.destroy=function(){n.releaseStatesOfProgram(this),s.deleteProgram(g),this.program=void 0},this.type=e.shaderType,this.name=e.shaderName,this.id=Nf++,this.cacheKey=t,this.usedTimes=1,this.program=g,this.vertexShader=b,this.fragmentShader=T,this}var tp=0,No=class{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(t,e,n){let s=this._getShaderCacheForMaterial(t);return s.has(e)===!1&&(s.add(e),e.usedTimes++),s.has(n)===!1&&(s.add(n),n.usedTimes++),this}remove(t){let e=this.materialCache.get(t);for(let n of e)n.usedTimes--,n.usedTimes===0&&this.shaderCache.delete(n.code);return this.materialCache.delete(t),this}getVertexShaderStage(t){return this._getShaderStage(t.vertexShader)}getFragmentShaderStage(t){return this._getShaderStage(t.fragmentShader)}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(t){let e=this.materialCache,n=e.get(t);return n===void 0&&(n=new Set,e.set(t,n)),n}_getShaderStage(t){let e=this.shaderCache,n=e.get(t);return n===void 0&&(n=new Lo(t),e.set(t,n)),n}},Lo=class{constructor(t){this.id=tp++,this.code=t,this.usedTimes=0}};function ep(i){return i===pn||i===ds||i===fs}function np(i,t,e,n,s,r){let a=new ji,o=new No,A=new Set,l=[],h=new Map,p=n.logarithmicDepthBuffer,c={MeshDepthMaterial:"depth",MeshDistanceMaterial:"distance",MeshNormalMaterial:"normal",MeshBasicMaterial:"basic",MeshLambertMaterial:"lambert",MeshPhongMaterial:"phong",MeshToonMaterial:"toon",MeshStandardMaterial:"physical",MeshPhysicalMaterial:"physical",MeshMatcapMaterial:"matcap",LineBasicMaterial:"basic",LineDashedMaterial:"dashed",PointsMaterial:"points",ShadowMaterial:"shadow",SpriteMaterial:"sprite"};function f(m){return A.add(m),m===0?"uv":`uv${m}`}function g(m,_,O,R,U,B){let V=R.fog,C=U.geometry,W=m.isMeshStandardMaterial||m.isMeshLambertMaterial||m.isMeshPhongMaterial?R.environment:null,K=m.isMeshStandardMaterial||m.isMeshLambertMaterial&&!m.envMap||m.isMeshPhongMaterial&&!m.envMap,z=t.get(m.envMap||W,K),et=c[m.type],Y=n.precision;m.precision!==null&&(Y=n.getMaxPrecision(m.precision),Y!==m.precision&&Rt("WebGLProgram.getParameters:",m.precision,"not supported, using",Y,"instead."));let j=C.morphAttributes.position||C.morphAttributes.normal||C.morphAttributes.color,$=j!==void 0?j.length:0,vt=0;C.morphAttributes.position!==void 0&&(vt=1),C.morphAttributes.normal!==void 0&&(vt=2),C.morphAttributes.color!==void 0&&(vt=3);let Ft,q,ft,xt;if(et){let ut=gn[et];Ft=ut.vertexShader,q=ut.fragmentShader}else{Ft=m.vertexShader,q=m.fragmentShader;let ut=o.getVertexShaderStage(m),Jt=o.getFragmentShaderStage(m);o.update(m,ut,Jt),ft=ut.id,xt=Jt.id}let Et=i.getRenderTarget(),pt=i.state.buffers.depth.getReversed(),Lt=U.isInstancedMesh===!0,ae=U.isBatchedMesh===!0,wt=!!m.map,qt=!!m.matcap,Kt=!!z,Gt=Kt&&z.isPMREMTexture===!0,ye=!!m.aoMap,ce=!!m.lightMap,Ne=!!m.bumpMap&&m.wireframe===!1,ie=!!m.normalMap,on=!!m.displacementMap,fe=!!m.emissiveMap,ke=!!m.metalnessMap,Ve=!!m.roughnessMap,ze=m.anisotropy>0,N=m.clearcoat>0,We=m.diffuseRoughness>0,ee=m.dispersion>0,ne=m.retroreflectivity>0,ht=m.iridescence>0,he=m.sheen>0,Tt=m.transmission>0,Ut=ze&&!!m.anisotropyMap,M=N&&!!m.clearcoatMap,x=N&&!!m.clearcoatNormalMap,D=N&&!!m.clearcoatRoughnessMap,tt=We&&!!m.diffuseRoughnessMap,Q=ht&&!!m.iridescenceMap,st=ht&&!!m.iridescenceThicknessMap,lt=he&&!!m.sheenColorMap,X=he&&!!m.sheenRoughnessMap,Z=!!m.specularMap,at=!!m.specularColorMap,w=!!m.specularIntensityMap,J=Tt&&!!m.transmissionMap,H=Tt&&!!m.thicknessMap,ot=!!m.gradientMap,it=!!m.alphaMap,rt=m.alphaTest>0,_t=!!m.alphaHash,Pt=!!m.extensions,nt=fn;m.toneMapped&&(Et===null||Et.isXRRenderTarget===!0)&&(nt=i.toneMapping);let bt=Gt?z.isCompressedCubeTexture?z.image[0].mipmaps:z.mipmaps:null,Dt={shaderID:et,shaderType:m.type,shaderName:m.name,vertexShader:Ft,fragmentShader:q,defines:m.defines,customVertexShaderID:ft,customFragmentShaderID:xt,isRawShaderMaterial:m.isRawShaderMaterial===!0,glslVersion:m.glslVersion,precision:Y,batching:ae,batchingColor:ae&&U._colorsTexture!==null,instancing:Lt,instancingColor:Lt&&U.instanceColor!==null,instancingMorph:Lt&&U.morphTexture!==null,outputColorSpace:Et===null?i.outputColorSpace:Et.isXRRenderTarget===!0?Et.texture.colorSpace:zt.workingColorSpace,alphaToCoverage:!!m.alphaToCoverage,map:wt,matcap:qt,envMap:Kt,envMapMode:Kt&&z.mapping,envMapPMREM:Gt,envMapMaxLod:Gt?bt.length-1:null,envMapSize:Gt?bt[0].width:null,aoMap:ye,lightMap:ce,bumpMap:Ne,normalMap:ie,displacementMap:on,emissiveMap:fe,normalMapObjectSpace:ie&&m.normalMapType===YA,normalMapTangentSpace:ie&&m.normalMapType===oa,packedNormalMap:ie&&m.normalMapType===oa&&ep(m.normalMap.format),metalnessMap:ke,roughnessMap:Ve,anisotropy:ze,anisotropyMap:Ut,clearcoat:N,clearcoatMap:M,clearcoatNormalMap:x,clearcoatRoughnessMap:D,diffuseRoughness:We,diffuseRoughnessMap:tt,dispersion:ee,retroreflection:ne,iridescence:ht,iridescenceMap:Q,iridescenceThicknessMap:st,sheen:he,sheenColorMap:lt,sheenRoughnessMap:X,specularMap:Z,specularColorMap:at,specularIntensityMap:w,transmission:Tt,transmissionMap:J,thicknessMap:H,gradientMap:ot,opaque:m.transparent===!1&&m.blending===Fi&&m.alphaToCoverage===!1,alphaMap:it,alphaTest:rt,alphaHash:_t,combine:m.combine,mapUv:wt&&f(m.map.channel),aoMapUv:ye&&f(m.aoMap.channel),lightMapUv:ce&&f(m.lightMap.channel),bumpMapUv:Ne&&f(m.bumpMap.channel),normalMapUv:ie&&f(m.normalMap.channel),displacementMapUv:on&&f(m.displacementMap.channel),emissiveMapUv:fe&&f(m.emissiveMap.channel),metalnessMapUv:ke&&f(m.metalnessMap.channel),roughnessMapUv:Ve&&f(m.roughnessMap.channel),anisotropyMapUv:Ut&&f(m.anisotropyMap.channel),clearcoatMapUv:M&&f(m.clearcoatMap.channel),clearcoatNormalMapUv:x&&f(m.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:D&&f(m.clearcoatRoughnessMap.channel),diffuseRoughnessMapUv:tt&&f(m.diffuseRoughnessMap.channel),iridescenceMapUv:Q&&f(m.iridescenceMap.channel),iridescenceThicknessMapUv:st&&f(m.iridescenceThicknessMap.channel),sheenColorMapUv:lt&&f(m.sheenColorMap.channel),sheenRoughnessMapUv:X&&f(m.sheenRoughnessMap.channel),specularMapUv:Z&&f(m.specularMap.channel),specularColorMapUv:at&&f(m.specularColorMap.channel),specularIntensityMapUv:w&&f(m.specularIntensityMap.channel),transmissionMapUv:J&&f(m.transmissionMap.channel),thicknessMapUv:H&&f(m.thicknessMap.channel),alphaMapUv:it&&f(m.alphaMap.channel),vertexTangents:!!C.attributes.tangent&&(ie||ze),vertexNormals:!!C.attributes.normal,vertexColors:m.vertexColors,vertexAlphas:m.vertexColors===!0&&!!C.attributes.color&&C.attributes.color.itemSize===4,pointsUvs:U.isPoints===!0&&!!C.attributes.uv&&(wt||it),fog:!!V,useFog:m.fog===!0,fogExp2:!!V&&V.isFogExp2,flatShading:m.wireframe===!1&&(m.flatShading===!0||C.attributes.normal===void 0&&ie===!1&&(m.isMeshLambertMaterial||m.isMeshPhongMaterial||m.isMeshStandardMaterial||m.isMeshPhysicalMaterial)),sizeAttenuation:m.sizeAttenuation===!0,logarithmicDepthBuffer:p,reversedDepthBuffer:pt,skinning:U.isSkinnedMesh===!0,hasPositionAttribute:C.attributes.position!==void 0,morphTargets:C.morphAttributes.position!==void 0,morphNormals:C.morphAttributes.normal!==void 0,morphColors:C.morphAttributes.color!==void 0,morphTargetsCount:$,morphTextureStride:vt,numSunLights:_.sun.length,numDirLights:_.directional.length,numPointLights:_.point.length,numSpotLights:_.spot.length,numSpotLightMaps:_.spotLightMap.length,numRectAreaLights:_.rectArea.length,numHemiLights:_.hemi.length,numSunLightShadows:_.sunShadowMap.length,numDirLightShadows:_.directionalShadowMap.length,numPointLightShadows:_.pointShadowMap.length,numSpotLightShadows:_.spotShadowMap.length,numSpotLightShadowsWithMaps:_.numSpotLightShadowsWithMaps,numLightProbes:_.numLightProbes,numLightProbeGrids:B.filter(ut=>ut.texture!==null).length,numClippingPlanes:r.numPlanes,numClipIntersection:r.numIntersection,dithering:m.dithering,shadowMapEnabled:i.shadowMap.enabled&&O.length>0,shadowMapType:i.shadowMap.type,toneMapping:nt,decodeVideoTexture:wt&&m.map.isVideoTexture===!0&&zt.getTransfer(m.map.colorSpace)===Zt,decodeVideoTextureEmissive:fe&&m.emissiveMap.isVideoTexture===!0&&zt.getTransfer(m.emissiveMap.colorSpace)===Zt,premultipliedAlpha:m.premultipliedAlpha,doubleSided:m.side===Ke,flipSided:m.side===Fe,useDepthPacking:m.depthPacking>=0,depthPacking:m.depthPacking||0,index0AttributeName:m.index0AttributeName,extensionClipCullDistance:Pt&&m.extensions.clipCullDistance===!0&&e.has("WEBGL_clip_cull_distance"),extensionMultiDraw:(Pt&&m.extensions.multiDraw===!0||ae)&&e.has("WEBGL_multi_draw"),rendererExtensionParallelShaderCompile:e.has("KHR_parallel_shader_compile"),customProgramCacheKey:m.customProgramCacheKey()};return Dt.vertexUv1s=A.has(1),Dt.vertexUv2s=A.has(2),Dt.vertexUv3s=A.has(3),A.clear(),Dt}function v(m){let _=[];if(m.shaderID?_.push(m.shaderID):(_.push(m.customVertexShaderID),_.push(m.customFragmentShaderID)),m.defines!==void 0)for(let O in m.defines)_.push(O),_.push(m.defines[O]);return m.isRawShaderMaterial===!1&&(d(_,m),u(_,m),_.push(i.outputColorSpace)),_.push(m.customProgramCacheKey),_.join()}function d(m,_){m.push(_.precision),m.push(_.outputColorSpace),m.push(_.envMapMode),m.push(_.envMapPMREM),m.push(_.envMapMaxLod),m.push(_.envMapSize),m.push(_.mapUv),m.push(_.alphaMapUv),m.push(_.lightMapUv),m.push(_.aoMapUv),m.push(_.bumpMapUv),m.push(_.normalMapUv),m.push(_.displacementMapUv),m.push(_.emissiveMapUv),m.push(_.metalnessMapUv),m.push(_.roughnessMapUv),m.push(_.anisotropyMapUv),m.push(_.clearcoatMapUv),m.push(_.clearcoatNormalMapUv),m.push(_.clearcoatRoughnessMapUv),m.push(_.diffuseRoughnessMapUv),m.push(_.iridescenceMapUv),m.push(_.iridescenceThicknessMapUv),m.push(_.sheenColorMapUv),m.push(_.sheenRoughnessMapUv),m.push(_.specularMapUv),m.push(_.specularColorMapUv),m.push(_.specularIntensityMapUv),m.push(_.transmissionMapUv),m.push(_.thicknessMapUv),m.push(_.combine),m.push(_.fogExp2),m.push(_.sizeAttenuation),m.push(_.morphTargetsCount),m.push(_.numSunLights),m.push(_.numDirLights),m.push(_.numPointLights),m.push(_.numSpotLights),m.push(_.numSpotLightMaps),m.push(_.numHemiLights),m.push(_.numRectAreaLights),m.push(_.numSunLightShadows),m.push(_.numDirLightShadows),m.push(_.numPointLightShadows),m.push(_.numSpotLightShadows),m.push(_.numSpotLightShadowsWithMaps),m.push(_.numLightProbes),m.push(_.numLightProbeGrids),m.push(_.shadowMapType),m.push(_.toneMapping),m.push(_.numClippingPlanes),m.push(_.numClipIntersection),m.push(_.depthPacking)}function u(m,_){a.disableAll(),_.instancing&&a.enable(0),_.instancingColor&&a.enable(1),_.instancingMorph&&a.enable(2),_.matcap&&a.enable(3),_.envMap&&a.enable(4),_.normalMapObjectSpace&&a.enable(5),_.normalMapTangentSpace&&a.enable(6),_.clearcoat&&a.enable(7),_.iridescence&&a.enable(8),_.alphaTest&&a.enable(9),_.vertexColors&&a.enable(10),_.vertexAlphas&&a.enable(11),_.vertexUv1s&&a.enable(12),_.vertexUv2s&&a.enable(13),_.vertexUv3s&&a.enable(14),_.vertexTangents&&a.enable(15),_.anisotropy&&a.enable(16),_.alphaHash&&a.enable(17),_.batching&&a.enable(18),_.dispersion&&a.enable(19),_.retroreflection&&a.enable(24),_.diffuseRoughness&&a.enable(25),_.batchingColor&&a.enable(20),_.gradientMap&&a.enable(21),_.packedNormalMap&&a.enable(22),_.vertexNormals&&a.enable(23),m.push(a.mask),a.disableAll(),_.fog&&a.enable(0),_.useFog&&a.enable(1),_.flatShading&&a.enable(2),_.logarithmicDepthBuffer&&a.enable(3),_.reversedDepthBuffer&&a.enable(4),_.skinning&&a.enable(5),_.morphTargets&&a.enable(6),_.morphNormals&&a.enable(7),_.morphColors&&a.enable(8),_.premultipliedAlpha&&a.enable(9),_.shadowMapEnabled&&a.enable(10),_.doubleSided&&a.enable(11),_.flipSided&&a.enable(12),_.useDepthPacking&&a.enable(13),_.dithering&&a.enable(14),_.transmission&&a.enable(15),_.sheen&&a.enable(16),_.opaque&&a.enable(17),_.pointsUvs&&a.enable(18),_.decodeVideoTexture&&a.enable(19),_.decodeVideoTextureEmissive&&a.enable(20),_.alphaToCoverage&&a.enable(21),_.numLightProbeGrids>0&&a.enable(22),_.hasPositionAttribute&&a.enable(23),m.push(a.mask)}function S(m){let _=c[m.type],O;if(_){let R=gn[_];O=rl.clone(R.uniforms)}else O=m.uniforms;return O}function I(m,_){let O=h.get(_);return O!==void 0?++O.usedTimes:(O=new $f(i,_,m,s),l.push(O),h.set(_,O)),O}function b(m){if(--m.usedTimes===0){let _=l.indexOf(m);l[_]=l[l.length-1],l.pop(),h.delete(m.cacheKey),m.destroy()}}function T(m){o.remove(m)}function E(){o.dispose()}return{getParameters:g,getProgramCacheKey:v,getUniforms:S,acquireProgram:I,releaseProgram:b,releaseShaderCache:T,programs:l,dispose:E}}function ip(){let i=new WeakMap;function t(a){return i.has(a)}function e(a){let o=i.get(a);return o===void 0&&(o={},i.set(a,o)),o}function n(a){i.delete(a)}function s(a,o,A){i.get(a)[o]=A}function r(){i=new WeakMap}return{has:t,get:e,remove:n,update:s,dispose:r}}function sp(i,t){return i.groupOrder!==t.groupOrder?i.groupOrder-t.groupOrder:i.renderOrder!==t.renderOrder?i.renderOrder-t.renderOrder:i.material.id!==t.material.id?i.material.id-t.material.id:i.materialVariant!==t.materialVariant?i.materialVariant-t.materialVariant:i.z!==t.z?i.z-t.z:i.id-t.id}function El(i,t){return i.groupOrder!==t.groupOrder?i.groupOrder-t.groupOrder:i.renderOrder!==t.renderOrder?i.renderOrder-t.renderOrder:i.z!==t.z?t.z-i.z:i.id-t.id}function Tl(){let i=[],t=0,e=[],n=[],s=[];function r(){t=0,e.length=0,n.length=0,s.length=0}function a(c){let f=0;return c.isInstancedMesh&&(f+=2),c.isSkinnedMesh&&(f+=1),f}function o(c,f,g,v,d,u){let S=i[t];return S===void 0?(S={id:c.id,object:c,geometry:f,material:g,materialVariant:a(c),groupOrder:v,renderOrder:c.renderOrder,z:d,group:u},i[t]=S):(S.id=c.id,S.object=c,S.geometry=f,S.material=g,S.materialVariant=a(c),S.groupOrder=v,S.renderOrder=c.renderOrder,S.z=d,S.group=u),t++,S}function A(c,f,g,v,d,u,S){S.reversedDepth===!0&&(d=-d);let I=o(c,f,g,v,d,u);g.transmission>0?n.push(I):g.transparent===!0?s.push(I):e.push(I)}function l(c,f,g,v,d,u){let S=o(c,f,g,v,d,u);g.transmission>0?n.unshift(S):g.transparent===!0?s.unshift(S):e.unshift(S)}function h(c,f){e.length>1&&e.sort(c||sp),n.length>1&&n.sort(f||El),s.length>1&&s.sort(f||El)}function p(){for(let c=t,f=i.length;c<f;c++){let g=i[c];if(g.id===null)break;g.id=null,g.object=null,g.geometry=null,g.material=null,g.group=null}}return{opaque:e,transmissive:n,transparent:s,init:r,push:A,unshift:l,finish:p,sort:h}}function rp(){let i=new WeakMap;function t(n,s){let r=i.get(n),a;return r===void 0?(a=new Tl,i.set(n,[a])):s>=r.length?(a=new Tl,r.push(a)):a=r[s],a}function e(){i=new WeakMap}return{get:t,dispose:e}}function ap(){let i={};return{get:function(t){if(i[t.id]!==void 0)return i[t.id];let e;switch(t.type){case"SunLight":case"DirectionalLight":e={direction:new G,color:new Ot};break;case"SpotLight":e={position:new G,direction:new G,color:new Ot,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case"PointLight":e={position:new G,color:new Ot,distance:0,decay:0};break;case"HemisphereLight":e={direction:new G,skyColor:new Ot,groundColor:new Ot};break;case"RectAreaLight":e={color:new Ot,position:new G,halfWidth:new G,halfHeight:new G};break}return i[t.id]=e,e}}}function op(){let i={};return{get:function(t){if(i[t.id]!==void 0)return i[t.id];let e;switch(t.type){case"SunLight":case"DirectionalLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ht};break;case"SpotLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ht};break;case"PointLight":e={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ht,shadowCameraNear:1,shadowCameraFar:1e3};break}return i[t.id]=e,e}}}var Ap=0;function lp(i,t){return(t.castShadow?2:0)-(i.castShadow?2:0)+(t.map?1:0)-(i.map?1:0)}function cp(i){let t=new ap,e=op(),n={version:0,hash:{sunLength:-1,directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numSunShadows:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],sun:[],sunShadow:[],sunShadowMap:[],sunShadowMatrix:[],sunShadowCascade:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let l=0;l<9;l++)n.probe.push(new G);let s=new G,r=new re,a=new re;function o(l){let h=0,p=0,c=0;for(let B=0;B<9;B++)n.probe[B].set(0,0,0);let f=0,g=0,v=0,d=0,u=0,S=0,I=0,b=0,T=0,E=0,m=0,_=0,O=0,R=0;l.sort(lp);for(let B=0,V=l.length;B<V;B++){let C=l[B],W=C.color,K=C.intensity,z=C.distance,et=null;if(C.shadow&&C.shadow.map&&(C.shadow.map.texture.format===pn?et=C.shadow.map.texture:et=C.shadow.map.depthTexture||C.shadow.map.texture),C.isAmbientLight)h+=W.r*K,p+=W.g*K,c+=W.b*K;else if(C.isLightProbe){for(let Y=0;Y<9;Y++)n.probe[Y].addScaledVector(C.sh.coefficients[Y],K);R++}else if(C.isSunLight){let Y=t.get(C);if(Y.color.copy(C.color).multiplyScalar(C.intensity),C.castShadow){let j=C.shadow,$=e.get(C);$.shadowIntensity=j.intensity,$.shadowBias=j.bias,$.shadowNormalBias=j.normalBias,$.shadowRadius=j.radius,$.shadowMapSize.copy(j.mapSize).multiply(j.getFrameExtents()),n.sunShadow[g]=$,n.sunShadowMap[g]=et;let vt=j.getViewportCount();for(let Ft=0;Ft<vt;Ft++)n.sunShadowMatrix[v+Ft]=j.getMatrix(Ft),n.sunShadowCascade[v+Ft]=j._cascadeData[Ft];v+=vt,g++}n.sun[f]=Y,f++}else if(C.isDirectionalLight){let Y=t.get(C);if(Y.color.copy(C.color).multiplyScalar(C.intensity),C.castShadow){let j=C.shadow,$=e.get(C);$.shadowIntensity=j.intensity,$.shadowBias=j.bias,$.shadowNormalBias=j.normalBias,$.shadowRadius=j.radius,$.shadowMapSize=j.mapSize,n.directionalShadow[d]=$,n.directionalShadowMap[d]=et,n.directionalShadowMatrix[d]=C.shadow.matrix,T++}n.directional[d]=Y,d++}else if(C.isSpotLight){let Y=t.get(C);Y.position.setFromMatrixPosition(C.matrixWorld),Y.color.copy(W).multiplyScalar(K),Y.distance=z,Y.coneCos=Math.cos(C.angle),Y.penumbraCos=Math.cos(C.angle*(1-C.penumbra)),Y.decay=C.decay,n.spot[S]=Y;let j=C.shadow;if(C.map&&(n.spotLightMap[_]=C.map,_++,j.updateMatrices(C),C.castShadow&&O++),n.spotLightMatrix[S]=j.matrix,C.castShadow){let $=e.get(C);$.shadowIntensity=j.intensity,$.shadowBias=j.bias,$.shadowNormalBias=j.normalBias,$.shadowRadius=j.radius,$.shadowMapSize=j.mapSize,n.spotShadow[S]=$,n.spotShadowMap[S]=et,m++}S++}else if(C.isRectAreaLight){let Y=t.get(C);Y.color.copy(W).multiplyScalar(K),Y.halfWidth.set(C.width*.5,0,0),Y.halfHeight.set(0,C.height*.5,0),n.rectArea[I]=Y,I++}else if(C.isPointLight){let Y=t.get(C);if(Y.color.copy(C.color).multiplyScalar(C.intensity),Y.distance=C.distance,Y.decay=C.decay,C.castShadow){let j=C.shadow,$=e.get(C);$.shadowIntensity=j.intensity,$.shadowBias=j.bias,$.shadowNormalBias=j.normalBias,$.shadowRadius=j.radius,$.shadowMapSize=j.mapSize,$.shadowCameraNear=j.camera.near,$.shadowCameraFar=j.camera.far,n.pointShadow[u]=$,n.pointShadowMap[u]=et,n.pointShadowMatrix[u]=C.shadow.matrix,E++}n.point[u]=Y,u++}else if(C.isHemisphereLight){let Y=t.get(C);Y.skyColor.copy(C.color).multiplyScalar(K),Y.groundColor.copy(C.groundColor).multiplyScalar(K),n.hemi[b]=Y,b++}}I>0&&(i.has("OES_texture_float_linear")===!0?(n.rectAreaLTC1=dt.LTC_FLOAT_1,n.rectAreaLTC2=dt.LTC_FLOAT_2):(n.rectAreaLTC1=dt.LTC_HALF_1,n.rectAreaLTC2=dt.LTC_HALF_2)),n.ambient[0]=h,n.ambient[1]=p,n.ambient[2]=c;let U=n.hash;(U.sunLength!==f||U.directionalLength!==d||U.pointLength!==u||U.spotLength!==S||U.rectAreaLength!==I||U.hemiLength!==b||U.numSunShadows!==g||U.numDirectionalShadows!==T||U.numPointShadows!==E||U.numSpotShadows!==m||U.numSpotMaps!==_||U.numLightProbes!==R)&&(n.sun.length=f,n.directional.length=d,n.spot.length=S,n.rectArea.length=I,n.point.length=u,n.hemi.length=b,n.sunShadow.length=g,n.sunShadowMap.length=g,n.sunShadowMatrix.length=v,n.sunShadowCascade.length=v,n.directionalShadow.length=T,n.directionalShadowMap.length=T,n.directionalShadowMatrix.length=T,n.pointShadow.length=E,n.pointShadowMap.length=E,n.pointShadowMatrix.length=E,n.spotShadow.length=m,n.spotShadowMap.length=m,n.spotLightMatrix.length=m+_-O,n.spotLightMap.length=_,n.numSpotLightShadowsWithMaps=O,n.numLightProbes=R,U.sunLength=f,U.directionalLength=d,U.pointLength=u,U.spotLength=S,U.rectAreaLength=I,U.hemiLength=b,U.numSunShadows=g,U.numDirectionalShadows=T,U.numPointShadows=E,U.numSpotShadows=m,U.numSpotMaps=_,U.numLightProbes=R,n.version=Ap++)}function A(l,h){let p=0,c=0,f=0,g=0,v=0,d=0,u=h.matrixWorldInverse;for(let S=0,I=l.length;S<I;S++){let b=l[S];if(b.isSunLight){let T=n.sun[p];T.direction.setFromMatrixPosition(b.matrixWorld),T.direction.transformDirection(u),p++}else if(b.isDirectionalLight){let T=n.directional[c];T.direction.setFromMatrixPosition(b.matrixWorld),s.setFromMatrixPosition(b.target.matrixWorld),T.direction.sub(s),T.direction.transformDirection(u),c++}else if(b.isSpotLight){let T=n.spot[g];T.position.setFromMatrixPosition(b.matrixWorld),T.position.applyMatrix4(u),T.direction.setFromMatrixPosition(b.matrixWorld),s.setFromMatrixPosition(b.target.matrixWorld),T.direction.sub(s),T.direction.transformDirection(u),g++}else if(b.isRectAreaLight){let T=n.rectArea[v];T.position.setFromMatrixPosition(b.matrixWorld),T.position.applyMatrix4(u),a.identity(),r.copy(b.matrixWorld),r.premultiply(u),a.extractRotation(r),T.halfWidth.set(b.width*.5,0,0),T.halfHeight.set(0,b.height*.5,0),T.halfWidth.applyMatrix4(a),T.halfHeight.applyMatrix4(a),v++}else if(b.isPointLight){let T=n.point[f];T.position.setFromMatrixPosition(b.matrixWorld),T.position.applyMatrix4(u),f++}else if(b.isHemisphereLight){let T=n.hemi[d];T.direction.setFromMatrixPosition(b.matrixWorld),T.direction.transformDirection(u),d++}}}return{setup:o,setupView:A,state:n}}function wl(i){let t=new cp(i),e=[],n=[],s=[];function r(p){h.camera=p,e.length=0,n.length=0,s.length=0}function a(p){p.isLightProbeGrid?s.push(p):e.push(p)}function o(p){n.push(p)}function A(){t.setup(e),s.sort((p,c)=>p.priority-c.priority||p.id-c.id)}function l(p){t.setupView(e,p)}let h={lightsArray:e,shadowsArray:n,lightProbeGridArray:s,camera:null,lights:t,transmissionRenderTarget:{},textureUnits:0};return{init:r,state:h,setupLights:A,setupLightsView:l,pushLight:a,pushShadow:o}}function hp(i){let t=new WeakMap;function e(s,r=0){let a=t.get(s),o;return a===void 0?(o=new wl(i),t.set(s,[o])):r>=a.length?(o=new wl(i),a.push(o)):o=a[r],o}function n(){t=new WeakMap}return{get:e,dispose:n}}var up=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,dp=`uniform sampler2D shadow_pass;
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
}`,fp=[new G(1,0,0),new G(-1,0,0),new G(0,1,0),new G(0,-1,0),new G(0,0,1),new G(0,0,-1)],pp=[new G(0,-1,0),new G(0,-1,0),new G(0,0,1),new G(0,0,-1),new G(0,-1,0),new G(0,-1,0)],Rl=new re,gs=new G,Ro=new G;function mp(i,t,e){let n=new ni,s=new Ht,r=new Ht,a=new te,o=new or,A=new Ar,l={},h=e.maxTextureSize,p={[Xn]:Fe,[Fe]:Xn,[Ke]:Ke},c=new dn({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new Ht},radius:{value:4}},vertexShader:up,fragmentShader:dp}),f=c.clone();f.defines.HORIZONTAL_PASS=1;let g=new un;g.setAttribute("position",new Ze(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));let v=new Ue(g,c),d=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=as;let u=this.type;this.render=function(E,m,_){if(d.enabled===!1||d.autoUpdate===!1&&d.needsUpdate===!1||E.length===0)return;this.type===MA&&(Rt("WebGLShadowMap: PCFSoftShadowMap has been removed. Using PCFShadowMap instead."),this.type=as);let O=i.getRenderTarget(),R=i.getActiveCubeFace(),U=i.getActiveMipmapLevel(),B=i.state;B.setBlending(si),B.buffers.depth.getReversed()===!0?B.buffers.color.setClear(0,0,0,0):B.buffers.color.setClear(1,1,1,1),B.buffers.depth.setTest(!0),B.setScissorTest(!1);let V=u!==this.type;V&&m.traverse(function(C){C.material&&(Array.isArray(C.material)?C.material.forEach(W=>W.needsUpdate=!0):C.material.needsUpdate=!0)});for(let C=0,W=E.length;C<W;C++){let K=E[C],z=K.shadow;if(z===void 0){Rt("WebGLShadowMap:",K,"has no shadow.");continue}if(z.autoUpdate===!1&&z.needsUpdate===!1)continue;s.copy(z.mapSize);let et=z.getFrameExtents();s.multiply(et),r.copy(z.mapSize),(s.x>h||s.y>h)&&(s.x>h&&(r.x=Math.floor(h/et.x),s.x=r.x*et.x,z.mapSize.x=r.x),s.y>h&&(r.y=Math.floor(h/et.y),s.y=r.y*et.y,z.mapSize.y=r.y));let Y=i.state.buffers.depth.getReversed();if(z.camera._reversedDepth=Y,z.map===null||V===!0){if(z.map!==null&&(z.map.depthTexture!==null&&(z.map.depthTexture.dispose(),z.map.depthTexture=null),z.map.dispose()),this.type===Ui){if(K.isPointLight){Rt("WebGLShadowMap: VSM shadow maps are not supported for PointLights. Use PCF or BasicShadowMap instead.");continue}z.map=new Ce(s.x,s.y,{format:pn,type:an,minFilter:le,magFilter:le,generateMipmaps:!1}),z.map.texture.name=K.name+".shadowMap",z.map.depthTexture=new nn(s.x,s.y,rn),z.map.depthTexture.name=K.name+".shadowMapDepth",z.map.depthTexture.format=Tn,z.map.depthTexture.compareFunction=null,z.map.depthTexture.minFilter=xe,z.map.depthTexture.magFilter=xe}else K.isPointLight?(z.map=new ys(s.x),z.map.depthTexture=new ns(s.x,Oe)):(z.map=new Ce(s.x,s.y),z.map.depthTexture=new nn(s.x,s.y,Oe)),z.map.depthTexture.name=K.name+".shadowMap",z.map.depthTexture.format=Tn,this.type===as?(z.map.depthTexture.compareFunction=Y?fo:uo,z.map.depthTexture.minFilter=le,z.map.depthTexture.magFilter=le):(z.map.depthTexture.compareFunction=null,z.map.depthTexture.minFilter=xe,z.map.depthTexture.magFilter=xe);z.camera.updateProjectionMatrix()}z.map.isWebGLCubeRenderTarget!==!0&&(z.map.width!==s.x||z.map.height!==s.y)&&z.map.setSize(s.x,s.y);let j=z.map.isWebGLCubeRenderTarget?6:z.getViewportCount();K.isPointLight!==!0&&z.updateMatrices(K,_);let $=(z.camera.layers.mask&4294967294)!==0?z.camera.layers:_.layers;for(let vt=0;vt<j;vt++){let Ft=z.getCamera(vt);if(K.isPointLight){let q=z.camera,ft=z.matrix,xt=K.distance||q.far;xt!==q.far&&(q.far=xt,q.updateProjectionMatrix()),gs.setFromMatrixPosition(K.matrixWorld),q.position.copy(gs),Ro.copy(q.position),Ro.add(fp[vt]),q.up.copy(pp[vt]),q.lookAt(Ro),q.updateMatrixWorld(),ft.makeTranslation(-gs.x,-gs.y,-gs.z),Rl.multiplyMatrices(q.projectionMatrix,q.matrixWorldInverse),z._frustum.setFromProjectionMatrix(Rl,q.coordinateSystem,q.reversedDepth)}if(z.map.isWebGLCubeRenderTarget)i.setRenderTarget(z.map,vt),i.clear();else{vt===0&&(i.setRenderTarget(z.map),i.clear());let q=z.getViewport(vt);a.set(r.x*q.x,r.y*q.y,r.x*q.z,r.y*q.w),B.viewport(a)}n=z.getFrustum(vt),b(m,_,Ft,K,$,this.type)}z.isPointLightShadow!==!0&&this.type===Ui&&S(z,_),z.needsUpdate=!1}u=this.type,d.needsUpdate=!1,i.setRenderTarget(O,R,U)};function S(E,m){let _=t.update(v);c.defines.VSM_SAMPLES!==E.blurSamples&&(c.defines.VSM_SAMPLES=E.blurSamples,f.defines.VSM_SAMPLES=E.blurSamples,c.needsUpdate=!0,f.needsUpdate=!0),E.mapPass===null?E.mapPass=new Ce(s.x,s.y,{format:pn,type:an}):(E.mapPass.width!==E.map.width||E.mapPass.height!==E.map.height)&&E.mapPass.setSize(E.map.width,E.map.height),c.uniforms.shadow_pass.value=E.map.depthTexture,c.uniforms.resolution.value.set(E.map.width,E.map.height),c.uniforms.radius.value=E.radius,i.setRenderTarget(E.mapPass),i.clear(),i.renderBufferDirect(m,null,_,c,v,null),f.uniforms.shadow_pass.value=E.mapPass.texture,f.uniforms.resolution.value.set(E.map.width,E.map.height),f.uniforms.radius.value=E.radius,i.setRenderTarget(E.map),i.clear(),i.renderBufferDirect(m,null,_,f,v,null)}function I(E,m,_,O){let R=null,U=_.isPointLight===!0?E.customDistanceMaterial:E.customDepthMaterial;if(U!==void 0)R=U;else if(R=_.isPointLight===!0?A:o,i.localClippingEnabled&&m.clipShadows===!0&&Array.isArray(m.clippingPlanes)&&m.clippingPlanes.length!==0||m.displacementMap&&m.displacementScale!==0||m.alphaMap&&m.alphaTest>0||m.map&&m.alphaTest>0||m.alphaToCoverage===!0){let B=R.uuid,V=m.uuid,C=l[B];C===void 0&&(C={},l[B]=C);let W=C[V];W===void 0&&(W=R.clone(),C[V]=W,m.addEventListener("dispose",T)),R=W}if(R.visible=m.visible,R.wireframe=m.wireframe,O===Ui?R.side=m.shadowSide!==null?m.shadowSide:m.side:R.side=m.shadowSide!==null?m.shadowSide:p[m.side],R.alphaMap=m.alphaMap,R.alphaTest=m.alphaToCoverage===!0?.5:m.alphaTest,R.map=m.map,R.clipShadows=m.clipShadows,R.clippingPlanes=m.clippingPlanes,R.clipIntersection=m.clipIntersection,R.displacementMap=m.displacementMap,R.displacementScale=m.displacementScale,R.displacementBias=m.displacementBias,R.wireframeLinewidth=m.wireframeLinewidth,R.linewidth=m.linewidth,_.isPointLight===!0&&R.isMeshDistanceMaterial===!0){let B=i.properties.get(R);B.light=_}return R}function b(E,m,_,O,R,U){if(E.visible===!1)return;if(E.layers.test(R)&&(E.isMesh||E.isLine||E.isPoints)&&(E.castShadow||E.receiveShadow&&U===Ui)&&(!E.frustumCulled||E.intersectsFrustum(n))){E.modelViewMatrix.multiplyMatrices(_.matrixWorldInverse,E.matrixWorld);let C=t.update(E),W=E.material;if(Array.isArray(W)){let K=C.groups;for(let z=0,et=K.length;z<et;z++){let Y=K[z],j=W[Y.materialIndex];if(j&&j.visible){let $=I(E,j,O,U);E.onBeforeShadow(i,E,m,_,C,$,Y),i.renderBufferDirect(_,null,C,$,E,Y),E.onAfterShadow(i,E,m,_,C,$,Y)}}}else if(W.visible){let K=I(E,W,O,U);E.onBeforeShadow(i,E,m,_,C,K,null),i.renderBufferDirect(_,null,C,K,E,null),E.onAfterShadow(i,E,m,_,C,K,null)}}let V=E.children;for(let C=0,W=V.length;C<W;C++)b(V[C],m,_,O,R,U)}function T(E){E.target.removeEventListener("dispose",T);for(let _ in l){let O=l[_],R=E.target.uuid;R in O&&(O[R].dispose(),delete O[R])}}}function gp(i,t){function e(){let w=!1,J=new te,H=null,ot=new te(0,0,0,0);return{setMask:function(it){H!==it&&!w&&(i.colorMask(it,it,it,it),H=it)},setLocked:function(it){w=it},setClear:function(it,rt,_t,Pt,nt){nt===!0&&(it*=Pt,rt*=Pt,_t*=Pt),J.set(it,rt,_t,Pt),ot.equals(J)===!1&&(i.clearColor(it,rt,_t,Pt),ot.copy(J))},reset:function(){w=!1,H=null,ot.set(-1,0,0,0)}}}function n(){let w=!1,J=!1,H=null,ot=null,it=null;return{setReversed:function(rt){if(J!==rt){let _t=t.get("EXT_clip_control");rt?_t.clipControlEXT(_t.LOWER_LEFT_EXT,_t.ZERO_TO_ONE_EXT):_t.clipControlEXT(_t.LOWER_LEFT_EXT,_t.NEGATIVE_ONE_TO_ONE_EXT),J=rt;let Pt=it;it=null,this.setClear(Pt)}},getReversed:function(){return J},setTest:function(rt){rt?pt(i.DEPTH_TEST):Lt(i.DEPTH_TEST)},setMask:function(rt){H!==rt&&!w&&(i.depthMask(rt),H=rt)},setFunc:function(rt){if(J&&(rt=nl[rt]),ot!==rt){switch(rt){case Xs:i.depthFunc(i.NEVER);break;case Zs:i.depthFunc(i.ALWAYS);break;case qs:i.depthFunc(i.LESS);break;case _i:i.depthFunc(i.LEQUAL);break;case Js:i.depthFunc(i.EQUAL);break;case Ks:i.depthFunc(i.GEQUAL);break;case Qs:i.depthFunc(i.GREATER);break;case js:i.depthFunc(i.NOTEQUAL);break;default:i.depthFunc(i.LEQUAL)}ot=rt}},setLocked:function(rt){w=rt},setClear:function(rt){it!==rt&&(it=rt,J&&(rt=1-rt),i.clearDepth(rt))},reset:function(){w=!1,H=null,ot=null,it=null,J=!1}}}function s(){let w=!1,J=null,H=null,ot=null,it=null,rt=null,_t=null,Pt=null,nt=null;return{setTest:function(bt){w||(bt?pt(i.STENCIL_TEST):Lt(i.STENCIL_TEST))},setMask:function(bt){J!==bt&&!w&&(i.stencilMask(bt),J=bt)},setFunc:function(bt,Dt,ut){(H!==bt||ot!==Dt||it!==ut)&&(i.stencilFunc(bt,Dt,ut),H=bt,ot=Dt,it=ut)},setOp:function(bt,Dt,ut){(rt!==bt||_t!==Dt||Pt!==ut)&&(i.stencilOp(bt,Dt,ut),rt=bt,_t=Dt,Pt=ut)},setLocked:function(bt){w=bt},setClear:function(bt){nt!==bt&&(i.clearStencil(bt),nt=bt)},reset:function(){w=!1,J=null,H=null,ot=null,it=null,rt=null,_t=null,Pt=null,nt=null}}}let r=new e,a=new n,o=new s,A={},l=new WeakMap,h={},p={},c={},f=new WeakMap,g=[],v=null,d=!1,u=null,S=null,I=null,b=null,T=null,E=null,m=null,_=new Ot(0,0,0),O=0,R=!1,U=null,B=null,V=null,C=null,W=null,K=i.getParameter(i.MAX_COMBINED_TEXTURE_IMAGE_UNITS),z=!1,et=0,Y=i.getParameter(i.VERSION);Y.indexOf("WebGL")!==-1?(et=parseFloat(/^WebGL (\d)/.exec(Y)[1]),z=et>=1):Y.indexOf("OpenGL ES")!==-1&&(et=parseFloat(/^OpenGL ES (\d)/.exec(Y)[1]),z=et>=2);let j=null,$={},vt=i.getParameter(i.SCISSOR_BOX),Ft=i.getParameter(i.VIEWPORT),q=new te().fromArray(vt),ft=new te().fromArray(Ft);function xt(w,J,H,ot){let it=new Uint8Array(4),rt=i.createTexture();i.bindTexture(w,rt),i.texParameteri(w,i.TEXTURE_MIN_FILTER,i.NEAREST),i.texParameteri(w,i.TEXTURE_MAG_FILTER,i.NEAREST);for(let _t=0;_t<H;_t++)w===i.TEXTURE_3D||w===i.TEXTURE_2D_ARRAY?i.texImage3D(J,0,i.RGBA,1,1,ot,0,i.RGBA,i.UNSIGNED_BYTE,it):i.texImage2D(J+_t,0,i.RGBA,1,1,0,i.RGBA,i.UNSIGNED_BYTE,it);return rt}let Et={};Et[i.TEXTURE_2D]=xt(i.TEXTURE_2D,i.TEXTURE_2D,1),Et[i.TEXTURE_CUBE_MAP]=xt(i.TEXTURE_CUBE_MAP,i.TEXTURE_CUBE_MAP_POSITIVE_X,6),Et[i.TEXTURE_2D_ARRAY]=xt(i.TEXTURE_2D_ARRAY,i.TEXTURE_2D_ARRAY,1,1),Et[i.TEXTURE_3D]=xt(i.TEXTURE_3D,i.TEXTURE_3D,1,1),r.setClear(0,0,0,1),a.setClear(1),o.setClear(0),pt(i.DEPTH_TEST),a.setFunc(_i),Ne(!1),ie(Ya),pt(i.CULL_FACE),ye(si);function pt(w){h[w]!==!0&&(i.enable(w),h[w]=!0)}function Lt(w){h[w]!==!1&&(i.disable(w),h[w]=!1)}function ae(w,J){return c[w]!==J?(i.bindFramebuffer(w,J),c[w]=J,w===i.DRAW_FRAMEBUFFER&&(c[i.FRAMEBUFFER]=J),w===i.FRAMEBUFFER&&(c[i.DRAW_FRAMEBUFFER]=J),!0):!1}function wt(w,J){let H=g,ot=!1;if(w){H=f.get(J),H===void 0&&(H=[],f.set(J,H));let it=w.textures;if(H.length!==it.length||H[0]!==i.COLOR_ATTACHMENT0){for(let rt=0,_t=it.length;rt<_t;rt++)H[rt]=i.COLOR_ATTACHMENT0+rt;H.length=it.length,ot=!0}}else H[0]!==i.BACK&&(H[0]=i.BACK,ot=!0);ot&&i.drawBuffers(H)}function qt(w){return v!==w?(i.useProgram(w),v=w,!0):!1}let Kt={[ri]:i.FUNC_ADD,[bA]:i.FUNC_SUBTRACT,[EA]:i.FUNC_REVERSE_SUBTRACT};Kt[TA]=i.MIN,Kt[wA]=i.MAX;let Gt={[RA]:i.ZERO,[IA]:i.ONE,[CA]:i.SRC_COLOR,[Ja]:i.SRC_ALPHA,[PA]:i.SRC_ALPHA_SATURATE,[LA]:i.DST_COLOR,[FA]:i.DST_ALPHA,[UA]:i.ONE_MINUS_SRC_COLOR,[Ka]:i.ONE_MINUS_SRC_ALPHA,[DA]:i.ONE_MINUS_DST_COLOR,[NA]:i.ONE_MINUS_DST_ALPHA,[BA]:i.CONSTANT_COLOR,[OA]:i.ONE_MINUS_CONSTANT_COLOR,[GA]:i.CONSTANT_ALPHA,[kA]:i.ONE_MINUS_CONSTANT_ALPHA};function ye(w,J,H,ot,it,rt,_t,Pt,nt,bt){if(w===si){d===!0&&(Lt(i.BLEND),d=!1);return}if(d===!1&&(pt(i.BLEND),d=!0),w!==_A){if(w!==u||bt!==R){if((S!==ri||T!==ri)&&(i.blendEquation(i.FUNC_ADD),S=ri,T=ri),bt)switch(w){case Fi:i.blendFuncSeparate(i.ONE,i.ONE_MINUS_SRC_ALPHA,i.ONE,i.ONE_MINUS_SRC_ALPHA);break;case Xa:i.blendFunc(i.ONE,i.ONE);break;case Za:i.blendFuncSeparate(i.ZERO,i.ONE_MINUS_SRC_COLOR,i.ZERO,i.ONE);break;case qa:i.blendFuncSeparate(i.DST_COLOR,i.ONE_MINUS_SRC_ALPHA,i.ZERO,i.ONE);break;default:It("WebGLState: Invalid blending: ",w);break}else switch(w){case Fi:i.blendFuncSeparate(i.SRC_ALPHA,i.ONE_MINUS_SRC_ALPHA,i.ONE,i.ONE_MINUS_SRC_ALPHA);break;case Xa:i.blendFuncSeparate(i.SRC_ALPHA,i.ONE,i.ONE,i.ONE);break;case Za:It("WebGLState: SubtractiveBlending requires material.premultipliedAlpha = true");break;case qa:It("WebGLState: MultiplyBlending requires material.premultipliedAlpha = true");break;default:It("WebGLState: Invalid blending: ",w);break}I=null,b=null,E=null,m=null,_.set(0,0,0),O=0,u=w,R=bt}return}it=it||J,rt=rt||H,_t=_t||ot,(J!==S||it!==T)&&(i.blendEquationSeparate(Kt[J],Kt[it]),S=J,T=it),(H!==I||ot!==b||rt!==E||_t!==m)&&(i.blendFuncSeparate(Gt[H],Gt[ot],Gt[rt],Gt[_t]),I=H,b=ot,E=rt,m=_t),(Pt.equals(_)===!1||nt!==O)&&(i.blendColor(Pt.r,Pt.g,Pt.b,nt),_.copy(Pt),O=nt),u=w,R=!1}function ce(w,J){w.side===Ke?Lt(i.CULL_FACE):pt(i.CULL_FACE);let H=w.side===Fe;J&&(H=!H),Ne(H),w.blending===Fi&&w.transparent===!1?ye(si):ye(w.blending,w.blendEquation,w.blendSrc,w.blendDst,w.blendEquationAlpha,w.blendSrcAlpha,w.blendDstAlpha,w.blendColor,w.blendAlpha,w.premultipliedAlpha),a.setFunc(w.depthFunc),a.setTest(w.depthTest),a.setMask(w.depthWrite),r.setMask(w.colorWrite);let ot=w.stencilWrite;o.setTest(ot),ot&&(o.setMask(w.stencilWriteMask),o.setFunc(w.stencilFunc,w.stencilRef,w.stencilFuncMask),o.setOp(w.stencilFail,w.stencilZFail,w.stencilZPass)),fe(w.polygonOffset,w.polygonOffsetFactor,w.polygonOffsetUnits),w.alphaToCoverage===!0?pt(i.SAMPLE_ALPHA_TO_COVERAGE):Lt(i.SAMPLE_ALPHA_TO_COVERAGE)}function Ne(w){U!==w&&(w?i.frontFace(i.CW):i.frontFace(i.CCW),U=w)}function ie(w){w!==SA?(pt(i.CULL_FACE),w!==B&&(w===Ya?i.cullFace(i.BACK):w===vA?i.cullFace(i.FRONT):i.cullFace(i.FRONT_AND_BACK))):Lt(i.CULL_FACE),B=w}function on(w){w!==V&&(z&&i.lineWidth(w),V=w)}function fe(w,J,H){w?(pt(i.POLYGON_OFFSET_FILL),(C!==J||W!==H)&&(C=J,W=H,a.getReversed()&&(J=-J,H=-H),i.polygonOffset(J,H))):Lt(i.POLYGON_OFFSET_FILL)}function ke(w){w?pt(i.SCISSOR_TEST):Lt(i.SCISSOR_TEST)}function Ve(w){w===void 0&&(w=i.TEXTURE0+K-1),j!==w&&(i.activeTexture(w),j=w)}function ze(w,J,H){H===void 0&&(j===null?H=i.TEXTURE0+K-1:H=j);let ot=$[H];ot===void 0&&(ot={type:void 0,texture:void 0},$[H]=ot),(ot.type!==w||ot.texture!==J)&&(j!==H&&(i.activeTexture(H),j=H),i.bindTexture(w,J||Et[w]),ot.type=w,ot.texture=J)}function N(){let w=$[j];w!==void 0&&w.type!==void 0&&(i.bindTexture(w.type,null),w.type=void 0,w.texture=void 0)}function We(){try{i.compressedTexImage2D(...arguments)}catch(w){It("WebGLState:",w)}}function ee(){try{i.compressedTexImage3D(...arguments)}catch(w){It("WebGLState:",w)}}function ne(){try{i.texSubImage2D(...arguments)}catch(w){It("WebGLState:",w)}}function ht(){try{i.texSubImage3D(...arguments)}catch(w){It("WebGLState:",w)}}function he(){try{i.compressedTexSubImage2D(...arguments)}catch(w){It("WebGLState:",w)}}function Tt(){try{i.compressedTexSubImage3D(...arguments)}catch(w){It("WebGLState:",w)}}function Ut(){try{i.texStorage2D(...arguments)}catch(w){It("WebGLState:",w)}}function M(){try{i.texStorage3D(...arguments)}catch(w){It("WebGLState:",w)}}function x(){try{i.texImage2D(...arguments)}catch(w){It("WebGLState:",w)}}function D(){try{i.texImage3D(...arguments)}catch(w){It("WebGLState:",w)}}function tt(w){return p[w]!==void 0?p[w]:i.getParameter(w)}function Q(w,J){p[w]!==J&&(i.pixelStorei(w,J),p[w]=J)}function st(w){q.equals(w)===!1&&(i.scissor(w.x,w.y,w.z,w.w),q.copy(w))}function lt(w){ft.equals(w)===!1&&(i.viewport(w.x,w.y,w.z,w.w),ft.copy(w))}function X(w,J){let H=l.get(J);H===void 0&&(H=new WeakMap,l.set(J,H));let ot=H.get(w);ot===void 0&&(ot=i.getUniformBlockIndex(J,w.name),i.uniformBlockBinding(J,ot,ot),H.set(w,ot))}function Z(w,J,H){let it=l.get(J).get(w);A[it]!==H&&(i.bindBufferBase(i.UNIFORM_BUFFER,it,H),A[it]=H)}function at(){i.disable(i.BLEND),i.disable(i.CULL_FACE),i.disable(i.DEPTH_TEST),i.disable(i.POLYGON_OFFSET_FILL),i.disable(i.SCISSOR_TEST),i.disable(i.STENCIL_TEST),i.disable(i.SAMPLE_ALPHA_TO_COVERAGE),i.blendEquation(i.FUNC_ADD),i.blendFunc(i.ONE,i.ZERO),i.blendFuncSeparate(i.ONE,i.ZERO,i.ONE,i.ZERO),i.blendColor(0,0,0,0),i.colorMask(!0,!0,!0,!0),i.clearColor(0,0,0,0),i.depthMask(!0),i.depthFunc(i.LESS),a.setReversed(!1),i.clearDepth(1),i.stencilMask(4294967295),i.stencilFunc(i.ALWAYS,0,4294967295),i.stencilOp(i.KEEP,i.KEEP,i.KEEP),i.clearStencil(0),i.cullFace(i.BACK),i.frontFace(i.CCW),i.polygonOffset(0,0),i.activeTexture(i.TEXTURE0),i.bindFramebuffer(i.FRAMEBUFFER,null),i.bindFramebuffer(i.DRAW_FRAMEBUFFER,null),i.bindFramebuffer(i.READ_FRAMEBUFFER,null),i.useProgram(null),i.lineWidth(1),i.scissor(0,0,i.canvas.width,i.canvas.height),i.viewport(0,0,i.canvas.width,i.canvas.height),i.pixelStorei(i.PACK_ALIGNMENT,4),i.pixelStorei(i.UNPACK_ALIGNMENT,4),i.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,!1),i.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,!1),i.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,i.BROWSER_DEFAULT_WEBGL),i.pixelStorei(i.PACK_ROW_LENGTH,0),i.pixelStorei(i.PACK_SKIP_PIXELS,0),i.pixelStorei(i.PACK_SKIP_ROWS,0),i.pixelStorei(i.UNPACK_ROW_LENGTH,0),i.pixelStorei(i.UNPACK_IMAGE_HEIGHT,0),i.pixelStorei(i.UNPACK_SKIP_PIXELS,0),i.pixelStorei(i.UNPACK_SKIP_ROWS,0),i.pixelStorei(i.UNPACK_SKIP_IMAGES,0),h={},p={},j=null,$={},c={},A={},f=new WeakMap,g=[],v=null,d=!1,u=null,S=null,I=null,b=null,T=null,E=null,m=null,_=new Ot(0,0,0),O=0,R=!1,U=null,B=null,V=null,C=null,W=null,q.set(0,0,i.canvas.width,i.canvas.height),ft.set(0,0,i.canvas.width,i.canvas.height),r.reset(),a.reset(),o.reset()}return{buffers:{color:r,depth:a,stencil:o},enable:pt,disable:Lt,bindFramebuffer:ae,drawBuffers:wt,useProgram:qt,setBlending:ye,setMaterial:ce,setFlipSided:Ne,setCullFace:ie,setLineWidth:on,setPolygonOffset:fe,setScissorTest:ke,activeTexture:Ve,bindTexture:ze,unbindTexture:N,compressedTexImage2D:We,compressedTexImage3D:ee,texImage2D:x,texImage3D:D,pixelStorei:Q,getParameter:tt,updateUBOMapping:X,uniformBlockBinding:Z,texStorage2D:Ut,texStorage3D:M,texSubImage2D:ne,texSubImage3D:ht,compressedTexSubImage2D:he,compressedTexSubImage3D:Tt,scissor:st,viewport:lt,reset:at}}function xp(i,t,e,n,s,r,a){let o=t.has("WEBGL_multisampled_render_to_texture")?t.get("WEBGL_multisampled_render_to_texture"):null,A=typeof navigator>"u"?!1:/OculusBrowser/g.test(navigator.userAgent),l=new Ht,h=new WeakMap,p=new Set,c,f=new WeakMap,g=new Set,v=new FinalizationRegistry(M=>g.delete(M)),d=!1;try{d=typeof OffscreenCanvas<"u"&&new OffscreenCanvas(1,1).getContext("2d")!==null}catch{}function u(M,x){return d?new OffscreenCanvas(M,x):Ki("canvas")}function S(M,x,D){let tt=1,Q=Ut(M);if((Q.width>D||Q.height>D)&&(tt=D/Math.max(Q.width,Q.height)),tt<1)if(typeof HTMLImageElement<"u"&&M instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&M instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&M instanceof ImageBitmap||typeof VideoFrame<"u"&&M instanceof VideoFrame){let st=Math.floor(tt*Q.width),lt=Math.floor(tt*Q.height);c===void 0&&(c=u(st,lt));let X=x?u(st,lt):c;return X.width=st,X.height=lt,X.getContext("2d").drawImage(M,0,0,st,lt),Rt("WebGLRenderer: Texture has been resized from ("+Q.width+"x"+Q.height+") to ("+st+"x"+lt+")."),X}else return"data"in M&&Rt("WebGLRenderer: Image in DataTexture is too big ("+Q.width+"x"+Q.height+")."),M;return M}function I(M){return M.generateMipmaps}function b(M){i.generateMipmap(M)}function T(M){return M.isWebGLCubeRenderTarget?i.TEXTURE_CUBE_MAP:M.isWebGL3DRenderTarget?i.TEXTURE_3D:M.isWebGLArrayRenderTarget||M.isCompressedArrayTexture?i.TEXTURE_2D_ARRAY:i.TEXTURE_2D}function E(M,x,D,tt,Q,st=!1){if(M!==null){if(i[M]!==void 0)return i[M];Rt("WebGLRenderer: Attempt to use non-existing WebGL internal format '"+M+"'")}let lt;tt&&(lt=t.get("EXT_texture_norm16"),lt||Rt("WebGLRenderer: Unable to use normalized textures without EXT_texture_norm16 extension"));let X=x;if(x===i.RED&&(D===i.FLOAT&&(X=i.R32F),D===i.HALF_FLOAT&&(X=i.R16F),D===i.UNSIGNED_BYTE&&(X=i.R8),D===i.UNSIGNED_SHORT&&lt&&(X=lt.R16_EXT),D===i.SHORT&&lt&&(X=lt.R16_SNORM_EXT)),x===i.RED_INTEGER&&(D===i.UNSIGNED_BYTE&&(X=i.R8UI),D===i.UNSIGNED_SHORT&&(X=i.R16UI),D===i.UNSIGNED_INT&&(X=i.R32UI),D===i.BYTE&&(X=i.R8I),D===i.SHORT&&(X=i.R16I),D===i.INT&&(X=i.R32I)),x===i.RG&&(D===i.FLOAT&&(X=i.RG32F),D===i.HALF_FLOAT&&(X=i.RG16F),D===i.UNSIGNED_BYTE&&(X=i.RG8),D===i.UNSIGNED_SHORT&&lt&&(X=lt.RG16_EXT),D===i.SHORT&&lt&&(X=lt.RG16_SNORM_EXT)),x===i.RG_INTEGER&&(D===i.UNSIGNED_BYTE&&(X=i.RG8UI),D===i.UNSIGNED_SHORT&&(X=i.RG16UI),D===i.UNSIGNED_INT&&(X=i.RG32UI),D===i.BYTE&&(X=i.RG8I),D===i.SHORT&&(X=i.RG16I),D===i.INT&&(X=i.RG32I)),x===i.RGB_INTEGER&&(D===i.UNSIGNED_BYTE&&(X=i.RGB8UI),D===i.UNSIGNED_SHORT&&(X=i.RGB16UI),D===i.UNSIGNED_INT&&(X=i.RGB32UI),D===i.BYTE&&(X=i.RGB8I),D===i.SHORT&&(X=i.RGB16I),D===i.INT&&(X=i.RGB32I)),x===i.RGBA_INTEGER&&(D===i.UNSIGNED_BYTE&&(X=i.RGBA8UI),D===i.UNSIGNED_SHORT&&(X=i.RGBA16UI),D===i.UNSIGNED_INT&&(X=i.RGBA32UI),D===i.BYTE&&(X=i.RGBA8I),D===i.SHORT&&(X=i.RGBA16I),D===i.INT&&(X=i.RGBA32I)),x===i.RGB&&(D===i.UNSIGNED_SHORT&&lt&&(X=lt.RGB16_EXT),D===i.SHORT&&lt&&(X=lt.RGB16_SNORM_EXT),D===i.UNSIGNED_INT_5_9_9_9_REV&&(X=i.RGB9_E5),D===i.UNSIGNED_INT_10F_11F_11F_REV&&(X=i.R11F_G11F_B10F)),x===i.RGBA){let Z=st?qi:zt.getTransfer(Q);D===i.FLOAT&&(X=i.RGBA32F),D===i.HALF_FLOAT&&(X=i.RGBA16F),D===i.UNSIGNED_BYTE&&(X=Z===Zt?i.SRGB8_ALPHA8:i.RGBA8),D===i.UNSIGNED_SHORT&&lt&&(X=lt.RGBA16_EXT),D===i.SHORT&&lt&&(X=lt.RGBA16_SNORM_EXT),D===i.UNSIGNED_SHORT_4_4_4_4&&(X=i.RGBA4),D===i.UNSIGNED_SHORT_5_5_5_1&&(X=i.RGB5_A1)}return(X===i.R16F||X===i.R32F||X===i.RG16F||X===i.RG32F||X===i.RGBA16F||X===i.RGBA32F)&&t.get("EXT_color_buffer_float"),X}function m(M,x){let D;return M?x===null||x===Oe||x===oi?D=i.DEPTH24_STENCIL8:x===rn?D=i.DEPTH32F_STENCIL8:x===Li&&(D=i.DEPTH24_STENCIL8,Rt("DepthTexture: 16 bit depth attachment is not supported with stencil. Using 24-bit attachment.")):x===null||x===Oe||x===oi?D=i.DEPTH_COMPONENT24:x===rn?D=i.DEPTH_COMPONENT32F:x===Li&&(D=i.DEPTH_COMPONENT16),D}function _(M,x){return I(M)===!0||M.isFramebufferTexture&&M.minFilter!==xe&&M.minFilter!==le?Math.log2(Math.max(x.width,x.height))+1:M.mipmaps.length>0?M.mipmaps.length:M.isCompressedTexture&&Array.isArray(M.image)?x.mipmaps.length:1}function O(M){let x=new WeakRef(M);n.get(M).__ref=x,g.add(x),v.register(M,x,x)}function R(M){let x=n.get(M).__ref;x!==void 0&&(g.delete(x),v.unregister(x))}function U(M){V(M.target)}function B(M){C(M.target)}function V(M){M.removeEventListener("dispose",U),R(M),K(M),M.isVideoTexture&&h.delete(M),M.isHTMLTexture&&p.delete(M)}function C(M){M.removeEventListener("dispose",B),R(M),et(M)}function W(){for(let M of g){let x=M.deref();x!==void 0&&(x.isRenderTarget===!0?C(x):V(x))}g.clear(),p.clear()}function K(M){let x=n.get(M);if(x.__webglInit===void 0)return;let D=M.source,tt=f.get(D);if(tt){let Q=tt[x.__cacheKey];Q.usedTimes--,Q.usedTimes===0&&z(M),Object.keys(tt).length===0&&f.delete(D)}n.remove(M)}function z(M){let x=n.get(M);i.deleteTexture(x.__webglTexture);let D=M.source,tt=f.get(D);delete tt[x.__cacheKey],a.memory.textures--}function et(M){let x=n.get(M);x.__depthDisposeCallback&&x.__depthDisposeCallback();let D=M.depthTexture;if(D&&D.renderTarget===M&&V(D),M.isWebGLCubeRenderTarget)for(let Q=0;Q<6;Q++){if(Array.isArray(x.__webglFramebuffer[Q]))for(let st=0;st<x.__webglFramebuffer[Q].length;st++)i.deleteFramebuffer(x.__webglFramebuffer[Q][st]);else i.deleteFramebuffer(x.__webglFramebuffer[Q]);x.__webglDepthbuffer&&i.deleteRenderbuffer(x.__webglDepthbuffer[Q])}else{if(Array.isArray(x.__webglFramebuffer))for(let Q=0;Q<x.__webglFramebuffer.length;Q++)i.deleteFramebuffer(x.__webglFramebuffer[Q]);else i.deleteFramebuffer(x.__webglFramebuffer);if(x.__webglDepthbuffer&&i.deleteRenderbuffer(x.__webglDepthbuffer),x.__webglMultisampledFramebuffer&&i.deleteFramebuffer(x.__webglMultisampledFramebuffer),x.__webglColorRenderbuffer)for(let Q=0;Q<x.__webglColorRenderbuffer.length;Q++)x.__webglColorRenderbuffer[Q]&&i.deleteRenderbuffer(x.__webglColorRenderbuffer[Q]);x.__webglDepthRenderbuffer&&i.deleteRenderbuffer(x.__webglDepthRenderbuffer)}let tt=M.textures;for(let Q=0,st=tt.length;Q<st;Q++){let lt=n.get(tt[Q]);lt.__webglTexture&&(i.deleteTexture(lt.__webglTexture),a.memory.textures--),n.remove(tt[Q])}n.remove(M)}let Y=0;function j(){Y=0}function $(){return Y}function vt(M){Y=M}function Ft(){let M=Y;return M>=s.maxTextures&&Rt("WebGLTextures: Trying to use "+(M+1)+" texture units while this GPU supports only "+s.maxTextures),Y+=1,M}function q(M){let x=[];return x.push(M.wrapS),x.push(M.wrapT),x.push(M.wrapR||0),x.push(M.magFilter),x.push(M.minFilter),x.push(M.anisotropy),x.push(M.internalFormat),x.push(M.format),x.push(M.type),x.push(M.generateMipmaps),x.push(M.mipmapsAutoUpdate),x.push(M.premultiplyAlpha),x.push(M.flipY),x.push(M.unpackAlignment),x.push(M.colorSpace),x.join()}function ft(M,x){let D=n.get(M);if(M.isVideoTexture&&he(M),M.isRenderTargetTexture===!1&&M.isExternalTexture!==!0&&M.version>0&&D.__version!==M.version){let tt=M.image;if(tt===null)Rt("WebGLRenderer: Texture marked for update but no image data found.");else if(tt.complete===!1)Rt("WebGLRenderer: Texture marked for update but image is incomplete");else{ce(D,M,x);return}}else M.isExternalTexture&&(D.__webglTexture=M.sourceTexture?M.sourceTexture:null);e.bindTexture(i.TEXTURE_2D,D.__webglTexture,i.TEXTURE0+x)}function xt(M,x){let D=n.get(M);if(M.isRenderTargetTexture===!1&&M.version>0&&D.__version!==M.version){ce(D,M,x);return}else M.isExternalTexture&&(D.__webglTexture=M.sourceTexture?M.sourceTexture:null);e.bindTexture(i.TEXTURE_2D_ARRAY,D.__webglTexture,i.TEXTURE0+x)}function Et(M,x){let D=n.get(M);if(M.isRenderTargetTexture===!1&&M.version>0&&D.__version!==M.version){ce(D,M,x);return}e.bindTexture(i.TEXTURE_3D,D.__webglTexture,i.TEXTURE0+x)}function pt(M,x){let D=n.get(M);if(M.version>0&&D.__version!==M.version){Ne(D,M,x);return}e.bindTexture(i.TEXTURE_CUBE_MAP,D.__webglTexture,i.TEXTURE0+x)}let Lt={[Gn]:i.REPEAT,[Ye]:i.CLAMP_TO_EDGE,[$s]:i.MIRRORED_REPEAT},ae={[xe]:i.NEAREST,[WA]:i.NEAREST_MIPMAP_NEAREST,[As]:i.NEAREST_MIPMAP_LINEAR,[le]:i.LINEAR,[br]:i.LINEAR_MIPMAP_NEAREST,[sn]:i.LINEAR_MIPMAP_LINEAR},wt={[ZA]:i.NEVER,[po]:i.ALWAYS,[qA]:i.LESS,[uo]:i.LEQUAL,[JA]:i.EQUAL,[fo]:i.GEQUAL,[KA]:i.GREATER,[QA]:i.NOTEQUAL};function qt(M,x){if(x.type===rn&&t.has("OES_texture_float_linear")===!1&&(x.magFilter===le||x.magFilter===br||x.magFilter===As||x.magFilter===sn||x.minFilter===le||x.minFilter===br||x.minFilter===As||x.minFilter===sn)&&Rt("WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device."),i.texParameteri(M,i.TEXTURE_WRAP_S,Lt[x.wrapS]),i.texParameteri(M,i.TEXTURE_WRAP_T,Lt[x.wrapT]),(M===i.TEXTURE_3D||M===i.TEXTURE_2D_ARRAY)&&i.texParameteri(M,i.TEXTURE_WRAP_R,Lt[x.wrapR]),i.texParameteri(M,i.TEXTURE_MAG_FILTER,ae[x.magFilter]),i.texParameteri(M,i.TEXTURE_MIN_FILTER,ae[x.minFilter]),x.compareFunction&&(i.texParameteri(M,i.TEXTURE_COMPARE_MODE,i.COMPARE_REF_TO_TEXTURE),i.texParameteri(M,i.TEXTURE_COMPARE_FUNC,wt[x.compareFunction])),t.has("EXT_texture_filter_anisotropic")===!0){if(x.magFilter===xe||x.minFilter!==As&&x.minFilter!==sn||x.type===rn&&t.has("OES_texture_float_linear")===!1)return;if(x.anisotropy>1||n.get(x).__currentAnisotropy){let D=t.get("EXT_texture_filter_anisotropic");i.texParameterf(M,D.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(x.anisotropy,s.getMaxAnisotropy())),n.get(x).__currentAnisotropy=x.anisotropy}}}function Kt(M,x){let D=!1;M.__webglInit===void 0&&(M.__webglInit=!0,x.addEventListener("dispose",U),O(x));let tt=x.source,Q=f.get(tt);Q===void 0&&(Q={},f.set(tt,Q));let st=q(x);if(st!==M.__cacheKey){Q[st]===void 0&&(Q[st]={texture:i.createTexture(),usedTimes:0},a.memory.textures++,D=!0),Q[st].usedTimes++;let lt=Q[M.__cacheKey];lt!==void 0&&(Q[M.__cacheKey].usedTimes--,lt.usedTimes===0&&z(x)),M.__cacheKey=st,M.__webglTexture=Q[st].texture}return D}function Gt(M,x,D){return Math.floor(Math.floor(M/D)/x)}function ye(M,x,D,tt){let st=M.updateRanges;if(st.length===0)e.texSubImage2D(i.TEXTURE_2D,0,0,0,x.width,x.height,D,tt,x.data);else{st.sort((w,J)=>w.start-J.start);let lt=0;for(let w=1;w<st.length;w++){let J=st[lt],H=st[w],ot=J.start+J.count,it=Gt(H.start,x.width,4),rt=Gt(J.start,x.width,4);H.start<=ot+1&&it===rt&&Gt(H.start+H.count-1,x.width,4)===it?J.count=Math.max(J.count,H.start+H.count-J.start):(++lt,st[lt]=H)}st.length=lt+1;let X=e.getParameter(i.UNPACK_ROW_LENGTH),Z=e.getParameter(i.UNPACK_SKIP_PIXELS),at=e.getParameter(i.UNPACK_SKIP_ROWS);e.pixelStorei(i.UNPACK_ROW_LENGTH,x.width);for(let w=0,J=st.length;w<J;w++){let H=st[w],ot=Math.floor(H.start/4),it=Math.ceil(H.count/4),rt=ot%x.width,_t=Math.floor(ot/x.width),Pt=it,nt=1;e.pixelStorei(i.UNPACK_SKIP_PIXELS,rt),e.pixelStorei(i.UNPACK_SKIP_ROWS,_t),e.texSubImage2D(i.TEXTURE_2D,0,rt,_t,Pt,nt,D,tt,x.data)}M.clearUpdateRanges(),e.pixelStorei(i.UNPACK_ROW_LENGTH,X),e.pixelStorei(i.UNPACK_SKIP_PIXELS,Z),e.pixelStorei(i.UNPACK_SKIP_ROWS,at)}}function ce(M,x,D){let tt=i.TEXTURE_2D;(x.isDataArrayTexture||x.isCompressedArrayTexture)&&(tt=i.TEXTURE_2D_ARRAY),x.isData3DTexture&&(tt=i.TEXTURE_3D);let Q=Kt(M,x),st=x.source;e.bindTexture(tt,M.__webglTexture,i.TEXTURE0+D);let lt=n.get(st);if(st.version!==lt.__version||Q===!0){if(e.activeTexture(i.TEXTURE0+D),(typeof ImageBitmap<"u"&&x.image instanceof ImageBitmap)===!1){let nt=zt.getPrimaries(zt.workingColorSpace),bt=x.colorSpace===Cn?null:zt.getPrimaries(x.colorSpace),Dt=x.colorSpace===Cn||nt===bt?i.NONE:i.BROWSER_DEFAULT_WEBGL;e.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,x.flipY),e.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,x.premultiplyAlpha),e.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,Dt)}e.pixelStorei(i.UNPACK_ALIGNMENT,x.unpackAlignment);let Z=S(x.image,!1,s.maxTextureSize);Z=Tt(x,Z);let at=r.convert(x.format,x.colorSpace),w=r.convert(x.type),J=E(x.internalFormat,at,w,x.normalized,x.colorSpace,x.isVideoTexture);qt(tt,x);let H,ot=x.mipmaps,it=x.isVideoTexture!==!0,rt=lt.__version===void 0||Q===!0,_t=st.dataReady,Pt=_(x,Z);if(x.isDepthTexture)J=m(x.format===In,x.type),rt&&(it?e.texStorage2D(i.TEXTURE_2D,1,J,Z.width,Z.height):e.texImage2D(i.TEXTURE_2D,0,J,Z.width,Z.height,0,at,w,null));else if(x.isDataTexture)if(ot.length>0){it&&rt&&e.texStorage2D(i.TEXTURE_2D,Pt,J,ot[0].width,ot[0].height);for(let nt=0,bt=ot.length;nt<bt;nt++)H=ot[nt],it?_t&&e.texSubImage2D(i.TEXTURE_2D,nt,0,0,H.width,H.height,at,w,H.data):e.texImage2D(i.TEXTURE_2D,nt,J,H.width,H.height,0,at,w,H.data);x.generateMipmaps=!1}else it?(rt&&e.texStorage2D(i.TEXTURE_2D,Pt,J,Z.width,Z.height),_t&&ye(x,Z,at,w)):e.texImage2D(i.TEXTURE_2D,0,J,Z.width,Z.height,0,at,w,Z.data);else if(x.isCompressedTexture)if(x.isCompressedArrayTexture){it&&rt&&e.texStorage3D(i.TEXTURE_2D_ARRAY,Pt,J,ot[0].width,ot[0].height,Z.depth);for(let nt=0,bt=ot.length;nt<bt;nt++)if(H=ot[nt],x.format!==Ge)if(at!==null)if(it){if(_t)if(x.layerUpdates.size>0){let Dt=vo(H.width,H.height,x.format,x.type);for(let ut of x.layerUpdates){let Jt=H.data.subarray(ut*Dt/H.data.BYTES_PER_ELEMENT,(ut+1)*Dt/H.data.BYTES_PER_ELEMENT);e.compressedTexSubImage3D(i.TEXTURE_2D_ARRAY,nt,0,0,ut,H.width,H.height,1,at,Jt)}}else e.compressedTexSubImage3D(i.TEXTURE_2D_ARRAY,nt,0,0,0,H.width,H.height,Z.depth,at,H.data)}else e.compressedTexImage3D(i.TEXTURE_2D_ARRAY,nt,J,H.width,H.height,Z.depth,0,H.data,0,0);else Rt("WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()");else it?_t&&e.texSubImage3D(i.TEXTURE_2D_ARRAY,nt,0,0,0,H.width,H.height,Z.depth,at,w,H.data):e.texImage3D(i.TEXTURE_2D_ARRAY,nt,J,H.width,H.height,Z.depth,0,at,w,H.data);x.layerUpdates.size>0&&x.clearLayerUpdates()}else{it&&rt&&e.texStorage2D(i.TEXTURE_2D,Pt,J,ot[0].width,ot[0].height);for(let nt=0,bt=ot.length;nt<bt;nt++)H=ot[nt],x.format!==Ge?at!==null?it?_t&&e.compressedTexSubImage2D(i.TEXTURE_2D,nt,0,0,H.width,H.height,at,H.data):e.compressedTexImage2D(i.TEXTURE_2D,nt,J,H.width,H.height,0,H.data):Rt("WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()"):it?_t&&e.texSubImage2D(i.TEXTURE_2D,nt,0,0,H.width,H.height,at,w,H.data):e.texImage2D(i.TEXTURE_2D,nt,J,H.width,H.height,0,at,w,H.data)}else if(x.isDataArrayTexture)if(it){if(rt&&e.texStorage3D(i.TEXTURE_2D_ARRAY,Pt,J,Z.width,Z.height,Z.depth),_t)if(x.layerUpdates.size>0){let nt=vo(Z.width,Z.height,x.format,x.type);for(let bt of x.layerUpdates){let Dt=Z.data.subarray(bt*nt/Z.data.BYTES_PER_ELEMENT,(bt+1)*nt/Z.data.BYTES_PER_ELEMENT);e.texSubImage3D(i.TEXTURE_2D_ARRAY,0,0,0,bt,Z.width,Z.height,1,at,w,Dt)}x.clearLayerUpdates()}else e.texSubImage3D(i.TEXTURE_2D_ARRAY,0,0,0,0,Z.width,Z.height,Z.depth,at,w,Z.data)}else e.texImage3D(i.TEXTURE_2D_ARRAY,0,J,Z.width,Z.height,Z.depth,0,at,w,Z.data);else if(x.isData3DTexture)it?(rt&&e.texStorage3D(i.TEXTURE_3D,Pt,J,Z.width,Z.height,Z.depth),_t&&e.texSubImage3D(i.TEXTURE_3D,0,0,0,0,Z.width,Z.height,Z.depth,at,w,Z.data)):e.texImage3D(i.TEXTURE_3D,0,J,Z.width,Z.height,Z.depth,0,at,w,Z.data);else if(x.isFramebufferTexture){if(rt)if(it)e.texStorage2D(i.TEXTURE_2D,Pt,J,Z.width,Z.height);else{let nt=Z.width,bt=Z.height;for(let Dt=0;Dt<Pt;Dt++)e.texImage2D(i.TEXTURE_2D,Dt,J,nt,bt,0,at,w,null),nt>>=1,bt>>=1}}else if(x.isHTMLTexture){if("texElementImage2D"in i){let nt=i.canvas;if(nt.hasAttribute("layoutsubtree")||nt.setAttribute("layoutsubtree","true"),Z.parentNode!==nt){nt.appendChild(Z),p.add(x),nt.onpaint=bt=>{let Dt=bt.changedElements;for(let ut of p)Dt.includes(ut.image)&&(ut.needsUpdate=!0)},nt.requestPaint();return}if(i.texElementImage2D.length===3)i.texElementImage2D(i.TEXTURE_2D,i.RGBA8,Z);else{let Dt=i.RGBA,ut=i.RGBA,Jt=i.UNSIGNED_BYTE;i.texElementImage2D(i.TEXTURE_2D,0,Dt,ut,Jt,Z)}i.texParameteri(i.TEXTURE_2D,i.TEXTURE_MIN_FILTER,i.LINEAR),i.texParameteri(i.TEXTURE_2D,i.TEXTURE_WRAP_S,i.CLAMP_TO_EDGE),i.texParameteri(i.TEXTURE_2D,i.TEXTURE_WRAP_T,i.CLAMP_TO_EDGE)}}else if(ot.length>0){if(it&&rt){let nt=Ut(ot[0]);e.texStorage2D(i.TEXTURE_2D,Pt,J,nt.width,nt.height)}for(let nt=0,bt=ot.length;nt<bt;nt++)H=ot[nt],it?_t&&e.texSubImage2D(i.TEXTURE_2D,nt,0,0,at,w,H):e.texImage2D(i.TEXTURE_2D,nt,J,at,w,H);x.generateMipmaps=!1}else if(it){if(rt){let nt=Ut(Z);e.texStorage2D(i.TEXTURE_2D,Pt,J,nt.width,nt.height)}_t&&e.texSubImage2D(i.TEXTURE_2D,0,0,0,at,w,Z)}else e.texImage2D(i.TEXTURE_2D,0,J,at,w,Z);I(x)&&x.mipmapsAutoUpdate===!0&&b(tt),lt.__version=st.version,x.onUpdate&&x.onUpdate(x)}M.__version=x.version}function Ne(M,x,D){if(x.image.length!==6)return;let tt=Kt(M,x),Q=x.source;e.bindTexture(i.TEXTURE_CUBE_MAP,M.__webglTexture,i.TEXTURE0+D);let st=n.get(Q);if(Q.version!==st.__version||tt===!0){e.activeTexture(i.TEXTURE0+D);let lt=zt.getPrimaries(zt.workingColorSpace),X=x.colorSpace===Cn?null:zt.getPrimaries(x.colorSpace),Z=x.colorSpace===Cn||lt===X?i.NONE:i.BROWSER_DEFAULT_WEBGL;e.pixelStorei(i.UNPACK_FLIP_Y_WEBGL,x.flipY),e.pixelStorei(i.UNPACK_PREMULTIPLY_ALPHA_WEBGL,x.premultiplyAlpha),e.pixelStorei(i.UNPACK_ALIGNMENT,x.unpackAlignment),e.pixelStorei(i.UNPACK_COLORSPACE_CONVERSION_WEBGL,Z);let at=x.isCompressedTexture||x.image[0].isCompressedTexture,w=x.image[0]&&x.image[0].isDataTexture,J=[];for(let ut=0;ut<6;ut++)!at&&!w?J[ut]=S(x.image[ut],!0,s.maxCubemapSize):J[ut]=w?x.image[ut].image:x.image[ut],J[ut]=Tt(x,J[ut]);let H=J[0],ot=r.convert(x.format,x.colorSpace),it=r.convert(x.type),rt=E(x.internalFormat,ot,it,x.normalized,x.colorSpace),_t=x.isVideoTexture!==!0,Pt=st.__version===void 0||tt===!0,nt=Q.dataReady,bt=_(x,H);qt(i.TEXTURE_CUBE_MAP,x);let Dt;if(x.isDepthTexture){if(rt=m(x.format===In,x.type),Pt)if(_t)e.texStorage2D(i.TEXTURE_CUBE_MAP,1,rt,H.width,H.height);else for(let ut=0;ut<6;ut++)e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,0,rt,H.width,H.height,0,ot,it,null)}else if(at){_t&&Pt&&e.texStorage2D(i.TEXTURE_CUBE_MAP,bt,rt,H.width,H.height);for(let ut=0;ut<6;ut++){Dt=J[ut].mipmaps;for(let Jt=0;Jt<Dt.length;Jt++){let pe=Dt[Jt];x.format!==Ge?ot!==null?_t?nt&&e.compressedTexSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt,0,0,pe.width,pe.height,ot,pe.data):e.compressedTexImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt,rt,pe.width,pe.height,0,pe.data):Rt("WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()"):_t?nt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt,0,0,pe.width,pe.height,ot,it,pe.data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt,rt,pe.width,pe.height,0,ot,it,pe.data)}}}else{if(Dt=x.mipmaps,_t&&Pt){Dt.length>0&&bt++;let ut=Ut(J[0]);e.texStorage2D(i.TEXTURE_CUBE_MAP,bt,rt,ut.width,ut.height)}for(let ut=0;ut<6;ut++)if(w){_t?nt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,0,0,0,J[ut].width,J[ut].height,ot,it,J[ut].data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,0,rt,J[ut].width,J[ut].height,0,ot,it,J[ut].data);for(let Jt=0;Jt<Dt.length;Jt++){let Un=Dt[Jt].image[ut].image;_t?nt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt+1,0,0,Un.width,Un.height,ot,it,Un.data):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt+1,rt,Un.width,Un.height,0,ot,it,Un.data)}}else{_t?nt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,0,0,0,ot,it,J[ut]):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,0,rt,ot,it,J[ut]);for(let Jt=0;Jt<Dt.length;Jt++){let pe=Dt[Jt];_t?nt&&e.texSubImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt+1,0,0,ot,it,pe.image[ut]):e.texImage2D(i.TEXTURE_CUBE_MAP_POSITIVE_X+ut,Jt+1,rt,ot,it,pe.image[ut])}}}I(x)&&x.mipmapsAutoUpdate===!0&&b(i.TEXTURE_CUBE_MAP),st.__version=Q.version,x.onUpdate&&x.onUpdate(x)}M.__version=x.version}function ie(M,x,D,tt,Q,st){let lt=r.convert(D.format,D.colorSpace),X=r.convert(D.type),Z=E(D.internalFormat,lt,X,D.normalized,D.colorSpace),at=n.get(x),w=n.get(D);if(w.__renderTarget=x,!at.__hasExternalTextures){let J=Math.max(1,x.width>>st),H=Math.max(1,x.height>>st);Q===i.TEXTURE_3D||Q===i.TEXTURE_2D_ARRAY?e.texImage3D(Q,st,Z,J,H,x.depth,0,lt,X,null):e.texImage2D(Q,st,Z,J,H,0,lt,X,null)}e.bindFramebuffer(i.FRAMEBUFFER,M),ht(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,tt,Q,w.__webglTexture,0,ne(x)):(Q===i.TEXTURE_2D||Q>=i.TEXTURE_CUBE_MAP_POSITIVE_X&&Q<=i.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&i.framebufferTexture2D(i.FRAMEBUFFER,tt,Q,w.__webglTexture,st),e.bindFramebuffer(i.FRAMEBUFFER,null)}function on(M,x,D){if(i.bindRenderbuffer(i.RENDERBUFFER,M),x.depthBuffer){let tt=x.depthTexture,Q=tt&&tt.isDepthTexture?tt.type:null,st=m(x.stencilBuffer,Q),lt=x.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;ht(x)?o.renderbufferStorageMultisampleEXT(i.RENDERBUFFER,ne(x),st,x.width,x.height):D?i.renderbufferStorageMultisample(i.RENDERBUFFER,ne(x),st,x.width,x.height):i.renderbufferStorage(i.RENDERBUFFER,st,x.width,x.height),i.framebufferRenderbuffer(i.FRAMEBUFFER,lt,i.RENDERBUFFER,M)}else{let tt=x.textures;for(let Q=0;Q<tt.length;Q++){let st=tt[Q],lt=r.convert(st.format,st.colorSpace),X=r.convert(st.type),Z=E(st.internalFormat,lt,X,st.normalized,st.colorSpace);ht(x)?o.renderbufferStorageMultisampleEXT(i.RENDERBUFFER,ne(x),Z,x.width,x.height):D?i.renderbufferStorageMultisample(i.RENDERBUFFER,ne(x),Z,x.width,x.height):i.renderbufferStorage(i.RENDERBUFFER,Z,x.width,x.height)}}i.bindRenderbuffer(i.RENDERBUFFER,null)}function fe(M,x,D){let tt=x.isWebGLCubeRenderTarget===!0;if(e.bindFramebuffer(i.FRAMEBUFFER,M),!(x.depthTexture&&x.depthTexture.isDepthTexture))throw new Error("THREE.WebGLTextures: renderTarget.depthTexture must be an instance of THREE.DepthTexture.");let Q=n.get(x.depthTexture);Q.__renderTarget=x;let st=tt?x.depthTexture.image[0]:x.depthTexture.image;(!Q.__webglTexture||st.width!==x.width||st.height!==x.height)&&(st.width=x.width,st.height=x.height,x.depthTexture.needsUpdate=!0),tt?pt(x.depthTexture,0):ft(x.depthTexture,0);let lt=Q.__webglTexture,X=ne(x),Z=tt?i.TEXTURE_CUBE_MAP_POSITIVE_X+D:i.TEXTURE_2D,at=x.depthTexture.format===In?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;if(x.depthTexture.format===Tn)ht(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,at,Z,lt,0,X):i.framebufferTexture2D(i.FRAMEBUFFER,at,Z,lt,0);else if(x.depthTexture.format===In)ht(x)?o.framebufferTexture2DMultisampleEXT(i.FRAMEBUFFER,at,Z,lt,0,X):i.framebufferTexture2D(i.FRAMEBUFFER,at,Z,lt,0);else throw new Error("THREE.WebGLTextures: Unknown depthTexture format.")}function ke(M){let x=n.get(M),D=M.isWebGLCubeRenderTarget===!0;if(x.__boundDepthTexture!==M.depthTexture){let tt=M.depthTexture;if(x.__depthDisposeCallback&&x.__depthDisposeCallback(),tt){let Q=()=>{delete x.__boundDepthTexture,delete x.__depthDisposeCallback,tt.removeEventListener("dispose",Q)};tt.addEventListener("dispose",Q),x.__depthDisposeCallback=Q}x.__boundDepthTexture=tt}if(M.depthTexture&&!x.__autoAllocateDepthBuffer)if(D)for(let tt=0;tt<6;tt++)fe(x.__webglFramebuffer[tt],M,tt);else M.texture.mipmaps.length>0?fe(x.__webglFramebuffer[0],M,0):fe(x.__webglFramebuffer,M,0);else if(D){x.__webglDepthbuffer=[];for(let tt=0;tt<6;tt++)if(e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer[tt]),x.__webglDepthbuffer[tt]===void 0)x.__webglDepthbuffer[tt]=i.createRenderbuffer(),on(x.__webglDepthbuffer[tt],M,!1);else{let Q=M.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,st=x.__webglDepthbuffer[tt];i.bindRenderbuffer(i.RENDERBUFFER,st),i.framebufferRenderbuffer(i.FRAMEBUFFER,Q,i.RENDERBUFFER,st)}}else if(M.texture.mipmaps.length>0?e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer[0]):e.bindFramebuffer(i.FRAMEBUFFER,x.__webglFramebuffer),x.__webglDepthbuffer===void 0)x.__webglDepthbuffer=i.createRenderbuffer(),on(x.__webglDepthbuffer,M,!1);else{let Q=M.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,st=x.__webglDepthbuffer;i.bindRenderbuffer(i.RENDERBUFFER,st),i.framebufferRenderbuffer(i.FRAMEBUFFER,Q,i.RENDERBUFFER,st)}e.bindFramebuffer(i.FRAMEBUFFER,null)}function Ve(M,x,D){let tt=n.get(M);x!==void 0&&ie(tt.__webglFramebuffer,M,M.texture,i.COLOR_ATTACHMENT0,i.TEXTURE_2D,0),D!==void 0&&ke(M)}function ze(M){let x=M.texture,D=n.get(M),tt=n.get(x);M.addEventListener("dispose",B),O(M);let Q=M.textures,st=M.isWebGLCubeRenderTarget===!0,lt=Q.length>1;if(lt||(tt.__webglTexture===void 0&&(tt.__webglTexture=i.createTexture()),tt.__version=x.version,a.memory.textures++),st){D.__webglFramebuffer=[];for(let X=0;X<6;X++)if(x.mipmaps.length>0){D.__webglFramebuffer[X]=[];for(let Z=0;Z<x.mipmaps.length;Z++)D.__webglFramebuffer[X][Z]=i.createFramebuffer()}else D.__webglFramebuffer[X]=i.createFramebuffer()}else{if(x.mipmaps.length>0){D.__webglFramebuffer=[];for(let X=0;X<x.mipmaps.length;X++)D.__webglFramebuffer[X]=i.createFramebuffer()}else D.__webglFramebuffer=i.createFramebuffer();if(lt)for(let X=0,Z=Q.length;X<Z;X++){let at=n.get(Q[X]);at.__webglTexture===void 0&&(at.__webglTexture=i.createTexture(),a.memory.textures++)}if(M.samples>0&&ht(M)===!1){D.__webglMultisampledFramebuffer=i.createFramebuffer(),D.__webglColorRenderbuffer=[],e.bindFramebuffer(i.FRAMEBUFFER,D.__webglMultisampledFramebuffer);for(let X=0;X<Q.length;X++){let Z=Q[X];D.__webglColorRenderbuffer[X]=i.createRenderbuffer(),i.bindRenderbuffer(i.RENDERBUFFER,D.__webglColorRenderbuffer[X]);let at=r.convert(Z.format,Z.colorSpace),w=r.convert(Z.type),J=E(Z.internalFormat,at,w,Z.normalized,Z.colorSpace,M.isXRRenderTarget===!0),H=ne(M);i.renderbufferStorageMultisample(i.RENDERBUFFER,H,J,M.width,M.height),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+X,i.RENDERBUFFER,D.__webglColorRenderbuffer[X])}i.bindRenderbuffer(i.RENDERBUFFER,null),M.depthBuffer&&(D.__webglDepthRenderbuffer=i.createRenderbuffer(),on(D.__webglDepthRenderbuffer,M,!0)),e.bindFramebuffer(i.FRAMEBUFFER,null)}}if(st){e.bindTexture(i.TEXTURE_CUBE_MAP,tt.__webglTexture),qt(i.TEXTURE_CUBE_MAP,x);for(let X=0;X<6;X++)if(x.mipmaps.length>0)for(let Z=0;Z<x.mipmaps.length;Z++)ie(D.__webglFramebuffer[X][Z],M,x,i.COLOR_ATTACHMENT0,i.TEXTURE_CUBE_MAP_POSITIVE_X+X,Z);else ie(D.__webglFramebuffer[X],M,x,i.COLOR_ATTACHMENT0,i.TEXTURE_CUBE_MAP_POSITIVE_X+X,0);I(x)?b(i.TEXTURE_CUBE_MAP):x.mipmaps.length>0&&i.texParameteri(i.TEXTURE_CUBE_MAP,i.TEXTURE_MAX_LEVEL,x.mipmaps.length-1),e.unbindTexture()}else if(lt){for(let X=0,Z=Q.length;X<Z;X++){let at=Q[X],w=n.get(at),J=i.TEXTURE_2D;(M.isWebGL3DRenderTarget||M.isWebGLArrayRenderTarget)&&(J=M.isWebGL3DRenderTarget?i.TEXTURE_3D:i.TEXTURE_2D_ARRAY),e.bindTexture(J,w.__webglTexture),qt(J,at),ie(D.__webglFramebuffer,M,at,i.COLOR_ATTACHMENT0+X,J,0),I(at)&&b(J)}e.unbindTexture()}else{let X=i.TEXTURE_2D;if((M.isWebGL3DRenderTarget||M.isWebGLArrayRenderTarget)&&(X=M.isWebGL3DRenderTarget?i.TEXTURE_3D:i.TEXTURE_2D_ARRAY),e.bindTexture(X,tt.__webglTexture),qt(X,x),x.mipmaps.length>0)for(let Z=0;Z<x.mipmaps.length;Z++)ie(D.__webglFramebuffer[Z],M,x,i.COLOR_ATTACHMENT0,X,Z);else ie(D.__webglFramebuffer,M,x,i.COLOR_ATTACHMENT0,X,0);I(x)?b(X):x.mipmaps.length>0&&i.texParameteri(X,i.TEXTURE_MAX_LEVEL,x.mipmaps.length-1),e.unbindTexture()}M.depthBuffer&&ke(M)}function N(M){let x=M.textures;for(let D=0,tt=x.length;D<tt;D++){let Q=x[D];if(I(Q)&&Q.mipmapsAutoUpdate===!0){let st=T(M),lt=n.get(Q).__webglTexture;e.bindTexture(st,lt),b(st),e.unbindTexture()}}}let We=[];function ee(M){if(M.samples>0){if(ht(M)===!1){let x=M.textures,D=M.width,tt=M.height,Q=i.COLOR_BUFFER_BIT,st=M.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT,lt=n.get(M),X=x.length>1;if(X)for(let at=0;at<x.length;at++)e.bindFramebuffer(i.FRAMEBUFFER,lt.__webglMultisampledFramebuffer),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+at,i.RENDERBUFFER,null),e.bindFramebuffer(i.FRAMEBUFFER,lt.__webglFramebuffer),i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0+at,i.TEXTURE_2D,null,0);e.bindFramebuffer(i.READ_FRAMEBUFFER,lt.__webglMultisampledFramebuffer),M.texture.mipmaps.length>0?e.bindFramebuffer(i.DRAW_FRAMEBUFFER,lt.__webglFramebuffer[0]):e.bindFramebuffer(i.DRAW_FRAMEBUFFER,lt.__webglFramebuffer);for(let at=0;at<x.length;at++){if(M.resolveDepthBuffer&&(M.depthBuffer&&(Q|=i.DEPTH_BUFFER_BIT),M.stencilBuffer&&M.resolveStencilBuffer&&(Q|=i.STENCIL_BUFFER_BIT)),X){i.framebufferRenderbuffer(i.READ_FRAMEBUFFER,i.COLOR_ATTACHMENT0,i.RENDERBUFFER,lt.__webglColorRenderbuffer[at]);let w=n.get(x[at]).__webglTexture;i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0,i.TEXTURE_2D,w,0)}i.blitFramebuffer(0,0,D,tt,0,0,D,tt,Q,i.NEAREST),A===!0&&(We.length=0,We.push(i.COLOR_ATTACHMENT0+at),M.depthBuffer&&M.storeMultisampledDepthBuffer===!1&&We.push(st),i.invalidateFramebuffer(i.READ_FRAMEBUFFER,We))}if(e.bindFramebuffer(i.READ_FRAMEBUFFER,null),e.bindFramebuffer(i.DRAW_FRAMEBUFFER,null),X)for(let at=0;at<x.length;at++){e.bindFramebuffer(i.FRAMEBUFFER,lt.__webglMultisampledFramebuffer),i.framebufferRenderbuffer(i.FRAMEBUFFER,i.COLOR_ATTACHMENT0+at,i.RENDERBUFFER,lt.__webglColorRenderbuffer[at]);let w=n.get(x[at]).__webglTexture;e.bindFramebuffer(i.FRAMEBUFFER,lt.__webglFramebuffer),i.framebufferTexture2D(i.DRAW_FRAMEBUFFER,i.COLOR_ATTACHMENT0+at,i.TEXTURE_2D,w,0)}e.bindFramebuffer(i.DRAW_FRAMEBUFFER,lt.__webglMultisampledFramebuffer)}else if(M.depthBuffer&&M.storeMultisampledDepthBuffer===!1&&A){let x=M.stencilBuffer?i.DEPTH_STENCIL_ATTACHMENT:i.DEPTH_ATTACHMENT;i.invalidateFramebuffer(i.DRAW_FRAMEBUFFER,[x])}}}function ne(M){return Math.min(s.maxSamples,M.samples)}function ht(M){let x=n.get(M);return M.samples>0&&t.has("WEBGL_multisampled_render_to_texture")===!0&&x.__useRenderToTexture!==!1}function he(M){let x=a.render.frame;h.get(M)!==x&&(h.set(M,x),M.update())}function Tt(M,x){let D=M.colorSpace,tt=M.format,Q=M.type;return M.isCompressedTexture===!0||M.isVideoTexture===!0||D!==Zi&&D!==Cn&&(zt.getTransfer(D)===Zt?(tt!==Ge||Q!==ve)&&Rt("WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType."):It("WebGLTextures: Unsupported texture color space:",D)),x}function Ut(M){return typeof HTMLImageElement<"u"&&M instanceof HTMLImageElement?(l.width=M.naturalWidth||M.width,l.height=M.naturalHeight||M.height):typeof VideoFrame<"u"&&M instanceof VideoFrame?(l.width=M.displayWidth,l.height=M.displayHeight):(l.width=M.width,l.height=M.height),l}this.allocateTextureUnit=Ft,this.resetTextureUnits=j,this.getTextureUnits=$,this.setTextureUnits=vt,this.setTexture2D=ft,this.setTexture2DArray=xt,this.setTexture3D=Et,this.setTextureCube=pt,this.rebindTextures=Ve,this.setupRenderTarget=ze,this.updateRenderTargetMipmap=N,this.updateMultisampleRenderTarget=ee,this.setupDepthRenderbuffer=ke,this.setupFrameBufferTexture=ie,this.useMultisampledRTT=ht,this.dispose=W}function yp(i,t){function e(n,s=Cn){let r,a=zt.getTransfer(s);if(n===ve)return i.UNSIGNED_BYTE;if(n===Tr)return i.UNSIGNED_SHORT_4_4_4_4;if(n===wr)return i.UNSIGNED_SHORT_5_5_5_1;if(n===oo)return i.UNSIGNED_INT_5_9_9_9_REV;if(n===Ao)return i.UNSIGNED_INT_10F_11F_11F_REV;if(n===ro)return i.BYTE;if(n===ao)return i.SHORT;if(n===Li)return i.UNSIGNED_SHORT;if(n===Er)return i.INT;if(n===Oe)return i.UNSIGNED_INT;if(n===rn)return i.FLOAT;if(n===an)return i.HALF_FLOAT;if(n===lo)return i.ALPHA;if(n===co)return i.RGB;if(n===Ge)return i.RGBA;if(n===Tn)return i.DEPTH_COMPONENT;if(n===In)return i.DEPTH_STENCIL;if(n===ho)return i.RED;if(n===Rr)return i.RED_INTEGER;if(n===pn)return i.RG;if(n===Ir)return i.RG_INTEGER;if(n===Cr)return i.RGBA_INTEGER;if(n===ls||n===cs||n===hs||n===us)if(a===Zt)if(r=t.get("WEBGL_compressed_texture_s3tc_srgb"),r!==null){if(n===ls)return r.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(n===cs)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(n===hs)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(n===us)return r.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(r=t.get("WEBGL_compressed_texture_s3tc"),r!==null){if(n===ls)return r.COMPRESSED_RGB_S3TC_DXT1_EXT;if(n===cs)return r.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(n===hs)return r.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(n===us)return r.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(n===Ur||n===Fr||n===Nr||n===Lr)if(r=t.get("WEBGL_compressed_texture_pvrtc"),r!==null){if(n===Ur)return r.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(n===Fr)return r.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(n===Nr)return r.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(n===Lr)return r.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(n===Dr||n===Pr||n===Br||n===Or||n===Gr||n===ds||n===kr)if(r=t.get("WEBGL_compressed_texture_etc"),r!==null){if(n===Dr||n===Pr)return a===Zt?r.COMPRESSED_SRGB8_ETC2:r.COMPRESSED_RGB8_ETC2;if(n===Br)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:r.COMPRESSED_RGBA8_ETC2_EAC;if(n===Or)return r.COMPRESSED_R11_EAC;if(n===Gr)return r.COMPRESSED_SIGNED_R11_EAC;if(n===ds)return r.COMPRESSED_RG11_EAC;if(n===kr)return r.COMPRESSED_SIGNED_RG11_EAC}else return null;if(n===Vr||n===zr||n===Wr||n===Hr||n===Yr||n===Xr||n===Zr||n===qr||n===Jr||n===Kr||n===Qr||n===jr||n===$r||n===ta)if(r=t.get("WEBGL_compressed_texture_astc"),r!==null){if(n===Vr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:r.COMPRESSED_RGBA_ASTC_4x4_KHR;if(n===zr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:r.COMPRESSED_RGBA_ASTC_5x4_KHR;if(n===Wr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:r.COMPRESSED_RGBA_ASTC_5x5_KHR;if(n===Hr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:r.COMPRESSED_RGBA_ASTC_6x5_KHR;if(n===Yr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:r.COMPRESSED_RGBA_ASTC_6x6_KHR;if(n===Xr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:r.COMPRESSED_RGBA_ASTC_8x5_KHR;if(n===Zr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:r.COMPRESSED_RGBA_ASTC_8x6_KHR;if(n===qr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:r.COMPRESSED_RGBA_ASTC_8x8_KHR;if(n===Jr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:r.COMPRESSED_RGBA_ASTC_10x5_KHR;if(n===Kr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:r.COMPRESSED_RGBA_ASTC_10x6_KHR;if(n===Qr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:r.COMPRESSED_RGBA_ASTC_10x8_KHR;if(n===jr)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:r.COMPRESSED_RGBA_ASTC_10x10_KHR;if(n===$r)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:r.COMPRESSED_RGBA_ASTC_12x10_KHR;if(n===ta)return a===Zt?r.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:r.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(n===ea||n===na||n===ia)if(r=t.get("EXT_texture_compression_bptc"),r!==null){if(n===ea)return a===Zt?r.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:r.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(n===na)return r.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(n===ia)return r.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(n===sa||n===ra||n===fs||n===aa)if(r=t.get("EXT_texture_compression_rgtc"),r!==null){if(n===sa)return r.COMPRESSED_RED_RGTC1_EXT;if(n===ra)return r.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(n===fs)return r.COMPRESSED_RED_GREEN_RGTC2_EXT;if(n===aa)return r.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return n===oi?i.UNSIGNED_INT_24_8:i[n]!==void 0?i[n]:null}return{convert:e}}var Sp=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,vp=`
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

}`,Do=class{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(t,e){if(this.texture===null){let n=new is(t.texture);(t.depthNear!==e.depthNear||t.depthFar!==e.depthFar)&&(this.depthNear=t.depthNear,this.depthFar=t.depthFar),this.texture=n}}getMesh(t){if(this.texture!==null&&this.mesh===null){let e=t.cameras[0].viewport,n=new dn({vertexShader:Sp,fragmentShader:vp,uniforms:{depthColor:{value:this.texture},depthWidth:{value:e.z},depthHeight:{value:e.w}}});this.mesh=new Ue(new Rn(20,20),n)}return this.mesh}reset(){this.texture=null,this.mesh=null}getDepthTexture(){return this.texture}},Po=class extends ln{constructor(t,e){super();let n=this,s=null,r=1,a=null,o="local-floor",A=1,l=null,h=null,p=null,c=null,f=null,g=null,v=typeof XRWebGLBinding<"u",d=new Do,u={},S=e.getContextAttributes(),I=null,b=null,T=[],E=[],m=new Ht,_=null,O=null,R=new Ie;R.viewport=new te;let U=new Ie;U.viewport=new te;let B=[R,U],V=new Sr,C=null,W=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(q){let ft=T[q];return ft===void 0&&(ft=new Ti,T[q]=ft),ft.getTargetRaySpace()},this.getControllerGrip=function(q){let ft=T[q];return ft===void 0&&(ft=new Ti,T[q]=ft),ft.getGripSpace()},this.getHand=function(q){let ft=T[q];return ft===void 0&&(ft=new Ti,T[q]=ft),ft.getHandSpace()};function K(q){let ft=E.indexOf(q.inputSource);if(ft===-1)return;let xt=T[ft];xt!==void 0&&(xt.update(q.inputSource,q.frame,l||a),xt.dispatchEvent({type:q.type,data:q.inputSource}))}function z(){s.removeEventListener("select",K),s.removeEventListener("selectstart",K),s.removeEventListener("selectend",K),s.removeEventListener("squeeze",K),s.removeEventListener("squeezestart",K),s.removeEventListener("squeezeend",K),s.removeEventListener("end",z),s.removeEventListener("inputsourceschange",et);for(let q=0;q<T.length;q++){let ft=E[q];ft!==null&&(E[q]=null,T[q].disconnect(ft))}C=null,W=null,d.reset();for(let q in u)delete u[q];if(t.setRenderTarget(I),f=null,c=null,p=null,s=null,b=null,Ft.stop(),n.isPresenting=!1,t.setPixelRatio(_),t.setSize(m.width,m.height,!1),O!==null){let q=O.camera;q.fov=O.fov,q.zoom=O.zoom,q.updateProjectionMatrix(),O=null}n.dispatchEvent({type:"sessionend"})}this.setFramebufferScaleFactor=function(q){r=q,n.isPresenting===!0&&Rt("WebXRManager: Cannot change framebuffer scale while presenting.")},this.setReferenceSpaceType=function(q){o=q,n.isPresenting===!0&&Rt("WebXRManager: Cannot change reference space type while presenting.")},this.getReferenceSpace=function(){return l||a},this.setReferenceSpace=function(q){l=q},this.getBaseLayer=function(){return c!==null?c:f},this.getBinding=function(){return p===null&&v&&(p=new XRWebGLBinding(s,e)),p},this.getFrame=function(){return g},this.getSession=function(){return s},this.setSession=async function(q){if(s=q,s!==null){if(I=t.getRenderTarget(),s.addEventListener("select",K),s.addEventListener("selectstart",K),s.addEventListener("selectend",K),s.addEventListener("squeeze",K),s.addEventListener("squeezestart",K),s.addEventListener("squeezeend",K),s.addEventListener("end",z),s.addEventListener("inputsourceschange",et),S.xrCompatible!==!0&&await e.makeXRCompatible(),_=t.getPixelRatio(),t.getSize(m),v&&"createProjectionLayer"in XRWebGLBinding.prototype){let xt=null,Et=null,pt=null;S.depth&&(pt=S.stencil?e.DEPTH24_STENCIL8:e.DEPTH_COMPONENT24,xt=S.stencil?In:Tn,Et=S.stencil?oi:Oe);let Lt={colorFormat:e.RGBA8,depthFormat:pt,scaleFactor:r};p=this.getBinding(),c=p.createProjectionLayer(Lt),s.updateRenderState({layers:[c]}),t.setPixelRatio(1),t.setSize(c.textureWidth,c.textureHeight,!1),b=new Ce(c.textureWidth,c.textureHeight,{format:Ge,type:ve,depthTexture:new nn(c.textureWidth,c.textureHeight,Et,void 0,void 0,void 0,void 0,void 0,void 0,xt),stencilBuffer:S.stencil,colorSpace:t.outputColorSpace,samples:S.antialias?4:0,resolveDepthBuffer:c.ignoreDepthValues===!1,resolveStencilBuffer:c.ignoreDepthValues===!1,storeMultisampledDepthBuffer:c.ignoreDepthValues===!1,storeMultisampledStencilBuffer:c.ignoreDepthValues===!1})}else{let xt={antialias:S.antialias,alpha:!0,depth:S.depth,stencil:S.stencil,framebufferScaleFactor:r};f=new XRWebGLLayer(s,e,xt),s.updateRenderState({baseLayer:f}),t.setPixelRatio(1),t.setSize(f.framebufferWidth,f.framebufferHeight,!1),b=new Ce(f.framebufferWidth,f.framebufferHeight,{format:Ge,type:ve,colorSpace:t.outputColorSpace,stencilBuffer:S.stencil,resolveDepthBuffer:f.ignoreDepthValues===!1,resolveStencilBuffer:f.ignoreDepthValues===!1,storeMultisampledDepthBuffer:f.ignoreDepthValues===!1,storeMultisampledStencilBuffer:f.ignoreDepthValues===!1})}b.isXRRenderTarget=!0,this.setFoveation(A),l=null,a=await s.requestReferenceSpace(o),Ft.setContext(s),Ft.start(),n.isPresenting=!0,n.dispatchEvent({type:"sessionstart"})}},this.getEnvironmentBlendMode=function(){if(s!==null)return s.environmentBlendMode},this.getDepthTexture=function(){return d.getDepthTexture()};function et(q){for(let ft=0;ft<q.removed.length;ft++){let xt=q.removed[ft],Et=E.indexOf(xt);Et>=0&&(E[Et]=null,T[Et].disconnect(xt))}for(let ft=0;ft<q.added.length;ft++){let xt=q.added[ft],Et=E.indexOf(xt);if(Et===-1){for(let Lt=0;Lt<T.length;Lt++)if(Lt>=E.length){E.push(xt),Et=Lt;break}else if(E[Lt]===null){E[Lt]=xt,Et=Lt;break}if(Et===-1)break}let pt=T[Et];pt&&pt.connect(xt)}}function Y(q,ft){ft===null?q.matrixWorld.copy(q.matrix):q.matrixWorld.multiplyMatrices(ft.matrixWorld,q.matrix),q.matrixWorldInverse.copy(q.matrixWorld).invert()}this.updateCamera=function(q){if(s===null)return;let ft=q.near,xt=q.far;d.texture!==null&&(d.depthNear>0&&(ft=d.depthNear),d.depthFar>0&&(xt=d.depthFar)),V.near=U.near=R.near=ft,V.far=U.far=R.far=xt,(C!==V.near||W!==V.far)&&(s.updateRenderState({depthNear:V.near,depthFar:V.far}),C=V.near,W=V.far),V.layers.mask=q.layers.mask|6,R.layers.mask=V.layers.mask&-5,U.layers.mask=V.layers.mask&-3;let Et=q.parent,pt=V.cameras;Y(V,Et);for(let Lt=0;Lt<pt.length;Lt++)Y(pt[Lt],Et);V.projectionMatrix.copy(R.projectionMatrix),V.projectionMatrixInverse.copy(R.projectionMatrixInverse),O===null&&q.isPerspectiveCamera&&(O={camera:q,fov:q.fov,zoom:q.zoom}),j(q,V,Et)};function j(q,ft,xt){xt===null?q.matrix.copy(ft.matrixWorld):(q.matrix.copy(xt.matrixWorld),q.matrix.invert(),q.matrix.multiply(ft.matrixWorld)),q.matrix.decompose(q.position,q.quaternion,q.scale),q.updateMatrixWorld(!0),q.projectionMatrix.copy(ft.projectionMatrix),q.projectionMatrixInverse.copy(ft.projectionMatrixInverse),q.isPerspectiveCamera&&(q.fov=er*2*Math.atan(1/q.projectionMatrix.elements[5]),q.zoom=1)}this.getCamera=function(){return V},this.getFoveation=function(){if(!(c===null&&f===null))return A},this.setFoveation=function(q){A=q,c!==null&&(c.fixedFoveation=q),f!==null&&f.fixedFoveation!==void 0&&(f.fixedFoveation=q)},this.hasDepthSensing=function(){return d.texture!==null},this.getDepthSensingMesh=function(){return d.getMesh(V)},this.getCameraTexture=function(q){return u[q]};let $=null;function vt(q,ft){if(h=ft.getViewerPose(l||a),g=ft,h!==null){let xt=h.views;f!==null&&(t.setRenderTargetFramebuffer(b,f.framebuffer),t.setRenderTarget(b));let Et=!1;xt.length!==V.cameras.length&&(V.cameras.length=0,Et=!0);for(let wt=0;wt<xt.length;wt++){let qt=xt[wt],Kt=null;if(f!==null)Kt=f.getViewport(qt);else{let ye=p.getViewSubImage(c,qt);Kt=ye.viewport,wt===0&&(t.setRenderTargetTextures(b,ye.colorTexture,ye.depthStencilTexture),t.setRenderTarget(b))}let Gt=B[wt];Gt===void 0&&(Gt=new Ie,Gt.layers.enable(wt),Gt.viewport=new te,B[wt]=Gt),Gt.matrix.fromArray(qt.transform.matrix),Gt.matrix.decompose(Gt.position,Gt.quaternion,Gt.scale),Gt.projectionMatrix.fromArray(qt.projectionMatrix),Gt.projectionMatrixInverse.copy(Gt.projectionMatrix).invert(),Gt.viewport.set(Kt.x,Kt.y,Kt.width,Kt.height),wt===0&&(V.matrix.copy(Gt.matrix),V.matrix.decompose(V.position,V.quaternion,V.scale)),Et===!0&&V.cameras.push(Gt)}let pt=s.enabledFeatures;if(pt&&pt.includes("depth-sensing")&&s.depthUsage=="gpu-optimized"&&v){p=n.getBinding();let wt=p.getDepthInformation(xt[0]);wt&&wt.isValid&&wt.texture&&d.init(wt,s.renderState)}if(pt&&pt.includes("camera-access")&&v){t.state.unbindTexture(),p=n.getBinding();for(let wt=0;wt<xt.length;wt++){let qt=xt[wt].camera;if(qt){let Kt=u[qt];Kt||(Kt=new is,u[qt]=Kt);let Gt=p.getCameraImage(qt);Kt.sourceTexture=Gt}}}}for(let xt=0;xt<T.length;xt++){let Et=E[xt],pt=T[xt];Et!==null&&pt!==void 0&&pt.update(Et,ft,l||a)}$&&$(q,ft),ft.detectedPlanes&&n.dispatchEvent({type:"planesdetected",data:ft}),g=null}let Ft=new Il;Ft.setAnimationLoop(vt),this.setAnimationLoop=function(q){$=q},this.dispose=function(){}}},Mp=new re,Gl=new Ct;Gl.set(-1,0,0,0,1,0,0,0,1);function _p(i,t){function e(d,u){d.matrixAutoUpdate===!0&&d.updateMatrix(),u.value.copy(d.matrix)}function n(d,u){u.color.getRGB(d.fogColor.value,xo(i)),u.isFog?(d.fogNear.value=u.near,d.fogFar.value=u.far):u.isFogExp2&&(d.fogDensity.value=u.density)}function s(d,u,S,I,b){u.isNodeMaterial?u.uniformsNeedUpdate=!1:u.isMeshBasicMaterial?r(d,u):u.isMeshLambertMaterial?(r(d,u),u.envMap&&(d.envMapIntensity.value=u.envMapIntensity)):u.isMeshToonMaterial?(r(d,u),p(d,u)):u.isMeshPhongMaterial?(r(d,u),h(d,u),u.envMap&&(d.envMapIntensity.value=u.envMapIntensity)):u.isMeshStandardMaterial?(r(d,u),c(d,u),u.isMeshPhysicalMaterial&&f(d,u,b)):u.isMeshMatcapMaterial?(r(d,u),g(d,u)):u.isMeshDepthMaterial?r(d,u):u.isMeshDistanceMaterial?(r(d,u),v(d,u)):u.isMeshNormalMaterial?r(d,u):u.isLineBasicMaterial?(a(d,u),u.isLineDashedMaterial&&o(d,u)):u.isPointsMaterial?A(d,u,S,I):u.isSpriteMaterial?l(d,u):u.isShadowMaterial?(d.color.value.copy(u.color),d.opacity.value=u.opacity):u.isShaderMaterial&&(u.uniformsNeedUpdate=!1)}function r(d,u){d.opacity.value=u.opacity,u.color&&d.diffuse.value.copy(u.color),u.emissive&&d.emissive.value.copy(u.emissive).multiplyScalar(u.emissiveIntensity),u.map&&(d.map.value=u.map,e(u.map,d.mapTransform)),u.alphaMap&&(d.alphaMap.value=u.alphaMap,e(u.alphaMap,d.alphaMapTransform)),u.bumpMap&&(d.bumpMap.value=u.bumpMap,e(u.bumpMap,d.bumpMapTransform),d.bumpScale.value=u.bumpScale,u.side===Fe&&(d.bumpScale.value*=-1)),u.normalMap&&(d.normalMap.value=u.normalMap,e(u.normalMap,d.normalMapTransform),d.normalScale.value.copy(u.normalScale),u.side===Fe&&d.normalScale.value.negate()),u.displacementMap&&(d.displacementMap.value=u.displacementMap,e(u.displacementMap,d.displacementMapTransform),d.displacementScale.value=u.displacementScale,d.displacementBias.value=u.displacementBias),u.emissiveMap&&(d.emissiveMap.value=u.emissiveMap,e(u.emissiveMap,d.emissiveMapTransform)),u.specularMap&&(d.specularMap.value=u.specularMap,e(u.specularMap,d.specularMapTransform)),u.alphaTest>0&&(d.alphaTest.value=u.alphaTest);let S=t.get(u),I=S.envMap,b=S.envMapRotation;I&&(d.envMap.value=I,d.envMapRotation.value.setFromMatrix4(Mp.makeRotationFromEuler(b)).transpose(),I.isCubeTexture&&I.isRenderTargetTexture===!1&&d.envMapRotation.value.premultiply(Gl),d.reflectivity.value=u.reflectivity,d.ior.value=u.ior,d.refractionRatio.value=u.refractionRatio),u.lightMap&&(d.lightMap.value=u.lightMap,d.lightMapIntensity.value=u.lightMapIntensity,e(u.lightMap,d.lightMapTransform)),u.aoMap&&(d.aoMap.value=u.aoMap,d.aoMapIntensity.value=u.aoMapIntensity,e(u.aoMap,d.aoMapTransform))}function a(d,u){d.diffuse.value.copy(u.color),d.opacity.value=u.opacity,u.map&&(d.map.value=u.map,e(u.map,d.mapTransform))}function o(d,u){d.dashSize.value=u.dashSize,d.totalSize.value=u.dashSize+u.gapSize,d.scale.value=u.scale}function A(d,u,S,I){d.diffuse.value.copy(u.color),d.opacity.value=u.opacity,d.size.value=u.size*S,d.scale.value=I*.5,u.map&&(d.map.value=u.map,e(u.map,d.uvTransform)),u.alphaMap&&(d.alphaMap.value=u.alphaMap,e(u.alphaMap,d.alphaMapTransform)),u.alphaTest>0&&(d.alphaTest.value=u.alphaTest)}function l(d,u){d.diffuse.value.copy(u.color),d.opacity.value=u.opacity,d.rotation.value=u.rotation,u.map&&(d.map.value=u.map,e(u.map,d.mapTransform)),u.alphaMap&&(d.alphaMap.value=u.alphaMap,e(u.alphaMap,d.alphaMapTransform)),u.alphaTest>0&&(d.alphaTest.value=u.alphaTest)}function h(d,u){d.specular.value.copy(u.specular),d.shininess.value=Math.max(u.shininess,1e-4)}function p(d,u){u.gradientMap&&(d.gradientMap.value=u.gradientMap)}function c(d,u){d.metalness.value=u.metalness,u.metalnessMap&&(d.metalnessMap.value=u.metalnessMap,e(u.metalnessMap,d.metalnessMapTransform)),d.roughness.value=u.roughness,u.roughnessMap&&(d.roughnessMap.value=u.roughnessMap,e(u.roughnessMap,d.roughnessMapTransform)),u.envMap&&(d.envMapIntensity.value=u.envMapIntensity)}function f(d,u,S){d.ior.value=u.ior,u.diffuseRoughness>0&&(d.diffuseRoughness.value=u.diffuseRoughness,u.diffuseRoughnessMap&&(d.diffuseRoughnessMap.value=u.diffuseRoughnessMap,e(u.diffuseRoughnessMap,d.diffuseRoughnessMapTransform))),u.sheen>0&&(d.sheenColor.value.copy(u.sheenColor).multiplyScalar(u.sheen),d.sheenRoughness.value=u.sheenRoughness,u.sheenColorMap&&(d.sheenColorMap.value=u.sheenColorMap,e(u.sheenColorMap,d.sheenColorMapTransform)),u.sheenRoughnessMap&&(d.sheenRoughnessMap.value=u.sheenRoughnessMap,e(u.sheenRoughnessMap,d.sheenRoughnessMapTransform))),u.clearcoat>0&&(d.clearcoat.value=u.clearcoat,d.clearcoatRoughness.value=u.clearcoatRoughness,u.clearcoatMap&&(d.clearcoatMap.value=u.clearcoatMap,e(u.clearcoatMap,d.clearcoatMapTransform)),u.clearcoatRoughnessMap&&(d.clearcoatRoughnessMap.value=u.clearcoatRoughnessMap,e(u.clearcoatRoughnessMap,d.clearcoatRoughnessMapTransform)),u.clearcoatNormalMap&&(d.clearcoatNormalMap.value=u.clearcoatNormalMap,e(u.clearcoatNormalMap,d.clearcoatNormalMapTransform),d.clearcoatNormalScale.value.copy(u.clearcoatNormalScale),u.side===Fe&&d.clearcoatNormalScale.value.negate())),u.dispersion>0&&(d.dispersion.value=u.dispersion),u.retroreflectivity>0&&(d.retroreflectivity.value=u.retroreflectivity),u.iridescence>0&&(d.iridescence.value=u.iridescence,d.iridescenceIOR.value=u.iridescenceIOR,d.iridescenceThicknessMinimum.value=u.iridescenceThicknessMinimum,d.iridescenceThicknessMaximum.value=u.iridescenceThicknessMaximum,u.iridescenceMap&&(d.iridescenceMap.value=u.iridescenceMap,e(u.iridescenceMap,d.iridescenceMapTransform)),u.iridescenceThicknessMap&&(d.iridescenceThicknessMap.value=u.iridescenceThicknessMap,e(u.iridescenceThicknessMap,d.iridescenceThicknessMapTransform))),u.transmission>0&&(d.transmission.value=u.transmission,d.transmissionSamplerMap.value=S.texture,d.transmissionSamplerSize.value.set(S.width,S.height),u.transmissionMap&&(d.transmissionMap.value=u.transmissionMap,e(u.transmissionMap,d.transmissionMapTransform)),d.thickness.value=u.thickness,u.thicknessMap&&(d.thicknessMap.value=u.thicknessMap,e(u.thicknessMap,d.thicknessMapTransform)),d.attenuationDistance.value=u.attenuationDistance,d.attenuationColor.value.copy(u.attenuationColor)),u.anisotropy>0&&(d.anisotropyVector.value.set(u.anisotropy*Math.cos(u.anisotropyRotation),u.anisotropy*Math.sin(u.anisotropyRotation)),u.anisotropyMap&&(d.anisotropyMap.value=u.anisotropyMap,e(u.anisotropyMap,d.anisotropyMapTransform))),d.specularIntensity.value=u.specularIntensity,d.specularColor.value.copy(u.specularColor),u.specularColorMap&&(d.specularColorMap.value=u.specularColorMap,e(u.specularColorMap,d.specularColorMapTransform)),u.specularIntensityMap&&(d.specularIntensityMap.value=u.specularIntensityMap,e(u.specularIntensityMap,d.specularIntensityMapTransform))}function g(d,u){u.matcap&&(d.matcap.value=u.matcap)}function v(d,u){let S=t.get(u).light;d.referencePosition.value.setFromMatrixPosition(S.matrixWorld),d.nearDistance.value=S.shadow.camera.near,d.farDistance.value=S.shadow.camera.far}return{refreshFogUniforms:n,refreshMaterialUniforms:s}}function bp(i,t,e,n){let s={},r={};function a(S,I){let b=I.program;n.uniformBlockBinding(S,b,s[S.id])}function o(S,I){let b=s[S.id];b===void 0&&(g(S),b=A(S),s[S.id]=b,S.addEventListener("dispose",d));let T=I.program;n.updateUBOMapping(S,T);let E=t.render.frame;r[S.id]!==E&&(l(S),r[S.id]=E)}function A(S){let I=i.createBuffer(),b=S.__size,T=S.usage;return i.bindBuffer(i.UNIFORM_BUFFER,I),i.bufferData(i.UNIFORM_BUFFER,b,T),i.bindBuffer(i.UNIFORM_BUFFER,null),I}function l(S){let I=s[S.id],b=S.uniforms,T=S.__cache;i.bindBuffer(i.UNIFORM_BUFFER,I);for(let E=0,m=b.length;E<m;E++){let _=b[E];if(Array.isArray(_))for(let O=0,R=_.length;O<R;O++)h(_[O],E,O,T);else h(_,E,0,T)}i.bindBuffer(i.UNIFORM_BUFFER,null)}function h(S,I,b,T){if(c(S,I,b,T)===!0){let E=S.__offset,m=S.value;if(Array.isArray(m)){let _=0;for(let O=0;O<m.length;O++){let R=m[O],U=v(R,!0);p(R,S.__data,_),_+=U.storage/Float32Array.BYTES_PER_ELEMENT}}else p(m,S.__data,0);i.bufferSubData(i.UNIFORM_BUFFER,E,S.__data)}}function p(S,I,b){typeof S=="number"||typeof S=="boolean"?I[b]=S:S.isMatrix3?(I[b]=S.elements[0],I[b+1]=S.elements[1],I[b+2]=S.elements[2],I[b+3]=0,I[b+4]=S.elements[3],I[b+5]=S.elements[4],I[b+6]=S.elements[5],I[b+7]=0,I[b+8]=S.elements[6],I[b+9]=S.elements[7],I[b+10]=S.elements[8],I[b+11]=0):ArrayBuffer.isView(S)?I.set(S.subarray(0,I.length-b),b):S.toArray(I,b)}function c(S,I,b,T){let E=S.value,m=I+"_"+b;if(Array.isArray(E)){T[m]===void 0&&(T[m]=[]);let _=T[m],O=!1;for(let R=0;R<E.length;R++)f(E[R],_,R)===!0&&(O=!0);return O}return f(E,T,m)}function f(S,I,b){if(I[b]===void 0)return typeof S=="number"||typeof S=="boolean"?I[b]=S:ArrayBuffer.isView(S)?I[b]=S.slice():I[b]=S.clone(),!0;{let T=I[b];if(typeof S=="number"||typeof S=="boolean"){if(T!==S)return I[b]=S,!0}else{if(ArrayBuffer.isView(S))return!0;if(T.equals(S)===!1)return T.copy(S),!0}}return!1}function g(S){let I=S.uniforms,b=0,T=16;for(let m=0,_=I.length;m<_;m++){let O=Array.isArray(I[m])?I[m]:[I[m]];for(let R=0,U=O.length;R<U;R++){let B=O[R],V=Array.isArray(B.value)?B.value:[B.value],C=Array.isArray(I[m])||Array.isArray(B.value),W=b;for(let z=0,et=V.length;z<et;z++){let Y=V[z],j=v(Y,C),$=b%T,vt=$%j.boundary,Ft=$+vt;b+=vt,Ft!==0&&T-Ft<j.storage&&(b+=T-Ft),z===0&&(W=b),b+=j.storage}let K=B.type==="int"?Int32Array:B.type==="uint"?Uint32Array:Float32Array;B.__data=new K((b-W)/Float32Array.BYTES_PER_ELEMENT),B.__offset=W}}let E=b%T;return E>0&&(b+=T-E),S.__size=b,S.__cache={},this}function v(S,I){let b={boundary:0,storage:0};return typeof S=="number"||typeof S=="boolean"?(b.boundary=4,b.storage=4):S.isVector2?(b.boundary=8,b.storage=8):S.isVector3||S.isColor?(b.boundary=16,b.storage=12):S.isVector4?(b.boundary=16,b.storage=16):S.isMatrix3?(b.boundary=16,b.storage=48):S.isMatrix4?(b.boundary=16,b.storage=64):S.isTexture?Rt("WebGLRenderer: Texture samplers can not be part of an uniforms group."):ArrayBuffer.isView(S)?(b.boundary=16,b.storage=S.byteLength):Rt("WebGLRenderer: Unsupported uniform value type.",S),I===!0&&(b.boundary=16,b.storage=Math.ceil(b.storage/16)*16),b}function d(S){let I=S.target;I.removeEventListener("dispose",d),i.deleteBuffer(s[I.id]),delete s[I.id],delete r[I.id]}function u(){for(let S in s)i.deleteBuffer(s[S]);s={},r={}}return{bind:a,update:o,dispose:u}}var Ep=new Uint16Array([12469,15057,12620,14925,13266,14620,13807,14376,14323,13990,14545,13625,14713,13328,14840,12882,14931,12528,14996,12233,15039,11829,15066,11525,15080,11295,15085,10976,15082,10705,15073,10495,13880,14564,13898,14542,13977,14430,14158,14124,14393,13732,14556,13410,14702,12996,14814,12596,14891,12291,14937,11834,14957,11489,14958,11194,14943,10803,14921,10506,14893,10278,14858,9960,14484,14039,14487,14025,14499,13941,14524,13740,14574,13468,14654,13106,14743,12678,14818,12344,14867,11893,14889,11509,14893,11180,14881,10751,14852,10428,14812,10128,14765,9754,14712,9466,14764,13480,14764,13475,14766,13440,14766,13347,14769,13070,14786,12713,14816,12387,14844,11957,14860,11549,14868,11215,14855,10751,14825,10403,14782,10044,14729,9651,14666,9352,14599,9029,14967,12835,14966,12831,14963,12804,14954,12723,14936,12564,14917,12347,14900,11958,14886,11569,14878,11247,14859,10765,14828,10401,14784,10011,14727,9600,14660,9289,14586,8893,14508,8533,15111,12234,15110,12234,15104,12216,15092,12156,15067,12010,15028,11776,14981,11500,14942,11205,14902,10752,14861,10393,14812,9991,14752,9570,14682,9252,14603,8808,14519,8445,14431,8145,15209,11449,15208,11451,15202,11451,15190,11438,15163,11384,15117,11274,15055,10979,14994,10648,14932,10343,14871,9936,14803,9532,14729,9218,14645,8742,14556,8381,14461,8020,14365,7603,15273,10603,15272,10607,15267,10619,15256,10631,15231,10614,15182,10535,15118,10389,15042,10167,14963,9787,14883,9447,14800,9115,14710,8665,14615,8318,14514,7911,14411,7507,14279,7198,15314,9675,15313,9683,15309,9712,15298,9759,15277,9797,15229,9773,15166,9668,15084,9487,14995,9274,14898,8910,14800,8539,14697,8234,14590,7790,14479,7409,14367,7067,14178,6621,15337,8619,15337,8631,15333,8677,15325,8769,15305,8871,15264,8940,15202,8909,15119,8775,15022,8565,14916,8328,14804,8009,14688,7614,14569,7287,14448,6888,14321,6483,14088,6171,15350,7402,15350,7419,15347,7480,15340,7613,15322,7804,15287,7973,15229,8057,15148,8012,15046,7846,14933,7611,14810,7357,14682,7069,14552,6656,14421,6316,14251,5948,14007,5528,15356,5942,15356,5977,15353,6119,15348,6294,15332,6551,15302,6824,15249,7044,15171,7122,15070,7050,14949,6861,14818,6611,14679,6349,14538,6067,14398,5651,14189,5311,13935,4958,15359,4123,15359,4153,15356,4296,15353,4646,15338,5160,15311,5508,15263,5829,15188,6042,15088,6094,14966,6001,14826,5796,14678,5543,14527,5287,14377,4985,14133,4586,13869,4257,15360,1563,15360,1642,15358,2076,15354,2636,15341,3350,15317,4019,15273,4429,15203,4732,15105,4911,14981,4932,14836,4818,14679,4621,14517,4386,14359,4156,14083,3795,13808,3437,15360,122,15360,137,15358,285,15355,636,15344,1274,15322,2177,15281,2765,15215,3223,15120,3451,14995,3569,14846,3567,14681,3466,14511,3305,14344,3121,14037,2800,13753,2467,15360,0,15360,1,15359,21,15355,89,15346,253,15325,479,15287,796,15225,1148,15133,1492,15008,1749,14856,1882,14685,1886,14506,1783,14324,1608,13996,1398,13702,1183]),mn=null;function Tp(){return mn===null&&(mn=new zn(Ep,16,16,pn,an),mn.name="DFG_LUT",mn.minFilter=le,mn.magFilter=le,mn.wrapS=Ye,mn.wrapT=Ye,mn.generateMipmaps=!1,mn.needsUpdate=!0),mn}var ca=class{constructor(t={}){let{canvas:e=$A(),context:n=null,depth:s=!0,stencil:r=!1,alpha:a=!1,antialias:o=!1,premultipliedAlpha:A=!0,preserveDrawingBuffer:l=!1,powerPreference:h="default",failIfMajorPerformanceCaveat:p=!1,reversedDepthBuffer:c=!1,outputBufferType:f=ve}=t;this.isWebGLRenderer=!0;let g;if(n!==null){if(typeof WebGLRenderingContext<"u"&&n instanceof WebGLRenderingContext)throw new Error("THREE.WebGLRenderer: WebGL 1 is not supported since r163.");g=n.getContextAttributes().alpha}else g=a;let v=f,d=new Set([Cr,Ir,Rr]),u=new Set([ve,Oe,Li,oi,Tr,wr]),S=new Uint32Array(4),I=new Int32Array(4),b={textures:[],min:[],max:[],resolution:[]},T=null,E=null,m=[],_=[],O=null;this.domElement=e,this.debug={checkShaderErrors:!0,diagnostics:{keywords:!1},onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this.toneMapping=fn,this.toneMappingExposure=1,this.transmissionResolutionScale=1;let R=this,U=!1,B=null,V=null,C=null,W=null;this._outputColorSpace=Re;let K=0,z=0,et=null,Y=-1,j=null,$=new te,vt=new te,Ft=null,q=new Ot(0),ft=0,xt=e.width,Et=e.height,pt=1,Lt=null,ae=null,wt=new te(0,0,xt,Et),qt=new te(0,0,xt,Et),Kt=!1,Gt=new ni,ye=new ar,ce=!1,Ne=!1,ie=new re,on=new G,fe=new te,ke={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0},Ve=!1;function ze(){return et===null?pt:1}let N=n;function We(y,F){return e.getContext(y,F)}let ee,ne,ht,he,Tt,Ut,M,x,D,tt,Q,st,lt,X,Z,at,w,J,H,ot,it,rt,_t;try{let y={alpha:!0,depth:s,stencil:r,antialias:o,premultipliedAlpha:A,preserveDrawingBuffer:l,powerPreference:h,failIfMajorPerformanceCaveat:p};if("setAttribute"in e&&e.setAttribute("data-engine",`three.js r${"187"}`),e.addEventListener("webglcontextlost",bt,!1),e.addEventListener("webglcontextrestored",Dt,!1),e.addEventListener("webglcontextcreationerror",ut,!1),N===null){let F="webgl2";if(N=We(F,y),N===null)throw We(F)?new Error("THREE.WebGLRenderer: Error creating WebGL context with your selected attributes."):new Error("THREE.WebGLRenderer: Error creating WebGL context.")}Pt()}catch(y){throw e.removeEventListener("webglcontextlost",bt,!1),e.removeEventListener("webglcontextrestored",Dt,!1),e.removeEventListener("webglcontextcreationerror",ut,!1),It("WebGLRenderer: "+y.message),y}function Pt(){ee=new Pd(N),ee.init(),it=new yp(N,ee),ne=new Ed(N,ee,t,it),ht=new gp(N,ee),ne.reversedDepthBuffer&&c&&ht.buffers.depth.setReversed(!0),V=N.createFramebuffer(),C=N.createFramebuffer(),W=N.createFramebuffer(),he=new Gd(N),Tt=new ip,Ut=new xp(N,ee,ht,Tt,ne,it,he),M=new Dd(R),x=new Vc(N),rt=new _d(N,x),D=new Bd(N,x,he,rt),tt=new Vd(N,D,x,rt,he),J=new kd(N,ne,Ut),Z=new Td(Tt),Q=new np(R,M,ee,ne,rt,Z),st=new _p(R,Tt),lt=new rp,X=new hp(ee),w=new Md(R,M,ht,tt,g,A),at=new mp(R,tt,ne),_t=new bp(N,he,ne,ht),H=new bd(N,ee,he),ot=new Od(N,ee,he),he.programs=Q.programs,R.capabilities=ne,R.extensions=ee,R.properties=Tt,R.renderLists=lt,R.shadowMap=at,R.state=ht,R.info=he}v!==ve&&(O=new Wd(v,e.width,e.height,o,s,r));let nt=new Po(R,N);this.xr=nt,this.getContext=function(){return N},this.getContextAttributes=function(){return N.getContextAttributes()},this.forceContextLoss=function(){let y=ee.get("WEBGL_lose_context");y&&y.loseContext()},this.forceContextRestore=function(){let y=ee.get("WEBGL_lose_context");y&&y.restoreContext()},this.getPixelRatio=function(){return pt},this.setPixelRatio=function(y){y!==void 0&&(pt=y,this.setSize(xt,Et,!1))},this.getSize=function(y){return y.set(xt,Et)},this.setSize=function(y,F,k=!0){if(nt.isPresenting){Rt("WebGLRenderer: Can't change size while VR device is presenting.");return}xt=y,Et=F,e.width=Math.floor(y*pt),e.height=Math.floor(F*pt),k===!0&&(e.style.width=y+"px",e.style.height=F+"px"),O!==null&&O.setSize(e.width,e.height),this.setViewport(0,0,y,F)},this.getDrawingBufferSize=function(y){return y.set(xt*pt,Et*pt).floor()},this.setDrawingBufferSize=function(y,F,k){xt=y,Et=F,pt=k,e.width=Math.floor(y*k),e.height=Math.floor(F*k),this.setViewport(0,0,y,F)},this.setEffects=function(y){if(v===ve){It("WebGLRenderer: setEffects() requires outputBufferType set to HalfFloatType or FloatType.");return}if(y){for(let F=0;F<y.length;F++)if(y[F].isOutputPass===!0){Rt("WebGLRenderer: OutputPass is not needed in setEffects(). Tone mapping and color space conversion are applied automatically.");break}}O.setEffects(y||[])},this.getCurrentViewport=function(y){return y.copy($)},this.getViewport=function(y){return y.copy(wt)},this.setViewport=function(y,F,k,L){y.isVector4?wt.set(y.x,y.y,y.z,y.w):wt.set(y,F,k,L),ht.viewport($.copy(wt).multiplyScalar(ze()).round())},this.getScissor=function(y){return y.copy(qt)},this.setScissor=function(y,F,k,L){y.isVector4?qt.set(y.x,y.y,y.z,y.w):qt.set(y,F,k,L),ht.scissor(vt.copy(qt).multiplyScalar(ze()).round())},this.getScissorTest=function(){return Kt},this.setScissorTest=function(y){ht.setScissorTest(Kt=y)},this.setOpaqueSort=function(y){Lt=y},this.setTransparentSort=function(y){ae=y},this.getClearColor=function(y){return y.copy(w.getClearColor())},this.setClearColor=function(){w.setClearColor(...arguments)},this.getClearAlpha=function(){return w.getClearAlpha()},this.setClearAlpha=function(){w.setClearAlpha(...arguments)},this.clear=function(y=!0,F=!0,k=!0){let L=0;if(y){let P=!1;if(et!==null){let ct=et.texture.format;P=d.has(ct)}if(P){let ct=et.texture.type,gt=u.has(ct),At=w.getClearColor(),mt=w.getClearAlpha(),Mt=At.r,Nt=At.g,kt=At.b;gt?(S[0]=Mt,S[1]=Nt,S[2]=kt,S[3]=mt,N.clearBufferuiv(N.COLOR,0,S)):(I[0]=Mt,I[1]=Nt,I[2]=kt,I[3]=mt,N.clearBufferiv(N.COLOR,0,I))}else L|=N.COLOR_BUFFER_BIT}F&&(L|=N.DEPTH_BUFFER_BIT,this.state.buffers.depth.setMask(!0)),k&&(L|=N.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),L!==0&&N.clear(L)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.setNodesHandler=function(y){y.setRenderer(this),B=y},this.dispose=function(){e.removeEventListener("webglcontextlost",bt,!1),e.removeEventListener("webglcontextrestored",Dt,!1),e.removeEventListener("webglcontextcreationerror",ut,!1),w.dispose(),lt.dispose(),X.dispose(),Ut.dispose(),Tt.dispose(),M.dispose(),tt.dispose(),D.dispose(),rt.dispose(),_t.dispose(),Q.dispose(),nt.dispose(),nt.removeEventListener("sessionstart",Wo),nt.removeEventListener("sessionend",Ho),Zn.stop()};function bt(y){y.preventDefault(),mo("WebGLRenderer: Context Lost."),U=!0}function Dt(){mo("WebGLRenderer: Context Restored."),U=!1;let y=he.autoReset,F=at.enabled,k=at.autoUpdate,L=at.needsUpdate,P=at.type;Pt(),he.autoReset=y,at.enabled=F,at.autoUpdate=k,at.needsUpdate=L,at.type=P}function ut(y){It("WebGLRenderer: A WebGL context could not be created. Reason: ",y.statusMessage)}function Jt(y){let F=y.target;F.removeEventListener("dispose",Jt),pe(F)}function pe(y){Un(y),Tt.remove(y)}function Un(y){let F=Tt.get(y).programs;F!==void 0&&(F.forEach(function(k){Q.releaseProgram(k)}),y.isShaderMaterial&&Q.releaseShaderCache(y))}this.renderBufferDirect=function(y,F,k,L,P,ct){F===null&&(F=ke);let gt=P.isMesh&&P.matrixWorld.determinantAffine()<0,At=tc(y,F,k,L,P);ht.setMaterial(L,gt);let mt=k.index,Mt=1;if(L.wireframe===!0){if(mt=D.getWireframeAttribute(k),mt===void 0)return;Mt=2}let Nt=k.drawRange,kt=k.attributes.position,yt=Nt.start*Mt,Vt=(Nt.start+Nt.count)*Mt;ct!==null&&(yt=Math.max(yt,ct.start*Mt),Vt=Math.min(Vt,(ct.start+ct.count)*Mt)),mt!==null?(yt=Math.max(yt,0),Vt=Math.min(Vt,mt.count)):kt!=null&&(yt=Math.max(yt,0),Vt=Math.min(Vt,kt.count));let oe=Vt-yt;if(oe<0||oe===1/0)return;rt.setup(P,L,At,k,mt);let jt,Qt=H;if(mt!==null&&(jt=x.get(mt),Qt=ot,Qt.setIndex(jt)),P.isMesh)L.wireframe===!0?(ht.setLineWidth(L.wireframeLinewidth*ze()),Qt.setMode(N.LINES)):Qt.setMode(N.TRIANGLES);else if(P.isLine){let Me=L.linewidth;Me===void 0&&(Me=1),ht.setLineWidth(Me*ze()),P.isLineSegments?Qt.setMode(N.LINES):P.isLineLoop?Qt.setMode(N.LINE_LOOP):Qt.setMode(N.LINE_STRIP)}else P.isPoints?Qt.setMode(N.POINTS):P.isSprite&&Qt.setMode(N.TRIANGLES);if(P.isBatchedMesh)if(ee.get("WEBGL_multi_draw"))Qt.renderMultiDraw(P._multiDrawStarts,P._multiDrawCounts,P._multiDrawCount);else{let Me=P._multiDrawStarts,St=P._multiDrawCounts,we=P._multiDrawCount,Xt=mt?x.get(mt).bytesPerElement:1,qn=Tt.get(L).currentProgram.getUniforms();for(let _e=0;_e<we;_e++)qn.setValue(N,"_gl_DrawID",_e),Qt.render(Me[_e]/Xt,St[_e])}else if(P.isInstancedMesh)Qt.renderInstances(yt,oe,P.count);else if(k.isInstancedBufferGeometry){let Me=k._maxInstanceCount!==void 0?k._maxInstanceCount:1/0,St=Math.min(k.instanceCount,Me);Qt.renderInstances(yt,oe,St)}else Qt.render(yt,oe)};function zo(y,F,k,L){B!==null&&y.isNodeMaterial&&B.setObject(L,y),ce===!0&&Z.setState(y,k,!1),y.transparent===!0&&y.side===Ke&&y.forceSinglePass===!1?(y.side=Fe,y.needsUpdate=!0,ki(y,F,L),y.side=Xn,y.needsUpdate=!0,ki(y,F,L),y.side=Ke):ki(y,F,L)}this.compile=function(y,F,k=null){k===null&&(k=y),B!==null&&B.renderStart(y,F,k),E=X.get(k),E.init(F),_.push(E),k.traverseVisible(function(P){P.isLight&&P.layers.test(F.layers)&&(E.pushLight(P),P.castShadow&&E.pushShadow(P))}),y!==k&&y.traverseVisible(function(P){P.isLight&&P.layers.test(F.layers)&&(E.pushLight(P),P.castShadow&&E.pushShadow(P))}),E.setupLights(),B!==null&&B.updateLights(E.state.lightsArray),Ne=this.localClippingEnabled,ce=Z.init(this.clippingPlanes,Ne),ce===!0&&Z.setGlobalState(this.clippingPlanes,F),B!==null&&at.render(E.state.shadowsArray,k,F);let L=new Set;return y.traverse(function(P){if(!(P.isMesh||P.isPoints||P.isLine||P.isSprite))return;let ct=P.material;if(ct)if(Array.isArray(ct))for(let gt=0;gt<ct.length;gt++){let At=ct[gt];zo(At,k,F,P),L.add(At)}else zo(ct,k,F,P),L.add(ct)}),E=_.pop(),B!==null&&B.renderEnd(),L},this.compileAsync=function(y,F,k=null){let L=this.compile(y,F,k);return new Promise(P=>{function ct(){if(L.forEach(function(gt){let mt=Tt.get(gt).currentProgram;(mt===void 0||mt.isReady())&&L.delete(gt)}),L.size===0){P(y);return}setTimeout(ct,10)}ee.get("KHR_parallel_shader_compile")!==null?ct():setTimeout(ct,10)})};let ma=null;function jl(y){ma&&ma(y)}function Wo(){Zn.stop()}function Ho(){Zn.start()}let Zn=new Il;Zn.setAnimationLoop(jl),typeof self<"u"&&Zn.setContext(self),this.setAnimationLoop=function(y){ma=y,nt.setAnimationLoop(y),y===null?Zn.stop():Zn.start()},nt.addEventListener("sessionstart",Wo),nt.addEventListener("sessionend",Ho),this.render=function(y,F){if(F!==void 0&&F.isCamera!==!0){It("WebGLRenderer.render: camera is not an instance of THREE.Camera.");return}if(U===!0)return;B!==null&&B.renderStart(y,F);let k=nt.enabled===!0&&nt.isPresenting===!0,L=O!==null&&(et===null||k)&&O.begin(R,et);if(y.matrixWorldAutoUpdate===!0&&y.updateMatrixWorld(),F.parent===null&&F.matrixWorldAutoUpdate===!0&&F.updateMatrixWorld(),nt.enabled===!0&&nt.isPresenting===!0&&(O===null||O.isCompositing()===!1)&&(nt.cameraAutoUpdate===!0&&nt.updateCamera(F),F=nt.getCamera()),y.isScene===!0&&y.onBeforeRender(R,y,F,et),E=X.get(y,_.length),E.init(F),E.state.textureUnits=Ut.getTextureUnits(),_.push(E),ie.multiplyMatrices(F.projectionMatrix,F.matrixWorldInverse),F.isArrayCamera?ye.setFromArrayCamera(F):Gt.setFromProjectionMatrix(ie,Xe,F.reversedDepth),Ne=this.localClippingEnabled,ce=Z.init(this.clippingPlanes,Ne),T=lt.get(y,m.length),T.init(),m.push(T),this.info.render.frame++,nt.enabled===!0&&nt.isPresenting===!0){let gt=R.xr.getDepthSensingMesh();gt!==null&&ga(gt,F,-1/0,R.sortObjects)}ga(y,F,0,R.sortObjects),T.finish(),B!==null&&B.updateLights(E.state.lightsArray),R.sortObjects===!0&&T.sort(Lt,ae),Ve=nt.enabled===!1||nt.isPresenting===!1||nt.hasDepthSensing()===!1,Ve&&w.addToRenderList(T,y),this.info.autoReset===!0&&this.info.reset(),ce===!0&&Z.beginShadows();let P=E.state.shadowsArray;if(at.render(P,y,F),ce===!0&&Z.endShadows(),(L&&O.hasRenderPass())===!1){let gt=T.opaque,At=T.transmissive;if(E.setupLights(),F.isArrayCamera){let mt=F.cameras;if(At.length>0)for(let Mt=0,Nt=mt.length;Mt<Nt;Mt++){let kt=mt[Mt];Xo(gt,At,y,kt)}Ve&&w.render(y);for(let Mt=0,Nt=mt.length;Mt<Nt;Mt++){let kt=mt[Mt];Yo(T,y,kt,kt.viewport)}}else At.length>0&&Xo(gt,At,y,F),Ve&&w.render(y),Yo(T,y,F)}et!==null&&z===0&&(Ut.updateMultisampleRenderTarget(et),Ut.updateRenderTargetMipmap(et)),L&&O.end(R),y.isScene===!0&&y.onAfterRender(R,y,F),rt.resetDefaultState(),Y=-1,j=null,_.pop(),_.length>0?(E=_[_.length-1],Ut.setTextureUnits(E.state.textureUnits),ce===!0&&Z.setGlobalState(R.clippingPlanes,E.state.camera)):E=null,m.pop(),m.length>0?T=m[m.length-1]:T=null,B!==null&&B.renderEnd()};function ga(y,F,k,L){if(y.visible===!1)return;if(y.layers.test(F.layers)){if(y.isGroup)k=y.renderOrder;else if(y.isLOD)y.autoUpdate===!0&&y.update(F);else if(y.isLight)E.pushLight(y),y.castShadow&&E.pushShadow(y);else if(y.isSprite){let gt=F.isArrayCamera?ye:Gt;if(!y.frustumCulled||y.intersectsFrustum(gt)){L&&fe.setFromMatrixPosition(y.matrixWorld).applyMatrix4(ie);let At=tt.update(y),mt=y.material;mt.visible&&T.push(y,At,mt,k,fe.z,null,F)}}else if(y.isMesh||y.isLine||y.isPoints){let gt=F.isArrayCamera?ye:Gt;if(!y.frustumCulled||y.intersectsFrustum(gt)){let At=tt.update(y),mt=y.material;if(L&&(y.boundingSphere!==void 0?(y.boundingSphere===null&&y.computeBoundingSphere(),fe.copy(y.boundingSphere.center)):(At.boundingSphere===null&&At.computeBoundingSphere(),fe.copy(At.boundingSphere.center)),fe.applyMatrix4(y.matrixWorld).applyMatrix4(ie)),Array.isArray(mt)){let Mt=At.groups;for(let Nt=0,kt=Mt.length;Nt<kt;Nt++){let yt=Mt[Nt],Vt=mt[yt.materialIndex];Vt&&Vt.visible&&T.push(y,At,Vt,k,fe.z,yt,F)}}else mt.visible&&T.push(y,At,mt,k,fe.z,null,F)}}}let ct=y.children;for(let gt=0,At=ct.length;gt<At;gt++)ga(ct[gt],F,k,L)}function Yo(y,F,k,L){let{opaque:P,transmissive:ct,transparent:gt}=y;E.setupLightsView(k),ce===!0&&Z.setGlobalState(R.clippingPlanes,k),L&&ht.viewport($.copy(L)),P.length>0&&Ms(P,F,k),ct.length>0&&Ms(ct,F,k),gt.length>0&&Ms(gt,F,k),ht.buffers.depth.setTest(!0),ht.buffers.depth.setMask(!0),ht.buffers.color.setMask(!0),ht.setPolygonOffset(!1)}function Xo(y,F,k,L){if((k.isScene===!0?k.overrideMaterial:null)!==null)return;if(E.state.transmissionRenderTarget[L.id]===void 0){let yt=ee.has("EXT_color_buffer_half_float")||ee.has("EXT_color_buffer_float");E.state.transmissionRenderTarget[L.id]=new Ce(1,1,{generateMipmaps:!0,type:yt?an:ve,minFilter:sn,samples:Math.max(4,ne.samples),stencilBuffer:r,resolveDepthBuffer:!1,resolveStencilBuffer:!1,storeMultisampledDepthBuffer:!1,storeMultisampledStencilBuffer:!1,colorSpace:zt.workingColorSpace})}let ct=E.state.transmissionRenderTarget[L.id],gt=L.viewport||$;ct.setSize(gt.z*R.transmissionResolutionScale,gt.w*R.transmissionResolutionScale);let At=R.getRenderTarget(),mt=R.getActiveCubeFace(),Mt=R.getActiveMipmapLevel();R.setRenderTarget(ct),R.getClearColor(q),ft=R.getClearAlpha(),ft<1&&R.setClearColor(16777215,.5),R.clear(),Ve&&w.render(k);let Nt=R.toneMapping;R.toneMapping=fn;let kt=L.viewport;if(L.viewport!==void 0&&(L.viewport=void 0),E.setupLightsView(L),ce===!0&&Z.setGlobalState(R.clippingPlanes,L),Ms(y,k,L),Ut.updateMultisampleRenderTarget(ct),Ut.updateRenderTargetMipmap(ct),ee.has("WEBGL_multisampled_render_to_texture")===!1){let yt=!1;for(let Vt=0,oe=F.length;Vt<oe;Vt++){let jt=F[Vt],{object:Qt,geometry:Me,material:St,group:we}=jt;if(St.side===Ke&&Qt.layers.test(L.layers)){let Xt=St.side;St.side=Fe,St.needsUpdate=!0,Zo(Qt,k,L,Me,St,we),St.side=Xt,St.needsUpdate=!0,yt=!0}}yt===!0&&(Ut.updateMultisampleRenderTarget(ct),Ut.updateRenderTargetMipmap(ct))}R.setRenderTarget(At,mt,Mt),R.setClearColor(q,ft),kt!==void 0&&(L.viewport=kt),R.toneMapping=Nt}function Ms(y,F,k){let L=F.isScene===!0?F.overrideMaterial:null;for(let P=0,ct=y.length;P<ct;P++){let gt=y[P],{object:At,geometry:mt,group:Mt}=gt,Nt=gt.material;Nt.allowOverride===!0&&L!==null&&(Nt=L),At.layers.test(k.layers)&&Zo(At,F,k,mt,Nt,Mt)}}function Zo(y,F,k,L,P,ct){B!==null&&P.isNodeMaterial&&B.setObject(y,P),y.onBeforeRender(R,F,k,L,P,ct),y.modelViewMatrix.multiplyMatrices(k.matrixWorldInverse,y.matrixWorld),y.normalMatrix.getNormalMatrix(y.modelViewMatrix),P.onBeforeRender(R,F,k,L,y,ct),P.transparent===!0&&P.side===Ke&&P.forceSinglePass===!1?(P.side=Fe,P.needsUpdate=!0,R.renderBufferDirect(k,F,L,P,y,ct),P.side=Xn,P.needsUpdate=!0,R.renderBufferDirect(k,F,L,P,y,ct),P.side=Ke):R.renderBufferDirect(k,F,L,P,y,ct),y.onAfterRender(R,F,k,L,P,ct)}function qo(y){let F=0;for(let k of y)k.texture!==null&&F++;return F}function ki(y,F,k){F.isScene!==!0&&(F=ke);let L=Tt.get(y),P=E.state.lights,ct=E.state.shadowsArray,gt=P.state.version,At=Q.getParameters(y,P.state,ct,F,k,E.state.lightProbeGridArray),mt=Q.getProgramCacheKey(At),Mt=L.programs;L.environment=y.isMeshStandardMaterial||y.isMeshLambertMaterial||y.isMeshPhongMaterial?F.environment:null,L.fog=F.fog;let Nt=y.isMeshStandardMaterial||y.isMeshLambertMaterial&&!y.envMap||y.isMeshPhongMaterial&&!y.envMap;L.envMap=M.get(y.envMap||L.environment,Nt),L.envMapRotation=L.environment!==null&&y.envMap===null?F.environmentRotation:y.envMapRotation,Mt===void 0&&(y.addEventListener("dispose",Jt),Mt=new Map,L.programs=Mt,L.programVariants=new Map);let kt=Mt.get(mt);if(kt!==void 0){if(L.currentProgram===kt&&L.lightsStateVersion===gt)return Ko(y,At),kt}else At.uniforms=Q.getUniforms(y),B!==null&&y.isNodeMaterial&&B.build(y,k,At),y.onBeforeCompile(At,R),kt=Q.acquireProgram(At,mt),Mt.set(mt,kt),L.uniforms=At.uniforms;let yt=L.uniforms;return(!y.isShaderMaterial&&!y.isRawShaderMaterial||y.clipping===!0)&&(yt.clippingPlanes=Z.uniform),Ko(y,At),L.needsLights=nc(y),L.lightsStateVersion=gt,L.needsLights&&(yt.ambientLightColor.value=P.state.ambient,yt.lightProbe.value=P.state.probe,yt.sunLights.value=P.state.sun,yt.sunLightShadows.value=P.state.sunShadow,yt.directionalLights.value=P.state.directional,yt.directionalLightShadows.value=P.state.directionalShadow,yt.spotLights.value=P.state.spot,yt.spotLightShadows.value=P.state.spotShadow,yt.rectAreaLights.value=P.state.rectArea,yt.ltc_1.value=P.state.rectAreaLTC1,yt.ltc_2.value=P.state.rectAreaLTC2,yt.pointLights.value=P.state.point,yt.pointLightShadows.value=P.state.pointShadow,yt.hemisphereLights.value=P.state.hemi,yt.sunShadowMatrix.value=P.state.sunShadowMatrix,yt.sunShadowCascade.value=P.state.sunShadowCascade,yt.directionalShadowMatrix.value=P.state.directionalShadowMatrix,yt.spotLightMatrix.value=P.state.spotLightMatrix,yt.spotLightMap.value=P.state.spotLightMap,yt.pointShadowMatrix.value=P.state.pointShadowMatrix),L.numLightProbeGrids=qo(E.state.lightProbeGridArray),L.currentProgram=kt,L.uniformsList=null,kt}function $l(y,F,k,L,P){let ct=Tt.get(y),gt=ct.currentProgram.id+","+L+","+P,At=ct.programVariants.get(gt);return At===void 0?(At=ki(y,F,k),ct.programVariants.set(gt,At)):(ct.currentProgram=At,ct.uniformsList=null,ct.outputColorSpace=L,ct.toneMapping=P),At}function Jo(y){if(y.uniformsList===null){let F=y.currentProgram.getUniforms();y.uniformsList=Di.seqWithValue(F.seq,y.uniforms)}return y.uniformsList}function Ko(y,F){let k=Tt.get(y);k.outputColorSpace=F.outputColorSpace,k.batching=F.batching,k.batchingColor=F.batchingColor,k.instancing=F.instancing,k.instancingColor=F.instancingColor,k.instancingMorph=F.instancingMorph,k.skinning=F.skinning,k.morphTargets=F.morphTargets,k.morphNormals=F.morphNormals,k.morphColors=F.morphColors,k.morphTargetsCount=F.morphTargetsCount,k.numClippingPlanes=F.numClippingPlanes,k.numIntersection=F.numClipIntersection,k.vertexAlphas=F.vertexAlphas,k.vertexTangents=F.vertexTangents,k.toneMapping=F.toneMapping}function tc(y,F,k,L,P){F.isScene!==!0&&(F=ke),Ut.resetTextureUnits();let ct=F.fog,gt=L.isMeshStandardMaterial||L.isMeshLambertMaterial||L.isMeshPhongMaterial?F.environment:null,At=et===null?R.outputColorSpace:et.isXRRenderTarget===!0?et.texture.colorSpace:zt.workingColorSpace,mt=L.isMeshStandardMaterial||L.isMeshLambertMaterial&&!L.envMap||L.isMeshPhongMaterial&&!L.envMap,Mt=M.get(L.envMap||gt,mt),Nt=L.vertexColors===!0&&!!k.attributes.color&&k.attributes.color.itemSize===4,kt=!!k.attributes.tangent&&(!!L.normalMap||L.anisotropy>0),yt=!!k.morphAttributes.position,Vt=!!k.morphAttributes.normal,oe=!!k.morphAttributes.color,jt=fn;L.toneMapped&&(et===null||et.isXRRenderTarget===!0)&&(jt=R.toneMapping);let Qt=k.morphAttributes.position||k.morphAttributes.normal||k.morphAttributes.color,Me=Qt!==void 0?Qt.length:0,St=Tt.get(L),we=E.state.lights;if(ce===!0&&(Ne===!0||y!==j)){let se=y===j&&L.id===Y;Z.setState(L,y,se)}let Xt=!1,qn=!1;L.version===St.__version?St.needsLights&&St.lightsStateVersion!==we.state.version||P.isBatchedMesh&&St.batching===!1||!P.isBatchedMesh&&St.batching===!0||P.isBatchedMesh&&St.batchingColor===!0&&P._colorsTexture===null||P.isBatchedMesh&&St.batchingColor===!1&&P._colorsTexture!==null||P.isInstancedMesh&&St.instancing===!1||!P.isInstancedMesh&&St.instancing===!0||P.isSkinnedMesh&&St.skinning===!1||!P.isSkinnedMesh&&St.skinning===!0||P.isInstancedMesh&&St.instancingColor===!0&&P.instanceColor===null||P.isInstancedMesh&&St.instancingColor===!1&&P.instanceColor!==null||P.isInstancedMesh&&St.instancingMorph===!0&&P.morphTexture===null||P.isInstancedMesh&&St.instancingMorph===!1&&P.morphTexture!==null||St.envMap!==Mt||L.fog===!0&&St.fog!==ct||St.numClippingPlanes!==void 0&&(St.numClippingPlanes!==Z.numPlanes||St.numIntersection!==Z.numIntersection)||St.vertexAlphas!==Nt||St.vertexTangents!==kt||St.morphTargets!==yt||St.morphNormals!==Vt||St.morphColors!==oe||St.morphTargetsCount!==Me||St.numLightProbeGrids!==qo(E.state.lightProbeGridArray)?Xt=!0:(St.outputColorSpace!==At||St.toneMapping!==jt)&&(qn=!0):(Xt=!0,St.__version=L.version);let _e=St.currentProgram;(Xt===!0||qn===!0)&&(_e=qn===!0?$l(L,F,P,At,jt):ki(L,F,P),B&&L.isNodeMaterial&&B.onUpdateProgram(L,_e,St));let _s=!1,Fn=!1,Jn=!1,Yt=_e.getUniforms(),Se=St.uniforms;if(ht.useProgram(_e.program)&&(_s=!0,Fn=!0,Jn=!0),L.id!==Y&&(Y=L.id,Fn=!0),_s||j!==y){ht.buffers.depth.getReversed()&&y.reversedDepth!==!0&&(y._reversedDepth=!0,y.updateProjectionMatrix()),Yt.setValue(N,"projectionMatrix",y.projectionMatrix),Yt.setValue(N,"viewMatrix",y.matrixWorldInverse);let me=Yt.map.cameraPosition;me!==void 0&&me.setValue(N,on.setFromMatrixPosition(y.matrixWorld)),ne.logarithmicDepthBuffer&&Yt.setValue(N,"logDepthBufFC",2/(Math.log(y.far+1)/Math.LN2)),(L.isMeshPhongMaterial||L.isMeshToonMaterial||L.isMeshLambertMaterial||L.isMeshBasicMaterial||L.isMeshStandardMaterial||L.isShaderMaterial)&&Yt.setValue(N,"isOrthographic",y.isOrthographicCamera===!0),j!==y&&(j=y,Fn=!0,Jn=!0)}if(St.needsLights&&(we.state.sunShadowMap.length>0&&Yt.setValue(N,"sunShadowMap",we.state.sunShadowMap,Ut),we.state.directionalShadowMap.length>0&&Yt.setValue(N,"directionalShadowMap",we.state.directionalShadowMap,Ut),we.state.spotShadowMap.length>0&&Yt.setValue(N,"spotShadowMap",we.state.spotShadowMap,Ut),we.state.pointShadowMap.length>0&&Yt.setValue(N,"pointShadowMap",we.state.pointShadowMap,Ut)),P.isSkinnedMesh){Yt.setOptional(N,P,"bindMatrix"),Yt.setOptional(N,P,"bindMatrixInverse");let se=P.skeleton;se&&(se.boneTexture===null&&se.computeBoneTexture(),Yt.setValue(N,"boneTexture",se.boneTexture,Ut))}P.isBatchedMesh&&(Yt.setOptional(N,P,"batchingTexture"),Yt.setValue(N,"batchingTexture",P._matricesTexture,Ut),Yt.setOptional(N,P,"batchingIdTexture"),Yt.setValue(N,"batchingIdTexture",P._indirectTexture,Ut),Yt.setOptional(N,P,"batchingColorTexture"),P._colorsTexture!==null&&Yt.setValue(N,"batchingColorTexture",P._colorsTexture,Ut));let Qe=k.morphAttributes;if((Qe.position!==void 0||Qe.normal!==void 0||Qe.color!==void 0)&&J.update(P,k,_e),(Fn||St.receiveShadow!==P.receiveShadow)&&(St.receiveShadow=P.receiveShadow,Yt.setValue(N,"receiveShadow",P.receiveShadow)),(L.isMeshStandardMaterial||L.isMeshLambertMaterial||L.isMeshPhongMaterial)&&L.envMap===null&&F.environment!==null&&(Se.envMapIntensity.value=F.environmentIntensity),Se.dfgLUT!==void 0&&(Se.dfgLUT.value=Tp()),Fn){if(Yt.setValue(N,"toneMappingExposure",R.toneMappingExposure),St.needsLights&&ec(Se,Jn),ct&&L.fog===!0&&st.refreshFogUniforms(Se,ct),st.refreshMaterialUniforms(Se,L,pt,Et,E.state.transmissionRenderTarget[y.id]),St.needsLights&&St.numLightProbeGrids>0){let se=b,me=0;for(let yn of E.state.lightProbeGridArray)yn.texture!==null&&(se.textures[me]=yn.texture,se.min[me]=yn.boundingBox.min,se.max[me]=yn.boundingBox.max,se.resolution[me]=yn.resolution,me++);for(let yn in se)se[yn].length=me;Se.probesSH.value=se.textures,Se.probesMin.value=se.min,Se.probesMax.value=se.max,Se.probesResolution.value=se.resolution}Di.upload(N,Jo(St),Se,Ut)}if(L.isShaderMaterial&&L.uniformsNeedUpdate===!0&&(Di.upload(N,Jo(St),Se,Ut),L.uniformsNeedUpdate=!1),L.isSpriteMaterial&&Yt.setValue(N,"center",P.center),Yt.setValue(N,"modelViewMatrix",P.modelViewMatrix),Yt.setValue(N,"normalMatrix",P.normalMatrix),Yt.setValue(N,"modelMatrix",P.matrixWorld),L.uniformsGroups!==void 0){let se=L.uniformsGroups;for(let me=0,yn=se.length;me<yn;me++){let jo=se[me];_t.update(jo,_e),_t.bind(jo,_e)}}return _e}function ec(y,F){y.ambientLightColor.needsUpdate=F,y.lightProbe.needsUpdate=F,y.sunLights.needsUpdate=F,y.sunLightShadows.needsUpdate=F,y.directionalLights.needsUpdate=F,y.directionalLightShadows.needsUpdate=F,y.pointLights.needsUpdate=F,y.pointLightShadows.needsUpdate=F,y.spotLights.needsUpdate=F,y.spotLightShadows.needsUpdate=F,y.rectAreaLights.needsUpdate=F,y.hemisphereLights.needsUpdate=F}function nc(y){return y.isMeshLambertMaterial||y.isMeshToonMaterial||y.isMeshPhongMaterial||y.isMeshStandardMaterial||y.isShadowMaterial||y.isShaderMaterial&&y.lights===!0}this.getActiveCubeFace=function(){return K},this.getActiveMipmapLevel=function(){return z},this.getRenderTarget=function(){return et},this.setRenderTargetTextures=function(y,F,k){let L=Tt.get(y);L.__autoAllocateDepthBuffer=y.resolveDepthBuffer===!1,L.__autoAllocateDepthBuffer===!1&&(L.__useRenderToTexture=!1),Tt.get(y.texture).__webglTexture=F,Tt.get(y.depthTexture).__webglTexture=L.__autoAllocateDepthBuffer?void 0:k,L.__hasExternalTextures=!0},this.setRenderTargetFramebuffer=function(y,F){let k=Tt.get(y);k.__webglFramebuffer=F,k.__useDefaultFramebuffer=F===void 0},this.setRenderTarget=function(y,F=0,k=0){et=y,K=F,z=k;let L=null,P=!1,ct=!1;if(y){let At=Tt.get(y);if(At.__useDefaultFramebuffer!==void 0){ht.bindFramebuffer(N.FRAMEBUFFER,At.__webglFramebuffer),$.copy(y.viewport),vt.copy(y.scissor),Ft=y.scissorTest,ht.viewport($),ht.scissor(vt),ht.setScissorTest(Ft),Y=-1;return}else if(At.__webglFramebuffer===void 0)Ut.setupRenderTarget(y);else if(At.__hasExternalTextures)Ut.rebindTextures(y,Tt.get(y.texture).__webglTexture,Tt.get(y.depthTexture).__webglTexture);else if(y.depthBuffer){let Nt=y.depthTexture;if(At.__boundDepthTexture!==Nt){if(Nt!==null&&Tt.has(Nt)&&(y.width!==Nt.image.width||y.height!==Nt.image.height))throw new Error("THREE.WebGLRenderer: Attached DepthTexture is initialized to the incorrect size.");Ut.setupDepthRenderbuffer(y)}}let mt=y.texture;(mt.isData3DTexture||mt.isDataArrayTexture||mt.isCompressedArrayTexture)&&(ct=!0);let Mt=Tt.get(y).__webglFramebuffer;y.isWebGLCubeRenderTarget?(Array.isArray(Mt[F])?L=Mt[F][k]:L=Mt[F],P=!0):y.samples>0&&Ut.useMultisampledRTT(y)===!1?L=Tt.get(y).__webglMultisampledFramebuffer:Array.isArray(Mt)?L=Mt[k]:L=Mt,$.copy(y.viewport),vt.copy(y.scissor),Ft=y.scissorTest}else $.copy(wt).multiplyScalar(pt).floor(),vt.copy(qt).multiplyScalar(pt).floor(),Ft=Kt;if(k!==0&&(L=V),ht.bindFramebuffer(N.FRAMEBUFFER,L)&&ht.drawBuffers(y,L),ht.viewport($),ht.scissor(vt),ht.setScissorTest(Ft),P){let At=Tt.get(y.texture);N.framebufferTexture2D(N.FRAMEBUFFER,N.COLOR_ATTACHMENT0,N.TEXTURE_CUBE_MAP_POSITIVE_X+F,At.__webglTexture,k)}else if(ct){let At=F;for(let mt=0;mt<y.textures.length;mt++){let Mt=Tt.get(y.textures[mt]);N.framebufferTextureLayer(N.FRAMEBUFFER,N.COLOR_ATTACHMENT0+mt,Mt.__webglTexture,k,At)}}else if(y!==null&&k!==0){let At=Tt.get(y.texture);N.framebufferTexture2D(N.FRAMEBUFFER,N.COLOR_ATTACHMENT0,N.TEXTURE_2D,At.__webglTexture,k)}Y=-1};function Qo(y){let F=Tt.get(y);return(F.__readFormat!==y.format||F.__readType!==y.type)&&(F.__readFormat=y.format,F.__readType=y.type,F.__formatReadable=ne.textureFormatReadable(y.format),F.__typeReadable=ne.textureTypeReadable(y.type)),F}this.readRenderTargetPixels=function(y,F,k,L,P,ct,gt,At=0){if(!(y&&y.isWebGLRenderTarget)){It("WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");return}let mt=Tt.get(y).__webglFramebuffer;if(y.isWebGLCubeRenderTarget&&gt!==void 0&&(mt=mt[gt],Array.isArray(mt)&&(mt=mt[0])),mt){ht.bindFramebuffer(N.FRAMEBUFFER,mt);try{let Mt=y.textures[At],Nt=Mt.format,kt=Mt.type;y.textures.length>1&&N.readBuffer(N.COLOR_ATTACHMENT0+At);let yt=Qo(Mt);if(yt.__formatReadable===!1){It("WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.");return}if(yt.__typeReadable===!1){It("WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.");return}F>=0&&F<=y.width-L&&k>=0&&k<=y.height-P&&N.readPixels(F,k,L,P,it.convert(Nt),it.convert(kt),ct)}finally{let Mt=et!==null?Tt.get(et).__webglFramebuffer:null;ht.bindFramebuffer(N.FRAMEBUFFER,Mt)}}},this.readRenderTargetPixelsAsync=async function(y,F,k,L,P,ct,gt,At=0){if(!(y&&y.isWebGLRenderTarget))throw new Error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");let mt=Tt.get(y).__webglFramebuffer;if(y.isWebGLCubeRenderTarget&&gt!==void 0&&(mt=mt[gt],Array.isArray(mt)&&(mt=mt[0])),mt)if(F>=0&&F<=y.width-L&&k>=0&&k<=y.height-P){ht.bindFramebuffer(N.FRAMEBUFFER,mt);let Mt=y.textures[At],Nt=Mt.format,kt=Mt.type;y.textures.length>1&&N.readBuffer(N.COLOR_ATTACHMENT0+At);let yt=Qo(Mt);if(yt.__formatReadable===!1)throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in RGBA or implementation defined format.");if(yt.__typeReadable===!1)throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in UnsignedByteType or implementation defined type.");let Vt=N.createBuffer();N.bindBuffer(N.PIXEL_PACK_BUFFER,Vt),N.bufferData(N.PIXEL_PACK_BUFFER,ct.byteLength,N.STREAM_READ),N.readPixels(F,k,L,P,it.convert(Nt),it.convert(kt),0),N.bindBuffer(N.PIXEL_PACK_BUFFER,null);let oe=et!==null?Tt.get(et).__webglFramebuffer:null;ht.bindFramebuffer(N.FRAMEBUFFER,oe);let jt=N.fenceSync(N.SYNC_GPU_COMMANDS_COMPLETE,0);return N.flush(),await el(N,jt,4),N.bindBuffer(N.PIXEL_PACK_BUFFER,Vt),N.getBufferSubData(N.PIXEL_PACK_BUFFER,0,ct),N.bindBuffer(N.PIXEL_PACK_BUFFER,null),N.deleteBuffer(Vt),N.deleteSync(jt),ct}else throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: requested read bounds are out of range.")},this.copyFramebufferToTexture=function(y,F=null,k=0){let L=Math.pow(2,-k),P=Math.floor(y.image.width*L),ct=Math.floor(y.image.height*L),gt=F!==null?F.x:0,At=F!==null?F.y:0;Ut.setTexture2D(y,0),N.copyTexSubImage2D(N.TEXTURE_2D,k,0,0,gt,At,P,ct),ht.unbindTexture()},this.copyTextureToTexture=function(y,F,k=null,L=null,P=0,ct=0){let gt,At,mt,Mt,Nt,kt,yt,Vt,oe,jt=y.isCompressedTexture?y.mipmaps[ct]:y.image;if(k!==null)gt=k.max.x-k.min.x,At=k.max.y-k.min.y,mt=k.isBox3?k.max.z-k.min.z:1,Mt=k.min.x,Nt=k.min.y,kt=k.isBox3?k.min.z:0;else{let Yt=Math.pow(2,-P);gt=Math.floor(jt.width*Yt),At=Math.floor(jt.height*Yt),y.isDataArrayTexture?mt=jt.depth:y.isData3DTexture?mt=Math.floor(jt.depth*Yt):mt=1,Mt=0,Nt=0,kt=0}L!==null?(yt=L.x,Vt=L.y,oe=L.z):(yt=0,Vt=0,oe=0);let Qt=it.convert(F.format),Me=it.convert(F.type),St;F.isData3DTexture?(Ut.setTexture3D(F,0),St=N.TEXTURE_3D):F.isDataArrayTexture||F.isCompressedArrayTexture?(Ut.setTexture2DArray(F,0),St=N.TEXTURE_2D_ARRAY):(Ut.setTexture2D(F,0),St=N.TEXTURE_2D),ht.activeTexture(N.TEXTURE0),ht.pixelStorei(N.UNPACK_FLIP_Y_WEBGL,F.flipY),ht.pixelStorei(N.UNPACK_PREMULTIPLY_ALPHA_WEBGL,F.premultiplyAlpha),ht.pixelStorei(N.UNPACK_ALIGNMENT,F.unpackAlignment);let we=ht.getParameter(N.UNPACK_ROW_LENGTH),Xt=ht.getParameter(N.UNPACK_IMAGE_HEIGHT),qn=ht.getParameter(N.UNPACK_SKIP_PIXELS),_e=ht.getParameter(N.UNPACK_SKIP_ROWS),_s=ht.getParameter(N.UNPACK_SKIP_IMAGES);ht.pixelStorei(N.UNPACK_ROW_LENGTH,jt.width),ht.pixelStorei(N.UNPACK_IMAGE_HEIGHT,jt.height),ht.pixelStorei(N.UNPACK_SKIP_PIXELS,Mt),ht.pixelStorei(N.UNPACK_SKIP_ROWS,Nt),ht.pixelStorei(N.UNPACK_SKIP_IMAGES,kt);let Fn=y.isDataArrayTexture||y.isData3DTexture,Jn=F.isDataArrayTexture||F.isData3DTexture;if(y.isDepthTexture){let Yt=Tt.get(y),Se=Tt.get(F),Qe=Tt.get(Yt.__renderTarget),se=Tt.get(Se.__renderTarget);ht.bindFramebuffer(N.READ_FRAMEBUFFER,Qe.__webglFramebuffer),ht.bindFramebuffer(N.DRAW_FRAMEBUFFER,se.__webglFramebuffer);for(let me=0;me<mt;me++)Fn&&(N.framebufferTextureLayer(N.READ_FRAMEBUFFER,N.COLOR_ATTACHMENT0,Tt.get(y).__webglTexture,P,kt+me),N.framebufferTextureLayer(N.DRAW_FRAMEBUFFER,N.COLOR_ATTACHMENT0,Tt.get(F).__webglTexture,ct,oe+me)),N.blitFramebuffer(Mt,Nt,Mt+gt,Nt+At,yt,Vt,yt+gt,Vt+At,N.DEPTH_BUFFER_BIT,N.NEAREST);ht.bindFramebuffer(N.READ_FRAMEBUFFER,null),ht.bindFramebuffer(N.DRAW_FRAMEBUFFER,null)}else if(P!==0||y.isRenderTargetTexture||Tt.has(y)){let Yt=Tt.get(y),Se=Tt.get(F);ht.bindFramebuffer(N.READ_FRAMEBUFFER,C),ht.bindFramebuffer(N.DRAW_FRAMEBUFFER,W);for(let Qe=0;Qe<mt;Qe++)Fn?N.framebufferTextureLayer(N.READ_FRAMEBUFFER,N.COLOR_ATTACHMENT0,Yt.__webglTexture,P,kt+Qe):N.framebufferTexture2D(N.READ_FRAMEBUFFER,N.COLOR_ATTACHMENT0,N.TEXTURE_2D,Yt.__webglTexture,P),Jn?N.framebufferTextureLayer(N.DRAW_FRAMEBUFFER,N.COLOR_ATTACHMENT0,Se.__webglTexture,ct,oe+Qe):N.framebufferTexture2D(N.DRAW_FRAMEBUFFER,N.COLOR_ATTACHMENT0,N.TEXTURE_2D,Se.__webglTexture,ct),P!==0?N.blitFramebuffer(Mt,Nt,Mt+gt,Nt+At,yt,Vt,yt+gt,Vt+At,N.COLOR_BUFFER_BIT,N.NEAREST):Jn?N.copyTexSubImage3D(St,ct,yt,Vt,oe+Qe,Mt,Nt,gt,At):N.copyTexSubImage2D(St,ct,yt,Vt,Mt,Nt,gt,At);ht.bindFramebuffer(N.READ_FRAMEBUFFER,null),ht.bindFramebuffer(N.DRAW_FRAMEBUFFER,null)}else Jn?y.isDataTexture||y.isData3DTexture?N.texSubImage3D(St,ct,yt,Vt,oe,gt,At,mt,Qt,Me,jt.data):F.isCompressedArrayTexture?N.compressedTexSubImage3D(St,ct,yt,Vt,oe,gt,At,mt,Qt,jt.data):N.texSubImage3D(St,ct,yt,Vt,oe,gt,At,mt,Qt,Me,jt):y.isDataTexture?N.texSubImage2D(N.TEXTURE_2D,ct,yt,Vt,gt,At,Qt,Me,jt.data):y.isCompressedTexture?N.compressedTexSubImage2D(N.TEXTURE_2D,ct,yt,Vt,jt.width,jt.height,Qt,jt.data):N.texSubImage2D(N.TEXTURE_2D,ct,yt,Vt,gt,At,Qt,Me,jt);ht.pixelStorei(N.UNPACK_ROW_LENGTH,we),ht.pixelStorei(N.UNPACK_IMAGE_HEIGHT,Xt),ht.pixelStorei(N.UNPACK_SKIP_PIXELS,qn),ht.pixelStorei(N.UNPACK_SKIP_ROWS,_e),ht.pixelStorei(N.UNPACK_SKIP_IMAGES,_s),ct===0&&F.generateMipmaps===!0&&F.mipmapsAutoUpdate===!0&&N.generateMipmap(St),ht.unbindTexture()},this.initRenderTarget=function(y){Tt.get(y).__webglFramebuffer===void 0&&Ut.setupRenderTarget(y)},this.initTexture=function(y){y.isCubeTexture?Ut.setTextureCube(y,0):y.isData3DTexture?Ut.setTexture3D(y,0):y.isDataArrayTexture||y.isCompressedArrayTexture?Ut.setTexture2DArray(y,0):Ut.setTexture2D(y,0),ht.unbindTexture()},this.resetState=function(){K=0,z=0,et=null,ht.reset(),rt.reset()},typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}get coordinateSystem(){return Xe}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(t){this._outputColorSpace=t;let e=this.getContext();e.drawingBufferColorSpace=zt._getDrawingBufferColorSpace(t),e.unpackColorSpace=zt._getUnpackColorSpace()}};var Vl={t0:175.568,dur:27.042,bars:[0,2.452,4.907,7.366,9.825,12.284,14.743,17.202,19.661,22.12,24.579,27.042],wfRate:120,lvRate:60,rdRate:10,swap:[14.743,19.661],echo:22.12,handover:24.579,overlap:4.907,bpmA:100,bpmB:95.21,meetBpm:97.602,alignMs:-8.005,truePeak:-3.1,spreadLu:1.41,specRate:30,specBands:96};var zl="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fHZydGxwZWRVU0Y7hYaHiKWnqKm+v8CztKmqq7WwsbPU1fTz3LeqlGtNRkpEcXY+gmpOeJc9KzBGPEJhWEI7TUVRMkRCTzdAW05TX1xMYmNWZmFlb29zdnNzfoCFioKMgoiBe3d4dnFkYVxKm5ydnoSFhoesra7Awbu8vaCJipOrrOT82m9Hb1FMSSwybGFJbFRCa4U9RhhJHTliTzhDNUdFTj1LRk5ZXlVNV19cW2RfZmFzc257hn+GfH2JiJKPi4+Ki399fXNtYk9EgoOFhp6foKGUlZaJipqbnImWl3dwcej83HB1ZWtXRz0bYV9QWEE5eYk+PSo9JDRwXihKHzw5O1FHTUxBNkZSUVVYTFheZVhkaW9zbm5+gH+Dg4F5g4KDeHdzb2RaU0tCh4iJipaXmZqcnZ6foIeIiXiXmLLU1eXc68eSOThRSBM9ZWFaYz48e4dASCxDGCliTywyHzRFS0ZJT05GSVBNXVdYXl5jdG1ybnyFdXx9h4iGioeIiIiDe4VycmpeWlBJjI2Oj56foKGpqqyfoKChooRxcp+2t+z34raXZzRuY3J5WVd/cGxeiIlfbUVyZFeNdmBzPliMbn9zfH9xhIdsc2pjam54cXiBd2F7jI12goeHf4KBhYV3doB2bmxmY1xQp6ipqoGCg4Sur7CfoKKjpLivsJa5uvb/46aVbW9olZyLZlmej1VUhXqAXlRsWoCWbXSEcouynpeBlZ2MiIx3k4RzeHuEfoSMgoOUl5uKjJyYj42VjpCJg42HgX52dWllmZqbnL/AwcLLzM3Cw6epqpipqrGlpvT8xUWZYVFid1NLQVetkHhFjH9hVkNHWF2GXWR9cHl7jX9+kol9d2ZxdnJzcXVwdnt6bnd/bHt/e3h8fYGBgH2DeHlucGJhWk5CpaanqKipqqu5urvX2L6/wIF/gIjQ0fr1tn6YhmEmeVpeZHKsjm5XhmljWx5XXFp+c2Z7gIZcd2h4b3pwa2ZudHFRcHRscYB6cHp6hHiJhISEjYmEiZF9hHt5c2xiWVNEQ0RFRo+QkZKztLXR0r/AwZWam7PP0PXqxKGThDJVgGhsP1tsjHJYnFhSTy1TWmhwd1xjd3VmdGhXcXdZW2hVa2ZRYmRscXN6eXB8dYJ/g4+FiYqJjIZ9hYB/dHZmZVZLe3x9fp2eoKG6u7y+v7Cxsqmys9Dy8+7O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";var Oi=Vl,Rp=i=>Uint8Array.from(atob(i),t=>t.charCodeAt(0)),Bo=Oi;var Oo=Rp(zl);var Gi=Oi.dur;var Wl=(()=>{let i=[];for(let t=0;t+1<Oi.bars.length;t++)for(let e=0;e<4;e++)i.push(Oi.bars[t]+(Oi.bars[t+1]-Oi.bars[t])*e/4);return i})();var Hl=new URLSearchParams(location.search),xn=(i,t,e)=>i+(t-i)*e,vs=(i,t=0,e=1)=>Math.min(e,Math.max(t,i)),Ip=i=>(i=vs(i),i*i*i*(i*(6*i-15)+10));function Xl(i=256,t=24){let e=i*i,n=new Uint8Array(e*4),s=7,r=()=>(s=s*16807%2147483647)/2147483647,a=new Float32Array(e),o=new Float32Array(e),A=new Float32Array(e);for(let g=0;g<e;g++)a[g]=r(),o[g]=r(),A[g]=r();let l=g=>{let v=new Float32Array(e);for(let d=0;d<i;d++){let u=0;for(let S=0;S<t;S++)u+=g[d*i+S];for(let S=0;S<i;S++)v[d*i+S]=u/t,u+=g[d*i+(S+t)%i]-g[d*i+S]}return v},h=l(a),p=l(o),c=g=>vs(.5+(g-.5)*Math.sqrt(t)*1.7);for(let g=0;g<e;g++)n[g*4]=c(h[g])*255,n[g*4+1]=c(p[g])*255,n[g*4+2]=A[g]*255,n[g*4+3]=255;let f=new zn(n,i,i,Ge);return f.wrapS=f.wrapT=Gn,f.magFilter=le,f.minFilter=sn,f.generateMipmaps=!0,f.anisotropy=4,f.needsUpdate=!0,f}function Zl(i,t,e=0){let n=new ei;n.background=new Ot(e);for(let a of t){let o=new Ue(new Rn(a.w,a.h),new wi({color:new Ot(a.c??16777215).multiplyScalar(a.i),side:Ke}));o.position.set(...a.at),o.lookAt(0,0,0),n.add(o)}let s=new Pi(i),r=s.fromScene(n,0,.1,100);return s.dispose(),r.texture}var Cp="in vec2 position;out vec2 vU;void main(){vU=position*.5+.5;gl_Position=vec4(position,0.,1.);}",Up=`precision highp float;in vec2 vU;out vec4 o;uniform sampler2D tC,tD;uniform vec4 uF;uniform vec2 uP;uniform float uV;
const int N=12;
float lin(float d){float z=d*2.-1.;return 2.*uF.x*uF.y/(uF.y+uF.x-z*(uF.y-uF.x));}
void main(){float z=lin(texture(tD,vU).r);float c=(z-uF.z)/uF.w;c=clamp(c,-1.,1.)*uP.x;float a=abs(c);vec3 col=texture(tC,vU).rgb;
if(a>.0012){vec3 s=col;float w=1.;for(int i=1;i<=N;i++){float t=float(i)*2.39996;float r=sqrt(float(i)/float(N))*a;vec2 d=vec2(cos(t),sin(t))*r*vec2(uP.y,1.);s+=texture(tC,vU+d).rgb;w+=1.;}col=s/w;}
vec2 q=vU-.5;col*=1.-uV*dot(q,q)*1.6;float g=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));col+=(g-.5)/170.;o=vec4(col,1.);}`;function ql(i,t={}){let e=document.getElementById("gl"),n=t.dof&&!Hl.has("nodof"),s=new ca({canvas:e,antialias:!n,alpha:!1,stencil:!1,powerPreference:"high-performance"});s.toneMapping=t.tone??os,s.toneMappingExposure=t.exposure??1,s.setClearColor(723724,1),s.info.autoReset=!1;let r=new ei,a=new Ie(30,1,t.near??1,t.far??400),o={t:0,abs:0,dt:1/60,scroll:0,px:0,py:0,aspect:1,portrait:!0},A=null,l=null,h=null,p=null;if(n){A=new Ce(4,4,{type:ve,samples:4,depthTexture:new nn(4,4,Oe),colorSpace:Re}),A.texture.internalFormat="RGBA8",A.isXRRenderTarget=!0,A.texture.minFilter=A.texture.magFilter=le,l=new Ii({glslVersion:ps,vertexShader:Cp,fragmentShader:Up,depthTest:!1,depthWrite:!1,uniforms:{tC:{value:A.texture},tD:{value:A.depthTexture},uF:{value:new te(1,100,10,10)},uP:{value:new Ht(.01,1)},uV:{value:t.vignette??.5}}});let R=new un;R.setAttribute("position",new Ze(new Float32Array([-1,-1,3,-1,-1,3]),2)),h=new ei,R.boundingSphere=new hn(new G,1e3);let U=new Ue(R,l);U.frustumCulled=!1,h.add(U),p=new ii}let c=0;function f(R){let U=innerWidth,B=Math.max(innerHeight,document.documentElement.clientHeight);if(!R&&U===c)return;c=U;let V=e.clientHeight||B,C=U<900?16e5:26e5,W=Math.min(devicePixelRatio||1,2,Math.sqrt(C/(U*V)));s.setPixelRatio(W),s.setSize(U,V,!1),a.aspect=U/V,a.updateProjectionMatrix(),o.aspect=a.aspect,o.portrait=a.aspect<1,A&&A.setSize(Math.round(U*W),Math.round(V*W)),v()}let g=[];function v(){g=[...document.querySelectorAll("[data-screen]")].map((R,U)=>R.offsetTop+(U===0?0:R.offsetHeight-innerHeight)*.5)}let d=()=>{let R=scrollY,U=0;for(;U<g.length-2&&R>g[U+1];)U++;let B=g[U],V=g[U+1]??B+1;return U+vs((R-B)/(V-B))},u={x:0,y:0};addEventListener("pointermove",R=>{u.x=R.clientX/innerWidth*2-1,u.y=R.clientY/innerHeight*2-1},{passive:!0}),addEventListener("touchmove",R=>{let U=R.touches[0];U&&(u.x=U.clientX/innerWidth*2-1,u.y=U.clientY/innerHeight*2-1)},{passive:!0});let S=matchMedia("(prefers-reduced-motion:reduce)").matches,I=[],b=[],T=0,E=!0,m=null;function _(){let R=performance.now();if(s.info.reset(),m(o),n){let U=o.focus??[10,10,.006];l.uniforms.uF.value.set(a.near,a.far,U[0],U[1]),l.uniforms.uP.value.set(U[2],1/a.aspect),s.setRenderTarget(A),s.clear(),s.render(r,a),s.setRenderTarget(null),o.calls=s.info.render.calls,o.tris=s.info.render.triangles,s.render(h,p)}else s.render(r,a),o.calls=s.info.render.calls,o.tris=s.info.render.triangles;b.push(performance.now()-R),I.length>2e4&&(I.length=0,b.length=0)}function O(R){if(!E)return;requestAnimationFrame(O);let U=T?Math.min(.1,(R-T)/1e3):1/60;T&&I.push(R-T),T=R,o.dt=U,S||(o.abs+=U,o.t=o.abs%Gi),o.scroll=d();let B=1-Math.exp(-U*6);o.px+=(u.x-o.px)*B,o.py+=(u.y-o.py)*B,_()}document.addEventListener("visibilitychange",()=>{T=0}),(async()=>(await document.fonts.load('500 40px "Host Grotesk"').catch(()=>{}),m=await i({renderer:s,scene:r,camera:a,state:o}),f(!0),addEventListener("resize",()=>f(!1)),Hl.has("capture")?(E=!1,document.documentElement.style.scrollBehavior="auto",window.__seek=(R,U)=>(U!=null&&scrollTo(0,U),o.dt=1/60,o.abs=R,o.t=R%Gi,o.scroll=d(),_(),s.getContext().finish(),{calls:o.calls,tris:o.tris}),window.__measure=()=>(v(),g),window.__seek(0,0),window.__ready=!0):(requestAnimationFrame(O),window.__ready=!0),window.__tops=()=>(v(),g),window.__stats=()=>{let R=[...I].sort((V,C)=>V-C),U=[...b].sort((V,C)=>V-C),B=(V,C)=>+(V[Math.floor(V.length*C)]??0).toFixed(1);return{frames:R.length,rafHz:R.length?Math.round(1e3/B(R,.5)):0,p50:B(R,.5),p95:B(R,.95),p99:B(R,.99),worst:+(R[R.length-1]??0).toFixed(1),over25pct:+(100*R.filter(V=>V>25).length/(R.length||1)).toFixed(2),jsP50:B(U,.5),jsP95:B(U,.95),calls:o.calls,tris:o.tris,dpr:s.getPixelRatio(),passes:n?2:1,canvas:[e.width,e.height]}},window.__reset=()=>{I.length=0,b.length=0}))()}var da=new G,Yl=new G;function Jl(i){return(t,e,n=.4)=>{let s=e.portrait?i.phone:i.wide,r=Math.min(s.length-2,Math.floor(e.scroll)),a=Ip((e.scroll-r-.12)/.76),o=s[r],A=s[r+1];da.set(xn(o.p[0],A.p[0],a),xn(o.p[1],A.p[1],a),xn(o.p[2],A.p[2],a)),Yl.set(xn(o.t[0],A.t[0],a),xn(o.t[1],A.t[1],a),xn(o.t[2],A.t[2],a)),da.x+=e.px*n+Math.sin(e.abs*.21)*n*.5,da.y-=e.py*n*.5-Math.sin(e.abs*.17)*n*.25,t.position.copy(da),t.lookAt(Yl);let l=xn(o.fov,A.fov,a);l!==t.fov&&(t.fov=l,t.updateProjectionMatrix()),o.focus&&(e.focus=[xn(o.focus[0],A.focus[0],a),xn(o.focus[1],A.focus[1],a),xn(o.focus[2],A.focus[2],a)])}}var fa=36,Kl=88,Ql=250,Go=44,ko=-150,pa=22,Vo=-26;function Fp(){let i=Bo.specBands,t=Oo.length/i|0,e=new Uint8Array(t*i*2),n=new Uint8Array(t);Wl.forEach((r,a)=>{let o=Math.round(r*Bo.specRate),A=a%16===0?255:a%4===0?150:70;o<t&&(n[o]=A)});for(let r=0;r<t*i;r++)e[r*2]=Oo[r],e[r*2+1]=n[r/i|0];let s=new zn(e,i,t,pn,ve);return s.magFilter=s.minFilter=le,s.wrapT=Gn,s.wrapS=Ye,s.needsUpdate=!0,s}ql(async({renderer:i,scene:t,camera:e,state:n})=>{t.environment=Zl(i,[{at:[-46,18,-18],w:12,h:70,i:16},{at:[46,10,26],w:7,h:60,i:4,c:14673663},{at:[0,60,-40],w:70,h:26,i:3.2}]);let s=Fp(),r=Xl(256,30),a={value:0},o={value:0},A=new Rn(fa*2,Go-ko,Kl*2,Ql);A.rotateX(-Math.PI/2),A.translate(0,0,(Go+ko)/2),A.boundingSphere=new hn(new G(0,0,-50),300);let l=new ss({color:5592411,metalness:.55,roughness:.36,dithering:!0});l.onBeforeCompile=c=>{Object.assign(c.uniforms,{tS:{value:s},uT:a,tGrain:{value:r}}),c.vertexShader=c.vertexShader.replace("#include <common>",`#include <common>
uniform sampler2D tS;uniform float uT;varying vec3 vW;varying float vH;varying float vTc;
float hAt(float x,float z){float b=abs(x)/${fa.toFixed(1)};float tc=(uT+(${Vo.toFixed(1)}-z)/${pa.toFixed(1)})/${Gi.toFixed(3)};float v=texture2D(tS,vec2(pow(b,1.35),tc)).r;v=max(v-.3,0.)/.7;float edge=1.-smoothstep(.72,1.,b);return (v*v*(3.-2.*v))*9.5*mix(.3,1.,1.-b)*edge;}`).replace("#include <beginnormal_vertex>",`float e_=${(fa/Kl).toFixed(3)};float hx1=hAt(position.x+e_,position.z),hx0=hAt(position.x-e_,position.z),hz1=hAt(position.x,position.z+.65),hz0=hAt(position.x,position.z-.65);vec3 objectNormal=normalize(vec3(-(hx1-hx0)/(2.*e_),1.,-(hz1-hz0)/1.3));`).replace("#include <begin_vertex>",`float h_=hAt(position.x,position.z);vec3 transformed=position;transformed.y=h_;vH=h_;vW=transformed;vTc=(uT+(${Vo.toFixed(1)}-position.z)/${pa.toFixed(1)})/${Gi.toFixed(3)};`),c.fragmentShader=c.fragmentShader.replace("#include <common>",`#include <common>
uniform sampler2D tS,tGrain;varying vec3 vW;varying float vH;varying float vTc;float sA;`).replace("#include <roughnessmap_fragment>","vec4 gr=texture2D(tGrain,vW.zx*vec2(.012,.32));float roughnessFactor=roughness+(gr.g-.5)*.12;").replace("#include <normal_fragment_maps>","normal=normalize(normal+(viewMatrix*vec4((gr.r-.5)*.05,0.,0.,0.)).xyz);").replace("#include <emissivemap_fragment>",`
float beat=texture2D(tS,vec2(.5,vTc)).g;float zw=vW.z-(${Vo.toFixed(1)});
float past=zw>0.?exp(-zw*.11):0.;float slit=exp(-zw*zw*2.4);
float rb=abs(vW.x)/${fa.toFixed(1)};
vec3 band=rb<.2?vec3(.1,.34,1.):rb<.5?mix(vec3(.1,.34,1.),vec3(1.,.52,.14),(rb-.2)/.3):mix(vec3(1.,.52,.14),vec3(1.,.97,.92),clamp((rb-.5)/.25,0.,1.));
float top=smoothstep(.2,8.,vH);
totalEmissiveRadiance=band*(past*top*top*.9+slit*(.3+5.*top));
totalEmissiveRadiance+=vec3(.9,.92,1.)*beat*beat*.7*(1.-smoothstep(.0,1.,vH))*(1.-smoothstep(.6,1.,rb));`).replace("#include <fog_fragment>","float fogD=length(vViewPosition);float f_=1.-exp(-pow(fogD*.0085,2.4));gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.0034),clamp(f_,0.,1.));")};let h=new Ue(A,l);t.add(h);let p=Jl({phone:[{p:[13,60,66],t:[1,0,-34],fov:42,focus:[88,70,.004]},{p:[31,16,8],t:[0,2,-34],fov:46,focus:[50,34,.006]},{p:[0,118,-28],t:[0,0,-30],fov:34,focus:[118,120,6e-4]},{p:[-34,34,66],t:[8,2,-60],fov:34,focus:[100,70,.002]}],wide:[{p:[-34,28,56],t:[8,4,-40],fov:34,focus:[80,60,.003]},{p:[48,10,-4],t:[0,6,-30],fov:30,focus:[52,28,.005]},{p:[0,92,-26],t:[0,0,-27],fov:40,focus:[92,80,5e-4]},{p:[58,30,54],t:[-8,2,-60],fov:30,focus:[110,80,.002]}]});return c=>{let f=(Go-ko)/Ql/pa,g=Math.floor(c.t/f),v=c.t/f-g;a.value=g*f,h.position.z=v*f*pa,p(e,c,c.portrait?1.6:2.6),t.environmentRotation.y=c.px*.2}},{dof:!0,near:2,far:700,exposure:1.05,vignette:.7});
/*! Bundled license information:

three/build/three.core.js:
three/build/three.module.js:
  (**
   * @license
   * Copyright 2010-2026 Three.js Authors
   * SPDX-License-Identifier: MIT
   *)
*/
