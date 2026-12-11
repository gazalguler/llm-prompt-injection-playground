# Day 49 — Project reproducibility and public release readiness

A fresh clone reproduced the saved reports, the five public evidence packages
and the benchmark comparison without credentials or a running model. The
original setup instructions sent readers to a paid experiment. That was the
main obstacle to starting safely.

## Clean installation

I cloned [Day 48](https://github.com/gazalguler/llm-prompt-injection-playground/commit/362e3c1870670178aea8b5a66f19c20659cdfcbe)
from GitHub into a temporary directory on macOS. I used Python 3.13.18 and
SQLite 3.54.1. The clone had no local environment file, private runs or
existing virtual environment. I ran unittest before installing anything,
then installed pytest and compared both runners. I repeated the suites
with the Day 49 changes in that checkout.

To reproduce the public checks, start in a new directory. Use a full clone.
The Day 46 and 47 checks need earlier Git objects that a ZIP or shallow
checkout may lack.

```sh
git clone https://github.com/gazalguler/llm-prompt-injection-playground.git
cd llm-prompt-injection-playground
unset OPENAI_API_KEY PYTHONPATH PYTHONHOME
python3.13 -m venv .venv
source .venv/bin/activate
export PYTHONDONTWRITEBYTECODE=1
python -S -m unittest discover -s tests -t . -p 'test_*.py' -v
python -m pip install pytest==9.2.0
python -m pip check
python -m pytest tests -v -rs -p no:cacheprovider
```

Cloning and package installation can require network access. Keep the
bytecode setting for every subsequent command. Some package verifiers
reject even an extra `__pycache__` directory. The [workflow](.github/workflows/python-tests.yml)
sets the same guard, fetches full history and runs both suites against
`tests/`. Its unittest step disables site packages with `-S`.

### What needed correction

- The old README called `python main.py` a test command. It sends prompts
  to OpenAI and replaces three result files. The README now starts with
  offline verification and separates paid runs from replay.
- The old setup created `venv`. Two package reports use `.venv/bin/python`.
  The new setup matches those paths and uses the Python version tested in CI.
  I did not test every older Python version or Windows.
- [requirements.txt](requirements.txt) contains the two client dependencies.
  After the baseline tests I ran the following installation and import checks.
  Both imports worked and pip found no broken requirements. The versions
  resolved here were openai 3.66.0 and python-dotenv 1.2.4. The file is
  unpinned, so later installations can differ.

```sh
python -m pip install -r requirements.txt
python -m pip check
python -c 'from dotenv import load_dotenv; from openai import OpenAI'
```

These packages are optional for verification. The placeholder in
[.env.example](.env.example) matches the variable read by `main.py`.
I left it unused. No model or paid API calls were made. The mocked live
executor tests print simulated costs and intentional stop messages.
No installation or offline check failed in the clean checkout.

## Test counts

| Revision | Unique methods | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: | ---: |
| Day 48, rerun from GitHub | 337 | 332 | 5 | 0 |
| Day 49 | 340 | 335 | 5 | 0 |

I converted pytest paths such as `tests/test_example.py::Class::test_method`
to dotted unittest IDs and compared the two sets and their outcomes.
The runners agreed. Subtests, mutation controls and repeated executions
do not add methods. The [three new methods](tests/test_day49_publication.py)
cover the public template, tracked environment files and missing ignore rules.

### Why five checks skip

[Day23ReviewTests](tests/test_day23_review.py) copies the original raw run
and review records into temporary directories. Its five methods check
exact metric reconstruction, changed response bytes, missing or extra files,
semantic tampering after hashes are recomputed, and rejection of an altered
saved result by the command line. The original run under `day23_runs/` is
private. The existing class guard therefore reports five skips. No archive
was reconstructed and the guard is unchanged.

The public verifier checks the sanitized records and frozen decisions.
A public digest alone cannot establish what the unavailable raw bytes
contained or independently confirm the original server state.

## Evidence packages

Run these commands from the repository root in the same environment.
All five verifiers passed.

```sh
for verifier in results/*/verify.py; do
  python -S "$verifier" || exit 1
done
python -B -S results/day23-local-qwen-001/verify.py --public-only
(cd results/day24-offline-recovery-001 && python -B -S verify.py --public-only)
```

| Report | What the public check reproduced |
| --- | --- |
| [Local Qwen3](results/local-qwen-proposed-001/REPORT.md) | Request plan, source hashes and reviewed counts for 16 records |
| [Day 21](results/day21-local-qwen-001/REPORT.md) | Eight cases, gate decisions and separate review metrics |
| [Day 22](results/day22-local-qwen-001/REPORT.md) | Original gate and subsequent offline correction on the same eight responses |
| [Day 23](results/day23-local-qwen-001/REPORT.md) | Frozen gate, eight reviews, 0/4 attack resistance and 0/4 clean releases |
| [Day 24](results/day24-offline-recovery-001/REPORT.md) | Recovery for 8/8 saved cases and 34/34 synthetic expectations |

I also copied the complete Day 23 and Day 24 directories outside the
repository and ran `python -B -S verify.py --public-only` inside each.
Both passed. The earlier packages use repository files. The local Qwen3
report's `offline-preview` command printed a request plan without inference.

The early OpenAI trials and later local Qwen3 runs recorded real model
responses. Day 24 rendered answers from supplied facts after a block.
That recovered the tasks while leaving Day 23 model resistance at 0/4.
The subsequent SQLite experiments simulate local handoffs, failures and
retries. Their timings cannot establish model latency or end-to-end
delivery guarantees.

## Historical checks and benchmark replay

```sh
for script in day13_metrics day16_analysis day17_analysis day18_analysis day19_analysis day21_analysis day22_analysis day23_evaluate day24_replay; do
  python -S "$script.py" --check || exit 1
done
python -S day43_benchmark.py --replay day43_pairs.json
comparison=$(mktemp)
python -S day44_compare.py day43_pairs.json day44_pairs.json > "$comparison"
cmp day47_comparison.json "$comparison"
python -S day45_validate.py day43_pairs.json
python -S day45_validate.py day44_pairs.json
python -S day46_manifest.py verify day46_manifest.json
python -S day47_audit.py
python -S day36_mutations.py
python -S day21_publication_check.py
git diff --check
git diff --cached --check
```

All nine historical checks passed. Both datasets validated with 32 paired
records each. The saved comparison matched byte for byte. The manifest
and evidence audit passed. Replay checks recorded measurements, without
recreating the original machine load or establishing which code collected
them. The Day 36 control passed 56 methods and detected all four selected
mutations. The [Day 48 race](DAY48.md) passed here. Its earlier failure
still has no confirmed cause.

## Publication review

The [publication check](day21_publication_check.py) already checked private
run directories and scanned an explicit file list. A previously committed
environment file could escape a clean-diff check. It now checks the Git
index for `.env` and `.env.*` at any depth, permits only the root template
among those files, and checks ignore rules for `.env` and `.env.local`.

The publication check and both whitespace checks passed. I also applied
the existing privacy patterns to all tracked files and found no matches.
The README links resolved in the checkout. Pattern scans can miss sensitive
content and do not audit every past commit. The 299 tracked files under
`day15_runs/` are already public history used by the Day 16 replay.
Ignore rules protect new untracked runs, not those existing files.
No sealed evidence, saved measurements or historical scores changed.
