import sqlite3

db = sqlite3.connect(':memory:')
db.execute('''CREATE TABLE resource (
    id INTEGER PRIMARY KEY, collection_id INTEGER, active INTEGER,
    seq INTEGER, title TEXT
)''')
db.executemany('INSERT INTO resource VALUES (?, ?, ?, ?, ?)', (
    (i + 1, i % 10, i // 10 % 2, i // 20, f'doc-{i + 1}')
    for i in range(10_000)
))
base = '''SELECT {} FROM resource
WHERE collection_id=3 AND active=1 AND seq>=490 ORDER BY seq'''

def read(cols):
    sql = base.format(cols)
    plan = [row[-1] for row in db.execute('EXPLAIN QUERY PLAN ' + sql)]
    rows = db.execute(sql).fetchall()
    print('; '.join(plan), 'rows:', len(rows))
    return rows

original = read('id, seq')
assert len(original) == 10
before_active = db.execute('''SELECT count(*) FROM resource
    WHERE collection_id=3 AND seq>=490''').fetchone()[0]
assert before_active == 20
print('rows satisfying collection_id and seq:', before_active)
db.execute('CREATE INDEX idx_a ON resource(collection_id, active, seq)')
db.execute('ANALYZE')
assert read('id, seq') == original
assert [row[:2] for row in read('id, seq, title')] == original
db.execute('DROP INDEX idx_a')
db.execute('CREATE INDEX idx_b ON resource(collection_id, seq, active)')
db.execute('ANALYZE')
assert read('id, seq') == original
db.close()
