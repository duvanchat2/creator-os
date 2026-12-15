import React, {useMemo} from 'react';
import {AbsoluteFill, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, continueRender, delayRender} from 'remotion';

export type Palabra = {texto: string; inicio: number; fin: number};
export type Pagina = {inicio: number; fin: number; palabras: Palabra[]};
export type CaptionsProps = {
  ancho: number;
  alto: number;
  fps: number;
  duracion_s: number;
  paginas: Pagina[];
  fuente: {familia: string; archivo: string | null};
  estilo: {
    tamano: number;
    color_texto: string;
    color_resaltado: string | null; // null = todo del mismo color (sin resaltar la palabra que se dice)
    color_borde: string;
    grosor_borde: number;
    sombra: number;
    color_sombra: string;
    opacidad_sombra: number;
    alineacion: number; // 1-9, numeracion ASS
    margen_izq: number;
    margen_der: number;
    margen_v: number;
    mayusculas: boolean;
    animacion: 'ninguna' | 'suave' | 'rebote';
  };
};

export const propsPorDefecto: CaptionsProps = {
  ancho: 1080, alto: 1920, fps: 30, duracion_s: 1, paginas: [],
  fuente: {familia: 'sans-serif', archivo: null},
  estilo: {
    tamano: 66, color_texto: '#FFFFFF', color_resaltado: null, color_borde: '#000000', grosor_borde: 3,
    sombra: 1.5, color_sombra: '#000000', opacidad_sombra: 0.6, alineacion: 2,
    margen_izq: 90, margen_der: 90, margen_v: 460, mayusculas: false, animacion: 'ninguna',
  },
};

const hexAlfa = (hex: string, a: number) =>
  hex + Math.round(Math.max(0, Math.min(1, a)) * 255).toString(16).padStart(2, '0');

const useFuente = (f: CaptionsProps['fuente']) => {
  const [handle] = React.useState(() => (f.archivo ? delayRender('fuente') : null));
  React.useEffect(() => {
    if (!f.archivo || handle === null) return;
    const face = new FontFace(f.familia, `url(${staticFile(f.archivo)})`);
    face.load().then((ff) => { (document as any).fonts.add(ff); continueRender(handle); })
      .catch(() => continueRender(handle)); // sin la fuente se dibuja con la de respaldo, nunca se cuelga
  }, [f.archivo, f.familia, handle]);
};

export const Captions: React.FC<CaptionsProps> = (props) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {estilo: e, paginas, fuente} = props;
  useFuente(fuente);
  const t = frame / fps;
  const pagina = useMemo(() => paginas.find((p) => t >= p.inicio && t < p.fin), [paginas, t]);
  if (!pagina) return <AbsoluteFill />;

  const dentro = t - pagina.inicio;
  const fuera = pagina.fin - t;
  const aparece = e.animacion === 'ninguna' ? 1 : interpolate(dentro, [0, 0.12], [0, 1], {extrapolateRight: 'clamp'});
  const desaparece = e.animacion === 'ninguna' ? 1 : interpolate(fuera, [0, 0.08], [0, 1], {extrapolateRight: 'clamp'});
  const alfa = Math.min(aparece, desaparece);

  // posicion por la numeracion ASS: 1-3 abajo, 4-6 centro, 7-9 arriba; 1/4/7 izq, 2/5/8 centro, 3/6/9 der
  const fila = e.alineacion <= 3 ? 'abajo' : e.alineacion <= 6 ? 'centro' : 'arriba';
  const col = [1, 4, 7].includes(e.alineacion) ? 'izq' : [3, 6, 9].includes(e.alineacion) ? 'der' : 'centro';
  const caja: React.CSSProperties = {
    position: 'absolute', left: e.margen_izq, right: e.margen_der, display: 'flex',
    justifyContent: col === 'izq' ? 'flex-start' : col === 'der' ? 'flex-end' : 'center',
    ...(fila === 'abajo' ? {bottom: e.margen_v} : fila === 'arriba' ? {top: e.margen_v} : {top: 0, bottom: 0, alignItems: 'center'}),
  };
  const borde = e.grosor_borde > 0 ? e.grosor_borde * 2 : 0; // el borde de ASS crece hacia afuera: se dibuja a doble grosor
  const sombras = [
    ...(e.sombra > 0 ? [`${e.sombra}px ${e.sombra}px 0 ${hexAlfa(e.color_sombra, e.opacidad_sombra)}`] : []),
  ].join(', ');

  return (
    <AbsoluteFill>
      <div style={{...caja, opacity: alfa}}>
        <div style={{
          textAlign: col === 'izq' ? 'left' : col === 'der' ? 'right' : 'center',
          fontFamily: `'${fuente.familia}', sans-serif`, fontSize: e.tamano, lineHeight: 1.2, fontWeight: 400,
          WebkitTextStroke: borde ? `${borde}px ${e.color_borde}` : undefined, paintOrder: 'stroke fill',
          textShadow: sombras || undefined,
        }}>
          {pagina.palabras.map((w, i) => {
            const activa = t >= w.inicio && t < w.fin;
            const color = e.color_resaltado && activa ? e.color_resaltado : e.color_texto;
            const salto = e.animacion === 'rebote' && activa
              ? spring({frame: frame - Math.round(w.inicio * fps), fps, config: {damping: 9, stiffness: 220, mass: 0.6}, durationInFrames: 12})
              : 1;
            const escala = e.animacion === 'rebote' && activa ? 0.85 + 0.2 * salto : 1;
            const txt = e.mayusculas ? w.texto.toUpperCase() : w.texto;
            return (
              <span key={i} style={{color, display: 'inline-block', transform: `scale(${escala})`, marginRight: '0.34em'}}>
                {txt}
              </span>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};
