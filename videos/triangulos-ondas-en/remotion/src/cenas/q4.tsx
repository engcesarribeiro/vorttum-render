// Quadros V09 e V10.
import React from 'react';
import {Tx, L, Curva, Eixos, Ponto, Seta, C, seno, TAU, pt} from './onda';
import {nova, rect, sino, arco, polar, falante, ondasSom, ouvinte, mola, circ, mao} from './formas';
import type {Q} from './tipos';

const D = Math.PI / 180;
const soma = (k: number) => (u: number) => { const x = u * 2 * TAU; let s = 0; for (let i = 0; i < k; i++) s += Math.sin((2 * i + 1) * x) / (2 * i + 1); return 4 / Math.PI * s; };
const pista = (y: number, nome: string, cor: string, f: (u: number) => number, amp: number) => <g><Tx x={400} y={y} z={52} a="end" c={cor}>{nome}</Tx><L x1={460} y1={y} x2={1500} y2={y} c={C.dim} w={3} /><Curva x0={460} x1={1500} yc={y} amp={amp} f={f} c={cor} w={9} /></g>;

export const q4: Record<string, Q> = {
  'V09-F01': (v) => { const n = nova(); falante(n, 330, 290, 0.9, v.c2, '#4e5a63'); falante(n, 330, 730, 0.9, v.c1, '#4e5a63'); ouvinte(n, 1420, 510, 1.3, '#e2bd93', '#4a2f22');
    n.linha([[470, 300], [1300, 495]], 9, v.c2); n.linha([[470, 720], [1300, 525]], 9, v.c1);
    return {art: n.peca([[150, 130, 1620, 760]]), svg: <g>
      <Tx x={960} y={92} z={56} c={C.mut}>top view · ideal case: no echoes</Tx>
      <Tx x={850} y={260} z={60} c="#252321">equal paths</Tx><Tx x={1640} y={510} z={60} c="#252321">you</Tx><Tx x={960} y={975} z={64}>same 440 Hz, equal amplitude on arrival</Tx></g>}; },
  'V09-F02': (v) => { const n = nova(); n.linha(sino(460, 1500, 265, 75, 3), 10, v.c2); n.linha(sino(460, 1500, 475, 75, 3), 10, v.c1); n.linha(sino(460, 1500, 800, 150, 3), 14, '#17130f');
    [265, 475].forEach((y) => n.seta(1540, y, 1640, y + (y < 300 ? 60 : -60), 8, '#17130f'));
    return {art: n.peca([[420, 160, 1300, 840]]), svg: <g>
      <Tx x={380} y={265} z={52} a="end" c={C.cyan}>speaker 1</Tx><Tx x={380} y={475} z={52} a="end" c={C.or}>speaker 2</Tx><Tx x={380} y={800} z={52} a="end">sum</Tx>
      <Tx x={960} y={95} z={76} c={C.gold}>0° → amplitude 2</Tx></g>}; },
  'V09-F03A': (v) => { const n = nova(); falante(n, 700, 330, 0.8, v.c2, '#1d1b19'); falante(n, 540, 760, 0.8, v.c1, '#1d1b19'); ouvinte(n, 1450, 545, 0.9, '#e2bd93', '#1d1b19');
    n.linha([[800, 340], [1370, 530]], 8, v.c2); n.linha([[640, 750], [1370, 560]], 8, v.c1); n.linha([[540, 920], [700, 920]], 10, v.c1); n.linha([[540, 890], [540, 950]], 8, '#1d1b19'); n.linha([[700, 890], [700, 950]], 8, '#1d1b19');
    return {art: n.peca([[330, 190, 1260, 800]]), svg: <g>
      <Tx x={960} y={100} z={68}>move one speaker back half a wavelength</Tx>
      <Tx x={900} y={920} z={64} a="start" c="#252321">39 cm</Tx><Tx x={1760} y={545} z={56}>you</Tx><Tx x={205} y={730} z={52} c={C.or}>volume</Tx><Tx x={205} y={800} z={52} c={C.or}>up to</Tx><Tx x={205} y={870} z={52} c={C.mut}>match</Tx></g>}; },
  'V09-F03B': (v) => { const n = nova(); falante(n, 330, 470, 1.15, '#2a1a0e', '#2a1a0e'); falante(n, 1590, 470, 1.15, '#2a1a0e', '#2a1a0e', -1); ouvinte(n, 960, 520, 1.2, '#2a1a0e', '#2a1a0e');
    return {art: n.peca([[130, 190, 1660, 560]]), svg: <g>
      <Tx x={960} y={100} z={76}>what pressure change is left?</Tx>
      <Curva x0={470} x1={800} yc={330} amp={70} f={seno(0.5)} c="#7a2418" w={12} /><Tx x={635} y={220} z={56} c="#2a1a0e">crest +1</Tx>
      <Curva x0={1120} x1={1450} yc={330} amp={70} f={(u) => -Math.sin(Math.PI * u)} c="#1f3b57" w={12} /><Tx x={1285} y={470} z={56} c="#2a1a0e">trough −1</Tx>
      <L x1={460} y1={900} x2={1460} y2={900} c={C.dim} w={5} /><Tx x={960} y={890} z={140} c={C.or}>?</Tx><Tx x={360} y={900} z={56} a="end">sum</Tx></g>}; },
  'V09-F03C': (v) => { const n = nova(), cx = 1430, cy = 500, r = 240; const a = polar(cx, cy, r, 35), b = polar(cx, cy, r, 215); n.linha(circ(cx, cy, r, 70), 18, '#4e5a63', true); n.linha([a, b], 16, '#4e5a63'); n.ponto(a, 62, v.c2); n.ponto(b, 62, v.c1);
    return {art: n.peca([[1100, 160, 680, 690]]), svg: <g>
      <Tx x={560} y={105} z={76}>180° → amplitude 0</Tx>
      <Curva x0={260} x1={960} yc={280} amp={90} f={seno(2)} w={10} /><Curva x0={260} x1={960} yc={550} amp={90} f={(u) => -Math.sin(TAU * 2 * u)} c={C.or} w={10} />
      <L x1={260} y1={840} x2={960} y2={840} w={14} c={C.ink} /><Tx x={230} y={840} z={56} a="end">sum</Tx><Tx x={610} y={940} z={64} c={C.gold}>+1 and −1: zero</Tx><Tx x={1440} y={950} z={56}>opposite sides</Tx></g>}; },
  'V09-F04A': (v) => { const n = nova(); const par = (cx: number, g: number) => { const r = 170, cy = 600; const x1 = cx + r, x2 = x1 + r * Math.cos(g * D), y2 = cy - r * Math.sin(g * D); n.linha(circ(cx, cy, r, 50), 4, '#6b6256', true); n.seta(cx, cy, x1, cy, 11, v.c2); n.seta(x1, cy, x2, y2, 11, v.c1); n.seta(cx, cy, x2, y2, 13, '#17130f'); };
    par(480, 90); par(1300, 120);
    mao(n, 650, 600, 0.7);
    return {art: n.peca([[230, 260, 650, 640], [1050, 260, 650, 640]]), svg: <g>
      <Tx x={960} y={110} z={64}>add the arrows tip to tail (one source = 1)</Tx>
      <Tx x={555} y={200} z={60} c={C.mut}>90° apart</Tx><Tx x={1375} y={200} z={60} c={C.mut}>120° apart</Tx><Tx x={555} y={975} z={96} c={C.gold}>1.41</Tx><Tx x={1375} y={975} z={96} c={C.gold}>1</Tx></g>}; },
  'V09-F04B': (v) => { const n = nova(); [0, 90, 120, 180].forEach((g, i) => { n.area(rect(180 + i * 420, 780, 300, 60), '#5a6aa8'); });
    const flecha = (g: number, i: number) => { const cx = 260 + i * 420, cy = 520, r = 110, x1 = cx + r, x2 = x1 + r * Math.cos(g * D), y2 = cy - r * Math.sin(g * D) - (g === 180 ? 20 : 0); return <g key={g}><Seta x1={cx} y1={cy} x2={x1} y2={cy} c="#f0c9a8" w={11} /><Seta x1={x1} y1={cy - (g === 180 ? 20 : 0)} x2={x2} y2={y2} c="#9fd0e8" w={11} />{g !== 180 && <Seta x1={cx} y1={cy} x2={x2} y2={y2} c="#ffffff" w={9} />}</g>; };
    [0, 90, 120, 180].forEach((g, i) => n.area([[150 + i * 420, 700], [330 + i * 420, 640], [510 + i * 420, 700], [330 + i * 420, 760]], '#44507e'));
    return {art: n.peca([[100, 280, 1720, 620]]), svg: <g>
      <Tx x={960} y={110} z={68}>combined amplitude</Tx>
      {[0, 90, 120, 180].map(flecha)}
      {['0°', '90°', '120°', '180°'].map((g, i) => <Tx key={g} x={330 + i * 420} y={210} z={60} c={C.mut}>{g}</Tx>)}
      {['2', '1.41', '1', '0'].map((a, i) => <Tx key={a} x={330 + i * 420} y={990} z={90} c={C.gold}>{a}</Tx>)}</g>}; },
  'V09-F05': (v) => { const n = nova(); n.linha(arco(1580, 520, 180, 0, Math.PI, 36), 34, '#1d1b18'); n.area(rect(1370, 520, 90, 200), '#1d1b18'); n.area(rect(1700, 520, 90, 200), '#1d1b18');
    const lam = 300, s1 = [250, 330], s2 = [250, 730]; const am = (x: number, y: number) => Math.abs(Math.cos(Math.PI * (Math.hypot(x - s1[0], y - s1[1]) - Math.hypot(x - s2[0], y - s2[1])) / lam));
    let alvo = 600, m = 9; for (let y = 600; y < 840; y += 2) { const q = am(1000, y); if (q < m) { m = q; alvo = y; } }
    return {art: n.peca([[1320, 270, 500, 520]]), svg: <g>
      {Array.from({length: 40}, (_, i) => Array.from({length: 30}, (_, j) => { const x = 330 + i * 23, y = 190 + j * 23, q = am(x, y); return <circle key={i + '-' + j} cx={x} cy={y} r={2 + 9.5 * q} fill="#1d1b18" />; }))}
      {[s1, s2].map(([x, y]) => <g key={y}><rect x={x - 100} y={y - 35} width={50} height={70} fill="none" stroke={C.ink} strokeWidth={7} /><polygon points={`${x - 50},${y - 35} ${x},${y - 80} ${x},${y + 80} ${x - 50},${y + 35}`} fill="none" stroke={C.ink} strokeWidth={7} /></g>)}
      <circle cx={1000} cy={alvo} r={34} fill="none" stroke={C.or} strokeWidth={11} />
      <Tx x={790} y={120} z={56}>big dots: loud · small dots: quiet</Tx><Tx x={790} y={975} z={56} c={C.or}>circle: where you hear almost nothing</Tx><Tx x={1600} y={860} z={52}>energy is not</Tx><Tx x={1600} y={930} z={52}>destroyed</Tx></g>}; },

  'V10-F01A': (v) => { const n = nova(); n.linha(sino(300, 1700, 250, 105, 2), 11, v.c2); n.linha(sino(300, 1700, 470, 52, 6), 11, v.c1); n.linha(sino(300, 1700, 640, 34, 10), 11, '#8f6416');
    return {art: n.peca([[250, 100, 1500, 630]]), svg: <g>
      <Tx x={200} y={250} z={60} c={C.cyan}>×1</Tx><Tx x={200} y={470} z={60} c={C.or}>×3</Tx><Tx x={200} y={640} z={60} c={C.gold}>×5</Tx>
      <L x1={300} y1={880} x2={1700} y2={880} c={C.dim} w={4} /><Curva x0={300} x1={1700} yc={880} amp={100} f={soma(3)} c={C.ink} w={11} /><Tx x={200} y={880} z={56}>sum</Tx></g>}; },
  'V10-F01B': (v) => { const n = nova(); n.area(rect(360, 300, 300, 250), v.c1); n.area(rect(660, 550, 300, 250), v.c2); n.area(rect(960, 300, 300, 250), v.c1); n.area(rect(1260, 550, 300, 250), v.c2);
    return {art: n.peca([[260, 220, 1400, 660]]), svg: <g>
      <Tx x={960} y={100} z={68}>(4/π)(sin x + sin 3x/3 + sin 5x/5 + …)</Tx>
      <L x1={360} y1={550} x2={1560} y2={550} c="#3a342c" w={5} /><Curva x0={360} x1={1560} yc={550} amp={250} f={soma(7)} c="#17130f" w={10} />
      <Tx x={960} y={975} z={60}>creeping toward a square wave</Tx></g>}; },
  'V10-F02': (v) => { const n = nova(); n.linha(circ(1520, 250, 116, 44), 7, v.c1, true); n.linha(circ(1520, 500, 116, 44), 7, v.c1, true); n.linha(circ(1520, 750, 116, 44), 7, v.c1, true);
    const X = 230, Wd = 900, Y = 590, A = 230;
    return {art: n.peca([[1230, 110, 580, 780]]), svg: <g>
      <Eixos x={X} yc={Y} w={Wd} h={300} xn="x →" yn="height" /><L x1={X} y1={Y - A} x2={X + Wd} y2={Y - A} c={C.gold} w={6} d="14 12" /><Tx x={X + Wd - 110} y={Y - A - 90} z={60} c={C.gold}>target 1</Tx>
      <Curva x0={X} x1={X + Wd} yc={Y} amp={A} f={soma(3)} w={11} /><Ponto x={X + Wd / 8} y={Y - A * soma(3)(0.125)} r={20} />
      {[['1 sine', '1.27'], ['2 sines', '0.85'], ['3 sines', '1.10']].map(([a, b], i) => <g key={a}><Tx x={1520} y={200 + i * 250} z={52} c="#4a4438">{a}</Tx><Tx x={1520} y={285 + i * 250} z={68} c="#252321">{b}</Tx></g>)}
      <Tx x={640} y={1000} z={56} c={C.mut}>middle of the flat top</Tx></g>}; },
  'V10-F03A': (v) => { const n = nova(), eq = 470, y = 700; n.linha([[470, 170], [770, 170]], 20, '#1d1b19'); n.linha(mola(620, 180, y - 80), 10, '#4e5a63'); n.area(rect(540, y - 80, 160, 160), v.c2); n.linha([[300, eq], [900, eq]], 6, '#6b6256');
    n.seta(390, eq, 390, y, 14, '#1d1b19'); n.seta(850, y, 850, eq - 0 - 40, 14, v.c1);
    mao(n, 390, 700, 0.45, -1, 1);
    return {art: n.peca([[250, 130, 740, 760]]), svg: <g>
      <Tx x={330} y={600} z={80} c="#252321">x</Tx><Tx x={920} y={560} z={80} c="#a4452f">F</Tx>
      <Tx x={1440} y={300} z={72}>F = −kx</Tx><Tx x={1440} y={480} z={56}>restoring force</Tx><Tx x={1440} y={560} z={56}>proportional to</Tx><Tx x={1440} y={640} z={56}>displacement</Tx><Tx x={1440} y={850} z={56} c={C.mut}>equilibrium: dashed line</Tx>
      <Tx x={620} y={965} z={52} c={C.mut}>ideal spring</Tx></g>}; },
  'V10-F03B': (v) => { const n = nova(), y = 380; n.linha([[330, 140], [570, 140]], 18, '#d8c39a'); n.linha(mola(450, 150, y - 80, 6), 10, '#c9a85e'); n.area(rect(360, y - 80, 180, 160), v.c1);
    return {art: n.peca([[200, 90, 560, 800]]), svg: <g>
      <circle cx={1360} cy={540} r={320} fill="none" stroke={C.ink} strokeWidth={8} /><L x1={1360} y1={540} x2={pt(1360, 540, 320, Math.PI * 5 / 6)[0]} y2={pt(1360, 540, 320, Math.PI * 5 / 6)[1]} w={8} />
      <Ponto x={pt(1360, 540, 320, Math.PI * 5 / 6)[0]} y={y} r={30} /><L x1={760} y1={y} x2={pt(1360, 540, 320, Math.PI * 5 / 6)[0] - 30} y2={y} c={C.or} w={6} d="12 12" />
      <Tx x={925} y={310} z={52} c={C.or}>same height</Tx><Tx x={960} y={975} z={56}>at least for small disturbances</Tx></g>}; },
  'V10-F04': (v) => { const n = nova(); [0, 1, 2].forEach((i) => n.area(rect(190 + i * 560, 700, 420, 190), ['#e6d5af', '#cfd6d8', '#e8c9b8'][i]));
    const [px, py] = pt(430, 320, 200, 0.9);
    return {art: n.peca([[130, 640, 1660, 330]]), svg: <g>
      <circle cx={430} cy={320} r={200} fill="none" stroke={C.ink} strokeWidth={7} /><polygon points={`430,320 ${px},${py} ${px},320`} fill={C.or} fillOpacity={0.25} stroke={C.ink} strokeWidth={7} /><Ponto x={px} y={py} />
      <L x1={px} y1={py} x2={820} y2={py} c={C.or} w={5} d="10 10" /><Curva x0={820} x1={1760} yc={320} amp={200} f={(u) => Math.sin(0.9 + u * TAU * 2)} w={11} /><Tx x={1290} y={580} z={52} c={C.mut}>time →</Tx>
      {['pressure', 'fields', 'voltage'].map((t, i) => <g key={t}><Curva x0={230 + i * 560} x1={570 + i * 560} yc={760} amp={44} f={seno(2)} c="#35566c" w={9} /><Tx x={400 + i * 560} y={855} z={64} c="#252321">{t}</Tx></g>)}</g>}; },
  'V10-F05': (v) => { const n = nova(), xp = 800; falante(n, 330, 420, 1.1, v.c2, '#4e5a63'); falante(n, 1590, 420, 1.1, v.c1, '#4e5a63', -1); ouvinte(n, xp, 420, 0.75, '#2a2826', '#2a2826');
    n.area(rect(1500, 620, 230, 100), '#c9a85e'); n.ponto([1678, 670], 38, v.c1);
    return {art: n.peca([[120, 230, 1680, 530]]), svg: <g>
      <Tx x={960} y={110} z={56} c={C.mut}>same strength on arrival</Tx>
      <L x1={480} y1={420} x2={xp - 70} y2={420} c="#35566c" w={7} d="14 12" /><L x1={xp + 70} y1={420} x2={1470} y2={420} c="#a4452f" w={7} d="14 12" />
      <Tx x={610} y={350} z={64} c="#35566c">d</Tx><Tx x={1150} y={350} z={64} c="#a4452f">d + 39 cm</Tx><Tx x={xp} y={560} z={56} c="#252321">silent spot</Tx><Tx x={1360} y={670} z={52} c="#252321">switch</Tx>
      <Tx x={960} y={870} z={76}>Switch one off: louder or quieter?</Tx><Tx x={960} y={980} z={60} c={C.or}>Explain it with the two dots.</Tx></g>}; },
};
