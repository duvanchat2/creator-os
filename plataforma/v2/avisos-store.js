// Fuente única de avisos: la usan la campana (Creator OS v2) y Bandeja › Avisos.
(function () {
  if (window.__coAvisos) return;
  const Dt = window.__coDatos, W = (id) => { const p = Dt && Dt.pieza(id); return p ? 'Si lo apruebas, sale ' + Dt.cuandoSale(p.fechaHora) : ''; }, NET = (id) => { const p = Dt && Dt.pieza(id); return p && Dt.RED[p.red] ? Dt.RED[p.red].nombre : ''; };
  const SEED = () => [
  { id: 'a1', type: 'aprobar', piece: 1, icon: 'pending_actions', color: '#F5A524', title: 'Listo para aprobar: Mito: el blanqueamiento daña el esmalte', who: 'Editor de video', time: 'Hace 10 min', kind: 'Reel', len: '0:32', when: W(1), net: NET(1), detail: 'Tu reel está listo. Lo cortamos a 32 segundos, le pusimos tus subtítulos y una música suave.', steps: ['Elegimos el mejor momento', 'Subtítulos con tu letra', 'Música suave, sin letra'], unread: true },
  { id: 'a2', type: 'aprobar', piece: 2, icon: 'pending_actions', color: '#F5A524', title: 'Listo para aprobar: 3 hábitos para una sonrisa sana', who: 'Diseño de carruseles', time: 'Hace 35 min', kind: 'Carrusel', len: '6 fotos', when: W(2), net: NET(2), detail: 'Hicimos 6 láminas con tus colores. La primera tiene la pregunta que más te hacen.', steps: ['6 láminas en 4:5', 'Tus colores y tu letra', 'Revisado por Calidad'], unread: true },
  { id: 'r1', type: 'redes', icon: 'link_off', color: '#F5A524', title: 'Tu Instagram se desconectó · toca para arreglarlo', who: 'Gerente de redes', time: 'Hace 1 h', detail: 'Instagram cerró la sesión. Mientras no entres de nuevo no podemos publicar ni leer tus números.', unread: true },
  { id: 'a3', type: 'aprobar', piece: 3, icon: 'pending_actions', color: '#F5A524', title: 'Listo para aprobar: Un día en el consultorio con Laura', who: 'Editor de video', time: 'Hace 2 h', kind: 'Reel', len: '0:45', when: W(3), net: NET(3), detail: 'Juntamos tus clips del consultorio en un video de 45 segundos con tu llamado al final.', steps: ['Ordenamos tus 8 clips', 'Quitamos los silencios', 'Cierre: escríbeme SONRISA'], unread: false },
  { id: 'd1', type: 'info', icon: 'usb_off', color: '#F5A524', title: 'Se desconectaron los discos, Mauricio', who: 'Equipo técnico', time: 'Hace 3 h', detail: 'Los discos con tus videos originales se desconectaron. Ya le avisamos a Mauricio para conectarlos otra vez.', unread: false },
  { id: 'i1', type: 'idea', icon: 'lightbulb', color: '#E8B84A', title: 'Llegó 1 idea nueva para grabar', who: 'Banco de ideas', time: 'Ayer', detail: '«Mito: el hilo dental hace huecos». Tiene 15 mil compartidos en otra cuenta parecida a la tuya.', unread: false },
  { id: 'p1', type: 'publicado', icon: 'check_circle', color: '#3DD9A8', title: 'Subí tu reel a las 7:00 pm ✅', who: 'Gerente de redes', time: 'Ayer', detail: '«Tu sonrisa es tuya» ya está en Instagram y TikTok. Así le va en sus primeras horas:', facts: [['2.140', 'vistas'], ['186', 'guardados'], ['94', 'compartidos']], unread: false }
];
  const DECIDIR = [
    { id: 'q1', type: 'decidir', piece: 2, icon: 'help', color: '#F5A524', title: '¿Sale hoy a las 7 pm, después de tu post de las flores?', question: '¿Sale hoy a las 7 pm, después de tu post de las flores?', answers: ['Sí, a las 7 pm', 'Otra fecha'], who: 'Tu equipo', time: 'Hace 20 min', kind: 'carrusel', unread: true },
    { id: 'q2', type: 'decidir', icon: 'help', color: '#F5A524', title: 'Esta nota tuvo 77 me gusta · ¿La dejamos o la archivamos?', question: 'Esta nota tuvo 77 me gusta · ¿La dejamos o la archivamos?', answers: ['Dejarla', 'Archivarla'], who: 'Tu equipo', time: 'Hace 2 h', kind: 'estatica', unread: true }
  ];
  // Publicación que falló (A23): una entrada en la campana y otra en Bandeja › Te preguntan, con Reintentar y Ver detalle
  const FALLO = () => {
    const err = 'Instagram cerró tu sesión. Vuelve a entrar y lo reintentamos', t = 'No se pudo publicar en Instagram';
    return [
      { id: 'f1', type: 'decidir', piece: 'pf', icon: 'replay', color: '#F5A524', title: t, question: t, answers: ['Reintentar', 'Ver detalle'], who: 'Gerente de redes', time: 'Hace 1 h', kind: 'fallo', fallo: true, unread: true },
      { id: 'bf1', type: 'info', icon: 'replay', color: '#F5A524', title: t, who: 'Gerente de redes', time: 'Hace 1 h', detail: err, tab: 'decidir', pair: 'f1', fallo: true, unread: true }
    ];
  };
  const st = { items: (window.__coMotor && window.__coMotor.cid) ? [] : [...SEED(), ...FALLO(), ...DECIDIR] };
  // Lo leído y lo eliminado se recuerda por cliente en este navegador: al recargar no vuelve
  const KEY = () => 'co-avisos-' + ((window.__coMotor && window.__coMotor.cid) || 'demo');
  const mem = () => { try { const v = JSON.parse(localStorage.getItem(KEY()) || '{}'); return { leidos: v.leidos || {}, borrados: v.borrados || {} }; } catch (e) { return { leidos: {}, borrados: {} }; } };
  const guarda = (fn) => { const v = mem(); fn(v); const lim = o => Object.fromEntries(Object.entries(o).slice(-300)); try { localStorage.setItem(KEY(), JSON.stringify({ leidos: lim(v.leidos), borrados: lim(v.borrados) })); } catch (e) {} };
  const emit = () => window.dispatchEvent(new CustomEvent('co-avisos', { detail: { items: st.items } }));
  st.set = (items) => { if (items === st.items) return; st.items = items; emit(); };
  st.read = (id) => { guarda(v => { v.leidos[id] = 1; }); st.set(st.items.map(x => x.id === id ? { ...x, unread: false } : x)); };
  st.readAll = () => { guarda(v => st.items.forEach(x => { v.leidos[x.id] = 1; })); st.set(st.items.map(x => ({ ...x, unread: false }))); };
  st.remove = (id) => { guarda(v => { v.borrados[id] = 1; }); st.set(st.items.filter(x => x.id !== id)); };
  // «Limpiar todo» devuelve lo que había para poder deshacer
  st.clear = (filtro) => { const sale = st.items.filter(filtro || (() => true)); guarda(v => sale.forEach(x => { v.borrados[x.id] = 1; })); st.set(st.items.filter(x => !sale.includes(x))); return sale; };
  st.restore = (lista) => { guarda(v => lista.forEach(x => { delete v.borrados[x.id]; })); st.set([...lista, ...st.items.filter(x => !lista.some(y => y.id === x.id))]); };
  st.add = (it) => {
    const v = mem(); if (v.borrados[it.id]) return;
    const nuevo = !st.items.some(x => x.id === it.id) && !v.leidos[it.id];
    st.set([{ unread: true, time: 'Ahora', ...it, ...(v.leidos[it.id] ? { unread: false } : {}) }, ...st.items.filter(x => x.id !== it.id)]);
    // solo lo que llega en vivo (no lo que ya estaba al abrir) puede sonar
    if (nuevo && it.vivo) { try { window.dispatchEvent(new CustomEvent('co-aviso-nuevo', { detail: { id: it.id } })); } catch (e) {} }
  };
  st.bump = (id, patch) => { const it = st.items.find(x => x.id === id); if (it) st.set([{ ...it, ...patch }, ...st.items.filter(x => x.id !== id)]); };
  // Conflicto entre reglas de Mi cerebro: una pregunta en Te preguntan (decidir) y su aviso en la campana (pair)
  st.conflict = (c) => {
    const id = 'c' + Date.now(), q = 'Esto choca con "' + c.oldText + '". ¿Cuál vale?';
    st.set([
      { unread: true, time: 'Ahora', id, type: 'decidir', icon: 'help', color: '#F5A524', title: q, question: q, answers: ['La nueva', 'La de antes'], who: 'Tu equipo', kind: 'regla', conflict: c },
      { unread: true, time: 'Ahora', id: 'b' + id, type: 'info', icon: 'help', color: '#F5A524', title: q, who: 'Tu equipo', detail: q, tab: 'decidir', pair: id },
      ...st.items]);
    return id;
  };
  st.drop = (id) => st.set(st.items.filter(x => x.id !== id && x.pair !== id));
  st.unread = () => st.items.filter(x => x.unread).length;
  window.__coAvisos = st; emit();
})();
