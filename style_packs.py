# V6 style packs
"""Adaptive visual styles. The prompt selects a style; an explicit choice always wins."""
import re

STYLES = {
 'night-market': dict(name='night-market', description='Illustrated night stall with host Mira and tactile props.',
   background='procedural-market', host='full',
   palette=dict(bg='#102332', panel='#10504c', accent='#ffc353', ink='#ffefc9', sub='#91c3ab'),
   transition='dissolve', caption_band=False),
 'classroom-photo': dict(name='classroom-photo', description='Photoreal study desk with presenter inset.',
   background='plate:study-desk', host='inset-photo',
   palette=dict(bg='#2b2118', panel='#f3f7fb', accent='#e8a33d', ink='#172d49', sub='#cbb88a'),
   transition='push', caption_band=False),
 'documentary': dict(name='documentary', description='Dark studio, full-frame diagrams, no host.',
   background='gradient-dark', host='none',
   palette=dict(bg='#0b0f14', panel='#f3f7fb', accent='#ffc353', ink='#e8eef4', sub='#8fa5b9'),
   transition='dip', caption_band=False),
 'kids-bright': dict(name='kids-bright', description='Bright playful classroom with large props and host.',
   background='gradient-bright', host='full',
   palette=dict(bg='#7fd4c1', panel='#ffffff', accent='#ff6b4a', ink='#172d49', sub='#007970'),
   transition='push', caption_band=False),
}
STYLE_PACKS = STYLES
for _s in STYLES.values():
    assert set(_s['palette']) == {'bg', 'panel', 'accent', 'ink', 'sub'}
    assert all(re.fullmatch(r'#[0-9a-f]{6}', v) for v in _s['palette'].values()), _s['name']


def get_style(name):
    s = dict(STYLES[name])
    s['palette'] = dict(s['palette'])
    return s


def options():
    return [get_style(k) for k in STYLES]


def infer(prompt, explicit=None):
    if explicit:
        key = str(explicit).strip().lower()
        if key not in STYLES:
            raise ValueError('unknown style: ' + str(explicit))
        return key
    text = (prompt or '').lower()
    if re.search(r'\b(probability|game|draw|coin|bet|chance|odds|dice|lottery)\b', text):
        return 'night-market'
    if re.search(r'\b(documentary|history|space|ocean|universe|planet)\b', text):
        return 'documentary'
    if re.search(r'\b(classroom|school|homework|kids|children|child|simple|primary)\b', text):
        return 'kids-bright' if re.search(r'\b(kids|children|child|simple|primary)\b', text) else 'classroom-photo'
    return 'classroom-photo'
