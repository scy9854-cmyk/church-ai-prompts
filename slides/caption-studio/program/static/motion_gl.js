/* 배경 모션 그리기(WebGL). 모든 움직임은 위상 uPhase(0~2π)의 함수라서 처음과 끝이 이어지는 반복 영상이 된다.
   스타일은 자막 스튜디오가 새로 만든 것. 잡음 함수는 webgl-noise(MIT, Ashima Arts). */
const MOTION_STYLES = [
  { id: 1, name: "잔잔한 안개", sub: "겹겹이 흐르는 부드러운 안개" },
  { id: 2, name: "빛내림", sub: "위에서 내려오는 빛줄기와 먼지" },
  { id: 3, name: "빛망울", sub: "천천히 떠다니는 둥근 빛" },
  { id: 4, name: "오로라 리본", sub: "하늘에 흔들리는 빛의 커튼" },
  { id: 5, name: "물빛 일렁임", sub: "물 밑에 비치는 빛 무늬" },
  { id: 6, name: "밤하늘 은하", sub: "반짝이는 별과 은하수 구름" },
  { id: 7, name: "흐르는 빛결", sub: "비단처럼 휘감기는 결" },
  { id: 8, name: "빛의 물결선", sub: "가는 빛줄이 겹쳐 흐름" },
  { id: 9, name: "떠오르는 빛가루", sub: "아래에서 올라가는 작은 빛" },
];
const MOTION_PALETTES = [
  { id: "dawn", name: "새벽 청보라", c: ["#0b0a24", "#3b3486", "#c9b8ff"] },
  { id: "gold", name: "따뜻한 금빛", c: ["#140b05", "#7a4a16", "#ffd88a"] },
  { id: "sage", name: "세이지 숲", c: ["#07120d", "#2f5a46", "#cfe8c8"] },
  { id: "terra", name: "테라코타", c: ["#170805", "#8a3b22", "#ffc7a3"] },
  { id: "sea", name: "깊은 바다", c: ["#020d18", "#0f4c75", "#9fe3ff"] },
  { id: "rose", name: "장밋빛", c: ["#160611", "#7d2a5a", "#ffc2dc"] },
  { id: "silver", name: "은빛", c: ["#08090b", "#40454f", "#e9edf3"] },
];

