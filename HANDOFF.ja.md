# 次の AI アシスタントへの引き継ぎ

[English](HANDOFF.md) · [README](README.ja.md) · [設計計画](docs/PLAN.ja.md)

英語版が原文です。2026-12-02 に Claude Code（claude-opus-5-5）がこのノートを書き、ログ、Verilator の機能・RTL カバレッジの検査を経て、2026-12-04 に Codex が更新しました。2026-12-04 に `1301ea1` で、Claude Code（claude-opus-5-5）が Codex から作業を引き継ぎ、同じ日に、再び Codex か opencode に引き継ぎました。2026-12-24 に、レビューの後で、Claude Code（claude-opus-5-6）が状態、次にすること、未確認のことを更新しました。[AGENTS.ja.md](AGENTS.ja.md) と [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) に従ってください。作業が進んだ後の状態は README と設計計画で確認できます。

## 最初に読むもの

- [AGENTS.ja.md](AGENTS.ja.md)：AI アシスタントのルール。Codex と opencode は最初にこれを読みます。[CLAUDE.ja.md](CLAUDE.ja.md) は Claude Code だけのものです。
- [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md)：全員のルール。クリーンルームのルールもここにあります。
- [docs/PLAN.ja.md](docs/PLAN.ja.md)：「マイルストーン」「提案で決めること」「この計画に必要な承認」「レビューの記録」の部分。最後のレビューの記録は、計画へのすべての変更の日付付きの記録です。
- [README.ja.md](README.ja.md)：今の状態と運用の例。
- [2026-12-07 のハンドオフ](docs/notes/claude-code-handoff-2026-12-07.ja.md)：題材の新しい名前 lsi-verification-handbook と、kirimasim シリーズのレビューがここに残したこと。
- [2026-12-14 のハンドオフ](docs/notes/claude-code-handoff-2026-12-14.ja.md)：M8 の後の等価性検証と、kirimasim のカバレッジを読むアダプター（提案済み）についての次の作業。
- [2026-12-24 のレビュー](docs/notes/review-2026-12-24.ja.md)：指摘 F1〜F14 と推奨する順序。kirimasim-uvm-template、kirimasim-vscode と組み合わせた使い方は[ガイド](docs/UVM_TEMPLATE.ja.md)。
- [docs/notes/](docs/notes/)：決定ごとの提案と、受入の実行の記録。

## 作業の状態

