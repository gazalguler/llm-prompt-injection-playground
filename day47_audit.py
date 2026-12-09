"""Audit the published Day 43/44 comparison against its Day 46 evidence snapshot."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from day44_compare import compare
from day45_validate import read_report
from day46_manifest import data_path, matches_revision, verify


SNAPSHOT = 'aac8afda64f344d8fb3fc80e4e74392cd2a2d770'
INPUTS = ('day43_pairs.json', 'day44_pairs.json')
MANIFEST = 'day46_manifest.json'
COMPARISON = 'day47_comparison.json'


def table_rows(report, header):
    lines = report.splitlines()
    if lines.count(header) != 1:
        raise ValueError(f'missing or ambiguous report table: {header}')
    rows = []
    for line in lines[lines.index(header) + 2:]:
        if not line.startswith('|'):
            break
        rows.append([cell.strip() for cell in line.strip('|').split('|')])
    return rows


def check_tables(comparison, manifest, day44, day46):
    def display(value, signed=False):
        rounded = Decimal(str(value)).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)
        return format(rounded, '+f' if signed else 'f').replace('-', '−')

    changes = {}
    for r in comparison['between_sessions']:
        changes.setdefault((r['workers'], r['mode']), {})[r['metric']] = r
    expected = []
    for (workers, mode), metrics in changes.items():
        cells = [str(workers), mode.title()]
        for metric in ('median_ms', 'p95_ms'):
            row = metrics[metric]
            cells.extend([display(row['baseline']), display(row['current']),
                          display(row['difference'], True)])
        expected.append(cells)
    header = ('| Workers | Admission | Day 43 median | Day 44 median | Difference '
              '| Day 43 p95 | Day 44 p95 | Difference |')
    if table_rows(day44, header) != expected:
        raise ValueError('DAY44.md: between-session table differs from comparison')

    def signed(value):
        return display(value, True)

    expected = []
    for r in comparison['within_sessions']:
        if r['session'] == 'current':
            lo, hi = r['ci95']
            metric = {'mean_ms': 'Mean', 'median_ms': 'Median', 'p95_ms': 'p95'}[r['metric']]
            expected.append([str(r['workers']), metric, signed(r['serialized_minus_direct']),
                             f'[{signed(lo)}, {signed(hi)}]'])
    if table_rows(day44, '| Workers | Run statistic | Paired difference | Interval |') != expected:
        raise ValueError('DAY44.md: within-session table differs from comparison')

    expected = [[f"`{r['path']}`", f"`{r['sha256']}`"] for r in manifest['files']]
    if table_rows(day46, '| File | SHA-256 of file bytes |') != expected:
        raise ValueError('DAY46.md: digest table differs from manifest')


def audit(root):
    manifest_path = data_path(root, MANIFEST)
    manifest = read_report(manifest_path)
    verify(root, manifest)
    if {r['path'] for r in manifest['files']} != set(INPUTS):
        raise ValueError('manifest must cover both historical comparison inputs exactly')
    if not matches_revision(root, MANIFEST, manifest_path.read_bytes(), SNAPSHOT):
        raise ValueError('manifest differs from Day 46 snapshot or commit unavailable')

    result = compare(*(read_report(root / name) for name in INPUTS))
    saved = read_report(data_path(root, COMPARISON))
    if json.dumps(saved, sort_keys=True) != json.dumps(result, sort_keys=True):
        raise ValueError(f'{COMPARISON}: stale or unsupported comparison content')

    reports = [data_path(root, name, '.md') for name in ('DAY44.md', 'DAY46.md')]
    check_tables(result, manifest, *(path.read_text(encoding='utf-8') for path in reports))
    for path in reports:
        if not matches_revision(root, path.name, path.read_bytes(), SNAPSHOT):
            raise ValueError(f'{path.name}: report differs from Day 46 snapshot or commit unavailable')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    try:
        audit(args.root)
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(2, f'audit: {error}\n')
    print('Verified: two benchmark files, manifest metadata and Git blobs, full comparison, '
          'both Day 44 result tables and the Day 46 digest table.')
    print('Manual review: collection revision, operator, original machine conditions, '
          'same-code claim and performance attribution.')


if __name__ == '__main__':
    main()
