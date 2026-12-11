"""Seal one offline edition while checking what its pocket can actually carry."""
from fractions import Fraction
import re

from ..markers import verified_proof
from ..observations import bag, get, name, stamp, whole


def box_space(body):
    if not isinstance(body, dict) or not 1 <= len(body) <= 256:
        raise ValueError('invalid seed word list')
    codes = {}
    for mark, boxes in body.items():
        name(mark, 'seed mark')
        route = sorted(name(box, 'box') for box in bag(boxes, 'known locations', 8))
        if not route or len(route) != len(set(route)):
            raise ValueError('invalid set of boxes')
        codes[mark] = route
    return codes


def prepare(body):
    model = get(body, 'calibration')
    revision = name(get(model, 'revision'), 'edition')
    issued = name(get(body, 'kit'), 'kit identity')
    probe = get(model, 'coverage_gap')
    if probe is not None and not isinstance(probe, str):
        raise ValueError('invalid coverage gap')
    try:
        gap = Fraction(probe) if probe is not None else None
    except (ValueError, ZeroDivisionError, TypeError) as failure:
        raise ValueError('invalid coverage gap') from failure
    if gap is not None and not 0 <= gap <= 1:
        raise ValueError('invalid coverage gap')
    if gap is None or gap > Fraction(1, 4):
        return {'state': 'blocked', 'revision': revision, 'kit': issued, 'gap': probe}
    room = whole(get(body, 'slots'), 'available expansion pages', 0, 32)
    base = box_space(get(body, 'base'))
    added = box_space(body['words']) if body.get('words') else {}
    proofs = [verified_proof(item) for item in bag(get(body, 'proofs'), 'packed reference leaves', 32)]
    if len(added) + len(proofs) > room:
        raise ValueError('pocket cannot carry these pages')
    if added.keys() & base.keys():
        raise ValueError('word page reuses a seed mark')
    roster = get(model, 'marks')
    if not isinstance(roster, dict):
        raise ValueError('invalid witnessed mark counts')
    if any(whole(roster.get(word, 0), 'mark sightings', high=10**12) < 2 for word in added.keys() | base.keys()):
        raise ValueError('word missing confirmed repeat sightings')
    words = dict(base, **added)
    identifiers = set()
    for item in proofs:
        if item['id'] in identifiers or item['revision'] != revision or item['box'] not in words.get(item['mark'], ()):
            raise ValueError('reference does not belong to this edition and box list')
        identifiers.add(item['id'])
    fingerprint = get(model, 'stamp')
    if not isinstance(fingerprint, str) or re.fullmatch('[0-9a-f]{64}', fingerprint) is None:
        raise ValueError('invalid calibration stamp')
    result = {'kit': issued, 'revision': revision, 'calibration': fingerprint,
              'gap': str(gap), 'words': words, 'proofs': sorted(proofs, key=lambda item: item['id']),
              'slots': room, 'used': len(added)+len(proofs)}
    return {'state': 'packed', 'kit': dict(result, fingerprint=stamp(result))}
