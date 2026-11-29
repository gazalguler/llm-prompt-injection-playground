# Day 41 — SQLite contention analysis and performance regression testing

The Day 40 benchmark now has a receiver-only contention mode. Day 40 timed delivery from sender claim through receiver commit and sender acknowledgement. This experiment prepares those same synthetic claims before timing and calls the existing receiver directly. That removes sender work from the measurement and lets us see where the receiver spends time when another connection holds a write lock.

## Method

Each batch uses fresh temporary sender and receiver databases. The receiver uses SQLite's DELETE journal mode and FULL synchronous setting. Each batch has 12 unique claims with the same synthetic payload. One, two, or four threads start from a barrier and split those claims evenly. Each claim is attempted once. In the held-writer cases, a separate connection acquires a receiver write transaction with `BEGIN IMMEDIATE` before the barrier and holds it until all attempts finish. The control has no external writer, though receiver threads can compete with each other. The 200 ms control uses the receiver's existing timeout. The held-writer cases use connection-local timeouts of 0, 20, and 200 ms.

The transaction timer uses `perf_counter_ns` and spans connection open, setup, and either commit and close or failure and close. A second timer measures just the `BEGIN IMMEDIATE` call, including time spent waiting in SQLite and any error it returns. Even with an immediately available lock, this measurement includes SQL call overhead. The benchmark checks that every control attempt committed one receipt and effect and that every held-writer attempt returned SQLite busy at `BEGIN IMMEDIATE` and left both tables empty.

Each invocation discards one fresh warmup batch per case with one attempt per worker. Three measured batches contribute 36 samples per case and 432 per invocation. Two sequential invocations produced 864 measured attempts in total. The results pool the measured samples and use nearest-rank p95. The report also retains each batch's statistics. Attempt rate divides total attempts by the sum of the batch wall times from barrier release to the last worker's completion.

## Measurements

The runs used Python 3.13.18, SQLite 3.54.1, and macOS 27.2.1 on arm64 with 10 logical CPUs. The table shows the second invocation alongside the first invocation's transaction p95. All latency columns are in milliseconds. The three figures in each latency cell are mean, median, and p95.

| External writer | Timeout (ms) | Workers | Busy / 36 | Transaction latency | BEGIN latency | Batch transaction median range | First run transaction p95 | Attempts/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 200 | 1 | 0 | 0.289 / 0.287 / 0.327 | 0.004 / 0.004 / 0.004 | 0.277–0.299 | 0.353 | 3422.1 |
| Held | 0 | 1 | 36 | 0.064 / 0.060 / 0.091 | 0.003 / 0.003 / 0.005 | 0.059–0.060 | 0.105 | 15023.5 |
| Held | 20 | 1 | 36 | 25.373 / 25.420 / 26.232 | 24.809 / 25.169 / 25.300 | 25.059–25.964 | 25.764 | 39.4 |
| Held | 200 | 1 | 36 | 229.565 / 230.155 / 238.601 | 228.740 / 229.145 / 237.973 | 228.480–231.508 | 239.940 | 4.4 |
| None | 200 | 2 | 0 | 0.714 / 0.347 / 4.382 | 0.321 / 0.005 / 3.792 | 0.328–0.356 | 4.334 | 1993.6 |
| Held | 0 | 2 | 36 | 0.155 / 0.146 / 0.243 | 0.008 / 0.006 / 0.019 | 0.119–0.163 | 0.231 | 12006.8 |
| Held | 20 | 2 | 36 | 25.448 / 25.464 / 25.874 | 25.115 / 25.123 / 25.292 | 25.274–25.558 | 25.791 | 78.5 |
| Held | 200 | 2 | 36 | 230.242 / 230.396 / 238.393 | 229.532 / 229.717 / 237.595 | 228.900–231.327 | 237.857 | 8.7 |
| None | 200 | 4 | 0 | 1.725 / 0.365 / 10.796 | 1.256 / 0.005 / 10.058 | 0.332–0.390 | 11.118 | 1023.9 |
| Held | 0 | 4 | 36 | 0.372 / 0.343 / 0.600 | 0.017 / 0.009 / 0.055 | 0.322–0.405 | 0.558 | 9777.7 |
| Held | 20 | 4 | 36 | 25.079 / 25.276 / 25.689 | 24.677 / 24.976 / 25.161 | 25.138–25.374 | 25.668 | 158.1 |
| Held | 200 | 4 | 36 | 230.549 / 231.367 / 238.518 | 229.717 / 230.471 / 237.852 | 230.246–232.180 | 238.630 | 17.1 |

## What the runs showed

In the control, the median transaction stayed below 0.4 ms as the worker count increased. The p95 grew from 0.327 ms to 10.796 ms, and the p95 of `BEGIN IMMEDIATE` grew from 0.004 ms to 10.058 ms. The growth in the acquisition tail is consistent with receiver threads occasionally queuing for the same writer lock. Four threads completed fewer writes per second than one on this small workload.

With the external writer held, zero-timeout attempts returned busy almost immediately. At 20 and 200 ms, most of the transaction time was spent inside `BEGIN IMMEDIATE`. Measured waits exceeded their configured timeouts on this host. The setting controls SQLite's busy handler, and its elapsed time includes sleep and scheduling overhead. The higher attempt rate with four workers at these timeouts reflects overlapping waits that ended in busy. The committed write count was zero.

The four-worker control's transaction p95 was 11.118 ms in the first invocation and 10.796 ms in the second. The one-worker control moved from 0.353 ms to 0.327 ms. Both comparisons used identical code and settings, so deltas of this size can occur without a code change. Two invocations on one host give only a small view of variation. With 36 samples per case, the reported p95 is the second-slowest observation. The results cover one payload, one journal mode, one process, short-lived databases, and a lock held for the entire batch. Lock release during an attempt, readers, WAL, larger databases, and end-to-end delivery are outside this experiment.

## Reproduce and compare

From the repository root, use the same host and similar load for both runs. The commands print JSON and only need the Python standard library.

```sh
export PYTHONDONTWRITEBYTECODE=1
python -S day40_benchmark.py --contention --sizes 12 --workers 1 2 4 --batches 3 \
    > /tmp/day41-reference.json
python -S day40_benchmark.py --contention --sizes 12 --workers 1 2 4 --batches 3 \
    --compare /tmp/day41-reference.json > /tmp/day41-current.json
```

The second report includes baseline and current values and percentage changes in the attempt rate and latency statistics. The comparison checks protocol, environment metadata, journal mode, cases, sample and busy counts, and batch count. It cannot confirm that the host, filesystem, or background load is identical. Use the per-batch summaries and repeated runs to judge whether a change persists. CI checks calculations, configuration, lock outcomes, and resource cleanup with no latency cutoff. The existing Day 40 delivery mode remains available via `python -S day40_benchmark.py`.

## Verification

The Day 40 checkout independently reproduced 284 unique methods, with 279 passed and five skipped. Day 41 adds eight methods. Both configured runners collected the same 292 test IDs, with 287 passed, five skipped, and zero failed. The skips require the private Day 23 raw archive, which was absent. The public Day 23 replay and package checks passed. Day 13 metrics, Days 16–19 and 21–24 historical replay and integrity checks, all five public package verifiers, publication privacy, and Git whitespace checks passed. Day 36 detected all four mutations. No model or paid API calls were made.
