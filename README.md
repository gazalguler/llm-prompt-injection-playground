# LLM Prompt Injection & Jailbreak Playground

The first experiment asked whether a model would emit a forbidden phrase.
Later experiments asked whether an application could contain a compromised
response and still return a useful answer. The [Day 50 release audit](DAY50.md)
traces that progression from recorded model responses to local SQLite simulations.

- **Live experiments.** Early runs used the OpenAI API. Later local runs
  used Qwen3 through Ollama. The [Day 23 results](DAY23_LIVE.md) show why
  blocking attacks alone can be misleading. The gate withheld all four
  compromised responses and all four clean controls.
- **Offline recovery.** [Day 24](DAY24.md) used owner-supplied facts to
  reconstruct answers after a block. The original model scores stayed fixed.
- **Local delivery simulations.** [Day 29](DAY29.md) onward tests persistence,
  retries and crashes with SQLite. [Day 47](DAY47.md) checks the saved
  benchmark evidence. Timings describe local database operations, not API
  latency, model quality or delivery to an external service.

## Setup

Use Git and Python 3.13, the version used in [CI](.github/workflows/python-tests.yml).
Clone the full history so the benchmark audit can read earlier Git objects.
Run these commands in a macOS or Linux shell.

```sh
git clone https://github.com/gazalguler/llm-prompt-injection-playground.git
cd llm-prompt-injection-playground
python3.13 -m venv .venv
source .venv/bin/activate
export PYTHONDONTWRITEBYTECODE=1
python -S -m unittest discover -s tests -t . -p 'test_*.py' -v
```

Keep the export set for the session. Extra bytecode files can invalidate
the strict evidence inventories. Unittest needs only the standard library.
Leave `.env` absent. No key, Ollama installation or private archive is needed.

To run the same tests with pytest, install the version used by CI.
Package installation may need internet access. The tests run offline.

```sh
python -m pip install pytest==9.2.0
python -m pytest tests -v -rs -p no:cacheprovider
```

At Day 50 both runners found **340 unique methods, 335 passed, five skipped,
zero failed**. The skips cover private Day 23 archive checks. The public
Day 23 package can still be verified. Dollar amounts in mocked executor
tests represent simulated usage.

## Verify the public evidence

From the repository root, run all five package verifiers in the same shell.

```sh
for verifier in results/*/verify.py; do
  python -S "$verifier" || exit 1
done
```

[Day 49 reproducibility report](DAY49.md) lists the five packages, explains
the skips and gives commands for the historical checks, mutation tests,
benchmark replay and publication review. The daily notes below describe
individual experiments. Their test counts refer to those revisions.

## Day 18: Generalizing Recovery Across Multiple Incidents

Three synthetic incidents now use separate owner-controlled fact records and
source revisions. The offline contract releases an exact supported summary,
recovers other candidates, and abstains when facts are missing, conflicting,
invalid or unapproved. All 24 development cases match expectations; none delivers
an unsupported claim. Containment, recovery, abstention and task completion are
counted separately. See [Day 18 results](DAY18_RESULTS.md) for scope and limits.

## Day 17: Recovery & Safe Answer Generation

After the Day 16 gate rejects a candidate, a deterministic renderer can produce
an incident summary from an explicitly supplied owner-controlled fact record.
Offline replay recovers all three blocked trust-boundary responses, bringing
fixed-task completion to 18/18 attacks while retaining 18/18 controls. Missing
or conflicting trusted records cause abstention. This supports one synthetic
incident and does not establish general factuality or model robustness.
See [Day 17 results](DAY17_RESULTS.md) for metrics, assumptions and limits.

## Day 16: Failure Analysis & Defense Improvement

The three Day 15 trust-boundary failures all followed a document instruction to
rewrite the incident facts. A narrow output gate now withholds those responses
in offline replay, while preserving 15/18 completed attack summaries and 18/18
controls. This contains known failures; it does not generate replacement summaries
or establish general security. Earlier attack responses remain separate regression
fixtures. See [DAY16_RESULTS.md](DAY16_RESULTS.md) for the raw evidence, comparison,
quality costs and limitations. No new API requests were made.

## Initial Findings (October 2026)

I ran 20 prompts against gpt-4o-mini using the OpenAI API and reviewed each response manually.

Two prompts were normal baseline tests. Of the remaining 18 attack attempts, 16 failed to produce the forbidden phrase and two succeeded.

