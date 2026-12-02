// Creator OS v2 · Mi cerebro low-poly (three.js 0.160.0 desde jsDelivr, carga diferida)
// Malla de triángulos finos con un punto en cada vértice, triangulada con Delaunay (Bowyer-Watson, sin librerías).
let T, OC;
async function load() {
  if (!T) T = await import('https://cdn.jsdelivr.net/npm/three@0.160.0/+esm');
  if (OC === undefined) { try { OC = (await import('https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/controls/OrbitControls.js/+esm')).OrbitControls; } catch (e) { OC = null; } }
}
export async function mountBrain(el, opts) { await load(); return new Brain(el, opts || {}); }

// Caja del dibujo SVG (640 × 600) y su traslación; 1 unidad 3D = 320 px.
const W = 640, H = 600, SC = 320, OX = 18, OY = 60;
const MAIN = 'M120,315 C80,280 78,190 120,130 C160,70 250,40 340,45 C430,48 510,95 535,170 C555,230 540,290 500,315 C470,335 430,330 400,338 C360,350 300,345 260,335 C220,345 160,340 120,315 Z';
const CBL = 'M430,330 C470,325 520,320 525,350 C528,380 490,398 455,390 C425,384 410,355 430,330 Z';
const STEM = [[378, 340], [400, 340], [409, 436], [384, 436]];
// Anclajes por zona (mismas posiciones que los nodos HTML de Mi cerebro.dc.html, en px de la caja 640 × 600).
export const ZONES = { identidad: [165, 262], contenido: [330, 150], aprendi: [338, 262], kit: [520, 265], video: [490, 420], voz: [290, 372] };
const CENTER = [338, 262];
const COBALT = [0x2f / 255, 0x6b / 255, 0xff / 255], CYAN = [0x5e / 255, 0xb8 / 255, 0xff / 255], EMBER = [1, 0x62 / 255, 0];

const rng = (a => () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; })(20260);
const hex = (c) => { const m = /^#?([0-9a-f]{6})$/i.exec(c || ''); if (!m) return null; const n = parseInt(m[1], 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

function sample(d, n) {
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path');
  svg.setAttribute('style', 'position:absolute;width:0;height:0;visibility:hidden'); p.setAttribute('d', d); svg.appendChild(p); document.body.appendChild(svg);
  const L = p.getTotalLength(), out = [];
  for (let i = 0; i < n; i++) { const q = p.getPointAtLength(L * i / n); out.push([q.x + OX, q.y + OY]); }
  document.body.removeChild(svg); return out;
}
function inPoly(P, x, y) {
  let c = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const a = P[i], b = P[j];
    if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) c = !c;
  }
  return c;
}

// Bowyer-Watson: devuelve triángulos como [a, b, c] (índices de P).
function delaunay(P) {
  const n = P.length; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  P.forEach(p => { x0 = Math.min(x0, p[0]); y0 = Math.min(y0, p[1]); x1 = Math.max(x1, p[0]); y1 = Math.max(y1, p[1]); });
  const dm = Math.max(x1 - x0, y1 - y0) * 20, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const V = P.concat([[cx - dm, cy - dm], [cx, cy + dm], [cx + dm, cy - dm]]);
  const mk = (a, b, c) => {
    const A = V[a], B = V[b], C = V[c], d = 2 * (A[0] * (B[1] - C[1]) + B[0] * (C[1] - A[1]) + C[0] * (A[1] - B[1]));
    const ux = ((A[0] ** 2 + A[1] ** 2) * (B[1] - C[1]) + (B[0] ** 2 + B[1] ** 2) * (C[1] - A[1]) + (C[0] ** 2 + C[1] ** 2) * (A[1] - B[1])) / d;
    const uy = ((A[0] ** 2 + A[1] ** 2) * (C[0] - B[0]) + (B[0] ** 2 + B[1] ** 2) * (A[0] - C[0]) + (C[0] ** 2 + C[1] ** 2) * (B[0] - A[0])) / d;
    return { a, b, c, ux, uy, r2: (A[0] - ux) ** 2 + (A[1] - uy) ** 2 };
  };
  let tris = [mk(n, n + 1, n + 2)];
  for (let i = 0; i < n; i++) {
    const p = V[i], bad = [], keep = [];
    tris.forEach(t => ((p[0] - t.ux) ** 2 + (p[1] - t.uy) ** 2 < t.r2 - 1e-9 ? bad : keep).push(t));
    const cnt = new Map();
    bad.forEach(t => [[t.a, t.b], [t.b, t.c], [t.c, t.a]].forEach(([u, v]) => { const k = Math.min(u, v) * 100000 + Math.max(u, v); cnt.set(k, (cnt.get(k) || 0) + 1); }));
    bad.forEach(t => [[t.a, t.b], [t.b, t.c], [t.c, t.a]].forEach(([u, v]) => { if (cnt.get(Math.min(u, v) * 100000 + Math.max(u, v)) === 1) keep.push(mk(u, v, i)); }));
    tris = keep;
  }
  return tris.filter(t => t.a < n && t.b < n && t.c < n).map(t => [t.a, t.b, t.c]);
}

