"""Track unfamiliar marks in genuinely independent qualification crops."""
from collections import Counter
from fractions import Fraction

from ..observations import CropBook, get, name, whole


def qualify(body):
    training = get(body, 'reference')
    current = name(get(training, 'revision'), 'edition')
    marks = get(training, 'marks')
    if not isinstance(marks, dict):
        raise ValueError('invalid model vocabulary')
    catalog = {name(mark, 'model mark'): whole(weight, 'mark support', 1, 10**12) for mark, weight in marks.items()}
    book = CropBook.receive(get(body, 'samples'))
    if book.revision != current:
        raise ValueError('qualification describes a different kit edition')
    checked = Counter()
    held_only = Counter()
    for item in book.contents():
        if item.revision == current and item.state == 'qualification':
            checked[item.station] += item.count
            if item.mark not in catalog:
                held_only[item.station] += item.count
    return {'edition': current, 'stamp': book.mark(), 'qualifications': [
        {'station': key, 'seen': count, 'unfamiliar': held_only[key],
         'unfamiliar_share': str(Fraction(held_only[key], count))}
        for key, count in sorted(checked.items())], 'state': 'checked' if checked else 'unsupported'}


def support_delta(body):
    before = get(get(body, 'before'), 'marks')
    after = get(get(body, 'after'), 'marks')
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError('compare two known vocabularies')
    altered = []
    for mark in sorted(before.keys() & after.keys()):
        b, a = whole(before[mark], 'prior mark count', 1, 10**12), whole(after[mark], 'next mark count', 1, 10**12)
        if b != a:
            altered.append({'mark': mark, 'before': b, 'after': a})
    return {'new_marks': sorted(after.keys() - before.keys()), 'lost_marks': sorted(before.keys() - after.keys()),
            'changed': altered}


def verify_request(body):
    """Mark requested reenrolments lacking distinct repeat captures at any station."""
    from ..observations import bag

    item = CropBook.receive(get(body, 'sample'))
    requests = bag(get(body, 'wanted'), 'requested marks')
    if not requests:
        raise ValueError('request at least one mark')
    requirements = {}
    for row in requests:
        symbol = name(get(row, 'mark'), 'requested mark')
        needed = whole(get(row, 'required'), 'required repeat captures', 1)
        if requirements.setdefault(symbol, needed) != needed:
            raise ValueError('conflicting re-enrolment requirements')
    evidence = {symbol: [] for symbol in requirements}
    for observation in item.contents():
        if item.valid(observation) and observation.mark in evidence:
            evidence[observation.mark].append(observation.capture)
    return {'edition': item.revision, 'requirements': [
        {'mark': mark, 'needed': count, 'captures': evidence[mark], 'eligible': len(evidence[mark]) >= count}
        for mark, count in sorted(requirements.items())]}
