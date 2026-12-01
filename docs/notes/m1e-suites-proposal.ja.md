# M1e の提案：最初の本当の利用者としての kirimasim 自身のスイート

[English](m1e-suites-proposal.md) · [M1e の提案](m1e-proposal.ja.md) · [設計計画](../PLAN.ja.md#マイルストーン)

英語版が原文です。2026-12-01 に提案しました。2026-12-01 に、保守者は、「この提案に必要な承認」の項目とともに、これを承認しました。M1e の提案は、ツールが最初の本当の利用者として kirimasim のどのスイートを実行するかを後に回しました。このノートは、そのスイート、計画の形、比較元、記録を提案します。

## スイート

kirimasim のテストは、専用の 2 つのリポジトリにあり、どちらも Apache-2.0 です。

| スイート | 読んだコミット | テスト | kirimasim の実行のしかた | kirimasim の比較元 |
| --- | --- | --- | --- | --- |
| kirimasim-tests | `5de2d090` | いちばん新しい夜間の実行で 22,773 の形式検証でないテスト。章ごとの 40 のディレクトリ | `tools/run_kirimasim.py --kirimasim <binary> [test ...]`。各テストは、一時ディレクトリでの `kirimasim <test>.sv` で、テストごとに 120 秒 | 毎晩、kirimasim のいちばん新しい main での各テストの結果を、`results` ブランチに残す。いちばん新しいもの：Linux、GNU 13.3 の kirimasim `5ae30099`、スイート `974102c`、実行 46612025542。合格 17,151、unsupported 5,425、不合格 197 |
| kirimasim-uvm-tests | `8d22fb4c` | 2,817 の入力 | 固定した UVM ライブラリを取得する `tools/fetch_uvm.py` の後に、`tools/run_kirimasim.py` | 公開されたものはない。README は、手元で測った kirimasim 0.2.1 の結果を示す。期待どおりの拒否 99、unsupported 2,642、不合格 76 |

## 選択肢

1. kirimasim-tests を、テストごとに 1 つのジョブで（推奨）。このリポジトリのスクリプト `examples/kirimasim-tests/make_plan.py` が計画を書きます。章のディレクトリごとに 1 つの項目、ランナーが選ぶテストファイルごとに 1 つのテスト、コマンドは `python3 tools/run_kirimasim.py --kirimasim {kirimasim} <test>` です。ランナーは、テストが一致すれば 0、不合格か unsupported なら 1 で終わり、`FAIL` か `UNSUPPORTED` の行を出します。これが最初のエラーになります。そのため、各ジョブは夜間の実行の 1 つのテストと比べられます。ランナーが `KNOWN` と報告するテストは 0 で終わるので、その行の `forbid` パターンで、合格に数えないようにします。
2. kirimasim-tests を、章のディレクトリごとに 1 つのジョブで。ジョブは 40 ですが、ツールはランナーの JSON を読まないので、比べられるのは章だけで、テストごとには比べられません。
3. kirimasim-uvm-tests も、今。kirimasim の比較元が公開されておらず、入力の大半がまだ unsupported なので、比べてもまだ多くはわかりません。

推奨は 1 です。22,773 のテストを 1 つずつ、公開された比較元と比べられます。また、ツールにとって本当の負荷になります。その大きさの計画、それに対する結果と報告書の書き出し、多くの短いジョブです。kirimasim-uvm-tests は、kirimasim の比較元を公開するまで待ちます。

## 実行

- kirimasim は、実行のときのいちばん新しい夜間の実行のコミットを、このマシンで release プリセットでビルドしたもの。スイートは、その夜間の実行のコミット。
- このマシンで `-j 16`。それに加えて、一部、1 つの章を `-j 1` で。
- ジョブごとの上限は 300 秒。ランナーの 120 秒より長くし、遅いテストがランナー自身のタイムアウトに当たるようにします。
- 照合：夜間の実行が合格のものは合格、不合格か unsupported のものは不合格で、理由はランナーの行。判定の違うテストは、原因とともに挙げます。夜間の実行は Linux で、このマシンは macOS なので、違いがシステムから来ることがあります。そのテストは単独でもう一度実行し、ツールの不具合と区別します。
- 実行の後に、そのジョブの印を持つプロセスが残っていないこと。

## 記録

`docs/notes/m1e-kirimasim-tests.md` とその日本語版は、マシン、版とコミット、上限、コマンド、分類ごとの数、時間、夜間の実行と判定の違うすべてのテストとその原因を示します。

## この提案に必要な承認

1. まず kirimasim-tests。kirimasim-uvm-tests は、kirimasim の比較元を公開したときに。
2. テストごとに 1 つのジョブ。計画は `examples/kirimasim-tests/make_plan.py` が書き、`KNOWN` の `forbid` パターンを付ける。
3. 比較元は、同じ kirimasim のコミットと同じスイートのコミットでの夜間の実行。実行はこのマシンで。違いは原因とともに挙げる。

## 未確認のこと

- このマシンでの実行の時間。GitHub のランナーでの夜間の実行の時間は読んでいない。
- 夜間の実行のコミットで kirimasim をビルドする時間。
- macOS で、Linux と違う判定になるテストの数。
- 計画のスクリプトが、何も起動せずに、ランナー自身の選び方、`tools/run_kirimasim.py` の `simulation_tests(suite_results.find_tests())` を呼べるか。読んだが、試していない。

## 確かめた出どころ

2026-12-01 に確かめたもの：`5de2d090` の kirimasim-tests の README（「Running the suite」「How a test is judged」「Nightly results」）、その `tools/run_kirimasim.py`（オプションと終了コード）と `.github/workflows/nightly.yml`。その `results` ブランチのファイル `latest/kirimasim.json`。`8d22fb4c` の kirimasim-uvm-tests の README（「Running the suite」「Current results」）。GitHub での両リポジトリのライセンス。
