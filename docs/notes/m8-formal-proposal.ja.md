# M8 のフォーマル検証の結果の提案

[English](m8-formal-proposal.md) · [設計計画](../PLAN.ja.md) · [ランナースクリプトのテスト](../PLAN.ja.md#ランナースクリプトのテスト)

状態：承認済み、実装済み（「受入の記録」を参照）。2026-12-12 に `3d72b5d` で書きました。lsi-verification-handbook は `7293e38` を読みました。

2026-12-13 に保守者は、`55e3ba3` のこの提案を推奨案のとおり承認しました。

## 目的

2026-12-11 に保守者は、検証計画、その回帰、その報告書が、シミュレーションと並べてフォーマル検証を扱えるようにする提案を求めました。項目ごとに、シミュレーション、フォーマル検証、その両方のどれで確かめるかはチームが決めます。報告書は、それぞれが何を見つけたかを示します。

- ツール自身は何も証明しません。プロパティには SBY、等価性には EQY という、オープンソースのフォーマルツールをランナースクリプトの中で動かします。ツールはシミュレータや SPICE と同じように、その結果を集め、判定し、報告します（「対象外」を参照）。
- 一部だけの結果は合格ではありません。UNKNOWN、時間切れ、トレースの欠落は、今の部分的な実行と同じく合格に数えません（「何を合格に数え、何を数えないか」を参照）。
- 反例は、そのトレースと一緒に試行に残します。人が Surfer で開き、シミュレータで再生できるようにするためです。
- カバレッジの除外は、あとで、その点に到達できないことを示したフォーマルの結果を指せるようにします。

## 今あるもの

- 計画がフォーマルツールの名前を出すのは 2 か所です。除外の例（`evidence = "formal/ctl_default.sby"`）と「対象外」で、後者は、あるポイントに到達できないことを示すのを、ツールの外のフォーマルツールに任せています。
- ランナースクリプトのテストは、今でもフォーマルのランナーを動かし、その終了コードと JUnit ファイルで判定できます。ただし、試行ごとに判定が 1 つあるだけで、深さ、モード、結果の種類は分かりません。
- `7293e38` の lsi-verification-handbook には、種類が `formal` の例が 28 個登録されています。`tools/run_regression.py --suite formal --list` は 28 個のジョブを出します。`local-fifo-formal` に構成が 2 つあり、`local-compositional-tasks` は子として動くためです。固定した道具は `yowasp-yosys==0.70.0.0.post1259`（SBY、smtbmc、witness のコマンドも含む）、`yowasp-runtime==1.96`、`wasmtime==47.0.1`、`z3-solver==4.15.3.0` です。`local-liveness` だけは、確認済みの OSS CAD Suite が要ります。
- handbook の共通ランナー（`examples/local-formal-common/runner.py`）は、下の規則に近い判定をすでにしています。prove には PASS と帰納法の完了が、BMC には深さまでの主張が、cover にはすべての目標が、変異には自分のアサーションの FAIL とトレースが要り、UNKNOWN と TIMEOUT は失敗です。`summary.json`、`coverage.json`、`junit.xml` を書きます。

## 確かめたこと

2026-12-12 に、Linux（x86-64）、CPU 2 個、Python 3.13 で、handbook の固定版の道具を、どちらのリポジトリの外にもある仮想環境に入れて確かめました。

- `examples/local-equivalence/run.py` は 16 タスクすべてに 17 秒で合格しました。その `summary.json` には、タスクごとに、モード、結果、SBY の状態、assert・assume・cover の一覧、トレース、コマンド、終了コードがあります。
- SBY の終了コードは、PASS で 0、FAIL で 2 でした。タスクの `status` ファイルの 1 行目は `PASS 0 0` または `FAIL 2 0` で、その横に空のファイル `PASS` または `FAIL` がありました。各タスクには、独自の JUnit ファイル `task.xml` と `status.sqlite` もありました。
- 失敗した BMC のタスクは、`engine_0/` に `trace.vcd`、`trace.yw`、`trace_tb.v` を残しました。`trace_tb.v` は、反例を設計に入力する Verilog のテストベンチです。
- `yowasp-sby --statusfmt jsonl <task>` は、プロパティごとに JSON を 1 行出しました。名前、ソースの位置、種類、状態、モード、エンジン、深さと、FAIL ならトレースがあります。
- `yowasp-sby --version` は `unknown SBY version` と出しました。handbook は、SBY を固定版の YoWASP のパッケージで識別しています。
- 手で書き、どちらのリポジトリの外にも置いた試験用の計画で、28 ジョブのうち 27 ジョブを、ランナースクリプトのテストとして `-j 2` で動かしました。27 ジョブすべてが 21 分で合格し、どの判定も、ランナーの `summary.json` の `success` と一致しました。要約には 512 タスクがありました。21 ジョブは、タスクごとにモードと結果を出します。prove が 84、BMC が 248、cover が 52 タスクです。FIFO の 2 ジョブは、同じ項目をモードなしで出します。`local-compositional-formal`、`local-lec-netlist`、`local-register-formal`、`local-riscv-formal` は、タスクごとに ID、状態、詳細だけを出します。回帰はジョブごとに 1 つの判定を示しただけで、これらのタスクについては何も示しませんでした。
- 2026-12-12 に `pip` は `yowasp-eqy` というパッケージを見つけませんでした。EQY は動かしていません。

## 選択肢

1. フォーマルの結果の意味をどこで決めるか。
   - (a) 測定値（M7）と同じく、ランナーが書くマニフェスト。道具を知っているランナーが、自分の `out/` に `formal.json` を書き、計画は規則で各チェックを判定します。これがおすすめです。ツールを特定のフォーマルツールやその版に縛らず、ツールに新しい依存が要らず、題材のランナーはもうそのデータを持っています。
   - (b) SBY 専用のアダプタ。ツールが `.sby` ファイルを動かし、`status` と `--statusfmt jsonl` を読みます。SBY の文書が全部は説明していない出力にツールを縛り、このリポジトリのチェックに SBY が要ります。ランナーなしで `.sby` ファイルを持つチーム向けに、あとで提案できます。
   - (c) 変えない。ランナーの JUnit だけが証跡のままです。報告書は、証明と有界の検査、UNKNOWN と失敗を区別できません。
2. 有界の結果が規則を満たせるか。おすすめは、規則が許し、最小の深さ（`min_depth`）を書いたときだけです。既定では証明だけを受け入れます。
3. 報告書のどこにチェックを出すか。おすすめは、M7 のシート `Measurements` と同じく、チェックごとに 1 行のシート `Formal` です。結果のシートに列を足すと、チェックの数だけ列が増えます。
4. フォーマルの結果を指すカバレッジの除外。おすすめは、M8 には入れないことです。根拠は自由な文のままにし、保存した回帰のチェックを指せるようにするのは、あとの提案にします。

## おすすめの指定方法

ランナーのテストに `formal = { manifest = "formal.json", rules = [...] }` を書きます。パスは試行の `out/` からの相対です。`rules` を省くと、どのチェックも判定せずに記録します。Excel と CSV では、列 `Measurements` と同じく、列 `Formal` の 1 つのセルかフィールドに JSON で書きます。

```toml
formal = { manifest = "formal.json", rules = [{ check = "depth4-equivalence-proof/ap_data", expect = ["proven"] }, { check = "depth4-detect-mutation2/ap_data", expect = ["violated"] }, { check = "depth4-scenario-cover/cp_full", expect = ["reached"] }] }
```

- マニフェストは `{"schema":"kirimasim-regress.formal/1","tools":[...],"checks":[...]}` です。道具ごとに名前と版の文字列を書きます。チェックごとに、ファイルの中で一意の名前、種類（`assert`、`cover`、`equivalence`）、モード（`prove`、`bmc`、`cover`、`equivalence`）、状態、モードに深さがあればその深さ、エンジン、秒数、トレースがあれば `out/` からの相対パスを書きます。
- 状態は `proven`、`bounded`（深さまで違反なし）、`violated`、`reached`、`unreached`（深さまでに未到達）、`unknown`、`timeout`、`error` です。ランナーが自分の道具の結果をこれに当てはめます。SBY なら、prove のタスクの PASS は `proven`、BMC のタスクの PASS はその深さ付きの `bounded`、アサーションの FAIL は `violated`、到達した各 cover は `reached` です。
- 規則は、チェックの名前と、受け入れる状態を書きます。`bounded` と `unreached` は、`min_depth` があり、チェックの深さがそれ以上のときだけ受け入れます。`unknown`、`timeout`、`error` は、どの規則も満たしません。`violated` か `reached` を受け入れる規則は、トレースのファイルがあることを求めます。
- 終わったランナーでは、測定値と同じく、ランナー自身の判定を優先します。ランナーが合格なら、規則を満たさないチェックで試行は失敗です。マニフェストがない、または不正、規則が名指しするチェックがマニフェストにない、トレースがない、のどれかはエラーです。
- JUnit は規則ごとの判定を示します。`report` は保存した結果の行からシート `Formal` を書きます。列は、項目、テスト、シード、試行、チェック、種類、モード、状態、深さ、エンジン、道具の版、時間、トレース、規則の判定です。シミュレーションのテストとフォーマルのテストの両方で確かめる項目は、今の複数のテストを持つ項目と同じく、要約に両方を示します。
- VCD のトレースは、失敗したシミュレーションの波形と同じく `view`（M6c）で開きます。マニフェストに `replay` として、SBY が書くテストベンチのような、トレースをシミュレータで再生するコマンドを書けます。M8 では、ツールはそれを記録するだけで、実行しません。
- Slurm のバックエンドは変えません。マニフェストとトレースは `out/` の下のファイルだからです。

## 受入

- 列を JSON、TOML、CSV、両方の言語のワークブックで往復させます。すべての状態を、`min_depth` のある規則とない規則、それより浅い深さ、トレースの欠落、チェックの欠落、不正なマニフェスト、正しいマニフェストを持つランナーの失敗で確かめます。
- 題材を変えないように、handbook のランナーの `summary.json` から `formal.json` を書くスクリプト `examples/lsi-verification-handbook/formal_manifest.py` を足します。handbook の YoWASP の道具で動く 27 ジョブを動かします。タスクごとにモードを出す 21 ジョブでは、シート `Formal` の状態がランナーの結果と一致し、変異のチェックがトレース付きの `violated` で、`-j 1` と `-j 2` で同じ状態になることを確かめます。要約の形が違うほかの 6 ジョブでは、スクリプトは要約にあるものを記録し、受入では判定だけを比べます。
- 同じ計画を M5 の Slurm のバックエンドでも動かし、保存した行から報告書を作り直します。
- EQY は、入れ方が決まるまで待ちます。入れたら、このリポジトリで書く小さな等価性の例で、等価な組が `proven`、等価でない組が `violated` になることを確かめます。

## 承認後に計画で変わること

- 「SPICE によるアナログシミュレーション」の後に、上の指定方法を書いた節「フォーマル検証」を足します。
- 「マイルストーン」に M8 の行を足し、上の受入を終了条件にします。
- 「対象外」の「あるポイントに到達できないことを示すこと」を、次に変えます。プロパティをツール自身が証明すること。フォーマルツールはランナースクリプトの中で動き、ツールはその結果を判定して報告します（M8）。
- 「この計画に必要な承認」の 5 に、フォーマルのマニフェストとその規則の形式を足します。

## この提案に必要な承認

1. 選択肢 1 の (a)、(b)、(c) のどれにするかと、選択肢 2、3、4 への答え。
2. 列とシートの名前 `Formal` と、スキーマ名 `kirimasim-regress.formal/1`。
3. lsi-verification-handbook を変える代わりに、題材のための変換スクリプトをこのリポジトリに置くこと。handbook を変えるには保守者の許可が要ります（AGENTS.md）。
4. 受入の実行に使う道具。handbook の固定版の YoWASP のパッケージを、リポジトリの外に入れます。ツールにもその CI にも依存として入れません。CI のテストは手で書いた小さなマニフェストを使います。L2 の GitLab Runner に入れるのは環境の変更なので、保守者の判断を待ちます。
5. EQY の入れ方。OSS CAD Suite、ソースからのビルド、パッケージが出るのを待つ、のどれか。題材の等価性の例は SBY で動くので、おすすめは最初の等価性の検証が要るときに決めることです。

## 未確認

- UNKNOWN、TIMEOUT、ERROR のときの SBY の終了コード。リファレンスには、予期しない結果は 0 以外の戻り値になるとしか書かれておらず、0 と 2 だけを見ました。それぞれの状態で終わるタスクで確かめます。
- `status` ファイルの 2 つ目と 3 つ目のフィールドの意味。SBY の文書かリリースノートで確かめます。
- EQY の終了コード。出力ディレクトリの文書には、ファイル `PASS` と `FAIL`、分割と戦略ごとの `status` ファイル（最初の語が PASS、UNKNOWN、FAIL、ERROR）が書かれています。EQY は動かしていません。
- OSS CAD Suite が EQY を含むか、また同梱物のライセンス。そのリリースのページで確かめます。
- Z3 以外にチームが使うかもしれないソルバー（Yices、Bitwuzla、Boolector、ABC）のライセンス。パッケージのメタデータでは、`yowasp-yosys` と `yowasp-runtime` が ISC、`wasmtime` が Apache-2.0 WITH LLVM-exception、`z3-solver` が MIT でした。使う前にそれぞれの配布元で確かめます。
- OSS CAD Suite が要る `local-liveness` は動かしていません。

## 受入の記録

2026-12-13 に、Linux（x86-64）、CPU 2 個、Python 3.13 で実装を動かしました。lsi-verification-handbook は `7293e38` で、その固定版の道具を、どちらのリポジトリの外にもある仮想環境に入れました。`yowasp-yosys==0.70.0.0.post1259`、`yowasp-runtime==1.96`、`wasmtime==47.0.1`、`z3-solver==4.15.3.0` と、`local-register-formal` のための `systemrdl-compiler==1.30.1` です。`make_plan.py --examples formal` は 26 例の 27 件のテストを書き、これは 2026-12-12 の試行と同じジョブでした。各テストは `formal_manifest.py` を通して動きました。

- `-j 2` では、27 件すべてが 26 分で合格し、どの判定もランナーの `summary.json` の `success` と一致しました。21 ジョブが 384 のチェックを書きました。proven が 84、bounded が 14、violated が 234、reached が 43、unreached が 9 です。どの状態も、要約のタスクのモードと結果に一致し、226 の変異のタスクはすべて、トレースが実在する violated のチェックでした。ほかの 6 ジョブはチェックのないマニフェストを書き、シート `Formal` はそれぞれに 1 行を示しました。
- `-j 1` では、27 件すべてが 42 分で合格し、384 のチェックはどれも `-j 2` と同じ状態でした。どちらの報告書も保存した行から再生成できました。
- `local-equivalence` に規則を付けた 3 件のテストの計画は、1 を返しました。JUnit は合格 1 件、不合格 1 件、エラー 1 件を、規則ごとのプロパティ付きで記録しました。証明、変異の違反、到達した cover、`min_depth` 12 の未到達の cover は合格でした。同じ cover に `min_depth` 20 を求めると不合格になり、マニフェストにないチェックへの規則はエラーになりました。報告書のシート `Formal` も、同じ判定と詳細を示しました。
- `view --waveform out/<trace>` は、保存した試行の中の変異の VCD のトレースを選びました。ここでは Surfer を起動していません。
- 自動テストは、JSON、TOML、CSV、両方の言語のワークブックでの計画の列、計画が拒む規則、ツールが拒むマニフェスト、`min_depth` のある規則とない規則に対する各状態、トレースの欠落、チェックの欠落、不正なマニフェスト、正しいマニフェストを持つランナーの失敗、マニフェストを消したあとの報告書の再生成、変換スクリプト、計画の生成器を確かめます。

動かしていないもの：M5 の Slurm のバックエンドでの同じ計画（保守者のノードが要ります）、OSS CAD Suite が要る `local-liveness`、入れ方が決まるまで待つ EQY。

## 確かめた資料

- `.sby` 形式の SBY リファレンス（モード、深さ、`expect`、`timeout`）：https://yosyshq.readthedocs.io/projects/sby/en/latest/reference.html
- SBY のコマンドライン（状態データベース、`--statusfmt`）：https://yosyshq.readthedocs.io/projects/sby/en/latest/usage.html
- SBY のライセンス（ISC）：https://yosyshq.readthedocs.io/projects/sby/en/latest/license.html
- EQY の文書と出力ディレクトリ：https://yosyshq.readthedocs.io/projects/eqy/en/latest/ と https://yosyshq.readthedocs.io/projects/eqy/en/latest/outdir.html
- EQY のライセンス（ISC）：https://yosyshq.readthedocs.io/projects/eqy/en/latest/license.html
- `7293e38` の lsi-verification-handbook：`examples/local-formal-common/README.md`、`examples/local-fifo-formal/tools-requirements.txt`、`tools/regressions.json`、`tools/run_regression.py`。
