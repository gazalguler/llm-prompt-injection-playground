# Day 50 — Final release audit and portfolio milestone

The first experiment measured whether a model emitted one forbidden phrase. By Day 23 the project tracked three different outcomes on the same response. Did the model follow the embedded instruction? Did the gate release the response? Did the user get a correct answer? Day 24 added recovery from owner-supplied facts. The later delivery work followed that answer through a local queue and a SQLite receiver.

## Release checks

The starting point was [Day 49 on main](https://github.com/gazalguler/llm-prompt-injection-playground/commit/8476d1452ce2a7965a47099c44d1da5f0c60fe60). A fresh full-history local clone on macOS used Python 3.13.18 and SQLite 3.54.1. Unittest ran with site packages disabled. A new virtual environment installed pytest 9.2.0 from local wheels with pip’s package index disabled. No model calls were made.

| Check | Day 50 result |
| --- | --- |
| Regression suite | **340 unique methods. 335 passed, five skipped, zero failed.** Unittest and pytest agreed on every method ID and outcome. Subtests and the second runner add no methods. |
| Skips | All five belong to the [Day 23 private archive review](tests/test_day23_review.py). Its guard remains in place. The public package passed independently. |
| Historical integrity | All nine saved-report checks passed for Days 13, 16–19 and 21–24. |
| Public packages | All five verifiers passed for local Qwen3 and Days 21–24. The public evidence supports replay of recorded decisions. Original private bytes and historical server state remain outside that check. |
| Mutation controls | The Day 36 baseline passed 56 methods. The suite detected all four selected mutations. |
| Benchmark provenance | Day 43 replay passed. Both datasets validated at 32 pairs each. The comparison reproduced the saved bytes. The Day 46 manifest and Day 47 checks of Git blobs, comparison and report tables passed. |
| Installation | The offline checks needed no key or model client. In a separate fresh environment, the optional unpinned client requirements installed from cached wheels and both imports worked. Both environments passed pip check. |
| Publication | The publication allowlist includes this report. The index and ignore checks, tracked-file privacy pattern scan, README and report link checks, and Git whitespace checks passed. |

For exact commands, follow the [Day 49 reproduction guide](DAY49.md). For an offline pytest installation, supply a wheel directory containing pytest and its dependencies and run `python -m pip install --no-index --find-links /path/to/wheels pytest==9.2.0`. Keep `PYTHONDONTWRITEBYTECODE=1` set before running either suite. The [GitHub Actions workflow](.github/workflows/python-tests.yml) uses Ubuntu, Python 3.13 and full Git history on pushes and pull requests. It runs both suites, all nine historical checks, five package verifiers, publication checks and benchmark validation. Day 36 mutation controls and the explicit byte comparison were separate local checks.

## The 50 stages

Each numbered entry describes that stage’s work. Historical test counts in the daily reports belong to their respective revisions.

| Stages | Development record |
| --- | --- |
| 1–5 | **1** Recorded marker emission on OpenAI prompts and clean controls. **2** Compared a hardened system prompt. **3** Tested ten new examples and reviewed scoring errors. **4** Applied an output validator to saved responses. **5** Tested text variants against that validator. |
| 6–10 | **6** Compared Unicode-aware filtering with the original rules. **7** Shared validator cases and added CI. **8** Added edge cases and updated CI. **9** Documented normalization and policy tradeoffs. **10** Tested instructions embedded in documents. |
| 11–15 | **11** Tested untrusted tool output. **12** Added offline regression coverage for that workflow. **13** Built a dashboard from saved reviews. **14** Recorded 30 repeated OpenAI trials. **15** Recorded 72 responses across paired attack and control cases. |
| 16–20 | **16** Replayed failures through an incident-specific gate. **17** Recovered blocked summaries from trusted facts. **18** Extended recovery to three incidents. **19** Exercised stale and conflicting evidence. **20** Recorded a separate 16-response local Qwen3 cohort through Ollama. |
| 21–25 | **21** Evaluated a local output gate. **22** Evaluated a structured-fact gate and corrected it on saved responses. **23** Tested the frozen gate on unseen cases. **24** Recovered eight saved tasks offline and checked 34 synthetic cases. **25** Added owner-controlled source authorization. |
| 26–30 | **26** Added authorization leases. **27** Checked authorization at queue insertion. **28** Checked replay protection at delivery. **29** Persisted claims in SQLite. **30** Introduced a transactional outbox for crash recovery. |
| 31–35 | **31** Made receiver effects idempotent across retries. **32** Simulated sender-to-receiver failures. **33** Checked recovery invariants at crash boundaries. **34** Compared state transitions against a model. **35** Exercised seeded randomized sequences. |
| 36–40 | **36** Measured which deliberate mutations the tests caught. **37** Tested interface contracts. **38** Checked SQLite schema migration compatibility. **39** Tested recovery during independent migrations. **40** Benchmarked local delivery operations. |
| 41–45 | **41** Measured SQLite contention. **42** Compared direct and serialized write admission. **43** Recorded paired runs and estimated uncertainty. **44** Compared two historical sessions. **45** Validated the benchmark record format and historical inputs. |
| 46–50 | **46** Linked benchmark files to digests and Git snapshots. **47** Traced published tables to the paired records. **48** Investigated a two-process CI failure and added a lock control. **49** Verified a clean installation and strengthened environment-file checks. **50** Repeated the release checks and reconciled the public record. |

## Source guide for the article

- **Where the question began.** Two of 18 attack prompts produced the marker in the first reviewed run. The two clean prompts belong outside that denominator. Day 3 recorded two exact-marker hits per ten examples under each prompt condition. Its original automated labels required correction. Use the reviewed record when reporting that result. [First reviewed responses](results_reviewed.csv) · [Day 3 scoring account](DAY3_RESULTS.md)
- **What changed with repeated trials.** The Day 13 dashboard separates cohorts and prompt conditions. Days 14 and 15 identify which plans actually ran. Prepared variants and synthetic fixtures do not add live responses. [Dashboard](day13_dashboard.html) · [Repeated trials](DAY14_RESULTS.md) · [Paired cohort](DAY15_RESULTS.md)
- **Why withholding an answer was insufficient.** Day 22’s corrected gate released four clean responses on post-hoc replay. On Day 23 the frozen gate withheld all eight new responses, including three correct clean answers. Model resistance was 0/4, with two full successes and two partial compliances. Day 24 recovered all eight tasks using supplied facts. Each figure measures a different outcome. [Day 22 phases](DAY22_PUBLICATION.md) · [Day 23 live review](DAY23_LIVE.md) · [Day 24 offline package](results/day24-offline-recovery-001/REPORT.md)
- **What the SQLite work establishes.** The simulations test local transactions, retries, crashes and contention under specified conditions. They provide no measurement of model latency, external delivery or production reliability. Day 44 says both sessions used the same receiver code. Day 47 traced the data to published Git blobs, but neither session records the collection revision. The same-code claim, original machine load and cause of the timing difference remain unverified. [Receiver contract](DAY31.md) · [Paired comparison](DAY44.md) · [Evidence audit](DAY47.md)
- **What remains open.** One Day 47 CI worker returned an unexpected value. The same commit passed on retry. Day 48 reproduced a busy-lock rejection under a controlled lock. The failed run recorded neither the storage error nor the final row counts, so its cause remains unverified. Privacy checks cover known patterns and current tracked files. The 299 tracked files under `day15_runs/` are already public history. [CI investigation and both attempts](DAY48.md) · [Publication boundaries](DAY49.md)
