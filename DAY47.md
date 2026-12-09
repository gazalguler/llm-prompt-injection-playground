# Day 47 — Evidence chain verification and reproducible research audit

The two-worker direct-admission p95 in the Day 44 table falls from 2.161 to
0.471 ms. A reader can follow that row back to two public files. Each contains
16 direct-admission run summaries at that worker count. The Day 44 comparator
takes the median on each side, giving 2.16125 and 0.47075 ms. Their difference
is −1.6905 ms, displayed as −1.691 ms in the report. One session per side
leaves the cause and persistence of that difference unresolved.

## What the command checks

Run `python -B -S day47_audit.py` from a checkout with the Day 45 and Day 46
commits available. It reads six files and exits 2 on the first discrepancy.
The published comparison uses Day 43 as baseline and Day 44 as current.
These roles are fixed in the auditor, independently of the order of keys in
the comparison JSON.

| Evidence | Mechanical check |
| --- | --- |
| Day 43 and Day 44 paired data | The Day 46 verifier hashes each file's bytes and derives metadata with the Day 45 validator. Both files have 32 scheduled pairs, historical unversioned schemas and no observed per-run sample counts. Only Day 44 records means. |
| Day 46 manifest | Exactly the two comparison inputs must be present. Each recorded data revision resolves to a commit with the matching regular-file blob at the recorded path. The manifest itself must match the blob published at the Day 46 snapshot. |
| Saved comparison | The Day 44 comparator validates compatibility and recomputes all eight between-session rows, ten within-session rows, intervals, directions, units, unavailable metrics and inference text. The audit compares the complete JSON values and types, ignoring object-key order and formatting. |
| Day 44 technical report | All four rows of the between-session table and all six rows of the current-session paired-interval table must match the replay, including labels, signs and three-decimal presentation. Decimal ties round away from zero for this display check. |
| Day 46 technical report | Both path/digest rows must agree with the verified manifest. The complete Day 44 and Day 46 Markdown files must also match their Day 46 snapshot blobs, including prose outside the checked tables. |

The data commit in the manifest is
`108c1dbe9045b257e8db8bfa385cd60237471640`. The audit pins the manifest and
historical reports to `aac8afda64f344d8fb3fc80e4e74392cd2a2d770`. These
are recoverable repository snapshots. The experiment revisions are unknown.
The comparison saved on Day 47 was generated from the public pair files.

## Examples of rejection

The regression tests work on temporary copies linked to local Git objects.

- Appending a newline to Day 43 preserves its JSON meaning but fails SHA-256 verification.
- Setting the recorded schema to version 1 fails metadata agreement. Removing
  the data revision, which Day 46 permits when creating a new manifest, fails
  the snapshot check for this particular published chain.
- Changing a saved difference to zero or adding an experiment revision to the
  comparison fails full-result replay. Removing either dataset, either report,
  the manifest or the comparison identifies the missing artifact.
- Substituting a parent-relative dataset path or a symlink to an otherwise
  correct report fails the shared path checks.
- Changing −1.691 to −1.690 in the historical table fails the displayed-value
  check. Adding a source-authentication claim outside the table changes the
  report blob and requires review of a new revision.

## Reproduction and local results

Use Python 3.13 and pytest 9.2.0 for the two test runners. From the repository
root, the following commands read the published artifacts. Disabling
bytecode generation keeps imported modules from adding files to the strict
public packages.

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
python -S day47_audit.py
python -S day44_compare.py day43_pairs.json day44_pairs.json > /tmp/day47-replayed.json
cmp day47_comparison.json /tmp/day47-replayed.json
python -S -m unittest discover -s tests -t . -p 'test_*.py' -v
python -m pytest tests -v -p no:cacheprovider
for script in day13_metrics day16_analysis day17_analysis day18_analysis day19_analysis \
    day21_analysis day22_analysis day23_evaluate day24_replay
do
    python -S "$script.py" --check
done
for data in day43_pairs.json day44_pairs.json; do python -S day45_validate.py "$data"; done
python -S day43_benchmark.py --replay day43_pairs.json
python -S day46_manifest.py verify day46_manifest.json
for verifier in results/*/verify.py; do python -S "$verifier"; done
python -S day36_mutations.py
python -S day21_publication_check.py
git diff --check
git diff --cached --check
```

| Checkout | Unique test methods | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| Day 46 baseline, independently rerun | 327 | 322 | 5 | 0 |
| Day 47, including nine new methods | 336 | 331 | 5 | 0 |

Both runners exercised the same method IDs. Each method counts once across
runners. Subtests and the Day 36 control rerun add no methods to the total.
The five skips require the private Day 23 archive. The nine historical
integrity checks, saved benchmark replay, both dataset validations, manifest
verification and five public package verifiers passed. The Day 36 control
passed 55 methods and all four selected mutations were detected. The
publication allowlist, privacy pattern scan and Git whitespace checks passed.
The audit and test runs used local files and synthetic fixtures throughout.

## What requires manual review

A digest establishes byte agreement with a reference. An available Git commit
adds a path and snapshot where those bytes can be recovered. Establishing who
collected them, which revision ran, what hardware and background load were
present, and whether the same receiver code ran twice requires independent
collection records. In particular, the same-code sentence in DAY44.md remains
a historical assertion. Matching its report blob establishes that the
sentence was published. The audit has no measurement of its truth.

The audit covers the selected tables and the complete comparator output.
Interpretation elsewhere in the reports remains a reader's responsibility.
Individual call times and private archive contents are outside the public
chain. The check assumes a trusted auditor, available Git history and a
stable local checkout while it reads the files. A different trusted snapshot
or a revised technical report would require an explicit review of the pins
and expected report layout.
