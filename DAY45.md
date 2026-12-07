# Day 45 — Benchmark data quality and reproducible performance reporting

A saved Day 44 session says how many claims the harness scheduled. Schema
version 1 also records how many call times went into each run summary. This
lets a reader catch a short batch even when the file contains every scheduled
pair. The Day 44 comparator now uses the same validator as the command-line
tool before calculating differences or bootstrap intervals.

## Measurement record, version 1

A report describes one paired SQLite receiver admission session. The following
fields make up the format. Field names are case-sensitive. Unexpected fields
and repeated JSON object keys are errors.

| Location | Fields and checks |
| --- | --- |
| Report identity | Integer `schema_version` equal to 1, `protocol` equal to `sqlite-admission-paired-v1`, and `latency_unit` equal to `ms`. |
| Environment | `environment` contains nonblank strings for `python`, `sqlite`, `os`, `os_version` and `architecture`. Its `timing`, `warmup` and `percentile` strings must match the producer's method. |
| Workload | `journal_mode` is `delete`, `busy_timeout_ms` is integer 200 and `claims_per_run` is integer 48. The integer `schedule_seed` determines the sequence. The integer `bootstrap_seed` controls within-session resampling. |
| Paired records | `pairs` contains 32 rows, one per round (1–16) and worker count (2 or 4). Each row has integer `pair` and `workers`, the `first` admission mode, and one `direct` and one `serialized` summary. All identities must be unique and the rows and first modes must match the generated schedule. |
| Run summary | Integer `samples` must match the configured 48 calls. `median_ms` and `p95_ms` are required. `mean_ms` is optional across the session and must be present everywhere if recorded. Latencies must be finite, nonnegative JSON numbers within the supported floating-point range. Booleans and numeric strings are errors. The p95 must be at least the median. |

The harness discards one fresh warmup batch per case, with one operation per
worker. It times each measured call with `time.perf_counter_ns`, starting
before admission, and converts the summary to milliseconds. The p95 is the
observation at one-based rank ceil(0.95 × n) after sorting. Each mode's sample
count comes from that batch's observations. A complete v1 session accounts
for 3,072 measured calls.

## Reading historical evidence

The validator recognizes the unversioned paired layout in the Day 43 and Day
44 JSON files. Both supply 32 pairs and a configured workload. Their observed
sample counts are unavailable for independent inspection. Day 43 also omits
the mean. Replaying the two saved files produced byte-for-byte identical
comparison output to the Day 44 revision, including eight between-session
comparisons and an unavailable mean.

A comparison requires matching runtime, platform and schedule seed. Each
session uses its own recorded bootstrap seed. Day 40 delivery timings, Day
41 lock-contention measurements and Day 42 pooled summaries fall outside
this paired protocol. The reports contain run summaries only. Checking the
individual call times, authenticating the producer, or attributing a latency
change to code would require additional evidence.

## Reproduce

From the repository root, validate and compare the published sessions offline.

```sh
python -B -S day45_validate.py day43_pairs.json
python -B -S day45_validate.py day44_pairs.json
python -B -S day44_compare.py day43_pairs.json day44_pairs.json
```

Validation prints the file, format and pair count to stdout and exits 0.
Unreadable files, malformed JSON and invalid records produce a diagnostic on
stderr and exit 2. For example, a short run identifies the pair index, mode
and sample-count field. The comparator also exits 2 for incompatible inputs.

To exercise capture and validation together, write a new local session to a
temporary directory. The schedule is reproducible and elapsed times vary.

```sh
run_dir=$(mktemp -d)
python -B -S day43_benchmark.py --versioned --include-mean \
    --schedule-seed 4301 --bootstrap-seed 4302 > "$run_dir/session.json"
python -B -S day45_validate.py "$run_dir/session.json"
```

The versioned output is opt-in to preserve existing capture commands. A fresh
local v1 capture passed validation and comparison with Day 44 on the matching
host. CI checks saved records and exercises the schema with controlled inputs.
Success is independent of measured speed.

## Verification

| Revision | Unique test methods | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| Day 44, `31cb41f` | 306 | 301 | 5 | 0 |
| Day 45 | 316 | 311 | 5 | 0 |

Unittest and pytest ran the same method IDs at each revision. The ten new
methods cover capture, field types and units, counts, duplicate pairs, latency
bounds, command-line diagnostics and comparisons across formats. All five skips
require the private Day 23 archive. Public replay, integrity and package checks
passed, as did the privacy and Git whitespace checks. The Day 36 control
passed all 55 methods and the suite detected all four selected mutations.

To repeat the checks with Python 3.13 and pytest 9.2.0 installed, run the
following in a shell from the repository root.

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
python -S day43_benchmark.py --replay day43_pairs.json
for verifier in results/*/verify.py; do python -S "$verifier"; done
python -S day36_mutations.py
python -S day21_publication_check.py
git diff --check
git diff --cached --check
```
