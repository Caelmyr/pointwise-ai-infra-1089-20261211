from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from formcase.ledger import ChangedKey, Shelves, UnknownKey, review_export
from formcase.observations import stamp
from formcase.terminal import act
from tests.decor import archive, calibration, image, make_kit, read_object, ready


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.desk = archive(self)
        self.card = ready(self.desk)
        self.query = {'kit': 'pocket-1'}

    def test_same_kit_and_object_retries_are_stable_but_different_signal_conflicts(self):
        source = read_object()
        first = act(self.desk, 'scan', source)
        self.assertEqual(first, act(self.desk, 'scan', source))
        self.assertEqual(first, act(self.desk, 'read', source))
        with self.assertRaisesRegex(ChangedKey, 'different reading'):
            act(self.desk, 'scan', dict(source, observed=[0,1,2,3]))
        self.assertEqual(1, len(act(self.desk, 'floor', self.query)['receipts']))

    def test_old_receipt_reopens_with_original_binding_after_another_kit(self):
        source = read_object()
        before = act(self.desk, 'scan', source)
        old = before['kit_stamp']
        other = ready(self.desk, kit='pocket-2')
        self.assertNotEqual(old, other['fingerprint'])
        restarted = Shelves(self.desk.filename)
        self.assertEqual(before, act(restarted, 'read', source))
        self.assertEqual(self.card, act(restarted, 'kit', self.query))
        with self.assertRaises(UnknownKey):
            act(restarted, 'read', dict(source, kit='pocket-2'))

    def test_returns_error_for_non_staged_page_and_keeps_pocket_unused(self):
        fit = act(self.desk, 'fit', calibration())
        first = act(self.desk, 'stage', image('staged',box='spot-2'))
        wrong = act(self.desk, 'stage', image('staged',box='spot-2',revision='later'))
        from formcase.markers import reference
        altered = reference(dict(image('staged',box='spot-2'), pattern=[6,7,8,9]))
        with self.assertRaisesRegex(ValueError, 'differs from master'):
            act(self.desk, 'pack', make_kit(fit, kit='failed', proofs=[altered]))
        with self.assertRaises(UnknownKey):
            act(self.desk, 'kit', {'kit': 'failed'})
        self.assertNotEqual(first, wrong)

    def test_receipt_pages_require_known_cursor_in_original_pocket(self):
        for object_id in ('c-3','a-1','b-2'):
            act(self.desk, 'scan', read_object(object_id))
        first = act(self.desk, 'receipts', dict(self.query,limit=2))
        rest = act(self.desk, 'receipts', dict(self.query,after=first['next']))
        self.assertEqual(['a-1','b-2'], [row['object'] for row in first['receipts']])
        self.assertEqual(['c-3'], [row['object'] for row in rest['receipts']])
        self.assertIsNone(rest['next'])
        with self.assertRaises(UnknownKey):
            act(self.desk, 'receipts', dict(self.query,after='foreign'))

    def test_mailbag_checks_signed_receipt_and_corresponding_original_scan(self):
        item = read_object()
        act(self.desk, 'scan', item)
        copied = act(self.desk, 'mailbag', self.query)
        self.assertEqual(['case-7'], review_export(copied)['retrieved'])
        broken = {'kit': copied['kit'], 'records': [dict(copied['records'][0],reading=dict(item,object='wrong-object'))]}
        with self.assertRaisesRegex(ValueError, 'different physical objects'):
            review_export(dict(broken, stamp=stamp(broken)))
        with self.assertRaisesRegex(ValueError, 'changed'):
            review_export(dict(copied, stamp='moved'))

    def test_contact_sheet_deduplicates_and_preserves_absent_original_artifact(self):
        first = read_object()
        act(self.desk, 'scan', first)
        missing = read_object('none-yet')
        response = act(self.desk, 'contact-sheet', {'requests': [first,missing,first]})
        self.assertEqual(['present','absent'], [row['state'] for row in response['records']])
        self.assertEqual(1, response['absent'])
        self.assertEqual('case-7', response['records'][0]['receipt']['object'])

    def test_courier_can_compare_before_and_after_single_real_retrieval(self):
        before = act(self.desk, 'mailbag', self.query)
        got = act(self.desk, 'scan', read_object())
        after = act(self.desk, 'mailbag', self.query)
        self.assertEqual([got['object']], act(self.desk, 'compare-mailbags', {'before': before,'after':after})['new'])
        self.assertEqual([], act(self.desk, 'compare-mailbags', {'before': before,'after':after})['lost'])
        run = act(self.desk, 'courier-log', {'kits': ['pocket-1','pocket-1']})
        self.assertEqual(1, run['kits'][0]['retrieved'])
        self.assertEqual(after['stamp'], run['kits'][0]['manifest'])

    def test_competing_scans_publish_one_immutable_result(self):
        line = Barrier(2)
        def worker(seen):
            line.wait(timeout=2)
            try:
                return act(self.desk, 'scan', read_object(seen=seen))
            except ChangedKey:
                return None

        with ThreadPoolExecutor(max_workers=2) as runners:
            candidates = list(runners.map(worker, [(12,47,0,31),(0,0,0,0)]))
        self.assertEqual(1, candidates.count(None))
        chosen = act(self.desk, 'read', read_object())
        self.assertIn(chosen, candidates)

    def test_partial_database_operation_rolls_back_on_failure(self):
        with self.assertRaises(RuntimeError), self.desk.session(write=True) as current:
            current.store('record', '', 'disconnected', {'temp': True})
            raise RuntimeError('cursor interrupted')
        self.assertEqual({'health':'ok','checks':['ok'],'records':{'kit':1,'reference':1}},
                         act(self.desk, 'archive-health', {}))

    def test_master_reference_change_does_not_replace_previously_held_reading(self):
        item = read_object('pending-clay', mark='absent')
        held = act(self.desk, 'scan', item)
        act(self.desk, 'stage', image('match-next-time', mark='absent', box='spot-1'))
        self.assertEqual('manual-comparison', held['outcome'])
        self.assertEqual(held, act(Shelves(self.desk.filename), 'scan', item))
        self.assertEqual(held, act(self.desk, 'read', item))
        shelf = act(self.desk, 'floor', self.query)
        self.assertEqual((0, 1), (shelf['retrieved'], shelf['held']))

    def test_outbound_mail_validates_kit_fingerprint_even_after_resealed_envelope(self):
        act(self.desk, 'scan', read_object())
        envelope = act(self.desk, 'mailbag', self.query)
        altered = {'kit': dict(envelope['kit'], slots=4), 'records': envelope['records']}
        with self.assertRaisesRegex(ValueError, 'kit fingerprint mismatch'):
            review_export(dict(altered, stamp=stamp(altered)))
        self.assertEqual(['case-7'], review_export(envelope)['retrieved'])

    def test_basis_query_preserves_current_optical_page_and_pending_imprint(self):
        submitted = [read_object('actual'), read_object('waiting',mark='unlisted')]
        captured = [act(self.desk,'scan',item) for item in submitted]
        audit = act(self.desk,'basis-check',self.query)
        self.assertFalse(audit['needs_archive_review'])
        self.assertEqual([('actual','supported'),('waiting','pending')],
                         [(record['object'],record['authorized_by']) for record in audit['findings']])
        self.assertEqual([row['seal'] for row in captured], [entry['receipt'] for entry in audit['findings']])

    def test_kit_inventory_remains_immutable_after_board_is_sealed(self):
        audit = act(self.desk, 'fit', calibration())
        with self.assertRaisesRegex(ChangedKey, 'already locked'):
            act(self.desk, 'pack', make_kit(audit, words={'ring':['new-bin']}))
        first = act(self.desk,'kit',self.query)
        self.assertEqual(self.card, first)
        self.assertEqual('draw-leaf', first['proofs'][0]['id'])
        self.assertNotIn('ring', first['words'])
