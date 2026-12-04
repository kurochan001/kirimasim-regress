# Proposal for counting completed jobs as results are written

[日本語](m1e-progress-counts-proposal.ja.md)

M1e exercised a regression of 22,773 jobs. The progress display currently recounts every prior result after each job. In an isolated count over a synthetic sequence of that length on the Mac, the repeated scans took 92.78 seconds. Updating the counts as each result arrived took 0.0104 seconds and produced the same totals. These are timings of the counting step. [M1e suite results](m1e-kirimasim-tests.md#results)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `6d63032`.

## Choices

- Recount the results on each progress line. This uses the result list directly and increases the work per line as the regression grows.
- Count each recorded result once and use those counts in the progress line. This is the recommendation.

## Recommended change

Update the counts when a row is written to `results.jsonl`. The progress totals include builds, original attempts, and diagnostic attempts. Final summaries derive their verdicts from the saved primary results.

## Acceptance

- Check the progress counts on the passing diagnostic fixture and the parallel timeout fixture. Compare the final totals of the two counting methods on 22,773 rows.

## Acceptance record

The passing diagnostic and parallel timeout fixtures showed the expected progress counts and final verdicts. The regression recorder wrote and formatted 22,773 synthetic rows across all five result classes in 2.447 seconds on the Mac. The progress totals agreed with the class counts in the saved `results.jsonl`.
