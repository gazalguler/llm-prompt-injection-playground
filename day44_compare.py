"""Compare independent sessions from the Day 43 SQLite admission benchmark."""
import argparse
import json
import sys
from pathlib import Path
from statistics import median

from day43_benchmark import CLAIMS, METRICS, WORKERS, paired_summary, schedule


MODES = ('direct', 'serialized')
FIELDS = {'environment', 'journal_mode', 'busy_timeout_ms', 'claims_per_run',
          'schedule_seed', 'bootstrap_seed', 'pairs'}
PLATFORM = {'python', 'sqlite', 'os', 'os_version', 'architecture'}
METHOD = {
    'timing': 'time.perf_counter_ns',
    'warmup': 'One discarded fresh batch per case, one operation per worker',
    'percentile': 'Nearest rank, ceil(0.95 * n) in ascending order, one-based',
}


def require_fields(value, fields, where):
    if not isinstance(value, dict):
        raise ValueError(f'{where}: expected an object')
    missing = fields - value.keys()
    extra = value.keys() - fields
    if missing or extra:
        raise ValueError(f'{where}: missing fields {sorted(missing)}, unexpected fields {sorted(extra)}')


def validate(report):
    require_fields(report, FIELDS, 'Day 43 report')
    env = report['environment']
    require_fields(env, PLATFORM | METHOD.keys(), 'environment')
    for field in PLATFORM:
        if not isinstance(env[field], str) or not env[field].strip():
            raise ValueError(f'environment.{field}: expected a nonempty string')
    for field, expected in METHOD.items():
        if env[field] != expected:
            raise ValueError(f'environment.{field}: unsupported Day 43 methodology')
    for field in ('claims_per_run', 'busy_timeout_ms', 'schedule_seed', 'bootstrap_seed'):
        if type(report[field]) is not int:
            raise ValueError(f'{field}: expected an integer')
    for field, expected in [('claims_per_run', CLAIMS), ('journal_mode', 'delete'),
                            ('busy_timeout_ms', 200)]:
        if report[field] != expected:
            raise ValueError(f'{field}: Day 43 requires {expected!r}')
    rows = report['pairs']
    plan = list(schedule(report['schedule_seed']))
    if not isinstance(rows, list) or len(rows) != len(plan):
        raise ValueError(f'pairs: expected {len(plan)} scheduled rows')
    metrics = None
    for index, (row, position) in enumerate(zip(rows, plan)):
        where = f'pairs[{index}]'
        require_fields(row, {'pair', 'workers', 'first', *MODES}, where)
        if (type(row['pair']) is not int or type(row['workers']) is not int or
                (row['pair'], row['workers'], row['first']) != position):
            raise ValueError(f'{where}: pair, workers or first mode differs from schedule')
        for mode in MODES:
            values = row[mode]
            location = f'{where}.{mode} (milliseconds)'
            if metrics is None:
                metrics = set(METRICS)
                if isinstance(values, dict) and 'mean_ms' in values:
                    metrics.add('mean_ms')
            require_fields(values, metrics, location)
            for field, value in values.items():
                if type(value) not in (float, int) or not 0 <= value <= sys.float_info.max:
                    raise ValueError(f'{location}.{field}: expected a finite nonnegative latency')
            if values['p95_ms'] < values['median_ms']:
                raise ValueError(f'{location}: p95 below median')
    return metrics


def compare(baseline, current):
    available = []
    for name, report in [('baseline', baseline), ('current', current)]:
        try:
            available.append(validate(report))
        except ValueError as error:
            raise ValueError(f'{name}: {error}') from error
    for field in sorted(PLATFORM):
        if baseline['environment'][field] != current['environment'][field]:
            raise ValueError(f'environment.{field}: baseline and current differ')
    if baseline['schedule_seed'] != current['schedule_seed']:
        raise ValueError('schedule_seed: benchmark run order differs')

    result = {'units': 'ms', 'between_sessions': [], 'within_sessions': [],
              'between_session_inference': 'inconclusive: only one session on each side'}
    for workers in WORKERS:
        previous = [r for r in baseline['pairs'] if r['workers'] == workers]
        latest = [r for r in current['pairs'] if r['workers'] == workers]
        for metric in ('mean_ms', *METRICS):
            for label, rows, fields, report in zip(
                    ('baseline', 'current'), (previous, latest), available, (baseline, current)):
                if metric in fields:
                    stats = paired_summary(rows, metric, report['bootstrap_seed'])
                    lo, hi = stats['ci95']
                    result['within_sessions'].append({
                        'session': label, 'workers': workers, 'metric': metric,
                        'serialized_minus_direct': stats['median_paired_difference'],
                        'ci95': [lo, hi], 'direction': 'inconclusive' if lo <= 0 <= hi
                        else ('higher' if lo > 0 else 'lower')})
            if all(metric in fields for fields in available):
                for mode in MODES:
                    before, after = (median(row[mode][metric] for row in rows)
                                     for rows in (previous, latest))
                    result['between_sessions'].append({
                        'workers': workers, 'mode': mode, 'metric': metric,
                        'baseline': before, 'current': after, 'difference': after - before})
    result['unavailable_between_sessions'] = [
        field for field in ('mean_ms', *METRICS) if any(field not in fields for fields in available)]
    return result


def read_report(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'duplicate JSON key {key!r}')
            result[key] = value
        return result

    try:
        return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        raise ValueError(f'{path}: {error}') from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('current', type=Path)
    args = parser.parse_args()
    try:
        comparison = compare(read_report(args.baseline), read_report(args.current))
    except ValueError as error:
        parser.exit(2, f'{error}\n')
    print(json.dumps(comparison, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
