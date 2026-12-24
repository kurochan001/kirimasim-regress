# kirimasim-regress への貢献

[English](CONTRIBUTING.md) · 英語版が正本で、これはその日本語版です。食い違ったときは英語版に従います。

この規則は、2026-12-01 に [M0 の提案](docs/notes/m0-proposal.ja.md)とともに承認されました。AI アシスタントは、[AGENTS.md](AGENTS.ja.md) にも従います。

## 当面受け付けるもの

kirimasim-regress には、まだリリースがありません。設計計画は [docs/PLAN.ja.md](docs/PLAN.ja.md) で、マイルストーン M0 から M8 までを実装しています。当面は issue を受け付けます。不具合の報告、計画への質問、計画を変える提案です。プルリクエストは受け付けません。共同作業者は `main` に push します。

issue には、IEEE 1800 や IEEE 1800.2 の本文、図、コード例、他人が書いたコード、商用シミュレータの出力、勤め先の機密を貼らないでください。条項の番号を示し、自分の言葉で説明し、小さな例は自分で書いてください。

## 誰が決めるか

計画の「この計画に必要な承認」にあるものは、保守者が決めます。計画そのもの、ライセンス、この規則、新しい依存、ファイルの形式、kirimasim のアダプターの分類、コマンドの名前です。そのどれについても、作業は提案から始めます。

## 提案

- 各マイルストーンや、その各部分は、ノート `docs/notes/<name>-proposal.md` とその日本語版から始める。
- 提案は、選択肢、推奨するもの、未確認のこと、計画のどこを変えるかを示す。
- 実装は承認の後、別のコミットで行う。承認されたものを変えるときも、同じように提案する。

## 文書

- 文書はすべて英語で書き、日本語版を横に置く。`X.md` と `X.ja.md` で、同じコミットで変える。英語版が正である。図は `X.svg` と `X.ja.svg` にする。
- 文は短く平易にする。太字は使わない。
- 確かめていないことは「未確認」（not confirmed）と書き、確かめる方法を添える。版は調べた値を使う。報告では、何を実行し、何を実行しなかったかを書く。
- kirimasim や lsi-verification-handbook について書く前に、それを取得し、ファイルを読み直し、コミットを示す。
- 公開する文には、私的なパス、ホスト、マシン、GitHub のアカウント以外の形での人の名前、勤め先についての情報を書かない。

## コード

- Python 3.11 以降。標準ライブラリ、保守者が実行時のために承認した依存（openpyxl）、`requirements-dev.txt` にある開発のためのツールを使う。新しい依存は保守者を待つ。
- 各 Python のファイルは、ライセンスの 2 行（`# Copyright (c) 2026 The kirimasim-regress Authors` と `# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception`）で始める。
- コマンドは引数のリストとして起動し、シェルを通さない（計画の原則 7）。
- テストは `unittest` を使う。push の前の検査は、スキップしたテストを認めない。

## クリーンルーム

- GPL、LGPL、EUPL のソースコードは、どの版でも読まない。Icarus Verilog、Verilator、Surfer などである。それらのツールは実行し、文書を読む。lsi-verification-handbook は、そのようなコードを `examples/local-vci-soclib/upstream` に置いている。読まない。
- 考えは、論文、公式の文書、issue での議論、コードを含まない人の書いたノートから取ってよい。その考えを使うノートは、出どころを示す。
- IEEE 1800 や IEEE 1800.2 の本文、図、コード例を写さない。条項の番号と自分の言葉で書く。
- 商用シミュレータ：このプロジェクトのために実行しない。その出力をコミットせず、投稿もしない。そのアダプターをこのリポジトリに書かない（計画の原則 2）。

## コミット

- 1 つのコミットに目的は 1 つ。メッセージは英語で、1 行目は 72 文字以内。
- AI のツールを使ったコミットには、トレーラー `Assisted-by: <tool>:<model id>` を付ける。ツールのための `Co-Authored-By` は付けない。`Signed-off-by` も付けない。このプロジェクトは DCO を使わない。
- 人が中身をはっきり承認したコミットには `Approved-by: <name> <noreply address>` を、push の前に人が読んだコミットには同じ形で `Reviewed-by:` を付けてよい。どちらも推測で付けない。

## push の前

- `main` は直接の push を受け、CI が push された各コミットを検査する。
- 最初に一度だけ準備する：`python3 -m venv .venv` の後に `.venv/bin/python -m pip install -e . -r requirements-dev.txt`。
- push の前に毎回 `.venv/bin/python tools/local_ci.py` を実行する。CI の検査を実行して要約を出す。通ったときだけ push する。
