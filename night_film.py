"""The Moon Game. Render an illustrated 1080p film from the voice edit."""
from functools import lru_cache
from math import pi, cos, sin
from pathlib import Path
import json
import random
import subprocess
import sys
import time

import av
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from lantern_art import BLUE, CREAM, GOLD, INK, RED, bag, disc, mira, path, puck, put, star
from night_audio import FPS, OUT, TICK, RATE

SIZE=1920,1080
FF=get_ffmpeg_exe()
FELT='#10504c'
LIGHT='#91c3ab'
MILK='#ffefc9'


def ease(p):
    p=max(0,min(1,p))
    return p*p*(3-2*p)


def lerp(a,b,p):
    return a+(b-a)*p


@lru_cache(96)
def font(size,face):
    name,alt={'title':('georgiab','DejaVuSerif-Bold'), 'ink':('georgiai','DejaVuSerif-Italic'),
              'type':('segoeuib','DejaVuSans-Bold')}[face]
    try:
        return ImageFont.truetype(f'C:/Windows/Fonts/{name}.ttf',size)
    except OSError:
        return ImageFont.truetype(alt+'.ttf',size)


def word(im,x,y,label,size=64,c=MILK,face='title',limit=1690):
    d=ImageDraw.Draw(im)
    f=font(size,face)
    if f.getlength(label)>limit:
        f=font(int(size*limit/f.getlength(label)),face)
    d.text((x,y),label,font=f,anchor='mm',fill=c)


def wood(d,top):
    d.rectangle((0,top,1920,1080),'#a45e3c')
    d.rectangle((0,top,1920,top+15),'#f0ae62')
    for j in range(3):
        y=top+38+j*81
        d.line((0,y,1920,y),'#76432f',4)
        d.line((0,y+5,1920,y+5),'#c7824b',3)
    rng=random.Random(8)
    for _ in range(58):
        x,y=rng.uniform(-180,1920),rng.uniform(top+20,1080)
        d.ellipse((x,y,x+rng.randrange(70,270),y+4),'#89472f')


@lru_cache(None)
def market():
    im=Image.new('RGB',SIZE,'#102332');d=ImageDraw.Draw(im)
    rng=random.Random(5)
    for y in range(880):
        s=y/880
        d.line((0,y,1920,y),(int(23+34*s),int(37+44*s),int(64+37*s)))
    for _ in range(140):
        x,y=rng.randrange(1920),rng.randrange(640)
        disc(d,x,y,rng.choice([1,2,3]),'#c6b892')
    disc(d,1490,286,117,'#ffdf94'); disc(d,1536,249,108,'#233652')
    for i in range(14):
        x=i*150-30
        y=rng.randrange(480,690)
        d.rectangle((x,y,x+162,900),'#122f39')
        d.polygon([(x-10,y),(x+80,y-rng.randrange(30,130)),(x+170,y)],'#122f39')
        for j in range(2):
            for k in range(3):
                left,top=x+24+k*46,y+41+j*84
                d.rounded_rectangle((left,top,left+18,top+34),6,rng.choice(['#25505a','#df9954','#ffd58f']))
    im=im.filter(ImageFilter.GaussianBlur(4))
    d=ImageDraw.Draw(im)
    for x in (38,1805):
        d.rectangle((x,0,x+72,920),'#502c29');d.rectangle((x+10,0,x+21,910),'#915337')
    for i in range(16):
        x=i*120
        color=('#10443e','#236056')[i%2]
        d.rectangle((x,0,x+120,63),color)
        d.pieslice((x,0,x+120,120),0,180,color)
        d.arc((x+9,9,x+111,111),0,180,'#be9453',3)
    path(im,'M 0 58 Q 850 400 1920 58',None,'#131f29',7)
    for i in range(16):
        p=(i+.5)/16
        x=1700*p*(1-p)+1920*p*p;y=58+684*p*(1-p)
        d.line((x,y,x,y+14),INK,5);disc(d,x,y+19,10,GOLD)
        disc(d,x,y+19,6,'#fff8c4')
    wood(d,855)
    return im


