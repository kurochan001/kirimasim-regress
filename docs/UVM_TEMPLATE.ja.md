# kirimasim-uvm-template と組み合わせて使う

[English](UVM_TEMPLATE.md) · [プロジェクトの README](../README.ja.md) · [FAQ](FAQ.ja.md) · [設計計画](PLAN.ja.md)

[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) は、写して使う UVM の検証環境です。検証項目表、テストベンチ、ランナーを持っています。回帰の実行と判定は kirimasim-regress が受け持ち、保存した結果は [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) で見られます。このページでは、それぞれの分担と、失敗から修正までの進め方を説明します。

特に書いていない限り、内容は 2026-12-24 に試したものです。テンプレート `1c39c8a`、kirimasim-regress `ee3f6af`（`triage`、`bisect`、`view` は `ea9b493`）、kirimasim 0.7.1（`e7a1e0c8`）、Python 3.13、CPU 2 個の Ubuntu 24.04 を使いました。UVM は 2020.3.1（accellera-official/uvm-core の `78c0654`）です。固定版の 2020.3.2 は、その作業環境から取得できませんでした。2020.3.2 でも同じ手順を確かめてください。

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
| カバレッジ | `dv.py cov-report` が集計し、`evidence.py` が判定する | シミュレーションランナーが保存したケースの情報から、カバーグループ、cover 文、コードカバレッジを読む | シミュレーション 1 回のファイルを開く |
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
| `first/summary.md`、`summary.json` | 全部分の判定、失敗、カバレッジ、版 | 人、`dv.py signoff`, `triage --parts` |
| `first/sim/` | シミュレーションの回帰 | このページのすべてのコマンド |
| `first/evidence/` | アサーション、cover、カバーグループを根拠にする項目 | `triage`、`report` |
| `first/formal/` | フォーマルの対象を根拠にする項目 | `triage`、`report` |
| `first/coverage/` | 合格した実行のカバレッジの集計 | 人、`dv.py unr` |

2027-01-01 に検査した開発版の `triage --parts` では、テンプレートが `summary.json` を保存した親を読みます。初回リリース `v0.1.0` を使う場合は、`triage work/regress/first/sim` のように段階を指定します。2 行目の `next` は、比較する新しい回帰です。

```sh
kirimasim-regress triage --parts work/regress/first
kirimasim-regress triage --parts work/regress/next --earlier work/regress/first --json
```

再実行の前に各親の `summary.json` と `sim/regression.json` を照合します。[親シードの検査](notes/uvm-master-seed-proposal.ja.md)では 0 も有効です。今回の結果や比較元に不一致があれば、判定を出さず 2 を返します。シミュレーションの記録が欠ける場合は 1 を返し、検査できた他の段階を表示します。

親子が一致しても[想定外の種](notes/snapshot-seeds-proposal.ja.md)が見つかったら、保存した計画、選択、本実行の結果を照合します。再実行の一覧は計画の件数に優先します。探索にはラウンドごとの一覧があります。成果物が欠けたときは実行した側からコピーを取得して読み直します。

