# kirimasim-regress が認めているオープンソースツールと用途

[English](OPEN_SOURCE_TOOLS.md) · [README](../README.ja.md) · [AI 開発方針](../AI_POLICY.ja.md)

実行の判定方法は計画で定めます。失敗の分類、再試行、報告書の作成でも元の判定、シード、失敗した試行を残します。

表では最低要件（≥）、固定版、動作確認例を区別します。ツールは記載した用途に限って使います。

| ツール | 認められている用途 | 利用条件と制限 | 根拠 |
| --- | --- | --- | --- |
| kirimasim、Icarus Verilog | 二つの組み込みアダプターで計画を実行します。 | コマンドとシードを記録します。別のランナーを使う場合も、呼び出すツールと入力にプロジェクトの規定が適用されます。 | [README](../README.ja.md) |
| Verilator、kirimasim | 計画の目標に対するカバレッジを読み取ります。 | 対象の合格実行をカバレッジの種類ごとに集計します。実行の判定とは区別します。 | [README](../README.ja.md) |
| Surfer | 最初の失敗位置で波形を開きます。 | 該当する試行の波形を使い、元のログを保持します。 | [README](../README.ja.md) · [寄稿手順](../CONTRIBUTING.ja.md) |
| Python ≥ 3.12、openpyxl、unittest、Ruff | 計画の読み込み、ブック形式の報告書の作成、ランナーの検査に使います。 | 公開例にはサンプルを使い、チームの計画とテンプレートは手元に置きます。 | [pyproject.toml](../pyproject.toml) · [local_ci.py](../tools/local_ci.py) · [README](../README.ja.md) |

## 一覧にない用途とソースコードの扱い

一覧にないツールや用途は、名前、版、目的、根拠にしたい情報を添えて事前に[保守者に確認](https://github.com/kurochan001/kirimasim-regress/issues/new/choose)してください。CI で使用した実績だけで、出力を期待値の根拠にはできません。

ツールの実行許可はソースの閲覧や移植の許可を含みません。どの版でも GPL・LGPL・EUPL のソースは読みません。[商用 EDA ツールの制限と承認手順](../AI_POLICY.ja.md)に従ってください。
