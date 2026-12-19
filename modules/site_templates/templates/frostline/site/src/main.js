import * as THREE from 'three';
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({canvas, antialias:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
const scene = new THREE.Scene();
const sky = new THREE.Color('#9aa4ad');
scene.background = sky; scene.fog = new THREE.FogExp2(sky, 0.018);
const cam = new THREE.PerspectiveCamera(50, 1, .1, 400);
scene.add(new THREE.HemisphereLight('#dfe9f2','#55606b',1.1));
const sun = new THREE.DirectionalLight('#ffffff',1.2); sun.position.set(6,10,8); scene.add(sun);

// noise helper
const h=(x,y,z)=>{const s=Math.sin(x*127.1+y*311.7+z*74.7)*43758.5453;return s-Math.floor(s)};

// ---- Scene 1: igloo from chipped blocks (instanced) ----
const blocks=[]; // {home:Vector3, rot:Euler, s}
const R=3;
function ring(y,radius,n,tilt,scale){for(let i=0;i<n;i++){const a=i/n*Math.PI*2;
  if(y<1.3 && Math.abs(Math.atan2(Math.sin(a-Math.PI/2),Math.cos(a-Math.PI/2)))<.38) continue; // doorway
  blocks.push({p:new THREE.Vector3(Math.cos(a)*radius,y,Math.sin(a)*radius),a,tilt,scale,fixed:y<0.6})}}
ring(.45,R,12,0,1);ring(1.25,R,12,0,1);
[[2.0,2.8,.2],[2.7,2.2,.45],[3.3,1.55,.7],[3.8,.8,.95]].forEach(([y,r,t])=>ring(y,r,Math.max(5,Math.round(r*3.4)),t,1-t*.35));
blocks.push({p:new THREE.Vector3(0,4.15,0),a:0,tilt:0,scale:.5,fixed:false});
const bg=new THREE.BoxGeometry(1.2,.8,1,3,3,3);
const pos=bg.attributes.position;
for(let i=0;i<pos.count;i++){const x=pos.getX(i),y=pos.getY(i),z=pos.getZ(i);const n=(h(x*3,y*3,z*3)-.5)*.14;
  const l=Math.hypot(x,y,z)||1;pos.setXYZ(i,x+x/l*n,y+y/l*n,z+z/l*n)}
bg.computeVertexNormals();
const bm=new THREE.MeshStandardMaterial({color:'#b9c6d1',roughness:.7,emissive:'#6fb4ff',emissiveIntensity:.08});
const inst=new THREE.InstancedMesh(bg,bm,blocks.length); scene.add(inst);
const igloo=new THREE.Group(); scene.add(igloo);
const glow=new THREE.PointLight('#ffd9a0',40,14); glow.position.set(0,1.4,0); igloo.add(glow);
const state=blocks.map(b=>({off:new THREE.Vector3(),vel:new THREE.Vector3(),rot:new THREE.Vector3(),rv:new THREE.Vector3()}));
const m4=new THREE.Matrix4(),q=new THREE.Quaternion(),e=new THREE.Euler(),sc=new THREE.Vector3(),pp=new THREE.Vector3();

// ground: noise mountains
const g=new THREE.PlaneGeometry(200,200,140,140);g.rotateX(-Math.PI/2);
const gp=g.attributes.position;
for(let i=0;i<gp.count;i++){const x=gp.getX(i),z=gp.getZ(i);const d=Math.hypot(x,z);
  let y=0,f=1,a=1;for(let o=0;o<4;o++){y+=Math.sin(x*.05*f+o)*Math.cos(z*.05*f+o*2)*a;f*=2;a*=.5}
  gp.setY(i,Math.max(0,(d-14)/18)*y*7-.02)}
g.computeVertexNormals();
scene.add(new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:'#e8eef2',roughness:1,flatShading:true})));

// snow
const N=2500,sp=new Float32Array(N*3);
for(let i=0;i<N;i++){sp[i*3]=(Math.random()-.5)*60;sp[i*3+1]=Math.random()*25;sp[i*3+2]=(Math.random()-.5)*60-20}
const sg=new THREE.BufferGeometry();sg.setAttribute('position',new THREE.BufferAttribute(sp,3));
scene.add(new THREE.Points(sg,new THREE.PointsMaterial({color:'#fff',size:.08,transparent:true,opacity:.85})));

