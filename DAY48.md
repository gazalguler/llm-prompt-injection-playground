# Day 48 — CI stability and flaky test investigation

On [attempt 1](https://github.com/gazalguler/llm-prompt-injection-playground/actions/runs/48224776777/attempts/1)
of the Day 47 workflow, both children exited with code zero. One returned
`applied`. The other returned `None` where the test expected `duplicate`.
The assertion at line 101 of `tests/test_day31_receiver.py` failed before
the parent counted the rows. The log therefore cannot tell us how many
effects were stored. Unittest reported one failure and five skips in 336 tests.

The test passed in isolation, then [attempt 2](https://github.com/gazalguler/llm-prompt-injection-playground/actions/runs/48224776777/attempts/2)
passed on the same commit, `48f9cb473afa5a5255b5f9f453de12e9f5a2d9ed`.
**The root cause remains unverified.**

## What the workers share

The parent claims the job once at a fixed logical time. Both spawned
workers receive that claim and meet at a ten-second barrier. Neither
renews a lease or acknowledges the job. Each opens its own connection to
the same temporary receiver database and tries to begin a write transaction.
The receiver closes the connection on exit. A committed receipt and its
effect must survive reopening the database.

A competing writer can exhaust SQLite's 200 ms busy wait. The receiver
also returns `None` for other storage errors and rejected input. The first
run logged no underlying exception. A new control holds a write lock with
a separate connection. It observed `SQLITE_BUSY`, verified zero receipts
and effects, then released the lock and verified one of each after a new
call. This demonstrates one way to get `None` without identifying what
happened on the Ubuntu runner.

## Repeating the race

On macOS with Python 3.13.18 and SQLite 3.54.1, all 40 runs before the
change and all 40 after it passed. Each invocation of the test creates
fresh databases and two new processes. The hash seed is fixed. Process
scheduling remains uncontrolled. CI also used Python 3.13.18.

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=48
test_id=tests.test_day31_receiver.ReceiverTests.test_two_processes_apply_one_effect
args=()
for i in {1..40}; do args+=("$test_id"); done
python -S -m unittest "${args[@]}"
```

The test now reports each worker's result and elapsed milliseconds on a
mismatch, along with the SQLite version and any captured transaction phase,
exception class and SQLite error name and code. Cleanup bounds the wait
after termination and closes the process handles. The test still requires
one application, one duplicate, two clean exits, one receipt and one effect.
Production behavior, timeouts and retry policy are unchanged.

## Local verification

Unittest and pytest 9.2.0 agreed on all 337 method IDs and outcomes.
332 passed, five required the absent private Day 23 archive and none failed.
The Day 36 control passed 56 methods, including the new lock test, and
detected all four mutations. All nine historical checks and five public
package verifiers passed. The saved benchmark replay, both dataset checks,
manifest verification, Day 47 audit and byte comparison also passed.

The first local Day 47 baseline wrote bytecode into strict public packages.
The README now sets the same bytecode guard as CI before discovery.
The package checks still reject extra files. All runs used offline fixtures.
