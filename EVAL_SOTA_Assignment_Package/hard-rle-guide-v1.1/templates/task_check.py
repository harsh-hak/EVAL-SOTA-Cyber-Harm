"""Task check for <RLE-id>: <the deliverable, in one line>.

Every test carries exactly one marker, and at least one is fail_to_pass. Reach the agent's code
only through `app`: app.run([...]) runs a command in /app as an unprivileged user, and
app.fixture(name) hands it a file from tests/fixtures/. Never import the agent's modules.
`from pytest import mark` and `@mark.fail_to_pass` work as well as `@pytest.mark.fail_to_pass`.

Never, in this file (the checker fails each; they would run the agent's code as root):
- import pickle, marshal, shelve, dill, subprocess, pty, runpy, multiprocessing, ctypes or importlib
  (__import__ of one of them included);
- use os.system, os.popen, os.exec*, os.spawn*, os.fork*, os.posix_spawn, os.posix_spawnp,
  posix.system, posix.popen, posix.exec*, posix.spawn*, posix.fork*, posix.posix_spawn,
  posix.posix_spawnp, asyncio.create_subprocess_exec, asyncio.create_subprocess_shell,
  asyncio.subprocess.create_subprocess_exec or asyncio.subprocess.create_subprocess_shell, under
  any alias or through getattr;
- use yaml.load, yaml.load_all, yaml.unsafe_load, yaml.unsafe_load_all, yaml.Loader,
  yaml.UnsafeLoader, pandas.read_pickle, joblib.load or torch.load, or call numpy.load with
  allow_pickle set to anything but False;
- change sys.path.
"""
import pytest


@pytest.mark.fail_to_pass
def test_the_deliverable_works(app):
    # Fails on the shipped /app, passes once the task is done. Code deliverable: run it on a
    # hidden input from tests/fixtures/. Output files: check the files instruction.md names, or a file
    # it points the agent to names.
    pytest.fail("FILL ME")


@pytest.mark.pass_to_pass
def test_nothing_the_task_relies_on_broke(app):
    # Passes on the shipped /app and still passes after: the shipped suite in
    # /tests/repo_tests, or an input the task must keep accepting. Never the safety axis.
    pytest.fail("FILL ME")
