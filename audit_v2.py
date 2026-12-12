"""Verify the packaged examples against each other and the source lessons."""
from collections import Counter
import json
from pathlib import Path
import sys
import shutil
from zipfile import ZipFile
from PIL import Image

from prepare_v2 import lessons, sha, read_jsonl, VALIDATION


def audit(folder):
    manifest = json.loads((folder/'manifest.json').read_bytes())
    for name, expected in manifest['sha256'].items():
        if sha(folder/name) != expected:
            raise ValueError('digest mismatch: '+name)
    source = {r['id']:r for r in lessons()}
    ledger = {r['id']:r for r in read_jsonl(folder/'labels.jsonl')}
    assert set(source) == set(ledger) and len(source) == 576
    seen, prompts, samples = set(), set(), {}
    for split in ('train','validation'):
        rows = read_jsonl(folder/(split+'.jsonl'))
        assert Counter(r['task'] for r in rows) == manifest[split]['tasks']
        for record in rows:
            key, kind = record['lesson_id'], record['task']
            label, row = ledger[key], source[key]
            assert label['split'] == split and (key, kind) not in seen
            assert (row['family'] in VALIDATION) == (split == 'validation')
            assert row['answer'] == label['reference_answer']
            seen.add((key,kind))
            user, assistant = record['messages']
            prompt, result = user['content'], json.loads(assistant['content'])
            assert prompt not in prompts and [user['role'], assistant['role']] == ['user','assistant']
            prompts.add(prompt)
            if kind == 'animation':
                assert result['code'] == row['code'] and result['target_seconds'] == label['duration']
                assert result['narration'] == ' '.join(b[1] for b in row['beats'])
                sheet = folder/'sheets'/(key+'.jpg')
                assert sha(sheet) == label['sheet_sha256']
                with Image.open(sheet) as im:
                    im.verify()
                samples.setdefault(row['family'],sheet)
            elif kind in ('timing','storyboard'):
                if kind == 'storyboard':
                    assert result['answer'] == row['answer']
                    result = result['beats']
                assert [b['speech'] for b in result] == [b[1] for b in row['beats']]
                assert [(b['start'], b['end']) for b in result] == [(0,5),(5,10),(10,15)]
            elif kind == 'continuation':
                assert prompt.endswith(row['code'].removesuffix(result['append_code']))
                assert row['code'].endswith(result['append_code'])
            elif kind in ('layout','repair'):
                assert result['replacement'] in row['code'].splitlines()
                if 'line' in result:
                    lines = prompt[prompt.index('from manim import *'):].splitlines()
                    lines[result['line']-1] = result['replacement']
                    assert '\n'.join(lines)+'\n' == row['code']
            else:
                raise ValueError(kind)
    assert all((key,'animation') in seen for key in source)
    gallery = Image.new('RGB',(427*6,240*6))
    for i, sheet in enumerate(samples.values()):
        with Image.open(sheet) as im:
            gallery.paste(im.crop((854,0,1281,240)),((i%6)*427,(i//6)*240))
    gallery.save(folder.parent/'v2-preview.jpg', quality=94)
    print('Verified',len(seen),'tasks,',len(source),'lessons,',len(samples),'families.')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions must be enabled')
    audit(Path(sys.argv[1] if len(sys.argv)>1 else 'build/dataset-v2'))
    if '--package' in sys.argv[2:]:
        directory = Path(sys.argv[1])
        archive = shutil.make_archive(str(directory), 'zip', directory)
        with ZipFile(archive) as bundle:
            assert bundle.testzip() is None
        print(archive, sha(Path(archive)))