@lru_cache(None)
def table():
    im=Image.new('RGB',SIZE); d=ImageDraw.Draw(im)
    wood(d,-15)
    d.rounded_rectangle((40,31,1888,1069),125,'#472820')
    d.rounded_rectangle((37,16,1883,1049),125,FELT)
    for n,col in [(60,'#ae965d'),(70,'#397264')]:
        d.rounded_rectangle((n,n-18,1920-n,1080-n),96,outline=col,width=3)
    rng=random.Random(92)
    for _ in range(13000):
        x,y=rng.randrange(85,1835),rng.randrange(70,990)
        d.line((x,y,x+2,y+1),rng.choice(['#175852','#134941']),1)
    for x in (142,1778):
        for y in (126,930):
            star(d,x,y,23,'#bb9b60')
            for offset in (-34,34):disc(d,x+offset,y,3,'#bb9b60')
    return im


def lights(im,t):
    for i in range(11):
        x=135+i*164+int(18*sin(t*.6+i))
        y=281+int(178*(1+sin(i*17+t*.56)))
        star(ImageDraw.Draw(im),x,y,4+5*(1+sin(i+2*t)),GOLD)


def award(im,x,y,t,r):
    d=ImageDraw.Draw(im)
    y+=sin(t*3)*9
    star(d,x,y+13,r,'#ad5b2a',5);star(d,x,y,r,GOLD,5)
    star(d,x,y,r*.76,'#e79636',5);star(d,x,y,r*.62,'#ffe19a',5)
    star(d,x-r*.6,y-r*.52,22+11*sin(t*6),CREAM)


def front(s,k,p,t,vol):
    im=market().copy();lights(im,t)
    d=ImageDraw.Draw(im)
    if s=='hook':
        for i,x in enumerate((632,1288)):
            q=ease(p*3.8-.55*i)
            puck(im,x,lerp(1070,572,q)-sin(pi*q)*112,223,bool(i))
        word(im,960,302,'Which one?',91)
        return im
    if s in ('protest','second'):
        mira(im,66,70,943,t,0,'listen',1)
        d.rounded_rectangle((960,322,1700,667),115,CREAM)
        d.polygon([(1550,614),(1745,766),(1652,550)],CREAM)
        question = ('Always go','second?') if s=='second' else (('But there are','still four!') if k<20 else ('Is blue','due?'))
        word(im,1322,435,question[0],66,INK)
        word(im,1322,554,question[1],92,BLUE,'ink')
    else:
        pose='think' if k in (2,16,27) else 'point' if s in ('offer','prize') or k==44 else 'explain'
        h=round(950+40*ease(p)) if s=='host' else 880
        mira(im,115 if s!='host' else 340,926-h+int(8*sin(t)),h,t,vol,pose,1 if p>.31 and p<.69 and s!='host' else 0)
        if s=='offer':
            award(im,1460,468,t,191)
            puck(im,1270,713+13*sin(3*t),116,True)
        if s=='end':
            word(im,1360,423,'The Moon',108,GOLD)
            word(im,1360,568,'Game',132)
            word(im,1360,736,'A  V I S U A L G E M M A   L E S S O N',26,CREAM,'type')
        if s=='prize':
            word(im,1374,524,'4/7  >  1/2',103,GOLD)
        if s=='host':
            if k==3: word(im,1492,488,'Mira',76,CREAM,'ink')
    d.rectangle((0,856,1920,1080),'#854931');wood(d,856)
    if s=='host': put(im,bag(439),1315,585)
    if s=='end':
        puck(im,1230,894,111);puck(im,1492,894,111,True)
    return im


def ring(d,x,y,r,color=GOLD):
    d.ellipse((x-r,y-r,x+r,y+r),outline=color,width=5)


