// Creator OS v2 · Edificio 3D + equipo de personajes de bloques (three.js, carga diferida)
let T, OC, RBG;
let loading = null; // una sola carga, en paralelo, compartida por todos los montajes
function load() {
  if (!loading) loading = Promise.all([
    import('https://cdn.jsdelivr.net/npm/three@0.160.0/+esm'),
    import('https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/controls/OrbitControls.js/+esm'),
    import('https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/geometries/RoundedBoxGeometry.js/+esm')
  ]).then(([three, a, b]) => { T = three; OC = a.OrbitControls; RBG = b.RoundedBoxGeometry; }).catch(e => { loading = null; throw e; });
  return loading;
}
export async function mount(el, opts) { await load(); return new Edificio(el, opts); }
export async function mountSheet(el, opts) { await load(); return new Hoja(el, opts); }

const FH = 3.2;
// Letrero de un piso sin trabajo. Cliente real: dice qué espera; demo: «Descansando»
const libre = (k) => {
  const M = window.__coMotor; if (!window.__coReal || !M) return 'Descansando';
  if (k === 'direccion') return M.c && (M.c.md || M.c.cerebro || M.c.nombre) ? 'Listo para ti' : 'Esperando tu marca';
  if (k === 'redes') { const N = window.__coNets || {}; return Object.keys(N).some(r => N[r] && N[r].estado === 'conectada') ? 'Esperando encargo' : 'Conecta tus redes'; }
  return 'Esperando encargo';
};
export const DEPTS = {
  direccion: { name: 'Dirección', color: '#E8B84A', group: 'direccion' },
  estrategia: { name: 'Estrategia', color: '#5B8CFF', group: 'estrategia' },
  ideas: { name: 'Ideas y guiones', color: '#A47BFF', group: 'ideas' },
  produccion: { name: 'Producción', color: '#F2545B', group: 'produccion' },
  calidad: { name: 'Calidad', color: '#3DD9A8', group: 'calidad' },
  instagram: { name: 'Instagram', color: '#E1306C', group: 'redes' },
  tiktok: { name: 'TikTok', color: '#22D3E6', group: 'redes' },
  youtube: { name: 'YouTube', color: '#FF4A3D', group: 'redes' }
};
export const AGENTS = [
  ['director', 'Director', 'direccion', 'cap', 'Gorra y auricular', 'Repartiendo el trabajo', ['Leyó tu mensaje', 'Llamó a Estrategia', 'Revisó la Bandeja']],
  ['pm', 'Project manager', 'direccion', 'clipboard', 'Portapapeles', 'Ordenando la semana', ['Armó el plan del lunes', 'Movió 2 fechas', 'Avisó a Producción']],
  ['creativo', 'Director creativo', 'direccion', 'beret', 'Boina', 'Cuidando tu estilo', ['Eligió la paleta', 'Aprobó 2 portadas', 'Pidió más color']],
  ['estratega', 'Estratega digital', 'estrategia', 'tablet', 'Tablet con gráfica', 'Planeando el mes', ['Leyó tus métricas', 'Eligió 3 temas', 'Pasó ideas a Guiones']],
  ['analizador', 'Analizador', 'estrategia', 'magnifier', 'Lupa', 'Mirando qué pegó', ['Revisó 30 videos', 'Encontró un ganador', 'Avisó al Estratega']],
  ['referenciador', 'Referenciador', 'estrategia', 'folder', 'Carpeta de recortes', 'Buscando referencias', ['Guardó 12 videos', 'Filtró +10 k compartidos', 'Pasó 3 al tablero']],
  ['ideas', 'Banco de ideas', 'ideas', 'bulb', 'Bombillo', 'Buscando ideas…', ['Juntó 10 ideas', 'Quitó 4 repetidas', 'Pasó 6 al Guionista']],
  ['guionista', 'Guionista', 'ideas', 'notebook', 'Libreta', 'Escribiendo guiones', ['Escribió 3 ganchos', 'Ajustó tu tono', 'Pasó el guion a Historias']],
  ['historias', 'Experto en historias', 'ideas', 'phone', 'Celular vertical', 'Armando la historia', ['Ordenó el inicio', 'Puso el giro', 'Cerró con tu llamado']],
  ['editor', 'Editor de video', 'produccion', 'headphones', 'Audífonos', 'Editando tu video', ['Cortó los silencios', 'Puso subtítulos', 'Mezcló la música']],
  ['disenador', 'Diseñador', 'produccion', 'pencil', 'Lápiz grande', 'Diseñando portadas', ['Hizo 3 portadas', 'Usó tus colores', 'Pasó a Calidad']],
  ['carruseles', 'Diseño de carruseles', 'produccion', 'cards', 'Tarjetas en abanico', 'Armando un carrusel', ['Hizo 6 láminas', 'Revisó el texto', 'Exportó en 4:5']],
  ['calidad', 'Jefe de Calidad', 'calidad', 'stamp', 'Sello de check', 'Revisando antes de enviar', ['Revisó la ortografía', 'Revisó el audio', 'Aprobó 2 piezas']],
  ['aprendizaje', 'Agente de aprendizaje', 'calidad', 'brain', 'Cerebro brillante', 'Aprendiendo de ti', ['Guardó «no digas partner»', 'Anotó tu música favorita', 'Le avisó a todo el equipo']],
  ['gerente', 'Gerente de redes', 'instagram', 'calendar', 'Calendario', 'Programando tu reel', ['Programó 3 posts', 'Eligió la mejor hora', 'Subió tu reel a las 7:00 pm']],
  ['community', 'Community manager', 'instagram', 'chat', 'Globos de chat', 'Respondiendo comentarios', ['Respondió 24 comentarios', 'Contestó 5 mensajes', 'Te marcó 2 importantes']],
  ['viralidad', 'Viralidad', 'tiktok', 'bolt', 'Rayo', 'Viendo qué está pegando', ['Encontró un audio', 'Vio 3 formatos nuevos', 'Avisó al Estratega']],
  ['actualizaciones', 'Actualizaciones', 'youtube', 'antenna', 'Antena', 'Leyendo novedades', ['Vio un cambio en Shorts', 'Resumió 2 noticias', 'Le avisó al Director']]
].map(([id, name, dept, prop, propName, task, steps], i) => ({ id, name, dept, prop, propName, task, steps, i }));

const SKIN = ['#F1C9A5', '#C68B59', '#8D5A3B', '#E8B48F', '#A8754F', '#F6D7BD'];
const HAIR = ['#2B1D14', '#4A2F1D', '#15161A', '#7A4B2A', '#D9B38C', '#3A2A20'];
const ROOMS = { calidad: ['calidad', 'aprendizaje', null], produccion: ['disenador', 'carruseles', 'editor'], ideas: ['ideas', 'guionista', 'historias'], estrategia: ['analizador', 'referenciador', 'estratega'], direccion: ['pm', 'director', 'creativo'] };
const LEAD = { calidad: 'aprendizaje', produccion: 'editor', ideas: 'ideas', estrategia: 'estratega', direccion: 'director', redes: 'gerente' };
const CHAIN = [['referenciador', 'ideas'], ['ideas', 'guionista'], ['guionista', 'editor'], ['editor', 'calidad'], ['calidad', 'gerente'], ['analizador', 'estratega'], ['viralidad', 'estratega'], ['aprendizaje', 'director'], ['estratega', 'guionista'], ['community', 'director']];

