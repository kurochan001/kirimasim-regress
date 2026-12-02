# Example Excel report template

[日本語](README.ja.md)

The [template](template.xlsx) shows how to place saved regression results into a team's own workbook. The [report map](report-map.toml) fills provenance on `Overview` and up to 25,000 tests starting at `Test results!B4`.

From the repository root, using a saved regression directory and a new output path:

```sh
kirimasim-regress report out/nightly --out out/nightly/example.xlsx \
  --template examples/report-template/template.xlsx \
  --report-map examples/report-template/report-map.toml
```

Copy both example files to change the layout. Keep the mapped cells blank and outside merged ranges. The map gives absolute column letters and a capacity for each reserved data area. [Report mapping](../../docs/PLAN.md#report-template-and-mapping)
