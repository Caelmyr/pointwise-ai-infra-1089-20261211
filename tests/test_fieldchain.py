"""End-to-end coverage of batch fitting, card compilation and locked pickup."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from formcase.ledger import Shelves
from formcase.markers import reference
from formcase.plates import compile_card
from formcase.rarity import outline
from formcase.terminal import act
from tests.decor import capture


def crop(code, mark, count=1, station='yard'):
    return capture(code, mark, count=count, station=station)


def batch(*rows, revision='fold-8'):
    return {'revision': revision, 'shards': [{'label': 'whole', 'captures': list(rows)}]}


def sliced(rows, widths, revision='fold-8'):
    shards, start = [], 0
    for index, width in enumerate(widths):
        shards.append({'label': f'slice-{index}', 'captures': rows[start:start+width]})
        start += width
    if start < len(rows):
        shards.append({'label': 'tail', 'captures': rows[start:]})
    return {'revision': revision, 'shards': shards}


def leaf(identity, mark, box, pattern=(12, 47, 0, 31), revision='fold-8'):
    return reference({'id': identity, 'mark': mark, 'box': box,
                      'revision': revision, 'pattern': list(pattern)})


# The two forecast objects described by the desk: an unlisted single-box mark
# and a mark whose base word already names two drawers.
BATCH = batch(crop('c1', 'lozenge', 2), crop('c2', 'seal', 2), crop('c3', 'seal', 1),
              crop('c4', 'blade', 2), crop('c5', 'blade', 2))
WORDS = {'seal': ['seal-box']}
BASE = {'blade': ['blade-box'], 'lozenge': ['spot-1', 'spot-2']}
READINGS = [{'object': 'seal-piece', 'mark': 'seal'},
            {'object': 'loz-piece', 'mark': 'lozenge', 'observed': [12, 47, 0, 31]}]
PAGE = leaf('loz-leaf', 'lozenge', 'spot-1')


def plan(slots=1, policy_proofs=(PAGE,), words=WORDS):
    body = {'kit': 'desk-card', 'slots': slots, 'shipment': BATCH, 'base': BASE,
            'words': words, 'proofs': list(policy_proofs), 'readings': READINGS}
    return compile_card(body)


class TestCoverage(unittest.TestCase):
    def test_slicing_and_resending_one_batch_yields_one_exact_gap(self):
        whole = outline(BATCH)
        uneven = outline(sliced(BATCH['shards'][0]['captures'], [1, 2, 1]))
        replay = {'revision': 'fold-8', 'shards': [
            {'label': 'later', 'captures': [BATCH['shards'][0]['captures'][0]]},
            {'label': 'whole', 'captures': BATCH['shards'][0]['captures']}]}
        self.assertEqual(whole['coverage_gap'], uneven['coverage_gap'])
        self.assertEqual(whole['sightings'], uneven['sightings'])
        self.assertEqual((whole['sightings'], whole['one_seen']), (9, 0))
        self.assertEqual(whole['coverage_gap'], outline(replay)['coverage_gap'])

    def test_exactly_one_quarter_still_releases_but_one_more_does_not(self):
        exact = batch(crop('e-bulk', 'common', 3), crop('e-single', 'rare'))
        self.assertEqual('1/4', outline(exact)['coverage_gap'])
        self.assertEqual('packed', compile_card({'kit': 'edge', 'slots': 0, 'shipment': exact,
                                                 'base': {'common': ['bulk-box']}, 'words': {},
                                                 'proofs': [], 'readings': []})['state'])
        over = batch(crop('o-bulk', 'common', 3), crop('o-one', 'rare'), crop('o-two', 'odd'))
        self.assertEqual('2/5', outline(over)['coverage_gap'])
        veto = compile_card({'kit': 'edge', 'slots': 0, 'shipment': over,
                             'base': {'common': ['bulk-box']}, 'words': {}, 'proofs': [],
                             'readings': []})
        self.assertEqual(('blocked', 'coverage-gap'), (veto['state'], veto['reason']))

    def test_empty_batch_keeps_gap_unknown_and_blocked_with_diagnostics(self):
        empty = batch()
        fitted = outline(empty)
        self.assertIsNone(fitted['coverage_gap'])
        held = compile_card({'kit': 'blank', 'slots': 1, 'shipment': empty,
                             'base': BASE, 'words': {}, 'proofs': [], 'readings': []})
        self.assertEqual(('blocked', 'unknown-coverage'), (held['state'], held['reason']))
        self.assertEqual([{'file': 'whole', 'sightings': 0, 'one_seen': 0}], held['diagnostics']['files'])
        self.assertEqual([], held['diagnostics']['stations'])

    def test_padding_discarded_holdout_and_old_edition_never_add_mass(self):
        rows = [crop('pad', None, 0), crop('drop', 'paper', 40), crop('hold', 'study', 30),
                capture('past', 'older', revision='before'), crop('live', 'live')]
        rows[0]['state'] = 'blank'
        rows[1]['state'] = 'discarded'
        rows[2]['state'] = 'qualification'
        fitted = outline(batch(*rows))
        self.assertEqual((1, 1, '1'), (fitted['sightings'], fitted['one_seen'], fitted['coverage_gap']))


class TestCompile(unittest.TestCase):
    def test_one_free_slot_prefers_the_word_page_and_states_the_trade(self):
        chosen = plan(slots=1)
        self.assertEqual('packed', chosen['state'])
        self.assertEqual(WORDS, {mark: boxes for mark, boxes in chosen['kit']['words'].items() if mark in WORDS})
        self.assertEqual([], chosen['kit']['proofs'])
        decisions = {row['object']: row['decision'] for row in chosen['plan']['forecast']}
        self.assertEqual(('retrieve', 'seal-box'), (decisions['seal-piece']['outcome'], decisions['seal-piece']['box']))
        self.assertEqual('manual-comparison', decisions['loz-piece']['outcome'])
        self.assertEqual(['loz-piece'], chosen['plan']['manual'])
        self.assertEqual('direct-word-first', chosen['plan']['policy'])
        self.assertEqual(['pocket-full'], [row['reason'] for row in chosen['plan']['pages_rejected']])
        self.assertEqual('seal', chosen['plan']['basis'][0]['mark'])

    def test_the_other_policy_is_reachable_and_leaves_the_mirror_image(self):
        chosen = plan(slots=1, words={})
        decisions = {row['object']: row['decision'] for row in chosen['plan']['forecast']}
        self.assertEqual('retrieve', decisions['loz-piece']['outcome'])
        self.assertEqual('spot-1', decisions['loz-piece']['box'])
        self.assertEqual('loz-leaf', decisions['loz-piece']['reference'])
        self.assertEqual('manual-comparison', decisions['seal-piece']['outcome'])
        self.assertEqual(['loz-leaf'], [page['id'] for page in chosen['kit']['proofs']])
        self.assertEqual([], chosen['plan']['words_rejected'])

    def test_candidates_without_support_or_use_are_rejected_with_basis(self):
        weak = plan(slots=2, policy_proofs=(PAGE, leaf('lonely', 'unseen', 'spot-1')))
        rejected = {row.get('id') or row['mark']: row['reason'] for row in
                    weak['plan']['words_rejected'] + weak['plan']['pages_rejected']}
        self.assertEqual('mark-not-carried', rejected['lonely'])
        wordless = compile_card({'kit': 'k', 'slots': 2, 'shipment': BATCH, 'base': BASE,
                                 'words': {'trial': ['t-box']}, 'proofs': [], 'readings': READINGS})
        self.assertIn({'kind': 'word', 'mark': 'trial', 'reason': 'missing-confirmed-support', 'support': 0},
                      wordless['plan']['words_rejected'])
        unused = compile_card({'kit': 'k2', 'slots': 2, 'shipment': BATCH,
                               'base': {'blade': ['blade-box']}, 'words': {'lozenge': ['spot-1', 'spot-2']},
                               'proofs': [], 'readings': []})
        self.assertIn({'kind': 'word', 'mark': 'lozenge', 'reason': 'no-predicted-reading', 'support': 2},
                      unused['plan']['words_rejected'])

    def test_exact_boundary_from_log_release_carries_same_contents_whole_or_sliced(self):
        rows = [crop('x-bulk', 'common', 3), crop('one', 'only')]
        for layout in (batch(*rows), sliced(rows, [1]), sliced(rows, [1, 1])):
            body = {'kit': 'edge', 'slots': 0, 'shipment': layout,
                    'base': {'common': ['bulk-box']}, 'words': {}, 'proofs': [], 'readings': []}
            self.assertEqual('1/4', outline(layout)['coverage_gap'])
            self.assertEqual('packed', compile_card(body)['state'])

    def test_whole_log_and_uneven_slice_seal_the_same_card_and_plan(self):
        body = {'kit': 'desk-card', 'slots': 1, 'base': BASE, 'words': WORDS,
                'proofs': [PAGE], 'readings': READINGS}
        whole = compile_card(dict(body, shipment=BATCH))
        uneven = compile_card(dict(body, shipment=sliced(BATCH['shards'][0]['captures'], [1, 3])))
        self.assertEqual(whole['kit'], uneven['kit'])
        self.assertEqual(whole['plan'], uneven['plan'])
        self.assertEqual(whole['diagnostics']['coverage_gap'], uneven['diagnostics']['coverage_gap'])


class TestLockedPickup(unittest.TestCase):
    def setUp(self):
        self.desk = Shelves(Path(self.enterContext(TemporaryDirectory()))/'field.sqlite')
        act(self.desk, 'stage', leaf('loz-leaf', 'lozenge', 'spot-1'))

    def prepared(self, slots=1, words=WORDS, page=True):
        chosen = plan(slots=slots, words=words, policy_proofs=(PAGE,) if page else ())
        self.assertEqual('packed', chosen['state'])
        body = {'kit': 'desk-card', 'slots': slots, 'shipment': BATCH, 'base': BASE,
                'words': words, 'proofs': [PAGE] if page else [], 'readings': READINGS}
        return body, act(self.desk, 'compile-kit', body)

    def test_compiled_card_is_stored_with_its_sealed_plan(self):
        body, packed = self.prepared()
        self.assertEqual(packed['kit'], act(self.desk, 'kit', {'kit': 'desk-card'}))
        report = act(self.desk, 'kit-plan', {'kit': 'desk-card'})
        self.assertEqual(packed['plan'], report['plan'])
        self.assertEqual(packed['diagnostics'], report['batch'])
        self.assertEqual(packed['kit'], act(self.desk, 'compile-kit', body)['kit'])

    def test_master_archive_page_cannot_authorize_a_card_that_left_it_behind(self):
        _, packed = self.prepared(slots=1)
        item = {'kit': 'desk-card', 'object': 'loz-piece', 'mark': 'lozenge',
                'observed': [12, 47, 0, 31]}
        slip = act(self.desk, 'scan', item)
        self.assertEqual(('manual-comparison', 'reference-unresolved'),
                         (slip['outcome'], slip['reason']))
        self.assertEqual(slip, act(self.desk, 'scan', item))
        self.assertEqual(['add-reference-page'],
                         [row['instruction'] for row in act(self.desk, 'manual-review',
                                                            {'receipts': [slip]})['rack']])

    def test_locked_ticket_replays_the_old_card_after_swap_and_restart(self):
        _, packed = self.prepared(slots=1)
        item = {'kit': 'desk-card', 'object': 'seal-piece', 'mark': 'seal'}
        first = act(self.desk, 'scan', item)
        self.assertEqual(('retrieve', 'seal-box'), (first['outcome'], first['box']))
        swap = plan(slots=1, words={})
        act(self.desk, 'stage', leaf('loz-leaf', 'lozenge', 'spot-1'))
        swapped = {'kit': 'desk-card', 'slots': 1, 'shipment': BATCH, 'base': BASE,
                   'words': {}, 'proofs': [PAGE], 'readings': READINGS}
        # A compiled plan may not silently overwrite the earlier locked card.
        with self.assertRaises(ValueError):
            act(self.desk, 'compile-kit', swapped)
        restarted = Shelves(self.desk.filename)
        self.assertEqual(first, act(restarted, 'read', item))
        self.assertEqual(first, act(restarted, 'scan', item))
        self.assertEqual('seal-box', act(restarted, 'read', item)['box'])

    def test_single_word_still_retrieves_and_pending_reason_survives_restart(self):
        _, _ = self.prepared(slots=1)
        direct = act(self.desk, 'scan', {'kit': 'desk-card', 'object': 'seal-piece', 'mark': 'seal'})
        held = act(self.desk, 'scan', {'kit': 'desk-card', 'object': 'loz-piece', 'mark': 'lozenge'})
        self.assertEqual(('retrieve', 'seal-box'), (direct['outcome'], direct['box']))
        self.assertEqual('manual-comparison', held['outcome'])
        floor = act(Shelves(self.desk.filename), 'floor', {'kit': 'desk-card'})
        self.assertEqual((1, 1), (floor['retrieved'], floor['held']))
        self.assertEqual([held], [row for row in floor['receipts'] if row['object'] == 'loz-piece'])


if __name__ == '__main__':
    unittest.main()
