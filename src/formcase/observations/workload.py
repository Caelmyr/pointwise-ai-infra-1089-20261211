"""Match incoming exposures to the station roster expected by the curator."""
from collections import defaultdict

from .forms import bag, get, name, whole
from .load import CropBook


def station_quota(body):
    book = CropBook.receive(get(body, 'shipment'))
    reserved = {}
    for item in bag(get(body, 'assigned'), 'station booking'):
        station = name(get(item, 'station'), 'station')
        expect = whole(get(item, 'photos'), 'required captures', 1)
        if reserved.setdefault(station, expect) != expect:
            raise ValueError(f'conflicting capture quota at {station}')
    arrived = defaultdict(list)
    for row in book.contents():
        if book.valid(row):
            arrived[row.station].append(row.capture)
    outcomes = []
    for station in sorted(reserved.keys() | arrived.keys()):
        quota = reserved.get(station)
        records = arrived[station]
        status = 'outside-roster' if quota is None else 'short' if len(records) < quota else 'ready'
        outcomes.append({'station': station, 'confirmed': records, 'quota': quota, 'state': status})
    return {'revision': book.revision, 'stations': outcomes,
            'short': [row['station'] for row in outcomes if row['state'] == 'short']}
