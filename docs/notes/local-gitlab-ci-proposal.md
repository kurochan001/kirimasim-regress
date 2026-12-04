# Proposal for local regression CI with GitLab and GitLab Runner

[日本語](local-gitlab-ci-proposal.ja.md) · [Design plan](../PLAN.md)

The English text is the original. On 2026-11-29 the maintainer approved option A (L1 and L2 after M1e and before M2) and two developer remotes with GitHub as the source of record. On 2026-11-30 the maintainer also approved the division of scheduler responsibilities below. [Adopted exit criteria](../PLAN.md#milestones)

## Purpose

Run the P10 regression workload on local cores with `run -j N`. In the reference smoke job, 139 examples expanded to 166 configurations. With the build included, it took 39 min 19 s on the corpus at `2a9aa2f` and kirimasim at `6b45c57`. One configuration failed. M1e and later work will repeat runs of this size. GitLab Runner would start a CI job and kirimasim-regress would schedule the tests inside it. Local capacity would let the operator set CI timeouts around the measured run, independently of hosted CI limits. [Acceptance corpus](../PLAN.md#acceptance-corpus) · [Reference job][smoke]

GitHub would remain the public source of record. A local GitLab server would retain `results.jsonl`, JUnit and logs from M1, then `report.xlsx` from M2. M4 could compare saved runs of identified commits and seeds. [Planned outputs](../PLAN.md#outputs-of-a-regression)

## GitLab and cluster schedulers

GitLab CI decides when to start a regression and which pipeline to run, for example on a push or a schedule. It publishes the test report and artifacts. The shell Runner accepts eligible jobs up to its configured concurrency limits. Those limits do not track free cores, memory or licence tokens across machines. A cluster scheduler such as Slurm or LSF queues resource requests, applies priorities and fair-share policy, and chooses compute nodes. [Pipeline triggers][pipelines] · [Runner concurrency][concurrency] · [Slurm scheduling][schedule]

We propose one GitLab job per regression. It starts `kirimasim-regress run` once. On one machine the tool schedules tests within the CPU budget set by `-j N`. On a cluster its M5 backend submits that work to the scheduler. In both cases the tool assigns attempt numbers, judges each run, merges coverage and writes the result files. [Running](../PLAN.md#running)

![The CI flow. One GitLab job starts the regression. Tests use the local pool or the Slurm backend. The tool judges both paths and GitLab publishes the results.](../images/ci-scheduling.svg)

Jacamar CI v0.32.0 offers a GitLab custom executor that can submit a CI job to Slurm. Its licence is Apache-2.0 OR MIT. It could place an entire regression on a batch system. We propose leaving cluster submission to the M5 backend so the same command also works outside CI. Making one CI job per test or seed would split retries, verdicts and coverage across GitLab and the tool. [Jacamar executors][jac-exec] · [Release][jac-rel] · [Licence][jac-license]

## Where to add the stage

| Option | Benefit | Cost or limitation |
| --- | --- | --- |
| A · After M1e, before M2 (recommended) | M1 already provides the run command, JUnit and a job-by-job reference. We can repeat acceptance locally and keep its evidence immediately. | Adds setup and operator time before the Excel report work. |
| B · Alongside M0 CI | Finds host and CI differences early with short tests. | The regression command and JUnit output are still to come. Maintaining two CI services would add work to M0 before the long workload exists. |
| C · At M3 or later | Coverage runs give a measured workload for sizing the hosts. | M1e and M2 would repeat long runs without this local CI history. |

The maintainer chose option A and the name L, with parts L1 and L2. This keeps the existing numbers for M2–M6.

## Keeping the same commit on both services

| Method | Source of record and cost | Operational trade-off |
| --- | --- | --- |
| Push from the development machine to two remotes (recommended) | GitHub remains canonical. Ordinary Git pushes work with Free and require no mirroring service. | Push the accepted commit to GitHub first, then push that same SHA to the local GitLab branch. Two pushes can succeed or fail independently. [Git remotes][git] |
| GitLab pulls from GitHub | GitHub remains canonical. The pull guide lists Premium and Ultimate. Self-Managed EE Free also offers repository mirroring through the opt-in Registration Features Program, which sends usage data through Service Ping. | Scheduled pulls introduce lag. CI on mirror updates must be enabled and tested. Confirm the opt-in workflow on the chosen installation before relying on it. [Pull mirror][pull] · [Registration features][regfeatures] |
| GitLab pushes to GitHub | Push mirroring is in Free. GitLab becomes the upstream where changes are accepted. | GitLab needs write access to GitHub. Independent writes to GitHub can cause the branches to diverge. This would change the project's source of record. [Push mirror][push] |

Keep two named remotes so the operator can retry only the missing push. After GitHub accepts an update, compare the two remote `main` SHAs and the GitLab pipeline SHA. If GitLab is unavailable, record the outstanding SHA and retry when it returns. If the histories diverge, inspect them before updating GitLab. A multi-URL Git remote is also possible, but it cannot make the two updates atomic.

## Cost, editions and Free features

Self-Managed Free has no subscription fee. The operator pays for the machines, electricity, storage and maintenance. GitLab recommends EE even for a new Free installation. EE runs Free features without a paid subscription and can activate paid features later. CE offers the open-source edition and requires conversion to EE for paid features. The GitLab licence identifies the MIT Expat core and separate EE terms. GitLab Runner is MIT-licensed. Both products are development infrastructure for this project. [Edition guide][ee] · [GitLab licence][license] · [Runner licence][runnerlicense]

The versions reviewed are GitLab EE 19.6.2 and GitLab Runner 19.6.1. On Self-Managed Free, L2 can publish JUnit unit test reports and downloadable job artifacts. The separately named Test Cases feature for managing test scenarios requires Ultimate. Publishing JUnit displays test results. The CI script must return the regression command's exit status so that a regression failure fails the job. [JUnit reports][test] · [Job artifacts][art] · [Test Cases][cases]

## Machines and installation

| Decision | Recommendation | Alternative and trade-off |
| --- | --- | --- |
| GitLab server | Use the EE Linux package on a supported Linux host or VM. One package bundles the services and uses the OS package manager for upgrades. | The official Docker image makes the version explicit and the container replaceable. The operator also manages the container runtime, ports and persistent volumes for data, configuration and logs. [Linux package][pkg] · [Docker installation][docker] |
| Regression executor | Start with a project-specific shell executor on a dedicated worker for trusted commits. It can invoke the host installations of kirimasim, Icarus Verilog and Verilator for regression runs on Linux. GitLab lists shell in maintenance mode with limited isolation. | The Docker executor gives each job a reproducible container. The team must build and update images with the simulators. A Linux container on a Mac exercises Linux userspace. Revisit Docker for Linux if tools move into images. [Shell][shell] · [Docker executor][execdocker] |
| Worker OS | Run GitLab on Linux. GitLab Runner supports Linux and macOS. Give each native worker its OS tag. | A macOS Runner uses a user LaunchAgent. It starts on login and stops on logout. Account for this when scheduling unattended L1 checks. [Linux Runner][linux] · [macOS Runner][mac] |

GitLab 19.6.2 gives an 8 vCPU, 16 GB RAM baseline for a single server and mentions 8 GB in constrained environments. For disk, add 40 GB for the application node, 5–12 GB for PostgreSQL and at least the total size of the repositories for Gitaly. Budget additional SSD space for artifacts, Runner builds and backups. The separate low-memory guide gives examples for up to five developers with repositories no larger than 100 MB. It describes a single Puma process and lower Sidekiq concurrency. Those examples do not size a concurrent simulation workload. [Installation requirements][req] · [Low-memory settings][mem]

Prefer separate server and worker machines when available. A shared machine saves hardware but competes for CPU, RAM and disk I/O during builds and artifact uploads. Start with one concurrent CI regression. Measure peak memory, elapsed time and artifact size at `-j 1`, then raise N while reserving capacity for GitLab and the OS. Separate workers still need a per-host budget when CI jobs overlap. Set the CI job timeout and Runner maximum above the measured regression duration, with room for cleanup and artifact upload. Each simulation keeps the time limits set by its verification plan. [Runner timeouts][timeout]

## Operation and public repository policy

- Backups. Schedule application backups that include the database, repositories and locally stored artifacts. Back up configuration and secrets separately, along with the Runner configuration. Back up any external object storage separately. Keep a protected copy off the server. Rehearse restoring to the same GitLab version and edition, then download a saved regression. [Backup scope][backup] · [Restore requirements][restore]
- Updates. Review security patches, back up first and schedule downtime. Follow required upgrade stops and wait for background migrations. Upgrade the Runner on a compatible release line, record both patch versions, then repeat L1 and one L2 smoke check. Regular updates, restore drills and disk usage checks need an operator. [Upgrade path][upgrade]
- Public content. Keep private paths, machine names, hostnames, IP addresses and people's names out of this note and any future `.gitlab-ci.yml`. Use generic tags such as `linux` and `macos`. The local CI for this repository runs only open-source simulators. Principle 2 also excludes commercial simulator output from the repository. [Project principles](../PLAN.md#principles)
- Credentials and access. Keep secret values out of Git, job logs and artifacts. Put job secrets in masked, protected GitLab CI/CD variables. Use the current runner authentication token workflow. Keep that credential in protected Runner configuration and restrict any provisioning variable to administrators. Run only reviewed commits on protected refs with the local shell Runner. Keep fork and other untrusted jobs off it, and check logs and artifacts before wider sharing. [Runner authentication][reg] · [CI/CD variables][vars] · [Shell executor][shell]

## Text to add to PLAN after approval

Approved on 2026-11-30. One GitLab job starts one regression. The tool assigns tests and seeds through its local pool or its M5 backend and owns the attempt records, verdicts and results.

### Milestones

The plan now includes these two approved stages after M1e and before M2. Both await implementation. [Milestones](../PLAN.md#milestones)

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| L1 · Local CI | Install GitLab EE Free on Linux. Register project runners for Linux and macOS. Run M0's `unittest` and lint using the same commands and supported Python versions as GitHub CI. | For one published commit, the SHA and the M0 check results match on GitHub and GitLab for each OS. On GitLab, a controlled failing check makes the job fail, and the corrected commit passes. Record tool versions. |
| L2 · Local acceptance | Run the M1e corpus on the Linux Runner with Icarus Verilog and kirimasim. Publish `junit.xml` via `artifacts:reports:junit` and the full result directory via `artifacts:paths` with `when: always`. Run the M1b JUnit check in a GitLab job as well. | At matching revisions, seeds and limits, compare all 166 configurations with the reference runner. Verdicts agree at `-j 1` and `-j N`, and a timed-out run leaves no child processes. GitLab displays the same case counts and failures as the saved JUnit file. For the M1b JUnit check, it displays the three attempts and keeps the original failure beside the passing rerun. For a completed failing job the exit status remains nonzero and the downloaded results include `results.jsonl`, logs and the first error. Retrieve an older run by SHA and pipeline ID. |

### Approvals this plan needs

The maintainer approved the following four requests on 2026-11-29. [Approval record](../PLAN.md#approvals-this-plan-needs)

1. Approve option A, the stage name and the L1/L2 exit criteria.
2. Approve `.gitlab-ci.yml` for the shared M0 commands and the local M1e acceptance job. GitHub retains its existing role.
3. Approve GitLab EE Free and GitLab Runner as development-only dependencies. The review baseline is 19.6.2 and 19.6.1 respectively. Verify supported patches and record the exact pair before installation.
4. Approve developer pushes to both remotes, GitHub first, and the SHA comparison and retry policy.

### Risks and open questions

- Conflicting CI results. Use GitHub as the public merge or release check and GitLab as evidence for local acceptance. If the same SHA disagrees, compare OS, tools, seeds and limits and rerun. Leave L2 acceptance open until the difference is explained. The maintainer decides this policy.
- Offline Runner. A pending or interrupted job provides no pass evidence. Record the missed SHA and rerun it on the matching OS when the worker returns. Keep the interrupted attempt identifiable.
- Version drift. Record server, Runner and simulator versions with acceptance evidence. Decide who applies patches and how often the team repeats the smoke run and restore drill.
- History and capacity. On 2026-12-02 the maintainer approved 30 days for CI artifacts, 10 GiB for the acceptance archive and a weekly backup outside the VM. Measure disk growth during L2. Identify each retained run by commit and pipeline ID. Copy runs needed for M4 into backed-up local storage before CI artifacts expire. Keep `report.xlsx` once M2 produces it. [Artifact retention][art]
- Local measurements. Host capacity, safe N, timeouts, restore duration, the opt-in pull mirror and the end-to-end JUnit view on the intended installation are not confirmed. L1 and L2 provide the measurements for the chosen setup.

## Running L2

- The protected project variable `KIRIMASIM_REGRESS_L2_INPUTS` names a directory on the Linux Runner. It holds `corpus/` at `2a9aa2f`, `icarus/bin/` from `ca6b8d376`, the `kirimasim` binary from `4f29ce63`, and `icarus-reference.json` and `kirimasim-reference.json`. The first JSON file is the summary of the reference runner on the same Linux machine. The second is the campaign summary of run 46333723447. [M1e acceptance record](m1e-acceptance.md)
- Run a pipeline on the default branch with `L2_SIMULATOR` set to `icarus` or `kirimasim` and `L2_JOBS` set to the CPU budget. Use `1` and the chosen parallel budget in separate pipelines. Each publishes its JUnit file and the full result directory, including `comparison.json`. The job keeps the regression's exit status. A mismatch makes an otherwise passing job fail.
- In a regular pipeline on the default branch, start `l2-junit` to check the three M1b attempts and timeout cleanup. The JUnit report uses the parallel run. The downloadable archive holds the serial and parallel results.

## Backup restore rehearsal

On 2026-12-04 the on-demand backup `20261204T014449Z` was restored into a fresh Ubuntu 24.04 arm64 Lima VM. Its GitLab EE 19.6.2 package hash matched the source VM. The restore instance used the backed-up GitLab secrets with its own loopback endpoint and guest firewall. The application, database and decryption checks completed, and the artifact integrity check reported zero failures across 308 records. [GitLab restore procedure][restore]

The restored `main` was `9aebdf3`, the revision at the backup. Pipeline 6 job 39 returned the saved 128,256,977-byte regression archive through the GitLab API. Its SHA-256 matched the independently retained archive. ZIP integrity, `junit.xml` and `results.jsonl` were checked. The short-lived restore token was revoked after retrieval.

## Sources checked

Checked on 2026-11-29. GitLab feature and administration links below use the 19.6.2 EE tag. Runner links use 19.6.1. The low-memory guide uses the matching Linux package tag. The public edition and pricing pages have no release number.

- [Edition guide][ee] · [Pricing][price] · [GitLab licence][license] · [Runner licence][runnerlicense]
- [GitLab 19.6 patch releases][release] · [Runner 19.6.1 changelog][rrelease]
- [Git remote manual][git] · [Pull mirroring][pull] · [Push mirroring][push] · [Registration features and Service Ping][regfeatures] · [GitHub integration and pull mirroring][githubci]
- [JUnit reports][test] · [Job artifacts and expiry][art] · [Test Cases tier][cases]
- [Single-node requirements][req] · [Low-memory settings (19.6.2+ee.0)][mem] · [Linux package][pkg] · [Docker installation][docker]
- [Runner on Linux][linux] · [Runner on macOS][mac] · [Shell executor][shell] · [Docker executor][execdocker]
- [Runner authentication][reg] · [CI/CD variables][vars] · [Runner timeouts][timeout]
- [Backup scope][backup] · [Restore requirements][restore] · [Required upgrade stops][upgrade]
- [kirimasim P10 at 8310cb83][p10] · [Corpus selection at 2a9aa2f][corpus] · [Reference smoke job with kirimasim 6b45c57][smoke]

- GitLab EE 19.6.2 [pipelines][pipelines] and Runner 19.6.1 [concurrency settings][concurrency]. Jacamar CI [v0.32.0 release][jac-rel], [licence at that tag][jac-license] and [executor guide][jac-exec] (unversioned). Slurm [26.11 scheduling overview][schedule].

[ee]: https://about.gitlab.com/gitlab-community-edition/
[price]: https://about.gitlab.com/pricing/
[license]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/LICENSE
[runnerlicense]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/LICENSE
[release]: https://docs.gitlab.com/releases/19/gitlab-19-6-released/
[rrelease]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/CHANGELOG.md
[git]: https://git-scm.com/docs/git-remote
[pull]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/user/project/repository/mirror/pull.md
[push]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/user/project/repository/mirror/push.md
[regfeatures]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/settings/usage_statistics.md#registration-features-program
[githubci]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/ci_cd_for_external_repos/github_integration.md
[test]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/testing/unit_test_reports.md
[art]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/jobs/job_artifacts.md
[cases]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/test_cases/_index.md
[req]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/requirements.md
[mem]: https://gitlab.com/gitlab-org/omnibus-gitlab/-/blob/19.6.2+ee.0/doc/settings/memory_constrained_envs.md
[pkg]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/package/_index.md
[docker]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/docker/installation.md
[linux]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/install/linux-repository.md
[mac]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/install/osx.md
[shell]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/shell.md
[execdocker]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/docker.md
[reg]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/runners/new_creation_workflow.md
[vars]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/variables/_index.md
[timeout]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/runners/configure_runners.md
[backup]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/backup_restore/backup_gitlab.md
[restore]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/backup_restore/restore_gitlab.md
[upgrade]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/update/upgrade_paths.md
[p10]: https://github.com/kurochan001/kirimasim/blob/8310cb83/docs/notes/p10-regression-outputs-plan.md
[corpus]: https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/tools/run_kirimasim_examples.py
[smoke]: https://github.com/kurochan001/lsi-verification-method/actions/runs/46202819967

[pipelines]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/pipelines/_index.md
[concurrency]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/configuration/advanced-configuration.md
[schedule]: https://slurm.schedmd.com/overview.html
[jac-exec]: https://ecp-ci.gitlab.io/docs/admin/jacamar/executors.html
[jac-rel]: https://gitlab.com/ecp-ci/jacamar-ci/-/releases/v0.32.0
[jac-license]: https://gitlab.com/ecp-ci/jacamar-ci/-/blob/v0.32.0/LICENSE
