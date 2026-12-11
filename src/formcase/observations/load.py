"""Consolidate the capture inventory while retaining the original delivery layout."""
from dataclasses import dataclass

from .forms import Exposure, bag, get, name, stamp


@dataclass(frozen=True)
class CropBook:
    revision: str
    chunks: tuple
    redelivery: int

    @classmethod
    def receive(cls, body):
        revision = name(get(body, 'revision'), 'training revision')
        known, labels, files = {}, set(), []
        replays = 0
        for part in bag(get(body, 'shards'), 'capture files', 96):
            label = name(get(part, 'label'), 'capture file')
            if label in labels:
                raise ValueError(f'repeated file label {label}')
            labels.add(label)
            added = []
            for item in bag(get(part, 'captures'), 'captures', 4096):
                item = Exposure.build(item)
                pair = (item.revision, item.capture)
                prior = known.get(pair)
                if prior is None:
                    known[pair] = item
                    added.append(item)
                elif prior == item:
                    replays += 1
                else:
                    raise ValueError(f'capture {item.capture} has conflicting evidence for {item.revision}')
            files.append((label, tuple(added)))
        return cls(revision, tuple(files), replays)

    def valid(self, crop):
        return crop.revision == self.revision and crop.state == 'confirmed'

    def contents(self):
        whole = [item for _, rows in self.chunks for item in rows]
        return sorted(whole, key=lambda item: (item.revision, item.capture))

    def mark(self):
        return stamp({'revision': self.revision, 'captures': [item.package() for item in self.contents()]})
