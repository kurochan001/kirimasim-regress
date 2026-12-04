# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The Slurm transport keeps array identity and evidence across CLI calls."""

import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress.run.slurm import Array, Slurm, SlurmError  # noqa: E402


def command_result(output="", error="", code=0):
    return subprocess.CompletedProcess([], code, output, error)


class SlurmTests(unittest.TestCase):
    def test_submission_and_element_cancel_keep_literal_argument_boundaries(self):
        root = Path("/shared/regression with spaces")
        request = Array(root / "worker.py", root, root / "%A_%a.log", 6, 2, 4, 3, ("array index",),
                        partition="verify", memory_mib=768, licenses="fixture:1", name="regression_01")
        slurm = Slurm(command_timeout=7)
        with patch.dict(os.environ, {"SBATCH_WAIT": "1", "SLURM_CLUSTERS": "remote"}), \
                patch("subprocess.run", side_effect=[command_result("715;local\n"), command_result()]) as run:
            handle = slurm.submit(request)
            self.assertEqual(handle, 715)
            args, kwargs = run.call_args.args[0], run.call_args.kwargs
            self.assertEqual(args[0], "sbatch")
            self.assertEqual(args[-2:], [str(request.script), "array index"])
            self.assertTrue(set(("--no-requeue", "--nodes=1", "--ntasks=1", "--array=0-5%2", "--cpus-per-task=4",
                                 "--mem=768M", "--time=3", "--licenses=fixture:1", f"--chdir={root}")) <= set(args))
            self.assertEqual(kwargs["timeout"], 7)
            self.assertFalse({"SBATCH_WAIT", "SLURM_CLUSTERS"} & kwargs["env"].keys())
            slurm.cancel(handle, 4)
            self.assertEqual(run.call_args.args[0], ["scancel", "715_4"])

    def test_active_elements_and_accounting_are_keyed_by_array_index(self):
        queued = "715_3|RUNNING\n715_1|PENDING\n"
        accounted = ("715|RUNNING|0:0|t0|t1|Unknown\n"
                     "715_2|FAILED|7:0|t0|t1|t2\n"
                     "715_2.batch|FAILED|7:0|t0|t1|t2\n"
                     "715_0|CANCELLED by 1024|0:15|t0|Unknown|t3\n")
        slurm = Slurm()
        with patch("subprocess.run", side_effect=[command_result(queued), command_result(accounted)]) as run:
            self.assertEqual(slurm.queued(715), {3: "RUNNING", 1: "PENDING"})
            self.assertIn("--array", run.call_args.args[0])
            record = slurm.accounting(715).elements
            self.assertEqual(set(record), {0, 2})
            self.assertEqual((record[0].state, record[0].signal, record[0].started), ("CANCELLED", 15, None))
            self.assertEqual((record[2].state, record[2].exit_code, record[2].submitted, record[2].ended),
                             ("FAILED", 7, "t0", "t2"))

    def test_missing_accounting_and_scheduler_errors_are_distinct(self):
        slurm = Slurm()
        with patch("subprocess.run", side_effect=[
            command_result(error="slurm_load_jobs error: Invalid job id specified\n", code=1),
            command_result(),
            command_result("99_1|RUNNING\n"),
            subprocess.TimeoutExpired("sacct", 15),
        ]):
            self.assertEqual(slurm.queued(715), {})
            self.assertEqual(slurm.accounting(715).elements, {})
            with self.assertRaisesRegex(SlurmError, "does not belong"):
                slurm.queued(715)
            with self.assertRaisesRegex(SlurmError, "did not return"):
                slurm.accounting(715)
        with self.assertRaisesRegex(ValueError, "numeric"):
            slurm.cancel("--user=other")

    def test_unallocated_cancellation_is_preserved_without_guessing_array_indexes(self):
        accounted = ("715|CANCELLED by 1024|0:0|t0|t3|t3\n"
                     "715_0|COMPLETED|0:0|t0|t1|t2\n"
                     "715_[1-2,4,6-10:2%2]|CANCELLED by 1024|0:0|t0|t3|t3\n")
        with patch("subprocess.run", return_value=command_result(accounted)):
            record = Slurm().accounting(715)
        self.assertEqual(set(record.elements), {0})
        self.assertEqual(record.cancelled_before_allocation.state, "CANCELLED")
        self.assertEqual(record.cancelled_before_allocation.started, "t3")
        self.assertEqual([index for index in range(12) if record.for_element(index)],
                         [0, 1, 2, 4, 6, 8, 10])
        self.assertEqual(record.for_element(0).state, "COMPLETED")
        self.assertEqual(record.for_element(4).state, "CANCELLED")


if __name__ == "__main__":
    unittest.main()
