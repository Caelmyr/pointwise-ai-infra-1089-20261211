import unittest

from formcase.markers import reference
from formcase.observations import stamp
from formcase.plates import card_diff, courier, courier_pick, open_kit, prepare, workstation_card
from formcase.rarity import outline
from tests.decor import calibration, image, make_kit


class TestPlates(unittest.TestCase):
    def setUp(self):
        self.fit = outline(calibration())
        self.leaf = reference(image())
        self.release = prepare(make_kit(self.fit, proofs=[self.leaf]))['kit']

    def test_gap_cutoff_is_inclusive_and_empty_capture_cannot_release(self):
        exact = dict(self.fit, coverage_gap='1/4')
        failing = dict(self.fit, coverage_gap='2501/10000')
        self.assertEqual('packed', prepare(make_kit(exact))['state'])
        self.assertEqual('blocked', prepare(make_kit(failing))['state'])
        self.assertEqual('blocked', prepare(make_kit(dict(self.fit, coverage_gap=None)))['state'])
        for error in (True, '-1/4', '5/4'):
            with self.subTest(error=error), self.assertRaises(ValueError):
                prepare(make_kit(dict(self.fit, coverage_gap=error)))

    def test_term_and_reference_each_consume_one_real_page(self):
        supplemental = {'ring': ['radius-drawer']}
        with self.assertRaisesRegex(ValueError, 'cannot carry'):
            prepare(make_kit(self.fit, words=supplemental, proofs=[self.leaf]))
        too_small = make_kit(self.fit, slots=0, words=supplemental)
        with self.assertRaisesRegex(ValueError, 'cannot carry'):
            prepare(too_small)
        together = prepare(make_kit(self.fit, slots=2, words=supplemental, proofs=[self.leaf]))['kit']
        self.assertEqual(2, together['used'])
        self.assertEqual(['radius-drawer'], together['words']['ring'])

    def test_rejects_unwitnessed_vocabulary_and_mutating_seed_word(self):
        with self.assertRaisesRegex(ValueError, 'missing confirmed repeat sightings'):
            prepare(make_kit(dict(self.fit, marks=dict(self.fit['marks'], ring=1)), words={'ring':['new-box']}))
        with self.assertRaisesRegex(ValueError, 'reuses a seed mark'):
            prepare(make_kit(self.fit, words={'lozenge':['wrong-box']}))

    def test_reference_needs_current_edition_and_box_from_candidate_set(self):
        for item in (image(revision='another'), image(box='wrong-box'), image(mark='wrong-symbol')):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, 'does not belong'):
                prepare(make_kit(self.fit, proofs=[reference(item)]))
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            prepare(make_kit(self.fit, slots=2, proofs=[self.leaf,self.leaf]))

    def test_kit_fingerprint_rejects_free_slot_change_and_invalid_rehash(self):
        self.assertEqual(self.release, open_kit(self.release))
        with self.assertRaisesRegex(ValueError, 'fingerprint mismatch'):
            open_kit(dict(self.release, slots=3))
        unconstrained = {key:value for key,value in self.release.items() if key != 'fingerprint'}
        unconstrained['gap'] = '2/8'
        with self.assertRaisesRegex(ValueError, 'packed gap'):
            open_kit(dict(unconstrained, fingerprint=stamp(unconstrained)))

    def test_courier_returns_requested_kit_and_verifies_actual_manifest(self):
        other = prepare(make_kit(self.fit, kit='other'))['kit']
        result = courier({'kits': [self.release,other,self.release]})
        self.assertEqual(result, courier({'kits': [other,self.release]}))
        selected = courier_pick(dict(result, kit='other'))
        self.assertTrue(selected['ready'])
        self.assertEqual(other, selected['contents'])
        self.assertFalse(courier_pick(dict(result, kit='lost'))['ready'])
        with self.assertRaisesRegex(ValueError, 'shipment is incomplete'):
            courier_pick(dict(result, kits=[self.release],kit='other'))

    def test_layout_comparison_displays_loss_of_original_reference_leaf(self):
        packaged = prepare(make_kit(self.fit, kit='other', words={'ring':['new-spot']}))['kit']
        comparison = card_diff({'earlier': self.release, 'later': packaged})
        self.assertTrue(comparison['same_stamp'])
        self.assertEqual(['ring'], comparison['new'])
        self.assertEqual(['draw-leaf'], comparison['lost_leaves'])
        self.assertEqual([], comparison['changed_leaves'])

    def test_workstation_lists_direct_proof_and_missing_destinations(self):
        info = workstation_card({'kit': self.release, 'marks': ['blade','lozenge','absent']})
        self.assertEqual(0, info['free_slots'])
        self.assertEqual(['direct','reference-needed','unlisted'], [row['procedure'] for row in info['instructions']])
        self.assertEqual(['draw-leaf'], info['instructions'][1]['pages'])

    def test_release_keeps_word_inventory_canonical_across_input_key_order(self):
        reordered = {'lozenge':['spot-2','spot-1'], 'blade':['single-box']}
        packed = prepare(make_kit(self.fit, base=reordered, proofs=[self.leaf]))['kit']
        self.assertEqual(packed, self.release)
        self.assertEqual(packed['words']['lozenge'], ['spot-1','spot-2'])
        self.assertEqual(1, packed['used'])

    def test_signed_card_rejects_two_distinct_definitions_for_same_kit_number_in_transit(self):
        alternative = prepare(make_kit(self.fit, words={'ring': ['new-room']}))['kit']
        with self.assertRaisesRegex(ValueError, 'conflicting kit pocket-1'):
            courier({'kits':[self.release,alternative]})
