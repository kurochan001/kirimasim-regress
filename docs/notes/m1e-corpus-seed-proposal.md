# M1e proposal for tracking the corpus runner seed

[日本語](m1e-corpus-seed-proposal.ja.md)

Generated lsi-verification-method plans pass a seed to profile-aware runners as a literal argument. The M1e open point is to record the seed on the attempt so replay and reports can select it. [Open points](../PLAN.md#open-points-for-the-proposals)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `4f69d79`.

## Choices

- Change all newly generated plans to store the runner seed as a fixed list. Existing generators and archive comparisons would start seeing a different attempt identity without a command-line change.
- Add an explicit `--record-seed` option. Keep the existing generated plan contract when the option is omitted. This is the recommendation.

## Recommended interface

- With `--record-seed`, put the `--seed` value in `seeds = [seed]` and use `seed_arg = "--seed={seed}"` for each example whose registry entry enables profiles. This replaces that runner's literal seed argument. Runners without a profile keep their unseeded attempts.
- Keep the same selected examples, configuration arguments, profiles, limits and seed value in JSON, TOML and Excel. Mark the workbook seed as a fixed list so that a number such as 17 cannot become a request for 17 runs.
- Use `--record-seed` when starting an archive series that identifies these seeds. Results recorded under `unseeded` and results labeled with a fixed seed have distinct pair identities.

## Acceptance

- Check mixed profile and unseeded runners, seed 0, and round trips through JSON, TOML and both workbook translations.
- Regenerate the pinned corpus plan, run it against the same reference and verify the earlier verdicts and the new recorded seed identities. Check that the original generator call keeps its historical plan shape.

## Acceptance record

On 2026-12-04 the pinned corpus `2a9aa2f` was rerun on macOS with kirimasim `90d23767`. The corpus runner and both generated plans agreed on all 166 verdicts, with 165 passes and the existing `local-cordic` SIR verifier failure. The recorded-seed plan ran each test once and printed seed 17 on all 166 Excel rows. Replaying the saved `local-cordic` pair selected seed 17 only and reproduced the failure.

The legacy TOML matched the pre-change generator byte for byte. The new JSON and TOML held the same plan, and the Excel version exported the same normalized model. The tests exercise profile-aware and unseeded runners, including a fixed seed of zero, and both workbook languages.
