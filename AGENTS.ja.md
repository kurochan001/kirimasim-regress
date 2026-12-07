# AGENTS.md：kirimasim-regress で作業する AI アシスタントのための規則

[English](AGENTS.md) · 英語版が正本で、これはその日本語版です。食い違ったときは英語版に従います。

このファイルは、AI アシスタントがすることを [CONTRIBUTING.md](CONTRIBUTING.ja.md) に加えるものです。`CONTRIBUTING.md` はすべての人に適用され、このファイルはそれを繰り返しません。どちらも 2026-12-01 に [M0 の提案](docs/notes/m0-proposal.ja.md)とともに承認されました。

## 最初に読むもの

- [CONTRIBUTING.md](CONTRIBUTING.ja.md)：規則。
- [docs/PLAN.md](docs/PLAN.ja.md)：「マイルストーン」「この計画に必要な承認」「提案で決めること」。
- 今の状態は、日付のあるノートではなく [README.md](README.ja.md) で見る。

## 保守者

- 保守者には日本語で返事をする。
- 保守者が「おすすめで」と答えたら、自分が示した推奨のとおりに進め、その後に報告する。それは、その答えが応じた提案だけを承認する。
- 計画が保守者に任せている選択は、選択肢と推奨を添えて尋ねる。自分で決めない。
- 提案を書いたら止まる。同じ段階で実装しない。

## git

- ファイルは名前を指定してステージする。
- `git add -A`、`git stash`、`git reset`、`git clean` は実行しない。push した履歴は書き換えない。
- push は、保守者が指示したときだけ、`tools/local_ci.py` が通った後に行い、その要約を報告する。
- 保守者の了解なしに、kirimasim や lsi-verification-handbook へ push せず、ほかのプロジェクトの issue やプルリクエストに投稿しない。

## コミットの印

- 自分のツールの名前で `Assisted-by: <tool>:<model id>` を付ける。たとえば `Assisted-by: Claude Code:claude-opus-5-5` や `Assisted-by: Codex:GPT-6`。
- ツールが既定で付ける場合でも、`Co-Authored-By` は付けない。
- `Approved-by` は、保守者がその中身をはっきり承認したときだけ付ける。推測で付けない。

## 報告

- 何を実行し、何が出たか、何を実行しなかったかを書く。
- 何が未確認か、どうすれば確かめられるかを書く。
