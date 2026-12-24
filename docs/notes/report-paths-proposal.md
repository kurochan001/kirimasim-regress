# Proposal for the paths in the summary and the report

[日本語](report-paths-proposal.ja.md) · [Design plan](../PLAN.md#outputs-of-a-regression) · [Review of 2026-12-24](review-2026-12-24.md#f6-absolute-paths-in-the-results)

Status: approved and implemented (see "Acceptance record"). Written on 2026-12-24 at `cf0532e`. It answers F6 of the review.

On 2026-12-24 the maintainer approved this proposal at `979e2f0` with its recommended choices.

## Purpose

`summary.md`, `junit.xml` and the Excel report are made to be shared: in CI, in a shared folder, by mail. Today they hold the commands with absolute paths. On a person's machine these contain the user name and the way the disk is laid out. The rules of the plan ask for relative paths, and the plan names the commands as an exception since the review.

## Evidence checked

Ubuntu 24.04 (x86-64), Python 3.13, kirimasim 0.7.1. The names of the recommended choices were tried by a script outside this repository on five saved regressions with 2,011 commands: the corpus lsi-verification-handbook twice (166 and 231 runs), kirimasim-tests (1,391), a regression of kirimasim-uvm-template (217) and a small plan with planted failures (6).

| Checked | Result |
| --- | --- |
| Commands with the user name | All 2,011. With the names `{root}` and `{out}` alone still all, as the interpreter and the simulator lie in the home directory. With all the names of choice 2 none |
| Absolute paths in the five `summary.md` | 5,450 before, none after |
| The Excel report of the small plan | 14 of 166 cells with text had the user name, none after |
| Error messages | A script that prints a path in its error brings it into `summary.md`, `junit.xml` and the report |
| Logs | All 166 logs of the handbook held absolute paths, as its runners print them. The logs are evidence, and the tool does not change them |
| A recorded command, pasted into a shell | It wrote over `result.json` of the saved attempt, as `--result` names that file. The evidence of the regression was changed |
| Readers of the records | kirimasim-vscode (`fcfb55b`) and kirimasim-uvm-template (`1f7377a`) accept `kirimasim-regress.results/1` alone. kirimasim-vscode shows the field `command`. Neither runs it |
| Settings in `regression.json` | A relative path of the configuration file is saved as an absolute one. The plan says that it is written as it stands in the file |

Nothing in this tool reads the field `command` back to run it. `run --rerun` makes the commands anew from the plan.

![On the left are the records: results.jsonl, regression.json, the logs and the files of the simulator stay exact. On the right are the texts that the tool writes for people: summary.md, junit.xml and the Excel report. There names stand for paths. Below is one command before and after.](../images/report-path-names.svg)

## Choices

1. Where names stand for paths.
   - (a) Nowhere. The text of the plan says what the files hold.
   - (b) In the files that the tool writes for people: `summary.md`, `junit.xml` and the Excel report. The records stay exact. This is the recommendation.
   - (c) In `results.jsonl` as well. The meaning of `command` changes, so the schema gets the number 2, and both readers above refuse it until they are changed. The logs in the same directory hold the paths all the same.
2. Which names.
   - (a) `{root}`, the root of the plan, and `{out}`, the directory of the regression.
   - (b) These two, the names under `[paths]` in the configuration, such as `{uvm_home}`, and `~` for the home directory of the person who ran the regression. This is the recommendation, as (a) leaves the user name in every command.
3. Error messages that come from a log.
   - (a) As in the log.
   - (b) With the same names. This is the recommendation. The log and `results.jsonl` keep the message as it was.
4. How `report` knows the paths later, when the directory may have been moved or copied.
   - (a) `regression.json` gets a field `places` with `root`, `out` and `home`. The paths of the configuration are in `settings` already. This is the recommendation.
   - (b) Each row of `results.jsonl` gets the finished text beside the command. This saves each command twice.
   - (c) `report` gets options for the paths. A person has to know them.
5. How a person repeats a run from the summary.
   - (a) One line above the failed runs explains the names and gives the command `kirimasim-regress run --rerun {out} --root {root} --test <test> --out <new directory>`. This is the recommendation. It writes into a new directory, while the recorded command writes into the old one.
   - (b) A new command prints the exact command of one attempt. It would also invite people to write over the evidence.
6. A project that uses the names `root` or `out` under `[paths]`.
   - (a) They become reserved, as `name`, `value`, `path` and `seed` are, and the check of the configuration refuses them. This is the recommendation. No configuration file of the regressions above uses them.
   - (b) They stay allowed, and `{root}` can mean two things in one report.

## Details of the recommended choices

- A name stands for the longest path that fits and ends at the end of a component. `/home/user/ip2` does not become `{root}2` when the root is `/home/user/ip`. A path inside a longer one, such as `/mnt/home/user/ip`, stays. `-I/home/user/ip/inc` becomes `-I{root}/inc`.
- The names go into the finished text, after the words have been quoted for the shell. Braces that no shell expands make a pasted command fail with a clear message instead of writing somewhere.
- The command for `view` in the report names the directory as `{out}` too.
- The sheet `Regression summary` explains the names once. The heading `Rerun command` and the field `rerun_command` of a report template keep their names.
- A path that lies outside the root, the regression, the paths of the configuration and the home directory stays as it is, such as `/opt/tools/bin/vvp`.
- A regression saved before the change has no `places`. Its report stays as it is today.
- What a command prints to the terminal, and every `--json` output, stays exact: `run`, `run --list`, `triage`, `seeds` and `diff`.
- `regression.json` gets three more absolute paths. The records, the logs and the files of the simulators are the place where such paths remain, and the plan and the FAQ say so. To publish a whole directory without a user name, run the regression as a CI user.

## Left out

- Cleaning the logs or the files of the simulators. They are evidence, with a SHA-256 in some records.
- A switch for the old form. `results.jsonl` has the exact words of each command.

## What changes in the plan

- "Outputs of a regression": the rule on paths names the two kinds of files, the names and the field `places`. The sentence on paths of the configuration is corrected.
- "Settings of an environment": `root` and `out` are reserved.
- "Report": the names, and the explanation on the summary sheet.
- The FAQ gets the question which files hold a user name.

## Steps after the approval

1. The names in the three files, `places`, the reserved names and the line above the failed runs, with tests: each rule above, a moved directory, an older regression, and names in all three files.
2. The check on saved regressions again with the finished code. No user name is left in the three files, and `results.jsonl` has the same bytes as before.
3. The plan, the FAQ, this note with its record, and the handoff.

## Not confirmed

- macOS, whose home directories lie under `/Users`, and WSL2, where a project can lie under `/mnt/c/Users/<name>`. There `{root}` covers the project, but `~` is another directory, so a tool elsewhere under `/mnt/c/Users/<name>` keeps its path. Check one regression on each.
- How CI systems that compare failure messages between runs take the changed text of `junit.xml`. The first run after the change can show a known failure as a new one.
- A report template of a team that reads the field `rerun_command` by a macro. The text changes there too.

## Acceptance record

Implemented on 2026-12-24 in `84029e6`, and checked on Ubuntu 24.04 (x86-64) with Python 3.13 and kirimasim 0.7.1. The two larger regressions ran again with the finished code.

| Checked | Result |
| --- | --- |
| kirimasim-tests with a wrong setting, 1,391 failing tests | No user name in `summary.md`, `junit.xml` and the 20,984 texts of the Excel report. `results.jsonl` has it in every line |
| lsi-verification-handbook with planted bugs, 231 failing runs | The same, with 3,782 texts in the report |
| `results.jsonl` before and after, for one plan | Every field but the times is equal. `regression.json` has the new field `places` alone |
| A regression moved to another directory, one without `places`, and damaged places | Unit tests. The report of the moved one is the same, and the older one keeps its paths |
| A copy of the plan workbook, and the report template of this repository | Unit test. Both have the names |
| The command that `summary.md` shows | Unit test. It repeats the failure, and no file of the earlier regression changes |
| The reader of kirimasim-vscode (`fcfb55b`) | It opens a regression with the new field |

Details that the proposal left open, and how they were settled:

- The names go into all of `summary.md` and all sheets that the tool adds, so also into messages about coverage and measurements. The cells of the plan's own workbook stay as they are.
- A path is known in two forms: as it was given, and with its links resolved. On macOS `/tmp` is such a link.
- The names are explained only where at least one is used.

Not checked: macOS, WSL2, and a CI system that compares failure messages between runs. The first of them is covered by the CI of this repository as far as the unit tests go.
