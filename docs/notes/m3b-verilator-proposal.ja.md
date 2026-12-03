# M3b の Verilator 機能カバレッジの提案

[English](m3b-verilator-proposal.md)

この提案は [M3b](../PLAN.ja.md#マイルストーン) の Verilator 対応を扱います。kirimasim のアダプターには P5.5 と P10 M2b が要ります。kirimasim の `d9d77154` では、カバレッジのモデルと JSON の形式は未記入です。[kirimasim のカバレッジ仕様](https://github.com/kurochan001/kirimasim/blob/d9d771544d5579a976824dc7eb6d4f119ba50a24/docs/spec/ASSERTION_COVERAGE_SPEC.ja.md)

保守者は 2026-12-04 の作業で推奨案を採用することを事前に承認しました。その承認を `66f1a94` の推奨案に適用します。

## 選択肢

- ランナーが報告した率を使う。実装は簡単ですが、同じ率でも未達の bin が異なることがあり、統合を確かめるカウンターがありません。
- `verilator_coverage --write-info` を使う。公式の出力ですが、カバーポイントや bin を識別するラベルが失われます。
- ランナーが記録した Verilator の版とともに、元のファイルを読む。`verilator_coverage --write` で統合し、結果を入力のカウンターと照合する。これを推奨します。[Verilator のカバレッジツール](https://verilator.org/guide/latest/exe_verilator_coverage.html)

## 確かめた証跡

- `2a9aa2f` の題材には、合格ケースと意図的に計測を欠かせたケースを持つカバーグループの例があります。保存済みの Verilator 5.052 のデータは bin 名を `bin` に書きます。独自に作成したカバーグループと cover 文を 5.054 で実行すると、bin 名が `B` に、cover 文が `user` の項目になりました。どちらのファイルも `# SystemC::Coverage-3` で始まります。[題材の例](https://github.com/kurochan001/lsi-verification-method/tree/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-functional-coverage)
- 5.054 で同じ検証用デザインを 2 回実行し、別々の bin に到達しました。`verilator_coverage --write` は両方の bin とアサーションの cover 項目を残し、カウンターを合計しました。

## 推奨する入力と規則

- ランナースクリプトは `functional_coverage = { manifest = "functional-cases.json" }` で指定します。Excel と CSV の `Functional coverage` 列には、試行の `out/` からの相対パスを入れます。一覧のスキーマは `kirimasim-regress.functional-cases/1` です。`simulator`、`verilator --version` の出力を入れる `version`、各ケースの `configuration`、`case`、`kind`、`result`、`database`、`fingerprint` を並べる `cases` を持ちます。ケースの種類と判定は M3a と同じです。各 DB は `out/` 内の相対パスです。指紋はランナーがビルドと計測設定から求めた SHA-256 です。出典と収集エラーを残し、外へのパスと構成内の重複を拒否します。
- 読み取りは 5.052 と 5.054 に対応します。bin 名のキーをそろえ、インスタンス、ラベル、出典、ヒット数を保ちます。別のインスタンスや版のカウンターは統合しません。カバーグループの母数は指定したインスタンスのポイントです。cover 文は完全な階層名を持つ独立の `user` 項目です。未対応や不正な形式を拒否し、その版を示します。
- `coverage.goals` の配列にはログ目標とともに `{ group = "goal_tb.checks", percent = 100 }` や `{ cover = "goal_tb.observed", hits = 1 }` を指定できます。`group` は元の階層名のインスタンス部分、`cover` は `user` 項目の完全な階層名です。どちらにも `over = "item"`、`"test"`、`"run"` を指定でき、既定は `item` です。セミコロンで区切る従来のログ目標の形式も保持します。
- 最初の合格試行に含まれる合格した機能ケースだけを数えます。構成と集計範囲ごとに判定します。版、指紋、ポイントの集合が一致するケースだけをまとめ、ほかの観測は診断用に残します。統合コマンドには PATH の `verilator_coverage` または環境設定の `[simulator.verilator] coverage_command` を使います。統合ツールの版は DB の版と一致させます。入力が 1 件なら直接読みます。合格ケースのソースの欠落や不正、ポイント集合の違い、統合の失敗があれば、その範囲は未計測です。
- `run --coverage` を使い、ログカバレッジのファイルも保持します。別の `coverage/functional.json` に計画のダイジェスト、計測したポイントとカウンター、必須目標と証跡を保存します。要約と Excel の機能カバレッジシートに、未達ポイント、母数、エラーを載せます。報告書の再生成は保存済みの結果を読みます。未達・未計測の目標があれば終了コード 1 を返します。個別試行の判定と JUnit には元の結果を残します。

## 実装順と受入

- まず、版を区別する Verilator の読み取りと統合の照合を実装します。両方の版の実ファイルを確認します。0 ヒット、不正な入力、重複、未対応の版、ポイント集合の違いを検査します。独自のテストを使い、元の DB を保持します。
- 次にランナーの一覧、必須目標、保存済みの報告書を通常の回帰コマンドにつなぎます。項目、テスト、実行の範囲を検査します。Excel 報告書の再生成と、合格した診断ケースで必須目標を満たせないことを確認します。
- `local-functional-coverage` の保存済みの証跡と名前付き bin の数を照合します。`local-uvm-random` の証跡を使える場合は、各実行 24 bin の要件を検査します。版と未計測の形式を記録します。コードカバレッジと除外は M3c で扱います。

## 未確認

- Verilator のデザインと DB 形式の全範囲。別の版や形式への対応を追加する前に、検証用の例を増やします。
- kirimasim の機能カバレッジ JSON と統合規則。そのアダプターの提案前に P5.5 と P10 M2b の仕様と出力を確認します。
