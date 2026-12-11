"""Compile a normal offline card from a whole capture batch and a desk forecast.

The curator supplies the card number, the edition's capture batch, fixed seed
words, candidate expansion words, calibrated reference pages, the pocket size
and the objects the desk actually expects to register.  This module decides
which pages physically travel: only candidates with confirmed repeat support
and a predicted use are carried, every added word or page costs one full
pocket slot, and the evidence plus the discarded alternatives are sealed with
the plan.

The policy is deliberate and stable: when a word page and a reference page
each resolve one forecast object, the word page wins because a single-box
printed word needs no optical authority.  The other object stays on the
comparison rack and its ticket records the missing page.  Swapping the policy
would swap those two outcomes; the sealed plan states which one was used.
"""
from fractions import Fraction

from ..markers import pattern, verified_proof
from ..observations import bag, get, name, stamp, whole
from ..rarity import outline
from .card import box_space, prepare

POLICY = 'direct-word-first'
THRESHOLD = '1/4'


def _readings(items):
    forecast = []
    for row in bag(items, 'forecast readings', 256):
        forecast.append({'object': name(get(row, 'object'), 'object'),
                         'mark': name(get(row, 'mark'), 'mark'),
                         'observed': pattern(row['observed']) if row.get('observed') is not None else None})
    return forecast


def _resolve(words, proofs, reading):
    """Apply exactly the carried-card rule; the master archive has no say."""
    boxes = words.get(reading['mark'])
    if not boxes:
        return {'outcome': 'manual-comparison', 'reason': 'mark-unlisted', 'box': None, 'reference': None}
    if len(boxes) == 1:
        return {'outcome': 'retrieve', 'reason': 'printed-word', 'box': boxes[0], 'reference': None}
    if reading['observed'] is None:
        return {'outcome': 'manual-comparison', 'reason': 'reference-unresolved', 'box': None, 'reference': None}
    hits = [leaf for leaf in proofs
            if leaf['mark'] == reading['mark'] and leaf['box'] in boxes
            and leaf['pattern'] == reading['observed']]
    chosen = sorted({leaf['box'] for leaf in hits})
    if len(chosen) != 1:
        return {'outcome': 'manual-comparison', 'reason': 'reference-unresolved', 'box': None, 'reference': None}
    leaf = min((item for item in hits if item['box'] == chosen[0]), key=lambda item: item['id'])
    return {'outcome': 'retrieve', 'reason': 'reference-match', 'box': chosen[0], 'reference': leaf['id']}


def _outcomes(words, proofs, readings):
    return [_resolve(words, proofs, reading) for reading in readings]


def _retrieved(outcomes):
    return sum(row['outcome'] == 'retrieve' for row in outcomes)


def _apply(words, carried, basis, steps, pools):
    trial_words, trial_pages = dict(words), list(carried)
    trial_basis = list(basis)
    for kind, value in steps:
        if kind == 'word':
            detail = pools['words'][value]
            trial_words[value] = list(detail['boxes'])
            trial_basis.append({'kind': 'word', 'mark': value,
                                'support': detail['support'], 'boxes': list(detail['boxes'])})
        else:
            page = pools['pages'][value]
            if page['box'] not in trial_words.get(page['mark'], ()):
                return None
            trial_pages.append(page)
            trial_basis.append({'kind': 'proof', 'id': page['id'], 'mark': page['mark'],
                                'box': page['box'], 'revision': page['revision'],
                                'page_stamp': page['stamp']})
    return trial_words, trial_pages, trial_basis


def _moves(pools, words, carried):
    taken = {page['id'] for page in carried}
    options = []
    for mark, detail in sorted(pools['words'].items()):
        if mark not in words:
            options.append((('word', mark),))
            for page in sorted(pools['pages'].values(), key=lambda item: item['id']):
                if page['mark'] == mark and page['box'] in detail['boxes'] and page['id'] not in taken:
                    options.append((('word', mark), ('proof', page['id'])))
    for page in sorted(pools['pages'].values(), key=lambda item: item['id']):
        if page['id'] not in taken:
            options.append((('proof', page['id']),))
    return options


