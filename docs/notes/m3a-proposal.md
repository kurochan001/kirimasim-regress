# M3a proposal for named goals in test logs

[日本語](m3a-proposal.ja.md)

This proposal covers M3a of the [design plan](../PLAN.md#coverage-and-random-verification). It names the log inputs, the pass rule and the acceptance comparison for named goals.

The maintainer approved this proposal on 2026-12-04.

## Choices

- Read one log per attempt. Keep this for simulators and for runner scripts that explicitly write their goal lines to standard output. A runner with its own case logs also needs a way to declare the cases and say which passed.
- Read the runner's coverage totals. This makes the import smaller and leaves the counting rules to each runner. It also makes a comparison against the runner's reported totals circular.
- Read the goal lines from declared logs and use a case manifest for runners with multiple cases. This is the recommendation. The manifest identifies each case, its verdict and its log. The logs remain the evidence for the hits. A small adapter in the example translates the saved corpus records. [Coverage counting](../PLAN.md#how-coverage-is-counted)

## Evidence checked

The corpus at `2a9aa2f` gives each requirement a list of named goals. In the FIFO example, some requirements apply only from a specified depth. The runner scans its case logs and gives credit to a passing functional case. Cases that detect an injected defect have records and logs of their own. [FIFO requirements](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-fifo/requirements.json) · [FIFO runner](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-fifo/run.py)

The Icarus Verilog archive of L2 job 76 held JUnit files from all 166 runner-script tests. Of the root `out/coverage.json` files, 35 had `hits` at the root and 128 had results under other keys. The archive also held case records with and without `category`, `status` and `log`. M3a's corpus adapter needs to derive eligible cases from a layout it recognizes.

## Plan input

The proposed TOML uses the plan's existing item coverage table. This example uses the default goal pattern and names the manifest of a test with several cases.

```toml
[[item]]
id = "FIFO-001"

[item.coverage]
goals = [
  { goal = "reset/empty", hits = 1 },
  { goal = "wrap/write", hits = 1, over = "run" },
]

[[item.test]]
name = "fifo"
script = "run_fifo.py"

[item.test.log_coverage]
manifest = "coverage-cases.json"
```

- In TOML and JSON, a goal names the token, the minimum positive hit count and the optional scope `item`, `test` or `run`. The default is one hit over the item. An Excel or CSV cell uses a semicolon-separated list for the default form and an array in JSON syntax for counts and scopes. Preserve the canonical representation of archived M1 and M2 plans so that their digests still validate.
- Count each full line of the form `COVER <goal>`, where the goal is a nonempty token without whitespace. Match case exactly. Each occurrence is a hit. The optional plan field `coverage.log_goal` takes a pattern with one capture group to name the goal in a different log format. Compile and check it before starting jobs.
- A direct adapter uses the saved `output.log`. A runner script selects that log with `log_coverage.stdout = true` or names its manifest with `log_coverage.manifest` relative to its attempt's `out/`. The workbook or CSV field `Log coverage` uses `stdout` or the manifest path. A manifest has schema `kirimasim-regress.coverage-cases/1` and a `cases` array. Each entry records `configuration`, `case`, `kind`, `result` and a relative `log` for each case. Use `functional` or `diagnostic` for `kind` and the run verdicts for `result`. Reject duplicate cases or logs within a configuration, absolute or escaping paths, and invalid records. The manifest names the evidence. It carries the case identities and verdicts.

## Counting and reporting

- Enable collection with `run --coverage`. For required goals, count the primary attempts that passed, and within a case manifest count passing functional cases only. Keep observed hits from diagnostics, failed attempts and deliberate fault cases in the evidence with their verdicts. Skips and unselected tests have their saved states.
- Check each build or declared configuration independently within one regression, using the saved simulator and version and the same log rule. For `item` merge passing runs in that scope. For `test` check each selected test separately. For `run` check each selected primary run separately. A passing case with a readable log and zero matches has zero hits. An absent, unreadable or invalid source leaves its scope unmeasured. Show the incomplete selection on a partial or interrupted run.
- Write `coverage/coverage.json` with a versioned schema, the plan digest, configuration and goal, the scope and threshold, observed and counted hits, status, and attempt/log evidence. Keep the original result and JUnit records. Show required counts, missed and unmeasured goals and collection errors in the Markdown summary and an Excel log-goals sheet. Regeneration reads saved coverage.
- With `--coverage`, a required goal that misses or cannot be measured gives exit 1 for the regression. Preserve the original verdicts of individual attempts and give an interruption exit 130. Coverage stays opt-in.

## Exit criteria

- Use fixtures with a passing run, a failed run, a passing diagnostic rerun and a skipped run. Make the goal appear only during a noncredited attempt and check that the evidence retains it and the required goal remains unmet.
- Check item, test and run scopes against two configurations. Check zero hits, a missing or invalid manifest or log, repeated hits, partial selection, the exit code, and report regeneration from saved evidence.
- For the 135 Icarus Verilog examples with a requirements catalog, compare reached and missing names with the corpus's own coverage output at `2a9aa2f` by configuration. Use logs and verdicts as inputs and the corpus totals as the comparison. Record each unsupported layout or discrepancy.

## Changes to the plan after approval

- Fix the goal and source formats, eligibility and scope, `run --coverage`, and the coverage output and report. The M3b and M3c proposals define their simulator and code coverage inputs.

## Approvals this proposal needs

1. The goal format, full-line match and explicit manifest.
2. Counting and pass rules, the saved output and the regression exit codes.
3. The independent comparison with the corpus at the pinned revision.

## Not confirmed

- Which saved case layouts can be translated for all 135 examples. Inventory the records at the pinned revision, then compare by configuration and record the missing evidence.
- Whether the log-goals Excel sheet remains compact for the full corpus. Measure its row count and check one reached and one missed goal against saved evidence.
