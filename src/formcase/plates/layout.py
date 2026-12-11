"""Compare card contents and find which drawer locations lose support on a swap."""
from ..observations import bag, get, name
from .mailbag import open_kit


def card_diff(body):
    old = open_kit(get(body, 'earlier'))
    new = open_kit(get(body, 'later'))
    old_words, new_words = old['words'], new['words']
    old_proofs = {page['id']: page['stamp'] for page in old['proofs']}
    new_proofs = {page['id']: page['stamp'] for page in new['proofs']}
    replaced = [{'mark': mark, 'before': old_words[mark], 'after': new_words[mark]}
                for mark in sorted(old_words.keys() & new_words.keys()) if old_words[mark] != new_words[mark]]
    return {'earlier': old['kit'], 'later': new['kit'], 'same_stamp': old['calibration'] == new['calibration'],
            'gone': sorted(old_words.keys() - new_words.keys()), 'new': sorted(new_words.keys() - old_words.keys()),
            'replaced': replaced, 'lost_leaves': sorted(old_proofs.keys() - new_proofs.keys()),
            'added_leaves': sorted(new_proofs.keys() - old_proofs.keys()),
            'changed_leaves': sorted(key for key in old_proofs.keys() & new_proofs.keys() if old_proofs[key] != new_proofs[key])}


def workstation_card(body):
    kit = open_kit(get(body, 'kit'))
    work = bag(get(body, 'marks'), 'desk tags')
    marks = [name(mark, 'marked object') for mark in work]
    desk = []
    for mark in marks:
        bins = kit['words'].get(mark, [])
        pages = [leaf['id'] for leaf in kit['proofs'] if leaf['mark'] == mark]
        status = 'unlisted' if not bins else 'direct' if len(bins) == 1 else 'reference-needed'
        desk.append({'mark': mark, 'bins': bins, 'pages': pages, 'procedure': status})
    return {'kit': kit['kit'], 'edition': kit['revision'], 'free_slots': kit['slots'] - kit['used'],
            'instructions': desk}
