// Audio-driven sculpture. Every motion is a function of the four layer levels; at silence it holds perfectly still.
import * as THREE from 'three';

const NOISE = `vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;} vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;} vec4 perm(vec4 x){return mod289(((x*34.)+1.)*x);}
float snoise(vec3 p){vec3 a=floor(p);vec3 d=p-a;d=d*d*(3.-2.*d);vec4 b=a.xxyy+vec4(0.,1.,0.,1.);vec4 k1=perm(b.xyxy);vec4 k2=perm(k1.xyxy+b.zzww);vec4 c=k2+a.zzzz;vec4 k3=perm(c);vec4 k4=perm(c+1.);vec4 o1=fract(k3*(1./41.));vec4 o2=fract(k4*(1./41.));vec4 o3=o2*d.z+o1*(1.-d.z);vec2 o4=o3.yw*d.x+o3.xz*(1.-d.x);return o4.y*d.y+o4.x*(1.-d.y);}`;

export function createViz(canvas, opts = {}) {
  const calm = !!opts.reduce;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: !!opts.capture });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene(); const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 50); camera.position.set(0, 0, 6.4);
  const U = { uBass: { value: 0 }, uRhythm: { value: 0 }, uMelody: { value: 0 }, uVoice: { value: 0 }, uT: { value: 0 }, uHue: { value: 0 } };
  const body = new THREE.Group(); scene.add(body);
  // core: displaced, fresnel-lit icosphere
  const core = new THREE.Mesh(new THREE.IcosahedronGeometry(1.25, 48), new THREE.ShaderMaterial({
    uniforms: U,
    vertexShader: `${NOISE} uniform float uBass,uRhythm,uMelody,uVoice,uT; varying vec3 vN; varying float vD; varying vec3 vV;
      void main(){ vec3 p=position; float low=snoise(p*0.9+uT*0.6); float mid=snoise(p*2.4-uT*1.1); float hi=snoise(p*6.0+uT*2.0);
        float d= uBass*0.55*low + uVoice*0.22*mid + uMelody*0.1*hi + uRhythm*0.06*hi; vD=d; vec3 np=p+normalize(p)*d; vN=normalize(normalMatrix*normalize(p+ (vec3(low,mid,hi))*0.05*(uBass+uVoice)));
        vec4 mv=modelViewMatrix*vec4(np,1.0); vV=-mv.xyz; gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `uniform float uBass,uRhythm,uMelody,uVoice,uHue; varying vec3 vN; varying float vD; varying vec3 vV;
      void main(){ vec3 n=normalize(vN); vec3 v=normalize(vV); float f=pow(1.-max(dot(n,v),0.),2.2);
        vec3 bass=vec3(.42,.36,1.); vec3 mel=vec3(.21,.88,.82); vec3 vox=vec3(1.,.37,.64); vec3 rh=vec3(1.,.69,.18);
        vec3 base=vec3(.05,.055,.07)+bass*(.12+uBass*.5)*(.5+.5*n.y); vec3 c=base+f*(bass*.35+mel*uMelody*1.2+vox*uVoice*1.2+rh*uRhythm*.8);
        c+=vox*smoothstep(.0,.3,vD)*uVoice*.6; gl_FragColor=vec4(c,1.); }`,
  })); body.add(core);
  // rhythm: ring of shards that kick outward
  const N = 56; const shard = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.5, 0.05), new THREE.MeshBasicMaterial({ color: 0xffb02e, transparent: true, opacity: 0.9 }), N); body.add(shard);
  const dummy = new THREE.Object3D(); const ringRot = { a: 0 };
  // melody: orbiting points
  const M = 220; const pg = new THREE.BufferGeometry(); const base = new Float32Array(M * 3), ph = new Float32Array(M); for (let i = 0; i < M; i++) { const u = Math.random() * 2 - 1, a = Math.random() * 6.283, r = 2.0 + Math.random() * 0.9; base[i * 3] = Math.sqrt(1 - u * u) * Math.cos(a) * r; base[i * 3 + 1] = u * r; base[i * 3 + 2] = Math.sqrt(1 - u * u) * Math.sin(a) * r; ph[i] = Math.random() * 6.283; }
  pg.setAttribute('position', new THREE.BufferAttribute(base.slice(), 3)); const pts = new THREE.Points(pg, new THREE.PointsMaterial({ color: 0x35e0d0, size: 0.04, transparent: true, opacity: 0.0, sizeAttenuation: true, depthWrite: false })); body.add(pts);
  let tAudio = 0, orb = 0, spin = 0;
  const s = { bass: 0, rhythm: 0, melody: 0, voice: 0 };
  function resize() { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.position.z = camera.aspect < 0.8 ? 8.6 : 6.4; camera.updateProjectionMatrix(); }
  addEventListener('resize', resize); resize();
  const k = calm ? 0.35 : 1;
  function update(dt, lv) {
    // smooth with fast attack, slow release so silence decays to exactly zero
    for (const key of ['bass', 'rhythm', 'melody', 'voice']) { const t = lv[key] || 0; s[key] += (t - s[key]) * (t > s[key] ? 1 - Math.exp(-dt * 30) : 1 - Math.exp(-dt * 5)); if (s[key] < 0.002) s[key] = 0; }
    const energy = s.bass + s.rhythm + s.melody + s.voice;
    U.uBass.value = s.bass * k; U.uRhythm.value = s.rhythm * k; U.uMelody.value = s.melody * k; U.uVoice.value = s.voice * k;
    tAudio += dt * (energy * 0.5) * k; U.uT.value = tAudio;
    spin += dt * (s.rhythm * 1.4 + s.melody * 0.4) * k; body.rotation.y = spin; body.rotation.x = Math.sin(spin * 0.5) * 0.25 * Math.min(1, energy);
    body.scale.setScalar(1 + s.bass * 0.18 * k);
    ringRot.a += dt * s.rhythm * 1.6 * k;
    for (let i = 0; i < N; i++) { const a = (i / N) * Math.PI * 2 + ringRot.a; const r = 1.9 + s.rhythm * 0.9 * k * (0.5 + 0.5 * Math.sin(i * 1.7)); dummy.position.set(Math.cos(a) * r, Math.sin(a * 3) * 0.04, Math.sin(a) * r); dummy.rotation.set(Math.PI / 2, 0, -a); dummy.scale.set(1, 0.2 + s.rhythm * 2.6 * k * (0.4 + 0.6 * Math.abs(Math.sin(i * 0.9))), 1); dummy.updateMatrix(); shard.setMatrixAt(i, dummy.matrix); }
    shard.instanceMatrix.needsUpdate = true; shard.material.opacity = 0.15 + s.rhythm * 0.85;
    orb += dt * s.melody * 0.9 * k; pts.rotation.y = orb; pts.material.opacity = Math.min(1, s.melody * 1.8); pts.material.size = 0.03 + s.melody * 0.06 * k;
  }
  function render() { renderer.render(scene, camera); }
  return { update, render, state: s, resize, dispose() { renderer.dispose(); } };
}
// 2D fallback when WebGL is unavailable
export function createFlatViz(canvas) {
  const g = canvas.getContext('2d'); const s = { bass: 0, rhythm: 0, melody: 0, voice: 0 }; const cols = { bass: '#6a5cff', rhythm: '#ffb02e', melody: '#35e0d0', voice: '#ff5fa2' };
  function resize() { canvas.width = canvas.clientWidth * devicePixelRatio; canvas.height = canvas.clientHeight * devicePixelRatio; } addEventListener('resize', resize); resize();
  return { state: s, resize, update(dt, lv) { for (const k in s) { const t = lv[k] || 0; s[k] += (t - s[k]) * (t > s[k] ? 0.7 : 0.12); if (s[k] < 0.002) s[k] = 0; } }, render() { const w = canvas.width, h = canvas.height; g.clearRect(0, 0, w, h); Object.keys(s).forEach((k, i) => { g.fillStyle = cols[k]; const bw = w / 5; const bh = s[k] * h * 0.7; g.fillRect(w * 0.1 + i * bw, h * 0.5 - bh / 2, bw * 0.7, Math.max(2, bh)); }); } };
}
