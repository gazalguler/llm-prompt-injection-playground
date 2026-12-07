"""Compare independent sessions from the Day 43 SQLite admission benchmark."""
import argparse
import json
from pathlib import Path

from day43_benchmark import METRICS, WORKERS, latency_median, paired_summary
from day45_validate import MODES, PLATFORM, read_report, validate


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
                    before, after = (latency_median([row[mode][metric] for row in rows])
                                     for rows in (previous, latest))
                    result['between_sessions'].append({
                        'workers': workers, 'mode': mode, 'metric': metric,
                        'baseline': before, 'current': after, 'difference': after - before})
    result['unavailable_between_sessions'] = [
        field for field in ('mean_ms', *METRICS) if any(field not in fields for fields in available)]
    return result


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
