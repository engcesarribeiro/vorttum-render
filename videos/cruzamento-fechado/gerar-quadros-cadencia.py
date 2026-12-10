import json
import math
import re
import runpy
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT = Path(__file__).resolve().parent
OUT = PROJECT / 'quadros-cadencia'
BASE = runpy.run_path(str(PROJECT / 'gerar-quadros.py'))
Frame, route, font = (BASE[name] for name in ('Frame', 'route', 'font'))
A, B, C, SAFE, USUAL, BOTH, EDGE, SWAP = (
    BASE[name] for name in ('A','B','C','SAFE','USUAL','BOTH','EDGE','SWAP')
)
MAX_SCREEN_SECONDS = 10
WORDS_PER_MINUTE = 145

# One or two individually specified illustrations before the established closing
# composition of each speech block. Each tuple names its visual, style and content.
BEATS = {
    'A01': [
        [('map','cutout','Your usual way home','usual'),
         ('junction','paper','Then the intersection closes','full')],
        [('distance','bauhaus','The distance stays the same','5 east|5 north')],
        [('map','ivory','Back to the map','clean')],
    ],
    'A02': [
        [('map','cutout','From here to home','ends'),
         ('distance','bauhaus','Five in each direction','5 east|5 north')],
        [('steps','hand','One block west','EENW'),
         ('steps','blueprint','Make up that move','WEE')],
        [('distance','bauhaus','Only east and north','E|N'),
         ('map','paper','Different turns, same distance','many')],
        [('map','ivory','Trace one route','edge')],
    ],
    'A03': [
        [('steps','cutout','A block becomes a card','E')],
        [('steps','bauhaus','Trade the fifth and sixth cards','EEEEENNNNN'),
         ('map','blueprint','The turn moves a block earlier','swap')],
        [('steps','paper','Number the north cards','abcde'),
         ('math','charcoal','Count the open slots','10 × 9 × 8 × 7 × 6')],
        [('steps','cutout','Trade N1 and N2','bacde'),
         ('map','blueprint','The route stays in place','swap')],
        [('math','hand','Remove the repeated counts','30,240 ÷ 120')],
    ],
    'A04': [
        [('map','blueprint','Find the red intersection','locate_a'),
         ('map','charcoal','Split the trip at A','split_a')],
        [('steps','ivory','Five steps to reach A','EENNN'),
         ('math','hand','The two east slots can trade places','5 × 4 ÷ 2')],
        [('steps','cutout','Five steps from A to home','EEENN'),
         ('math','blueprint','Choose two slots for north','5 × 4 ÷ 2')],
        [('branches','blueprint','Hold the way in steady','1|10'),
         ('branches','charcoal','Every way in pairs with every way out','10|10')],
        [('map','paper','Close the junction','closed_a')],
    ],
    'A05': [
        [('map','paper','Move the closure to the corner','corner'),
         ('steps','cutout','All five north blocks come first','NNNNN')],
        [('steps','bauhaus','Then five east, straight to home','EEEEE'),
         ('math','hand','One way in, one way out','1 × 1')],
        [('map','ivory','One closure in a different place','a_vs_corner')],
    ],
    'A05b': [
        [('junction','paper','Close the whole intersection','full'),
         ('junction','blueprint','Close just one block','east')],
        [('junction','cutout','The turn north stays open','east'),
         ('steps','bauhaus','Ten ways in. One fixed step east.','E')],
        [('steps','hand','Four blocks after the barrier','EENN'),
         ('branches','blueprint','Pair the arrivals and departures','10|6')],
        [('junction','paper','Move the barrier one block north','north'),
         ('steps','cutout','One north step in four slots','EEEN')],
        [('steps','bauhaus','At the junction: east or north','EN'),
         ('branches','charcoal','Separate groups of routes','60|40')],
    ],
    'A06': [
        [('map','paper','Put B one block east and one north of A','locate_b'),
         ('map','blueprint','Count B with A open','before_b')],
        [('steps','cutout','Seven steps to reach B','EEENNNN'),
         ('math','hand','Choose three slots for east','7 × 6 × 5 ÷ 6')],
        [('steps','ivory','Three slots for one north step','EEN'),
         ('math','blueprint','Ways in × ways out','35 × 3')],
        [('math','charcoal','Start by adding the two counts','100 + 105'),
         ('map','hand','This route crosses both points','green')],
        [('map','blueprint','Break the route into three pieces','parts'),
         ('steps','cutout','North then east, or east then north','NEEN')],
        [('math','hand','Count the routes on both lists','10 × 2 × 3'),
         ('sets','paper','Remove the 60 counted twice','60')],
    ],
    'A07': [
        [('map','charcoal','Move only the second roadblock','move_c'),
         ('branches','blueprint','Ten ways in. Ten ways out.','10|10')],
        [('map','blueprint','A and C sit on the same diagonal','diagonal'),
         ('steps','bauhaus','One intersection on the fifth step','NNENE')],
        [('sets','hand','The sets have no overlap','0'),
         ('math','charcoal','Subtract both groups from 252','252 − 100 − 100')],
    ],
    'A08': [
        [('map','cutout','Back to the blue line','safe'),
         ('sets','paper','With two closures, check the overlap','?')],
        [('map','ivory','Keep the first roadblock in place','fixed')],
    ],
}