// ——— base compartida ———
class Base {
  initBase(el) {
    const THREE = T; this.T = THREE; this.el = el; this.mats = {}; this.geos = {};
    this.reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const r = this.r = new THREE.WebGLRenderer({ antialias: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    r.domElement.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;outline:none;touch-action:none';
    el.appendChild(r.domElement);
    // Si el navegador suelta la tarjeta gráfica (ventana minimizada, poca memoria), se pide volver a montar el edificio
    r.domElement.addEventListener('webglcontextlost', (e) => { e.preventDefault(); if (this.destroyed) return; try { window.dispatchEvent(new CustomEvent('co-3d-perdido')); } catch (x) {} });
    this.ov = document.createElement('div'); this.ov.style.cssText = 'position:absolute;inset:0;pointer-events:none;overflow:hidden;font-family:"Plus Jakarta Sans",system-ui,sans-serif';
    el.appendChild(this.ov);
    this.scene = new THREE.Scene();
    this.clock = new THREE.Clock();
    this.loop = () => this.frame();
    this.inView = true;
    this.onVis = () => {
      r.setAnimationLoop(document.hidden || !this.inView || this.started === false ? null : this.loop);
      // Al volver de minimizar: si el WebGL quedó muerto o el lienzo en 0×0, pide volver a montar el edificio
      if (!document.hidden && !this.destroyed) setTimeout(() => {
        if (this.destroyed) return;
        let muerto = false; try { const gl = r.getContext(); muerto = !gl || gl.isContextLost(); } catch (x) { muerto = true; }
        const c = r.domElement; if (!muerto && c && c.isConnected && (c.width === 0 || c.height === 0)) { try { this.resize && this.resize(); } catch (x) {} if (c.width === 0 || c.height === 0) muerto = true; }
        if (muerto) { try { window.dispatchEvent(new CustomEvent('co-3d-perdido')); } catch (x) {} }
      }, 800);
    };
    document.addEventListener('visibilitychange', this.onVis);
    this.io = new IntersectionObserver((es) => { this.inView = es[0].isIntersecting; this.onVis(); }); this.io.observe(el);
  }
  M(col, extra) {
    const key = col + JSON.stringify(extra || {});
    if (!this.mats[key]) this.mats[key] = new this.T.MeshStandardMaterial(Object.assign({ color: col, roughness: .82, metalness: 0 }, extra || {}));
    return this.mats[key];
  }
  B(col) { const k = 'basic' + col; if (!this.mats[k]) this.mats[k] = new this.T.MeshBasicMaterial({ color: col }); return this.mats[k]; }
  rb(w, h, d, r) { const k = [w, h, d, r].join(); if (!this.geos[k]) this.geos[k] = new RBG(w, h, d, 2, Math.min(r, w / 2, h / 2, d / 2) * .999); return this.geos[k]; }
  mesh(geo, mat, parent, x = 0, y = 0, z = 0, sh = true) { const m = new this.T.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = sh; m.receiveShadow = true; parent.add(m); return m; }
  box(w, h, d, m, x, y, z, sh = true, parent = this.scene) { return this.mesh(new this.T.BoxGeometry(w, h, d), m, parent, x, y + h / 2, z, sh); }
  tex(w, h, draw) {
    const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
    const t = new this.T.CanvasTexture(c); t.colorSpace = this.T.SRGBColorSpace; t.anisotropy = 4; return t;
  }
  checkTex() {
    if (!this._check) this._check = this.tex(128, 128, (x) => {
      x.fillStyle = '#3DD9A8'; x.beginPath(); x.arc(64, 64, 58, 0, Math.PI * 2); x.fill();
      x.strokeStyle = '#0B0D12'; x.lineWidth = 16; x.lineCap = 'round'; x.lineJoin = 'round';
      x.beginPath(); x.moveTo(36, 66); x.lineTo(56, 86); x.lineTo(92, 46); x.stroke();
    });
    return this._check;
  }
  // personaje de bloques
  makeAgent(a, parent) {
    const THREE = this.T, dep = DEPTS[a.dept];
    const g = new THREE.Group(); parent.add(g);
    const body = new THREE.Group(); g.add(body);
    const base = new THREE.Color(dep.color), dark = base.clone().offsetHSL(0, 0, -.12);
    const shirt = this.M('#' + base.getHexString(), { roughness: .55 }), sleeve = this.M('#' + dark.getHexString(), { roughness: .6 });
    const pants = this.M('#2B2F3A'), skin = this.M(SKIN[a.i % 6], { roughness: .7 }), hair = this.M(HAIR[a.i % 6]), shoe = this.M('#16181E'), ink = this.M('#14161B', { roughness: .4 });
    const limb = (w, h, d, mat, px, py) => { const p = new THREE.Group(); p.position.set(px, py, 0); body.add(p); this.mesh(this.rb(w, h, d, .07), mat, p, 0, -h / 2, 0); return p; };
    const legL = limb(.25, .5, .28, pants, -.14, .5), legR = limb(.25, .5, .28, pants, .14, .5);
    [legL, legR].forEach(l => this.mesh(this.rb(.27, .11, .34, .04), shoe, l, 0, -.46, .03));
    const torso = this.mesh(this.rb(.64, .64, .38, .11), shirt, body, 0, .82, 0);
    this.mesh(this.rb(.3, .06, .02, .01), this.M('#F4F1EA'), body, 0, 1.04, .19, false);
    const arm = (side) => { const p = new THREE.Group(); p.position.set(side * .43, 1.08, 0); body.add(p); this.mesh(this.rb(.21, .38, .23, .07), sleeve, p, 0, -.19, 0); this.mesh(this.rb(.19, .17, .21, .07), skin, p, 0, -.45, 0); return p; };
    const armL = arm(-1), armR = arm(1);
    const head = new THREE.Group(); head.position.set(0, 1.14, 0); body.add(head);
    this.mesh(this.rb(.66, .62, .62, .16), skin, head, 0, .32, 0);
    this.mesh(this.rb(.08, .13, .04, .03), ink, head, -.14, .34, .31, false);
    this.mesh(this.rb(.08, .13, .04, .03), ink, head, .14, .34, .31, false);
    this.mesh(this.rb(.16, .035, .03, .012), this.M('#7A3B2E'), head, 0, .18, .31, false);
    this.mesh(this.rb(.7, .17, .66, .07), hair, head, 0, .62, -.01);
    this.mesh(this.rb(.7, .36, .14, .06), hair, head, 0, .45, -.26);
    const handR = new THREE.Group(); handR.position.set(0, -.5, .14); armR.add(handR);
    const handL = new THREE.Group(); handL.position.set(0, -.5, .14); armL.add(handL);
    const ag = { a, g, body, torso, head, legL, legR, armL, armR, ph: a.i * 1.37, floats: [], blink: null };
    if (this.agentShadows === false) g.traverse(o => { if (o.isMesh) o.castShadow = false; });
    this.addProp(ag, a.prop, head, handR, handL);
    const carry = new THREE.Group(); carry.position.set(-.43, -.42, .32); armR.add(carry);
    this.mesh(this.rb(.5, .36, .07, .03), this.M('#D9B26F'), carry, 0, 0, 0); this.mesh(this.rb(.2, .06, .08, .02), this.M('#C49A52'), carry, -.1, .19, 0, false);
    carry.visible = false; ag.carry = carry;
    const chk = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.checkTex(), depthTest: false })); chk.scale.set(.6, .6, 1); chk.position.y = 2.35; chk.visible = false; chk.renderOrder = 10; g.add(chk); ag.check = chk;
    return ag;
  }
  addProp(ag, p, head, hand, handL) {
    const THREE = this.T, M = (c, e) => this.M(c, e), rb = (w, h, d, r) => this.rb(w, h, d, r);
    const glow = (c) => this.B(c);
    switch (p) {
      case 'cap': this.mesh(rb(.72, .2, .68, .08), M('#1B1F27'), head, 0, .7, 0); this.mesh(rb(.56, .05, .34, .02), M('#1B1F27'), head, 0, .62, .44); this.mesh(rb(.16, .1, .02, .02), glow('#E8B84A'), head, 0, .72, .345, false); this.mesh(rb(.05, .05, .34, .02), M('#2B2F3A'), head, .35, .24, .14, false); this.mesh(rb(.08, .08, .08, .03), glow('#E8B84A'), head, .3, .2, .32, false); break;
      case 'beret': { const b = this.mesh(new THREE.CylinderGeometry(.38, .4, .13, 20), M('#3A2238'), head, -.05, .74, 0); b.rotation.z = .2; this.mesh(new THREE.SphereGeometry(.05, 8, 6), M('#3A2238'), head, -.1, .83, 0); break; }
      case 'headphones': { const band = this.mesh(new THREE.TorusGeometry(.38, .05, 8, 20, Math.PI), M('#1B1F27'), head, 0, .34, 0); band.rotation.y = Math.PI / 2; [-1, 1].forEach(s => { const c = this.mesh(new THREE.CylinderGeometry(.14, .14, .12, 16), M('#1B1F27'), head, s * .38, .32, 0); c.rotation.z = Math.PI / 2; this.mesh(new THREE.CylinderGeometry(.09, .09, .13, 16), glow('#F2545B'), head, s * .39, .32, 0, false).rotation.z = Math.PI / 2; }); break; }
      case 'antenna': { this.mesh(new THREE.CylinderGeometry(.025, .025, .45, 6), M('#8A93A3'), head, .2, .88, 0); const s = this.mesh(new THREE.SphereGeometry(.08, 12, 8), new THREE.MeshBasicMaterial({ color: '#FF4A3D' }), head, .2, 1.12, 0, false); ag.blink = s; break; }
      case 'bulb': { const b = new THREE.Group(); b.position.set(0, 1.08, 0); head.add(b); this.mesh(new THREE.SphereGeometry(.17, 16, 12), glow('#FFE38A'), b, 0, .06, 0, false); this.mesh(new THREE.CylinderGeometry(.08, .08, .1, 10), M('#9AA3B2'), b, 0, -.13, 0, false); ag.floats.push({ o: b, y: 1.08, amp: .06 }); break; }
      case 'brain': { const b = new THREE.Group(); b.position.set(.62, .55, 0); head.add(b); const m = this.mesh(new THREE.IcosahedronGeometry(.17, 1), new THREE.MeshBasicMaterial({ color: '#FF9BD2' }), b, 0, 0, 0, false); const w = this.mesh(new THREE.IcosahedronGeometry(.23, 1), new THREE.MeshBasicMaterial({ color: '#3DD9A8', wireframe: true, transparent: true, opacity: .7 }), b, 0, 0, 0, false); ag.floats.push({ o: b, y: .55, amp: .05, pulse: w }); break; }
      case 'chat': { const b = new THREE.Group(); b.position.set(.55, .72, 0); head.add(b); this.mesh(rb(.34, .22, .07, .07), glow('#FFFFFF'), b, 0, 0, 0, false); this.mesh(rb(.26, .18, .07, .06), glow('#E1306C'), b, .16, -.24, .02, false); ag.floats.push({ o: b, y: .72, amp: .05 }); break; }
      case 'bolt': { const s = new THREE.Shape(); s.moveTo(.06, .3); s.lineTo(-.12, -.02); s.lineTo(.01, -.02); s.lineTo(-.06, -.3); s.lineTo(.14, .06); s.lineTo(0, .06); s.lineTo(.06, .3); const b = new THREE.Group(); b.position.set(.6, .6, 0); head.add(b); this.mesh(new THREE.ExtrudeGeometry(s, { depth: .06, bevelEnabled: false }), glow('#FFE14D'), b, 0, 0, 0, false); ag.floats.push({ o: b, y: .6, amp: .06 }); break; }
      case 'clipboard': this.mesh(rb(.32, .42, .04, .03), M('#8A6A4A'), hand, 0, .05, .02); this.mesh(rb(.26, .32, .01, .005), M('#F4F1EA'), hand, 0, .02, .045, false); this.mesh(rb(.12, .05, .03, .01), M('#9AA3B2'), hand, 0, .25, .05, false); break;
      case 'tablet': { this.mesh(rb(.4, .28, .04, .03), M('#1B1F27'), hand, 0, .05, .02); const t = this.tex(64, 48, (x) => { x.fillStyle = '#0E1A33'; x.fillRect(0, 0, 64, 48); x.fillStyle = '#5B8CFF'; [14, 22, 18, 30, 38].forEach((v, i) => x.fillRect(6 + i * 11, 44 - v, 7, v)); }); this.mesh(new THREE.PlaneGeometry(.34, .22), new THREE.MeshBasicMaterial({ map: t }), hand, 0, .05, .045, false); break; }
      case 'magnifier': { const r = this.mesh(new THREE.TorusGeometry(.13, .03, 8, 20), M('#C9CFDA', { metalness: .4, roughness: .3 }), hand, .05, .2, .04); this.mesh(new THREE.CircleGeometry(.12, 20), new THREE.MeshBasicMaterial({ color: '#BFE6FF', transparent: true, opacity: .5 }), hand, .05, .2, .04, false); const h = this.mesh(new THREE.CylinderGeometry(.03, .03, .2, 8), M('#3A2A20'), hand, -.02, .02, .04); h.rotation.z = .4; break; }
      case 'folder': this.mesh(rb(.36, .28, .07, .03), M('#D9B26F'), handL, 0, .05, 0); this.mesh(rb(.3, .04, .08, .01), M('#F2795B'), handL, 0, .2, 0, false); break;
      case 'notebook': this.mesh(rb(.28, .34, .06, .03), M('#F4F1EA'), hand, 0, .05, .02); this.mesh(rb(.04, .34, .07, .01), M('#A47BFF'), hand, -.12, .05, .02, false); break;
      case 'phone': { this.mesh(rb(.16, .3, .03, .03), M('#14161B'), hand, 0, .08, .02); this.mesh(new THREE.PlaneGeometry(.13, .25), glow('#C9B6FF'), hand, 0, .08, .037, false); break; }
      case 'pencil': { const p = new THREE.Group(); p.position.set(.05, .1, .05); p.rotation.z = -.5; hand.add(p); this.mesh(new THREE.CylinderGeometry(.05, .05, .7, 6), M('#FFC93C'), p, 0, .2, 0); this.mesh(new THREE.ConeGeometry(.05, .14, 6), M('#F1C9A5'), p, 0, -.22, 0).rotation.z = Math.PI; this.mesh(new THREE.CylinderGeometry(.052, .052, .08, 6), M('#F2795B'), p, 0, .56, 0); break; }
      case 'cards': ['#F2545B', '#E8B84A', '#7EC8F0'].forEach((c, i) => { const m = this.mesh(rb(.2, .28, .02, .02), M(c), hand, (i - 1) * .07, .14, .03 + i * .01); m.rotation.z = (1 - i) * .35; }); break;
      case 'stamp': this.mesh(new THREE.CylinderGeometry(.05, .05, .18, 10), M('#1B1F27'), hand, 0, .16, .04); this.mesh(rb(.24, .09, .2, .03), M('#3DD9A8'), hand, 0, .03, .04); break;
      case 'calendar': { this.mesh(rb(.32, .32, .04, .03), M('#F4F1EA'), hand, 0, .06, .02); this.mesh(rb(.32, .08, .05, .02), M('#E1306C'), hand, 0, .2, .02, false); for (let i = 0; i < 6; i++) this.mesh(new THREE.BoxGeometry(.05, .04, .01), M('#9AA3B2'), hand, -.09 + (i % 3) * .09, .06 - Math.floor(i / 3) * .08, .045, false); break; }
    }
  }
  pose(ag, mode, t, hoverK = 0) {
    const ph = ag.ph;
    ag.legL.rotation.set(0, 0, 0); ag.legR.rotation.set(0, 0, 0); ag.armL.rotation.set(0, 0, 0); ag.armR.rotation.set(0, 0, 0);
    ag.head.rotation.set(0, 0, 0); ag.body.position.y = 0; ag.torso.scale.set(1, 1, 1);
    if (mode === 'work') {
      ag.legL.rotation.x = ag.legR.rotation.x = -Math.PI / 2;
      const k = Math.sin(t * 16 + ph);
      ag.armL.rotation.x = -1.2 + k * .09; ag.armR.rotation.x = -1.2 - k * .09;
      ag.head.rotation.x = .1 + Math.sin(t * 2.2 + ph) * .04; ag.head.rotation.y = Math.sin(t * .5 + ph) * .18;
    } else if (mode === 'walk' || mode === 'carry') {
      const s = Math.sin(t * 9 + ph);
      ag.legL.rotation.x = s * .6; ag.legR.rotation.x = -s * .6;
      if (mode === 'carry') { ag.armL.rotation.x = ag.armR.rotation.x = -1.05; } else { ag.armL.rotation.x = -s * .5; ag.armR.rotation.x = s * .5; }
      ag.body.position.y = Math.abs(Math.cos(t * 9 + ph)) * .07;
    } else if (mode === 'done') {
      const k = Math.abs(Math.sin(t * 6.5));
      ag.body.position.y = k * .38; ag.armL.rotation.z = -2.6 + Math.sin(t * 13) * .15; ag.armR.rotation.z = 2.6 - Math.sin(t * 13) * .15;
      ag.legL.rotation.x = -k * .3; ag.legR.rotation.x = -k * .3;
    } else {
      ag.torso.scale.y = 1 + Math.sin(t * 2 + ph) * .03;
      const look = Math.sin(t * .45 + ph); ag.head.rotation.y = Math.sign(look) * Math.min(1, Math.abs(look) * 1.8) * .55;
      ag.head.rotation.x = Math.sin(t * .3 + ph) * .05;
      ag.armL.rotation.z = -.06; ag.armR.rotation.z = .06; ag.armL.rotation.x = Math.sin(t * 2 + ph) * .04; ag.armR.rotation.x = -Math.sin(t * 2 + ph) * .04;
    }
    if (hoverK > 0) ag.body.position.y += Math.sin(Math.PI * Math.min(1, hoverK)) * .4;
    ag.carry.visible = mode === 'carry';
    ag.check.visible = mode === 'done';
    if (mode === 'done') { const s = .55 + Math.sin(t * 8) * .05; ag.check.scale.set(s, s, 1); }
    ag.floats.forEach(f => { f.o.position.y = f.y + Math.sin(t * 2.4 + ph) * f.amp; if (f.pulse) { const s = 1 + Math.sin(t * 3) * .12; f.pulse.scale.setScalar(s); f.pulse.rotation.y = t * .8; } });
    if (ag.blink) ag.blink.visible = Math.sin(t * 5 + ph) > -.3;
  }
  label(html) {
    const d = document.createElement('div'); d.style.cssText = 'position:absolute;left:0;top:0;width:max-content;will-change:transform'; d.innerHTML = html; this.ov.appendChild(d); return d;
  }
  place(d, v3, w, h, ax = .5, ay = 1, clamp = true) {
    const v = v3.clone().project(this.cam);
    if (v.z > 1) { d.style.display = 'none'; return; }
    d.style.display = '';
    if (!d._sz || d._txt !== d.textContent) { d._txt = d.textContent; d._sz = [d.offsetWidth || 100, d.offsetHeight || 24]; }
    const [bw, bh] = d._sz;
    let px = (v.x + 1) / 2 * w - bw * ax, py = (1 - v.y) / 2 * h - bh * ay;
    if (clamp) { px = Math.max(6, Math.min(w - bw - 6, px)); py = Math.max(6, Math.min(h - bh - 6, py)); }
    d.style.transform = `translate(${px.toFixed(1)}px, ${py.toFixed(1)}px)`;
  }
  destroyBase() {
    this.destroyed = true;
    this.r.setAnimationLoop(null); this.io && this.io.disconnect(); document.removeEventListener('visibilitychange', this.onVis); this.ro && this.ro.disconnect();
    this.ctl && this.ctl.dispose();
    const res = new Set();
    this.scene.traverse(o => {
      if (o.geometry) res.add(o.geometry);
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) { if (!m) continue; res.add(m); for (const v of Object.values(m)) if (v && v.isTexture) res.add(v); }
    });
    if (this.scene.background && this.scene.background.isTexture) res.add(this.scene.background);
    if (this.scene.environment && this.scene.environment.isTexture) res.add(this.scene.environment);
    res.forEach(x => { try { x.dispose(); } catch (e) {} });
    this.r.dispose(); this.r.forceContextLoss && this.r.forceContextLoss();
    this.el.contains(this.r.domElement) && this.el.removeChild(this.r.domElement); this.el.contains(this.ov) && this.el.removeChild(this.ov);
  }
}