def pairs(s,k,p,t):
    im=table().copy(); d=ImageDraw.Draw(im)
    spread=s=='spill'
    gone=s in ('park','pair7','match','extra','blueOut')
    removing_blue=s in ('blueLift','blueOut')
    q=1 if gone else 0
    if s in ('lift','blueLift'):q=ease((p-.21)/.42)
    if s=='return':q=1-ease((p-.24)/.47)
    if spread:
        put(im,bag(422),-5,321)
    if q>0:
        d.line((1498,245,1498,808),'#7aaa91',3)
        word(im,1650,315,'OUT',34,LIGHT,'type')
        ring(d,1650,519,129,'#709780')
    for j in range(4):
        x=534+276*j
        if s=='match' or s=='extra':
            if j<3 and (s=='extra' or p>j*.325+.025):
                d.rounded_rectangle((x-125,245,x+125,786),108,outline='#93d1b3',width=5)
        for b in (0,1):
            y=371+283*b
            u,v=x,y
            if spread:
                z=ease((t-22.8-.65-.18*(j+4*b))/.78)
                if not z:continue
                u=lerp(237,x,z);v=lerp(370,y,z)-166*sin(z*pi)
            if j==3 and b==int(removing_blue):
                u=lerp(x,1650,q);v=lerp(y,519,q)-185*sin(q*pi)
                if q==1:
                    ring(d,x,y,98,'#44766a')
            if s=='extra' and k>=14 and b and j==3:
                ring(d,x,y,121+sin(t*4)*6)
            puck(im,u,v,105,b)
    if spread: word(im,950,156,'Eight chances',76)
    elif s=='even':
        word(im,960,150,'What changed?' if k==29 else 'An even game',74)
        if k!=29: word(im,960,891,'4 out of 8   =   ½',78,GOLD)
    elif s=='park':
        word(im,926,149,'One sun stays out',67)
        word(im,960,888,'Better, worse, or the same?',56,GOLD,'ink')
    elif s=='extra' and k==13:word(im,960,151,'Who’s left?',78)
    elif s=='extra':
        word(im,884,141,'One moon left over',68)
        word(im,904,878,'More than half',65,GOLD,'ink')
    elif s=='blueOut':
        word(im,916,151,'This time, a moon came out',63)
        word(im,934,896,'3 blue   /   7 left',70,GOLD)
    elif s=='blueLift': word(im,920,151,'Your turn: blue again?',74)
    elif s=='return':word(im,930,151,'Put the sun back',67)
    elif s in ('pairs','pair7','match'):word(im,927,151,'Pair them up',67)
    else: word(im,941,151,'My first pick',72)
    return im


