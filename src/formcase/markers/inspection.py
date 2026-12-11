"""Compare physical reference leaves without treating an ambiguous crop as a match."""
from collections import defaultdict

from ..observations import bag, get, name, stamp, whole
from .proof import pattern, verified_proof


def normalize_leaves(items):
    known = {}
    for raw in bag(items, 'leaves', 256):
        leaf = verified_proof(raw)
        key = leaf['revision'], leaf['id']
        if known.setdefault(key, leaf) != leaf:
            raise ValueError('reference leaf identity already names a different pattern')
    return [known[key] for key in sorted(known)]


def trial(body):
    reading = pattern(get(body, 'observed'))
    edition = name(get(body, 'edition'), 'edition')
    symbol = name(get(body, 'mark'), 'imprint')
    tolerance = whole(get(body, 'tolerance'), 'optical distance', 0, 1020)
    leaves = normalize_leaves(get(body, 'references'))
    matches = []
    for leaf in leaves:
        if leaf['revision'] != edition or leaf['mark'] != symbol:
            continue
        distance = sum(abs(a-b) for a, b in zip(leaf['pattern'], reading, strict=True))
        if distance <= tolerance:
            matches.append({'id': leaf['id'], 'box': leaf['box'], 'distance': distance})
    matches.sort(key=lambda winner: (winner['distance'], winner['id']))
    best = None if not matches else matches[0]['distance']
    proposed = sorted({leaf['box'] for leaf in matches if leaf['distance'] == best})
    return {'edition': edition, 'mark': symbol, 'matches': matches, 'closest': proposed,
            'state': 'unmatched' if not proposed else 'provisional' if len(proposed) == 1 else 'ambiguous'}


def overlaps(body):
    leaves = normalize_leaves(get(body, 'leaves'))
    all_patterns = defaultdict(list)
    for leaf in leaves:
        key = leaf['revision'], leaf['mark'], tuple(leaf['pattern'])
        all_patterns[key].append(leaf)
    contested = []
    for (edition, mark, model), entries in sorted(all_patterns.items()):
        boxes = sorted({leaf['box'] for leaf in entries})
        if len(boxes) > 1:
            contested.append({'revision': edition, 'mark': mark, 'pattern': list(model), 'boxes': boxes,
                              'refs': [leaf['id'] for leaf in entries]})
    return {'leaf_count': len(leaves), 'contested': contested}


def binder(body):
    leaves = normalize_leaves(get(body, 'leaves'))
    return {'leaves': leaves, 'stamp': stamp(leaves)}


def binder_get(body):
    leaves = binder(body)
    if leaves['stamp'] != get(body, 'stamp'):
        raise ValueError('reference binder stamp changed')
    revision = name(get(body, 'revision'), 'edition')
    key = name(get(body, 'id'), 'leaf identity')
    page = next((item for item in leaves['leaves'] if item['revision'] == revision and item['id'] == key), None)
    return {'revision': revision, 'id': key, 'leaf': page}
