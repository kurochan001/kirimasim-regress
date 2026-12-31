# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run one submitted command and save its raw outcome for the coordinator."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from kirimasim_regress.run.processes import MARK, end_job, job_left, open_log

SCHEMA = "kirimasim-regress.slurm/1"
STATUS = "slurm-result.json"
STARTED = "slurm-started.json"
CANCEL = "slurm-cancel"


def utc_time():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def worker(request, directory, batch, identity):
    interrupted = False
    process = None
    result = {**identity, "start": None, "end": None, "class": None, "reason": "", "exit_code": None, "cleanup": True}

    def interrupt(_signum, _frame):
        nonlocal interrupted
        interrupted = True

    def cancelled():
        return interrupted or (batch / CANCEL).is_file() or (directory / CANCEL).is_file()

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, interrupt)
    mark = request["mark"]
    try:
        if cancelled():
            result.update({"class": "not run", "reason": "interrupted"})
            return
        for setting in request["inputs"]:
            source = Path(setting["file"])
            with source.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != setting["sha256"]:
                    raise ValueError(f"the settings file {setting['kind']} changed before execution")
            if setting["copy"]:
                shutil.copyfile(source, directory / setting["copy"])
        env = {**os.environ, **request["env"], MARK: mark}
        if request["path"]:
            env["PATH"] = os.pathsep.join([*request["path"], env.get("PATH", "")])
        with open_log(directory) as log:
            if cancelled():
                result.update({"class": "not run", "reason": "interrupted"})
                return
            result["start"] = utc_time()
            write_json(directory / STARTED, {**identity, "start": result["start"]})
            process = subprocess.Popen(request["command"], cwd=request["cwd"], env=env, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            deadline = time.monotonic() + request["seconds"]
            while process.poll() is None:
                if cancelled():
                    result.update({"class": "not run", "reason": "interrupted"})
                    break
                if time.monotonic() >= deadline:
                    result.update({"class": "timeout", "reason": request["timeout_reason"]})
                    break
                if os.fstat(log.fileno()).st_size > request["log_limit"]:
                    result.update({"class": "error", "reason": "log limit"})
                    break
                time.sleep(0.05)
    except (OSError, ValueError) as error:
        result.update({"class": "error", "reason": f"worker: {error}"})
    finally:
        if process is not None:
            if process.poll() is None or job_left(process, mark, log):
                result["cleanup"] = end_job(process, mark, request["grace"], log=log)
            result["exit_code"] = process.returncode
        result["end"] = utc_time()
        write_json(directory / STATUS, result)


def main(manifest):
    path = Path(manifest).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    index = int(os.environ["SLURM_ARRAY_TASK_ID"])
    job = int(os.environ["SLURM_ARRAY_JOB_ID"])
    if data.get("schema") != SCHEMA or not 0 <= index < len(data["jobs"]):
        raise ValueError("invalid Slurm worker manifest or array index")
    request = data["jobs"][index]
    directory = Path(request["directory"]).resolve()
    if not directory.is_relative_to(path.parents[2]):
        raise ValueError("Slurm attempt output is outside the regression")
    worker(request, directory, path.parent, {"schema": SCHEMA, "job": job, "index": index})


if __name__ == "__main__":
    main(sys.argv[1])
