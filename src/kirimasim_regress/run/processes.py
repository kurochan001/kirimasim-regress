# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Ending a job with every process it started (docs/notes/m1b-proposal.md).

Each job starts in a session of its own with the variable KIRIMASIM_REGRESS_JOB
in its environment. Every process that the job starts inherits it, also one
that starts a new session and outlives its parent. The tool finds the
processes of its own user that carry a job's mark in /proc/<pid>/environ on
Linux and with ps -x -E -ww on macOS.
"""

from contextlib import ExitStack
import fcntl
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

MARK = "KIRIMASIM_REGRESS_JOB"


def open_log(directory):
    """The job inherits the open log as stdout and stderr, even across a new session."""
    log = (directory / "output.log").open("wb")
    if sys.platform == "darwin":
        try:
            fcntl.flock(log, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError:
            # Some volumes have no advisory locks. The group and the mark still work there.
            pass
    return log


def launch(command, cwd, env, log):
    """Start the session with EOF on stdin. Return the leader and an optional cleanup probe.

    A detached child can redirect its output before its parent exits. On macOS
    let it inherit a shared lock on a private, read-only empty input as well.
    The probe is a separate open of the same inode. No path lookup is needed
    during cleanup, and the lock can never identify a PID to signal.
    """
    with ExitStack() as inputs:
        stdin, probe = subprocess.DEVNULL, None
        if sys.platform == "darwin":
            try:
                source = inputs.enter_context(tempfile.NamedTemporaryFile("rb"))
                fcntl.flock(source, fcntl.LOCK_SH | fcntl.LOCK_NB)
                probe = open(source.name, "rb")
                stdin = source
            except OSError:
                # A temporary directory or advisory locks may be unavailable.
                pass
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdin=stdin, stdout=log,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        except BaseException:
            if probe is not None:
                probe.close()
            raise
    return process, probe


def unmarked_child(group, log, probe):
    """Check for survivors on macOS when ps withholds a program's environment.

    Neither a group number after its leader exited nor a lock identifies a PID
    to signal. Use them only to refuse a clean exit.
    """
    if sys.platform != "darwin":
        return False
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        pass
    except PermissionError:
        return True
    else:
        return True
    if probe is not None:
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except OSError:
            pass
    if log is not None:
        # Close our copy first. The shared lock lasts until the last inherited copy closes.
        log.close()
        try:
            fd = os.open(log.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as check:
                fcntl.flock(check, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except OSError:
            # A moved log or a volume without locking supplies no evidence.
            pass
    return False


def job_left(process, mark, log, probe=None):
    """Called after reaping the leader, before returning a place to the pool."""
    return bool(marked_pids(mark)) or unmarked_child(process.pid, log, probe)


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


def end_job(process, mark, grace, interval=0.1, rounds=50, *, log=None, probe=None):
    """Send SIGINT once, wait the grace period, then kill what still carries the mark.

    Returns True when the leader has ended and no remaining job process was found.
    """
    group = process.pid
    # The group is signalled only while its first process lives, so that a reused number is never hit.
    send(marked_pids(mark), group if process.poll() is None else None, signal.SIGINT)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if process.poll() is not None and not job_left(process, mark, log, probe):
            return True
        time.sleep(interval)
    for _ in range(rounds):
        left = marked_pids(mark)
        alive = process.poll() is None
        if not left and not alive:
            return not unmarked_child(group, log, probe)
        send(left, group if alive else None, signal.SIGKILL)
        if alive:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        time.sleep(interval)
    process.poll()
    return process.returncode is not None and not job_left(process, mark, log, probe)
