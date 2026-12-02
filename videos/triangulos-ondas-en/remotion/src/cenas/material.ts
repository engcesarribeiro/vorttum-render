// Tipos e o contorno circular usados por formas.ts (a ilustração já vem pronta em public/camadas).
export type P = [number, number];
const TAU = Math.PI * 2;
export type Area = {p: P[]; c: string};
export type Linha = {p: P[]; w: number; c: string; closed?: boolean};
export type Ponto = {p: P; r: number; c: string};
export type Peca = {a?: Area[]; l?: Linha[]; d?: Ponto[]; caixas: [number, number, number, number][]};
export const circ = (cx: number, cy: number, r: number, n = 40): P[] => Array.from({length: n}, (_, i) => [cx + r * Math.cos(i / n * TAU), cy + r * Math.sin(i / n * TAU)] as P);
