// Quadros V04 a V06.
import React from 'react';
import {Tx, L, Curva, Eixos, Ponto, Seta, C, seno, TAU, pt} from './onda';
import {nova, rect, sino, arco, polar, falante, ondasSom, microfone, relogio, ouvinte, circ, mao} from './formas';
import type {Q} from './tipos';

const D = Math.PI / 180;
/** círculo (arte) + gráfico altura x tempo (exato), mesma escala vertical */
const CX = 500, CY = 560, R = 280, GX = 920, GW = 840;
const eixoAltura = <Eixos x={GX} yc={CY} w={GW} h={R + 20} xn="time →" yn="height" />;

export const q2: Record<string, Q> = {
  'V04-F01A': (v) => { const n = nova(), th = 1.75 * TAU; n.linha(circ(CX, CY, R, 90), 9, '#17130f', true); n.linha([[CX, CY], [CX + R * Math.cos(th), CY - R * Math.sin(th)]], 12, '#17130f'); n.ponto([CX + R * Math.cos(th), CY - R * Math.sin(th)], 28, v.c1);
    const ult = [GX + GW * 0.9, CY - R * Math.sin(th)];
    return {art: n.peca([[150, 200, 700, 720]]), svg: <g>{eixoAltura}
      <L x1={CX + R * Math.cos(th)} y1={CY - R * Math.sin(th)} x2={ult[0]} y2={ult[1]} c={C.or} w={5} d="12 12" />
      {Array.from({length: 22}, (_, i) => <circle key={i} cx={GX + GW * 0.9 * i / 21} cy={CY - R * Math.sin(th * i / 21)} r={11} fill={C.cyan} />)}
      <Ponto x={ult[0]} y={ult[1]} r={18} /><Tx x={960} y={100} z={64}>record only the height, as time passes</Tx><Tx x={1340} y={975} z={52} c={C.mut}>oldest → newest</Tx></g>}; },
  'V04-F01B': (v) => { const n = nova(); n.linha(circ(430, 520, 250, 70), 30, '#4e5a63', true); n.linha([[610, 700], [790, 890]], 55, '#4e5a63');
    [0, 1, 2, 3, 4, 5, 6].forEach((i) => n.ponto([270 + i * 53, 520 - 140 * Math.sin(i / 6 * TAU * 0.9)], 24, i === 6 ? v.c1 : v.c2));
    return {art: n.peca([[110, 220, 740, 720]]), svg: <g>{eixoAltura}
      {Array.from({length: 22}, (_, i) => <circle key={i} cx={GX + GW * i / 21} cy={CY - R * Math.sin(TAU * 2 * i / 21)} r={11} fill={C.cyan} />)}
      <Tx x={960} y={100} z={72}>what shape do these heights make?</Tx><Tx x={430} y={160} z={52} c={C.mut}>samples under a loupe</Tx></g>}; },
  'V04-F02': (v) => { const n = nova(), th = 2.2 * TAU - 0.9; const [px, py] = polar(CX, CY, R, th / D % 360); n.linha(circ(CX, CY, R, 90), 7, '#1d1b19', true); n.linha([[CX, CY], [px, py]], 9, '#1d1b19'); n.ponto([px, py], 26, v.c1);
    const XU = (u: number) => GX + GW * u / (2.2 * TAU);
    return {art: n.peca([[150, 200, 700, 720]]), svg: <g>{eixoAltura}
      <Curva x0={GX} x1={XU(th)} yc={CY} amp={R} f={(u) => Math.sin(u * th)} w={12} /><L x1={px} y1={py} x2={XU(th)} y2={py} c={C.or} w={5} d="12 12" /><Ponto x={XU(th)} y={py} r={18} />
      <Tx x={960} y={100} z={76}>the heights trace a sine wave</Tx><Tx x={1340} y={975} z={52} c={C.mut}>newest sample at the right</Tx></g>}; },
  'V04-F03': (v) => { const n = nova(), ox = 280, oy = 820, r = 600; n.linha(arco(ox, oy, r, 0, 90 * D, 40), 10, '#1d1b19'); n.linha([[ox, oy], [ox + r + 30, oy]], 7, '#1d1b19'); n.linha([[ox, oy], [ox, oy - r - 30]], 7, '#1d1b19');
    [[0, 30, v.c1], [30, 60, v.c2], [60, 90, '#8f6416']].forEach(([a, b, c]) => { const p = polar(ox, oy, r, b as number); n.linha(arco(ox, oy, r, (a as number) * D, (b as number) * D, 16), 20, c as string); n.linha([[p[0], oy], p], 12, c as string); n.linha([[ox, oy], p], 4, '#6b6256'); n.ponto(p, 20, c as string); });
    return {art: n.peca([[180, 120, 840, 780]]), svg: <g>
      <Tx x={600} y={975} z={60}>equal 30° steps, equal time</Tx>
      {[['0°', '0'], ['30°', '0.5'], ['60°', '0.866'], ['90°', '1']].map(([g, h], i) => <g key={g}><Tx x={1260} y={240 + i * 180} z={64} c={C.mut}>{g}</Tx><Tx x={1560} y={240 + i * 180} z={88} c={C.gold}>{h}</Tx></g>)}
      <Tx x={1410} y={110} z={56}>height at each step</Tx></g>}; },
  'V04-F04': (v) => { const n = nova(), ox = 200, oy = 860, r = 560; n.linha(arco(ox, oy, r, 0, 90 * D, 40), 6, '#8fb0c4'); n.linha([[ox, oy], [ox + r, oy]], 5, '#8fb0c4');
    [[0, 30], [30, 60], [60, 90]].forEach(([a, b], i) => { const p = polar(ox, oy, r, a), q = polar(ox, oy, r, b), c = [v.c1, '#e3b865', '#8fb0c4'][i]; n.linha(arco(ox, oy, r, a * D, b * D, 16), 16, c); n.linha([[q[0], p[1]], q], 18, c); n.linha([[p[0], p[1]], [q[0], p[1]]], 4, c); });
    return {art: n.peca([[130, 210, 740, 720]]), svg: <g>
      <Tx x={1370} y={110} z={56}>height gained per 30° step</Tx><L x1={960} y1={860} x2={1780} y2={860} c={C.mut} />
      {[0.5, 0.366, 0.134].map((h, i) => <g key={h}><rect x={1030 + i * 260} y={860 - h * 1200} width={180} height={h * 1200} fill={C.cyan} /><Tx x={1120 + i * 260} y={860 - h * 1200 - 60} z={76}>{h.toFixed(3)}</Tx><Tx x={1120 + i * 260} y={930} z={52}>{['0°→30°', '30°→60°', '60°→90°'][i]}</Tx></g>)}
      <Tx x={500} y={92} z={56} c={C.or}>near the top:</Tx><Tx x={500} y={162} z={56} c={C.or}>mostly sideways</Tx></g>}; },
  'V04-F05A': (v) => { const n = nova(); n.linha(circ(480, 560, 280, 90), 14, v.c2, true); n.linha([[480, 560], [480, 280]], 18, v.c1); n.ponto([480, 280], 30, v.c1);
    return {art: n.peca([[130, 200, 700, 720]]), svg: <g><Tx x={960} y={100} z={80}>y(t) = <tspan fill={C.or}>A</tspan> sin(2πft + φ)</Tx>
      <Eixos x={920} yc={560} w={840} h={300} xn="time →" yn="height" /><Curva x0={920} x1={1760} yc={560} amp={280} f={seno(2)} w={11} />
      <L x1={480} y1={280} x2={1025} y2={280} c={C.or} w={5} d="12 12" /><Tx x={480} y={975} z={64} c={C.or}>A: amplitude = radius</Tx></g>}; },
  'V04-F05B': (v) => { const n = nova(); n.linha(circ(420, 560, 240, 80), 12, '#4e5a63', true); [0, 45, 90, 135, 180, 225, 270, 315].forEach((g, i) => n.ponto(polar(420, 560, 240, g), 22, i === 1 ? v.c1 : v.c2)); n.linha(arco(420, 560, 320, 0.2, 2.4, 30), 18, v.c1); const a = polar(420, 560, 320, 137.5); n.linha([[a[0] + 5, a[1] - 55], a, [a[0] + 55, a[1] - 5]], 18, v.c1);
    return {art: n.peca([[60, 190, 740, 740]]), svg: <g><Tx x={960} y={100} z={80}>y(t) = A sin(2π<tspan fill={C.cyan}>f</tspan>t + φ)</Tx>
      <Eixos x={900} yc={560} w={860} h={290} xn="time →" yn="height" /><Curva x0={900} x1={1760} yc={560} amp={240} f={seno(5)} w={10} />
      <Tx x={960} y={990} z={60} c={C.cyan}>f: faster spin, more cycles, same amplitude</Tx></g>}; },
  'V04-F05C': (v) => { const n = nova(); n.linha(circ(470, 540, 250, 80), 12, v.c2, true); n.linha([[470, 540], polar(470, 540, 250, 60)], 14, v.c1); n.linha([[470, 540], [720, 540]], 8, '#4a3322'); n.linha(arco(470, 540, 110, 0, 60 * D, 16), 11, v.c1); n.ponto(polar(470, 540, 250, 60), 26, v.c1);
    return {art: n.peca([[130, 200, 680, 700]]), svg: <g><Tx x={960} y={100} z={80}>y(t) = A sin(2πft + <tspan fill={C.gold}>φ</tspan>)</Tx>
      <Eixos x={920} yc={540} w={840} h={290} xn="time →" yn="height" /><Curva x0={920} x1={1760} yc={540} amp={250} f={seno(2)} c={C.dim} w={7} d="14 14" /><Curva x0={920} x1={1760} yc={540} amp={250} f={seno(2, 60 * D)} w={11} />
      <Tx x={470} y={965} z={60} c={C.gold}>φ: starting angle</Tx><Tx x={1340} y={965} z={56} c={C.mut}>dashed: φ = 0 · solid: shifted</Tx></g>}; },

  'V05-F01': (v) => { const n = nova(); falante(n, 330, 520, 1.5, v.c1, '#222222'); ondasSom(n, 480, 520, 1.15, '#222222', 3); microfone(n, 1510, 500, 1.5, v.c2, '#222222');
    return {art: n.peca([[120, 250, 720, 560], [1200, 250, 620, 560]]), svg: <g>
      <Tx x={960} y={130} z={120} c={C.or}>440 Hz</Tx><Tx x={1020} y={430} z={56}>the</Tx><Tx x={1020} y={510} z={56}>tuning</Tx><Tx x={1020} y={590} z={56}>note A</Tx>
      <Tx x={480} y={880} z={56}>speaker</Tx><Tx x={1510} y={880} z={56}>microphone</Tx><Tx x={960} y={975} z={68}>440 turns every second</Tx></g>}; },
  'V05-F02A': (v) => { const n = nova(); relogio(n, 440, 560, 270, '#f3e7d2', '#252321', v.c1); n.linha(arco(440, 560, 320, Math.PI / 2, Math.PI / 2 - 2 * Math.PI + 0.12, 60), 18, v.c2); n.area(rect(405, 220, 70, 46), v.c2);
    return {art: n.peca([[90, 170, 700, 780]]), svg: <g><Tx x={1330} y={130} z={80}>T = 1/440 s ≈ 2.27 ms</Tx>
      <Eixos x={940} yc={600} w={820} h={250} xn="time (ms)" yn="pressure change" ticks={[[0.5, '2.27'], [1, '4.55']]} /><Curva x0={940} x1={1760} yc={600} amp={210} f={seno(2)} w={10} />
      <L x1={940} y1={355} x2={1350} y2={355} c={C.or} w={8} /><L x1={940} y1={335} x2={940} y2={375} c={C.or} /><L x1={1350} y1={335} x2={1350} y2={375} c={C.or} /><Tx x={1480} y={355} z={52} c={C.or}>one turn</Tx></g>}; },
  'V05-F02B': (v) => { const n = nova(), X = 260, Wd = 1400; n.linha([[X, 930], [X + Wd, 930]], 7, '#1d1b19');
    [[0, '#1d1b19'], [0.25, v.c1], [0.5, v.c2], [0.75, v.c1], [1, '#1d1b19']].forEach(([u, c]) => { const x = X + Wd * (u as number); n.linha([[x, 900], [x, 960]], 8, '#1d1b19'); n.ponto([x, 870 - 0], 16, c as string); });
    const Y = 460;
    return {art: n.peca([[150, 830, 1620, 170]]), svg: <g>
      <Eixos x={X} yc={Y} w={Wd} h={240} xn="" yn="pressure change" /><Curva x0={X} x1={X + Wd} yc={Y} amp={210} f={seno(1)} w={11} />
      <Ponto x={X + Wd / 4} y={Y - 210} /><Ponto x={X + Wd / 2} y={Y} /><Ponto x={X + Wd * 0.75} y={Y + 210} c={C.neg} />
      <Tx x={X + Wd / 4 + 140} y={200} z={60} a="start">0.57 ms: peak</Tx><Tx x={X + Wd / 2 + 40} y={Y - 60} z={56} a="start">1.14 ms: normal</Tx><Tx x={X + Wd * 0.75} y={Y + 290} z={60} c={C.neg}>below normal</Tx>
      <Tx x={1530} y={95} z={56} c={C.mut}>one cycle ≈ 2.27 ms</Tx></g>}; },
  'V05-F03A': (v) => { const n = nova(); n.area(rect(190, 300, 360, 520), v.c2); [0, 1, 2, 3].forEach((i) => n.linha([[190, 380 + i * 120], [550, 380 + i * 120]], 6, v.c2)); n.linha(sino(150, 590, 270, 26, 3), 14, v.c1); n.seta(370, 150, 370, 220, 10, v.c1);
    return {art: n.peca([[110, 110, 520, 780]]), svg: <g>
      <Tx x={440} y={960} z={56}>atmosphere: 101,325 Pa</Tx>
      <Eixos x={900} yc={520} w={560} h={250} xn="time (ms)" yn="p − p_atm (Pa)" ticks={[[0.5, '2.27'], [1, '4.55']]} yticks={[[0.8, '+0.1'], [-0.8, '−0.1']]} /><Curva x0={900} x1={1460} yc={520} amp={200} f={seno(2)} w={10} />
      <Tx x={1675} y={400} z={56}>1 part in</Tx><Tx x={1670} y={500} z={64} c={C.gold}>1,000,000</Tx><Tx x={1250} y={960} z={56} c={C.mut}>example values: ±0.1 Pa</Tx></g>}; },
  'V05-F03B': (v) => { const n = nova(); falante(n, 420, 560, 1.7, v.c1, '#222222'); ondasSom(n, 590, 560, 1.2, '#222222', 3); n.linha(rect(180, 250, 800, 640), 10, '#222222', true);
    return {art: n.peca([[130, 200, 900, 740]]), svg: <g>
      <Tx x={960} y={115} z={76}>a tiny wiggle, clearly audible</Tx>
      <rect x={1100} y={300} width={690} height={540} fill={C.panel} stroke={C.ink} strokeWidth={6} /><L x1={1130} y1={410} x2={1760} y2={410} />
      <Tx x={1445} y={360} z={52}>LEVEL OF THIS TONE</Tx><Tx x={1445} y={560} z={150} c={C.or}>≈ 71</Tx><Tx x={1445} y={700} z={84}>dB SPL</Tx><Tx x={1445} y={800} z={52} c={C.mut}>for ±0.1 Pa</Tx></g>}; },
  'V05-F04': (v) => { const n = nova(); for (let i = 0; i < 24; i++) for (let j = 0; j < 3; j++) { const x0 = 200 + i * 66 + (j % 2) * 24, x = x0 + 40 * Math.sin((x0 - 200) / 528 * TAU); const meio = i === 11 && j === 1; n.ponto([x, 690 + j * 90], meio ? 30 : 17, meio ? v.c1 : [v.c2, '#4e5a63', '#8f6416'][j]); }
    return {art: n.peca([[120, 610, 1680, 350]]), svg: <g>
      <Tx x={960} y={90} z={64} c={C.cyan}>pressure, not the path of the air</Tx>
      <Eixos x={240} yc={350} w={1440} h={150} xn="position →" yn="pressure" /><Curva x0={240} x1={1680} yc={350} amp={125} f={(u) => -Math.cos((240 + 1440 * u - 200) / 528 * TAU)} w={10} />
      <Tx x={960} y={1010} z={52}>molecules shift back and forth; crowding travels</Tx></g>}; },

  'V06-F01A': (v) => { const n = nova(); relogio(n, 380, 450, 220, '#f2ead8', '#17130f', v.c1); ouvinte(n, 380, 820, 1.1, v.c2, '#17130f');
    return {art: n.peca([[110, 160, 560, 800]]), svg: <g>
      <Tx x={1270} y={110} z={72}>one place, many moments</Tx>
      <Eixos x={820} yc={540} w={940} h={260} xn="time (ms)" yn="pressure" /><Curva x0={820} x1={1760} yc={540} amp={220} f={seno(3)} w={11} />
      <Tx x={1270} y={940} z={56} c={C.mut}>the clock runs; you stay put</Tx></g>}; },
  'V06-F01B': (v) => { const n = nova(); n.linha(rect(190, 210, 1540, 340), 9, '#1d1b19', true); falante(n, 340, 380, 0.75, v.c1, '#1d1b19'); [0, 1, 2, 3, 4].forEach((i) => { n.ponto([600 + i * 240, 380], 22, v.c2); n.linha([[600 + i * 240, 420], [600 + i * 240, 500]], 7, '#1d1b19'); });
    mao(n, 1560, 500, 0.5, 1, -1);
    return {art: n.peca([[130, 170, 1660, 420]]), svg: <g>
      <Tx x={960} y={100} z={68}>freeze one instant, read many places</Tx>
      <Eixos x={360} yc={820} w={1200} h={130} xn="position (m)" yn="pressure" /><Curva x0={360} x1={1560} yc={820} amp={110} f={seno(2.5)} c={C.or} w={10} />
      {[0, 1, 2, 3, 4].map((i) => <L key={i} x1={600 + i * 240} y1={590} x2={600 + i * 240} y2={680} c={C.mut} w={4} d="10 10" />)}</g>}; },
  'V06-F02': (v) => { const n = nova(); n.area(rect(220, 250, 1450, 90), '#c9a85e'); for (let i = 0; i <= 20; i++) n.linha([[220 + i * 72.5, 250], [220 + i * 72.5, i % 5 ? 280 : 305]], 6, '#2e3550'); n.area([[360, 130], [440, 130], [400, 215]], v.c1); n.area([[780, 130], [860, 130], [820, 215]], v.c1);
    return {art: n.peca([[140, 90, 1660, 330]]), svg: <g>
      <Tx x={1330} y={175} z={64} c="#f0e7d2">λ ≈ 0.78 m</Tx>
      <Eixos x={220} yc={660} w={1450} h={140} xn="position (m)" yn="pressure" ticks={[[420 / 1450, '0.78'], [840 / 1450, '1.56']]} /><Curva x0={220} x1={1670} yc={660} amp={120} f={(u) => Math.cos((220 + 1450 * u - 400) / 420 * TAU)} c={C.or} w={11} />
      <L x1={400} y1={420} x2={400} y2={436} c={C.mut} w={5} d="10 10" /><L x1={820} y1={420} x2={820} y2={450} c={C.mut} w={5} d="10 10" />
      <Tx x={960} y={930} z={68}>λ = v / f = 343 / 440 ≈ 0.78 m</Tx><Tx x={960} y={1010} z={52} c={C.mut}>air at 20 °C (68 °F) · a bit over 2.5 ft</Tx></g>}; },
  'V06-F03': (v) => { const n = nova(); falante(n, 300, 220, 0.7, '#4a4640', '#4a4640'); falante(n, 300, 220, 0.5, v.c1, '#4a4640'); ouvinte(n, 900, 220, 0.8, v.c2, '#4a4640'); ouvinte(n, 1500, 220, 0.8, v.c1, '#4a4640'); n.seta(990, 220, 1400, 220, 9, '#8f6416');
    const e = 8 * 0.44;
    return {art: n.peca([[130, 100, 1660, 250]]), svg: <g>
      <Tx x={1200} y={155} z={56} c="#1b1917">1 m farther</Tx>
      <Eixos x={330} yc={540} w={1300} h={100} xn="" yn="listener 1" /><Curva x0={330} x1={1630} yc={540} amp={85} f={(u) => Math.sin(TAU * u * e)} w={9} />
      <Eixos x={330} yc={855} w={1300} h={95} xn="time (ms)" yn="listener 2" /><Curva x0={330} x1={1630} yc={855} amp={80} f={(u) => Math.sin(TAU * (u * 8 - 2.92) * 0.44)} c={C.or} w={9} />
      <L x1={330} y1={660} x2={330 + 1300 * 2.92 / 8} y2={660} c={C.gold} w={9} /><L x1={330} y1={648} x2={330} y2={672} c={C.gold} /><L x1={330 + 1300 * 2.92 / 8} y1={648} x2={330 + 1300 * 2.92 / 8} y2={672} c={C.gold} />
      <Tx x={360 + 1300 * 2.92 / 8} y={660} z={60} a="start" c={C.gold}>extra delay ≈ 2.92 ms</Tx></g>}; },
  'V06-F04': (v) => { const n = nova(); n.linha([[740, 290], [600, 330], [500, 400]], 7, '#a7d8ec'); n.linha([[1180, 290], [1320, 330], [1420, 400]], 7, '#f0c9a8'); n.ponto([740, 290], 14, '#a7d8ec'); n.ponto([1180, 290], 14, '#f0c9a8');
    return {art: n.peca([[330, 240, 1260, 200]]), svg: <g>
      <Tx x={960} y={140} z={96}>sin(2πft − 2πx/λ)</Tx>
      <Eixos x={160} yc={680} w={640} h={160} xn="time (ms)" yn="pressure" /><Curva x0={160} x1={800} yc={680} amp={130} f={seno(2)} w={10} />
      <Eixos x={1120} yc={680} w={640} h={160} xn="position (m)" yn="pressure" /><Curva x0={1120} x1={1760} yc={680} amp={130} f={(u) => -Math.sin(TAU * 2 * u)} c={C.or} w={10} />
      <Tx x={480} y={960} z={64}>one spot: x = 0</Tx><Tx x={1440} y={960} z={64} c={C.or}>snapshot: t = 0</Tx></g>}; },
};
