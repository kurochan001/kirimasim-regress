# kirimasim-tests as a regression

[日本語](README.ja.md)

`make_plan.py` writes a kirimasim-regress plan for [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests), the IEEE 1800 test suite of kirimasim: one job for each test. This is how the tool runs kirimasim's own suite as its first real user ([M1e suites proposal](../../docs/notes/m1e-suites-proposal.md)).

```sh
git clone https://github.com/kurochan001/kirimasim-tests ../kirimasim-tests
python3 examples/kirimasim-tests/make_plan.py --suite ../kirimasim-tests --out kirimasim-tests.json
# 79 directories, 22773 tests -> kirimasim-tests.json
```

The numbers are those of the suite at `974102c`.

The plan names the kirimasim binary `{kirimasim}`, so the configuration gives its place:

```toml
# kirimasim-regress.toml
[paths]
kirimasim = "/path/to/kirimasim"
```

```sh
kirimasim-regress run kirimasim-tests.json --root ../kirimasim-tests --out kt-run -j 16
```

## What the plan contains

| Key | What it holds |
| --- | --- |
| `plan.source` | `repository`, `commit` of the checkout (empty without Git metadata), `runner` and `selection` |
| `defaults.timeout` | `300s` for each job, or `--job-timeout`; the runner's own limit for a test is 120 s |
| `defaults.pass` | Exit code 0, and the line `^KNOWN ` forbidden |
| `item.id` | The directory of the tests under `tests/`, such as `ch10` or `gen/ch11` |
| `test.name` | The path under `tests/` without `.sv`, with dots for slashes, such as `ch10.test_assign`; a file name can be in two directories |
| `test.script`, `test.args` | `tools/run_kirimasim.py --kirimasim {kirimasim} tests/<dir>/<test>.sv`, started in the root of the suite |

The script selects the tests by calling the suite's own `tools/run_kirimasim.py`: every `tests/**/test_*.sv` whose `:type:` is not `formal`. The plan is JSON, the form for plans that tools generate.

## How a test is judged

The runner runs `kirimasim <test>.sv` in a temporary directory and compares the output with the test's expectation. It exits with 0 when the test matches, and with 1 when it fails (`FAIL`) or uses what kirimasim does not support yet (`UNSUPPORTED`). A known difference, a test whose expected output was recorded only for another simulator, exits with 0 and prints a line that starts with `KNOWN`; the plan forbids that line, so that it is not counted as a pass. The output of each job keeps the runner's line, which tells a failure from an unsupported test.

## Comparing with the nightly

Every night kirimasim-tests runs at the newest main of kirimasim and keeps the result of each test on its `results` branch, in `latest/kirimasim.json`, with the kirimasim commit and the suite commit. A test of the plan `ch10.test_assign` is the test `ch10/test_assign` there. Compare at the same two commits: check out the suite at that suite commit and build kirimasim at that kirimasim commit.
