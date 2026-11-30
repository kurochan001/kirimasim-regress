# Proposal for M1e: accepting M1 on the corpus

[日本語](m1e-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [Acceptance corpus](../PLAN.md#acceptance-corpus)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved every recommendation of this note, the items of "Approvals this proposal needs" among them. It fixes how M1 is accepted on lsi-verification-method, and decides how the tool runs kirimasim for the corpus.

## Purpose

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M1e · Acceptance | Compare the corpus results with its reference runner. Run the corpus from a workbook as well, which `make_plan.py` writes in the generic layout. Run kirimasim's own suites as the first real user. After acceptance, run the additional check with the corpus's UVM examples. | Meet the job-by-job and cleanup criteria in [Acceptance corpus](../PLAN.md#acceptance-corpus). Compare each job with the reference runner at matching revisions and limits, and record the versions, the machine's system, the limits and the commands in a note. |

## The runs

| Run | The tool | The reference | Limits |
| --- | --- | --- | --- |
| Icarus Verilog | `run` on the plan of `make_plan.py`, as JSON and as a workbook, at `-j 1` and `-j 8` | `tools/run_regression.py` on the same machine, with the same Icarus Verilog and the same limits | Those of `run_regression.py` by default: 10800 s for a job, the runners' own for a command |
| kirimasim | `run` on the same plan, with the corpus's commands for kirimasim first in `PATH` | The "Kirimasim latest" run of the corpus at the same kirimasim commit | Those of that run: 900 s for a job, 70 s for a command, 900 s for a child |

- The corpus's commit is `2a9aa2f`, which is still its main.
- The machine is the one that writes the note; the note names its system, its CPUs and the versions.
- After each run the tool's mark finds no process of the run left; that is the cleanup criterion.

## kirimasim through the corpus's commands

The plan leaves to M1 whether the tool uses the corpus's commands for kirimasim as they are, or its kirimasim adapter writes its own ("Tests that are runner scripts"). M1e uses them as they are.

- The corpus's `tools/run_kirimasim_examples.py` writes `iverilog` and `vvp` that run kirimasim: the first lowers the sources and saves the SIR, the second runs it. They read their settings from the file that `KIRIMASIM_ADAPTER_CONFIG` names.
- `tools/kirimasim_shims.py` of this repository writes the same commands and file, by calling that script's own functions, into a directory that the configuration names. The plan then gives `path = ["{kirimasim_shims}"]` and `env = { KIRIMASIM_ADAPTER_CONFIG = "{kirimasim_adapter}" }` in its defaults.
- So the runners and the commands are those of the reference, and the results compare job by job. The reference run also checks each start of the simulator, which the tool does not; a difference from that is listed with its cause.
- The kirimasim adapter of M1c is for plans that name a build. The corpus's runners do not.

## Which kirimasim

The plan asks for the latest main of kirimasim at the time of acceptance, compared with a run of the corpus at the same commit. On 2026-12-01 the newest run of "Kirimasim latest" is at `4f29ce63` (run 46333723447, 2026-11-30), and a build of `4f29ce63` is on this machine. Main has moved to `6703a5b0`, which has no run of the corpus and was not built here. M1e therefore compares at `4f29ce63`, and the note says so. The maintainer can ask for the comparison again at a newer commit once the corpus has a run there.

## What is not part of M1e here

- kirimasim's own suites as the first real user need their runners and their limits; they are proposed when the maintainer chooses which suites.
- The additional check with UVM needs Verilator 5.052; this machine has 5.054. It waits.

## The record

`docs/notes/m1e-acceptance.md` and its Japanese version give, for each run: the date, the machine's system and CPUs, the versions of Python, the tool, Icarus Verilog and kirimasim, the commits, the limits, the commands, the numbers of jobs by class, and every job whose class differs from the reference, with its cause.

## Approvals this proposal needs

1. The runs above, with their references and limits.
2. kirimasim through the corpus's commands as they are, and `tools/kirimasim_shims.py`.
3. The comparison at `4f29ce63`, the commit of the newest reference run.
4. kirimasim's own suites and the UVM check left for later.

## Not confirmed

- The time that the kirimasim run takes on this machine with a build of kirimasim made for profiling.
- Whether the corpus's commands for kirimasim behave the same when the tool, not `run_regression.py`, starts the runners.

## Sources checked

On 2026-12-01: the plan's "Acceptance corpus"; the corpus's `tools/run_kirimasim_examples.py` and `tools/run_regression.py` at `2a9aa2f`; the summary of run 46333723447 (166 jobs, kirimasim `4f29ce63`).
