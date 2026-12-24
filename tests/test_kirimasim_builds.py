# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Coverage of the builds that the plan gives to kirimasim itself: the options, the files and the rounds of seeds.

A small stand-in takes the options of kirimasim and writes its files. No simulator runs.
"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent / "src"), str(TESTS)]
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run import code_coverage, functional_coverage  # noqa: E402
from kirimasim_regress.run import kirimasim_coverage as kc  # noqa: E402

VERSION = "kirimasim 0.7.1 (commit e7a1e0c8ec14)"

STAND_IN = f'''#!{sys.executable}
import sys
sys.path.insert(0, {str(TESTS)!r})
''' + '''
import json
import os
from pathlib import Path

from kirimasim_files import bins, code, cover, document, instance, row, save

args = sys.argv[1:]
if args == ["--version"]:
    print("kirimasim 0.7.1 (commit e7a1e0c8ec14), built with a stand-in")
    raise SystemExit
given = {}
for word in args:
    if word.startswith("--"):
        name, _, value = word.partition("=")
        given.setdefault(name, []).append(value)
result = Path(given["--result"][0])
if "parse" in args:
    result.write_text("{}")
    raise SystemExit
if "+crash" in args:
    os.abort()
seed, bad = int(given["--seed"][0]), "+bad" in args
end = dict(stage="simulation", exit_code=int(bad), first_error=dict(kind="error_task", message="planted") if bad else None)
if "--coverage" not in given or "+silent" in args:
    save(result.parent, {}, "none.json")
    saved = json.loads((result.parent / "none-result.json").read_text())
    saved["files"] = dict(waveforms=[], coverage=[])
else:
    hits = [int(seed % 4 == number) for number in range(4)]
    section = {}
    if "--code-coverage" in given:
        names = dict(line=[("line", "")], branch=[("branch", "true"), ("branch", "false")],
                     fsm=[("fsm", "state@0"), ("fsm", "arc@0-1")])
        kinds = given["--code-coverage"][0].split(",")
        rows = [row(kind, arm, hits[0] + hits[2 * (arm != "false")]) for name in kinds for kind, arm in names[name]]
        section = dict(code=code(rows, kinds=kinds, scopes=given["--coverage-scope"]))
    data = document([instance(0, "tb.seen")], bins(0, hits), [cover("tb.c_done", 1)], **section)
    file = Path(given["--coverage"][0])
    name = save(result.parent, data, file.name)
    saved = json.loads((result.parent / name).read_text())
    saved["files"]["coverage"] = [str(file)]
result.write_text(json.dumps(dict(saved, **end)))
raise SystemExit(int(bad))
'''

PLAN = """
[plan]
name = "FIFO without a runner"
[defaults]
timeout = "20s"
[coverage]
explore_rounds = 8
explore_seeds = 40
explore_time = "60s"
[[coverage.code]]
build = "fifo"
scope = "top.u"
branch = 100
[[coverage.code]]
build = "fifo"
scope = "top.u.x"
fsm_arc = 100
[[build]]
name = "fifo"
simulator = "kirimasim"
top = "tb"
files = ["tb.sv"]
[[build]]
name = "plain"
simulator = "kirimasim"
files = ["tb.sv"]
[[item]]
id = "FIFO-001"
refs = ["requirement"]
coverage = { goals = [{group = "tb.seen", percent = 100}, {cover = "tb.c_done", hits = 2}] }
[[item.test]]
name = "random"
build = "fifo"
seeds = [1, 2]
[[item]]
id = "FIFO-002"
refs = ["requirement"]
[[item.test]]
name = "other"
build = "plain"
seeds = [1]
"""

ONE_GOAL = PLAN.replace('''[[coverage.code]]
build = "fifo"
scope = "top.u.x"
fsm_arc = 100
''', "")


class BuildTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        command = self.root / "kirimasim"
        command.write_text(STAND_IN, encoding="utf-8")
        command.chmod(0o755)
        self.config = self.root / "config.toml"
        self.config.write_text(f'[simulator.kirimasim]\ncommand = "{command}"\n', encoding="utf-8")
        (self.root / "tb.sv").touch()

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main([str(arg) for arg in args])
        return status, out.getvalue(), err.getvalue()

    def regress(self, name, plan=PLAN, *options, jobs=2):
        source, directory = self.root / f"{name}.toml", self.root / name
        source.write_text(plan, encoding="utf-8")
        status, _, error = self.invoke("run", source, "--root", self.root, "--config", self.config, "--out", directory,
                                       "-j", jobs, *options)
        self.assertEqual(error, "")
        return directory, status, [json.loads(text) for text in (directory / "results.jsonl").read_text().splitlines()]

    def saved(self, directory):
        return [json.loads((directory / module.FILE).read_bytes()) for module in (functional_coverage, code_coverage)]

    def words(self, records, test, seed=1):
        command = next(row["command"] for row in records if (row["test"], row["seed"]) == (test, seed))
        return [word for word in command if "cover" in word]

    def test_the_options_come_from_the_goals_and_the_plan_has_the_first_word(self):
        directory, _, records = self.regress("goals", PLAN, "--coverage")
        attempt = directory / "runs/random/1/attempt-1"
        common = [f"--coverage={attempt / 'coverage.json'}", f"--coverage-root={self.root}"]
        self.assertEqual(self.words(records, "random"),
                         [*common, "--code-coverage=branch,fsm", "--coverage-scope=top.u", "--coverage-scope=top.u.x"])
        self.assertEqual(self.words(records, "other"), [])
        self.assertEqual(self.words(self.regress("without")[2], "random"), [])
        functional = PLAN.replace('build = "plain"\n', 'build = "fifo"\n').replace('build = "fifo"\nscope', 'build = "plain"\nscope')
        records = self.regress("functional", functional, "--coverage")[2]
        self.assertEqual(self.words(records, "random"), common_for(self.root / "functional", self.root))
        given = PLAN.replace('top = "tb"', 'top = "tb"\noptions = ["--code-coverage=line,branch,fsm", "--coverage=own.json"]')
        given = given.replace('seeds = [1, 2]\n', 'seeds = [1, 2]\nargs = ["--run-args", "--coverage-root=x"]\n')
        directory, _, records = self.regress("given", given, "--coverage")
        self.assertEqual(self.words(records, "random"),
                         [f"--coverage-root={self.root}", "--coverage-scope=top.u", "--coverage-scope=top.u.x",
                          "--code-coverage=line,branch,fsm", "--coverage=own.json", "--coverage-root=x"])
        self.assertEqual({goal["raw_total"] for goal in self.saved(directory)[1]["goals"] if goal["kind"] == "branch"}, {2})

    def test_the_files_of_the_attempts_are_judged(self):
        directory, status, _ = self.regress("two", ONE_GOAL, "--coverage")
        functional, code = self.saved(directory)
        self.assertEqual(status, 1)
        self.assertEqual([(goal["goal"], goal["status"], goal["counted"], goal["total"]) for goal in functional["goals"]],
                         [("tb.seen", "not reached", 2, 4), ("tb.c_done", "reached", 2, None)])
        self.assertEqual({(goal["configuration"], goal["simulator"], goal["version"], goal["origin"]) for goal in functional["goals"]},
                         {("fifo", "kirimasim", VERSION, "build")})
        self.assertEqual([(goal["status"], goal["counted"], goal["total"]) for goal in code["goals"]], [("not reached", 1, 2)])
        self.assertEqual([case["path"] for row in functional["observations"] for case in row["cases"]],
                         [f"runs/random/{seed}/attempt-1/coverage.json" for seed in (1, 2)])
        one = self.regress("one", ONE_GOAL, "--coverage", jobs=1)[0]
        for module in (functional_coverage, code_coverage):
            self.assertEqual((one / module.FILE).read_bytes(), (directory / module.FILE).read_bytes())
        for command in (["report", directory], ["seeds", directory], ["diff", one, directory]):
            self.assertEqual(self.invoke(*command)[0], 0)

    def test_rounds_of_seeds_reach_the_goals_and_read_each_file_once(self):
        plan = ONE_GOAL.replace("seeds = [1, 2]", "seeds = 2")
        options = ("--coverage", "--until-goals", "--random-seeds", "--master-seed", 3)
        with patch.object(kc, "find_coverage", wraps=kc.find_coverage) as find:
            directory, status, records = self.regress("rounds", plan, *options)
        self.assertEqual(status, 0)
        exploration = json.loads((directory / "regression.json").read_text())["exploration"]
        self.assertEqual(exploration["stop"], "goals reached")
        self.assertGreater(len(exploration["rounds"]), 1)
        self.assertEqual(find.call_count, sum(row["test"] == "random" for row in records))
        other, _, again = self.regress("rounds-one", plan, *options, jobs=1)
        self.assertEqual({(row["test"], row["seed"]) for row in records}, {(row["test"], row["seed"]) for row in again})
        for module in (functional_coverage, code_coverage):
            self.assertEqual((other / module.FILE).read_bytes(), (directory / module.FILE).read_bytes())

    def test_only_passing_runs_with_a_file_are_counted(self):
        extra = '[[item.test]]\nname = "{0}"\nbuild = "fifo"\nseeds = [3, 4]\n{1}\n'
        for name, field, counted in (("bad", 'args = ["+bad"]', 2), ("crash", 'args = ["+crash"]', 2), ("skipped", 'skip = "later"', 2),
                                     ("more", "", 4), ("silent", 'args = ["+silent"]', None)):
            with self.subTest(name=name):
                plan = ONE_GOAL.replace('[[item]]\nid = "FIFO-002"', extra.format(name, field) + '[[item]]\nid = "FIFO-002"')
                directory, _, _ = self.regress(name, plan, "--coverage")
                functional, code = self.saved(directory)
                self.assertEqual([(goal["goal"], goal["counted"]) for goal in functional["goals"]][0], ("tb.seen", counted))
                self.assertEqual((len(functional["goals"]), len(code["goals"])), (2, 1))
                errors = {error for row in functional["observations"] for error in row["errors"]}
                self.assertEqual(errors, {"silent: result.json: expected one coverage file, found 0"} if counted is None else set())
                summary = (directory / "summary.md").read_text(encoding="utf-8")
                self.assertEqual("- silent seed 4 attempt 1 — silent: result.json: expected one" in summary, counted is None)

    def test_the_example_is_a_valid_plan(self):
        status, output, error = self.invoke("plan", "validate", TESTS.parent / "examples/fifo-coverage/plan.toml")
        self.assertEqual((status, error), (0, ""), output)

    def test_a_diagnostic_rerun_is_not_counted(self):
        directory, _, records = self.regress("waves", ONE_GOAL.replace('seeds = [1, 2]', 'seeds = [1, 2]\nargs = ["+bad"]'),
                                             "--coverage", "--wave-rerun")
        self.assertEqual(sum(row["wave"] for row in records), 2)
        functional, _ = self.saved(directory)
        self.assertEqual({goal["status"] for goal in functional["goals"]}, {"not measured"})
        self.assertEqual(sum(row["diagnostic"] for row in functional["observations"]), 2)


def common_for(directory, root):
    return [f"--coverage={directory / 'runs/random/1/attempt-1/coverage.json'}", f"--coverage-root={root}"]


if __name__ == "__main__":
    unittest.main()