def dotted_grid(f, box):
    x0,y0,x1,y1=box
    shade='#4a585d' if f.dark else '#c5b697'
    for y in range(y0,y1,29):
        for x in range(x0,x1,29):
            f.d.ellipse((x,y,x+3,y+3),fill=shade)

def opening_title(f,title):
    f.text((800,84),title,58,bold=True,anchor='mt')

def map_graphic(f,title,key,*,draw_paths=True):
    opening_title(f,title)
    b,r,g,h=f.blue,f.red,f.green,f.gold
    lost=lambda path: (path,r,True)
    open_route=lambda path: (path,b,False)
    if key=='a_vs_corner':
        BASE['two_maps'](f,dict(paths=[lost(BASE['CORNER_PATH'])],marks=[(BASE['CORNER'],'')]),
                         dict(paths=[lost(USUAL)],marks=[(A,'A')]),
                         [('Corner',''),('Interior','')])
        f.text((410,749),'1 route lost',49,r,True,'mt')
        f.text((1180,749),'100 routes lost',49,r,True,'mt')
        return
    i,j=BOTH.index(A),BOTH.index(B)
    c_route=next(p for p in BASE['PATHS'] if C in p)
    views={
        'usual':dict(paths=[open_route(USUAL)]),
        'ends':{},'clean':{},'edge':dict(paths=[open_route(EDGE)]),
        'many':dict(paths=[open_route(p) for p in (EDGE,SAFE,SWAP)]),
        'swap':dict(paths=[open_route(SWAP)]),
        'locate_a':dict(junctions=[(A,'A')]),
        'split_a':dict(paths=[(USUAL[:6],b,False),(USUAL[5:],h,False)],junctions=[(A,'A')]),
        'closed_a':dict(paths=[lost(USUAL)],marks=[(A,'A')]),
        'corner':dict(paths=[lost(BASE['CORNER_PATH'])],marks=[(BASE['CORNER'],'')]),
        'locate_b':dict(marks=[(B,'B')],junctions=[(A,'A')],paths=[(BOTH[i:j+1],g,False)]),
        'before_b':dict(marks=[(B,'B')],junctions=[(A,'A')],paths=[open_route(BOTH[:j+1])]),
        'green':dict(marks=[(A,'A'),(B,'B')],paths=[(BOTH,g,True)]),
        'parts':dict(marks=[(A,'A'),(B,'B')],paths=[(BOTH[:i+1],b,True),(BOTH[i:j+1],g,True),(BOTH[j:],h,True)]),
        'move_c':dict(marks=[(A,'A'),(C,'C')],paths=[lost(c_route)]),
        'diagonal':dict(marks=[(A,'A'),(C,'C')],diagonal=True),
        'safe':dict(marks=[(A,'A')],paths=[open_route(SAFE)]),
        'fixed':dict(marks=[(A,'A')]),
    }
    x,y,step=550,222,100
    if f.style=='cutout':
        f.cutout_house(1133,504)
    if f.dark:
        dotted_grid(f,(385,187,1220,765))
    options=views[key]
    if not draw_paths:
        options={name:value for name,value in options.items() if name!='paths'}
    f.grid(x,y,step,decorate=f.style=='cutout',engraved=f.style=='paper',**options)

