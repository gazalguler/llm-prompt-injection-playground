# Day 43 — Benchmark reproducibility and statistical confidence

With 48 claims and four workers, taking turns at the receiver cut the typical
run's p95 at a cost to the middle of the distribution. Across 16 matched
pairs, the median p95 reduction was 2.232 ms and the median increase in
run median was 1.085 ms. With two workers, the data leave the direction of
the p95 change open.

## Receiver latency on one Mac

All values are milliseconds. The direct and serialized columns give the
median across runs, followed by the minimum and maximum in brackets. The
last two columns summarize the 16 within-pair differences (serialized minus
direct). Negative values favor serialization.

| Workers | Within-run metric | Direct [min, max] | Serialized [min, max] | Paired difference | 95% bootstrap interval |
|---:|---|---:|---:|---:|---:|
| 2 | Median | 0.306 [0.291, 0.364] | 0.326 [0.300, 0.367] | +0.018 | [+0.002, +0.028] |
| 2 | p95 | 2.161 [0.329, 4.168] | 1.580 [1.532, 3.550] | +1.035 | [−1.034, +1.167] |
| 4 | Median | 0.307 [0.297, 0.334] | 1.404 [0.639, 1.605] | +1.085 | [+1.017, +1.173] |
| 4 | p95 | 4.412 [4.129, 11.853] | 2.218 [2.147, 4.324] | −2.232 | [−7.429, −2.097] |

The two-worker p95 row illustrates why matching matters. Subtracting the
two column medians would give −0.581 ms. Subtracting within each pair first
gives a median difference of +1.035 ms. The interval includes both an
improvement and a slowdown. At four workers, the directions agree with
[Day 42](DAY42.md). Its pooled four-batch p95 and today's median of run-level
p95 differences answer different questions.

## What each pair measures

Each pair consists of two consecutive runs of the Day 42 harness with the
same synthetic queue, worker count, and claim assignment. Each run provisions
fresh sender and receiver databases. Workers start at a barrier. The timer
covers admission and the receiver call, including the wait for the process-local
lock in serialized mode. Sender preparation, acknowledgements and retries fall
outside the timing window. After every run the harness checks all receipt and
effect keys and payloads against the prepared claims.

Both modes first ran one discarded warmup per workload with one claim per
worker. Each of 16 rounds then ran both workloads in seeded random order.
Within each workload, direct ran first eight times and serialized ran first
eight times, in shuffled order. The schedule seed was 4301. The 64 measured
runs timed 3,072 calls, 48 per run. Calls in a run share a database and
compete with the same workers.

Within each run the median averages the two central times. Nearest-rank p95
selects the 46th fastest of 48 calls. For each metric and workload we resample
16 paired differences with replacement, take their median, and repeat 10,000
times with seed 4302. The interval endpoints are the 250th and 9,750th
ordered bootstrap medians. Each pair contributes once to the point estimate,
regardless of its elapsed time.

## Reproduce

From the repository root, reanalyze the [saved run summaries](day43_pairs.json)
or collect another session with the same schedule and bootstrap seeds.

```sh
python3 -S day43_benchmark.py --replay day43_pairs.json
python3 -S day43_benchmark.py --schedule-seed 4301 --bootstrap-seed 4302 > /tmp/day43-new.json
python3 -S day43_benchmark.py --replay /tmp/day43-new.json
```

The measured host was an Apple M5 running macOS 27.2.1 (arm64), Python
3.13.18 and SQLite 3.54.1. Both schedules used DELETE journaling, FULL
synchronization, a 200 ms busy timeout and no external writer. The seeds
reproduce the run order and the analysis of saved data. OS scheduling and
storage latency can change on the next run.

Sixteen pairs give a coarse estimate of uncertainty. Resampling treats pairs
within a workload as exchangeable. Background load or thermal drift across
rounds can make neighboring pairs dependent, and these intervals do not
capture variation between hosts or sessions. Each interval describes one
metric without adjustment for multiple comparisons. The experiment covers
local SQLite admission only. It supplies no evidence about network delivery
or remote exactly-once effects. Production receiver behavior stays as shipped.
CI exercises the Day 43 schedule and statistics on synthetic inputs, with no
latency threshold.

## Verification

Unittest and pytest ran the same 298 distinct test methods. Each runner
passed 293 and skipped five that require the private Day 23 archive. The
historical metrics and replays, all five public package verifiers, and the
publication scan passed. The Day 36 suite caught all four mutations.
