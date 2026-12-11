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
    """Merge the whole edition before counting marks seen exactly once.

    File layout is transport only: a capture repeated across slices must not
    turn one witness into two.  Per-file and per-station figures remain as
    diagnostics, but never drive the coverage gap.
    """
    book = CropBook.receive(body)
    tokens = Counter()
    fragments = []
    stations = {}
    for name, rows in book.chunks:
        live = [row for row in rows if book.valid(row)]
        local = tallies(live)
        fragments.append({'file': name, 'sightings': sum(local.values()),
                          'one_seen': sum(count == 1 for count in local.values())})
        tokens.update(local)
        for row in live:
            stations.setdefault(row.station, Counter())[row.mark] += row.count
    seen = sum(tokens.values())
    single = sum(count == 1 for count in tokens.values())
    missing = str(Fraction(single, seen)) if seen else None
    views = [{'station': station, 'sightings': sum(seen_here.values()),
              'one_seen': sum(count == 1 for count in seen_here.values()),
              'marks': dict(sorted(seen_here.items()))}
             for station, seen_here in sorted(stations.items())]
    return {'revision': book.revision, 'stamp': book.mark(), 'sightings': seen, 'one_seen': single,
            'coverage_gap': missing, 'marks': dict(sorted(tokens.items())), 'fragments': fragments,
            'stations': views}
