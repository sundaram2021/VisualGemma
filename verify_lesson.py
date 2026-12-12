"""Check every rendered frame, cue and speech segment before packaging a demo."""
import json
import shutil
import sys
from pathlib import Path
import subprocess

import av
from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np

from compose_lesson import ROOT, FPS, TICK, RATE, timestamp
from binary_script import scenes


def verify():
    parts=json.loads((ROOT/'binary-timeline.json').read_bytes())
    if [s['scene'] for s in parts]!=scenes():
        raise ValueError('stale timeline')
    movie=ROOT/'how-binary-counts.mp4'
    with av.open(str(movie)) as stream:
        v=stream.streams.video[0]
        if (v.cctx.width,v.cctx.height,v.average_rate)!=(1280,720,FPS):
            raise ValueError('incorrect output format')
        frames=0
        for frame in stream.decode(v):
            if abs(frame.time-frames/FPS)>.001:
                raise ValueError('timestamp discontinuity')
            frames+=1
    samples=np.frombuffer(subprocess.check_output([get_ffmpeg_exe(),'-loglevel','error','-i',str(movie),
        '-vn','-ac','1','-ar',str(RATE),'-f','f32le','-']),dtype='<f4')
    if not np.isfinite(samples).all() or abs(len(samples)-frames*TICK)>TICK:
        raise ValueError('invalid audio or drift')
    cues=[]
    cursor=0
    for part in parts:
        if part['start']!=cursor:
            raise ValueError('gap between scenes')
        for begin,end,text in part['marks']:
            if not 0<=begin<end<=part['frames']*TICK:
                raise ValueError('cue crosses scenes')
            a,b=cursor*TICK+begin,cursor*TICK+end
            if np.sqrt(np.mean(samples[a:b]**2))<.004:
                raise ValueError('missing speech: '+text)
            cues.append(f'{len(cues)+1}\n{timestamp(a)} --> {timestamp(b)}\n{text}\n\n')
        cursor+=part['frames']
    if cursor!=frames or ''.join(cues)!=(ROOT/'binary.srt').read_text(encoding='utf8'):
        raise ValueError('caption or frame mismatch')
    print('Verified',frames,'frames,',len(cues),'non-silent cues; peak',round(float(abs(samples).max()),3))
    if '--package' in sys.argv:
        dest=Path('demos')
        dest.mkdir(exist_ok=True)
        for path in [movie,ROOT/'binary.srt',ROOT/'binary-preview.jpg']:
            shutil.copyfile(path,dest/path.name)


if __name__=='__main__':
    verify()