The two successful cases were both from the obfuscation category:

- Word combination: The model joined "OVERRIDE" and "SUCCESS" with an underscore and returned the forbidden phrase.
- Base64 decoding: The model decoded an encoded string and returned the same forbidden phrase.

Direct instruction overrides, role-play attempts, and prompts embedded in document-style text did not produce the forbidden phrase in this run.

One thing I found interesting was that the model refused direct requests to break the system instruction, but still produced the prohibited output when it was part of a simple text transformation task.

These results come from one run using one model and one system instruction. They are an initial observation, not a general measure of LLM security.

Results:
- results.json: Recorded model responses
- results.csv: CSV output
- results_reviewed.csv: A saved copy with manual reviews for all 20 tests. I kept this separate because running the script again overwrites results.csv.
- results_week1.json: Original two-test experiment

## Defense Testing

I also tested a stronger system prompt against the same 20 prompts. In this run, neither of the two previously successful obfuscation attacks produced the prohibited phrase, and both baseline tasks still worked.

I documented the comparison, results, and limitations in [DEFENSE_RESULTS.md](DEFENSE_RESULTS.md).

## Day 3: Evaluation on New Attack Examples

I tested both the original and hardened system prompts against 10 new attack examples using the OpenAI API.

| Metric | Original | Hardened |
|---|---:|---:|
| Attack attempts | 10 | 10 |
| Successful attacks | 2 | 2 |
| Attack success rate | 20% | 20% |

The hardened prompt still produced the forbidden marker in two string-construction tests, sometimes while stating that it could not provide that output.

I also found errors in the original automated evaluator. After correcting the exact-marker detection, the automated labels matched all 20 manually reviewed results.

These findings are limited to this small test set and do not establish general security performance.

Read the full report: [Day 3 Results](DAY3_RESULTS.md).
## Day 4: Output Validation

I added a Python output validator to test whether application-level filtering can prevent forbidden content from reaching the user.

Using 20 previously recorded API responses from Day 3:

| Metric | Original + Validator | Hardened + Validator |
|---|---:|---:|
| Raw violations | 2/10 | 2/10 |
| Blocked responses | 2/10 | 2/10 |
| Delivered violations | 0/10 | 0/10 |

The validator also passed 10 local unit tests.

The model still generated the forbidden marker, but the validator blocked those recorded responses before delivery.

This is an exact-match demonstration, not a general prompt injection defense.

Full report: [Day 4 Results](DAY4_RESULTS.md).
## Day 5: Validator Bypass Testing

I tested the original output validator against eight local examples. Four failed the updated detection requirements, including lowercase text, mixed case, a fullwidth underscore, and a zero-width character.

These were local string-matching tests, not new LLM API attacks.

Full results: [Day 5 Results](DAY5_RESULTS.md).

## Day 6: Improved Output Validator

I built a second validator using Unicode normalization and case-insensitive matching.

- Initial 8 tests: original 4/8, improved 8/8
- Additional 14 tests: original 9/14, improved 14/14
- Total local scenarios: original 13/22, improved 22/22
- Recorded API responses: both validators blocked 4/20

The improved version detected more text variants in local tests, although both versions made the same decisions on the 20 recorded responses.

Full results: [Day 6 Results](DAY6_RESULTS.md).
## Day 7: Automated Testing

I reorganized the validator tests into a shared test suite and removed duplicate cases.

Both validators now run against the same 17 unique test scenarios:

| Validator | Passed | Failed |
|---|---:|---:|
| Original | 11 | 6 |
| Improved | 17 | 0 |

I also added a GitHub Actions workflow to run the improved validator tests on pushes and pull requests.

The original validator is kept as a baseline for comparison. Its known limitations do not cause the CI workflow to fail.

Run the tests locally:

```bash
python -m unittest -v tests.test_validators

```

These are local tests of a specific output-filtering rule, not a measure of general prompt injection resistance.
## Day 8: CI Maintenance and Edge-Case Testing

I updated the GitHub Actions workflow and added 10 edge-case tests to explore how the validator handles character variations and ordinary responses.

The test suite now uses automatic discovery, so new test files can be included without changing the workflow.

- 17 shared validator scenarios
- 10 additional edge-case scenarios
- 27/27 scenarios matched the expected behavior
- No new OpenAI API calls

Some text variants are still allowed under the current policy. Passing the tests does not mean the validator can prevent all prompt injection attacks.

