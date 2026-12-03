# Day 42 — SQLite write contention mitigation and benchmark comparison

Four workers finished both synthetic queues faster when they took turns calling the receiver. The trade-off showed up most clearly with 48 claims. Serializing calls reduced p95 from 10.719 to 2.533 ms, but raised the median from 0.313 to 1.415 ms. With two workers on the same queue, both the median and p95 rose. The experiment stays in the benchmark.

## What changed

The direct path lets each worker call the receiver as soon as it has a claim. The serialized path uses one process-local lock per batch, acquired immediately before the call and released after it returns. Each receiver still opens its own connection. The timer starts before admission and stops after release, so a worker waiting its turn contributes to the latency distribution.

The sender holds its state lock across authorization and enqueue. The receiver checks schema and database integrity after `BEGIN IMMEDIATE`, then checks the existing operation binding or inserts the receipt and effect together. Moving those reads before the transaction would leave a window for another writer to change what they checked. Scheduling outside the receiver lets us measure an alternative without opening that window.

## Measurements

Each pair below reads **direct → serialized**. Latencies are milliseconds per claim. Rate is committed claims divided by total measured batch wall time. The last column shows the lowest and highest batch p95 for each strategy.

| Claims | Workers | Mean | Median | p95 | Claims/s | Batch p95 range |
|---:|---:|---:|---:|---:|---:|---|
| 12 | 1 | 0.312 → 0.308 | 0.296 → 0.297 | 0.380 → 0.375 | 3191 → 3234 | 0.296–0.391 → 0.327–0.386 |
| 12 | 2 | 0.696 → 0.572 | 0.299 → 0.313 | 4.232 → 1.537 | 1889 → 3146 | 4.230–4.241 → 1.507–1.620 |
| 12 | 4 | 1.669 → 0.958 | 0.310 → 0.716 | 10.760 → 1.942 | 1055 → 2904 | 10.756–10.774 → 1.879–2.175 |
| 48 | 1 | 0.401 → 0.382 | 0.300 → 0.315 | 1.203 → 0.397 | 2489 → 2612 | 0.348–1.481 → 0.374–1.159 |
| 48 | 2 | 0.961 → 1.113 | 0.310 → 0.380 | 2.919 → 3.494 | 1581 → 1742 | 0.446–4.112 → 2.685–3.955 |
| 48 | 4 | 1.751 → 1.262 | 0.313 → 1.415 | 10.719 → 2.533 | 1225 → 2832 | 4.141–12.562 → 2.486–3.224 |

With one worker there was no competing thread. The spread in that control, especially at 48 claims, limits how much of any small difference can be attributed to scheduling. A process-local lock has no control over an external writer. These measurements cover receiver calls on one Mac, excluding sender authorization, claim preparation, acknowledgement and retries.

## Reproduce

From the repository root, run the following with Python 3.13.

```sh
python3 -S day42_benchmark.py > /tmp/day42-admission.json
python3 -S -m unittest tests.test_day42_benchmark -v
```

The measured run used macOS 27.2.1 arm64, Python 3.13.18 and SQLite 3.54.1. Each batch started with fresh temporary sender and receiver databases, DELETE journaling, FULL synchronization, a 200 ms busy timeout and no external writer. Both strategies received the same synthetic keys and payloads in the same per-worker order. Workers started at a barrier and processed one claim at a time. After one discarded warmup per strategy and case (one claim per worker), four measured pairs alternated which strategy ran first. This gave 48 or 192 timed calls per strategy and worker count. The table pools the four batches for mean, median and nearest-rank p95. The JSON includes all batch summaries.

Every measured claim committed. After each batch the harness compared the complete ordered contents of both receipt and effect key/payload columns with the prepared claims. A regression test removes a committed effect and checks that both schedules reject the batch. CI exercises these checks without a latency threshold.

Both unittest and pytest ran the same 294 unique methods, including two new Day 42 tests. Each runner passed 289 and skipped the five that require the private Day 23 archive. The historical replay checks, five public package verifiers and publication scan passed. The Day 36 suite detected all four selected mutations.
