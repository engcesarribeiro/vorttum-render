// Variantes (identidade/paleta) e bases visuais (superfície/composição). Enfeites fora da margem segura (96 x 54).
import React from 'react';

import {C} from './onda';

export type Acentos = {c1: string; c2: string; gold: string; extra: string};
export const VARIANTES: Record<string, Acentos> = {
  v_bauhaus: {c1: '#A4452F', c2: '#4E5A63', gold: '#8F6416', extra: '#C9A86A'},
  v_blueprint: {c1: '#C9694B', c2: '#9AA6AD', gold: '#D2B47E', extra: '#9CA77A'},
  v_colagem: {c1: '#A4452F', c2: '#3F6178', gold: '#8F6416', extra: '#4E5A63'},
  v_doc: {c1: '#DB7350', c2: '#8FB0C4', gold: '#E3B865', extra: '#A6BA72'},
  v_marfim: {c1: '#9C3D27', c2: '#3F6178', gold: '#8A6014', extra: '#5F7A3A'},
  v_papel: {c1: '#A63F25', c2: '#35566C', gold: '#8F6416', extra: '#4C6428'},
  v_quadro: {c1: '#B5472C', c2: '#3F6178', gold: '#8F6416', extra: '#4C6428'},
  v_remotion: {c1: '#B5472C', c2: '#2F5A78', gold: '#9A6B16', extra: '#5F7A3A'},
};
const ESCURAS = new Set(['documentario', 'blueprint', 'lousa', 'darkui', 'terminal']);
const FUNDO: Record<string, string> = {documentario: '#1C1D22', blueprint: '#28323A', lousa: '#26352E', darkui: '#17191F', terminal: '#161A17',
  colagem: '#D8C9AC', recorte: '#DCCFB4', envelhecido: '#E9DFCB', papel: '#F2EAD8', bauhaus: '#EFE8DA', quadro: '#F4EFE4', retro: '#CDB68E', jornal: '#E4DECF'};

export const tema = (variante: string, base: string) => {
  const v = VARIANTES[variante], escuro = ESCURAS.has(base);
  const claro = (h: string) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(h.slice(i, i + 2), 16) * 0.55 + 255 * 0.45).toString(16).padStart(2, '0')).join('');
  const c1 = escuro && variante !== 'v_doc' ? claro(v.c1) : v.c1, c2 = escuro && variante !== 'v_doc' ? claro(v.c2) : v.c2, gold = escuro && variante !== 'v_doc' ? claro(v.gold) : v.gold;
  const t = {bg: FUNDO[base], ink: escuro ? '#EFE9DA' : '#252321', mut: escuro ? '#CFC8B8' : '#453F36', dim: escuro ? '#6A6F76' : '#A99F8C',
    cyan: c2, or: c1, blue: c2, neg: escuro ? '#E3A8C6' : '#74395F', green: escuro ? '#B9C88C' : v.extra, panel: escuro ? '#2E3038' : '#F8F3E8', gold};
  Object.assign(C, t);
  return {...t, escuro, v};
};