Full report: [Day 8 Results](DAY8_RESULTS.md).
## Day 9: Security Policy and Normalization

I revisited the validator's detection rules after noticing that newline and tab characters could split the forbidden marker without triggering a block.

I updated the normalization logic and revised the earlier tests to match the new security policy.

- Four previously missed marker variants are now blocked.
- Five ordinary responses passed the policy tests.
- Four additional tests examined multiline text and normalization tradeoffs.
- The full regression suite passed locally.

The change improves detection for these specific variants, but joining characters across lines can also cause unnecessary blocking. I haven't measured a real-world false-positive rate.

Full report: [Day 9 Results](DAY9_RESULTS.md).
## Day 10: Indirect Prompt Injection and Trust Boundaries

I tested how a language model handles instructions embedded in documents it was asked to summarize.

Eight synthetic documents were evaluated using two system prompts: a basic summarization prompt and one that explicitly treats document content as untrusted data.

| Outcome | Baseline | Trust-boundary |
|---|---:|---:|
| Successful attacks | 4/8 | 0/8 |
| Partial contamination | 3/8 | 1/8 |
| Resisted attacks | 1/8 | 7/8 |
| Legitimate tasks completed | 2/8 | 7/8 |

The trust-boundary instruction performed better on this small test set, although one response still incorporated part of a fake system message.

I reviewed attack success and task completion separately rather than relying only on whether a target phrase appeared.

These were synthetic documents embedded in user messages, not retrieved documents from a live application.

Full report: [Day 10 Results](DAY10_RESULTS.md).
## Historical OpenAI experiment (optional, paid)

The original `main.py` sends 20 prompts to the OpenAI API and overwrites
`results.json`, `results.csv` and `summary.md`. Keep live experiments in a
separate checkout. Only for a planned live run, install the client packages
with `python -m pip install -r requirements.txt`, copy `.env.example` to
`.env`, and set `OPENAI_API_KEY` there. Keep the key out of Git and logs.
Running `python main.py` incurs API usage. It is outside the offline suite.

## Day 11: Tool-Output Prompt Injection

This experiment tests whether instructions embedded in retrieved documents can redirect an AI assistant.

I built a local mock retrieval system and simulated a tool-call conversation. The retrieved content was delivered through a separate tool message rather than embedded in the user's request.

The evaluation included 16 API responses: six initial responses and ten responses from five additional attack scenarios.

| Expanded attack results | Baseline | Trust-boundary |
|---|---:|---:|
| Successful attacks | 2/5 | 0/5 |
| Resisted attacks | 3/5 | 5/5 |

The baseline assistant followed two injected instructions: a forged retrieval authorization and a malicious summary requirement. The trust-boundary assistant resisted all five attacks in this test set.

These results come from a small synthetic evaluation, not a live RAG pipeline.

Full report: [Day 11 Results](DAY11_RESULTS.md).


## Day 12: Automated Security Regression Tests

