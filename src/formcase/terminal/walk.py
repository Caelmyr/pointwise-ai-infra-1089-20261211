"""Exercise the field desk without external devices or credentials."""
from random import Random
from statistics import median
from time import perf_counter
import tracemalloc

from ..observations import whole
from .control import act


def crop(index, mark):
    return {'capture': f'inventory-{index}', 'revision': 'opening-day', 'mark': mark,
            'station': 'lead-desk', 'state': 'confirmed', 'count': 1}


def files(rows, stride):
    return {'revision': 'opening-day', 'shards': [{'label': f'case-{start}', 'captures': rows[start:start+stride]}
                                                 for start in range(0, len(rows), stride)]}


def tour(shelves):
    crops = [crop(idx, 'handcart' if idx%2 else 'hammer') for idx in range(18)]
    training = act(shelves, 'fit', files(crops, 7))
    reference = {'id': 'trial-bench', 'revision': 'opening-day', 'mark': 'handcart',
                 'box': 'drawer-seven', 'pattern': [6, 12, 30, 50]}
    page = act(shelves, 'stage', reference)
    packed = act(shelves, 'pack', {'kit': 'training-shift', 'slots': 1, 'calibration': training,
                                  'base': {'hammer': ['drawer-three'], 'handcart': ['drawer-six', 'drawer-seven']},
                                  'words': {}, 'proofs': [page]})
    checked = [{'kit': 'training-shift', 'object': 'gray-rubbing', 'mark': 'hammer'},
               {'kit': 'training-shift', 'object': 'amber-rubbing', 'mark': 'handcart', 'observed': [6, 12, 30, 50]}]
    outcomes = [act(shelves, 'scan', item) for item in checked]
    review = act(shelves, 'review-mailbag', act(shelves, 'mailbag', {'kit': 'training-shift'}))
    return {'certified': packed, 'outcomes': outcomes, 'mailbag_review': review}


def time_fit(shelves, rows, runs):
    rows = whole(rows, 'row count', 1, 49*96)
    runs = whole(runs, 'benchmark repeats', 1, 40)
    book = files([crop(index, f'imprint-{index%23}') for index in range(rows)], 49)
    elapsed = []
    tracemalloc.start()
    try:
        for _ in range(runs):
            start = perf_counter()
            last = act(shelves, 'fit', book)
            elapsed.append(perf_counter()-start)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return {'input_crops': rows, 'sightings': last['sightings'], 'files': len(book['shards']), 'iterations': runs,
            'median_ms': median(elapsed)*1000, 'worst_ms': max(elapsed)*1000, 'peak_bytes': peak}


def shuffle_intake(shelves, cases, seed):
    cases = whole(cases, 'replay cases', 1, 256)
    rng = Random(whole(seed, 'replay seed', 0, 2**32-1))
    conserved = conflicted = 0
    for _ in range(cases):
        current = [crop(index, f'imprint-{index%13}') for index in range(rng.randrange(11, 33))]
        original = act(shelves, 'intake', files(current, 13))
        rng.shuffle(current)
        attempt = files(current+[current[0]], rng.randrange(2, 12))
        rng.shuffle(attempt['shards'])
        restored = act(shelves, 'intake', attempt)
        if restored['stamp'] == original['stamp'] and restored['replays'] == 1:
            conserved += 1
        changed = dict(current[0], count=current[0]['count']+1)
        attempt['shards'].append({'label': 'same-capture-other-weight', 'captures': [changed]})
        try:
            act(shelves, 'intake', attempt)
        except ValueError:
            conflicted += 1
    return {'cases': cases, 'seed': seed, 'canonical_replays': conserved, 'conflicting_replays': conflicted}
