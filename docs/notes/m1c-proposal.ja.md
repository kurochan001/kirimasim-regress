# M1c の提案：判定と、kirimasim と Icarus Verilog のアダプター

[English](m1c-proposal.md) · [設計計画](../PLAN.ja.md#マイルストーン) · [判定](../PLAN.ja.md#判定) · [提案で決めること](../PLAN.ja.md#提案で決めること)

英語版が原文です。2026-12-01 に提案しました。2026-12-01 に、保守者は、「この提案に必要な承認」の項目を含め、このノートの推奨をすべて承認しました。ビルドを指定するテストを kirimasim と Icarus Verilog でどう実行し、その実行をどう判定するかを決め、M1c の 6 つの未決の点を決めます。

## 目的

| マイルストーン | 内容 | 完了条件 |
| --- | --- | --- |
| M1c · 判定 | kirimasim、Icarus Verilog、ランナースクリプトのアダプターを通して合格の規則を適用する。 | アダプターの判定の表の各分類を試し、ランナーの JUnit の結果を確かめる。kirimasim の最新の main で、実際の結果ファイルを終了コードと照らし、0.3.0 のリリースのような P10 M1 のない kirimasim が、テストを起動せずにエラーを出すことを確かめる。UVM の規則では、UVM のサマリーがありエラーのメッセージのないログは合格し、`UVM_ERROR` のメッセージのあるログとサマリーのないログは不合格になる。そのような実行の最初のエラーは、禁止するパターンに合う最初の行である。 |

M1b はランナースクリプトのテストを実行します。M1c は、ビルドを指定するテストを加えます。

## アダプター

ビルドはシミュレータを指定します。その名前がアダプターを選び、環境設定が、その名前がどのコマンドを指すかを示します（`[simulator.<name>] command`）。

| シミュレータ | ビルド | 実行 |
| --- | --- | --- |
| `icarus` | `iverilog -g2012 -o <build>/sim.vvp [-s <top>] <options> <files>`。ビルドごとに 1 回、計画のルートで | 試行のディレクトリで `vvp -n <build>/sim.vvp <args> <plusargs>`。`vvp` は、`iverilog` のコマンドの横にあるもの、なければ `PATH` にあるもの |
| `kirimasim` | なし。各実行がソースからコンパイルする | 試行のディレクトリで `kirimasim --top=<top> --result=<attempt>/result.json --fail-on-error [--seed=<n>] [--max-wall-time=<s>] [--wave=<attempt>/wave.vcd] <options> <files> <args> <plusargs>` |

- plusarg は、ランナースクリプトと同じく、`seed_arg`、`param_arg`、`input_arg`、`wave_arg` のものです。kirimasim は `--seed` で種を受け取るので、`seed_arg` は要りません。
- `--fail-on-error` は、ビルドが `fail_on_error = false` としない限り渡します。`--max-wall-time` はテストの時間の上限で、kirimasim が自分から実行を終え、その理由を示せるようにします。ツール自身の上限も残します。
- 診断の再実行では、kirimasim は `--wave` を受け取ります。Icarus Verilog にはそのようなオプションがないので、その再実行は、テストベンチが読む `wave_arg` を加えます。
- ビルドは、ジョブプールのジョブとして先に実行し、そのテストはその後に実行します。各ビルドは、`results.jsonl` に記録を、`junit.xml` にテストケース `<build>/build` を持ちます。
- 実行は試行のディレクトリで始めるので、`files` と `options` のパスは計画のルートに対する絶対パスにします。
- `simulator = "verilator"` のビルドは M3 の Verilator のアダプターを待ち、そのテストは理由「アダプターなし」のエラーとして記録します。

## Icarus Verilog の実行の判定

題材が固定する Icarus Verilog 14.0 (devel) の `ca6b8d376` で、2026-12-01 に見たもの：

| テストがすること | `vvp -n` の終了コード | 行 |
| --- | --- | --- |
| `$finish` | 0 | `$finish called at ...` |
| `$fatal(1, ...)` | 1 | `FATAL: <file>:<line>: <message>` |
| `$error(...)` の後に `$finish` | 0 | `ERROR: <file>:<line>: <message>` |
| `$stop` | `-n` で終わるので 0 | `$stop called at ...` |
| ソースのエラー | `iverilog` が 1 で終わる | `<file>:<line>: error: <message>` |

- そこで、Icarus のアダプターは、自分の書かれた規則を 1 つ持ちます。`ERROR:` か `FATAL:` で始まる行は、実行を不合格にします。`$error` は終了コードを変えないからです。kirimasim の `--fail-on-error` と同じく、アダプターの規則として文書に書きます。
- `vvp` の 0 でない終了コードは、実行を不合格にします。シグナルで終わった実行はエラーです。
- 最初のエラーは、最初の `ERROR:` か `FATAL:` の行、または禁止するパターンに合う最初の行です。

## kirimasim の実行の判定

計画の案の表は残し、次のように細かくします。

| 終了コード | 分類 | 理由 |
| --- | --- | --- |
| 0 | 合格の規則を満たせば合格 | |
| 1 | 不合格 | `$fatal`、`--fail-on-error` での `$error`、`--stop=error` での `$stop` |
| 2、段階 `elaboration` | 不合格 | ソースのエラーなら「ビルド」。最初のエラーの種類が `limit` なら「上限」 |
| 2、段階 `lowering`、種類 `unsupported` | 不合格 | 「未対応」 |
| 2、段階 `simulation` | 不合格 | 「実行時のエラー」 |
| 2、段階 `command_line`、`vpi_load`、`sir_load`、`native_build` | エラー | その段階 |
| 3 | エラー | 「内部」 |
| 4、5 | タイムアウト | 結果ファイルの理由 |
| 6 | 不合格 | 「資源の上限」 |
| 130 | ツールの期限ならタイムアウト。そうでなければ未実行 | |
| シグナル、または結果ファイルなし | 期限ならタイムアウト、中断なら未実行、それ以外はエラー | |

- 最初のエラーは結果ファイルから取ります。そのメッセージに、ファイルと行と、あれば時刻の文字列を添えます。
- 2026-12-01 に、ローカルでビルドした、P10 M1 のある main のコミット `4f29ce63` の kirimasim で見たもの：`$finish` は段階 `simulation` で 0。`$fatal` は種類 `fatal` の最初のエラーで 1。`--fail-on-error` での `$error` は種類 `error` で 1。宣言していない識別子は、段階 `elaboration`、種類 `input` で 2。

## P10 M1 のない kirimasim

ツールは、ジョブを起動する前に `kirimasim --fail-on-error --result=<file> parse <空のモジュール>` を実行します。P10 M1 のある kirimasim は 0 で終わってファイルを書き、ない kirimasim は、CLI.md の 2 節が未実装のオプションについて言うとおり、知らないオプションを 2 で拒みます。そのとき、その kirimasim のすべてのテストを、起動せずに「P10 M1 のない kirimasim」のエラーとして記録します。2026-12-01 に、`4f29ce63` の kirimasim はこの確認を通り、知らないオプションを、行 `kirimasim: error: unknown option` とともに 2 で拒みました。

## M1c の 6 つの未決の点

| 点 | 決定 |
| --- | --- |
| 既知の失敗 | 新しいフィールド `known_error`。パターンです。実行が既知の失敗になるのは、その分類が不合格で、テストが `known_issue` を持ち、最初のエラーが `known_error` に合うときだけです。ほかの分類の実行や、最初のエラーが合わない実行は、新しい失敗です。`known_issue` があり `known_error` がないテストは検査の警告で、そのときは、これまでどおり、その不合格はすべて既知です |
| スキップしたテスト | スキップしたテストは「未実行」のままで、合格には数えません。それがあると、`run --allow-skipped` がない限り、終了コードは 1 です。既知の失敗についての `run --allow-known` と同じです |
| 失敗したビルド | ソースのエラーで失敗したビルドのテストは、kirimasim のエラボレーションのエラーと同じく、理由「ビルドの失敗」の不合格です。コマンドがないなど、始められなかったビルドはエラーです |
| `--coverage` なしの目標 | 確かめず、サマリーが、カバレッジを集めなかったことを示します。終了コードは変わりません。カバレッジを集めたときに、M3 が確かめます |
| JUnit | 既知の失敗は、メッセージが「known failure (<issue>)」で始まる `failure` です。`--allow-known` では、同じメッセージの `skipped` です。失敗したビルドは、そのテストケース `<build>/build` と、その各テストの `failure` です |
| ランナースクリプトの最初のエラー | その JUnit のファイルの、最初の `failure` か `error` のメッセージです。そのメッセージが「see <file>」でファイルを示し、その名前のファイルが試行の `out/` にあれば、その中で「error」を含む最初の行を加えます。`local-cordic` では、これで kirimasim の検証器のエラーが得られます |

## 完了条件

- 上の 2 つの表の各行がテストを持つ。その行の終了コードと結果ファイルを返す、`iverilog`、`vvp`、`kirimasim` の小さな代役を使うので、CI にシミュレータは要らない。
- `tools/check_simulators.py` は、見つけた本物のシミュレータで小さな設計を実行し、それぞれの分類を出す。`ca6b8d376` の Icarus Verilog と、使う main のコミットの kirimasim での出力を、M1c の記録に入れる。
- P10 M1 の確認を、オプションを拒む代役でテストする。
- 計画の UVM の規則で、サマリーがありエラーのないログは合格し、`UVM_ERROR` のメッセージのあるログと、サマリーのないログは不合格になる。最初のエラーは、禁止するパターンに合う最初の行である。
- 6 つの決定のそれぞれがテストを持つ。

## この提案に必要な承認

1. 2 つのアダプター、そのコマンド、シミュレータの名前 `icarus` と `kirimasim`。
2. テストより先に実行し、それぞれ記録と JUnit のテストケースを持つジョブとしてのビルド。
3. `ERROR:` と `FATAL:` の行についての、Icarus のアダプターの規則。
4. 細かくした kirimasim の分類の表と、P10 M1 の確認。
5. `known_error`、`run --allow-known`、`run --allow-skipped` と、上のほかの 4 つの決定。
6. テストでのシミュレータの代役と、本物のための `tools/check_simulators.py`。

## 未確認のこと

- main のいちばん新しいコミット（2026-11-30 の `6703a5b0`）の kirimasim は、ここではビルドしていない。確認には `4f29ce63` を使った。M1e の確認は、その日の最新の main で行う。
- 0.3.0 のリリースは実行していない。それについての確認の答えは、CLI.md の 2 節に基づく。
- `ca6b8d376` 以外の版の Icarus Verilog で、メッセージがどう出るか。

## 確かめた出どころ

2026-12-01 に確かめたもの：計画の「判定」「UVM のテスト」「実行」「このツールが kirimasim に求めるもの」「提案で決めること」。`6703a5b0` の kirimasim の CLI.md（1、2、2.8、5 節）。小さなモジュールでの、kirimasim `4f29ce63` と Icarus Verilog `ca6b8d376` の実行。題材の実行 46202819967 の `local-cordic` の JUnit のファイル。
