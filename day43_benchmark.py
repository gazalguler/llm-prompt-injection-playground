"""Paired run-level comparison of the Day 42 SQLite receiver schedules."""
import argparse
import json
from math import isfinite
from pathlib import Path
import random
from statistics import median

from day40_benchmark import environment, summarize
from day42_benchmark import admission_batch


PROTOCOL = 'sqlite-admission-paired-v1'
WORKERS = (2, 4)
CLAIMS = 48
PAIRS = 16
DRAWS = 10000
METRICS = ('median_ms', 'p95_ms')


def schedule(seed):
    rng = random.Random(seed)
    first = {}
    for workers in WORKERS:
        order = ['direct', 'serialized'] * (PAIRS // 2)
        rng.shuffle(order)
        first[workers] = order
    for pair in range(PAIRS):
        for workers in rng.sample(WORKERS, len(WORKERS)):
            yield pair + 1, workers, first[workers][pair]


def measure(seed, *, include_mean=False, versioned=False):
    metrics = (*METRICS, 'mean_ms') if include_mean else METRICS
    for workers in WORKERS:
        for serialized in (False, True):
            admission_batch(workers, workers, serialized)
    pairs = []
    for pair, workers, first in schedule(seed):
        row = {'pair': pair, 'workers': workers, 'first': first}
        second = 'serialized' if first == 'direct' else 'direct'
        for mode in (first, second):
            samples, elapsed = admission_batch(CLAIMS, workers, mode == 'serialized')
            if len(samples) != CLAIMS:
                raise RuntimeError('incomplete measured batch')
            stats = summarize(samples, elapsed)
            row[mode] = {key: stats[key] for key in metrics}
            if versioned:
                row[mode]['samples'] = stats['samples']
        pairs.append(row)
    metadata = {'schema_version': 1, 'protocol': PROTOCOL, 'latency_unit': 'ms'} if versioned else {}
    return {**metadata, 'environment': environment(), 'claims_per_run': CLAIMS, 'journal_mode': 'delete',
            'busy_timeout_ms': 200, 'schedule_seed': seed, 'pairs': pairs}


def latency_median(values):
    """Avoid overflow when the two middle finite values have the same sign."""
    center = median(values)
    if isfinite(center):
        return center
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle - 1] / 2 + ordered[middle] / 2


def paired_summary(pairs, metric, seed):
    direct = [row['direct'][metric] for row in pairs]
    serialized = [row['serialized'][metric] for row in pairs]
    differences = [b - a for a, b in zip(direct, serialized)]
    rng = random.Random(seed)
    estimates = sorted(latency_median(rng.choices(differences, k=len(pairs))) for _ in range(DRAWS))
    # Nearest ranks for 2.5% and 97.5% of 10,000 sorted bootstrap medians.
    return {'direct_median': latency_median(direct), 'direct_range': [min(direct), max(direct)],
            'serialized_median': latency_median(serialized),
            'serialized_range': [min(serialized), max(serialized)],
            'median_paired_difference': latency_median(differences),
            'ci95': [estimates[DRAWS // 40 - 1], estimates[DRAWS * 39 // 40 - 1]]}


def analyze(report):
    expected = list(schedule(report['schedule_seed']))
    actual = [(r['pair'], r['workers'], r['first']) for r in report['pairs']]
    if expected != actual or report['claims_per_run'] != CLAIMS:
        raise ValueError('saved pairs differ from the configured schedule or workload')
    result = {}
    for workers in WORKERS:
        pairs = [row for row in report['pairs'] if row['workers'] == workers]
        result[workers] = {metric: paired_summary(pairs, metric, report['bootstrap_seed'])
                           for metric in METRICS}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', type=Path, help='analyze previously measured pairs')
    parser.add_argument('--schedule-seed', type=int, default=4301)
    parser.add_argument('--bootstrap-seed', type=int, default=4302)
    parser.add_argument('--include-mean', action='store_true', help='also save each measured run mean')
    parser.add_argument('--versioned', action='store_true', help='record schema v1 and observed sample counts')
    args = parser.parse_args()
    if args.replay:
        print(json.dumps(analyze(json.loads(args.replay.read_text())), indent=2))
    else:
        report = measure(args.schedule_seed, include_mean=args.include_mean, versioned=args.versioned)
        report['bootstrap_seed'] = args.bootstrap_seed
        print(json.dumps(report, indent=2))