const MOTION_FS = `
precision highp float;
varying vec2 vUv;
uniform vec2 uRes; uniform float uPhase, uMult, uBright, uSeed, uGrain;
uniform int uStyle, uDark;
uniform vec3 uC1, uC2, uC3;
#define TAU 6.28318530718
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}
vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}
vec4 permute(vec4 x){return mod289(((x*34.)+1.)*x);}
vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-0.85373472095314*r;}
float snoise(vec3 v){
  const vec2 C=vec2(1./6.,1./3.); const vec4 D=vec4(0.,.5,1.,2.);
  vec3 i=floor(v+dot(v,C.yyy)); vec3 x0=v-i+dot(i,C.xxx);
  vec3 g=step(x0.yzx,x0.xyz); vec3 l=1.-g; vec3 i1=min(g.xyz,l.zxy); vec3 i2=max(g.xyz,l.zxy);
  vec3 x1=x0-i1+C.xxx; vec3 x2=x0-i2+C.yyy; vec3 x3=x0-D.yyy;
  i=mod289(i);
  vec4 p=permute(permute(permute(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
  float n_=.142857142857; vec3 ns=n_*D.wyz-D.xzx;
  vec4 j=p-49.*floor(p*ns.z*ns.z); vec4 x_=floor(j*ns.z); vec4 y_=floor(j-7.*x_);
  vec4 x=x_*ns.x+ns.yyyy; vec4 y=y_*ns.x+ns.yyyy; vec4 h=1.-abs(x)-abs(y);
  vec4 b0=vec4(x.xy,y.xy); vec4 b1=vec4(x.zw,y.zw);
  vec4 s0=floor(b0)*2.+1.; vec4 s1=floor(b1)*2.+1.; vec4 sh=-step(h,vec4(0.));
  vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy; vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
  vec3 p0=vec3(a0.xy,h.x); vec3 p1=vec3(a0.zw,h.y); vec3 p2=vec3(a1.xy,h.z); vec3 p3=vec3(a1.zw,h.w);
  vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));
  p0*=norm.x; p1*=norm.y; p2*=norm.z; p3*=norm.w;
  vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.); m=m*m;
  return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));
}
float hash(float n){return fract(sin(n)*43758.5453123);}
float hash12(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z);}
// 반복 잡음: 위상이 한 바퀴 돌면 잡음 공간에서 원을 한 바퀴 돌아 제자리로
float ln(vec2 p, float z, float r, float k){ float a=uPhase*k*uMult; return snoise(vec3(p.x+r*cos(a), p.y, z+r*sin(a))); }
float fbm(vec2 p, float r, float k){
  float s=0., a=.5;
  for(int i=0;i<5;i++){ s+=a*ln(p, float(i)*3.7+uSeed, r, k); p=p*2.03+vec2(1.7,9.2); a*=.5; }
  return s;
}
vec3 pal(float t){ t=clamp(t,0.,1.); return t<.5 ? mix(uC1,uC2,t*2.) : mix(uC2,uC3,(t-.5)*2.); }
float wave(float k, float off){ return sin(uPhase*k*uMult+off); }

vec3 mist(vec2 p, vec2 uv){
  float n=fbm(p*1.3, .55, 1.)*.5+.5, n2=fbm(p*2.7+vec2(5.,2.), .8, 1.)*.5+.5;
  float band=smoothstep(.95,.05,abs(p.y+.08));
  return pal(.12+.18*(1.-uv.y)+.45*n*band+.18*n2*band);
}
vec3 rays(vec2 p, vec2 uv){
  vec2 d=p-vec2(.12*wave(1.,0.)*.4, .72); float ang=atan(d.x,-d.y), dist=length(d);
  float a=uPhase*uMult;
  float r1=snoise(vec3(ang*5.,uSeed,0.)+vec3(0.,.7*cos(a),.7*sin(a)))*.5+.5;
  float r2=snoise(vec3(ang*13.,uSeed+4.,0.)+vec3(0.,.9*cos(a+1.),.9*sin(a+1.)))*.5+.5;
  float r=pow(r1*.6+r2*.4,2.6)*smoothstep(1.25,.15,abs(ang))*smoothstep(1.7,.1,dist);
  float haze=fbm(p*1.1,.45,1.)*.5+.5;
  float dust=0.;
  for(int i=0;i<40;i++){ float fi=float(i)+uSeed*13.; vec2 c=vec2((hash(fi)-.5)*1.7, fract(hash(fi*1.3)-uPhase/TAU*(1.+floor(hash(fi*2.1)*2.))*uMult)*1.2-.6);
    c.x+=.02*sin(uPhase*uMult+fi); float s=mix(.0015,.004,hash(fi*3.)); dust+=smoothstep(s,0.,length(p-c))*(.5+.5*sin(uPhase*uMult*2.+fi)); }
  return pal(.1+.22*haze+.6*r+.38*exp(-dist*2.3))+uC3*dust*.6*smoothstep(1.4,.2,dist);
}
vec3 bokeh(vec2 p, vec2 uv, float asp){
  vec3 col=pal(.06+.22*(fbm(p*.7,.4,1.)*.5+.5));
  for(int i=0;i<34;i++){
    float fi=float(i)+uSeed*7.; vec2 c=(vec2(hash(fi),hash(fi+19.19))-.5)*vec2(asp*1.15,1.15);
    float k=1.+mod(float(i),2.); c+=.07*vec2(cos(uPhase*k*uMult+hash(fi*5.)*TAU), sin(uPhase*k*uMult+hash(fi*6.)*TAU));
    float r=mix(.035,.12,hash(fi*7.1)); float d=length(p-c);
    float disk=smoothstep(r,r*.8,d), ring=smoothstep(r*.08,0.,abs(d-r*.92));
    float tw=.6+.4*sin(uPhase*uMult+fi*2.3);
    col+=pal(.55+.45*hash(fi*1.7))*(disk*.16+ring*.1)*tw*mix(.4,1.,hash(fi*3.3));
  }
  return col;
}
vec3 aurora(vec2 p, vec2 uv){
  vec3 col=mix(uC1*.9,mix(uC1,uC2,.25),uv.y);
  for(int j=0;j<3;j++){
    float fj=float(j), a=uPhase*uMult+fj*2.1;
    float yc=-.12+fj*.11+.16*snoise(vec3(p.x*.75+fj*3.+uSeed,.45*cos(a),.45*sin(a)));
    float d=p.y-yc;
    float curtain=exp(-max(d,0.)*(4.+fj*2.))*exp(-max(-d,0.)*14.);
    float streak=.55+.45*snoise(vec3(p.x*16.+fj*7.,fj+uSeed,0.)+vec3(0.,.6*cos(a),.6*sin(a)));
    col+=pal(.5+.22*fj)*curtain*streak*.75;
  }
  float st=step(.996,hash12(floor(p*220.)))*(.5+.5*wave(2.,hash12(floor(p*220.))*TAU));
  return col+uC3*st*.5*smoothstep(-.1,.4,p.y);
}
vec3 caustic(vec2 p, vec2 uv){
  float c=0.;
  for(int i=0;i<2;i++){ float fi=float(i); float n=abs(ln(p*(1.5+fi*1.1)+fi*4., uSeed+fi*9., .7, 1.)); c+=pow(1.-n,10.)*(1.-fi*.4); }
  float depth=fbm(p*.8,.5,1.)*.5+.5;
  return pal(.1+.28*uv.y+.18*depth)+uC3*c*.22*(.3+.7*uv.y);
}
vec3 stars(vec2 p, vec2 uv){
  float neb=fbm(vec2(p.x*.9+p.y*.6, p.y*1.6-p.x*.4)*1.2, .35, 1.)*.5+.5;
  float band=exp(-pow((p.y-p.x*.35)*2.6,2.));
  vec3 col=pal(.05+.12*uv.y+.55*neb*band+.08*neb);
  for(int L=0;L<2;L++){
    float sc=70.+float(L)*90.; vec2 g=p*sc, id=floor(g); float h=hash12(id+uSeed);
    if(h>.975){ vec2 c=id+.5+(vec2(hash12(id+3.),hash12(id+7.))-.5)*.6; float d=length(g-c);
      float tw=.55+.45*sin(uPhase*uMult*(1.+floor(h*100.)-floor(h*100./3.)*3.)+h*TAU);
      col+=mix(uC3,vec3(1.),.5)*(smoothstep(.22-.07*float(L),0.,d)*1.4+exp(-d*7.)*.25)*tw*(1.-float(L)*.3); }
  }
  return col;
}
vec3 silk(vec2 p, vec2 uv){
  vec2 pp=p*.5;
  vec2 q=vec2(fbm(pp,.35,1.), fbm(pp+vec2(5.2,1.3),.35,1.));
  vec2 r=vec2(fbm(pp+1.4*q+vec2(1.7,9.2),.4,1.), fbm(pp+1.4*q+vec2(8.3,2.8),.4,1.));
  float f=fbm(pp+1.4*r,.3,1.);
  float t=clamp(.4+.42*f+.16*length(q),0.,1.);
  return pal(.12+t*.7)+uC3*pow(clamp(r.x+.15,0.,1.),3.)*.18;
}
vec3 lines(vec2 p, vec2 uv){
  vec3 col=pal(.05+.15*uv.y);
  for(int i=0;i<14;i++){
    float fi=float(i), a=uPhase*uMult+fi*.35;
    float y=-.42+fi*.065+.1*snoise(vec3(p.x*1.1+fi*.27+uSeed,.5*cos(a),.5*sin(a)));
    float d=abs(p.y-y);
    col+=pal(.4+.6*fi/13.)*(smoothstep(.0035,0.,d)*.55+exp(-d*55.)*.22)*(.5+.5*sin(p.x*2.+a));
  }
  return col;
}
vec3 embers(vec2 p, vec2 uv, float asp){
  vec3 col=pal(.05+.2*(1.-uv.y)*.6+.18*(fbm(p*.8,.4,1.)*.5+.5))+uC2*.35*exp(-pow((p.y+.55)*2.2,2.));
  for(int i=0;i<70;i++){
    float fi=float(i)+uSeed*11.; float k=1.+floor(hash(fi*2.1)*2.);
    float y=fract(hash(fi*1.3)+uPhase/TAU*k*uMult)*1.25-.62;
    vec2 c=vec2((hash(fi)-.5)*asp+.03*sin(uPhase*uMult*k+fi), y);
    float s=mix(.002,.007,hash(fi*3.)), d=length(p-c);
    float fade=smoothstep(.6,.1,y)*smoothstep(-.62,-.45,y);
    col+=pal(.75+.25*hash(fi*5.))*(smoothstep(s,0.,d)+exp(-d/s*.6)*.25)*fade*.9;
  }
  return col;
}
void main(){
  vec2 uv=vUv; float asp=uRes.x/uRes.y; vec2 p=(uv-.5)*vec2(asp,1.);
  vec3 col;
  if(uStyle==1) col=mist(p,uv); else if(uStyle==2) col=rays(p,uv); else if(uStyle==3) col=bokeh(p,uv,asp);
  else if(uStyle==4) col=aurora(p,uv); else if(uStyle==5) col=caustic(p,uv); else if(uStyle==6) col=stars(p,uv);
  else if(uStyle==7) col=silk(p,uv); else if(uStyle==8) col=lines(p,uv); else col=embers(p,uv,asp);
  if(uDark==1) col*=1.-.5*exp(-pow((uv.y-.5)/.2,2.));          // 가운데 2줄 글자 자리
  if(uDark==2) col*=1.-.55*smoothstep(.45,.0,uv.y);             // 아래 2줄 글자 자리
  col*=.82+.18*smoothstep(1.25,.25,length(p*vec2(.8,1.)));
  col*=uBright;
  col+=(hash12(uv*uRes+fract(uPhase*7.)*97.)-.5)*.03*uGrain;
  gl_FragColor=vec4(clamp(col,0.,1.),1.);
}`;

