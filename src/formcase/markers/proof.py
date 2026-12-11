"""Represent offline reference leaves and live optical mark readings."""
from ..observations import bag, get, name, stamp, whole


def pattern(value):
    cells = bag(value, 'mark vector', 8)
    if len(cells) != 4:
        raise ValueError('mark vector needs four cells')
    return [whole(item, 'cell', 0, 255) for item in cells]


def reference(body):
    page = {'id': name(get(body, 'id'), 'reference leaf'),
            'mark': name(get(body, 'mark'), 'mark'),
            'box': name(get(body, 'box'), 'drawer location'),
            'revision': name(get(body, 'revision'), 'edition'),
            'pattern': pattern(get(body, 'pattern'))}
    return dict(page, stamp=stamp(page))


def verified_proof(body):
    page = reference(body)
    if get(body, 'stamp') != page['stamp']:
        raise ValueError('reference crop varies from its signed page')
    return page


def ticket(body):
    return {'kit': name(get(body, 'kit'), 'kit'), 'object': name(get(body, 'object'), 'object'),
            'mark': name(get(body, 'mark'), 'mark'),
            'observed': pattern(body['observed']) if body.get('observed') is not None else None}
