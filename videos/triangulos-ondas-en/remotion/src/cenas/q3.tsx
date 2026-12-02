// Quadros V07 e V08.
import React from 'react';
import {Tx, L, Curva, Eixos, Ponto, Seta, C, seno, TAU} from './onda';
import {nova, rect, sino, arco, polar, falante, roteador, lampada, circ} from './formas';
import type {Q} from './tipos';

const D = Math.PI / 180;
const regua = (x0: number, y: number, m: number) => <g><L x1={x0} y1={y} x2={x0 + m} y2={y} c={C.mut} w={6} />
  {[0, 0.25, 0.5, 0.75, 1].map((u) => <g key={u}><L x1={x0 + m * u} y1={y - 22} x2={x0 + m * u} y2={y + 22} c={C.mut} w={5} /><Tx x={x0 + m * u} y={y + 62} z={52}>{u === 1 ? '1 m' : String(u)}</Tx></g>)}</g>;
/** ímãs N e S e a espira vista de cima, na arte; devolve as formas */
const imas = (n: ReturnType<typeof nova>, cx: number, cy: number, k: number, th: number, c1: string, c2: string, fio: string) => {
  n.area(rect(cx - 360 * k, cy - 190 * k, 120 * k, 380 * k), c1); n.area(rect(cx + 240 * k, cy - 190 * k, 120 * k, 380 * k), c2);
  const dx = 160 * k * Math.sin(th), dy = 160 * k * Math.cos(th);
  n.linha([[cx - dx, cy - dy], [cx + dx, cy + dy]], 24 * k, fio); n.ponto([cx - dx, cy - dy], 24 * k, fio); n.ponto([cx + dx, cy + dy], 24 * k, fio);
};
const campo = (cx: number, cy: number, k: number) => <g>{[-120, -40, 40, 120].map((o) => <Seta key={o} x1={cx - 225 * k} y1={cy + o * k} x2={cx + 225 * k} y2={cy + o * k} c={C.cyan} w={6} />)}
  <Tx x={cx - 300 * k} y={cy} z={72 * Math.max(0.8, k)} c="#ffffff">N</Tx><Tx x={cx + 300 * k} y={cy} z={72 * Math.max(0.8, k)} c="#ffffff">S</Tx></g>;