function hexRgb(h) { h = h.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255); }

class MotionRenderer {
  constructor(canvas, keep = false) {
    this.c = canvas;
    const gl = canvas.getContext("webgl", { preserveDrawingBuffer: keep, antialias: false, alpha: false });
    if (!gl) throw new Error("이 브라우저는 WebGL을 쓸 수 없어요");
    this.gl = gl;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, "attribute vec2 a;varying vec2 vUv;void main(){vUv=a*.5+.5;gl_Position=vec4(a,0.,1.);}"));
    gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, MOTION_FS));
    gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
    gl.useProgram(pr);
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "a"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    this.u = {};
    for (const n of ["uRes", "uPhase", "uMult", "uBright", "uSeed", "uGrain", "uStyle", "uDark", "uC1", "uC2", "uC3"]) this.u[n] = gl.getUniformLocation(pr, n);
  }
  draw(phase, o) {
    const gl = this.gl, u = this.u;
    gl.viewport(0, 0, this.c.width, this.c.height);
    gl.uniform2f(u.uRes, this.c.width, this.c.height);
    gl.uniform1f(u.uPhase, phase); gl.uniform1f(u.uMult, o.mult || 1); gl.uniform1f(u.uBright, o.bright ?? 1);
    gl.uniform1f(u.uSeed, o.seed || 0); gl.uniform1f(u.uGrain, o.grain ? 1 : 0);
    gl.uniform1i(u.uStyle, o.style || 1); gl.uniform1i(u.uDark, o.dark || 0);
    const [a, b, c] = o.colors.map(hexRgb);
    gl.uniform3fv(u.uC1, a); gl.uniform3fv(u.uC2, b); gl.uniform3fv(u.uC3, c);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
