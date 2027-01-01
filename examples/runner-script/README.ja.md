# 手元のランナースクリプトをつなぐ

[English](README.md) · [計画](plan.toml) · [ランナー](check.py) · [入力と判定](../../docs/PLAN.ja.md#ランナースクリプトのテスト)

開発版をインストールし、リポジトリのルートで次を実行します。出力先には新しいディレクトリ名を使います。必要なものは Python と回帰ツールです。

```sh
kirimasim-regress plan validate examples/runner-script/plan.toml
kirimasim-regress run examples/runner-script/plan.toml --out out/queue -j 1
kirimasim-regress triage out/queue
```

計画の検査は 0、回帰は意図どおり 1 を返します。バーストの長さは 1 から 8、キューの空きは 7 個です。ランナーは長さを調べ、1 行表示して終了します。計画では `PASS ` で始まる行も合格の条件です。

| 種 | ランナーの終了コード | 初回の判定 | `out/queue` からのログの位置 |
| ---: | ---: | --- | --- |
| 7 | 0 | `pass` | `runs/burst/7/attempt-1/output.log` |
| 8 | 1 | `fail` | `runs/burst/8/attempt-1/output.log` |

`triage` は 0 を返し、1 件の失敗を 1 グループにまとめます。`ERROR: burst of 8 exceeds 7 free slots` が目印です。`results.jsonl` で 2 件の種、コマンド、終了コード、判定を比べます。各バーストを判定するのはランナーです。回帰ツールは試行を保存し、計画を判定します。

手元のチェッカーで試すときは、2 ファイルを自分のディレクトリに複製します。`check.py` の検査を入れ替えるか、`script` に自分のランナーを指定します。引数を `seed_arg`、合格の規則を `pass.require` に合わせます。連携を調べるときは合格と不合格を 1 件ずつ残します。各テストには `script` と `build` のどちらかを指定します。

ビルドに `simulator = "example_tool"` を書いてそのビルドを選ぶと、`no adapter` を理由とする `error` になります。上の例では設定ファイルにシミュレータを記入する必要はありません。

## 失敗側も CI で回収する

[2 分割のコマンド](../../docs/notes/regression-shards-proposal.ja.md#macos-と-ubuntu-の間で転送する)で一方に種 7、他方に種 8 を割り当てます。失敗側の出力も残します。この例の結合は全件受領しても 1 を返します。両方の分割番号を確認し、結合した結果から種 8 を再実行します。
