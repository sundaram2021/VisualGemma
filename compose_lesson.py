"""Offline Kokoro narration, scene-level cached video and sample-accurate assembly."""
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import textwrap
import time

import av
from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np
from PIL import Image, ImageDraw
import soundfile as sf

from binary_script import scenes
from binary_visual import frame, _text

FPS, RATE = 20, 24000
TICK = RATE // FPS
ROOT = Path('build')
CACHE = ROOT/'lesson-cache'
FF = get_ffmpeg_exe()
VOICE, SPEED = 'af_heart', .92
MODELS = {'kokoro-v1.0.int8.onnx':'6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb',
          'voices-v1.0.bin':'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}


def identity(*args):
    return hashlib.sha256(json.dumps(args,sort_keys=True).encode()).hexdigest()


def timestamp(sample):
    seconds,ms = divmod(round(1000*sample/RATE),1000)
    return f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02},{ms:03}'


def speech(sentences):
    synth = None
    for sentence in sentences:
        path = CACHE/(identity(sentence,VOICE,SPEED,MODELS)+'.wav')
        if not path.exists():
            if synth is None:
                from kokoro_onnx import Kokoro
                for name, expected in MODELS.items():
                    if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                        raise ValueError('unexpected model file: '+name)
                synth = Kokoro(*(str(ROOT/k) for k in MODELS))
            audio,rate=synth.create(sentence,voice=VOICE,speed=SPEED,lang='en-us')
            if rate!=RATE or not np.isfinite(audio).all():
                raise ValueError('bad synthesis')
            sf.write(path,audio,RATE,subtype='FLOAT')
        audio,rate = sf.read(path,dtype='float32')
        if rate!=RATE or len(audio)<RATE*.35 or np.max(abs(audio))<.02:
            raise ValueError('empty speech: '+sentence)
        yield audio


def timeline(script):
    lines = [re.split(r'(?<=[.!?])\s+',s['speech']) for s in script]
    clips = speech(sentence for group in lines for sentence in group)
    segments, track, cues = [], [], []
    clock=0
    for scene,group in zip(script,lines):
        start=clock
        marks=[]
        pause=7200
        for text in group:
            audio=next(clips)
            track.extend([np.zeros(pause,dtype='float32'),audio])
            clock+=pause
            marks.append((clock-start,clock-start+len(audio),text))
            cues.append(f'{len(cues)+1}\n{timestamp(clock)} --> {timestamp(clock+len(audio))}\n{text}\n\n')
            clock+=len(audio)
            pause=4200
        hold=RATE*3 if scene['headline'].startswith('Quiz:') else RATE//2
        pad=hold+(-(clock+hold))%TICK
        track.append(np.zeros(pad,dtype='float32'))
        clock+=pad
        segments.append(dict(scene=scene,start=start//TICK,frames=(clock-start)//TICK,marks=marks))
    samples=np.concatenate(track)
    if len(samples)!=clock or not 300*RATE<=clock<=600*RATE:
        raise ValueError(f'Unexpected video length: {clock/RATE} seconds')
    sf.write(CACHE/'track.wav',samples*(.89/np.max(abs(samples))),RATE)
    (ROOT/'binary.srt').write_text(''.join(cues),encoding='utf8')
    (ROOT/'binary-timeline.json').write_text(json.dumps(segments,indent=2),encoding='utf8')
    print(f'{len(segments)} scenes, {len(cues)} cues, {clock/RATE:.2f} seconds',flush=True)
    return segments


def segment(index,total,part,version,renderer=frame):
    scene,frames,marks=part['scene'],part['frames'],part['marks']
    key=identity(version,index,total,FPS,scene,frames,marks)
    dest=CACHE/(key+'.mp4')
    if dest.exists():
        return dest,True
    tmp=dest.with_suffix('.partial.mp4')
    cmd=[FF,'-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1280x720',
         '-framerate',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
         '-crf','18','-threads','3',str(tmp)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for j in range(frames):
            sample=j*TICK
            p=min(1,sample/marks[-1][1])
            if index==total-1:
                p=min(1,p*3)
            image=renderer(scene,p,index,total)
            draw=ImageDraw.Draw(image)
            for begin,end,text in marks:
                if begin<=sample<end:
                    lines=textwrap.wrap(text,width=max(72,math.ceil(len(text)/2)+6))
                    for k,line in enumerate(lines):
                        _text(draw,640,664+32*(k-(len(lines)-1)/2),line,26,'#d3e3f9',1140,'regular')
                    break
            proc.stdin.write(image.tobytes())
    if proc.returncode:
        raise RuntimeError(f'encoder failed at {index}')
    tmp.replace(dest)
    return dest,False


def check(movie,segments):
    expected=sum(p['frames'] for p in segments)
    with av.open(str(movie)) as container:
        v,a=container.streams.video[0],container.streams.audio[0]
        vd,ad=[float(s.duration*s.time_base) for s in (v,a)]
        if v.frames!=expected or abs(ad-vd)>1/FPS or abs(vd-expected/FPS)>1/FPS:
            raise ValueError((v.frames,expected,vd,ad))
        sheet=Image.new('RGB',(4*384,6*216))
        for i,s in enumerate(segments):
            t=(s['start']+.84*s['frames'])/FPS
            container.seek(int(t/float(v.time_base)),stream=v)
            still=next(f for f in container.decode(v) if f.time>=t)
            sheet.paste(still.to_image().resize((384,216)),(i%4*384,i//4*216))
        sheet.save(ROOT/'binary-preview.jpg',quality=94)
        print(f'{v.frames} frames; video {vd:.3f}s; audio {ad:.3f}s; {movie.stat().st_size/1e6:.1f} MB')


def main():
    start=time.monotonic()
    CACHE.mkdir(parents=True,exist_ok=True)
    segments=timeline(scenes())
    version=[hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in ('binary_visual.py','trace_ops.py',__file__)]
    parts=[segment(i,len(segments),part,version) for i,part in enumerate(segments)]
    playlist=CACHE/'parts.txt'
    playlist.write_text(''.join(f"file '{p.name}'\n" for p,_ in parts))
    movie=ROOT/'how-binary-counts.mp4'
    subprocess.run([FF,'-loglevel','error','-y','-f','concat','-safe','1','-i',str(playlist),
                    '-i',str(CACHE/'track.wav'),'-c:v','copy','-c:a','aac','-b:a','128k',
                    '-movflags','+faststart',str(movie)],check=True)
    check(movie,segments)
    print(f'{sum(hit for _,hit in parts)} cache hits; elapsed {time.monotonic()-start:.1f}s')


if __name__=='__main__':
    main()
