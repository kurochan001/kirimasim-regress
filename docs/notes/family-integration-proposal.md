# Proposal for integration checks after 0.1.0

[日本語](family-integration-proposal.ja.md) · [Family review and checks](family-review-2026-12-31.md) · [Milestones](../PLAN.md#milestones) · [Decisions for the maintainer](../PLAN.md#approvals-this-plan-needs)

2026-12-31 · Proposed against [`3216adb35`](https://github.com/kurochan001/kirimasim-regress/commit/3216adb35a86ec4815ed2ba16ab73e823eaf45ae). The maintainer chose A on 2026-12-31. See the [M1b checks](m1b-proposal.md#local-launch-checks). The lettered choices apply to this review. M0–M8 and the released tag keep their recorded acceptance history.

## Choice for the maintainer

| Choice | Benefit | Cost |
| --- | --- | --- |
| A. Repair local job launch first, then use the saved files as compatibility tests | CI, the editor and the database can all show the other jobs when a script cannot start. One small change can be tested without a simulator. | Multi-part triage waits for the next proposal. |
| B. Start with a reader for the UVM summary | Teams can open a nightly run from one directory. | The reader still has to handle jobs with no result file. It also needs a decision on the meaning of a part. |
| C. Start with the UNR evidence check | A reviewer can catch an outdated exclusion sooner. | It needs agreement on point identity and review evidence in two projects. |

I recommend A. Approval of A authorizes the launch correction below, its tests and paired documentation. The other rows are proposed priorities. Decisions on new options, formats, dependencies and publication stay with the maintainer.

## Boundaries of the decision

The [M1e record](m1e-uvm-acceptance.md) covers the results it lists. Recheck the existing subset when the tool pin changes and record the full UVM suite separately. Keep the M2 team-share trial in the [handoff](../../HANDOFF.md). It still needs access to the intended share. The new database probe checks result ingestion. It cannot establish report publication on a shared folder.

A full handoff for M3 should start in the template project. Regress already has a case reader. If an old template lacks the manifest, record the coverage as unavailable and keep its earlier test verdict. A missing goal that the plan requires still affects the item. Record the test verdict, goal and item separately. The template maintainer decides the changes to its runner and tool lock.

## A. A complete record when a program cannot start

Apply the existing M1b rule for an absent command to a local operating-system error while starting a job. Catch the error at [process creation](../../src/kirimasim_regress/run/regression.py). Close the log, keep the attempted command and the launch reason, and finish the job through the ordinary accounting path. Use the existing `error` verdict. Record no invented process exit code. Release the job's slots. Let unrelated jobs finish. Keep the existing build-dependency rules, interruption handling and status of a process that actually ran.

The alternative is a permission check in `plan validate` alone. It misses a file replaced after validation and a missing interpreter named in the first line of a script. Prefer the launch-time check. Use the ordinary error message and log naming rules. Decide any additional field or change of meaning separately if the current writer cannot express a job that never started.

| Trial on Linux and macOS | Required observation |
| --- | --- |
| [Case A](family-review-2026-12-31.md#probes) with a non-executable script, then a working one | No traceback. The first test records one `error` and the second passes with one worker. Exit 1. Metadata says finished. The result rows, Markdown, JUnit and Excel agree. |
| The same two jobs at parallelism 2 and in reverse order | Both results appear once. The scheduling order does not affect the total. No running job survives the end. |
| A missing interpreter, followed by a runner that starts and exits 1 | Preserve the launch error and the ordinary test failure separately. Keep an invalid plan at exit 2. |
| Interruption while another job owns a child process | Keep exit 130 for interruption. Inspect only children started by the fixture. The [macOS case](https://github.com/kurochan001/kirimasim-regress/issues/3) also needs a separate record for children that change session. |
| One archived directory and one new result | The old directory is unchanged. `report`, `triage` and `diff` read the new one. The editor and database either read the launch error or state which evidence is missing. |

Run A on a branch or temporary checkout after approval. Use the [two versions in the review](family-review-2026-12-31.md) as a baseline. Keep test expectation changes in a separate commit. Recheck Linux and macOS CI on the same candidate before recommending a patch release. The maintainer may choose a patch release after the launch fix passes.

## Order after A

| Order | Owner and handoff | Acceptance check before advancing |
| --- | --- | --- |
| 1. M1 and M6, [F8](wave-rerun-proposal.md) | regress checks a runner's effective wave argument. The template and DDR supply that argument. | A script without an argument gets one clear warning before it runs. A script that always writes a waveform can still run. Compare a passing diagnostic with an original failure. Count the failure once in the summary, JUnit and Excel. |
| 2. M3, template #8 and #9 | The template writes the case manifest. Regress checks each relative result path, configuration, kind and verdict, then verifies the coverage digest. The simulator defines the denominator. | Use [the existing manifest](kirimasim-coverage-proposal.md), first with one case and then two. Repeat C with the real files. Keep a failed case, a diagnostic hit and a default bin out of the score. Reject a changed hash. Missing evidence cannot meet a required goal. No change to old ordinal identities. |
| 3. M4 and M6, [F7](uvm-parts-proposal.md) | Follow the template's declared parts. VS Code and the database continue to read each attempt. | First read each part with the existing commands. In a later proposal decide whether to accept a root or explicit directories. Require the proper schema and a verified plan per part. Match a part only with the same part. Reject duplicate parts and paths that leave the root. Show absent, incomplete and unselected parts separately. |
| 4. M3 and M8, G1 and G2 | UNR supplies evidence. A human records a reviewed exclusion. Regress checks the decision against the current point. | Run [C05](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/docs/acceptance.ja.md). With eight hits in ten points, a pending suggestion stays 8/10. One valid approval gives raw 8/10 and adjusted 8/9. Changing the build, point or evidence returns the adjusted figure to 8/10 with an explanation. |
| 5. M5 and history | Investigate [shared tests](https://github.com/kurochan001/kirimasim-regress/issues/4) and [CI partitions](https://github.com/kurochan001/kirimasim-regress/issues/5) separately. Keep the original item, test, seed and attempt keys for consumers. | For #4 run the test once, judge both items and count its hits once. For #5 require a complete, non-overlapping set with matching plan, seeds, tools and design. Compare it to the ordinary run, including a failure and its replay. A missing part keeps the result incomplete. |

A dependent phase such as `evidence` consumes data from `sim`. A partition of a CI job runs an independent subset of one phase. Adding their result rows without this distinction can count the same test or goal twice. Keep the template's job totals, simulation totals and item totals separate.

## How to run a compatibility check

1. Record the writer, reader and tool commits, the plan digest, the selected parts, the actual seed and the expected result. Start with the released reader and the exact producer pins in the review.
2. Change one revision at a time. Preserve a passing run, a failing run, its diagnostic attempt and a changed input in separate temporary directories. Use a fixture built from public inputs. Share the instructions and the measured counts.
3. Check the invariants at both ends. Compare the first verdict and the rerun independently, check `results.jsonl` before and after every read, and require a useful refusal for a stale digest or a missing file.
4. Put the fast checks that use the existing CLI and fixtures in local CI only after their proposal is accepted. Run the actual tools as a separate opt-in trial at their pins. Record the job link and counts. Raise an upstream request only after the maintainer agrees.

## What a weekly review should decide

Use the existing regression directory as the exchange unit. A release check needs the commit of the writer, the command that produced the directory and a reader with a recorded outcome. Start with the small public examples in the [review](family-review-2026-12-31.md#probes). Keep the normal CI independent of checkouts beside this repository.

| If the producer changes | Compare first | Stop the promotion if |
| --- | --- | --- |
| Simulator version | A regular hit, a missed bin and a default, then a renamed bin. Compare the report and the item verdict. | The denominator changes for a default, or the report silently assigns an old hit to a different point. |
| UVM template or DDR runner | First attempt, diagnostic attempt and per-case evidence on the pinned and candidate readers. | A diagnostic pass hides the failure, or a case without a matching run receives credit. |
| Editor or database reader | A saved failure, its rerun and a copy with one altered result. | An attempt disappears or the reader attaches a stale comparison to the changed copy. |
| UNR tool | The same depth rule on a saved answer, then a change of design. | A bounded search is shown as proof or an exclusion survives the change without a new review. |

## Effect on the plan and open decisions

After approval and verification of A, add its exit check to M1b's verification record. A uses the existing commands and result layout. Review the other changes against the [open points](../PLAN.md#open-points-for-the-proposals) first. In particular, a warning for scripts in F8, a root reader in F7, shared plan items, result merging and new proof statuses must each be proposed. For F14, document the current runner boundary first. Leave a plug-in API for a concrete use that cannot fit a runner.

See [the launch results](m1b-proposal.md#local-launch-checks) for A and [the fourth child case](m1b-proposal.md#leftover-children-on-macos) for the limits of the macOS checks. M3 now has [the template's own manifests](kirimasim-coverage-proposal.md#the-templates-own-case-files-on-macos).

Still open are the three original waveforms on screen and proof invalidation with real evidence. Use the review fixtures and the table above to check them. Record the upstream pin and the actual outcome, including missing input files. The [release checks](release-0.1.0-proposal.md) still apply to any publication.

## Subsequent checks

The [shared test](shared-tests-proposal.md) ran once (`c69a02dd7`). [CI shards](regression-shards-proposal.md) recovered the same verdicts and coverage from independent local directories (`3ac38773f`). [UNR audit](unr-audit-proposal.md) checked synthetic evidence with its development command (`005c73628`). The [UVM time checks](uvm-triage-proposal.md#local-viewer-check-on-macos) covered two FSTs and one direct VCD.

The [DDR functional comparison](kirimasim-coverage-proposal.md#ddr-on-macos-pinned-and-candidate-readers) used the same plan with its pin and `8046b40fe`. All 153 jobs passed with each reader. The 158 coverage files matched by SHA-256. One default bin per build explains the group denominators. Three local archives reproduced the same verdicts and all 27 probe goals after transfer.
