# M1e：ツールで実行した kirimasim-tests

[English](m1e-kirimasim-tests.md) · [M1e のスイートの提案](m1e-suites-proposal.ja.md) · [M1e の受入の実行](m1e-acceptance.ja.md)

英語版が原文です。実行は、承認された M1e のスイートの提案のとおり、2026-12-01 に AI アシスタントが行いました。kirimasim 自身のスイート kirimasim-tests を、テストごとに 1 つのジョブで実行し、同じコミットでのスイートの夜間の実行の結果と、テストごとに照合しました。

## マシンと版

| もの | 版 |
| --- | --- |
| マシン | macOS 27.2.1（Darwin 27.2.0）、arm64、18 CPU |
| Python | 3.14.7。ツールとスイートのランナーの両方 |
| kirimasim-regress | 0.1.0.dev0。このノートを加えるコミット |
| kirimasim-tests | `974102c`。下の夜間の実行のスイートのコミット |
| kirimasim | 0.3.0 の `5ae30099`。下の夜間の実行の kirimasim のコミットを、このマシンで `release` プリセットと AppleClang 21.0.0 でビルドしたもの（122 秒） |
| 比較元 | kirimasim-tests の夜間の実行 46612025542。その `results` ブランチの `latest/kirimasim.json`（2026-12-01 11:57 UTC）。GitHub の Linux ランナーで GNU 13.3.0 でビルドした kirimasim `5ae30099`、スイート `974102c` |

## 計画とコマンド

- 計画：`python3 examples/kirimasim-tests/make_plan.py --suite <kirimasim-tests> --out plan.json`。79 のディレクトリ、22,773 のテストで、テストの集合は夜間の実行と同じ。`plan validate` は、エラーも警告も出さなかった。
- 各ジョブ：スイートのルートで `python3 tools/run_kirimasim.py --kirimasim {kirimasim} tests/<dir>/<test>.sv`。ジョブの上限は 300 秒で、ランナー自身のテストごとの上限は 120 秒。合格：終了コード 0 で、行 `^KNOWN ` は禁止。
- 環境設定は、`[paths]` の `kirimasim` に、上でビルドしたバイナリを与える。
- 実行：`kirimasim-regress run plan.json --config <config> --root <kirimasim-tests> --out <directory> -j 16`。1 つの章は `--item ch21 -j 1`。

## 結果

| 実行 | `-j` | 時間 | 合格 | 不合格（unsupported） | 不合格（fail） | エラー | タイムアウト | 夜間の実行と結果の違うテスト |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 22,773 のテストすべて | 16 | 966 秒 | 17,151 | 5,425 | 197 | 0 | 0 | なし |
| 第 21 章、269 のテスト | 1 | 58 秒 | 214 | 46 | 9 | 0 | 0 | なし |
| 夜間の実行 | | | 17,151 | 5,425 | 197 | | | |

- 各テストは、合否だけでなく状態で夜間の実行と照合しました。ツールでの不合格は、ジョブの出力にあるランナーの行で、「unsupported」か「fail」かを分けます。夜間の実行は Linux と GNU 13.3、この実行は macOS と AppleClang でしたが、22,773 の状態はすべて夜間の実行と同じでした。
- `-j 1` の第 21 章は、その 269 のテストそれぞれで、`-j 16` の実行と同じ分類になりました。
- 既知の違い（`KNOWN`）を報告したテストは、どちらにもありませんでした。
- どちらの実行の後にも、そのジョブの印を持つプロセスは残りませんでした。

## この実行でわかったツールのこと

- 大きさ。22,773 のジョブで、出力のディレクトリは 119 MB でした。`results.jsonl` が 23.5 MB、`summary.md` が 3.8 MB、`junit.xml` が 3.5 MB です。この大きさの計画の M2 の報告書は、すべての不合格を 1 つのページに並べるのではなく、まとめる必要があります。
- 最初のエラー。ランナーは、理由とともに `FAIL` か `UNSUPPORTED` の行を出し、その後に集計の行を出します。終了コードだけによる不合格では、報告書の最初のエラーはその最後の行（「0/1 tests match」か「0/1 tests match; 1 use what kirimasim does not support yet」）です。unsupported と fail は区別できますが、理由はわかりません。理由はジョブの出力にあります。終了コードで不合格になったとき、ツールは空でない最後の行を取り（`src/kirimasim_regress/run/judge.py`）、計画が別の行を指定する方法はありません。計画がそれをどう指定できるようにするかは、後の提案に回します。
- 多くの短いジョブ。それぞれが Python のプロセスと kirimasim のプロセスである 22,773 のジョブを、16 ずつ、ツールのエラーなしに実行しました。

## Linux での受け入れ

2026-12-04 に、Ubuntu 24.04 arm64 の VM 上で、kirimasim-regress `d079260` を使って同じスイートを実行しました。Python は 3.12.3 で、kirimasim `5ae30099` は GNU 13.3.0 と release プリセットでビルドしました。生成した計画は 79 項目、22,773 件のテストを含み、検証のエラーと警告は 0 件でした。

`-j 4` で 13 分 2 秒かかりました。合格 17,151 件、未対応 5,425 件、不合格 197 件の全判定が、テスト名ごとに夜間の実行と一致しました。ツールのエラーとタイムアウトは 0 件です。シミュレータの不合格により、回帰の終了コードは 1 でした。保存した JUnit と Excel のテストシートの両方に 22,773 件の記録がありました。[夜間の比較元](https://github.com/kurochan001/kirimasim-tests/actions/runs/46612025542)

GitHub のランナーでの夜間の所要時間は測っていません。UVM の確認は別のノートに記録しています。[UVM の受け入れ](m1e-uvm-acceptance.ja.md)
