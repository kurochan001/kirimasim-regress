# M7 proposal for measured values in runner scripts

[日本語](m7-measurements-proposal.ja.md) · [Analog simulations with SPICE](../PLAN.md#analog-simulations-with-spice)

The maintainer approved proposing measured values, ranges and tolerances on 2026-12-01. The corpus's `local-spice-regression` already judges its own measurements and writes them in its saved evidence. An opt-in interface can bring those values and independent limits into the regression plan and reports while retaining the runner's verdict. [Corpus at `2a9aa2f`](https://github.com/kurochan001/lsi-verification-method/tree/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-spice-regression)

The smoke profile at seed 17 passed all 32 corpus checks on the Mac with the corpus's pinned ngspice 47. Its per-case results include RC `t50` at `6.931444484815207e-5` s and typical inverter `tphl` at `5.8172188671238004e-11` s.

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `b970b26`.

## Choices

- Read named values from simulator logs. This would make each log's wording and numeric notation part of the plan.
- Use a versioned JSON file from a runner. This is the recommendation. The runner chooses and names values, and the plan can constrain them using the same form for any simulator.

## Recommended interface

- A runner test can set `measurements = { manifest = "measurements.json", rules = [...] }`. The path is relative to the attempt's `out/`. Omitting rules records all named values. Excel and CSV use one JSON cell or field in a `Measurements` column, and ordinary plan validation and exports handle it.
- The file uses `{"schema":"kirimasim-regress.measurements/1","values":[{"name":"t50","unit":"s","value":"6.9315e-5"}]}`. Each name occurs once. Values and limits are finite decimal strings, including scientific notation. Units are compared as written. A runner can name a corner in the value or use a test and seed for each corner and draw.
- A rule names a value and a unit. It supplies one or two inclusive bounds, `min` and `max`, or supplies both `target` and a nonnegative absolute `tolerance`. Each value may have one rule. Compare the decimal values directly. The plan can express a relative tolerance by calculating its absolute limit for the given target.
- For a completed runner, keep the values, checks and diagnostic in its result row. If the runner passed, an out-of-range value fails the attempt. Missing or invalid required evidence gives an error. A runner's own failure, timeout or interruption keeps its classification. JUnit and the Excel report show the numeric verdict, and `report` reads the saved result rows to regenerate a Measurements sheet with attempt and seed provenance.

For example, put the following in a runner test and write the `t50` value in seconds. A decimal string may contain up to 128 characters and the scientific exponent after normalization is limited to ±10,000.

```toml
measurements = { manifest = "measurements.json", rules = [{ name = "t50", unit = "s", target = "6.931471805599453e-5", tolerance = "6.932e-8" }] }
```

## Acceptance

- Round-trip the opt-in through JSON, TOML and Excel plans. Check equal bounds, a value on the tolerance boundary, a value below or above a limit, missing and mislabelled units, invalid evidence, and a runner failure with valid evidence.
- Use the pinned ngspice corpus to check an RC delay against its analytic value and a transistor delay against the stored reference. Exercise a deliberately tight rule, inspect the saved value and failing verdict in JUnit and Excel, and regenerate the report from the saved run.

## Open follow-ups

- Unit conversion, aggregation across draws, mixed-signal waveforms and a SPICE-specific adapter can be proposed separately if a workflow asks for them.

## Acceptance record

On 2026-12-04 the regression ran the pinned ngspice 47 corpus with its smoke profile and seed 17. Three attempts each passed all 32 checks of the original runner. The plan accepted the RC delay and inverter fall delay in the control, failed an intentionally tighter RC tolerance, and reported an evidence error for a mismatched RC unit. The raw RC delay was `6.931444484815207e-5` s and the inverter fall delay was `5.8172188671238004e-11` s.

The regression returned 1. JUnit recorded one pass, one failure and one error. Excel listed the six measurements and their checks. Automated tests covered exact decimal boundaries, missing or nonfinite evidence, runner error precedence, JSON, TOML, CSV and both workbook languages. The saved rows still regenerated the report after removing an original measurement manifest from the test fixture.

The control also passed from a plan with Japanese Excel headings, and the report appended its two measurement rows to a copy of that plan. On Ubuntu 24.04 arm64, ngspice 42 measured an independent RC step at `6.93153e-5` s. The local and Slurm 23.11.4 backends produced identical saved measurements and verdicts for the control, a tight bound and a unit mismatch. All three elements of Slurm array 47 completed, and JUnit and Excel retained the plan's three verdicts.
