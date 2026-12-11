"""Small valid intake and portable kit examples for the museum test suite."""
from pathlib import Path
from tempfile import TemporaryDirectory

from formcase.ledger import Shelves
from formcase.terminal import act


def capture(code, mark='lozenge', **extra):
    return dict({'capture': code, 'mark': mark, 'revision': 'fold-8', 'station': 'courtyard',
                 'count': 1, 'state': 'confirmed'}, **extra)


def book(*sheets, **extra):
    return dict({'revision': 'fold-8', 'shards': [{'label': 'whole-yard', 'captures': list(sheets)}]}, **extra)


def calibration():
    return book(capture('capture-1', count=2), capture('capture-2', 'blade', count=3),
                capture('capture-3', 'ring', count=2))


def image(article='draw-leaf', mark='lozenge', box='spot-1', revision='fold-8', pattern=(12, 47, 0, 31)):
    return {'id': article, 'mark': mark, 'box': box, 'revision': revision, 'pattern': list(pattern)}


def make_kit(fit, **extra):
    return dict({'kit': 'pocket-1', 'slots': 1, 'calibration': fit,
                 'base': {'blade': ['single-box'], 'lozenge': ['spot-1', 'spot-2']},
                 'words': {}, 'proofs': []}, **extra)


def read_object(unit='case-7', mark='lozenge', kit='pocket-1', seen=(12, 47, 0, 31)):
    return {'kit': kit, 'object': unit, 'mark': mark, 'observed': list(seen) if seen is not None else None}


def archive(case):
    work = Path(case.enterContext(TemporaryDirectory()))
    return Shelves(work/'bench.sqlite')


def ready(desk, kit='pocket-1'):
    audit = act(desk, 'fit', calibration())
    page = act(desk, 'stage', image())
    return act(desk, 'pack', make_kit(audit, kit=kit, proofs=[page]))['kit']
