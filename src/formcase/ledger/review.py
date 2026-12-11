"""Inspect the indexed ledger while using stable paging within a named traveling kit."""
from ..observations import get, name, whole
from ..plates import open_kit
from .exports import locked_kit, original


def receipt_page(archive, body):
    key = name(get(body, 'kit'), 'kit')
    kit = open_kit(archive.fetch('kit', '', key))
    first = body.get('after')
    if first is not None:
        name(first, 'page cursor')
        archive.fetch('retrieval', key, first)
    width = whole(body.get('limit', 50), 'page width', 1, 200)
    found = archive.page('retrieval', key, first or '', width+1)
    items = [original(record, locked_kit(archive, key, record)) for record in found[:width]]
    return {'kit': key, 'receipts': items, 'next': items[-1]['object'] if len(found) > width else None}


def store_review(archive):
    health = archive.integrity()
    return {'health': 'ok' if health==['ok'] else 'damaged', 'checks': health, 'records': archive.counts()}


def contact_sheet(archive, body):
    """Collect desk records by the original editions on a courier contact sheet."""
    from ..observations import bag

    catalogue = []
    seen = set()
    for note in bag(get(body, 'requests'), 'requested receipts'):
        designation = (name(get(note, 'kit'), 'kit'), name(get(note, 'object'), 'object'))
        if designation in seen:
            continue
        seen.add(designation)
        kit_id, transport = designation
        package = archive.find('kit', '', kit_id)
        document = archive.find('retrieval', kit_id, transport)
        if not package or not document:
            catalogue.append({'kit': kit_id, 'object': transport, 'state': 'absent'})
        else:
            receipt = original(document, locked_kit(archive, kit_id, document))
            catalogue.append({'kit': kit_id, 'object': transport, 'state': 'present', 'receipt': receipt})
    return {'records': catalogue, 'absent': sum(item['state']=='absent' for item in catalogue)}
