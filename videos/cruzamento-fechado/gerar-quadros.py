from functools import lru_cache
from itertools import combinations
from pathlib import Path
import os
import re
import zipfile
from PIL import Image, ImageDraw, ImageFont, ImageOps

PROJECT = Path(__file__).resolve().parent
ASSETS = Path(os.environ.get('VORTTUM_ASSETS',
    '/var/lib/openbot/OpenBot/Agents/agent-899044cc-0545-45e2-bd70-453bad04a7e0/.agents/skills/aula-animada/template/remotion/public/vorttum'))
OUTPUT = Path(os.environ.get('VORTTUM_QUADROS_OUTPUT', PROJECT / 'quadros-variacoes'))
OUT = OUTPUT / 'quadros'
OUT.mkdir(parents=True, exist_ok=True)
SIZE = (1600, 900)
A, B, C, CORNER = (2, 3), (3, 4), (3, 2), (0, 5)
EAST_END, NORTH_END = (3, 3), (2, 4)
START, HOME = (0, 0), (5, 5)

def route(sequence, start=START):
    points = [start]
    for step in sequence:
        x, y = points[-1]
        dx, dy = {'E': (1, 0), 'N': (0, 1), 'W': (-1, 0), 'S': (0, -1)}[step]
        points.append((x + dx, y + dy))
    return points

EDGE = route('EEEEENNNNN')
SAFE = route('ENNNNNEEEE')
USUAL = route('EENNNENENE')
SWAP = route('EEEENENNNN')
PATHS = [route(''.join('N' if i in slots else 'E' for i in range(10)))
         for slots in combinations(range(10), 5)]
BOTH = next(p for p in PATHS if A in p and B in p)
CORNER_PATH = route('NNNNNEEEEE')
assert all(p[-1] == HOME for p in (EDGE, SAFE, USUAL, SWAP, BOTH, CORNER_PATH))
assert A in USUAL and not set(SAFE) & {A, B, C, CORNER}
assert len(PATHS) == 252
assert [sum(pnt in p for p in PATHS) for pnt in (A, B, C, CORNER)] == [100, 105, 100, 1]
assert [sum(A in p and other in p for p in PATHS) for other in (B, C)] == [60, 0]
assert [sum((A, other) in list(zip(p, p[1:])) for p in PATHS)
        for other in (EAST_END, NORTH_END)] == [60, 40]

@lru_cache(None)
def font(n, bold=False):
    return ImageFont.truetype(str(ASSETS / 'fonts' / f'lmroman10-{"bold" if bold else "regular"}.otf'), n)

@lru_cache(None)
def paper(kind):
    bgs = {'cutout': '#e3d5b8', 'bauhaus': '#f2ecde', 'paper': '#f1e7d3',
           'ivory': '#f8f4e9', 'hand': '#f8f1e2'}
    color = Image.new('RGB', SIZE, bgs[kind])
    name = 'papel.jpg' if kind in ('cutout', 'paper') else 'marfim.jpg'
    grain = ImageOps.fit(Image.open(ASSETS/name).convert('RGB'), SIZE)
    return Image.blend(color, grain, .22 if kind in ('cutout', 'paper') else .09)

def luminance(c):
    xs = [int(c[i:i+2], 16)/255 for i in (1,3,5)]
    return sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
               for v,w in zip(xs, (.2126,.7152,.0722)))

def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+.05)/(x+.05)

