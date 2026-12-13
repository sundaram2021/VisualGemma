"""Verify the rendered film and prepare a web copy with chapters and captions."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image

from night_film import FF, OUT, SIZE, FPS, RATE, TICK, front
from night_script import lines


def verify(movie, parts):
    expected=sum(row['frames'] for row in parts)
    if not 300 <= expected/FPS <= 600:
        raise ValueError('Check runtime')
    if list(lines()) != [{k:p[k] for k in ('shot','speaker','text','chapter','pause')} for p in parts]:
        raise ValueError('Stale edit')
    midpoints={p['start']+round(.77*p['voice']):i for i,p in enumerate(parts)}
    gallery=Image.new('RGB',(4*384,12*216))
    with av.open(str(movie)) as media:
        video,audio=media.streams.video[0],media.streams.audio[0]
        if (video.codec_context.width,video.codec_context.height)!=SIZE or video.average_rate!=FPS:
            raise ValueError('Unexpected video format')
        chapters=media.chapters()
        names=list(dict.fromkeys(p['chapter'] for p in parts))
        if [c['metadata']['title'] for c in chapters]!=names:
            raise ValueError('Wrong chapters')
        for chapter,name in zip(chapters,names):
            pos=next(p['start'] for p in parts if p['chapter']==name)
            if abs(chapter['start']*chapter['time_base']-pos/FPS)>.002:
                raise ValueError(name)
        if any(abs(float(s.duration*s.time_base)-expected/FPS)>.002 for s in [video,audio]):
            raise ValueError('Stream duration mismatch')
        if not media.streams.subtitles:
            raise ValueError('Caption track missing')
        count=0
        for f in media.decode(video):
            if abs(f.time-count/FPS)>.001: raise ValueError(f'Video gap at {count}')
            if count in midpoints:
                i=midpoints[count]
                gallery.paste(f.to_image().resize((384,216)),((i%4)*384,(i//4)*216))
            count+=1
        if count!=expected: raise ValueError('Frame count')
    raw=subprocess.check_output([FF,'-loglevel','error','-i',str(movie),'-map','0:a:0','-ar',str(RATE),'-f','f32le','-'])
    signal=np.frombuffer(raw,dtype='<f4')
    if abs(len(signal)-expected*TICK)>TICK or not np.isfinite(signal).all(): raise ValueError('Audio length')
    for p in parts:
        a=p['start']*TICK
        chunk=signal[a:a+p['voice']*TICK]
        if np.sqrt(np.mean(chunk**2))<.012: raise ValueError('Silent line: '+p['text'])
    measures=subprocess.run([FF,'-hide_banner','-i',str(movie),'-map','0:a:0','-af','loudnorm=print_format=json',
                             '-f','null','-'],capture_output=True,text=True,check=True).stderr
    levels=json.JSONDecoder().raw_decode(measures[measures.rindex('{'):])[0]
    if float(levels['input_tp'])>-.9 or not -19<=float(levels['input_i'])<=-14: raise ValueError(levels)
    gallery.save(OUT/'story.jpg',quality=92)
    return dict(frames=count,seconds=count/FPS,size=SIZE,chapters=names,lines=len(parts),
                lufs=levels['input_i'],peak_dbtp=levels['input_tp'],sha256=hashlib.sha256(movie.read_bytes()).hexdigest())


def main():
    parts=json.loads((OUT/'edit.json').read_bytes())
    movie=OUT/'delivery.mp4'
    if '--encode' in sys.argv:
        subprocess.run([FF,'-y','-loglevel','error','-i',str(OUT/'moon-game.mp4'),'-map','0:v','-map','0:a',
                        '-map','0:s','-map_chapters','0','-c','copy','-c:v','libx264','-crf','20','-preset','medium',
                        '-threads','5','-movflags','+faststart',str(movie)],check=True)
    report=verify(movie,parts)
    print(json.dumps(report),movie.stat().st_size)
    if '--package' in sys.argv:
        dest=Path('demos')
        for name,suffix in [('delivery.mp4','.mp4'),('story.jpg','-preview.jpg')]:
            shutil.copyfile(OUT/name,dest/('moon-game'+suffix))
        subs=(OUT/'night.srt').read_text(encoding='utf8')
        (dest/'moon-game.srt').write_text(subs.rstrip()+'\n',encoding='utf8')
        (dest/'moon-game.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
        (dest/'moon-game-cuts.json').write_text(json.dumps([[p['start'],p['voice'],p['frames']] for p in parts])+'\n')
        front('end',47,.15,0,.25).resize((1280,720)).save(dest/'moon-game-cover.jpg',quality=95)


if __name__=='__main__':main()
