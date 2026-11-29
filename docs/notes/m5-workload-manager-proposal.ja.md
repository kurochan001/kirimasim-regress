# M5 で使う無料のワークロードマネージャーの提案

[English（正本）](m5-workload-manager-proposal.md) · [設計計画](../PLAN.ja.md#マイルストーン) · [GitLab とクラスタのスケジューラ](local-gitlab-ci-proposal.ja.md#gitlab-とクラスタのスケジューラ)

## 決定事項

2026-11-29 に、保守者が M5 に Slurm を採用しました。プロジェクトの回帰は Linux で実行します。macOS は単体テストや lint などの開発用の検査に使います。導入する版、バックエンドの設計、受入条件は M4 の後に決めます。

GitLab CI の 1 ジョブが回帰全体を起動します。開発者は GitLab の外でも同じコマンドを使えます。回帰ツールがビルド、テスト、種を選び、ローカルのジョブプールかクラスタのバックエンドが実行先を割り振ります。判定、試行番号、カバレッジはツールが管理します。[実行](../PLAN.ja.md#実行)

## 4 候補でできること

以下は 2026-11-29 に公式文書で確認した内容です。「無料」は、必須のソフトウェア利用料がないことを指します。計算機、運用、任意のサポートには費用がかかる場合があります。3 番目の表の最終列には、LSF に慣れたチームにとっての移行のしやすさについて、今回の見立ても記しました。処理性能は測定していません。

### 費用、動作環境、リリース

| 候補 | ライセンスとサポート | Linux、macOS、1 台での試験 | 確認できた最新の公開リリース |
| --- | --- | --- | --- |
| [Slurm](#slurm-refs) | GPL-2.0-or-later。無料。SchedMD は有償サポートを提供します。 | Linux は試験対象です。公式の対応環境表では、現在 macOS では動作しません。試験では Linux 1 台に制御と実行のデーモンを置けます。 | 26.11.0、2026-11-24 |
| [HTCondor](#condor-refs) | Apache-2.0。無料。コミュニティの支援と有償サポート契約があります。 | 26.0.1 LTS の手引きは Linux と macOS 13 以降を挙げています。すべての役割を 1 台に置けます。一般ユーザー権限での導入では資源制限が弱くなります。 | 機能リリース 26.1.0、LTS 26.0.1。ともに 2026-11-12 |
| [OpenPBS](#pbs-refs) | AGPL-3.0-or-later。無料。商用版は PBS Professional です。コミュニティ版そのものを対象にした有償契約は未確認です。 | Linux のパッケージがあります。導入文書には MacPorts を使う macOS の手順と、1 台で試すためサーバー上で実行デーモンを有効にする手順があります。現行 macOS のパッケージとサポート範囲は未確認です。 | v23.06.06、2023-06-07。既定ブランチには 2026 年 4 月にも更新記録があります。これはリリース日とは別です。 |
| [Flux](#flux-refs) | flux-core と flux-sched はともに LGPL-3.0 を明記しています。無料。公開のサポート窓口があります。この 2 製品の有償契約は未確認です。 | Linux。単一ユーザー用インスタンスなら 1 台で割り振りと実行ができます。FAQ は Mac では Docker を案内しています。調査した 2 製品の組み合わせでの macOS ネイティブ対応は未確認です。 | flux-core v0.91.0 は 2026-11-03、flux-sched v0.57.0 は 2026-11-05 |

NVIDIA は 2025-12-15 に SchedMD の買収を発表し、ベンダーに依存しないオープンソースでの配布を続けると表明しました。26.11.0 のライセンス表記は GPL v2 以降です。調査したリリースで、この許諾に変更は見つかりませんでした。[NVIDIA の発表][nvidia] · [26.11.0 のライセンス表記][slic]

### ジョブ配列、同時実行数、資源

| 候補 | 一括投入と同時実行数 | CPU、メモリ、数に限りのある資源 |
| --- | --- | --- |
| [Slurm](#slurm-refs) | 例えば `--array=0-15%4` は、一つの配列のうち最大 4 要素を同時に実行します。同一配列の初期の資源要求は共通です。 | `--cpus-per-task`、`--mem`、`--licenses`。管理者がトークンの総数を設定します。外部のライセンスサーバーとの同期は別途必要です。 |
| [HTCondor](#condor-refs) | 一つの投入ファイルで複数のプロセスを待ち行列に入れます。必要に応じてジョブを生成するとき、`max_materialize` は待機分も含む生成済み件数の上限です。名前付きの同時実行制限でプール全体の実行数も制限できます。 | `request_cpus`、`request_memory` と、サイトが定義する `concurrency_limits` で、外部の有限資源も指定できます。 |
| [OpenPBS](#pbs-refs) | `qsub -J 1-16%4` は同時に走るサブジョブを 4 件までにします。 | 選択する資源の単位ごとに `ncpus` と `mem` を要求します。サーバー単位の消費型資源を定義し、ジョブ全体で必要なフローティングライセンスを数えられます。 |
| [Flux](#flux-refs) | `flux submit --cc` と `flux bulksubmit` は複数の個別ジョブを投入します。Slurm の `%N` と同じ投入単位の並列上限は未確認です。子インスタンスに割り当てた資源で、この一群が使える総量を制限できます。 | タスクあたりのコア数を指定できます。Fluxion は資源グラフを使い、ジョブ仕様にはメモリの記述例があります。この版の組み合わせで RAM を予約し、共有のライセンス残数を管理する CLI 手順は未確認です。 |

### ジョブの操作と回帰への適性

| 候補 | CLI による時間制限、取消、最終結果の取得 | 大量の短いジョブ、LSF からの移行 |
| --- | --- | --- |
| [Slurm](#slurm-refs) | `sbatch --time` で投入し、`squeue` で監視、`scancel` で取り消します。会計を有効にすると、`sacct` で配列要素ごとの状態、終了コード、シグナルを取得できます。 | 配列で投入回数を減らせます。スケジューラと会計の処理量は調整と実測が必要です。パーティション、資源要求、ジョブ ID は、LSF のキュー、`bsub` の指定、ジョブ ID に対応づけやすいと考えます。 |
| [HTCondor](#condor-refs) | `condor_submit`、`condor_q`、`condor_rm` を使い、終了後は `condor_history` で `ExitCode` またはシグナルの属性を読みます。`allowed_execute_duration` 超過は保留になります。終了コードがなければ保留理由を読みます。 | 多数の独立ジョブ向けです。手引きは、秒単位のジョブでは起動の負担が大きいため、分から時間単位の実行が効率的と説明しています。LSF 利用者には投入ファイル、ClassAd、条件照合による割り当ての習得が必要です。 |
| [OpenPBS](#pbs-refs) | `qsub -l walltime=...`、`qstat`、`qdel` を使います。履歴を有効にすると、完了したサブジョブを `qstat -xf` で指定して `Exit_status` を取得できます。 | バッチキュー、資源要求、配列の番号は LSF に近い仕組みです。配列で同種の構成を繰り返せます。この回帰の最短テストでの起動時間は未確認です。 |
| [Flux](#flux-refs) | `flux submit --time-limit`、`flux jobs`、`flux cancel` を使います。終了記録の保持中は `flux jobs` で `returncode` と結果を読めます。 | FAQ は、大量の短いジョブを子インスタンス内で一括投入する方法を勧めています。LSF 利用者にはインスタンスの入れ子が新しい概念になります。 |

## おすすめとバックエンドの境界

選定時に調べた版は Slurm 26.11.0 です。配列の同時実行数、CPU・メモリの要求、共有トークン、配列要素ごとの会計を公式 CLI で扱えます。キューの考え方も LSF に近いものです。クラスタの受入では Linux 上でローカルのジョブプールと Slurm を比較します。[Slurm の対応環境][sos] · [LSF の共有資源][lsf]

比較時の次点は macOS のネイティブワーカーに対応する HTCondor 26.0.1 LTS でした。1 台で導入でき、独立ジョブを扱える点が開発に合います。手引きでは、ごく短いジョブの起動に伴う負担も挙げています。[HTCondor の導入][hos] · [ジョブの長さについての手引き][hshort]

共通の要求には、コマンドの引数列、作業ディレクトリ、必要な資源、期限を持たせます。投入時には、呼び出し側が中身を解釈しない識別子を返します。バックエンドは CLI で監視、取消、結果取得を行います。外部コマンドは引数の配列で起動し、ライブラリのリンクやバインディングの import は行いません。ツールに新しい Python パッケージは不要です。設計には公式文書と、受入時に取るコマンド出力を使います。クリーンルームの規則に従い、候補のソースコードは読みません。LSF は商用のため、このリポジトリでは導入も試験もしません。原則 2 のアダプターと同様に、利用者は同じインターフェースで LSF 用バックエンドを手元で実装できます。試験のトークンにはすべて模擬の資源を使います。[設計の原則](../PLAN.ja.md#原則) · [IBM の LSF バッチジョブ][lsfbatch]

## ローカル実行と Slurm の対応

| 計画の概念 | Slurm での実現案 |
| --- | --- |
| CPU の枠とビルド | 各試行が 1 コアなら、16 試行を並列数 4 で回す `-j 4` は `--array=0-15%4` です。各要素が同じ C コアを使う配列には C コアずつ要求し、同時数を `floor(N/C)` にします。初版では資源要求の異なるグループを順に流し、配列間の合計が N を超えることを防ぎます。C が N を超えたらエラーにします。ビルドも同じ枠を使い、1 回だけ実行し、成功後に依存テストを開始します。 |
| 識別子と保存先 | 投入前に項目、テスト、種、試行番号を確定し、配列の添字との対応を保存します。Slurm の配列 ID と要素 ID も記録します。全ノードから同じ計画ルート、ビルド、書き込み可能な結果ディレクトリが見える必要があります。各試行は自分の `runs/<test>/<seed>/attempt-<n>/` だけに書きます。回帰を起動した側が `results.jsonl`、JUnit、カバレッジを集約します。初版は自動再投入を無効にし、再起動で同じ試行が上書きされるのを防ぎます。 |
| 期限と取消 | ジョブ全体の時間はワーカーの実行開始から測り、キューの待ち時間は別に記録します。`command_timeout` は個々の子コマンドに適用します。ワーカーが正確な期限を守り、正常終了用のシグナルを 1 回送り、猶予後に残った子孫を強制終了します。Slurm の `--time` は外側の上限とし、終了処理の余裕を加えて分単位で切り上げます。中断時は追加投入を止め、待機中の要素を取り消し、実行中の要素に終了を要求します。識別子を保持し、終端状態と cgroup の後始末を確認してから枠を返します。`scancel` の成功だけでは後始末の完了は分かりません。 |
| 完了順に依存しない結果 | 記録のキーを計画上の識別子と試行番号にします。ジョブ ID や終了順はキーにしません。診断の再実行の横に元の失敗を残します。M4 の探索は各ラウンドが終わってから一定の順序で集約し、次の種を導きます。時刻やスケジューラの ID を除いて、実行ごとの判定を比較します。 |
| 終了の根拠 | 配列の要素ごとに、ワーカーの記録と `sacct` の状態、終了コード、シグナルを照合します。下表のとおり、既存の判定分類を使います。 |

### Slurm で実行した試行の判定案

| 回帰を起動した側で確認できたこと | 判定または次の処理 |
| --- | --- |
| 割り当てが完了し、ワーカーの実行結果がある。 | 計画の合格条件で判定する。割り当てが完了しても、テストが不合格になることはある。 |
| 試行が制限時間に達した。 | タイムアウト。 |
| 利用者が回帰全体を中断した。 | 未実行。理由は `interrupted`。 |
| ノードが停止した、または回帰の外からジョブが取り消された。 | エラー。前者の理由は `node_failure`、後者は `external_cancel`。 |
| ジョブの会計記録をまだ取得できない。 | 一定時間だけ取り直す。それでも記録がなければ、理由 `accounting_unavailable` のエラーとする。 |

ノードを確認できない場合は、後始末が未確認であることを記録し、回帰は未完了とします。

例えば `sbatch --parsable` で識別子を保存し、`squeue` で稼働中の要素を監視し、終了後に `sacct --parsable2` で `JobID,State,ExitCode` を読みます。配列の識別子、会計項目、時間の粒度、cgroup でのプロセス追跡は Slurm の文書で確認しました。上の終了処理と分類は設計案です。M5 で、新しいセッションを作る子プロセスを使って確かめます。[配列][sarray] · [投入][ssub] · [会計][sacct] · [取消][scancel] · [ジョブの状態][sstate] · [cgroup][scgroup]

## M4 の後に行う受入試験

1. 使い捨ての Linux VM に、制御デーモン、実行デーモン 1 個、認証、SlurmDBD とそのデータベースを置きます。ジョブ会計と cgroup のプロセス追跡を有効にします。投入側と実行側が同じ入力と試行ディレクトリを参照できるようにし、正確な版を記録します。必要な cgroup の委譲とサービスの起動・終了を扱える場合は、コンテナでも試せます。[Slurm の管理手引き][sadmin]
2. 同じ小さな計画をローカルと Slurm で `-j 1` と `-j N` の両方で流します。一致試験の計画は各試行 1 コアとし、共通ビルド、模擬トークン、合格と失敗の種、短い期限、波形付きの再実行を入れ、終了順を変えます。別の試験で、1 コアと複数コアの要求を混ぜ、どちらも実行できる N で比較します。N より大きい要求は投入前に拒否されることも確かめます。M4 の比較ではマスター種とラウンド数の予算を固定し、どちらのバックエンドにも十分な時間を与えます。同じテストの判定と理由、M4 の探索ラウンドと種ごとの履歴が一致し、試行ディレクトリが分かれ、実測した使用量が N コアとトークンの上限を守ることを完了条件とします。
3. 待機中の要素を取り消し、新しいセッションの子を持つ実行を中断し、別のジョブでは期限を超えさせます。独立した実行では、Slurm がノードの応答待ちを打ち切るまで計算ノードを停止します。要素ごとの終了コードとシグナルの記録、ノード障害の分類、復旧後に子孫が残らないこと、部分結果の整合を確かめます。インフラ固有の試験はローカルとの一致試験と区別して記録します。
4. GitHub が提供する標準の Ubuntu VM では管理者権限を使えます。信頼済みのローカル GitLab shell Runner からは、専用の Linux 試験 VM を起動するか、その VM 上で実行する案です。この構成そのものが各 CI で動くかは未確認です。まず会計、cgroup の委譲、終了処理を確認します。条件がそろわなければ、ホスト型 CI は CLI 出力の固定データで試験し、実機での受入は専用 VM で行い、同じコミットに結果を対応づけます。[GitHub Runner の環境][gh] · [GitLab の shell executor][gl]

## 承認を求める項目と未決の点

| 保守者に求める判断 | リスクと必要な確認 |
| --- | --- |
| Slurm は採用済み。M4 の後にサポート中のパッチを調べ、受入に使うサーバーとクライアントの版を記録する。 | 会計記録の保持期間、出力項目、状態フラグは版やサイトによって異なります。基準版を固定し、更新後に出力の読み取りと記録の欠落を再試験します。 |
| M4 の後で CLI だけのバックエンド、資源の対応、既存の判定分類と理由の案を承認する。 | 共有パス、権限、結果を途中状態で見せない保存方法、ワーカーや起動側が停止した後の復旧を確認します。投入の負担と、資源要求をまとめることによる稼働率の変化を測ります。 |
| 回帰は Linux で実行し、開発用の検査は Linux と macOS で行う。 | Linux VM または CI の資源が足り、子孫の終了を検査できるかを確認します。 |

## 承認後に PLAN に加える文案

PLAN にはスケジューラの採用を記録しました。以下の詳しい完了条件は、M4 の後に審議する文案です。

| マイルストーン | 内容 | 完了条件 |
| --- | --- | --- |
| M5 | M4 の後に最初のクラスタ用バックエンドを計画する。ビルドと試行を任意の Slurm CLI バックエンドで分散し、ローカルのジョブプールを比較基準にする。 | Linux 1 台で同じ計画を実行し、`-j 1` と `-j N` でローカルと種ごとの判定が一致する。CPU とトークンの上限、期限超過と中断時の後始末、ノード障害の報告、試行ごとの記録の保存を確認する。 |

## 確かめた資料

確認日は 2026-11-29 です。リリースとライセンスのリンクで調査基準の版を示します。系列単位の手引きや版番号がない文書は下記に明記しました。比較に使ったのは公式文書です。

<a id="slurm-refs"></a>

### Slurm 26.11.0

- [リリース][srel]、[ライセンス表記][slic]、[FAQ と有償サポート][sfaq]。以下のオンライン手引きは 26.11 系列が対象です。
- [対応環境][sos]、[1 台での運用と会計][sadmin]、[配列][sarray]、[sbatch の資源・時間指定][ssub]、[ライセンストークン][slicenses]、[スループット][sthrough]。
- [会計項目][sacct]、[scancel の動作][scancel]、[状態][sstate]、[プロセスの追跡][scgroup]。[NVIDIA の買収発表、2025-12-15][nvidia]。

<a id="condor-refs"></a>

### HTCondor 26.0.1 LTS と 26.1.0

- [リリース一覧][hrel]、[ライセンス][hlic]、[有償契約][hpaid]（プロジェクトのページには版番号なし）。[26.0.1 の対応環境と 1 台での導入][hos]。
- 26.0.1 の手引きで[投入の指定と上限][hjdl]、[投入][hsubcli]、[キュー][hqcli]、[取消][hrmcli]、[履歴][hhistory]、[ジョブの属性とシグナル][hattrs]、[短いジョブ][hshort]を確認しました。

<a id="pbs-refs"></a>

### OpenPBS v23.06.06

- [リリースと Linux ビルド][prel]、[確認日までの既定ブランチの更新記録][pactivity]、[ライセンス][plic]、[コミュニティ版と商用版][pread]、[1 台構成と macOS の導入文書][pinst]。
- 同じタグの手引きで [qsub と配列][psub]、[qstat の完了ジョブ][pstat]、[qdel][pdel]、[終了属性][pattr]、[組み込み資源とカスタム資源][pres]を確認しました。

<a id="flux-refs"></a>

### flux-core v0.91.0 と flux-sched v0.57.0

- [リリース日][frel]、[タグの flux-core ライセンス][fcore]、[タグの flux-sched ライセンス][fsched]、[タグの取消コマンド][fcancel]。
- パッチ版の表示がないオンライン文書で、[サポート][fsup]、[Mac と短いジョブ][ffaq]、[単一ユーザーのインスタンス][fstart]、[一括投入と時間制限][fsub]、[状態と終了コード][fjobs]、[Fluxion の資源][fgraph]、[ジョブ仕様 RFC 14][frfc]を確認しました。

### LSF と CI の環境

- IBM Support の[バッチ投入][lsfbatch]と IBM Cloud の[共有ライセンス][lsf]（両ページにはパッチ版の表示なし）。[GitHub 提供 Runner の仕様][gh]（版番号なし）と [GitLab Runner 19.6.1 の shell executor][gl]。

[srel]: https://github.com/SchedMD/slurm/releases/tag/slurm-26-11-0-1
[slic]: https://github.com/SchedMD/slurm/blob/slurm-26-11-0-1/DISCLAIMER
[sfaq]: https://slurm.schedmd.com/faq.html
[sos]: https://slurm.schedmd.com/platforms.html
[sadmin]: https://slurm.schedmd.com/quickstart_admin.html
[sarray]: https://slurm.schedmd.com/job_array.html
[ssub]: https://slurm.schedmd.com/sbatch.html
[slicenses]: https://slurm.schedmd.com/licenses.html
[sthrough]: https://slurm.schedmd.com/high_throughput.html
[sacct]: https://slurm.schedmd.com/sacct.html
[scancel]: https://slurm.schedmd.com/scancel.html
[sstate]: https://slurm.schedmd.com/job_state_codes.html
[scgroup]: https://slurm.schedmd.com/cgroups.html
[nvidia]: https://blogs.nvidia.com/blog/nvidia-acquires-schedmd/
[hrel]: https://htcondor.org/
[hlic]: https://htcondor.org/license.html
[hpaid]: https://htcondor.org/htcondor-support/
[hos]: https://htcondor.readthedocs.io/en/26.0/getting-htcondor/
[hjdl]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/htcondor-jdl.rst
[hsubcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_submit.rst
[hqcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_q.rst
[hrmcli]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_rm.rst
[hhistory]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/man-pages/condor_history.rst
[hattrs]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/classad-attributes/job-classad-attributes.rst
[hshort]: https://github.com/htcondor/htcondor/blob/v26.0.1/docs/users-manual/running-a-job-steps.rst
[prel]: https://github.com/openpbs/openpbs/releases/tag/v23.06.06
[pactivity]: https://api.github.com/repos/openpbs/openpbs/commits?per_page=1&until=2026-11-29T00:00:00Z
[plic]: https://github.com/openpbs/openpbs/blob/v23.06.06/LICENSE
[pread]: https://github.com/openpbs/openpbs/blob/v23.06.06/README.md
[pinst]: https://github.com/openpbs/openpbs/blob/v23.06.06/INSTALL
[psub]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qsub.1B
[pstat]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qstat.1B
[pdel]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/qdel.1B
[pattr]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/pbs_job_attributes.7B
[pres]: https://github.com/openpbs/openpbs/blob/v23.06.06/doc/man1/pbs_resources.7B
[frel]: https://flux-framework.org/releases/
[fcore]: https://github.com/flux-framework/flux-core/blob/v0.91.0/README.md
[fsched]: https://github.com/flux-framework/flux-sched/blob/v0.57.0/README.md
[fsup]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/guide/support.html
[ffaq]: https://flux-framework.readthedocs.io/en/latest/faqs.html
[fstart]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/guide/start.html
[fsub]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-bulksubmit.html
[fjobs]: https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-jobs.html
[fcancel]: https://github.com/flux-framework/flux-core/blob/v0.91.0/doc/man1/flux-cancel.rst
[fgraph]: https://flux-framework.readthedocs.io/en/latest/guides/learning_guide.html
[frfc]: https://flux-framework.readthedocs.io/projects/flux-rfc/en/latest/spec_14.html
[lsfbatch]: https://www.ibm.com/support/pages/node/7286338
[lsf]: https://cloud.ibm.com/docs/hpc-ibm-spectrumlsf?topic=hpc-ibm-spectrumlsf-license-scheduler-overview
[gh]: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
[gl]: https://gitlab.com/gitlab-org/gitlab-runner/-/blob/v19.6.1/docs/executors/shell.md
