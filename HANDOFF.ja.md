# 次の AI アシスタントへの引き継ぎ

[English](HANDOFF.md) · [README](README.ja.md) · [設計計画](docs/PLAN.ja.md)

英語版が原文です。保守者が作業を Codex などの別の AI アシスタントに引き継ぐにあたり、2026-12-02 に Claude Code（claude-opus-5-5）がこのノートを書きました。作業がどこまで進んだか、次に何をするか、何に気をつけるかを示します。ルールは [AGENTS.ja.md](AGENTS.ja.md) と [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) にあり、このノートと違うところは、そちらが優先します。作業が進んだ後の今の状態は、このノートではなく README.md と docs/PLAN.md が示します。

## 最初に読むもの

- [AGENTS.ja.md](AGENTS.ja.md)：AI アシスタントのルール。Codex は最初にこれを読みます。[CLAUDE.ja.md](CLAUDE.ja.md) は Claude Code だけのものです。
- [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md)：全員のルール。クリーンルームのルールもここにあります。
- [docs/PLAN.ja.md](docs/PLAN.ja.md)：「マイルストーン」「提案で決めること」「この計画に必要な承認」「レビューの記録」の部分。最後のレビューの記録は、計画へのすべての変更の日付付きの記録です。
- [README.ja.md](README.ja.md)：今の状態と運用の例。
- [docs/notes/](docs/notes/)：決定ごとの提案と、受入の実行の記録。

## 作業の状態

