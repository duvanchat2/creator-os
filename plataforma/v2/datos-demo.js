// Datos de ejemplo compartidos (A23): redes (estado, handle, metricasAt, fuente) y piezas (estado, red, cuenta, fechaHora, bloqueada, url, error).
// Fuente única: Creator OS v2, Vista previa, Calendario, Mis redes, Métricas, Ganadores y Avisos leen de aquí; ningún valor va fijo en las pantallas.
(function () {
  if (window.__coDatos) return;
  const H = 3600e3, D = 24 * H;
  const NOW = window.__coReal ? Date.now() : new Date(2026, 10, 26, 15, 40).getTime(); // «ahora» de la demo: jueves 26-11-2026, 3:40 pm
  const at = (dias, h, m) => new Date(2026, 10, 26 + dias, h, m || 0).getTime();
  const CUENTA = window.__coReal ? '' : '@dralaura'; // la cuenta de la demo: se lee de __coNets[red].handle; esto es solo el valor de partida
  // Cómo publica cada red (nota técnica del director): Instagram y Facebook por la API oficial de Meta; TikTok y YouTube desde el navegador
  const FUENTE = { instagram: 'api', facebook: 'api', tiktok: 'navegador', youtube: 'navegador' };
  const RED = {
    instagram: { nombre: 'Instagram', icon: 'photo_camera' },
    tiktok: { nombre: 'TikTok', icon: 'music_note' },
    youtube: { nombre: 'YouTube', icon: 'play_arrow' },
    facebook: { nombre: 'Facebook', icon: 'thumb_up' }
  };
  // Estados de la red (los del motor) y su equivalente en el código anterior: ok / warn / off
  const LEGACY = { conectada: 'ok', sesion_caida: 'warn', conectando: 'off', sin_conectar: 'off', error: 'off' };
  const legacy = (e) => LEGACY[e] || 'off';
  const red = (estado, extra) => ({ estado, st: legacy(estado), handle: null, metricasAt: null, fuente: null, ...extra });
  if (!window.__coNets) window.__coNets = {
    instagram: red('sesion_caida', { handle: CUENTA, metricasAt: NOW - 2 * D, fuente: 'api' }),
    tiktok: red('conectada', { handle: CUENTA, metricasAt: NOW - 2 * H, fuente: 'navegador' }),
    youtube: red('sin_conectar'),
    facebook: red('conectada', { handle: CUENTA, metricasAt: NOW - 3 * H, fuente: 'api' })
  };
  // Estado de una red venga como venga (texto antiguo o el objeto nuevo)
  const estadoRed = (v) => !v ? 'sin_conectar' : typeof v === 'string' ? ({ ok: 'conectada', warn: 'sesion_caida', off: 'sin_conectar' }[v] || v) : v.estado;
  const fuenteDe = (k) => { const n = window.__coNets && window.__coNets[k]; return (n && typeof n === 'object' && n.fuente) || FUENTE[k] || 'navegador'; };
  const handleDe = (k) => { const n = window.__coNets && window.__coNets[k]; return (n && typeof n === 'object' && n.handle) || CUENTA; };
  const stRed = (v) => legacy(estadoRed(v));
  // Tiempo
  const hace = (ms) => {
    const d = Math.max(0, NOW - ms), min = Math.round(d / 60e3);
    if (min < 2) return 'ahora mismo';
    if (min < 60) return 'hace ' + min + ' min';
    if (d < D) return 'hace ' + Math.round(d / H) + ' h';
    const dd = Math.round(d / D); return 'hace ' + dd + (dd === 1 ? ' día' : ' días');
  };
  const hora = (ms) => { const t = new Date(ms), h = t.getHours(), m = t.getMinutes(); return (h % 12 || 12) + ':' + String(m).padStart(2, '0') + ' ' + (h < 12 ? 'am' : 'pm'); };
  const diaOff = (ms) => { const a = new Date(ms), b = new Date(NOW); return Math.round((new Date(a.getFullYear(), a.getMonth(), a.getDate()) - new Date(b.getFullYear(), b.getMonth(), b.getDate())) / D); };
  const DOW = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
  // «Hoy 7:00 pm» · «Mañana 7:00 pm» · «Vie 7:00 pm»
  const cuando = (ms) => { const o = diaOff(ms); return (o === 0 ? 'Hoy' : o === 1 ? 'Mañana' : cap(DOW[new Date(ms).getDay()]).slice(0, 3)) + ' ' + hora(ms); };
  // «hoy 7:00 pm» · «mañana 7:00 pm» · «el viernes 7:00 pm»
  const cuandoSale = (ms) => { const o = diaOff(ms); return (o === 0 ? 'hoy' : o === 1 ? 'mañana' : 'el ' + DOW[new Date(ms).getDay()]) + ' ' + hora(ms); };
  // Piezas de la Bandeja (las que no vienen del Calendario)
  const pz = (id, estado, r, ms, extra) => ({ id, estado, red: r, cuenta: CUENTA, fechaHora: ms, bloqueada: false, url: null, error: null, ...extra });
  const SEED = {
    1: pz(1, 'por_aprobar', 'instagram', at(1, 19)),
    2: pz(2, 'por_aprobar', 'tiktok', at(0, 19)),
    3: pz(3, 'por_aprobar', 'instagram', at(2, 9)),
    6: pz(6, 'programada', 'facebook', at(3, 12, 30), { bloqueada: true }),
    7: pz(7, 'programada', 'tiktok', at(2, 19), { bloqueada: true })
  };
  const pieza = (id) => SEED[id] ? { ...SEED[id] } : null;
  // «TikTok · @dralaura · Hoy 7:00 pm»
  const linea = (p) => { const R = RED[p.red] || { nombre: p.red, icon: 'public' }; return R.nombre + ' · ' + p.cuenta + ' · ' + cuando(p.fechaHora); };
  window.__coDatos = { NOW, H, D, CUENTA, FUENTE, fuenteDe, handleDe, RED, legacy, estadoRed, stRed, hace, hora, cuando, cuandoSale, pieza, linea };
})();
