from math import ceil

points = {i: (float(i), 0.0) for i in range(1, 21)}
ranked = sorted(points, key=lambda i: (sum(x*x for x in points[i]), i))
k = 3
front = {1, 2, 3, 7, 13, 20}
tail = {15, 16, 17, 18, 19, 20}
assert len(front) == len(tail) == 6
limits = (ceil(k / (len(front) / len(points))), 16, 17)

for name, eligible in [('front', front), ('tail', tail)]:
    exact = [i for i in ranked if i in eligible][:k]
    print(name, 'exact:', exact)
    results = []
    for limit in limits:
        found = [i for i in ranked[:limit] if i in eligible][:k]
        hits = len(set(found) & set(exact))
        results.append(hits)
        print('limit:', limit, 'returned:', found, 'hits:', hits)
    assert results == ([3, 3, 3] if name == 'front' else [0, 2, 3])