def intermediate(type_,style,title,value):
    f=Frame(style)
    if type_=='map':
        map_graphic(f,title,value)
        return f.im
    opening_title(f,title)
    b,r,h,g=f.blue,f.red,f.gold,f.green
    if type_=='junction':
        # Draw the zoom on a light cutout, even when the surrounding scene is dark.
        f.box((413,203,1187,775),fill='#eae0ce',outline='#917957',width=3)
        if value=='north':
            # A mirrored rotation sends the blue west-to-north turn from south to east.
            from PIL import ImageOps
            street=Frame('ivory')
            street.street(800,487,False)
            area=street.im.crop((496,183,1104,791))
            turned=ImageOps.mirror(area).rotate(-90)
            f.im.paste(turned,(496,183))
        else:
            f.street(800,487,value=='full')
    elif type_=='steps':
        width=127 if len(value)>6 else 145
        gap=11
        start=(1600-len(value)*(width+gap)+gap)//2
        for i,ch in enumerate(value):
            x=start+i*(width+gap)
            color={'E':b,'N':h,'W':r}.get(ch,h)
            if f.style=='cutout':
                f.box((x+6,299,x+width+6,568),fill='#bda98d')
            marked=title.startswith('Trade the fifth') and i in (4,5)
            f.box((x,288,x+width,555),fill='#f3e1af' if marked else None,
                  outline=color,width=7 if marked else 4)
            label=f'N{ord(ch)-96}' if ch.islower() else ch
            f.text((x+width//2,383),label,60,color,True,'mm')
            center=x+width//2
            if ch in 'ENW':
                start_end={'E':((center-35,478),(center+35,478)),
                           'N':((center,514),(center,448)),
                           'W':((center+35,478),(center-35,478))}
                f.arrow(*start_end[ch],color,8)
            else:
                f.d.ellipse((center-7,470,center+7,484),fill=h)
        if f.style in ('hand','paper'):
            f.rule((start,606),(1600-start,606),f.line,2)
        if title.startswith('Trade the fifth'):
            left=start+4*(width+gap)+width//2
            f.arrow((left,640),(left+width+gap,640),b,6,18)
            f.arrow((left+width+gap,690),(left,690),h,6,18)
    elif type_=='distance':
        for j,label in enumerate(value.split('|')):
            x=505+j*585
            color=b if j==0 else h
            if j==0:
                f.box((x-152,248,x+152,552),fill=color)
                f.arrow((x-90,401),(x+89,401),'#fffdf6',21,50)
            else:
                f.d.ellipse((x-152,248,x+152,552),fill=color)
                f.arrow((x,490),(x,311),'#fffdf6',21,50)
            f.text((x,611),label,68,color,True,'mt')
    elif type_=='math':
        if style=='hand':
            for y in range(270,720,51):
                f.rule((193,y),(1407,y),'#ded2bd',2)
        if f.dark:
            dotted_grid(f,(209,243,1398,707))
        f.box((228,284,1372,604),outline=b,width=4)
        f.text((800,443),value,108,b,True,'mm')
        if style=='hand':
            f.rule((455,543),(1139,537),b,7)
            f.rule((459,552),(1128,547),b,2)
    elif type_=='branches':
        left,right=value.split('|')
        split=title.startswith('Separate')
        nodes=((429,430),(1165,430))
        for i,(x,y) in enumerate(nodes):
            color=(b,h)[i]
            f.d.ellipse((x-127,y-127,x+127,y+127),fill=f.panel,outline=color,width=6)
            f.text((x,y),(left,right)[i],103,color,True,'mm')
            label=(('East','North') if split else ('Ways in','Ways out'))[i]
            f.text((x,625),label,47,color,True,'mt')
        if split:
            f.rule((800,255),(800,703),f.line,3)
        else:
            for dy in (-90,0,90):
                f.rule((557,430),(1037,430+dy),f.line,3)
            f.d.ellipse((742,374,858,490),fill=f.panel)
            f.text((800,432),'×',74,f.ink,True,'mm')
    elif type_=='sets':
        sep=330 if value=='0' else 196
        for x,col,label in [(800-sep,r,'A'),(800+sep,g,'C' if value=='0' else 'B')]:
            f.d.ellipse((x-298,244,x+298,738),outline=col,width=8)
            f.text((x,419),label,77,col,True,'mm')
        f.text((800,524),value,84,f.ink,True,'mm')
    return f.im

def clock(seconds):
    minutes, seconds = divmod(seconds,60)
    return f'{int(minutes):02}:{seconds:04.1f}'

def make_timeline():
    script=(PROJECT/'roteiro-en-us-v3.md').read_text()
    clock_sec=0.0
    timeline=[]
    for section in re.split(r'^### ',script,flags=re.M)[1:]:
        scene=section.split()[0]
        speech=re.findall(r'^\*\*Fala \d+:\*\* (.+)$',section,re.M)
        assert len(speech)==len(BEATS[scene])
        for number,(text,beats) in enumerate(zip(speech,BEATS[scene]),1):
            words=re.sub(r'<[^>]+>',' ',text).split()
            pauses=sum(map(float,re.findall(r'<break time="([\d.]+)s"',text)))
            duration=(len(words)*60/WORDS_PER_MINUTE)+pauses+.30
            blocks=len(beats)+1
            assert duration/blocks < MAX_SCREEN_SECONDS,(scene,number,duration/blocks)
            for i in range(blocks):
                left=round(len(words)*i/blocks)
                spec=beats[i] if i<len(beats) else None
                timeline.append({
                    'quadro': f'{scene}-{number:02}{chr(97+i)}',
                    'cena': scene, 'fala': number,
                    'inicio_estimado': round(clock_sec+duration*i/blocks,3),
                    'fim_estimado': round(clock_sec+duration*(i+1)/blocks,3),
                    'ancora_en_aproximada': ' '.join(words[left:left+5]),
                    'ilustracao': list(spec) if spec else None,
                })
            clock_sec+=duration
    return timeline

def make_review():
    timeline=make_timeline()
    images=OUT/'png'
    images.mkdir(parents=True,exist_ok=True)
    pages=[]
    scene_card={}
    report=['# Quadros e cadência visual', '',
            'Tempos estimados para a fala em inglês a 145 palavras por minuto, incluindo as pausas indicadas no roteiro. '
            'As entradas serão ajustadas às palavras da locução na etapa de animação.', '',
            '| Quadro | Intervalo estimado | Desenho |',
            '|---|---|---|']
    for row in timeline:
        spec=row['ilustracao']
        im=intermediate(*spec) if spec else BASE['frame'](row['cena'],row['fala'])
        assert im.size==(1600,900)
        slug=row['quadro']
        start,end=map(clock,(row['inicio_estimado'],row['fim_estimado']))
        label=spec[2] if spec else 'Fecho da fala'
        path=images/f'{slug}.png'
        im.save(path,compress_level=2)
        thumb=im.resize((1200,675),Image.Resampling.LANCZOS)
        page=Image.new('RGB',(1200,735),'#f0eadf')
        page.paste(thumb,(0,0))
        ImageDraw.Draw(page).text((27,690),f'{slug.upper()}  ·  {start} a {end}  ·  {label}',
                                  font=font(24,True),fill='#231f1b')
        pages.append(page)
        row['imagem']=path.name
        report.append(f'| {slug.upper()} | {start} a {end} | {label} |')
        scene_card.setdefault(row['cena'],[]).append((im.resize((192,108),Image.Resampling.LANCZOS),slug))
    pages[0].save(OUT/'quadros-cadencia-10s.pdf',save_all=True,append_images=pages[1:],
                  title='Vorttum | Quadros e cadência visual',quality=87)
    with zipfile.ZipFile(OUT/'quadros-cadencia-png.zip','w',compression=zipfile.ZIP_STORED) as z:
        for row in timeline:
            z.write(images/row['imagem'],row['imagem'])
    panel=Image.new('RGB',(1280,2630),'#f0eadf')
    d=ImageDraw.Draw(panel)
    y=15
    for name,items in scene_card.items():
        d.text((25,y),name,font=font(25,True),fill='#231f1b')
        for i,(picture,slug) in enumerate(items):
            x=25+(i%6)*207
            py=y+32+(i//6)*129
            panel.paste(picture,(x,py))
            d.text((x,py+108),slug,font=font(16),fill='#231f1b')
        y+=44+math.ceil(len(items)/6)*129
        if y+410>panel.height and name!=list(scene_card)[-1]:
            expanded=Image.new('RGB',(1280,panel.height+1400),'#f0eadf')
            expanded.paste(panel,(0,0))
            panel=expanded
            d=ImageDraw.Draw(panel)
    panel.crop((0,0,1280,y)).save(OUT/'visao-geral-cadencia.jpg',quality=93)
    (OUT/'mapa-de-quadros.md').write_text('\n'.join(report)+'\n')
    (OUT/'tempos-estimados.json').write_text(json.dumps(timeline,indent=2))
    longest=max(r['fim_estimado']-r['inicio_estimado'] for r in timeline)
    print(f"{len(timeline)} quadros, {timeline[-1]['fim_estimado']:.2f}s, intervalo máximo {longest:.2f}s")

if __name__=='__main__':
    make_review()
