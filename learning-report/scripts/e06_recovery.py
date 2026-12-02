import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

schema = '''
CREATE TABLE asset (id INTEGER PRIMARY KEY, source_rev INTEGER,
    request_id TEXT, state TEXT, result TEXT);
CREATE TABLE job (id TEXT PRIMARY KEY, state TEXT);
INSERT INTO asset VALUES (1, 1, 'T1', 'READY', 'old');
'''
publish = '''UPDATE asset SET state='READY', result='new'
WHERE id=1 AND source_rev=2 AND request_id='T2' AND state='PENDING' '''

def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute('PRAGMA synchronous=FULL')
    return db

def schedule(db):
    db.execute('BEGIN')
    db.execute("UPDATE asset SET source_rev=2,request_id='T2',state='PENDING',result=NULL")
    db.execute("INSERT INTO job VALUES ('T2', 'PENDING')")

worker = '''
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
db.execute('PRAGMA synchronous=FULL')
db.execute("UPDATE job SET state='RUNNING' WHERE id='T2'")
if sys.argv[2] == 'True':
    assert db.execute(sys.argv[3]).rowcount == 1
os._exit(23)
'''

with TemporaryDirectory() as tmp:
    for published in (False, True):
        p = Path(tmp) / f'worker-{published}.db'
        with closing(connect(p)) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript(schema)
            schedule(db)
            with closing(connect(p)) as reader:
                assert reader.execute('SELECT count(*) FROM job').fetchone() == (0,)
                assert reader.execute('SELECT state, result FROM asset').fetchone() == ('READY', 'old')
            db.execute('ROLLBACK')
            assert db.execute('SELECT count(*) FROM job').fetchone() == (0,)
            assert db.execute('SELECT state, result FROM asset').fetchone() == ('READY', 'old')
            if not published:
                print('after rollback: READY old, jobs: 0')
            schedule(db)
            db.execute('COMMIT')
        run = subprocess.run([sys.executable, '-c', worker, str(p), str(published), publish])
        assert run.returncode == 23
        with closing(connect(p)) as db:
            before = db.execute('SELECT state, result FROM asset').fetchone()
            assert db.execute('SELECT state FROM job').fetchone() == ('RUNNING',)
            db.execute('BEGIN')
            changed = db.execute(publish).rowcount
            db.execute("UPDATE job SET state='DONE' WHERE id='T2'")
            db.execute('COMMIT')
            after = db.execute('SELECT state, result FROM asset').fetchone()
            print('published before exit:', published, before, 'updated:', changed, 'after:', after)
            assert changed == (0 if published else 1) and after == ('READY', 'new')
