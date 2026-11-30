# kirimasim-regress

[English](README.md)

[回帰テストが必要な理由](#回帰テストが必要な理由) · [できるようになること](#できるようになること) · [チームでの使い方](#チームでの使い方) · [サンプル計画の生成](#サンプル計画の生成) · [検証計画の例](#検証計画の例) · [設定の与え方](#設定の与え方) · [回帰テストの流れ](#回帰テストの流れ) · [必要なもの](#必要なもの) · [ロードマップ](#ロードマップ) · [リポジトリの内容](#リポジトリの内容) · [設計計画](docs/PLAN.ja.md) · [用語集](docs/GLOSSARY.ja.md) · [FAQ](docs/FAQ.ja.md)

[![回帰ツールは提案段階](https://img.shields.io/badge/runner-proposed-875400)](docs/PLAN.ja.md)
[![Python 3.11 以降](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#サンプル計画の生成)
[![対象 OS は Linux と macOS](https://img.shields.io/badge/target-Linux%20%2F%20macOS-40556B)](docs/PLAN.ja.md#動作環境)
[![ライセンス：Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirimasim-regress は、SystemVerilog の設計やテストベンチを変更したあと、検証計画に沿ってテストを再実行するための、提案中の回帰ツールです。どの検証項目が引き続き合格するかを報告し、失敗した項目からログと再現用のコマンドをたどれるようにします。計画には、入力を固定したテストや過去の不具合の再現テストを登録し、さまざまな入力を試したい項目にはランダム検証も組み込めます。

2026-11-29 時点で使えるのは、サンプルの検証計画を生成し、実行対象となるテストを確認する機能です。回帰の実行、シミュレータとの接続、報告書の生成は提案段階です。最初に対応する予定のシミュレータは、kirimasim の最新の main と Icarus Verilog で、どちらも外部コマンドとして起動します。各チームの検証計画と報告書テンプレートは利用者の手元に置きます。[シミュレータ本体の kirimasim](https://github.com/kurochan001/kirimasim) · [設計計画](docs/PLAN.ja.md)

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

## サンプル計画の生成

このリポジトリのルートで、Git と Python 3.11 以降を使います。生成スクリプトは、計画を Excel のブックとして書きます。これには openpyxl が要りますが、シミュレータのインストールは不要です。次のコマンドで、openpyxl を仮想環境に入れ、検証例を新しいディレクトリに取得して受入用に選んだ版に固定し、ブックを書きます。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install openpyxl
git clone https://github.com/kurochan001/lsi-verification-method.git ../lsi-regress-example
git -C ../lsi-regress-example switch --detach 2a9aa2f
.venv/bin/python examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-regress-example --out lsi-smoke.xlsx
```

```text
139 examples, 166 tests -> lsi-smoke.xlsx
```

生成スクリプトは `tools/regressions.json` を読み、`iverilog` と `vvp` だけを使うシミュレーション例を選びます。パラメータの組み合わせごとに名前を付けてテストを作るため、139 例から 166 件のテストができます。次の表は固定版に含まれる 3 例です。[固定版 2a9aa2f の登録表](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/tools/regressions.json)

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

シート `defaults` には、`out_arg` や `junit` のように、すべてのテストで同じものが入ります。シート `about` には、元のコミットと登録表の SHA-256 が記録されます。この題材では、生成スクリプトが既定で `--profile smoke` と `--seed 17` を渡します。`--out lsi-smoke.toml` か `--out lsi-smoke.json` を指定すると、同じ計画をテキストで保存できます。この 2 つに必要なのは、Python の標準ライブラリだけです。`--headings ja` を付けると、ブックの見出しが日本語（ID、項目、テスト、スクリプト、引数）になります。英語と日本語の見出しは、同じ列を指します。[検証例の使い方](examples/lsi-verification-method/README.ja.md) · [生成スクリプト](examples/lsi-verification-method/make_plan.py)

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
| `results.jsonl` | どのテストをどのコマンドで実行し、どう終了したか。ログはどこにあるか | M1 |
| `summary.md` | 確認が必要な項目はどれか、一部だけの実行か、途中で中断したか | M1 |
| `junit.xml` | CI のテスト結果にどの実行を失敗として表示するか | M1 |
| 端末の進捗の表示 | 回帰はどこまで進み、ここまでに何が落ちたか | M1 |
| `report.xlsx` | 各検証項目の結果。検証計画の各行の横、またはチームのテンプレートのコピーに記入する | M2 |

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
| M0 | パッケージ構成、開発ルール、Linux・macOS での CI。ライセンスは採用済み。 |
| M1 | Excel のブックとテキストからの計画の読み込み、計画の検査、ローカルでの並列実行、合否判定、比較元のランナーとの結果照合 |
| L1・L2 | ローカル GitLab CI の導入は承認済みで、着手は M1e の受入後。L1 で GitHub と同じ検査を Linux・macOS の Runner に流し、L2 で受入回帰の JUnit と成果物を手元に残す。[ローカル GitLab CI の計画](docs/PLAN.ja.md#マイルストーン) |
| M2 | 検証計画のブックやチームのテンプレートから Excel 報告書を生成 |
| M3 | ログに記録した目標の達成判定、機能カバレッジ、RTL のコードカバレッジ |
| M4 | 回帰結果の比較と失敗したテストの再実行。ランダム検証では記録したシードでの再現や、未達の目標に向けたシードの探索も行う |
| M5 | Linux でのクラスタ回帰に Slurm を採用。バックエンドの計画は M4 の後。[選定理由](docs/notes/m5-workload-manager-proposal.ja.md) |
| M6 | 波形（失敗の位置でビューア Surfer で開く）、チェックポイント、実行間の比較を使った失敗の原因調査 |

設計計画には各マイルストーンの受入条件があります。openpyxl は、Excel の計画を読むために M1a から必須で、M2 では Excel の報告書を書くのにも使います。開発ルールなど、承認待ちの事項は、設計計画の「この計画に必要な承認」にあります。[マイルストーンの受入条件](docs/PLAN.ja.md#マイルストーン) · [必要な承認](docs/PLAN.ja.md#この計画に必要な承認)

## リポジトリの内容

| パス | 内容 |
| --- | --- |
| `docs/PLAN.ja.md` | 設計計画。入力、実行、判定、カバレッジ、出力、マイルストーン、必要な承認 |
| `docs/GLOSSARY.ja.md`、`docs/FAQ.ja.md` | 用語集とよくある質問 |
| `docs/notes/` | 決定ごとの提案。ローカル GitLab CI と、M5 のワークロードマネージャー |
| `docs/images/` | 文書で使う図。英語版と日本語版がある |
| `examples/lsi-verification-method/` | 受入用の計画の生成スクリプトとその説明 |
| `tests/` | 生成スクリプトの単体テスト |

どの文書も英語で書き、日本語版（`X.ja.md`）を横に置きます。食い違ったときは英語版に従います。貢献者向けの規則は M0 で整えます。

## ライセンス

kirimasim-regress のライセンスは Apache License 2.0 with LLVM Exceptions（`Apache-2.0 WITH LLVM-exception`）です。[ライセンス全文](LICENSE)
