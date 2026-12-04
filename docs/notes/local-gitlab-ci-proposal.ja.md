# GitLab と GitLab Runner で回帰を手元で実行する段階の提案

[English](local-gitlab-ci-proposal.md) · [設計計画](../PLAN.ja.md)

英語版を正本とします。2026-11-29 に、保守者が A 案（M1e の後、M2 の前に L1・L2 を置く）と、GitHub を正本にした 2 リモート運用を承認しました。2026-11-30 に、下記のスケジューラとの役割分担も承認しました。[計画に反映した完了条件](../PLAN.ja.md#マイルストーン)

## 目的

P10 に関わる回帰を、手元の CPU コアを使って `run -j N` で流します。比較元の smoke ジョブでは 139 例が 166 構成に展開されました。題材は `2a9aa2f`、kirimasim は `6b45c57` で、ビルド込みで 39 分 19 秒かかり、1 構成が不合格でした。M1e 以降、この規模の回帰を繰り返します。GitLab Runner が CI ジョブを起動し、その中で kirimasim-regress が各テストを並列に実行します。手元で実測した時間に合わせて CI の上限を決められ、ホスト型 CI の時間制限に左右されずに回帰を流せます。[受入用の題材](../PLAN.ja.md#受入用の題材) · [比較元の CI 記録][smoke]

公開するコミットの正本は GitHub に置きます。手元の GitLab サーバーには、M1 から `results.jsonl`、JUnit、ログを残し、M2 から `report.xlsx` も残します。M4 ではコミットとシードを特定して過去の回帰と比較できます。[回帰の出力](../PLAN.ja.md#回帰の出力)

## GitLab とクラスタのスケジューラ

GitLab CI はプッシュやスケジュールを契機に、いつ、どの回帰を起動するかを決め、テストレポートと成果物を残します。shell executor の Runner は、条件に合う CI ジョブを設定した並列数まで実行します。この上限では、複数の計算機の空きコア、メモリ、ライセンスの残数は追跡できません。Slurm や LSF のようなクラスタのスケジューラは、資源要求を待ち行列に入れ、優先度や利用者間の公平な配分を考慮して計算ノードを選びます。[パイプラインの起動][pipelines] · [Runner の並列数][concurrency] · [Slurm のスケジューリング][schedule]

回帰全体を GitLab の 1 ジョブにし、`kirimasim-regress run` を 1 回起動する案です。1 台ではツールのジョブプールが `-j N` で指定した CPU の枠内でテストを割り振ります。複数台では M5 のバックエンドがスケジューラに投入します。どちらも試行番号の付与、実行ごとの判定、カバレッジの集計、結果ファイルの作成はツールが担当します。[実行](../PLAN.ja.md#実行)

![CI の役割分担。GitLab の 1 ジョブが回帰を起動し、ローカルのジョブプールか Slurm 経由でテストを実行する。どちらも回帰ツールが判定し、GitLab が結果を公開する。](../images/ci-scheduling.ja.svg)

Jacamar CI v0.32.0 は GitLab のカスタム executor から Slurm に CI ジョブを直接投入できます。ライセンスは Apache-2.0 OR MIT です。回帰全体をクラスタに送る使い方もできますが、CI の外でも同じコマンドを使えるよう、投入は M5 のバックエンドに持たせる案です。テストや種ごとに GitLab のジョブを作ると、再試行、判定、カバレッジの管理が GitLab とツールに分かれます。[Jacamar の executor][jac-exec] · [リリース][jac-rel] · [ライセンス][jac-license]

## 段階を入れる位置

| 選択肢 | 利点 | 費用・制約 |
| --- | --- | --- |
| A · M1e の後、M2 の前（おすすめ） | M1 の実行コマンド、JUnit、ジョブごとの比較元がそろう。受入と同じ回帰をすぐに手元で再実行し、結果を残せる。 | Excel 報告書に取り掛かる前に、導入と運用の工数が増える。 |
| B · M0 の CI と同時 | 短いテストで、早くから OS や CI の差を見つけられる。 | 回帰の実行コマンドと JUnit 出力はまだない。長い回帰が動く前から、M0 で 2 つの CI を保守することになる。 |
| C · M3 以降 | カバレッジ付き回帰の実測値でマシンの容量を決められる。 | M1e と M2 の長い回帰を繰り返す期間に、手元の CI に履歴が残らない。 |

保守者は A 案を選び、段階名を L、その内訳を L1・L2 と決めました。M2〜M6 は従来の番号で追えます。

## GitHub と GitLab に同じコミットを置く方法

| 方法 | 正本と費用 | 運用上の利点・制約 |
| --- | --- | --- |
| 開発マシンから 2 つのリモートへプッシュする（おすすめ） | 正本は GitHub。通常の Git のプッシュは Free で使え、ミラーのサービスも要らない。 | 受け入れたコミットを先に GitHub へ送り、同じ SHA を手元の GitLab のブランチへ送る。片方だけ成功することがある。[Git のリモート][git] |
| GitLab が GitHub からプルミラーする | 正本は GitHub。プルミラーの資料にある通常の対象は Premium と Ultimate。Self-Managed EE Free にも、登録機能を有効にし、Service Ping で利用データを送ることでリポジトリミラーを利用する方法がある。 | 定期取得の分だけ反映が遅れる。ミラーの更新で CI を起動する設定と確認が必要。登録機能を採用するなら、対象の環境で動作を確かめる。[プルミラー][pull] · [登録機能][regfeatures] |
| GitLab が GitHub へプッシュミラーする | プッシュミラーは Free で使える。変更を受け入れる上流は GitLab になる。 | GitLab に GitHub への書き込み権限が要る。GitHub にも直接書くとブランチが分岐しうる。採用には正本の変更が伴う。[プッシュミラー][push] |

おすすめは、失敗した側だけ再送できるように、別々の名前のリモートを使う方法です。GitHub への反映後、両方の `main` の SHA と GitLab パイプラインの SHA を照合します。GitLab が止まっていれば未反映の SHA を控え、復旧後に再送します。履歴が分岐していれば内容を調べてから更新します。1 つのリモートに複数のプッシュ先を設定する方法でも、2 か所の更新を一括で成功・失敗させることはできません。

## 費用・エディション・Free で使える機能

Self-Managed Free のサブスクリプション料金は無料です。マシン、電力、ストレージ、保守の費用は運用側が負担します。GitLab は Free での新規導入にも EE を勧めています。EE は有料契約なしで Free の機能を使え、後から有料機能を有効にできます。CE はオープンソース版で、有料機能を使うときに EE への変換が要ります。GitLab のライセンスには、コアの MIT Expat と、EE 部分の別の利用条件が記されています。GitLab Runner は MIT ライセンスです。このプロジェクトでは両製品を開発用の設備として扱います。[エディションの選び方][ee] · [GitLab のライセンス][license] · [Runner のライセンス][runnerlicense]

確認した版は GitLab EE 19.6.2 と GitLab Runner 19.6.1 です。L2 で使う JUnit テストレポートとダウンロード可能なジョブ成果物は Self-Managed Free で使えます。テストシナリオを管理する別機能「Test Cases」は Ultimate 向けです。JUnit を登録するとテスト結果が表示されます。回帰の失敗を CI ジョブの失敗にも反映させるには、スクリプトが回帰コマンドの終了コードを返す必要があります。[JUnit テストレポート][test] · [ジョブ成果物][art] · [Test Cases][cases]

## マシンと導入方法

| 決めること | おすすめ | 別案と制約 |
| --- | --- | --- |
| GitLab 本体 | 対応する Linux の実機または仮想マシンに EE の Linux パッケージを入れる。必要なサービスがまとまり、OS のパッケージ管理で更新できる。 | 公式 Docker イメージは版を指定してコンテナを入れ替えやすい。コンテナの実行環境、ポート、データ・設定・ログの永続ボリュームも運用する。[Linux パッケージ][pkg] · [Docker での導入][docker] |
| 回帰の executor | 最初は、レビュー済みのコミットを扱う専用機に、このプロジェクト専用の shell executor を置く。ホストに入れた kirimasim、Icarus Verilog、Verilator を呼び出し、Linux で回帰を実行できる。GitLab は shell をメンテナンスモードとしており、ジョブ間の隔離は限定的。 | Docker executor は各ジョブを同じイメージから再現できる。シミュレータを含むイメージの作成と更新が要る。Mac の Linux コンテナで検証する対象は Linux のユーザー環境になる。ツールをイメージ化する際は Linux 向けに再検討する。[shell][shell] · [Docker executor][execdocker] |
| Runner の OS | GitLab 本体は Linux に置く。GitLab Runner は Linux と macOS の両方に導入できる。各 Runner には OS のタグを付ける。 | macOS 版はユーザーの LaunchAgent としてログイン時に起動し、ログアウト時に停止する。L1 の検査を無人で流すときはこの条件を織り込む。[Linux 版 Runner][linux] · [macOS 版 Runner][mac] |

GitLab 19.6.2 の単一サーバーの基準は 8 vCPU、メモリ 16 GB です。メモリが限られる場合の目安として 8 GB も挙げています。ディスクはアプリケーション用の 40 GB、PostgreSQL 用の 5〜12 GB、Gitaly 用の全リポジトリの合計容量以上を足します。さらに成果物、Runner のビルド、バックアップ用の SSD 容量を見積もります。別の低メモリ向け資料は、開発者 5 人まで、各リポジトリ 100 MB 以下を想定しています。Puma の単一プロセス化や Sidekiq の並列度を下げる設定が載っています。並列シミュレーションの容量は別に見積もります。[公式要件][req] · [低メモリ環境の設定][mem]

機材があればサーバーと回帰用マシンを分ける案を勧めます。同居は機材を節約できますが、ビルドや成果物の転送時に CPU、メモリ、ディスク I/O を取り合います。まず同時に流す回帰の CI ジョブを 1 つにし、`-j 1` で最大メモリ、所要時間、成果物の大きさを測ります。GitLab と OS の余力を残して N を増やします。別のマシンでも、複数の CI ジョブが重なる場合はホストごとに枠を決めます。CI ジョブと Runner の時間上限には、回帰の実測時間に終了処理と転送の余裕を加えます。個々のシミュレーションには検証計画の時間制限を適用します。[Runner の時間制限][timeout]

## 運用と公開リポジトリの方針

- バックアップ。データベース、リポジトリ、ローカルに置いた成果物を含むアプリケーションのバックアップを定期的に取ります。設定と秘密情報は別途保護し、Runner の設定も保存します。外部オブジェクトストレージを使う場合は個別にバックアップします。保護したコピーを別の機器に置き、同じ版・エディションへの復元と、過去の回帰結果の取り出しを試します。[保存対象][backup] · [復元の要件][restore]
- 更新。セキュリティ修正を確認し、バックアップを取って停止時間を確保します。必須の中継版を通り、バックグラウンドの移行処理が終わるのを待ちます。Runner も互換性のある系列で更新し、双方のパッチ版を記録して L1 と L2 の smoke 1 回を再確認します。更新、復元練習、ディスク残量の確認を続ける担当が要ります。[更新経路][upgrade]
- 公開する内容。このノートと今後の `.gitlab-ci.yml` に、非公開のパス、マシン名、ホスト名、IP アドレス、人名を記載しません。タグは `linux`、`macos` など一般的な名前にします。手元の GitLab でも、このリポジトリの CI で動かすのはオープンソースのシミュレータだけです。商用シミュレータの出力も原則 2 に従ってコミットしません。[設計の原則](../PLAN.ja.md#原則)
- 認証情報とアクセス。秘密の値は Git、ジョブログ、成果物に残しません。ジョブに必要な秘密は GitLab のマスク済み・保護された CI/CD 変数に置きます。Runner の登録には現行の Runner 認証トークン方式を使います。認証情報は Runner 側の保護された設定に保存し、登録用の変数が要る場合は管理者に限定します。ローカルの shell Runner は保護された参照上のレビュー済みコミットに限定します。フォークなど信頼していないジョブを流さず、外部共有前にログと成果物を確認します。[Runner の登録][reg] · [CI/CD 変数][vars] · [shell executor][shell]

## 承認後に PLAN に加える文案

2026-11-30 に承認された文案です。GitLab の 1 ジョブが回帰を 1 回起動します。ツールはローカルのジョブプールか M5 のバックエンドでテストと種を割り振り、試行記録、判定、結果を管理します。

### マイルストーン

次の 2 段階は承認され、計画の M1e と M2 の間に入りました。どちらも実装はこれからです。[マイルストーン](../PLAN.ja.md#マイルストーン)

| マイルストーン | 内容 | 完了条件 |
| --- | --- | --- |
| L1 · ローカル CI | Linux に GitLab EE Free を導入する。プロジェクト用の Linux・macOS Runner を登録する。M0 の `unittest` と lint を、GitHub CI と同じコマンド・同じ対応 Python 版で実行する。 | 公開した同一コミットについて、OS ごとに GitHub と GitLab の SHA と M0 の検査結果が一致する。GitLab で意図的に失敗する検査がジョブの失敗になり、修正コミットで通ることを確かめる。ツールの版を記録する。 |
| L2 · 手元での受入 | M1e と同じ題材を Linux Runner で Icarus Verilog と kirimasim により実行する。`junit.xml` を `artifacts:reports:junit` で登録し、結果ディレクトリ全体を `artifacts:paths` と `when: always` で残す。M1b の JUnit の確認も、GitLab のジョブで実行する。 | 版、シード、時間制限をそろえ、166 構成すべての判定を比較元と照合する。`-j 1` と `-j N` の判定が一致し、時間切れの実行の子プロセスが残らない。GitLab に表示されたケース数と失敗が保存した JUnit ファイルと一致する。M1b の JUnit の確認では、3 件の試行が表示され、合格した再実行の横に元の不合格が残る。不合格で終了したジョブの終了コードが非ゼロで、取得した成果物から `results.jsonl`、ログ、最初のエラーを確認できる。過去の結果を SHA とパイプライン ID で取り出せる。 |

### この計画に必要な承認

次の 4 件は 2026-11-29 に保守者が承認しました。[計画の承認記録](../PLAN.ja.md#この計画に必要な承認)

1. A の位置、段階の名前、L1・L2 の完了条件を承認する。
2. GitHub と共通の M0 コマンドと手元の M1e 受入ジョブを流すための `.gitlab-ci.yml` を承認する。GitHub の役割は継続する。
3. GitLab EE Free と GitLab Runner を開発用の依存として承認する。確認した基準版はそれぞれ 19.6.2 と 19.6.1。導入前にサポート中のパッチを確認し、実際に使う組み合わせを記録する。
4. 開発マシンから GitHub、GitLab の順にプッシュする方法と、SHA の照合・再送の方針を承認する。

### リスクと未決の点

- CI の結果の食い違い。公開するマージやリリースの判定には GitHub を使い、手元での受入の証跡には GitLab を使う案です。同じ SHA で結果が違えば OS、ツール、シード、時間制限を比較して再実行します。差を説明できるまで L2 の受入は保留します。この方針は保守者が決めます。
- Runner の停止。待機中や中断のジョブは合格の証跡に数えません。対象の SHA を控え、該当 OS の Runner が復旧したときに再実行します。中断した試行も識別できるようにします。
- 版の食い違い。受入の証跡にサーバー、Runner、シミュレータの版を記録します。パッチの適用担当と、smoke の再実行・復元練習の頻度を決めます。
- 履歴と容量。2026-12-02 に、保守者は CI 成果物を 30 日、受入記録の保管を 10 GiB まで、VM の外へのバックアップを週 1 回とする方針を承認しました。L2 でディスクの増え方を測ります。コミットとパイプライン ID で各回帰を識別します。M4 で使う回帰結果は CI 成果物の期限前に、バックアップ対象のローカルストレージへコピーします。M2 で出力が始まったら `report.xlsx` も保存します。[成果物の保持][art]
- 手元での実測。対象機の容量、無理のない N、時間上限、復元時間、登録機能によるプルミラー、対象環境での JUnit 表示までの一連の動作は未確認です。採用した構成で必要な値を L1・L2 で測ります。

## L2 の実行

- 保護されたプロジェクト変数 `KIRIMASIM_REGRESS_L2_INPUTS` は、Linux Runner 上のディレクトリを指します。`2a9aa2f` の `corpus/`、`ca6b8d376` からビルドした `icarus/bin/`、`4f29ce63` からビルドした `kirimasim`、`icarus-reference.json` と `kirimasim-reference.json` を置きます。1 つ目の JSON は、同じ Linux での比較元ランナーの集計です。2 つ目は実行 46333723447 のキャンペーン集計です。[M1e の受入記録](m1e-acceptance.ja.md)
- 既定ブランチで `L2_SIMULATOR` を `icarus` または `kirimasim` にし、`L2_JOBS` に CPU の予算を指定してパイプラインを実行します。`1` と選んだ並列度を別々のパイプラインで実行します。各回で JUnit と `comparison.json` を含む結果ディレクトリ全体を公開します。ジョブは回帰の終了コードを引き継ぎます。判定が食い違えば、回帰が合格してもジョブは失敗します。
- 既定ブランチの通常のパイプラインでは `l2-junit` を開始し、M1b の 3 つの試行とタイムアウト時のプロセス終了を確かめます。JUnit の表示には並列実行を使います。ダウンロードできる成果物には直列と並列の両方の結果が入ります。

## バックアップ復元のリハーサル

2026-12-04 に作成したバックアップ `20261204T014449Z` を、新しい Ubuntu 24.04 arm64 の Lima VM に復元しました。GitLab EE 19.6.2 のパッケージのハッシュは元の VM と一致しました。復元先はバックアップの GitLab シークレットを使い、専用のループバック接続先と VM 内のファイアウォールで動かしました。アプリケーション、データベース、復号の検査が完了し、成果物の整合性検査では 308 件中 0 件の失敗でした。[GitLab の復元手順][restore]

復元先の `main` はバックアップ時点の `9aebdf3` でした。GitLab API でパイプライン 6 のジョブ 39 から、128,256,977 バイトの回帰アーカイブをダウンロードしました。SHA-256 が別途保管していたアーカイブと一致し、ZIP の整合性、`junit.xml`、`results.jsonl` を確認しました。取得後に復元先の一時トークンを失効させました。

## 確かめた資料

確認日は 2026-11-29 です。以下の機能と管理の資料は GitLab EE 19.6.2、Runner の資料は 19.6.1 のタグに固定しました。低メモリ向けの資料は、対応する Linux パッケージのタグです。公開されているエディション・料金の案内には版番号がありません。

- [エディションの選び方][ee] · [料金][price] · [GitLab のライセンス][license] · [Runner のライセンス][runnerlicense]
- [GitLab 19.6 のパッチリリース][release] · [Runner 19.6.1 の変更履歴][rrelease]
- [Git のリモート][git] · [プルミラー][pull] · [プッシュミラー][push] · [登録機能と Service Ping][regfeatures] · [GitHub との連携とプルミラー][githubci]
- [JUnit レポート][test] · [成果物と有効期限][art] · [Test Cases の対象プラン][cases]
- [単一サーバーの要件][req] · [低メモリ環境の設定（19.6.2+ee.0）][mem] · [Linux パッケージ][pkg] · [Docker での導入][docker]
- [Linux の Runner][linux] · [macOS の Runner][mac] · [shell executor][shell] · [Docker executor][execdocker]
- [Runner の認証][reg] · [CI/CD 変数][vars] · [Runner の時間制限][timeout]
- [バックアップ対象][backup] · [復元要件][restore] · [必須の中継版][upgrade]
- [kirimasim 8310cb83 の P10 計画][p10] · [題材 2a9aa2f の選択規則][corpus] · [kirimasim 6b45c57 の比較元 smoke ジョブ][smoke]

- GitLab EE 19.6.2 の[パイプライン][pipelines]、Runner 19.6.1 の[並列数の設定][concurrency]。Jacamar CI の [v0.32.0 リリース][jac-rel]、[同じタグのライセンス][jac-license]、[executor の手引き][jac-exec]（版の表示なし）。Slurm [26.11 のスケジューリング概要][schedule]。

[ee]: https://about.gitlab.com/gitlab-community-edition/
[price]: https://about.gitlab.com/pricing/
[license]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/LICENSE
[runnerlicense]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/LICENSE
[release]: https://docs.gitlab.com/releases/19/gitlab-19-6-released/
[rrelease]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/CHANGELOG.md
[git]: https://git-scm.com/docs/git-remote
[pull]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/user/project/repository/mirror/pull.md
[push]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/user/project/repository/mirror/push.md
[regfeatures]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/settings/usage_statistics.md#registration-features-program
[githubci]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/ci_cd_for_external_repos/github_integration.md
[test]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/testing/unit_test_reports.md
[art]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/jobs/job_artifacts.md
[cases]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/test_cases/_index.md
[req]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/requirements.md
[mem]: https://gitlab.com/gitlab-org/omnibus-gitlab/-/blob/19.6.2+ee.0/doc/settings/memory_constrained_envs.md
[pkg]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/package/_index.md
[docker]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/install/docker/installation.md
[linux]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/install/linux-repository.md
[mac]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/install/osx.md
[shell]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/shell.md
[execdocker]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/docker.md
[reg]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/runners/new_creation_workflow.md
[vars]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/variables/_index.md
[timeout]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/runners/configure_runners.md
[backup]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/backup_restore/backup_gitlab.md
[restore]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/administration/backup_restore/restore_gitlab.md
[upgrade]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/update/upgrade_paths.md
[p10]: https://github.com/kurochan001/kirimasim/blob/8310cb83/docs/notes/p10-regression-outputs-plan.md
[corpus]: https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/tools/run_kirimasim_examples.py
[smoke]: https://github.com/kurochan001/lsi-verification-method/actions/runs/46202819967

[pipelines]: https://gitlab.com/gitlab-org/gitlab/-/blob/v19.6.2-ee/doc/ci/pipelines/_index.md
[concurrency]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/configuration/advanced-configuration.md
[schedule]: https://slurm.schedmd.com/overview.html
[jac-exec]: https://ecp-ci.gitlab.io/docs/admin/jacamar/executors.html
[jac-rel]: https://gitlab.com/ecp-ci/jacamar-ci/-/releases/v0.32.0
[jac-license]: https://gitlab.com/ecp-ci/jacamar-ci/-/blob/v0.32.0/LICENSE
