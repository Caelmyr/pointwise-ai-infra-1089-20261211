"""Locate a box or keep its physical object on the comparison rack."""
from ..observations import stamp


def locate(kit, reading, archive, *, browse_master=True):
    choices = kit['words'].get(reading['mark'], [])
    proof = None
    if len(choices) == 1:
        reason, answer = 'printed-word', choices[0]
    elif not choices:
        reason, answer = 'mark-unlisted', None
    else:
        sources = archive if browse_master else kit['proofs']
        hits = [leaf for leaf in sources if leaf['revision'] == kit['revision'] and leaf['mark'] == reading['mark']
                and leaf['box'] in choices and reading['observed'] == leaf['pattern']]
        if len({leaf['box'] for leaf in hits}) == 1:
            leaf = min(hits, key=lambda candidate: candidate['id'])
            reason, answer = 'reference-match', leaf['box']
            proof = leaf['id']
        else:
            reason, answer = 'reference-unresolved', None
    result = {'object': reading['object'], 'kit': reading['kit'], 'mark': reading['mark'],
              'outcome': 'retrieve' if answer else 'manual-comparison', 'box': answer,
              'reason': reason, 'reference': proof, 'edition': kit['revision'], 'kit_stamp': kit['fingerprint']}
    return dict(result, seal=stamp(result))
