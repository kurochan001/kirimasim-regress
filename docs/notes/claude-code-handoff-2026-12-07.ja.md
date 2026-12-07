# ハンドオフ（2026-12-07）：kirimasim シリーズのレビューの後

[English](claude-code-handoff-2026-12-07.md)

2026-12-07 に保守者の依頼で、コミット `9452862` の時点で、クラウドの作業環境の Claude Opus 5.5 のセッション（claude-opus-5-5）が書きました。kirimasim シリーズの公開リポジトリのレビューを受けたもので、保守者はおすすめの方針を選び（「おすすめで」）、変更のプッシュを依頼しました。[AGENTS.ja.md](../../AGENTS.ja.md) と [CONTRIBUTING.ja.md](../../CONTRIBUTING.ja.md) のルールがこのノートより優先し、作業の順序は引き続き[ハンドオフ](../../HANDOFF.ja.md)が示します。

## このセッションが変えたこと

- 受入用の題材を新しい名前にしました。lsi-verification-method は、同じリポジトリの新しい名前の lsi-verification-handbook になっています（コミット `17d4e53` で確認）。現在の本文、コード、テスト、フォルダ `examples/lsi-verification-handbook/` は新しい名前を使い、生成する計画も題材を新しい名前で示します。題材の版 `2a9aa2f` は変わりません。計画のレビューの記録と `docs/notes/` のノートは、その日の記録として古い名前のままです。古いアドレスは GitHub が転送します。
- README に CI のバッジと kirimasim シリーズの表を足しました。
- 新しいファイル：[CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.ja.md)（kirimasim-ams と同じ Contributor Covenant 2.1）、[SECURITY.md](../../SECURITY.ja.md)、`.github/ISSUE_TEMPLATE/` の Issue フォーム（不具合の報告と、計画への質問・提案）。フォームは既存のラベル `bug` と `question` を使います。
- 未実施：SECURITY.md が求める非公開の脆弱性報告はまだ無効で、topics もありません。このセッションはリポジトリの設定を変えられなかったので、保守者が設定の Code security で報告を有効にし、リポジトリのページで topics を付けます。

## 実行したこと

- `tools/local_ci.py`：`git diff --check`、ライセンスの行、ruff、文書は合格しました。単体テストは 156 件を実行し、`tests/test_run.py` の 3 件が失敗しました。`test_a_timeout_ends_a_stray_child_while_a_parallel_job_passes` と、SIGINT と SIGTERM の `test_an_interrupt_and_sigterm_end_every_job_and_exit_with_130` で、どれも子プロセスがジョブより長く生き残ったというものです。
- 同じ 3 件は、その作業環境で変更前のコミット `9452862` でも失敗するので、この変更によるものではありません。GitHub のランナーと保守者の機械で通るかは、その作業環境では未確認です。プッシュの CI の実行を読んでください。

## 残っていること

- G1：kirimasim、kirimaspice、kirimasim-ams、kirimasim-fmi と同じように、ユーザーマニュアルとリファレンスマニュアル（`docs/USER_MANUAL.md` と `docs/REFERENCE_MANUAL.md`、その日本語版）を作ります。コマンドの名前は先に保守者の承認が要る（「この計画に必要な承認」）ので、構成の提案から始めます。
- G2：上の 3 件がランナーでも失敗するなら、テストとプロセスの扱いのどちらに原因があるかを調べ、修正を提案します。アサーションは緩めません。
- G3：保守者が最初のリリースを出したら、kirimasim の[一緒に動かした版](https://github.com/kurochan001/kirimasim/blob/main/docs/COMPATIBILITY.ja.md)の kirimasim-regress の行を直します。リリースやタグは保守者が決めます。
- レビューの記録と `docs/notes/` の古い名前は書き換えません。
