// Geometria das ilustrações (cada ID monta a sua peça com estas formas).
import type {P} from './material';
import {circ, type Area, type Linha, type Ponto, type Peca} from './material';
export {circ};
export const TAU = Math.PI * 2;
export const rect = (x: number, y: number, w: number, h: number): P[] => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
export const sino = (x0: number, x1: number, yc: number, amp: number, ciclos: number, fase = 0, n = 160): P[] =>
  Array.from({length: n + 1}, (_, i) => [x0 + (x1 - x0) * i / n, yc - amp * Math.sin(TAU * ciclos * i / n + fase)] as P);
export const arco = (cx: number, cy: number, r: number, a0: number, a1: number, n = 36): P[] =>
  Array.from({length: n + 1}, (_, i) => { const a = a0 + (a1 - a0) * i / n; return [cx + r * Math.cos(a), cy - r * Math.sin(a)] as P; });
export const polar = (cx: number, cy: number, r: number, graus: number): P => [cx + r * Math.cos(graus * Math.PI / 180), cy - r * Math.sin(graus * Math.PI / 180)];
export const nova = () => { const a: Area[] = [], l: Linha[] = [], d: Ponto[] = []; return {a, l, d,
  area: (p: P[], c: string) => a.push({p, c}), linha: (p: P[], w: number, c: string, closed = false) => l.push({p, w, c, closed}), ponto: (p: P, r: number, c: string) => d.push({p, r, c}),
  seta(x0: number, y0: number, x1: number, y1: number, w: number, c: string) { const g = Math.atan2(y1 - y0, x1 - x0), h = w * 3.2; l.push({p: [[x0, y0], [x1, y1]], w, c}); l.push({p: [[x1 - h * Math.cos(g - 0.55), y1 - h * Math.sin(g - 0.55)], [x1, y1], [x1 - h * Math.cos(g + 0.55), y1 - h * Math.sin(g + 0.55)]], w, c}); },
  peca(caixas: [number, number, number, number][]): Peca { return {a, l, d, caixas}; }}; };
type N = ReturnType<typeof nova>;
export const falante = (n: N, x: number, y: number, k: number, cor: string, cor2: string, dir = 1) => {
  n.area(rect(x - (dir > 0 ? 80 : -20) * k, y - 60 * k, 60 * k, 120 * k), cor2);
  n.area([[x - 20 * k * dir, y - 60 * k], [x + 70 * k * dir, y - 130 * k], [x + 70 * k * dir, y + 130 * k], [x - 20 * k * dir, y + 60 * k]], cor);
};
export const ondasSom = (n: N, x: number, y: number, k: number, c: string, q = 3, dir = 1) => { for (let i = 1; i <= q; i++) n.linha(arco(x, y, 55 * i * k, dir > 0 ? -0.75 : Math.PI - 0.75, dir > 0 ? 0.75 : Math.PI + 0.75, 18), 10 * k, c); };
export const orelha = (n: N, x: number, y: number, k: number, cor: string, traco: string) => {
  const fora: P[] = [...arco(x, y - 40 * k, 90 * k, Math.PI * 1.05, -0.35, 24), [x + 40 * k, y + 70 * k], [x + 5 * k, y + 130 * k], [x - 45 * k, y + 120 * k], [x - 55 * k, y + 80 * k]];
  n.area(fora, cor); n.linha(arco(x + 5 * k, y - 35 * k, 48 * k, Math.PI * 1.1, -0.9, 20), 10 * k, traco);
};
export const roteador = (n: N, x: number, y: number, k: number, cor: string, traco: string) => {
  n.area(rect(x - 150 * k, y, 300 * k, 90 * k), cor); n.linha([[x - 100 * k, y], [x - 130 * k, y - 140 * k]], 14 * k, traco); n.linha([[x + 100 * k, y], [x + 130 * k, y - 140 * k]], 14 * k, traco);
  [0, 1, 2].forEach((i) => n.ponto([x - 80 * k + i * 55 * k, y + 45 * k], 11 * k, '#f0e7d2'));
};
export const lampada = (n: N, x: number, y: number, k: number, vidro: string, base: string) => {
  n.area([...arco(x, y, 105 * k, -1.05, Math.PI + 1.05, 36), [x - 45 * k, y + 130 * k], [x + 45 * k, y + 130 * k]], vidro);
  n.area(rect(x - 52 * k, y + 134 * k, 104 * k, 62 * k), base);
};
export const microfone = (n: N, x: number, y: number, k: number, cor: string, traco: string) => {
  n.area([...arco(x, y - 60 * k, 55 * k, 0, Math.PI, 18), ...arco(x, y + 20 * k, 55 * k, Math.PI, TAU, 18)], cor);
  n.linha(arco(x, y + 20 * k, 92 * k, Math.PI, TAU, 24), 13 * k, traco); n.linha([[x, y + 112 * k], [x, y + 165 * k]], 13 * k, traco); n.linha([[x - 60 * k, y + 170 * k], [x + 60 * k, y + 170 * k]], 15 * k, traco);
};
export const ouvinte = (n: N, x: number, y: number, k: number, cor: string, traco: string) => {   // vista de cima: cabeça e orelhas
  n.area(circ(x, y, 62 * k, 30), cor); n.linha(arco(x, y - 66 * k, 18 * k, -0.2, Math.PI + 0.2, 12), 11 * k, traco); n.linha(arco(x, y + 66 * k, 18 * k, Math.PI - 0.2, TAU + 0.2, 12), 11 * k, traco);
};
export const relogio = (n: N, x: number, y: number, r: number, face: string, traco: string, alt: string) => {
  n.area(circ(x, y, r, 48), face); n.linha(circ(x, y, r, 48), 10, traco, true);
  for (let i = 0; i < 12; i++) n.linha([polar(x, y, r * 0.8, i * 30), polar(x, y, r * 0.9, i * 30)], 6, traco);
  n.linha([[x, y], polar(x, y, r * 0.55, 90)], 11, traco); n.linha([[x, y], polar(x, y, r * 0.7, -10)], 7, alt); n.ponto([x, y], 12, alt);
};
export const mola = (x: number, y0: number, y1: number, voltas = 9, larg = 44): P[] => { const p: P[] = [[x, y0]]; for (let i = 1; i < voltas * 2; i++) p.push([x + (i % 2 ? larg : -larg), y0 + (y1 - y0) * i / (voltas * 2)]); p.push([x, y1]); return p; };

/** Mão segurando um riscador; (x,y) é a ponta, sx/sy dão o lado para onde o braço sai. */
export function mao(n: any, x: number, y: number, k: number, sx = 1, sy = 1, pele = '#d9a77c', cor = '#2a2826') {
  const p = (a: number, b: number): [number, number] => [x + sx * a * k, y + sy * b * k];
  n.area([p(210, 255), p(270, 215), p(310, 285), p(250, 330)], '#4e5a63');
  n.area([p(75, 105), p(105, 60), p(160, 75), p(225, 125), p(270, 215), p(210, 258), p(140, 220), p(100, 160)], pele);
  n.linha([p(0, 0), p(185, 185)], 22 * k, cor);
  n.linha([p(85, 125), p(62, 80), p(92, 68), p(125, 108)], 24 * k, pele);
  n.linha([p(108, 170), p(150, 140), p(185, 150)], 8 * k, '#8a5a3c');
}