export const q3: Record<string, Q> = {
  'V07-F01A': (v) => { const n = nova(); n.area(rect(190, 240, 330, 420), v.c2); n.linha(circ(355, 345, 46, 28), 18, '#161310', true); n.ponto([355, 345], 14, '#161310'); n.linha(circ(355, 545, 82, 32), 22, '#161310', true); n.ponto([355, 545], 32, '#161310'); ondasLinha(n);
    function ondasLinha(q: typeof n) { [1, 2, 3].forEach((i) => q.linha(arco(540, 450, 60 * i, -0.7, 0.7, 16), 14, '#161310')); }
    return {art: n.peca([[130, 190, 700, 520]]), svg: <g>
      <Tx x={960} y={95} z={64}>wavelengths on one 1 m ruler</Tx>
      <Curva x0={920} x1={920 + 840 * 0.78} yc={470} amp={140} f={seno(1)} w={12} /><L x1={920} y1={660} x2={920 + 840 * 0.78} y2={660} c={C.cyan} w={7} /><Tx x={920 + 420 * 0.78} y={720} z={64} c={C.cyan}>440 Hz sound: 78 cm</Tx>
      {regua(920, 850, 840)}<Tx x={480} y={800} z={56}>speaker</Tx></g>}; },
  'V07-F01B': (v) => { const n = nova(), m = 1400, x0 = 260; n.area(rect(x0, 330, m * 0.125, 110), v.c1); n.area(rect(x0, 620, m * 0.06, 110), v.c2); n.area(rect(x0 - 44, 330, 20, 110), '#2a2826'); n.area(rect(x0 - 44, 620, 20, 110), '#2a2826');
    return {art: n.peca([[160, 280, 1600, 520]]), svg: <g>
      <Tx x={960} y={150} z={68}>$ wavelength --scale 1m ▮</Tx>
      <Tx x={560} y={385} z={64} a="start" c="#252321">Wi-Fi 2.4 GHz · 12.5 cm</Tx><Tx x={560} y={675} z={64} a="start" c="#252321">Wi-Fi 5 GHz · 6 cm</Tx>
      {regua(x0, 900, m)}</g>}; },
  'V07-F02': (v) => { const n = nova(); n.linha(circ(640, 700, 220, 70), 30, '#4e5a63', true); n.linha(sino(450, 830, 700, 90, 4), 26, '#2f9a5a'); n.linha([[800, 860], [900, 960]], 46, '#4e5a63');
    return {art: n.peca([[330, 440, 640, 560]]), svg: <g>
      <Curva x0={260} x1={260 + 1400 * 0.78} yc={160} amp={70} f={seno(1)} w={10} />{regua(260, 300, 1400)}
      <circle cx={262} cy={270} r={5} fill={C.green} /><Tx x={300} y={265} z={52} a="start" c={C.green}>550 nm: invisible here</Tx><L x1={265} y1={285} x2={460} y2={500} c={C.green} w={4} d="10 10" />
      <Tx x={1420} y={540} z={68}>zoom × 100,000</Tx><Tx x={1420} y={700} z={100} c={C.green}>550 nm</Tx><Tx x={1420} y={850} z={56}>≈ 1.4 million fit in</Tx><Tx x={1420} y={925} z={56}>one sound wave</Tx></g>}; },
  'V07-F03A': (v) => { const n = nova(); roteador(n, 410, 560, 1.2, v.c2, '#2a2826'); lampada(n, 1510, 470, 1.15, '#d9ab4a', '#4e5a63'); n.linha(sino(660, 1260, 520, 80, 2), 14, v.c1);
    return {art: n.peca([[130, 230, 1660, 540]]), svg: <g>
      <Tx x={960} y={110} z={76}>one family: electromagnetic waves</Tx>
      <Tx x={410} y={860} z={60}>Wi-Fi</Tx><Tx x={1510} y={860} z={60}>light</Tx><Tx x={960} y={860} z={64} c={C.or}>no air needed</Tx><Tx x={960} y={980} z={52} c={C.mut}>propagation in empty space</Tx></g>}; },
  'V07-F03B': (v) => { const n = nova(), X = 330, Wd = 1250, Y = 540;
    n.area([[X, Y], [X + Wd, Y], [X + Wd, Y - 290], [X, Y - 290]], '#e39a76');
    n.area([[X, Y], [X + Wd, Y], [X + Wd - 220, Y + 250], [X - 220, Y + 250]], '#7fa6c9');
    const E = sino(X, X + Wd, Y, 250, 2), B = Array.from({length: 161}, (_, i) => { const u = i / 160, a = Math.sin(TAU * 2 * u); return [X + Wd * u - 160 * a, Y + 180 * a] as [number, number]; });
    const d = (p: [number, number][]) => 'M' + p.map((q) => q.join(',')).join(' L');
    const xp = X + Wd / 8;
    return {art: n.peca([[90, 200, 1740, 660]]), svg: <g>
      <Tx x={960} y={110} z={56}>ideal plane wave in empty space</Tx>
      {[[E, '#a8321c'], [B, '#14457a']].map(([p, c]) => <g key={c as string}><path d={d(p as any)} fill="none" stroke="#fffaf0" strokeWidth={24} strokeLinecap="round" /><path d={d(p as any)} fill="none" stroke={c as string} strokeWidth={12} strokeLinecap="round" /></g>)}
      <Seta x1={X} y1={Y} x2={1760} y2={Y} c="#141212" w={8} />
      <L x1={xp} y1={Y - 250} x2={xp} y2={Y} c="#141212" w={7} d="12 10" /><L x1={xp} y1={Y} x2={xp - 160} y2={Y + 180} c="#141212" w={7} d="12 10" />
      <circle cx={xp} cy={Y - 250} r={18} fill="#a8321c" stroke="#fffaf0" strokeWidth={6} /><circle cx={xp - 160} cy={Y + 180} r={18} fill="#14457a" stroke="#fffaf0" strokeWidth={6} />
      <rect x={1560} y={640} width={250} height={76} fill="#fffaf0" /><Tx x={1685} y={680} z={52} c="#141212">travel →</Tx>
      <Tx x={500} y={930} z={56} c="#f0a578">E field</Tx><Tx x={1250} y={930} z={56}>B ⟂ E: 90° in space</Tx>
      <Tx x={500} y={1000} z={56} c="#9fc3e0">B field</Tx><Tx x={1250} y={1000} z={56}>in phase: peaks together</Tx></g>}; },
  'V07-F04': (v) => { const n = nova(); n.area(rect(200, 380, 230, 220), v.c2); n.area([[430, 410], [560, 340], [560, 640], [430, 570]], '#c9a85e'); n.area([[600, 440], [760, 380], [720, 500], [770, 620], [600, 540]], v.c1);
    return {art: n.peca([[130, 250, 720, 500]]), svg: <g>
      <Tx x={960} y={110} z={72}>height = field strength, not a path</Tx>
      <L x1={920} y1={500} x2={1780} y2={500} w={8} />{Array.from({length: 22}, (_, i) => <Seta key={i} x1={935 + i * 39} y1={500} x2={935 + i * 39} y2={500 - 190 * Math.sin(i / 21 * TAU * 2)} c={C.or} w={6} />)}
      <Tx x={1350} y={760} z={60} c={C.green}>the ray travels straight</Tx><Tx x={490} y={850} z={56}>light source</Tx><Tx x={960} y={970} z={52} c={C.mut}>arrows are field values, not distances</Tx></g>}; },
  'V07-F05': (v) => { const n = nova(), amps = [1, 0.55, 0.85, 0.7], fs = [0, Math.PI / 2, Math.PI, -Math.PI / 4];
    amps.forEach((a, k) => { const x = 270 + k * 350; n.area(rect(x, 322, 322, 450), k % 2 ? '#3d4472' : '#2b2f52'); n.area(rect(x + 60, 880 - 80 * a, 200, 80 * a), ['#d95f43', '#e8a24a', '#6fb3d8', '#8fc46a'][k]); });
    const d = (p: [number, number][]) => 'M' + p.map((q) => q.join(',')).join(' L');
    return {art: n.peca([[160, 280, 1600, 620]]), svg: <g>
      <Tx x={960} y={110} z={72}>one subcarrier, illustrative</Tx>
      {amps.map((a, k) => <path key={k} d={d(sino(260 + k * 350, 260 + (k + 1) * 350, 540, 200 * a, 3, fs[k], 90) as any)} fill="none" stroke={['#ff9a7e', '#ffd27a', '#a9dcf5', '#c6eba0'][k]} strokeWidth={11} strokeLinejoin="round" />)}
      {[1, 2, 3].map((k) => <L key={k} x1={260 + k * 350} y1={320} x2={260 + k * 350} y2={860} c="#EFE9DA" w={5} d="12 12" />)}
      {[0, 1, 2, 3].map((k) => <Tx key={k} x={435 + k * 350} y={225} z={52}>symbol {k + 1}</Tx>)}
      <Tx x={960} y={970} z={52}>amplitude and phase change between symbols · time →</Tx></g>}; },
  'V08-F01': (v) => { const n = nova(); imas(n, 960, 520, 1.5, 0.6, v.c1, '#4e5a63', '#e58a64'); n.linha([[960, 130], [960, 910]], 12, '#c9ced8');
    return {art: n.peca([[330, 110, 1260, 820]]), svg: <g>{campo(960, 520, 1.5)}
      <Tx x={190} y={520} z={56}>loop</Tx><Tx x={1730} y={520} z={56} c={C.cyan}>field</Tx><Tx x={960} y={990} z={56}>ideal generator, nothing connected</Tx></g>}; },
  'V08-F02': (v) => { const n = nova(); imas(n, 480, 330, 0.8, 0, v.c1, v.c2, '#b3541f'); imas(n, 480, 760, 0.8, Math.PI / 2, v.c1, v.c2, '#b3541f');
    return {art: n.peca([[150, 140, 660, 380], [150, 580, 660, 380]]), svg: <g>
      <Tx x={480} y={90} z={52}>face-on: maximum flux</Tx><Tx x={480} y={992} z={52}>edge-on: zero flux</Tx>
      <Eixos x={960} yc={540} w={800} h={270} xn="time →" yn="magnetic flux" /><Curva x0={960} x1={1760} yc={540} amp={230} f={(u) => Math.cos(u * 2 * TAU)} w={11} />
      <Ponto x={960} y={310} /><Ponto x={1060} y={540} /><Tx x={1360} y={940} z={60} c={C.cyan}>cosine: starts at the top</Tx></g>}; },
  'V08-F03A': (v) => { const n = nova(); n.area(rect(200, 330, 340, 440), v.c2); for (let i = 0; i < 6; i++) n.linha(rect(240 + i * 12, 370 + i * 12, 260 - i * 24, 360 - i * 24), 9, '#b3541f', true);
    return {art: n.peca([[110, 250, 520, 620]]), svg: <g>
      <Eixos x={820} yc={322} w={920} h={170} xn="" yn="magnetic flux" /><Curva x0={820} x1={1740} yc={322} amp={140} f={(u) => Math.cos(u * 2 * TAU)} w={10} />
      <Eixos x={820} yc={770} w={920} h={170} xn="time →" yn="induced voltage" /><Curva x0={820} x1={1740} yc={770} amp={140} f={seno(2)} c={C.or} w={10} />
      <L x1={1280} y1={182} x2={1280} y2={770} c={C.mut} w={5} d="12 12" /><Ponto x={1280} y={182} c={C.cyan} /><Ponto x={1280} y={770} />
      <Tx x={1500} y={96} z={56}>flux max → voltage 0</Tx><Tx x={370} y={940} z={56}>coil</Tx></g>}; },
  'V08-F03B': (v) => { const n = nova(); n.area([[200, 900], [560, 200], [680, 200], [320, 900]], v.c1); n.area(circ(520, 640, 150), '#d9ab4a'); n.linha(arco(520, 640, 220, 0, Math.PI / 2, 24), 30, '#23201d'); n.linha([[520, 640], [740, 640]], 18, '#23201d'); n.linha([[520, 640], [520, 420]], 18, '#23201d');
    return {art: n.peca([[130, 150, 700, 800]]), svg: <g>
      <Eixos x={960} yc={320} w={800} h={170} xn="" yn="magnetic flux" /><Curva x0={960} x1={1760} yc={320} amp={140} f={(u) => Math.cos(u * 2 * TAU)} w={10} />
      <Eixos x={960} yc={760} w={800} h={170} xn="time →" yn="induced voltage" /><Curva x0={960} x1={1760} yc={760} amp={140} f={seno(2)} c={C.or} w={10} />
      <L x1={1060} y1={320} x2={1060} y2={620} c={C.mut} w={5} d="12 12" /><Ponto x={1060} y={320} c={C.cyan} /><Ponto x={1060} y={620} />
      <Tx x={480} y={995} z={52}>flux 0 → voltage peak</Tx><Tx x={480} y={90} z={60}>quarter cycle (90°)</Tx></g>}; },
  'V08-F04A': (v) => { const n = nova(); imas(n, 960, 380, 1.05, 0.8, v.c1, v.c2, '#e58a64');
    const card = (x: number, y: number, t: string, w = 360) => <g key={t}><rect x={x - w / 2} y={y - 70} width={w} height={140} rx={16} fill={C.panel} stroke={C.mut} strokeWidth={5} /><Tx x={x} y={y} z={68}>{t}</Tx></g>;
    return {art: n.peca([[490, 120, 940, 520]]), svg: <g>{campo(960, 380, 1.05)}
      {card(280, 280, 'N = 100')}{card(1640, 280, 'B = 0.1 T')}{card(620, 790, 'A = 0.02 m²', 480)}{card(1300, 790, 'f = 60 Hz', 400)}<Tx x={960} y={970} z={56} c={C.mut}>illustrative values</Tx></g>}; },
  'V08-F04B': (v) => { const n = nova(); for (let i = 0; i < 7; i++) n.linha(rect(240 + i * 34, 300 + i * 6, 220, 440), 20, i === 6 ? '#e0b48a' : '#a9adb5', true);
    return {art: n.peca([[130, 200, 680, 680]]), svg: <g>
      <rect x={900} y={220} width={880} height={640} rx={20} fill={C.panel} stroke={C.mut} strokeWidth={5} />
      <Tx x={1340} y={330} z={56} c={C.mut}>peak voltage = NBA·2πf</Tx><Tx x={1340} y={470} z={150} c={C.or}>≈ 75 V</Tx><L x1={960} y1={580} x2={1720} y2={580} c={C.dim} />
      <Tx x={1340} y={660} z={56} c={C.mut}>after maximum flux</Tx><Tx x={1340} y={780} z={100} c={C.cyan}>≈ 4.17 ms</Tx><Tx x={470} y={950} z={52} c={C.mut}>illustrative values</Tx></g>}; },
  'V08-F05': (v) => { const n = nova(), cx = 480, cy = 560, r = 280; n.linha(circ(cx, cy, r, 24), 9, '#e9e2d0', true); n.linha([[cx, cy], [cx, cy - r]], 12, v.c2); n.linha([[cx, cy], [cx + r, cy]], 12, v.c1); n.linha([[cx + 46, cy], [cx + 46, cy - 46], [cx, cy - 46]], 7, '#e9e2d0'); n.ponto([cx, cy - r], 48, v.c2); n.ponto([cx + r, cy], 48, v.c1);
    return {art: n.peca([[110, 180, 760, 760]]), svg: <g>
      <Eixos x={960} yc={560} w={800} h={280} xn="time →" yn="height (scaled)" /><Curva x0={960} x1={1760} yc={560} amp={240} f={(u) => Math.cos(u * 2 * TAU)} w={10} /><Curva x0={960} x1={1760} yc={560} amp={240} f={seno(2)} c={C.or} w={10} />
      <Tx x={490} y={100} z={60} c={C.cyan}>flux dot: cosine</Tx><Tx x={1340} y={100} z={60} c={C.or}>voltage dot: sine</Tx><Tx x={490} y={1000} z={60}>90° apart</Tx></g>}; },
};
