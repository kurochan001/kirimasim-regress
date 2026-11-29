# lsi-verification-method の検証例を回帰として使う

[English](README.md)

`make_plan.py` は、[lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) の検証例のうち、Icarus Verilog だけを使うものについて、kirimasim-regress の計画を書きます。選び方はそのリポジトリの `tools/run_kirimasim_examples.py` と同じで、構成ごとに 1 つのテストにします。これが M1 の受入用の題材です（[計画](../../docs/PLAN.ja.md#受入用の題材)）。

```sh
git clone https://github.com/kurochan001/lsi-verification-method ../lsi-verification-method
git -C ../lsi-verification-method switch --detach 2a9aa2f
python3 examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-verification-method --out lsi-smoke.json
# 139 examples, 166 tests -> lsi-smoke.json   (lsi-verification-method 2a9aa2f)
```

計画は、ツールが作る計画の形式である JSON で書きます。`--out` を `.toml` で終えると、同じ計画を TOML で書きます。`--profile nightly` と `--seed N` で、登録表でプロファイルに対応すると宣言したランナーに渡すプロファイルと種を選びます（既定はそのリポジトリと同じ smoke と 17）。計画には、元のコミットと `tools/regressions.json` の SHA-256 を記録します。Git の管理情報を含まないコピーでは、コミット欄は空になります。登録表が変わったら計画を作り直してください。

生成した計画のスクリプトパスは、題材のチェックアウトを基準とします。この例のように計画ファイルをチェックアウトの外に書く場合、M1 の実行コマンドには `--root ../lsi-verification-method` を指定します。

## 確かめたこと（2026-11-29）

- 166 件のテストの名前、スクリプト、引数が、lsi-verification-method `2a9aa2f` で同じ 139 例について `tools/run_regression.py --suite simulation --profile smoke --list` が出すジョブと一致する。
- 2 件のテストを、Linux（x86-64）、Python 3.13、Icarus Verilog 12.0 で手で実行した。`local-apb-wait0` と `local-fifo-depth3-width8` は、どちらも終了コード 0 で終わり、6 つのテストケースを持ち失敗のない `junit.xml` を書いた。残りの 164 件は、ここでは実行していない。
- 単体テスト：`python3 -m unittest discover -s tests`。

kirimasim-regress 自体はまだ実装していないので、ここには計画を実行するものはありません。これは、M1 を受け入れるときの入力です。
