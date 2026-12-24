# ランナースクリプトなしで kirimasim のカバレッジを取る

[English](README.md)

この[計画](plan.toml)は、小さな [FIFO](fifo.sv) とその[テストベンチ](tb.sv)を kirimasim に直接渡します。目標は 5 つです。カバーグループ 1 つ、cover 文 1 つと、設計の行、分岐、式です。ランナースクリプトもマニフェストもありません。kirimasim 0.7.1 以降が必要です。`PATH` に置くか、[設定](../../docs/PLAN.ja.md#環境ごとの設定)の `simulator.kirimasim.command` で指定します。

リポジトリのルートで実行します。

```sh
kirimasim-regress run examples/fifo-coverage/plan.toml --out out/fifo --coverage
```

シード 1 から 3 の 3 回の実行は合格しますが、目標が 3 つ残ります。FIFO が一度も満杯にならなかったからです。コマンドは終了コード 1 で終わり、足りないものは `out/fifo/summary.md` に出ます。

```sh
kirimasim-regress run examples/fifo-coverage/plan.toml --out out/fifo-goals \
  --coverage --until-goals --random-seeds --master-seed 7
kirimasim-regress seeds out/fifo-goals
```

![上の段は、計画の目標から始まり、すべての目標に届くか予算が尽きるまでシードのラウンドを重ねる流れ。この例では 5 つの目標のうち、ラウンド 1 から 3 の後で 2 つ、4 の後で 4 つ、5 の後で 5 つに届き、15 回の実行で終わる。](../../docs/images/coverage-rounds.ja.svg)

kirimasim 0.7.1 では、5 回目のラウンド、合わせて 15 回の実行で最後の目標に届きます。`seeds` は、そのうち同じ点に届く 2 回の実行を示します。kirimasim の版が違うと乱数も変わることがあり、ラウンドの数も変わります。

ツールが付けるオプションは `run --list --coverage` で見られます。[ランナーなしのカバレッジ](../../docs/PLAN.ja.md#ランナーなしのカバレッジ)
