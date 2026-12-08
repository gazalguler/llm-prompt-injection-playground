"""Validate a paired SQLite admission benchmark report without running the benchmark."""
import argparse
import json
import sys
from pathlib import Path

from day43_benchmark import CLAIMS, METRICS, PROTOCOL, schedule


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
    versioned = isinstance(report, dict) and 'schema_version' in report
    if versioned:
        if type(report['schema_version']) is not int or report['schema_version'] != 1:
            raise ValueError('schema_version: expected integer 1')
        require_fields(report, FIELDS | {'schema_version', 'protocol', 'latency_unit'}, 'v1 report')
        if report['protocol'] != PROTOCOL:
            raise ValueError(f'protocol: expected {PROTOCOL!r}')
        if report['latency_unit'] != 'ms':
            raise ValueError("latency_unit: expected 'ms'")
    else:
        require_fields(report, FIELDS, 'historical Day 43/44 report')
    env = report['environment']
    require_fields(env, PLATFORM | METHOD.keys(), 'environment')
    for field in sorted(PLATFORM):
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
    seen = set()
    metrics = None
    for index, (row, position) in enumerate(zip(rows, plan)):
        where = f'pairs[{index}]'
        require_fields(row, {'pair', 'workers', 'first', *MODES}, where)
        if type(row['pair']) is not int or type(row['workers']) is not int:
            raise ValueError(f'{where}: schedule requires integer pair and workers')
        identity = (row['pair'], row['workers'])
        if identity in seen:
            raise ValueError(f'{where}: duplicate record for pair {identity[0]}, workers {identity[1]}')
        seen.add(identity)
        if (*identity, row['first']) != position:
            raise ValueError(f'{where}: pair, workers or first mode differs from schedule')
        for mode in MODES:
            values = row[mode]
            location = f'{where}.{mode} (milliseconds)'
            if metrics is None:
                metrics = set(METRICS)
                if isinstance(values, dict) and 'mean_ms' in values:
                    metrics.add('mean_ms')
            require_fields(values, metrics | ({'samples'} if versioned else set()), location)
            if versioned and (type(values['samples']) is not int or values['samples'] != CLAIMS):
                raise ValueError(f'{location}.samples: expected {CLAIMS} observed calls')
            for field in sorted(metrics):
                value = values[field]
                if type(value) not in (float, int) or not 0 <= value <= sys.float_info.max:
                    raise ValueError(f'{location}.{field}: expected a finite nonnegative latency')
            if values['p95_ms'] < values['median_ms']:
                raise ValueError(f'{location}: p95 below median')
    return metrics


def parse_report(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'duplicate JSON key {key!r}')
            result[key] = value
        return result

    def invalid_constant(token):
        raise ValueError(f'{token}: expected a finite JSON number')

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def read_report(path):
    try:
        return parse_report(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f'{path}: {error}') from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    try:
        report = read_report(args.report)
    except ValueError as error:
        parser.exit(2, f'{error}\n')
    try:
        validate(report)
    except ValueError as error:
        parser.exit(2, f'{args.report}: {error}\n')
    profile = 'schema v1' if 'schema_version' in report else 'historical unversioned'
    print(f'{args.report}: valid ({profile}, {len(report["pairs"])} paired records)')


if __name__ == '__main__':
    main()
