# Approved open-source tools and uses for kirimasim-regress

[日本語](OPEN_SOURCE_TOOLS.ja.md) · [README](../README.md) · [AI policy](../AI_POLICY.md)

The plan specifies how a run is judged. Keep the original verdict, seed and failed attempts when grouping failures, retrying or preparing reports.

The table distinguishes minimum requirements (≥), pinned versions and examples of tested configurations. Use each tool only for the purpose shown.

| Tool | Approved use | Conditions and limits | Evidence |
| --- | --- | --- | --- |
| kirimasim, Icarus Verilog | Run plans through the two built-in adapters. | Record the command and seed. Other runner scripts must meet the project rules for their tools and inputs. | [README](../README.md) |
| Verilator, kirimasim | Read coverage data for plan goals. | Aggregate qualifying passing runs by coverage type. Coverage is distinct from the run verdict. | [README](../README.md) |
| Surfer | Open a waveform at the first reported failure. | Use the waveform from the corresponding attempt. Preserve the original log. | [README](../README.md) · [Contributing](../CONTRIBUTING.md) |
| Python ≥ 3.12, openpyxl, unittest, Ruff | Read plans, generate workbook reports and test the runner. | Use sample inputs for public examples. Keep team plans and templates local. | [pyproject.toml](../pyproject.toml) · [local_ci.py](../tools/local_ci.py) · [README](../README.md) |

## Other uses and source access

For an unlisted tool or a different use, [ask the maintainers](https://github.com/kurochan001/kirimasim-regress/issues/new/choose) first. Include the name, version, purpose and proposed evidence. Prior use in CI does not qualify a result as an expected value.

Running a tool grants no permission to inspect or port its source. Do not read GPL, LGPL or EUPL source under any version. Follow the [commercial EDA restrictions and approval process](../AI_POLICY.md).
