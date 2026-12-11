"""Verify, inventory and export locked releases of portable catalog cards."""
from fractions import Fraction
import re

from ..markers import verified_proof
from ..observations import bag, get, name, stamp, whole
from .card import box_space

CARD_FIELDS = {'kit', 'revision', 'calibration', 'gap', 'words', 'proofs', 'slots', 'used', 'fingerprint'}


def open_kit(raw):
    if not isinstance(raw, dict) or raw.keys() != CARD_FIELDS:
        raise ValueError('invalid field kit contents')
    fields = {item: raw[item] for item in CARD_FIELDS if item != 'fingerprint'}
    name(fields['kit'], 'kit identity')
    revision = name(fields['revision'], 'revision')
    token = fields['calibration']
    if not isinstance(token, str) or re.fullmatch('[0-9a-f]{64}', token) is None:
        raise ValueError('invalid calibration imprint')
    try:
        gap = Fraction(fields['gap']) if isinstance(fields['gap'], str) else None
    except (ZeroDivisionError, ValueError) as failure:
        raise ValueError('invalid packed gap') from failure
    if gap is None or not 0 <= gap <= Fraction(1, 4) or fields['gap'] != str(gap):
        raise ValueError('invalid packed gap')
    slots = whole(fields['slots'], 'pocket slots', 0, 32)
    used = whole(fields['used'], 'used pages', 0, slots)
    open_words = box_space(fields['words'])
    if open_words != fields['words']:
        raise ValueError('word deck is not canonical')
    known = set()
    pages = bag(fields['proofs'], 'proof pages', 32)
    for item in pages:
        page = verified_proof(item)
        if page != item or page['id'] in known or page['revision'] != revision or page['box'] not in open_words.get(page['mark'], ()):
            raise ValueError('illegitimate reference inside the kit')
        known.add(page['id'])
    if len(pages) > used or pages != sorted(pages, key=lambda record: record['id']):
        raise ValueError('reference pages disagree with pocket inventory')
    if stamp(fields) != raw['fingerprint']:
        raise ValueError('kit fingerprint mismatch')
    return raw


def courier(body):
    sealed = {}
    for record in bag(get(body, 'kits'), 'field kit mailer'):
        kit = open_kit(record)
        key = kit['kit']
        if sealed.setdefault(key, kit) != kit:
            raise ValueError(f'conflicting kit {key} in mailer')
    manifest = [sealed[key] for key in sorted(sealed)]
    return {'kits': manifest, 'stamp': stamp(manifest)}


def courier_pick(body):
    envelope = courier(body)
    if envelope['stamp'] != get(body, 'stamp'):
        raise ValueError('kit shipment is incomplete')
    choice = name(get(body, 'kit'), 'kit')
    sealed = next((record for record in envelope['kits'] if record['kit'] == choice), None)
    return {'kit': choice, 'ready': sealed is not None, 'contents': sealed}