// ——— edificio ———
class Edificio extends Base {
  constructor(el, o) {
    super(); this.initBase(el); this.o = o;
    const THREE = T, r = this.r;
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    this.agentShadows = false; this.agents = {}; this.depts = {}; this.hits = []; this.lights = {}; this.lamps = {}; this.walls = {};
    this.cam = new THREE.PerspectiveCamera(32, 1, 1, 700);
    const c = this.ctl = new OC(this.cam, r.domElement);
    Object.assign(c, { enableDamping: true, dampingFactor: .08, enablePan: false, minPolarAngle: .8, maxPolarAngle: 1.45, minAzimuthAngle: -.85, maxAzimuthAngle: .85, rotateSpeed: .5, zoomSpeed: .7, minDistance: 16, maxDistance: 150 });
    c.target.set(-6.5, 7, 0);
    this.hemi = new THREE.HemisphereLight(0xdff0ff, 0x8a8f96, 1.25); this.scene.add(this.hemi);
    const sun = this.sun = new THREE.DirectionalLight(0xfff4e0, 2.1); sun.position.set(30, 55, 45); sun.castShadow = true;
    sun.shadow.mapSize.set(1024, 1024); Object.assign(sun.shadow.camera, { left: -50, right: 40, top: 36, bottom: -16, near: 5, far: 160 }); sun.shadow.bias = -.0006;
    this.scene.add(sun); this.scene.add(sun.target); sun.target.position.set(-10, 0, 0);
    this.build();
    this.r.shadowMap.autoUpdate = false; this.r.shadowMap.needsUpdate = true; this.q = 2; this.ema = 16; this.nf = 0; this.lastNow = performance.now();
    this.applySky(); this.apply();
    this.resize(true);
    this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(el);
    r.setAnimationLoop(this.loop);
    this.ray = new THREE.Raycaster(); this.ptr = new THREE.Vector2();
    this.hoverLbl = this.label('<div style="display:flex;align-items:center;gap:6px;padding:5px 12px 5px 5px;border-radius:999px;background:#0B0D12;color:#F4F1EA;font-size:13px;font-weight:700;white-space:nowrap;box-shadow:0 8px 20px rgba(0,0,0,.35);border:1px solid #232A38"><span data-c style="width:18px;height:18px;border-radius:6px"></span><span data-n></span></div>');
    this.hoverLbl.style.display = 'none';
    this.onDown = (e) => { this.down = [e.clientX, e.clientY]; };
    this.onUp = (e) => {
      if (!this.down || Math.hypot(e.clientX - this.down[0], e.clientY - this.down[1]) > 6) return;
      const ag = this.pick(e); if (ag && this.o.onAgent) this.o.onAgent(this.info(ag));
    };
    this.onMove = (e) => {
      const ag = this.pick(e); r.domElement.style.cursor = ag ? 'pointer' : 'grab';
      if (ag !== this.hover) { this.hover = ag; if (ag) ag.hoverT = this.clock.getElapsedTime(); }
    };
    this.onLeave = () => { this.hover = null; };
    r.domElement.addEventListener('pointerdown', this.onDown); r.domElement.addEventListener('pointerup', this.onUp); r.domElement.addEventListener('pointermove', this.onMove); r.domElement.addEventListener('pointerleave', this.onLeave);
    this.nextDemo = 4;
  }
  info(ag) {
    const d = DEPTS[ag.a.dept], on = this.deptOn(ag.a);
    return { id: ag.a.id, name: ag.a.name, dept: d.name, group: d.group, color: d.color, prop: ag.a.propName, task: ag.state === 'path' ? 'Llevando trabajo a otro piso' : on ? (window.__coReal ? 'Trabajando en tu pedido' : ag.a.task) : (window.__coReal ? 'Esperando encargo' : 'Descansando'), steps: ag.a.steps };
  }
  deptOn(a) { const f = (this.o.floors || []).find(x => x.k === DEPTS[a.dept].group); return f ? f.on : true; }
  pick(e) {
    const b = this.r.domElement.getBoundingClientRect();
    this.ptr.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
    this.ray.setFromCamera(this.ptr, this.cam);
    const hit = this.ray.intersectObjects(this.hits, false)[0];
    return hit ? this.agents[hit.object.userData.id] : null;
  }
  desk(g, x, y, group) {
    const wood = this.M('#9A7653'), dark = this.M('#2C313B');
    this.mesh(this.rb(2, .1, .9, .03), wood, g, x, y + .74, -1.15);
    this.box(.08, .7, .8, dark, x - .92, y, -1.15, false, g); this.box(.08, .7, .8, dark, x + .92, y, -1.15, false, g);
    this.mesh(this.rb(.62, .04, .42, .02), this.M('#C9CFDA', { metalness: .3 }), g, x, y + .81, -1.05, false);
    const lid = this.mesh(this.rb(.62, .42, .03, .02), this.M('#C9CFDA', { metalness: .3 }), g, x, y + 1.02, -.88, false); lid.rotation.x = .25;
    const dot = this.mesh(new T.CircleGeometry(.06, 16), this.B('#3a3f4a'), g, x, y + 1.03, -.86, false); dot.rotation.x = .25;
    (this.lamps[group] = this.lamps[group] || []).push(dot);
    this.mesh(this.rb(.64, .08, .6, .03), dark, g, x, y + .42, -2.15, false);
    this.mesh(this.rb(.64, .72, .08, .03), dark, g, x, y + .78, -2.5, false);
    this.box(.06, .38, .06, dark, x, y, -2.15, false, g);
  }
  plant(g, x, y, z) {
    this.mesh(new T.CylinderGeometry(.28, .22, .5, 10), this.M('#D9D2C5'), g, x, y + .25, z);
    this.mesh(new T.IcosahedronGeometry(.55, 0), this.M('#4F9A4C', { flatShading: true }), g, x, y + 1, z);
  }
  addAgent(id, x, y, group) {
    const a = AGENTS.find(q => q.id === id);
    const ag = this.makeAgent(a, this.scene);
    ag.home = new T.Vector3(x, y, -2.1); ag.g.position.copy(ag.home); ag.g.rotation.y = 0; ag.group = group; ag.state = 'home';
    const hit = new T.Mesh(new T.BoxGeometry(1.1, 2.2, 1.1), new T.MeshBasicMaterial({ visible: false })); hit.position.y = 1.1; hit.userData.id = id; ag.g.add(hit); this.hits.push(hit);
    this.agents[id] = ag; return ag;
  }
  wallTex(kind) {
    return this.tex(256, 128, (x, w, h) => {
      x.fillStyle = '#12161F'; x.fillRect(0, 0, w, h);
      if (kind === 'estrategia') { for (let i = 0; i < 14; i++) { const v = 18 + Math.abs(Math.sin(i * 1.7)) * 70 + i * 2; x.fillStyle = i === 10 ? '#FFD27A' : '#5B8CFF'; x.fillRect(14 + i * 17, h - 12 - v, 11, v); } }
      else if (kind === 'produccion') { x.fillStyle = '#2a3344'; x.fillRect(12, 10, 150, 80); ['#7EC8F0', '#E8B84A', '#3DD9A8', '#F2545B'].forEach((c, i) => { x.fillStyle = c; x.fillRect(12 + i * 40, 98, 34 + (i % 2) * 12, 8); x.fillRect(30 + i * 34, 110, 28, 8); }); x.fillStyle = '#F4F1EA'; x.fillRect(176, 10, 68, 80); }
      else if (kind === 'ideas') { ['#FFD27A', '#A47BFF', '#F2795B', '#7EC8F0', '#3DD9A8', '#FFD27A', '#C9B6FF', '#F2795B'].forEach((c, i) => { x.fillStyle = c; x.fillRect(14 + (i % 4) * 60, 14 + Math.floor(i / 4) * 56 + (i % 2) * 6, 44, 40); }); }
      else { for (let i = 0; i < 4; i++) { x.fillStyle = '#3DD9A8'; x.beginPath(); x.arc(30, 22 + i * 28, 9, 0, 7); x.fill(); x.fillStyle = '#3a4252'; x.fillRect(50, 17 + i * 28, 150 - i * 20, 10); } }
    });
  }
  towerFloor(dept, i, W, D) {
    const g = new T.Group(); this.scene.add(g);
    const y = i * FH, ys = y + .34, color = DEPTS[dept].color;
    this.box(W, .34, D + .5, this.M('#5D5550'), 0, y, .25, true, g);
    this.box(W, .09, .06, this.B(color), 0, y + .13, D / 2 + .53, false, g);
    this.box(W - .1, .02, D - .1, this.M('#E3E6EA'), 0, ys, 0, false, g);
    this.box(W, FH - .34, .3, this.M('#F2F3F5'), 0, ys, -D / 2 + .15, true, g);
    this.box(W, .14, .04, this.M(color), 0, ys + 2.45, -D / 2 + .32, false, g);
    const rw = W / 3, glass = this.M('#CFE6F5', { transparent: true, opacity: .22, depthWrite: false });
    const wt = this.wallTex(dept);
    ROOMS[dept].forEach((id, r) => {
      const rx = -W / 2 + rw * (r + .5);
      if (r > 0) this.box(.06, FH - .34, D - 3.6, glass, -W / 2 + rw * r, ys, -1.8, false, g);
      const lamp = this.box(rw * .45, .04, 1.1, this.B('#3a3f4a'), rx, y + FH - .06, -.6, false, g); (this.lamps[dept] = this.lamps[dept] || []).push(lamp);
      const scr = this.box(rw * .52, 1.3, .05, new T.MeshBasicMaterial({ map: wt }), rx, ys + 1.05, -D / 2 + .33, false, g); (this.walls[dept] = this.walls[dept] || []).push(scr);
      if (id) { this.desk(g, rx, ys, dept); this.addAgent(id, rx, ys, dept); }
      else {
        const holo = new T.Group(); holo.position.set(rx, ys + 1.7, -1.6); g.add(holo);
        this.mesh(new T.CylinderGeometry(.9, 1.05, .25, 24), this.M('#2C313B'), g, rx, ys + .12, -1.6);
        this.mesh(new T.IcosahedronGeometry(.75, 1), new T.MeshBasicMaterial({ color: '#3DD9A8', wireframe: true }), holo, 0, 0, 0, false);
        this.mesh(new T.IcosahedronGeometry(.45, 1), new T.MeshBasicMaterial({ color: '#FF9BD2' }), holo, 0, 0, 0, false);
        this.holo = holo;
      }
      if (r === 0) this.plant(g, -W / 2 + .8, ys, -D / 2 + 1);
    });
    const pl = new T.PointLight(0xffd9a0, 0, 16, 1.6); pl.position.set(0, y + FH - .6, 1); g.add(pl); (this.lights[dept] = this.lights[dept] || []).push(pl);
  }
  build() {
    const THREE = T, s = this.scene;
    // terreno y ciudad
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), this.M('#A9AFB6')); ground.rotation.x = -Math.PI / 2; ground.position.y = -.32; ground.receiveShadow = true; s.add(ground);
    this.box(58, .3, 15, this.M('#3A3E46'), -11, -.3, .2);
    this.box(34, .34, 2, this.M('#6DBB5F'), -14, -.32, 8.7);
    this.box(200, .2, 3, this.M('#C4C8CE'), -10, -.32, 11.4);
    this.box(260, .1, 8, this.M('#4A4E57'), -10, -.32, 17);
    for (let x = -120; x < 110; x += 7) this.box(3, .12, .25, this.M('#EEF0F2'), x, -.31, 17, false);
    this.box(200, .2, 3, this.M('#C4C8CE'), -10, -.32, 22.6);
    let seed = 7; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
    const grays = ['#A7B3C0', '#B3BECA', '#9EAAB7', '#BAC4CF'];
    for (let i = 0; i < 70; i++) {
      const x = -170 + rnd() * 330, z = -45 - rnd() * 120;
      const w = 8 + rnd() * 12, d = 8 + rnd() * 10, hh = 10 + rnd() * (Math.abs(x + 6) < 40 ? 18 : 34);
      this.box(w, hh, d, this.M(grays[i % 4], { flatShading: true }), x, -.3, z, i % 3 === 0);
    }
    for (let i = 0; i < 14; i++) { const side = i % 2 ? 1 : -1; this.box(9 + rnd() * 6, 8 + rnd() * 14, 9, this.M(grays[(i + 1) % 4]), -6 + side * (58 + rnd() * 50), -.3, -16 + rnd() * 14, false); }
    const trunk = this.M('#7A5A3E'), leaf = [this.M('#5FAE5A', { flatShading: true }), this.M('#4F9A4C', { flatShading: true }), this.M('#6CBD66', { flatShading: true })];
    const tree = (x, z, sc = 1) => { this.mesh(new THREE.CylinderGeometry(.14 * sc, .18 * sc, 1.2 * sc, 6), trunk, s, x, .6 * sc - .02, z); this.mesh(new THREE.IcosahedronGeometry(1 * sc, 0), leaf[Math.floor(rnd() * 3)], s, x, 1.6 * sc, z); };
    for (let x = -30; x <= 2; x += 4.5) tree(x, 8.7, .85);
    for (let x = -70; x < 60; x += 9) { if (x > -38 && x < 22) continue; tree(x + rnd() * 3, 9 + rnd() * 2); }
    for (let x = -80; x < 70; x += 10) tree(x + rnd() * 4, 24 + rnd() * 2, 1.1);
    [[16, -3], [19, 4], [22, 0], [-38, -1], [-39, 5]].forEach(([x, z]) => tree(x, z, 1.1));
    // nubes
    this.clouds = [];
    for (let i = 0; i < 7; i++) {
      const c = new THREE.Group(); c.position.set(-140 + i * 42 + rnd() * 20, 38 + rnd() * 16, -70 + rnd() * 40); s.add(c);
      const m = this.M('#FFFFFF', { roughness: 1 });
      [[0, 0, 0, 7, 3.2, 4], [4, 1, 0, 5, 3.6, 4], [-4, .4, .5, 4.6, 2.6, 3.6], [1.5, 2.2, 0, 4, 2.6, 3.4]].forEach(([x, y, z, w, h, d]) => this.mesh(this.rb(w, h, d, 1.2), m, c, x, y, z, false));
      c.userData.sp = .4 + rnd() * .5; this.clouds.push(c);
    }
    // torre: Calidad, Producción, Ideas y guiones, Estrategia
    const W = 22, D = 10;
    ['calidad', 'produccion', 'ideas', 'estrategia'].forEach((k, i) => this.towerFloor(k, i, W, D));
    const brick = this.M('#B4553D'), wall = this.M('#F2F3F5');
    this.box(.3, 4 * FH, D, wall, W / 2 - .15, 0, 0);
    this.sideWins = [];
    for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) { const w = this.box(.05, 1.2, 1.6, this.B('#3a3f4a'), W / 2 + .01, i * FH + 1.1, -3 + j * 3, false); w.userData.dept = ['calidad', 'produccion', 'ideas', 'estrategia'][i]; this.sideWins.push(w); }
    this.box(.7, 4 * FH + .5, .7, brick, W / 2 - .2, -.1, D / 2 + .2);
    // azotea: Dirección
    const ry = 4 * FH;
    this.box(W, .4, D + .5, this.M('#5D5550'), 0, ry, .25);
    this.box(W, .09, .06, this.B(DEPTS.direccion.color), 0, ry + .15, D / 2 + .53, false);
    this.box(W - .2, .02, D - .2, this.M('#C9B79C'), 0, ry + .4, 0, false);
    const glass = this.M('#CFE6F5', { transparent: true, opacity: .3, depthWrite: false });
    this.box(W, 1, .08, glass, 0, ry + .4, D / 2 + .3, false);
    this.box(.08, 1, D, glass, W / 2 - .1, ry + .4, 0, false);
    const g = new THREE.Group(); s.add(g);
    ROOMS.direccion.forEach((id, r) => { const rx = -W / 3 + r * W / 3; this.desk(g, rx, ry + .4, 'direccion'); this.addAgent(id, rx, ry + .4, 'direccion'); });
    this.plant(s, -10, ry + .4, 3.6); this.plant(s, 10, ry + .4, 3.6);
    const pl = new THREE.PointLight(0xffd9a0, 0, 18, 1.6); pl.position.set(0, ry + 3, 1); s.add(pl); this.lights.direccion = [pl];
    this.box(.3, 3.6, .3, this.M('#2C313B'), -6.5, ry + .4, -4.2); this.box(.3, 3.6, .3, this.M('#2C313B'), 6.5, ry + .4, -4.2);
    this.roofY = ry;
    // núcleo con ascensor
    const cx = this.coreX = -13, H = 5 * FH;
    this.box(4, H, 8, this.M('#3D5870', { transparent: true, opacity: .45, roughness: .2, depthWrite: false }), cx, 0, -.5, false);
    this.box(.5, H + .4, .6, brick, cx - 2, -.1, 3.6); this.box(.5, H + .4, .6, brick, cx + 2, -.1, 3.6);
    for (let i = 0; i <= 5; i++) if (i !== 0) this.box(4.2, .2, 8.2, this.M('#2F3A48', { transparent: true, opacity: .8 }), cx, i * FH - .1, -.5, false);
    this.box(4.6, .6, 8.6, this.M('#2F3A48'), cx, H, -.5);
    const cab = this.cab = new THREE.Group(); cab.position.set(cx, 0, .2); s.add(cab);
    const cabM = this.M('#EFE6CF');
    this.mesh(this.rb(2.6, .14, 2.6, .04), cabM, cab, 0, .07, 0); this.mesh(this.rb(2.6, .14, 2.6, .04), cabM, cab, 0, 2.55, 0);
    [[-1.2, -1.2], [1.2, -1.2], [-1.2, 1.2], [1.2, 1.2]].forEach(([x, z]) => this.mesh(new THREE.BoxGeometry(.1, 2.5, .1), this.M('#C9B994'), cab, x, 1.3, z, false));
    // ala de redes: Instagram, TikTok, YouTube (2 pisos)
    const WW = 18, wcx = -15 - WW / 2, cw = WW / 3, WD = 9;
    for (let f = 0; f < 2; f++) {
      const y = f * FH, ys = y + .34;
      this.box(WW, .34, WD + .5, this.M('#5D5550'), wcx, y, .25);
      this.box(WW - .1, .02, WD - .1, this.M('#E3E6EA'), wcx, ys, 0, false);
      this.box(WW, FH - .34, .3, this.M('#F2F3F5'), wcx, ys, -WD / 2 + .15);
      ['instagram', 'tiktok', 'youtube'].forEach((n, c) => {
        const x = wcx - WW / 2 + cw * (c + .5), col = DEPTS[n].color;
        if (f === 0) this.box(cw, .09, .06, this.B(col), x, y + .13, WD / 2 + .53, false);
        if (c > 0) this.box(.06, FH - .34, WD - 3.6, glass, wcx - WW / 2 + cw * c, ys, -1.8, false);
        const lamp = this.box(cw * .45, .04, 1.1, this.B('#3a3f4a'), x, y + FH - .06, -.6, false); (this.lamps.redes = this.lamps.redes || []).push(lamp);
        if (f === 1) {
          this.box(cw * .66, 2.2, .06, this.M(col, { roughness: .5 }), x, ys + .2, -WD / 2 + .35, false);
          const ring = this.mesh(new THREE.TorusGeometry(.42, .06, 8, 28), this.B('#3a3f4a'), this.scene, x + 1.2, ys + 1.75, .4, false); this.lamps.redes.push(ring);
          this.box(.06, 1.4, .06, this.M('#2C313B'), x + 1.2, ys, .4, false);
          this.box(.42, .3, .32, this.M('#1B1F27'), x - 1.1, ys + 1.3, .6, false); this.box(.05, 1.1, .05, this.M('#2C313B'), x - 1.1, ys, .6, false);
        } else {
          this.box(cw * .7, .14, .04, this.M(col), x, ys + 2.45, -WD / 2 + .32, false);
          const ids = n === 'instagram' ? ['gerente', 'community'] : n === 'tiktok' ? ['viralidad'] : ['actualizaciones'];
          const g2 = new THREE.Group(); this.scene.add(g2);
          ids.forEach((id, k) => { const ax = ids.length === 2 ? x + (k ? 1.25 : -1.25) : x; this.desk(g2, ax, ys, 'redes'); this.addAgent(id, ax, ys, 'redes'); });
        }
      });
      const pl2 = new THREE.PointLight(0xffd9a0, 0, 16, 1.6); pl2.position.set(wcx, y + FH - .6, 1); s.add(pl2); (this.lights.redes = this.lights.redes || []).push(pl2);
    }
    this.box(.3, 2 * FH, WD, wall, wcx - WW / 2 + .15, 0, 0);
    this.box(.7, 2 * FH + .5, .7, brick, wcx - WW / 2 + .2, -.1, WD / 2 + .2);
    this.box(WW, .4, WD + .5, this.M('#5D5550'), wcx, 2 * FH, .25);
    const LOGO = {"instagram":"M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077","tiktok":"M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z","youtube":"M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"};
    [['Instagram', 'instagram'], ['TikTok', 'tiktok'], ['YouTube', 'youtube']].forEach(([n, key], i) => {
      const t = this.tex(512, 128, (x, w, h) => {
        x.fillStyle = '#141414'; x.beginPath(); x.roundRect(4, 4, w - 8, h - 8, 22); x.fill();
        x.strokeStyle = 'rgba(255,255,255,.14)'; x.lineWidth = 2; x.stroke();
        const P = new Path2D(LOGO[key]), S = 72 / 24, ox = 26, oy = 28;
        const draw = (fill, dx = 0, dy = 0) => { x.save(); x.translate(ox + dx, oy + dy); x.scale(S, S); x.fillStyle = fill; x.fill(P); x.restore(); };
        if (key === 'instagram') { const gr = x.createLinearGradient(ox, oy + 72, ox + 72, oy); gr.addColorStop(0, '#FEDA75'); gr.addColorStop(.3, '#FA7E1E'); gr.addColorStop(.55, '#D62976'); gr.addColorStop(.8, '#962FBF'); gr.addColorStop(1, '#4F5BD5'); draw(gr); }
        else if (key === 'tiktok') { draw('#25F4EE', -2.5, -2); draw('#FE2C55', 2.5, 2); draw('#FFFFFF'); }
        else { x.fillStyle = '#FFFFFF'; x.fillRect(ox + 22, oy + 22, 30, 28); draw('#FF0000'); }
        x.fillStyle = '#fff'; x.font = "700 50px 'Inter', sans-serif"; x.textBaseline = 'middle'; x.fillText(n, 118, 66);
      });
      const sx = wcx - WW / 2 + cw * (i + .5);
      const p = new THREE.Mesh(new THREE.PlaneGeometry(5.2, 1.3), new THREE.MeshBasicMaterial({ map: t, transparent: true })); p.position.set(sx, 2 * FH + 1.7, 3.8); s.add(p);
      this.box(.12, 1.1, .12, this.M('#2C313B'), sx - 1.8, 2 * FH + .4, 3.7, false); this.box(.12, 1.1, .12, this.M('#2C313B'), sx + 1.8, 2 * FH + .4, 3.7, false);
    });
    // café
    this.box(6, 3, 5, this.M('#CFE6F5', { transparent: true, opacity: .35, depthWrite: false }), 17, 0, 1.5, false);
    this.box(6.6, .3, 5.6, this.M('#2F3A48'), 17, 3, 1.5);
    this.box(6.6, .5, .3, this.M('#E8B84A'), 17, 2.5, 4.3, false);
    this.signMesh = null; /* sin letrero: la marca va arriba en la barra */
    // globitos por departamento
    this.bubbles = {};
    Object.keys(LEAD).forEach(k => {
      const b = this.label('<button type="button" style="pointer-events:auto;cursor:pointer;border:0;padding:0;background:none;font:inherit"><span style="display:flex;align-items:center;gap:6px;padding:4px 12px 4px 4px;border-radius:999px;background:rgba(26,32,48,.94);border:1px solid #2E3646;color:#F4F1EA;font-size:12px;font-weight:700;white-space:nowrap;box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 8px 24px rgba(0,0,0,.35)"><span data-n style="padding:3px 9px;border-radius:999px;font-size:12px;color:#0B0D12"></span><span data-t></span></span></button>');
      b.querySelector('button').addEventListener('click', () => { const ag = this.agents[LEAD[k]]; this.o.onDept && this.o.onDept(k, ag ? this.info(ag) : null); });
      this.bubbles[k] = b;
    });
  }
  drawSign() {
    return; // sin letrero: la marca solo va en la barra de arriba
    const acc = this.o.accent || '#E8B84A';
    if (this.signAcc === acc) return; this.signAcc = acc;
    const t = this.tex(1024, 320, (x, w, h) => {
      x.textAlign = 'center';
      x.font = '170px "DM Serif Display", serif'; x.lineWidth = 14; x.strokeStyle = 'rgba(40,28,8,.9)'; const _M = (window.__coMotor && window.__coMotor.marca) || '', _S = window.__coMotor && window.__coMotor.ok ? 'K & C O' : 'S O N R I S A S'; x.strokeText(_M, w / 2, 190); x.fillStyle = acc; x.fillText(_M, w / 2, 190);
      x.font = '700 54px "Plus Jakarta Sans", sans-serif'; x.fillStyle = '#ffffff'; x.lineWidth = 8; x.strokeText(_S, w / 2, 278); x.fillText(_S, w / 2, 278);
    });
    if (this.signMesh) { this.signMesh.material.map.dispose(); this.signMesh.material.map = t; this.signMesh.material.needsUpdate = true; }
    else { this.signMesh = new T.Mesh(new T.PlaneGeometry(14, 4.4), new T.MeshBasicMaterial({ map: t, transparent: true })); this.signMesh.position.set(0, this.roofY + 3.9, -4.1); this.scene.add(this.signMesh); }
  }
  applySky() {
    const k = this.o.sky || (this.o.night ? 'noche' : 'manana'); if (this.skyK === k) return; this.skyK = k; const n = k === 'noche';
    const P = {
      manana: { a: '#5FA8E8', b: '#CFE8FA', fog: '#9CC9EE', fn: 170, ff: 420, hc: '#EAF3FF', hg: '#3B4A5C', hi: 1.15, si: 2.2, sc: '#FFF4E0', sp: [40, 60, 50] },
      tarde: { a: '#1E3A6E', b: '#3E5E96', fog: '#2A4475', fn: 150, ff: 380, hc: '#C9D8F5', hg: '#2A3045', hi: .9, si: 1.9, sc: '#FFB878', sp: [70, 22, 30] },
      noche: { a: '#0A1430', b: '#1A2A55', fog: '#0E1A3A', fn: 120, ff: 340, hc: '#B4C6F0', hg: '#1A2236', hi: .7, si: .75, sc: '#9FB4E0', sp: [30, 55, 45] }
    }[k] || {};
    if (this.scene.background) this.scene.background.dispose();
    this.scene.background = this.tex(4, 256, (x, w, h) => { const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, k === 'manana' ? P.a : '#000000'); g.addColorStop(.22, P.a); g.addColorStop(1, P.b); x.fillStyle = g; x.fillRect(0, 0, w, h); });
    this.scene.fog = new T.Fog(P.fog, P.fn, P.ff);
    this.hemi.color.set(P.hc); this.hemi.groundColor.set(P.hg); this.hemi.intensity = P.hi; this.sun.intensity = P.si;
    this.sun.color.set(P.sc); this.sun.position.set(P.sp[0], P.sp[1], P.sp[2]);
    if (this.r && this.r.shadowMap) this.r.shadowMap.needsUpdate = true;
    this.clouds && this.clouds.forEach(c => c.visible = !n);
    this.applied = null;
  }
  apply() {
    const sig = JSON.stringify(this.o.floors) + this.skyN + this.o.accent; if (this.applied === sig) return; this.applied = sig;
    const n = this.skyN, on = {};
    (this.o.floors || []).forEach(f => on[f.k] = f);
    const lampOn = this.B('#FFF4D6'), lampOff = this.B('#2A2F3A'), dotOn = this.B('#7EC8F0');
    Object.keys(this.lamps).forEach(k => { const f = on[k] || { on: true }; this.lamps[k].forEach(l => l.material = f.on ? (l.geometry.type === 'CircleGeometry' ? dotOn : lampOn) : lampOff); });
    Object.keys(this.walls).forEach(k => { const f = on[k] || { on: true }; const dc = (DEPTS[k] && DEPTS[k].color) || '#E1306C'; this.walls[k].forEach(w => w.material.color.set(f.on ? (n ? new T.Color(dc).lerp(new T.Color('#FFFFFF'), .55) : '#FFF8EE') : '#2A2F3A')); });
    Object.keys(this.lights).forEach(k => { const f = on[k] || { on: true }; this.lights[k].forEach(l => l.intensity = n && f.on ? 22 : 0); });
    this.sideWins.forEach(w => { const f = on[w.userData.dept] || { on: true }; const dc = (DEPTS[w.userData.dept] && DEPTS[w.userData.dept].color) || '#FFD27A'; w.material = f.on ? this.B(n ? dc : '#FFD27A') : this.B('#2A2F3A'); });
    Object.keys(this.bubbles).forEach(k => {
      const f = on[k] || { on: true, name: k, b: '' }, b = this.bubbles[k];
      const nEl = b.querySelector('[data-n]'), tEl = b.querySelector('[data-t]');
      nEl.textContent = f.name || k; nEl.style.background = f.on ? (k === 'redes' ? '#E9457F' : DEPTS[k].color) : '#3A4252'; nEl.style.color = f.on ? '#0B0D12' : '#C9CFDA';
      const txt = f.on ? (f.b || 'Trabajando') : libre(k); this.changed = this.changed || {}; if (b._last !== undefined && b._last !== txt) this.changed[k] = performance.now(); b._last = txt;
      tEl.textContent = txt; tEl.style.color = f.on ? '#F4F1EA' : '#9AA3B2';
    });
  }
  nav(dir) {
    const c = this.ctl, cam = this.cam, T3 = this.T || T; if (!c) return;
    const off = cam.position.clone().sub(c.target);
    if (dir === 'in' || dir === 'out') { const d = off.length() * (dir === 'in' ? .85 : 1.18); off.setLength(Math.max(c.minDistance, Math.min(c.maxDistance, d))); cam.position.copy(c.target).add(off); c.update(); return; }
    const step = off.length() * .08, right = new T3.Vector3().setFromMatrixColumn(cam.matrix, 0).setY(0).normalize();
    const mv = dir === 'up' ? new T3.Vector3(0, step, 0) : dir === 'down' ? new T3.Vector3(0, -step, 0) : right.multiplyScalar(dir === 'left' ? -step : step);
    const nt = c.target.clone().add(mv); nt.y = Math.max(-2, Math.min(30, nt.y)); nt.x = Math.max(-45, Math.min(35, nt.x));
    const d = nt.clone().sub(c.target); c.target.copy(nt); cam.position.add(d); c.update();
  }
  update(o) { this.o = o; this.drawSign(); this.applySky(); this.apply(); }
  // caminar por el ascensor hasta otro piso y entregar una carpeta
  handoff(fromId, toId) {
    const A = this.agents[fromId], B = this.agents[toId]; if (!A || !B || A.state === 'path' || A === B) return false;
    const V = (x, y, z) => new T.Vector3(x, y, z), cx = this.coreX, cz = 2.7;
    const ax = A.home.x + 1.25, bx = B.home.x + 1.25;
    const p = [V(ax, A.home.y, -2.1), V(ax, A.home.y, cz), V(cx, A.home.y, cz), V(cx, A.home.y, .2)];
    if (B.home.y !== A.home.y) p.push(Object.assign(V(cx, B.home.y, .2), { ride: true }));
    p.push(V(cx, B.home.y, cz), V(bx, B.home.y, cz), Object.assign(V(bx, B.home.y, -1.85), { give: true }));
    const back = [V(bx, B.home.y, cz), V(cx, B.home.y, cz), V(cx, B.home.y, .2)];
    if (B.home.y !== A.home.y) back.push(Object.assign(V(cx, A.home.y, .2), { ride: true }));
    back.push(V(cx, A.home.y, cz), V(ax, A.home.y, cz), V(ax, A.home.y, -2.1), Object.assign(A.home.clone(), { end: true }));
    A.path = p.concat(back); A.state = 'path'; A.carrying = true; A.target = B; A.wait = 0;
    return true;
  }
  stepAgent(ag, dt, t) {
    if (ag.state !== 'path') return;
    if (ag.wait > 0) { ag.wait -= dt; ag.mode = 'done'; if (ag.wait <= 0) { ag.carrying = false; } return; }
    const tgt = ag.path[0]; if (!tgt) { ag.state = 'home'; return; }
    const pos = ag.g.position, d = tgt.clone().sub(pos), dist = d.length();
    const sp = tgt.ride ? 3.2 : 2.8, step = sp * dt;
    if (tgt.ride) { ag.mode = 'idle'; ag.g.rotation.y = Math.PI * 0; this.riding = ag; }
    else { ag.mode = ag.carrying ? 'carry' : 'walk'; if (Math.hypot(d.x, d.z) > .01) ag.g.rotation.y = Math.atan2(d.x, d.z); }
    if (dist <= step) {
      pos.copy(tgt); ag.path.shift();
      if (tgt.give) { ag.wait = 1.8; ag.g.rotation.y = -Math.PI / 2; if (ag.target) ag.target.nod = t; }
      if (tgt.end) { ag.state = 'home'; ag.g.rotation.y = 0; }
      if (tgt.ride && this.riding === ag) this.riding = null;
    } else pos.addScaledVector(d, step / dist);
  }
  resize(first) {
    const w = this.el.clientWidth || 1, h = this.el.clientHeight || 1;
    this.r.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix();
    const bucket = Math.round(w / h * 4);
    if (first || this.bucket !== bucket) {
      this.bucket = bucket;
      const asp = w / h, dist = Math.min(150, 58 / Math.pow(Math.min(1, asp / 1.5), .6));
      const az = .14, pol = 1.42, t = this.ctl.target;
      this.cam.position.set(t.x + Math.sin(az) * Math.sin(pol) * dist, t.y + Math.cos(pol) * dist, t.z + Math.cos(az) * Math.sin(pol) * dist);
      this.ctl.update();
    }
  }
  frame() {
    const now = performance.now(), real = now - this.lastNow; this.lastNow = now; this.nf++;
    this.ema = this.ema * .9 + real * .1;
    if (this.nf > 6 && this.q === 2 && this.ema > 45) { this.q = 1; this.r.setPixelRatio(1); this.r.shadowMap.enabled = false; this.scene.traverse(o => { if (o.material) o.material.needsUpdate = true; }); this.resize(); }
    else if (this.nf > 14 && this.q === 1 && this.ema > 90) { this.q = 0; this.r.setPixelRatio(.6); this.resize(); }
    if (this.q === 0 && this.nf % 2) return;
    if (this.nf % 30 === 0) this.r.shadowMap.needsUpdate = true;
    const dt = Math.min(.05, this.clock.getDelta()), t = this.clock.elapsedTime, mv = !this.reduce;
    const on = {}; (this.o.floors || []).forEach(f => on[f.k] = f.on);
    if (mv) {
      const anyWalking = Object.values(this.agents).some(a => a.state === 'path');
      if (t > this.nextDemo && !anyWalking) {
        this.nextDemo = t + 9;
        const pairs = CHAIN.filter(([a]) => on[this.agents[a].group] !== false);
        if (pairs.length) { const [a, b] = pairs[Math.floor(t) % pairs.length]; this.handoff(a, b); }
      }
    }
    for (const id in this.agents) {
      const ag = this.agents[id];
      if (ag.state === 'path' && mv) this.stepAgent(ag, dt, t);
      if (ag.state !== 'path') ag.mode = on[ag.group] === false ? 'idle' : 'work';
      if (ag.nod && t - ag.nod < 1.2 && ag.state !== 'path') ag.mode = 'done';
      const hk = ag.hoverT != null && this.hover === ag ? (t - ag.hoverT) / .45 : 0;
      this.pose(ag, mv ? ag.mode : (ag.mode === 'work' ? 'work' : 'idle'), mv ? t : 0, hk > 0 && hk < 1 ? hk : 0);
    }
    if (this.holo && mv) { this.holo.rotation.y = t * .6; const s = 1 + Math.sin(t * 2.6) * .08; this.holo.scale.setScalar(s); this.holo.position.y = this.holo.position.y; }
    if (mv) {
      if (this.riding) this.cab.position.y = this.riding.g.position.y - .14;
      this.clouds.forEach(c => { c.position.x += c.userData.sp * dt; if (c.position.x > 160) c.position.x = -160; });
    }
    this.ctl.update(); this.r.render(this.scene, this.cam);
    const w = this.el.clientWidth, h = this.el.clientHeight, small = w < 500;
    const v = new T.Vector3();
    const nowMs = performance.now(), recent = Object.keys(this.changed || {}).filter(k => nowMs - this.changed[k] < 8000);
    const items = [];
    for (const k in this.bubbles) {
      const lead = this.agents[LEAD[k]], b = this.bubbles[k];
      const tEl = b.querySelector('[data-t]'); const want = small ? 'none' : ''; if (tEl.style.display !== want) { tEl.style.display = want; b._sz = null; }
      const show = !small || k === 'direccion' || recent.includes(k);
      if (!show) { b.style.display = 'none'; continue; }
      v.copy(lead.g.position); v.y += 2.5; v.project(this.cam);
      if (v.z > 1) { b.style.display = 'none'; continue; }
      b.style.display = '';
      if (!b._sz) b._sz = [b.offsetWidth || 120, b.offsetHeight || 28];
      const [bw, bh] = b._sz;
      items.push({ b, bw, bh, px: Math.max(6, Math.min(w - bw - 6, (v.x + 1) / 2 * w - bw / 2)), py: (1 - v.y) / 2 * h - bh });
    }
    items.sort((p, q) => q.py - p.py);
    const placed = [];
    items.forEach(it => {
      let moved = true, guard = 0;
      while (moved && guard++ < 12) { moved = false; for (const p of placed) { if (it.px < p.px + p.bw + 4 && p.px < it.px + it.bw + 4 && it.py < p.py + p.bh + 4 && p.py < it.py + it.bh + 4) { it.py = p.py - it.bh - 4; moved = true; } } }
      it.py = Math.max(6, Math.min(h - it.bh - 6, it.py)); placed.push(it);
      it.b.style.transform = `translate(${it.px.toFixed(1)}px, ${it.py.toFixed(1)}px)`;
    });
    if (this.hover) {
      const ag = this.hover, l = this.hoverLbl; l.style.display = '';
      if (l.dataset.id !== ag.a.id) { l.dataset.id = ag.a.id; l.querySelector('[data-n]').textContent = ag.a.name; l.querySelector('[data-c]').style.background = DEPTS[ag.a.dept].color; }
      v.copy(ag.g.position); v.y += 3.1; this.place(l, v, w, h, .5, 1);
    } else this.hoverLbl.style.display = 'none';
  }
  destroy() { this.destroyBase(); }
}

