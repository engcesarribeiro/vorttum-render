import argparse
import json
import math
import runpy
import subprocess
from zipfile import ZipFile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PROJECT = HERE
FFMPEG = "ffmpeg"
CADENCE = runpy.run_path(str(PROJECT/'gerar-quadros-cadencia.py'))
BASE = CADENCE['BASE']
FPS = 60
W,H = 1920,1080
SCALE = W/1600
PARTS = 20
def smooth(p):
    p=max(0,min(1,p))
    return p*p*(3-2*p)

def pt(xy):
    return tuple(round(x*SCALE) for x in xy)

def segments(parts,pct):
    # Return the coordinates reached by tracing the polyline at constant speed.
    lengths=[math.dist(a,b) for a,b in zip(parts,parts[1:])]
    left=sum(lengths)*pct
    points=[parts[0]]
    for a,b,length in zip(parts,parts[1:],lengths):
        if left < length:
            p=left/length
            points.append((a[0]+(b[0]-a[0])*p,a[1]+(b[1]-a[1])*p))
            break
        points.append(b)
        left-=length
    return points

def map_routes(key):
    a,b=BASE['A'],BASE['B']
    index_a,index_b=BASE['BOTH'].index(a),BASE['BOTH'].index(b)
    both=BASE['BOTH']
    return {
     'usual':[BASE['USUAL']], 'edge':[BASE['EDGE']], 'many':[BASE['EDGE'],BASE['SAFE'],BASE['SWAP']],
     'swap':[BASE['SWAP']], 'split_a':[BASE['USUAL'][:6],BASE['USUAL'][5:]],
     'closed_a':[BASE['USUAL']], 'corner':[BASE['CORNER_PATH']],
     'locate_b':[both[index_a:index_b+1]],'before_b':[both[:index_b+1]],
     'green':[both],'parts':[both[:index_a+1],both[index_a:index_b+1],both[index_b:]],
     'move_c':[next(p for p in BASE['PATHS'] if BASE['C'] in p)],'safe':[BASE['SAFE']],
    }.get(key,[])

def grid_points(path,x,y,step):
    return [pt((x+i*step,y+(5-j)*step)) for i,j in path]