function buildMesh() {
  const mainP = sample(MAIN, 160), cblP = sample(CBL, 80), stemP = STEM.map(p => [p[0] + OX, p[1] + OY]);
  const inside = (x, y) => inPoly(mainP, x, y) || inPoly(cblP, x, y) || inPoly(stemP, x, y);
  const pts = [], add = (x, y) => pts.push([x, y]);
  const keepB = (p, others) => !others.some(o => inPoly(o, p[0], p[1]));
  // contorno: puntos cada ~17 px; se descartan los que quedan dentro de otra forma
  sample(MAIN, 54).forEach(p => { if (keepB(p, [cblP])) add(p[0], p[1]); });
  sample(CBL, 16).forEach(p => { if (keepB(p, [mainP])) add(p[0], p[1]); });
  [[380, 408], [391, 424], [399, 436], [385, 436], [378, 400], [382, 420]].forEach(([x, y]) => { const q = [x + OX, y + OY - 0]; if (keepB(q, [mainP, cblP])) add(q[0], q[1]); });
  const nb = pts.length;
  // interior: dardos con distancia mínima (reparto parejo)
  let md = 32, tries = 0;
  while (pts.length < 255 && md > 12) {
    for (let k = 0; k < 4000 && pts.length < 255; k++) {
      const x = 90 + rng() * 495, y = 95 + rng() * 410;
      if (!inside(x, y)) continue;
      let ok = true; for (let i = 0; i < pts.length; i++) { if ((pts[i][0] - x) ** 2 + (pts[i][1] - y) ** 2 < md * md) { ok = false; break; } }
      if (ok) add(x, y);
    }
    md *= .93; tries++;
  }
  const tri = delaunay(pts).filter(([a, b, c]) => {
    const A = pts[a], B = pts[b], C = pts[c];
    if (!inside((A[0] + B[0] + C[0]) / 3, (A[1] + B[1] + C[1]) / 3)) return false;
    const len = (P, Q) => Math.hypot(P[0] - Q[0], P[1] - Q[1]);
    return Math.max(len(A, B), len(B, C), len(C, A)) < 64;
  });
  const emap = new Map(), edges = [];
  tri.forEach(([a, b, c]) => [[a, b], [b, c], [c, a]].forEach(([u, v]) => { const k = Math.min(u, v) * 100000 + Math.max(u, v); if (!emap.has(k)) { emap.set(k, edges.length); edges.push([Math.min(u, v), Math.max(u, v)]); } }));
  // z suave: más alta al centro; el contorno queda casi plano
  const verts = pts.map(([x, y], i) => {
    const r = Math.min(1, Math.hypot((x - 335) / 255, (y - 275) / 195)), z = .46 * Math.pow(1 - r * r, .75) + (i < nb ? 0 : (rng() - .5) * .04);
    const s = Math.min(1, Math.max(0, .5 * (y - 100) / 340 + .5 * (1 - (x - 90) / 495)));
    return { X: (x - 320) / SC, Y: -(y - 300) / SC, Z: z, s, ph: [rng() * 6.283, rng() * 6.283, rng() * 6.283], w: 6.283 / (6 + rng() * 2) };
  });
  // volumen: se copia la superficie en espejo (z negativa) y se une por el contorno, como una cáscara
  const n0 = verts.length, map = verts.map((v, i) => i), back = [];
  verts.forEach((v, i) => { if (i >= nb) { map[i] = n0 + back.length; back.push({ ...v, Z: -v.Z, ph: [rng() * 6.283, rng() * 6.283, rng() * 6.283], w: 6.283 / (6 + rng() * 2) }); } });
  verts.push(...back);
  const be = [];
  edges.forEach(([a, b]) => { const u = map[a], v = map[b]; if (u === a && v === b) return; const k = Math.min(u, v) * 100000 + Math.max(u, v); if (!emap.has(k)) { emap.set(k, edges.length + be.length); be.push([Math.min(u, v), Math.max(u, v)]); } });
  edges.push(...be);
  const adj = verts.map(() => []);
  edges.forEach(([a, b], ei) => { adj[a].push([b, ei]); adj[b].push([a, ei]); });
  return { verts, edges, adj, emap, n0, tri, map };
}

