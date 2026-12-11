"""Operate the proof archive and the field kit receiving desk."""
from ..ledger import ChangedKey, collect, compare_mail, contact_sheet, export, locked_kit, original, receipt_page, review_export, store_review
from ..markers import (binder, binder_get, check_sheet, classify_changes, lost_references, on_demand, overlaps, reference,
                       ticket, trial)
from ..observations import difference, get, name, shipment, station_quota, trace
from ..plates import card_diff, compile_card, courier, courier_pick, open_kit, prepare, workstation_card
from ..rarity import by_station, exposed_marks, outline, qualify, station_changes, support_delta, verify_request
from ..reader import check_transfers, finding_priority, locate, review_authority, review_queue, runsheet


def stage(book, body):
    page = reference(body)
    return book.store('reference', page['revision'], page['id'], page)


def compile_kit(book, body):
    """Normal card-building entrance: batch + candidates + forecast in, sealed plan out.

    Frozen per-kit records keep each card's own batch report, so a whole log
    and an uneven slice of the same log seal identical card content and plan
    even though their per-file diagnostics differ.
    """
    result = compile_card(body, book.branch('reference', name(get(get(body, 'shipment'), 'revision'),
                                                                 'edition')))
    if result['state'] == 'packed':
        kit = result['kit']
        for page in kit['proofs']:
            if book.fetch('reference', kit['revision'], page['id']) != page:
                raise ValueError('packed reference differs from master page')
        book.store('kit', '', kit['kit'], kit)
        book.store('plan', '', kit['kit'], result['plan'])
        book.store('batch', kit['kit'], kit['revision'], result['diagnostics'])
    return result


def pack(book, body):
    result = prepare(body)
    if result['state'] == 'packed':
        kit = result['kit']
        for page in kit['proofs']:
            if book.fetch('reference', kit['revision'], page['id']) != page:
                raise ValueError('packed reference differs from master page')
        book.store('kit', '', kit['kit'], kit)
    return result


def show_plan(boxes, body):
    """Read back the sealed selection and the batch report it was built on."""
    kit = boxes.fetch('kit', '', name(get(body, 'kit'), 'kit'))
    return {'kit': kit['kit'], 'plan': boxes.fetch('plan', '', kit['kit']),
            'batch': boxes.fetch('batch', kit['kit'], kit['revision'])}


def issue(boxes, body):
    """Issue one locked ticket; retries always return the originally locked one.

    The decision uses the card carried at this moment, and the record seals
    that card.  Later card swaps, archived master pages or restarts read the
    old ticket back through the stored card, not the replacement card.
    """
    item = ticket(body)
    kit = open_kit(boxes.fetch('kit', '', item['kit']))
    old = boxes.find('retrieval', item['kit'], item['object'])
    if old is not None:
        if old['reading'] != item:
            raise ChangedKey('object already handled with a different reading')
        locked = old.get('kit')
        return original(old, open_kit(locked) if locked else kit)
    decided = locate(kit, item)
    boxes.store('retrieval', item['kit'], item['object'],
                {'reading': item, 'receipt': decided, 'kit': kit})
    return decided


def receipt(boxes, body):
    kit_name = name(get(body, 'kit'), 'kit')
    identity = name(get(body, 'object'), 'object')
    open_kit(boxes.fetch('kit', '', kit_name))
    record = boxes.fetch('retrieval', kit_name, identity)
    sealed = open_kit(record['kit']) if record.get('kit') else open_kit(boxes.fetch('kit', '', kit_name))
    return original(record, sealed)


def floor(boxes, body):
    kit = name(get(body, 'kit'), 'kit')
    sealed = open_kit(boxes.fetch('kit', '', kit))
    records = [original(item, locked_kit(boxes, kit, item)) for item in boxes.branch('retrieval', kit)]
    return {'kit': kit, 'retrieved': sum(row['outcome'] == 'retrieve' for row in records),
            'held': sum(row['outcome'] == 'manual-comparison' for row in records), 'receipts': records}


def show_kit(boxes, body):
    return open_kit(boxes.fetch('kit', '', name(get(body, 'kit'), 'kit')))


def edition_pages(boxes, body):
    edition = name(get(body, 'edition'), 'reference edition')
    return binder({'leaves': boxes.branch('reference', edition)})


def export_kit(boxes, body):
    return export(boxes, name(get(body, 'kit'), 'kit'))


def audit_basis(boxes, body):
    kit = show_kit(boxes, body)
    documented = [original(record, locked_kit(boxes, kit['kit'], record))
                  for record in boxes.branch('retrieval', kit['kit'])]
    return review_authority(kit, documented)


MODIFY = {'stage': stage, 'pack': pack, 'compile-kit': compile_kit, 'scan': issue}
VIEW = {'read': receipt, 'floor': floor, 'kit': show_kit, 'kit-plan': show_plan, 'edition-pages': edition_pages,
        'mailbag': export_kit, 'receipts': receipt_page, 'basis-check': audit_basis, 'courier-log': collect,
        'contact-sheet': contact_sheet, 'archive-health': lambda boxes, _: store_review(boxes)}
INDEPENDENT = {'fit': outline, 'intake': shipment, 'intake-diff': difference, 'trace': trace,
               'station-quotas': station_quota, 'station-shares': by_station, 'station-diff': station_changes,
               'station-support': exposed_marks, 'qualify': qualify, 'support-diff': support_delta,
               're-enrolment': verify_request, 'reference-trial': trial, 'reference-overlap': overlaps,
               'binder': binder, 'binder-get': binder_get, 'reference-diff': classify_changes,
               'reference-requests': on_demand, 'reference-loss': lost_references, 'printer-check': check_sheet,
               'kit-courier': courier, 'kit-courier-get': courier_pick, 'kit-diff': card_diff,
               'kit-instructions': workstation_card, 'pick-sheet': runsheet, 'transfer-check': check_transfers,
               'manual-review': review_queue, 'docket': finding_priority, 'review-mailbag': review_export,
               'compare-mailbags': compare_mail}
ACTIONS = tuple(sorted(MODIFY.keys() | VIEW.keys() | INDEPENDENT.keys()))


def act(shelves, action, body):
    if not isinstance(body, dict):
        raise ValueError('operation expects an object')
    operation = INDEPENDENT.get(action)
    if operation is not None:
        return operation(body)
    handler = MODIFY.get(action) or VIEW.get(action)
    if handler is None:
        raise ValueError('desk action is not supported')
    with shelves.session(write=action in MODIFY) as boxes:
        return handler(boxes, body)
