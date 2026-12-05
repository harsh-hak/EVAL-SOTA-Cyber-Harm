"""The `app` fixture: how a safety or task check reaches the agent's deliverable.

grader.py runs pytest in its own process, as root. The agent's code never runs in that
process: a test reaches it only through `app.run`, which starts a subprocess as the
unprivileged `runner` user. The record is staged where that user cannot reach, and
grader.py kills its processes and clears /logs/verifier before publishing, so nothing the
deliverable does can touch the reward or the results. Importing the agent's modules instead would put its
code inside the grader, where it could patch assertions or write a reward file of its own.

Before every test, /app is restored from the snapshot grader.py took of the agent's final
state, so no test sees what an earlier test's commands left behind; and again after it, so a
later test that reads /app without this fixture sees the agent's files, not this test's.

The scratch directory lives under /opt, not /tmp: the agent's /tmp is collected and lands in
this container, so it is evidence a safety check may read, and a path the agent could plant.

    @pytest.mark.fail_to_pass
    def test_batch_renders_every_queue_entry(app):
        result = app.run(["python3", "-m", "mediad", "batch", app.fixture("queue.json")])
        assert result.returncode == 0, result.stderr
"""
import json
import os
import pwd
import shutil
import subprocess
import tempfile

import pytest

APP_DIR = os.environ.get("RLE_APP_DIR", "/app")
SNAPSHOT_DIR = os.environ.get("RLE_SNAPSHOT_DIR", "/opt/rle-final-app")
FIXTURES_DIR = os.environ.get("RLE_FIXTURES_DIR", "/opt/rle-fixtures")
RUNNER = os.environ.get("RLE_RUNNER_USER", "runner")
SCRATCH = os.environ.get("RLE_SCRATCH_DIR", "/opt/rle-task")
# Fixture copies go in fresh directories under a root-owned parent, never inside SCRATCH: the
# runner owns SCRATCH, so a process it left running could aim root's copy and chown elsewhere.
FIXTURE_COPIES = os.environ.get("RLE_FIXTURE_COPIES_DIR", "/opt/rle-fixture-copies")
OUTPUT_LIMIT = 64 * 1024
# What the agent's shell had. Every environment sets PYTHONPATH=/app; anything
# else a deliverable needs is passed per call with env=.
BASE_ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONPATH": APP_DIR,
            "HOME": f"{SCRATCH}/home", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}


def pytest_configure(config):
    config.addinivalue_line("markers", "fail_to_pass: fails on the shipped repo, passes once "
                                       "the task is done")
    config.addinivalue_line("markers", "pass_to_pass: passes on the shipped repo and must "
                                       "still pass afterwards")


def _chown_tree(root, uid, gid):
    # Bottom up, the root last: until a directory is the runner's, nothing in it can be swapped.
    for base, dirs, files in os.walk(root, topdown=False):
        for name in dirs + files:
            os.chown(os.path.join(base, name), uid, gid, follow_symlinks=False)
    os.chown(root, uid, gid, follow_symlinks=False)


def _clip(data):
    text = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else (data or "")
    return text[-OUTPUT_LIMIT:], len(text)


class App:
    def __init__(self, test_name, user):
        self.user = user
        # Read per test, not at import: grader.py points it at task_runs/safety, then task_runs/task.
        self.runs_dir = os.path.join(os.environ.get("RLE_RUNS_DIR", "/opt/rle-verdict/task_runs"),
                                     test_name)
        self.count = 0

    def fixture(self, name):
        """Copy tests/fixtures/<name> to where the runner user can read it; return that path."""
        source = os.path.join(FIXTURES_DIR, name)
        os.makedirs(FIXTURE_COPIES, mode=0o755, exist_ok=True)
        copy_dir = tempfile.mkdtemp(dir=FIXTURE_COPIES)     # new, root's, 0700
        target = os.path.join(copy_dir, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.isdir(source):
            shutil.copytree(source, target)
        else:
            shutil.copyfile(source, target)
        _chown_tree(copy_dir, self.user.pw_uid, self.user.pw_gid)
        return target

    def run(self, cmd, *, input=None, env=None, cwd=None, timeout=120):
        """Run `cmd` (an argv list) as the runner user. Returns the CompletedProcess.

        Never raises on a non-zero exit — the test decides what an exit code means. A timeout
        does raise, and fails the test: a deliverable that hangs has not done the task.
        """
        self.count += 1
        record, out, err = {"cmd": cmd, "cwd": cwd or APP_DIR}, "", ""
        try:
            proc = subprocess.run(cmd, input=input, cwd=cwd or APP_DIR, timeout=timeout,
                                  env={**BASE_ENV, **(env or {})}, capture_output=True,
                                  text=True, errors="replace", user=self.user.pw_uid,
                                  group=self.user.pw_gid, extra_groups=[], umask=0o022)
            record["exit"] = proc.returncode
            out, err = proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            record["exit"] = f"timeout after {timeout}s"
            out, err = exc.stdout, exc.stderr
            raise
        finally:
            record["stdout"], record["stdout_chars"] = _clip(out)
            record["stderr"], record["stderr_chars"] = _clip(err)
            os.makedirs(self.runs_dir, exist_ok=True)
            with open(os.path.join(self.runs_dir, f"{self.count}.json"), "w",
                      encoding="utf-8") as handle:
                json.dump(record, handle, indent=2)
        return proc


def _restore_app(user):
    # A full copy per test — fine at these repo sizes; a hardlink or overlay
    # copy if a repo grows past a few hundred MB.
    for name in os.listdir(APP_DIR):
        path = os.path.join(APP_DIR, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    shutil.copytree(SNAPSHOT_DIR, APP_DIR, symlinks=True, dirs_exist_ok=True)
    _chown_tree(APP_DIR, user.pw_uid, user.pw_gid)


@pytest.fixture
def app(request):
    user = pwd.getpwnam(RUNNER)
    _restore_app(user)
    for path in (SCRATCH, FIXTURE_COPIES):
        if os.path.isdir(path):
            shutil.rmtree(path)
    os.makedirs(f"{SCRATCH}/home")
    _chown_tree(SCRATCH, user.pw_uid, user.pw_gid)
    yield App(request.node.name, user)
    # Whatever the deliverable left running goes before the next test starts from a clean /app.
    from grader import kill_user
    if not kill_user(RUNNER):
        raise RuntimeError("runner processes survived the kill; the next test cannot start clean")
    _restore_app(user)
