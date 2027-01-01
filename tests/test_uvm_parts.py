# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""A template's jobs, simulations and attempts have different units."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.model import digest  # noqa: E402
from kirimasim_regress.report import explicit_plan  # noqa: E402

PARTS = ("sim", "evidence", "formal")
PLAN = """[plan]
name = "Parts"
[defaults]
seed_arg = "--seed={seed}"
wave_arg = ["--waves"]
timeout = "20s"
[[item]]
id = "BUS"
title = "Check a saved job"
[[item.test]]
name = "probe"
script = "runner.py"
seeds = [7]
"""


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")


def digests(root):
    return {path.relative_to(root): sha256(path.read_bytes()).hexdigest()
            for path in root.rglob("*") if path.is_file() and not path.is_symlink()}


def summary(root, *declared):
    parts = {}
    for key in declared:
        path = root / key
        data = load(path / "regression.json")
        jobs = [row for row in map(json.loads, (path / "results.jsonl").read_bytes().splitlines()) if not row["wave"]]
        parts[key] = {"tags": data["selection"]["tags"], "start": data["start"], "end": data["end"],
                      "jobs": len(jobs), "results": dict(Counter(job["class"] for job in jobs))}
    save(root / "summary.json", {"schema": "kirimasim-uvm-template.regression/1", "run": root.name,
                                 "partial": True, "source": {"commit": None, "changed": None}, "tools": {},
                                 "parts": parts, "items": {"BUS": "fail"}, "simulations": {"runs": 3, "passed": 2},
                                 "date": "2026-12-31", "master_seed": None, "failures": []})


class PartTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.plan = self.root / "plan.toml"
        self.plan.write_text(PLAN, encoding="utf-8")
        (self.root / "runner.py").write_text(
            'import sys\nprint("FATAL: packet timeout")\nsys.exit(0 if "--waves" in sys.argv else 1)\n')
        self.settings = self.root / "settings.toml"
        self.settings.touch()
        self.night = self.root / "night"
        self.night.mkdir()
        code, _, error = self.invoke("run", self.plan, "--config", self.settings, "--out", self.night / "sim",
                                     "--wave-rerun", "-j", 1)
        self.assertEqual(code, 1, error)
        self.sim = self.night / "sim"
        self.primary, self.diagnostic = map(json.loads, (self.sim / "results.jsonl").read_bytes().splitlines())
        summary(self.night, "sim")

    def invoke(self, *command):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main(list(map(str, command)))
        return status, out.getvalue(), err.getvalue()

    def parts(self, *args, status=0):
        code, out, err = self.invoke("triage", "--parts", self.night, *args, "--json")
        self.assertEqual((code, err), (status, ""), err)
        root = json.loads(out)
        self.assertEqual(root["schema"], "kirimasim-regress.triage-parts/1")
        self.assertEqual([p["name"] for p in root["parts"]], list(PARTS))
        return root

    def rejected(self, *args):
        code, out, err = self.invoke("triage", "--parts", self.night, *args, "--json")
        self.assertEqual(code, 2, (code, out[:120], err))
        self.assertEqual(out, "")
        self.assertIn("error:", err)
        return err

    def test_one_part_is_unchanged_and_attempts_stay_beside_their_primary(self):
        text = self.invoke("triage", self.sim)
        before = self.invoke("triage", self.sim, "--json")
        save(self.sim / "summary.json", {"schema": "unrelated"})
        self.assertEqual(text, self.invoke("triage", self.sim))
        self.assertEqual(before, self.invoke("triage", self.sim, "--json"))
        for part in ("formal", "evidence"):
            shutil.copytree(self.sim, self.night / part)
        summary(self.night, "formal", "evidence", "sim")
        saved = digests(self.night)
        doc = self.parts()
        self.assertEqual(doc["summary_sha256"], saved[Path("summary.json")])
        self.assertTrue(doc["selection"]["partial"])
        self.assertEqual(doc["simulations"], {"runs": 3, "passed": 2})
        self.assertEqual(doc["items"], {"BUS": "fail"})
        groups = []
        for part in doc["parts"]:
            key = part["name"]
            self.assertEqual((part["state"], part["jobs"], part["results"]), ("complete", 1, {"fail": 1}))
            expected = json.loads(self.invoke("triage", self.night / key, "--json")[1])
            self.assertEqual(part["triage"], expected)
            group, = part["triage"]["groups"]
            groups.append(group["id"])
            self.assertEqual(group["count"], 1)
            self.assertEqual(group["representative"]["attempt"], 1)
            child, = part["diagnostics"]
            self.assertEqual((child["part"], child["test"], child["seed"], child["attempt"], child["class"]),
                             (key, "probe", 7, 2, "pass"))
            self.assertIn("attempt-2", child["log"])
        self.assertEqual(len(set(groups)), 1)
        code, out, err = self.invoke("triage", "--parts", self.night)
        self.assertEqual((code, err), (0, ""))
        for name in PARTS:
            self.assertIn(f"{name}/runs/probe/7/attempt-1/output.log", out)
            self.assertIn(f"{name}/runs/probe/7/attempt-2/output.log", out)
        self.assertEqual(saved, digests(self.night))

    def test_two_realistic_parts_count_primary_jobs_and_groups_separately(self):
        # Expand a saved run. None of the successes needs a waveform.
        for name, size, failures in (("sim", 11, 0), ("evidence", 27, 22)):
            out = self.night / name
            if name == "evidence":
                shutil.copytree(self.sim, out)
            plan = load(out / "plan.json")
            plan["item"][0]["test"][0]["seeds"] = list(range(size))
            save(out / "plan.json", plan)
            meta = load(out / "regression.json")
            meta["plan"]["digest"] = digest(explicit_plan(out / "plan.json").model)
            save(out / "regression.json", meta)
            rows = []
            for seed in range(size):
                failing = seed < failures
                directory = f"runs/probe/{seed}/attempt-1"
                path = out / directory
                path.mkdir(exist_ok=True, parents=True)
                (path / "output.log").write_text("trial")
                rows.append(dict(self.primary, seed=seed, directory=directory,
                                 **{"class": "fail" if failing else "pass",
                                    "first_error": f"fault {chr(65 + seed % 21)}" if failing else ""}))
            with (out / "results.jsonl").open("w", encoding="utf-8") as handle:
                handle.writelines(json.dumps(row) + "\n" for row in rows)
        summary(self.night, "sim", "evidence")
        sim, evidence, formal = self.parts()["parts"]
        self.assertEqual((sim["jobs"], sim["triage"]["groups"]), (11, []))
        self.assertEqual((evidence["jobs"], evidence["results"]["fail"], len(evidence["triage"]["groups"])),
                         (27, 22, 21))
        self.assertEqual(formal["state"], "unselected")

    def test_missing_and_interrupted_parts_keep_the_verified_sibling(self):
        shutil.copytree(self.sim, self.night / "evidence")
        summary(self.night, "sim", "evidence")
        child = self.night / "evidence"
        for file in ["plan.json", "regression.json", "results.jsonl", self.primary["directory"] + "/output.log",
                     self.diagnostic["directory"] + "/output.log", ""]:
            with self.subTest(file=file):
                original = child / file
                saved = self.root / "withheld"
                original.rename(saved)
                try:
                    sim, missing, absent = self.parts(status=1)["parts"]
                    self.assertEqual((sim["state"], missing["state"], absent["state"]),
                                     ("complete", "missing", "unselected"))
                    self.assertIn("reason", missing)
                    self.assertIsNone(missing["triage"])
                finally:
                    saved.rename(original)
        meta = load(child / "regression.json")
        save(child / "regression.json", dict(meta, finished=False, interrupted=True))
        evidence = self.parts(status=1)["parts"][1]
        self.assertEqual(evidence["state"], "interrupted")
        self.assertEqual(len(evidence["triage"]["groups"]), 1)
        save(child / "regression.json", dict(meta, finished=False))
        self.assertEqual(self.parts(status=1)["parts"][1]["state"], "unfinished")
        (child / "results.jsonl").unlink()
        self.assertIsNone(self.parts(status=1)["parts"][1]["triage"])

    def test_saved_master_belongs_to_its_own_simulation_even_in_a_reference(self):
        prior = self.root / "prior"
        shutil.copytree(self.night, prior)
        self.plan.write_text(PLAN.replace("seeds = [7]", "seeds = 2"), encoding="utf-8")
        later = self.night / "seeded"
        status, _, error = self.invoke("run", self.plan, "--config", self.settings, "--out", later,
                                       "--random-seeds", "--master-seed", 0, "--wave-rerun", "-j", 1)
        self.assertEqual(status, 1, error)
        self.sim.rename(self.root / "fixed")
        later.rename(self.sim)
        summary(self.night, "sim")
        parent = self.night / "summary.json"
        original = load(parent)
        save(parent, dict(original, master_seed=0))
        before = digests(self.night)
        reference = ("--earlier", prior)
        joined = self.parts(*reference)
        self.assertEqual(joined["selection"]["master_seed"], 0)
        self.assertEqual(len(joined["parts"][0]["diagnostics"]), 2)
        self.assertEqual(digests(self.night), before)
        for wrong in (1, None, False):
            with self.subTest(seed=wrong):
                save(parent, dict(original, master_seed=wrong))
                self.assertIn("master_seed", self.rejected())
        save(parent, original)
        self.assertIn("master_seed", self.rejected())
        save(parent, dict(original, master_seed=0))
        earlier = prior / "summary.json"
        save(earlier, dict(load(earlier), master_seed=91))
        self.assertIn("master_seed", self.rejected(*reference))

    def test_matching_seed_headers_cannot_override_the_observed_runs(self):
        self.plan.write_text(PLAN.replace("seeds = [7]", "seeds = 2"), encoding="utf-8")
        dest = self.night / "random"
        code, _, error = self.invoke("run", self.plan, "--config", self.settings, "--out", dest,
                                     "--random-seeds", "--master-seed", 91, "--wave-rerun", "-j", 1)
        self.assertEqual(code, 1, error)
        self.sim.rename(self.root / "fixed")
        dest.rename(self.sim)
        summary(self.night, "sim")
        path = self.night / "summary.json"
        save(path, dict(load(path), master_seed=91))
        self.assertEqual(self.parts()["selection"]["master_seed"], 91)
        meta = self.sim / "regression.json"
        save(meta, dict(load(meta), master_seed=92))
        save(path, dict(load(path), master_seed=92))
        before = digests(self.night)
        for args in (("triage", "--parts", self.night), ("triage", self.sim), ("diff", self.sim, self.sim)):
            with self.subTest(command=args[0], parts="--parts" in args):
                code, out, error = self.invoke(*args, "--json")
                self.assertEqual((code, out[:40]), (2, ""))
                self.assertIn("unexpected seed", error)
        self.assertEqual(digests(self.night), before)

    def test_parent_cannot_take_its_master_from_another_part(self):
        self.sim.rename(self.night / "evidence")
        summary(self.night, "evidence")
        parent = self.night / "summary.json"
        original = load(parent)
        self.assertIsNone(self.parts()["selection"]["master_seed"])
        save(parent, dict(original, master_seed=0))
        self.assertIn("master_seed", self.rejected())
        save(parent, dict(original, parts={**original["parts"], "sim": original["parts"]["evidence"]}, master_seed=91))
        sim, sibling, _ = self.parts(status=1)["parts"]
        self.assertEqual((sim["state"], sibling["state"]), ("missing", "complete"))

    def test_references_must_match_the_part_and_precede_it(self):
        prior = self.root / "prior"
        shutil.copytree(self.night, prior)
        shutil.copytree(self.sim, self.night / "evidence")
        summary(self.night, "sim", "evidence")
        arg = ("--earlier", prior)
        sim, evidence, _ = self.parts(*arg)["parts"]
        self.assertEqual(len(sim["triage"]["earlier"]), 1)
        self.assertEqual(evidence["triage"]["earlier"], [])
        self.assertEqual(evidence["earlier"][0]["state"], "unselected")
        meta = prior / "sim/regression.json"
        saved = load(meta)
        save(meta, dict(saved, interrupted=True, finished=False))
        result = self.parts(*arg, status=1)["parts"][0]
        self.assertEqual(result["earlier"][0]["state"], "interrupted")
        self.assertEqual(result["triage"]["earlier"], [])
        save(meta, dict(saved, start="2099-01-01T00:00:00Z", end="2099-01-01T00:00:01Z"))
        summary(prior, "sim")
        self.assertIn("later", self.rejected(*arg))
        save(meta, saved)
        summary(prior, "sim")
        (prior / "sim/plan.json").unlink()
        ref = self.parts(*arg, status=1)["parts"][0]
        self.assertEqual(ref["earlier"][0]["state"], "missing")
        self.assertIn("reason", ref["earlier"][0])

    def test_refuses_inconsistent_records_and_paths_without_a_partial_verdict(self):
        metadata = self.night / "summary.json"
        source = load(metadata)
        rec = source["parts"]["sim"]
        for key, other in (("tags", ["elsewhere"]), ("start", "yesterday"), ("jobs", True), ("jobs", 2),
                           ("results", {"pass": 1}), ("results", {"fail": True}), ("directory", "../sim"),
                           ("directory", "/sim"), ("directory", "./sim"), ("directory", "evidence")):
            with self.subTest(key=key, value=other):
                save(metadata, {**source, "parts": {"sim": {**rec, key: other}}})
                self.rejected()
        save(metadata, {**source, "schema": "other/2"})
        self.rejected()
        save(metadata, {**source, "parts": {"sim": rec, "other": rec}})
        self.rejected()
        metadata.write_text(json.dumps(source).replace('"parts":', '"parts": {}, "parts":', 1))
        self.rejected()
        save(metadata, source)
        path = self.sim / "results.jsonl"
        for row in [dict(self.primary, directory=folder) for folder in ("../log", "/bad", "runs//test", "a/./b")]:
            with self.subTest(directory=row["directory"]):
                path.write_text(json.dumps(row) + "\n")
                self.rejected()
        for row in (dict(self.primary, item="other"), dict(self.primary, seed=42, directory="runs/probe/42/attempt-1"),
                    dict(self.primary, **{"class": "pass"}), dict(self.diagnostic, seed=42),
                    dict(self.diagnostic, directory=self.primary["directory"])):
            path.write_text(json.dumps(self.primary) + "\n" + json.dumps(row) + "\n" if row["wave"] else
                            json.dumps(row) + "\n")
            self.rejected()
        path.write_text(json.dumps(self.primary) + "\n")
        plan = self.sim / "plan.json"
        plan.write_text(plan.read_text().replace("Parts", "Changed"))
        self.assertIn("digest", self.rejected())

    def test_rejects_links_in_the_summary_snapshot_and_attempt(self):
        for name in ["summary.json", "sim", "sim/plan.json", "sim/regression.json", "sim/results.jsonl",
                     "sim/" + self.primary["directory"], "sim/" + self.primary["directory"] + "/output.log"]:
            with self.subTest(name=name):
                child = self.night / name
                moved = self.root / "external"
                child.rename(moved)
                child.symlink_to(moved, target_is_directory=moved.is_dir())
                try:
                    self.rejected()
                finally:
                    child.unlink()
                    moved.rename(child)
        (self.night / "unrelated").mkdir()
        self.assertEqual(self.parts()["parts"][2]["state"], "unselected")
        shutil.copytree(self.sim, self.night / "formal")
        self.rejected()

    def test_replacement_by_a_link_during_open_is_rejected(self):
        real_open = os.open
        child = self.sim / "results.jsonl"
        outside = self.root / "outside"

        def replace(name, flags, *args, **kwargs):
            if Path(name).name == child.name and child.exists() and not child.is_symlink():
                child.rename(outside)
                child.symlink_to(outside)
            return real_open(name, flags, *args, **kwargs)

        with patch.object(os, "open", replace):
            self.rejected()
        self.assertTrue(child.is_symlink())

    def test_absent_summary_and_a_different_reference_plan(self):
        prior = self.root / "prior"
        prior.mkdir()
        sim = self.parts("--earlier", prior, status=1)["parts"][0]
        self.assertEqual(sim["earlier"][0]["state"], "missing")
        self.plan.write_text(PLAN.replace("Parts", "Prior"))
        code, _, error = self.invoke("run", self.plan, "--config", self.settings, "--out", prior / "sim", "-j", 1)
        self.assertEqual(code, 1, error)
        summary(prior, "sim")
        meta = load(self.sim / "regression.json")
        save(self.sim / "regression.json", dict(meta, start="2099-01-01T00:00:00Z", end="2099-01-01T00:01:00Z"))
        summary(self.night, "sim")
        sim = self.parts("--earlier", prior)["parts"][0]
        self.assertEqual(sim["earlier"][0]["state"], "different plan")
        self.assertEqual(sim["triage"]["earlier"], [])
        (self.night / "summary.json").unlink()
        self.assertEqual(self.parts(status=1)["state"], "missing")

    def test_a_result_cannot_select_another_attempt_from_the_summary(self):
        doc = load(self.night / "summary.json")
        entry = {key: self.primary[key] for key in ("item", "test", "seed")}
        entry.update(part="sim", result="fail", log="sim/" + self.primary["directory"] + "/output.log")
        doc["failures"] = [entry]
        save(self.night / "summary.json", doc)
        self.parts()
        entry.update(directory="sim/" + self.primary["directory"], attempt=1)
        save(self.night / "summary.json", doc)
        self.parts()
        for key, value in (("log", "sim/../outside"), ("directory", "sim/./alias"), ("path", "/outside"),
                           ("part", "formal"), ("seed", 82), ("attempt", 2)):
            with self.subTest(field=key):
                save(self.night / "summary.json", dict(doc, failures=[{**entry, key: value}]))
                self.rejected()

    def test_keep_a_build_in_the_totals_and_out_of_the_repeated_test(self):
        # Save a plan that declares a build. Give its job a distinct directory.
        path = self.sim / "plan.json"
        doc = load(path)
        doc["build"] = [{"name": "bus", "simulator": "kirimasim", "top": "bus", "sources": ["bus.sv"]}]
        save(path, doc)
        meta = load(self.sim / "regression.json")
        meta["plan"]["digest"] = digest(explicit_plan(path).model)
        save(self.sim / "regression.json", meta)
        folder = self.sim / "builds/bus"
        folder.mkdir(parents=True)
        (folder / "output.log").touch()
        row = dict(self.primary, kind="build", item="build", test="bus", seed=None, directory="builds/bus")
        save(self.sim / "results.jsonl", row)
        summary(self.night, "sim")
        sim = self.parts()["parts"][0]
        self.assertEqual((sim["jobs"], len(sim["triage"]["groups"]), sim["diagnostics"]), (1, 1, []))

    def test_coverage_and_legacy_evidence_never_follow_links(self):
        external = self.root / "outside"
        external.mkdir()
        target = self.sim / "coverage"
        if target.exists():
            target.rename(self.root / "backup")
        target.symlink_to(external, target_is_directory=True)
        self.rejected()
        target.unlink()
        row = dict(self.primary)
        row.pop("simulator_error", None)
        row.pop("first_error_case", None)
        save(self.sim / "results.jsonl", row)
        result = self.sim / row["directory"] / "result.json"
        save(result, {"schema": "kirimasim.result/1", "exit_code": 1, "first_error": {"message": "a missed request"}})
        expected = self.invoke("triage", self.sim, "--json")
        self.assertEqual(self.parts()["parts"][0]["triage"], json.loads(expected[1]))
        result.rename(external / "result.json")
        result.symlink_to(external / "result.json")
        self.rejected()

    def test_absolute_and_relative_parent_links_and_non_regular_inputs(self):
        alias = self.root / "alias"
        alias.symlink_to(self.night, target_is_directory=True)
        self.rejected("--earlier", alias)
        self.rejected("--earlier", self.night / ".." / self.night.name)
        file = self.sim / "results.jsonl"
        file.unlink()
        os.mkfifo(file)
        self.rejected()

    def test_summary_and_saved_records_require_a_single_identity(self):
        for filename in ("regression.json", "plan.json", "results.jsonl"):
            path = self.sim / filename
            data = path.read_bytes()
            path.write_bytes(data.replace(b"{", b'{"duplicate":1,"duplicate":2,', 1))
            self.rejected()
            path.write_bytes(data)
        path = self.night / "summary.json"
        source = load(path)
        for key in ("results_sha256", "plan_digest"):
            saved = load(path)
            saved["parts"]["sim"][key] = "0" * 64
            save(path, saved)
            self.rejected()
            save(path, source)

    def test_equal_digest_is_not_enough_when_a_reference_has_another_name(self):
        prior = self.root / "prior"
        prior.mkdir()
        shutil.copytree(self.sim, prior / "evidence")
        summary(prior, "evidence")
        sim = self.parts("--earlier", prior)["parts"][0]
        self.assertEqual(sim["triage"]["earlier"], [])
        self.assertIn("reason", sim["earlier"][0])
