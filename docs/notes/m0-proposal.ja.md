# M0 の提案：リポジトリの基本

[English](m0-proposal.md) · [設計計画](../PLAN.ja.md#マイルストーン) · [この計画に必要な承認](../PLAN.ja.md#この計画に必要な承認)

英語版が原文です。2026-12-01 に提案しました。2026-12-01 に、保守者は、「この提案に必要な承認」の項目を含め、このノートの推奨をすべて承認しました。M0 で、ここに書いたものを、目的ごとに 1 つのコミットにして加えます。

## 目的

M0 は、後のすべてのマイルストーンが前提にするものを、リポジトリに用意します。各ファイルのライセンス、コマンドを持つ Python のパッケージ、push の前と CI で実行する検査、貢献者と AI アシスタントのための書かれた規則です。これまで規則は引き継ぎのノートにあり、そのノートは 2026-11-29 に削除されました（`git show 3f0db9f:HANDOFF.md` の 1 節）。計画のマイルストーンの表は、次のことを求めています。

| マイルストーン | 内容 | 完了条件 |
| --- | --- | --- |
| M0 | リポジトリの基本：ライセンス、貢献者と AI アシスタントのための規則、`pyproject.toml` を持つ Python のパッケージの配置とコマンドの名前、Linux と macOS での lint と `unittest` の CI、Python 3.11 以降 | 保守者が承認する |

このノートは、各部分について選択肢と推奨を示し、規則の 3 つのファイルの全文を載せます。

## M0 が加えるもの

| パス | 内容 |
| --- | --- |
| `pyproject.toml` | パッケージ：名前、版、依存、コマンド、lint ツールの設定 |
| `src/kirimasim_regress/` | パッケージ本体：版を持つ `__init__.py`、`__main__.py`、コマンドを持つ `cli.py` |
| `requirements-dev.txt` | 開発のためのツール：版を固定した lint ツール |
| `tools/check_docs.py` | 文書と図の検査 |
| `tools/local_ci.py` | push の前に CI の検査をすべて実行し、要約を出す 1 つのスクリプト |
| `.github/workflows/ci.yml` | GitHub の CI。対応する Python の版ごとに、Linux と macOS で `tools/local_ci.py` を実行する |
| `tests/test_cli.py`、`tests/test_check_docs.py` | コマンドと、文書の検査のテスト |
| `CONTRIBUTING.md`、`AGENTS.md`、`CLAUDE.md` | 規則。それぞれ日本語版を持つ |

M0 に含めないもの：issue のフォーム、行動規範、セキュリティの方針、変更履歴、フォーマッター、PyPI への公開。それぞれ、必要になったときに提案できます。

## 各ファイルのライセンス

プロジェクトのライセンスは `Apache-2.0 WITH LLVM-exception` で、2026-11-29 に承認され、`LICENSE` にあります。M0 は、これを 3 か所に書きます。

- `pyproject.toml` は、SPDX の式（`license`）で示し、ファイルの名前（`license-files`）を挙げます。
- 各 Python のファイルは、kirimasim のファイルと同じく、次の 2 行のコメントで始めます。

```python
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
```

- `tools/local_ci.py` は、追跡しているすべての Python のファイルに、この 2 行があることを確かめます。今ある 2 つのファイル、`make_plan.py` とそのテストには、独立したコミットで加えます。

## パッケージ

### 配置と名前

```text
pyproject.toml
requirements-dev.txt
src/kirimasim_regress/__init__.py   __version__
src/kirimasim_regress/__main__.py   python -m kirimasim_regress
src/kirimasim_regress/cli.py        the command
tests/                              unittest
tools/                              check_docs.py, local_ci.py
examples/lsi-verification-method/   make_plan.py, as today
```

- 配布物とコマンドの名前は、計画が案として使っている `kirimasim-regress` にします。モジュールは `kirimasim_regress` です。`src` の配置にすると、テストが、チェックアウトの最上位からパッケージをたまたま読み込むことがありません。
- 最初の版は `0.1.0.dev0` です。`__init__.py` が版を持ち、`pyproject.toml` はそこから読みます。
- M0 では、コマンドにまだサブコマンドはありません。`kirimasim-regress --version` は、ツール、Python、openpyxl の版を出し、報告がそれを示せるようにします（計画の原則 4）。`kirimasim-regress` だけで実行すると、ヘルプを出して 2 で終わります。計画のコマンドは M1 で加えます。
- `make_plan.py` は今の場所に置きます。例であって、パッケージの一部ではありません。

### pyproject.toml

```toml
[build-system]
requires = ["setuptools==84.2.1"]
build-backend = "setuptools.build_meta"

[project]
name = "kirimasim-regress"
dynamic = ["version"]
description = "Runs a SystemVerilog verification plan as a regression and reports by plan item"
readme = "README.md"
license = "Apache-2.0 WITH LLVM-exception"
license-files = ["LICENSE"]
requires-python = ">=3.11"
dependencies = ["openpyxl>=3.1.5,<3.2"]

[project.scripts]
kirimasim-regress = "kirimasim_regress.cli:main"

[tool.setuptools.dynamic]
version = { attr = "kirimasim_regress.__version__" }

[tool.ruff]
target-version = "py311"
line-length = 120

[tool.ruff.lint]
# The rules that find errors, not matters of style. ruff's own default is wider;
# written out, these do not change with a new version of ruff.
select = ["E4", "E7", "E9", "F"]
```

### ビルドのバックエンド

`pyproject.toml` は、パッケージをビルドするツールを指定します。ビルドとインストールに要り、実行には要りません。新しい依存なので、保守者が選びます。

| 選択肢 | 版とライセンス（PyPI、2026-12-01） | 利点 | 欠点 |
| --- | --- | --- | --- |
| setuptools（推奨） | 84.2.1、MIT、依存なし | いちばん使われているバックエンド。SPDX の式と `src` の配置を読み、pip がよく知っている | 大きい |
| flit-core | 4.2.0、BSD-3-Clause、依存なし | 小さい | 使う人が少ない。`WITH` を含む式の扱いは未確認 |
| hatchling | 1.33.0、MIT、依存が 4 つ | 新しいプロジェクトでよく使われる | packaging、pathspec、pluggy、trove-classifiers を持ち込む |

ビルドがどこでも同じになるように、版は完全に固定します。新しい版は依存の変更として、独立したコミットで行います。

### 実行時の依存

openpyxl は、2026-11-29 に、ツールが最初から必要とする依存として承認され、3.1.5 で確かめています。計画のブックについての規則（数式、`=` で始まる文字列、画像とテキストボックス）は、3.1.5 で確かめたものです。そこで M0 は `openpyxl>=3.1.5,<3.2` を求めます。3.1 の中の新しい版は受け入れ、3.2 は確認を待ちます。

## 検査と CI

### 文書の検査：tools/check_docs.py

引き継ぎのノートは、push の前に毎回、手で行う検査を挙げていました（5 節）。M0 はそれをスクリプトにします。スクリプトは、問題ごとにファイルと行を示し、1 で終わります。

1. すべての `X.md` に `X.ja.md` があり、すべての図 `X.svg` に `X.ja.svg` がある。
2. 文書の 2 つの版が、数と階層の同じ見出しを持ち、各節で、箇条書き、番号付きの項目、表の行の数が同じである。
3. 表のすべての行が、見出しの行と同じ数のセルを持つ。
4. コードブロックが同じで、すべての TOML のブロックを `tomllib` が読める。
5. すべての `see "..."` と `「...」を参照` が、ある見出しを指している。
6. すべての相対リンクと画像が、あるファイルを指し、アンカーはそのファイルの見出しか `<a id>` を指している。
7. すべての図が整形式の XML で、タイトルと説明を持ち、その言語が名前のとおりである。

`tests/test_check_docs.py` は、各検査に、それを破る文書の組を与えます。

### push の前の 1 つのスクリプト：tools/local_ci.py

kirimasim と同じく、`main` は直接の push を受けるので、検査はまず push するマシンで実行します。`python3 tools/local_ci.py` は、次の順に実行します。

1. コミット済みの全体と、まだコミットしていないものについての `git diff --check`。
2. 追跡しているすべての Python のファイルの、ライセンスの 2 行。
3. 追跡しているすべての Python のファイルへの lint ツール。ツールがなければ「未実行」と報告し、`--skip-lint` がない限り結果を失敗にする。
4. `python -m unittest discover -s tests`。スキップしたテストがあれば、`--allow-skips` がない限り結果を失敗にする。こうすれば、ブックのテストが openpyxl なしに黙って通ることはない。
5. `tools/check_docs.py`。

使った版と、手順ごとに 1 行を出し、失敗した手順があれば 1 で終わります。要約の形は案です。

```text
kirimasim-regress local CI
python 3.14.7, openpyxl 3.1.5, ruff 0.17.6, git 2.55.0
pass  git diff --check
pass  licence lines: <n> files
pass  ruff check
pass  unittest: <n> tests, 0 skipped
pass  documents: <n> pairs, <n> figures
result: pass
```

ローカルの GitLab CI（L1）も同じスクリプトを実行するので、GitHub と GitLab は同じコマンドを実行します。

### lint ツール

計画は、CI の lint ツールを、開発だけの依存として M0 で承認するものに挙げています。

| 選択肢 | 版とライセンス（PyPI、2026-12-01） | 利点 | 欠点 |
| --- | --- | --- | --- |
| ruff（推奨） | 0.17.6、MIT、依存なし | 速い 1 つのプログラム。規則 E4、E7、E9、F は、書き方の規則なしに誤りを見つける | Python のソースではなく、バイナリの wheel |
| pyflakes | 4.1.0、MIT、依存なし | 小さく、純粋な Python | 見つける誤りの種類が少ない |
| flake8 | 7.5.0、MIT、依存が 3 つ | よく知られている | 書き方の規則を加え、pycodestyle、pyflakes、mccabe を持ち込む |
| なし | | 依存がない | 使われない名前や import、一部の誤りは、レビューでしか見つからない |

ruff は、`pyproject.toml` に書いた規則 E4、E7、E9、F で実行します。このノートは、はじめそれを ruff の既定の規則と呼んでいましたが、それは確かめていませんでした。ruff 0.17.6 の既定はもっと広く、今のコードに書き方についての指摘を 23 件出しました。そこで、4 つの規則のグループを書き出します（承認の後、2026-12-01 に訂正）。フォーマッターは M0 に含めません。`requirements-dev.txt` は `ruff==0.17.6` に固定します。

### GitHub の CI：.github/workflows/ci.yml

どのジョブも同じスクリプトを実行します。ランナーは、kirimasim の CI が `6703a5b0` で使っているものです。アクションは、kirimasim や lsi-verification-method と同じく、コミットで固定します。

```yaml
name: CI
on:
  push:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  check:
    name: ${{ matrix.os }}, Python ${{ matrix.python }}
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, macos-26]
        python: ["3.11", "3.12", "3.13", "3.14", "3.15"]
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: ${{ matrix.python }}
      - run: python -m pip install . -r requirements-dev.txt
      - run: kirimasim-regress --version
      - run: python tools/local_ci.py
```

対応する版は、計画が挙げるいちばん古い 3.11 から、いちばん新しいリリースの 3.15（3.15.0 は 2026-10-09）までです。3.11 は、2027-10-31 まで上流で保守されます。Python の新しいリリースは、出たときに加えます。

## 貢献者と AI アシスタントのための規則

規則は 3 つのファイルに置き、それぞれ英語版と日本語版を持ちます。

| ファイル | 誰のためか | 中身 |
| --- | --- | --- |
| `CONTRIBUTING.md` | すべての人 | 受け付けるもの、誰が決めるか、提案、文書、コード、クリーンルーム、コミット、push の前の検査 |
| `AGENTS.md` | どのツールの AI アシスタントも | `CONTRIBUTING.md` に加えてアシスタントがすること：保守者とのやり取り、git、コミットの印、報告 |
| `CLAUDE.md` | Claude Code | Claude Code にほかの 2 つを読ませる案内 |

引き継ぎのノートの 1 節と、kirimasim の `6703a5b0` の `CLAUDE.md`、`AGENTS.md`、`CONTRIBUTING.md`、`docs/spec/AI_POLICY.md` から始め、Python のツールに合うものに絞りました。その中の 2 つの選択は、保守者のものです。

| 問い | 選択肢 | 推奨 |
| --- | --- | --- |
| 外から何を受け付けるか | kirimasim と同じく issue だけ、またはプルリクエストも | 当面は issue だけ。このツールには、例のほかに、変えるコードがまだない |
| Surfer などの EUPL のソースコード | GPL や LGPL と同じく読まない、または読む | 読まない。EUPL も、それらと同じコピーレフトのライセンスである。`view` の WCP のクライアントは、Surfer の文書と動作から書く |

2026-11-30 の 2 つのコミット（`8cbca92`、`b8dedc0`）は、規則がリポジトリに入る前に作られ、`Co-Authored-By` と `Claude-Session` のトレーラーを持っています。履歴は書き換えません。

### CONTRIBUTING.md の本文

タイトルは「kirimasim-regress への貢献」です。最初の行は英語版へリンクし、英語版が正であることを示します。

#### 当面受け付けるもの

kirimasim-regress は提案の段階にあります。設計計画は [docs/PLAN.ja.md](../PLAN.ja.md) で、コードは例の生成スクリプトとそのテストだけです。当面は issue を受け付けます。不具合の報告、計画への質問、計画を変える提案です。プルリクエストは受け付けません。共同作業者は `main` に push します。

issue には、IEEE 1800 や IEEE 1800.2 の本文、図、コード例、他人が書いたコード、商用シミュレータの出力、勤め先の機密を貼らないでください。条項の番号を示し、自分の言葉で説明し、小さな例は自分で書いてください。

#### 誰が決めるか

計画の「この計画に必要な承認」にあるものは、保守者が決めます。計画そのもの、ライセンス、この規則、新しい依存、ファイルの形式、kirimasim のアダプターの分類、コマンドの名前です。そのどれについても、作業は提案から始めます。

#### 提案

- 各マイルストーンや、その各部分は、ノート `docs/notes/<name>-proposal.md` とその日本語版から始める。
- 提案は、選択肢、推奨するもの、未確認のこと、計画のどこを変えるかを示す。
- 実装は承認の後、別のコミットで行う。承認されたものを変えるときも、同じように提案する。

#### 文書

- 文書はすべて英語で書き、日本語版を横に置く。`X.md` と `X.ja.md` で、同じコミットで変える。英語版が正である。図は `X.svg` と `X.ja.svg` にする。
- 文は短く平易にする。太字は使わない。
- 確かめていないことは「未確認」（not confirmed）と書き、確かめる方法を添える。版は調べた値を使う。報告では、何を実行し、何を実行しなかったかを書く。
- kirimasim や lsi-verification-method について書く前に、それを取得し、ファイルを読み直し、コミットを示す。
- 公開する文には、私的なパス、ホスト、マシン、GitHub のアカウント以外の形での人の名前、勤め先についての情報を書かない。

#### コード

- Python 3.11 以降。標準ライブラリ、保守者が実行時のために承認した依存（openpyxl）、`requirements-dev.txt` にある開発のためのツールを使う。新しい依存は保守者を待つ。
- 各 Python のファイルは、ライセンスの 2 行（`# Copyright (c) 2026 The kirimasim-regress Authors` と `# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception`）で始める。
- コマンドは引数のリストとして起動し、シェルを通さない（計画の原則 7）。
- テストは `unittest` を使う。push の前の検査は、スキップしたテストを認めない。

#### クリーンルーム

- GPL、LGPL、EUPL のソースコードは、どの版でも読まない。Icarus Verilog、Verilator、Surfer などである。それらのツールは実行し、文書を読む。lsi-verification-method は、そのようなコードを `examples/local-vci-soclib/upstream` に置いている。読まない。
- 考えは、論文、公式の文書、issue での議論、コードを含まない人の書いたノートから取ってよい。その考えを使うノートは、出どころを示す。
- IEEE 1800 や IEEE 1800.2 の本文、図、コード例を写さない。条項の番号と自分の言葉で書く。
- 商用シミュレータ：このプロジェクトのために実行しない。その出力をコミットせず、投稿もしない。そのアダプターをこのリポジトリに書かない（計画の原則 2）。

#### コミット

- 1 つのコミットに目的は 1 つ。メッセージは英語で、1 行目は 72 文字以内。
- AI のツールを使ったコミットには、トレーラー `Assisted-by: <tool>:<model id>` を付ける。ツールのための `Co-Authored-By` は付けない。`Signed-off-by` も付けない。このプロジェクトは DCO を使わない。
- 人が中身をはっきり承認したコミットには `Approved-by: <name> <noreply address>` を、push の前に人が読んだコミットには同じ形で `Reviewed-by:` を付けてよい。どちらも推測で付けない。

#### push の前

- `main` は直接の push を受け、CI が push された各コミットを検査する。
- 最初に一度だけ準備する：`python3 -m venv .venv` の後に `.venv/bin/python -m pip install -e . -r requirements-dev.txt`。
- push の前に毎回 `.venv/bin/python tools/local_ci.py` を実行する。CI の検査を実行して要約を出す。通ったときだけ push する。

### AGENTS.md の本文

タイトルは「AGENTS.md：kirimasim-regress で作業する AI アシスタントのための規則」です。最初の行は英語版へリンクし、英語版が正であることを示します。続けて、このファイルは、AI アシスタントがすることを `CONTRIBUTING.md` に加えるものだと書きます。`CONTRIBUTING.md` はすべての人に適用され、このファイルはそれを繰り返しません。

#### 最初に読むもの

- `CONTRIBUTING.md`：規則。
- [docs/PLAN.md](../PLAN.ja.md)：「マイルストーン」「この計画に必要な承認」「提案で決めること」。
- 今の状態は、日付のあるノートではなく [README.md](../../README.ja.md) で見る。

#### 保守者

- 保守者には日本語で返事をする。
- 保守者が「おすすめで」と答えたら、自分が示した推奨のとおりに進め、その後に報告する。それは、その答えが応じた提案だけを承認する。
- 計画が保守者に任せている選択は、選択肢と推奨を添えて尋ねる。自分で決めない。
- 提案を書いたら止まる。同じ段階で実装しない。

#### git

- ファイルは名前を指定してステージする。
- `git add -A`、`git stash`、`git reset`、`git clean` は実行しない。push した履歴は書き換えない。
- push は、保守者が指示したときだけ、`tools/local_ci.py` が通った後に行い、その要約を報告する。
- 保守者の了解なしに、kirimasim や lsi-verification-method へ push せず、ほかのプロジェクトの issue やプルリクエストに投稿しない。

#### コミットの印

- 自分のツールの名前で `Assisted-by: <tool>:<model id>` を付ける。たとえば `Assisted-by: Claude Code:claude-opus-5-5` や `Assisted-by: Codex:GPT-6`。
- ツールが既定で付ける場合でも、`Co-Authored-By` は付けない。
- `Approved-by` は、保守者がその中身をはっきり承認したときだけ付ける。推測で付けない。

#### 報告

- 何を実行し、何が出たか、何を実行しなかったかを書く。
- 何が未確認か、どうすれば確かめられるかを書く。

### CLAUDE.md の本文

タイトルは「CLAUDE.md：kirimasim-regress で作業する Claude Code のための規則」です。最初の行は英語版へリンクし、英語版が正であることを示します。続けて：

Claude Code は、セッションの始めにこのファイルの英語版を読みます。規則は、AI アシスタントのための `AGENTS.md` と、すべての人のための `CONTRIBUTING.md` にあります。英語版の次の 2 行で、Claude Code はそれも読みます。

@AGENTS.md
@CONTRIBUTING.md

Claude Code の既定がこの規則と違うときは、規則に従います。コミットには `Assisted-by: Claude Code:<model id>` を付け、`Co-Authored-By` は付けません。Claude Code は、保守者が指示したときだけ push します。

## 完了条件

- 新しい仮想環境での `python -m pip install .` で、コマンド `kirimasim-regress` が使える。`kirimasim-regress --version` と `python -m kirimasim_regress --version` が、ツール、Python、openpyxl の版を出す。
- `tools/local_ci.py` が Mac で通り、CI が `ubuntu-24.04` と `macos-26` で Python 3.11 から 3.15 まで通る。スキップしたテストはない。
- `tools/check_docs.py` の各検査が、それを破る文書の組で失敗する。`tools/local_ci.py` は、lint ツールがないとき、テストをスキップしたとき、Python のファイルにライセンスの行がないときに失敗する。
- 規則の 3 つのファイルが、英語と日本語である。
- 保守者が、M0 の完了を承認する。

## 承認の後に計画で変わるもの

- マイルストーンの M0 の行がこのノートへリンクし、完了したら完了と示す。
- 「この計画に必要な承認」は、3（規則）と 4（lint ツールとビルドのバックエンド）を承認済みと記録する。
- 「提案で決めること」は、EUPL のコードについての決定を記録する。
- README の「貢献者の規則は M0 で加えます」という行が `CONTRIBUTING.md` へリンクし、その内容の表に `src/`、`tools/`、`.github/` が加わる。

## この提案に必要な承認

1. 配置と名前：配布物とコマンドの `kirimasim-regress`、モジュールの `kirimasim_regress`、`src` の配置、版 `0.1.0.dev0`。
2. ビルドのバックエンドとしての setuptools 84.2.1。
3. 実行時の `openpyxl>=3.1.5,<3.2`。
4. 開発だけに使う lint ツールとしての ruff 0.17.6 と、規則 E4、E7、E9、F。
5. GitHub の CI：`ubuntu-24.04` と `macos-26`、Python 3.11 から 3.15、コミットで固定したアクション、どのジョブも `tools/local_ci.py` を実行すること。
6. すべての Python のファイルのライセンスの行。
7. `CONTRIBUTING.md`、`AGENTS.md`、`CLAUDE.md` とその日本語版の本文。上の 2 つの選択、外からは issue だけ、EUPL のコードは読まない、を含む。

## 未確認のこと

- このリポジトリで、Claude Code が、`CLAUDE.md` が `@` で示すファイルを読むか。
- `actions/setup-python` v7.1.0 が `macos-26` で Python 3.15 を用意するか、ジョブにどれだけ時間がかかるか。CI の最初の実行で分かる。
- このノートを書いたマシンには Python 3.15 がなく、テストはそこで実行していない。

## M0 の中で確かめたこと

- setuptools 84.2.1 は、式 `Apache-2.0 WITH LLVM-exception` を受け付ける。wheel のメタデータには `License-Expression: Apache-2.0 WITH LLVM-exception` とファイル `LICENSE` がある。
- 今ある Python のファイルは、ruff 0.17.6 の規則 E4、E7、E9、F を通る。
- 今ある文書は、`tools/check_docs.py` のすべての検査を通る。8 組、26 の図、502 のリンク、70 の参照。見つかった問題は、このノートの中の参照の例だけで、それはインラインコードなので参照としては読まない。

## 確かめた出どころ

2026-12-01 に確かめたもの：PyPI での setuptools、flit-core、hatchling、ruff、pyflakes、flake8、openpyxl、et_xmlfile の版、ライセンス、依存。endoflife.date での Python のリリース。`actions/checkout`（v7.0.1、`3d3c42e5`）と `actions/setup-python`（v7.1.0、`6d4fd22b`）のリリース。どちらも MIT ライセンス。kirimasim の `6703a5b0`（`CLAUDE.md`、`AGENTS.md`、`CONTRIBUTING.md`、`docs/spec/AI_POLICY.md`、`tools/local_ci.py`、ワークフローのランナー）。GitHub でのこのリポジトリの設定（Actions と issue が有効）。`3f0db9f` の引き継ぎのノート。git 2.55.0。