def doors(s,p,t):
    im=table().copy(); d=ImageDraw.Draw(im)
    word(im,885,182,'Seven possible futures',80)
    for j in range(7):
        x=265+201*j
        blue=j%2==0
        iswin=s in ('doorsWin','unavailable','fraction') and blue
        if s!='line':
            z=ease(p*4-.22*j) if s=='doors' else 1
            top=495-177*z
            d.rounded_rectangle((x-90,top,x+90,700),85,INK,outline=GOLD if iswin else '#739e8a',width=5)
            d.rectangle((x-87,560,x+87,699),INK)
            d.line((x-91,699,x+91,699),GOLD if iswin else '#739e8a',5)
            if z>.6:word(im,x,395,str(j+1),39,CREAM,'ink')
        q=ease((p-.025*j)*1.85) if s=='line' else 1
        puck(im,lerp(534+276*(j//2),x,q),lerp(654 if blue else 371,537,q)-sin(q*pi)*85-(16*sin(t*3+j) if iswin else 0),lerp(105,72,q),blue)
        if iswin:star(d,x,644,17)
    if s not in ('line',):
        d.line((1594,330,1594,711),LIGHT,3);puck(im,1710,537,73);word(im,1710,690,'OUT',28,LIGHT,'type')
    message={'doors':'How many win?', 'line':'One piece per door','doorsWin':'4 winning doors',
             'unavailable':'The first pick stays outside','fraction':'4 winning picks  /  7 possible picks'}[s]
    if s=='fraction':message='4 / 7' if p>.63 else '7 possible picks'
    word(im,935,848,message,94 if message=='4 / 7' else 62,GOLD)
    return im


def measures(s,k,p,t):
    im=table().copy();d=ImageDraw.Draw(im)
    if s=='memory':
        word(im,960,157,'Is blue due?',80)
        for blue,y in ((False,365),(True,660)):
            q=ease((p-.27-.12*blue)/.27)
            word(im,336,y,'Blue first' if blue else 'Red first',49,CREAM,'ink')
            picked=3 if blue else 4
            for j in range(8):
                x=575+127*j
                if j==picked:
                    ring(d,x,y,49,LIGHT)
                    puck(im,x,y-117*(1-q),52,blue)
                else:
                    puck(im,x,y,52,j<4)
            if q==1:word(im,1660,y,'4/8',67,GOLD)
        word(im,960,883,'Put it back. Same chance of blue.' if p>.66 else 'Return the first pick',58,GOLD,'ink')
    elif s in ('stretch','stretchEnd','complement'):
        z=ease((p-.31)*2.1) if s=='stretch' else 1
        w=lerp(176,1408/7,z)
        word(im,960,175,'One sun out. Seven left.' if s=='complement' else 'Same four moons',90)
        if s=='stretch' and 0<z<1:
            puck(im,1488+222*z,515-225*z,64)
        for j in range(8):
            x=256+j*w
            if j==7 and z>.001:
                continue
            d.rounded_rectangle((x+2,382,x+w-3,640),18,'#213b54' if j<4 else '#713731')
            puck(im,x+w/2,510,68,j<4)
        if s=='complement':
            for i in range(4):
                if p>.17+.092*i:
                    star(d,256+(i+.5)*w,325,32,GOLD,5)
            word(im,960,818,'4 blue out of 7  =  4/7',85,GOLD)
        else:
            d.line((960,295,960,377),CREAM,3);d.line((960,647,960,700),CREAM,3);word(im,960,270,'½',52)
            if z>.999:word(im,960,818,'4/7  ≈  57.1%',85,GOLD)
            elif z==0:word(im,960,818,'4/8  =  50%',85,GOLD)
    elif s=='coin':
        word(im,960,161,'A coin has no memory',77)
        q=abs(cos(p*pi*6));w=max(14,round(224*q))
        d.ellipse((960-w,318,960+w,766),'#be7934',outline=GOLD,width=12)
        d.ellipse((960-w,299,960+w,747),GOLD,outline=CREAM,width=8)
        if q>.24:word(im,960,521,'H' if cos(p*pi*6)>0 else 'T',200,INK,limit=1.35*w)
        word(im,960,878,'Fair, independent flips: ½',62,CREAM,'ink')
    elif s in ('secret','reveal'):
        lift=ease((p-.28)*3) if s=='reveal' else 0
        word(im,960,167,'Now you know: red is out' if lift>.65 else 'What if I hide the first pick?',72)
        put(im,bag(560),241,323)
        shift=round(105*(1-ease(p*2.6))) if s=='secret' else 0
        cup=Image.new('RGBA',SIZE)
        glass=ImageDraw.Draw(cup)
        d.ellipse((989,729,1574,809),INK)
        path(cup,'M 1050 756 L 1108 366 Q 1295 332 1452 366 L 1520 756 Q 1290 815 1050 756 Z','#a75538',GOLD,8)
        glass.ellipse((1106,327,1456,405),'#ce8257',outline=GOLD,width=6)
        word(cup,1280,576,'?',169,CREAM,'ink')
        if lift:
            puck(im,1281,642,123)
        put(im,cup,round(910*lift),-shift-round(177*sin(pi*lift)))
        word(im,960,912,'4 blue out of 7 left' if lift>.65 else 'One out. Color unknown.',56,LIGHT,'type')
    else:
        choice={'split':('Same first pick. Different rules.',[('Keep red out',4,7),('Put red back',4,8)]),
                'compare':('Which game would you play?',[('Red out',4,7),('Blue out',3,7),('Put it back',4,8)]),
                'branches':('Two equally likely stories',[('Red first',4,7),('Blue first',3,7)]),
                'average':('Before you see my pick',[('Red first',4,7),('Blue first',3,7)])}
        title,rows=choice[s];word(im,960,155,title,74)
        for i,(name,hits,n) in enumerate(rows):
            y=325+i*(215 if len(rows)==3 else 284)
            z=ease((p-.04-i*.31)*5) if k in (31,38,41) else 1
            if z==0:continue
            word(im,355,y,name,47,CREAM,'ink')
            for j in range(n):
                puck(im,655+121*j,y+15*(1-ease((p*6-i-j*.08))),max(1,51*z),j<hits)
            if z>.82:word(im,1670,y,f'{hits}/{n}',65,GOLD)
        if s=='average':word(im,960,862,'(4 + 3) / 14  =  ½',73,GOLD)
        elif s!='compare':word(im,960,870,'Chance of blue',57,LIGHT,'type')
    return im


def frame(k,part,j):
    t=(part['start']+j)/FPS
    p=min(1,j/part['voice'])
    s=part['shot']
    if s in ('hook','offer','host','protest','second','end','prize'):
        im=front(s,k,p,t,part['mouth'][j] if part['speaker']=='Mira' else 0)
    elif s in ('line','doors','doorsWin','unavailable','fraction'):
        im=doors(s,p,t)
    elif s in ('memory','stretch','stretchEnd','complement','split','coin','compare','secret','reveal','branches','average'):
        im=measures(s,k,p,t)
    else:
        im=pairs(s,k,p,t)
    # Keep the table alive between spoken beats with a slow, restrained camera push.
    if s not in ('host','offer','end','protest','second','prize','hook'):
        depth=round(23*(1+sin(.49*t)))
        if depth:
            im=im.resize(SIZE, Image.Resampling.BILINEAR,box=(depth,depth*9/16,1920-depth,1080-depth*9/16))
    if part['pause']>=1.5 and j>part['voice'] and s!='end':
        v=(j-part['voice'])/(part['frames']-part['voice'])
        d=ImageDraw.Draw(im)
        for i in range(3):disc(d,916+i*44,966,9,GOLD if v*3<=i+1 else INK)
    if s=='end' and j>part['frames']-22:
        im=Image.blend(im,Image.new('RGB',SIZE,INK),ease((j-part['frames']+22)/21))
    return im


def gallery(parts):
    poster=Image.new('RGB',(6*352,8*198))
    for i,part in enumerate(parts):
        image=frame(i,part,round(.78*part['voice']))
        poster.paste(image.resize((352,198),Image.Resampling.LANCZOS),(352*(i%6),198*(i//6)))
    poster.save(OUT/'gallery.jpg',quality=95)


def render(parts):
    start=time.monotonic()
    tmp=OUT/'picture.mp4'
    command=[FF,'-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080',
             '-r',str(FPS),'-i','pipe:0','-vcodec','libx264','-preset','veryfast','-crf','17',
             '-pix_fmt','yuv420p','-threads','4',str(tmp)]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as proc:
        for i,part in enumerate(parts):
            for j in range(part['frames']):
                proc.stdin.write(frame(i,part,j).tobytes())
    if proc.returncode:raise RuntimeError('encoding failed')
    print('Rendered in',round(time.monotonic()-start),'seconds')
    mux(parts)


def mux(parts):
    tmp=OUT/'picture.mp4'
    chapters=OUT/'chapters.txt'
    starts=[(p['chapter'],p['start']) for i,p in enumerate(parts) if not i or p['chapter']!=parts[i-1]['chapter']]
    total=sum(p['frames'] for p in parts)
    chapters.write_text(';FFMETADATA1\n'+''.join(f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(a*1000/FPS)}\nEND={round(b*1000/FPS)}\ntitle={name}\n'
            for (name,a),(_,b) in zip(starts,starts[1:]+[('',total)])),encoding='utf8')
    movie=OUT/'moon-game.mp4'
    # Write chapters on a separate stream-copy pass: some muxers otherwise
    # inherit the audio filter's internal time base for the chapter track.
    intermediate=OUT/'sound.mp4'
    subprocess.run([FF,'-loglevel','error','-y','-i',str(tmp),'-i',str(OUT/'mix.wav'),'-i',str(OUT/'night.srt'),
                    '-map','0:v','-map','1:a','-map','2:s',
                    '-c:v','copy','-video_track_timescale','24000','-c:a','aac','-b:a','160k','-ar','48000',
                    '-af','highpass=f=60,volume=3dB,alimiter=limit=0.68:attack=6:release=90:level=false:latency=true',
                    '-c:s','mov_text','-metadata:s:s:0','language=eng',
                    str(intermediate)],check=True)
    subprocess.run([FF,'-loglevel','error','-y','-i',str(intermediate),'-i',str(chapters),
                    '-map','0','-map_chapters','1','-c','copy','-metadata','title=The Moon Game | VisualGemma',
                    '-movflags','+faststart',str(movie)],check=True)
    print('Frames',total,'MB',round(movie.stat().st_size/1e6,2))


if __name__=='__main__':
    parts=json.loads((OUT/'edit.json').read_bytes())
    gallery(parts)
    if '--render' in sys.argv:render(parts)
    elif '--mux' in sys.argv:mux(parts)
