# Proposal for choosing a runner failure line

[日本語](m1e-runner-error-proposal.ja.md)

The M1e suite runner can emit the reason for a failure and then a summary. The current exit-code fallback can retain only that summary. In the native Verilator triage example, both failing runners ended with `Aborting...` after logging `CHECK_FAIL TRIAGE_COMPARE`. [M1e observation](m1e-kirimasim-tests.md#what-this-run-showed-of-the-tool) · [Triage corpus](m6a-failure-signatures-proposal.md#corpus-acceptance)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `a8072a0`.

## Choices

- Require every runner script to finish with the intended failure line. This needs a change to each runner that ends with a summary.
- Allow a plan to select the first matching line for a runner failure caused by an unexpected exit code. This is the recommendation.

## Recommended interface

- Add the optional regular expression `first_error_pattern` in the test or in defaults. For a runner script that returned a failing exit code, use the first nonempty matching line from its combined output as the reported first error. When no line matches, use the existing JUnit failure or last nonempty line.
- Report the selected line alongside the exit code and failure verdict. Apply the existing log-link handling and the plan's `known_error` comparison to that line. The pattern applies to exit-code failures of runner scripts.
- Accept the key in TOML and JSON, and `First error pattern` in Excel and CSV. A build-backed test's own row may only use its simulator's error rules.

## Acceptance

- Run a script that emits a diagnostic and ends with a summary and a failing exit code. Observe the selected line in saved results and the failure group and verify the same exit code. Exercise a missing match with and without JUnit failure evidence.
- Replay the RTL and reference-model failures from the Verilator triage corpus using a pattern, and confirm the shared symptom is reported. Check the workbook round trip and reject invalid patterns.

## Acceptance record

On 2026-12-04 a plan read from a Japanese workbook replayed the two native Verilator 5.052 triage failures. The saved results retained exit code 1 and selected `CHECK_FAIL TRIAGE_COMPARE` for both runs. The summary and Excel grouped the two results under that symptom and showed the timeout separately.

TOML and the workbook exported the same normalized plan, and the CSV heading yielded the same pattern field. Automated checks exercised selection before the summary, the fallback to JUnit and the final log line, `known_error` matching, and an invalid expression.
