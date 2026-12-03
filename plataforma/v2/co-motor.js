// Creator OS v2 · puente entre el diseño y el motor (base de datos, IA y oficina).
// Se carga ANTES de datos-demo.js. Sin base de datos (vista previa de diseño), no hace nada y la demo sigue igual.
(function () {
  if (window.__coMotor) return;
  var meta = document.querySelector('meta[name="creator-os:cid"]');
  var CID = (meta && meta.content) || ''; if (CID === 'demo') CID = ''; // «demo» es la plantilla sin cliente
  var REDES = ['instagram', 'facebook', 'tiktok', 'youtube'];
  var FUENTE = { instagram: 'api', facebook: 'api', tiktok: 'navegador', youtube: 'navegador' };
  var LEGACY = { conectada: 'ok', sesion_caida: 'warn' };
  var M = window.__coMotor = { ok: false, cid: CID, c: null, marca: null, comps: [], db: null, sample: null };
  if (CID) window.__coReal = true;
  if (CID && !window.__coNets) {
    window.__coNets = {};
    REDES.forEach(function (r) { window.__coNets[r] = { estado: 'sin_conectar', st: 'off', handle: null, metricasAt: null, fuente: FUENTE[r] }; });
  }
  var cp = function () { return 'clientes/' + CID; };
  var nid = function () { return Date.now().toString(36) + Math.random().toString(36).slice(2, 7); };
  var esc = function (s) { return String(s == null ? '' : s); };

  function wto(p, ms) { return Promise.race([p, new Promise(function (_, rej) { setTimeout(function () { rej({ code: 'timeout' }); }, ms || 20000); })]); }
  function ia(pr) { return wto(M.sample(pr, { modelTier: 'quick', cache: false }), 90000); } // la IA no deja el chat colgado
  function setDoc(p, d) { return wto(M.db.doc(p).set(d)); }
  function updDoc(p, d) { return wto(M.db.doc(p).update(d)); }

  // ---------- redes ----------
  function syncNets(c) {
    var R = (c && c.redes) || {};
    var nets = window.__coNets || (window.__coNets = {});
    REDES.forEach(function (r) {
      var x = R[r] || {}; var est = x.estado || 'sin_conectar';
      if (est === 'pedida') est = 'conectando';
      nets[r] = Object.assign({}, nets[r] || {}, {
        estado: est, st: LEGACY[est] || 'off', handle: x.cuenta || (est === 'conectada' ? (c.handle || null) : null),
        metricasAt: x.metricasAt || (c.metricas_al && c.metricas_al[r]) || null, fuente: x.fuente || FUENTE[r]
      });
    });
    try { window.dispatchEvent(new CustomEvent('co-nets', { detail: nets })); } catch (e) {}
  }
  function enlaceMeta(raw) {
    try { var u = new URL(raw); return u.origin === 'https://metaos.kennypartnerclub.com' && u.pathname === '/creatoros-meta/meta/connect' && !u.username && !u.password && u.searchParams.get('cid') === CID; } catch (e) { return false; }
  }
  M.conectar = function (red) {
    var c = M.c || {};
    if ((red === 'instagram' || red === 'facebook') && c.meta_conectar && enlaceMeta(c.meta_conectar)) {
      window.open(c.meta_conectar, '_blank', 'noopener');
    } else if (red === 'instagram' || red === 'facebook') {
      // Sin enlace de Meta todavía: se avisa claro y se deja pedida para el equipo (no queda en «Conectando…»)
      try { window.dispatchEvent(new CustomEvent('co-aviso', { detail: { texto: 'Tu equipo de KENNY&CO todavía no activó la conexión con Meta. Te avisamos cuando esté.' } })); } catch (e) {}
      syncNets(c); try { window.dispatchEvent(new CustomEvent('co-nets')); } catch (e) {}
      return Promise.resolve();
    }
    var X = Object.assign({}, c.redes || {}); X[red] = Object.assign({}, X[red] || {}, { estado: 'conectando', at: new Date().toISOString(), fuente: FUENTE[red] });
    return updDoc(cp(), { redes: X });
  };
  M.desconectar = function (red) {
    var c = M.c || {}; var X = Object.assign({}, c.redes || {}); X[red] = Object.assign({}, X[red] || {}, { estado: 'desconectar', at: new Date().toISOString() });
    return updDoc(cp(), { redes: X });
  };

  // ---------- agentes ----------
  function agentes() { return (M.c && Array.isArray(M.c.equipo) && M.c.equipo.length) ? M.c.equipo : []; }
  function agente(id) { return agentes().filter(function (a) { return a.id === id; })[0]; }
  function ctxMarca(c) {
    var cb = c.cerebro || {}; var out = [];
    Object.keys(cb).forEach(function (k) { var v = String(cb[k] || '').trim(); if (v && !/^#/.test(v)) out.push(k + ': ' + v); });
    var ap = Array.isArray(c.aprendido) ? c.aprendido : [];
    var md = String(c.md || '').slice(0, 12000);
    return (out.length ? 'Cerebro de marca:\n' + out.join('\n') : '') +
      (ap.length ? '\n\nLo que el cliente nos enseñó (obligatorio):\n' + ap.slice(-40).map(function (x) { return '- ' + x.t; }).join('\n') : '') +
      (md ? '\n\nMD de la marca:\n<<<MD\n' + md + '\nMD>>>' : '');
  }
  function prompt(a, txt) {
    var c = M.c || {};
    return (a.sys || ('Eres ' + a.n + ' del equipo de contenido.')) + '\nTrabajas solo para la marca ' + esc(c.nombre) + '. Respeta su cerebro de marca.\n\n' + ctxMarca(c) +
      '\n\nPedido: ' + txt + '\n\nResponde en español, corto y claro, sin asteriscos ni markdown, máximo 180 palabras.';
  }
  function oficina(a) { return !a || a.modo === 'cola' || a.modo === 'oficina'; }

  var RECETAS = '- Ideas o «quiero subir más contenido»: analista → estratega → guion\n- Editar un video: editor\n- Carrusel o pieza gráfica: carruseles → calidad\n- Guion: guion → calidad\n- Historias: historias\n- Programar o publicar: redes\n- Comentarios o mensajes: comunidad\n- Métricas / cómo me fue: analista → estratega\n- Repetir un ganador: estratega → carruseles → calidad';

  async function plan(q) {
    var A = agentes().filter(function (x) { return x.id !== 'director'; });
    var cat = A.map(function (x) { return '- ' + x.id + ': ' + x.n + ' · ' + (x.hace || ''); }).join('\n');
    var pr = 'Eres el Director del equipo de contenido de ' + esc((M.c || {}).nombre) + '. El cliente solo habla contigo; tú decides qué agentes trabajan y en qué orden.\n\nAgentes:\n' + cat +
      '\n\nRecetas:\n' + RECETAS + '\n\nReglas: usa una receta si encaja; si no, la cadena más corta (máx. 5). Si es un saludo o una duda simple, plan vacío y contesta tú en "respuesta". Cada instrucción es una frase concreta.\n\nMensaje del cliente: ' + q +
      '\n\nResponde SOLO JSON: {"plan":[{"agente":"id","instruccion":"..."}],"aviso":"frase corta y cercana con un emoji","respuesta":"solo si el plan está vacío"}';
    try {
      var r = await ia(pr);
      var m = String(r.text || '').match(/\{[\s\S]*\}/); var P = m ? JSON.parse(m[0]) : {};
      var ids = A.map(function (x) { return x.id; });
      P.plan = (Array.isArray(P.plan) ? P.plan : []).filter(function (s) { return s && ids.indexOf(s.agente) >= 0; }).slice(0, 5);
      return P;
    } catch (e) { return { plan: [], respuesta: null, error: true }; }
  }

  var FORMATO = { guion: 'reel', carruseles: 'carrusel', historias: 'historia', diseno: 'estatica' };
  // Si el texto trae varias ideas numeradas («Idea 1…», «1.», «## 2)»), cada una es una pieza aparte
  function trozos(t) {
    t = String(t || ''); var re = /^\s*(?:[#*]+\s*)?(?:idea\s*)?(\d{1,2})\s*[.):\-–]\s*\S/gim, m, cortes = [];
    while ((m = re.exec(t))) cortes.push(m.index);
    if (cortes.length < 2 || cortes.length > 10) return [t];
    var out = []; for (var i = 0; i < cortes.length; i++) out.push(t.slice(cortes[i], cortes[i + 1]).trim());
    return out.filter(function (x) { return x.length > 20; }).length >= 2 ? out : [t];
  }
  function titulo(res, q) { var l = String(res || '').split(/\n/).map(function (x) { return x.replace(/^[\s\d.)\-•*#]+/, '').replace(/^idea\s*\d+\s*[.):\-–]\s*/i, '').trim(); }).filter(Boolean)[0] || q; return l.length > 70 ? l.slice(0, 67) + '…' : l; }
  async function correr(comp, q, P) {
    var seq = P.plan.map(function (s) { return s.agente; }).concat(['director']);
    var ins = P.plan.map(function (s) { return s.instruccion || ''; }).concat(['']);
    var prevId = null, prevRes = '', prevName = '', cont = null;
    for (var i = 0; i < seq.length; i++) {
      var a = agente(seq[i]) || { id: seq[i], n: seq[i] };
      if (i === seq.length - 1) {
        // Antes del resumen: si un agente de contenido entregó algo, se guarda como pieza por aprobar (Bandeja)
        var creada = false;
        if (cont) { try { var partes = trozos(cont.res); for (var pi = 0; pi < partes.length; pi++) { await setDoc(cp() + '/piezas/' + nid(), { titulo: titulo(partes[pi], q), formato: cont.formato, etapa: 'guion', texto: partes[pi], aprobacion: 'pendiente', origen: 'director', pedido: cont.id, creado: new Date().toISOString() }); } creada = true; } catch (e) { console.warn('[creator-os] no se pudo crear la pieza', e); } }
        ins[i] = 'Cuéntale al cliente en 2 o 3 frases cortas, sin asteriscos ni listas, qué hizo el equipo y qué sigue.' + (creada ? ' Dile que lo dejaste en su Bandeja para que lo apruebe.' : ' No digas que hay algo en la Bandeja.');
      }
      var txt = i === 0 ? ('Tu parte: ' + ins[0] + '\n\nPedido del cliente: ' + q) :
        ((ins[i] ? 'Tu parte: ' + ins[i] + '\n\n' : '') + 'Viene de ' + prevName + ':\n' + prevRes + '\n\nPedido original del cliente: ' + q);
      var id = nid(); var rest = seq.slice(i + 1), restIns = ins.slice(i + 1);
      if (oficina(a) || !M.sample) {
        await setDoc(cp() + '/pedidos/' + id, { agente: a.id, texto: txt, pedido: txt, resumen: txt.slice(0, 140), estado: 'nuevo', destino: 'oficina', cadena: rest, instrucciones: restIns, origen: prevId, creado: new Date().toISOString() });
        comp.addMsg({ dir: true, text: a.n + ' lo hace en tu oficina. Te aviso cuando esté 👍' });
        M.activos = {}; pintarPisos();
        return;
      }
      await setDoc(cp() + '/pedidos/' + id, { agente: a.id, texto: txt, pedido: txt, resumen: txt.slice(0, 140), estado: 'curso', cadena: rest, instrucciones: restIns, origen: prevId, creado: new Date().toISOString() });
      if (i > 0 && comp.walk) comp.walk(seq[i - 1], a.id);
      M.activos = {}; M.activos[a.id] = a.id === 'director' ? 'Preparando tu respuesta' : 'Trabajando en tu pedido'; pintarPisos();
      var r;
      try { r = await ia(prompt(a, txt)); }
      catch (e) { M.activos = {}; pintarPisos(); await updDoc(cp() + '/pedidos/' + id, { estado: 'error', respuesta: 'La IA no respondió.' }).catch(function () {}); comp.addMsg({ dir: true, text: 'Se me cruzaron los cables 😅 Inténtalo otra vez.' }); return; }
      var res = String(r.text || '').slice(0, 20000);
      await updDoc(cp() + '/pedidos/' + id, { estado: 'hecho', respuesta: res, resumen: res.slice(0, 140) });
      prevId = id; prevRes = res; prevName = a.n;
      if (FORMATO[a.id]) cont = { id: id, res: res, formato: FORMATO[a.id] };
    }
    M.activos = {}; pintarPisos();
    comp.addMsg({ dir: true, text: prevRes.replace(/[*#_`]+/g, '').trim() || 'Listo 👍' });
  }

  // ---------- aprendizaje ----------
  var APR = /\b(no me gusta|no uses|nunca|no digas|no pongas|prefiero|siempre|mejor (usa|pon|haz)|evita|odio|cambia|me gusta m[aá]s|no quiero|deja de|horrible|muy largo|muy corto|no va conmigo|quítale|quitale|no me convence|demasiad[oa])\b/i;
  async function aprender(q, origen) {
    if (!M.sample || !APR.test(q)) return null;
    var ap = Array.isArray((M.c || {}).aprendido) ? M.c.aprendido : [];
    try {
      var r = await ia('Eres el agente de aprendizaje de la marca ' + esc((M.c || {}).nombre) + '. Si el mensaje del cliente expresa una preferencia o corrección que debe valer para siempre, escríbela como una regla corta en tercera persona (máx. 15 palabras). Si es de una sola vez o ya la sabemos, responde NADA.\nYa sabemos:\n' +
        ap.slice(-40).map(function (x) { return '- ' + x.t; }).join('\n') + '\n\nMensaje: ' + q);
      var t = String(r.text || '').trim().replace(/^[-*•"\s]+|["\s]+$/g, '');
      if (!t || /^nada\b/i.test(t) || t.length > 160) return null;
      await updDoc(cp(), { aprendido: ap.concat([{ t: t, at: new Date().toISOString(), origen: origen || 'chat' }]).slice(-40) });
      try { window.dispatchEvent(new CustomEvent('co-learn', { detail: { text: t, from: origen || 'chat' } })); } catch (e) {}
      return t;
    } catch (e) { return null; }
  }
  M.aprender = aprender;
  M.olvidarRegla = function (t) { var ap = ((M.c || {}).aprendido || []).filter(function (x) { return x.t !== t; }); return updDoc(cp(), { aprendido: ap }); };
  M.editarRegla = function (viejo, nuevo) { var ap = ((M.c || {}).aprendido || []).map(function (x) { return x.t === viejo ? Object.assign({}, x, { t: nuevo, editado: new Date().toISOString() }) : x; }); return updDoc(cp(), { aprendido: ap }); };

  // ---------- Director (reemplaza las respuestas de la demo) ----------
  M.reply = function (comp, texto) {
    if (!M.ok) { if (!CID) return false; comp.addMsg({ dir: true, text: 'Me estoy conectando a tu oficina. Escríbeme otra vez en unos segundos 🙏' }); return true; }
    comp.setState({ dirTyping: true });
    Promise.all([aprender(texto, 'chat'), plan(texto)]).then(function (R) {
      var regla = R[0], P = R[1];
      if (!P.plan.length) {
        comp.setState({ dirTyping: false });
        // Si era una preferencia, el Director confirma lo que anotó en vez de pedir más detalles
        if (regla) { comp.addMsg({ dir: true, text: 'Anotado ✍️ ' + regla.charAt(0).toUpperCase() + regla.slice(1).replace(/\.$/, '') + '. Así lo hará tu equipo desde ahora.' }); return; }
        comp.addMsg({ dir: true, text: P.respuesta || (P.error ? 'Se me cruzaron los cables 😅 Inténtalo otra vez.' : '¿Me cuentas un poco más?') }); return;
      }
      if (regla) comp.addMsg({ dir: true, text: 'Anotado ✍️ ' + regla.replace(/\.$/, '') + '.' });
      comp.addMsg({ dir: true, text: P.aviso || 'Ya estoy en eso 👍' });
      if (comp.walk) comp.walk('director', P.plan[0].agente);
      return correr(comp, texto, P);
    }).catch(function () {
      M.activos = {}; pintarPisos();
      comp.addMsg({ dir: true, text: 'Algo falló en el camino 😅 Revisa la Bandeja antes de repetirlo.' });
    }).finally(function () { comp.setState({ dirTyping: false }); });
    return true;
  };

  // ---------- conectar la pantalla ----------
  M.attach = function (comp) {
    M.comps.push(comp);
    if (M.c) pintar(comp);
  };
  function pintar(comp) {
    var c = M.c || {}; var nombre = String(c.nombre || '').trim();
    var primero = nombre.replace(/^(dra?\.?|doctora?|doctor)\s+/i, '').split(/\s+/)[0] || '';
    if (!comp.__coLimpio) { comp.__coLimpio = true; comp.setState(function (s) { var f = {}; Object.keys(s.floors || {}).forEach(function (k) { f[k] = { on: false, b: '' }; }); return { aprobar: [], proceso: [], listo: [], ideas: [], avisos: [], floors: f }; }); }
    comp.setState(function (s) {
      var chat = s.chat && s.chat.length === 1 && s.chat[0].dir ? [{ dir: true, text: 'Hola' + (primero ? ', ' + primero : '') + ' 👋 ¿Qué hacemos hoy?' }] : s.chat;
      return { chat: chat, marca: nombre };
    });
    if (M.piezas) pintarPiezas(comp);
  }

  // ---------- pisos: se encienden con el trabajo real (vivo/estado de la oficina o cadenas en el navegador) ----------
  var PISO = { director: 'direccion', analista: 'estrategia', estratega: 'estrategia', referentes: 'ideas', ideas: 'ideas', guion: 'ideas', historias: 'ideas', editor: 'produccion', carruseles: 'produccion', diseno: 'produccion', calidad: 'calidad', aprendizaje: 'calidad', redes: 'redes', gerente: 'redes', comunidad: 'redes' };
  M.activos = {}; // agente → tarea, de las cadenas que corren en este navegador
  function pintarPisos() {
    var F = {}; ['direccion', 'estrategia', 'ideas', 'produccion', 'calidad', 'redes'].forEach(function (k) { F[k] = { on: false, b: '' }; });
    var it = (M.vivo && M.vivo.estado && M.vivo.estado.items) || {};
    Object.keys(it).forEach(function (id) { var x = it[id] || {}, k = PISO[id], at = typeof x.at === 'number' ? x.at : Date.parse(x.at || '');
      if (k && x.estado !== 'libre' && Number(x.total || 1) > Number(x.hecho || 0) && at > Date.now() - 45 * 60000) F[k] = { on: true, b: String(x.tarea || 'Trabajando').slice(0, 40) }; });
    Object.keys(M.activos).forEach(function (id) { var k = PISO[id]; if (k) F[k] = { on: true, b: M.activos[id] }; });
    M.comps.forEach(function (comp) { comp.setState && comp.setState(function (s) { var f = Object.assign({}, s.floors || {}); Object.keys(F).forEach(function (k) { f[k] = Object.assign({}, f[k] || {}, F[k]); }); return { floors: f }; }); });
  }
  setInterval(function () { if (M.ok) pintarPisos(); }, 60000);

  // ---------- piezas ----------
  function numId(s) { var h = 5381; s = String(s); for (var i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0; return 1000 + (h % 1e9); }
  var KINDP = { reel: 'reel', historia: 'reel', carrusel: 'carrusel', estatica: 'carrusel' };
  function lineas(t) { return String(t || '').split(/\n/).map(function (x) { return x.replace(/^[\s\d.)\-•*#]+/, '').replace(/^idea\s*\d+\s*[.):\-–]\s*/i, '').trim(); }).filter(Boolean); }
  function pintarPiezas(comp) {
    var P = M.piezas || []; if (!comp.setState) return;
    var card = function (x) { return { id: x.n, pid: x.pid, title: x.titulo || 'Pieza nueva', kind: KINDP[x.formato] || 'reel', len: x.formato === 'reel' ? 'Guion' : '', texto: x.texto || '', nota: x.nota || '', real: true }; };
    comp.setState({
      aprobar: P.filter(function (x) { return x.aprobacion === 'pendiente'; }).map(card),
      proceso: P.filter(function (x) { return x.aprobacion === 'cambios'; }).map(function (x) { var c = card(x); c.status = 'Haciendo tus cambios'; c.p = 15; c.note = x.nota || ''; return c; }),
      listo: P.filter(function (x) { return x.aprobacion === 'aprobado'; }).map(function (x) { var c = card(x); c.estado = x.estado || 'aprobada'; c.url = x.permalink || null; return c; }),
      ideas: P.filter(function (x) { return x.aprobacion === 'aprobado' && (x.formato === 'reel' || x.formato === 'historia'); }).map(function (x) {
        var c = card(x); return Object.assign(c, { col: x.grabado ? 'listo' : 'ideas', shares: '', acct: '', guion: lineas(x.texto), notes: Array.isArray(x.notas) ? x.notas : [] }); })
    });
  }
  // Pedir cambios: el agente que hizo la pieza la rehace con la nota y vuelve a la Bandeja
  var AUTOR = { reel: 'guion', historia: 'historias', carrusel: 'carruseles', estatica: 'diseno' };
  M.rehacer = async function (id, nota) {
    var x = (M.piezas || []).filter(function (p) { return p.n === id; })[0]; if (!x) throw new Error('pieza no encontrada');
    await M.marcarPieza(id, { aprobacion: 'cambios', nota: nota || '' });
    var a = agente(AUTOR[x.formato]) || agente('guion');
    if (!a || !M.sample || oficina(a)) return; // sin IA en el navegador: queda en «cambios» para la ronda
    try {
      var r = await ia(prompt(a, 'Rehaz esta pieza aplicando la nota del cliente. Devuelve solo la pieza nueva.\nNota del cliente: ' + (nota || 'mejórala') + '\n\nPieza actual:\n' + (x.texto || '')));
      var t = String(r.text || '').slice(0, 20000);
      if (t) await M.marcarPieza(id, { texto: t, titulo: titulo(t, x.titulo), aprobacion: 'pendiente', version: (x.version || 1) + 1 });
    } catch (e) {}
  };
  // La pantalla llama esto al Aprobar / Pedir cambios / Rechazar / Ya lo grabé (id = número de la tarjeta)
  M.marcarPieza = function (id, cambios) {
    var x = (M.piezas || []).filter(function (p) { return p.n === Number(id) || p.pid === id; })[0];
    if (!x) { try { window.dispatchEvent(new CustomEvent('co-aviso', { detail: { texto: 'No encontré esa pieza. Recarga la página e inténtalo otra vez.' } })); } catch (z) {} return Promise.reject(new Error('pieza no encontrada')); }
    return updDoc(cp() + '/piezas/' + x.pid, Object.assign({ actualizado: new Date().toISOString() }, cambios)).catch(function (e) {
      try { window.dispatchEvent(new CustomEvent('co-aviso', { detail: { texto: 'No se pudo guardar. Revisa tu conexión e inténtalo otra vez.' } })); } catch (z) {}
      throw e;
    });
  };

  async function init() {
    if (!CID || !window.claude || !window.claude.use) return;
    var db = null;
    try { db = await window.claude.use('db'); } catch (e) {}
    if (!db) return;
    M.db = db;
    try { M.sample = await window.claude.use('sample'); } catch (e) { M.sample = null; }
    db.collection('clientes').onSnapshot(function (snap) {
      var d = snap.docs.filter(function (x) { return x.id === CID; })[0];
      if (!d) return;
      M.c = Object.assign({ id: CID }, d.data());
      M.marca = M.c.nombre || null; M.ok = true;
      syncNets(M.c);
      M.comps.forEach(pintar);
      try { window.dispatchEvent(new CustomEvent('co-cliente')); } catch (e) {}
    }, function () {});
    // Piezas (Bandeja y Por hacer): las crea la cadena del Director; el cliente las aprueba aquí y la ronda las publica
    db.collection(cp() + '/piezas').onSnapshot(function (snap) {
      M.piezas = snap.docs.map(function (d, i) { var x = d.data() || {}; x.pid = d.id; x.n = numId(d.id); return x; })
        .sort(function (a, b) { return String(b.creado || '').localeCompare(String(a.creado || '')); });
      M.comps.forEach(pintarPiezas);
    }, function () {});
    // Lo que publica la oficina: métricas reales, actividad (avisos) y estado de los agentes
    db.collection(cp() + '/vivo').onSnapshot(function (snap) {
      var V = {}; snap.docs.forEach(function (d) { V[d.id] = d.data(); }); M.vivo = V;
      var met = V.metricas || {};
      ['instagram', 'facebook'].forEach(function (r) {
        var m = met[r]; var n = window.__coNets && window.__coNets[r];
        if (m && n) { n.seguidores = m.seguidores; n.metricasAt = m.al || n.metricasAt; }
      });
      M.metricas = met;
      pintarPisos();
      try { window.dispatchEvent(new CustomEvent('co-vivo')); } catch (e) {}
      try { window.dispatchEvent(new CustomEvent('co-nets', { detail: window.__coNets })); window.dispatchEvent(new CustomEvent('co-metricas', { detail: met })); } catch (e) {}
      var act = (V.actividad && Array.isArray(V.actividad.items)) ? V.actividad.items : [];
      if (window.__coAvisos) {
        var vistos = {}; (window.__coAvisos.items || []).forEach(function (x) { vistos[x.id] = 1; });
        act.slice(-15).reverse().forEach(function (it, i) {
          var id = 'act-' + (it.id || it.at || i);
          if (!vistos[id]) window.__coAvisos.add({ id: id, type: 'info', icon: 'info', color: '#5EB8FF', title: String(it.texto || '').slice(0, 140), who: it.agente || 'Tu oficina', time: it.at ? new Date(it.at).toLocaleString('es-CO', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '' });
        });
      }
    }, function () {});
  }
  init();
})();
