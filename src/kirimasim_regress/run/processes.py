# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Ending a job with every process it started (docs/notes/m1b-proposal.md).

Each job starts in a session of its own with the variable KIRIMASIM_REGRESS_JOB
in its environment. Every process that the job starts inherits it, also one
that starts a new session and outlives its parent. The tool finds the
processes of its own user that carry a job's mark in /proc/<pid>/environ on
Linux and with ps -x -E -ww on macOS.
"""

import os
import re
import signal
import subprocess
import sys
import time

MARK = "KIRIMASIM_REGRESS_JOB"


def marked_pids(mark):
    """The PIDs of the processes of this user that carry the mark, other than this process."""
    own = os.getpid()
    if sys.platform.startswith("linux"):
        wanted = f"{MARK}={mark}".encode()
        found = []
        for entry in os.listdir("/proc"):
            if not entry.isdigit() or int(entry) == own:
                continue
            try:
                with open(f"/proc/{entry}/environ", "rb") as handle:
                    if wanted in handle.read().split(b"\0"):
                        found.append(int(entry))
            except OSError:
                continue
        return found
    result = subprocess.run(["ps", "-x", "-E", "-ww", "-o", "pid=", "-o", "command="],
                            capture_output=True, text=True, errors="replace")
    pattern = re.compile(rf"(?:^|\s){MARK}={re.escape(mark)}(?:\s|$)")
    found = []
    for line in result.stdout.splitlines():
        pid, _, rest = line.strip().partition(" ")
        if pid.isdigit() and int(pid) != own and pattern.search(rest):
            found.append(int(pid))
    return found


def send(pids, group, sig):
    if group is not None:
        in_group = set()
        for pid in pids:
            try:
                if os.getpgid(pid) == group:
                    in_group.add(pid)
            except (ProcessLookupError, PermissionError):
                pass
        try:
            os.killpg(group, sig)
        except (ProcessLookupError, PermissionError):
            pass
        else:
            pids = [pid for pid in pids if pid not in in_group]
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def end_job(process, mark, grace, interval=0.1, rounds=50):
    """Send SIGINT once, wait the grace period, then kill what still carries the mark.

    Returns True when neither the job's first process nor any marked process is left.
    """
    group = process.pid
    # The group is signalled only while its first process lives, so that a reused number is never hit.
    send(marked_pids(mark), group if process.poll() is None else None, signal.SIGINT)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if process.poll() is not None and not marked_pids(mark):
            return True
        time.sleep(interval)
    for _ in range(rounds):
        left = marked_pids(mark)
        alive = process.poll() is None
        if not left and not alive:
            return True
        send(left, group if alive else None, signal.SIGKILL)
        if alive:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        time.sleep(interval)
    process.poll()
    return process.returncode is not None and not marked_pids(mark)
