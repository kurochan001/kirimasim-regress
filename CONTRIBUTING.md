# Contributing to kirimasim-regress

[日本語](CONTRIBUTING.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

These rules were approved on 2026-12-01 with the [M0 proposal](docs/notes/m0-proposal.md). AI assistants follow [AGENTS.md](AGENTS.md) as well.

## What we accept for now

kirimasim-regress 0.1.0 is the first release. Its design plan is [docs/PLAN.md](docs/PLAN.md), and the milestones M0 to M8 are implemented. For now it accepts issues: bug reports, questions about the plan, and proposals to change it. Pull requests are not accepted; collaborators push to `main`.

In an issue, do not paste the text, figures or example code of IEEE 1800 or IEEE 1800.2, code written by others, the output of a commercial simulator, or confidential information of an employer. Cite clause numbers, describe things in your own words, and write your own small examples.

## Who decides

The maintainer decides what the plan lists in "Approvals this plan needs": the plan itself, the licence, these rules, each new dependency, the formats of files, the classes of the kirimasim adapter and the names of the commands. Work on any of them starts with a proposal.

## Proposals

- Each milestone, or each part of one, starts with a note `docs/notes/<name>-proposal.md` and its Japanese version.
- A proposal gives the choices, a recommended one, what is not confirmed, and what it changes in the plan.
- The implementation follows the approval, in later commits. A change to something approved is proposed in the same way.

## Documents

- Every document is written in English, with a Japanese version beside it: `X.md` and `X.ja.md`, changed in the same commit. The English text is the main version. Each figure is `X.svg`, with `X.ja.svg`.
- Sentences are short and plain. Bold is not used.
- What was not checked is written as "not confirmed" (未確認), with a way to check it. Versions are those that were looked up. A report says what was run and what was not.
- Before writing about kirimasim or lsi-verification-handbook, fetch it, read the file again, and name the commit.
- Public text names no private path, host or machine, no person other than by a GitHub account, and nothing about a workplace.

## Code

- Python 3.12 or later. The standard library, the dependency that the maintainer approved for run time (openpyxl), and the tools of development in `requirements-dev.txt`. A new dependency waits for the maintainer.
- Each Python file starts with the two lines of the licence (`# Copyright (c) 2026 The kirimasim-regress Authors` and `# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception`).
- Commands are started as lists of arguments, never through a shell (principle 7 of the plan).
- Tests use `unittest`. The checks before a push accept no skipped test.

## Clean room

- Do not read source code under the GPL, the LGPL or the EUPL, in any version: Icarus Verilog, Verilator and Surfer among others. Run those tools and read their documentation. lsi-verification-handbook keeps such code under `examples/local-vci-soclib/upstream`; do not read it.
- Ideas may come from papers, official documentation, the discussion in issues, and notes written by people that contain no code. The note that uses an idea names where it came from.
- Do not copy the text, figures or example code of IEEE 1800 or IEEE 1800.2. Give clause numbers and your own words.
- Commercial simulators: never run one for this project, never commit or post its output, and write no adapter for one in this repository (principle 2 of the plan).

## Commits

- One purpose in a commit. Messages are in English, with a first line of at most 72 characters.
- A commit made with an AI tool carries the trailer `Assisted-by: <tool>:<model id>`. It carries no `Co-Authored-By` for the tool, and no `Signed-off-by`: the project does not use the DCO.
- A commit whose content a person explicitly approved may carry `Approved-by: <name> <noreply address>`, and one that a person read before the push `Reviewed-by:` in the same way. Neither is ever inferred.

## Before a push

- `main` takes direct pushes, and CI checks each pushed commit.
- Set up once: `python3 -m venv .venv`, then `.venv/bin/python -m pip install -e . -r requirements-dev.txt`.
- Before each push, run `.venv/bin/python tools/local_ci.py`. It runs the checks of CI and prints a summary. Push only when it passes.

## AI assistance and verification evidence

Follow the [AI policy](AI_POLICY.md). Record AI assistance with `Assisted-by: <tool>:<model and version>`. Do not credit AI as a co-author. Separate changes to existing test expectations from implementation.

### Use of commercial simulators and other commercial EDA tools

Commercial software licenses may restrict reverse engineering, use of a product to develop competing products, and publication of comparisons and evaluation results.

To avoid license violations, keep development independent and make verification reproducible, this project prohibits the following activities regardless of the license terms of any individual product.

- Running commercial simulators or other commercial electronic design automation (EDA) tools for the purpose of development, investigation, comparison, or verification within this project
- Comparing behavior, performance or results with those of these products
- Reverse engineering these products or investigating how they work internally
- Asking a third party to perform any of the above activities
- Using or posting output or diagnostics from these products

This prohibition also covers third-party results, anonymized excerpts and summaries. Sharing this material through file attachments or external links is also prohibited.

Base implementation and verification on published standards and specifications, minimal examples you create to reproduce the behavior, analytical solutions, independent reference models and [open-source tools approved by the project](docs/OPEN_SOURCE_TOOLS.md).

When reporting a problem, cite the relevant clause or specification section and provide your own minimal example.
