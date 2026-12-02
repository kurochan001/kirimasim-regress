# Excel 報告書のテンプレートの見本

[English](README.md)

[テンプレート](template.xlsx)は、保存した回帰の結果をチーム独自のブックに入れる例です。[対応づけのファイル](report-map.toml)は、`Overview` に実行の出典を、`Test results!B4` から最大 25,000 件のテスト結果を書き込みます。

リポジトリのルートから、保存済みの回帰ディレクトリと新しい出力先を指定します。

```sh
kirimasim-regress report out/nightly --out out/nightly/example.xlsx \
  --template examples/report-template/template.xlsx \
  --report-map examples/report-template/report-map.toml
```

配置を変えるには、見本の両方のファイルをコピーします。書き込み先には空のセルを使い、結合セルは避けます。ファイルには各データの範囲について、列の記号と最大行数を指定します。[報告書の対応づけ](../../docs/PLAN.ja.md#報告書のテンプレートと対応づけ)
