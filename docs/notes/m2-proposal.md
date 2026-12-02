# Proposal for M2: Excel reports

[日本語](m2-proposal.ja.md) · [Report](../PLAN.md#report) · [M2 exit criteria](../PLAN.md#milestones)

The English text is the original. Proposed on 2026-12-03 after the L2 checks. The proposal fixes how to regenerate a report, how to fill a copy of a workbook, and how CI publishes the result. On 2026-12-03 the maintainer approved the recommendations in this note.

## Choices

| Decision | Recommendation | Alternative and trade-off |
| --- | --- | --- |
| Regenerating from saved results | Save the canonical plan as `plan.json` beside `regression.json` and `results.jsonl`. Keep the original workbook or template separately when a copy in its layout will be needed. Check identity before generating a report. | Require the original plan for every report. This saves one small file per run, but a result directory loses its plan context when moved. Archiving every source workbook would also carry its unrelated sheets into CI artifacts. |
| Filling a workbook | Use openpyxl for a new generic report. For an existing `.xlsx` workbook, edit the required OOXML parts in a copy and preserve the contents of the other parts. Offer an explicit generic report when the copy cannot be filled. | A full openpyxl save is simpler. Adding Pillow can keep pictures, while shapes may still be lost. A separate generic workbook makes preservation easy and gives up the user's layout. |
| The first error | Report the saved `first_error` and the corresponding log path. Use the saved reason if the first error is absent. Keep a plan field that selects another log line for a separate proposal. | A configurable pattern could expose a better line in exit-code failures from future runs. It changes how the runner records diagnostics and needs a plan schema decision and tests of its precedence. |
| Publishing | Publish versioned files and `latest.xlsx` to a mounted folder from CI. Keep the original regression exit status when it failed. | A service API or an in-place status workbook would need credentials and service-specific behavior. CI can adopt such a destination in a later proposal if the shared files are insufficient. |

## What the workbook check showed

A temporary check used Python 3.14.7 and openpyxl 3.1.5 without Pillow. It made a generic workbook with a formula, a merged range and frozen panes. It also made a synthetic `.xlsx` fixture with one PNG picture, one text-box shape and one chart. The picture and shape were added to the drawing parts of a workbook made by openpyxl.

| Check | Observed result |
| --- | --- |
| Open and save the generic workbook with openpyxl | The existing formula, merged range and frozen panes survived. An inserted value beginning with `=` read back as text after its cell type was set to string. |
| Open and save the drawing fixture with openpyxl | The chart survived. The picture and the shape were absent after save. The check recorded zero warnings. |
| Edit a blank cell in the drawing fixture with `zipfile` and `xml.etree` | One of 14 package parts changed. The drawing, picture and chart parts were byte-identical. The source SHA-256 stayed the same. openpyxl reread the inserted text and the existing formula. |

The cell edit exercised a single worksheet part. Adding report sheets, preserving namespace declarations and references in an Excel-saved file, and opening the result in Excel still need tests. The openpyxl documentation describes shape loss and lists Pillow for image support. [openpyxl tutorial](https://openpyxl.readthedocs.io/en/stable/tutorial.html)

## Commands and saved inputs

```text
kirimasim-regress report <directory> [--out <file.xlsx>] [--plan <plan>] [--map <plan-map.toml>] [--generic]
kirimasim-regress report <directory> --template <file.xlsx> --report-map <file.toml> [--out <file.xlsx>] [--plan <plan>] [--map <plan-map.toml>]
kirimasim-regress run <plan> --out <directory> [--ci-commit <sha> --ci-run <id>]
```

- New runs write `plan.json` in the form emitted by `plan export --json`. Record the plan digest and original file SHA-256 from the input read for the run. Record the external workbook mapping's SHA-256 when one was used. The current M1 files hold results and provenance about the plan file, but omit its full content, including titles, priorities and refs. [Regression outputs](../PLAN.md#outputs-of-a-regression)
- `report` reads the saved metadata, results and plan snapshot without launching a simulation. Validate their schema numbers and reject malformed result records. An M1 directory without a snapshot needs `--plan` and, if applicable, its input mapping. Require the plan digest to match. When filling the source workbook, also require its original file SHA-256 and the saved external mapping's SHA-256 where present. An older custom mapping without a recorded hash is checked by the resulting plan digest.
- For an Excel plan, supply its workbook with `--plan` to fill a copy. If the workbook is unavailable, `--generic` explicitly requests a new workbook from the verified plan. Text plans use the generic report by default. `--template` and `--report-map` select the mapped copy together. `--map` only describes the input plan.
- The default output is `<directory>/report.xlsx`. Build the workbook at a temporary path in the destination directory and publish it only when complete. Refuse an existing output or one that aliases an input, and use `--out` to regenerate another report. Return 0 for a written report even when it contains failed tests, 2 for invalid input or a destination conflict, and 1 for an I/O failure.
- CI supplies `--ci-commit` and `--ci-run` together on the original run. Add a `provenance` object with `commit` and `ci_run` to `regression.json` under the same schema number. Regenerated reports display the original values, start time and plan digest. A legacy report can display missing CI provenance as unknown. CI publication requires both values.

## Default report and aggregation

- A copy of the input workbook adds `Result`, `Passed seeds`, `Failed seeds`, `First error`, `Rerun command` and `Waveform` after the last used column on the plan sheet. A new generic workbook uses the plan's item and test order. `Passed seeds` lists passing first attempts. `Failed seeds` lists seeds with a failed, known-failure, error or timed-out first attempt. Use `unseeded` when there was no seed. A waveform cell stays blank unless saved evidence identifies a waveform file.
- Use the first attempt of each selected test and seed for totals. Reuse M1's aggregate precedence of fail, error, timeout, not run and pass. Show known failures and skips with their saved reasons and exclude both from pass counts. Separate unselected tests from selected work that did not run, including when a regression was interrupted. Preserve later diagnostic attempts in the details beside the original outcome. [First attempts and regression outputs](../PLAN.md#outputs-of-a-regression)
- `Regression summary` gives run, test and item totals by class and priority, partial or interrupted status, and provenance. `Regression failures` holds recorded nonpassing first attempts, diagnostic reruns, failed builds, the first error or reason, and the recorded command and log path. Builds stay outside the test totals. Use the summary to navigate large runs. Keep commands as text and log paths relative to the run directory.
- `Regression references` lists each reference with its items and verdicts, and lists items that have no reference. The six-item traceability example in lsi-verification-method at `2a9aa2f` is a source for a small fixture. Its separate evidence checks remain outside M2. [Traceability example at 2a9aa2f](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-plan-traceability/README.md)
- Text from a plan or results is stored as text, including leading `=`. Show when a long diagnostic was shortened to fit a cell, and keep its full text in the saved evidence. Check the workbook's size and row capacity before writing. The M1e run of 22,773 tests produced 119 MB of output and a 3.8 MB Markdown summary. [M1e suite record](m1e-kirimasim-tests.md) · [Excel limits](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits)

## Template mapping

The generic example template and its map are part of M2. A map names the existing sheet, first data cell, row capacity and absolute column letters for each table. The same map names cells for single values.

```toml
schema = "kirimasim-regress.report-map/1"

[tables.tests]
sheet = "Test results"
start = "B4"
max_rows = 25000
columns = { item = "B", test = "C", result = "D", first_error = "E" }

[summary]
plan_digest = { sheet = "Overview", cell = "B2" }
commit = { sheet = "Overview", cell = "B3" }
ci_run = { sheet = "Overview", cell = "B4" }
```

| Area | Field names |
| --- | --- |
| `tables.items` | `item`, `title`, `priority`, `result` |
| `tables.tests` | `item`, `test`, `result`, `passed_seeds`, `failed_seeds`, `first_error`, `rerun_command`, `waveform` |
| `tables.failures` | `kind`, `item`, `test`, `seed`, `attempt`, `result`, `first_error`, `reason`, `rerun_command`, `log_path` |
| `tables.references` | `reference`, `item`, `title`, `result` |
| `summary` | `plan_digest`, `commit`, `ci_run`, `start`, `end`, `partial`, `interrupted` |

- M2 tables are `items`, `tests`, `failures` and `references`. Each table takes a subset of its fields. The chosen fields are written into a blank range reserved by the template author. Headers and template formatting are left in place. The tool also adds the standard summary and detail sheets.
- Preflight rejects unknown tables or fields, missing sheets, duplicate or overlapping targets, populated or merged target cells, insufficient capacity, and collisions with the standard report sheet names. Give the sheet and address in the error. A template's capacity never silently truncates rows.
- For a copy, change the target worksheets and the package entries required to add the report sheets. Preserve the bytes of parts outside those edits. On edited parts, retain namespace declarations and existing cells and relationships. If those conditions cannot be met, report the unsupported feature and let the caller choose a generic report. Reopening in Excel and comparing drawings is part of acceptance.

## Shared folder

- CI generates a report for completed runs that pass or fail. Keep a run-specific file named by the original commit and CI run ID and a `latest.xlsx` copy. Validate the names as safe path components. A publication retry uses the same generated file. If the run-specific file already has the same SHA-256, leave it in place. A different report at that name is a collision.
- Serialize publication per destination. Publish the run-specific file first and replace `latest.xlsx` atomically within its folder when the run's recorded start time is newer. Use the CI run ID to break ties. A failed copy leaves the previous latest file available. A publication retry can finish the latest update from the stored run-specific file.
- Start the GitLab check with a temporary shared folder. Check sharing and replacement on the maintainer's chosen mounted folder before using it for team reports. CI retains the original status of a failed regression. If the regression passed and report generation or publication fails, the CI job fails.

## Exit criteria

- Regenerate a generic report with no source workbook from the new snapshot. From an existing M1 run, require a matching plan and show unknown CI provenance if it was not saved. Refuse a mismatched plan digest or a changed workbook even when its plan digest stays the same.
- Check both the default copy and a mapped template with passing, failing, timed-out, not-run, skipped and known-failure tests. Include an unselected test, a passing diagnostic rerun after a failure, a build failure, a partial run and refs. Compare report totals with the saved results.
- Fill the picture, shape and chart fixture. Confirm that the copy retains them, that the original SHA-256 is unchanged, and that Excel opens the copy without repair. Check reserved cells, overflow, conflicts and literal text beginning with `=` before accepting the workbook writer.
- Test a report at the recorded 22,773-test scale. Check that the summary remains compact and the details, including the original failed attempt, can still be found.
- Publish a passing and a failing result in CI, retry one publication, and publish an older run after a newer run. Check that each run's file names its commit, CI run and plan digest, and `latest.xlsx` stays on the newer run.

## Changes to the plan after approval

- Add `plan.json` and the optional mapping hash and CI provenance to the regression outputs. Specify how `report` uses older runs and when it needs a verified source workbook.
- Fix the report command, mapping schema, writable workbook parts, report totals and publication rules. Replace the open question about preserving drawings with the measured limits of the accepted writer.
- Keep coverage reports, history comparisons and opening waveforms at their existing milestones. Leave the first-error selection field and the M1e seed issue as open proposals.

## Approvals this proposal needs

1. Saving the plan snapshot, verifying original inputs, and handling legacy results.
2. The workbook writer, the explicit generic fallback, and the drawing preservation checks.
3. The command options, report mapping and aggregation, including the saved first error.
4. The CI provenance fields and the shared-folder publication rules.

## Not confirmed

- Excel-saved templates and native Excel rendering. Use a maintainer-provided workbook with a picture, a shape and a chart to check appearance, formulas and whether Excel opens the generated copy without repair.
- The complete writer with appended sheets and mapped ranges. Check the edited parts and compare untouched package parts against their original bytes.
- Large-report time, size and memory, and publication to the chosen shared folder. Measure them against the L2 evidence and a fixture of the recorded M1e size.

## Sources checked

On 2026-12-03, the report and risks sections of the plan, `plan/model.py` and `run/regression.py` under `src/kirimasim_regress/`, the M1e suite record, the traceability example at `2a9aa2f`, the openpyxl tutorial and Microsoft's Excel limits. A temporary workbook check ran with openpyxl 3.1.5. Excel, Pillow and the acceptance regressions were not run for this proposal.
