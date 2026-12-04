# M4 proposal for ranking saved seeds

[日本語](m4-seeds-proposal.ja.md)

The plan asks what each run added to coverage and which runs could form a short regression. The [reduction example at `2a9aa2f`](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-reduction/README.md) reached the same 19 goals with all three selections. Only the full and stress-preserving selections detected its long-sequence fault.

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `40ce509`.

## Choices

- Generate a reduced plan from the highest-scoring tests. This would change the planned checks based on one regression's measurements.
- Explain the contribution of each passing run and offer a candidate for a short regression. Keep the plan and the evidence as saved. This is the recommendation.

## Recommended behavior

- `seeds <directory>` reads the saved plan, primary outcomes and coverage. `--json` prints `kirimasim-regress.seeds/1`. Failures list the original test, seed, class and command, including timeouts and errors. A diagnostic pass cannot replace a primary failure.
- Rank primary passes by the coverage units that would be lost without that run. For log goals, keep the counted hits up to the requirement. Keep hit functional and RTL points, as well as required functional cover hits. Exclude reviewed RTL points. Use the saved measurement scopes and each scope's credited evidence. Validate the relationship between per-attempt evidence and the saved totals before making a recommendation.
- Propose a candidate only from a complete, passing regression with all its required coverage reached. Keep every passing fixed-seed and unseeded run. Add the run that covers the most remaining units, breaking ties by test identity and seed. Check the resulting set and remove any redundant added runs. This search does not prove that the candidate is minimum. Report missing, inconsistent or incomplete evidence and keep any contributions that can be verified.
- Use the candidate as advice. A person decides the short regression and validates it with a new run. The original plan keeps every test, including tests with little measured coverage and seeds that have failed.

## Acceptance

- Check the ranking and selected runs against a hand calculation. Include overlapping goals and a goal that needs hits from more than one run. Check that a fixed stress test stays in the candidate.
- Use the original Verilator fixture for saved functional points and the saved RTL fixture for exclusion behavior. Confirm that diagnostics and failures receive no credit and that incomplete measurements suppress the candidate.

## Not confirmed

- The fault-detection rate of a candidate on other designs. Compare it with the full regression on reviewed faults and on new changes before adopting it.
