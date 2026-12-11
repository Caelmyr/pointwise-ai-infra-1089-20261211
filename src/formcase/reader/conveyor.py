"""Reconcile the physical transfer sheet with the last locked drawer receipts."""
from ..observations import bag, get, name
from .receipts import group_receipts


def check_transfers(body):
    authorized = group_receipts(get(body, 'receipts'))
    handover = {}
    for item in bag(get(body, 'scanned'), 'physical transfer rows', 4096):
        identity = name(get(item, 'transfer'), 'transfer ticket')
        route = (name(get(item, 'kit'), 'kit'), name(get(item, 'object'), 'object'), name(get(item, 'box'), 'box'))
        if handover.setdefault(identity, route) != route:
            raise ValueError('handover retry refers to different physical object')
    actual = {}
    collisions = []
    for kit, obj, box in handover.values():
        key = kit, obj
        if key in actual and actual[key] != box:
            collisions.append({'kit': kit, 'object': obj, 'boxes': sorted({box, actual[key]})})
        actual[key] = box
    dispositions = []
    for kit, obj in sorted(authorized.keys() | actual.keys()):
        reported = actual.get((kit, obj))
        anticipated = authorized.get((kit, obj))
        if anticipated is None:
            state = 'unlisted-transfer'
        elif anticipated['outcome'] != 'retrieve':
            state = 'blocked' if reported else 'held-at-desk'
        elif reported is None:
            state = 'waiting-for-pick'
        elif anticipated['box'] != reported:
            state = 'wrong-box'
        else:
            state = 'accepted'
        dispositions.append({'kit': kit, 'object': obj, 'state': state, 'actual_box': reported,
                             'expected_box': anticipated['box'] if anticipated else None})
    return {'objects': dispositions, 'conflicting_boxes': collisions}


def review_queue(body):
    records = group_receipts(get(body, 'receipts'))
    rack = []
    for (kit, identity), work in sorted(records.items()):
        if work['outcome'] != 'manual-comparison':
            continue
        rack.append({'kit': kit, 'object': identity, 'mark': work['mark'], 'edition': work['edition'],
                     'reason': work['reason'],
                     'instruction': ('add-word-page' if work['reason'] == 'mark-unlisted'
                                     else 'add-reference-page')})
    return {'remaining': len(rack), 'rack': rack}


def finding_priority(body):
    """Retain outstanding comparison requests when a paper docket is retransmitted."""
    confirmed = review_queue(body)['rack']
    expected = {(row['kit'], row['object']): row for row in confirmed}
    roster = {}
    for item in bag(get(body, 'docket'), 'paper comparison docket', 4096):
        slot = name(get(item, 'docket'), 'docket label')
        kit = name(get(item, 'kit'), 'kit identity')
        obj = name(get(item, 'object'), 'object identity')
        if roster.setdefault(slot, (kit, obj)) != (kit, obj):
            raise ValueError('comparison docket was reused for a different object')
    mapped = {}
    outside = []
    for slot, key in sorted(roster.items()):
        if key in expected:
            mapped.setdefault(key, []).append(slot)
        else:
            outside.append({'docket': slot, 'kit': key[0], 'object': key[1]})
    remaining = [dict(row, docket=mapped.get(key, [])) for key, row in sorted(expected.items())]
    return {'remaining': remaining, 'foreign_or_completed': outside}