// ——— hoja de personajes y estados ———
class Hoja extends Base {
  constructor(el, o) {
    super(); this.started = false; this.initBase(el); this.o = o || {}; const THREE = T;
    this.scene.background = new THREE.Color('#0B0D12');
    this.scene.add(new THREE.HemisphereLight(0xeef3ff, 0x1a1e27, 1.6));
    const d = new THREE.DirectionalLight(0xffffff, 1.6); d.position.set(-6, 10, 12); this.scene.add(d);
    const rim = new THREE.DirectionalLight(0xE8B84A, .8); rim.position.set(8, 4, -6); this.scene.add(rim);
    this.r.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, .1, 200);
    this.items = []; this.labels = [];
    if (this.o.mode === 'states') this.buildStates(); else this.buildSheet();
    this.resize(); this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(el);
    this.r.render(this.scene, this.cam);
    this.startT = setTimeout(() => { this.started = true; this.onVis(); }, 2500);
  }
  disc(x, z, color) {
    const m = this.mesh(new T.CylinderGeometry(.85, .85, .06, 32), this.M('#161B25'), this.scene, x, -.03, z, false);
    const ring = this.mesh(new T.TorusGeometry(.85, .025, 6, 48), this.B(color), this.scene, x, 0, z, false); ring.rotation.x = Math.PI / 2;
    return m;
  }
  buildSheet() {
    const cols = 6, cw = 4.4, rh = 4.2;
    this.bounds = { w: cols * cw, h: 3 * rh, cx: 0, cy: -rh + .9 };
    AGENTS.forEach((a, i) => {
      const c = i % cols, r = Math.floor(i / cols);
      const cx = -cols * cw / 2 + cw * (c + .5), y = -r * rh;
      const g = new T.Group(); g.position.set(0, y, 0); this.scene.add(g);
      const f = this.makeAgent(a, g); f.g.position.set(cx - .85, 0, 0);
      const s = this.makeAgent(a, g); s.g.position.set(cx + .9, 0, 0); s.g.rotation.y = Math.PI / 2;
      [f, s].forEach(ag => { const dd = this.mesh(new T.CylinderGeometry(.62, .62, .05, 28), this.M('#161B25'), g, ag.g.position.x, -.03, 0, false); });
      this.items.push({ ag: f, mode: 'idle' }, { ag: s, mode: 'idle' });
      const dep = DEPTS[a.dept];
      const lbl = this.label(`<div style="display:flex;flex-direction:column;align-items:center;gap:4px;text-align:center;width:200px"><span style="font-size:14px;font-weight:700;color:#F4F1EA;white-space:nowrap">${a.name}</span><span style="display:flex;gap:6px;align-items:center;font-size:12px;color:#9AA3B2;white-space:nowrap"><span style="width:10px;height:10px;border-radius:3px;background:${dep.color}"></span>${dep.name} · ${a.propName}</span></div>`);
      this.labels.push({ d: lbl, p: new T.Vector3(cx, y - .25, 0), ax: .5, ay: 0 });
      const fl = this.label('<span style="font-size:12px;font-weight:700;letter-spacing:.1em;color:#5B6472">FRENTE</span>'), sl = this.label('<span style="font-size:12px;font-weight:700;letter-spacing:.1em;color:#5B6472">LADO</span>');
      if (r === 0) { this.labels.push({ d: fl, p: new T.Vector3(cx - .85, y + 2.55, 0), ax: .5, ay: 1 }, { d: sl, p: new T.Vector3(cx + .9, y + 2.55, 0), ax: .5, ay: 1 }); } else { fl.remove(); sl.remove(); }
    });
    this.camPos = (cx, cy) => { this.cam.position.set(cx, cy + 3, 40); this.cam.lookAt(cx, cy, 0); };
  }
  buildStates() {
    const a = AGENTS.find(q => q.id === (this.o.agent || 'director'));
    const S = [['idle', 'Reposo', 'Respira y mira alrededor'], ['work', 'Trabajando', 'Teclea con su globito'], ['carry', 'Pasa el trabajo', 'Camina con la carpeta'], ['hover', 'Hover', 'Salta y muestra su nombre'], ['done', 'Listo', 'Festeja con un check']];
    const sp = 4.6; this.bounds = { w: S.length * sp, h: 5.2, cx: 0, cy: 1.2 };
    S.forEach(([mode, title, sub], i) => {
      const x = -S.length * sp / 2 + sp * (i + .5);
      const g = new T.Group(); g.position.set(x, 0, 0); this.scene.add(g);
      const ag = this.makeAgent(a, g);
      this.mesh(new T.CylinderGeometry(1.5, 1.5, .08, 40), this.M('#151A24'), g, 0, -.04, 0, false);
      const ring = this.mesh(new T.TorusGeometry(1.5, .025, 6, 60), this.B(i === 4 ? '#3DD9A8' : '#E8B84A'), g, 0, 0, 0, false); ring.rotation.x = Math.PI / 2;
      ag.g.rotation.y = -.45;
      if (mode === 'work') {
        ag.g.position.z = -.5;
        const dk = new T.Group(); dk.rotation.y = -.45; g.add(dk); dk.position.z = -.5;
        this.mesh(this.rb(1.8, .1, .8, .03), this.M('#9A7653'), dk, 0, .74, .95); this.box(.08, .7, .7, this.M('#2C313B'), -.82, 0, .95, false, dk); this.box(.08, .7, .7, this.M('#2C313B'), .82, 0, .95, false, dk);
        const lid = this.mesh(this.rb(.62, .42, .03, .02), this.M('#C9CFDA', { metalness: .3 }), dk, 0, 1.02, 1.1, false); lid.rotation.x = -.25;
        this.mesh(this.rb(.64, .08, .6, .03), this.M('#2C313B'), dk, 0, .42, -.05, false); this.mesh(this.rb(.64, .72, .08, .03), this.M('#2C313B'), dk, 0, .78, -.38, false);
        this.labels.push({ d: this.label(`<span style="display:inline-flex;padding:4px 12px;border-radius:999px;background:#1A2030;border:1px solid #2E3646;color:#F4F1EA;font-size:12px;font-weight:700;white-space:nowrap;box-shadow:0 6px 16px rgba(0,0,0,.25)">${a.task}</span>`), p: new T.Vector3(x, 2.75, 0), ax: .5, ay: 1 });
      }
      if (mode === 'carry') {
        this.dots = []; for (let k = 0; k < 6; k++) { const d = this.mesh(this.rb(.3, .02, .1, .01), this.B('#2A3344'), g, 0, .01, 0, false); d.rotation.y = -.45; this.dots.push({ d, k }); }
        this.carryG = g;
      }
      if (mode === 'hover') this.labels.push({ d: this.label(`<div style="display:flex;align-items:center;gap:6px;padding:5px 12px 5px 5px;border-radius:999px;background:#0B0D12;color:#F4F1EA;font-size:13px;font-weight:700;white-space:nowrap;border:1px solid #232A38"><span style="width:18px;height:18px;border-radius:6px;background:${DEPTS[a.dept].color}"></span>${a.name}</div>`), p: new T.Vector3(x, 3.1, 0), ax: .5, ay: 1, hover: true });
      this.items.push({ ag, mode });
      this.labels.push({ d: this.label(`<div style="display:flex;flex-direction:column;align-items:center;gap:2px;width:220px;text-align:center"><span style="font-family:'DM Serif Display',serif;font-size:22px;color:#F4F1EA">${title}</span><span style="font-size:13px;color:#9AA3B2">${sub}</span></div>`), p: new T.Vector3(x, -.6, 1.5), ax: .5, ay: 0 });
    });
    this.camPos = (cx, cy) => { this.cam.position.set(cx, cy + 6, 22); this.cam.lookAt(cx, cy, 0); };
  }
  resize() {
    const w = this.el.clientWidth || 1, h = this.el.clientHeight || 1; this.r.setSize(w, h, false);
    const B = this.bounds, pad = 1.15, asp = w / h;
    let hw = B.w / 2 * pad, hh = B.h / 2 * pad + .6;
    if (hw / hh > asp) hh = hw / asp; else hw = hh * asp;
    Object.assign(this.cam, { left: -hw, right: hw, top: hh, bottom: -hh }); this.cam.updateProjectionMatrix();
    this.camPos(B.cx, B.cy);
  }
  frame() {
    this.nf = (this.nf || 0) + 1; if (this.nf % 3) return;
    const t = this.reduce ? 0 : this.clock.getElapsedTime();
    this.items.forEach(({ ag, mode }) => {
      if (mode === 'hover') { const k = (t % 2.2) / .5; this.pose(ag, 'idle', t, k < 1 ? k : 0); }
      else this.pose(ag, mode, t);
    });
    if (this.dots) this.dots.forEach(({ d, k }) => { const u = ((k / 6 + t * .35) % 1) * 2.6 - 1.3; d.position.set(-Math.sin(.45) * u * -1, .01, -u * Math.cos(.45)); });
    this.r.render(this.scene, this.cam);
    const w = this.el.clientWidth, h = this.el.clientHeight;
    this.labels.forEach(l => { this.place(l.d, l.p, w, h, l.ax, l.ay, false); if (l.hover) l.d.style.opacity = ((t % 2.2) < 1.4) ? 1 : 0; });
  }
  destroy() { clearTimeout(this.startT); this.destroyBase(); }
}
