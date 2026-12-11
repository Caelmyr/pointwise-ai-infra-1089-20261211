"""Verify the small documents used by box pickers and the comparison desk."""
from collections import defaultdict
import re

from ..observations import bag, get, name, stamp


def verified_receipt(raw):
    fields = {'object', 'kit', 'mark', 'outcome', 'box', 'reason', 'edition', 'kit_stamp', 'seal', 'reference'}
    if not isinstance(raw, dict) or raw.keys() != fields:
        raise ValueError('invalid receipt fields')
    for key in ('object', 'kit', 'mark', 'edition'):
        name(raw[key], key)
    token = raw['kit_stamp']
    if not isinstance(token, str) or re.fullmatch('[a-f0-9]{64}', token) is None:
        raise ValueError('invalid device fingerprint')
    reason = raw['reason']
    if raw['outcome'] == 'retrieve':
        name(raw['box'], 'drawer box')
        if reason == 'reference-match':
            name(raw['reference'], 'matching page')
        elif reason != 'printed-word' or raw['reference'] is not None:
            raise ValueError('retrieval lacked a recognized authority')
    elif raw['outcome'] == 'manual-comparison':
        if raw['reference'] is not None or raw['box'] is not None or reason not in ('mark-unlisted', 'reference-unresolved'):
            raise ValueError('pending slip contains a retrieval')
    else:
        raise ValueError('unknown receipt disposition')
    signed = {key: raw[key] for key in fields if key != 'seal'}
    if stamp(signed) != raw['seal']:
        raise ValueError('receipt does not match seal')
    return raw


def group_receipts(receipts):
    unique = {}
    for raw in bag(receipts, 'drawer receipts', 4096):
        result = verified_receipt(raw)
        key = result['kit'], result['object']
        if unique.setdefault(key, result) != result:
            raise ValueError('conflicting disposition for same object and kit')
    return unique


def runsheet(body):
    receipts = group_receipts(get(body, 'receipts'))
    picked = defaultdict(list)
    manual = []
    for (kit, parcel), result in sorted(receipts.items()):
        if result['outcome'] == 'retrieve':
            picked[result['box']].append({'kit': kit, 'object': parcel, 'seal': result['seal']})
        else:
            manual.append({'kit': kit, 'object': parcel, 'reason': result['reason']})
    return {'boxes': [{'bin': box, 'tickets': values} for box, values in sorted(picked.items())],
            'manual': manual, 'total': len(receipts)}


def review_authority(kit, receipts):
    """Identify which old scanner decisions can be explained from the carried kit alone."""
    leaves = {item['id']: item for item in kit['proofs']}
    findings = []
    for key, receipt in sorted(group_receipts(receipts).items()):
        if (receipt['kit'], receipt['edition'], receipt['kit_stamp']) != (kit['kit'], kit['revision'], kit['fingerprint']):
            state = 'foreign-kit'
        elif receipt['outcome'] == 'manual-comparison':
            state = 'pending'
        elif receipt['reason'] == 'printed-word':
            state = 'supported' if kit['words'].get(receipt['mark']) == [receipt['box']] else 'missing-word'
        else:
            page = leaves.get(receipt['reference'])
            if page is None:
                state = 'reference-absent'
            elif (page['mark'], page['box']) != (receipt['mark'], receipt['box']):
                state = 'reference-does-not-cover-box'
            else:
                state = 'supported'
        findings.append({'kit': key[0], 'object': key[1], 'authorized_by': state, 'receipt': receipt['seal']})
    return {'findings': findings, 'needs_archive_review': any(item['authorized_by'] not in ('supported', 'pending')
                                                              for item in findings)}
