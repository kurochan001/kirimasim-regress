# M1e：題材での M1 の受入の実行

[English](m1e-acceptance.md) · [M1e の提案](m1e-proposal.ja.md) · [受入用の題材](../PLAN.ja.md#受入用の題材)

英語版が原文です。実行は、承認された M1e の提案のとおり、保守者の不在の間に、2026-12-01 に AI アシスタントが行いました。2026-12-01 に、保守者は、この記録で M1 を受け入れました。

## マシンと版

| もの | 版 |
| --- | --- |
| マシン | macOS 27.2.1（Darwin 27.2.0）、arm64、18 CPU |
| Python | 3.14.7。ツールと題材のランナーの両方 |
| kirimasim-regress | 0.1.0.dev0。このノートを加えるコミット |
| 題材 | lsi-verification-method の `2a9aa2f`。その main |
| Icarus Verilog | 14.0 (devel) の `ca6b8d376`。題材が固定するもの |
| kirimasim | 0.3.0 の `4f29ce63`。main のコミットを、このマシンで AppleClang 21.0.0 でプロファイルのためにビルドしたもの |

## 計画とコマンド

- 計画：`make_plan.py --lsi <corpus> --out icarus.json`、ブックは `--out icarus.xlsx`。139 の例、166 のテスト。上限は `tools/run_regression.py` のもの（ジョブは 10800 秒、コマンドは各ランナー自身のもの）。
- kirimasim の計画：`make_plan.py --lsi <corpus> --out kirimasim-plan.json --job-timeout 900 --command-timeout 70 --child-timeout 900`。比較元の実行の上限で、その既定値に `path = ["{kirimasim_shims}"]` と `env = { KIRIMASIM_ADAPTER_CONFIG = "{kirimasim_adapter}" }` を加えたもの。`tools/kirimasim_shims.py --lsi <corpus> --kirimasim <binary> --out <directory>` が、題材のコマンドを、題材のスクリプトと同じ 60 秒の上限付きで書いた。
- 各実行：`kirimasim-regress run <plan> --root <corpus> --out <directory> -j <N>`。kirimasim の 2 つのパスを示す環境設定とともに。
- Icarus Verilog の比較元：同じマシンでの `python3 tools/run_regression.py --suite simulation --profile smoke --jobs 8 --out <directory>`。139 の例それぞれに `--example` を付けた。
- kirimasim の比較元：題材の「Kirimasim latest」の 2026-11-30 の実行 46333723447。kirimasim `4f29ce63` で、ジョブは 900 秒、コマンドは 70 秒、子は 900 秒。GitHub のランナーで。

## 結果

| 実行 | `-j` | 時間 | 合格 | 不合格 | エラー | タイムアウト | 比較元と判定の違うジョブ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Icarus Verilog、JSON の計画 | 1 | 253 秒 | 166 | 0 | 0 | 0 | なし |
| Icarus Verilog、JSON の計画 | 8 | 38 秒 | 166 | 0 | 0 | 0 | なし |
| Icarus Verilog、ブックの計画 | 8 | 39 秒 | 166 | 0 | 0 | 0 | なし |
| 比較元、`tools/run_regression.py` | 8 | 39 秒 | 166 | 0 | 0 | 0 | |
| kirimasim、JSON の計画 | 8 | 105 秒 | 165 | 1 | 0 | 0 | なし |
| kirimasim、JSON の計画 | 1 | 677 秒 | 165 | 1 | 0 | 0 | なし |
| 比較元、実行 46333723447 | 2 | | 165 | 1 | | | |

- kirimasim での 1 つの不合格は、比較元と同じく `local-cordic` です。報告書でのその最初のエラーは「w16-i16-g4-boundaries: build failed; see w16-i16-g4-m0-build.log; kirimasim: internal error: SIR verifier: process @19 cordic_tb.dut.g_iteration[0]…」で、kirimasim の issue 144 が述べるエラーです。
- 比較元のジョブはどれもタイムアウトせず、ここでも同じです。
- どの実行の後にも、そのジョブの印を持つプロセスは残りませんでした。
- 比較元のランナーは、キャンペーン全体の記録を確かめる自分のテストケース `campaign-integrity` を加えます。ツールにはそのケースはありません。比較元の kirimasim の実行は、kirimasim の各起動も監査しますが、ツールはしません。3 つの例での試しの実行で、題材のコマンドは、`local-cordic` の lowering で、コード 3 で終わったものを 14 回記録しました。比較元が報告する 14 回の異常終了と同じです。

## 「受入用の題材」の条件に照らして

| 条件 | 状態 |
| --- | --- |
| Icarus Verilog で、`tools/run_regression.py` が成功と報告する構成だけが合格になり、ジョブの時間切れと報告する構成だけがタイムアウトになる | このマシンで満たした。166 の判定が同じ。どちらにもタイムアウトはない |
| kirimasim で、同じコミットでの題材の実行と同じになり、報告書が `local-cordic` をその最初のエラーとともに示す | `4f29ce63` で満たした。これはいちばん新しい main ではない |
| ブックとして書いた計画が、JSON の計画と同じジョブと判定になる | 満たした。166 の判定が同じ |
| `-j 1` と `-j N` が一致する。時間の上限で切った実行はタイムアウトになる。プロセスは残らない | Icarus Verilog と kirimasim で一致し、プロセスは残らなかった。題材はどの時間の上限にも達しなかったので、タイムアウトは M1b のテストでだけ示している |

## 未確認のこと

- いちばん新しい main の `6703a5b0` の kirimasim。題材の実行がなく、ここでもビルドしていない。
- Linux。ここでの実行はすべて macOS。push の後に、CI が Linux でツールのテストを実行する。
- 最初の本当の利用者としての kirimasim 自身のスイートと、Verilator 5.052 が要る UVM での追加の確認。
