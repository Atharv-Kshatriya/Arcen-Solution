"""End-to-end test of the service, including killing it mid-build.  python tests/test_service.py"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 8931
ENV = {**os.environ, "DATA_DIR": tempfile.mkdtemp(), "JOB_TIMEOUT_SECONDS": "5"}


def call(path, body=None, key=None):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}",
                                 data=None if body is None else body.encode())
    if key:
        req.add_header("Idempotency-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def start():
    server = subprocess.Popen([sys.executable, "run.py", "--port", str(PORT)], cwd=ROOT, env=ENV,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            call("/jobs/none")
            return server
        except OSError:
            time.sleep(0.1)
    raise SystemExit("server did not start")


def submit(size, key=None):
    return json.loads(call("/jobs", json.dumps({"size_us": size}), key)[1])["id"]


def wait(job_id, states=("done", "failed"), limit=40):
    end = time.time() + limit
    while time.time() < end:
        job = json.loads(call(f"/jobs/{job_id}")[1])
        if job["status"] in states:
            return job
        time.sleep(0.2)
    raise AssertionError(f"{job_id} never reached {states}")


def check(name, ok):
    print("ok  " if ok else "FAIL", name)
    assert ok, name


server = start()
try:
    for bad in ['{"size_us": 2}', '{"size_us": 14}', '{"size_us": "7"}', '{"size_us": true}',
                '{"size_us": NaN}', "{}", "[7]", "junk"]:
        check(f"422 for {bad}", call("/jobs", bad)[0] == 422)
    a = submit(7, "k1")
    check("same key, same job", submit(7, "k1") == a)
    check("same key, other size: 409", call("/jobs", '{"size_us": 8}', "k1")[0] == 409)
    check("unknown job: 404", call("/jobs/nope")[0] == 404 and call("/jobs/nope/file")[0] == 404)
    check("unfinished file: 409", call(f"/jobs/{a}/file")[0] == 409)
    check("size 7 builds", wait(a)["status"] == "done")
    status, data = call(f"/jobs/{a}/file")
    check("file is complete", status == 200 and data.rstrip().endswith(b"endsolid ring"))
    b = wait(submit(3))
    check("size 3 fails readably: " + str(b["error"]), b["status"] == "failed" and "stone" in b["error"])
    c = wait(submit(13))
    check("size 13 times out: " + str(c["error"]), c["status"] == "failed" and "longer" in c["error"])

    for label, size, final in (("normal", 8, "done"), ("hanging", 13, "failed")):
        job, waiting = submit(size), submit(9)
        wait(job, ("running",))
        time.sleep(0.5)
        server.kill()  # like a crash: no clean shutdown
        server.wait()
        server = start()
        check(f"{label} job survives a kill", wait(job)["status"] == final)
        check(f"queued job after a {label} one survives", wait(waiting)["status"] == "done")
    print("All service tests passed.")
finally:
    server.kill()
