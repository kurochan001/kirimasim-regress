# lsi-verification-method の検証例を回帰として使う

[English](README.md)

`make_plan.py` は、[lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) の検証例のうち、Icarus Verilog だけを使うものについて、kirimasim-regress の計画を書きます。選び方はそのリポジトリの `tools/run_kirimasim_examples.py` と同じで、構成ごとに 1 つのテストにします。これが M1 の受入用の題材です（[計画](../../docs/PLAN.ja.md#受入用の題材)）。

```sh
git clone https://github.com/kurochan001/lsi-verification-method ../lsi-verification-method
git -C ../lsi-verification-method switch --detach 2a9aa2f
python3 examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-verification-method --out lsi-smoke.json
# 139 examples, 166 tests -> lsi-smoke.json
```

計画は、ツールが作る計画の形式である JSON で書きます。`--out` を `.toml` で終えると、同じ計画を TOML で書きます。`--profile nightly` と `--seed N` で、登録表でプロファイルに対応すると宣言したランナーに渡すプロファイルと種を選びます（既定はそのリポジトリと同じ smoke と 17）。計画には、元のコミットと `tools/regressions.json` の SHA-256 を記録します。Git の管理情報を含まないコピーでは、コミット欄は空になります。登録表が変わったら計画を作り直してください。M1e の前に、この生成スクリプトは、同じ計画を M1a で決める一般的な配置のブックとしても書くようにします。受入をブックの計画からも行うためです。

生成した計画のスクリプトパスは、題材のチェックアウトを基準とします。この例のように計画ファイルをチェックアウトの外に書く場合、M1 の実行コマンドには `--root ../lsi-verification-method` を指定します。

## 計画に書くもの

計画の形は、[計画](../../docs/PLAN.ja.md#検証計画)のスキーマの案に従います。下の表の `plan`、`item`、`test` は、TOML ではそれぞれ `[plan]`、`[[item]]`、`[[item.test]]` のテーブルです。`plan` の下のキーのうち `name` 以外は、この生成スクリプトのものです。スキーマに残すかどうかは、M1a の提案で決めます。

| キー | 内容 |
| --- | --- |
| `plan.name` | この題材の計画の決まった名前 |
| `plan.profile`、`plan.seed` | 計画を作ったときの `--profile` と `--seed`。プロファイルに対応するランナーのテストでは、`args` にも入る |
| `plan.source` | 計画の元。`repository`、`commit`（Git の管理情報がなければ空）、`registry`、`registry_sha256` |
| `item.id`、`item.title` | 例の `id` と、登録表にあればその `summary` |
| `test.name` | `tools/run_regression.py` のジョブの名前。例の `id` に、行列のキーごとの `-<key><value>` を続けたもの |
| `test.script`、`test.args` | 題材のチェックアウトを基準にしたランナースクリプトのパスと、その引数 |
| `test.out_arg`、`test.junit` | ツールは `--out` の後に新しい出力先を渡し、ランナーはそこに `junit.xml` を書く |
| `test.timeout_arg` | `--timeout`。ツールは、計画の `command_timeout` をこれで渡す |
| `test.pass.exit_codes` | `[0]` |

## 比較元の CI と照合するには

lsi-verification-method のワークフロー「Kirimasim latest」が、kirimasim の比較元です。その smoke ジョブは `tools/run_kirimasim_examples.py --profile smoke --seed 17 --jobs 2 --command-timeout 60 --job-timeout 900` を実行します。このスクリプトは、`tools/run_regression.py` に `--job-timeout 900`、`--command-timeout 70`（60 秒に 5 秒の余裕を 2 回足したもの）、`--child-timeout 900` を渡します。Icarus Verilog では、M1e が `tools/run_regression.py` を自分で実行します。[2a9aa2f のワークフロー](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/.github/workflows/kirimasim.yml)

- ツールの `timeout` は `--job-timeout` に、`command_timeout` は `--command-timeout` にあたります。照合するときは、どちらも比較元と同じ値にします。
- 計画には、`--child-timeout` を渡すフィールドがありません。これを受け取るのは `local-regression-report` だけで、その既定は 600 秒です。M1e でこれに比較元と同じ値をどう渡すかは、決まっていません。
- 決まった kirimasim のコミットでの比較元の実行は、ワークフローを手で起動して作ります。そのリポジトリへの書き込みの権限が要ります。`commit` を空にすると、最新の main を使います。実行は、起動したブランチの題材を使います。2026-11-29 の時点では `2a9aa2f` です。

```sh
gh workflow run kirimasim.yml -R kurochan001/lsi-verification-method -f commit=<40-hex kirimasim commit>
```

## 確かめたこと（2026-11-29）

- 166 件のテストの名前、スクリプト、引数が、lsi-verification-method `2a9aa2f` で同じ 139 例について `tools/run_regression.py --suite simulation --profile smoke --list` が出すジョブと一致する。
- 2 件のテストを、Linux（x86-64）、Python 3.13、Icarus Verilog 12.0 で手で実行した。`local-apb-wait0` と `local-fifo-depth3-width8` は、どちらも終了コード 0 で終わり、6 つのテストケースを持ち失敗のない `junit.xml` を書いた。残りの 164 件は、ここでは実行していない。
- 単体テスト：`python3 -m unittest discover -s tests`。

kirimasim-regress 自体はまだ実装していないので、ここには計画を実行するものはありません。これは、M1 を受け入れるときの入力です。
