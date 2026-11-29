# The examples of lsi-verification-method as a regression

[日本語](README.ja.md)

`make_plan.py` writes a kirimasim-regress plan for the examples of [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) that need only Icarus Verilog: the same selection as that repository's `tools/run_kirimasim_examples.py`, one test per configuration. This is the acceptance corpus of M1 ([plan](../../docs/PLAN.md#acceptance-corpus)).

```sh
git clone https://github.com/kurochan001/lsi-verification-method ../lsi-verification-method
git -C ../lsi-verification-method switch --detach 2a9aa2f
python3 examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-verification-method --out lsi-smoke.json
# 139 examples, 166 tests -> lsi-smoke.json   (lsi-verification-method 2a9aa2f)
```

The plan is written as JSON, the form for plans that tools generate; an `--out` ending in `.toml` writes the same plan as TOML. `--profile nightly` and `--seed N` choose the profile and seed passed to runners that declare profile support (default smoke and 17, as in that repository). The plan records the checkout’s commit and the SHA-256 of `tools/regressions.json`. An exported directory without its own Git metadata has an empty commit field. Generate the plan again when the registry changes.

Script paths in the generated plan are relative to the corpus checkout. When the plan is written outside that checkout as above, the planned M1 run command needs `--root ../lsi-verification-method`.

## What was checked (2026-11-29)

- The 166 test names, scripts and arguments are identical to the jobs that `tools/run_regression.py --suite simulation --profile smoke --list` gives for the same 139 examples at lsi-verification-method `2a9aa2f`.
- Two of the tests were run by hand with Icarus Verilog 12.0 on Linux (x86-64), Python 3.13: `local-apb-wait0` and `local-fifo-depth3-width8` both ended with exit code 0 and wrote `junit.xml` with six test cases and no failures. The other 164 were not run here.
- The unit tests: `python3 -m unittest discover -s tests`.

kirimasim-regress itself is not implemented yet, so nothing here runs the plan; it is the input M1 will be accepted on.
