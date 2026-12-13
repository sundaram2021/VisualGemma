"""Local single-process studio. Run from the repository root: python studio.py."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from threading import Lock

from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field

from director import validate
from pipeline import digest
from studio_plan import EXAMPLES, PROBABILITY, plan
from studio_visual import frame, COLORS
from lesson_media import produce

app=FastAPI(title='VisualGemma Studio')
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
pool=ThreadPoolExecutor(max_workers=1)
lock=Lock()
jobs={}


def package():
    import shutil
    board=plan(PROBABILITY)
    if board['program']['trace']!=['4/7']:
        raise ValueError('unexpected probability')
    print(produce(board['scenes'],frame,'two-draws'))
    for suffix in ('.mp4','-preview.jpg','-timeline.json'):
        shutil.copyfile(Path('build')/('two-draws'+suffix),Path('demos')/('two-draws'+suffix))
    Path('demos/two-draws.srt').write_text(Path('build/two-draws.srt').read_text(encoding='utf8').rstrip()+'\n',encoding='utf8')


class Prompt(BaseModel):
    prompt:str=Field(min_length=1,max_length=1000)


class Board(BaseModel):
    scenes:list[dict]=Field(min_length=1,max_length=24)
    style:str=Field(default='diagram',pattern='^(diagram|film|film-classroom|film-documentary|film-kids)$')


def validate_scene(s):
    for key,limit in [('chapter',40),('headline',55),('speech',360),('takeaway',80)]:
        x=s[key]
        if not isinstance(x,str) or not x.strip() or not x.isprintable() or len(x)>limit:
            raise ValueError(f'Check {key} (1–{limit} printable characters)')
    kind,data=s['kind'],s['data']
    if kind=='fraction':
        n,d=data
        if type(n)!=int or type(d)!=int or not 0<=n<=d<=20 or not d:
            raise ValueError('Invalid fraction')
    elif kind=='dots':
        if not isinstance(data,list) or not 1<=len(data)<=10 or not all(c in COLORS for c in data):
            raise ValueError('Invalid colors')
    else:
        validate({'title':'Preview','shots':[[kind,data,'preview','preview']]*3})
    frame(s,.7,0,1)


@app.get('/')
def home():
    return FileResponse('studio.html')


@app.get('/api/examples')
def examples():
    return [dict(prompt=p,title='The Moon Game' if p==PROBABILITY else v[0],video='/media/moon-game.mp4' if p==PROBABILITY else None,
                 captions='/media/moon-game.srt' if p==PROBABILITY else None)
            for p,v in EXAMPLES.items()]


@app.post('/api/plan')
def storyboard(request:Prompt):
    try:
        result=plan(request.prompt)
        for s in result['scenes']:
            validate_scene(s)
        return result
    except (KeyError,TypeError,IndexError,ArithmeticError,ValueError,RecursionError) as error:
        raise HTTPException(422,str(error)[:200]) from error


def run(key,scenes,style='diagram'):
    jobs[key]=dict(status='rendering')
    try:
        if style.startswith('film'):
            from film_director import build as film_build
            pack={'film':'night-market','film-classroom':'classroom-photo',
                  'film-documentary':'documentary','film-kids':'kids-bright'}[style]
            metrics=film_build(scenes,key,'build',style=pack)
        else:
            metrics=produce(scenes,frame,key)
        jobs[key]=dict(status='done',video=f'/media/{key}.mp4',captions=f'/media/{key}.srt',metrics=metrics)
    except Exception as error:
        jobs[key]=dict(status='failed',error=f'{type(error).__name__}: {str(error)[:160]}')


@app.post('/api/render')
def render(request:Board):
    try:
        if sum(len(s['speech'].split()) for s in request.scenes)>1100:
            raise ValueError('Maximum 1100 words')
        for s in request.scenes:
            validate_scene(s)
    except (KeyError,TypeError,ValueError,IndexError,ArithmeticError,AttributeError) as error:
        raise HTTPException(422,'Invalid scene: '+str(error)[:160]) from error
    key=digest([request.scenes,request.style])
    with lock:
        if key not in jobs or jobs[key]['status']=='failed':
            if sum(j['status'] in ('queued','rendering') for j in jobs.values())>=3:
                raise HTTPException(429,'Render queue full')
            jobs[key]=dict(status='queued')
            pool.submit(run,key,request.scenes,request.style)
    return dict(id=key)


@app.get('/api/jobs/{key}')
def job(key:str):
    if key not in jobs:
        raise HTTPException(404,'Unknown job')
    return jobs[key]


@app.get('/media/{name}')
def media(name:str):
    if name=='moon-game-cover.jpg':
        return FileResponse('demos/moon-game-cover.jpg')
    if not re.fullmatch(r'(?:moon-game|two-draws|[a-f0-9]{64})\.(?:mp4|srt)',name):
        raise HTTPException(404,'Unknown media')
    path=Path('demos' if name.startswith(('moon-game','two-draws')) else 'build')/name
    if not path.is_file():
        raise HTTPException(404,'Media not found')
    return FileResponse(path)


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)