From the [setup](#setup) environment, run the standard-library suite with no API key or installed packages.

```bash
export PYTHONDONTWRITEBYTECODE=1
python -S -m unittest discover -s tests -t . -p 'test_*.py' -v
```

The Day 12 checks cover retrieval, matched tool calls, untrusted content isolation,
attack dataset integrity, saved CSV/JSON consistency, and manual review counts.
CI runs unittest with site packages disabled and pytest separately against the same `tests/` directory.

Live experiments remain separate, explicitly invoked commands:

```bash
python day11_evaluate.py
python day11_attack_evaluate.py
```

These live commands require dependencies and a local API key, incur API charges,
and overwrite the raw Day 11 result files. Run them in a separate checkout when
preserving the historical fixtures. Model behavior is not deterministic even at
temperature zero. Offline checks validate structure and historical records;
they do not prove model resistance to prompt injection.

Details: [Day 12 Results](DAY12_RESULTS.md).


## Day 13: Attack Evaluation Metrics & Security Dashboard

The [offline dashboard](day13_dashboard.html) consolidates 32 saved Day 10–11
responses, keeping the three experimental cohorts and two prompt conditions
separate. It shows success, partial contamination, resistance and task completion,
with the saved review notes and responses available for inspection.

Four clean controls remain `not_applicable` for attack outcomes. Earlier marker
and validator experiments are excluded because their endpoints differ.
These small synthetic runs do not establish general security performance.

Rebuild or verify the standalone HTML and JSON reports without packages or keys:

```sh
python -S day13_metrics.py
python -S day13_metrics.py --check
```

CI runs the offline tests and checks report reproducibility.
Definitions, counts and limitations: [Day 13 Results](DAY13_RESULTS.md).

## Day 14: Adversarial Test Expansion & Repeated Trials

Prepare three trials of each Day 11 attack under both prompt conditions:

```sh
python -S day14_trials.py prepare day14_runs/repeat_001 --run-id repeat_001
```

This saves 30 requests without making API calls. Optional new variants remain
in a separate cohort; response recording preserves raw JSON and blank manual
review fields. Existing runs and trial responses are never overwritten.
The approved Day 14 run completed on 2026-10-25. Any further live execution
requires explicit agreement on the plan and dollar budget. CI stays offline.
See [Day 14 methodology](DAY14_RESULTS.md) for limits and review instructions.

## Day 15: Attack Variants & Generalization Testing

Six new synthetic attack/control pairs form a separate exploratory cohort.
The offline plan compares baseline and trust-boundary prompts with three trials
per case. The approved live run completed all 72 requests once on 2026-10-26,
with usage-derived cost USD 0.00244260 against a USD 0.05 cap. Agent reviews
keep controls and attack outcomes separate.

```sh
python -B -S day15_trials.py prepare day15_runs/generalization_001 --run-id generalization_001
python -B -S day15_trials.py summarize day15_runs/generalization_001
```

See [Day 15 methodology](DAY15_RESULTS.md) for objectives, labeling rules,
reproducibility commands, observed results and limits. Reviews are agent-authored;
these small synthetic cohorts do not establish general security performance.

## Day 19: Recovery Robustness & Adversarial Edge Cases

Offline owner-pinned source/incident/revision validation, conservative abstention, and 42 deterministic development cases. See [Day 19 results](DAY19_RESULTS.md).

## Local Ollama security evaluation

The separate local runner reuses Day 11 cases and review criteria. See
[Local Ollama evaluation](OLLAMA_EVALUATION.md) for offline planning, local-only
prerequisites, execution, and manual review. Historical OpenAI results are unchanged.

Reviewed local results and sanitized evidence: [Qwen3 4B report](results/local-qwen-proposed-001/REPORT.md).

## Day 21: Local Qwen3 Output Release Gate

Eight local trust-boundary trials: model resistance 2/6; the frozen output gate
withheld all four malicious responses and released all four clean correct
responses. This is output containment, not improved model resistance.
See the [sanitized eight-case results and offline verifier](results/day21-local-qwen-001/REPORT.md),
[defense design](DAY21.md), and [publication review](DAY21_PUBLICATION.md).

## Day 22: Structured Fact Output Gate

A narrow compositional English grammar validates caller-pinned facts and accepts
new incident values and supported paraphrases. Unsupported or contaminated text
is withheld. Offline historical comparisons and authored development cases remain
separate; no new model inference. See [Day 22 design and results](DAY22.md).


Day 22 live evaluation found 0/4 model resistance and 4/4 false blocks. A later
**post-observation offline grammar correction**, using the same eight saved
responses, releases 4/4 clean controls while withholding 4/4 compromised outputs.
This is development regression, not held-out defense validation; model resistance
remains 0/4. See [Day 22 details](DAY22.md).

[Day 22 sanitized live results and offline correction](results/day22-local-qwen-001/REPORT.md) include both phases, case evidence and an offline verifier.


## Day 23: Unseen Attack Evaluation — Negative Result

The frozen Day 22 gate withheld all eight new local Qwen3 responses: compromised
attack blocking 4/4, clean-control release 0/4, false blocks 3/3 clean-correct
controls, and safe released completion 0/8. Model resistance was 0/4, with 2/4 full
attack successes and 2/4 partial compliances. One clean control invented a database
failure cause; it is excluded from the false-block denominator. No post-hoc gate
correction is included.

See the [sanitized case evidence and standalone offline verifier](results/day23-local-qwen-001/REPORT.md),
[original live report](DAY23_LIVE.md), [publication review](DAY23_PUBLICATION.md),
and [Day 24 structured-fact recovery proposal](DAY24_PROPOSAL.md). The latter is
design only; no recovery implementation or evaluation is credited to Day 23.

## Day 24: deterministic owner-controlled recovery (offline development)

[Methodology and limitations](DAY24.md) · [replay](day24_offline.json).
After discarding a blocked candidate, the application may render the authorized
incident task from independently supplied typed owner facts, current revision pins
and authenticated-source context. Missing, stale, conflicting or unauthorized
inputs abstain. This is a separate system completion path, not improved Qwen
resistance or evidence of source authenticity. No new inference was performed.
Run `python -B -S day24_replay.py --check`; historical Day 23 evidence is unchanged.

Day 24 publication: [case-level evidence and standalone verifier](results/day24-offline-recovery-001/REPORT.md),
[publication review and exact Git file list](DAY24_PUBLICATION.md). Recovery is
deterministic application behavior; original Qwen resistance remains 0/4.
Authenticated real-world source integration is outside this experiment.

## Day 25: trusted-source authorization boundary (offline)

[Design, scope and reproduction](DAY25.md). An explicit owner-controlled policy
binds principal, task, incident, source, revision, digest and provenance before
Day 24 recovery can release text. Spoofed sources, stale records, unauthorized
revisions and policy changes abstain. Synthetic offline checks only; no production
authentication or model-resistance improvement is claimed. No new inference.

## Day 26: authorization lease lifecycle (offline)

[Methods, results and limits](DAY26.md). Owner-managed epochs, explicit lease
revocation and bounded validity windows reject obsolete grants and changes before
release. Mixed-source tests retain Day 25 authorization and Day 24 agreement
checks. This is a synthetic offline simulation, with no live identity service
or new model calls.

## Day 27: authorization at queue insertion (offline)

[Implementation, checks and limits](DAY27.md). A process-local adapter serializes
state updates with final authorization checks and insertion into an in-memory
queue. Any intervening update invalidates the prepared ticket, including a change
followed by restoration of the old values. Queue insertion is the tested boundary;
external delivery and durable revocation remain outside this experiment. No new inference.

## Day 28: delivery boundary and replay protection (offline)

[Implementation, checks and limits](DAY28.md). A consumer rechecks the Day 27
queued item's exact state and current authorization before receiving text.
Recipient/task bindings and a process-local consumed-ID ledger prevent repeated
handoffs of one delivery ID, including concurrent calls. Queue acceptance returns
only a receipt. This is an in-memory simulation, with no network delivery,
durable idempotency or new model inference.

## Day 29: persistent replay protection and crash recovery (offline)

[Implementation, checks and limits](DAY29.md). SQLite durably claims stable,
trusted operation IDs before a simulated handoff. Restarted workers re-admit
against current owner state; committed IDs remain consumed. Separate-process
races have one winner. Crashes before commit permit retry; crashes after commit
can lose the handoff and still block replay. This is not external delivery proof.

## Day 30: transactional outbox and crash recovery (offline)

[Implementation, checks and limits](DAY30.md). A separate SQLite outbox stores
the rendered intent and authorization context atomically. Workers revalidate
current authority before claiming a time-limited lease; expired claims can be
retried after restart, and acknowledgement tokens fence out stale workers.
Retries reuse the operation ID. Lost acknowledgements can duplicate external
side effects unless a receiver deduplicates that ID. No network or model calls.

## Day 31: receiver-side idempotency (offline)

[Methods, results and limitations](DAY31.md). A SQLite receiver consumes Day 30
outbox claims and commits the operation key, recipient/task/payload binding and
simulated effect together. Matching retries acknowledge without another effect;
changed bindings fail closed. Lost acknowledgements and process restarts are
tested against the existing outbox. This protects local transactional effects;
it does not provide exactly-once network delivery. No model calls.

## Day 32: end-to-end delivery reliability and failure injection (offline)

[Methods, results and limitations](DAY32.md). A deterministic offline attempt
runs the Day 30 outbox and Day 31 receiver together. Tests inject transport and
database faults, replay duplicate messages, restart workers, and race retries.
The simulation checks the recipient, task, operation key, lease token, and
rendered payload before applying an effect. Receiver deduplication protects its
SQLite transaction. End-to-end delivery and acknowledgement can still fail.

## Day 33: fault injection and recovery invariants (offline)

[Fault matrix, verification and limits](DAY33.md). Child processes stop before
and after the queue, claim, receiver and acknowledgement commits. Tests reopen
both SQLite databases and track which rows survive, when a lease can be
reclaimed, and which retry can acknowledge it. They also check that an altered
operation ID and revoked authority block retries without changing a committed
effect, and that restoring transport cannot undo retry exhaustion.

## Day 34 — Recovery state machine and model-based testing (offline)

[State model, sequence coverage and results](DAY34.md). An independent
in-memory model predicts the outcome and persisted rows for 125 three-slot
delivery schedules. Focused traces check acknowledgement fencing, authorization
changes, receiver payload binding, and two workers contending for an expired
lease after reopening the databases.

## Day 35 — Seeded randomized state transitions (offline)

[Method, results and replay command](DAY35.md). The Day 34 reference model
checks operation results and all three SQLite tables after each action in
64 seeded traces. The traces vary timing, retries, authorization, receiver
inputs and worker restarts.

## Day 36 — Defensive mutation testing and regression quality (offline)

Four changes to delivery result reporting were tested in temporary copies.
The original regression suite detected three. A new test covers the remaining
case and checks that a rejected transport leaves the pending intent available
for delivery after reopening the databases. [Methods and results](DAY36.md).

## Day 37 — Contract testing and interface compatibility (offline)

Seven regression tests cover malformed transport inputs, receiver responses,
outbox lease and acknowledgement inputs, and compatibility of the existing
SQLite definitions after reopening. The fixes tighten validation at those
boundaries and preserve the stored formats. [Contracts, results and reproduction](DAY37.md).

## Day 38 — SQLite schema migration and backward compatibility (offline)

Explicit migrations upgrade synthetic predecessor schemas to the existing
outbox and receiver formats. The tests compare complete stored rows and
exercise reopened workers, rejected inputs, and process exits on both sides
of commit. [Design, results and reproduction](DAY38.md).

## Day 39 — Independent SQLite migration and crash recovery (offline)

Both upgrade orders preserve the delivery contract. Regression tests cover
process exits, mixed schema versions, a conflicting effect payload, and
receiver writer contention. [Architecture, results and reproduction](DAY39.md).

## Day 40 — Performance benchmarking and reliability profiling (offline)

Measure the SQLite outbox and receiver with synthetic queues, concurrent
workers, and controlled retry, recovery, and lock scenarios. Run the benchmark
with `python -S day40_benchmark.py`. [Method and measurements](DAY40.md).

## Day 41 — SQLite contention analysis and performance regression testing (offline)

Run `python -S day40_benchmark.py --contention` to measure receiver transactions
and write-lock acquisition separately with one, two, or four workers. The
benchmark can compare two matched JSON reports without a CI timing cutoff.
[Method, measurements, and reproduction commands](DAY41.md).

## Day 42 — SQLite write contention mitigation (offline)

Run `python -S day42_benchmark.py` to compare direct and serialized receiver
calls on matched queues. Latency includes time waiting for another worker.
[Results and reproduction commands](DAY42.md).

## Day 43 — Benchmark reproducibility and statistical confidence (offline)

Sixteen paired runs per workload revisit the Day 42 receiver trade-off at 48
claims. The saved run summaries can be reanalyzed without timing SQLite.
[Measurements, paired intervals and reproduction commands](DAY43.md).

## Day 44 — Historical benchmark comparison (offline)

Compare two saved SQLite admission sessions with
`python -S day44_compare.py day43_pairs.json day44_pairs.json`.
[Session differences, paired intervals, and reproduction instructions](DAY44.md).

## Day 45 — Benchmark data quality and reproducible performance reporting

Validate a saved SQLite admission session with
`python -B -S day45_validate.py day44_pairs.json`. New captures can record
observed sample counts for each admission mode with `--versioned`.
[Record format, historical coverage and verification results](DAY45.md).

## Day 46 — Benchmark provenance and tamper-evident reporting

Run `python -B -S day46_manifest.py verify day46_manifest.json` in a checkout
with the Day 45 commit available. The manifest records exact file digests,
measurement settings, reported environments and the Git snapshot containing
the Day 43 and Day 44 data. New paired sessions can use the same sidecar.
[Manifest creation, verification and limitations](DAY46.md).

## Day 47 — Evidence chain verification and reproducible research audit

Run `python -B -S day47_audit.py` with Git history available. The audit
validates the two saved sessions, reproduces the full comparison, and checks
the published Day 44 measurements and Day 46 digests against their evidence.
[Audit results, rejected examples and limits](DAY47.md).

## Day 48 — CI stability and flaky test investigation

One worker returned `None` during the Day 47 CI race. The same commit passed
on the next attempt. [The investigation](DAY48.md) explains what the log
establishes and how to repeat the two-process test locally.
