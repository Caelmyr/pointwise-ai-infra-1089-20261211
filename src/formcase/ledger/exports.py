"""Bundle a kit and its original retrieval receipts for a curator receiving courier records."""
from ..observations import bag, get, name, stamp
from ..plates import open_kit
from ..reader import verified_receipt


def locked_kit(archive, kit_id, record=None):
    """Return the card a record was actually scanned under.

    The ledger stores the carried card with every ticket, so a later swap,
    archived master page or restart cannot re-authorize an old ticket under a
    different card.
    """
    if record is not None and record.get('kit'):
        return open_kit(record['kit'])
    return open_kit(archive.fetch('kit', '', kit_id))


def original(record, kit):
    receipt = verified_receipt(get(record, 'receipt'))
    reading = get(record, 'reading')
    if (receipt['kit'], receipt['edition'], receipt['kit_stamp']) != (kit['kit'], kit['revision'], kit['fingerprint']):
        raise ValueError('receipt belongs to another traveling kit')
    for field in ('kit', 'object', 'mark'):
        if receipt[field] != get(reading, field):
            raise ValueError('receipt and reading describe different physical objects')
    return receipt


def export(archive, kit_id):
    kit = open_kit(archive.fetch('kit', '', kit_id))
    records = archive.branch('retrieval', kit_id)
    for record in records:
        original(record, locked_kit(archive, kit_id, record))
    envelope = {'kit': kit, 'records': records}
    return dict(envelope, stamp=stamp(envelope))


def review_export(body):
    kit = open_kit(get(body, 'kit'))
    handover = bag(get(body, 'records'), 'records in transport', 4096)
    if get(body, 'stamp') != stamp({'kit': kit, 'records': handover}):
        raise ValueError('retrieval mailbag was changed')
    records = {}
    for raw in handover:
        carried = open_kit(raw['kit']) if raw.get('kit') else kit
        item = original(raw, carried)
        if records.setdefault(item['object'], item) != item:
            raise ValueError('mailbag gives conflicting routes for one physical object')
    return {'kit': kit['kit'], 'retrieved': sorted(identity for identity, item in records.items() if item['box']),
            'manual': sorted(identity for identity, item in records.items() if item['box'] is None)}


def compare_mail(body):
    old = get(body, 'before')
    new = get(body, 'after')
    first, last = review_export(old), review_export(new)
    if first['kit'] != last['kit']:
        raise ValueError('can only compare on one original kit')
    a = {row['reading']['object']: row['receipt']['seal'] for row in old['records']}
    b = {row['reading']['object']: row['receipt']['seal'] for row in new['records']}
    return {'kit': first['kit'], 'new': sorted(b.keys()-a.keys()), 'lost': sorted(a.keys()-b.keys()),
            'changed': sorted(key for key in a.keys() & b.keys() if a[key] != b[key])}


def collect(archive, body):
    ids = [name(key, 'kit identity') for key in bag(get(body, 'kits'), 'courier inventory')]
    summaries = []
    for kit in sorted(set(ids)):
        item = export(archive, kit)
        reviewed = review_export(item)
        summaries.append({'kit': kit, 'manifest': item['stamp'], 'retrieved': len(reviewed['retrieved']),
                          'waiting': len(reviewed['manual'])})
    return {'kits': summaries, 'total_waiting': sum(row['waiting'] for row in summaries)}