class Frame:
    def __init__(self, style):
        self.dark = style in ('blueprint','charcoal')
        self.bg = '#2b3236' if style == 'blueprint' else '#1c1d22'
        self.ink, self.sub = ('#fffbf0','#e4ded0') if self.dark else ('#231f1b','#514236')
        self.panel = '#353e43' if style == 'blueprint' else '#282a31' if self.dark else '#fcf8ef'
        self.blue, self.red, self.green, self.gold = (
            ('#a9defa','#ffb0a6','#c7eb9d','#ffe189') if self.dark else
            ('#164b9a','#bd2824','#1d673e','#74461b')
        )
        self.line = '#9aa4a8' if self.dark else '#74695b'
        self.im = Image.new('RGB', SIZE, self.bg) if self.dark else paper(style).copy()
        self.d = ImageDraw.Draw(self.im)
        self.style = style
        for col in (self.ink,self.sub,self.blue,self.red,self.green,self.gold):
            assert contrast(col,self.panel) >= 4.5, (style,col,contrast(col,self.panel))

    def text(self, xy, message, n=42, color=None, bold=False, anchor='lt'):
        f = font(n, bold)
        box=self.d.textbbox(xy,message,font=f,anchor=anchor,spacing=12)
        assert box[0] >= 32 and box[1] >= 28 and box[2] <= 1568 and box[3] <= 873, (message,box)
        self.d.text(xy,message,font=f,fill=color or self.ink,anchor=anchor,spacing=12,
                    align='center' if anchor.startswith('m') else 'left')

    def rule(self, a,b,color=None,width=2):
        self.d.line([a,b],fill=color or self.line,width=width)

    def box(self, xy, fill=None, outline=None, width=2):
        self.d.rectangle(xy, fill=fill or self.panel, outline=outline, width=width)

    def heading(self, title, group):
        self.text((80,57),group,30,self.sub,True)
        self.text((80,99),title,62,bold=True)
        self.rule((80,177),(1520,177))

    def notes(self, lines, pos=(820,225)):
        x,y=pos
        for msg,n,color in lines:
            if msg.startswith('= '):
                self.box((x-16,y-10,1518,y+n+16), outline=color or self.ink,width=3)
                msg=msg[2:]
            self.text((x,y),msg,n,color,bold=n>=49)
            y += n+29
        assert y < 903

    def grid(self, x,y,step, *, paths=(), marks=(), edges=(), diagonal=False,
             decorate=False, ends=True, junctions=(), engraved=False):
        def pos(p):
            return x+p[0]*step,y+(5-p[1])*step
        width=5*step
        if decorate:
            pts=[(x-48,y-30),(x+width+34,y-38),(x+width+44,y+width+37),(x-38,y+width+55)]
            self.d.polygon([(u+9,v+10) for u,v in pts],fill='#ba9f79')
            self.d.polygon(pts,fill=self.panel,outline='#8a7358',width=2)
        for a in range(5):
            for b in range(5):
                left,top=pos((a,b+1))
                if self.style in ('cutout','bauhaus'):
                    self.box((left+12,top+12,left+step-12,top+step-12),
                             ['#e5d9bf','#ded6c3','#eae1cd'][(a+2*b)%3])
        if engraved:
                    for offset in range(20, step-12, 9):
                        self.rule((left+13,top+offset),(left+offset,top+13),'#b3a082',1)
        for i in range(6):
            self.rule(pos((i,0)),pos((i,5)),width=2 if step < 70 else 3)
            self.rule(pos((0,i)),pos((5,i)),width=2 if step < 70 else 3)
        if diagonal:
            self.dashed([pos((i,5-i)) for i in range(6)],self.gold,5,12,9)
        for points,color,dashed in paths:
            coordinates = [pos(p) for p in points]
            weight = 9 if step > 65 else 7
            if dashed:
                self.dashed(coordinates,color,weight,11,8)
            else:
                self.d.line(coordinates,fill=color,width=weight,joint='curve')
        for p,q in edges:
            u,v=pos(p),pos(q)
            mx,my=(u[0]+v[0])//2,(u[1]+v[1])//2
            if u[1] == v[1]:
                self.rule((mx,my-17),(mx,my+17),self.red,10)
            else:
                self.rule((mx-17,my),(mx+17,my),self.red,10)
        for point,label in junctions:
            u,v=pos(point)
            self.d.ellipse((u-9,v-9,u+9,v+9),fill=self.panel,outline=self.ink,width=3)
            if label:
                self.text((u+17,v-22),label,31,self.ink,True)
        for point,label in marks:
            u,v=pos(point)
            r=14 if step>65 else 12
            self.d.ellipse((u-r-3,v-r-3,u+r+3,v+r+3),fill=self.panel)
            self.rule((u-r,v-r),(u+r,v+r),self.red,6)
            self.rule((u-r,v+r),(u+r,v-r),self.red,6)
            if label:
                self.text((u+19,v-24),label,29,self.red,True)
        if ends:
            u,v=pos(START)
            self.d.ellipse((u-9,v-9,u+9,v+9),fill=self.ink)
            self.text((u,v+20),'Start',36,self.ink,True)
            u,v=pos(HOME)
            self.d.polygon([(u-13,v-3),(u,v-16),(u+13,v-3),(u+9,v-3),
                            (u+9,v+10),(u-9,v+10),(u-9,v-3)],fill=self.ink)
            self.text((u,v-49),'Home',36,self.ink,True,'rt')

    def dashed(self, coords,color,width,dash,gap):
        for (x,y),(u,v) in zip(coords,coords[1:]):
            length=((u-x)**2+(v-y)**2)**.5
            for i in range(0,round(length),dash+gap):
                j=min(i+dash,length)
                self.rule((x+(u-x)*i/length,y+(v-y)*i/length),
                          (x+(u-x)*j/length,y+(v-y)*j/length),color,width)

    def cards(self, seq, y, *, x=805, width=62, tagged=False, swapped=False, slot_marks=(), big=False):
        north=0
        for idx, item in enumerate(seq):
            start=x+idx*(width+8)
            color=self.blue if item=='E' else self.gold if item=='N' else self.sub
            chosen=idx in slot_marks
            height=128 if big else 72
            if big:
                self.box((start+5,y+8,start+width+5,y+height+8),fill='#d0c1a9')
            self.box((start,y,start+width,y+height),outline=color,width=5 if chosen else 2)
            if item=='N':
                north+=1
            number = 3-north if swapped and north in (1,2) else north
            label=item+str(number) if tagged and item=='N' else item
            self.text((start+width//2,y+height//2),label,55 if big else 33,color,True,'mm')


    def arrow(self, start, end, color, width=8, tip=22):
        self.rule(start,end,color,width)
        x,y=end
        dx,dy=x-start[0],y-start[1]
        d=(dx*dx+dy*dy)**.5
        dx,dy=dx/d,dy/d
        self.d.polygon([(x,y),(x-tip*dx+tip*.52*dy,y-tip*dy-tip*.52*dx),
                        (x-tip*dx-tip*.52*dy,y-tip*dy+tip*.52*dx)],fill=color)

    def cutout_house(self, x,y):
        self.d.polygon([(x+8,y+107),(x+128,y+85),(x+305,y+102),(x+290,y+145),
                        (x+102,y+148)],fill='#988166')
        self.d.polygon([(x+12,y+98),(x+133,y+76),(x+297,y+94),(x+281,y+136),
                        (x+104,y+140)],fill='#fcf1d1',outline='#8d775f',width=3)
        self.d.polygon([(x+25,y+43),(x+84,y+14),(x+151,y+41),(x+151,y+111),
                        (x+87,y+126),(x+25,y+103)],fill='#ead9b6',outline=self.ink,width=3)
        self.d.polygon([(x+18,y+48),(x+69,y),(x+111,y+51),(x+154,y+37),
                        (x+110,y-12),(x+69,y)],fill='#6d3d2b',outline=self.ink,width=3)
        self.box((x+56,y+75,x+78,y+112),fill=self.blue)
        self.box((x+95,y+69,x+120,y+92),fill='#74461b')
        for offset in range(28,50,6):
            self.rule((x+offset,y+62),(x+offset+8,y+56),'#a1896d',2)
        self.rule((x+219,y+66),(x+217,y+117),self.ink,7)
        self.rule((x+262,y+68),(x+258,y+126),self.ink,7)
        self.d.polygon([(x+208,y+48),(x+276,y+58),(x+274,y+83),(x+204,y+73)],fill=self.red)
        for dx in (222,242,262):
            self.rule((x+dx,y+54),(x+dx-11,y+73),'#fff4df',4)

    def street(self,cx,cy,full):
        # A street-level schematic, intentionally cropped to this one intersection.
        for x,y in ((cx-235,cy-190),(cx+45,cy-190),(cx-235,cy+45),(cx+45,cy+45)):
            self.box((x,y,x+190,y+145),fill='#dfd2bb',outline='#847563')
            for i in range(4):
                self.box((x+16+i*42,y+21,x+44+i*42,y+121),fill='#c4b398',outline='#85725b')
        self.rule((cx-278,cy),(cx+278,cy),'#555149',62)
        self.rule((cx,cy-210),(cx,cy+206),'#555149',62)
        self.dashed([(cx-276,cy),(cx-38,cy)],'#fff4df',3,16,10)
        self.dashed([(cx+38,cy),(cx+276,cy)],'#fff4df',3,16,10)
        if full:
            self.d.ellipse((cx-37,cy-37,cx+37,cy+37),fill='#fff8e7')
            self.rule((cx-23,cy-23),(cx+23,cy+23),self.red,10)
            self.rule((cx-23,cy+23),(cx+23,cy-23),self.red,10)
        else:
            self.rule((cx+99,cy-43),(cx+99,cy+43),'#fff8e7',21)
            self.rule((cx+99,cy-43),(cx+99,cy+43),self.red,13)
            turn=[(cx-186,cy),(cx,cy),(cx,cy-152)]
            self.d.line(turn,fill='#d9ebff',width=23,joint='curve')
            self.rule(turn[0],turn[1],self.blue,12)
            self.arrow(turn[1],(cx,cy-149),self.blue,12,29)

    def area_bar(self,x,y,total,open_count,width):
        split=x+round(width*open_count/total)
        self.box((x,y,split,y+17),fill=self.blue)
        self.box((split+4,y,x+width,y+17),fill=self.red)


def two_maps(f, left, right, captions, foot=None):
    # Two full-size diagrams are kept at the same scale so closures compare fairly.
    for x,opts,caption in zip((245,1015),(left,right),captions):
        name,stat,*lost = caption
        f.text((x+165,231),name,42,bold=True,anchor='mt')
        if f.style=='paper':
            f.d.polygon([(x-52,331),(x+382,320),(x+393,742),(x-45,751)],fill='#c9b496')
            f.d.polygon([(x-58,321),(x+378,310),(x+387,732),(x-51,741)],
                        fill=f.panel,outline='#947955',width=2)
            opts={**opts,'engraved':True}
        f.grid(x,345,62 if lost else 66,**opts)
        if stat:
            f.text((x+165,751 if lost else 746),stat,45,f.blue,True,'mt')
        if lost:
            f.text((x+165,805),lost[0],36,f.red,True,'mt')
    f.rule((800,228),(800,783))
    if foot:
        f.text((800,824),foot,39,f.sub,anchor='mt')

def frame(scene,k,*,opening_detour=True):
    style={'A01':'cutout','A02':'bauhaus','A03':'ivory','A04':'blueprint','A05':'paper',
           'A05b':'ivory','A06':'hand','A07':'charcoal','A08':'ivory'}[scene]
    f=Frame(style)
    b,r,g,h,s=f.blue,f.red,f.green,f.gold,f.sub
    lost=lambda paths: [(p,r,True) for p in paths]
    show=lambda p: [(p,b,False)]
    marks=[(A,'A')]
    if scene=='A01':
        f.grid(162,191,112,paths=lost([USUAL])+(show(SAFE) if opening_detour else []),marks=[(A,'')],decorate=True)
        f.text((160,64),'One intersection closes',63,bold=True)
        data=[
            [('10',154,b),('blocks to get home',48,None)],
            [('252',148,b),('shortest routes before',44,None),('How many disappear?',45,r)],
            [('One roadblock.',61,None),('Same distance?',61,b),('Start with the grid.',41,s)]]
        f.notes(data[k-1],(853,236))
        f.cutout_house(1100,565)
        f.rule((856,738),(1460,738))
        f.dashed([(856,781),(902,781)],r,5,9,5)
        f.text((920,763),'Closed route',34,r,True)
        f.rule((1170,781),(1214,781),b,5)
        f.text((1230,763),'Open route',34,b,True)
    elif scene=='A02':
        f.heading('What makes a route shortest?', 'The map')
        detour=route('EEENWEEENNNN')
        assert detour[-1]==HOME and len(detour)==13
        f.grid(186,253,91,paths=[(detour,h,False)] if k==2 else show(EDGE))
        if k in (1,3):
            f.arrow((186,806),(640,806),b,9)
            f.arrow((116,708),(116,254),h,9)
            f.text((412,838),'East',35,b,True,'mt')
            f.text((116,206),'North',35,h,True,'mt')
            f.box((806,646,919,759),fill=b)
            f.d.ellipse((955,646,1068,759),fill=h)
            f.arrow((830,701),(894,701),'#fff8e7',7)
            f.arrow((1011,730),(1011,667),'#fff8e7',7)
        if k==2:
            # The westward backtrack and eastward recovery share one street.
            # Offset the west arrow so both moves are visible on that block.
            y=253+4*91-19
            x1,x2=186+2*91,186+3*91
            f.rule((x2-12,y),(x1+8,y),r,5)
            f.d.polygon([(x1+4,y),(x1+21,y-9),(x1+21,y+9)],fill=r)
        data=[
            [('5 blocks east',65,b),('5 blocks north',65,h),('Equal-length blocks',38,s)],
            [('1 block west',62,r),('1 extra block east',54,r),('= 12 blocks total',56,None),
             ('The same applies south.',37,s)],
            [('5 east + 5 north',62,b),('= 10 blocks',68,None),('Turn at any intersection.',37,s)],
            [('One card per block',51,None),('The order makes the route.',38,s)]]
        f.notes(data[k-1],(777,286))
        if k==4:
            f.cards('EEEEENNNNN',530,x=762,width=67)
    elif scene=='A03':
        f.heading('How many ways home?', 'The order of the steps')
        seq='EEEEENNNNN' if k==1 else 'EEEENENNNN'
        f.grid(1147,264,61,paths=show(EDGE if k==1 else SWAP))
        data=[
            [('One card per city block',63,None),('Five east, then five north.',43,b)],
            [('Swap the fifth and sixth cards',52,None),('Same distance. Different turn.',44,b),
             ('Pick five slots for north.',42,s)],
            [('Number the north cards',59,None),('10 × 9 × 8 × 7 × 6',60,b),
             ('= 30,240 placements',51,None)],
            [('Swap N1 and N2',60,None),('The route stays the same.',44,s),
             ('5 × 4 × 3 × 2 × 1 = 120 copies',50,b)],
            [('30,240 ÷ 120',68,None),('= 252 shortest routes',58,b)]]
        for i,(msg,n,col) in enumerate(data[k-1]):
            label=msg.removeprefix('= ')
            f.text((95,255+i*97),label,n,col,True)
        f.rule((92,641),(1504,641),'#c8b99c',2)
        f.cards(seq,686,x=96,width=132,tagged=k in (3,4),swapped=k==4,
                slot_marks={2:(4,5),4:(4,6)}.get(k,()),big=True)
    elif scene=='A04':
        f.heading('Through the blocked intersection', 'One intersection')
        i=USUAL.index(A)
        paths = [(USUAL[:i+1],b,False),(USUAL[i:],h,False)]
        if k==2: paths=paths[:1]
        if k==3: paths=paths[1:]
        if k==4:
            choices=[p for p in PATHS if A in p and p[:6]==USUAL[:6]]
            paths=[(p[5:],h,True) for p in choices[::3]] + paths
        if k==5: paths=lost([USUAL])+show(SAFE)
        for x in range(100,725,23):
            f.rule((x,222),(x,797),'#3d494e',1)
        for y in range(222,799,23):
            f.rule((100,y),(720,y),'#3d494e',1)
        f.grid(166,269,87,paths=paths,marks=marks if k==5 else (),
               junctions=[(A,'A')] if k<5 else ())
        if k==1:
            f.arrow((166,805),(340,805),b,5,16)
            f.text((244,843),'2 east',34,b,True,'mt')
            f.arrow((118,704),(118,443),h,5,16)
            f.text((115,410),'3 north',32,h,True,'mt')
        data=[
            [('A is 2 east, 3 north',59,r),('First, reach A.',43,b),('Then, go from A to home.',43,h)],
            [('Choose 2 east slots',54,b),('5 × 4 ÷ 2',71,b),('= 10 ways in',62,None)],
            [('Choose 2 north slots',54,h),('5 × 4 ÷ 2',71,h),('= 10 ways out',62,None)],
            [('10 ways in × 10 ways out',50,None),('= 100 routes through A',56,r),
             ('Each way in pairs with all 10 out.',37,s)],
            [('252 − 100',76,None),('= 152 routes still open',59,b),('The open routes still take 10 blocks.',35,s)]]
        f.notes(data[k-1],(789,280))
        if k in (2,3):
            f.cards('EENNN' if k==2 else 'EEENN',641,x=792,width=84)
    elif scene=='A05':
        f.heading('Move the roadblock to the corner', 'Same map, different closure')
        if k==1:
            f.grid(147,265,97,paths=lost([CORNER_PATH]),marks=[(CORNER,'')],engraved=True)
            f.notes([('5 north before turning',59,r),('Turning east early skips',43,None),
                     ('the upper-left corner.',43,None),('Going back adds blocks.',38,s)],(790,285))
        else:
            two_maps(f,dict(paths=lost([CORNER_PATH]),marks=[(CORNER,'')]),
                     dict(paths=lost([USUAL])+show(SAFE),marks=marks),
                     [('Corner','251 routes open','1 × 1 = 1 lost' if k==2 else '1 route lost'),
                      ('Interior','152 routes open','100 routes lost')],
                     None)
    elif scene=='A05b':
        f.heading('An intersection or one block?', 'Two kinds of closure')
        if k==1:
            f.street(410,492,True)
            f.street(1190,492,False)
            f.rule((800,224),(800,799))
            for x,title,caption,color in [(410,'Whole intersection','All turns closed',r),
                                          (1190,'One block east','You can still turn north',b)]:
                f.text((x,237),title,42,anchor='mt',bold=True)
                f.text((x,768),caption,44,color,True,'mt')
        elif k<5:
            point=EAST_END if k in (2,3) else NORTH_END
            affected=next(p for p in PATHS if (A,point) in zip(p,p[1:]))
            unaffected=next(p for p in PATHS if (A,(NORTH_END if point==EAST_END else EAST_END)) in zip(p,p[1:]))
            f.grid(145,270,94,paths=lost([affected])+show(unaffected),edges=[(A,point)],junctions=[(A,'')])
            data=[
                [('Close only the east block',50,r),('10 ways to reach the junction',42,None),
                 ('1 fixed step east',50,r)],
                [('4 × 3 ÷ 2 = 6 ways out',54,h),('10 × 6 = 60 routes lost',55,r),
                 ('= 192 routes open',62,b)],
                [('4 slots for the north step',50,h),('10 × 4 = 40 routes lost',55,r),
                 ('= 212 routes open',62,b)]]
            f.notes(data[k-2],(782,271))
            if k>=3:
                f.cards('EENN' if k==3 else 'EEEN',638,x=786,width=84)
        else:
            east=next(p for p in PATHS if (A,EAST_END) in zip(p,p[1:]))
            north=next(p for p in PATHS if (A,NORTH_END) in zip(p,p[1:]))
            two_maps(f,dict(paths=lost([east]),edges=[(A,EAST_END)]),
                     dict(paths=lost([north]),edges=[(A,NORTH_END)]),
                     [('Leave heading east','60 routes'),('Leave heading north','40 routes')],
                     '60 + 40 = 100 through the intersection, with no overlap')
    elif scene=='A06':
        f.heading('Two roadblocks can hit the same route', 'Counting the overlap')
        before=BOTH[:BOTH.index(B)+1]
        after=BOTH[BOTH.index(B):]
        routes=[
            [(before,b,False)],[(before,b,False)],[(after,h,False)],
            [(BOTH,g,True)],[(BOTH[:6],b,True),(BOTH[5:8],g,True),(after,h,True)],
            lost([BOTH])+show(SAFE)]
        f.grid(139,274,94,paths=routes[k-1],marks=[(B,'B')] if k<4 else [(A,'A'),(B,'B')])
        if k<4:
            ax,ay=139+2*94,274+2*94
            f.d.ellipse((ax-7,ay-7,ax+7,ay+7),fill=f.panel,outline=f.ink,width=3)
            f.text((ax+14,ay+13),'A',30,f.sub,True)
        data=[
            [('Count B on its own',57,None),('B is 3 east, 4 north.',48,r),('A is still open.',42,s)],
            [('Choose 3 east slots',56,b),('7 × 6 × 5 ÷ 6',67,None),('= 35 ways in',62,b)],
            [('3 slots for one north step',49,h),('35 × 3',75,None),('= 105 routes through B',55,r)],
            [('100 + 105 = 205',70,None),('205 includes repeats.',51,r),('This route uses A and B.',44,g)],
            [('Start to A: 10 ways',51,b),('A to B: 2 ways',51,g),('B to home: 3 ways',51,h),
             ('North–east or east–north at A.',35,s)],
            [('10 × 2 × 3 = 60 overlap',52,g),('205 − 60 = 145 blocked',49,r),
             ('= 252 − 145 = 107 open',58,b)]]
        f.notes(data[k-1],(786,269))
        if k==4:
            f.d.ellipse((910,547,1210,806),outline=r,width=5)
            f.d.ellipse((1135,547,1435,806),outline=g,width=5)
            f.text((1008,674),'A',52,r,True,'mm')
            f.text((1337,674),'B',52,g,True,'mm')
            f.text((1174,674),'×2',33,f.ink,True,'mm')
        if k==5:
            f.cards('NE',651,x=790,width=74)
            f.cards('EN',651,x=1030,width=74)
    elif scene=='A07':
        f.heading('Move the second roadblock', 'Same number of closures')
        if k<3:
            via_c = next(p for p in PATHS if C in p)
            f.grid(147,276,95,paths=lost([via_c])+show(SAFE),marks=[(A,'A'),(C,'C')],diagonal=k==2)
            data=[
                [('Move B to C',67,None),('10 ways in × 10 ways out',51,b),('= 100 through C',65,r)],
                [('Both on step 5',66,h),('One step, one intersection.',47,None),('0 routes through both',52,b)]]
            f.notes(data[k-1],(795,273))
        else:
            for x,pnt,name,amount,diag in [(210,B,'A + B',107,False),(1010,C,'A + C',52,True)]:
                f.grid(x,329,64,paths=show(SAFE),marks=[(A,'A'),(pnt,name[-1])],diagonal=diag)
                f.text((x+160,223),name,44,bold=True,anchor='mt')
                f.text((x+160,715),f'{amount} open',54,b,True,'mt')
                f.area_bar(x-30,782,252,amount,380)
            f.rule((800,230),(800,801))
            f.text((800,827),'252 − 100 − 100 = 52    |    55 fewer routes',39,None,False,'mt')
    elif scene=='A08':
        f.grid(619,242,72,paths=show(SAFE) if k==1 else (),marks=marks)
        if k==1:
            f.text((800,56),'Still 10 blocks',76,b,True,'mt')
            f.text((800,707),'One closure: pair the ways in and out.',45,None,True,'mt')
            f.text((800,796),'Two closures: check the overlap.',44,s,False,'mt')
        else:
            f.text((800,57),'Where would you put the second roadblock?',67,None,True,'mt')
            f.text((800,724),'Try to eliminate the most 10-block routes.',49,b,True,'mt')
    return f.im

def build():
    script=(PROJECT/'roteiro-en-us-v3.md').read_text()
    pattern=r'^### (A\w+) ([^\n]*)\n(.*?)(?=^### |\Z)'
    scenes=[(scene,title,len(re.findall(r'^\*\*Fala \d+:',body,re.M)))
            for scene,title,body in re.findall(pattern,script,re.M|re.S)]
    assert len(scenes)==9 and sum(n for _,_,n in scenes)==36
    files=[]
    overview=Image.new('RGB',(1280,9*215),'#f3eee5')
    index=ImageDraw.Draw(overview)
    for row,(scene,title,count) in enumerate(scenes):
        index.text((20,row*215+8),f'{scene}  ·  {title}',font=font(24,True),fill='#231f1b')
        for i in range(1,count+1):
            path=OUT / f'{scene}_{i:02}.png'
            im=frame(scene,i)
            im.save(path,compress_level=2)
            files.append(path)
            index_pos=(20+(i-1)*208,row*215+47)
            overview.paste(im.resize((192,108),Image.Resampling.LANCZOS),index_pos)
            index.text((index_pos[0],row*215+165),f'Fala {i}',font=font(19),fill='#231f1b')
    overview.crop((0,0,1280,9*215-12)).save(OUTPUT/'quadros-visao-geral.jpg',quality=93)
    pages=[]
    for path in files:
        with Image.open(path) as im:
            page=Image.new('RGB',(1600,965),'#eeebe3')
            page.paste(im,(0,0))
            ImageDraw.Draw(page).text((38,920),path.stem.replace('_','  ·  fala '),
                                       font=font(27,True),fill='#231f1b')
            pages.append(page)
    pages[0].save(OUTPUT/'quadros-para-aprovacao.pdf',save_all=True,append_images=pages[1:],
                  quality=89,title='Vorttum | Quadros do cruzamento')
    with zipfile.ZipFile(OUTPUT/'quadros-png.zip','w',zipfile.ZIP_DEFLATED) as zip_file:
        for path in files:
            zip_file.write(path,path.name)
    print(f'{len(files)} quadros, {len(scenes)} cenas.')

if __name__=='__main__':
    build()
