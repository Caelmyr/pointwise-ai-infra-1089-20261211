import unittest

from formcase.markers import reference, ticket
from formcase.observations import stamp
from formcase.plates import prepare
from formcase.rarity import outline
from formcase.reader import check_transfers, finding_priority, locate, review_authority, review_queue, runsheet, verified_receipt
from tests.decor import calibration, image, make_kit, read_object


class TestReader(unittest.TestCase):
    def setUp(self):
        self.leaf = reference(image())
        self.kit = prepare(make_kit(outline(calibration()), proofs=[self.leaf]))['kit']
        self.text = locate(self.kit, ticket(read_object('direct', 'blade', seen=None)), [])
        self.item = locate(self.kit, ticket(read_object('secondary')), [self.leaf])
        self.pending = locate(self.kit, ticket(read_object('unknown', 'unlisted')), [self.leaf])

    def test_unique_text_tag_issues_physical_drawer_without_optical_proof(self):
        self.assertEqual(('retrieve','single-box','printed-word'), (self.text['outcome'],self.text['box'],self.text['reason']))
        self.assertIsNone(self.text['reference'])
        self.assertEqual(self.text, verified_receipt(self.text))

    def test_valid_reference_records_the_actual_leaf_and_drawer(self):
        self.assertEqual(('retrieve','spot-1','reference-match'), (self.item['outcome'],self.item['box'],self.item['reason']))
        self.assertEqual('draw-leaf', self.item['reference'])
        self.assertEqual(self.kit['fingerprint'], self.item['kit_stamp'])
        self.assertEqual(self.item, verified_receipt(self.item))

    def test_multiple_boxes_using_same_pattern_stay_at_comparison_desk(self):
        rival = reference(image('leaf-2', box='spot-2'))
        expanded = prepare(make_kit(outline(calibration()), slots=2, proofs=[rival,self.leaf]))['kit']
        result = locate(expanded, ticket(read_object()), [self.leaf,rival])
        self.assertEqual(('manual-comparison','reference-unresolved'), (result['outcome'], result['reason']))
        self.assertIsNone(result['box'])

    def test_receipt_rejects_fingerprint_change_and_invalid_pending_rehash(self):
        with self.assertRaisesRegex(ValueError, 'match seal'):
            verified_receipt(dict(self.text, box='wrong'))
        pending = {k:v for k,v in self.pending.items() if k != 'seal'}
        pending['reference'] = 'never-loaded'
        with self.assertRaisesRegex(ValueError, 'pending slip contains a retrieval'):
            verified_receipt(dict(pending, seal=stamp(pending)))

    def test_pick_sheet_deduplicates_same_receipt_and_preserves_manual_queue(self):
        submitted = [self.text,self.pending,self.item,self.text]
        orders = runsheet({'receipts': submitted})
        self.assertEqual(3, orders['total'])
        self.assertEqual(['single-box','spot-1'], [line['bin'] for line in orders['boxes']])
        self.assertEqual([{'kit':'pocket-1','object':'unknown','reason':'mark-unlisted'}], orders['manual'])
        self.assertEqual('find-printed-word', review_queue({'receipts': submitted})['rack'][0]['instruction'])

    def test_transfer_reconciliation_detects_unlisted_wrong_and_blocked_objects(self):
        arrivals = [{'transfer': 'r-1', 'kit': 'pocket-1', 'object': 'direct', 'box': 'opposite'},
                    {'transfer': 'r-2', 'kit': 'pocket-1', 'object': 'unknown', 'box': 'back-box'},
                    {'transfer': 'r-3', 'kit': 'pocket-1', 'object': 'extra', 'box': 'spot-2'}]
        result = check_transfers({'receipts':[self.text,self.pending,self.item], 'scanned':arrivals+arrivals[:1]})
        self.assertEqual(['wrong-box','unlisted-transfer','waiting-for-pick','blocked'], [row['state'] for row in result['objects']])
        with self.assertRaisesRegex(ValueError, 'different physical object'):
            check_transfers({'receipts':[self.text], 'scanned':[arrivals[0],dict(arrivals[0],object='other')]})

    def test_docket_maps_review_requests_and_flags_completed_reference(self):
        entry = {'docket': 'old-tag', 'kit': 'pocket-1', 'object': 'unknown'}
        resolved = dict(entry, docket='closed', object='direct')
        trace = finding_priority({'receipts': [self.text,self.pending], 'docket': [resolved,entry,entry]})
        self.assertEqual(['old-tag'], trace['remaining'][0]['docket'])
        self.assertEqual([resolved], trace['foreign_or_completed'])

    def test_basis_review_differentiates_carried_reference_from_foreign_kit(self):
        card = prepare(make_kit(outline(calibration()), kit='later', proofs=[self.leaf]))['kit']
        good = review_authority(self.kit, [self.item,self.text,self.pending])
        self.assertEqual(['supported','supported','pending'], [row['authorized_by'] for row in good['findings']])
        self.assertFalse(good['needs_archive_review'])
        bad = review_authority(card, [self.item])
        self.assertTrue(bad['needs_archive_review'])
        self.assertEqual('foreign-kit', bad['findings'][0]['authorized_by'])

    def test_one_box_with_two_copies_of_same_reference_uses_stable_proof_id(self):
        alternative = reference(image('another-page'))
        both = prepare(make_kit(outline(calibration()), slots=2, proofs=[alternative,self.leaf]))['kit']
        item = ticket(read_object())
        result = locate(both, item, [self.leaf,alternative])
        self.assertEqual('another-page', result['reference'])
        self.assertEqual(result, locate(both,item,[alternative,self.leaf]))
        self.assertEqual('spot-1', result['box'])

    def test_receipt_copy_for_one_kit_object_never_silently_overwrites_first(self):
        older = self.text
        bits = {field:value for field,value in older.items() if field!='seal'}
        bits['box'] = 'wrong-drawer'
        changed = dict(bits, seal=stamp(bits))
        with self.assertRaisesRegex(ValueError, 'conflicting disposition'):
            runsheet({'receipts': [older,changed]})
        self.assertEqual(1, runsheet({'receipts':[older,older]})['total'])