[検査例](notes/uvm-parts-proposal.ja.md#受入の記録) では、`sim` は 11 件すべて合格しました。`evidence` では 27 件中 22 件が不合格で、症状は 21 グループです。`formal` は選択外です。まず `evidence` の代表例を開きます。表示するログのパスは親からの相対パスです。診断用の再実行は初回の判定の横に示し、ジョブ数には初回だけを数えます。

`--earlier` は同名の段階で計画のダイジェストが一致するときに比較します。JSON の `parts[].triage` はその段階の単独出力です。グループを識別するには段階名と `groups[].id` の組を使います。`diagnostics` は初回と再実行のログを示します。ジョブ、項目、シミュレーションの件数はそれぞれ別に読みます。

応答の形式は `kirimasim-regress.triage-parts/1` です。`parts` は `sim`、`evidence`、`formal` の順です。`state` は `complete`（完了）、`unselected`（選択外）、`missing`（入力不足）、`unfinished`（未完了）、`interrupted`（中断）のいずれかです。`triage` が `null` ならグループ数は未確認です。中断や未完了の段階のグループは暫定です。`summary_sha256` は親の要約、`triage.regression.results_sha256` は各段階の結果を識別します。

選択した段階の検査が終わると、テストの失敗があっても終了コードは `0` です。入力の欠落や中断では `1` を返し、読めた段階を表示します。書式、パス、計画、件数、比較順が矛盾すると `2` を返し、標準エラーに理由を出します。`diff` と `report` には各段階のディレクトリを渡します。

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
| `triage` | `smoke` の失敗 9 件が 1 グループになった | 1 つのモジュールの 2 つのアサーションは 1 グループになる。次の節を参照 |
| `run --rerun ... --wave-rerun` | 失敗を同じシードで繰り返す | ランナーが `--waves` を受け取るまで波形は出ない（[#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1)） |
| `view` | ウィンドウでは未確認。ランナーが `--waves` を受け取るようにした写しでは、アサーションの失敗で 8435 ns とスコープ、UVM のエラーで 595 ns を得た | UVM のエラーにはスコープがないので、信号を `wave_signals` か `--signal` で指定する。`$timeformat` を使うときは、単位も表示させる |
| `bisect` | 5 つのコミットから正しい 1 つを、4 回・29 秒で特定した | テンプレートにビルド失敗用の終了コード（[#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4)）、計画に `build_exit_codes` が必要。それまでは、ビルドできないコミットも失敗と数える |
| 修正後の `run --rerun` | 失敗した 2 件だけを実行し、どちらも合格した | 回帰と一緒に保存した計画を使う |
| `diff` | 判定が変わった 2 件を示した | 再実行しなかったテストは `missing` と出る。ランナーが `experiment.json` を書くまで、変化はすべて `unverified`（[#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3)） |

直した後は、失敗したシードの行を検証項目表に足し、`[2476748179]` のように角括弧で書きます。以後の回帰で毎回実行されます。再実行が合格しても、最初の結果の失敗は置き換わりません。

## 失敗をまとめる

`triage` は、数値、時刻、パスを置き換えた後の最初のエラーが同じなら、1 つのグループにまとめます。最初のエラーは、次の順に探します。

| 出どころ | 例 | 分かること |
| --- | --- | --- |
| kirimasim の結果ファイルの最初のエラー（シミュレータが失敗したとき） | `tb_top.u_dut.u_wr: Assertion failed` | アサーションや `$error` のスコープとメッセージ |
| JUnit ファイルのメッセージ（テストの名前は除く） | `UVM_ERROR tb/env/cmd_dma_scoreboard.svh(96) @ 595000: ...` | UVM のメッセージ |
| ログの最後の行 | `sim.py: not run: the UVM release is not here` | テストを実行できなかった理由 |

1 行目があるのは、ランナーがアサーションの失敗を `the exit code is 1` としか報告しないためです。不具合を 24 個、1 つずつ仕込んだ試行で、効果を確かめました。`smoke` のテストが失敗したのは 10 個で、失敗は 52 件です。

| グループの作り方 | グループの数（10 回の回帰の合計） | 10 個の不具合でのシグネチャの種類 |
| --- | ---: | ---: |
| ランナーの文字だけ（手順 T2 の前） | 33 | 15 |
| 上の出どころ | 10 | 9 |

このために計画へ `signature_rules` を書く必要はありません。10 個のうち 2 個は、同じシグネチャになります。1 つのモジュールの別々のアサーションに違反し、kirimasim がアサーションの名前を示さないためです。そのときは、グループの `At` の行に複数の位置が並びます。両方の不具合を入れた回帰では、次のようになりました。

```text
- d4bd77810f96 fail, 6 — tb_top.u_dut.u_cq: Assertion failed
  Simulator: tb_top.u_dut.u_cq: Assertion failed (rtl/cmd_dma_cq.sv:151, 20305 ns)
  At rtl/cmd_dma_cq.sv:150 (5), rtl/cmd_dma_cq.sv:151 (1)
```

同じグループは同じ症状という意味で、同じ原因とは限りません。決める前に、代表の実行を読んでください。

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
| `dv.py regress` の要約に出すグループ | テンプレート | [#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2) |
| 2 つの実行が同じ実験だという証拠 | テンプレート | [#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3) |
| 始められなかった実行が、テストの失敗に見える。`error_exit_codes` と `build_exit_codes` は、[提案](notes/uvm-triage-proposal.ja.md)の手順 T1 でこのリポジトリに入った | テンプレート | [#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4) |
| 要約から証拠へのパス | テンプレート | [#5](https://github.com/kurochan001/kirimasim-uvm-template/issues/5) |
| このページの手順をテンプレートのマニュアルに載せる | テンプレート | [#6](https://github.com/kurochan001/kirimasim-uvm-template/issues/6) |
| ランナーがマニフェストの出力に対応。[実ファイルによる機能回帰](notes/kirimasim-coverage-proposal.ja.md#テンプレートが書いたケース一覧を-macos-で確認) | テンプレート | [#9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9) |
| 古い報告書の `default` ビンは[現在の規則](https://github.com/kurochan001/kirimasim-uvm-template/blob/e7a39e116419bd72f56842a022d79b0103d083a4/docs/manual/REFERENCE.md#L451)と比べる | テンプレート | [#8](https://github.com/kurochan001/kirimasim-uvm-template/issues/8) |

macOS と UVM 2020.3.2 で[機能回帰と根拠の検査](notes/kirimasim-coverage-proposal.ja.md#テンプレートが書いたケース一覧を-macos-で確認)を実行済みです。同じ環境で formal のジョブと、このガイドの失敗を扱う手順、2 画面を開いたときの表示位置の照合が残っています。
