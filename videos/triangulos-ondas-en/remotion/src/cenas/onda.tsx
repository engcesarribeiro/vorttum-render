// Peças do vídeo "triângulos e ondas": fundo escuro, triângulo branco, ondas ciano, ponto laranja.
// Tudo em um SVG 1920x1080; margens >= 96 px (laterais) e >= 54 px (topo/rodapé); textos >= 44 px.
import React from 'react';
import {LM, useLatin} from '../kit/vorttum';

// Paleta VORTTUM por estilo (cor = significado no vídeo inteiro): cyan = a onda, or = a altura/ponto, ink = triângulo.
const CLARO = {bg: '#EFE8DA', ink: '#2A2826', mut: '#5C5348', dim: '#B9AF9C', cyan: '#3F6178', or: '#A4452F', blue: '#4E5A63', neg: '#7E4A6B', green: '#4C6428', panel: '#F6F1E6', gold: '#8F6416'};
const TEMAS: Record<string, typeof CLARO> = {
  v_colagem: {...CLARO, bg: '#D8C9AC', panel: '#F3EDE1', dim: '#B7A98B'},
  v_papel: {...CLARO, bg: '#E9DFCB'},
  v_bauhaus: CLARO,
  recorte: {...CLARO, bg: '#DCCFB4', panel: '#F6F1E6'},
  v_blueprint: {bg: '#2B3236', ink: '#ECE5D6', mut: '#B8AF9F', dim: '#56626A', cyan: '#9FC3D8', or: '#E58A64', blue: '#B9C4CC', neg: '#D9A6C4', green: '#B9C88C', panel: '#323A3E', gold: '#E3B865'},
};
export const C: typeof CLARO = {...CLARO};
let ESTILO = 'v_bauhaus';
export const usarEstilo = (e: string) => { ESTILO = TEMAS[e] ? e : 'v_bauhaus'; Object.assign(C, TEMAS[ESTILO]); };
export const TAU = Math.PI * 2;
export {LM};

export const Tx: React.FC<{x: number; y: number; z?: number; c?: string; w?: number; a?: 'start' | 'middle' | 'end'; rot?: number; children: React.ReactNode}> =
  ({x, y, z = 52, c = C.ink, w = 700, a = 'middle', rot, children}) => (
    <text x={x} y={y} fontFamily={LM} fontSize={z} fontWeight={w} fill={c} textAnchor={a} dominantBaseline="middle"
      transform={rot ? `rotate(${rot} ${x} ${y})` : undefined} style={{whiteSpace: 'pre'}}>{children}</text>
  );

export const L: React.FC<{x1: number; y1: number; x2: number; y2: number; c?: string; w?: number; d?: string; op?: number}> =
  ({x1, y1, x2, y2, c = C.ink, w = 5, d, op = 1}) => <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={c} strokeWidth={w} strokeDasharray={d} strokeLinecap="round" opacity={op} />;

export const Seta: React.FC<{x1: number; y1: number; x2: number; y2: number; c?: string; w?: number}> = ({x1, y1, x2, y2, c = C.ink, w = 6}) => {
  const a = Math.atan2(y2 - y1, x2 - x1), n = Math.hypot(x2 - x1, y2 - y1), h = Math.min(22, n * 0.5);
  if (n < 2) return null;
  const bx = x2 - h * Math.cos(a), by = y2 - h * Math.sin(a);
  return <g><line x1={x1} y1={y1} x2={bx} y2={by} stroke={c} strokeWidth={w} strokeLinecap="round" />
    <polygon points={`${x2},${y2} ${bx - h * 0.55 * Math.sin(a)},${by + h * 0.55 * Math.cos(a)} ${bx + h * 0.55 * Math.sin(a)},${by - h * 0.55 * Math.cos(a)}`} fill={c} /></g>;
};

/** Curva y(u), u de 0 a 1, entre x0 e x1; yc = linha média; amp em px. ate = fração desenhada. */
export const Curva: React.FC<{x0: number; x1: number; yc: number; amp: number; f: (u: number) => number; c?: string; w?: number; ate?: number; op?: number; d?: string}> =
  ({x0, x1, yc, amp, f, c = C.cyan, w = 8, ate = 1, op = 1, d}) => {
    const N = 480, M = Math.max(1, Math.round(N * Math.min(1, ate)));
    let p = '';
    for (let i = 0; i <= M; i++) { const u = i / N; p += `${i ? 'L' : 'M'}${(x0 + (x1 - x0) * u).toFixed(1)},${(yc - amp * f(u)).toFixed(1)}`; }
    return <path d={p} fill="none" stroke={c} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" opacity={op} strokeDasharray={d} />;
  };
export const seno = (ciclos: number, fase = 0) => (u: number) => Math.sin(TAU * ciclos * u + fase);

/** Eixos com nome (e unidade) nos dois: y em cima do eixo vertical, x abaixo da ponta direita. */
export const Eixos: React.FC<{x: number; yc: number; w: number; h: number; xn: string; yn: string; ticks?: [number, string][]; yticks?: [number, string][]}> =
  ({x, yc, w, h, xn, yn, ticks = [], yticks = []}) => (
    <g>
      <Seta x1={x} y1={yc + h} x2={x} y2={yc - h - 16} c={C.mut} w={5} />
      <Seta x1={x} y1={yc} x2={x + w + 16} y2={yc} c={C.mut} w={5} />
      <Tx x={x - 10} y={yc - h - 52} z={52} c={C.mut} a="start">{yn}</Tx>
      <Tx x={x + w} y={yc + h + 62} z={52} c={C.mut} a="end">{xn}</Tx>
      {ticks.map(([u, lab]) => <g key={lab}><L x1={x + w * u} y1={yc - 12} x2={x + w * u} y2={yc + 12} c={C.mut} />
        <Tx x={x + w * u} y={yc + h + 8} z={52} c={C.ink}>{lab}</Tx></g>)}
      {yticks.map(([v, lab]) => <g key={lab}><L x1={x - 12} y1={yc - h * v} x2={x + 12} y2={yc - h * v} c={C.mut} />
        <Tx x={x - 28} y={yc - h * v} z={52} a="end">{lab}</Tx></g>)}
    </g>
  );

export const Ponto: React.FC<{x: number; y: number; r?: number; c?: string}> = ({x, y, r = 20, c = C.or}) =>
  <circle cx={x} cy={y} r={r} fill={c} stroke={C.bg} strokeWidth={4} />;
export const pt = (cx: number, cy: number, r: number, th: number): [number, number] => [cx + r * Math.cos(th), cy - r * Math.sin(th)];
export const Arco: React.FC<{cx: number; cy: number; r: number; th: number; c?: string}> = ({cx, cy, r, th, c = C.or}) => {
  const a = Math.min(th, TAU - 0.001); if (a <= 0.01) return null;
  const [x, y] = pt(cx, cy, r, a);
  return <path d={`M${cx + r},${cy} A${r},${r} 0 ${a > Math.PI ? 1 : 0} 0 ${x},${y}`} fill="none" stroke={c} strokeWidth={6} />;
};

