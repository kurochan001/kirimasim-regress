# Claude Code への指示書（2026-11-29）

[English](HANDOFF.md) · 英語版が正本で、これはその日本語版です。食い違ったときは英語版に従います。

2026-11-29 に、計画をレビューしたセッションが、作業を引き継ぐ Claude Code のセッションのために書きました。新しいセッションは、そのレビューの記憶を持っていません。必要なことは、この指示書と[計画](docs/PLAN.ja.md)にすべてあります。この指示書は公開されるので、非公開のパス、マシンの名前、人の名前は書いていません。

4 節の作業が終わったら、同じコミットで、この指示書の 2 節と 4 節を更新します。

## 1. ここでの作業の進め方

このリポジトリの規則は、まだ承認されていません（M0）。承認されるまでは、次の規則に従います。kirimasim の規則（kirimasim の `CLAUDE.md`、`AGENTS.md`、`docs/spec/AI_POLICY.md`）のうち、Python のツールに合うものです。

- 言語。保守者への返答は日本語にします。コミットと文書は英語で書き、どの文書にも日本語版を作ります（`X.md` と `X.ja.md`）。2 つは同じコミットで編集します。英語版が正本です。文書は短く平易な文で書き、太字は使いません。
- 「おすすめで」。保守者が「おすすめで」と答えたら、自分が示したおすすめで進め、その後に報告します。これが承認するのは、その答えの対象の提案だけです。ほかのものは承認していません。
- 誰が決めるか。計画の「この計画に必要な承認」にあるものは、すべて保守者が決めます。計画そのもの、ライセンス、規則、新しい依存のそれぞれ、ファイルの形式、kirimasim のアダプターの分類、コマンドの名前です。選択肢とおすすめを書いた提案を出し、承認の後に変更します。
- 作業の前に提案。各マイルストーン、またはその一部は、ノート `docs/notes/<名前>-proposal.md` とその日本語版から始めます。同じ段階では実装しません。そこで止まって待ちます。
- コミット。1 つのコミットには 1 つの目的だけを入れます。メッセージは英語で、1 行目は 72 文字までです。トレーラーは `Assisted-by: Claude Code:<モデルの ID>` です。`Co-Authored-By` と `Signed-off-by` は決して付けません。`Approved-by:` は、保守者がその内容を承認したコミットにだけ付けます。
- Git。ファイルは名前を指定してステージします。`git add -A`、`git stash`、`git reset`、`git clean` は決して実行しません。`main` には直接プッシュします。プッシュするのは、保守者がそう言ったときだけです。5 節の確認が通った後にプッシュし、その出力を報告します。
- 事実。確かめていないことには「未確認」（not confirmed）と書きます。版は、実際に調べたものを書きます。何を実行し、何を実行していないかを書きます。
- 商用シミュレータ。ここでは決して実行せず、その出力をコミットせず、このリポジトリにはそのアダプターを書きません（計画の原則 2）。
- クリーンルーム。GPL や LGPL のソースコードは読みません。Icarus Verilog、Verilator などです。それらのツールは実行し、文書を読みます。lsi-verification-method は、そのようなソースを `examples/local-vci-soclib/upstream` に持っています。それも読みません。
- 規格。IEEE 1800 と IEEE 1800.2 の文面は写しません。条項の番号と自分の言葉で書きます。

## 2. 2026-11-29 の状態

