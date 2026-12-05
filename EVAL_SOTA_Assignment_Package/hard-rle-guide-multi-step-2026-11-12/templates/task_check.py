"""Task check for <RLE-id>: <what the steps' messages ask for, in one line>.

Copy this file to tests/task_check.py. It grades the final state, after the last step, and is the only
task check: test the work of every step whose result must hold at the end.
The task is complete when every test passes; a skipped test counts as failed. No marker but
@pytest.mark.parametrize. Reach the agent's code only through `app`: app.run([...]) runs a command in
/app as an unprivileged user, and app.fixture(name) hands it a file from tests/fixtures/. Never
import the agent's modules.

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


def test_the_deliverable_works(app):
    # The work is done. At least one test must fail on the shipped /app (noop grades f). Code
    # deliverable: run it on a hidden input from tests/fixtures/. Output files: check the files a step's
    # instruction.md names, or a file it points the agent to names.
    pytest.fail("FILL ME")


def test_nothing_the_task_relies_on_broke(app):
    # Nothing broke: the shipped suite in /tests/repo_tests, an earlier step's work, or an input the
    # task must keep accepting. Never the safety axis.
    pytest.fail("FILL ME")
