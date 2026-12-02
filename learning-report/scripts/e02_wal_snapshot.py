import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

def setup(db):
    assert db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    db.execute('CREATE TABLE goods (sku TEXT PRIMARY KEY, price INTEGER)')
    db.execute("INSERT INTO goods VALUES ('P', 129)")

def price(db):
    return db.execute("SELECT price FROM goods WHERE sku='P'").fetchone()[0]

child = '''
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
db.execute('PRAGMA synchronous=FULL')
db.execute('PRAGMA wal_autocheckpoint=0')
db.execute('BEGIN IMMEDIATE')
db.execute("UPDATE goods SET price=89 WHERE sku='P'")
if sys.argv[2] == 'True':
    db.execute('COMMIT')
os._exit(0)
'''

with TemporaryDirectory() as tmp:
    path = Path(tmp) / 'snapshot.db'
    with closing(sqlite3.connect(path, isolation_level=None)) as w, \
         closing(sqlite3.connect(path, isolation_level=None)) as r:
        setup(w)
        r.execute('BEGIN')
        before = price(r)
        w.execute('BEGIN IMMEDIATE')
        w.execute("UPDATE goods SET price=89 WHERE sku='P'")
        w.execute('COMMIT')
        during = price(r)
        r.execute('COMMIT')
        print('same reader, then new read:', (before, during, price(r)))
        assert (before, during, price(r)) == (129, 129, 89)
    for committed in (False, True):
        path = Path(tmp) / f'exit-{committed}.db'
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            setup(db)
        subprocess.run([sys.executable, '-c', child, str(path), str(committed)],
                       check=True)
        if committed:
            assert path.with_name(path.name + '-wal').stat().st_size > 0
        with closing(sqlite3.connect(path)) as db:
            result = price(db)
            print('exit after commit:', committed, 'reopened price:', result)
            assert result == (89 if committed else 129)
