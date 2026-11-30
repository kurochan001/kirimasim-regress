# Proposal for M0: the basics of the repository

[日本語](m0-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [Approvals this plan needs](../PLAN.md#approvals-this-plan-needs)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved every recommendation of this note, the items of "Approvals this proposal needs" among them. M0 adds what it describes, one purpose per commit.

## Purpose

M0 gives the repository what every later milestone relies on: the licence in each file, a Python package with its command, the checks that run before a push and in CI, and the written rules for contributors and AI assistants. Until now the rules lived in a handoff note, which was removed on 2026-11-29 (`git show 3f0db9f:HANDOFF.md`, section 1). The plan's milestone table asks for this:

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M0 | Repository basics: licence, rules for contributors and AI assistants, the layout of the Python package with `pyproject.toml` and the name of the command, CI with lint and `unittest` on Linux and macOS, Python 3.11 or later | Approved by the maintainer |

This note proposes each part with its choices and a recommended one, and gives the full text of the three files of rules.

## What M0 adds

| Path | Content |
| --- | --- |
| `pyproject.toml` | The package: its name, version, dependencies, command and the settings of the lint tool |
| `src/kirimasim_regress/` | The package itself: `__init__.py` with the version, `__main__.py`, and `cli.py` with the command |
| `requirements-dev.txt` | The tools of development: the lint tool, at an exact version |
| `tools/check_docs.py` | The checks of the documents and the figures |
| `tools/local_ci.py` | One script that runs every check of CI before a push, and prints a summary |
| `.github/workflows/ci.yml` | CI on GitHub, which runs `tools/local_ci.py` on Linux and macOS for each supported Python |
| `tests/test_cli.py`, `tests/test_check_docs.py` | Tests of the command and of the checks of the documents |
| `CONTRIBUTING.md`, `AGENTS.md`, `CLAUDE.md` | The rules, each with its Japanese version |

M0 leaves out: issue forms, a code of conduct, a security policy, a changelog, a formatter, and a release to PyPI. Each can be proposed when it is needed.

## The licence in each file

The project's licence is `Apache-2.0 WITH LLVM-exception`, approved on 2026-11-29, in `LICENSE`. M0 writes it in three places:

- `pyproject.toml` gives it as an SPDX expression (`license`) and names the file (`license-files`).
- Each Python file starts with two comment lines, as kirimasim's files do:

```python
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
```

- `tools/local_ci.py` checks that every tracked Python file has them. The two files that exist today, `make_plan.py` and its tests, get them in a commit of their own.

## The package

### Layout and names

```text
pyproject.toml
requirements-dev.txt
src/kirimasim_regress/__init__.py   __version__
src/kirimasim_regress/__main__.py   python -m kirimasim_regress
src/kirimasim_regress/cli.py        the command
tests/                              unittest
tools/                              check_docs.py, local_ci.py
examples/lsi-verification-method/   make_plan.py, as today
```

- The distribution and the command are named `kirimasim-regress`, the name the plan uses as a draft. The module is `kirimasim_regress`. A `src` layout keeps a test from importing the package from the root of the checkout by chance.
- The first version is `0.1.0.dev0`. `__init__.py` holds it, and `pyproject.toml` reads it from there.
- In M0 the command has no subcommand yet. `kirimasim-regress --version` prints the version of the tool, of Python and of openpyxl, so that a report can name them (principle 4 of the plan). `kirimasim-regress` alone prints its help and exits with 2. M1 adds the commands of the plan.
- `make_plan.py` stays where it is. It is an example, not part of the package.

### pyproject.toml

```toml
[build-system]
requires = ["setuptools==84.2.1"]
build-backend = "setuptools.build_meta"

[project]
name = "kirimasim-regress"
dynamic = ["version"]
description = "Runs a SystemVerilog verification plan as a regression and reports by plan item"
readme = "README.md"
license = "Apache-2.0 WITH LLVM-exception"
license-files = ["LICENSE"]
requires-python = ">=3.11"
dependencies = ["openpyxl>=3.1.5,<3.2"]

[project.scripts]
kirimasim-regress = "kirimasim_regress.cli:main"

[tool.setuptools.dynamic]
version = { attr = "kirimasim_regress.__version__" }

[tool.ruff]
target-version = "py311"
line-length = 120

[tool.ruff.lint]
# The rules that find errors, not matters of style. ruff's own default is wider;
# written out, these do not change with a new version of ruff.
select = ["E4", "E7", "E9", "F"]
```

### The build backend

`pyproject.toml` names the tool that builds the package. It is needed to build and install, not to run. It is a new dependency, so the maintainer chooses it.

| Choice | Version and licence (PyPI, 2026-12-01) | For | Against |
| --- | --- | --- | --- |
| setuptools (recommended) | 84.2.1, MIT, no dependencies | The most used backend; reads the SPDX expression and the `src` layout; pip knows it | Large |
| flit-core | 4.2.0, BSD-3-Clause, no dependencies | Small | Fewer users; its handling of the `WITH` expression is not confirmed |
| hatchling | 1.33.0, MIT, four dependencies | Common in new projects | Brings packaging, pathspec, pluggy and trove-classifiers |

The version is pinned exactly, so that a build is the same everywhere; a new version is a change of a dependency, made in a commit of its own.

### The dependency at run time

openpyxl was approved on 2026-11-29 as a dependency that the tool needs from the start, reviewed at 3.1.5. The plan's rules about workbooks (formulas, text that starts with `=`, pictures and text boxes) were checked with 3.1.5. So M0 asks for `openpyxl>=3.1.5,<3.2`: a newer version within 3.1 is accepted, and 3.2 waits for a review.

## Checks and CI

### The checks of the documents: tools/check_docs.py

The handoff note listed checks that were made by hand before each push (section 5). M0 makes them a script, which exits with 1 and names the file and line of each problem:

1. Every `X.md` has `X.ja.md`, and every figure `X.svg` has `X.ja.svg`.
2. The two versions of a document have the same headings, in number and level, and in each section the same numbers of bullets, numbered items and table rows.
3. Every row of a table has as many cells as its header.
4. Their code blocks are the same, and every TOML block is read by `tomllib`.
5. Every `see "..."` and `「...」を参照` names a heading that exists.
6. Every relative link and image points to a file that exists, and an anchor to a heading or an `<a id>` of that file.
7. Every figure is well-formed XML, with a title and a description, and its language is that of its name.

`tests/test_check_docs.py` gives each check a pair of documents that breaks it.

### One script before a push: tools/local_ci.py

As in kirimasim, `main` takes direct pushes, so the checks run first on the machine that pushes. `python3 tools/local_ci.py` runs, in order:

1. `git diff --check` on the whole committed tree and on what is not committed yet.
2. The two lines of the licence in every tracked Python file.
3. The lint tool on every tracked Python file. A missing tool is reported as "not run" and fails the result, unless `--skip-lint` is given.
4. `python -m unittest discover -s tests`. A skipped test fails the result, unless `--allow-skips` is given; the tests of workbooks then cannot pass silently without openpyxl.
5. `tools/check_docs.py`.

It prints the versions it used and one line for each step, and exits with 1 if a step failed. The form of the summary is a draft:

```text
kirimasim-regress local CI
python 3.14.7, openpyxl 3.1.5, ruff 0.17.6, git 2.55.0
pass  git diff --check
pass  licence lines: <n> files
pass  ruff check
pass  unittest: <n> tests, 0 skipped
pass  documents: <n> pairs, <n> figures
result: pass
```

Local GitLab CI (L1) will run the same script, so that GitHub and GitLab run the same commands.

### The lint tool

The plan lists the lint tool of CI as a dependency of development only, to approve in M0.

| Choice | Version and licence (PyPI, 2026-12-01) | For | Against |
| --- | --- | --- | --- |
| ruff (recommended) | 0.17.6, MIT, no dependencies | One fast program; its rules E4, E7, E9 and F find errors without rules of style | A binary wheel, not Python source |
| pyflakes | 4.1.0, MIT, no dependencies | Small, pure Python | Finds fewer kinds of error |
| flake8 | 7.5.0, MIT, three dependencies | Well known | Adds rules of style, and brings pycodestyle, pyflakes and mccabe |
| None | | No dependency | Unused names and imports, and some errors, are found only by review |

ruff runs with the rules E4, E7, E9 and F, written in `pyproject.toml`. This note first called them ruff's default rules, which was not checked. The default of ruff 0.17.6 is wider, and it found 23 matters of style in the present code; so the four groups are written out (corrected on 2026-12-01, after the approval). A formatter is not part of M0. `requirements-dev.txt` pins `ruff==0.17.6`.

### CI on GitHub: .github/workflows/ci.yml

Every job runs the same script. The runners are those that kirimasim's CI uses at `6703a5b0`. The actions are pinned by their commits, as kirimasim and lsi-verification-method pin theirs.

```yaml
name: CI
on:
  push:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  check:
    name: ${{ matrix.os }}, Python ${{ matrix.python }}
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, macos-26]
        python: ["3.11", "3.12", "3.13", "3.14", "3.15"]
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: ${{ matrix.python }}
      - run: python -m pip install . -r requirements-dev.txt
      - run: kirimasim-regress --version
      - run: python tools/local_ci.py
```

The supported versions are 3.11, the oldest that the plan names, to 3.15, the newest release (3.15.0 on 2026-10-09). 3.11 is supported upstream until 2027-10-31. Each new release of Python is added when it is out.

## Rules for contributors and AI assistants

Three files hold the rules, each in English with a Japanese version:

| File | For whom | What it holds |
| --- | --- | --- |
| `CONTRIBUTING.md` | Everyone | What is accepted, who decides, proposals, documents, code, the clean room, commits and the checks before a push |
| `AGENTS.md` | AI assistants of any tool | What an assistant does beyond `CONTRIBUTING.md`: how it talks with the maintainer, git, marking commits, reports |
| `CLAUDE.md` | Claude Code | A pointer that makes Claude Code read the other two |

They start from section 1 of the handoff note and from kirimasim's `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md` and `docs/spec/AI_POLICY.md` at `6703a5b0`, cut down to what fits a Python tool. Two choices in them are the maintainer's:

| Question | Choices | Recommended |
| --- | --- | --- |
| What is accepted from outside | Issues only, as kirimasim; or pull requests too | Issues only for now. The tool has no code to change yet beyond its example |
| Source code under the EUPL, such as Surfer's | Not read, as with the GPL and the LGPL; or read | Not read. The EUPL is a copyleft licence like them. The WCP client of `view` is written from Surfer's documentation and from its behaviour |

Two commits of 2026-11-30 (`8cbca92`, `b8dedc0`) carry `Co-Authored-By` and `Claude-Session` trailers, made before the rules were in the repository. The history is not rewritten.

### The text of CONTRIBUTING.md

The title is "Contributing to kirimasim-regress". The first line links to the Japanese version and says that the English text is the main version.

#### What we accept for now

kirimasim-regress is at the proposal stage. Its design plan is [docs/PLAN.md](../PLAN.md), and its only code is an example generator with its tests. For now it accepts issues: bug reports, questions about the plan, and proposals to change it. Pull requests are not accepted; collaborators push to `main`.

In an issue, do not paste the text, figures or example code of IEEE 1800 or IEEE 1800.2, code written by others, the output of a commercial simulator, or confidential information of an employer. Cite clause numbers, describe things in your own words, and write your own small examples.

#### Who decides

The maintainer decides what the plan lists in "Approvals this plan needs": the plan itself, the licence, these rules, each new dependency, the formats of files, the classes of the kirimasim adapter and the names of the commands. Work on any of them starts with a proposal.

#### Proposals

- Each milestone, or each part of one, starts with a note `docs/notes/<name>-proposal.md` and its Japanese version.
- A proposal gives the choices, a recommended one, what is not confirmed, and what it changes in the plan.
- The implementation follows the approval, in later commits. A change to something approved is proposed in the same way.

#### Documents

- Every document is written in English, with a Japanese version beside it: `X.md` and `X.ja.md`, changed in the same commit. The English text is the main version. Each figure is `X.svg`, with `X.ja.svg`.
- Sentences are short and plain. Bold is not used.
- What was not checked is written as "not confirmed" (未確認), with a way to check it. Versions are those that were looked up. A report says what was run and what was not.
- Before writing about kirimasim or lsi-verification-method, fetch it, read the file again, and name the commit.
- Public text names no private path, host or machine, no person other than by a GitHub account, and nothing about a workplace.

#### Code

- Python 3.11 or later. The standard library, the dependency that the maintainer approved for run time (openpyxl), and the tools of development in `requirements-dev.txt`. A new dependency waits for the maintainer.
- Each Python file starts with the two lines of the licence (`# Copyright (c) 2026 The kirimasim-regress Authors` and `# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception`).
- Commands are started as lists of arguments, never through a shell (principle 7 of the plan).
- Tests use `unittest`. The checks before a push accept no skipped test.

#### Clean room

- Do not read source code under the GPL, the LGPL or the EUPL, in any version: Icarus Verilog, Verilator and Surfer among others. Run those tools and read their documentation. lsi-verification-method keeps such code under `examples/local-vci-soclib/upstream`; do not read it.
- Ideas may come from papers, official documentation, the discussion in issues, and notes written by people that contain no code. The note that uses an idea names where it came from.
- Do not copy the text, figures or example code of IEEE 1800 or IEEE 1800.2. Give clause numbers and your own words.
- Commercial simulators: never run one for this project, never commit or post its output, and write no adapter for one in this repository (principle 2 of the plan).

#### Commits

- One purpose in a commit. Messages are in English, with a first line of at most 72 characters.
- A commit made with an AI tool carries the trailer `Assisted-by: <tool>:<model id>`. It carries no `Co-Authored-By` for the tool, and no `Signed-off-by`: the project does not use the DCO.
- A commit whose content a person explicitly approved may carry `Approved-by: <name> <noreply address>`, and one that a person read before the push `Reviewed-by:` in the same way. Neither is ever inferred.

#### Before a push

- `main` takes direct pushes, and CI checks each pushed commit.
- Set up once: `python3 -m venv .venv`, then `.venv/bin/python -m pip install -e . -r requirements-dev.txt`.
- Before each push, run `.venv/bin/python tools/local_ci.py`. It runs the checks of CI and prints a summary. Push only when it passes.

### The text of AGENTS.md

The title is "AGENTS.md: rules for AI assistants working on kirimasim-regress". The first line links to the Japanese version and says that the English text is the main version. Then: this file adds to `CONTRIBUTING.md` what an AI assistant does. `CONTRIBUTING.md` holds for everyone, and this file does not restate it.

#### Read first

- `CONTRIBUTING.md`: the rules.
- [docs/PLAN.md](../PLAN.md): "Milestones", "Approvals this plan needs" and "Open points for the proposals".
- [README.md](../../README.md) for the present state, not a dated note.

#### The maintainer

- Reply to the maintainer in Japanese.
- When the maintainer answers "おすすめで", go on with the recommendation you stated, then report. It approves the proposal it answers, and nothing else.
- A choice that the plan leaves to the maintainer is asked, with the choices and a recommended one. Do not decide it yourself.
- Write a proposal and stop. Do not implement in the same step.

#### Git

- Stage files by name.
- Never run `git add -A`, `git stash`, `git reset` or `git clean`, and never rewrite pushed history.
- Push only when the maintainer says so, after `tools/local_ci.py` passes, and report its summary.
- Do not push to kirimasim or lsi-verification-method, and do not post to another project's issues or pull requests, without the maintainer's go.

#### Marking commits

- Add `Assisted-by: <tool>:<model id>` with the name of your own tool, for example `Assisted-by: Claude Code:claude-opus-5-5` or `Assisted-by: Codex:GPT-6`.
- Never add `Co-Authored-By`, even where your tool adds one by default.
- Add `Approved-by` only when the maintainer explicitly approved that content. Never infer it.

#### Reports

- Say what you ran and what it printed, and what you did not run.
- Say what is not confirmed, and how it could be checked.

### The text of CLAUDE.md

The title is "CLAUDE.md: rules for Claude Code working on kirimasim-regress". The first line links to the Japanese version and says that the English text is the main version. Then:

Claude Code reads this file at the start of a session. The rules are in `AGENTS.md`, for AI assistants, and in `CONTRIBUTING.md`, for everyone. The two lines below make Claude Code read them too.

@AGENTS.md
@CONTRIBUTING.md

Where a default of Claude Code differs from these rules, the rules hold. Commits carry `Assisted-by: Claude Code:<model id>` and never `Co-Authored-By`, and Claude Code pushes only when the maintainer says so.

## Exit criteria

- `python -m pip install .` in a new virtual environment gives the command `kirimasim-regress`. `kirimasim-regress --version` and `python -m kirimasim_regress --version` print the versions of the tool, Python and openpyxl.
- `tools/local_ci.py` passes on a Mac, and CI passes on `ubuntu-24.04` and `macos-26` for Python 3.11 to 3.15, with no test skipped.
- Each check of `tools/check_docs.py` fails on a pair of documents that breaks it. `tools/local_ci.py` fails when the lint tool is missing, when a test is skipped, and when a Python file lacks the lines of the licence.
- The three files of rules exist in English and Japanese.
- The maintainer approves M0 as done.

## What changes in the plan after approval

- The M0 row of the milestones links to this note, and M0 is marked done when it is.
- "Approvals this plan needs" records items 3 (the rules) and 4 (the lint tool and the build backend) as approved.
- "Open points for the proposals" records the decision on code under the EUPL.
- The README's line "Rules for contributors come with M0" links to `CONTRIBUTING.md`, and its table of contents gains `src/`, `tools/` and `.github/`.

## Approvals this proposal needs

1. The layout and the names: the distribution and the command `kirimasim-regress`, the module `kirimasim_regress`, a `src` layout, the version `0.1.0.dev0`.
2. setuptools 84.2.1 as the build backend.
3. `openpyxl>=3.1.5,<3.2` at run time.
4. ruff 0.17.6 as the lint tool, with the rules E4, E7, E9 and F, for development only.
5. CI on GitHub: `ubuntu-24.04` and `macos-26`, Python 3.11 to 3.15, the actions pinned by commit, and every job running `tools/local_ci.py`.
6. The lines of the licence in every Python file.
7. The texts of `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md` and their Japanese versions, with the two choices above: issues only from outside, and code under the EUPL not read.

## Not confirmed

- Whether Claude Code reads the files that `CLAUDE.md` names with `@`, in this repository.
- Whether `actions/setup-python` v7.1.0 provides Python 3.15 on `macos-26`, and how long the jobs take. The first run of CI shows it.
- Python 3.15 is not installed on the machine that wrote this note, so the tests have not run on it.

## Checked during M0

- setuptools 84.2.1 accepts the expression `Apache-2.0 WITH LLVM-exception`. The wheel's metadata has `License-Expression: Apache-2.0 WITH LLVM-exception` and the file `LICENSE`.
- The present Python files pass the rules E4, E7, E9 and F of ruff 0.17.6.
- The present documents pass every check of `tools/check_docs.py`: 8 pairs, 26 figures, 502 links and 70 references. The only problems it found were the examples of references in this note, which are inline code and are not read as references.

## Sources checked

On 2026-12-01: PyPI for the versions, licences and dependencies of setuptools, flit-core, hatchling, ruff, pyflakes, flake8, openpyxl and et_xmlfile; endoflife.date for the releases of Python; the releases of `actions/checkout` (v7.0.1, `3d3c42e5`) and `actions/setup-python` (v7.1.0, `6d4fd22b`), both under the MIT licence; kirimasim at `6703a5b0` (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `docs/spec/AI_POLICY.md`, `tools/local_ci.py`, the runners of its workflows); this repository's settings on GitHub (Actions enabled, issues enabled); the handoff note at `3f0db9f`; git 2.55.0.
