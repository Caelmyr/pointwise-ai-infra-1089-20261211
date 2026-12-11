import unittest

from formcase.markers import (binder, binder_get, check_sheet, classify_changes, lost_references,
                              on_demand, overlaps, reference, ticket, trial, verified_proof)
from tests.decor import image, read_object


class TestMarkers(unittest.TestCase):
    def setUp(self):
        self.page = reference(image())
        self.second = reference(image('next-leaf', box='spot-2', pattern=(13, 47, 1, 31)))

    def test_reference_mask_requires_exactly_four_byte_cells(self):
        for vector in ([0,1,2], [False,1,2,3], [256,1,2,3], [-1,1,2,3]):
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                reference(dict(image(), pattern=vector))
        self.assertEqual([12,47,0,31], self.page['pattern'])
        self.assertIsNone(ticket(read_object(seen=None))['observed'])

    def test_signature_binds_edition_box_and_patch(self):
        for altered in (dict(self.page, box='different'), dict(self.page, revision='later'),
                        dict(self.page, pattern=[55,47,0,31])):
            with self.assertRaisesRegex(ValueError, 'varies from its signed page'):
                verified_proof(altered)
        self.assertEqual(self.page, verified_proof(self.page))

    def test_optical_trial_retains_equal_distance_across_distinct_boxes(self):
        work = {'observed': [12,47,1,31], 'edition': 'fold-8', 'mark': 'lozenge', 'tolerance': 1,
                'references': [self.second, self.page]}
        found = trial(work)
        self.assertEqual('ambiguous', found['state'])
        self.assertEqual(['spot-1','spot-2'], found['closest'])
        self.assertEqual([1,1], [row['distance'] for row in found['matches']])
        self.assertEqual('unmatched', trial(dict(work, tolerance=0))['state'])

    def test_reference_trial_has_separate_edition_and_mark_filters(self):
        other = reference(image('different', revision='fold-9', box='foreign'))
        unusable = reference(image('other-mark', mark='ring', box='foreign'))
        evidence = [other, unusable, self.page]
        body = {'observed': [12,47,0,31], 'edition': 'fold-8', 'mark': 'lozenge', 'tolerance': 0,
                'references': evidence}
        estimate = trial(body)
        self.assertEqual(('provisional',['spot-1']), (estimate['state'],estimate['closest']))
        self.assertEqual(1, len(estimate['matches']))

    def test_overlap_groups_identical_reading_only_inside_original_edition(self):
        duplicate_pattern = reference(image('alternate', box='spot-2'))
        foreign = reference(image('alternate', box='next-room', revision='later'))
        report = overlaps({'leaves': [self.page, foreign, duplicate_pattern, foreign]})
        self.assertEqual(3, report['leaf_count'])
        self.assertEqual(1, len(report['contested']))
        self.assertEqual(['spot-1','spot-2'], report['contested'][0]['boxes'])

    def test_binder_is_canonical_and_rejects_changed_imprint(self):
        pages = binder({'leaves': [self.second, self.page, self.page]})
        self.assertEqual(pages, binder({'leaves': [self.page, self.second]}))
        lookup = dict(pages, id='draw-leaf', revision='fold-8')
        self.assertEqual(self.page, binder_get(lookup)['leaf'])
        self.assertIsNone(binder_get(dict(lookup, revision='unknown'))['leaf'])
        with self.assertRaisesRegex(ValueError, 'stamp changed'):
            binder_get(dict(lookup, stamp='wrong'))

    def test_printed_test_readings_report_missing_and_unexpected_pages(self):
        scanned = [{'revision': 'fold-8', 'id': 'draw-leaf', 'observed': self.page['pattern']},
                   {'revision': 'fold-9', 'id': 'in-transit', 'observed': [1,1,2,2]}]
        result = check_sheet({'expected': [self.page, self.second], 'readings': scanned + scanned[:1]})
        self.assertFalse(result['all_matched'])
        self.assertEqual(['matched', 'untested', 'unexpected'], [row['state'] for row in result['leaves']])
        with self.assertRaisesRegex(ValueError, 'conflicting test readings'):
            check_sheet({'expected': [self.page], 'readings': [scanned[0], dict(scanned[0], observed=[1,1,2,2])]})

    def test_reference_change_and_requisition_preserve_physical_box(self):
        update = reference(image(box='spot-2', pattern=(13,47,0,31)))
        result = classify_changes({'old': [self.page], 'new': [update]})
        self.assertEqual([{'revision': 'fold-8', 'id': 'draw-leaf', 'same_mark': True,
                          'same_box': False, 'signal_change': 1}], result['changed'])
        wanted = [{'revision': 'fold-8', 'mark': 'lozenge', 'box': 'spot-1'},
                  {'revision': 'fold-8', 'mark': 'lozenge', 'box': 'spot-2'}]
        view = {'archive': [update], 'requests': wanted+wanted[:1]}
        self.assertEqual(1, on_demand(view)['available'])
        self.assertEqual([{'revision': 'fold-8', 'locations': [['lozenge','spot-1']]}], lost_references(view)['unavailable'])
