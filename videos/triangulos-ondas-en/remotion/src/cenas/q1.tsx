// Quadros V01 a V03. Cada função devolve a peça ilustrada (art) e a camada exata (svg).
import React from 'react';
import {Tx, L, Curva, Eixos, Ponto, Seta, Arco, pt, C, seno, TAU} from './onda';
import {nova, rect, sino, arco, polar, falante, ondasSom, orelha, roteador, lampada, circ, mao} from './formas';
import type {Q} from './tipos';

const D = Math.PI / 180;
export const q1: Record<string, Q> = {
  'V01-F01': (v) => { const n = nova();
    n.area([[250, 700], [750, 700], [450, 330]], v.c1); n.linha(sino(1160, 1660, 520, 150, 2), 22, v.c2);
    return {art: n.peca([[150, 250, 700, 520], [1070, 250, 700, 520]]), svg: <g>
      <Tx x={960} y={140} z={76}>Why does triangle math describe waves?</Tx>
      <Tx x={520} y={860} z={60}>straight sides, sharp corners</Tx><Tx x={1420} y={860} z={60} c={C.cyan}>smooth waves</Tx>
      <Tx x={1180} y={960} z={56}>sound</Tx><Tx x={1420} y={960} z={56}>Wi-Fi</Tx><Tx x={1660} y={960} z={56}>light</Tx></g>}; },
  'V01-F02A': (v) => { const n = nova(); falante(n, 330, 330, 1.2, v.c1, '#4e5a63'); ondasSom(n, 440, 330, 1, v.c2, 3); orelha(n, 1420, 330, 1.25, '#e2bd93', '#4a2f22');
    return {art: n.peca([[120, 100, 1680, 470]]), svg: <g>
      <Eixos x={360} yc={795} w={1200} h={125} xn="time →" yn="air pressure" /><Curva x0={360} x1={1560} yc={795} amp={110} f={seno(3)} w={10} />
      <Tx x={760} y={995} z={56}>pure tone, next to your ear</Tx></g>}; },
  'V01-F02B': (v) => { const n = nova(); roteador(n, 420, 580, 1.25, v.c2, v.c2); [1, 2, 3].forEach((i) => n.linha(arco(420, 480, 90 * i, 0.5, Math.PI - 0.5, 24), 9, v.c1));
    return {art: n.peca([[110, 150, 640, 700]]), svg: <g>
      <Tx x={1330} y={190} z={72}>router: radio signal</Tx>
      <Eixos x={920} yc={540} w={840} h={220} xn="time →" yn="electric field" /><Curva x0={920} x1={1760} yc={540} amp={190} f={seno(3)} w={10} />
      <Tx x={1330} y={930} z={56} c={C.mut}>the same curve</Tx></g>}; },
  'V01-F02C': (v) => { const n = nova(); lampada(n, 420, 420, 1.4, '#e6b84f', '#4e5a63'); [20, 90, 160, 200, 340].forEach((g) => n.linha([polar(420, 420, 190, g), polar(420, 420, 250, g)], 12, v.c1));
    return {art: n.peca([[110, 150, 620, 700]]), svg: <g>
      <Tx x={1330} y={170} z={72}>light: field strength</Tx>
      <Eixos x={920} yc={540} w={840} h={230} xn="time →" yn="electric field" />
      {Array.from({length: 25}, (_, i) => <Seta key={i} x1={920 + i * 35} y1={540} x2={920 + i * 35} y2={540 - 190 * Math.sin(TAU * 2 * i / 24)} c={C.or} w={5} />)}
      <Curva x0={920} x1={1760} yc={540} amp={190} f={seno(2)} w={7} />
      <Tx x={1330} y={930} z={58}>no triangle to point at</Tx></g>}; },
  'V01-F03': (v) => { const n = nova(); n.area([[170, 720], [650, 720], [370, 360]], '#4e5a63'); n.ponto([960, 330], 70, v.c1); n.area(rect(900, 600, 120, 26), '#c9a85e'); n.linha([[960, 600], [960, 430]], 14, v.c1);
    n.area(circ(700, 190, 30), '#c9a85e');
    return {art: n.peca([[120, 130, 1680, 660]]), svg: <g>
      <Curva x0={1260} x1={1720} yc={540} amp={150} f={seno(2)} w={14} c="#3f6178" />
      <Tx x={410} y={860} z={64}>corners</Tx><Tx x={960} y={860} z={64} c={C.or}>one moving dot</Tx><Tx x={1500} y={860} z={64} c={C.cyan}>curves</Tx>
      <Tx x={960} y={975} z={56} c={C.mut}>then numbers, then one sound erases another</Tx></g>}; },

  'V02-F01': (v) => { const n = nova(); n.linha([[560, 780], [1360, 780], [1360, 250]], 16, '#1d1b19'); n.linha([[560, 780], [1360, 250]], 16, v.c2); n.linha([[1360, 780], [1360, 250]], 16, v.c1);
    n.linha([[1300, 780], [1300, 720], [1360, 720]], 8, '#1d1b19'); n.linha(arco(560, 780, 150, 0, Math.atan2(530, 800), 18), 10, v.c1);
    mao(n, 1000, 780, 0.9, 1, -1);
    return {art: n.peca([[430, 190, 1040, 680]]), svg: <g>
      <Tx x={770} y={730} z={72} c="#252321">θ</Tx>
      <Tx x={1660} y={520} z={60} c={C.or}>opposite</Tx><Tx x={270} y={400} z={60} c={C.cyan}>hypotenuse</Tx>
      <Tx x={960} y={970} z={80}>sin θ = opposite / hypotenuse</Tx></g>}; },
  'V02-F02': (v) => { const n = nova(); n.area([[300, 820], [1020, 820], [1020, 280]], v.c2); [1, 2, 3].forEach((i) => n.linha([[300 + 180 * i, 800], [300 + 180 * i, 840]], 7, '#1d1b19')); [1, 2].forEach((i) => n.linha([[1000, 820 - 180 * i], [1040, 820 - 180 * i]], 7, '#1d1b19'));
    n.linha([[1020, 820], [1020, 280]], 14, v.c1); n.linha(arco(300, 820, 150, 0, Math.atan2(540, 720), 16), 9, v.c1);
    return {art: n.peca([[160, 190, 1000, 700]]), svg: <g>
      <Tx x={1065} y={560} z={80} c="#a4452f" a="start">3</Tx><Tx x={660} y={960} z={80}>4</Tx><Tx x={560} y={100} z={80}>hypotenuse 5</Tx>
      <Tx x={1530} y={300} z={76}>sin θ = 3/5</Tx><Tx x={1530} y={420} z={96} c={C.gold}>= 0.6</Tx><Tx x={1530} y={620} z={76} c={C.or}>θ ≈ 36.9°</Tx></g>}; },
  'V02-F03A': (v) => { const n = nova(); n.area([[240, 800], [1000, 800], [1000, 230]], v.c2); n.area([[1240, 800], [1316, 800], [1316, 743]], v.c1);
    return {art: n.peca([[130, 150, 1010, 720], [1180, 620, 240, 250]]), svg: <g>
      <Tx x={620} y={940} z={72}>40</Tx><Tx x={1030} y={420} z={72} c="#a4452f" a="start">30</Tx><Tx x={620} y={95} z={72}>50: ten times bigger</Tx>
      <Tx x={1300} y={940} z={52} c={C.mut}>3-4-5</Tx>
      <Tx x={1600} y={260} z={76}>30 / 50</Tx><Tx x={1600} y={380} z={110} c={C.gold}>= 0.6</Tx></g>}; },
  'V02-F03B': (v) => { const n = nova(); n.area([[1330, 640], [1450, 640], [1450, 550]], v.c1); n.linha(circ(1390, 600, 150), 12, '#4e5a63', true); n.linha([[1495, 705], [1640, 850]], 30, '#4e5a63');
    n.area([[250, 800], [850, 800], [850, 350]], v.c2);
    return {art: n.peca([[170, 270, 760, 610], [1140, 380, 600, 520]]), svg: <g>
      <Tx x={960} y={110} z={84}>0.3 / 0.5 = 30 / 50 = <tspan fill={C.gold}>0.6</tspan></Tx>
      <Tx x={550} y={940} z={60}>30 - 40 - 50</Tx><Tx x={1420} y={960} z={60}>0.3 - 0.4 - 0.5 (magnified)</Tx>
      <Tx x={960} y={235} z={60} c={C.or}>sine depends only on the angle</Tx></g>}; },
  'V02-F04': (v) => { const n = nova(); n.area([[230, 760], [790, 760], [790, 340]], '#c9a85e'); n.area(rect(230, 790, 560, 56), v.c2); n.area(rect(820, 340, 56, 420), v.c1); n.linha([[230, 760], [790, 340]], 16, '#2a2826');
    return {art: n.peca([[130, 250, 860, 660]]), svg: <g>
      <Tx x={510} y={975} z={64} c={C.cyan}>4: points sideways</Tx><Tx x={510} y={170} z={64} c={C.or}>3: points up</Tx>
      <Tx x={1420} y={300} z={76} c={C.cyan}>cos θ = 4/5 = 0.8</Tx><Tx x={1420} y={470} z={76} c={C.or}>sin θ = 3/5 = 0.6</Tx><Tx x={1420} y={690} z={60}>of the same</Tx><Tx x={1420} y={770} z={60}>slanted length 5</Tx></g>}; },
  'V02-F05': (v) => { const n = nova(); [[40, '#8fb0c4'], [68, '#e3b865'], [89, v.c1]].forEach(([g, c], i) => { const [x, y] = polar(560, 800, 560, g as number); n.linha([[560, 800], [x, y], [x, 800]], i === 2 ? 14 : 7, c as string); }); n.linha([[420, 800], [1100, 800]], 10, '#f4f0e6'); n.linha(arco(560, 800, 130, 0, 89 * D, 20), 9, '#e3b865');
    return {art: n.peca([[300, 140, 900, 760]]), svg: <g>
      <Tx x={750} y={975} z={64}>as θ → 90°, the triangle collapses</Tx>
      <Tx x={1540} y={330} z={84} c={C.or}>sin 120° = ?</Tx><Tx x={1540} y={620} z={84} c={C.or}>sin 1000° = ?</Tx></g>}; },

  'V03-F01': (v) => { const n = nova(), cx = 960, cy = 560, r = 340; n.linha(circ(cx, cy, r, 90), 12, '#23201d', true); n.linha([[cx, cy], polar(cx, cy, r, 55)], 12, '#23201d'); n.ponto(polar(cx, cy, r, 55), 28, v.c1);
    n.linha(arco(cx, cy, r + 60, 55 * D, 150 * D, 30), 14, v.c2); const a = polar(cx, cy, r + 60, 150); n.linha([[a[0] + 10, a[1] - 52], a, [a[0] + 52, a[1] + 6]], 14, v.c2); n.ponto([cx, cy], 12, '#23201d');
    return {art: n.peca([[440, 90, 1040, 900]]), svg: <g>
      <L x1={cx} y1={cy} x2={cx + r} y2={cy} c="#6b6256" w={5} />
      <Tx x={270} y={470} z={60}>radius = 1</Tx><Tx x={1690} y={430} z={72} c={C.or}>angle θ</Tx><Tx x={1690} y={540} z={52} c={C.mut}>counter-</Tx><Tx x={1690} y={610} z={52} c={C.mut}>clockwise</Tx></g>}; },
  'V03-F02': (v) => { const n = nova(), cx = 720, cy = 560, r = 340; const [px, py] = polar(cx, cy, r, 55); n.linha(circ(cx, cy, r, 90), 7, '#1d1b19', true); n.linha([[cx, cy], [px, py]], 8, '#1d1b19'); n.linha([[cx, cy], [px, cy]], 8, v.c2); n.linha([[px, py], [px, cy]], 14, v.c1); n.linha([[px - 40, cy], [px - 40, cy - 40], [px, cy - 40]], 5, '#1d1b19'); n.ponto([px, py], 24, v.c1);
    mao(n, px, cy, 0.8);
    return {art: n.peca([[280, 120, 900, 880]]), svg: <g>
      <Tx x={px - 150} y={py + 90} z={72} c="#252321">1</Tx>
      <Tx x={1500} y={230} z={64}>hypotenuse</Tx><Tx x={1500} y={320} z={64}>= radius = 1</Tx><Tx x={1480} y={500} z={60}>sin θ = opposite / 1</Tx><Tx x={1500} y={700} z={84} c={C.or}>= height</Tx></g>}; },
  'V03-F03A': (v) => { const n = nova(), cx = 960, cy = 590, r = 340; const [px, py] = polar(cx, cy, r, 120); n.linha(circ(cx, cy, r, 90), 6, '#1b1917', true); n.linha([[cx - r - 60, cy], [cx + r + 60, cy]], 5, '#6f6a62'); n.linha([[cx, cy], [px, py]], 11, '#1b1917'); n.linha([[px, py], [px, cy]], 14, v.c1); n.linha(arco(cx, cy, 100, 0, 120 * D, 24), 8, v.c1); n.ponto([px, py], 24, v.c1);
    return {art: n.peca([[480, 160, 960, 850]]), svg: <g>
      <Tx x={960} y={90} z={64}>past 90°: height still makes sense</Tx>
      <Tx x={285} y={430} z={72}>sin 120°</Tx><Tx x={285} y={560} z={96} c={C.or}>≈ 0.866</Tx><Tx x={1635} y={500} z={52} c={C.mut}>above the axis</Tx></g>}; },
  'V03-F03B': (v) => { const n = nova(), cx = 960, cy = 520, r = 340; const [px, py] = polar(cx, cy, r, 210); n.linha(circ(cx, cy, r, 90), 7, v.c2, true); n.linha([[cx - r - 60, cy], [cx + r + 60, cy]], 6, v.c2); n.linha([[cx, cy], [px, py]], 10, v.c2); n.linha([[px, py], [px, cy]], 18, v.c1); n.linha(arco(cx, cy, 100, 0, 210 * D, 30), 9, v.c1); n.ponto([px, py], 26, v.c1);
    return {art: n.peca([[480, 100, 960, 850]]), svg: <g>
      <Tx x={285} y={430} z={72}>sin 210°</Tx><Tx x={285} y={560} z={96} c={C.or}>= −0.5</Tx><Tx x={1628} y={640} z={52}>negative =</Tx><Tx x={1628} y={720} z={52}>below the axis</Tx></g>}; },
  'V03-F04': (v) => { const n = nova(), cx = 620, cy = 540, r = 300; n.linha(circ(cx, cy, r, 90), 30, '#6b5a44', true); n.linha(arco(cx, cy, r + 55, 0, 2 * Math.PI - 0.15, 60), 22, v.c2); n.linha(arco(cx, cy, r + 105, 0, 280 * D, 50), 22, v.c1); n.linha([[cx, cy], polar(cx, cy, r, 280)], 22, v.c1); n.ponto(polar(cx, cy, r, 280), 40, v.c1);
    return {art: n.peca([[150, 80, 940, 920]]), svg: <g>
      <Tx x={1450} y={250} z={72}>full turns: 2</Tx><Tx x={1450} y={450} z={84}>1000° =</Tx><Tx x={1450} y={580} z={84}>2 × 360°</Tx><Tx x={1450} y={710} z={96} c={C.or}>+ 280°</Tx><Tx x={1450} y={900} z={56} c={C.mut}>the circle runs forever</Tx></g>}; },
};
