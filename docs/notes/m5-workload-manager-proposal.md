# A free workload manager for M5

[日本語](m5-workload-manager-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [GitLab and cluster schedulers](local-gitlab-ci-proposal.md#gitlab-and-cluster-schedulers)

## Decision

On 2026-11-29 the maintainer selected Slurm for M5. The project will run regressions on Linux. macOS remains a target for development checks such as unit tests and lint. After M4, the maintainer will decide the installation version, backend design and acceptance criteria.

One GitLab CI job starts one regression. A developer can start the same command without GitLab. The regression tool decides which builds, tests and seeds to run. The local pool or cluster backend places the work. The tool keeps the verdicts, attempts and coverage. [Running](../PLAN.md#running)

## What the four candidates provide

The tables report documented capabilities as of 2026-11-29. “Free” means the software has no mandatory licence fee. Machines, operation and optional support can still cost money. The last column of the third table gives our assessment for a team familiar with LSF. No throughput benchmark was run.

### Cost, platforms and releases

| Manager | Licence and support | Linux, macOS and a one-machine test | Latest public release found |
| --- | --- | --- | --- |
| [Slurm](#slurm-refs) | GPL-2.0-or-later. Free. SchedMD offers paid support. | Linux is tested. The platform guide says macOS does not currently run Slurm. The controller and compute daemon can share one Linux node for tests. | 26.11.0, 2026-11-24 |
| [HTCondor](#condor-refs) | Apache-2.0. Free. Community help and paid support contracts are available. | The 26.0.1 LTS manual lists Linux and macOS 13 or later. All roles can share one machine. Unprivileged installation has weaker resource enforcement. | 26.1.0 feature release and 26.0.1 LTS, both 2026-11-12 |
| [OpenPBS](#pbs-refs) | AGPL-3.0-or-later. Free. PBS Professional is the commercial edition. A support contract for the community build itself is not confirmed. | Linux packages. The installation guide includes macOS with MacPorts and enabling the execution daemon on the server for a one-host test. Current macOS packages and support coverage are not confirmed. | v23.06.06, 2023-06-07. The default branch also records work in April 2026. That work is not a new release. |
| [Flux](#flux-refs) | flux-core and flux-sched both identify LGPL-3.0. Free. Project support is public. Paid support for these packages is not confirmed. | Linux. A single-user instance can schedule and execute on one machine. The FAQ directs Mac users to Docker. Native macOS support is not confirmed for the reviewed pair. | flux-core v0.91.0, 2026-11-03. flux-sched v0.57.0, 2026-11-05 |

NVIDIA announced its acquisition of SchedMD on 2025-12-15 and said it would continue open-source, vendor-neutral distribution. The 26.11.0 licence still grants GPL v2 or later. We found no change to that grant in the reviewed release. [NVIDIA announcement][nvidia] · [26.11.0 licence notice][slic]

### Arrays, concurrency and resources

| Manager | Submitting many jobs and limiting concurrency | CPU, memory and counted resources |
| --- | --- | --- |
| [Slurm](#slurm-refs) | One array, e.g. `--array=0-15%4`, runs at most four elements at once. Each array starts with the same resource request. | `--cpus-per-task`, `--mem`, `--licenses`. The administrator defines the token pool. Synchronizing it with a third-party licence server is a separate task. |
| [HTCondor](#condor-refs) | One submit file can queue many processes. With late materialization, `max_materialize` caps the jobs present, including idle jobs. A named concurrency limit can cap simultaneous executions across the pool. | `request_cpus`, `request_memory` and site-defined `concurrency_limits`, including a limited external resource. |
| [OpenPBS](#pbs-refs) | `qsub -J 1-16%4` caps running subjobs at four. | Request `ncpus` and `mem` in a selection chunk. A site-defined consumable at server level can count floating licences for the whole job. |
| [Flux](#flux-refs) | `flux submit --cc` and `flux bulksubmit` create individual jobs. A per-batch cap exactly like Slurm's `%N` is not confirmed. A subinstance can bound the resources available to the batch. | Cores per task are explicit. Fluxion matches a resource graph and the canonical jobspec describes memory. A working CLI recipe for reserving RAM and a shared licence counter on this version pair is not confirmed. |

### Job control and suitability

| Manager | Time limit, cancel and final status from the CLI | Many short jobs and transition from LSF |
| --- | --- | --- |
| [Slurm](#slurm-refs) | Submit with `sbatch --time`, monitor with `squeue`, cancel with `scancel`. With accounting enabled, `sacct` gives each element's state and exit code plus signal. | Arrays reduce submission calls. Scheduler and accounting throughput need tuning and measurement. A partition, resource request and job ID map closely to an LSF queue, `bsub` and job ID. |
| [HTCondor](#condor-refs) | `condor_submit`, `condor_q`, `condor_rm`, then `condor_history` for `ExitCode` or signal attributes. `allowed_execute_duration` puts an over-limit job on hold. Read the hold reason when there is no exit code. | Designed for high throughput. Its manual favors minutes or hours per job because dispatch overhead matters for seconds-long tests. Submit files, ClassAds and matchmaking take more adjustment for an LSF user. |
| [OpenPBS](#pbs-refs) | `qsub -l walltime=...`, `qstat`, `qdel`. With job history enabled, query the finished subjob with `qstat -xf` for `Exit_status`. | Batch queues, requests and array indices are familiar from LSF. Arrays fit repeated configurations. Dispatch cost for our shortest tests is not confirmed. |
| [Flux](#flux-refs) | `flux submit --time-limit`, `flux jobs`, `flux cancel`. Query the finished job's `returncode` and result with `flux jobs` while its record is retained. | The FAQ recommends bulk submission inside a subinstance for many fast jobs. Nested instances are an additional concept for an LSF user. |

## Recommendation and interface boundary

The selection used Slurm 26.11.0 as its review baseline. It covers array throttling, CPU and memory requests, shared tokens and per-element accounting through documented commands. Its queue model is close to LSF. Cluster acceptance will compare the local pool and Slurm on Linux. [Slurm platforms][sos] · [LSF shared resources][lsf]

HTCondor 26.0.1 LTS was the runner-up for its native macOS worker support. Its one-machine installation and independent-job model fit development. Its manual notes the scheduling overhead of very short jobs. [HTCondor installation][hos] · [Job duration guidance][hshort]

Use a scheduler-neutral request for the command arguments, working directory, resources and deadline. Submission returns an opaque handle. The backend polls, cancels and collects evidence through the manager's CLI. Launch programs with argument lists. Do not link libraries or import bindings. The Python tool gains no new package dependency. Design from official manuals and, during acceptance, command output. The clean-room rule excludes reading candidate source code. LSF is commercial. This repository will neither install nor test it. Users can implement an LSF backend privately against the same interface, as with the adapter boundary in principle 2. Use synthetic tokens for all tests. [Project principles](../PLAN.md#principles) · [IBM LSF batch jobs][lsfbatch]

## Mapping the local plan to Slurm

| Plan concept | Proposed Slurm behavior |
| --- | --- |
| CPU budget and builds | For one-core attempts use `--array=0-15%4` for 16 attempts at `-j 4`. For identical requests of C cores, request C per element and cap that array at `floor(N/C)`. Run resource groups in sequence in the first backend so the caps cannot add up beyond N. Reject C greater than N. Count builds against the same budget. Build once and release its dependent tests only on success. |
| Identity and storage | Before submission assign each item, test, seed and attempt its stable identity and write the array-index mapping. Store the Slurm array and element IDs alongside it. Workers need a common view of the plan root, builds and a writable results directory. Each attempt writes only to `runs/<test>/<seed>/attempt-<n>/`. The coordinator alone assembles `results.jsonl`, JUnit and coverage. Disable automatic requeue for this first backend so a restart cannot silently reuse an attempt. |
| Deadline and cancellation | Start the whole-job clock when the worker starts. Record queue delay separately. Keep `command_timeout` for individual child commands. The worker enforces the precise deadline, sends the graceful signal once and kills remaining descendants after the grace period. Slurm's minute-granularity `--time` is an outer limit rounded up with room for cleanup. On interrupt stop submitting, cancel pending elements and request shutdown of running elements. Retain the handle and reconcile terminal state and cgroup cleanup before releasing slots. A successful `scancel` request alone does not prove cleanup. |
| Deterministic results | Key records by plan identity and attempt, independent of job ID and finish order. Preserve original failures beside diagnostic reruns. Complete and reduce each M4 exploration round in a stable order before deriving the next seeds. Compare normalized verdicts, not timestamps or scheduler IDs. |
| Terminal evidence | For each array element, read the worker’s evidence together with its `sacct` state, exit code and signal. Use the existing verdict classes as shown below. |

### Proposed verdicts for a Slurm attempt

| What the coordinator observes | Verdict or next action |
| --- | --- |
| The allocation finished and the worker returned results. | Apply the plan’s pass rules to those results. A test can fail in a completed allocation. |
| The attempt reached its deadline. | Timeout. |
| The user interrupted the regression. | Not run, with reason `interrupted`. |
| The node failed, or someone cancelled the job outside the regression. | Error. Record `node_failure` or `external_cancel`, respectively. |
| There is no accounting record yet. | Retry for a bounded interval. If the record is still missing, record error with reason `accounting_unavailable`. |

If the node cannot be checked, flag cleanup as unverified and keep the regression incomplete.

For example, capture the handle with `sbatch --parsable`, poll active elements with `squeue`, then read `JobID,State,ExitCode` with `sacct --parsable2`. Slurm documents array handles, accounting fields, time resolution and cgroup process tracking. The worker shutdown protocol and classification above are design proposals. M5 must verify them with processes that start a new session. [Arrays][sarray] · [Submission][ssub] · [Accounting][sacct] · [Cancellation][scancel] · [Job states][sstate] · [Cgroups][scgroup]

## Acceptance after M4

1. Use a disposable Linux VM with the controller, one compute daemon, authentication, SlurmDBD and its database on the same host. Enable job accounting and cgroup process tracking. Mount the same job inputs and attempt directories for submit and execute. Record exact versions. A container is an alternative only if it provides the required cgroup delegation and service lifecycle. [Slurm administration][sadmin]
2. Run one small plan locally and on Slurm at `-j 1` and `-j N`. Use one-core requests in the parity plan. Include a shared build, a synthetic token, passing and failing seeds, a short deadline and a waveform rerun. Separately compare mixed one-core and multi-core requests at N large enough for both, and check that a request larger than N is rejected before submission. Shuffle completion order. For the M4 comparison, fix the master seed and round budget and allow enough time for both backends. Require matching verdicts and reasons for the same workload, the same M4 seed round and per-seed history, distinct attempt directories, and an observed peak within N CPU slots and the token count.
3. Cancel a queued job and interrupt a running job whose child starts a new session. Let another job reach its deadline. In a separate run keep the compute node offline past Slurm’s node timeout. Verify per-element exit and signal evidence, node-loss classification, no surviving descendants after recovery, and consistent partial results. Record infrastructure-only cases separately from the local parity test.
4. A standard GitHub-hosted Ubuntu VM has administrative access. A trusted local GitLab shell Runner can start or target a dedicated Linux test VM. Running this exact fixture on either service is not confirmed. First verify accounting, cgroup delegation and cleanup. Where these are unavailable, run CLI fixture tests in hosted CI and the real acceptance on the dedicated VM. Attach its results to the same commit. [GitHub runner environment][gh] · [GitLab shell executor][gl]

## Approvals and open questions

| Decision for the maintainer | Risk or evidence needed |
| --- | --- |
| Slurm is selected. After M4, review supported patches and record the server and client versions chosen for acceptance. | Accounting retention, output fields and state flags vary by version or site. Pin the reference version and retest parsing and missing records after an upgrade. |
| Approve the CLI-only backend, resource mapping, existing verdict classes and proposed reasons after M4. | Check shared paths, permissions, atomic publication and recovery when a worker or the coordinator disappears. Measure dispatch cost and the impact of grouping requests on utilization. |
| Run regressions on Linux and development checks on Linux and macOS. | Confirm the Linux VM or CI runner has sufficient resources and can verify descendant cleanup. |

## Proposed PLAN text after approval

The PLAN records the scheduler selection. The following draft gives the detailed M5 exit criteria for review after M4.

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M5 | Plan the first cluster backend after M4. Use an optional Slurm CLI backend for distributed builds and attempts, with the local pool as the reference. | On one Linux node the same plan agrees per seed with local runs at `-j 1` and `-j N`. Verify CPU and token limits, timeout and interrupt cleanup, node-loss reporting, and persistent separate attempts. |

## Sources checked

Checked on 2026-11-29. Release and licence links identify the baseline. Manuals labeled by series or published without a release number are identified below. The comparison uses documentation only.

<a id="slurm-refs"></a>

### Slurm 26.11.0

- [Release][srel], [licence notice][slic] and [FAQ and commercial support][sfaq]. The following online manuals cover the 26.11 series.
- [Platforms][sos], [one-node administration and accounting][sadmin], [arrays][sarray], [sbatch resource and time requests][ssub], [licence tokens][slicenses] and [throughput guide][sthrough].
- [Accounting fields][sacct], [scancel semantics][scancel], [states][sstate] and [process containment][scgroup]. [NVIDIA acquisition announcement, 2025-12-15][nvidia].

<a id="condor-refs"></a>

### HTCondor 26.0.1 LTS and 26.1.0

- [Project release list][hrel], [licence][hlic] and [support contracts][hpaid] (project pages without a version number). [26.0.1 platforms and single-machine install][hos].
- 26.0.1 manuals for [submit commands and limits][hjdl], [submit][hsubcli], [queue][hqcli], [remove][hrmcli] and [history][hhistory], [job attributes and signals][hattrs] and [short jobs][hshort].

<a id="pbs-refs"></a>

### OpenPBS v23.06.06

- [Release and Linux builds][prel], [default-branch activity through the check date][pactivity], [licence][plic], [community and commercial editions][pread] and [one-host and macOS installation notes][pinst].
- Tagged manuals for [qsub and arrays][psub], [finished jobs in qstat][pstat], [qdel][pdel], [job exit attributes][pattr] and [built-in and custom resources][pres].

<a id="flux-refs"></a>

### flux-core v0.91.0 and flux-sched v0.57.0

- [Release dates][frel], [flux-core licence at tag][fcore], [flux-sched licence at tag][fsched] and [cancel manual at tag][fcancel].
- Rolling manuals without a patch number cover [support][fsup], [Mac and fast jobs][ffaq], [single-user instances][fstart], [bulk submission and time limits][fsub], [job state and return code][fjobs], [Fluxion resources][fgraph] and [canonical jobspec RFC 14][frfc].

### LSF and CI environments

- IBM Support on [batch submission][lsfbatch] and IBM Cloud on [shared licences][lsf] (no patch version on these pages). [GitHub-hosted runner reference][gh] (unversioned) and [GitLab Runner 19.6.1 shell executor][gl].

[srel]: https://github.com/SchedMD/slurm/releases/tag/slurm-26-11-0-1
[slic]: https://github.com/SchedMD/slurm/blob/slurm-26-11-0-1/DISCLAIMER
[sfaq]: https://slurm.schedmd.com/faq.html
[sos]: https://slurm.schedmd.com/platforms.html
[sadmin]: https://slurm.schedmd.com/quickstart_admin.html
[sarray]: https://slurm.schedmd.com/job_array.html
[ssub]: https://slurm.schedmd.com/sbatch.html
[slicenses]: https://slurm.schedmd.com/licenses.html
[sthrough]: https://slurm.schedmd.com/high_throughput.html
[sacct]: https://slurm.schedmd.com/sacct.html
[scancel]: https://slurm.schedmd.com/scancel.html
[sstate]: https://slurm.schedmd.com/job_state_codes.html
[scgroup]: https://slurm.schedmd.com/cgroups.html
[nvidia]: https://blogs.nvidia.com/blog/nvidia-acquires-schedmd/
[hrel]: https://htcondor.org/
[hlic]: https://htcondor.org/license.html
[hpaid]: https://htcondor.org/htcondor-support/
[hos]: https://htcondor.readthedocs.io/en/26.0/getting-htcondor/
[hjdl]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/htcondor-jdl.rst
[hsubcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_submit.rst
[hqcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_q.rst
[hrmcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_rm.rst
[hhistory]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_history.rst
[hattrs]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/classad-attributes/job-classad-attributes.rst
[hshort]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/users-manual/running-a-job-steps.rst
[prel]: https://github.com/openpbs/openpbs/releases/tag/v23.06.06
[pactivity]: https://api.github.com/repos/openpbs/openpbs/commits?per_page=1&until=2026-11-29T00:00:00Z
[plic]: https://github.com/openpbs/openpbs/blob/v23.06.06/LICENSE
[pread]: https://github.com/openpbs/openpbs/blob/v23.06.06/README.md
[pinst]: https://github.com/openpbs/openpbs/blob/v23.06.06/INSTALL
[psub]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qsub.1B
[pstat]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qstat.1B
[pdel]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qdel.1B
[pattr]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/pbs_job_attributes.7B
[pres]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/pbs_resources.7B
[frel]: https://flux-framework.org/releases/
[fcore]: https://github.com/flux-framework/flux-core/blob/v0.91.0/README.md
[fsched]: https://github.com/flux-framework/flux-sched/blob/v0.57.0/README.md
[fsup]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/guide/support.html
[ffaq]: https://flux-framework.readthedocs.io/en/latest/faqs.html
[fstart]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/guide/start.html
[fsub]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-bulksubmit.html
[fjobs]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-jobs.html
[fcancel]: https://github.com/flux-framework/flux-core/blob/v0.91.0/doc/man1/flux-cancel.rst
[fgraph]: https://flux-framework.readthedocs.io/en/latest/guides/learning_guide.html
[frfc]: https://flux-framework.readthedocs.io/projects/flux-rfc/en/latest/spec_14.html
[lsfbatch]: https://www.ibm.com/support/pages/node/7286338
[lsf]: https://cloud.ibm.com/docs/hpc-ibm-spectrumlsf?topic=hpc-ibm-spectrumlsf-license-scheduler-overview
[gh]: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
[gl]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/shell.md
