# kirimasim-regress

[日本語](README.ja.md)

A planned regression runner and report generator for SystemVerilog verification. It will run the tests of a verification plan in parallel, judge each run by the plan's rules, and write the results as an Excel verification report in a format the user defines, with a Markdown summary.

Status (2026-11-29): planning only. Nothing is implemented yet. See the [plan](docs/PLAN.md).

- It drives simulators as external commands and reads only their documented outputs, so it is separate from any simulator.
- It starts with [kirimasim](https://github.com/kurochan001/kirimasim) and Icarus Verilog, through adapters that other simulators can use as well.
- Company report templates and verification plans stay with the user; this repository will carry only generic examples.

The first acceptance corpus is the examples of [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method): [`examples/lsi-verification-method`](examples/lsi-verification-method/README.md) writes a plan of its 166 configurations. Plans can be written in Excel, CSV, TOML or JSON ([plan](docs/PLAN.md#verification-plan)).

The licence of this repository is not decided yet.
