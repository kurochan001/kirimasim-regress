# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Deterministic random seed schedules and the evidence for complete rounds."""

from collections import Counter, defaultdict
import hashlib

from kirimasim_regress.plan.values import seconds


def derive_seed(master, test, index):
    """Derive a 32-bit seed from the first eight bytes of the SHA-256."""
    return int.from_bytes(hashlib.sha256(f"{master}:{test}:{index}".encode()).digest()[:8], "big") % 2**32


class Exploration:
    def __init__(self, coverage, master):
        self.master = master
        self.limits = {"rounds": coverage["explore_rounds"], "seeds": coverage["explore_seeds"],
                       "seconds": seconds(coverage["explore_time"])}
        self.rounds = []
        self.index = Counter()
        self.used = defaultdict(set)
        self.seeds_scheduled = 0
        self.stop = None

    def seeds(self, test, count):
        seeds = []
        used = self.used[test]
        while len(seeds) < count:
            seed = derive_seed(self.master, test, self.index[test])
            self.index[test] += 1
            if seed not in used:
                used.add(seed)
                seeds.append(seed)
        return seeds

    def start_round(self, runs):
        seeds = defaultdict(list)
        for run in runs:
            if isinstance(run.spec.get("seeds"), int):
                seeds[run.test].append(run.seed)
                self.seeds_scheduled += 1
        self.rounds.append({"seeds": dict(seeds)})

    def finish_round(self, elapsed, *evidence):
        statuses = Counter(goal["status"] for record in evidence if record for goal in record["goals"])
        self.rounds[-1].update(
            elapsed_seconds=round(elapsed, 3),
            goals={status: statuses[status] for status in ("reached", "not reached", "not measured")},
        )
        return bool(statuses) and statuses["reached"] == statuses.total()

    def next_limit(self, elapsed, count):
        if not count:
            return "no eligible tests"
        if len(self.rounds) >= self.limits["rounds"]:
            return "round budget"
        if self.seeds_scheduled + count > self.limits["seeds"]:
            return "seed budget"
        if elapsed >= self.limits["seconds"]:
            return "wall-time budget"
        return None

    def record(self):
        return {"limits": self.limits, "rounds": self.rounds, "seeds_scheduled": self.seeds_scheduled,
                "stop": self.stop}
