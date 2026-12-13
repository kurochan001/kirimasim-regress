# kirimasim-regress

[English](README.md)

[開発の進捗](#開発の進捗) · [回帰テストが必要な理由](#回帰テストが必要な理由) · [できるようになること](#できるようになること) · [チームでの使い方](#チームでの使い方) · [運用の例](#運用の例) · [サンプル計画の生成](#サンプル計画の生成) · [検証計画の例](#検証計画の例) · [設定の与え方](#設定の与え方) · [回帰テストの流れ](#回帰テストの流れ) · [必要なもの](#必要なもの) · [ロードマップ](#ロードマップ) · [リポジトリの内容](#リポジトリの内容) · [設計計画](docs/PLAN.ja.md) · [用語集](docs/GLOSSARY.ja.md) · [FAQ](docs/FAQ.ja.md)

[![CI](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml?query=branch%3Amain)
[![回帰ツールは提案段階](https://img.shields.io/badge/runner-proposed-875400)](docs/PLAN.ja.md)
[![Python 3.11 以降](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#サンプル計画の生成)
[![対象 OS は Linux と macOS](https://img.shields.io/badge/target-Linux%20%2F%20macOS-40556B)](docs/PLAN.ja.md#動作環境)
[![ライセンス：Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirimasim-regress は、SystemVerilog の設計やテストベンチを変更したあと、検証計画に沿ってテストを再実行するための、提案中の回帰ツールです。どの検証項目が引き続き合格するかを報告し、失敗した項目からログと再現用のコマンドをたどれるようにします。計画には、入力を固定したテストや過去の不具合の再現テストを登録し、さまざまな入力を試したい項目にはランダム検証も組み込めます。

コマンド `kirimasim-regress` は、検証計画を検査し（`plan validate`）、JSON に書き出し（`plan export --json`）、ランナースクリプト、Icarus Verilog、kirimasim で回帰を実行します（`run`）。保存済みの結果から Excel 報告書を作れます（`report`）。各チームの計画と報告書テンプレートは利用者の手元に置きます。[シミュレータ本体の kirimasim](https://github.com/kurochan001/kirimasim) · [設計計画](docs/PLAN.ja.md)

## 開発の進捗

![2026-12-13 時点で M0 は実装済み、M1 は受け入れ済み、L1・L2 は終了条件を達成。M2 の Excel 報告書は一時共有フォルダで検証済み。M3a と Verilator の機能・RTL カバレッジは実装済み。M3b の kirimasim 対応は公開出力機能待ち。M4 は回帰の比較・再実行、予算内でのシード探索、短い回帰の候補表示に対応。M5 の Slurm バックエンドは NFS を共有する Linux の 2 ノードで検証済み。M6 は失敗の分類、VCD・FST の比較と Surfer 表示、Git の二分探索に対応。M7 はランナーの測定値を記録し、十進数の限界を判定。M8 はランナーが記録したフォーマルのチェックを判定。](docs/images/development-progress.ja.svg)

[検証記録](docs/PLAN.ja.md#レビューの記録) · [M3a の提案](docs/notes/m3a-proposal.ja.md) · [M3b の Verilator 対応の提案](docs/notes/m3b-verilator-proposal.ja.md) · [M3c の提案](docs/notes/m3c-proposal.ja.md)

## 回帰テストが必要な理由

ある箇所を直した変更が、別の箇所を壊すことがあります。不具合の修正、タイミングや面積の最適化、機能の追加、シミュレータやライブラリの版上げは、誰も触っていない部分の動作まで変えることがあります。変更のたびに、それまで合格していたテストを流し直せば、壊れたことをその変更の直後に見つけられ、原因を絞り込みやすくなります。

- 変更の影響は、変更した場所から離れたところに出ることがあります。たとえば、変更したブロックとバスやパラメータを共有するブロックです。
- 直した不具合が、また戻ってくることがあります。その不具合を再現するテストを計画に残しておけば、再発したときに検出できます。
- リリースやテープアウトのような判断の前には、どの要件が、古い版ではなく今の版で合格しているかを示す必要があります。
- テストとシードが数百にもなると、手で流し直して結果を集めるのは時間がかかり、漏れも出ます。そのため、実行と判定を自動にする必要があります。

## できるようになること

- チームが書いている形のまま、Excel のブックから検証計画を読みます。チーム独自の配置のブックは対応づけで読み、CSV、TOML、JSON も同じ計画として読みます。ブックの横に生成する TOML の写しで、git で何が変わったかを見られます。Excel を使わないチームは、TOML だけで計画を書けます（M1）。
- 何かを実行する前に計画を検査し、エラーをすべて、シートとセル、または行とともに報告します（M1）。
- 選んだテストを CPU の枠（`-j N`、`cpus`）の中で並列に実行し、ジョブごとに時間の上限を適用し、ジョブが起動したすべてのプロセスとともに終了させます。実行中は、端末に進み具合を出します（M1）。
- 各実行を、書かれた規則だけで判定します。合格とする終了コード、ログに必要なパターンと禁止するパターン、ランナースクリプトの JUnit のファイルです。スキップしたテスト、既知の失敗、一部だけの実行は、そのとおりに示し、合格には数えません（M1）。
- シミュレータの場所のようにマシンごとに違うものは、環境設定ファイルで与えます。計画には、特定のマシンのパスを書きません（M1）。
- 各実行を再現するのに必要なものを記録します。コマンドライン、シード、シミュレータとツールの版、時刻、デザインの指紋です（M1）。
- 結果を計画のブックのコピーやチームの報告書のテンプレートに書いて、CI が共有フォルダに置き（M2）、カバレッジを合格した実行の分だけ種類ごとに数え（M3）、目標に届くまで新しいシードを探索します（M4）。

シミュレータは変えず、カバレッジの計測、刺激の生成、サインオフもしません。計測するのはシミュレータとテストベンチで、結果を承認するのは人です。[対象外](docs/PLAN.ja.md#対象外)

## チームでの使い方

![6 つの手順の一巡。計画の編集、写しの作成とコミット、CI の検査と実行、結果、共有と確認、対応を経て、また編集に戻る。](docs/images/team-workflow.ja.svg)

図は、1 つの変更がツールを通る流れです。人が計画を編集し、ブックと TOML の写しをコミットします。CI は 2 つが一致することを確かめ、回帰を実行して、結果を残します。報告書はチームが共有するフォルダに置かれ、失敗をどうするかは人が決めます。ツールは失敗を隠しません。失敗したシードは、原因を直すまで失敗のままで、再実行が合格しても置き換わりません。[Excel の計画を版管理する](docs/PLAN.ja.md#excel-の計画を版管理する) · [報告書](docs/PLAN.ja.md#報告書)

## 運用の例

新しいテストを作ってからサインオフまで、チームがこのツールで検証を進めるやり方の案です。ツール自体が提案の段階にあり、下の時刻や数は一例です。後のマイルストーンを要する手順には、そのマイルストーンを示します。それまでは、その手順を人が手で行います。たとえば、2 つのサマリーを見比べます。

![6 つの手順。ブランチでテストを作り、完成を判定し、確認して承認し、main にマージする。凍結の日まで毎晩、GitLab の定期実行が新しいシードで計画を実行し、朝に報告が届き、人が失敗ごとにトリアージする。直したものと失敗したシードは計画に入り、次の夜に実行される。凍結の日に、凍結したコミットで計画を実行し、人がサインオフする。凍結の後も計画は残る。チームが決めた時期まで、ランダムのテストとジッターを加えるテストを新しいシードで毎晩実行し、ECO のたびに計画全体をまた実行する。](docs/images/operation-lifecycle.ja.svg)

1. テストを作る。作成者はブランチで、計画に項目とそのテストを足し、テストベンチを書きます。`run plan.xlsx --test fifo_wrap --out try-1` は、そのテストだけを、すべてのシードで実行します。git は 2 つのブックをマージできないので、ブックを編集するのは一度に 1 人です。
2. 完成を判定する。今の設計ですべてのシードで合格し、`require` のパターンが、比べたトランザクションの数など、何かを確かめたことを示せば、テストは完成です。さらに、わざと不具合を埋めた設計では失敗しなければなりません。題材の多くのランナーは、`--demo-bug` でそのような不具合を埋めます。M3 からは、その項目のカバレッジの目標にも届いているか、足りない分を備考の列に書きます。
3. 確認して承認する。作成者はマージリクエストを出します。レビュー担当は、TOML の写しとテストベンチの差分を読んで承認します。main へのマージで、テストは回帰に入り、承認はマージリクエストの記録に残ります。
4. 毎晩実行する。CI は、コミットごとに短いテストを、毎晩 GitLab の定期実行で計画全体を実行します（下のコマンドを参照）。朝には報告書が共有フォルダにあり（M2）、GitLab が JUnit の結果を表示します。
5. 翌朝、失敗ごとにトリアージする。2 つ目の図のとおりです。
6. 凍結の日まで続ける。チームが決めた日、たとえば RTL の凍結の日に、凍結したコミットで計画を実行します。サインオフには、すべての項目の合格、除外を承認したうえで必須のカバレッジの目標をすべて満たすこと（M3）、既知の失敗がすべて直っているか、理由を付けて受け入れられていることが要ります。ツールは根拠を示し、サインオフは人がします。凍結の後も計画は残り、ECO などの変更のたびに、また回帰を実行します。ランダムのテストと、ランダムなジッターを加えるテストは、チームが決めたもっと後の時期まで、新しいシードで毎晩続けることがあります（下の、凍結の後のランダム検証の部分を参照）。

CI が実行するもの。コマンドの名前は案です。

```sh
kirimasim-regress run plan.xlsx --tag smoke --out smoke-<commit>         # on each commit
kirimasim-regress run plan.xlsx --random-seeds --out nightly-2027-01-15  # at 01:00 every night
```

夜間の実行は、シードを回数で指定したテストに新しいシードを与え、固定のシードのリストはそのまま使います。優先度 1 の項目から実行するので、その結果が先にそろいます。一晩に収まらなくなったら、`-j` を上げるか、Slurm でクラスタに移します（M5）。

![1 件の失敗のトリアージ。報告書を読み、同じコマンドとシードで失敗を再現し、原因を突き止める。原因は、設計、テストベンチ、環境、シミュレータのどれか。すぐ直せる失敗は、レビューを経て修正をマージし、失敗したシードを計画に足す。まだ直せない失敗は、既知の問題の列に書き、別に数える。次の夜に確かめる。再実行が失敗を置き換えることはない。](docs/images/operation-triage.ja.svg)

- 読む。`summary.md` と報告書は、失敗を項目ごとに並べます。M4 からは、新しく失敗したテストを、前の夜にも失敗したものや既知の失敗と分けて、先に示します。M6 からは、同じ症状の失敗が 1 つにまとまります。
- 再現する。どの失敗にも、同じシードでもう一度実行するコマンドが付きます。波形付きの再実行（M1）と、Surfer で最初のエラーの時刻の波形を開く `view`（M6）で、何が起きたかを見ます。
- 原因を突き止める。項目の担当者か、その日の当番が、4 つのどれかを決めます。設計、テストベンチ、環境（ツールがない、ディスクがいっぱい、時間の上限がテストの時間に近すぎる）、シミュレータです。
- 対応する。修正は、ほかの変更と同じくマージリクエストを通します。失敗したシードは固定のシードとして計画に入り、毎晩実行されます（`seeds.toml`、M4）。すぐには直せない失敗は、既知の問題の列に課題を書きます。すると、新しい失敗とは別に数えられ、合格には数えられません。シミュレータの不具合は、その開発元に伝えます。kirimasim での `local-cordic` の失敗は、その例です（kirimasim の issue 144）。
- 確かめる。次の夜に、修正が効いたかが分かります。既知の問題を持つテストが合格すると、報告書がそれを示し、その記載を外します。

再実行が失敗を置き換えることはありません。最初の失敗は結果に残り、失敗するテストを計画から外すこともしません。実行できないテストを止めるのは、スキップの列に理由を書き、レビューで認められたときだけです。

凍結の後のランダム検証。凍結で止まるのは設計の変更で、不具合の探索ではありません。チームが決めた後の時期、たとえばネットリストの引き渡しやテープアウトまで、ランダムのテストを新しいシードで毎晩続けることがあります。凍結の日の合格が示すのは、それまでに試したシードでは不具合が見つからなかったことで、新しいシードが不具合を見つけることはまだあります。RTL が変わらない間は、入力を固定したテストは毎晩同じ結果になるので、夜間の実行をランダムのテストに絞れます。

```sh
kirimasim-regress run plan.xlsx --tag random --random-seeds --out after-freeze-2027-03-20  # every night until the date the team set
```

- 続けるもの。制約付きランダムのテストと、ランダムなジッターを加えるテストです。ジッターは、たとえばクロックの半周期や、ハンドシェイクの待ち時間に加えます。ジッターはテストベンチかそのランナースクリプトがシードから作り、ツールは、ほかのランダムのテストと同じく、シードと引数を渡して記録します。題材では、`local-async-fifo` と `local-cdc-handshake` のランナーが、`--seed` から、クロックの各半周期が −1、0、+1 tick のどれかだけ変わるランダムな区間を作ります。
- 選び方。続けるテストには、計画で `random` のようなタグを付けます。選ばなかったテストは「選択されていない」という理由で実行しなかったものとして結果に残り、報告書の先頭に一部だけの実行だと書かれるので、サインオフの実行と取り違えません。
- 何に対して実行するか。凍結したコミットに、凍結の後にマージした修正を加えたものです。
- 失敗したとき。トリアージは凍結の前と同じで、失敗したシードは固定のシードとして計画に入ります。設計の不具合なら、直すかどうかと、その直し方（RTL の修正か ECO か）をチームが決めます。設計を変えたら計画全体をもう一度実行し、その版でサインオフを確かめ直します。
- やめるとき。決めた時期になったら、定期実行を止めます。続けた夜、シード、時間の数は、どれだけ探したかの目安で、完了の基準ではありません。

RTL のシミュレーションでジッターを加えても、クロックドメインをまたぐ部分の構造解析や、タイミング解析の代わりにはなりません。

12 週間とその後の例：

| 週 | チーム | 回帰 |
| --- | --- | --- |
| 1–4 | ブロックごとにテストを作り、完成したものから承認する | コミットごとに smoke のテスト。最初のテストを承認したら夜間も始める |
| 5–9 | 残りの項目のテストを作り、毎朝トリアージする | 新しいシードで毎晩。失敗したシードは固定のシードとして計画に入る |
| 10 | RTL を凍結する。この後は修正だけをマージする | 夜間を続ける |
| 11–12 | 最後の失敗とカバレッジの不足を片づけ、既知の失敗を見直す | 凍結したコミットでサインオフのための実行。ランダムとジッターのテストは、新しいシードで毎晩続ける |
| 13 から決めた時期まで | 毎朝トリアージし、設計の不具合の直し方を決める | ランダムとジッターのテストを新しいシードで毎晩。設計を変えたら計画全体をもう一度実行する |

[シード](docs/PLAN.ja.md#種) · [判定](docs/PLAN.ja.md#判定) · [ランダム検証](docs/PLAN.ja.md#ランダム検証) · [報告書](docs/PLAN.ja.md#報告書) · [トリアージ](docs/PLAN.ja.md#トリアージ)

## サンプル計画の生成

このリポジトリのルートで、Git と Python 3.11 以降を使います。生成スクリプトは、計画を Excel のブックとして書きます。これには openpyxl が要りますが、シミュレータのインストールは不要です。次のコマンドで、openpyxl を仮想環境に入れ、検証例を新しいディレクトリに取得して受入用に選んだ版に固定し、ブックを書きます。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install openpyxl
git clone https://github.com/kurochan001/lsi-verification-handbook.git ../lsi-regress-example
git -C ../lsi-regress-example switch --detach 2a9aa2f
.venv/bin/python examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-regress-example --out lsi-smoke.xlsx
```

```text
139 examples, 166 tests -> lsi-smoke.xlsx
```

生成スクリプトは `tools/regressions.json` を読み、`iverilog` と `vvp` だけを使うシミュレーション例を選びます。パラメータの組み合わせごとに名前を付けてテストを作るため、139 例から 166 件のテストができます。次の表は固定版に含まれる 3 例です。[固定版 2a9aa2f の登録表](https://github.com/kurochan001/lsi-verification-handbook/blob/2a9aa2f/tools/regressions.json)

| 検証例 | 登録されているパラメータ | 計画に入るテスト |
| --- | --- | --- |
| `local-fifo` | 深さ 1・3・8 × 幅 8・16 | 6 件。例は `local-fifo-depth3-width8` |
| `local-apb` | 待ちサイクル数 0・1・3 | 3 件。例は `local-apb-wait0` |
| `local-cordic` | 1 構成 | `local-cordic` の 1 件 |

`lsi-smoke.xlsx` を Excel で開きます。シート `plan` には、テストごとに 1 行があり、ID が空の行は上の項目に属します。

| ID | Title | Test | Script | Args |
| --- | --- | --- | --- | --- |
| local-apb | | local-apb-wait0 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 0 |
| | | local-apb-wait1 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 1 |
| | | local-apb-wait3 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 3 |

シート `defaults` には、`out_arg` や `junit` のように、すべてのテストで同じものが入ります。シート `about` には、元のコミットと登録表の SHA-256 が記録されます。この題材では、生成スクリプトが既定で `--profile smoke` と `--seed 17` を渡します。`--out lsi-smoke.toml` か `--out lsi-smoke.json` を指定すると、同じ計画をテキストで保存できます。この 2 つに必要なのは、Python の標準ライブラリだけです。`--headings ja` を付けると、ブックの見出しが日本語（ID、項目、テスト、スクリプト、引数）になります。英語と日本語の見出しは、同じ列を指します。[検証例の使い方](examples/lsi-verification-handbook/README.ja.md) · [生成スクリプト](examples/lsi-verification-handbook/make_plan.py)

生成スクリプトの単体テストは、このリポジトリだけで実行できます。仮想環境の Python で実行すると、ブックのテストも実行されます。openpyxl がないときは、ブックのテストは飛ばされます。

```sh
.venv/bin/python -m unittest discover -s tests
```

## 検証計画の例

チームは、計画を Excel のブックに書きます。シート `plan` にテストごとに 1 行を書き、ID が空の行は上の項目に属します。

| ID | 項目 | 優先度 | テスト | ビルド | 引数 | 種 | 時間の上限 | 合格の終了コード | 禁止するパターン |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FIFO-001 | 背圧時に順序を保つ | 1 | fifo_order | fifo_tb | +N=1000 | 20 | 10m | 0 | ^ERROR; ^UVM_ERROR(?! :); ^UVM_FATAL(?! :) |
| | | | fifo_overflow | fifo_tb | +N=50 | 5 | 5m | 0 | ^ERROR |

同じ計画を TOML で書くと、次のようになります。`plan export` はこのような写しをブックの横に書き、git で何が変わったかを見られるようにします。失われたブックは git から戻せ、`plan export --xlsx` で TOML から書き直すこともできます（書式は戻りません）。

```toml
[plan]
name = "example"

[[item]]
id = "FIFO-001"
title = "FIFO keeps order under back-pressure"
priority = 1

  [[item.test]]
  name = "fifo_order"
  build = "fifo_tb"
  args = ["+N=1000"]
  seeds = 20
  timeout = "10m"
  pass.exit_codes = [0]
  pass.forbid = ['^ERROR', '^UVM_ERROR(?! :)', '^UVM_FATAL(?! :)']

  [[item.test]]
  name = "fifo_overflow"
  build = "fifo_tb"
  args = ["+N=50"]
  seeds = 5
  timeout = "5m"
  pass.exit_codes = [0]
  pass.forbid = ['^ERROR']

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo_tb.f"]
top = "tb"
```

1 つの項目は検証する 1 つのことで、ID と優先度を持ちます。そのテストには、ビルドかランナースクリプト、引数、シード、時間の上限と、合格の規則を書きます。この例の `fifo_order` は、終了コードが 0 で、ログに `ERROR` で始まる行も、UVM のエラーや致命的エラーのメッセージもないときに合格します。種の列の 20 は、シード 1 から 20 で 20 回実行することです。ビルドの `fifo_tb` は、シート `builds` に書きます。テストには、レジスタ設定のファイルなどの設定ファイルも書けます。ツールはそれをテストに届け、SHA-256 を記録します。チーム独自の配置のブックは、対応づけで読みます。スキーマは案です。[検証計画](docs/PLAN.ja.md#検証計画) · [用語集](docs/GLOSSARY.ja.md#計画とテスト)

Excel を使わないチームは、この TOML だけを手で書いて計画にできます。そのとき TOML のファイルは計画そのもので、コードと同じように git でレビューし、合わせておくブックもありません。[Excel と TOML の比較](docs/PLAN.ja.md#excel-を使わない計画)

![Excel を使う場合、人は plan.xlsx を編集し、plan export が git で差分を見る TOML の写しを生成し、CI の plan check が 2 つを合わせる。git で戻せないブックは、plan export --xlsx で TOML から書き直す。Excel を使わない場合、人は plan.toml を手で編集する。どちらでも、run は 1 つの計画を読む。](docs/images/excel-toml.ja.svg)

## 設定の与え方

![計画、環境設定ファイル、引数が実行に入る。引数は個人用の環境設定ファイルを、個人用はプロジェクト用を上書きする。各テストは、引数、種、設定ファイルを受け取る。設定ファイルは、引数で渡すか、コピーを置く。regression.json は使われた設定を、results.jsonl は設定ファイルの SHA-256 を記録する。](docs/images/settings-places.ja.svg)

設定は、その性質によって 3 つの場所で与えます。計画は、何を検証するかを書きます。環境設定ファイルは、その環境でどう動かすかを書き、引数は、今回の実行ですることを与えます。ツールは、実行が使った設定を、それぞれの出どころとともに記録します。

| 設定の種類 | 例 | 与える場所 |
| --- | --- | --- |
| 何を検証し、どう判定するか | テスト、引数、パラメータ、種、時間の上限、合格の規則、テストの設定ファイル | 計画 |
| その環境でどう動かすか | シミュレータの場所、実行先、既定の `-j`、停止の猶予時間 | 環境設定ファイル |
| 今回の実行だけのこと | テストの選択、`-j`、`--out` | 引数 |

プロジェクトは環境設定ファイルを 1 つコミットし、個人やマシンは、コミットしないファイルでそれを上書きできます。そのため、計画には特定のマシンのパスが入らず、同じ計画を別の環境でも実行できます。

テストは、モードの番号やレジスタ設定のファイルのように、そのテストのための値や設定ファイルを持つことがよくあります。計画には、それぞれの列を作って書きます。

| ID | テスト | ビルド | MODE | BAUD | REGFILE |
| --- | --- | --- | --- | --- | --- |
| UART-003 | uart_loopback_mode3 | uart_tb | 3 | 115200 | regs/uart_mode3.hex |
| | uart_loopback_mode5 | uart_tb | 5 | 9600 | regs/uart_mode5.hex |

それぞれをテストにどう届けるかも、計画に書きます。値は、`+MODE=3` のような引数で渡します。ファイルは、`+REGFILE=<path>` のような引数で渡すか、実行のディレクトリに決まった名前でコピーを置きます。テストベンチは、引数を `$value$plusargs` で読みます。ファイルが見つからないテストは起動しません。試行ごとに、使ったファイルの SHA-256 を記録するので、中身が変わったファイルを同じテストと取り違えません。[テストの設定ファイル](docs/PLAN.ja.md#テストの設定ファイル) · [テストベンチ側の受け取り方](docs/PLAN.ja.md#テストベンチ側の受け取り方) · [環境ごとの設定](docs/PLAN.ja.md#環境ごとの設定)

## 回帰テストの流れ

提案中の回帰ツールは、Excel・CSV・TOML・JSON を共通の検証計画として読み込みます。選択したテストを並列に実行し、終了コードと、ログに必要なパターン・禁止するパターンで各実行を判定します。ランナースクリプトを使う場合は JUnit の結果も確認します。報告書では、実行結果を検証項目ごとにまとめます。[検証計画の形式](docs/PLAN.ja.md#検証計画) · [判定規則](docs/PLAN.ja.md#判定)

![計画中の回帰ツールが検証計画を読み、選択したテストを実行し、終了コードやログから結果と報告書を作る流れ。](docs/images/regression-flow.ja.svg)

たとえば FIFO の順序を確かめるテストでは、A、B の順に書き込み、2 回読み出して A、B の順に戻ることを確認します。シードの指定がなければ、このテストは回帰ごとに 1 回実行します。さらに多くの操作列を試したい場合は、読み書きをランダムに組み合わせるテストを同じ計画に追加できます。そのテストではシードも記録し、失敗した操作列を再現できるようにします。[シードの指定方法](docs/PLAN.ja.md#種) · [3 つのシードでの判定例](docs/images/seed-verdict.ja.svg)

| 予定している出力 | 確認できること | 導入予定 |
| --- | --- | --- |
| `plan.json` | どの検証計画から実行したか | M2 |
| `results.jsonl` | どのテストをどのコマンドで実行し、どう終了したか。ログはどこにあるか | M1 |
| `summary.md` | 確認が必要な項目はどれか、一部だけの実行か、途中で中断したか | M1 |
| `junit.xml` | CI のテスト結果にどの実行を失敗として表示するか | M1 |
| 端末の進捗の表示 | 回帰はどこまで進み、ここまでに何が落ちたか | M1 |
| `report.xlsx` | 各検証項目の結果。検証計画の各行の横、またはチームのテンプレートのコピーに記入する | M2 |

保存済みの回帰から報告書を作るには `kirimasim-regress report out/nightly` を実行します。テキストの計画からは標準のブックを作ります。計画のブックをコピーするには元のファイルを `--plan` で指定します。元のブックが手元にない場合は `--generic` で標準のブックを作れます。[報告書の使い方](docs/PLAN.ja.md#報告書) · [テンプレートの見本](examples/report-template/README.ja.md)

## 必要なもの

| ソフトウェア | 用途 | 使い始める時期 |
| --- | --- | --- |
| Python 3.11 以降、Git | サンプル計画の生成スクリプトとその単体テスト。後に回帰ツール本体 | 現在 |
| openpyxl | 今は、サンプルのブックの書き出し。後に、Excel のブックからの計画の読み込みと、Excel の報告書の書き出し。回帰ツールは最初からこれを必要とする | 現在 |
| Icarus Verilog | Icarus Verilog のアダプターと受入用の題材 | M1 |
| kirimasim（最新の main） | kirimasim のアダプター。P10 M1 の結果ファイルを読む | M1 |
| Verilator | Verilator のアダプター。コードカバレッジもこれで計測する | M3 |

計画を実行するのに Excel 自体は要らず、TOML で書いた計画なら Excel はまったく要りません。回帰ツールは Linux と macOS で動かします。Windows には当面対応しません。[動作環境](docs/PLAN.ja.md#動作環境) · [どの kirimasim が必要か](docs/FAQ.ja.md#回帰ツールにはどの-kirimasim-が必要ですか)

## ロードマップ

![M0 から M6 までのマイルストーンの順序と、それぞれが待つもの。M1 は kirimasim の P10 M1、M3b は kirimasim の P5.5 と P10 M2b、M3c は Verilator、M5 は Slurm、M6 は kirimasim の P9 と P11。](docs/images/milestones.ja.svg)

| マイルストーン | 計画している内容 |
| --- | --- |
| M0 | パッケージ構成、開発ルール、Linux・macOS での CI。ライセンスは採用済み。2026-12-01 に実装。正式な完了承認は未記録。[M0 の提案](docs/notes/m0-proposal.ja.md) |
| M1 | Excel のブックとテキストからの計画の読み込み、計画の検査、ローカルでの並列実行、合否判定、比較元のランナーとの結果照合。計画の読み込みと検査の M1a、ランナースクリプトのテストを実行する M1b、判定と Icarus Verilog と kirimasim のアダプターの M1c、ブックの TOML の写しの M1d は 2026-12-01 に実装。M1e の受入の実行は、題材の比較元のランナーとジョブごとに一致した（[記録](docs/notes/m1e-acceptance.ja.md)）。2026-12-01 に保守者が M1 を受け入れた。kirimasim 自身のスイート kirimasim-tests も、その 22,773 のテストごとに 1 つのジョブで実行し、どのテストも夜間の実行と同じ結果になった（[記録](docs/notes/m1e-kirimasim-tests.ja.md)）。[M1a](docs/notes/m1a-proposal.ja.md) · [M1b](docs/notes/m1b-proposal.ja.md) · [M1c](docs/notes/m1c-proposal.ja.md) · [M1d](docs/notes/m1d-proposal.ja.md) |
| L1・L2 | Linux と macOS で、ローカル GitLab の検査結果が GitHub と一致しました。Linux の受入回帰は比較元と一致し、JUnit と成果物全体を保存しました。[ローカル GitLab CI の計画](docs/PLAN.ja.md#マイルストーン) |
| M2 | Excel 報告書と保存済み結果からの再生成を実装。GitLab は完了した回帰の報告書を成果物として保存でき、マウント先を指定すると公開する。[M2 の提案](docs/notes/m2-proposal.ja.md) |
| M3 | `run --coverage` が名前付きログ目標（M3a）、Verilator の機能カバレッジ（M3b）、Verilator 5.052 の RTL コードカバレッジ（M3c）を集計する。kirimasim の機能カバレッジは公開出力機能待ち。[計画のカバレッジ](docs/PLAN.ja.md#カバレッジとランダム検証) |
| M4 | `diff` が保存済みの結果を比較し、`run --rerun` が不合格の組を再実行する。`run --until-goals` が予算内でシードを探索し、`seeds` が保存済みカバレッジから短い回帰の候補を示す。[比較](docs/notes/m4-diff-proposal.ja.md) · [再実行](docs/notes/m4-rerun-proposal.ja.md) · [探索](docs/notes/m4-exploration-proposal.ja.md) · [候補](docs/notes/m4-seeds-proposal.ja.md) |
| M5 | `run --backend slurm` がビルドとテストを配列で実行する。NFS を共有する Linux の 2 ノードで Slurm 23.11.4 を使い、ローカルとの判定の一致、ワーカーの障害と復旧を検証済み。[M5a の CLI](docs/notes/m5a-slurm-proposal.ja.md) · [M5b の受け入れ](docs/notes/m5b-slurm-backend-proposal.ja.md#受け入れの記録) |
| M6 | `triage` は失敗を症状ごとにまとめる。`wave-diff` は VCD または FST の最初の観測差を求め、その時刻に合わせて二つのファイルを Surfer で開ける。`view` は失敗の波形を開き、`bisect` はその失敗が始まったコミットを特定する。[M6a の失敗の分類](docs/notes/m6a-failure-signatures-proposal.ja.md) · [M6b の VCD 比較](docs/notes/m6b-wave-diff-proposal.ja.md) · [M6c の Surfer 連携](docs/notes/m6c-surfer-view-proposal.ja.md) · [M6d の二分探索](docs/notes/m6d-bisect-proposal.ja.md) · [M6e の 2 波形表示](docs/notes/m6e-paired-surfer-proposal.ja.md) · [M6f の FST 比較](docs/notes/m6f-fst-comparison-proposal.ja.md) |
| M7 | ランナーの測定値に、単位、十進数の範囲、絶対許容差を指定できる。JUnit に判定を、Excel に測定値と規則を記録する。[ngspice の受け入れ](docs/notes/m7-measurements-proposal.ja.md#受け入れの記録) |
| M8 | ランナーがフォーマルのチェックを版付きのマニフェストに記録する。規則が状態を判定し、有界の結果には最小の深さを求める。JUnit に規則ごとの判定を、Excel にチェックごとの行を記録する。[題材のフォーマルの例での受入](docs/notes/m8-formal-proposal.ja.md#受入の記録) |

設計計画には各マイルストーンの受入条件があります。openpyxl は、Excel の計画を読むために M1a から必須で、M2 では Excel の報告書を書くのにも使います。開発ルールなど、承認待ちの事項は、設計計画の「この計画に必要な承認」にあります。[マイルストーンの受入条件](docs/PLAN.ja.md#マイルストーン) · [必要な承認](docs/PLAN.ja.md#この計画に必要な承認)

## リポジトリの内容

| パス | 内容 |
| --- | --- |
| `docs/PLAN.ja.md` | 設計計画。入力、実行、判定、カバレッジ、出力、マイルストーン、必要な承認 |
| `docs/GLOSSARY.ja.md`、`docs/FAQ.ja.md` | 用語集とよくある質問 |
| `docs/notes/` | 決定ごとの提案。M0、M1a から M1e、ローカル GitLab CI、M5 のワークロードマネージャー |
| `docs/images/` | 文書で使う図。英語版と日本語版がある |
| `examples/lsi-verification-handbook/` | 受入用の計画の生成スクリプトとその説明 |
| `examples/kirimasim-tests/` | テストごとに 1 つのジョブを持つ kirimasim-tests の計画の生成スクリプトとその説明 |
| `tests/` | コマンド、生成スクリプト、検査の単体テスト |
| `src/kirimasim_regress/` | パッケージと、そのコマンド `kirimasim-regress`（M0） |
| `tools/` | 文書の検査 `check_docs.py` と、push の前のすべての検査 `local_ci.py` |
| `.github/workflows/` | Linux と macOS で `tools/local_ci.py` を実行する CI |
| `CONTRIBUTING.md`、`AGENTS.md`、`CLAUDE.md` | 貢献者と AI アシスタントのための規則 |
| `HANDOFF.md` | 作業がどこまで進んだかと次にすることの、作業を引き継ぐ AI アシスタントへの説明 |

どの文書も英語で書き、日本語版（`X.ja.md`）を横に置きます。食い違ったときは英語版に従います。貢献者向けの規則は [CONTRIBUTING.md](CONTRIBUTING.ja.md) にあります。

## kirimasim シリーズ

このリポジトリは kirimasim シリーズの一つです。リポジトリどうしの関係は [kirimasim の README](https://github.com/kurochan001/kirimasim/blob/main/README.ja.md#関連リポジトリ)に、互いにどの版で動かしたかは[一緒に動かした版](https://github.com/kurochan001/kirimasim/blob/main/docs/COMPATIBILITY.ja.md)にあります。

| リポジトリ | 内容 |
| --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | SystemVerilog シミュレータ本体 |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | シミュレータ向けの IEEE 1800-2023 の適合テスト |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | シミュレータ向けの IEEE 1800.2-2020（UVM）の適合テスト |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | 検証計画からの回帰テストと Excel の報告書（このリポジトリ） |
| [kirimasim-bench](https://github.com/kurochan001/kirimasim-bench) | 文書にした方法での SystemVerilog シミュレータの速度比較 |
| [kirimaspice](https://github.com/kurochan001/kirimaspice) | 姉妹プロジェクトの SPICE 回路シミュレータ |
| [kirimasim-ams](https://github.com/kurochan001/kirimasim-ams) | kirimaspice とのミックスドシグナル・シミュレーションの VPI ブリッジ |
| [kirimasim-fmi](https://github.com/kurochan001/kirimasim-fmi) | FMI 3 の連成シミュレーションのマスター |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) | 実行できる例で kirimasim も確かめる LSI 検証のハンドブック |
| [kurochan001/slang](https://github.com/kurochan001/slang) | kirimasim がフロントエンドに使う slang のフォーク |

## ライセンス

kirimasim-regress のライセンスは Apache License 2.0 with LLVM Exceptions（`Apache-2.0 WITH LLVM-exception`）です。[ライセンス全文](LICENSE)
