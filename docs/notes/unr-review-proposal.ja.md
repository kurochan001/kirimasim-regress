# kirimasim のカバレッジと UNR の除外に関する提案

2026-12-18 · [開発計画](../PLAN.ja.md) · [UNR の要求 G1・G2](https://github.com/kurochan001/kirimasim-unr/blob/main/docs/development-priorities.ja.md)

## 取り扱いの選択

M8 の結果を参考資料として残し、除外は従来どおり人が計画に記入する方法と、さらに証拠の有効性も回帰時に照合する方法があります。後者を推奨します。古い証明を別の設計に適用する事故を検出できます。

## M3 と M8 で確認すること

1. M3b・M3c では [kirimasim `caab657b` の出力仕様](https://github.com/kurochan001/kirimasim/blob/caab657b873dd7238a643f0e3f887c5943a5c87f/docs/spec/ASSERTION_COVERAGE_SPEC.ja.md)に沿って、同じ設計・測定条件の合格した本実行だけをまとめ、点ごとの合計を検算します。元のカウンターを保ち、シミュレータごとに分けます。
2. G1 では M8 の `kirimasim-regress.formal/1` を維持します。`unreached` は指定深さまでの未達です。フォーマルの到達例を本実行のヒットに加えず、到達不能の証明も除外の承認と分けます。
3. G2 では `review-candidates.json` の `PENDING` を参考に、人が計画に記入した除外だけを照合します。ビルド・測定点・理由・根拠・承認者を確認します。RTL、仮定、測定定義や検証器の版が変わった場合、証拠が欠けた場合、実際にヒットした場合は適用を止め、再確認を求めます。

## 受け入れ試験と未決事項

[UNR の C05](https://github.com/kurochan001/kirimasim-unr/blob/main/docs/acceptance.ja.md) で、生の値は 8/10、候補だけなら 8/10、未達 1 点の承認後は 8/9、承認失効後は 8/10 とします。除外前後の件数を併記し、保存した結果から報告書を再生成しても一致することを確かめます。

点の識別子と証拠のハッシュを既存の除外欄だけで照合できるかは未確認です。実出力を使い、同じ行の別の分岐と改変した証拠で誤適用がないかを調べます。形式の変更が必要なら別途提案します。