def compile_card(body, library=()):
    """Select, validate and seal one card.

    ``library`` is a sequence of staged reference records (already signed) or
    signed pages supplied directly; leaves named by id in ``proofs`` are looked
    up there.
    """
    issued = name(get(body, 'kit'), 'kit identity')
    fitted = outline(get(body, 'shipment'))
    revision = fitted['revision']
    base = box_space(get(body, 'base'))
    candidates = box_space(body['words']) if body.get('words') else {}
    if candidates.keys() & base.keys():
        raise ValueError('word page reuses a seed mark')
    slots = whole(get(body, 'slots'), 'available expansion pages', 0, 32)
    readings = _readings(body.get('readings', []))

    staged = {}
    for item in library:
        page = verified_proof(item)
        staged[(page['revision'], page['id'])] = page
    offered = {}
    for raw in bag(get(body, 'proofs'), 'available reference leaves', 32):
        if isinstance(raw, str):
            page = staged.get((revision, name(raw, 'reference leaf')))
            if page is None:
                raise ValueError(f'reference leaf {raw} is not staged')
        else:
            page = verified_proof(raw)
        if page['revision'] != revision:
            raise ValueError('reference does not belong to this edition')
        offered[(page['revision'], page['id'])] = page

    gap = fitted['coverage_gap']
    diagnostics = {'revision': revision, 'stamp': fitted['stamp'], 'sightings': fitted['sightings'],
                   'one_seen': fitted['one_seen'], 'coverage_gap': gap, 'threshold': THRESHOLD,
                   'files': fitted['fragments'], 'stations': fitted['stations']}
    if gap is None:
        return {'state': 'blocked', 'kit': issued, 'reason': 'unknown-coverage', 'diagnostics': diagnostics}
    if Fraction(gap) > Fraction(THRESHOLD):
        return {'state': 'blocked', 'kit': issued, 'reason': 'coverage-gap', 'diagnostics': diagnostics}

    wanted = {reading['mark'] for reading in readings}
    witness = fitted['marks']
    word_pool, words_rejected = {}, []
    for mark, boxes in sorted(candidates.items()):
        support = whole(witness.get(mark, 0), 'mark sightings', high=10**12)
        if support < 2:
            words_rejected.append({'kind': 'word', 'mark': mark, 'reason': 'missing-confirmed-support',
                                   'support': support})
        elif mark not in wanted:
            words_rejected.append({'kind': 'word', 'mark': mark, 'reason': 'no-predicted-reading',
                                   'support': support})
        else:
            word_pool[mark] = {'boxes': boxes, 'support': support}

    page_pool, pages_rejected = {}, []
    for page in sorted(offered.values(), key=lambda item: item['id']):
        support = base.get(page['mark']) or word_pool.get(page['mark'], {}).get('boxes')
        if support is None:
            pages_rejected.append({'kind': 'proof', 'id': page['id'], 'mark': page['mark'],
                                   'reason': 'mark-not-carried'})
        elif page['box'] not in support:
            pages_rejected.append({'kind': 'proof', 'id': page['id'], 'mark': page['mark'],
                                   'reason': 'box-not-supported'})
        elif page['mark'] not in wanted:
            pages_rejected.append({'kind': 'proof', 'id': page['id'], 'mark': page['mark'],
                                   'reason': 'no-predicted-reading'})
        else:
            page_pool[page['id']] = page

    pools = {'words': word_pool, 'pages': page_pool}
    words, carried, basis, budget = dict(base), [], [], slots
    while True:
        current = _retrieved(_outcomes(words, carried, readings))
        best = None
        for steps in _moves(pools, words, carried):
            applied = _apply(words, carried, basis, steps, pools)
            if applied is None or len(steps) > budget:
                continue
            trial_words, trial_pages, trial_basis = applied
            gained = _retrieved(_outcomes(trial_words, trial_pages, readings)) - current
            if gained <= 0:
                continue
            rank = (gained, -len(steps), 0 if any(kind == 'proof' for kind, _ in steps) else 1, steps)
            if best is None or rank > best[0]:
                best = (rank, trial_words, trial_pages, trial_basis, len(steps), steps)
        if best is None:
            break
        _, words, carried, basis, cost, steps = best
        budget -= cost
        for kind, value in steps:
            if kind == 'word':
                pools['words'].pop(value)
            else:
                pools['pages'].pop(value)

    for mark, detail in sorted(pools['words'].items()):
        reason = 'pocket-full' if any(reading['mark'] == mark for reading in readings) else 'no-predicted-reading'
        words_rejected.append({'kind': 'word', 'mark': mark, 'reason': reason,
                               'support': detail['support']})
    for page in sorted(pools['pages'].values(), key=lambda item: item['id']):
        pages_rejected.append({'kind': 'proof', 'id': page['id'], 'mark': page['mark'],
                               'reason': 'pocket-full' if page['mark'] in wanted else 'no-predicted-reading'})

    packed = prepare({'kit': issued, 'calibration': fitted, 'slots': slots, 'base': base,
                      'words': {mark: boxes for mark, boxes in words.items() if mark not in base},
                      'proofs': carried})
    if packed['state'] != 'packed':
        return {'state': 'blocked', 'kit': issued, 'reason': packed.get('reason', 'not-packable'),
                'diagnostics': diagnostics}
    kit = packed['kit']
    final = _outcomes(kit['words'], kit['proofs'], readings)
    sealed = {'policy': POLICY, 'basis': basis,
              'words_rejected': sorted(words_rejected, key=lambda row: row['mark']),
              'pages_rejected': sorted(pages_rejected, key=lambda row: row['id']),
              'forecast': [dict(reading, decision=decision)
                           for reading, decision in zip(readings, final)],
              'manual': [reading['object'] for reading, decision in zip(readings, final)
                         if decision['outcome'] != 'retrieve']}
    return {'state': 'packed', 'kit': kit, 'plan': dict(sealed, stamp=stamp(sealed)),
            'diagnostics': diagnostics}
