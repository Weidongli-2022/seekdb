"""Run the report experiments and save observations before drawing figures."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import sqlite3
import subprocess
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import faiss
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
IMAGES = ROOT / 'images'
DATA.mkdir(exist_ok=True)
IMAGES.mkdir(exist_ok=True)
LATENCIES: list[dict] = []


def original_experiments():
    names = ['e01_sql_index.py', 'e02_wal_snapshot.py', 'e03_filter.py',
             'e05_async_versions.py', 'e06_recovery.py']
    results = []
    for name in names:
        run = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'scripts' / name)],
                             text=True, encoding='utf-8', capture_output=True, check=True)
        (DATA / (name[:-3] + '.txt')).write_text(run.stdout, encoding='utf-8')
        results.append({'script': name, 'exit_code': run.returncode, 'stdout': run.stdout})
        print('PASS', name, flush=True)
    return results


def sql_index():
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE resource (id INTEGER PRIMARY KEY, collection_id INTEGER, '
               'active INTEGER, seq INTEGER, title TEXT)')
    db.executemany('INSERT INTO resource VALUES (?, ?, ?, ?, ?)',
                   ((i + 1, i % 10, i // 10 % 2, i // 20, f'doc-{i+1}')
                    for i in range(10_000)))
    query = ('SELECT {} FROM resource WHERE collection_id=3 AND active=1 '
             'AND seq>=490 ORDER BY seq')
    results = []
    baseline = None

    def observe(name, columns):
        nonlocal baseline
        sql = query.format(columns)
        plan = [r[-1] for r in db.execute('EXPLAIN QUERY PLAN ' + sql)]
        steps = 0

        def progress():
            nonlocal steps
            steps += 1
            return 0

        db.set_progress_handler(progress, 1)
        rows = db.execute(sql).fetchall()
        db.set_progress_handler(None, 0)
        if baseline is None:
            baseline = rows
        assert [r[:2] for r in rows] == baseline
        results.append({'case': name, 'plan': plan, 'rows': len(rows), 'vm_steps': steps,
                        'first_row': rows[0], 'last_row': rows[-1]})

    observe('scan', 'id, seq')
    db.execute('CREATE INDEX idx_a ON resource(collection_id, active, seq)')
    db.execute('ANALYZE')
    observe('equality_before_range', 'id, seq')
    observe('with_title_lookup', 'id, seq, title')
    db.execute('DROP INDEX idx_a')
    db.execute('CREATE INDEX idx_b ON resource(collection_id, seq, active)')
    db.execute('ANALYZE')
    observe('range_before_active', 'id, seq')
    assert len(baseline) == 10
    db.close()
    return results


def wal_checkpoint():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'checkpoint.db'
        with closing(sqlite3.connect(path, isolation_level=None)) as anchor:
            anchor.execute('PRAGMA journal_mode=WAL')
            anchor.execute('PRAGMA synchronous=FULL')
            anchor.execute('PRAGMA wal_autocheckpoint=0')
            anchor.execute('CREATE TABLE goods (id INTEGER PRIMARY KEY, price INTEGER)')
            anchor.execute('INSERT INTO goods VALUES (1,129)')
            anchor.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            child = """
