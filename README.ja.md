# kirimasim-regress

[English](README.md)

SystemVerilog の検証のための、回帰テストの実行と報告書の生成を行うツールの計画です。検証計画のテストを並列に実行し、計画の規則で各実行を判定し、結果を利用者が決めた形式の Excel の検証結果報告書と Markdown の要約に書き出します。

状態（2026-11-29）：計画のみで、まだ何も実装していません。[計画](docs/PLAN.ja.md)を参照してください。

- シミュレータは外部のコマンドとして動かし、文書化された出力だけを読むので、どのシミュレータからも独立しています。
- まず [kirimasim](https://github.com/kurochan001/kirimasim) と Icarus Verilog から始め、ほかのシミュレータも使えるアダプターの形にします。
- 会社の報告書のテンプレートや検証計画は利用者の手元に置き、このリポジトリには一般的な見本だけを置きます。

最初の受入用の題材は [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) の検証例です。[`examples/lsi-verification-method`](examples/lsi-verification-method/README.ja.md) が、その 166 構成の計画を書きます。計画は Excel、CSV、TOML、JSON のどれでも書けます（[計画](docs/PLAN.ja.md#検証計画)）。

このリポジトリのライセンスはまだ決まっていません。
