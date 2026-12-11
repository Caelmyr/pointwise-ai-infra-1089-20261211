"""Keep the field kit, staged reference pages and retrieval records in SQLite."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from ..observations import canonical


class UnknownKey(ValueError):
    """No loan desk record has the requested name."""


class ChangedKey(ValueError):
    """The proposed retry conflicts with an existing locked record."""


class Shelves:
    def __init__(self, filename):
        self.filename = Path(filename)

    @contextmanager
    def session(self, *, write=False):
        self.filename.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.filename, timeout=2)
        try:
            conn.execute('CREATE TABLE IF NOT EXISTS file(shelf TEXT, alternate TEXT, ref TEXT, payload TEXT NOT NULL,'
                         ' PRIMARY KEY(shelf, alternate, ref)) WITHOUT ROWID')
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            with conn:
                yield Records(conn)
        finally:
            conn.close()


class Records:
    def __init__(self, conn):
        self.conn = conn

    def find(self, shelf, alternate, ref):
        selected = self.conn.execute('SELECT payload FROM file WHERE shelf=? AND alternate=? AND ref=?',
                                     (shelf, alternate, ref)).fetchone()
        return json.loads(selected[0]) if selected else None

    def fetch(self, shelf, alternate, ref):
        item = self.find(shelf, alternate, ref)
        if item is None:
            raise UnknownKey(f'{shelf} record {ref} not found')
        return item

    def store(self, shelf, alternate, ref, body):
        was = self.find(shelf, alternate, ref)
        if was is None:
            self.conn.execute('INSERT INTO file VALUES(?, ?, ?, ?)', (shelf, alternate, ref, canonical(body)))
        elif was != body:
            raise ChangedKey(f'{shelf} record {ref} already locked with different data')
        return body

    def branch(self, shelf, alternate):
        rows = self.conn.execute('SELECT payload FROM file WHERE shelf=? AND alternate=? ORDER BY ref', (shelf, alternate))
        return [json.loads(payload[0]) for payload in rows]

    def page(self, shelf, alternate, after, limit):
        query = 'SELECT payload FROM file WHERE shelf=? AND alternate=? AND ref>? ORDER BY ref LIMIT ?'
        return [json.loads(raw[0]) for raw in self.conn.execute(query, (shelf, alternate, after, limit))]

    def counts(self):
        return dict(self.conn.execute('SELECT shelf, COUNT(*) FROM file GROUP BY shelf ORDER BY shelf').fetchall())

    def integrity(self):
        return [item[0] for item in self.conn.execute('PRAGMA quick_check')]
