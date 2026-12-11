import unittest

from formcase.observations import CropBook, difference, shipment, station_quota, trace
from tests.decor import book, capture


class TestObservations(unittest.TestCase):
    def test_reordering_and_duplicate_receipts_preserve_source_identity(self):
        one, two = capture('p-1'), capture('p-2', 'dove')
        standard = book(one, two)
        replay = book(shards=[{'label': 'later', 'captures': [two]}, {'label': 'earlier', 'captures': [one, two]}])
        a, b = CropBook.receive(standard), CropBook.receive(replay)
        self.assertEqual(a.mark(), b.mark())
        self.assertEqual(1, b.redelivery)
        self.assertEqual(['p-1', 'p-2'], [row.capture for row in b.contents()])

    def test_conflicting_repeat_rejected_even_before_filtering(self):
        good = capture('conflict', revision='prior')
        other = dict(good, count=3)
        with self.assertRaisesRegex(ValueError, 'conflicting evidence for prior'):
            CropBook.receive(book(good, other))
        source = book(shards=[{'label': 'again', 'captures': []}, {'label': 'again', 'captures': [good]}])
        with self.assertRaisesRegex(ValueError, 'repeated file label'):
            CropBook.receive(source)

    def test_same_logical_identity_in_another_edition_is_different_evidence(self):
        x, y = capture('roll', count=2), capture('roll', count=4, revision='new')
        payload = book(x, y, y)
        inspected = shipment(payload)
        self.assertEqual({'counted': 1, 'other-edition': 1}, inspected['states'])
        self.assertEqual(1, inspected['replays'])
        self.assertEqual(2, inspected['files'][0]['distinct'])
        self.assertEqual(1, inspected['files'][0]['counted'])

    def test_parser_distinguishes_padding_rejected_and_qualification(self):
        blank = capture('padding', None, state='blank', count=0)
        reject = capture('discard', state='discarded')
        study = capture('check', state='qualification')
        result = shipment(book(blank, reject, study))
        self.assertEqual({'blank': 1, 'discarded': 1, 'qualification': 1}, result['states'])
        self.assertEqual(0, result['files'][0]['counted'])
        for invalid in (dict(blank, count=1), dict(reject, count=True), dict(study, mark='bad mark')):
            with self.subTest(invalid=invalid['capture']), self.assertRaises(ValueError):
                CropBook.receive(book(invalid))

    def test_trace_provides_first_file_and_missing_capture(self):
        old = capture('x', revision='older')
        new = capture('x')
        records = book(shards=[{'label': 'intake', 'captures': [old, new]}, {'label': 'retry', 'captures': [new]}])
        result = trace({'shipment': records, 'captures': ['unknown', 'x']})['records']
        self.assertEqual({'capture': 'unknown', 'matches': []}, result[0])
        self.assertEqual(['counted', 'other-edition'], [row['state'] for row in result[1]['matches']])
        self.assertEqual(['intake', 'intake'], [row['file'] for row in result[1]['matches']])

    def test_revision_diff_keeps_deletions_and_modified_field_names(self):
        previous = book(capture('gone'), capture('change', count=2), capture('keep'))
        now = book(capture('added'), capture('change', 'ring', count=4), capture('keep'))
        view = difference({'previous': previous, 'current': now})
        self.assertEqual(([['fold-8', 'added']], [['fold-8', 'gone']]), (view['arrived'], view['absent']))
        self.assertEqual([{'revision': 'fold-8', 'capture': 'change', 'changed': ['mark', 'count']}], view['revised'])
        self.assertNotEqual(view['old'], view['new'])

    def test_station_quota_counts_photographs_not_weight_or_replays(self):
        first = capture('only-east', station='east', count=9)
        second = capture('other-archive', station='west')
        reservations = [{'station': 'east', 'photos': 2}, {'station': 'south', 'photos': 1}]
        found = station_quota({'shipment': book(first, second, first), 'assigned': reservations})
        self.assertEqual(['east', 'south'], found['short'])
        self.assertEqual(['only-east'], found['stations'][0]['confirmed'])
        self.assertEqual('outside-roster', found['stations'][-1]['state'])

    def test_station_schedule_refuses_inconsistent_roster_at_same_station(self):
        quota = {'station': 'east', 'photos': 2}
        with self.assertRaisesRegex(ValueError, 'conflicting capture quota'):
            station_quota({'shipment': book(), 'assigned': [quota, dict(quota, photos=3)]})
        found = station_quota({'shipment': book(capture('ready', station='east')), 'assigned': [dict(quota, photos=1)]*2})
        self.assertEqual([], found['short'])
        self.assertEqual(1, len(found['stations']))