| マイルストーン | 状態 | ノート |
| --- | --- | --- |
| M0 | 2026-12-01 に実装 | [m0-proposal.ja.md](docs/notes/m0-proposal.ja.md) |
| M1a から M1d | 2026-12-01 に実装。計画の読み込みと検査、回帰テストの実行、Icarus Verilog と kirimasim のアダプターによる判定、ブックの TOML の写し | [m1a](docs/notes/m1a-proposal.ja.md) · [m1b](docs/notes/m1b-proposal.ja.md) · [m1c](docs/notes/m1c-proposal.ja.md) · [m1d](docs/notes/m1d-proposal.ja.md) |
| M1e | 2026-12-01 に実行。題材でも kirimasim-tests でも、すべてのジョブが比較元と同じ判定。2026-12-01 に保守者が M1 を受け入れた | [m1e-acceptance.ja.md](docs/notes/m1e-acceptance.ja.md) · [m1e-kirimasim-tests.ja.md](docs/notes/m1e-kirimasim-tests.ja.md) |
| L1、L2：ローカル GitLab CI | 承認済み。M1e の後に着手し、M1e は受け入れられた。未着手 | [local-gitlab-ci-proposal.ja.md](docs/notes/local-gitlab-ci-proposal.ja.md) |
| M2 以降 | 未提案。M5 には、ワークロードマネージャーの選択についてのノートがある | [マイルストーン](docs/PLAN.ja.md#マイルストーン) |

- `main` は、このノートを加えるコミットにあります。その前の `ec623ba` は、ubuntu-24.04 と macos-26 の Python 3.11 から 3.15 で CI を通りました（run 46656038583、3 回目の実行）。
- 作業を持つ別のブランチはありません。このノートより前のコミットは、すべて GitHub の `main` にあります。

## コード

| パス | 内容 |
| --- | --- |
| `src/kirimasim_regress/cli.py` | コマンド。`plan validate`、`plan export`、`plan check`、`plan dump`、`run` |
| `src/kirimasim_regress/config.py` | 環境設定のファイルと、有効な設定 |
| `src/kirimasim_regress/plan/` | ブック、CSV、TOML、JSON からの計画の読み込み（`read.py`）、配置とマッピング（`layout.py`）、値（`values.py`）、問題（`check.py`）、計画全体の検査と正規形とダイジェスト（`model.py`）、TOML の写しとダンプとブックの書き出し（`export.py`） |
| `src/kirimasim_regress/run/` | 回帰テストの実行（`regression.py`）、ジョブが起動したすべてのプロセスの終了（`processes.py`）、書かれた合格の規則（`judge.py`）、Icarus Verilog と kirimasim のアダプター（`adapters.py`） |
| `tools/` | push 前のすべての検査の `local_ci.py`、文書の検査の `check_docs.py`、実際のシミュレータで小さな設計を動かす `check_simulators.py`、題材の kirimasim のためのコマンドを書く `kirimasim_shims.py` |
| `examples/` | lsi-verification-method と kirimasim-tests の `make_plan.py`。それぞれの説明付き |
| `tests/` | `unittest` の 90 のテスト |

## 準備と検査

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e . -r requirements-dev.txt
.venv/bin/python tools/local_ci.py
```

- `tools/local_ci.py` は、`git diff --check`、ライセンスの行、ruff、skip のない `unittest`、`tools/check_docs.py` を実行し、「result: pass」か「result: fail」で終わります。
- コミットと push は、これが通ったときだけにします。CI は、ubuntu-24.04 と macos-26 の Python 3.11 から 3.15 で同じスクリプトを実行します。
- 実行時の依存は openpyxl だけで、ruff は開発のツールです。新しい依存は保守者を待ちます。

## 次にすること

どの段階にも保守者が要ります。計画が決めていない段階は、提案から始めます。

1. 段階 L、ローカル GitLab CI。承認済みで、着手できます。保守者のマシンが要ります。GitLab EE Free を置く Linux のホストと、Linux と macOS の Runner です。準備を始める前に保守者に聞いてください。L2 では、Linux での最初の受入の実行もできます。
2. M2、Excel の報告書。提案から始めます。M1e で、そのための材料が 2 つ見つかりました。22,773 のテストの計画で、出力が 119 MB、summary.md が 3.8 MB になったので、報告書はまとめる必要があること。終了コードによる不合格の最初のエラーはランナーの最後の行で、計画は別の行を指定できないことです。
3. docs/PLAN.md の M1e の未決の点。題材の計画は `args` でシードを渡すので、ツールはその実行をシードなしと見ます。
4. 他を待つもの。kirimasim-uvm-tests は、kirimasim の結果を公開するまで。UVM での追加の確認は、Verilator 5.052 が要ります。kirimasim のいちばん新しい main での照合は、題材の実行がそこでできてから。

## 未確認のこと

- Excel で保存したブック。テストは openpyxl が書いたブックを使っています。保守者には、Excel で保存したブックをお願いしてあります。
- Linux での受入の実行。題材と kirimasim-tests の実行は、すべて macOS 27.2.1（arm64）でした。Linux の CI は、ツールのテストだけを実行します。
- いちばん新しい main の kirimasim。実行には `4f29ce63` と `5ae30099` を使いました。
- docs/notes の各ノートが、それぞれの未確認のことを挙げています。

## 作業の進め方

- 提案、保守者の承認、実装の順で、別々のコミットにします。提案のノートは、選択肢、推奨、未確認のことを示します。承認は、そのノートと計画のレビューの記録に書きます。
- 保守者の「おすすめで」は、それが答えるメッセージで示した推奨を承認し、それ以外は承認しません。推奨を示していなければ、まず推奨を書いて聞きます。
- 保守者は GitHub の `kurochan001` です。保守者が内容を明示的に承認したコミットには `Approved-by: kurochan001 <65645303+kurochan001@users.noreply.github.com>` を付けます。推測では付けません。
- すべてのコミットに `Assisted-by: <tool>:<model id>` を付けます。Codex なら `Assisted-by: Codex:<model id>` です。`Co-Authored-By` は付けません。
- コミットは `tools/local_ci.py` が通った後だけにし、ファイルは名前で指定してステージしました。
- 保守者への返事は日本語です。コミットと文書は英語で書き、各文書の日本語版を同じコミットに入れます。

## 実際にあった落とし穴

- `tools/check_docs.py` は、文書の 2 つの版で、節ごとに見出し、箇条書き、番号付きの項目、表の行が同じ数であることと、コードブロックが同じであることを求めます。英語の「see」の後の引用は、見出しを指す必要があります。
- 1 つのコミット `4de6c0b` は検査が失敗したまま作られ、`b41f658` で直しました。それ以降、コミットのコマンドは `tools/local_ci.py` が通ったときだけ実行しています。
- ローカルのコミットが待っている間に、別のセッションが `main` に push しました（`c639d0a`）。push の前に fetch し、マージしてください。push を強制したり、push 済みの履歴を書き換えたりはしません。
- GitHub の macOS arm64 のランナー。kirimasim の CI がアカウントの macOS のランナーを使っている間、ジョブが「The job was not acquired by Runner of type hosted even after multiple attempts」という注記とともに、ステップを 1 つも実行せずに取り消されました。それらのランナーが空いたときに、取り消されたジョブを再実行します：`gh run rerun <run> --failed`。
- プロファイルのためにビルドした kirimasim は、作業ディレクトリに `default.profraw` を書きます。ツールは、シミュレータの確認を一時ディレクトリで実行します（`747aed7`）。
- テスト名は、大文字と小文字を区別せずに計画の中で一意で、100 文字までです。kirimasim-tests は 7 つのファイル名が重なるので、その計画は、ディレクトリとファイルでテストを名付けます。
- macOS では、ツールは `ps -x -E -ww` でジョブのプロセスを探します。`-x` がないと、端末のないプロセスを見落とします。
- 必要なものをリポジトリの外に置かないでください。あるセッションの一時ディレクトリが消え、kirimasim のビルドと実行の生の出力が失われました。docs/notes の記録は残っています。

## 他のリポジトリ

| リポジトリ | 役割 | 使ったコミット |
| --- | --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | シミュレータ | 題材は `4f29ce63`、kirimasim-tests は `5ae30099` |
| [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) | 受入用の題材 | `2a9aa2f` |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | kirimasim の IEEE 1800 のスイート。夜間の結果は `results` ブランチ | `974102c` |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | kirimasim の UVM のスイート | 未実行 |
| Icarus Verilog | M1 のもう 1 つのシミュレータ | `ca6b8d376`、14.0 (devel) |

- kirimasim や題材について書く前に、それを取得し、ファイルを読み直し、コミットを示してください。
- GPL、LGPL、EUPL のソースコードは読みません。Icarus Verilog、Verilator、Surfer などと、題材の `examples/local-vci-soclib/upstream` です。それらのツールは実行し、文書を読んでください。
- 保守者の了承なしに、他のリポジトリに push したり、その issue や pull request に投稿したりしません。
