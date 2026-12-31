# kirimasim ファミリーの現状に照らした開発計画のレビュー

[English](family-review-2026-12-31.md) · [次の手順の提案](family-integration-proposal.ja.md) · [開発計画](../PLAN.ja.md) · [前回のレビュー](review-2026-12-24.ja.md)

2026-12-31 時点。kirimasim-regress [`3216adb35`](https://github.com/kurochan001/kirimasim-regress/commit/3216adb35a86ec4815ed2ba16ab73e823eaf45ae)、開発版 `0.1.1.dev0` が対象です。初回リリースは [v0.1.0](release-0.1.0-proposal.ja.md) です。計画の受入条件と、各ツールが現在読み書きするファイルを照合しました。以下の推奨案は承認待ちです。

[方針](#direction) · [利用側の変更](#contracts) · [検査 A〜F](#probes) · [20 リポジトリの一覧](#inventory) · [未確認](#limits)

<a id="direction"></a>

## 最初に変えること

先頭のジョブを起動できないと、次のテストの結果がどのツールにも届きません。まず [Issue 6](https://github.com/kurochan001/kirimasim-regress/issues/6) の対処を勧めます。次にテンプレートと DDR でカバレッジの分母を照合します。UVM 回帰の親ディレクトリを読む方法を決めるまでは、保存した段階ごとに調査できます。

| 順位 | 根拠 | 計画への反映案 |
| --- | --- | --- |
| 最優先 | [#6](https://github.com/kurochan001/kirimasim-regress/issues/6) は下記の 2 版で再現しました。[#3](https://github.com/kurochan001/kirimasim-regress/issues/3) は macOS で子プロセスが残る問題です。 | M1b の終了時の検査に 2 例を追加します。起動に失敗しても他のジョブとその報告を残します。子プロセスの後処理は別に検査します。 |
| 次 | 同じビンを読んでも、2 つの集計で達成率が異なります。テンプレートは波形を付けた再実行に対応しました。 | 2 つの利用側が固定している版で M3 の分母と M6 の再実行を検査します。波形については前回の依頼から状況が変わりました。 |
| 次 | VS Code は親ディレクトリを開けます。CLI は段階ごとの回帰と保存した計画を必要とします。 | F7 を 2 段階に分けます。まず段階ごとに失敗を読む方法を提案します。検証の段階と、並列化のために分けた同一計画の一部分を区別します。 |
| 別に決めること | UNR は深さを限った探索結果を書き出せます。証明と、対象点のレビューには、それぞれ有効な条件があります。 | M8 の証拠の受け渡しを使い、M3 の除外を変える前に G2 の照合方法を決めます。 |
| 相手側の仕様を待つもの | P9 と P11 の計画は提案中です。 | M6 ではテスト全体の再実行とファイルの比較を続けます。同じビルドで保存と復帰が仕様どおりに動いた時点で、チェックポイントからの復帰を再検討します。 |

## 現行のコマンドで調べる

まずディレクトリを見分けます。テンプレートでは `summary.json` のスキーマと段階の一覧を読みます。`regression.json`、`plan.json`、`results.jsonl` を持つ子を選びます。例では前後 2 回のシミュレーション結果が `before/sim` と `after/sim` にそろっているとします。前回の回帰が先に開始されたことを確認します。

```sh
kirimasim-regress triage after/sim --earlier before/sim --json
kirimasim-regress diff before/sim after/sim --json
kirimasim-regress seeds after/sim --json
```

README のシード 6 件の例を 2 回実行し、上の 3 コマンドを試しました。失敗グループは 1 件、判定の変化は 0 件、失敗したシードは 3 件でした。入力ファイルの内容は読み取りの前後で一致しました。ここで確認したのは通常の回帰です。3 段階の見本は検査 D で扱います。

元の実行対象、初回の合否、シード、試行番号を分析結果と一緒に残します。失敗だけを再実行すると、元の合格シードが片側にないと表示されます。修正の効果を判定するには、実行対象をそろえます。実験条件を確認できなければビルドとツールの固定版を照合します。[FAQ](../FAQ.ja.md#compare-selections) にシード 6 件の例があります。他の段階を見るときは、比較の両方で同じ段階を指定します。

<a id="contracts"></a>

## UVM のレビューから変わったこと

### 結果を作る側と固定した版

[テンプレートの版指定](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/tools.lock.json)では、シミュレータは `0.7.4`、回帰ツールは `ee3f6afd4` です。[DDR の版指定](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/tools.lock.json)はシミュレータが `0.7.5`、回帰ツールが `ee3f6afd4` です。どちらの回帰ツールも初回リリースより前のコミットです。まず各リポジトリが固定した組み合わせで試し、一時的なコピーで片方だけを入れ替えます。どの組み合わせで通ったかを記録します。

- テンプレートの[項目表の既定値](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/items.py)、[シミュレーションのランナー](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/regress/runners/sim.py)、[起動コマンド](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/dv.py)に、`--wave-rerun`、`wave_arg`、`--waves` の受け渡しが入りました。合否を決めるのは初回の試行です。[テンプレートの #1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1) は確認時点で open ですが、調べた版では 3 か所に対応があります。利用者が以前に複製したブックの既定値は別途確認します。
- [DDR のランナー](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/regress/runners/sim.py) は引数が異なります。[D5 の記録](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/docs/notes/d5-bench.md)では 105 回のシミュレーションにすべて合格しました。テストは 46 件、対応する検証項目は 112 件中 37 件です。2 番目の検査対象として使い、未着手の項目とテストの失敗を分けて集計します。
- テンプレートは[各段階の結果](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py)を `summary.json`（`kirimasim-uvm-template.regression/1`）にまとめます。[別の設計に適用した記録](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/docs/notes/m9-second-design.md)には、同じファイル名を 2 用途で使ったために起きた問題があります。カバレッジの要約と回帰全体の要約が同じツリーにあるので、スキーマを確認して読み分けます。

### カバレッジと合否

[kirimasim の `bea1b2a81`](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/README.md) で最新と記載されたリリースは `0.7.5` です。[CLI の仕様](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/CLI.md)では `kirimasim.result/1` を定めています。[カバレッジの仕様](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/ASSERTION_COVERAGE_SPEC.md)では `kirimasim.coverage/1` にビン名が加わりました。古い保存データには名前がない場合があります。[カバレッジの提案](kirimasim-coverage-proposal.ja.md)で挙げた [Issue 205](https://github.com/kurochan001/kirimasim/issues/205) はクローズ済みです。このツールの[読取処理](../../src/kirimasim_regress/run/kirimasim_coverage.py)は今もビンを通し番号で識別します。未達一覧の表示に名前を加えれば、該当箇所を探しやすくなります。保存した報告書や比較で使う識別子は維持します。

テンプレートの[判定処理](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/sim.py)はシミュレータの結果とログを照合します。終了コードが 0 でも UVM の失敗があり得ます。[ランナー](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/regress/runners/sim.py)は 1 ジョブに複数のテストをまとめられます。[報告書の生成処理](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/cov_report.py)は `run.json` を読みます。[テンプレートの #9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9) で依頼したケース一覧は、調べたランナーにはまだありません。これが書ければ、既存の `kirimasim-regress.kirimasim-cases/1` の読取処理で K1〜K3 を回帰全体で試せます。シミュレーションごとに 1 行を作り、シミュレータの終了コードが 0 でもテストが失敗する場合を含めて確認します。初回の試行が合格し、その中で合格した機能テストだけを加算します。

[テンプレートの #8](https://github.com/kurochan001/kirimasim-uvm-template/issues/8) は分母に関わります。シミュレータは `default` ビンのヒット数をマージし、達成率の計算から外します。下の比較では、この扱いが 2 つの集計で違いました。まず重み 1、しきい値 1 の通常ビンで照合します。一般の目標を比べる前に、しきい値、重み、集計範囲を記録します。

[既存のケース一覧](kirimasim-coverage-proposal.ja.md)のスキーマは `kirimasim-regress.kirimasim-cases/1`、各行のフィールドは `configuration, case, kind, result, run` です。`run` は、試行の出力ディレクトリから結果ファイルまでの相対パスです。テストを複数束ねると 1 階層深くなります。各パスを照合し、UVM とジョブ全体の判定を両方使います。シミュレータの終了コードだけではテストベンチで出た失敗を見逃します。

### 結果を読むツールと形式検証

[VS Code の手引き](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/README.md)には、テンプレートの親ディレクトリ、両方のログ、測定値、形式検証の結果、再実行、保存した比較の開き方が載りました。Issue [3](https://github.com/kurochan001/kirimasim-vscode/issues/3)、[4](https://github.com/kurochan001/kirimasim-vscode/issues/4)、[5](https://github.com/kurochan001/kirimasim-vscode/issues/5)、[6](https://github.com/kurochan001/kirimasim-vscode/issues/6)、[7](https://github.com/kurochan001/kirimasim-vscode/issues/7) はクローズ済みです。[Issue 8](https://github.com/kurochan001/kirimasim-vscode/issues/8) では、後から出たエラーの場所も求めています。[12 月の手引き](../UVM_TEMPLATE.ja.md)は当時の版で確認した記録です。最初のエラーは分類に使い、後のメッセージは試行のログからたどります。保存した比較を開くときは、両側の計画のダイジェストと `results.jsonl` のハッシュを確認します。

[kirima-db](https://github.com/kurochan001/kirima-db/blob/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/docs/USER_MANUAL.md) は回帰ディレクトリを直接読めます。合格した試行は要約を、診断用の試行は波形を別々に残せます。[データベースの Issue 1](https://github.com/kurochan001/kirima-db/issues/1) が扱うのは、作った後で証拠を参照する段階です。テスト、シード、試行ディレクトリの対応を保ちます。複数のシミュレーションを束ねるランナーでは、ケースごとのサブディレクトリも必要です。

[UNR](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/kirimasim_unr/regress.py) は `analyze --regress-out` で `kirimasim-regress.formal/1` を書けます。[G1 と G2](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/docs/development-priorities.ja.md) には、証明をどう表すか、点と証拠をどう指定するかが残っています。M8 には探索した深さを残します。[UNR の提案](unr-review-proposal.ja.md)では除外を人が判断します。見つかった入力列はテストの材料にし、そのテストが通常のシミュレーションで初回に合格した段階でヒットを数えます。

### 順序を決めるための補足

- [テンプレートの M9 の試行](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/docs/notes/m9-second-design.md)と DDR で、横展開を試す材料が 2 つそろいました。スクリプト自体を起動できないと、テンプレートがテストの失敗（1）と実行不能（3）を区別する前に止まります。起動時のエラーはこちらで記録し、起動後に返したコードにはランナーに対する計画の規則を使います。
- [P9](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/notes/p9-simulation-control-plan.md) と [P11](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/notes/p11-checkpoint-triage-plan.md) の文書は提案中です。ビンの名前にはすでに仕様があり、対話制御と独立に表示の改善を検査できます。

<a id="probes"></a>

## この版で確かめたこと

macOS、Python 3.14.7 を使いました。一時ディレクトリを新しく作り、下に記した版のファイルを読みました。他のリポジトリの作業ツリーは変更していません。

| 検査 | 観測結果 | 繰り返し方 |
| --- | --- | --- |
| A. ローカル起動 | 並列数 1 で [`3216adb35`](https://github.com/kurochan001/kirimasim-regress/commit/3216adb35a86ec4815ed2ba16ab73e823eaf45ae) と `v0.1.0` はともに検査が 0、`run` が 1 でした。先頭で `PermissionError` が出て次は起動せず、`regression.json` は `finished=false` でした。`results.jsonl`、`summary.md`、`junit.xml` が残りませんでした。 | 下のテスト 2 件の計画を使います。終了コードだけを見ると、判定が残らなかったことに気付けません。各ファイルを確認します。両方を実行可能にした対照例では両版とも終了 0 で完了し、3 ファイルすべてができました。 |
| B. 波形の要求、F8 | どちらの条件でも初回と診断用の試行が失敗し、2 回目には `wave=true` が付きました。`wave_arg` のある場合だけ `--waves` が渡り、2 回目のディレクトリに目印ができました。 | 必ず失敗する Python スクリプトに `out_arg = "--out"` を指定します。受け取った出力先を作り、`--waves` があるときだけ目印を書きます。`wave_arg = "--waves"` の有無を変え、別々の出力先で `--wave-rerun` を試します。引数の検査です。 このフラグは要求の記録です。波形を開く前に出力ファイルを確認します。 |
| C. 同じビンでも集計が違う | `default` のヒット数を 0、1、41 にすると、こちらは順に 1/2、1/2、1/2、テンプレートは 1/3、2/3、2/3 でした。通常ビンの名前だけを変えても、こちらの点とカウントは同一でした。 | [読取テストのデータ](../../tests/test_kirimasim_coverage.py)で 1 インスタンス、通常ビンのヒット数 `[1, 0]`、既定ビン 1 個を使います。こちらのグループ判定と、テンプレートから切り出した `summarize`、`_bins`、`_code` に同じ入力を渡します。コードの測定点は空です。シミュレーションは実行していません。 |
| D. 3 段階の回帰、F7 | [拡張機能の見本](https://github.com/kurochan001/kirimasim-vscode/tree/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/docs/example/uvm-regression)の親に `triage` を実行すると `regression.json` がなく終了 1、各子では `plan.json` がなく終了 2 でした。 | 要約、3 段階のメタデータと結果行をコピーし、各ディレクトリで `triage <directory> --json` を実行します。実際の出力で試すには各段階の計画も要ります。 |
| E. 試行ごとのデータベース | [データベースの見本](https://github.com/kurochan001/kirima-db/tree/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/samples/material/regression)に `kirima-db regress` を実行し、4 試行から 4 DB ができました。波形は 1 件です。シード 2 の試行 1 と 2 は別々です。`triage` は 1 グループ、自己比較では判定の変化 0 件、診断用の行 2 件でした。 | 見本を一時ディレクトリにコピーし、下の 3 行を実行します。試行の組み合わせを `results.jsonl` の 4 行と照合します。 |
| F. 形式検証の記録 | UNR の書き出しと [M8 の読取処理](../../src/kirimasim_regress/run/formal.py)で `unreached` が一致しました。`min_depth = 16` のとき、深さ 8 は不合格、16 は合格でした。 | 下の合成データを 2 つの深さで使い、保存した探索結果の判定規則を検査します。チェッカーとソルバーは実行していません。 |

### A. ジョブが起動できない場合

実行ビットが有効なファイルシステムに空のディレクトリを作ります。下の計画を `plan.toml` に保存します。`a.sh` と `b.sh` の両方に `#!/bin/sh` と `exit 0` の 2 行を書き、前者を 0644、後者を 0755 にします。`kirimasim-regress plan validate plan.toml` と `kirimasim-regress run plan.toml -j 1 --out results` を別々に実行します。

```toml
[plan]
name = "launch"
[defaults]
timeout = "1m"
[[item]]
id = "RUN-1"
title = "Launch one"
[[item.test]]
name = "launch"
script = "a.sh"
[[item.test]]
name = "later"
script = "b.sh"
```

### C.1. 新旧の入力のビン名

`794a6c686` で[ae8da52db のカバレッジ仕様](https://github.com/kurochan001/kirimasim/blob/ae8da52db880ebe3291d71e5735296683cb8374c/docs/spec/ASSERTION_COVERAGE_SPEC.md#L249)と[手元の検査データ](../../tests/test_kirimasim_coverage.py)を使いました。インスタンスは `read` と `write` の 2 つです。それぞれに通常ビンを 2 つ、既定ビンを 1 つ置きました。通常ビンのヒット数は両インスタンスでシード 1 が 1 と 0、シード 2 が 0 と 0 です。目標の実績は 2/4 のままでした。既定ビンに各 41 回のヒットを与えたとき、最初のケースの保存値は `[1, 0, 41, 1, 0, 41]` で始まりました。

入力は 6 通りです。名前の省略、`empty` と `full` の指定、名前の入れ替え、両方を `empty` にした場合に加え、既定の回数だけを 0 から 1 と 41 に変えました。一時ディレクトリ内の元の結果の写しを取り除いてから、報告書を作り直しました。点集合、目標の判定、Functional coverage シートのセルは一致しました。旧入力との比較はすべて `same` でした。回帰の場所を除くとシードの助言も一致しました。観測記録には、異なるファイルのハッシュとカウントが残りました。

未達の点はどのブックでも `top.watch::seen#read.value[1]` と `top.watch::seen#write.value[1]` です。インスタンスを区別し、同じ識別子を保ちます。名前を表示する[Issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9)は未完了です。未確認のことは、元の名前の表示、除外の引き継ぎ、新しいシミュレータのビルドのデータを使った判定です。その版で 6 例を繰り返し、除外を使い直す前に点の ID を照合します。

### C.2. 実際のシミュレーション結果 1 件と 2 件

macOS arm64 で回帰ツール `b3d46b11c`、[a7fa60452 のテンプレートのランナー](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/regress/runners/sim.py)、Accellera UVM `2020.3.2` を使いました。[テンプレートの固定版](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/tools.lock.json)に対し、シミュレータのアーカイブとライブラリのツリーを照合しました。[DDR の 8e4f3f11d の固定版](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/tools.lock.json)にある手元のシミュレータでも繰り返しました。後者は表示した版とコミットを照合しました。元の配布アーカイブは手元にありませんでした。[ba3ac92a1 のカバレッジ仕様](https://github.com/kurochan001/kirimasim/blob/ba3ac92a1bf53382cd2ba72ad0336c95d40e13d1/docs/spec/ASSERTION_COVERAGE_SPEC.md#L249)では 0 ヒットの通常ビンも含め、既定ビンの回数は別に扱います。

テンプレートの一時チェックアウトで、計画にある `--seed` と `--out` をスクリプトに渡します。次の指定をシード 1、2 枠で実行しました。2 ジョブとも合格です。2 行目の 2 件は 1 ジョブに属します。

| 引数 | 試行の出力からの相対パス | ランナーが書いたケース一覧 |
| --- | --- | --- |
| `--test t_smoke` | `result.json` | なし |
| `--test t_smoke t_commands` | `t_smoke/result.json` と `t_commands/result.json` | なし |

出力を新しいディレクトリに複製し、[現行のケース一覧](kirimasim-coverage-proposal.ja.md)を手で置きました。各行には構成 `cmd_dma`、各テスト名、種類 `functional`、判定 `pass`、上のパスを書きました。各行の結果とカバレッジの SHA-256 を照合しました。`tb_top.u_dut.u_state_checker.cg_arbiter` について項目の目標を 1% にし、複製に `run --coverage` を使いました。

| ケースの証拠 | 到達した点 | 目標の判定 |
| --- | ---: | --- |
| スモークだけ | 0/19 | 未達 |
| 両方 | 4/19 | 達成 |
| t_commands だけ不合格か診断に変える | 0/19 | 未達 |
| 全件が不合格か全件が診断 | 加算できるケースなし | 未測定 |
| 一覧を消す、出力の範囲外を指す、カバレッジに空白を 1 バイト足す | 有効な測定なし | 未測定 |

どちらのビルドでも表の結果は同じでした。結果 1 件の点は 952、達成率の分母に入るビンは 720 でした。既定ビンは 1 行でヒット数は 0 でした。記録したカウントは目標の外に置きました。0 以外の例は[前の検査](#c1-新旧の入力のビン名)にあります。`0.7.4` はビン名のない入力でした。`0.7.5` では空でない名前が 721 件あり、うち 300 件がカバーポイントの通常ビンでした。保存した点集合にビン名は残りませんでした。[Issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9) は未完了です。元の結果ファイルとカバレッジファイルはすべて SHA-256 が一致しました。

今回の一覧は検査側で用意しました。書き出す側は[テンプレートの Issue 9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9) で追跡しています。対応したら、テンプレートの出力した一覧と判定で繰り返します。現状でシミュレーションの成功から分かるのはランナーの合格までです。目標の判定には一覧が必要です。

### D. 3 ディレクトリの意味

[書き出す側](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py)は、各段階を `sim`、`evidence`、`formal` と呼びます。エディターの見本には順に 4、1、1 行の試行があり、計画の写しは含まれません。検証項目、ジョブ、シミュレーションを別々に数えます。たとえば 1 ジョブでテストを 2 つ起動すると、それぞれにシード、ログ、結果がありますが、初回のジョブの判定は 1 件です。結果を読む側では、試行を識別する値に段階名も添えます。

### D.1. 計画の写しがそろった 2 回の要約

`445270bd3` で独立したスクリプトの結果を複製し、[テンプレートの書き出し処理](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py)と[エディターの読み込み処理](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/service/kirimasim_reader/uvm_regression.py)を使いました。各段階に `plan.json`、`regression.json`、`results.jsonl` がそろっています。同じテスト名とシードを各段階で使いました。検査用に項目の判定を与え、テンプレートの `gather` と `write` を実行しました。エディターのサービスは、前回の親から 6 試行、今回の親から 10 試行を読みました。

| 段階 | 前回のジョブ | 今回のジョブ | 今回の試行数 | グループ数 | 失敗したシード数 |
| --- | --- | --- | ---: | ---: | ---: |
| sim | 合格 2 | 不合格 1、合格 1 | 3 | 1 | 1 |
| evidence | 不合格 1、合格 1 | 不合格 1、合格 1 | 3 | 1 | 1 |
| formal | 合格 2 | 起動エラー 2 | 4 | 1 | 2 |

各段階で[前述のコマンド](#現行のコマンドで調べる)を 3 つ実行しました。`diff` では同じ段階どうしを比較しました。今回の sim のシード 7 は初回が不合格、診断用の試行が合格でした。最初の不合格がグループに残りました。formal の起動エラーは 2 件で、診断を含めるとエラーが 4 件ありました。判定に使ったのは初回の 2 件です。読み込み前後で元の各ファイルのハッシュを照合し、すべて一致しました。

新しい複製で 1 か所ずつ変えました。エディターのサービスは結果ファイルの欠落に `PART_UNREADABLE`、ジョブ数の変更に `SUMMARY_MISMATCH`、要約にない段階の存在に `PART_NOT_LISTED` を報告し、未知のスキーマを拒否しました。`finished=false` の段階はその値とともに残りました。計画を消した場合と取り違えた場合は、どちらもその段階の `triage` が 2 を返しました。比較元の開始時刻が後の場合も 2 でした。比較元の実際の時刻を保ちます。

テンプレートは固定名を使います。隣の段階やルート外を指す `directory` フィールドを追加しても読み込み先は変わりませんでした。同じテスト名だけではジョブを特定できません。段階、テスト、シード、試行を一緒に扱います。項目数は別に[ブックを使った検査](wave-rerun-proposal.ja.md#テンプレートの報告での試行の数え方)で確かめました。この例での UVM 実行と形式検証は未確認です。固定版のテンプレートの小さな計画と実際のケースごとの記録で繰り返します。

### D.2. 実際のシミュレーションの読み込み

`b3d46b11c` と `a7fa60452` の[テンプレートのドライバー](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/scripts/dv.py)を使い、一時ディレクトリで `python scripts/dv.py regress --tag smoke --jobs 2 --out work/trial --wave-rerun` を実行しました。1 回目は 11 ジョブが合格しました。要約の処理がシミュレータの固定版と異なるソースを検出し、3 を返しました。[固定版の統合ツール](https://github.com/kurochan001/kirimasim/blob/52b90da9e71db162c4394e8cb304a5aff1f72f81/tools/merge_coverage.py)をそろえた新しいディレクトリで繰り返すと、2 回目のドライバーは 0 を返し、要約とブックを作りました。波形引数に関する警告は 0 件でした。

書き出し側は選択を一部と記録しました。記載されたのは `sim` だけで、11 ジョブ、11 合格、不合格と診断の試行は 0 件でした。`work/trial/sim` に `triage`、同じ結果どうしの `diff`、`seeds` を `--json` 付きで実行しました。いずれも 0 を返し、グループ 0 件、判定の変化 0 件、順位が付いたシード 11 件でした。各読み込みの前後で `results.jsonl` の SHA-256 は一致しました。証拠と形式検証の段階は選択外です。ここでは実際の 1 段階を確認しました。結果をまとめる前に、D.1 で 3 段階のフォルダを検査します。

### D.3. 最初の不合格が出た段階

D.2 と同じ条件で、新しいディレクトリに `--evidence` を加えて再実行しました。テンプレート自身の要約と [3702485c3 のエディターのサービス](https://github.com/kurochan001/kirimasim-vscode/blob/3702485c3667a5ddff7551bec6cba7c36c3f84fa/service/kirimasim_reader/uvm_regression.py)を使いました。ドライバーの終了コードは 1 でした。要求の変更はスモークの選択で、その結果に依存する証拠の判定を求めたことだけです。

| ディレクトリ | ジョブ | 合格 | 不合格 | グループ | 不合格シード |
| --- | ---: | ---: | ---: | ---: | ---: |
| `sim` | 11 | 11 | 0 | 0 | 0 |
| `evidence` | 27 | 5 | 22 | 21 | 22 |

読み込み処理は 2 段階とも開き、各段階の完了を確認し、警告は 0 件でした。要約には `partial=true` が残りました。不合格の 22 件は選択を絞った回帰での証拠の判定です。シミュレーションの失敗と数えると調査先を誤ります。ドライバーはシミュレーションの段階だけで波形付きの再実行を求めました。ログを 38 件確認し、診断の行は 0 件でした。

D.2 と同じ 3 コマンドは各段階で 0 を返しました。自己比較での変化はどちらも 0 件です。各コマンドの後で親の下の入力すべてのハッシュを照合し、一致しました。親の `triage work/trial --json` は `regression.json` がなく 1 を返しました。現行版で調べるには、`kirimasim-regress triage work/trial/evidence --json` を実行し、不合格の目標と `work/trial/sim/regression.json` の選択を照らし合わせます。元の要約を両方の段階と一緒に保管します。

### E. 試行ごとにデータベースを 1 件作る

見本を `regression` という名前でコピーし、その親で実行します。`databases` には新しい出力先を使います。

```sh
kirima-db regress regression --out databases
kirimasim-regress triage regression --json
kirimasim-regress diff regression regression --json
```

### F. 深さを限った探索結果

下の合成した結果を検査名 `p` で `manifest` に渡します。ツールは `fixture` 1 個、版は `1` とし、実行時間の表は空にします。返された JSON を試行の `out/formal.json` に書きます。`formal.collect` にそのファイルと規則 `check = "p"`、`expect = ["unreached"]`、`min_depth = 16` を渡します。引き継がれるのは探索結果です。

```json
{"verdict":"UNREACHABLE","reason":"EXAMPLE","search":{"verdict":"INCONCLUSIVE","reason":"NOT_REACHED_WITHIN_DEPTH"},"backends":{"native":{"status":"NOT_REACHED"}}}
```

<a id="inventory"></a>

### G. テストの共用と分割実行

[Issue 4](https://github.com/kurochan001/kirimasim-regress/issues/4) と [Issue 5](https://github.com/kurochan001/kirimasim-regress/issues/5) では、`794a6c686` で 2 項目と[診断の試行の検査](wave-rerun-proposal.ja.md#検査で分かったこと)に使ったランナーを使いました。両項目ともシード 7 と 8 を指定しました。同じテスト名を使うと終了コードは 2 でした。2 件目の名前を変えると同じ作業を 2 回実行しました。初回の不合格 2 件は診断用の 2 件が合格しても不合格のままでした。

2 枠で `--wave-rerun` を指定すると、全体の記録は初回 4 行、診断 2 行です。`--item` で一方ずつ選ぶと、各回が初回 2 行、診断 1 行、選択外の項目 1 件でした。3 回とも計画のダイジェストは同じでした。テスト名、シード、試行、分類の組を重複も数えて比べました。選択が補い合う 2 回を合わせると全件の実行と一致しました。一方を 2 回使えば初回のジョブ 2 件が重複し、別の 2 件が欠けます。ダイジェストだけでは、結果がそろったかは分かりません。

手元でディレクトリを分けて検査しました。共有するテストの判定、報告の統合、別のマシンでの実行は未確認です。結果を合わせる前に、選んだジョブ全体と初回と診断の組を照合します。

## 確認した 20 リポジトリ

各プロジェクトをどの検査に使うかを挙げます。上で実測を記したもののほかは提案です。各ツールが出した判定を入力と一緒に残します。

2026-12-31 に各リポジトリの `main` を fetch し、次の版の README を読みました。版のリンクはそのコミットの README を開きます。Issue の状態は同日の GitHub の記録です。

| 用途 | 確認した版 | この版にあるもの | 次の照合 |
| --- | --- | --- | --- |
| シミュレータ | [kirimasim `bea1b2a81`](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/README.md) | 0.7.5 でビン名の仕様が入った。 | [実行結果](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/CLI.md) と同じ実行のカバレッジを組にする。固定版とリリース版でビン名を照合し、失敗した場合も両方のファイルを残す。 |
| 言語テスト | [kirimasim-tests `1d0b6db03`](https://github.com/kurochan001/kirimasim-tests/blob/1d0b6db0367e8bebaeac642648a938e52f56af17/README.md) | 一覧でシミュレーションと形式検証を区別。 | 固定 ID で再実行できるシミュレーション 1 件と、拒否が正しい例 1 件を選び、拒否された段階と理由を照合する。 |
| UVM テスト | [kirimasim-uvm-tests `13817ca9c`](https://github.com/kurochan001/kirimasim-uvm-tests/blob/13817ca9c9abfeb67f3e2293bf797a4fa0d18e94/README.md) | 動かすテストと、拒否を確認するテストを区別。 | 固定した同一の部分集合で照合してから規模を広げる。未対応とタイムアウトはシードとともに残す。 |
| UVM テンプレート | [kirimasim-uvm-template `55ec4bfe2`](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/README.md) | 波形付きの再実行と再現用の乱数指定がスクリプトまで届く。 | 単一ケースと複数ケースのジョブを 1 件ずつ使い、実際のビルド、テスト、シードをたどる。 |
| エディター | [kirimasim-vscode `f7f0e2f69`](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/README.md) | テンプレートの要約を開き、保存結果のハッシュを確認。 | 3 段階を開き、失敗からソース、ログ、波形に進む。コピーの結果を 1 行変え、古い比較の参照が拒否されるか調べる。 |
| UNR | [kirimasim-unr `8c8b38241`](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/README.md) | 形式検証の書き出しは実装済み。除外の受け渡しは U5。 | 深さを限った結果と期限が切れた承認を別々に検査し、どちらも生のヒット数を残す。 |
| 形式検証 | [kirimasim-formal `5869a35d3`](https://github.com/kurochan001/kirimasim-formal/blob/5869a35d344e6f073806e178faa0c42323472db1/README.md) | プロパティごとの判定を `report.json` に出力。 | ランナーで検査器の判定とトレースを読み、M8 にエンジン、版、深さを残す。 |
| 第 2 の検査器 | [kirimasim-formal-native `179ed5d0b`](https://github.com/kurochan001/kirimasim-formal-native/blob/179ed5d0b443d22682fdeb1bf351408bf21f216a/README.md) | 独立した実装で同期設計を照合できる。 | 同じプロパティ、仮定、深さで照合する。検査器間の不一致を明示する。 |
| 形式検証の共通例 | [kirimasim-formal-tests `5d70122c9`](https://github.com/kurochan001/kirimasim-formal-tests/blob/5d70122c9d6ea34392c8ad28f2825f62fa137cb5/README.md) | 深さを限った検査、証拠、再生を共通の例で記録。 | 共通例から到達の証拠と深さを限った未達を 1 件ずつ選び、再生の成否を別に残す。 |
| 混合信号 | [kirimasim-ams `21c351a15`](https://github.com/kurochan001/kirimasim-ams/blob/21c351a15f5821734bab2e35362e0c6b9c181777/README.md) | VPI を通してデジタル信号と過渡解析を接続。 | ランナーが 1 測定値に単位とサンプル時刻を添え、M7 で指定した限界値と比べる。 |
| 協調シミュレーション | [kirimasim-fmi `3b7c22a5f`](https://github.com/kurochan001/kirimasim-fmi/blob/3b7c22a5ff609fdacad8dda705753950dd321ad3/README.md) | Python のマスターで FMI 3 の協調シミュレーションを制御。 | 値、単位と一緒に通信刻みを記録し、2 種類の刻みを比べてから許容差を決める。 |
| 回路シミュレーション | [kirimaspice `9228bdf65`](https://github.com/kurochan001/kirimaspice/blob/9228bdf65e300d76a12ef0b58ffaf91ca4285536/README.md) | ビルドした版と自前のテスト群の結果を記録。 | 解析解のある小回路を選び、M7 の測定値の単位を確認する。 |
| 性能 | [kirimasim-bench `5f289163a`](https://github.com/kurochan001/kirimasim-bench/blob/5f289163a4140beb12f3c6d1f2d9530581017456/README.md) | 入力を固定した UVM の例をベンチマークに追加。 | 例の ID、設定、経過時間を組にする。同じ測定手順を再現できる場合に M7 の限界値を使う。 |
| ハンドブック | [lsi-verification-handbook `48f8f32cd`](https://github.com/kurochan001/lsi-verification-handbook/blob/48f8f32cd9064c42273941537047b823cafa6f2b/README.md) | 夜間実行と受入用の例題がある。 | 受入に使った固定版を比較元にする。新版を試すときは追加と欠落の ID を別々に記録する。 |
| 全体の管理 | [kirima-meta `5ec859462`](https://github.com/kurochan001/kirima-meta/blob/5ec8594628741fb5c9db0ab0d8a2f6cb452d67be/README.md) | 版の照合と最小回帰を実装済み。 | [最小回帰](https://github.com/kurochan001/kirima-meta/blob/5ec8594628741fb5c9db0ab0d8a2f6cb452d67be/tests/smoke/regress_min/run.py)は小さいままにする。結果行の照合時は書き手と読み手のコミットを記録する。 |
| プロジェクト生成 | [kirimasim-uvm-builder `8ba36c23b`](https://github.com/kurochan001/kirimasim-uvm-builder/blob/8ba36c23b0be555961ab9ba8241a76b6499dca56/README.md) | テストとエディターのタスクを含む ZIP を生成。 | 新しい表の既定値と既存のブックを照合する。生成に使ったテンプレートのコミットを記録する。 |
| DDR の設計 | [kirimasim-uvm-ddr `89c535363`](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/README.md) | D5 の回帰に記録あり。D6 以降の目標は今後の課題。 | D5 で別のランナー、テストが一部だけ埋まった計画、異なるシミュレータ固定版を検査する。 |
| UVM ライブラリ | [kirima-uvm `9c4ed797e`](https://github.com/kurochan001/kirima-uvm/blob/9c4ed797e6c548fa7c8fb445095e44477062c0c8/README.md) | テンプレートでこのライブラリの固定版を選べる。 | ビルドごとに選んだライブラリとコミットを残す。版を変えたら実験の入力を改めて照合する。 |
| 実行データベース | [kirima-db `1f43c3a68`](https://github.com/kurochan001/kirima-db/blob/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/README.md) | 回帰から試行ごとに DB を作る機能がある。 | 同じシードの両試行を残し、診断の記録から元のデータを探す。階層形式と単一ファイル形式を両方試す。 |
| 静的検査 | [kirima-lint `311664d5c`](https://github.com/kurochan001/kirima-lint/blob/311664d5c7bab270b93756996c5854c45d525a8d/README.md) | 報告を SARIF 2.1.0 に出力できる。 | 専用のスクリプトで正常例と意図的な指摘 1 件を試す。規則 ID とソース位置をシミュレーションのエラーと分けて残す。 |

<a id="limits"></a>

## 未確認のこと

テンプレートの固定版で残りの段階を含む全計画を試します。依存を 1 つずつ入れ替え、同じ計画を再実行します。新規作成したブックと既存のブックの両方を macOS と Linux で確かめます。[UVM の記録](uvm-triage-proposal.ja.md)の 3 例を Surfer の画面で開き、カーソル位置と照合します。Issue 3 と 10 については [macOS でのジョブの検査](m1b-proposal.ja.md#macos-で残った子プロセス)を参照してください。実際の Slurm への投入、分散 CI、VS Code の画面、DB 作成後の証拠の参照、証明の検査、ほかのプロジェクトの例は今回未実行です。[提案](family-integration-proposal.ja.md)に次の検査を記します。
