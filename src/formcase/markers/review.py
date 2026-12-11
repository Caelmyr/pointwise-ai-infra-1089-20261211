"""Check field reference requests and compare transport proof envelopes."""
from ..observations import bag, get, name
from .inspection import normalize_leaves


def classify_changes(body):
    before = {(item['revision'], item['id']): item for item in normalize_leaves(get(body, 'old'))}
    after = {(item['revision'], item['id']): item for item in normalize_leaves(get(body, 'new'))}
    swapped = []
    for key in sorted(before.keys() & after.keys()):
        a, b = before[key], after[key]
        if a != b:
            distance = sum(abs(x-y) for x, y in zip(a['pattern'], b['pattern'], strict=True))
            swapped.append({'revision': key[0], 'id': key[1], 'same_mark': a['mark'] == b['mark'],
                            'same_box': a['box'] == b['box'], 'signal_change': distance})
    return {'added': [list(key) for key in sorted(after.keys() - before.keys())],
            'removed': [list(key) for key in sorted(before.keys() - after.keys())], 'changed': swapped}


def on_demand(body):
    leaves = normalize_leaves(get(body, 'archive'))
    known = {(item['revision'], item['mark'], item['box']): item for item in leaves}
    requested = []
    for item in bag(get(body, 'requests'), 'reference requisitions'):
        revision = name(get(item, 'revision'), 'edition')
        mark = name(get(item, 'mark'), 'mark')
        box = name(get(item, 'box'), 'box')
        key = revision, mark, box
        demanded = known.get(key)
        requested.append({'revision': revision, 'mark': mark, 'box': box,
                          'state': 'missing' if demanded is None else 'on-file',
                          'page': None if demanded is None else demanded['id']})
    return {'requested': requested, 'available': sum(row['state'] == 'on-file' for row in requested)}


def check_sheet(body):
    """Check the independent printer's test readings before archiving a batch of leaves."""
    from .proof import pattern

    source = normalize_leaves(get(body, 'expected'))
    reserved = {(item['revision'], item['id']): item for item in source}
    inspected = {}
    for row in bag(get(body, 'readings'), 'verification reads'):
        revision = name(get(row, 'revision'), 'edition')
        leaf_id = name(get(row, 'id'), 'leaf identity')
        measured = pattern(get(row, 'observed'))
        key = revision, leaf_id
        if inspected.setdefault(key, measured) != measured:
            raise ValueError('printer report contains conflicting test readings')
    findings = []
    for revision, leaf_id in sorted(reserved.keys() | inspected.keys()):
        expected = reserved.get((revision, leaf_id))
        actual = inspected.get((revision, leaf_id))
        if expected is None:
            status = 'unexpected'
        elif actual is None:
            status = 'untested'
        elif expected['pattern'] != actual:
            status = 'different'
        else:
            status = 'matched'
        findings.append({'revision': revision, 'leaf': leaf_id, 'state': status,
                         'expected': expected['pattern'] if expected else None, 'observed': actual})
    return {'all_matched': bool(findings) and all(row['state']=='matched' for row in findings), 'leaves': findings}


def lost_references(body):
    match = on_demand(body)
    tally = {}
    for item in match['requested']:
        if item['state'] == 'missing':
            tally.setdefault(item['revision'], set()).add((item['mark'], item['box']))
    return {'unavailable': [{'revision': revision, 'locations': [list(place) for place in sorted(locations)]}
                            for revision, locations in sorted(tally.items())]}