// ---- Scene 2: crystals (z = -30) ----
const crystals=[];
for(let i=0;i<2;i++){const m=new THREE.Mesh(new THREE.OctahedronGeometry(1.6,0),
  new THREE.MeshPhysicalMaterial({color:i?'#9fd8ff':'#c9b8ff',transmission:.85,roughness:.05,thickness:1.5,ior:1.5,flatShading:true,emissive:i?'#3a7bd5':'#6a4fd8',emissiveIntensity:.35}));
  m.scale.y=1.7;m.position.set(i?3:-3,0,-30-i*8);
  const core=new THREE.Mesh(new THREE.IcosahedronGeometry(.45,0),new THREE.MeshStandardMaterial({color:'#fff',emissive:'#fff',emissiveIntensity:.8}));
  m.add(core);scene.add(m);crystals.push(m)}
const cl=new THREE.PointLight('#bfe3ff',60,30);cl.position.set(0,2,-34);scene.add(cl);

// ---- Scene 3: portal rings (z = -70) ----
const rings=[];
for(let i=0;i<3;i++){const m=new THREE.Mesh(new THREE.TorusGeometry(3+i*1.4,.28,10,i?9:7),
  new THREE.MeshStandardMaterial({color:'#6b747c',roughness:.9,flatShading:true,emissive:'#ff9a4d',emissiveIntensity:.05*(3-i)}));
  m.position.set(0,2,-70);scene.add(m);rings.push(m)}
const core=new THREE.Mesh(new THREE.SphereGeometry(1,24,24),new THREE.MeshBasicMaterial({color:'#ffd7a8'}));
core.position.set(0,2,-70);scene.add(core);
const pl=new THREE.PointLight('#ffb070',80,40);pl.position.copy(core.position);scene.add(pl);

// ---- Scene 4: particle figure (z = -110) ----
const PN=reduce?8000:30000,pt=new Float32Array(PN*3),home=new Float32Array(PN*3),start=new Float32Array(PN*3);
for(let i=0;i<PN;i++){ // a stylised standing figure: body ellipsoid + head
  const head=i<PN*.25;const u=Math.random()*Math.PI*2,v=Math.acos(2*Math.random()-1);
  const rx=head?.7:1.3,ry=head?.7:1.9,rz=head?.7:1.0;
  home[i*3]=Math.sin(v)*Math.cos(u)*rx;home[i*3+1]=Math.cos(v)*ry+(head?3.1:0);home[i*3+2]=Math.sin(v)*Math.sin(u)*rz;
  start[i*3]=(Math.random()-.5)*30;start[i*3+1]=(Math.random()-.5)*30;start[i*3+2]=(Math.random()-.5)*30}
pt.set(start);
const pg=new THREE.BufferGeometry();pg.setAttribute('position',new THREE.BufferAttribute(pt,3));
const fig=new THREE.Points(pg,new THREE.PointsMaterial({color:'#bfe3ff',size:.045,transparent:true,opacity:.9}));
fig.position.set(0,1.5,-110);scene.add(fig);
const ped=new THREE.Mesh(new THREE.CylinderGeometry(2,2.3,.4,32),new THREE.MeshStandardMaterial({color:'#4a525a'}));
ped.position.set(0,-1.2,-110);scene.add(ped);
let drag=0,dragging=false,lastX=0;
addEventListener('pointerdown',e=>{dragging=true;lastX=e.clientX});
addEventListener('pointerup',()=>dragging=false);

// ---- scroll + pointer ----
let target=0,s=0;const mouse=new THREE.Vector2(9,9);
const onScroll=()=>{target=scrollY/(document.documentElement.scrollHeight-innerHeight)};
addEventListener('scroll',onScroll);onScroll();
addEventListener('pointermove',e=>{mouse.set(e.clientX/innerWidth*2-1,-(e.clientY/innerHeight)*2+1);if(dragging){drag+=(e.clientX-lastX)*.01;lastX=e.clientX}});
function resize(){renderer.setSize(innerWidth,innerHeight,false);cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix()}
addEventListener('resize',resize);resize();

const labels=['01 / Shelter','02 / Crystals','03 / Portal','04 / Figure'];
const tags=['','Frozen thoughts','Step through','Made of 30,000 points'];
const label=document.getElementById('label'),tag=document.getElementById('tag'),cue=document.getElementById('cue');
const lerp=(a,b,t)=>a+(b-a)*t, ease=t=>t*t*(3-2*t);
const keys=[ // camera stops: [scroll, pos, look]
 [0,[0,5,14],[0,2,0]],[.22,[0,3,10],[0,2,-4]],[.3,[0,1.5,-22],[0,1,-30]],[.5,[0,1.5,-50],[0,1,-70]],
 [.66,[0,2,-62],[0,2,-70]],[.76,[0,2,-80],[0,2,-100]],[.9,[0,2,-96],[0,1.5,-110]],[1,[0,2,-97],[0,1.5,-110]]];
