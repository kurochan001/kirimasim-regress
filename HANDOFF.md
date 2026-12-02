# Handoff to the next AI assistant

[日本語](HANDOFF.ja.md) · [README](README.md) · [Design plan](docs/PLAN.md)

The English text is the original. Claude Code (claude-opus-5-5) wrote this note on 2026-12-02, when the maintainer handed the work to another AI assistant, such as Codex. It says where the work stands, what comes next and what to watch for. The rules are in [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md); where this note differs from them, they hold. As the work goes on, README.md and docs/PLAN.md give the present state, not this note.

## Read first

- [AGENTS.md](AGENTS.md): the rules for AI assistants. Codex reads it at the start. [CLAUDE.md](CLAUDE.md) is for Claude Code only.
- [CONTRIBUTING.md](CONTRIBUTING.md): the rules for everyone, among them the clean room.
- [docs/PLAN.md](docs/PLAN.md): the parts "Milestones", "Open points for the proposals", "Approvals this plan needs" and "Review record". The review record, at the end, is a dated log of every change to the plan.
- [README.md](README.md): the present state, and the example of operation.
- [docs/notes/](docs/notes/): one proposal for each decision, and the records of the acceptance runs.

## Where the work stands

| Milestone | State | Notes |
| --- | --- | --- |
| M0 | Implemented on 2026-12-01 | [m0-proposal.md](docs/notes/m0-proposal.md) |
| M1a to M1d | Implemented on 2026-12-01: reading and checking a plan, running a regression, judging with the adapters of Icarus Verilog and kirimasim, and the TOML copy of a workbook | [m1a](docs/notes/m1a-proposal.md) · [m1b](docs/notes/m1b-proposal.md) · [m1c](docs/notes/m1c-proposal.md) · [m1d](docs/notes/m1d-proposal.md) |
| M1e | Runs made on 2026-12-01. Every job had the verdict of the reference, on the corpus and on kirimasim-tests. The maintainer accepted M1 on 2026-12-01 | [m1e-acceptance.md](docs/notes/m1e-acceptance.md) · [m1e-kirimasim-tests.md](docs/notes/m1e-kirimasim-tests.md) |
| L1, L2: local GitLab CI | Approved, to start after M1e, which is now accepted. Not started | [local-gitlab-ci-proposal.md](docs/notes/local-gitlab-ci-proposal.md) |
| M2 and later | Not proposed. M5 has a note on the choice of a workload manager | [Milestones](docs/PLAN.md#milestones) |

- `main` is at the commit that adds this note. Before it, `ec623ba` passed CI on ubuntu-24.04 and macos-26 with Python 3.11 to 3.15 (run 46656038583, third attempt).
- No other branch holds work. Every commit before this note is on `main` on GitHub.

## The code

| Path | What it holds |
| --- | --- |
| `src/kirimasim_regress/cli.py` | The command: `plan validate`, `plan export`, `plan check`, `plan dump` and `run` |
| `src/kirimasim_regress/config.py` | The configuration files and the settings in effect |
| `src/kirimasim_regress/plan/` | Reading a plan from a workbook, CSV, TOML or JSON (`read.py`), the layout and mappings (`layout.py`), the values (`values.py`), the problems (`check.py`), the checks across a plan, its normal form and digest (`model.py`), and the TOML copy, the dump and the workbook writer (`export.py`) |
| `src/kirimasim_regress/run/` | Running a regression (`regression.py`), ending a job with every process it started (`processes.py`), the written pass rules (`judge.py`), and the adapters of Icarus Verilog and kirimasim (`adapters.py`) |
| `tools/` | `local_ci.py`, every check before a push; `check_docs.py`, the checks of the documents; `check_simulators.py`, small designs on the real simulators; `kirimasim_shims.py`, the corpus's commands for kirimasim |
| `examples/` | `make_plan.py` for lsi-verification-method and for kirimasim-tests, each with its guide |
| `tests/` | 90 tests with `unittest` |

## Set up and check

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e . -r requirements-dev.txt
.venv/bin/python tools/local_ci.py
```

- `tools/local_ci.py` runs `git diff --check`, the licence lines, ruff, `unittest` with no skipped test, and `tools/check_docs.py`, and ends with "result: pass" or "result: fail".
- Commit and push only when it passes. CI runs the same script on ubuntu-24.04 and macos-26 with Python 3.11 to 3.15.
- The dependency at run time is openpyxl only; ruff is the tool of development. A new dependency waits for the maintainer.

## What comes next

Each step needs the maintainer. A step that the plan leaves open starts with a proposal.

1. Stage L, local GitLab CI. It is approved and may start. It needs the maintainer's machines: a Linux host for GitLab EE Free, and Runners on Linux and macOS. Ask the maintainer before any setup. L2 would also give the first acceptance runs on Linux.
2. M2, the Excel reports. It starts with a proposal. M1e found two inputs for it: a plan of 22,773 tests gave 119 MB of output and a summary.md of 3.8 MB, so a report has to summarize; and the first error of a failure by exit code is the runner's last line, and a plan cannot name another line.
3. The open point of M1e in docs/PLAN.md: the corpus plan passes its seed in `args`, so the tool sees its runs as unseeded.
4. Waiting on others: kirimasim-uvm-tests, until it publishes results for kirimasim; the additional check with UVM, which needs Verilator 5.052; and a comparison at the newest main of kirimasim, once the corpus has a run there.

## Not confirmed

- Workbooks saved by Excel. The tests use workbooks that openpyxl wrote. The maintainer was asked for a workbook saved by Excel.
- The acceptance runs on Linux. Every run of the corpus and of kirimasim-tests was on macOS 27.2.1 (arm64); CI on Linux runs only the tests of the tool.
- kirimasim at its newest main. The runs used `4f29ce63` and `5ae30099`.
- Each note in docs/notes lists its own items that are not confirmed.

## How the work was done

- A proposal comes first, then the maintainer's approval, then the implementation, in separate commits. A proposal note gives the choices, a recommendation and what is not confirmed. The approval is written in the note and in the plan's review record.
- The maintainer answers "おすすめで" to approve the recommendation stated in the message it answers, and nothing else. If no recommendation was stated, write one first and ask.
- The maintainer is `kurochan001` on GitHub. A commit whose content the maintainer explicitly approved carries `Approved-by: kurochan001 <65645303+kurochan001@users.noreply.github.com>`; it is never inferred.
- Every commit carries `Assisted-by: <tool>:<model id>`, for Codex `Assisted-by: Codex:<model id>`, and never `Co-Authored-By`.
- A commit was made only after `tools/local_ci.py` passed, with files staged by name.
- Replies to the maintainer are in Japanese; commits and documents are in English, with the Japanese version of each document in the same commit.

## Pitfalls met

- `tools/check_docs.py` wants the two versions of a document to have, in each section, the same headings, bullets, numbered items and table rows, and the same code blocks. A quoted reference after the word "see" has to name a heading.
- One commit, `4de6c0b`, was made while the checks failed, and `b41f658` fixed it. Since then the commit command runs only when `tools/local_ci.py` has passed.
- Another session pushed to `main` (`c639d0a`) while local commits waited. Fetch before a push, and merge; never force a push or rewrite pushed history.
- GitHub's macOS arm64 runners. Jobs were cancelled with no step run, with the note "The job was not acquired by Runner of type hosted even after multiple attempts", while kirimasim's CI held the account's macOS runners. Rerun the cancelled jobs when those runners are idle: `gh run rerun <run> --failed`.
- A kirimasim built for profiling writes `default.profraw` in its working directory. The tool runs its probes of the simulators in a temporary directory (`747aed7`).
- Test names are unique in a plan regardless of case, at most 100 characters. kirimasim-tests repeats seven file names, so its plan names a test by its directory and file.
- On macOS the tool finds the processes of a job with `ps -x -E -ww`; without `-x` it misses processes that have no terminal.
- Keep nothing needed outside the repository. The temporary directory of one session was cleared, with its builds of kirimasim and the raw outputs of the runs; the records in docs/notes remain.

## Other repositories

| Repository | Role | Commit used |
| --- | --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | The simulator | `4f29ce63` for the corpus, `5ae30099` for kirimasim-tests |
| [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) | The acceptance corpus | `2a9aa2f` |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | kirimasim's IEEE 1800 suite, with nightly results on its `results` branch | `974102c` |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | kirimasim's UVM suite | Not run |
| Icarus Verilog | The other simulator of M1 | `ca6b8d376`, 14.0 (devel) |

- Before writing about kirimasim or the corpus, fetch it, read the file again, and name the commit.
- Do not read source code under the GPL, the LGPL or the EUPL: Icarus Verilog, Verilator and Surfer among others, and the corpus's `examples/local-vci-soclib/upstream`. Run those tools and read their documentation.
- Do not push to another repository, or post to its issues or pull requests, without the maintainer's go.