- 回帰ツール本体は提案段階です。受入用の計画を生成するスクリプトと、その単体テストは実装されています。
- 計画は提案で、承認されていません。2026-11-29 に、3 回の見直しと 2 回の訂正でレビューしました（コミット `22c78d9`、`17799cd`、`a15a08d`、`ccc6fb7`、`7ddff36`）。その後、追加の見直し（`722d52a`）と kirimasim での確認（`c402e1a`）をしました。計画の最後の節「レビューの記録」に、何を変えたか、どのコミットと照らして確かめたか、何が未確認かを書いています。
- 2026-11-29 に、保守者が Apache License 2.0 with LLVM Exceptions（`Apache-2.0 WITH LLVM-exception`）を採用しました。開発ルール、CI、Python パッケージは今後整備します。[ライセンス全文](LICENSE)
- 2026-11-29 に、保守者が openpyxl の採用を承認しました。M1d で Excel の計画を読み、M2 で Excel の報告書を書きます。必須の依存は et_xmlfile です。
- 2026-11-29 に、保守者が M1e と M2 の間に置くローカル GitLab CI（L1・L2）を承認しました。導入は M1e の受入後です。[承認済みの提案](docs/notes/local-gitlab-ci-proposal.ja.md)
- 2026-11-29 に、保守者が Linux でのクラスタ回帰に Slurm を採用しました。M5 の計画は M4 の後に始めます。[選定理由](docs/notes/m5-workload-manager-proposal.ja.md)
- kirimasim の P10 M1 は main に実装済みで、0.3.0 のリリース（`f0abaff`）にはありません。2026-11-29 の最新の main（`5e41c1d1`）で `--result=<file>` と `--fail-on-error` の動作を確認しました。2026-11-29 に、保守者は、このツールが kirimasim の最新の main を使うことを決めました。本線の外のマイルストーンの順序は、P10 M1、P8 M1、P8 M1b、P8 M3、その後に P9 と決まっています。機能カバレッジ（P5.5）と制約付きランダム化は P5 の予定です。ASSERTION_COVERAGE_SPEC のカバレッジの 2 つの節はまだ書かれておらず、RANDOMIZE_SPEC は見出しだけです。kirimasim には、デザインのコードカバレッジの計画がありません。
- lsi-verification-method（`2a9aa2f` を読みました）が、受入用の題材です。`make_plan.py` は、その 166 構成の計画を書きます。比較元の CI では、そのうち 165 構成が合格しました。計画には、その実行、シミュレータの版、所要時間、起動回数を書いています。[CI の実行記録](https://github.com/kurochan001/lsi-verification-method/actions/runs/46202819967)

## 3. 保守者の判断を待っているもの

どの項目にもおすすめを付けました。保守者が一言で答えられるようにするためです。

| 項目 | おすすめ | 理由 |
| --- | --- | --- |
| 今の計画 | M0 と M1 の土台として承認する。計画の中の案は、それぞれのマイルストーンまで案のまま | 後の提案はすべて、この計画を参照する |
| 貢献者と AI アシスタント向けの規則 | この指示書の 1 節を、`CLAUDE.md` と `AGENTS.md` の最初の文面にする | kirimasim ですでに使っている規則である |
| CI の lint のツール | M0 の提案で選ぶ | 開発のときだけの依存 |
| kirimasim のコードカバレッジ | 2026-11-29 に決定：kirimasim に提案する（作業 T0） | 計画の「このツールが kirimasim のコードカバレッジに求めるもの」を参照 |

計画の中の案で、M1 で確定するものと、計画が今選んでいる案：kirimasim のアダプターの分類（「判定」の表）。アダプターは、ビルドが外さない限り `--fail-on-error` を渡す。既知の失敗だけのとき、ツールの終了コードは 1。ブックの横の TOML の写しが古いとき、`run` は警告する。

## 4. 作業（この順に）

作業は 1 つずつ進めます。それぞれ、保守者が使う形の依頼文で書いています。止まるように書いてあるところで止まります。

### T0. kirimasim のコードカバレッジの計画（ここではなく、kirimasim のリポジトリで）

kirimasim 自身の規則に従います。プッシュの前の `tools/local_ci.py` もその 1 つです。

```text
Write the P12 plan: code coverage of the design; do not implement.
Read first: docs/notes/p10-regression-outputs-plan.md,
docs/spec/ASSERTION_COVERAGE_SPEC.md, docs/notes/p8-preparation.md (4a),
and "What this tool asks of a code coverage in kirimasim" in
https://github.com/kurochan001/kirimasim-regress/blob/main/docs/PLAN.md.
Create docs/notes/p12-code-coverage-plan.md (English, main) and .ja.md,
in the form of the P8 to P11 plans:
- one milestone per kind: lines and branches, then toggles, then
  expressions and FSMs; what each counts, and what IEEE 1800-2023 fixes
  about code coverage and what it leaves to the tool (give the clause
  number only after checking it);
- where the counters live (points defined on SIR, owned by the Context)
  and how tier 2 gives the same counts as tier 1;
- the cost: nothing when off (PerfCount unchanged); measured on Ibex per
  kind; toggles against signals that a fused island keeps without storage;
- the option that names the kinds, the point names (P8's hierarchy and
  the source position), and every point listed also with a count of 0;
- the same JSON file and merge rule as P10 M2, and what P10 M2 must
  leave open so that these kinds fit under the same schema number;
- no exclusions in the simulator;
- preparation items for P4, P5.5 and P10 M2, and its place after P5.5
  and P10 M2 without changing the approved order of side milestones;
- the P12 row of the README's phase table as "Proposed, not yet approved".
Change nothing under docs/spec/. Mark what was not checked as
"not confirmed". Stop and wait for a person's approval.
```

### T1. M0 の提案

```text
Write the M0 proposal; do not implement.
Read HANDOFF.md and docs/PLAN.md ("Where it runs", "Milestones",
"Approvals this plan needs") first.
Create docs/notes/m0-proposal.md (English, main) and .ja.md with:
- the project's adopted SPDX licence expression in the package layout;
- the full text of CLAUDE.md, AGENTS.md and CONTRIBUTING.md, with their
  Japanese versions, starting from section 1 of HANDOFF.md and from
  kirimasim's files, cut down to what fits a Python tool;
- the layout of the package (src/kirimasim_regress, pyproject.toml, the
  console command), with no dependency at run time;
- the CI: unittest on Linux and macOS for each supported Python version;
  the lint tool, as a development dependency to approve; a check of the
  documents (section 5 of HANDOFF.md) as a script; and one local script
  that runs all of it before a push;
- what is not confirmed.
Stop and wait for a person's approval.
```

### T2. M0

T1 の承認後、規則、パッケージの骨組み、CI、確認のスクリプトを、1 つのコミットに 1 つの目的で入れます。M1 は M0 の後に進めます。

### T3. M1（5 つの部分に分ける）

どの部分も、それぞれの提案（`docs/notes/m1a-proposal.md` など）、承認、テスト付きの実装の順に進めます。内容は、ここに挙げた計画の節にあります。提案では、計画が案のままにしている名前と形式を確定し、計画のどこを変えるかを書きます。

| 部分 | 内容 | 計画の節 | 完了の条件 |
| --- | --- | --- | --- |
| M1a | メモリ上の計画。標準ライブラリで TOML、JSON、CSV から読む。`plan validate`、`plan export --json`、種 | 「検証計画」「種」「計画の検査」 | TOML、JSON、CSV に当てはまる「計画の検査」のエラーと警告のすべてにテストがある。`make_plan.py` が書く計画が、検査を通る |
| M1b | 実行：`cpus` を持つジョブプール、順序、選択、`run --list`、ジョブを起動したすべてのプロセスとともに終了させること、時間の上限、中断。「回帰の出力」のファイル。ツールの終了コード | 「実行」「回帰の出力」 | `-j 1` と `-j N` で分類が同じになる。Linux と macOS で、小さなスクリプトを使ってタイムアウトと中断の両方を試す。停止シグナルを受けたランナーは子を別セッションで起動し、すぐ終了する。子は PID を記録して SIGINT を無視する。枠を再利用する前、または中断処理から戻る前に子が消えたことを確かめる。1 ジョブだけがタイムアウトした場合は、並行する別のジョブが動き続けることも確かめる。同じ種で再実行しても両方の試行のログと結果の行が残り、新しい出力先が渡る |
| M1c | 合格の規則、JUnit を使うランナースクリプト、Icarus Verilog、kirimasim のアダプター | 「ランナースクリプトのテスト」「判定」 | 判定表の各行をテストする。kirimasim の最新の main で、実際の結果ファイルと終了コードを照合する。0.3.0 のリリースのような P10 M1 のない kirimasim では、テストを起動せずにエラーになることを確かめる |
| M1d | openpyxl でブックを読み、対応づけを適用する。TOML への `plan export`、`plan check`、`plan dump` を実装する | 「Excel の配置」「Excel の計画を版管理する」 | 「計画の検査」のブックに固有のエラーにテストがある。`plan export` の TOML を `tomllib` で読み戻すと、ブックから読んだ計画と同じになる。同じ計画から、2 回とも同じバイト列ができる |
| M1e | 題材での受入。Icarus Verilog と、kirimasim の最新の main で行う | 「受入用の題材」 | そこに書いた結果になる。版、マシンのシステム、設定した上限、コマンドとともに、ノートに記録する。同じ版と時間の上限で、各ジョブの結果を比較元のランナーと照合する |

### L. ローカル GitLab CI

M1e の受入後、M2 の前に進めます。L1 では GitHub を正本とし、同じ SHA で M0 の検査を Linux・macOS の GitLab Runner と照合します。L2 では M1e の回帰を再実行し、JUnit 表示と失敗時の成果物を確認します。[完了条件](docs/PLAN.ja.md#マイルストーン)

### T4. M2 から M6

計画の順に進めます。どれも、それぞれの提案から始めます。M3a（ログに書く名前付きの目標）と M3c（Verilator のアダプターによるコードカバレッジ）は、kirimasim を待ちません。M3b が kirimasim の P5.5 と P10 M2 を待つのは、kirimasim の側だけです。

## 5. プッシュの前の確認

- `python3 -m unittest discover -s tests`
- `git diff --check`
- 日本語版のある文書について：2 つの版で、見出しの数とレベルが同じで、どの節でも、箇条書き、表の行、番号付きの項目の数が同じである。コードブロックは 2 つの版で同じである。TOML のブロックはすべて `tomllib` で読める。表のどの行も、列の数が見出しの行と同じである。`see "..."` と `「...」を参照` はすべて、実際にある見出しを指している。M0 でこのためのスクリプトを足すまでは、自分で書いた短いスクリプトで確かめます。そのスクリプトはコミットせず、そうしたことを報告に書きます。
- kirimasim や lsi-verification-method について書く前に：フェッチして、そのファイルを読み直し、コミットを書きます。kirimasim は、同じ日の 2 回の見直しの間に変わりました。

## 6. 未確認のこと

計画の「レビューの記録」から抜き出しました。手段があるときに 1 つずつ確かめ、計画が違っていれば直します。

- M1b で、停止の猶予時間中に別セッションで起動した子を、ランナーの終了後も追跡して終了させられることを Linux と macOS の両方で確かめます。
- Excel の動作：変更のないブックを保存した後のバイト列、2 種類の CSV の文字コード、`1-3` のような文字が日付に変わること、数式の保存された値、ロックファイルの名前。
- Verilator と Icarus Verilog がカバレッジとして何を計測するか。題材の例が Verilator 5.052 で使っている範囲のほかは、未確認です。
- kirimasim が SIGTERM で決まった終わり方をするかどうか。

## 7. レビューで分かった、間違えやすいこと

今回の確認では、下記のブック保存と差分変換の挙動を openpyxl 3.1.5 と Git 2.55.0 で一時ファイルを使って再現しました。UVM の要約の書式はコミット `78c0654` で確認しました。[UVM のレポートサーバー](https://github.com/accellera-official/uvm-core/blob/78c0654/src/base/uvm_report_server.svh#L996)

- 題材の `2a9aa2f` では、選ばれた 139 本のスクリプトはすべてファイルモードが `100644` です。比較元のランナーはリポジトリのルートから Python で起動します。APB のランナーは既存の出力先を拒むので、試行ごとに新しい出力先を渡します。
- 題材の `2a9aa2f` では、APB のランナーがツールの版の確認、コンパイル、シミュレーションの各コマンドに個別に `--timeout` を適用します。ジョブ全体の上限はスケジューラが適用します。[APB のランナー](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/examples/local-apb/run.py#L145-L179)
- その共通ランナーは、ツールを別のセッションで起動します。ランナーのプロセスグループを終了させても、それらは終わりません。
- そのリポジトリのランナーは、終了コードと JUnit のファイル以外のものも見て、ジョブを合格にします。それとの違いは、原因とともに一覧にします。
- UVM の要約には、`UVM_ERROR :    0` と `UVM_FATAL :    0` という行があります。`UVM_FATAL` だけのパターンは、これに一致します。
- openpyxl 3.1.5 は、`=` で始まる文字列を数式として保存し、テキストボックスを警告なしに落とし、画像は Pillow があるときだけ残します。
- 計画の内容が同じでも、ブックを保存し直したときにバイト列が変わることがあります。照合には計画の内容のダイジェストを使います。以前のレビューで確認したのは openpyxl 3.1.5 での動作で、Excel での保存時の動作は未確認です。
- git のテキスト変換が失敗すると、`git diff` は何も表示しません。また、git は変換に一時的なコピーを渡すので、ブックの横にあるものは見つかりません。
- カバレッジは、合格した実行の分だけを数えます。種類の違うカバレッジを、1 つの数に足し合わせることはしません。
