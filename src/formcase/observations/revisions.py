"""Attribute every uncounted crop to a review reason and a real intake file."""
from collections import Counter

from .forms import bag, get, name
from .load import CropBook


def exclusion(book, row):
    if row.revision != book.revision:
        return 'other-edition'
    if row.state != 'confirmed':
        return row.state
    return 'counted'


def shipment(body):
    book = CropBook.receive(body)
    groups = Counter()
    files = []
    for file, exposures in book.chunks:
        reasons = Counter(exclusion(book, row) for row in exposures)
        groups.update(reasons)
        files.append({'file': file, 'distinct': len(exposures), 'counted': reasons['counted'], 'exclusions': reasons})
    return {'revision': book.revision, 'stamp': book.mark(), 'replays': book.redelivery,
            'files': files, 'states': groups}


def trace(body):
    book = CropBook.receive(get(body, 'shipment'))
    chosen = [name(entry, 'capture') for entry in bag(get(body, 'captures'), 'capture keys')]
    locations = {}
    for file, exposures in book.chunks:
        for row in exposures:
            key = row.capture, row.revision
            locations[key] = {'file': file, 'state': exclusion(book, row), 'source': row.package()}
    details = []
    for capture in chosen:
        candidates = [entry for (name_, _), entry in sorted(locations.items()) if name_ == capture]
        details.append({'capture': capture, 'matches': candidates})
    return {'records': details, 'stamp': book.mark()}


def difference(body):
    previous = CropBook.receive(get(body, 'previous'))
    current = CropBook.receive(get(body, 'current'))
    first = {(row.revision, row.capture): row for row in previous.contents()}
    latter = {(row.revision, row.capture): row for row in current.contents()}
    revised = []
    for key in sorted(first.keys() & latter.keys()):
        before, after = first[key].package(), latter[key].package()
        if before != after:
            revised.append({'revision': key[0], 'capture': key[1],
                            'changed': [key for key in before if before[key] != after[key]]})
    return {'old': previous.mark(), 'new': current.mark(), 'revised': revised,
            'arrived': [list(key) for key in sorted(latter.keys() - first.keys())],
            'absent': [list(key) for key in sorted(first.keys() - latter.keys())]}