| マイルストーン | 状態 | ノート |
| --- | --- | --- |
| M0 | 2026-12-01 に実装。正式な完了承認は未記録 | [m0-proposal.ja.md](docs/notes/m0-proposal.ja.md) |
| M1a から M1d | 2026-12-01 に実装。計画の読み込みと検査、回帰テストの実行、Icarus Verilog と kirimasim のアダプターによる判定、ブックの TOML の写し | [m1a](docs/notes/m1a-proposal.ja.md) · [m1b](docs/notes/m1b-proposal.ja.md) · [m1c](docs/notes/m1c-proposal.ja.md) · [m1d](docs/notes/m1d-proposal.ja.md) |
| M1e | 2026-12-01 に実行。題材でも kirimasim-tests でも、すべてのジョブが比較元と同じ判定。2026-12-01 に保守者が M1 を受け入れた | [m1e-acceptance.ja.md](docs/notes/m1e-acceptance.ja.md) · [m1e-kirimasim-tests.ja.md](docs/notes/m1e-kirimasim-tests.ja.md) |
| L1・L2 | 2026-12-02 に終了条件を満たしました。GitHub と GitLab の検査結果は一致しました。Linux の回帰は比較元と一致し、GitLab に JUnit と結果ディレクトリ全体を保存しました | [ローカル CI の提案](docs/notes/local-gitlab-ci-proposal.ja.md) · [レビューの記録](docs/PLAN.ja.md#レビューの記録) |
| M2 | Excel 報告書を実装済み。GitLab CI で、合格・不合格の回帰の報告書を一時共有フォルダに公開した | [M2 の提案](docs/notes/m2-proposal.ja.md) · [レビューの記録](docs/PLAN.ja.md#レビューの記録) |
| M3 | `run --coverage` が名前付きログ目標、Verilator 5.052・5.054 と kirimasim の機能カバレッジ、Verilator 5.052 と kirimasim の RTL コードカバレッジを集計する。`report` が各種類を Excel に出力する。計画が kirimasim に直接渡すビルドには、ランナーが要らない | [kirimasim の提案](docs/notes/kirimasim-coverage-proposal.ja.md) · [M3a の提案](docs/notes/m3a-proposal.ja.md) · [M3b の Verilator 対応の提案](docs/notes/m3b-verilator-proposal.ja.md) · [M3c の提案](docs/notes/m3c-proposal.ja.md) |
| M4 | 保存済み回帰の比較、実験の証跡、不合格シードの再実行、予算内でのシード探索、短い回帰の候補表示を実装済み | [比較](docs/notes/m4-diff-proposal.ja.md) · [再実行](docs/notes/m4-rerun-proposal.ja.md) · [実験の識別情報](docs/notes/m4-identity-proposal.ja.md) · [探索](docs/notes/m4-exploration-proposal.ja.md) · [候補](docs/notes/m4-seeds-proposal.ja.md) |
| M5 | Ubuntu 24.04 arm64 と Slurm 23.11.4 で `run --backend slurm` を検証済み。NFS を共有する 2 ノードで判定の一致、ワーカーの障害と復旧を確認した | [M5a の CLI](docs/notes/m5a-slurm-proposal.ja.md) · [M5b の受け入れ](docs/notes/m5b-slurm-backend-proposal.ja.md#受け入れの記録) |
| M6a | `triage` と Excel が保存済みの失敗を症状ごとにまとめ、代表試行を示す | [失敗の分類](docs/notes/m6a-failure-signatures-proposal.ja.md) |
| M6b | `wave-diff` が保存済み VCD のデジタル信号値で最初に観測した差の時刻を示す | [VCD 比較](docs/notes/m6b-wave-diff-proposal.ja.md) |
| M6c | `view` で Icarus の診断 VCD を Surfer 0.7.0 で開き、失敗の時刻を表示した | [Surfer の受け入れ](docs/notes/m6c-surfer-view-proposal.ja.md#受け入れの記録) |
| M6d | `bisect` がビルドエラーを飛ばし、保存済みの Icarus のテストとシードで最初に失敗するコミットを特定した | [二分探索の受け入れ](docs/notes/m6d-bisect-proposal.ja.md#受け入れの記録) |
| M6e | `wave-diff --view` で Icarus の二つの VCD を別々の Surfer 0.7.0 で開き、同じ 5 ns に合わせた | [2 波形表示の受け入れ](docs/notes/m6e-paired-surfer-proposal.ja.md#受け入れの記録) |
| M6f | `wave-diff` で Icarus、Verilator、kirimasim が出力した FST を比較し、Icarus と kirimasim の元のファイルを Surfer で開いた | [FST の受け入れ](docs/notes/m6f-fst-comparison-proposal.ja.md#受け入れの記録) |
| UVM のトリアージ | シミュレータの最初のエラーを保存する。`triage`、`view`、`bisect` が、それとランナーの終了コードを使う。Surfer は再現例 3 件の時刻に応答 | [提案と記録](docs/notes/uvm-triage-proposal.ja.md) |
| M7 | ランナーの測定値、単位、十進数の限界を Excel に記録した。ngspice の回帰で合格、不合格、証跡のエラーを確認した | [測定値の受け入れ](docs/notes/m7-measurements-proposal.ja.md#受け入れの記録) |
| M8 | ランナーが記録したフォーマルのチェックを規則で判定する。題材のフォーマルの 27 ジョブが合格し、384 のチェックがランナーの要約と一致した | [フォーマルの受入](docs/notes/m8-formal-proposal.ja.md#受入の記録) |

- 2026-12-24 の `main` は `ee3f6af` でした。GitHub の 10 ジョブのうち 9 つが 2026-12-18 に合格しました。macos-26 と Python 3.13 のジョブは、ランナーが割り当てられずに取り消され、どの手順も実行されていません。`1ecc11f` では 10 ジョブすべてが合格しています。[ee3f6af の GitHub CI](https://github.com/kurochan001/kirimasim-regress/actions/runs/50293462669)
- 2026-12-24 のレビューでは、kirimasim-uvm-template `1c39c8a` の回帰を kirimasim 0.7.1 で実行しました。判定とプロセスの終了は正しく働きました。弱かったのは UVM の失敗のトリアージで（F1〜F3）、同じ日に直しました。kirimasim-uvm-template に Issue 1〜6、kirimasim-vscode に Issue 3〜7 を出しました。[レビュー](docs/notes/review-2026-12-24.ja.md)
- GitLab の `main` は、2026-12-04 の fetch の時点で `1301ea1` でした。その後のコミットを push したかは、このセッションでは確かめていません。
- `051599f` で README の冒頭に英語と日本語の進捗図を追加しました。`99cc301` で両方の図に M3a の実装を反映しました。[開発の進捗](README.ja.md#開発の進捗)
- M3a の承認は `1968644`、実装は `99cc301` です。GitLab ジョブ 76 のログを照合し、内部構成 318 件中 317 件が一致しました。`local-irq-cdc` の差は診断ケースの目標 1 件です。`local-video-async` には照合できる名前付きのログ目標がありませんでした。[レビューの記録](docs/PLAN.ja.md#レビューの記録)
- M3b の Verilator 対応は `8b51e22` で回帰コマンドにつなぎました。M3c の照合では、2 つのビルドの 159・239 ポイントが保存済みカウンターと一致しました。統合した検査ではレビュー済みの除外 4 件を適用し、12 目標すべての到達と報告書の再生成を確かめました。[レビューの記録](docs/PLAN.ja.md#レビューの記録)
- L2 のジョブは `94e6c7c`、キャンセル修正は `2ae6769` です。GitLab の保護された検証ブランチには、L1 の失敗と修正を証跡として残しています。
- UVM の追加確認は Verilator 5.052 の直列・並列のどちらも、8 件すべてで題材のランナーと一致しました。[UVM の受け入れ](docs/notes/m1e-uvm-acceptance.ja.md)
- kirimasim の UVM 短縮セットは `d9d77154` と `90d23767` の両方で、ソースから実行した各 124 試行が比較元と一致しました。[kirimasim の UVM の受け入れ](docs/notes/m1e-uvm-acceptance.ja.md#kirimasim-の短縮セット)
- kirimasim UVM のソースからの照合は、別に確認したファクトリーの再実行 4 件を含め、全 1,000 件で公開結果の判定と入力ハッシュに一致しました。[UVM の照合結果](docs/notes/m1e-uvm-acceptance.ja.md#ソースからの-1000-件の照合)
- kirimasim `90d23767` で題材の 166 判定が一致し、`--record-seed` で記録したシード 17 で失敗を再現できました。[シードの受け入れ](docs/notes/m1e-corpus-seed-proposal.ja.md#受け入れの記録)
- 0.4.1 開発版 `10d5be86` も題材の全 166 件と一致し、直接アダプターの分類の検査を通りました。[0.4.1 開発版での確認](docs/notes/m1e-corpus-seed-proposal.ja.md#kirimasim-041-開発版での確認)
- Linux で kirimasim `5ae30099` の kirimasim-tests を実行し、22,773 件すべてが夜間の判定と一致しました。JUnit と Excel の両方に全件を記録しました。[Linux での受け入れ](docs/notes/m1e-kirimasim-tests.ja.md#linux-での受け入れ)
- Linux で kirimasim `90d23767` の kirimasim-tests 全 22,797 件を実行し、公開結果の合格を全件維持し、合格が 137 件増えました。[Linux での追加確認](docs/notes/m1e-kirimasim-tests.ja.md#kirimasim-040-の-linux-での追加確認)
- Mac の `f4010fe9` でも 22,797 件を実行しました。Linux の結果から第 18 章の 16 件が不合格から合格に変わり、ほかの判定は一致しました。[macOS での全件実行](docs/notes/m1e-kirimasim-tests.ja.md#f4010fe9-の-macos-での全件実行)
- ランナーが計画外の終了コードを返した場合、計画の `first_error_pattern` でログから症状の行を選べます。[ランナーのエラーの受け入れ](docs/notes/m1e-runner-error-proposal.ja.md#受け入れの記録)

## コード

| パス | 内容 |
| --- | --- |
| `src/kirimasim_regress/cli.py` | コマンド。`plan`（`validate`、`export`、`check`、`dump`）、`run`、`report`、`diff`、`seeds`、`triage`、`wave-diff`、`view`、`bisect` |
| `src/kirimasim_regress/config.py` | 環境設定のファイルと、有効な設定 |
| `src/kirimasim_regress/plan/` | ブック、CSV、TOML、JSON からの計画の読み込み（`read.py`）、配置とマッピング（`layout.py`）、値（`values.py`）、問題（`check.py`）、計画全体の検査と正規形とダイジェスト（`model.py`）、TOML の写しとダンプとブックの書き出し（`export.py`） |
| `src/kirimasim_regress/run/` | 回帰テストの実行（`regression.py`）、ジョブが起動したすべてのプロセスの終了（`processes.py`）、書かれた合格の規則（`judge.py`）、Icarus Verilog と kirimasim のアダプター（`adapters.py`） |
| `src/kirimasim_regress/report*.py` | 報告書のデータと集計、ブックの生成、共有フォルダへの公開。隣の `place_names.py` が、絶対パスを名前にする |
| `tools/` | `local_ci.py` は push 前の検査を、`check_docs.py` は文書の検査を行います。`check_simulators.py` は小さな設計を実行し、`kirimasim_shims.py` は題材用のシミュレータコマンドを用意します。`l2_acceptance.py` は題材の回帰を実行して判定を照合し、Runner 終了時の処理を行います |
| `.gitlab-ci.yml` | Linux と macOS の L1 検査、L2 の JUnit とタイムアウトの検査、Linux で 1 パイプラインにつき 1 回の L2 回帰 |
| `examples/` | 計画の生成スクリプトと手引き、kirimasim でカバレッジの目標に届く FIFO、Excel 報告書のテンプレートおよび対応づけの見本 |
| `tests/` | `unittest` のテスト 224 件 |

## 準備と検査

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e . -r requirements-dev.txt
.venv/bin/python tools/local_ci.py
```

- `tools/local_ci.py` は、`git diff --check`、ライセンスの行、ruff、skip のない `unittest`、`tools/check_docs.py` を実行し、「result: pass」か「result: fail」で終わります。
- コミットはこの検査が通ったときに行い、push の前に保守者の指示を受けます。CI は ubuntu-24.04 と macos-26 の Python 3.12〜3.15 で同じスクリプトを実行します。`93d6053` では Mac と Ubuntu 24.04 arm64 の VM で、各 OS の Python 5 版で直接実行しました。全構成でテスト 154 件、スキップ 0 件、文書 43 組、図 28 点が通りました。`1301ea1` では Mac の Python 3.14.7 で、テスト 156 件、スキップ 0 件、文書 44 組、図 28 点が通りました。
- 実行時の依存は openpyxl だけで、ruff は開発のツールです。新しい依存は保守者を待ちます。

## ローカル GitLab CI

- Ubuntu 24.04 arm64 の VM で GitLab EE 19.6.2 が動き、Linux と macOS で GitLab Runner 19.6.1 が動きます。VM は `limactl list`、プロジェクトの接続先は運用者のクローンで `git remote get-url gitlab` を実行して確認できます。了承後、GitHub、GitLab の順に同じコミットを push し、SHA を照合します。
- `051599f` の GitLab への push には、承認済みの `write_repository` スコープのプロジェクトアクセストークンを使いました。両方の `main` の SHA が一致したあと、意図どおり失効させました。次回の push にはその時点で有効な認証情報を使います。
- L1 は `60f56f3` で GitHub と GitLab の全 10 構成が一致しました。GitLab のパイプライン 1 がこれを記録し、パイプライン 3 と 4 が意図したライセンス検査の失敗と修正後の成功を記録しています。 [L1 の GitHub CI](https://github.com/kurochan001/kirimasim-regress/actions/runs/46884801987)
- L2 のパイプライン 6〜9 は `-j 1` と `-j 4` で 166 構成を検査し、すべて固定版の比較元と一致しました。Icarus Verilog は 166 件合格です。`4f29ce63` の kirimasim は 165 件合格で、`local-cordic` の不合格について終了コード 1、最初のエラー、ログを保存しました。パイプライン 5 は M1b の 3 試行を表示し、タイムアウト時の後片付けも通りました。パイプライン 12 と 13 は `2ae6769` でキャンセルと通常の Icarus 実行を確認しました。
- M2 のパイプライン 16 と 17 は `b857738` で両方の Excel 報告書を確認しました。一時共有フォルダに公開した報告書は GitLab の成果物内のブックと一致し、古い報告書を再公開しても `latest.xlsx` は後の実行を指し続けました。ジョブ ID と結果は `a603c6e` のレビュー記録にあります。[レビューの記録](docs/PLAN.ja.md#レビューの記録)
- GitLab の L2 成果物は 30 日保持します。1 成果物のアップロード上限は 2 GiB、受入記録の保管上限は 10 GiB です。約 623 MiB をコミット SHA とパイプライン ID で保管しました。パイプライン 6 の ZIP は再取得して保存済み ZIP と一致しました。日曜 03:00（ローカル時刻）に GitLab のデータと設定を VM の外へバックアップします。初回のバックアップは読み取りを確認しました。 [L2 の実行方法](docs/notes/local-gitlab-ci-proposal.ja.md#l2-の実行)
- 2026-12-04 のバックアップを分離した GitLab EE 19.6.2 の VM に復元しました。成果物 308 件の整合性検査が通り、ジョブ 39 の ZIP は別途保管していたものと一致しました。[バックアップ復元のリハーサル](docs/notes/local-gitlab-ci-proposal.ja.md#バックアップ復元のリハーサル)

## 次にすること

どの段階にも保守者が要ります。計画が決めていない段階は、提案から始めます。

[共用テスト](docs/notes/shared-tests-proposal.ja.md#例)と [CI の分割と統合](docs/notes/regression-shards-proposal.ja.md#実行結果を結合する)が main に入りました。共有フォルダを使わず、macOS と Ubuntu ゲストで [ZIP の双方向転送](docs/notes/regression-shards-proposal.ja.md#macos-と-ubuntu-の間で転送する)を確認しました。次は別の実行機でキューの例を実行し、CI の成果物として両 ZIP を取り出して照合します。[UNR に結び付ける根拠](docs/notes/unr-audit-proposal.ja.md#照合の手順)をチームで使う際は、証明の入力とレビュー対象の解析の選択も確かめます。

次の変更を選ぶ前に[ファミリーのレビュー](docs/notes/family-review-2026-12-31.ja.md)を読みます。保守者は A を選びました。Issue 6 の[起動検査](docs/notes/m1b-proposal.ja.md#ローカルの起動検査)には、1 枠を 2 件のジョブで使う場合も含めました。

1. Surfer での [UVM の時刻検査](docs/notes/uvm-triage-proposal.ja.md#macos-での実ビューアーの確認)で 8435 ns、595 ns、10 ns の WCP 応答を確認しました。元の 3 ファイルがあれば画面上で位置を照合します。アダプターの例には計画のビルドで出力した VCD を使いました。
2. [テンプレートの検査](docs/notes/kirimasim-coverage-proposal.ja.md#テンプレートが書いたケース一覧を-macos-で確認)で機能試験の全 323 ケースを読みました。フォーマル検査の環境が整えば nightly の全選択でも確認します。[今回のテンプレート](https://github.com/kurochan001/kirimasim-uvm-template/blob/e7a39e116419bd72f56842a022d79b0103d083a4/docs/manual/REFERENCE.md#L451)に default ビンを分母から外す規則があります。並行アサーションのあるスコープの行の目標 100% はこれまでどおり保留します。
3. [レビュー](docs/notes/review-2026-12-24.ja.md)の F10 は[初回リリース](docs/notes/release-0.1.0-proposal.ja.md)です。再現には `v0.1.0` を指定します。F8 は一覧と起動前に警告を出します（[検査](docs/notes/wave-rerun-proposal.ja.md#受入の記録)）。F7 は `triage --parts` で実装しました（[検査記録](docs/notes/uvm-parts-proposal.ja.md#受入の記録)）。F14 は[ランナーの例](examples/runner-script/README.ja.md)で確認しました（[選択](docs/notes/runner-boundary-proposal.ja.md)）。F6 は済みです（[記録](docs/notes/report-paths-proposal.ja.md#受入の記録)）。
4. 実運用の共有先を使えるようになったら、Linux Runner の `KIRIMASIM_REGRESS_REPORT_SHARE` を指定し、同じ 2 つの M2 ジョブを実行します。成果物内の報告書と公開版を比較し、古い実行を再試行しても最新版のブックが保持されることを確認します。[報告書](docs/PLAN.ja.md#報告書)
5. いちばん新しいコミットの CI を確かめ、ランナーなしで取り消された macOS のジョブは再実行します。GitHub にあるものを、保守者が用意する認証で GitLab に push します。たとえば、`write_repository` のプロジェクトアクセストークンを使い、push の後に失効させます。2 つの SHA を照合し、そのコミットの GitLab のパイプラインを確かめます。

## 未確認のこと

- チームのブック。M2 の検証では、Mac 版 Excel で保存したテスト用のブックが修復なしで開き、画像・図形・グラフが残りました。チームで使う代表的なブックでも確認します。[レビューの記録](docs/PLAN.ja.md#レビューの記録)
- kirimasim `90d23767` での kirimasim-uvm-tests 全件。受け入れには短縮セットと、公開結果がある 1,000 件の照合を記録しました。[kirimasim の UVM の受け入れ](docs/notes/m1e-uvm-acceptance.ja.md#kirimasim-の短縮セット)
- kirimasim-uvm-template の回帰を、Surfer のウィンドウで `view` と `wave-diff` を使って開くこと。[ガイド](docs/UVM_TEMPLATE.ja.md)の手順を UVM 2020.3.2 と macOS で行うこと。試した範囲はガイドにあります。
- docs/notes の各ノートが、それぞれの未確認のことを挙げています。

## 作業の進め方

- 提案、保守者の承認、実装の順で、別々のコミットにします。提案のノートは、選択肢、推奨、未確認のことを示します。承認は、そのノートと計画のレビューの記録に書きます。
- 保守者の「おすすめで」は、それが答えるメッセージで示した推奨を承認し、それ以外は承認しません。推奨を示していなければ、まず推奨を書いて聞きます。
- 保守者は GitHub の `kurochan001` です。保守者が内容を明示的に承認したコミットには `Approved-by: kurochan001 <65645303+kurochan001@users.noreply.github.com>` を付けます。推測では付けません。
- すべてのコミットに `Assisted-by: <tool>:<model id>` を付けます。Codex なら `Assisted-by: Codex:<model id>`、opencode なら `Assisted-by: opencode:<model id>` です。`Co-Authored-By` は付けません。
- コミットは `tools/local_ci.py` が通った後だけにし、ファイルは名前で指定してステージしました。
- 保守者への返事は日本語です。コミットと文書は英語で書き、各文書の日本語版を同じコミットに入れます。

## 実際にあった落とし穴

- `tools/check_docs.py` は、文書の 2 つの版で、節ごとに見出し、箇条書き、番号付きの項目、表の行が同じ数であることと、コードブロックが同じであることを求めます。英語の「see」の後の引用は、見出しを指す必要があります。
- 1 つのコミット `4de6c0b` は検査が失敗したまま作られ、`b41f658` で直しました。それ以降、コミットのコマンドは `tools/local_ci.py` が通ったときだけ実行しています。
- ローカルのコミットが待っている間に、別のセッションが `main` に push しました（`c639d0a`）。push の前に fetch し、マージしてください。push を強制したり、push 済みの履歴を書き換えたりはしません。
- GitHub の macOS arm64 のランナー。kirimasim の CI がアカウントの macOS のランナーを使っている間、ジョブが「The job was not acquired by Runner of type hosted even after multiple attempts」という注記とともに、ステップを 1 つも実行せずに取り消されました。それらのランナーが空いたときに、取り消されたジョブを再実行します：`gh run rerun <run> --failed`。
- プロファイルのためにビルドした kirimasim は、作業ディレクトリに `default.profraw` を書きます。ツールは、シミュレータの確認を一時ディレクトリで実行します（`747aed7`）。
- テスト名は、大文字と小文字を区別せずに計画の中で一意で、100 文字までです。kirimasim-tests は 7 つのファイル名が重なるので、その計画は、ディレクトリとファイルでテストを名付けます。
- macOS では、ツールは `ps -x -E -ww` でジョブのプロセスを探します。`-x` がないと、端末のないプロセスを見落とします。一部のシステムプログラムでは印が見えません。終了処理のエラーが出たら[グループとログ](docs/notes/m1b-proposal.ja.md#macos-で残った子プロセス)を確かめます。 macOS では、出力を両方切り替えた子がジョブの空の標準入力を引き継いでいるかも調べます。印が見えず、セッションと標準の 3 つの入出力すべてを切り替える子は見落とす場合があります。
- 回帰が合格しても、成果物のアップロードで GitLab が HTTP 413 を返すことがあります。L2 では成果物 1 件あたりの上限 100 MiB を超えました。上限を 2 GiB に上げると、再実行で結果全体を保存できました。
- GitLab がキャンセル済みと表示した後も回帰が動くことがあります。マーク付きプロセスの一度の 0 件は試行の切れ目かもしれません。修正版では、当該 CI ジョブ ID を持つ全プロセスが連続して 0 件になることを確かめます。`2ae6769` の L2 の監視処理は、Runner のプロセスグループの先頭が終了した時点で SIGTERM を送ります。
- osxkeychain のヘルパーを使うと、`git fetch --all` と `git ls-remote gitlab` が止まりました。何を待っていたかは未確認です。ヘルパーを使わないと、GitLab は認証がないとしてすぐに断りました。fetch は `origin` だけにします。`GIT_TERMINAL_PROMPT=0 git -c credential.helper= ls-remote gitlab` は、GitLab に認証が要るときにすぐ失敗します。
- 親を失ったプロセスがすぐに回収されない環境（一部のコンテナなど）では、終了させた子プロセスが数秒間ゾンビとして残り、`kill(pid, 0)` はそれも見つけます。`tests/test_run.py` の `alive()` は、代わりにプロセスの状態を調べます。
- あるセッションの一時ディレクトリが消え、ビルドと実行の生の出力が失われました。再現手順はリポジトリに、証跡は保護された保管先とバックアップに残します。

## 他のリポジトリ

| リポジトリ | 役割 | 使ったコミット |
| --- | --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | シミュレータ | 題材は `4f29ce63`、kirimasim-tests は `5ae30099`、2026-12-24 のレビューは 0.7.1（`e7a1e0c8`） |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) | 受入用の題材 | `2a9aa2f` |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | kirimasim の IEEE 1800 のスイート。夜間の結果は `results` ブランチ | `974102c` と `2400911` |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | kirimasim の UVM のスイート | 短縮セットは `2e7f084d`、1,000 件の照合は `2fee0671` |
| [kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) | 回帰をこのツールで実行する UVM の環境。このリポジトリのコミットを固定している | `1c39c8a` |
| [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) | 保存した回帰を開く拡張 | `cbd4c20` |
| Icarus Verilog | M1 のもう 1 つのシミュレータ | `ca6b8d376`、14.0 (devel) |

- kirimasim や題材について書く前に、それを取得し、ファイルを読み直し、コミットを示してください。
- GPL、LGPL、EUPL のソースコードは読みません。Icarus Verilog、Verilator、Surfer などと、題材の `examples/local-vci-soclib/upstream` です。それらのツールは実行し、文書を読んでください。
- 保守者の了承なしに、他のリポジトリに push したり、その issue や pull request に投稿したりしません。
