"""Run only bundled original lessons, in the offline Manim container."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import lessons, fingerprint


def check_state(scene, answer):
    import manim as m
    labels = []
    for obj in scene.mobjects:
        if (abs(obj.get_center()[0]) + obj.width/2 > m.config.frame_width/2 - .05 or
                abs(obj.get_center()[1]) + obj.height/2 > m.config.frame_height/2 - .05):
            raise ValueError('off screen')
        labels.extend(x for x in obj.get_family() if isinstance(x, m.Text))
    for a, b in itertools.combinations(labels, 2):
        if (abs(a.get_center()[0]-b.get_center()[0]) < (a.width+b.width)/2 and
                abs(a.get_center()[1]-b.get_center()[1]) < (a.height+b.height)/2):
            raise ValueError(f'text collision: {a.text} / {b.text}')
    if answer and not any(re.search(r'(?<!\d)' + re.escape(answer) + r'(?!\d)', x.text) for x in labels):
        raise ValueError('answer absent from final labels')


def render(row, folder):
    import av
    import manim as m
    from PIL import Image, ImageChops
    assert m.__version__ == '0.19.0'
    with TemporaryDirectory() as work, m.tempconfig(dict(media_dir=work, pixel_width=854,
            pixel_height=480, frame_rate=10, disable_caching=True, progress_bar='none', verbosity='ERROR')):
        scope = {}
        exec(compile(row['code'], '<original>', 'exec'), scope)
        times = []

        class Audited(scope['Lesson']):
            def wait(self, *args, **kwargs):
                times.append(round(self.time, 3))
                check_state(self, row['answer'] if len(times) == 3 else None)
                return super().wait(*args, **kwargs)

        scene = Audited()
        scene.render()
        if times != [1, 6, 11]:
            raise ValueError(f'unexpected hold times {times}')
        clip = Path(scene.renderer.file_writer.movie_file_path)
        with av.open(str(clip)) as video:
            stream = video.streams.video[0]
            duration = float(stream.duration * stream.time_base)
            frames = [frame.to_image() for i, frame in enumerate(video.decode(stream)) if i in (30,80,130)]
        if len(frames) != 3 or abs(duration - 15) > .1:
            raise ValueError('duration or sampling failed')
        sheet = Image.new('RGB', (1281,240))
        previous = Image.new('RGB', (854,480))
        for i, frame in enumerate(frames):
            diff = ImageChops.difference(frame, previous).convert('L')
            if sum(diff.histogram()[48:]) < 100:
                raise ValueError('blank or repeated visual state')
            sheet.paste(frame.resize((427,240)), (427*i,0))
            previous = frame
        target = folder / (row['id']+'.jpg')
        sheet.save(target, quality=93)
        return dict(video_sha256=hashlib.sha256(clip.read_bytes()).hexdigest(),
                    sheet_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    duration=duration, holds=times, renderer=m.__version__)


def run(out, sample):
    out.mkdir(parents=True, exist_ok=True)
    done = set()
    for row in lessons():
        if sample and row['family'] in done:
            continue
        done.add(row['family'])
        path = out / (row['id']+'.json')
        fp = fingerprint(row)
        if path.exists():
            old = json.loads(path.read_bytes())
            if old['fingerprint'] == fp and old.get('video_sha256'):
                continue
        result = dict(id=row['id'], fingerprint=fp)
        try:
            result.update(render(row, out))
        except Exception as error:
            result.update(error=f'{type(error).__name__}: {error}'[:200])
        path.write_text(json.dumps(result), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sample', action='store_true')
    args = parser.parse_args()
    if os.environ.get('VG_OFFLINE') != '1':
        raise SystemExit('Run in the isolated container')
    run(Path('/out'), args.sample)
