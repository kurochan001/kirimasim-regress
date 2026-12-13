# lsi-verification-handbook の検証例を回帰として使う

[English](README.md)

`make_plan.py` は、[lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) の検証例のうち、Icarus Verilog だけを使うものについて、kirimasim-regress の計画を書きます。選び方はそのリポジトリの `tools/run_kirimasim_examples.py` と同じで、構成ごとに 1 つのテストにします。これが M1 の受入用の題材です（[計画](../../docs/PLAN.ja.md#受入用の題材)）。

```sh
git clone https://github.com/kurochan001/lsi-verification-handbook ../lsi-verification-handbook
git -C ../lsi-verification-handbook switch --detach 2a9aa2f
python3 examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-verification-handbook --out lsi-smoke.xlsx
# 139 examples, 166 tests -> lsi-smoke.xlsx
```

`--out` を `.xlsx` で終えると、計画を Excel のブックとして書きます。これには、スクリプトを動かす Python に openpyxl が要ります。プロジェクトの README に、そのための仮想環境の作り方があります。`--headings ja` を付けると、ブックの見出しを日本語で書きます（ID、項目、テスト、スクリプト、引数。ほかのシートでは、フィールドと値）。シート、フィールド、計画の内容は変わりません。`--examples uvm` を付けると、代わりに、Verilator、make、C++ コンパイラ、UVM のライブラリだけで動く 8 つの UVM の例の計画を書きます。引数の最後は `--uvm-home {uvm_home}` で、この名前は、kirimasim-regress の環境設定ファイルが実際の場所に置き換えます（[追加の確認](../../docs/PLAN.ja.md#uvm-での追加の確認)）。`--examples spice` を付けると、ngspice を単独で、または Icarus Verilog や Verilator と一緒に動かす 7 つの例の計画を書きます。そのランナーは、題材が固定する ngspice（`tools/ngspice.json` のリリース 47。`tools/setup_ngspice.py` がビルドする）を、コマンド `lsi-ngspice-config` を通して見つけるので、それを `PATH` の先頭に置きます。`--out` を、ツールが作る計画の形式である `.json` か、`.toml` で終えると、同じ計画を標準ライブラリだけでテキストとして書きます。`--profile nightly` と `--seed N` で、登録表でプロファイルに対応すると宣言したランナーに渡すプロファイルと種を選びます（既定はそのリポジトリと同じ smoke と 17）。計画には、元のコミットと `tools/regressions.json` の SHA-256 を記録します。Git の管理情報を含まないコピーでは、コミット欄は空になります。登録表が変わったら計画を作り直してください。ブックは、一般的な配置の案に従います。配置は M1a で決め、M1e では受入をブックの計画からも行います。

`--examples formal` は、題材が固定した YoWASP の道具で動く 26 個のフォーマルの例の、27 件のテストの計画を書きます。`tools/run_regression.py --suite formal` のジョブから、OSS CAD Suite が要る `local-liveness` を除いたものです。各テストは、ランナーを [`formal_manifest.py`](formal_manifest.py) を通して動かします。このスクリプトは、ランナーの `summary.json` から M8 のフォーマルのマニフェストを書きます。計画は `formal` を規則なしで指定するので、すべてのチェックを記録します（[フォーマル検証](../../docs/PLAN.ja.md#フォーマル検証)）。題材の共通のフォーマルのランナーのタスクのように、モードと SBY の状態を持つタスクがチェックになります。ほかの形のタスクでは、ランナーの判定だけが残ります。計画はマシンごとに違う場所を 3 つ名前で書き、kirimasim-regress の個人の設定ファイルがその場所を与えます。`formal_python` は題材の固定版のパッケージ（`examples/local-fifo-formal/tools-requirements.txt`）を入れた Python、`rdl_python` は `local-register-formal` が使う SystemRDL コンパイラーを入れた Python です。相対パスは設定ファイルからの相対です。

```toml
[paths]
formal_python = "venv-formal/bin/python"
formal_manifest = "kirimasim-regress/examples/lsi-verification-handbook/formal_manifest.py"
rdl_python = "venv-formal/bin/python"
```

生成した計画のスクリプトパスは、題材のチェックアウトを基準とします。この例のように計画ファイルをチェックアウトの外に書く場合、M1 の実行コマンドには `--root ../lsi-verification-handbook` を指定します。

`--record-seed` を付けると、プロファイルに対応する各試行にランナーのシードを記録します。`--seed 17 --record-seed` で生成した計画は `seeds = [17]` と `seed_arg = "--seed={seed}"` を使います。出力先と報告書にシード 17 が入り、`run --rerun` で保存済みの組を再実行できます。[シードの記録](../../docs/notes/m1e-corpus-seed-proposal.ja.md)

## 計画に書くもの

計画の形は、[M1a の提案](../../docs/notes/m1a-proposal.ja.md#計画のモデル)のモデルに従い、`kirimasim-regress plan validate` がそれを読みます。下の表の `plan`、`defaults`、`item`、`test` は、TOML ではそれぞれ `[plan]`、`[defaults]`、`[[item]]`、`[[item.test]]` のテーブルです。ブックでは、`plan` のキーはシート `about` の行で、テストはシート `plan` の行です。列は ID、Title、Test、Script、Args です。すべてのテストで同じ値のフィールド（ここでは `timeout`、`out_arg`、`timeout_arg`、`junit`、`pass.exit_codes`。与えたときは `command_timeout` も）は、既定値に 1 回だけ書きます。`[defaults]` と、ブックのシート `defaults` です。テストによって違うフィールドは各テストに残り、ブックではその名前の列になります。そのため 3 つの形は同じ計画を持ち、`plan export --json` はどれからも同じ JSON を書きます。

| キー | 内容 |
| --- | --- |
| `plan.name` | この題材の計画の決まった名前 |
| `plan.source` | 計画の元。`repository`、`commit`（Git の管理情報がなければ空）、`registry`、`registry_sha256` と、計画を作ったときの `profile` と `seed`。プロファイルに対応するランナーのテストでは、`args` にも入る |
| `defaults` | すべてのテストで同じ値のフィールド |
| `item.id`、`item.title` | 例の `id` と、登録表にあればその `summary` |
| `test.name` | `tools/run_regression.py` のジョブの名前。例の `id` に、行列のキーごとの `-<key><value>` を続けたもの |
| `test.script`、`test.args` | 題材のチェックアウトを基準にしたランナースクリプトのパスと、その引数 |
| `test.timeout` | ジョブ全体の上限。既定は `tools/run_regression.py` の既定と同じ `10800s`。`--job-timeout` で変えられる |
| `test.out_arg`、`test.junit` | ツールは `--out` の後に新しい出力先を渡し、ランナーはそこに `junit.xml` を書く |
| `test.timeout_arg`、`test.command_timeout` | `--timeout`。これを受け取るランナーにだけ付く。ツールは `command_timeout` を秒にしてこれで渡す。`command_timeout` は `--command-timeout` で与えたときだけ付く。`tools/run_regression.py` は既定では `--timeout` を渡さず、各ランナーは自分の既定値を使うからである |
| `test.pass.exit_codes` | `[0]` |

## 比較元の CI と照合するには

lsi-verification-handbook のワークフロー「Kirimasim latest」が、kirimasim の比較元です。その smoke ジョブは `tools/run_kirimasim_examples.py --profile smoke --seed 17 --jobs 2 --command-timeout 60 --job-timeout 900` を実行します。このスクリプトは、`tools/run_regression.py` に `--job-timeout 900`、`--command-timeout 70`（60 秒に 5 秒の余裕を 2 回足したもの）、`--child-timeout 900` を渡します。Icarus Verilog では、M1e が `tools/run_regression.py` を自分で実行します。[2a9aa2f のワークフロー](https://github.com/kurochan001/lsi-verification-handbook/blob/2a9aa2f/.github/workflows/kirimasim.yml)

- 計画の `timeout` は `--job-timeout` に、`command_timeout` は `--command-timeout` にあたります。`make_plan.py` は同じオプションを受け取り、その既定は `tools/run_regression.py` と同じです。照合するときは、下のように比較元と同じ値を与えます。
- 計画には、`--child-timeout` と `--build-timeout` を渡すフィールドがありません。`make_plan.py` の `--child-timeout` と `--build-timeout` は、`tools/run_regression.py` と同じように、それを受け取るランナーの引数に書きます。139 例のうち `--child-timeout` を受け取るのは `local-regression-report` だけで、その既定は 600 秒です。UVM の例は `--build-timeout` を受け取ります。
- 決まった kirimasim のコミットでの比較元の実行は、ワークフローを手で起動して作ります。そのリポジトリへの書き込みの権限が要ります。`commit` を空にすると、最新の main を使います。実行は、起動したブランチの題材を使います。2026-11-29 の時点では `2a9aa2f` です。

```sh
python3 examples/lsi-verification-handbook/make_plan.py --lsi ../lsi-verification-handbook \
    --job-timeout 900 --command-timeout 70 --child-timeout 900 --out lsi-kirimasim-smoke.json
gh workflow run kirimasim.yml -R kurochan001/lsi-verification-handbook -f commit=<40-hex kirimasim commit>
```

## 確かめたこと（2026-11-29 から 2026-12-13）

- 166 件のテストの名前、スクリプト、引数が、lsi-verification-handbook `2a9aa2f` で同じ 139 例について `tools/run_regression.py --suite simulation --profile smoke --list` が出すジョブと一致する。
- 2026-11-30 に、`2a9aa2f` から書いたブックは、openpyxl 3.1.5 で読み戻すと、JSON と同じ計画になる。シート `plan` の 167 行に 166 件のテストがある。
- 2 件のテストを、Linux（x86-64）、Python 3.13、Icarus Verilog 12.0 で手で実行した。題材が固定する Icarus Verilog（版 14、コミット `ca6b8d3`）ではない。`local-apb-wait0` と `local-fifo-depth3-width8` は、どちらも終了コード 0 で終わり、6 つのテストケースを持ち失敗のない `junit.xml` を書いた。残りの 164 件は、ここでは実行していない。
- 2026-11-30 に、`--examples uvm` の 8 件のテストの名前、スクリプト、引数が、同じ 8 例について `tools/run_regression.py --suite simulation --profile smoke --list` が出すジョブと一致する。パスのところは `{uvm_home}` になる。
- 2026-11-30 に、この 8 件を、その計画の形のまま手で実行しました。macOS（arm64）、Python 3.14.7、Verilator 5.054、UVM 1800.2-2020.3.2 です。6 件は、終了コード 0 で終わり、失敗のない `junit.xml` を書きました。2 件は終了コード 1 で終わりました。`local-uvm-coordination`（19 ケースのうち 4）と `local-uvm-reg-sequences`（26 ケースのうち 11）です。どちらの失敗も、カバーグループのビンが食い違うというものです。この 2 件は、もう一度実行しても同じケースが失敗しました。失敗したケースは、Verilator のカバレッジのファイルにある名前を、例に固定で書いてある名前と比べています。Verilator 5.054 は、クラスの中のカバーグループのビンを `coord_pkg::edge_scoreboard::measured.cp_gain.zero` と書きましたが、例は `__vlAnonCG_measured.cp_gain.zero` を期待しています。また、ビンの名前をキー `B` に書きましたが、もう 1 つの例はキー `bin` を読みます。ビンとそのヒットは、そろっていました。1 つ目の例の 23 個のビンは、すべてヒットしています。Verilator 5.054 の変更履歴には、実行時の登録の仕組みなど、カバーグループについての変更が並んでいます。つまり、2 件の失敗は、カウントではなく、カバレッジのファイルの形から来ています。題材が指定する Verilator 5.052 では、同じマシンで 8 件すべてが合格し、カバレッジのファイルには、この 2 件が期待する名前とキー（`__vlAnonCG_measured.cp_gain.zero`、`bin`）がありました。題材の `2a9aa2f` での夜間のジョブは、2026-11-28 には環境の準備の段階で止まり、次の 2026-11-30 の実行では、題材が固定する Verilator 5.052 で 8 件が合格しました（[実行](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46328789139)）。
- 2026-12-01 に、`--job-timeout 900 --command-timeout 70 --child-timeout 900` で書いた 166 件のテストが、同じオプションの `tools/run_regression.py --list` のジョブと一致する。ツールが `command_timeout` から渡す `--timeout 70.0` を含めて比べた。これらのオプションがないときは、そのランナーの既定でのジョブと一致する。題材の夜間のジョブのオプション `--examples uvm --profile nightly --command-timeout 60 --child-timeout 7200 --build-timeout 600` では、8 件の UVM のテストが、同じようにそのジョブと一致する。
- 2026-12-01 に、`--examples spice` の 7 件のテストが、同じ例について `tools/run_regression.py --list` が出すジョブと一致する。smoke のプロファイルと、題材の夜間のジョブのオプションの両方で確かめた。`2a9aa2f` での 2026-11-30 の夜間の実行では、7 件とも合格している（[実行](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46328789139)）。ここでは実行していない。
- 2026-12-13 に、`--examples formal` の 27 件のテストの名前、スクリプト、引数が、`7293e38` で `tools/run_regression.py --suite formal --profile smoke --list` が出すジョブから `local-liveness` を除いたものと、`{formal_python}` と `{rdl_python}` をそのジョブの Python とすれば同じでした。27 件すべてを、題材の固定版の YoWASP の道具で、Linux（x86-64）、Python 3.13 で動かし、すべて合格しました（[M8 の受入](../../docs/notes/m8-formal-proposal.ja.md#受入の記録)）。
- 単体テスト：`python3 -m unittest discover -s tests`。

## 保存済みログから名前付き目標を照合する

固定した題材で保存した Icarus Verilog の回帰を使います。`plan.json`、`results.jsonl` と試行のディレクトリを持つ場所を指定します。本リポジトリで kirimasim-regress をインストールしてから実行します。

```sh
.venv/bin/python examples/lsi-verification-handbook/check_log_goals.py \
    --regression out/l2/regression --corpus ../lsi-verification-handbook
```

保存済みのケース記録を変換し、合格した機能テストのログを読みます。到達・未達の目標をランナーが保存した集計と構成ごとに比べます。結果は JSON で出力し、差分または未対応のソースがあれば終了コード 1 を返します。[M3a の検証記録](../../docs/PLAN.ja.md#レビューの記録)
