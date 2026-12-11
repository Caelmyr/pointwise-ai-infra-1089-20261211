"""Bounded UTF-8 JSON handling for the physical museum desk."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import urlsplit

from ..ledger import ChangedKey, UnknownKey
from ..observations import canonical
from .control import ACTIONS, act


class RejectedRequest(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def reject_duplicate(entries):
    fields = {}
    for key, value in entries:
        if key in fields:
            raise ValueError(f'duplicate JSON field {key}')
        fields[key] = value
    return fields


def parse(body):
    return json.loads(body, object_pairs_hook=reject_duplicate)


def decode_payload(headers, source):
    media = headers.get('Content-Type', '').partition(';')[0].lower().strip()
    if media != 'application/json':
        raise RejectedRequest(415, 'expected UTF-8 JSON request')
    if headers.get('Transfer-Encoding'):
        raise RejectedRequest(400, 'framed transfer body is unsupported')
    lengths = headers.get_all('Content-Length', []) if hasattr(headers, 'get_all') else [headers.get('Content-Length', '')]
    if len(lengths) != 1:
        raise RejectedRequest(411, 'exactly one content length is required')
    raw = lengths[0]
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 9:
        raise RejectedRequest(411, 'content length must be numeric')
    size = int(raw)
    if size > 4_000_000:
        raise RejectedRequest(413, 'desk request exceeds available memory')
    data = source.read(size)
    if len(data) != size:
        raise RejectedRequest(400, 'request is truncated')
    try:
        return parse(data.decode('utf-8'))
    except (UnicodeError, ValueError) as failure:
        raise RejectedRequest(400, str(failure)) from failure


def respond(shelves, method, path, payload):
    route = urlsplit(path).path
    if method == 'GET' and route == '/healthz':
        return 200, {'service': 'formcase', 'state': 'ready'}
    if method == 'GET' and route == '/routes':
        return 200, {'get': ['/healthz', '/routes'], 'post': [f'/desk/{task}' for task in ACTIONS]}
    if not route.startswith('/desk/') or route[6:] not in ACTIONS:
        return 404, {'error': 'unknown desk request'}
    if method != 'POST':
        return 405, {'error': 'desk operation requires POST'}
    try:
        return 200, act(shelves, route[6:], payload())
    except RejectedRequest as error:
        return error.status, {'error': str(error)}
    except UnknownKey as error:
        return 404, {'error': str(error)}
    except ChangedKey as error:
        return 409, {'error': str(error)}
    except (KeyError, TypeError, ValueError) as error:
        return 422, {'error': str(error)}


def listen(host, port, shelves):
    class MuseumHandler(BaseHTTPRequestHandler):
        def exchange(self):
            status, data = respond(shelves, self.command, self.path, lambda: decode_payload(self.headers, self.rfile))
            packet = canonical(data).encode('ascii')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(packet)))
            self.end_headers()
            self.wfile.write(packet)

        do_GET = exchange
        do_POST = exchange

        def log_message(self, format_text, *parts):
            return

    return ThreadingHTTPServer((host, port), MuseumHandler)