import os, sqlite3, sys
db=sqlite3.connect(sys.argv[1],isolation_level=None)
db.execute('PRAGMA synchronous=FULL')
db.execute('PRAGMA wal_autocheckpoint=0')
db.execute('BEGIN IMMEDIATE')
db.execute('UPDATE goods SET price=89 WHERE id=1')
db.execute('COMMIT')
os._exit(23)
"""
            p = subprocess.run([sys.executable, '-c', child, str(path)])
            assert p.returncode == 23
            wal = Path(str(path) + '-wal')
            wal_bytes = wal.stat().st_size
            before_checkpoint = hashlib.sha256(path.read_bytes()).hexdigest()
            with closing(sqlite3.connect(path)) as reader:
                price = reader.execute('SELECT price FROM goods').fetchone()[0]
                integrity = reader.execute('PRAGMA integrity_check').fetchone()[0]
            checkpoint_result = anchor.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
            after = hashlib.sha256(path.read_bytes()).hexdigest()
            with closing(sqlite3.connect(path)) as reader:
                price_after_checkpoint = reader.execute('SELECT price FROM goods').fetchone()[0]
            assert price == 89 and integrity == 'ok'
            assert price_after_checkpoint == 89
            assert before == before_checkpoint and before != after
            assert wal_bytes > 0 and wal.stat().st_size == 0
            return {'before_main_sha256': before, 'after_commit_main_sha256': before_checkpoint,
                    'after_checkpoint_main_sha256': after, 'wal_bytes_after_commit': wal_bytes,
                    'wal_bytes_after_checkpoint': wal.stat().st_size, 'reopened_price': price,
                    'price_after_checkpoint': price_after_checkpoint,
                    'checkpoint_result': checkpoint_result, 'integrity_check': integrity,
                    'fault': 'process exit after COMMIT; OS continues running'}


def filters():
    cases = {'near': {1, 2, 3, 7, 13, 20}, 'far': {15, 16, 17, 18, 19, 20}}
    rows = []
    for limit in [10, 16, 17]:
        item = {'limit': limit}
        for name, eligible in cases.items():
            exact = sorted(eligible)[:3]
            found = [i for i in range(1, limit + 1) if i in eligible][:3]
            item[name] = {'found': found, 'recall': len(set(found) & set(exact)) / 3}
        rows.append(item)
    def enough(n, p=.3, k=3):
        return 1 - sum(math.comb(n, i) * p**i * (1-p)**(n-i) for i in range(k))
    target_n = next(n for n in range(3, 200) if enough(n) >= .95)
    return {'rows': rows, 'binomial_p_at_10': enough(10),
            'binomial_n_for_95_percent': target_n,
            'binomial_p_at_target': enough(target_n), 'assumption': 'independent Bernoulli p=0.3'}


def vector_bench():
    faiss.omp_set_num_threads(1)
    rng = np.random.default_rng(2026)
    n, d, nq, k = 20_000, 64, 1_500, 10
    xb = rng.standard_normal((n, d), dtype=np.float32)
    xq = rng.standard_normal((nq, d), dtype=np.float32)
    qs = [xq[i:i+1] for i in range(nq)]
    exact = faiss.IndexFlatL2(d)
    exact.add(xb)
    _, blas_expected = exact.search(xq, k)
    # Use the direct L2 kernel for a consistent float32 reference.
    faiss.cvar.distance_compute_blas_threshold = 2**31-1
    _, expected = exact.search(xq, k)
    truth = [set(x.tolist()) for x in expected]

    def measure(index, algo, config, run):
        for q in qs[:150]:
            index.search(q, k)
        found, ns = [], []
        start_total = perf_counter_ns()
        for q in qs:
            start = perf_counter_ns()
            _, ids = index.search(q, k)
            ns.append(perf_counter_ns() - start)
            found.append(ids[0])
        seconds = (perf_counter_ns() - start_total) / 1e9
        hits = [len(set(ids.tolist()) & ref) for ids, ref in zip(found, truth)]
        for i, (elapsed, hit) in enumerate(zip(ns, hits)):
            LATENCIES.append({'algorithm': algo, 'configuration': config, 'run': run,
                              'query_id': i, 'latency_ns': elapsed, 'hits_at_10': hit})
        return {'run': run, 'recall': sum(hits) / (nq*k), 'qps': nq/seconds,
                'p50_ms': median(ns)/1e6,
                'p99_ms': sorted(ns)[math.ceil(.99*nq)-1]/1e6, 'total_seconds': seconds}

    def summary(samples):
        return {m: median(r[m] for r in samples)
                for m in ['recall', 'qps', 'p50_ms', 'p99_ms']}

    start = perf_counter_ns()
    h = faiss.IndexHNSWFlat(d, 12)
    h.hnsw.efConstruction = 80
    h.add(xb)
    build12 = (perf_counter_ns()-start)/1e9
    bytes12 = len(faiss.serialize_index(h))
    efs = [16, 40, 100, 200, 400]
    hruns = {ef: [] for ef in efs}
    for run, order in enumerate([efs, [400, 16, 40, 100, 200], [100, 200, 400, 16, 40]], 1):
        for ef in order:
            h.hnsw.efSearch = ef
            hruns[ef].append(measure(h, 'HNSW', f'M12-ef{ef}', run))
    hrows = [{'ef_search': ef, **summary(hruns[ef]), 'runs': hruns[ef]} for ef in efs]
    print('HNSW M=12', json.dumps([{k: v for k, v in x.items() if k != 'runs'} for x in hrows]), flush=True)

    start = perf_counter_ns()
    h24 = faiss.IndexHNSWFlat(d, 24)
    h24.hnsw.efConstruction = 80
    h24.add(xb)
    build24 = (perf_counter_ns()-start)/1e9
    h24.hnsw.efSearch = 100
    m24runs = [measure(h24, 'HNSW', 'M24-ef100', run) for run in range(1, 4)]
    graphs = [{'m': 12, 'build_seconds': build12, 'serialized_bytes': bytes12,
               **summary(hruns[100])},
              {'m': 24, 'build_seconds': build24, 'serialized_bytes': len(faiss.serialize_index(h24)),
               **summary(m24runs), 'runs': m24runs}]

    start = perf_counter_ns()
    ivf = faiss.IndexIVFFlat(faiss.IndexFlatL2(d), d, 64, faiss.METRIC_L2)
    ivf.train(xb)
    ivf.add(xb)
    ivf_build = (perf_counter_ns()-start)/1e9
    probes = [1, 4, 16, 64]
    iruns = {p: [] for p in probes}
    for run, order in enumerate([probes, [64, 1, 4, 16], [16, 64, 1, 4]], 1):
        for p in order:
            ivf.nprobe = p
            iruns[p].append(measure(ivf, 'IVF_FLAT', f'nprobe{p}', run))
    irows = []
    for p in probes:
        ivf.nprobe = p
        faiss.cvar.indexIVF_stats.reset()
        ivf.search(xq, k)
        irows.append({'nprobe': p, **summary(iruns[p]), 'runs': iruns[p],
                      'mean_scanned_vectors': faiss.cvar.indexIVF_stats.ndis/nq})
    assert irows[-1]['recall'] == 1.0
    _, full_ivf_ids = ivf.search(xq, k)
    boundary_cases = []
    for qi, (blas_ids, ivf_ids) in enumerate(zip(blas_expected, full_ivf_ids)):
        diff = sorted(set(blas_ids.tolist()) ^ set(ivf_ids.tolist()))
        if diff:
            boundary_cases.append({'query_id': qi, 'candidate_ids': diff,
                'squared_l2_float64': [float(np.sum((xb[j].astype('float64') -
                                                   xq[qi].astype('float64'))**2)) for j in diff]})
    batch_recall = sum(len(set(a.tolist()) & set(b.tolist()))
                       for a,b in zip(blas_expected,full_ivf_ids))/(nq*k)
    print('IVF_FLAT', json.dumps([{k: v for k, v in x.items() if k != 'runs'} for x in irows]), flush=True)
    return {'seed': 2026, 'n': n, 'dimension': d, 'queries': nq, 'k': k, 'threads': 1,
            'dtype': 'float32', 'distribution': 'independent standard Gaussian',
            'warmup_queries': 150, 'repeat': 3, 'hnsw': hrows, 'graphs': graphs,
            'ef_construction': 80, 'ivf_nlist': 64, 'ivf': irows,
            'ivf_build_seconds': ivf_build, 'ivf_serialized_bytes': len(faiss.serialize_index(ivf)),
            'reference_check': {'blas_batch_recall': batch_recall,
                                'direct_reference_recall': irows[-1]['recall'],
                                'boundary_cases': boundary_cases},
            'xb_sha256': hashlib.sha256(xb.tobytes()).hexdigest(),
            'xq_sha256': hashlib.sha256(xq.tobytes()).hexdigest()}


def draw_product(kind, rgb):
    image = Image.new('RGB', (180, 160), 'white')
    p = ImageDraw.Draw(image)
    if kind == 'bag':
        p.rounded_rectangle((48, 40, 130, 143), radius=16, fill=rgb)
        p.arc((66, 18, 112, 69), 180, 360, fill=rgb, width=10)
        p.rounded_rectangle((62, 94, 117, 127), radius=8, outline='white', width=3)
    elif kind == 'cup':
        p.rounded_rectangle((38, 43, 116, 139), radius=12, fill=rgb)
        p.arc((91, 55, 153, 119), 260, 100, fill=rgb, width=13)
        p.line((40, 54, 114, 54), fill='white', width=3)
    else:
        p.rounded_rectangle((48, 29, 131, 92), radius=8, fill=rgb)
        p.rounded_rectangle((36, 96, 143, 111), radius=5, fill=rgb)
        p.line((50, 109, 42, 145), fill=rgb, width=9)
        p.line((129, 109, 137, 145), fill=rgb, width=9)
    return image


def hybrid():
    products = [
        ('A', '红色 马克杯 陶瓷', 'cup', (235,25,25), True),
        ('B', '红色 旅行 背包', 'bag', (220,45,45), True),
        ('C', '蓝色 户外 背包', 'bag', (45,95,220), True),
        ('D', '红色 折叠椅 露营', 'chair', (220,60,60), True),
        ('E', '绿色 背包 轻便', 'bag', (45,165,80), True),
        ('F', '酒红色 背包 防水', 'bag', (170,30,55), False),
        ('G', '黄色 马克杯 陶瓷', 'cup', (230,185,35), True),
        ('H', '蓝色 折叠椅 露营', 'chair', (45,95,220), True),
    ]
    records = []
    query_tokens = ['红色', '户外', '背包']
    texts = [r[1].split() for r in products]
    df = Counter(t for ts in texts for t in set(ts))
    avgdl = sum(map(len,texts))/len(texts)
    qcolor = np.array([1., 0., 0.])
    for (pid, title, kind, rgb, active), ts in zip(products,texts):
        image = draw_product(kind, rgb)
        image.save(IMAGES / ('product_' + pid + '.png'))
        pixels = np.array(image, dtype=np.float64).reshape(-1,3)
        pixels = pixels[np.any(pixels < 245, axis=1)]
        # Solid foreground color, extracted from the saved image's pixels.
        vector = pixels.mean(axis=0)
        vector /= np.linalg.norm(vector)
        counts = Counter(ts)
        bm25 = 0.
        for t in query_tokens:
            tf = counts[t]
            idf = math.log(1+(len(texts)-df[t]+.5)/(df[t]+.5))
            bm25 += idf * tf * 2.2/(tf + 1.2*(.25+.75*len(ts)/avgdl))
        records.append({'id': pid, 'title': title, 'kind': kind, 'rgb': rgb, 'active': active,
                        'bm25': bm25, 'color_cosine': float(vector @ qcolor),
                        'color_vector': vector.tolist()})

    def search(depth, bags_only=False):
        eligible = [r for r in records if r['active'] and (not bags_only or r['kind']=='bag')]
        lex = sorted(eligible, key=lambda r: (-r['bm25'],r['id']))[:depth]
        color = sorted(eligible, key=lambda r: (-r['color_cosine'],r['id']))[:depth]
        scores = Counter()
        for ranking in [lex,color]:
            for rank,r in enumerate(ranking,1): scores[r['id']] += 1/(60+rank)
        fused = sorted(scores, key=lambda pid: (-scores[pid],pid))
        return {'depth': depth, 'bags_only': bags_only,
                'text_ranking': [r['id'] for r in lex], 'color_ranking':[r['id'] for r in color],
                'fused':fused, 'rrf_scores':dict(scores)}

    rows = [search(2), search(3), search(3,True)]
    assert [r['fused'][0] for r in rows] == ['B','A','B']
    return {'query': '红色 户外 背包', 'records': records, 'rrf_c': 60,
            'bm25_k1': 1.2, 'bm25_b': .75, 'tokenization': 'space-separated manually assigned terms',
            'rows':rows, 'image_encoder':'normalized mean foreground RGB',
            'text_color_encoder':'red keyword maps to [1,0,0]'}


def lease_and_group():
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'group.db'
        with closing(sqlite3.connect(path,isolation_level=None)) as w, \
             closing(sqlite3.connect(path,isolation_level=None)) as r:
            w.execute('PRAGMA journal_mode=WAL')
            w.executescript('''
CREATE TABLE asset(id INTEGER PRIMARY KEY, request_id TEXT, state TEXT, result TEXT);
CREATE TABLE job(id TEXT PRIMARY KEY, claim_epoch INTEGER, state TEXT);
INSERT INTO asset VALUES(1,'T2','PENDING',NULL);
INSERT INTO job VALUES('T2',1,'RUNNING');
CREATE TABLE ai_group(id INTEGER PRIMARY KEY, emb TEXT, emb_state TEXT, tags TEXT, tags_state TEXT);
INSERT INTO ai_group VALUES(1,NULL,'PENDING',NULL,'PENDING');
''')
            w.execute("UPDATE job SET claim_epoch=2 WHERE id='T2'")
            sql = '''UPDATE asset SET state='READY',result=?
WHERE id=1 AND request_id='T2' AND state='PENDING'
AND EXISTS(SELECT 1 FROM job WHERE id='T2' AND claim_epoch=? AND state='RUNNING')'''
            stale = w.execute(sql,('worker-A',1)).rowcount
            current = w.execute(sql,('worker-B',2)).rowcount
            value = w.execute('SELECT result FROM asset').fetchone()[0]
            assert (stale,current,value)==(0,1,'worker-B')
            before = r.execute('SELECT emb_state,tags_state FROM ai_group').fetchone()
            w.execute('BEGIN')
            w.execute("UPDATE ai_group SET emb='[1,0]',emb_state='READY' WHERE id=1")
            while_open = r.execute('SELECT emb_state,tags_state FROM ai_group').fetchone()
            w.execute("UPDATE ai_group SET tags_state='FAILED' WHERE id=1")
            w.execute('COMMIT')
            after = r.execute('SELECT emb_state,tags_state FROM ai_group').fetchone()
            assert before==while_open==('PENDING','PENDING') and after==('READY','FAILED')
            return {'lease':{'stale_rows':stale,'current_rows':current,'result':value},
                    'group':{'before':before,'during_publish_transaction':while_open,'after':after}}


def main():
    cpu = platform.processor() or platform.machine()
    if os.name == 'nt':
        hardware = subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command',
             '(Get-CimInstance Win32_Processor | Select-Object -First 1).Name'],
            capture_output=True, text=True, timeout=20, check=False)
        if hardware.returncode == 0 and hardware.stdout.strip():
            cpu = hardware.stdout.strip()
    results = {'environment':{'date':datetime.now().astimezone().isoformat(),
               'platform':platform.platform(), 'python':platform.python_version(),
               'cpu':cpu,
               'sqlite':sqlite3.sqlite_version,'numpy':np.__version__,'faiss':faiss.__version__},
               'original_experiments': original_experiments(),
               'sql_index':sql_index(), 'wal_checkpoint':wal_checkpoint(), 'filter':filters()}
    results['hybrid'] = hybrid()
    results['lease_and_group'] = lease_and_group()
    results['vector'] = vector_bench()
    with (DATA/'vector_latencies.csv').open('w',encoding='utf-8',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(LATENCIES[0]));out.writeheader();out.writerows(LATENCIES)
    (DATA/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('SAVED',DATA/'results.json',flush=True)
    print('All assertions passed. Latency samples:',len(LATENCIES),flush=True)


if __name__=='__main__':
    main()
