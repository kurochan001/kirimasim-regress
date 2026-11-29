# Claude Code handoff, 2026-11-29

[日本語](HANDOFF.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Written on 2026-11-29 by the session that reviewed the plan, for the Claude Code session that continues the work. A new session has no memory of that review. Everything it needs is in this note and in the [plan](docs/PLAN.md). This note is public, so it names no private paths, machines or people.

When a task of section 4 is done, update sections 2 and 4 of this note in the same commit.

## 1. How to work here

The rules of this repository are not approved yet (M0). Until they are, these hold. They are the rules of kirimasim (`CLAUDE.md`, `AGENTS.md` and `docs/spec/AI_POLICY.md` there), kept where they fit a Python tool.

- Language. Reply to the maintainer in Japanese. Commits and documents are in English, and every document has a Japanese version (`X.md` and `X.ja.md`), edited in the same commit. The English text is the main version. The documents use short, plain sentences and no bold.
- "おすすめで". When the maintainer answers "おすすめで", go on with the recommendation you stated, then report. It approves the proposal it answers, and nothing else.
- Who decides. The maintainer decides everything in "Approvals this plan needs" of the plan: the plan itself, the licence, the rules, each new dependency, the file formats, the classes of the kirimasim adapter, and the names of the commands. Write a proposal with the choices and a recommended one; change things after the approval.
- Proposal before work. Each milestone, or each part of one, starts with a note `docs/notes/<name>-proposal.md` and its Japanese version. Do not implement in the same step. Stop and wait.
- Commits. One purpose in a commit. English messages, the first line at most 72 characters. The trailer is `Assisted-by: Claude Code:<model id>`. Never add `Co-Authored-By` or `Signed-off-by`. Add `Approved-by:` only to a commit whose content the maintainer approved.
- Git. Stage files by name. Never run `git add -A`, `git stash`, `git reset` or `git clean`. `main` takes direct pushes. Push only when the maintainer says so, after the checks of section 5 pass, and report what they printed.
- Facts. Write "not confirmed" (未確認) for anything that was not checked. Give the versions that were looked up. Say what was run and what was not.
- Commercial simulators. Never run one here, never commit its output, and write no adapter for one in this repository (principle 2 of the plan).
- Clean room. Do not read source code under the GPL or the LGPL: Icarus Verilog, Verilator and others. Run those tools and read their documentation. lsi-verification-method holds such sources under `examples/local-vci-soclib/upstream`; do not read them.
- The standard. Do not copy the text of IEEE 1800 or IEEE 1800.2. Give clause numbers and your own words.

## 2. State on 2026-11-29

- The regression tool is still at the proposal stage. The example plan generator and its unit tests are implemented.
- The plan is proposed, not approved. It was reviewed on 2026-11-29 in three passes and two corrections (commits `22c78d9`, `17799cd`, `a15a08d`, `ccc6fb7` and `7ddff36`), then in a further review (`722d52a`) and a check against kirimasim (`c402e1a`). Its last section, "Review record", lists what changed, what was checked against which commits, and what is not confirmed.
- The maintainer adopted the Apache License 2.0 with LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`) on 2026-11-29. The contributor rules, CI and Python package are still pending. [Licence text](LICENSE)
- The maintainer approved openpyxl on 2026-11-29 for reading Excel plans in M1d and writing Excel reports in M2. Its required dependency is et_xmlfile.
- On 2026-11-29 the maintainer approved local GitLab CI (L1 and L2) between M1e and M2. Setup follows M1e acceptance. [Approved proposal](docs/notes/local-gitlab-ci-proposal.md)
- On 2026-11-29 the maintainer selected Slurm for cluster regressions on Linux. Plan M5 after M4. [Scheduler decision](docs/notes/m5-workload-manager-proposal.md)
- kirimasim implements P10 M1 on its main; the 0.3.0 release (`f0abaff`) does not have it. Its result file (`--result=<file>`) and `--fail-on-error` were verified at `5e41c1d1`, the latest main on 2026-11-29. On 2026-11-29, the maintainer chose that this tool uses the latest main of kirimasim. The order of its side milestones is fixed: P10 M1, P8 M1, P8 M1b, P8 M3, then P9. Functional coverage (P5.5) and constrained randomization are planned for P5; the two coverage sections of ASSERTION_COVERAGE_SPEC are not written yet, and RANDOMIZE_SPEC has only headings. kirimasim plans no code coverage of the design.
- lsi-verification-method, read at `2a9aa2f`, is the acceptance corpus. `make_plan.py` writes a plan of its 166 configurations. The reference CI run passed 165 of them. The plan gives the run and simulator revisions, time and invocation counts. [CI run](https://github.com/kurochan001/lsi-verification-method/actions/runs/46202819967)

## 3. What waits for the maintainer

Each item has a recommended choice, so that the maintainer can answer in one word.

| Item | Recommended | Why |
| --- | --- | --- |
| The plan as it stands | Approve it as the base for M0 and M1. The drafts inside it stay drafts until their milestone | Every later proposal refers to it |
| The rules for contributors and AI assistants | Section 1 of this note as the first text of `CLAUDE.md` and `AGENTS.md` | They are the rules already used for kirimasim |
| The lint tool of CI | To be chosen in the M0 proposal | A dependency of development only |
| Code coverage in kirimasim | Decided on 2026-11-29: propose it in kirimasim (task T0) | See "What this tool asks of a code coverage in kirimasim" in the plan |

Drafts in the plan that M1 fixes, each with the choice the plan now makes: the classes of the kirimasim adapter (the table in "Judging"); the adapter passes `--fail-on-error` unless the build turns it off; known failures alone give the tool's exit code 1; a stale TOML copy beside a workbook is a warning in `run`.

## 4. Tasks, in order

Do one task at a time. Each is written as a request in the form the maintainer uses. Stop where it says.

### T0. The code coverage plan of kirimasim (in the kirimasim repository, not here)

It follows kirimasim's own rules, among them `tools/local_ci.py` before a push.

```text
Write the P12 plan: code coverage of the design; do not implement.
Read first: docs/notes/p10-regression-outputs-plan.md,
docs/spec/ASSERTION_COVERAGE_SPEC.md, docs/notes/p8-preparation.md (4a),
and "What this tool asks of a code coverage in kirimasim" in
https://github.com/kurochan001/kirimasim-regress/blob/main/docs/PLAN.md.
Create docs/notes/p12-code-coverage-plan.md (English, main) and .ja.md,
in the form of the P8 to P11 plans:
- one milestone per kind: lines and branches, then toggles, then
  expressions and FSMs; what each counts, and what IEEE 1800-2023 fixes
  about code coverage and what it leaves to the tool (give the clause
  number only after checking it);
- where the counters live (points defined on SIR, owned by the Context)
  and how tier 2 gives the same counts as tier 1;
- the cost: nothing when off (PerfCount unchanged); measured on Ibex per
  kind; toggles against signals that a fused island keeps without storage;
- the option that names the kinds, the point names (P8's hierarchy and
  the source position), and every point listed also with a count of 0;
- the same JSON file and merge rule as P10 M2, and what P10 M2 must
  leave open so that these kinds fit under the same schema number;
- no exclusions in the simulator;
- preparation items for P4, P5.5 and P10 M2, and its place after P5.5
  and P10 M2 without changing the approved order of side milestones;
- the P12 row of the README's phase table as "Proposed, not yet approved".
Change nothing under docs/spec/. Mark what was not checked as
"not confirmed". Stop and wait for a person's approval.
```

### T1. The M0 proposal

```text
Write the M0 proposal; do not implement.
Read HANDOFF.md and docs/PLAN.md ("Where it runs", "Milestones",
"Approvals this plan needs") first.
Create docs/notes/m0-proposal.md (English, main) and .ja.md with:
- the project's adopted SPDX licence expression in the package layout;
- the full text of CLAUDE.md, AGENTS.md and CONTRIBUTING.md, with their
  Japanese versions, starting from section 1 of HANDOFF.md and from
  kirimasim's files, cut down to what fits a Python tool;
- the layout of the package (src/kirimasim_regress, pyproject.toml, the
  console command), with no dependency at run time;
- the CI: unittest on Linux and macOS for each supported Python version;
  the lint tool, as a development dependency to approve; a check of the
  documents (section 5 of HANDOFF.md) as a script; and one local script
  that runs all of it before a push;
- what is not confirmed.
Stop and wait for a person's approval.
```

### T2. M0

After T1 is approved, add the rules, the package skeleton, CI and the checks, one purpose per commit. M1 follows M0.

### T3. M1, in five parts

Each part has its own proposal (`docs/notes/m1a-proposal.md` and so on), then the approval, then the implementation with its tests. The plan's sections named here hold the content; a proposal fixes the names and formats that the plan leaves as drafts, and says what it changes in the plan.

| Part | Content | Sections of the plan | Done when |
| --- | --- | --- | --- |
| M1a | The plan in memory, read from TOML, JSON and CSV with the standard library; `plan validate`; `plan export --json`; seeds | "Verification plan", "Seeds", "Checking a plan" | Every error and warning of "Checking a plan" that applies to TOML, JSON or CSV has a test; the plan that `make_plan.py` writes is valid |
| M1b | Running: the job pool with `cpus`, the order, selection, `run --list`, ending a job with every process it started, time limits, interrupts; the files of "Outputs of a regression"; the tool's exit codes | "Running", "Outputs of a regression" | `-j 1` and `-j N` give the same classes. On Linux and macOS, use small scripts to test both timeout and interrupt. The stop handler starts a child in a new session and exits immediately. The child records its PID and ignores SIGINT. Check that the child is gone before reusing the slot or returning from the interrupt. During a single job’s timeout, verify that a parallel job continues. A same-seed rerun keeps both attempts' logs and result rows and receives a fresh output directory |
| M1c | Pass rules and adapters for runner scripts with JUnit, Icarus Verilog and kirimasim | "Tests that are runner scripts", "Judging" | Test each row of the verdict table. Check actual result files against exit codes on the latest main of kirimasim. Check that a kirimasim without P10 M1, such as the 0.3.0 release, gives errors without starting its tests. |
| M1d | Read a workbook with openpyxl and apply its mapping. Implement `plan export` to TOML, `plan check`, `plan dump` | "Excel layout", "Keeping an Excel plan under version control" | The workbook errors of "Checking a plan" have tests; the TOML of `plan export`, read back with `tomllib`, is the plan read from the workbook; the same plan gives the same bytes twice |
| M1e | Acceptance on the corpus, with Icarus Verilog and with the latest main of kirimasim | "Acceptance corpus" | The results stated there, recorded in a note with the versions, the machine's system, the limits that were set and the commands. Compare each job with the reference runner at matching revisions and limits |

### L. Local GitLab CI

Start after M1e acceptance and before M2. In L1, keep GitHub canonical and compare the M0 checks for the same SHA on Linux and macOS GitLab runners. In L2, repeat the M1e regression and verify JUnit reporting and artifacts from failed jobs. [Exit criteria](docs/PLAN.md#milestones)

### T4. M2 to M6

They follow the plan in its order. Each begins with its proposal. M3a (named goals from the log) and M3c (code coverage through the Verilator adapter) do not wait for kirimasim; M3b waits for kirimasim's P5.5 and P10 M2 on the kirimasim side only.

## 5. Checks before a push

- `python3 -m unittest discover -s tests`
- `git diff --check`
- For a document with a Japanese version: both have the same headings in number and level, and in every section the same numbers of bullets, table rows and numbered items; the code blocks are the same in both; every TOML block is read by `tomllib`; every table row has as many columns as its header; every `see "..."` and `「...」を参照` names a heading that exists. Until M0 adds a script for this, check it with a short script of your own, do not commit that script, and say in the report that you did.
- Before writing about kirimasim or lsi-verification-method: fetch them, read the file again, and name the commit. kirimasim changed between two passes of the review on one day.

## 6. Not confirmed

From "Review record" of the plan. Check each when the means exist, and correct the plan where it is wrong.

- M1b must verify on both Linux and macOS that shutdown reaches children started in a new session during the grace period, even after the runner exits.
- What Excel does: the bytes of an unchanged workbook after a save, the encodings of its two CSV forms, text such as `1-3` turned into a date, the stored values of formulas, the names of its lock files.
- What Verilator and Icarus Verilog measure as coverage, beyond what the corpus's examples use with Verilator 5.052.
- Whether kirimasim ends in a defined way on SIGTERM.

## 7. What the review found that is easy to get wrong

The follow-up check reproduced the workbook and text conversion cases below with openpyxl 3.1.5 and Git 2.55.0 in temporary files. The UVM summary format was checked at commit `78c0654`. [UVM report server](https://github.com/accellera-official/uvm-core/blob/78c0654/src/base/uvm_report_server.svh#L996)

- At corpus revision `2a9aa2f`, all 139 selected scripts have mode `100644`. The reference runner starts them with Python from the repository root. The APB runner rejects an existing output directory. Pass a fresh directory to each attempt.
- In the corpus at `2a9aa2f`, the APB runner applies `--timeout` to each tool probe, compile and simulation command. The scheduler enforces the whole-job limit. [APB runner](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/examples/local-apb/run.py#L145-L179)
- Their common runner starts its tools in sessions of their own. Ending the runner's process group does not end them.
- That repository's runner passes a job on more than the exit code and the JUnit file. A difference from it is listed with its cause.
- UVM's summary has the lines `UVM_ERROR :    0` and `UVM_FATAL :    0`. A pattern of only `UVM_FATAL` finds them.
- openpyxl 3.1.5 stores a string that starts with `=` as a formula, drops a text box without a warning, and keeps a picture only with Pillow.
- Saving a workbook can change its bytes even when the plan is unchanged. Use the plan's content digest for comparisons. The earlier review checked this with openpyxl 3.1.5. Excel's save behavior is not confirmed.
- When git's text conversion fails, `git diff` shows nothing; and git gives the conversion a temporary copy, so nothing is found beside the workbook.
- Coverage is counted from runs that passed only, and kinds of coverage are never added into one number.
