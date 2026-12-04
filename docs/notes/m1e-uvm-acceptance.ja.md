# M1e 後の UVM 追加確認

[English](m1e-uvm-acceptance.md) · [計画](../PLAN.ja.md#uvm-での追加の確認)

## 入力

- lsi-verification-method の `2a9aa2f08957180e40279b2d0c47845e77c9c3f2` の UVM シミュレーション例 8 件を、nightly プロファイルとランナーのシード 17 で実行しました。計画の生成では、比較元と同じジョブ 10800 秒、コマンド 60 秒、子ジョブ 7200 秒、ビルド 600 秒の上限を指定しました。
- macOS arm64、Python 3.14.7、Verilator 5.052（`vUNKNOWN-built20261118-ea338be`）を使いました。計画は固定版の Verilator をランナーの検索パスの先頭に置きました。題材の `setup_uvm.py` が SHA-256 を照合し、Accellera UVM 1800.2-2020.3.2 をチェックアウトの外に配置しました。

## 2026-12-04 の結果

- 題材の `tools/run_regression.py` は同じ 8 件を 2 並列で実行し、それぞれの実行、JUnit、構成、ソースのハッシュを検査して `Repository regression: PASS` を返しました。公開済みの nightly の結果とも一致しました。[公開ワークフロー](https://github.com/kurochan001/lsi-verification-method/actions/runs/46328789139)
- `kirimasim-regress run` は `-j 2`、`-j 1` のどちらも 8 件すべて合格しました。例の名前と判定が題材のランナーと一致しました。どちらの JUnit もテスト 8 件、不合格・エラー・スキップは 0 件でした。両方の Excel 報告書を再生成し、8 件を確認しました。
- 設定から `uvm_home` だけを外すと、8 件すべてが設定エラーになりました。コマンドは終了コード 2 を返し、回帰の出力先を作りませんでした。

## 未確認

- Verilator の確認は macOS で行いました。Linux での照合、複数のツールを使う追加例、新しい版の Verilator は別の検査です。二つの並列数での実行は同じコンパイラーキャッシュを使って順に行ったため、時間は並列化による速度の測定には使いません。

## kirimasim の短縮セット

macOS arm64 で、kirimasim-uvm-tests `2e7f084d` の代表 31 件をソースから実行しました。シードは 1 と 73、実行階層は `vm` と `native` で、ビルドごとに 4 並列です。スイートは Accellera UVM 2020.3.1 の `78c06547` を使い、DPI は無効、時間単位と精度は 1 ns / 1 ps です。回帰側の当初の 120 秒上限でコンパイルが終わらなかったため、スイート側の 300 秒上限に合わせ、回帰側を 330 秒にして両ビルドを実行し直しました。

kirimasim `d9d77154` と `90d23767` の Release ビルドは、どちらも 124 試行すべてに合格しました。各判定と入力の SHA-256 は `d9d77154` の同じ入力の既存記録と一致しました。判定は `82056b45` の公開短縮セットとも全件一致しました。JUnit はビルドごとに合格 124 件を記録し、Excel はテストと実行階層の組 62 行に合格した二つのシードを表示しました。[短縮セットの公開結果](https://github.com/kurochan001/kirimasim-uvm-tests/blob/9c1ebf9f/docs/kirimasim-stages.md#december-4-development-short-sets)

## ソースからの照合の中間結果

`90d23767` の照合は、公開された `d9d77154` の中間結果と同じ 1,000 件のテスト名と入力の SHA-256 を使います。スイート `2fee0671` と照合済みの UVM 2020.3.1 でソースから実行し、シミュレータの上限も同じ 900 秒に設定しました。先に完了した 159 件は判定と入力ハッシュがすべて比較元と一致しました。内訳は実行の一致 129 件、期待されたコンパイラーの拒否 3 件、不合格 25 件、未対応 2 件です。[公開された中間結果](https://github.com/kurochan001/kirimasim-uvm-tests/blob/5779c6a5/docs/kirimasim-stages.md#december-4-source-runs)

公開結果には、実行の診断で標準出力に続いて標準エラー出力を調べるように修正した上で再実行した、ファクトリーの一覧の 4 件が含まれます。`90d23767` でも、同じ修正でこの 4 件を再実行し、すべて合格しました。[ランナーの修正](https://github.com/kurochan001/kirimasim-uvm-tests/commit/4f314994)

Mac の IEEE 1800 の全件実行が終わった段階で、6 並列の UVM は先に完了した 159 件を保存し、SIGINT で終了コード 130 を返しました。後片付けは正常でした。同じ計画から残り 841 件を選び、10 並列で実行を始めました。
