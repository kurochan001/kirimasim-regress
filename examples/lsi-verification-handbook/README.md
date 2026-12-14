# The examples of lsi-verification-handbook as a regression

[日本語](README.ja.md)

`make_plan.py` writes a kirimasim-regress plan for the examples of [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) that need only Icarus Verilog: the same selection as that repository's `tools/run_kirimasim_examples.py`, one test per configuration. This is the acceptance corpus of M1 ([plan](../../docs/PLAN.md#acceptance-corpus)).

```sh
git clone https://github.com/kurochan001/lsi-verification-handbook ../lsi-verification-handbook
git -C ../lsi-verification-handbook switch --detach 2a9aa2f
python3 examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-verification-handbook --out lsi-smoke.xlsx
# 139 examples, 166 tests -> lsi-smoke.xlsx
```

An `--out` ending in `.xlsx` writes the plan as an Excel workbook. This needs openpyxl in the Python that runs the script; the project's README shows a virtual environment for it. `--headings ja` writes the workbook's headings in Japanese (ID, 項目, テスト, スクリプト, 引数, and フィールド and 値 in the other sheets); the sheets, the fields and the plan stay the same. `--examples uvm` writes instead the plan of the eight UVM examples that need only Verilator, make, a C++ compiler and the UVM library; their arguments end with `--uvm-home {uvm_home}`, a name that the configuration file of kirimasim-regress will resolve ([the additional check](../../docs/PLAN.md#an-additional-check-with-uvm)). `--examples spice` writes the plan of the seven examples that run ngspice, alone or with Icarus Verilog or Verilator. Their runners find the ngspice that the corpus pins (release 47 in `tools/ngspice.json`, built by `tools/setup_ngspice.py`) through the command `lsi-ngspice-config`, which has to come first in `PATH`. An `--out` ending in `.json`, the form for plans that tools generate, or in `.toml` writes the same plan as text with the standard library alone. `--profile nightly` and `--seed N` choose the profile and seed passed to runners that declare profile support (default smoke and 17, as in that repository). The plan records the checkout’s commit and the SHA-256 of `tools/regressions.json`. An exported directory without its own Git metadata has an empty commit field. Generate the plan again when the registry changes. The workbook follows the draft of the generic layout. M1a fixes the layout, and M1e runs the acceptance from the workbook as well.

`--examples formal` writes the plan of the 27 tests of the 26 formal examples that run on the YoWASP tools that the corpus pins: the jobs of `tools/run_regression.py --suite formal` without `local-liveness`, which needs OSS CAD Suite. Each test runs its runner through [`formal_manifest.py`](formal_manifest.py), which writes the formal manifest of M8 from the runner's `summary.json`, and declares `formal` without rules, so that every check is recorded ([formal verification](../../docs/PLAN.md#formal-verification)). A task gives a check when it has a mode and an SBY status, as those of the corpus's shared formal runner do; the runner's verdict alone stands for a task in another form. The plan names three places that differ between machines, and a personal configuration file of kirimasim-regress gives them. `formal_python` is a Python with the corpus's pinned packages (`examples/local-fifo-formal/tools-requirements.txt`), and `rdl_python` one with the SystemRDL compiler that `local-register-formal` needs. A relative path is relative to the configuration file.

```toml
[paths]
formal_python = "venv-formal/bin/python"
formal_manifest = "kirimasim-regress/examples/lsi-verification-handbook/formal_manifest.py"
rdl_python = "venv-formal/bin/python"
```

Script paths in the generated plan are relative to the corpus checkout. When the plan is written outside that checkout as above, the planned M1 run command needs `--root ../lsi-verification-handbook`.

Add `--record-seed` to record the selected runner seed on each profile-aware attempt. A plan generated with `--seed 17 --record-seed` uses `seeds = [17]` and `seed_arg = "--seed={seed}"`. The result directory and report identify seed 17, so that `run --rerun` can replay the saved pair. [Seed recording](../../docs/notes/m1e-corpus-seed-proposal.md)

## What the plan contains

The plan has the shape of the model of the [M1a proposal](../../docs/notes/m1a-proposal.md#the-model-of-a-plan), and `kirimasim-regress plan validate` reads it. In the table below, the prefixes `plan`, `defaults`, `item` and `test` are the TOML tables `[plan]`, `[defaults]`, `[[item]]` and `[[item.test]]`. In the workbook, the keys of `plan` are the rows of the sheet `about`, and the tests are the rows of the sheet `plan`, with the columns ID, Title, Test, Script and Args. A field that every test gives the same value, here `timeout`, `out_arg`, `timeout_arg`, `junit` and `pass.exit_codes`, and `command_timeout` when it is given, stands once in the defaults: in `[defaults]`, and in the sheet `defaults` of the workbook. A field that differs between tests stays with each test, and has a column of its own name in the workbook. So the three forms hold the same plan, and `plan export --json` gives the same JSON for each.

| Key | What it holds |
| --- | --- |
| `plan.name` | A fixed name for this corpus plan |
| `plan.source` | Where the plan came from: `repository`, `commit` (empty without Git metadata), `registry` and `registry_sha256`, and the `profile` and `seed` it was made with. Each test whose runner takes a profile has them in its `args` too |
| `defaults` | The fields that every test gives the same value |
| `item.id`, `item.title` | The example's `id` and, when the registry has one, its `summary` |
| `test.name` | The job name of `tools/run_regression.py`: the example's `id`, then `-<key><value>` for each matrix key |
| `test.script`, `test.args` | The runner script, relative to the corpus checkout, and its arguments |
| `test.timeout` | The limit of the whole job: by default `10800s`, the default of `tools/run_regression.py`, or `--job-timeout` |
| `test.out_arg`, `test.junit` | The tool passes a new output directory after `--out`; the runner writes `junit.xml` in it |
| `test.timeout_arg`, `test.command_timeout` | `--timeout`, for the runners that take it. The tool passes `command_timeout` through it in seconds. `command_timeout` is there only when `--command-timeout` gives it, as `tools/run_regression.py` passes no `--timeout` by default and each runner then uses its own default |
| `test.pass.exit_codes` | `[0]` |

## Comparing with the reference CI

The "Kirimasim latest" workflow of lsi-verification-handbook is the reference for kirimasim. Its smoke job runs `tools/run_kirimasim_examples.py --profile smoke --seed 17 --jobs 2 --command-timeout 60 --job-timeout 900`. That script runs `tools/run_regression.py` with `--job-timeout 900`, `--command-timeout 70` (60 s plus twice a margin of 5 s) and `--child-timeout 900`. For Icarus Verilog, M1e runs `tools/run_regression.py` itself. [Workflow at 2a9aa2f](https://github.com/kurochan001/lsi-verification-handbook/blob/2a9aa2f/.github/workflows/kirimasim.yml)

- The plan's `timeout` matches `--job-timeout`, and its `command_timeout` matches `--command-timeout`. `make_plan.py` takes the same options, with the defaults of `tools/run_regression.py`. Give it the reference's values when comparing, as below.
- The plan has no field for `--child-timeout` and `--build-timeout`. `make_plan.py --child-timeout` and `--build-timeout` write them into the arguments of the runners that take them, as `tools/run_regression.py` does. Of the 139 examples, only `local-regression-report` takes `--child-timeout`, with a default of 600 s; the UVM examples take `--build-timeout`.
- A reference run at a given kirimasim commit is made by starting the workflow by hand, which needs write access to that repository. An empty `commit` uses the latest main. The run uses the corpus of the branch it starts on; on 2026-11-29 that is `2a9aa2f`.

```sh
python3 examples/lsi-verification-handbook/make_plan.py --lsi ../lsi-verification-handbook \
    --job-timeout 900 --command-timeout 70 --child-timeout 900 --out lsi-kirimasim-smoke.json
gh workflow run kirimasim.yml -R kurochan001/lsi-verification-handbook -f commit=<40-hex kirimasim commit>
```

## What was checked (2026-11-29 to 2026-12-13)

- The 166 test names, scripts and arguments are identical to the jobs that `tools/run_regression.py --suite simulation --profile smoke --list` gives for the same 139 examples at lsi-verification-handbook `2a9aa2f`.
- On 2026-11-30, the workbook written at `2a9aa2f` reads back, with openpyxl 3.1.5, as the same plan as the JSON: 166 tests in the 167 rows of the sheet `plan`.
- Two of the tests were run by hand with Icarus Verilog 12.0 on Linux (x86-64), Python 3.13, not with the Icarus Verilog that the corpus pins (version 14, commit `ca6b8d3`): `local-apb-wait0` and `local-fifo-depth3-width8` both ended with exit code 0 and wrote `junit.xml` with six test cases and no failures. The other 164 were not run here.
- On 2026-11-30, with `--examples uvm`, the 8 test names, scripts and arguments are identical to the jobs that `tools/run_regression.py --suite simulation --profile smoke --list` gives for the same 8 examples, with `{uvm_home}` in place of the path.
- On 2026-11-30 the eight tests were run by hand in the form of that plan, on macOS (arm64) with Python 3.14.7, Verilator 5.054 and UVM 1800.2-2020.3.2. Six ended with exit code 0 and a `junit.xml` without failures. Two ended with exit code 1: `local-uvm-coordination` (4 of 19 cases) and `local-uvm-reg-sequences` (11 of 26). Their failures name covergroup bins that differ. A second run of each gave the same failing cases. The failing cases compare names in Verilator's coverage file with names that the examples fix. Verilator 5.054 wrote the bins of a covergroup in a class as `coord_pkg::edge_scoreboard::measured.cp_gain.zero`, where the example expects `__vlAnonCG_measured.cp_gain.zero`, and it wrote a bin's name under the key `B`, where the other example reads the key `bin`. The bins and their hits were there: all 23 bins of the first example were hit. The change notes of Verilator 5.054 list changes to covergroups, a runtime registry among them. So both failures come from the form of the coverage file, not from the counts. With Verilator 5.052, which the corpus pins, all eight examples passed on the same machine, and the coverage file had the names and the key that the two expect (`__vlAnonCG_measured.cp_gain.zero`, `bin`). The corpus's nightly job at `2a9aa2f` stopped in its environment step on 2026-11-28, and its next run, on 2026-11-30, passed the eight with the Verilator 5.052 that it pins ([run](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46328789139)).
- On 2026-12-01, with `--job-timeout 900 --command-timeout 70 --child-timeout 900`, the 166 tests are identical to the jobs of `tools/run_regression.py --list` with the same options, once the `--timeout 70.0` that the tool passes from `command_timeout` is counted. Without these options they are identical to the jobs of that runner's defaults. With `--examples uvm --profile nightly --command-timeout 60 --child-timeout 7200 --build-timeout 600`, the options of the corpus's nightly job, the 8 UVM tests are identical to its jobs in the same way.
- On 2026-12-01, with `--examples spice`, the 7 tests are identical to the jobs that `tools/run_regression.py --list` gives for the same examples, with the smoke profile and with the options of the corpus's nightly job. The nightly run of 2026-11-30 at `2a9aa2f` passed all seven ([run](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46328789139)). They were not run here.
- On 2026-12-13, with `--examples formal`, the 27 test names, scripts and arguments are identical to the jobs that `tools/run_regression.py --suite formal --profile smoke --list` gives at `7293e38` without `local-liveness`, once `{formal_python}` and `{rdl_python}` name the Python of those jobs. All 27 ran and passed with the corpus's pinned YoWASP tools on Linux (x86-64) and Python 3.13 ([M8 acceptance](../../docs/notes/m8-formal-proposal.md#acceptance-record)).
- The unit tests: `python3 -m unittest discover -s tests`.

## Compare named goals from saved logs

Use a saved Icarus Verilog regression from the pinned corpus. Give the directory with `plan.json`, `results.jsonl` and the attempt directories. Run the command from this repository with kirimasim-regress installed.

```sh
.venv/bin/python examples/lsi-verification-handbook/check_log_goals.py \
    --regression out/l2/regression --corpus ../lsi-verification-handbook
```

The command translates the saved case records and scans the logs of passing functional cases. It compares reached and missing goals with the runner's saved summaries by configuration. It prints the result as JSON and gives exit 1 when there are discrepancies or unsupported sources. [M3a verification record](../../docs/PLAN.md#review-record)
