# 回帰テストとしての kirimasim-tests

[English](README.md)

`make_plan.py` は、kirimasim の IEEE 1800 のテストスイート [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) について、テストごとに 1 つのジョブを持つ kirimasim-regress の計画を書きます。ツールが、最初の本当の利用者として kirimasim 自身のスイートを実行するしかたです（[M1e のスイートの提案](../../docs/notes/m1e-suites-proposal.ja.md)）。

```sh
git clone https://github.com/kurochan001/kirimasim-tests ../kirimasim-tests
python3 examples/kirimasim-tests/make_plan.py --suite ../kirimasim-tests --out kirimasim-tests.json
# 79 directories, 22773 tests -> kirimasim-tests.json
```

数は、`974102c` のスイートのものです。

計画は kirimasim のバイナリを `{kirimasim}` と書くので、その場所は環境設定で与えます。

```toml
# kirimasim-regress.toml
[paths]
kirimasim = "/path/to/kirimasim"
```

```sh
kirimasim-regress run kirimasim-tests.json --root ../kirimasim-tests --out kt-run -j 16
```

## 計画の中身

| キー | 内容 |
| --- | --- |
| `plan.source` | `repository`、チェックアウトの `commit`（Git のメタデータがなければ空）、`runner` と `selection` |
| `defaults.timeout` | ジョブごとに `300s`、または `--job-timeout`。ランナー自身のテストごとの上限は 120 秒 |
| `defaults.pass` | 終了コード 0 と、禁止する行 `^KNOWN ` |
| `item.id` | `tests/` の下のテストのディレクトリ。`ch10` や `gen/ch11` |
| `test.name` | `tests/` の下のパスから `.sv` を除き、スラッシュをドットにしたもの。`ch10.test_assign` など。同じファイル名が 2 つのディレクトリにあることがあるため |
| `test.script`、`test.args` | `tools/run_kirimasim.py --kirimasim {kirimasim} tests/<dir>/<test>.sv`。スイートのルートで起動する |

スクリプトは、スイート自身の `tools/run_kirimasim.py` を呼んでテストを選びます。`:type:` が `formal` でない、すべての `tests/**/test_*.sv` です。計画は、ツールが生成する計画の形の JSON です。

## テストの判定

ランナーは、一時ディレクトリで `kirimasim <test>.sv` を実行し、その出力をテストの期待と比べます。テストが一致すれば 0 で終わり、不合格（`FAIL`）か、kirimasim がまだ対応していないものを使う（`UNSUPPORTED`）ときは 1 で終わります。既知の違い、つまり期待出力が別のシミュレータのためだけに記録されたテストは、0 で終わり、`KNOWN` で始まる行を出します。計画はその行を禁止するので、合格には数えられません。各ジョブの出力にはランナーの行が残るので、不合格と未対応を区別できます。

## 夜間の実行との照合

kirimasim-tests は、毎晩 kirimasim のいちばん新しい main で実行し、各テストの結果を、kirimasim のコミットとスイートのコミットとともに、`results` ブランチの `latest/kirimasim.json` に残します。計画のテスト `ch10.test_assign` は、そこでのテスト `ch10/test_assign` です。同じ 2 つのコミットで照合します。スイートをそのスイートのコミットでチェックアウトし、kirimasim をその kirimasim のコミットでビルドします。
