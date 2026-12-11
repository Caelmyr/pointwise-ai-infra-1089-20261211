"""Estimate gaps in the captured vocabulary for a kit edition."""
from collections import Counter
from fractions import Fraction

from ..observations import CropBook


def tallies(rows):
    tokens = Counter()
    for row in rows:
        tokens[row.mark] += row.count
    return tokens


def outline(body):
    book = CropBook.receive(body)
    tokens = Counter()
    singleton_total = 0
    fragments = []
    for name, rows in book.chunks:
        local = tallies(row for row in rows if book.valid(row))
        single = sum(count == 1 for count in local.values())
        mass = sum(local.values())
        fragments.append({'file': name, 'sightings': mass, 'one_seen': single})
        singleton_total += single
        tokens.update(local)
    seen = sum(tokens.values())
    missing = str(Fraction(singleton_total, seen)) if seen else None
    return {'revision': book.revision, 'stamp': book.mark(), 'sightings': seen, 'one_seen': singleton_total,
            'coverage_gap': missing, 'marks': dict(sorted(tokens.items())), 'fragments': fragments}
