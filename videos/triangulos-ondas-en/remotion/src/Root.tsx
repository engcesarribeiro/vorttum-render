import React from 'react';
import {Composition} from 'remotion';
import {Cena} from './Cena';
import DADOS from './dados.json';

// Uma composição por parte independente (20). Os tempos reais da voz chegam em props (render.py).
export const Root: React.FC = () => (
  <>
    {Object.keys((DADOS as any).cenas).map((nome) => (
      <Composition key={nome} id={nome.replace(/_/g, '-')} component={Cena as React.FC<any>} width={1920} height={1080} fps={30} durationInFrames={30}
        defaultProps={{cena: nome, falas: [], duracao: 1}}
        calculateMetadata={({props}) => { const p = props as any; const fps = p.fps || 30; return {fps, durationInFrames: Math.max(1, Math.round(p.duracao * fps)), props: {...p, cena: nome}}; }} />
    ))}
  </>
);
