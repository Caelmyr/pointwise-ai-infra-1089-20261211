from contextlib import redirect_stdout
from email.message import Message
from http.client import HTTPConnection
from io import BytesIO, StringIO
import json
from threading import Thread
import unittest
from unittest.mock import patch

from formcase.__main__ import main
from formcase.terminal import act, listen, parse, shuffle_intake, time_fit, tour
from formcase.terminal.serving import RejectedRequest, decode_payload, respond
from tests.decor import archive, calibration, image, make_kit, read_object


class TestTerminal(unittest.TestCase):
    def setUp(self):
        self.desk = archive(self)

    def test_benchmark_handles_partial_last_file_without_losing_exposure(self):
        stats = time_fit(self.desk, 52, 2)
        self.assertEqual((52, 52, 2, 2), (stats['input_crops'], stats['sightings'], stats['files'],stats['iterations']))
        self.assertGreater(stats['peak_bytes'], 0)
        self.assertGreaterEqual(stats['worst_ms'], stats['median_ms'])
        with self.assertRaisesRegex(ValueError, 'row count'):
            time_fit(self.desk, 49*96+1, 2)

    def test_real_demo_reopens_old_receipts_in_field_package(self):
        view = tour(self.desk)
        self.assertEqual('packed', view['certified']['state'])
        self.assertEqual(['drawer-three','drawer-seven'], [row['box'] for row in view['outcomes']])
        self.assertEqual(['amber-rubbing','gray-rubbing'], view['mailbag_review']['retrieved'])
        self.assertEqual(view, tour(self.desk))

    def test_fuzz_preserves_canonical_packets_but_rejects_each_weight_conflict(self):
        observed = shuffle_intake(self.desk, 6, 37)
        self.assertEqual({'cases':6,'seed':37,'canonical_replays':6,'conflicting_replays':6}, observed)
        self.assertEqual(observed, shuffle_intake(self.desk, 6, 37))
        self.assertFalse(self.desk.filename.is_file())

    def test_cli_reads_stdin_using_same_public_fit_contract(self):
        out = StringIO()
        with redirect_stdout(out), patch('sys.stdin', StringIO(json.dumps(calibration()))):
            main(['--archive',str(self.desk.filename),'fit'])
        self.assertEqual(act(self.desk,'fit',calibration()), json.loads(out.getvalue()))
        self.assertFalse(self.desk.filename.is_file())

    def test_decode_rejects_truncation_invalid_utf8_and_nested_duplicates(self):
        wrong = b'{"seat":{"slot":3,"slot":4}}'
        for payload, length in ((wrong,len(wrong)),(b'{}',9),(b'\xff',1)):
            with self.subTest(payload=payload), self.assertRaises(RejectedRequest) as failure:
                decode_payload({'Content-Type':'application/json','Content-Length':str(length)}, BytesIO(payload))
            self.assertEqual(400, failure.exception.status)
        with self.assertRaisesRegex(ValueError, 'duplicate JSON field station'):
            parse('{"station":1,"station":2}')

    def test_http_duplicate_lengths_are_refused_before_consuming_body(self):
        headers = Message()
        headers.add_header('Content-Type','application/json')
        headers.add_header('Content-Length','2')
        headers.add_header('Content-Length','8')
        stream = BytesIO(b'{}')
        with self.assertRaises(RejectedRequest) as invalid:
            decode_payload(headers, stream)
        self.assertEqual(411, invalid.exception.status)
        self.assertEqual(0, stream.tell())

    def test_content_types_and_size_envelope_return_useful_statuses(self):
        data = '{"surface":"拓片"}'.encode('utf-8')
        headers = {'Content-Type':'application/json; charset=utf-8','Content-Length':str(len(data))}
        self.assertEqual({'surface':'拓片'}, decode_payload(headers, BytesIO(data)))
        for mutation, status in (({'Content-Type':'text/plain'},415), ({'Content-Length':'4000010'},413),
                                 ({'Content-Length':'unknown'},411), ({'Transfer-Encoding':'chunked'},400)):
            with self.subTest(status=status), self.assertRaises(RejectedRequest) as value:
                decode_payload(dict(headers,**mutation), BytesIO(data))
            self.assertEqual(status,value.exception.status)

    def test_metadata_and_disallowed_methods_do_not_read_request_body(self):
        def body():
            raise AssertionError('metadata route consumes request body')

        self.assertEqual(405,respond(self.desk,'GET','/desk/pack',body)[0])
        self.assertEqual(404,respond(self.desk,'GET','/desk/missing',body)[0])
        self.assertEqual(200,respond(self.desk,'GET','/healthz',body)[0])
        self.assertIn('/desk/read',respond(self.desk,'GET','/routes',body)[1]['post'])

    def test_http_desk_can_fit_package_retrieve_and_read_from_real_connection(self):
        with listen('127.0.0.1',0,self.desk) as station:
            worker = Thread(target=station.serve_forever,kwargs={'poll_interval':.01})
            worker.start()
            try:
                def post(method, payload):
                    conn = HTTPConnection(*station.server_address,timeout=2)
                    try:
                        conn.request('POST','/desk/'+method,json.dumps(payload),{'Content-Type':'application/json'})
                        result = conn.getresponse()
                        return result.status,json.loads(result.read())
                    finally:
                        conn.close()

                status, fitted = post('fit',calibration())
                self.assertEqual(200,status)
                self.assertEqual('0',fitted['coverage_gap'])
                status, staged = post('stage',image())
                self.assertEqual(200,status)
                self.assertEqual('packed',post('pack',make_kit(fitted,proofs=[staged]))[1]['state'])
                mark = read_object()
                self.assertEqual(404,post('read',mark)[0])
                status, picked = post('scan',mark)
                self.assertEqual((200,'spot-1'),(status,picked['box']))
                self.assertEqual((200,picked),post('read',mark))
                self.assertEqual(409,post('scan',dict(mark,mark='other'))[0])
                self.assertEqual(422,post('scan',{})[0])
            finally:
                station.shutdown()
                worker.join(timeout=2)
