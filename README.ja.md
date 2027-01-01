# kirimasim-regress

本プロジェクトの開発に AI を利用しています。人が仕様と変更の採否を判断します。[AI 開発方針](AI_POLICY.ja.md)

[English](README.md)

[開発の進捗](#開発の進捗) · [回帰テストが必要な理由](#回帰テストが必要な理由) · [できること](#できること) · [試してみる](#試してみる) · [コマンド](#コマンド) · [UVM のプロジェクトで使う](#uvm-のプロジェクトで使う) · [チームでの使い方](#チームでの使い方) · [運用の例](#運用の例) · [サンプル計画の生成](#サンプル計画の生成) · [検証計画の例](#検証計画の例) · [設定の与え方](#設定の与え方) · [回帰テストの流れ](#回帰テストの流れ) · [必要なもの](#必要なもの) · [マイルストーン](#マイルストーン) · [リポジトリの内容](#リポジトリの内容) · [設計計画](docs/PLAN.ja.md) · [用語集](docs/GLOSSARY.ja.md) · [FAQ](docs/FAQ.ja.md)

[![CI](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml?query=branch%3Amain)
[![リリース 0.1.0](https://img.shields.io/badge/version-0.1.0-326487)](https://github.com/kurochan001/kirimasim-regress/releases/tag/v0.1.0)
[![Python 3.12 以降](https://img.shields.io/badge/Python-3.12%2B-326487?logo=python&logoColor=white)](#必要なもの)
[![対象 OS は Linux と macOS](https://img.shields.io/badge/target-Linux%20%2F%20macOS-40556B)](docs/PLAN.ja.md#動作環境)
[![ライセンス：Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

### 商用シミュレータおよびその他の商用EDAツールの取り扱い

商用製品のライセンス契約では、リバースエンジニアリング、競合製品の開発を目的とした利用、比較・評価結果の公開などが制限されている場合があります。

本プロジェクトでは、ライセンス契約への抵触を防ぎ、開発の独立性と検証の再現性を確保するため、個々の製品のライセンス条件にかかわらず、以下の行為を禁止します。

- 本プロジェクトの開発・調査・比較・検証を目的として、商用シミュレータやその他の商用EDAツールを実行すること
- これらの製品との動作・性能・実行結果の比較
- リバースエンジニアリングや内部動作の調査
- 上記の行為を第三者に依頼すること
- これらの製品の出力や診断情報を利用・投稿すること

第三者が取得した結果や、匿名化した抜粋・要約も禁止の対象です。ファイルの添付や外部リンクによる共有も禁止します。

実装や検証の根拠には、公開された規格・仕様、自作の最小再現例、解析解、独立した参照モデル、[プロジェクトが認めたオープンソースツール](docs/OPEN_SOURCE_TOOLS.ja.md)を使用してください。

## プロジェクトの概要

kirimasim-regress は、SystemVerilog の設計やテストベンチを変更したあと、検証計画に沿ってテストを再実行する回帰ツールです。どの検証項目が引き続き合格するかを報告し、失敗した項目からはログと再現用のコマンドをたどれます。計画には、入力を固定したテストや過去の不具合の再現テストを登録し、さまざまな入力を試したい項目にはランダム検証も組み込めます。

計画は Excel のブックかテキストで書きます。コマンド `kirimasim-regress` は、計画を検査し、kirimasim、Icarus Verilog、または自作のランナースクリプトで実行し、計画の規則で各実行を判定して、Excel の報告書を書きます。失敗をまとめるコマンド、波形を開くコマンド、失敗が始まったコミットを探すコマンドもあります。各チームの計画と報告書テンプレートは、利用者の手元に置きます。[シミュレータ本体の kirimasim](https://github.com/kurochan001/kirimasim) · [設計計画](docs/PLAN.ja.md)

## 開発の進捗

![2027-01-01 時点で M0 から M8 を実装済み。DDR の機能回帰は両版で各 153 ジョブが合格。チームの共有先、別ホストへの転送、実設計の除外、対話的デバッグが未確認。](docs/images/development-progress.ja.svg)

初回リリースは [0.1.0](https://github.com/kurochan001/kirimasim-regress/releases/tag/v0.1.0) です。この版で回帰を再現するには、タグ `v0.1.0` を指定します。[検証記録](docs/PLAN.ja.md#レビューの記録) · [マイルストーン](#マイルストーン)

[ファミリーの連携レビュー（2026-12-31）](docs/notes/family-review-2026-12-31.ja.md) · [0.1.0 の次に進める順序の提案](docs/notes/family-integration-proposal.ja.md) · [UVM の段階別トリアージ](docs/notes/uvm-parts-proposal.ja.md#受入の記録)

[DDR の検証結果](docs/notes/kirimasim-coverage-proposal.ja.md#macos-での-ddr-の固定版と候補版の比較) · [CI の結果の結合](docs/notes/regression-shards-proposal.ja.md#実行結果を結合する) · [除外のレビュー](docs/notes/unr-audit-proposal.ja.md) · [チェックポイントと対話操作の開発計画（`cca53658c`）](https://github.com/kurochan001/kirimasim/blob/cca53658c9c0e5157cef3977ad300813140fa289/README.md)

## 回帰テストが必要な理由

ある箇所を直した変更が、別の箇所を壊すことがあります。不具合の修正、タイミングや面積の最適化、機能の追加、シミュレータやライブラリの版上げは、誰も触っていない部分の動作まで変えることがあります。変更のたびに、それまで合格していたテストを流し直せば、壊れたことをその変更の直後に見つけられ、原因を絞り込みやすくなります。

- 変更の影響は、変更した場所から離れたところに出ることがあります。たとえば、変更したブロックとバスやパラメータを共有するブロックです。
- 直した不具合が、また戻ってくることがあります。その不具合を再現するテストを計画に残しておけば、再発したときに検出できます。
- リリースやテープアウトのような判断の前には、どの要件が、古い版ではなく今の版で合格しているかを示す必要があります。
- テストとシードが数百にもなると、手で流し直して結果を集めるのは時間がかかり、漏れも出ます。そのため、実行と判定を自動にする必要があります。

## できること

- チームが書いている形のまま、Excel のブックから検証計画を読みます。チーム独自の配置のブックは対応づけで読み、CSV、TOML、JSON も同じ計画として読みます。ブックの横に生成する TOML の写しで、git で何が変わったかを見られます。Excel を使わないチームは、TOML だけで計画を書けます（M1）。
- 何かを実行する前に計画を検査し、エラーをすべて、シートとセル、または行とともに報告します（M1）。
- 選んだテストを CPU の枠（`-j N`、`cpus`）の中で並列に実行し、ジョブごとに時間の上限を適用し、ジョブが起動したすべてのプロセスとともに終了させます。実行中は、端末に進み具合を出します（M1）。
- 各実行を、書かれた規則だけで判定します。合格とする終了コード、ログに必要なパターンと禁止するパターン、ランナースクリプトの JUnit のファイルです。スキップしたテスト、既知の失敗、一部だけの実行は、そのとおりに示し、合格には数えません（M1）。
- シミュレータの場所のようにマシンごとに違うものは、環境設定ファイルで与えます。計画には、特定のマシンのパスを書きません（M1）。
- 各実行を再現するのに必要なものを記録します。コマンドライン、シード、シミュレータとツールの版、時刻、デザインの指紋です（M1）。
- 結果を計画のブックのコピーやチームの報告書のテンプレートに書いて、CI が共有フォルダに置き（M2）、kirimasim と Verilator のカバレッジとログの目標を、合格した実行の分だけ種類ごとに数え（M3）、目標に届くまで新しいシードを探索します（M4）。
- 回帰のジョブを Slurm のクラスタで実行します（M5）。
- 失敗を症状ごとにまとめ、2 つの回帰を比べ、失敗の波形を Surfer で開き、最初に失敗したコミットを探します（M4 と M6）。
- ランナーが測った値を限界値と比べ（M7）、フォーマルの道具の結果を規則で判定します（M8）。

シミュレータは変えず、カバレッジの計測、刺激の生成、サインオフもしません。計測するのはシミュレータとテストベンチで、結果を承認するのは人です。[対象外](docs/PLAN.ja.md#対象外)

## 0.1.0 の制限

- `triage` は回帰ディレクトリごとに実行します。複数の段階がある場合は、2 回の実行の同じ段階を `diff` で比較します。
- ランナースクリプトには、波形を書き出すための引数を `wave_arg` に指定します。`run <計画> --list --wave-rerun` で選択結果を確認します。同じコマンドで再実行するスクリプトのテストごとに警告が出ます。
- 組み込みのシミュレータアダプターは `icarus` と `kirimasim` です。他のツールはランナースクリプトから呼びます。CLI には自作アダプターを読み込む機能がありません。 [ランナーの例](examples/runner-script/README.ja.md)

## 試してみる

この例に必要なのは Python 3.12 以降だけで、シミュレータは要りません。このリポジトリを取得して、ツールをインストールします。

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/kurochan001/kirimasim-regress.git
python3 -m venv kirimasim-regress/.venv
. kirimasim-regress/.venv/bin/activate
python -m pip install ./kirimasim-regress
```

ランナースクリプトを、シミュレーションの代わりにします。新しいディレクトリに `check.py` という名前で保存してください。

```python
import random
import sys

seed = int(sys.argv[1].partition("=")[2])
a, b = random.Random(seed).choices(range(256), k=2)
print(f"seed {seed}: {a} + {b}")
if a + b > 255:
    sys.exit(f"ERROR: {a} + {b} does not fit eight bits")
print("PASS")
```

計画には、テスト、シードの数、合格の条件を書きます。スクリプトの横に `plan.toml` という名前で保存します。

```toml
[plan]
name = "first"

[defaults]
timeout = "1m"
seed_arg = "--seed={seed}"

[[item]]
id = "SUM-001"
title = "The sum of two bytes fits eight bits"

  [[item.test]]
  name = "sum_random"
  script = "check.py"
  seeds = 6
  pass.require = ['^PASS']
```

```sh
kirimasim-regress plan validate plan.toml
kirimasim-regress run plan.toml --out out/first
kirimasim-regress triage out/first
kirimasim-regress report out/first
```

シード 2、5、6 が失敗するので、`run` は終了コード 1 で終わります。`triage` を使うと、3 件が同じ症状だと分かります。

```text
1 failure group in out/first
- 998e091c300e fail, 3 — ERROR: <number> + <number> does not fit eight bits
  First observed 2026-12-24T00:18:50Z in out/first
  SUM-001 / sum_random / 2 / attempt 1
  runs/sum_random/2/attempt-1/output.log
```

`out/first` には、各実行のログ、`summary.md`、CI 向けの `junit.xml`、Excel の報告書があります。`kirimasim-regress run --rerun out/first --root . --out out/again` とすると、失敗した 3 件を同じシードで繰り返します。

## コマンド

![3 段に分けたコマンド。計画を扱うもの、実行、保存した回帰の結果を読むもの。](docs/images/commands.ja.svg)

| 知りたいこと | コマンド |
| --- | --- |
| 計画は正しいか | `plan validate`。ブックと TOML の写しの一致は `plan check` |
| 設計はいまも合格するか | `run <plan> --out <new directory>`。一部だけなら `--tag`、`--priority`、`--item`、`--test` |
| 何が実行されるか | `run <plan> --list` |
| 各項目の結果はどうか | `report <regression>` |
| どの失敗が同じ症状か | `triage <regression>` |
| UVM 回帰のどの段階で失敗したか | `triage --parts <親ディレクトリ>` |
| 前回から何が変わったか | `diff <earlier> <later>` |
| 失敗したとき何が起きているか | `run --rerun <regression> --root . --out <new directory> --wave-rerun` の後に `view <regression> <test>/<seed>` |
| 2 つの波形はどこで分かれるか | `wave-diff <earlier> <later>` |
| どのコミットから失敗したか | `bisect <plan> --repo . --good <commit> --bad <commit> --failed <regression> --test <test>` |
| 修正後、失敗したシードは合格するか | `run --rerun <regression> --root . --out <new directory>` |
| 残す価値のあるシードはどれか | `seeds <regression>` |

オプションは `run --help` などで見られます。`run` の終了コードは、選んだ実行がすべて合格すれば 0、そうでなければ 1、計画か引数の誤りは 2、中断は 130 です。[終了コード](docs/PLAN.ja.md#回帰ツールの終了コード) · [トリアージ](docs/PLAN.ja.md#トリアージ)

## UVM のプロジェクトで使う

[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) は、写して使う UVM の環境です。コマンド `dv.py regress` が、その検証項目表をこのツールで実行します。保存した結果は [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) で開けます。

![失敗から修正までの 5 つの手順。triage でまとめ、run --rerun と view で見て、bisect で変更を探し、run --rerun と diff で確かめ、失敗したシードを計画に残す。](docs/images/failure-to-fix.ja.svg)

手順、試した結果、まだ足りないものは、[kirimasim-uvm-template と組み合わせて使う](docs/UVM_TEMPLATE.ja.md)にあります。

## チームでの使い方

![6 つの手順の一巡。計画の編集、写しの作成とコミット、CI の検査と実行、結果、共有と確認、対応を経て、また編集に戻る。](docs/images/team-workflow.ja.svg)

図は、1 つの変更がツールを通る流れです。人が計画を編集し、ブックと TOML の写しをコミットします。CI は 2 つが一致することを確かめ、回帰を実行して、結果を残します。報告書はチームが共有するフォルダに置かれ、失敗をどうするかは人が決めます。ツールは失敗を隠しません。失敗したシードは、原因を直すまで失敗のままで、再実行が合格しても置き換わりません。[Excel の計画を版管理する](docs/PLAN.ja.md#excel-の計画を版管理する) · [報告書](docs/PLAN.ja.md#報告書)

## 運用の例

新しいテストを作ってからサインオフまで、チームがこのツールで検証を進めるやり方の例です。時刻や数は架空のものです。

![6 つの手順。ブランチでテストを作り、完成を判定し、確認して承認し、main にマージする。凍結の日まで毎晩、GitLab の定期実行が新しいシードで計画を実行し、朝に報告が届き、人が失敗ごとにトリアージする。直したものと失敗したシードは計画に入り、次の夜に実行される。凍結の日に、凍結したコミットで計画を実行し、人がサインオフする。凍結の後も計画は残る。チームが決めた時期まで、ランダムのテストとジッターを加えるテストを新しいシードで毎晩実行し、ECO のたびに計画全体をまた実行する。](docs/images/operation-lifecycle.ja.svg)

1. テストを作る。作成者はブランチで、計画に項目とそのテストを足し、テストベンチを書きます。`run plan.xlsx --test fifo_wrap --out try-1` は、そのテストだけを、すべてのシードで実行します。git は 2 つのブックをマージできないので、ブックを編集するのは一度に 1 人です。
2. 完成を判定する。今の設計ですべてのシードで合格し、`require` のパターンが、比べたトランザクションの数など、何かを確かめたことを示せば、テストは完成です。さらに、わざと不具合を埋めた設計では失敗しなければなりません。題材の多くのランナーは、`--demo-bug` でそのような不具合を埋めます。その項目のカバレッジの目標にも届いているか、足りない分を備考の列に書きます。
3. 確認して承認する。作成者はマージリクエストを出します。レビュー担当は、TOML の写しとテストベンチの差分を読んで承認します。main へのマージで、テストは回帰に入り、承認はマージリクエストの記録に残ります。
4. 毎晩実行する。CI は、コミットごとに短いテストを、毎晩 GitLab の定期実行で計画全体を実行します（下のコマンドを参照）。朝には報告書が共有フォルダにあり、GitLab が JUnit の結果を表示します。
5. 翌朝、失敗ごとにトリアージする。2 つ目の図のとおりです。
6. 凍結の日まで続ける。チームが決めた日、たとえば RTL の凍結の日に、凍結したコミットで計画を実行します。サインオフには、すべての項目の合格、除外を承認したうえで必須のカバレッジの目標をすべて満たすこと、既知の失敗がすべて直っているか、理由を付けて受け入れられていることが要ります。ツールは根拠を示し、サインオフは人がします。凍結の後も計画は残り、ECO などの変更のたびに、また回帰を実行します。ランダムのテストと、ランダムなジッターを加えるテストは、チームが決めたもっと後の時期まで、新しいシードで毎晩続けることがあります（下の、凍結の後のランダム検証の部分を参照）。

CI が実行するもの：

```sh
kirimasim-regress run plan.xlsx --tag smoke --out smoke-<commit>         # on each commit
kirimasim-regress run plan.xlsx --random-seeds --out nightly-2027-01-15  # at 01:00 every night
```

夜間の実行は、シードを回数で指定したテストに新しいシードを与え、固定のシードのリストはそのまま使います。優先度 1 の項目から実行するので、その結果が先にそろいます。一晩に収まらなくなったら、`-j` を上げるか、Slurm でクラスタに移します。

![1 件の失敗のトリアージ。報告書を読み、同じコマンドとシードで失敗を再現し、原因を突き止める。原因は、設計、テストベンチ、環境、シミュレータのどれか。すぐ直せる失敗は、レビューを経て修正をマージし、失敗したシードを計画に足す。まだ直せない失敗は、既知の問題の列に書き、別に数える。次の夜に確かめる。再実行が失敗を置き換えることはない。](docs/images/operation-triage.ja.svg)

- 読む。`summary.md` と報告書は、失敗を項目ごとに並べます。前の夜との `diff` で、新しく失敗したテストが分かります。`triage` は、同じ症状の失敗を 1 つのグループにまとめます。
- 再現する。どの失敗にも、同じシードでもう一度実行するコマンドが付きます。`run --rerun` に `--wave-rerun` を付けて波形の出力を要求し、`view` がその波形を Surfer で最初のエラーの時刻に開きます。
- 原因を突き止める。項目の担当者か、その日の当番が、4 つのどれかを決めます。設計、テストベンチ、環境（ツールがない、ディスクがいっぱい、時間の上限がテストの時間に近すぎる）、シミュレータです。
- 対応する。修正は、ほかの変更と同じくマージリクエストを通します。失敗したシードは固定のシードとして計画に入り、毎晩実行されます。すぐには直せない失敗は、既知の問題の列に課題を書きます。すると、新しい失敗とは別に数えられ、合格には数えられません。シミュレータの不具合は、その開発元に伝えます。kirimasim での `local-cordic` の失敗は、その例です（kirimasim の issue 144）。
- 確かめる。次の夜に、修正が効いたかが分かります。既知の問題を持つテストが合格すると、報告書がそれを示し、その記載を外します。

再実行が失敗を置き換えることはありません。最初の失敗は結果に残り、失敗するテストを計画から外すこともしません。実行できないテストを止めるのは、スキップの列に理由を書き、レビューで認められたときだけです。

凍結の後のランダム検証。凍結で止まるのは設計の変更で、不具合の探索ではありません。チームが決めた後の時期、たとえばネットリストの引き渡しやテープアウトまで、ランダムのテストを新しいシードで毎晩続けることがあります。凍結の日の合格が示すのは、それまでに試したシードでは不具合が見つからなかったことで、新しいシードが不具合を見つけることはまだあります。RTL が変わらない間は、入力を固定したテストは毎晩同じ結果になるので、夜間の実行をランダムのテストに絞れます。

```sh
kirimasim-regress run plan.xlsx --tag random --random-seeds --out after-freeze-2027-03-20  # every night until the date the team set
```

- 続けるもの。制約付きランダムのテストと、ランダムなジッターを加えるテストです。ジッターは、たとえばクロックの半周期や、ハンドシェイクの待ち時間に加えます。ジッターはテストベンチかそのランナースクリプトがシードから作り、ツールは、ほかのランダムのテストと同じく、シードと引数を渡して記録します。題材では、`local-async-fifo` と `local-cdc-handshake` のランナーが、`--seed` から、クロックの各半周期が −1、0、+1 tick のどれかだけ変わるランダムな区間を作ります。
- 選び方。続けるテストには、計画で `random` のようなタグを付けます。`summary.md` の先頭に、一部だけの回帰であることと、選ばなかったテストの件数が出ます。要約と Excel の報告書では、それらを「not selected」と示します。そのため、サインオフの実行と取り違えません。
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

このリポジトリのルートで、Git と Python 3.12 以降を使います。生成スクリプトは、計画を Excel のブックとして書きます。これには openpyxl が要りますが、シミュレータのインストールは不要です。次のコマンドで、openpyxl を仮想環境に入れ、検証例を新しいディレクトリに取得して受入用に選んだ版に固定し、ブックを書きます。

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

このツールは、Excel・CSV・TOML・JSON を共通の検証計画として読み込みます。選択したテストを並列に実行し、終了コードと、ログに必要なパターン・禁止するパターンで各実行を判定します。ランナースクリプトを使う場合は JUnit の結果も確認します。報告書では、実行結果を検証項目ごとにまとめます。[検証計画の形式](docs/PLAN.ja.md#検証計画) · [判定規則](docs/PLAN.ja.md#判定)

![回帰ツールが検証計画を読み、選択したテストを実行し、終了コードやログから結果と報告書を作る流れ。](docs/images/regression-flow.ja.svg)

たとえば FIFO の順序を確かめるテストでは、A、B の順に書き込み、2 回読み出して A、B の順に戻ることを確認します。シードの指定がなければ、このテストは回帰ごとに 1 回実行します。さらに多くの操作列を試したい場合は、読み書きをランダムに組み合わせるテストを同じ計画に追加できます。そのテストではシードも記録するので、失敗した操作列を再現できます。[シードの指定方法](docs/PLAN.ja.md#種) · [3 つのシードでの判定例](docs/images/seed-verdict.ja.svg)

| 出力 | 確認できること |
| --- | --- |
| `plan.json` | どの検証計画から実行したか |
| `regression.json` | どの設定、選択、版、コミットで実行し、最後まで終わったか |
| `results.jsonl` | どのテストをどのコマンドで実行し、どう終了したか。ログはどこにあるか |
| `summary.md` | 確認が必要な項目はどれか、一部だけの実行か、途中で中断したか |
| `junit.xml` | CI のテスト結果にどの実行を失敗として表示するか |
| `runs/<test>/<seed>/attempt-<n>/` | その実行が書いたもの。ログと、シミュレータやランナーのファイル |
| 端末の進捗の表示 | 回帰はどこまで進み、ここまでに何が落ちたか |
| `report.xlsx` | 各検証項目の結果。検証計画の各行の横、またはチームのテンプレートのコピーに記入する |

保存済みの回帰から報告書を作るには `kirimasim-regress report out/nightly` を実行します。テキストの計画からは標準のブックを作ります。計画のブックをコピーするには元のファイルを `--plan` で指定します。元のブックが手元にない場合は `--generic` で標準のブックを作れます。[報告書の使い方](docs/PLAN.ja.md#報告書) · [テンプレートの見本](examples/report-template/README.ja.md)

## 必要なもの

| ソフトウェア | 用途 | 必要な場合 |
| --- | --- | --- |
| Python 3.12 以降 | ツール本体 | 常に |
| openpyxl 3.1 系の 3.1.5 以降 | Excel のブックからの計画の読み込みと、Excel の報告書の書き出し | 常に。`pip` が入れる |
| Git | 回帰の記録に入れるコミットと、`bisect` | `bisect` を使うとき |
| kirimasim 0.7.1 | 計画の `simulator = "kirimasim"` のビルド。アダプターが結果ファイルを読む | このビルドを使うとき |
| Icarus Verilog | `simulator = "icarus"` のビルドと受入用の題材 | このビルドを使うとき |
| Verilator | 自作のランナースクリプトが起動する。ツールはカバレッジファイルを読む | `run --coverage` を使うとき |
| Slurm | `run --backend slurm` | クラスタを使うとき |
| Surfer、GTKWave の `fst2vcd` | `view` と `wave-diff`。`fst2vcd` は FST の比較に使う | 波形を見るとき |

計画を実行するのに Excel 自体は要らず、TOML で書いた計画なら Excel はまったく要りません。ツールは Linux（WSL2 を含む）と macOS で動きます。Windows そのものには対応していません。[動作環境](docs/PLAN.ja.md#動作環境) · [どの kirimasim が必要か](docs/FAQ.ja.md#どの-kirimasim-が必要ですか)

## マイルストーン

![M0 から M8 までのマイルストーンの順序と、それぞれが使うもの、待つもの。M6 のうち kirimasim の P9 と P11 を使う機能のほかは、すべて実装済み。](docs/images/milestones.ja.svg)

| マイルストーン | 内容と状態 |
| --- | --- |
| M0 | パッケージ構成、開発ルール、Linux・macOS での CI。ライセンスは採用済み。2026-12-01 に実装。正式な完了承認は未記録。[M0 の提案](docs/notes/m0-proposal.ja.md) |
| M1 | Excel のブックとテキストからの計画の読み込み、計画の検査、ローカルでの並列実行、合否判定、比較元のランナーとの結果照合。計画の読み込みと検査の M1a、ランナースクリプトのテストを実行する M1b、判定と Icarus Verilog と kirimasim のアダプターの M1c、ブックの TOML の写しの M1d は 2026-12-01 に実装。M1e の受入の実行は、題材の比較元のランナーとジョブごとに一致した（[記録](docs/notes/m1e-acceptance.ja.md)）。2026-12-01 に保守者が M1 を受け入れた。kirimasim 自身のスイート kirimasim-tests も、その 22,773 のテストごとに 1 つのジョブで実行し、どのテストも夜間の実行と同じ結果になった（[記録](docs/notes/m1e-kirimasim-tests.ja.md)）。[M1a](docs/notes/m1a-proposal.ja.md) · [M1b](docs/notes/m1b-proposal.ja.md) · [M1c](docs/notes/m1c-proposal.ja.md) · [M1d](docs/notes/m1d-proposal.ja.md) |
| L1・L2 | Linux と macOS で、ローカル GitLab の検査結果が GitHub と一致しました。Linux の受入回帰は比較元と一致し、JUnit と成果物全体を保存しました。[ローカル GitLab CI の計画](docs/PLAN.ja.md#マイルストーン) |
| M2 | Excel 報告書と保存済み結果からの再生成を実装。GitLab は完了した回帰の報告書を成果物として保存でき、マウント先を指定すると公開する。[M2 の提案](docs/notes/m2-proposal.ja.md) |
| M3 | `run --coverage` が名前付きログ目標（M3a）、Verilator と kirimasim の機能カバレッジ（M3b）、Verilator 5.052 と kirimasim の RTL コードカバレッジ（M3c）を集計する。計画が kirimasim に直接渡すビルドでは、ランナースクリプトは要らない。[計画のカバレッジ](docs/PLAN.ja.md#カバレッジとランダム検証) · [未達のビン名](docs/notes/coverage-bin-names-proposal.ja.md) |
| M4 | `diff` が保存済みの結果を比較し、`run --rerun` が不合格の組を再実行する。`run --until-goals` が予算内でシードを探索し、`seeds` が保存済みカバレッジから短い回帰の候補を示す。[比較](docs/notes/m4-diff-proposal.ja.md) · [再実行](docs/notes/m4-rerun-proposal.ja.md) · [探索](docs/notes/m4-exploration-proposal.ja.md) · [候補](docs/notes/m4-seeds-proposal.ja.md) | · [UVM の段階別トリアージ](docs/notes/uvm-parts-proposal.ja.md)
| M5 | `run --backend slurm` がビルドとテストを配列で実行する。NFS を共有する Linux の 2 ノードで Slurm 23.11.4 を使い、ローカルとの判定の一致、ワーカーの障害と復旧を検証済み。[M5a の CLI](docs/notes/m5a-slurm-proposal.ja.md) · [M5b の受け入れ](docs/notes/m5b-slurm-backend-proposal.ja.md#受け入れの記録) |
| M6 | `triage` は失敗を症状ごとにまとめる。`wave-diff` は VCD または FST の最初の観測差を求め、その時刻に合わせて二つのファイルを Surfer で開ける。`view` は失敗の波形を開き、`bisect` はその失敗が始まったコミットを特定する。[M6a の失敗の分類](docs/notes/m6a-failure-signatures-proposal.ja.md) · [M6b の VCD 比較](docs/notes/m6b-wave-diff-proposal.ja.md) · [M6c の Surfer 連携](docs/notes/m6c-surfer-view-proposal.ja.md) · [M6d の二分探索](docs/notes/m6d-bisect-proposal.ja.md) · [M6e の 2 波形表示](docs/notes/m6e-paired-surfer-proposal.ja.md) · [M6f の FST 比較](docs/notes/m6f-fst-comparison-proposal.ja.md) | · [UVM の段階別トリアージ](docs/notes/uvm-parts-proposal.ja.md)
| M7 | ランナーの測定値に、単位、十進数の範囲、絶対許容差を指定できる。JUnit に判定を、Excel に測定値と規則を記録する。[ngspice の受け入れ](docs/notes/m7-measurements-proposal.ja.md#受け入れの記録) |
| M8 | ランナーがフォーマルのチェックを版付きのマニフェストに記録する。規則が状態を判定し、有界の結果には最小の深さを求める。JUnit に規則ごとの判定を、Excel にチェックごとの行を記録する。[題材のフォーマルの例での受入](docs/notes/m8-formal-proposal.ja.md#受入の記録) |

設計計画には、各マイルストーンの受入条件と、まだ承認が必要な事項があります。[マイルストーンの受入条件](docs/PLAN.ja.md#マイルストーン) · [必要な承認](docs/PLAN.ja.md#この計画に必要な承認)

## リポジトリの内容

| パス | 内容 |
| --- | --- |
| `docs/PLAN.ja.md` | 設計計画。入力、実行、判定、カバレッジ、出力、マイルストーン、必要な承認 |
| `docs/UVM_TEMPLATE.ja.md` | kirimasim-uvm-template、kirimasim-vscode と組み合わせた使い方 |
| `docs/GLOSSARY.ja.md`、`docs/FAQ.ja.md` | 用語集とよくある質問 |
| `docs/notes/` | M0 から M8 までの、決定ごとの提案と受け入れの記録。レビューと引き継ぎ |
| `docs/images/` | 文書で使う図。英語版と日本語版がある |
| `examples/lsi-verification-handbook/` | 受入用の計画の生成スクリプトとその説明 |
| `examples/kirimasim-tests/` | テストごとに 1 つのジョブを持つ kirimasim-tests の計画の生成スクリプトとその説明 |
| `examples/fifo-coverage/` | FIFO の例。ランナーなしで、シードのラウンドを重ねて kirimasim のカバレッジの目標に届く |
| `examples/report-template/` | 報告書のテンプレートと、その欄の埋め方 |
| `tests/` | コマンド、生成スクリプト、検査の単体テスト |
| `src/kirimasim_regress/` | パッケージと、そのコマンド `kirimasim-regress` |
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
| [kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) | 写して使う UVM の検証環境。回帰はこのツールで実行する |
| [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) | シリーズの結果を表示する VS Code 拡張 |
| [kirimasim-unr](https://github.com/kurochan001/kirimasim-unr) | 届いていないカバレッジの点に、そもそも到達できるかを調べる |
| [kirimasim-formal](https://github.com/kurochan001/kirimasim-formal)、[kirimasim-formal-native](https://github.com/kurochan001/kirimasim-formal-native) | 2 つのフォーマル検査器 |
| [kirimasim-bench](https://github.com/kurochan001/kirimasim-bench) | 文書にした方法での SystemVerilog シミュレータの速度比較 |
| [kirimaspice](https://github.com/kurochan001/kirimaspice) | 姉妹プロジェクトの SPICE 回路シミュレータ |
| [kirimasim-ams](https://github.com/kurochan001/kirimasim-ams) | kirimaspice とのミックスドシグナル・シミュレーションの VPI ブリッジ |
| [kirimasim-fmi](https://github.com/kurochan001/kirimasim-fmi) | FMI 3 の連成シミュレーションのマスター |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) | 実行できる例で kirimasim も確かめる LSI 検証のハンドブック |
| [kurochan001/slang](https://github.com/kurochan001/slang) | kirimasim がフロントエンドに使う slang のフォーク |

## ライセンス

kirimasim-regress のライセンスは Apache License 2.0 with LLVM Exceptions（`Apache-2.0 WITH LLVM-exception`）です。[ライセンス全文](LICENSE)
