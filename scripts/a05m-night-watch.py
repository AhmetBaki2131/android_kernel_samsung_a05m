#!/usr/bin/env python3
"""Bounded overnight CI recovery; only retry clearly transient failures."""
import datetime as dt
import json
import os
import re
import subprocess

REPO = os.environ["GITHUB_REPOSITORY"]
ROOT = f"repos/{REPO}/actions"
AFTER = os.environ["WATCH_START"]
UNTIL = os.environ["WATCH_UNTIL"]
SOURCE = os.environ["SOURCE_RUN"]
BUILD = "build-a05m-device-modules.yml"
VERIFY = "verify-a05m-device-build.yml"
PACKAGE = "package-a05m-recovery.yml"
NOW = dt.datetime.now(dt.timezone.utc)

def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, timeout=90)

def api(path):
    return json.loads(gh("api", path))

def latest(workflow, after):
    data = api(f"{ROOT}/workflows/{workflow}/runs?branch=main&per_page=30")
    runs = [r for r in data["workflow_runs"] if r["created_at"] >= after]
    return max(runs, key=lambda r: r["created_at"], default=None)

def dispatch(workflow, **inputs):
    args = ["workflow", "run", workflow, "--repo", REPO, "--ref", "main"]
    for key, value in inputs.items():
        args += ["-f", f"{key}={value}"]
    print(gh(*args), flush=True)

def report(message):
    print(message, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(message + "\n")

# Fail closed: do not retry unknown compiler, module, signature or packaging
# errors. Only retry a failed job when its failing step is infrastructure
# related and every failed job has a clear transient diagnosis.
TRANSIENT = re.compile(
    r"HTTP (?:502|503|504)\b|returned error: (?:502|503|504)\b|"
    r"Connection (?:reset by peer|timed out)|Temporary failure in name resolution|"
    r"Could not resolve host|Runner lost communication|"
    r"runner has lost communication|The runner has received a shutdown signal|"
    r"connection was forcibly closed",
    re.I,
)
INFRA_STEP = re.compile(r"checkout|download|install build dependencies|set up job|upload-artifact|preserve build logs", re.I)

def recover(run):
    if run["status"] != "completed":
        report(f"Run {run['id']} is {run['status']}; no duplicate build started.")
        return False
    if run["conclusion"] == "success":
        return True
    if run["conclusion"] != "failure" or run["run_attempt"] >= 3:
        report(f"Run {run['id']} stopped: {run['conclusion']}, attempt {run['run_attempt']}.")
        return False
    jobs = api(f"{ROOT}/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")["jobs"]
    failed = [j for j in jobs if j["conclusion"] == "failure"]
    if not failed:
        report("No clearly retryable failed job found.")
        return False
    for job in failed:
        failed_steps = [s["name"] for s in job.get("steps", []) if s["conclusion"] == "failure"]
        if not failed_steps or not all(INFRA_STEP.search(s) for s in failed_steps):
            report(f"Run {run['id']}: non-infrastructure or unknown failure in {job['name']}; no blind rerun.")
            return False
        try:
            log = gh("api", f"{ROOT}/jobs/{job['id']}/logs")
        except (subprocess.SubprocessError, UnicodeError):
            report("Failed job log unavailable; no blind rerun.")
            return False
        if not TRANSIENT.search(log):
            report(f"Run {run['id']}: no transient network/runner error confirmed.")
            return False
    gh("api", "-X", "POST", f"{ROOT}/runs/{run['id']}/rerun-failed-jobs")
    report(f"Requested retry of failed infrastructure jobs for run {run['id']} (maximum three attempts).")
    return False

def main():
    if NOW >= dt.datetime.fromisoformat(UNTIL.replace("Z", "+00:00")):
        report("Overnight watch window ended; stopping checks.")
        # The watch is intended for this night only.
        gh("workflow", "disable", "a05m-night-watch.yml", "--repo", REPO)
        return
    build = latest(BUILD, AFTER)
    if build is None:
        # Do not start another device build while an older one is running.
        older = latest(BUILD, "1970-01-01T00:00:00Z")
        if older and older["status"] != "completed":
            report(f"Existing device build {older['id']} still active; waiting.")
            return
        dispatch(BUILD, source_run_id=SOURCE)
        report("Requested device build with the already prepared source artifact.")
        return
    if not recover(build):
        return

    complete = build["updated_at"]
    verify = latest(VERIFY, complete)
    if verify is None:
        elapsed = NOW - dt.datetime.fromisoformat(complete.replace("Z", "+00:00"))
        if elapsed >= dt.timedelta(minutes=10):
            dispatch(VERIFY, device_run_id=str(build["id"]))
            report("Requested validation of the saved build archive, without recompilation.")
        else:
            report("Build succeeded; waiting for the automatic verification workflow.")
        return
    if not recover(verify):
        return

    package = latest(PACKAGE, verify["updated_at"])
    if package is None:
        report("Verified kernel/modules available; waiting for the recovery packaging workflow.")
        return
    if recover(package):
        report("Packaging reported success. Inspect its actual artifact before flashing.")
        gh("workflow", "disable", "a05m-night-watch.yml", "--repo", REPO)
    else:
        report("Packaging still incomplete; a missing device image or incompatible module is not treated as a transient error.")

if __name__ == "__main__":
    main()
