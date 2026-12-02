"""Seed-level confidence intervals and matched candidate-minus-baseline deltas."""
from collections import defaultdict
import numbers
import numpy as np
from scipy.stats import t

GROUP = ('suite', 'scenario', 'profile', 'method')
NON_METRICS = set(GROUP) | {'seed', 'dataset_hash', 'status'}
RATES = {'success', 'valid', 'collision', 'stopped', 'false_stop', 'budget_exceeded'}


def validate_matched_rows(rows):
    hashes, seen = {}, set()
    for row in rows:
        key = tuple(row[k] for k in ('suite', 'scenario', 'profile', 'seed'))
        if key in hashes and hashes[key] != row['dataset_hash']:
            raise ValueError('Different input datasets supplied to competing methods')
        hashes[key] = row['dataset_hash']
        unique = key+(row['method'],)
        if unique in seen:
            raise ValueError('Duplicate method/seed trial')
        seen.add(unique)


def interval(values, binary=False):
    mean = float(np.mean(values))
    n = len(values)
    half = float(t.ppf(.975, n-1)*np.std(values, ddof=1)/np.sqrt(n)) if n > 1 else None
    low, high = (None, None) if half is None else (mean-half, mean+half)
    if binary:
        # Wilson score interval for a rate; avoids zero-width all-failure CIs.
        z = 1.959963984540054
        center = (mean+z*z/(2*n))/(1+z*z/n)
        spread = z*np.sqrt(mean*(1-mean)/n+z*z/(4*n*n))/(1+z*z/n)
        low, high = max(0., center-spread), min(1., center+spread)
    return dict(n=n, mean=mean, ci95_low=low, ci95_high=high,
                p50=float(np.percentile(values, 50)), p95=float(np.percentile(values, 95)))


def summarize(rows, paired=False):
    groups = defaultdict(list)
    for row in rows:
        for key, value in row.items():
            if key not in NON_METRICS and isinstance(value, numbers.Real) and np.isfinite(value):
                groups[tuple(row[g] for g in GROUP)+(key,)].append(float(value))
    return [dict(zip(GROUP+('metric',), key),
                 ci_method='wilson' if not paired and key[-1] in RATES else 'student_t',
                 **interval(values, binary=not paired and key[-1] in RATES))
            for key, values in sorted(groups.items())]


def paired_deltas(rows):
    index = {tuple(r[g] for g in ('suite', 'scenario', 'profile', 'seed', 'method')): r for r in rows}
    deltas = []
    for row in rows:
        if row['method'] == 'runtime_current':
            continue
        key = tuple(row[g] for g in ('suite', 'scenario', 'profile', 'seed'))+('runtime_current',)
        base = index.get(key)
        if base is None:
            continue
        delta = {k: row[k] for k in NON_METRICS if k in row}
        for metric, value in row.items():
            bv = base.get(metric)
            if metric not in NON_METRICS and isinstance(value, numbers.Real) and isinstance(bv, numbers.Real):
                delta[metric] = float(value)-float(bv)
        deltas.append(delta)
    return summarize(deltas, paired=True)
