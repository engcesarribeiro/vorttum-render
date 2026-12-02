// Anima os quadros aprovados: fundo e ilustração são imagens; a camada exata (SVG) entra na palavra da narração.
// No fim de cada trecho a tela fica idêntica ao quadro aprovado.
import React, {useLayoutEffect, useRef} from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {useLatin} from './kit/vorttum';
import {tema} from './cenas/bases';
import {q1} from './cenas/q1';
import {q2} from './cenas/q2';
import {q3} from './cenas/q3';
import {q4} from './cenas/q4';
import DADOS from './dados.json';

const QUADROS = {...q1, ...q2, ...q3, ...q4};
type Fala = {inicio: number; duracao: number; palavras: [string, number][]};
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const lim = (x: number) => Math.max(0, Math.min(1, x));

/** instante em que cada trecho e cada âncora são falados */
export const linha = (cena: string, falas: Fala[], duracao: number) => {
  const itens = (DADOS as any).cenas[cena] as any[];
  const idx = falas.map((f) => { let s = ''; const ini: [number, number][] = []; for (const [w, t] of f.palavras) { ini.push([s.length, t]); s += norm(w); } return {s, ini}; });
  const tempo = (k: number, pos: number) => { let t = idx[k].ini[0][1]; for (const [c, x] of idx[k].ini) if (c <= pos) t = x; return t; };
  const cursor: number[] = falas.map(() => 0);
  const clips = itens.map((it) => {
    const alvo = norm(it.trecho);
    let p = idx[it.fala].s.indexOf(alvo.slice(0, 14), cursor[it.fala]);
    if (p < 0) { console.warn('trecho sem âncora ' + it.id); p = cursor[it.fala]; }
    cursor[it.fala] = p + 14;
    return {...it, pos: p, ini: tempo(it.fala, p) - 0.15, fim: 0};
  });
  clips.forEach((c, i) => { if (i === 0) c.ini = 0; c.fim = i + 1 < clips.length ? clips[i + 1].ini : duracao; });
  return clips.map((c) => {
    const entradas: {u: number; t: number}[] = [];
    for (const [us, frase, seq] of c.anc as [number[], string, boolean][]) {
      const p = idx[c.fala].s.indexOf(norm(frase), c.pos);
      if (p < 0) console.warn(`âncora não encontrada ${c.id}: ${frase}`);
      const t = p < 0 ? c.ini + 0.3 : tempo(c.fala, p);
      const t0 = Math.max(c.ini + 0.1, Math.min(t - 0.08, c.fim - 1.4));
      const janela = Math.max(0, Math.min(5, c.fim - 1.4 - t0));
      us.forEach((u, k) => entradas.push({u, t: seq ? t0 + janela * k / us.length : t0}));
    }
    return {...c, entradas};
  });
};

