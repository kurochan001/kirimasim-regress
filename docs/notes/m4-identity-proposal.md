# M4 proposal for recording experiment identity

[日本語](m4-identity-proposal.ja.md)

This proposal supplies design and simulator evidence for [the comparison in M4](m4-diff-proposal.md). Existing archives remain readable.

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `e2c5826`.

## Choices

- Use the repository commit or just the declared build file names. Either can miss generated inputs, include files or changes in a runner's tool chain.
- Record evidence from the complete inputs declared by the build or from a runner's explicit manifest. This is the recommendation. Keep missing evidence visible and preserve the job verdict.

## Recommended evidence

- A direct build can declare `design_inputs` in its build table. The list covers the effective source files and transitive dependencies. The tool hashes the bytes of each declared source with its logical name. It compares those hashes from before and after the regression and records a stable build fingerprint only when they match. In a generic workbook or CSV, the build column is Design inputs.
- A runner test can declare `experiment = "experiment.json"`, relative to its attempt's `out/`. The saved file uses `kirimasim-regress.experiment/1` with `design_fingerprint`, `simulator` and `simulator_version`. The fingerprint is a SHA-256 the runner computed from the complete design inputs. The runner supplies the actual simulator and version. The plan column Experiment evidence takes the same relative path.
- Keep the verified direct build fingerprints in `regression.json` and the runner's evidence in its own result row. Report unavailable or changed evidence in the summary. `diff` also needs the same plan, simulator version and settings hashes before claiming a same-seed discrepancy. A saved manifest is an assertion by the runner and the tool checks its format and provenance within the attempt.

## Acceptance

- Compare two completed runs with the same declared inputs and simulator identity and different verdicts. Confirm that changing the inputs, changing the simulator version or omitting the manifest prevents a verified same-seed discrepancy.
- Check a missing direct input and a manifest path outside the attempt. Confirm evidence errors leave individual verdicts intact and preserve report regeneration.

## Not confirmed

- An automatic list of every include or generated input in arbitrary test scripts. A runner that can enumerate those inputs supplies its own fingerprint.
