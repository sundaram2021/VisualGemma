"""Review each chapter using two decoded frames per scene and the timed script."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path

import av
from PIL import Image

from judge_curriculum import request_review,FIELDS
from prompt_lesson import expand

MODELS=('google/gemma-3-27b-it','moonshotai/Kimi-K3.1-Pro')
ROOT=Path('demos')


def chapters(slug='backpack-discount'):
    if slug=='moon-game':
        yield from film_sections()
        return
    if slug=='route-demo':
        from route_episode import scenes as route_scenes
        program=json.loads((ROOT/'route-demo.json').read_bytes())['program']
        script=route_scenes(program)
        parts=json.loads((ROOT/'route-demo-timeline.json').read_bytes())
        if [p['scene'] for p in parts]!=script:
            raise ValueError('script mismatch')
        points={p['start']+int(p['voice']*f) for p in parts for f in (.38,.91)}
        with av.open(str(ROOT/'route-demo.mp4')) as media:
            frames=[f.to_image().crop((700,150,1920,790)).resize((732,384)) for i,f in enumerate(media.decode(video=0)) if i in points]
        if len(frames)!=48:
            raise ValueError('missing sampled frames')
        for i in range(6):
            sheet=Image.new('RGB',(2928,768))
            for j,img in enumerate(frames[8*i:8*i+8]):
                sheet.paste(img,(732*(j%4),384*(j//4)))
            image=BytesIO()
            sheet.save(image,format='JPEG',quality=93)
            group=script[4*i:4*i+4]
            row=dict(prompt='Teach Dijkstra shortest paths to a beginner with a small map. Review only this section: '+group[0]['chapter'],
                     code='',checks=['Frames are pairs per scene. Graph edges carry numeric costs.',
                                     'Check settled order, route totals and final cost against narration.'],
                     narration=' '.join(s['speech'] for s in group))
            yield row,dict(duration_seconds=sum(p['frames'] for p in parts[4*i:4*i+4])/24,film=True),image.getvalue()
        return
    if slug=='two-draws':
        from studio_plan import plan, PROBABILITY
        script=plan(PROBABILITY)['scenes']
    else:
        script=expand(json.loads((ROOT/'backpack-discount.json').read_bytes()))
    parts=json.loads((ROOT/(slug+'-timeline.json')).read_bytes())
    if [p['scene'] for p in parts]!=script:
        raise ValueError('script mismatch')
    points={p['start']+int(p['frames']*f) for p in parts for f in (.38,.91)}
    with av.open(str(ROOT/(slug+'.mp4'))) as media:
        frames=[frame.to_image().resize((560,315)) for i,frame in enumerate(media.decode(video=0)) if i in points]
    if len(frames)!=48:
        raise ValueError('missing sampled frames')
    for i in range(6):
        sheet=Image.new('RGB',(2240,630))
        for j,img in enumerate(frames[8*i:8*i+8]):
            sheet.paste(img,(560*(j%4),315*(j//4)))
        image=BytesIO()
        sheet.save(image,format='JPEG',quality=93)
        group=script[4*i:4*i+4]
        if slug=='two-draws':
            goal = ('Introduce the question and initial inventory.', 'Show the initial probability, then remove the first object and update counts.',
                    'Build the updated counts without replacement.', 'Explain the resulting fraction and its complement.',
                    'Check the sum and introduce a comparison with replacement.', 'Compare and return to the original rule.')[i]
            request = ('Lesson context: initially four red and four blue. Red was drawn first and stays out '
                       'except in the explicit comparison with replacement. Section objective: '+goal+' ')
        else:
            request = 'Explain sale prices to a beginner. '
        row=dict(prompt=request+'Review this group of four scenes only: '+group[0]['chapter'],
                 code='',checks=['Frames are pairs per scene. Cells and bars fill progressively. Check final values, explanations and readability.'],
                 narration=' '.join(s['speech'] for s in group))
        yield row,dict(duration_seconds=sum(p['frames'] for p in parts[4*i:4*i+4])/20),image.getvalue()


def film_sections():
    from night_script import lines
    script=list(lines())
    spans=json.loads((ROOT/'moon-game-cuts.json').read_bytes())
    if len(script)!=len(spans) or len(script)!=48:
        raise ValueError('incomplete film edit')
    targets={a+int(.88*duration) for a,duration,_ in spans}
    with av.open(str(ROOT/'moon-game.mp4')) as media:
        frames=[f.to_image().resize((640,360)) for i,f in enumerate(media.decode(video=0)) if i in targets]
    if len(frames)!=48:
        raise ValueError('missing sampled frames')
    for i in range(0,48,8):
        sheet=Image.new('RGB',(2560,720))
        for n,img in enumerate(frames[i:i+8]):
            sheet.paste(img,(640*(n%4),360*(n//4)))
        image=BytesIO()
        sheet.save(image,format='JPEG',quality=93)
        row=dict(prompt='Teach conditional probability in a fair game of four red suns and four blue moons. Blue wins. '
                        'Mira teaches, Jules asks questions. Review only the given excerpt, not the entire story.',
                 code='',checks=['One sampled frame per dialogue line in order. A piece marked OUT cannot be drawn.',
                                 'Respond to mathematical errors, misplaced explanations or unreadable visuals. '
                                 'A learner question may express a misconception before the tutor responds.'],
                 narration=' '.join(f"{x['speaker']}: {x['text']}" for x in script[i:i+8]))
        yield row,dict(duration_seconds=sum(s[2] for s in spans[i:i+8])/24,film=True),image.getvalue()


def main():
    slug=os.environ.get('LESSON') or 'backpack-discount'
    batch=list(chapters(slug))
    def ask(model,chapter,wrong=False):
        row,receipt,image=batch[chapter]
        if wrong:
            bad=('There are zero blue counters and eight red counters, so the chance of blue is zero.' if slug=='two-draws' else 'The original price is eighty dollars. A twenty five percent discount saves seventy dollars, so the bag now costs ten dollars.')
            if slug=='moon-game':
                bad='Nine of the eight pieces are blue. The chance of blue is therefore greater than one.'
            row=dict(row,narration=bad)
        for attempt in range(3):
            try:
                return request_review(model,os.environ['NEBIUS_API_KEY'],row,receipt,image)
            except ValueError as exc:
                if attempt==2:
                    return {'error':str(exc)}
    def evaluate(model):
        control=ask(model,0,True)
        if control.get('correctness') is not False:
            return {'negative':control,'chapters':[{'error':'control failed'}]*6}
        return {'negative':control,'chapters':[ask(model,i) for i in range(6)]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        votes=dict(zip(MODELS,pool.map(evaluate,MODELS)))
    passes=[all(v['chapters'][i].get(f) is True for v in votes.values() for f in FIELDS) for i in range(6)]
    report=dict(video_sha256=hashlib.sha256((ROOT/(slug+'.mp4')).read_bytes()).hexdigest(),
                passes=passes,votes=votes)
    Path('lesson-review.json').write_text(json.dumps(report,indent=2))
    print('Chapter consensus',passes)
    if not all(passes):
        raise SystemExit('Disputed chapter(s)')


if __name__=='__main__':
    main()