export const Cena: React.FC<{cena: string; falas: Fala[]; duracao: number}> = ({cena, falas, duracao}) => {
  useLatin();
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const clips = linha(cena, falas, duracao);
  const clip = clips.find((c) => t >= c.ini && t < c.fim) ?? clips[clips.length - 1];
  const tm = tema(clip.variante, clip.base);                       // define a paleta usada pelo quadro
  const {svg} = QUADROS[clip.id](tm.v);
  const ref = useRef<SVGSVGElement>(null);
  const extra = useRef<SVGGElement>(null);
  const entra = Math.min(lim((t - clip.ini) / 0.25), lim((clip.fim - t) / 0.2));
  const limite = clip.fim - 0.6;                                   // daqui em diante: quadro aprovado completo e parado

  useLayoutEffect(() => {
    const raiz = ref.current!.firstElementChild!;
    const unidades = [...raiz.children] as SVGElement[];
    const curvas: {el: SVGPathElement; a: number; d: number; u: number}[] = [];
    const tracos: string[] = [];
    const progresso: Record<number, number> = {};
    unidades.forEach((el, u) => {
      const e = clip.entradas.find((x: any) => x.u === u);
      const a = e ? e.t : clip.ini;
      const ps = (el.tagName === 'path' ? [el] : [...el.querySelectorAll('path')]).filter((p) => p.getAttribute('fill') === 'none' && !p.getAttribute('stroke-dasharray')) as SVGPathElement[];
      const d = Math.max(0.2, Math.min(6, Math.max(2.2, 0.45 * (clip.fim - a)), limite - a));
      const p = lim((t - a) / d);
      progresso[u] = p;
      el.style.opacity = String(Number(el.getAttribute('opacity') ?? 1) * (ps.length && el.tagName === 'path' ? (t >= a ? 1 : 0) : e ? lim((t - a) / 0.35) : 1));
      ps.forEach((c) => {
        const n = c.getTotalLength();
        c.style.strokeDasharray = p >= 1 ? '' : `${n} ${n}`;
        c.style.strokeDashoffset = p >= 1 ? '' : String(n * (1 - p));
        c.style.visibility = p <= 0 ? 'hidden' : '';
        if (el.tagName === 'path') curvas.push({el: c, a, d, u});
      });
    });
    // ponta da curva sendo desenhada e, depois, um ponto que a percorre de novo; some antes do fim do trecho
    for (const c of curvas.slice(0, 3)) {
      const n = c.el.getTotalLength(), dt = t - c.a;
      if (dt <= 0 || t >= limite) continue;
      const u = dt < c.d ? dt / c.d : ((dt - c.d) / 4) % 1;
      const q = c.el.getPointAtLength(n * u);
      const op = Math.min(lim((limite - t) / 0.4), dt < c.d ? 1 : lim(u / 0.05) * lim((1 - u) / 0.05));
      const w = Number(c.el.getAttribute('stroke-width') ?? 8);
      tracos.push(`<circle cx="${q.x}" cy="${q.y}" r="${w * 1.35}" fill="${c.el.getAttribute('stroke')}" opacity="${op}"/>`);
    }
    for (const [cx, cy, r, fim, fase, curva] of clip.orb as number[][]) {
      const c = curvas.find((x) => x.u === curva);
      const a = c ? c.a : clip.ini + 0.3, d = c ? c.d : Math.max(0.5, Math.min(7, limite - a - 0.4));
      const p = c ? progresso[curva] : lim((t - a) / d);
      const op = Math.min(lim((t - a) / 0.3), lim((limite - t) / 0.4));
      if (op <= 0) continue;
      const g = (fase + (fim) * p) * Math.PI / 180, x = cx + r * Math.cos(g), y = cy - r * Math.sin(g);
      tracos.push(`<g opacity="${op}"><line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="${tm.or}" stroke-width="7" stroke-linecap="round"/><circle cx="${x}" cy="${y}" r="34" fill="none" stroke="#fffaf0" stroke-width="14"/><circle cx="${x}" cy="${y}" r="34" fill="none" stroke="${tm.or}" stroke-width="8"/></g>`);
      if (c && p < 1) { const q = c.el.getPointAtLength(c.el.getTotalLength() * p); tracos.push(`<line x1="${x}" y1="${y}" x2="${q.x}" y2="${q.y}" stroke="${tm.or}" stroke-width="5" stroke-dasharray="12 12" opacity="${op}"/>`); }
    }
    extra.current!.innerHTML = tracos.join('');
  });

  return (
    <AbsoluteFill style={{background: tm.bg}}>
      <Img src={staticFile(`camadas/${clip.id}-fundo.webp`)} style={{position: 'absolute', width: 1920, height: 1080}} />
      <AbsoluteFill style={{opacity: entra}}>
        <Img src={staticFile(`camadas/${clip.id}-arte.webp`)} style={{position: 'absolute', width: 1920, height: 1080}} />
        <svg key={clip.id} ref={ref} width={1920} height={1080} style={{position: 'absolute'}}>{svg}</svg>
        <svg width={1920} height={1080} style={{position: 'absolute'}}><g ref={extra} /></svg>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