class Motion:
    def __init__(self,row):
        with ZipFile(PROJECT/'quadros.zip') as frames, frames.open(row['imagem']) as source, Image.open(source) as im:
            self.image=im.convert('RGB').resize((W,H),Image.Resampling.LANCZOS)
        self.show_difference=bool(row.get('show_difference'))
        if row.get('comparison'):
            f=BASE['Frame']('charcoal')
            title='One corner changes 55 routes' if self.show_difference else 'Compare the routes still open'
            f.text((800,104),title,73,bold=True,anchor='mt')
            for i,(name,number) in enumerate((('A + B',107),('A + C',52))):
                y=345+210*i
                f.text((217,y-7),name,63,bold=True)
                f.box((522,y,1232,y+53),fill=f.red)
                f.box((522,y,522+round(710*number/252),y+53),fill=f.blue)
                f.text((1272,y-4),str(number),68,f.blue,True)
            f.text((800,791),'Same 10 blocks to get home',45,f.sub,anchor='mt')
            self.image=f.im.resize((W,H),Image.Resampling.LANCZOS)
        if row.get('regenerate_art'):
            self.image=CADENCE['intermediate'](*row['ilustracao']).resize((W,H),Image.Resampling.LANCZOS)
        self.back=self.image.copy()
        self.reveals=[]
        self.point=None
        cue=row.get('point_cue_frame')
        self.point_start=(cue-row['start_frame'])/FPS if cue is not None else None
        self.swap=None
        self.swap_start=(row['swap_cue_frame']-row['start_frame'])/FPS if 'swap_cue_frame' in row else .22
        self.card_focus_frame=row.get('card_focus_frame')
        if self.card_focus_frame is not None:
            self.card_focus_frame-=row['start_frame']
        self.comparison=bool(row.get('comparison'))
        spec=row['ilustracao']
        scene,number=row['cena'],row['fala']
        if spec:
            kind,style,title,value=spec
            if kind=='map':
                routes=map_routes(value)
                if routes:
                    background=BASE['Frame'](style)
                    CADENCE['map_graphic'](background,title,value,draw_paths=False)
                    self.back=background.im.resize((W,H),Image.Resampling.LANCZOS)
                    for path in routes:
                        self.reveals.append(('line',grid_points(path,550,222,100)))
                if value in ('locate_a','closed_a','fixed','safe','split_a'):
                    self.point=pt((750,422))
                elif value in ('before_b','locate_b','green','parts'):
                    self.point=pt((850,322))
                elif value in ('diagonal','move_c'):
                    self.point=pt((850,522))
            elif kind=='steps':
                width=127 if len(value)>6 else 145
                start=(1600-len(value)*(width+11)+11)//2
                for i in range(len(value)):
                    x=start+i*(width+11)
                    self.reveals.append(('card',(pt((x-2,286)),pt((x+width+8,571)))))
                if row['quadro'] in ('A03-02a','A03-04a'):
                    pair=(4,5) if row['quadro']=='A03-02a' else (0,1)
                    a,bx=[self.reveals[idx][1] for idx in pair]
                    self.swap=(a,bx,row['quadro']=='A03-04a')
                    self.reveals=[]
            elif kind=='junction':
                self.point=pt((800,487)) if value=='full' else pt((800,386) if value=='north' else (899,487))
            elif kind=='distance':
                for x in (505,1090):
                    self.reveals.append(('block',(pt((x-153,247)),pt((x+153,555)))))
            elif kind=='sets':
                self.point=pt((800,524))
            elif kind=='branches':
                self.point=pt((800,430))
        elif scene=='A01' and number==1:
            self.reveals=[('line',grid_points(BASE['SAFE'],162,191,112))]
            self.back=BASE['frame']('A01',1,opening_detour=False).resize((W,H),Image.Resampling.LANCZOS)
            self.point=pt((386,415))
        elif scene=='A07' and number==3 and not row.get('comparison'):
            self.point=pt((1170,730))
        elif scene=='A08':
            self.point=pt((763,386))
        if self.point_start is not None and row['quadro']=='A05b-02a':
            self.point=pt((800,338))
        if self.reveals and self.reveals[0][0] in ('card','block'):
            d=ImageDraw.Draw(self.back)
            for _,(a,b) in self.reveals:
                col=self.image.getpixel((a[0]-3,max(0,a[1]-3)))
                d.rectangle((*a,*b),fill=col)

    def render(self,n,count):
        sec=n/FPS
        blend=smooth(sec/1.28)
        if self.swap:
            part_a,part_b,final_art=self.swap
            p=smooth((sec-self.swap_start)/1.03)
            dx=part_b[0][0]-part_a[0][0]
            shift_a=p if not final_art else 1-p
            shift_b=p if not final_art else 1-p
            lift=math.sin(math.pi*p)*116
            image=self.image.copy()
            draw=ImageDraw.Draw(image)
            for (x1,y1),(x2,y2) in (part_a,part_b):
                draw.rectangle((x1,y1,x2,y2),fill=self.image.getpixel((x1-2,y1-3)))
            for ((x1,y1),(x2,y2)),shift,lift_y in (
                (part_a,dx*shift_a,-lift),(part_b,-dx*shift_b,lift)):
                crop=self.image.crop((x1,y1,x2+1,y2+1))
                image.paste(crop,(round(x1+shift),round(y1+lift_y)))
            return image
        if self.reveals and blend<1:
            mask=Image.new('L',(W,H))
            d=ImageDraw.Draw(mask)
            for i,(kind,shape) in enumerate(self.reveals):
                if kind=='line':
                    path=segments(shape,blend)
                    d.line(path,fill=255,width=30,joint='curve')
                else:
                    (a,b)=shape
                    q=smooth((sec-i*.065)/.44)
                    x1,y1=a
                    x2,y2=b
                    if q:
                        d.rectangle((x1,y2-round((y2-y1)*q),x2,y2),fill=255)
            image=Image.composite(self.image,self.back,mask)
        else:
            image=self.image
        if self.card_focus_frame is not None and n>=self.card_focus_frame:
            image=image.copy()
            draw=ImageDraw.Draw(image)
            for _, (a,b) in self.reveals[:3]:
                draw.rounded_rectangle((*a,*b),radius=14,outline='#102e55',width=8)
        if self.comparison and not self.show_difference:
            p=smooth(sec/.85)
            if p<1:
                image=image.copy()
                d=ImageDraw.Draw(image)
                for y in (345,555):
                    (x1,y1),(x2,y2)=pt((522,y)),pt((1232,y+53))
                    d.rectangle((x1+round((x2-x1)*p),y1,x2,y2),fill='#1c1d22')
        if self.point and count>=FPS*110/30:
            start=self.point_start if self.point_start is not None else min(3.5,count/FPS*.54)
            elapsed=sec-start
            if 0<elapsed<.8:
                image=image.copy()
                x,y=self.point
                radius=20+round(50*smooth(elapsed/.8))
                opacity=math.sin(math.pi*elapsed/.8)*.68
                mark=Image.new('RGBA',(W,H))
                ImageDraw.Draw(mark).ellipse((x-radius,y-radius,x+radius,y+radius),
                    outline=(192,121,53,round(255*opacity)),width=6)
                image.paste(mark,(0,0),mark)
        # Slow, shallow push on static diagrams, with safe type margins.
        if not self.reveals and not self.point:
            p=smooth(sec/max(.1,count/FPS))
            margin=10*p
            if margin:
                image=image.transform((W,H),Image.Transform.EXTENT,
                    (margin,margin*.5625,W-margin,H-margin*.5625),Image.Resampling.BILINEAR)
        return image

