# Additional UVM check after M1e

[日本語](m1e-uvm-acceptance.ja.md) · [Plan](../PLAN.md#an-additional-check-with-uvm)

## Inputs

- lsi-verification-method `2a9aa2f08957180e40279b2d0c47845e77c9c3f2`, its eight UVM simulation examples, nightly profile and runner seed 17. The plan generator used the reference runner's limits of 10800 seconds per job, 60 per command, 7200 per child and 600 per build.
- macOS arm64, Python 3.14.7 and Verilator 5.052 (`vUNKNOWN-built20261118-ea338be`). The plan prepended the pinned Verilator to the runners' path. The corpus's `setup_uvm.py` verified the SHA-256 and installed Accellera UVM 1800.2-2020.3.2 outside the checkout.

## Results on 2026-12-04

- The corpus's `tools/run_regression.py` ran the same eight examples with two places and returned `Repository regression: PASS`, with execution, JUnit, configuration and source hashes validated for each example. This agrees with the published nightly reference. [Published workflow](https://github.com/kurochan001/lsi-verification-method/actions/runs/46328789139)
- `kirimasim-regress run` passed all eight with both `-j 2` and `-j 1`. The example names and verdicts matched the corpus runner. Each JUnit report contained 8 tests, 0 failures, 0 errors and 0 skipped. Both Excel reports regenerated and listed the eight tests.
- After removing only `uvm_home` from the configuration, all eight tests were reported as configuration errors. The command returned 2 and did not create a regression directory.

## Not confirmed

- The Verilator checks used macOS. Linux parity, additional mixed-tool examples and newer Verilator releases are separate checks. The two parallelism settings ran in sequence with a shared compiler cache, so their elapsed times do not measure scaling.

## kirimasim short set

On macOS arm64, kirimasim-regress ran the 31 representative inputs of kirimasim-uvm-tests `2e7f084d` from source with seeds 1 and 73, both `vm` and `native`, and four parallel places per build. The suite used its pinned Accellera UVM 2020.3.1 at `78c06547`, with DPI disabled and a 1 ns / 1 ps timescale. After the initial 120 s regression cap cut off compilation, both runs used a 330 s cap around the suite runner's 300 s limit.

The Release builds of kirimasim `d9d77154` and `90d23767` each passed 124 of 124 trials. Every verdict and input SHA-256 matched the previous same-input suite record for `d9d77154`. All verdicts also agreed with the published short set at `82056b45`. Each JUnit file listed 124 passes. Each Excel report grouped the two passing seeds on 62 test-and-tier rows. [Published short-set results](https://github.com/kurochan001/kirimasim-uvm-tests/blob/9c1ebf9f/docs/kirimasim-stages.md#december-4-development-short-sets)
