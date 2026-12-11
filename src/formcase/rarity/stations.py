"""Diagnose the prevalence of already selected marks at each imaging station."""
from collections import defaultdict
from fractions import Fraction

from ..observations import CropBook, bag, get, name, whole
from .missing import tallies


def by_station(body):
    book = CropBook.receive(get(body, 'capture_book'))
    chosen = [name(symbol, 'requested mark') for symbol in bag(get(body, 'marks'), 'marks for review')]
    if len(set(chosen)) != len(chosen):
        raise ValueError('each comparison mark must be requested once')
    exposed = defaultdict(list)
    for row in book.contents():
        exposed[row.station]
        if book.valid(row):
            exposed[row.station].append(row)
    findings = []
    for label, rows in sorted(exposed.items()):
        counts = tallies(rows)
        amount = sum(counts.values())
        fractions = {mark: str(Fraction(counts[mark], amount)) if amount else None for mark in chosen}
        findings.append({'station': label, 'sightings': amount, 'shares': fractions,
                         'unseen_requested': sorted(mark for mark in chosen if not counts[mark])})
    return {'revision': book.revision, 'stamp': book.mark(), 'stations': findings}


def station_changes(body):
    prior = by_station(get(body, 'previous'))
    after = by_station(get(body, 'current'))
    early = {row['station']: row for row in prior['stations']}
    later = {row['station']: row for row in after['stations']}
    compared = []
    for key in sorted(early.keys() | later.keys()):
        if key not in early or key not in later:
            compared.append({'station': key, 'state': 'arrived' if key in later else 'lost'})
            continue
        before, current = early[key], later[key]
        delta = {}
        for mark in sorted(before['shares'].keys() & current['shares'].keys()):
            a, b = before['shares'][mark], current['shares'][mark]
            delta[mark] = str(Fraction(b)-Fraction(a)) if a is not None and b is not None else None
        compared.append({'station': key, 'state': 'compared', 'share_change': delta,
                         'sighting_change': current['sightings']-before['sightings']})
    return {'before': prior['revision'], 'after': after['revision'], 'stations': compared}


def exposed_marks(body):
    target = name(get(body, 'edition'), 'edition')
    book = CropBook.receive(get(body, 'capture_book'))
    threshold = whole(get(body, 'needed'), 'minimum stations per mark', 1)
    if target != book.revision:
        raise ValueError('fixture request names a different benchmark edition')
    requested = bag(get(body, 'chosen'), 'selected marks')
    pairs = {name(symbol, 'selected mark'): set() for symbol in requested}
    if len(pairs) != len(requested):
        raise ValueError('duplicated mark in station support request')
    for row in book.contents():
        if book.valid(row) and row.mark in pairs:
            pairs[row.mark].add(row.station)
    return {'revision': target, 'marks': [{'mark': mark, 'total_stations': len(sites),
                                           'adequate': len(sites) >= threshold, 'stations': sorted(sites)}
                                          for mark, sites in sorted(pairs.items())]}