def load_parts():
    rows = json.loads((HERE / "montagem.json").read_text())
    assert len(rows) >= PARTS and rows[0]["start_frame"] == 0
    assert all(0 < row["end_frame"] - row["start_frame"] <= 10 * FPS for row in rows)
    assert all(left["end_frame"] == right["start_frame"] for left, right in zip(rows, rows[1:]))
    total = rows[-1]["end_frame"]
    boundaries = [0]
    for index in range(1, PARTS):
        first = boundaries[-1] + 1
        last = len(rows) - (PARTS - index)
        boundaries.append(min(range(first, last + 1),
                              key=lambda n: abs(rows[n]["start_frame"] - total * index / PARTS)))
    boundaries.append(len(rows))
    return [rows[start:end] for start, end in zip(boundaries, boundaries[1:])]


def encode(rows, output):
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "pipe:0",
           "-an", "-c:v", "libx264", "-threads", "3", "-preset", "veryfast",
           "-crf", "17", "-pix_fmt", "yuv420p", "-g", str(3 * FPS),
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-vf", "scale=out_color_matrix=bt709", str(output)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
        for row in rows:
            motion = Motion(row)
            count = row["end_frame"] - row["start_frame"]
            marker = None
            if row["quadro"] in {"A04-01a", "A04-01b"}:
                with Image.open(HERE / "marcador-cruzamento.png") as overlay:
                    bounds = overlay.getbbox()
                    factor = W / overlay.width
                    position = tuple(round(value * factor) for value in bounds[:2])
                    cropped = overlay.crop(bounds)
                    marker = cropped.resize(
                        tuple(round(value * factor) for value in cropped.size),
                        Image.Resampling.LANCZOS,
                    )
            cached_image, pixels = None, b""
            for index in range(count):
                image = motion.render(index, count)
                if image is not cached_image:
                    if marker:
                        marked = image.copy()
                        marked.paste(marker, position, marker)
                        pixels = marked.tobytes()
                    else:
                        pixels = image.tobytes()
                    cached_image = image
                process.stdin.write(pixels)
            print(row["quadro"], count, flush=True)
        process.stdin.close()
        if process.wait():
            raise RuntimeError("ffmpeg did not finish encoding this part")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("part", type=int, choices=range(PARTS))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    encode(load_parts()[args.part], args.output)


if __name__ == "__main__":
    main()
