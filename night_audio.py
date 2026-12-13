"""Dialogue edit and an original, sparse score for the lantern stall."""
from pathlib import Path
import re
import json
import hashlib
import numpy as np
import soundfile as sf
from night_script import lines

RATE = 24000
FPS = 24
TICK = RATE//FPS
OUT = Path('build/night')
VOICES = {'Mira':('af_heart',.88),'Jules':('am_michael',.94)}


def dialogue():
    from kokoro_onnx import Kokoro
    OUT.mkdir(exist_ok=True,parents=True)
    engine=None
    for i,line in enumerate(lines()):
        voice,speed=VOICES[line['speaker']]
        if line['text'].endswith('?'):
            speed-=.045
        key=hashlib.sha256(repr((voice,speed,line['text'])).encode()).hexdigest()
        wav=OUT/(key+'.wav')
        if not wav.exists():
            if engine is None:
                engine=Kokoro('build/kokoro-v1.0.int8.onnx','build/voices-v1.0.bin')
            audio,rate=engine.create(line['text'],voice=voice,speed=speed,lang='en-us')
            if rate!=RATE or not np.isfinite(audio).all():
                raise ValueError('Bad voice output')
            sf.write(wav,audio,RATE,subtype='FLOAT')
        audio,rate=sf.read(wav,dtype='float32')
        if not 1<len(audio)/RATE<18 or np.max(abs(audio))<.02:
            raise ValueError(f'Bad duration or level at {i}')
        # Trim excess boundary silence before adding intentional pauses.
        active=np.flatnonzero(abs(audio)>.006)
        audio=audio[max(0,active[0]-1200):active[-1]+1800].copy()
        audio*=min(.86/np.max(abs(audio)), .12/np.sqrt(np.mean(audio**2)))
        audio[:240]*=np.linspace(0,1,240)
        audio[-240:]*=np.linspace(1,0,240)
        yield line,audio


def score(track,parts):
    rng=np.random.default_rng(45)
    bed=np.zeros_like(track)
    def note(at,hz,volume,duration=1.1,wood=False):
        j=round(at*RATE)
        t=np.arange(min(len(bed)-j,int(duration*RATE)))/RATE
        phase=2*np.pi*hz*t
        tone=np.sin(phase)+.26*np.sin(2.01*phase)+.12*np.sin(3.99*phase)
        if wood:
            noise=np.convolve(rng.normal(0,.32,len(t)),np.ones(6)/6,'same')
            tone+=noise
        bed[j:j+len(t)]+=volume*tone*(1-np.exp(-t*300))*np.exp(-7*t/duration)
    for part in parts:
        where=part['shot']
        at=part['start']/FPS
        if where in ('hook','fraction','coin','compare','end'):
            if where=='end': at+=part['voice']/FPS-.4
            for i,hz in enumerate([293.66,440,587.33,659.26] if where!='end' else [440,369.99,329.63,293.66]):
                note(at+.19*i,hz,.045 if where in ('hook','end') else .022,1.75)
            note(at,146.83,.034,2.3)
        if where in ('lift','park','return','blueLift'):
            note(at+part['voice']/FPS*.6,330,.06,.15,True)
        if where=='spill':
            for i in range(8): note(at+.65+.18*i,340+i*12,.04,.17,True)
        if where=='match':
            for i in range(3): note(at+part['voice']/FPS*(.1+.33*i),440*2**(i/6),.04,.44)
        if part['pause']>=1.5 and where!='end':
            note(at+part['voice']/FPS+.2,659,.026,1.2)
    mix=track+bed
    return mix*(.88/np.max(abs(mix)))


def stamp(frames):
    s,ms=divmod(round(frames*1000/FPS),1000)
    return f'{s//3600:02}:{s//60%60:02}:{s%60:02},{ms:03}'


def build():
    chunks,parts,captions=[],[],[]
    pos=0
    for line,audio in dialogue():
        lead=14 if not pos else 3
        voice=lead+(len(audio)+TICK-1)//TICK
        frames=voice+round(line['pause']*FPS)
        segment=np.zeros(frames*TICK,dtype='float32')
        segment[lead*TICK:lead*TICK+len(audio)]=audio
        chunks.append(segment)
        # The tutor mouth follows only dry speech, never music or the learner.
        env=np.sqrt(np.mean(segment.reshape(frames,TICK)**2,axis=1))
        mouth=np.clip(np.convolve(env,[.18,.64,.18],'same')*6,0,1)
        parts.append(dict(line,start=pos,voice=voice,frames=frames,mouth=mouth.round(2).tolist()))
        phrases=re.split(r'(?<=[.!?])\s+',line['text'])
        start=pos+lead
        for i,phrase in enumerate(phrases):
            target=(voice-lead)*sum(map(len,phrases[:i+1]))/sum(map(len,phrases))+lead
            end=voice if i==len(phrases)-1 else min(range(max(start-pos+1,round(target)-8),min(voice,round(target)+9)),key=lambda j:mouth[j]+.002*abs(j-target))
            captions.append(f"{len(captions)+1}\n{stamp(start)} --> {stamp(pos+end)}\n{line['speaker']}: {phrase}")
            start=pos+end
        pos+=frames
    sf.write(OUT/'mix.wav',score(np.concatenate(chunks),parts),RATE)
    (OUT/'night.srt').write_text('\n\n'.join(captions)+'\n',encoding='utf8')
    (OUT/'edit.json').write_text(json.dumps(parts),encoding='utf8')
    print(len(parts),'cuts',len(captions),'cues',pos/FPS,'seconds',sum(len(x['text'].split()) for x in parts),'words')


if __name__=='__main__': build()
