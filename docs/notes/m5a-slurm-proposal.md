# M5a proposal for the Slurm command boundary

[日本語](m5a-slurm-proposal.ja.md)

The maintainer selected Slurm for M5. This step verifies the command interface and implements its transport. Integrating the regression job pool, recovery and the full acceptance workload follows in M5b. [Scheduler decision](m5-workload-manager-proposal.md)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `27149d8`.

## Choices

- Use Slurm 26.11.0 for the first test, with a separate installation from SchedMD. That matches the version reviewed in the selection.
- Use the Ubuntu 24.04 LTS packages for the first acceptance VM. Ubuntu provides Slurm 23.11.4 for arm64 as part of that release. Use the repository's documented Slurm commands and check the output on the installed build. This is the recommendation. [Ubuntu packages](https://packages.ubuntu.com/noble/slurm-wlm) · [SchedMD release](https://github.com/SchedMD/slurm/releases/tag/slurm-26-11-0-1)

## Recommended environment

- Create a dedicated Linux VM on the Mac with the controller, compute daemon, Munge and SlurmDBD on one node. Keep the files and accounting database inside that VM. Use a cgroup v2 configuration with Slurm process tracking. Run the acceptance workload as a regular account. Reserve one synthetic licence token and prepare at least four CPU slots.
- Record the installed server and client releases, command output and configuration needed to reproduce the test. The GitLab VM keeps serving CI while this test runs.

## Recommended interface

- Submit homogeneous one-node, one-task arrays through `sbatch --parsable`, with CPU request, array cap, optional partition, memory and synthetic licence request, output paths, and an outer time limit. Disable requeue. Grouping work and assigning test identities remain the regression coordinator's job.
- Read element states through `squeue` and `sacct`. Parse selected text fields and keep the element ID, state, exit code and signal. Ignore accounting rows for job steps. Represent missing accounting as pending evidence for the caller to reconcile. Cancel exact submitted array handles through `scancel`. Start commands with argument lists and use a bounded timeout for each scheduler CLI call.
- Check real command output for successful, nonzero and cancelled elements. Exercise resource requests and allow for delayed accounting. Preserve a test with fixture commands for portable CI. M5a changes no default backend. [Submission](https://slurm.schedmd.com/sbatch.html) · [Arrays](https://slurm.schedmd.com/job_array.html) · [Accounting](https://slurm.schedmd.com/sacct.html) · [Cancellation](https://slurm.schedmd.com/scancel.html)

## Not confirmed

- Multi-node shared storage, the 26.11 series, and account or partition policies of an operational cluster. Test the exact configuration when it is available.
- Full regression verdict parity, cancellation of descendants and node-loss recovery. Those belong to the M5b acceptance workload, after the command interface and reference environment are ready.
