# Day 46 — Benchmark provenance and tamper-evident reporting

Day 45 checks whether a saved SQLite benchmark follows the paired measurement
protocol. A change to a plausible latency can still pass those checks. Day 46
adds an optional sidecar manifest so a reader with a trusted copy can detect
a change to any byte, including whitespace or line endings.

## What the published manifest records

Both inputs passed the Day 45 validator with 32 paired rows. Their SHA-256
digests also matched an independent check with `shasum -a 256`.

| File | SHA-256 of file bytes |
| --- | --- |
| `day43_pairs.json` | `c1d3cf30fc3de511d4a28c962f07f34005033d67506f638d2290cdf025f17fd0` |
| `day44_pairs.json` | `aaff67e3cb56c82f5bf4c0014883a2f95559071c7b4775fad2894b5f7dd7bfde` |

At manifest creation, both files matched the Git blobs at their paths in
`108c1dbe9045b257e8db8bfa385cd60237471640`, the Day 45 revision. This
establishes where a reader can recover those bytes. The code revision used
to collect either session is unknown.

The manifest has its own version, integer 1. Each file entry contains its
relative path, digest, optional `data_git_revision` and metadata derived from
the same bytes used to compute the digest. The metadata includes the workload,
journal mode, timeout, schedule and bootstrap seeds, available metrics, and
the report's runtime, platform, timing, warmup and percentile fields. A
versioned report also supplies its schema version, protocol and latency unit.
Both historical reports have `schema_version: null`. Their observed per-run
sample counts are unavailable, and only Day 44 reports the mean.

## Create and verify

Run from the repository root. Verification of the published manifest requires
a checkout containing the recorded commit. CI fetches history for this check.

```sh
python -B -S day46_manifest.py verify day46_manifest.json
shasum -a 256 day43_pairs.json day44_pairs.json
python -B -S day44_compare.py day43_pairs.json day44_pairs.json
```

For a new session, put the manifest beside the data. File arguments are
relative to the manifest directory. Creation requires a new output filename.

```sh
run_dir=$(mktemp -d)
python -B -S day43_benchmark.py --versioned --include-mean > "$run_dir/session.json"
python -B -S day46_manifest.py create "$run_dir/manifest.json" session.json
python -B -S day46_manifest.py verify "$run_dir/manifest.json"
python -B -S day45_validate.py "$run_dir/session.json"
```

A fresh local SQLite session passed these checks and the Day 44 comparator
on the matching host. Its temporary data had no Git entry, so its revision
was null. Manifest creation records HEAD only if the regular file at the
same path in that commit matches the bytes read. Verification of a non-null
revision checks the named commit even if HEAD has moved.

Verification reports the first error on stderr and exits 2. It checks manifest
fields and types, unique paths, digest syntax and equality, the Day 45
measurement rules, and metadata agreement with the report. Relative path
components use ASCII letters, digits, underscores, hyphens and internal dots.
Absolute paths, traversal, Windows drive paths and device names, and symlinks
in data paths are rejected. The path checks assume a local directory whose
contents are stable while the command runs.

## Verification results

| Revision | Unique test methods | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| Day 45 baseline | 316 | 311 | 5 | 0 |
| Day 46 | 327 | 322 | 5 | 0 |

The unittest and pytest method IDs and outcomes matched at each revision.
The 11 new methods cover exact bytes, valid versioned and legacy reports,
tampering, missing files, malformed digests and manifests, metadata types,
Git linkage, unsafe paths, and invalid measurement records with recomputed
hashes. The five skips require the private Day 23 archive.

From the repository root with Python 3.13 and pytest 9.2.0:

```sh
set -e
export PYTHONDONTWRITEBYTECODE=1
python -S -m unittest discover -s tests -t . -p 'test_*.py' -v
python -m pytest tests -v -p no:cacheprovider
for script in day13_metrics.py day16_analysis.py day17_analysis.py day18_analysis.py \
    day19_analysis.py day21_analysis.py day22_analysis.py day23_evaluate.py day24_replay.py
do
    python -S "$script" --check
done
for data in day43_pairs.json day44_pairs.json; do python -S day45_validate.py "$data"; done
python -S day43_benchmark.py --replay day43_pairs.json
for verifier in results/*/verify.py; do python -S "$verifier"; done
python -S day36_mutations.py
python -S day21_publication_check.py
git diff --check
git diff --cached --check
```

The nine historical checks, saved benchmark replay and all five public package
verifiers passed. The Day 36 control passed 55 methods and the suite detected
all four selected mutations. The publication scan and Git whitespace checks
passed. All benchmark and test work ran offline without model inference.

## Limits of the evidence

SHA-256 detects a discrepancy against a trusted digest. Someone who can
replace both the data and its manifest can publish a matching pair. Git
linkage lets a reader check bytes against an available commit. Neither check
authenticates the experiment, identifies its operator, verifies the reported
machine settings or recovers individual call times. The manifest covers the
listed files only. Reproducing the original timing conditions or attributing
a performance difference to code requires separate evidence.