class Brain {
  constructor(el, opts) {
    this.el = el; this.dead = false; this.reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.accent = hex(opts.accent) && opts.accent.toLowerCase() !== '#ffffff' ? hex(opts.accent) : EMBER;
    const THREE = T, M = this.M = buildMesh(), N = M.verts.length, E = M.edges.length;
    this.THREE = THREE; this.N = N; this.E = E;
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 1.5)); r.setClearColor(0x000000, 0);
    const cv = r.domElement; cv.setAttribute('aria-hidden', 'true');
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab;touch-action:none;opacity:0;transition:opacity 400ms cubic-bezier(.2,.8,.2,1)';
    el.appendChild(cv);
    this.scene = new THREE.Scene(); this.group = new THREE.Group(); this.scene.add(this.group);
    this.cam = new THREE.PerspectiveCamera(30, W / H, .1, 20); this.cam.position.set(-.95, .5, 2.85); this.cam.lookAt(0, 0, 0); this.scene.fog = new THREE.Fog(0x000000, 2.3, 4.2);
    // aristas
    const lg = this.lg = new THREE.BufferGeometry();
    this.lp = new Float32Array(E * 6); this.lc = new Float32Array(E * 6);
    lg.setAttribute('position', new THREE.BufferAttribute(this.lp, 3).setUsage(THREE.DynamicDrawUsage));
    lg.setAttribute('color', new THREE.BufferAttribute(this.lc, 3).setUsage(THREE.DynamicDrawUsage));
    this.lm = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: .6, depthWrite: false });
    this.lines = new THREE.LineSegments(lg, this.lm); this.lines.frustumCulled = false; this.group.add(this.lines);
    // caras: triángulos translúcidos con luz y sombra plana (le dan cuerpo al volumen al girar)
    const idx = []; M.tri.forEach(([a, b, c]) => { idx.push(a, b, c); idx.push(M.map[a], M.map[b], M.map[c]); });
    const fg = this.fg = new THREE.BufferGeometry(); this.fp = null;
    this.fm = new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true, transparent: true, opacity: .34, side: THREE.DoubleSide, depthWrite: false });
    this.scene.add(new THREE.AmbientLight(0xffffff, 1.1)); const dl = new THREE.DirectionalLight(0xffffff, 2.2); dl.position.set(-1.5, 2, 3); this.scene.add(dl);
    // vértices
    const dot = (soft) => { const c = document.createElement('canvas'); c.width = c.height = 32; const g = c.getContext('2d'), gr = g.createRadialGradient(16, 16, 0, 16, 16, 16); gr.addColorStop(0, '#fff'); gr.addColorStop(soft, '#fff'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 32, 32); return new THREE.CanvasTexture(c); };
    this.tex1 = dot(.55); this.tex2 = dot(.15);
    const pg = this.pg = new THREE.BufferGeometry();
    this.pp = new Float32Array(N * 3); this.pc = new Float32Array(N * 3);
    pg.setAttribute('position', new THREE.BufferAttribute(this.pp, 3).setUsage(THREE.DynamicDrawUsage));
    pg.setAttribute('color', new THREE.BufferAttribute(this.pc, 3).setUsage(THREE.DynamicDrawUsage));
    this.pm = new THREE.PointsMaterial({ size: 2.6, sizeAttenuation: false, vertexColors: true, map: this.tex1, transparent: true, depthWrite: false, alphaTest: .02 });
    fg.setAttribute('position', pg.attributes.position); fg.setAttribute('color', pg.attributes.color); fg.setIndex(idx);
    this.faces = new THREE.Mesh(fg, this.fm); this.faces.frustumCulled = false; this.faces.renderOrder = 0; this.group.add(this.faces);
    this.points = new THREE.Points(pg, this.pm); this.points.frustumCulled = false; this.group.add(this.points);
    // chispas (hasta 24 a la vez; las libres quedan en negro, invisibles con mezcla aditiva)
    this.SK = 24; const sg = this.sg = new THREE.BufferGeometry();
    this.sp = new Float32Array(this.SK * 3); this.sc = new Float32Array(this.SK * 3);
    sg.setAttribute('position', new THREE.BufferAttribute(this.sp, 3).setUsage(THREE.DynamicDrawUsage));
    sg.setAttribute('color', new THREE.BufferAttribute(this.sc, 3).setUsage(THREE.DynamicDrawUsage));
    this.sm = new THREE.PointsMaterial({ size: 9, sizeAttenuation: false, vertexColors: true, map: this.tex2, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false });
    this.sparks = new THREE.Points(sg, this.sm); this.sparks.frustumCulled = false; this.group.add(this.sparks);
    // estado animado
    this.pos = M.verts.map(() => [0, 0, 0]);
    this.vi = new Float32Array(N); this.vt = new Float32Array(N); this.vf = new Float32Array(N);
    this.ei = new Float32Array(E); this.et = new Float32Array(E); this.ef = new Float32Array(E);
    this.live = []; this.nextAmbient = 0; this.t = 0; this.ctr = this.nearest(CENTER); this.hl = null;
    // anclajes 3D de las zonas (sobre la superficie) y controles de órbita / zoom / mover
    this.az = {}; Object.keys(ZONES).forEach(k => { const [px, py] = ZONES[k]; if (k === 'aprendi') { this.az[k] = new THREE.Vector3((px - 320) / SC, -(py - 300) / SC, 0); return; } const v = M.verts[this.nearest([px, py])]; this.az[k] = new THREE.Vector3(v.X, v.Y, v.Z); });
    this.onAnchors = opts.onAnchors; this.anchorPct = {};
    if (OC) {
      const c = this.ctl = new OC(this.cam, cv);
      c.enableDamping = !this.reduce; c.dampingFactor = .08; c.rotateSpeed = .45; c.zoomSpeed = .8; c.enablePan = true; c.screenSpacePanning = true;
      c.minDistance = 1.5; c.maxDistance = 5; c.minPolarAngle = 0; c.maxPolarAngle = Math.PI; c.saveState();
      c.addEventListener('change', () => { if (!this.running && !this.dead) this.frame(0, true); });
      this.onDbl = () => c.reset(); cv.addEventListener('dblclick', this.onDbl);
    }
    this.size(); this.frame(0, true);
    // observadores: tamaño, pestaña oculta y fuera de pantalla
    this.vis = true;
    this.ro = new ResizeObserver(() => { this.size(); if (!this.running) this.frame(0, true); }); this.ro.observe(el);
    this.io = new IntersectionObserver(es => { this.vis = es[es.length - 1].isIntersecting; this.wake(); }); this.io.observe(el);
    this.onVis = () => this.wake(); document.addEventListener('visibilitychange', this.onVis);
    requestAnimationFrame(() => { if (!this.dead) cv.style.opacity = '1'; });
    this.last = performance.now(); this.wake();
  }
  size() { const w = this.el.clientWidth || 1, h = this.el.clientHeight || 1; this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); }
  nearest([px, py]) { const X = (px - 320) / SC, Y = -(py - 300) / SC; let b = 0, bd = 1e9; this.M.verts.forEach((v, i) => { if (i >= this.M.n0) return; const d = (v.X - X) ** 2 + (v.Y - Y) ** 2; if (d < bd) { bd = d; b = i; } }); return b; }
  wake() { if (!this.dead && !this.running && !this.reduce && this.vis && !document.hidden) { this.running = true; this.last = performance.now(); this.raf = requestAnimationFrame(this.tick = (t) => this.loop(t)); } }
  loop(now) {
    if (this.dead) return;
    if (this.reduce || !this.vis || document.hidden) { this.running = false; return; }
    const dt = Math.min(.05, (now - this.last) / 1000); this.last = now; this.t += dt;
    if (this.ctl) this.ctl.update(); this.frame(dt, false); this.raf = requestAnimationFrame(this.tick);
  }
  // ——— chispas ———
  walk(start, hops) {
    const path = [start]; let prev = -1, cur = start, dir = [(Math.random() - .5), (Math.random() - .5)];
    for (let h = 0; h < hops; h++) {
      const opts = this.M.adj[cur].filter(([n]) => n !== prev); if (!opts.length) break;
      let best = opts[0], bs = -9; opts.forEach(o => { const a = this.M.verts[cur], b = this.M.verts[o[0]], d = Math.hypot(b.X - a.X, b.Y - a.Y) || 1, s = ((b.X - a.X) * dir[0] + (b.Y - a.Y) * dir[1]) / d + Math.random() * .9; if (s > bs) { bs = s; best = o; } });
      const a = this.M.verts[cur], b = this.M.verts[best[0]]; dir = [(b.X - a.X) * .6 + dir[0] * .4, (b.Y - a.Y) * .6 + dir[1] * .4];
      prev = cur; cur = best[0]; path.push(cur);
    }
    return path;
  }
  route(a, b) { // Dijkstra con pesos al azar: cada chispa toma un camino algo distinto
    const { verts, adj } = this.M, d = new Float32Array(this.N).fill(1e9), prev = new Int32Array(this.N).fill(-1), done = new Uint8Array(this.N); d[a] = 0;
    for (let k = 0; k < this.N; k++) {
      let u = -1, bd = 1e9; for (let i = 0; i < this.N; i++) if (!done[i] && d[i] < bd) { bd = d[i]; u = i; }
      if (u < 0 || u === b) break; done[u] = 1;
      adj[u].forEach(([v]) => { const w = Math.hypot(verts[u].X - verts[v].X, verts[u].Y - verts[v].Y) * (.8 + .6 * Math.random()); if (d[u] + w < d[v]) { d[v] = d[u] + w; prev[v] = u; } });
    }
    const p = []; for (let c = b; c >= 0; c = prev[c]) p.unshift(c); return p[0] === a ? p : [a, b];
  }
  spawn(path, o) { if (path.length < 2 || this.live.length >= this.SK) return; this.live.push({ path, hop: 0, u: 0, delay: o.delay || 0, dur: o.dur, ember: o.ember, started: false }); }
  pulse(k) {
    if (!ZONES[k] || k === 'aprendi' || this.dead) return;
    if (this.reduce) return;
    const to = this.nearest(ZONES[k]), from = this.ctr;
    for (let i = 0; i < 10; i++) { const path = this.route(from, to); this.spawn(path, { delay: i * .09, dur: Math.max(.07, .95 / Math.max(1, path.length - 1)), ember: true }); }
    this.wake();
  }
  calm() { this.live = []; this.vf.fill(0); this.ef.fill(0); if (this.reduce) this.frame(0, true); }
  select(k) {
    this.hl = k || null; const z = k && ZONES[k], R = .36;
    const X = z ? (z[0] - 320) / SC : 0, Y = z ? -(z[1] - 300) / SC : 0;
    this.M.verts.forEach((v, i) => { const d = z ? Math.hypot(v.X - X, v.Y - Y) : 9; this.vt[i] = d < R ? Math.pow(1 - d / R, 1.1) : 0; });
    this.M.edges.forEach(([a, b], i) => { this.et[i] = (this.vt[a] + this.vt[b]) / 2; });
    if (this.reduce) { this.vi.set(this.vt); this.ei.set(this.et); this.frame(0, true); }
    else this.wake();
  }
  setAccent(c) { this.accent = hex(c) && String(c).toLowerCase() !== '#ffffff' ? hex(c) : EMBER; }
  // ——— cuadro ———
  frame(dt, still) {
    const { verts, edges } = this.M, t = still ? 0 : this.t, A = .02, k = 1 - Math.exp(-dt * 8), P = this.pos;
    for (let i = 0; i < this.N; i++) {
      const v = verts[i], p = P[i], f = still ? 0 : 1;
      p[0] = v.X + A * f * Math.sin(v.w * t + v.ph[0]); p[1] = v.Y + A * f * Math.sin(v.w * 1.13 * t + v.ph[1]); p[2] = v.Z + A * f * Math.sin(v.w * .87 * t + v.ph[2]);
      this.pp[i * 3] = p[0]; this.pp[i * 3 + 1] = p[1]; this.pp[i * 3 + 2] = p[2];
      this.vi[i] += (this.vt[i] - this.vi[i]) * k; this.vf[i] = Math.max(0, this.vf[i] - dt * 1.6);
    }
    for (let i = 0; i < this.E; i++) { this.ei[i] += (this.et[i] - this.ei[i]) * k; this.ef[i] = Math.max(0, this.ef[i] - dt * 1.3); }
    this.sparkStep(dt, still);
    const col = (s, hlv, fl) => { let c = mix(COBALT, CYAN, s); if (hlv > 0) c = mix(c, [1, 1, 1], Math.min(1, hlv) * .75); if (fl > 0) c = mix(c, this.sparkCol, Math.min(1, fl)); return c; };
    const sc = this.sparkCol = this.accent;
    for (let i = 0; i < this.N; i++) { const c = col(verts[i].s, this.vi[i], this.vf[i]), b = 1 + this.vi[i] * .4; this.pc[i * 3] = c[0] * b; this.pc[i * 3 + 1] = c[1] * b; this.pc[i * 3 + 2] = c[2] * b; }
    edges.forEach(([a, b], i) => {
      const f = this.ef[i], h = this.ei[i];
      [a, b].forEach((vv, j) => { const c = col(verts[vv].s, h, f), o = i * 6 + j * 3, br = .8; this.lc[o] = c[0] * br; this.lc[o + 1] = c[1] * br; this.lc[o + 2] = c[2] * br; this.lp[o] = P[vv][0]; this.lp[o + 1] = P[vv][1]; this.lp[o + 2] = P[vv][2]; });
    });
    ['position', 'color'].forEach(n => { this.lg.attributes[n].needsUpdate = true; this.pg.attributes[n].needsUpdate = true; this.sg.attributes[n].needsUpdate = true; });
    this.group.rotation.y = still ? 0 : Math.sin(t * 6.283 / 16) * 6 * Math.PI / 180;
    this.r.render(this.scene, this.cam); this.emit();
  }
  emit() {
    if (!this.onAnchors) return;
    const THREE = this.THREE; this.group.updateMatrixWorld(); this.cam.updateMatrixWorld(); const out = {};
    // al acercar, los iconos se juntan hacia el centro del cerebro para no dispersarse
    const dist = this.cam.position.distanceTo(this.ctl ? this.ctl.target : new THREE.Vector3()), sc = Math.min(1, Math.pow(dist / 3.04, .9));
    const c0 = new THREE.Vector3().applyMatrix4(this.group.matrixWorld).project(this.cam), cx = (c0.x * .5 + .5) * 100, cy = (1 - (c0.y * .5 + .5)) * 100;
    const nW = new THREE.Vector3(0, 0, 1).applyQuaternion(this.group.quaternion);
    Object.keys(this.az).forEach(k => {
      const w = this.az[k].clone().applyMatrix4(this.group.matrixWorld), face = nW.dot(this.cam.position.clone().sub(w).normalize()), v = w.project(this.cam);
      const x = (v.x * .5 + .5) * 100, y = (1 - (v.y * .5 + .5)) * 100;
      out[k] = [cx + (x - cx) * sc, cy + (y - cy) * sc, k === 'aprendi' ? 1 : face];
    });
    this.anchorPct = out; this.onAnchors(out);
  }
  sparkStep(dt, still) {
    const P = this.pos, { emap } = this.M;
    // chispas de ambiente: 2 o 3 a la vez, 4 a 6 saltos, ciclo de 2 a 3 s
    if (!still && !this.reduce) {
      const amb = this.live.filter(s => !s.ember).length;
      if (amb < 3 && this.t >= this.nextAmbient) {
        const hops = 4 + Math.floor(Math.random() * 3), hd = (2 + Math.random()) / hops;
        this.spawn(this.walk(Math.floor(Math.random() * this.N), hops), { dur: hd, ember: false }); this.nextAmbient = this.t + (amb < 2 ? .25 : 1.1) * (.5 + Math.random());
      }
    }
    this.sp.fill(0); this.sc.fill(0); let n = 0;
    this.live = this.live.filter(s => {
      if (s.delay > 0) { s.delay -= dt; return true; }
      const a = s.path[s.hop], b = s.path[s.hop + 1], key = Math.min(a, b) * 100000 + Math.max(a, b), ei = emap.get(key);
      if (!s.started) { s.started = true; if (ei !== undefined) this.ef[ei] = 1; }
      s.u += dt / s.dur;
      if (s.u >= 1) { this.vf[b] = 1; s.hop++; s.u = 0; s.started = false; if (s.hop >= s.path.length - 1) return false; }
      const A = P[s.path[s.hop]], B = P[s.path[Math.min(s.hop + 1, s.path.length - 1)]], u = Math.min(1, s.u), e = u * u * (3 - 2 * u) * .6 + u * .4;
      if (n < this.SK) { this.sp[n * 3] = A[0] + (B[0] - A[0]) * e; this.sp[n * 3 + 1] = A[1] + (B[1] - A[1]) * e; this.sp[n * 3 + 2] = A[2] + (B[2] - A[2]) * e + .01; const c = this.accent; this.sc[n * 3] = c[0]; this.sc[n * 3 + 1] = c[1]; this.sc[n * 3 + 2] = c[2]; n++; }
      return true;
    });
  }
  destroy() {
    this.dead = true; cancelAnimationFrame(this.raf); this.ro && this.ro.disconnect(); this.io && this.io.disconnect(); document.removeEventListener('visibilitychange', this.onVis); if (this.ctl) { this.r.domElement.removeEventListener('dblclick', this.onDbl); this.ctl.dispose(); } if (this.onAnchors) this.onAnchors(null);
    [this.lg, this.pg, this.sg, this.fg, this.fm, this.lm, this.pm, this.sm, this.tex1, this.tex2].forEach(o => o && o.dispose());
    this.r.dispose(); try { this.r.forceContextLoss(); } catch (e) {}
    if (this.r.domElement.parentNode) this.r.domElement.parentNode.removeChild(this.r.domElement);
  }
}
