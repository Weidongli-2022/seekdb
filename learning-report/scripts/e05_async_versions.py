import sqlite3

db = sqlite3.connect(':memory:', isolation_level=None)
db.executescript('''
CREATE TABLE asset (
    sku TEXT PRIMARY KEY, incarnation INTEGER, source_rev INTEGER,
    definition_rev INTEGER, request_id TEXT, state TEXT, result TEXT
);
''')

def publish(job, level, value):
    sku, incarnation, source, definition, request = job
    sql, args = 'sku=?', (sku,)
    if level >= 1:
        sql += " AND state='PENDING'"
    if level >= 2:
        sql += ' AND source_rev=? AND definition_rev=?'
        args += (source, definition)
    if level >= 3:
        sql += ' AND incarnation=? AND request_id=?'
        args += (incarnation, request)
    return db.execute(f"UPDATE asset SET state='READY', result=? WHERE {sql}",
                      (value,) + args).rowcount

old = ('R1', 1, 1, 1, 'T1')

def insert(job):
    db.execute("INSERT INTO asset VALUES (?, ?, ?, ?, ?, 'PENDING', NULL)", job)

def case(change, order, level):
    db.execute('DELETE FROM asset')
    insert(old)
    if change == 'source':
        db.execute("UPDATE asset SET source_rev=2, request_id='T2'")
        new = ('R1', 1, 2, 1, 'T2')
    elif change == 'definition':
        db.execute("UPDATE asset SET definition_rev=2, request_id='T2'")
        new = ('R1', 1, 1, 2, 'T2')
    elif change == 'retry':
        db.execute("UPDATE asset SET request_id='T2'")
        new = ('R1', 1, 1, 1, 'T2')
    else:
        db.execute("DELETE FROM asset WHERE sku='R1'")
        new = ('R1', 2, 1, 1, 'T2')
        insert(new)
    calls = {'T1': (old, 'old'), 'T2': (new, 'new')}
    counts = tuple(publish(calls[t][0], level, calls[t][1]) for t in order)
    value = db.execute('SELECT result FROM asset').fetchone()[0]
    print(change, order, level, counts, value)
    return counts, value

old_first, new_first = ('T1', 'T2'), ('T2', 'T1')
assert case('source', new_first, 0) == ((1, 1), 'old')
assert case('source', new_first, 2) == ((1, 0), 'new')
for change in ('source', 'definition'):
    assert case(change, old_first, 1) == ((1, 0), 'old')
    assert case(change, old_first, 2) == ((0, 1), 'new')
for change in ('retry', 'reinsert'):
    assert case(change, old_first, 2) == ((1, 0), 'old')
    assert case(change, old_first, 3) == ((0, 1), 'new')
db.execute('DELETE FROM asset')
assert publish(old, 3, 'old') == 0
assert db.execute('SELECT count(*) FROM asset').fetchone() == (0,)
db.close()
