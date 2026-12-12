"""Render originals only. Pass --sample for one case per family."""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from curriculum_v2 import lessons, fingerprint


def main():
    source = Path('curriculum_v2').resolve()
    dest = Path('build/v2-evidence').resolve()
    dest.mkdir(exist_ok=True, parents=True)
    subprocess.run(['docker','run','--rm','--network=none','--cap-drop=ALL',
                    '--security-opt=no-new-privileges','--read-only','--tmpfs=/tmp:size=512m,mode=1777',
                    '--pids-limit=160','--cpus=2','--memory=1g','--user=1000:1000',
                    '-e','HOME=/tmp','-e','OPENBLAS_NUM_THREADS=1','-e','VG_OFFLINE=1',
                    '-v',f'{source}:/src/curriculum_v2:ro','-v',f'{dest}:/out','-w','/src',
                    '--entrypoint','python','visualgemma-render:0.19.0','-m','curriculum_v2.render',
                    *sys.argv[1:]],check=True)
    results = Counter()
    for row in lessons():
        path = dest / (row['id']+'.json')
        if path.exists():
            receipt = json.loads(path.read_bytes())
            if receipt['fingerprint'] == fingerprint(row):
                results[receipt.get('error','rendered')] += 1
    print(results.most_common(15))
    if not results['rendered']:
        sys.exit('No successful renders')


if __name__ == '__main__':
    main()
