# Day 44 — Performance regression detection and historical benchmark comparison

The largest change between the two SQLite sessions was in direct admission with
two workers. The typical run's p95 fell from 2.161 to 0.471 ms. At four workers,
direct p95 moved by only −0.010 ms. Both sessions used the same receiver code.
With one session on each side, these observations cannot establish a persistent
speedup or regression.

## Changes since Day 43

Each entry is the median of 16 run summaries, in milliseconds. The difference
is Day 44 minus Day 43, calculated before rounding. A positive value means
the measured latency rose.

| Workers | Admission | Day 43 median | Day 44 median | Difference | Day 43 p95 | Day 44 p95 | Difference |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2 | Direct | 0.306 | 0.301 | −0.005 | 2.161 | 0.471 | −1.691 |
| 2 | Serialized | 0.326 | 0.321 | −0.005 | 1.580 | 1.574 | −0.006 |
| 4 | Direct | 0.307 | 0.311 | +0.005 | 4.412 | 4.402 | −0.010 |
| 4 | Serialized | 1.404 | 1.237 | −0.167 | 2.218 | 2.203 | −0.015 |

Day 43 saved each run's median and nearest-rank p95. Neither identifies its
mean. Day 44 also saved the arithmetic mean of the 48 observed call times in
each run. A historical mean comparison requires that field in both files.

## Direct and serialized admission within Day 44

Each measured pair ran both admission modes consecutively. The table gives
the median of the 16 within-pair differences (serialized minus direct) and
its 95% bootstrap interval, in milliseconds.

| Workers | Run statistic | Paired difference | Interval |
|---:|---|---:|---:|
| 2 | Mean | +0.085 | [+0.059, +0.117] |
| 2 | Median | +0.019 | [+0.011, +0.027] |
| 2 | p95 | +1.101 | [−0.104, +1.150] |
| 4 | Mean | +0.043 | [−0.378, +0.087] |
| 4 | Median | +0.917 | [+0.343, +1.189] |
| 4 | p95 | −2.181 | [−5.346, −2.140] |

At four workers, serialization raised the middle call latency and lowered the
tail in both sessions. Its effect on mean latency in the new session remains
uncertain. At two workers the p95 interval spans zero in both sessions,
despite the large movement in direct p95 between dates.

## Method and compatibility

Each session timed 3,072 local receiver calls. The harness used 48 synthetic
claims per run, 2 or 4 workers, fresh SQLite databases, DELETE journaling,
FULL synchronization and a 200 ms busy timeout. Timing began before admission
and included any wait for the process-local lock. Each mode and workload got
a discarded warmup with one claim per worker. Seed 4301 set the interleaved
workload order and balanced which mode ran first. Both captures report
Darwin 27.2.1 arm64, Python 3.13.18 and SQLite 3.54.1.

The comparator accepts the Day 43 admission report format. It checks the
recorded platform and runtime, timing method, warmup, percentile convention,
journal mode, timeout, claim count, complete scheduled pairs, worker counts,
and millisecond metric names. The workload and timing boundaries come from
the producer code. A report alone cannot authenticate its producer or identify
unrecorded changes in hardware, storage or background load. Day 40 delivery,
Day 41 lock contention and Day 42 pooled results measure different quantities
or use different schedules.

For each within-session interval the Day 43 routine samples 16 paired
differences with replacement, takes their median, and repeats 10,000 times
with seed 4302. Endpoints are the 250th and 9,750th ordered estimates. This
treats pairs as exchangeable. Neighboring rounds may share background load.
Intervals apply separately to each statistic without a multiple-comparison
adjustment. Matching round numbers in separate sessions identify positions
in the schedule only. The tool reports descriptive differences across dates
and leaves between-session uncertainty unresolved.

## Reproduce

From the repository root, replay the two saved sessions with the standard
library. The first command reproduces the numbers above. The other commands
collect and compare a fresh session on a compatible host. Fresh timings vary.

```sh
python3 -B -S day44_compare.py day43_pairs.json day44_pairs.json
python3 -B -S day43_benchmark.py --schedule-seed 4301 --bootstrap-seed 4302 --include-mean > /tmp/day44-new.json
python3 -B -S day44_compare.py day43_pairs.json /tmp/day44-new.json
```

Invalid input produces a diagnostic and exit status 2. Any valid comparison
returns success regardless of latency direction or magnitude. CI exercises
validation, saved-data replay and statistical calculations without a timing
threshold.

## Verification

The two runners collected identical method IDs at both revisions. The Day 43
baseline had 298 methods, with 293 passed and five skipped. Day 44 added eight
methods, giving 301 passed, five skipped and zero failed out of 306. The five
skips require private Day 23 evidence. Historical integrity checks and all five
public package verifiers passed. The Day 36 suite detected all four mutations.
