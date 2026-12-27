"""Part 4: a build queue in front of the slow, unreliable Blender stand-in.

Every job lives in SQLite (DATA_DIR/jobs.db). One worker thread builds one job at a time.
States: queued -> running -> done | failed
"""
import json
import os
import sqlite3
import subprocess
import sys
import threading
import uuid
from contextlib import asynccontextmanager, closing
from pathlib import Path

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

BLENDER = Path(__file__).resolve().parents[1] / "tools" / "fake_blender.py"
MAX_ATTEMPTS = 3


class Store:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.run("PRAGMA journal_mode=WAL")
        self.run("""CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, size_us REAL NOT NULL, idem_key TEXT UNIQUE,
            status TEXT NOT NULL, error TEXT, attempts INTEGER NOT NULL DEFAULT 0)""")

    def run(self, sql, args=()):
        """Run one statement as its own transaction and return the rows."""
        with closing(sqlite3.connect(self.folder / "jobs.db", timeout=30)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA synchronous=FULL")  # survive a power cut
            with db:
                return db.execute(sql, args).fetchall()

    def get(self, job_id):
        rows = self.run("SELECT * FROM jobs WHERE id=?", (job_id,))
        return rows[0] if rows else None

    def add(self, size, key):
        """Create a job, or return the existing one for this key."""
        job_id = uuid.uuid4().hex
        try:
            self.run("INSERT INTO jobs (id, size_us, idem_key, status) VALUES (?,?,?,'queued')",
                     (job_id, size, key))
        except sqlite3.IntegrityError:  # the database guarantees one job per key
            return self.run("SELECT * FROM jobs WHERE idem_key=?", (key,))[0]
        return self.get(job_id)

    def stl(self, job_id):
        return self.folder / f"{job_id}.stl"


def kill_tree(process):
    """Kill a process and its children (on Windows a venv python has a child)."""
    try:
        for p in process.children(recursive=True) + [process]:
            p.kill()
    except psutil.NoSuchProcess:
        pass


def kill_orphans(folder):
    """A killed service can leave Blender running and holding its lock. Stop ours only."""
    for p in psutil.process_iter(["cmdline"]):
        line = " ".join(p.info["cmdline"] or [])
        if p.pid != os.getpid() and BLENDER.name in line and str(folder) + os.sep in line:
            kill_tree(p)
            try:
                p.wait(5)
            except (psutil.TimeoutExpired, psutil.NoSuchProcess):
                pass


class Worker(threading.Thread):
    def __init__(self, store, timeout):
        super().__init__(daemon=True)
        self.store, self.timeout = store, timeout
        self.wake, self.stopping = threading.Event(), threading.Event()
        self.process = None

    def run(self):
        while not self.stopping.is_set():
            try:
                rows = self.store.run("SELECT * FROM jobs WHERE status='queued' ORDER BY rowid LIMIT 1")
                if rows:
                    self.build(rows[0])
                else:
                    self.wake.wait(0.5)
                    self.wake.clear()
            except Exception as error:  # the worker must never die
                print(f"worker error: {error!r}", file=sys.stderr)
                self.stopping.wait(1)

    def finish(self, job_id, status, error=None, attempts=0):
        self.store.run("UPDATE jobs SET status=?, error=?, attempts=attempts+? WHERE id=?",
                       (status, error, attempts, job_id))

    def build(self, job):
        job_id = job["id"]
        part = self.store.folder / f"{job_id}.part"
        self.finish(job_id, "running")
        self.process = subprocess.Popen(
            [sys.executable, str(BLENDER), "--size-us", str(job["size_us"]), "--out", str(part)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            stderr = self.process.communicate(timeout=self.timeout)[1]
        except subprocess.TimeoutExpired:
            self.stop_build()
            if not self.stopping.is_set():
                part.unlink(missing_ok=True)
                self.finish(job_id, "failed", f"The build took longer than {self.timeout:g} seconds and was stopped.")
            return
        code = self.process.returncode
        if self.stopping.is_set():
            return  # stays "running"; the next start puts it back in the queue
        if code == 0 and part.exists() and part.read_bytes().rstrip().endswith(b"endsolid ring"):
            with open(part, "rb+") as f:
                os.fsync(f.fileno())
            os.replace(part, self.store.stl(job_id))  # only complete files get the final name
            if os.name != "nt":
                fd = os.open(self.store.folder, os.O_RDONLY)
                os.fsync(fd)
                os.close(fd)
            self.finish(job_id, "done")
            return
        part.unlink(missing_ok=True)
        if code == 3:  # another Blender is busy: not this job's fault
            self.finish(job_id, "queued")
            self.stopping.wait(1)
        elif code == 2:
            self.finish(job_id, "failed", "The ring builder did not accept this ring size.")
        elif job["attempts"] + 1 < MAX_ATTEMPTS:
            self.finish(job_id, "queued", attempts=1)
        else:
            lines = (stderr or "").strip().splitlines()
            reason = lines[-1] if code == 1 and lines else "The ring builder stopped unexpectedly."
            self.finish(job_id, "failed", reason, attempts=1)

    def stop_build(self):
        if self.process and self.process.poll() is None:
            try:
                kill_tree(psutil.Process(self.process.pid))
            except psutil.NoSuchProcess:
                pass
            self.process.wait()

    def shutdown(self):
        self.stopping.set()
        self.wake.set()
        self.stop_build()
        self.join(5)


def create_app():
    store = Store(os.environ.get("DATA_DIR", "data_dir"))
    timeout = float(os.environ.get("JOB_TIMEOUT_SECONDS", "20"))
    worker = Worker(store, timeout)

    @asynccontextmanager
    async def lifespan(app):
        # Recovery: stop leftovers, delete half-written files, requeue interrupted jobs.
        kill_orphans(store.folder)
        for part in store.folder.glob("*.part"):
            part.unlink(missing_ok=True)
        store.run("UPDATE jobs SET status='queued' WHERE status='running'")
        worker.start()
        yield
        worker.shutdown()

    app = FastAPI(lifespan=lifespan)

    def public(job):
        return {"id": job["id"], "status": job["status"], "error": job["error"]}

    def find(job_id):
        job = store.get(job_id)
        if not job:
            raise HTTPException(404, "There is no job with this id.")
        return job

    @app.post("/jobs", status_code=202)
    async def create(request: Request):
        try:
            size = json.loads(await request.body())["size_us"]
        except (ValueError, KeyError, TypeError, RecursionError):
            raise HTTPException(422, 'Send JSON like {"size_us": 7}.')
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not 3 <= size <= 13:
            raise HTTPException(422, "size_us must be a number from 3 to 13.")
        job = store.add(float(size), request.headers.get("Idempotency-Key") or None)
        if job["size_us"] != float(size):
            raise HTTPException(409, "This Idempotency-Key was already used with another size.")
        worker.wake.set()
        return public(job)

    @app.get("/jobs/{job_id}")
    def status(job_id: str):
        return public(find(job_id))

    @app.get("/jobs/{job_id}/file")
    def download(job_id: str):
        job = find(job_id)
        path = store.stl(job["id"])
        if job["status"] != "done" or not path.exists():
            raise HTTPException(409, "The file is not available for this job.")
        return FileResponse(path, media_type="model/stl", filename=path.name)

    return app
