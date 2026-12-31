# Proposal for the first release of kirimasim-regress

[日本語](release-0.1.0-proposal.ja.md) · [Review order](review-2026-12-24.md#order) · [Design plan](../PLAN.md)

Status: approved on 2026-12-31. The maintainer accepted all four recommendations in the proposal at `a8bfebc`. This answers F10 of the review of 2026-12-24.

## Purpose

A project that uses this tool needs to pin a version and reproduce a regression later. Every build since M0 has printed `0.1.0.dev0`. The [review](review-2026-12-24.md#findings) put F1 to F5 before the first release. All five are implemented. The GitHub repository has no tag yet.

## Choices

1. Distribution. A Git tag alone, a tag with a GitHub Release, or publication on PyPI as well. I recommend an annotated tag `v0.1.0` and a GitHub Release. A user can install the tagged source and read the changes and limits on the release page. PyPI can follow under a separate proposal.
2. Scope. Release the features already accepted, or wait for F7, F8 and F14. I recommend shipping the accepted features and documenting the three limits below. The review puts those findings after F10.
3. Security fixes. Cover the latest release and the tip of `main`, or only the latest release. I recommend the former. When a fix is needed for the released version, publish a patch release with its own tag.
4. Development versions. Keep printing `0.1.0` after the tag, or give the next development commit a distinct version. I recommend `0.1.1.dev0` in a separate commit after publication. This distinguishes a checkout of the next development cycle from the release.

## What changes in the plan

Record the first release in the [review record](../PLAN.md#review-record). Keep the commands, exit codes, file formats and dependencies. Update the package version and its description, the version test, the README, FAQ, contribution rules, security policy and handoff in both languages where applicable. Keep the dated verification records at the versions they tested.

The release notes and the user guide should explain these limits:

- F7. Run `triage` and `diff` for each stage separately when a project has several regression directories.
- F8. A script rerun with `--wave-rerun` repeats the same command unless the test supplies `wave_arg`. Check that the script writes a waveform when given those arguments.
- F14. The built-in simulator adapters are `icarus` and `kirimasim`. Use a runner script to integrate another tool. The command has no plug-in loader for custom adapters.

## Checks before publication

At `6079507`, local CI passed 224 tests with none skipped. A fresh Python 3.14.7 environment built and installed the wheel for `0.1.0.dev0`. The [README example](../../README.md#try-it) passed validation. Seeds 2, 5 and 6 failed as designed. They formed one group and failed again on replay. JUnit counted six tests, three failures and zero errors. The Excel report opened with four sheets in openpyxl.

1. After approval, commit the version test separately from the package change. Run `.venv/bin/python tools/local_ci.py` on the complete candidate. Require all checks to pass with zero skips.
2. Install the candidate from a clean checkout in a fresh environment. Run `pip check`. Check the installed package metadata and `kirimasim-regress --version` against `0.1.0`. Repeat the example above and check the same results.
3. Push the tested commit to GitHub and check the same commit on Linux and macOS for Python 3.11 through 3.15, plus the AI policy job. If a check fails, correct the cause and repeat the checks on the new commit.
4. Tag the verified commit by its full ID. Check the remote tag target and install from the tag in a fresh environment. Repeat step 2 before publishing the GitHub Release. Record the tag, commit, CI links and checks. Keep the tag fixed.

## Not confirmed

The candidate and the remote tag still need the checks above. The [UVM acceptance record](uvm-triage-proposal.md#acceptance-record) leaves three cursor positions to check in the Surfer window. Open each example with `view` and compare the cursor with the reported time. State the result in the release notes. For local GitLab, compare the SHA and pipeline with GitHub when the service is reachable. The [plan](../PLAN.md) uses GitHub for release checks.
