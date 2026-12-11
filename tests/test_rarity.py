import unittest

from formcase.rarity import by_station, exposed_marks, outline, qualify, station_changes, support_delta, verify_request
from tests.decor import book, calibration, capture


class TestRarity(unittest.TestCase):
    def test_single_file_counts_only_symbols_seen_exactly_once(self):
        result = outline(book(capture('twice', 'k1', count=2), capture('only', 'k2'), capture('tri', 'k3', count=3)))
        self.assertEqual((6, 1, '1/6'), (result['sightings'], result['one_seen'], result['coverage_gap']))
        self.assertEqual({'k1': 2, 'k2': 1, 'k3': 3}, result['marks'])
        self.assertEqual([{'file': 'whole-yard', 'sightings': 6, 'one_seen': 1}], result['fragments'])

    def test_blank_discarded_holdout_and_old_revision_do_not_dilute_mass(self):
        rows = [capture('blank', None, count=0, state='blank'), capture('practice', 'practice', state='discarded', count=70),
                capture('holdout', 'independent', state='qualification', count=30), capture('older', 'past', revision='past', count=11),
                capture('repeated', count=3), capture('one', 'unique')]
        result = outline(book(*rows))
        self.assertEqual((4, 1, '1/4'), (result['sightings'], result['one_seen'], result['coverage_gap']))
        self.assertEqual({'lozenge': 3, 'unique': 1}, result['marks'])

    def test_wholly_masked_batches_do_not_present_false_complete_coverage(self):
        inactive = [capture('holdout', state='qualification'), capture('never', None, count=0, state='blank')]
        result = outline(book(*inactive))
        self.assertIsNone(result['coverage_gap'])
        self.assertEqual(0, result['sightings'])
        self.assertEqual({}, result['marks'])
        self.assertEqual('unsupported', qualify({'reference': result, 'samples': book()})['state'])

    def test_exact_gap_with_large_integer_counts_and_one_rare_mark(self):
        heavy = [capture(f'bulk-{index}', 'common', count=10**6) for index in range(18)]
        result = outline(book(*heavy, capture('lone', 'singular')))
        self.assertEqual('1/18000001', result['coverage_gap'])
        self.assertEqual(18*10**6, result['marks']['common'])

    def test_qualification_reads_only_independent_same_edition_crops(self):
        baseline = outline(calibration())
        survey = book(capture('reference', 'blade', count=3, state='qualification'),
                      capture('validation', 'not-seen', count=2, state='qualification'),
                      capture('training', 'not-seen', count=100),
                      capture('older', 'not-seen', count=9, state='qualification', revision='prior'))
        review = qualify({'reference': baseline, 'samples': survey})
        self.assertEqual('checked', review['state'])
        self.assertEqual([{'station': 'courtyard', 'seen': 5, 'unfamiliar': 2, 'unfamiliar_share': '2/5'}], review['qualifications'])
        with self.assertRaisesRegex(ValueError, 'different kit edition'):
            qualify({'reference': baseline, 'samples': dict(survey, revision='outsider')})

    def test_shares_distinguish_unsampled_station_and_share_zero(self):
        survey = book(capture('old', station='empty', revision='prior'), capture('train', 'blade', count=7))
        record = by_station({'capture_book': survey, 'marks': ['blade', 'faint']})['stations']
        self.assertEqual({'blade': '1', 'faint': '0'}, record[0]['shares'])
        self.assertEqual({'blade': None, 'faint': None}, record[1]['shares'])
        self.assertEqual(['faint'], record[0]['unseen_requested'])

    def test_station_change_reports_arrivals_and_unsupported_comparisons(self):
        earlier = book(capture('empty', station='north', state='discarded'), capture('y', station='west'))
        later = book(capture('z', station='north'), capture('k', station='south'))
        report = station_changes({'previous': {'capture_book': earlier, 'marks': ['lozenge']},
                                  'current': {'capture_book': later, 'marks': ['lozenge']}})['stations']
        self.assertEqual(['compared', 'arrived', 'lost'], [row['state'] for row in report])
        self.assertEqual({'lozenge': None}, report[0]['share_change'])

    def test_support_counts_distinct_physical_scanner_sites_and_reenrolment_does_not_count_duplicates(self):
        repeat = capture('capt-1', 'repeat-mark', count=100)
        others = [capture('capt-2', 'repeat-mark', station='near'), capture('capt-3', 'repeat-mark', station='near')]
        crops = book(repeat, repeat, *others)
        value = exposed_marks({'edition': 'fold-8', 'capture_book': crops, 'chosen': ['repeat-mark', 'missing'], 'needed': 2})
        self.assertEqual([False, True], [row['adequate'] for row in value['marks']])
        wanted = verify_request({'sample': crops, 'wanted': [{'mark': 'repeat-mark', 'required': 4}]})['requirements']
        self.assertEqual(['capt-1', 'capt-2', 'capt-3'], wanted[0]['captures'])
        self.assertFalse(wanted[0]['eligible'])

    def test_support_delta_preserves_weights_and_missing_vocabulary(self):
        compared = support_delta({'before': {'marks': {'a': 8, 'gone': 3}}, 'after': {'marks': {'a': 4, 'b': 1}}})
        self.assertEqual({'changed': [{'mark': 'a', 'before': 8, 'after': 4}],
                          'new_marks': ['b'], 'lost_marks': ['gone']}, compared)