const lk=new THREE.Vector3();
let t0=performance.now(),intro=reduce?1:0,last=t0;
function frame(now){requestAnimationFrame(frame);const dt=Math.min(.05,(now-last)/1000);last=now;const time=(now-t0)/1000;
  s+=(target-s)*.07;intro=Math.min(1,intro+dt/3);
  // camera path
  let i=0;while(i<keys.length-2&&s>keys[i+1][0])i++;
  const a=keys[i],b=keys[i+1],k=ease(THREE.MathUtils.clamp((s-a[0])/(b[0]-a[0]),0,1));
  cam.position.set(lerp(a[1][0],b[1][0],k),lerp(a[1][1],b[1][1],k),lerp(a[1][2],b[1][2],k));
  lk.set(lerp(a[2][0],b[2][0],k),lerp(a[2][1],b[2][1],k),lerp(a[2][2],b[2][2],k));
  if(i===0)cam.position.y+= (1-ease(intro))*18, cam.position.z+=(1-ease(intro))*-6; // opening swoop
  cam.lookAt(lk);
  // hover on blocks
  const ray=new THREE.Raycaster();ray.setFromCamera(mouse,cam);
  const near=s<.2;
  for(let j=0;j<blocks.length;j++){const b=blocks[j],st=state[j];
    pp.copy(b.p).add(st.off);
    if(near&&!b.fixed){const d=ray.ray.distanceToPoint(pp);
      if(d<1.3){st.vel.add(new THREE.Vector3((Math.random()-.5),Math.random()*.9+.2,(Math.random()-.5)).multiplyScalar(.5));st.rv.add(new THREE.Vector3(Math.random()-.5,Math.random()-.5,Math.random()-.5).multiplyScalar(.3))}}
    st.vel.addScaledVector(st.off,-6*dt).multiplyScalar(.93);st.off.addScaledVector(st.vel,dt*8*.2+dt);
    st.rv.addScaledVector(st.rot,-6*dt).multiplyScalar(.93);st.rot.add(st.rv);
    if(b.fixed){st.off.set(0,0,0);st.rot.set(0,0,0)}
    e.set(-b.tilt+st.rot.x,-b.a+st.rot.y,st.rot.z,'YXZ');q.setFromEuler(e);
    sc.setScalar(b.scale);m4.compose(pp,q,sc);inst.setMatrixAt(j,m4)}
  inst.instanceMatrix.needsUpdate=true;
  glow.intensity=38+Math.sin(time*2)*4;
  // snow
  const p=sg.attributes.position;for(let n=0;n<N;n++){let y=p.getY(n)-dt*1.6;if(y<0)y=25;p.setY(n,y);p.setX(n,p.getX(n)+Math.sin(time+n)*dt*.3)}p.needsUpdate=true;
  // crystals
  crystals.forEach((c,n)=>{c.rotation.y=time*.4+n;c.position.y=Math.sin(time+n*2)*.6+.5});
  // portal
  rings.forEach((r,n)=>{r.rotation.z=time*(.3+n*.15)*(n%2?-1:1)});
  const pf=THREE.MathUtils.clamp((s-.5)/.2,0,1);core.scale.setScalar(.8+pf*1.2+Math.sin(time*5)*.1);
  // figure assemble
  const fk=THREE.MathUtils.clamp((s-.7)/.2,0,1),fe=ease(fk);
  const fp=pg.attributes.position;
  for(let n=0;n<PN;n++){const ang=(1-fe)*6;const hx=home[n*3],hz=home[n*3+2];
    const rx=hx*Math.cos(ang)-hz*Math.sin(ang),rz=hx*Math.sin(ang)+hz*Math.cos(ang);
    fp.setXYZ(n,lerp(start[n*3],rx,fe),lerp(start[n*3+1],home[n*3+1],fe)+Math.sin(time+n)*.01,lerp(start[n*3+2],rz,fe))}
  fp.needsUpdate=true;fig.rotation.y=time*.15+drag;
  // UI
  const idx=s<.25?0:s<.45?1:s<.7?2:3;label.textContent=labels[idx];
  tag.textContent=tags[idx];tag.style.opacity=idx?1:0;cue.style.opacity=s<.04?1:0;
  renderer.render(scene,cam)}
requestAnimationFrame(frame);
