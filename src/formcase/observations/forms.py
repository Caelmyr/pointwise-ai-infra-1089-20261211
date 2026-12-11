"""Visible marks and machine review records from archive stations."""
from dataclasses import dataclass
import hashlib
import json
import re

NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}\Z')


def name(value, field):
    if not isinstance(value, str) or NAME.fullmatch(value) is None:
        raise ValueError(f'invalid {field}')
    return value


def whole(value, field, low=0, high=10**9):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'invalid {field}')
    return value


def bag(value, field, limit=256):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f'invalid {field}')
    return value


def get(body, key):
    if not isinstance(body, dict) or key not in body:
        raise ValueError(f'missing {key}')
    return body[key]


def canonical(body):
    return json.dumps(body, sort_keys=True, separators=(',', ':'), allow_nan=False)


def stamp(body):
    return hashlib.sha256(canonical(body).encode('ascii')).hexdigest()


@dataclass(frozen=True)
class Exposure:
    capture: str
    revision: str
    mark: str | None
    station: str
    state: str
    count: int

    @classmethod
    def build(cls, item):
        status, symbol = get(item, 'state'), get(item, 'mark')
        count = whole(get(item, 'count'), 'exposure count', 0, 10**6)
        if status == 'blank':
            if count != 0 or symbol is not None:
                raise ValueError('blank position must have zero count and no mark')
        elif status in ('confirmed', 'discarded', 'qualification'):
            name(symbol, 'mark')
            if not count:
                raise ValueError('image exposure requires a positive count')
        else:
            raise ValueError('unknown review state')
        return cls(name(get(item, 'capture'), 'capture'), name(get(item, 'revision'), 'revision'),
                   symbol, name(get(item, 'station'), 'station'), status, count)

    def package(self):
        return {'capture': self.capture, 'revision': self.revision, 'mark': self.mark,
                'station': self.station, 'state': self.state, 'count': self.count}
