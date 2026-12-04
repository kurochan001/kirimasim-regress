# M5b proposal for running regressions on Slurm

[日本語](m5b-slurm-backend-proposal.ja.md)

M5a verified the transport on the reference Linux VM. This step connects it to the regression scheduler. [M5a acceptance](m5a-slurm-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `c19c046`.

## Choices

- Put the whole regression on a single Slurm node and run its local pool there. Tests in one regression would be limited to that node.
- Use the existing regression as the coordinator and put individual jobs in Slurm arrays. Retain the local backend for the same plan and acceptance comparison. This is the recommendation.

## Recommended interface

- Select `run --backend slurm` on a Linux submission host. A configuration can set `run.backend = "slurm"`, with `local` as the default. The optional `[slurm]` settings are `partition`, `memory_mib`, `licenses`, `job_timeout` and `queue_timeout`. The default compute limit for a job without a plan timeout, and the default queue limit, are one hour each. Slurm client commands and the worker's Python environment must be available to the correct hosts. The submitter and workers see the same plan root, tools and writable result directory.
- Submit consecutive jobs that have the same CPU request in batches of up to 64. Run one array at a time. Cap its simultaneous elements at `floor(jobs / cpus)`. Keep build dependencies, fixed seeds, exploration rounds and waveform attempts in the coordinator. Keep stable Slurm IDs and per-element accounting alongside the plan identity.
- Workers start the simulator through an argument list, check settings hashes at execution, and use the local process cleanup rules for exact timeout, log limit and requested graceful stop. The Slurm limit is an outer deadline with room for cleanup. The coordinator applies existing pass rules to the worker's outcome and is the only process that writes the main results, JUnit and coverage files.
- On SIGINT or SIGTERM, put a cancellation marker in the shared batch and stop submitting. Cancel pending elements and give running workers time to stop. Account for the exact array after any final scheduler cancellation. An outer deadline is a timeout. Record external cancellation, node failure, missing accounting or worker evidence as infrastructure errors. Treat node loss and unverifiable cleanup as incomplete. Keep a submission's unique name and any confirmed IDs for diagnosis. A timed-out submission is not retried automatically.
- Write batch-to-element mappings and the worker outcomes inside the regression directory. The output directory rule still requires a new path for any replay.

## Acceptance

- On Slurm 23.11.4, compare a local and a Slurm regression with one shared build, passing and failing seeds, a timeout and separate diagnostic attempts. Compare a bounded exploration round and its saved coverage at different parallel settings.
- Observe CPU and synthetic token limits. Interrupt queued and running work, including a child in a new session. Observe scheduler node-failure evidence in the disposable VM, and verify the report and process state before the next run.

## Not confirmed

- Abrupt coordinator death and deployment on the operational cluster. Keep the array names and IDs available for cleanup. The two-node acceptance used isolated Linux guests on the same Mac.

## Acceptance record

On 2026-12-04, one Ubuntu 24.04.5 arm64 node with Slurm 23.11.4 ran the same fixture with the local and Slurm backends. Eight result records agreed on test, seed, attempt, verdict, reason and exit code. The fixture built once with Icarus Verilog, recorded a failed seed and a two-second timeout, and retained both passing diagnostics as separate attempts. Both runs generated Excel reports.

Local `-j 2` and Slurm `-j 4` chose the same four exploring seeds in two rounds and stopped at the same reached goal. Slurm allocated one and two CPUs as requested. At `-j 3`, two consecutive two-CPU jobs did not overlap. A separate run held the only synthetic licence token and let three queued elements reach a one-second queue timeout. All three recorded the queue error without starting a worker.

SIGINT cancelled two pending elements and stopped a running simulator stub and its descendant in a separate session. The child recorded SIGINT and was no longer running. The regression returned 130, preserved all three outcomes and verified cleanup. Cancellation from outside the regression produced an error with the scheduler state `CANCELLED`. Marking the dedicated compute node `DOWN` during a separate run produced `NODE_FAIL`, an incomplete regression and a readable report. The node returned to idle through its configured recovery policy and the fixture descendant disappeared.

### Two-node shared storage

Two Ubuntu 24.04 arm64 guests used Slurm 23.11.4 on an isolated Lima network. The controller node had four CPUs, the peer two. The submitter and workers used identical paths for the NFSv4.2 export. A native Icarus Verilog 12.0 run built once on the peer, then executed the shared result on both nodes. The local and Slurm runs at `-j 6` agreed on eight records, including the original failing seed and its passing diagnostic. Accounting recorded one CPU for the build and two for each of the seven test attempts. Both reports and diagnostic VCDs were available. [Lima guest networking](https://lima-vm.io/docs/config/network/user-v2/)

In a separate run, the peer VM stopped during one running array element. `sacct` reported `NODE_FAIL` for that element, the two controller elements passed, and the report regenerated with the regression marked incomplete. When the peer restarted and remounted NFS, a fresh job ran on it and completed. The peer was stopped after the check and the controller returned to its original single-node configuration.
