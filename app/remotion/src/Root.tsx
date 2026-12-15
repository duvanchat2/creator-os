import React from 'react';
import {Composition} from 'remotion';
import {Captions, CaptionsProps, propsPorDefecto} from './Captions';

// El motor pasa el ancho, el alto, los fotogramas y los subtitulos por --props: aqui no hay ningun estilo.
export const Root: React.FC = () => (
  <Composition
    id="Subtitulos"
    component={Captions}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={30}
    defaultProps={propsPorDefecto}
    calculateMetadata={({props}: {props: CaptionsProps}) => ({
      width: props.ancho,
      height: props.alto,
      fps: props.fps,
      durationInFrames: Math.max(1, Math.ceil(props.duracion_s * props.fps)),
    })}
  />
);
