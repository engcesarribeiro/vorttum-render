import {useEffect, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';

/** Latin Modern (a fonte do LaTeX), regular e negrito, carregada de public/vorttum/fonts (licença GUST). */
export const LM = 'Latin Modern';
let carregada: Promise<unknown> | null = null;
export const useLatin = () => {
  const [h] = useState(() => delayRender('latin modern'));
  useEffect(() => {
    if (!carregada) {
      const fs = [
        new FontFace(LM, `url(${staticFile('vorttum/fonts/lmroman10-regular.otf')})`, {weight: '400', style: 'normal'}),
        new FontFace(LM, `url(${staticFile('vorttum/fonts/lmroman10-bold.otf')})`, {weight: '700', style: 'normal'}),
      ];
      carregada = Promise.all(fs.map((f) => f.load().then((x) => document.fonts.add(x))));
    }
    carregada.then(() => continueRender(h)).catch(() => continueRender(h));
  }, [h]);
};

