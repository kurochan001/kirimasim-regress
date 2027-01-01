# Handoff to the next AI assistant

[日本語](HANDOFF.ja.md) · [README](README.md) · [Design plan](docs/PLAN.md)

The English text is the original. Claude Code (claude-opus-5-5) wrote this note on 2026-12-02. Codex updated it on 2026-12-04 after the log, Verilator functional and Verilator RTL coverage checks. Claude Code (claude-opus-5-5) took the work back from Codex on 2026-12-04 at `1301ea1`, and handed it again, to Codex or opencode, the same day. Claude Code (claude-opus-5-6) updated the state, the next steps and the list of what is not confirmed on 2026-12-24, after a review. Follow [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Use README.md and docs/PLAN.md for the current state as work goes on.

## Read first

- [AGENTS.md](AGENTS.md): the rules for AI assistants. Codex and opencode read it at the start. [CLAUDE.md](CLAUDE.md) is for Claude Code only.
- [CONTRIBUTING.md](CONTRIBUTING.md): the rules for everyone, among them the clean room.
- [docs/PLAN.md](docs/PLAN.md): the parts "Milestones", "Open points for the proposals", "Approvals this plan needs" and "Review record". The review record, at the end, is a dated log of every change to the plan.
- [README.md](README.md): the present state, and the example of operation.
- [The handoff of 2026-12-07](docs/notes/claude-code-handoff-2026-12-07.md): the corpus's new name, lsi-verification-handbook, and what the review of the kirimasim series left here.
- [The handoff of 2026-12-14](docs/notes/claude-code-handoff-2026-12-14.md): the next work on equivalence checks, after M8, and on an adapter that reads kirimasim's coverage, which has a proposal now.
- [The review of 2026-12-24](docs/notes/review-2026-12-24.md): the findings F1 to F14 with the recommended order, and [the guide](docs/UVM_TEMPLATE.md) to the use with kirimasim-uvm-template and kirimasim-vscode.
- [docs/notes/](docs/notes/): one proposal for each decision, and the records of the acceptance runs.

## Where the work stands

| Milestone | State | Notes |
| --- | --- | --- |
| M0 | Implemented on 2026-12-01. Formal completion approval is unrecorded | [m0-proposal.md](docs/notes/m0-proposal.md) |
| M1a to M1d | Implemented on 2026-12-01: reading and checking a plan, running a regression, judging with the adapters of Icarus Verilog and kirimasim, and the TOML copy of a workbook | [m1a](docs/notes/m1a-proposal.md) · [m1b](docs/notes/m1b-proposal.md) · [m1c](docs/notes/m1c-proposal.md) · [m1d](docs/notes/m1d-proposal.md) |
| M1e | Runs made on 2026-12-01. Every job had the verdict of the reference, on the corpus and on kirimasim-tests. The maintainer accepted M1 on 2026-12-01 | [m1e-acceptance.md](docs/notes/m1e-acceptance.md) · [m1e-kirimasim-tests.md](docs/notes/m1e-kirimasim-tests.md) |
| L1 and L2 | Met their exit criteria on 2026-12-02. The GitHub and GitLab checks matched. The Linux regressions matched their references, and GitLab retained the JUnit reports and full result directories | [Local CI proposal](docs/notes/local-gitlab-ci-proposal.md) · [Review record](docs/PLAN.md#review-record) |
| M2 | Excel reports are implemented. GitLab CI generated and published reports for passing and failing regressions on a temporary share | [M2 proposal](docs/notes/m2-proposal.md) · [Review record](docs/PLAN.md#review-record) |
| M3 | `run --coverage` collects named log goals, functional coverage of Verilator 5.052 and 5.054 and of kirimasim, and RTL code coverage of Verilator 5.052 and kirimasim. `report` adds each kind to Excel. The builds that the plan gives to kirimasim need no runner for it | [Proposal for kirimasim](docs/notes/kirimasim-coverage-proposal.md) · [M3a proposal](docs/notes/m3a-proposal.md) · [M3b Verilator proposal](docs/notes/m3b-verilator-proposal.md) · [M3c proposal](docs/notes/m3c-proposal.md) |
| M4 | Implemented saved comparison, experiment evidence, failed-seed replay, bounded seed exploration and advice on a short regression | [Comparison](docs/notes/m4-diff-proposal.md) · [Replay](docs/notes/m4-rerun-proposal.md) · [Experiment identity](docs/notes/m4-identity-proposal.md) · [Exploration](docs/notes/m4-exploration-proposal.md) · [Seed advice](docs/notes/m4-seeds-proposal.md) |
| M5 | `run --backend slurm` verified on Ubuntu 24.04 arm64 with Slurm 23.11.4. The two-node NFS check matched local verdicts and recorded worker loss and recovery | [M5a transport](docs/notes/m5a-slurm-proposal.md) · [M5b acceptance](docs/notes/m5b-slurm-backend-proposal.md#acceptance-record) |
| M6a | `triage` and Excel group saved failure symptoms and identify a representative attempt | [Failure groups](docs/notes/m6a-failure-signatures-proposal.md) |
| M6b | `wave-diff` locates the first observed digital value difference in saved VCD files | [VCD comparison](docs/notes/m6b-wave-diff-proposal.md) |
| M6c | `view` opened an Icarus diagnostic VCD and positioned it at the failure in Surfer 0.7.0 | [Surfer acceptance](docs/notes/m6c-surfer-view-proposal.md#acceptance-record) |
| M6d | `bisect` found the first failing commit for a saved Icarus test and seed, with a build error skipped | [Bisection acceptance](docs/notes/m6d-bisect-proposal.md#acceptance-record) |
| M6e | `wave-diff --view` opened two Icarus VCD files at the same 5 ns in separate Surfer 0.7.0 views | [Paired views acceptance](docs/notes/m6e-paired-surfer-proposal.md#acceptance-record) |
| M6f | `wave-diff` compared native Icarus, Verilator and kirimasim FST, and opened original Icarus and kirimasim files in Surfer | [FST acceptance](docs/notes/m6f-fst-comparison-proposal.md#acceptance-record) |
| UVM triage | The first error of the simulator is kept. `triage`, `view` and `bisect` use it and the exit codes of runners. Surfer acknowledged all three timestamps on reconstructed evidence | [Proposal and record](docs/notes/uvm-triage-proposal.md) |
| M7 | Runner measurements appeared in Excel with their unit and decimal limits. A real ngspice regression verified the pass, failure and evidence-error paths | [Measurement acceptance](docs/notes/m7-measurements-proposal.md#acceptance-record) |
| M8 | Formal checks that runners record are judged by rules. 27 formal jobs of the corpus passed, and 384 checks agreed with the runners' summaries | [Formal acceptance](docs/notes/m8-formal-proposal.md#acceptance-record) |

- On 2026-12-24 `main` was `ee3f6af`. Nine of its ten GitHub jobs passed on 2026-12-18. The job of macos-26 with Python 3.13 was cancelled without a runner and no step ran. All ten passed at `1ecc11f`. [GitHub CI at ee3f6af](https://github.com/kurochan001/kirimasim-regress/actions/runs/50293462669)
- The review of 2026-12-24 ran the regressions of kirimasim-uvm-template `1c39c8a` with kirimasim 0.7.1. The verdicts and the ending of processes were right. The weak place was the triage of UVM failures (F1 to F3), which was corrected on the same day. It filed the issues 1 to 6 of kirimasim-uvm-template and 3 to 7 of kirimasim-vscode. [Review](docs/notes/review-2026-12-24.md)
- GitLab's `main` was `1301ea1` by the fetch of 2026-12-04. Whether later commits were pushed there was not checked in this session.
- `051599f` added the English and Japanese SVG progress diagrams near the start of the README. `99cc301` updated both diagrams for M3a. [Development progress](README.md#development-progress)
- M3a approval is in `1968644` and implementation is in `99cc301`. The comparison used logs from GitLab job 76. It matched 317 of 318 internal configurations. `local-irq-cdc` differed by one diagnostic goal. `local-video-async` had no named log goals to compare. [Review record](docs/PLAN.md#review-record)
- The Verilator part of M3b was integrated in `8b51e22`. The RTL comparison for M3c found 159 and 239 points across the two builds and matched the archived counters. The end-to-end fixture reached all 12 goals with four reviewed exclusions and regenerated its report. [Review record](docs/PLAN.md#review-record)
- The L2 jobs were added in `94e6c7c` and the cancellation fix in `2ae6769`. The protected GitLab test branch holds the L1 failure and correction as evidence.
- The additional UVM check matched the corpus runner on all eight examples with Verilator 5.052, both serially and in parallel. [UVM acceptance](docs/notes/m1e-uvm-acceptance.md)
- The kirimasim UVM short set matched its reference for 124 source trials per build at `d9d77154` and `90d23767`. [kirimasim UVM acceptance](docs/notes/m1e-uvm-acceptance.md#kirimasim-short-set)
- All 1,000 inputs in the kirimasim UVM source comparison matched the published verdicts and input hashes, including four separately verified factory replays. [UVM source comparison](docs/notes/m1e-uvm-acceptance.md#1000-input-source-comparison)
- The corpus check at kirimasim `90d23767` matched all 166 verdicts and reproduced the saved failure at seed 17 with `--record-seed`. [Seed acceptance](docs/notes/m1e-corpus-seed-proposal.md#acceptance-record)
- The 0.4.1 development build `10d5be86` matched that corpus on all 166 verdicts and passed the direct adapter classification check. [0.4.1 development check](docs/notes/m1e-corpus-seed-proposal.md#kirimasim-041-development-check)
- The Linux run of kirimasim-tests with kirimasim `5ae30099` matched all 22,773 nightly verdicts. The JUnit and Excel reports each contain all 22,773 tests. [Linux acceptance](docs/notes/m1e-kirimasim-tests.md#linux-acceptance)
- The Linux follow-up at `90d23767` kept all published passes and added 137 passes in the full 22,797-test kirimasim-tests suite. [Linux follow-up](docs/notes/m1e-kirimasim-tests.md#linux-follow-up-on-kirimasim-040)
- The Mac follow-up at `f4010fe9` matched 22,781 Linux verdicts and passed 16 previously failing chapter 18 tests. [Full macOS run](docs/notes/m1e-kirimasim-tests.md#full-macos-run-at-f4010fe9)
- A plan's `first_error_pattern` can select the symptom from a runner's log when it exits with an unexpected code. [Runner error acceptance](docs/notes/m1e-runner-error-proposal.md#acceptance-record)

## The code

| Path | What it holds |
| --- | --- |
| `src/kirimasim_regress/cli.py` | The commands: `plan` (`validate`, `export`, `check`, `dump`), `run`, `report`, `diff`, `seeds`, `triage`, `wave-diff`, `view` and `bisect` |
| `src/kirimasim_regress/config.py` | The configuration files and the settings in effect |
| `src/kirimasim_regress/plan/` | Reading a plan from a workbook, CSV, TOML or JSON (`read.py`), the layout and mappings (`layout.py`), the values (`values.py`), the problems (`check.py`), the checks across a plan, its normal form and digest (`model.py`), and the TOML copy, the dump and the workbook writer (`export.py`) |
| `src/kirimasim_regress/run/` | Running a regression (`regression.py`), ending a job with every process it started (`processes.py`), the written pass rules (`judge.py`), and the adapters of Icarus Verilog and kirimasim (`adapters.py`) |
| `src/kirimasim_regress/report*.py` | Report data and totals, workbook generation, and publication to a shared folder. `place_names.py` beside them puts names in place of absolute paths |
| `tools/` | `local_ci.py` runs the checks before a push. `check_docs.py` checks the documents. `check_simulators.py` runs small designs. `kirimasim_shims.py` supplies the corpus's simulator commands. `l2_acceptance.py` runs a corpus regression, compares verdicts and handles Runner shutdown |
| `.gitlab-ci.yml` | L1 checks on Linux and macOS, the L2 JUnit and timeout check, and one Linux corpus regression per L2 pipeline |
| `examples/` | Plan generators with guides, a FIFO with coverage goals on kirimasim, and an example Excel report template with its map |
| `tests/` | 224 tests with `unittest` |

## Set up and check

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e . -r requirements-dev.txt
.venv/bin/python tools/local_ci.py
```

- `tools/local_ci.py` runs `git diff --check`, the licence lines, ruff, `unittest` with no skipped test, and `tools/check_docs.py`, and ends with "result: pass" or "result: fail".
- Commit only when it passes, and get the maintainer's instruction before a push. CI runs the same script on ubuntu-24.04 and macos-26 with Python 3.12 to 3.15. Direct runs for `93d6053` on the Mac and Ubuntu 24.04 arm64 VM covered those five Python versions on each platform. Each run passed 154 tests with zero skips, 43 document pairs and 28 figures. At `1301ea1` on the Mac, with Python 3.14.7, it passed 156 tests with zero skips, 44 document pairs and 28 figures.
- The dependency at run time is openpyxl only; ruff is the tool of development. A new dependency waits for the maintainer.

## Local GitLab CI

- GitLab EE 19.6.2 runs in an Ubuntu 24.04 arm64 VM. GitLab Runner 19.6.1 runs on Linux and macOS. Use `limactl list` to locate the VM and `git remote get-url gitlab` to look up the project on the operator's clone. After approval, push to GitHub first, push the same commit to GitLab and compare their SHAs.
- The GitLab push of `051599f` used an approved project access token with the `write_repository` scope. The token was deliberately revoked after the two `main` SHAs matched. A later push uses credentials valid at that time.
- L1 matched all ten GitHub and GitLab jobs at `60f56f3`. GitLab pipeline 1 holds those checks. Pipelines 3 and 4 record the deliberate licence failure and the passing correction. [L1 GitHub CI](https://github.com/kurochan001/kirimasim-regress/actions/runs/46884801987)
- L2 pipelines 6 through 9 checked 166 configurations at `-j 1` and `-j 4`. All verdicts matched the pinned references. Icarus Verilog passed all 166. kirimasim at `4f29ce63` passed 165 and kept `local-cordic` as a failure with exit status 1, its first error and its logs. Pipeline 5 displayed the three M1b attempts and passed the timeout cleanup check. Pipelines 12 and 13 checked cancellation and a normal Icarus run at `2ae6769`.
- M2 pipelines 16 and 17 verified both Excel reports at `b857738`. Each report matched the workbook in its GitLab artifact, and republishing the older report left `latest.xlsx` on the second run. The review record at `a603c6e` gives the job IDs and results. [Review record](docs/PLAN.md#review-record)
- GitLab keeps L2 artifacts for 30 days. The upload cap is 2 GiB per artifact and the acceptance archive has a 10 GiB quota. About 623 MiB was saved by commit SHA and pipeline ID. Pipeline 6's ZIP matched its saved copy when retrieved again. A Sunday 03:00 local-time backup exports GitLab data and settings outside the VM. The first backup was readable. [Running L2](docs/notes/local-gitlab-ci-proposal.md#running-l2)
- The 2026-12-04 backup restored in an isolated GitLab EE 19.6.2 VM. All 308 artifact records passed integrity checks, and job 39's ZIP matched the independently retained copy. [Backup restore rehearsal](docs/notes/local-gitlab-ci-proposal.md#backup-restore-rehearsal)

## What comes next

Each step needs the maintainer. A step that the plan leaves open starts with a proposal.

[Shared tests](docs/notes/shared-tests-proposal.md#example) and [independent CI workers](docs/notes/regression-shards-proposal.md#combining-worker-directories) are on main. [Two-way ZIP exchange](docs/notes/regression-shards-proposal.md#exchange-between-macos-and-ubuntu) passed between macOS and an Ubuntu guest without shared directories. Next, repeat the queue example on two independent CI hosts and retrieve both archives from the artifact store. To use [bound UNR evidence](docs/notes/unr-audit-proposal.md#checks-and-operation) in a team plan, verify the proof inputs and which analysis the reviewer selected.

Read the [family review](docs/notes/family-review-2026-12-31.md) before choosing the next change. The maintainer chose A. The [launch checks](docs/notes/m1b-proposal.md#local-launch-checks) cover issue 6, including two jobs sharing one place.

1. The live [UVM positioning check](docs/notes/uvm-triage-proposal.md#local-viewer-check-on-macos) received WCP replies at 8435 ns, 595 ns and 10 ns. Repeat with the original files for a visual comparison. The adapter case used an actual VCD produced through the build in the plan.
2. The [template check](docs/notes/kirimasim-coverage-proposal.md#the-templates-own-case-files-on-macos) read all 323 functional cases. Recheck the entire nightly selection when the formal tools are available. The [current template](https://github.com/kurochan001/kirimasim-uvm-template/blob/e7a39e116419bd72f56842a022d79b0103d083a4/docs/manual/REFERENCE.md#L451) now documents how to exclude default bins. Keep the existing restriction on 100% line goals in scopes with concurrent assertions.
3. F10 of the [review](docs/notes/review-2026-12-24.md) is the [first release](docs/notes/release-0.1.0-proposal.md). Use `v0.1.0` to reproduce it. F8 warns in the list and before execution ([checks](docs/notes/wave-rerun-proposal.md#acceptance-record)). F7 reads the template parent with `triage --parts` ([checks](docs/notes/uvm-parts-proposal.md#acceptance-record)). F14 is checked by the [runner example](examples/runner-script/README.md) ([decision](docs/notes/runner-boundary-proposal.md)). F6 is done ([record](docs/notes/report-paths-proposal.md#acceptance-record)).
4. Once the team's operational share is available, use `KIRIMASIM_REGRESS_REPORT_SHARE` on the Linux Runner and repeat the two M2 jobs. Compare the reports from the artifacts with the published versions, and check that retrying the older run preserves the latest workbook. [Report](docs/PLAN.md#report)
5. Confirm CI at the newest commit, and rerun a macOS job that is cancelled without a runner. Push to GitLab what is on GitHub, with credentials that the maintainer gives, such as a project access token with `write_repository` that is revoked after the push. Compare the two SHAs, and read the GitLab pipeline of that commit.

## Not confirmed

- The team's workbooks. The M2 fixture saved in Excel for Mac opened without repair and retained its picture, shape and chart. Repeat the check with a representative team workbook. [Review record](docs/PLAN.md#review-record)
- The complete kirimasim-uvm-tests suite against kirimasim `90d23767`. The UVM acceptance records the short set and the published 1,000-input subset. [kirimasim UVM acceptance](docs/notes/m1e-uvm-acceptance.md#kirimasim-short-set)
- `view` and `wave-diff` with a window of Surfer on a regression of kirimasim-uvm-template, and the steps of the [guide](docs/UVM_TEMPLATE.md) with UVM 2020.3.2 and on macOS. The guide says what was tried.
- Each note in docs/notes lists its own items that are not confirmed.

## How the work was done

- A proposal comes first, then the maintainer's approval, then the implementation, in separate commits. A proposal note gives the choices, a recommendation and what is not confirmed. The approval is written in the note and in the plan's review record.
- The maintainer answers "おすすめで" to approve the recommendation stated in the message it answers, and nothing else. If no recommendation was stated, write one first and ask.
- The maintainer is `kurochan001` on GitHub. A commit whose content the maintainer explicitly approved carries `Approved-by: kurochan001 <65645303+kurochan001@users.noreply.github.com>`; it is never inferred.
- Every commit carries `Assisted-by: <tool>:<model id>`, for Codex `Assisted-by: Codex:<model id>`, for opencode `Assisted-by: opencode:<model id>`, and never `Co-Authored-By`.
- A commit was made only after `tools/local_ci.py` passed, with files staged by name.
- Replies to the maintainer are in Japanese; commits and documents are in English, with the Japanese version of each document in the same commit.

## Pitfalls met

- `tools/check_docs.py` wants the two versions of a document to have, in each section, the same headings, bullets, numbered items and table rows, and the same code blocks. A quoted reference after the word "see" has to name a heading.
- One commit, `4de6c0b`, was made while the checks failed, and `b41f658` fixed it. Since then the commit command runs only when `tools/local_ci.py` has passed.
- Another session pushed to `main` (`c639d0a`) while local commits waited. Fetch before a push, and merge; never force a push or rewrite pushed history.
- GitHub's macOS arm64 runners. Jobs were cancelled with no step run, with the note "The job was not acquired by Runner of type hosted even after multiple attempts", while kirimasim's CI held the account's macOS runners. Rerun the cancelled jobs when those runners are idle: `gh run rerun <run> --failed`.
- A kirimasim built for profiling writes `default.profraw` in its working directory. The tool runs its probes of the simulators in a temporary directory (`747aed7`).
- Test names are unique in a plan regardless of case, at most 100 characters. kirimasim-tests repeats seven file names, so its plan names a test by its directory and file.
- On macOS the tool finds the processes of a job with `ps -x -E -ww`; without `-x` it misses processes that have no terminal. Some system programs hide the mark. Check [the process group and log](docs/notes/m1b-proposal.md#leftover-children-on-macos) if the regression reports a cleanup error. macOS also checks whether a child kept the job’s empty standard input when redirecting both outputs. It can still miss a child that changes session and replaces all three streams when its mark is hidden.
- GitLab can return HTTP 413 while uploading a passing regression. In L2 the per-artifact cap of 100 MiB rejected the full result directories. The retries uploaded them at the 2 GiB cap.
- A GitLab job can display canceled while the regression still runs. One zero count of marked processes can fall between attempts. For the fixed job, verify several consecutive counts of all processes with that CI job ID. The L2 supervisor at `2ae6769` sends SIGTERM when the Runner group leader exits.
- `git fetch --all` and `git ls-remote gitlab` hung with the osxkeychain helper in use; what it waited for was not confirmed. Without the helper, GitLab refused at once for want of credentials. Fetch `origin` alone. `GIT_TERMINAL_PROMPT=0 git -c credential.helper= ls-remote gitlab` fails at once when GitLab needs credentials.
- Where nothing reaps orphaned processes at once, as in some containers, a killed child stays a zombie for a few seconds, and `kill(pid, 0)` finds it. `alive()` in `tests/test_run.py` asks for its state instead.
- A temporary directory of one session was cleared, including builds and raw results. Keep the reproduction details in the repository and the evidence in the protected archive and backup.

## Other repositories

| Repository | Role | Commit used |
| --- | --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | The simulator | `4f29ce63` for the corpus, `5ae30099` for kirimasim-tests, 0.7.1 (`e7a1e0c8`) for the review of 2026-12-24 |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) | The acceptance corpus | `2a9aa2f` |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | kirimasim's IEEE 1800 suite, with nightly results on its `results` branch | `974102c` and `2400911` |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | kirimasim's UVM suite | `2e7f084d` for the short set and `2fee0671` for the 1,000-input comparison |
| [kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) | A UVM environment whose regressions run with this tool. It pins a commit of this repository | `1c39c8a` |
| [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) | The extension that opens the saved regressions | `cbd4c20` |
| Icarus Verilog | The other simulator of M1 | `ca6b8d376`, 14.0 (devel) |

- Before writing about kirimasim or the corpus, fetch it, read the file again, and name the commit.
- Do not read source code under the GPL, the LGPL or the EUPL: Icarus Verilog, Verilator and Surfer among others, and the corpus's `examples/local-vci-soclib/upstream`. Run those tools and read their documentation.
- Do not push to another repository, or post to its issues or pull requests, without the maintainer's go.
