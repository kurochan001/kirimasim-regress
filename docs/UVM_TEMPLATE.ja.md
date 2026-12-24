# kirimasim-uvm-template と組み合わせて使う

[English](UVM_TEMPLATE.md) · [プロジェクトの README](../README.ja.md) · [FAQ](FAQ.ja.md) · [設計計画](PLAN.ja.md)

[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) は、写して使う UVM の検証環境です。検証項目表、テストベンチ、ランナーを持っています。回帰の実行と判定は kirimasim-regress が受け持ち、保存した結果は [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) で見られます。このページでは、それぞれの分担と、失敗から修正までの進め方を説明します。

特に書いていない限り、内容は 2026-12-24 に試したものです。テンプレート `1c39c8a`、kirimasim-regress `ee3f6af`、kirimasim 0.7.1（`e7a1e0c8`）、Python 3.13、CPU 2 個の Ubuntu 24.04 を使いました。UVM は 2020.3.1（accellera-official/uvm-core の `78c0654`）です。固定版の 2020.3.2 は、その作業環境から取得できませんでした。2020.3.2 でも同じ手順を確かめてください。

[それぞれの分担](#それぞれの分担) · [回帰を実行する](#回帰を実行する) · [失敗から修正まで](#失敗から修正まで) · [失敗をまとめる](#失敗をまとめる) · [VS Code で結果を見る](#vs-code-で結果を見る) · [足りないもの](#足りないもの)

## それぞれの分担

![テンプレートは検証項目表とランナーを持つ。kirimasim-regress は計画を検査し、ジョブを起動し、その証拠を判定する。保存した結果は dv.py、CI、Excel、kirimasim-vscode が読む。](images/uvm-template-roles.ja.svg)

| 仕事 | テンプレート | kirimasim-regress | kirimasim-vscode |
| --- | --- | --- | --- |
| 何を検証するか | Excel の検証項目表と、その TOML の写し | 写しを検査する（`plan validate`、`plan check`） | - |
| テストベンチのビルド | `sim.py`。同じビルドを使うテストでは 1 回だけ | - | - |
| 実行 | ランナーが kirimasim、UVM、検査器を起動する | シード、`-j`、時間の上限、すべてのプロセスの終了 | - |
| シミュレーション 1 回の判定 | `scripts/verdict.py` がログと結果ファイルを読み、`junit.xml` を書く | 終了コードと `junit.xml` を使う | - |
| 限界値とフォーマルの判定 | ランナーが `measurements.json` と `formal.json` を書く | 表の限界値と規則を当てはめる | - |
| カバレッジ | `dv.py cov-report` が集計し、`evidence.py` が判定する | kirimasim のものはまだ読まない | シミュレーション 1 回のファイルを開く |
| トリアージ | もう一度実行するコマンドを示す | `triage`、`run --rerun`、`bisect`、`diff`、`view` | 試行の一覧と `output.log` を示す |
| 報告書 | 1 つの要約、サインオフの記録 | `report.xlsx`、`junit.xml`、`summary.md` | - |

## 回帰を実行する

テンプレートには、このツールを呼び出す専用のコマンドがあります。テンプレートの[ユーザーマニュアル](https://github.com/kurochan001/kirimasim-uvm-template/blob/main/docs/manual/USER_MANUAL.ja.md)に従って、`KIRIMA_TOOLS` で指定したディレクトリに kirimasim-regress を取得しておきます。

```sh
python3 scripts/dv.py regress --tag smoke --out work/regress/first
```

シミュレーション 11 回が、ビルドを含めて 36 秒で終わりました。`--evidence` と `--formal` を付けると回帰が 2 つ増えるので、出力は最大 3 つの部分に分かれます。

| ディレクトリ | 内容 | 読むもの |
| --- | --- | --- |
| `first/summary.md`、`summary.json` | 全部分の判定、失敗、カバレッジ、版 | 人、`dv.py signoff` |
| `first/sim/` | シミュレーションの回帰 | このページのすべてのコマンド |
| `first/evidence/` | アサーション、cover、カバーグループを根拠にする項目 | `triage`、`report` |
| `first/formal/` | フォーマルの対象を根拠にする項目 | `triage`、`report` |
| `first/coverage/` | 合格した実行のカバレッジの集計 | 人、`dv.py unr` |

このツールのコマンドには、上のディレクトリではなく、`work/regress/first/sim` のような 1 つの部分を渡します。

検証項目表を、このツールから直接実行することもできます。その場合、カバレッジの集計と共通の要約は作られません。

```sh
kirimasim-regress run vplan/cmd_dma_items.toml --root . --tag smoke --out work/direct
```

## 失敗から修正まで

![5 つの手順。triage でまとめ、run --rerun と view で見て、bisect で変更を探し、run --rerun と diff で確かめ、失敗したシードを計画に残す。](images/failure-to-fix.ja.svg)

試行では、テンプレートの `mutants/` にある不具合 `crc_lost_term` を、無害なコミットの間に 1 つのコミットとして入れました。先に `KIRIMASIM` と `UVM_HOME` を絶対パスで設定します。`bisect` は専用の作業ツリーを使い、そこには `third_party/uvm` がないためです。

```sh
P=vplan/cmd_dma_items.toml
N=work/regress/night/sim

kirimasim-regress triage $N
kirimasim-regress bisect $P --repo . --good <commit> --bad HEAD --failed $N \
    --test t_smoke --seed 1 --out ../bisect-1
kirimasim-regress run --rerun $N --root . --out work/confirm
kirimasim-regress diff $N work/confirm
```

| 手順 | 試行の結果 | いまの制限 |
| --- | --- | --- |
| `triage` | 次の節の 2 つの規則を使うと、`smoke` の失敗 9 件が 1 グループになった | 規則がなければ 9 グループ |
| `run --rerun ... --wave-rerun` | 失敗を同じシードで繰り返す | ランナーが `--waves` を受け取るまで波形は出ない（[#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1)） |
| `view` | ウィンドウでは未確認。ランナーが `--waves` を受け取るようにした写しでは、波形を見つけた | UVM のエラーの時刻が分からず、カーソルは先頭のまま |
| `bisect` | 5 つのコミットから正しい 1 つを、4 回・29 秒で特定した | テンプレートにビルド失敗用の終了コード（[#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4)）、計画に `build_exit_codes` が必要。それまでは、ビルドできないコミットも失敗と数える |
| 修正後の `run --rerun` | 失敗した 2 件だけを実行し、どちらも合格した | 回帰と一緒に保存した計画を使う |
| `diff` | 判定が変わった 2 件を示した | 再実行しなかったテストは `missing` と出る。ランナーが `experiment.json` を書くまで、変化はすべて `unverified`（[#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3)） |

直した後は、失敗したシードの行を検証項目表に足し、`[2476748179]` のように角括弧で書きます。以後の回帰で毎回実行されます。再実行が合格しても、最初の結果の失敗は置き換わりません。

## 失敗をまとめる

`triage` は、数値、時刻、パスを置き換えた後の最初のエラーが同じなら、1 つのグループにまとめます。テンプレートのメッセージはテストの名前で始まり、スコアボードはデータを `0x` なしで出すので、そのままでは 1 件ずつ別になります。計画に次の 2 つの規則を足すとまとまります。

```toml
[[triage.signature_rules]]
pattern = '^\w+ seed \d+: '
replacement = ""

[[triage.signature_rules]]
pattern = '\b(?=[0-9a-f]*\d)[0-9a-f]{4}(?:[0-9a-f]{4})?\b'
replacement = "<number>"
```

| 規則 | 失敗 11 件（不具合を 3 つ仕込む） | 失敗 9 件（不具合を 1 つ仕込む） |
| --- | ---: | ---: |
| なし | 11 グループ | 9 グループ |
| テストの名前 | 11 グループ | 9 グループ |
| `0x` のない数値 | 6 グループ | 5 グループ |
| 両方 | 1 グループ | 1 グループ |

どちらの回帰でも、失敗はすべて「完了エントリのワード 0 が違う」という同じ症状でした。1 つ目の回帰は 580 秒で打ち切ったため、残り 2 つの不具合が表れるテストまで進んでいません。同じグループは同じ症状という意味で、同じ原因とは限りません。決める前に、代表の実行を読んでください。

この 2 つの規則は、アサーションが失敗したときには役に立ちません。ランナーは `the exit code is 1` と報告するので、まったく違うアサーションの失敗が 1 つのグループに入ります。同じ日の後の試行では、仕込んだ不具合 10 個のうち 9 個がこうなりました。このようなグループでは、それぞれの `out/run.log` か `out/result.json` で最初のエラーを読んでください。[2026-12-24 の提案](notes/uvm-triage-proposal.ja.md)がこの点を扱います。

ブックでは、シート `about` のフィールド `triage.signature_rules` に、規則を JSON の配列で書きます。テンプレートには、規則を最初から入れておくことを依頼しました（[#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2)）。

## VS Code で結果を見る

kirimasim-vscode の `Open Results…` で、`work/regress/first/sim` のような 1 つの部分を開きます。下の表は、`cbd4c20` のリーダーで確かめたものです。VS Code 自体は起動していません。

| したいこと | いま | 依頼した Issue |
| --- | --- | --- |
| `dv.py regress` のディレクトリを開く | `manifest.json does not exist` で開けない。部分ごとに開く | [vscode #3](https://github.com/kurochan001/kirimasim-vscode/issues/3) |
| UVM のメッセージを読む | プレビューに出るのは `output.log`（ランナーの 4 行）。`out/run.log` はエディターで開く | [vscode #4](https://github.com/kurochan001/kirimasim-vscode/issues/4) |
| 最初のエラーのソース行と波形を開く | 手作業 | [vscode #4](https://github.com/kurochan001/kirimasim-vscode/issues/4) |
| 症状ごとの失敗と、新しい失敗を見る | 端末で `triage`、`diff` | [vscode #5](https://github.com/kurochan001/kirimasim-vscode/issues/5) |
| 失敗をもう一度実行する | 端末で `run --rerun` | [vscode #6](https://github.com/kurochan001/kirimasim-vscode/issues/6) |
| 測定値とフォーマルのチェックを見る | `results.jsonl` と `report.xlsx` | [vscode #7](https://github.com/kurochan001/kirimasim-vscode/issues/7) |

UVM のテストを `result.json` だけで判断しないでください。kirimasim は `UVM_ERROR` をエラーに数えないので、失敗したテストのファイルでも終了コードは 0、エラーは 0 件になります。

## 足りないもの

このリポジトリの指摘 F1〜F14 は、[2026-12-24 のレビュー](notes/review-2026-12-24.ja.md)にあります。ほかのリポジトリには Issue を出しました。

| 不足 | 場所 | 参照 |
| --- | --- | --- |
| 診断用の再実行の波形 | テンプレート | [#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1) |
| 失敗をまとめる規則 | テンプレート | [#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2) |
| 2 つの実行が同じ実験だという証拠 | テンプレート | [#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3) |
| 始められなかった実行が、テストの失敗に見える。`error_exit_codes` と `build_exit_codes` は、[提案](notes/uvm-triage-proposal.ja.md)の手順 T1 でこのリポジトリに入った | テンプレート | [#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4) |
| 要約から証拠へのパス | テンプレート | [#5](https://github.com/kurochan001/kirimasim-uvm-template/issues/5) |
| このページの手順をテンプレートのマニュアルに載せる | テンプレート | [#6](https://github.com/kurochan001/kirimasim-uvm-template/issues/6) |
| `view` に渡す UVM のエラーの時刻 | このリポジトリ | F1 |
| 計画の規則なしでのまとめ | このリポジトリ | F2 |
| kirimasim のカバレッジを計画の目標にする | このリポジトリ | F4 |

未確認：UVM 2020.3.2、macOS、`evidence` と `formal` の部分での手順と、Surfer のウィンドウでの `view` と `wave-diff`。これらのある環境で、このページのコマンドを繰り返して確かめてください。
