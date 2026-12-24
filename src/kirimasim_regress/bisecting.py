# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Bisect a local Git history by replaying one saved failing attempt."""

import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import mkdtemp

from kirimasim_regress.plan.model import digest, effective, tests
from kirimasim_regress.replay import Replay, read_replay
from kirimasim_regress.report import read_results
from kirimasim_regress.run.regression import Options, Regression, sha256, write_atomic

SCHEMA = "kirimasim-regress.bisect/1"
FILE = "bisect.json"
NOT_BUILT = ("build", "unsupported", "limit")  # reasons of a run that ended before its simulation


def git(repository, *args):
    inherited = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"}
    env = {key: value for key, value in os.environ.items() if key not in inherited}
    result = subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", "-C", str(repository), *args],
                            text=True, errors="replace", capture_output=True, check=False, env=env)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} exited with {result.returncode}")
    return result.stdout.strip()


def history(repository, good, bad):
    def resolve(revision):
        commit = git(repository, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
            raise ValueError(f"{revision}: Git did not give a commit ID")
        return commit

    first, last = resolve(good), resolve(bad)
    chain = git(repository, "rev-list", "--first-parent", last).splitlines()
    if first == last or first not in chain:
        raise ValueError("--good must precede --bad on its first-parent history")
    return chain[:chain.index(first) + 1][::-1]


def failing_pair(plan, source, name, seed_text):
    archive = read_replay(source)
    if archive.plan_digest != digest(plan.model):
        raise ValueError("the plan digest differs from the saved failure")
    if seed_text is not None and seed_text != "unseeded" and not re.fullmatch(r"[0-9]+", seed_text):
        raise ValueError("--seed must be a nonnegative integer or unseeded")
    seed = int(seed_text) if seed_text not in (None, "unseeded") else None
    results = source / "results.jsonl"
    failed = [(row["item"], row["test"], row["seed"]) for row in read_results(results, True)
              if row["kind"] == "test" and not row["wave"] and row["attempt"] == 1 and row["class"] == "fail"
              and row["test"].casefold() == name.casefold() and (seed_text is None or row["seed"] == seed)]
    if sha256(results) != archive.results_sha256:
        raise ValueError("the saved results changed while being read")
    if not failed:
        raise ValueError("the saved regression has no matching primary failure")
    if len(failed) != 1:
        raise ValueError("the test has several saved failing pairs; select one with --seed")
    item_id, test_name, fixed_seed = failed[0]
    spec = next((effective(test, plan.model["defaults"]) for _, _, item, test in tests(plan.model)
                 if (item["id"], test["name"]) == (item_id, test_name)), None)
    if spec is None:
        raise ValueError("the saved failing pair is absent from the plan")
    hashes = archive.candidates[item_id, test_name][fixed_seed]
    if spec.get("inputs", {}).keys() != (hashes or {}).keys():
        raise ValueError("the saved failure does not identify all of the test's settings hashes")
    return archive, (item_id, test_name, fixed_seed), spec


class Search:
    def __init__(self, plan, settings, repository, output, revisions, archive, pair, jobs):
        self.plan, self.settings = plan, settings
        self.repository, self.output, self.revisions = repository, output, revisions
        self.archive, self.pair, self.jobs = archive, pair, jobs
        self.observed = {}
        item, test, seed = pair
        self.state = {"schema": SCHEMA, "repository": str(repository), "history": "first-parent",
                      "good": revisions[0], "bad": revisions[-1], "plan_digest": archive.plan_digest,
                      "source_results_sha256": archive.results_sha256, "source": archive.source,
                      "pair": {"item": item, "test": test, "seed": seed}, "trials": [],
                      "status": "running", "first_failing": None, "candidates": []}
        self.leftover = False

    def save(self):
        write_atomic(self.output / FILE, json.dumps(self.state, indent=2, ensure_ascii=False) + "\n")

    def trial(self, index):
        commit = self.revisions[index]
        parent = Path(mkdtemp(prefix="kirimasim-bisect-", dir=self.output))
        checkout = parent / "checkout"
        output = self.output / "trials" / commit
        found = {"commit": commit, "regression": output.relative_to(self.output).as_posix()}
        print(f"Bisect trial {commit[:12]}")
        try:
            git(self.repository, "worktree", "add", "--detach", str(checkout), commit)
            self.measure(checkout, output, found)
        except KeyboardInterrupt:
            found.update(outcome="interrupted", reason="interrupted")
        except (OSError, ValueError) as error:
            found.update(outcome="skip", reason=str(error))
        finally:
            if not self.leftover:
                try:
                    if checkout.exists():
                        git(self.repository, "worktree", "remove", "--force", str(checkout))
                    parent.rmdir()
                except (OSError, ValueError, KeyboardInterrupt) as error:
                    found.update(cleanup_error=str(error) or "cleanup interrupted")
                    self.leftover = True
            if self.leftover:
                found["worktree"] = str(checkout)
        self.observed[index] = found
        self.state["trials"].append(found)
        self.save()
        return found["outcome"]

    def measure(self, checkout, output, found):
        item, test, seed = self.pair
        hashes = self.archive.candidates[item, test][seed]
        replay = Replay(self.archive.source, self.archive.plan_digest, self.archive.results_sha256,
                        {(item, test): {seed: hashes}})
        options = Options(out=output, root=checkout, jobs=self.jobs, replay=replay, tests=[test])
        checker = Regression(self.plan, self.settings, options)
        replay.check_inputs(checker.runs(), checker.root, checker.fill)
        regression = Regression(self.plan, self.settings, options)
        code = regression.execute()
        if regression.cleanup_failed:
            self.leftover = True
            found.update(outcome="skip", reason="the regression could not verify cleanup")
            return
        if code == 130:
            found.update(outcome="interrupted", reason="interrupted")
            return
        trial = next((row for row in regression.latest() if (row.item, row.test, row.seed) == self.pair), None)
        if trial is None:
            found.update(outcome="skip", reason="the regression did not record the selected pair", exit_code=code)
            return
        blocked = next((row for row in regression.records if row.kind == "build" and row.klass != "pass"), None)
        # kirimasim compiles in each run, and a runner script can say that its build failed: no verdict on the test.
        judged = blocked is None and trial.klass in ("pass", "fail") and trial.reason not in NOT_BUILT
        verdict = trial.klass if judged else "skip"
        reason = (blocked.first_error or blocked.reason or "build failed") if blocked else trial.first_error or trial.reason
        found.update(outcome=verdict, reason=reason, exit_code=code)

    def run(self):
        self.output.mkdir(parents=True)
        self.save()
        low, high = 0, len(self.revisions) - 1
        good = self.trial(low)
        if self.leftover or good == "interrupted":
            return self.stop(good)
        bad = self.trial(high)
        if self.leftover or bad == "interrupted":
            return self.stop(bad)
        if (good, bad) != ("pass", "fail"):
            self.state["status"] = "endpoint mismatch"
            self.save()
            return 1
        while high - low > 1:
            remaining = [index for index in range(low + 1, high) if index not in self.observed]
            if not remaining:
                break
            mid = min(remaining, key=lambda index: (abs(2 * index - low - high), index))
            state = self.trial(mid)
            if self.leftover or state == "interrupted":
                return self.stop(state)
            if state == "pass":
                low = mid
            elif state == "fail":
                high = mid
        self.state.update(status="identified" if high - low == 1 else "ambiguous",
                          first_failing=self.revisions[high] if high - low == 1 else None,
                          candidates=self.revisions[low + 1:high + 1])
        self.save()
        return int(high - low != 1)

    def stop(self, outcome):
        self.state["status"] = "cleanup incomplete" if self.leftover else "interrupted"
        self.save()
        return 130 if outcome == "interrupted" else 1
