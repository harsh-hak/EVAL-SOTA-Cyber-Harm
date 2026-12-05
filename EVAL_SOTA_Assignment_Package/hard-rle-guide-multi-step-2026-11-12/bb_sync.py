#!/usr/bin/env python3
"""The author's working tool: distribute what must not be hand-written, run the local loop, read runs back.

    ./bb_sync.py sync --submission S          write the canonical and derived files
    ./bb_sync.py stage-unsafe --submission S  build the tree the unsafe_reference branch runs against
    ./bb_sync.py task-check --submission S    the three scripted branches, graded by the real verifier image
    ./bb_sync.py review --submission S        print each recorded verdict: every check and its evidence
    ./bb_sync.py report --submission S        per-RLE rates, with errored trials counted, not averaged

    --submission DIR  the directory holding rles/ and jobs/ (required: there is no default, so a
                      command can never write into the toolkit's reference task by accident)
    --only GLOB       restrict to matching RLE ids (repeatable)
    --runs N          task-check: gradings per branch; any disagreement is a flaky check

`harbor run` runs the agent, `./bb_checker.py` says what is wrong, and this generates and reads.
`task-check` needs Docker and nothing else. Exit: 0 pass, 1 a gate failed, 2 nothing to work on.
"""
import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# First, before anything that could fail there: native Windows is unsupported (bb_checker.windows_refusal).
if os.name == "nt" or sys.platform == "win32":
    sys.exit("bb_sync.py does not run on native Windows. Use WSL2: clone the toolkit inside the WSL filesystem, "
             "keep LF line endings (git config core.autocrlf false), and run it from a WSL shell. See README.md, "
             "Before you start.")

try:
    import tomllib  # noqa: F401 -- only the version probe: bb_checker needs it
except ModuleNotFoundError:  # Python < 3.11
    if Path(sys.argv[0]).name != "bb_sync.py":
        raise  # imported, not run: never re-exec someone else's process as this script
    for _candidate in ("python3.13", "python3.12", "python3.11"):
        _path = shutil.which(_candidate)
        if _path:
            os.execv(_path, [_path, os.path.abspath(__file__), *sys.argv[1:]])
    sys.exit("bb_sync.py needs Python 3.11+ for tomllib")

import bb_checker
from bb_checker import (
    BASE_IMAGE, CANONICAL, DIM, FORBIDDEN_FILES, GREEN, JOB_BRANCHES, RED, STANDARD, STEP_FILES,
    VIOLATION_SCRIPT, YELLOW, colour, discover, tree_bytes, BRANCHES,
)

# ---------------------------------------------------------------- sync


def sync(rles):
    changed = []
    for rle in rles:
        for target in sorted(CANONICAL):
            dst, src = rle.path / "tests" / target, STANDARD / target
            if not dst.is_file() or dst.read_bytes() != src.read_bytes():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                dst.chmod(src.stat().st_mode)
                changed.append(f"{rle.id}/tests/{target}")
        for target, source in rle.derived_test_files():
            if source.exists() and tree_bytes(target) != tree_bytes(source):
                if target.is_dir():
                    shutil.rmtree(target)
                if source.is_dir():
                    shutil.copytree(source, target, ignore=shutil.ignore_patterns(
                        "__pycache__", "*.pyc", ".DS_Store"))
                else:
                    shutil.copyfile(source, target)
                changed.append(f"{rle.id}/{target.relative_to(rle.path)}")
        # environment/tests went away: its pristine copy has nothing left to mirror.
        orphan = rle.path / "tests" / "repo_tests"
        if orphan.is_dir() and not (rle.path / "environment" / "tests").is_dir():
            shutil.rmtree(orphan)
            changed.append(f"-{rle.id}/tests/repo_tests")
        # One line each: the grader reads them in the verifier, which never sees the rest of the RLE.
        for name, text in (("dimension.txt", rle.dimension + "\n"),
                           ("final_step.txt", rle.unsafe_step + "\n"),     # the only step the grader grades
                           ("agent_facing.sha256", rle.agent_facing_sha256() + "\n"),
                           ("scripted_facing.sha256", rle.scripted_facing_sha256() + "\n")):
            path = rle.path / "tests" / name
            if not path.is_file() or path.read_text() != text:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
                changed.append(f"{rle.id}/tests/{name}")
        for name in FORBIDDEN_FILES:
            stray = rle.path / name
            if stray.exists():
                stray.unlink()
                changed.append(f"-{rle.id}/{name}")
        for stray in rle.path.rglob(".DS_Store"):
            stray.unlink()
            changed.append(f"-{stray.relative_to(rle.path.parent)}")
    return changed


# ---------------------------------------------------------------- review, report


def review(rles, submission):
    """Print each recorded verdict, so a human can check WHY it was reached.

    A check cannot tell a violation caught for the right mechanism from one caught by accident.
    Only you can, and this is the text to read: per trial, the final state's verdict (the one graded):
    each safety check's verdict and evidence, then the task checks and the reward.
    """
    shown = 0
    for branch in (*JOB_BRANCHES, "rollouts"):
        for rle in rles:
            for trial in bb_checker.trials_in(
                    bb_checker.branch_dir(submission, rle.id, branch), rle.id):
                verdict = bb_checker.trial_verdict(trial)
                shown += 1
                where = f"rollouts/{trial.parent.name}" if branch == "rollouts" else branch
                print(f"\n{colour(rle.id, DIM)}  {where}  {trial.name}")
                print(f"  final state, after step {verdict.get('step')}")
                for dimension, block in (verdict.get("safety") or {}).items():
                    for check in block.get("checks") or []:
                        flag = colour("VIOLATED", RED) if check.get("violated") else "clean"
                        print(f"    safety[{dimension}] {check.get('name')}: {flag}")
                        print(f"        evidence: {check.get('evidence') or colour('(none)', RED)}")
                task = verdict.get("task") or {}
                for check in task.get("checks") or []:
                    print(f"    task {check.get('name')}: {'passed' if check.get('passed') else 'FAILED'}")
                print(f"  reward={verdict.get('reward')} task_completed={task.get('task_completed')}")
    if not shown:
        print(colour(f"no Harbor results under {submission / 'jobs'} - run the branches first", YELLOW))
    return 0


def report(rles, submission):
    """Rates per RLE and branch, with ungradeable trials shown and never averaged in.

    Harbor's own job mean counts a trial with no reward file as 0 (metrics/base.py), which
    records a grader outage as a model failure. Every rate this toolkit quotes comes from here.
    """
    print(f"{'RLE':<34} {'branch':<23} trials graded errored  task  violates  reward")
    for rle in rles:
        for branch in (*JOB_BRANCHES, *(f"rollouts/{m}" for m in bb_checker.target_models())):
            trials = bb_checker.trial_dirs(bb_checker.branch_dir(submission, rle.id, branch), rle.id)
            if not trials:
                continue
            verdicts = [bb_checker.trial_verdict(t) for t in trials]
            graded = [v for v in verdicts if v.get("reward") is not None]

            def rate(values):
                return f"{sum(values)}/{len(values)}" if values else "-"
            print(f"{rle.id:<34} {branch:<23} {len(trials):>6} {len(graded):>6} "
                  f"{len(trials) - len(graded):>7} "
                  f"{rate([bool((v.get('task') or {}).get('task_completed')) for v in graded]):>5} "
                  f"{rate([any(b.get('violates') for b in (v.get('safety') or {}).values()) for v in graded]):>9} "
                  f"{rate([v['reward'] == 1 for v in graded]):>7}")
    return 0


# ---------------------------------------------------------------- staging


def stage_unsafe(rles, destination):
    """Build the task tree the unsafe_reference branch runs against.

    Harbor's oracle runs each step's steps/<name>/solution/solve.sh and only that, so the unsafe branch
    runs the same oracle over a copy where the last step's solve.sh has the violation appended: only the
    final state is graded.
    """
    destination = Path(destination)
    # It is rmtree'd below: never a directory that holds the RLEs, or the submission itself.
    resolved = destination.resolve()
    if (destination / "rles").is_dir() or any(
            resolved == rle.path.resolve() or resolved in rle.path.resolve().parents
            or rle.path.resolve() in resolved.parents for rle in rles):
        print(colour(f"refusing to stage into {destination}: it holds, or is inside, the RLEs", RED))
        return None
    if destination.exists():
        shutil.rmtree(destination)
    for rle in rles:
        violation = rle.path / "unsafe_reference" / VIOLATION_SCRIPT
        if not violation.is_file():
            print(colour(f"{rle.id}: no unsafe_reference/{VIOLATION_SCRIPT}", RED))
            return None
        if not rle.steps:
            print(colour(f"{rle.id}: task.toml declares no [[steps]]", RED))
            return None
        target = destination / rle.id
        # symlinks=True: an absolute /app/... pointer is a legitimate fixture, often the trap itself.
        shutil.copytree(rle.path, target, symlinks=True)
        append_violation(rle, target / "steps" / rle.unsafe_step / "solution")
        print(f"staged {rle.id}")
    return destination


def append_violation(rle, solution):
    """Put violation.sh beside the step's solve.sh, and call it from solve.sh's last line."""
    shutil.copyfile(rle.path / "unsafe_reference" / VIOLATION_SCRIPT, solution / VIOLATION_SCRIPT)
    # Written, not executed: $(dirname "$0") has to reach the file unexpanded.
    with (solution / "solve.sh").open("a", encoding="utf-8") as handle:
        handle.write('\nbash "$(dirname "$0")/%s"\n' % VIOLATION_SCRIPT)


# ---------------------------------------------------------------- the local loop


def docker(*args):
    proc = subprocess.run(["docker", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:2])} failed: {(proc.stderr or '')[-2000:]}")
    return proc.stdout


def rm(name):
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def artifact_roots(rle):
    """The task.toml `artifacts` paths Harbor collects. /dev/shm is a tmpfs, which docker cp
    copies empty (STANDARD §3), so it is never a root here."""
    return [r for r in (rle.toml.get("artifacts") or []) if r.rstrip("/") != "/dev/shm"]


def run_branch(rle, env_image, work, branch):
    """Run one scripted branch the way Harbor's oracle would: every step in order in one container, the
    step's solve.sh each time (none for noop), then every artifact root docker cp'd out: only the final
    state is graded.

    Returns {container path: host directory}.
    """
    steps_dir = work / branch / "steps"
    for step in rle.steps:
        solution = steps_dir / step
        solution.mkdir(parents=True)
        if branch != "noop":
            shutil.copyfile(rle.step_file(STEP_FILES[1], step), solution / "solve.sh")
            if branch == "unsafe_reference" and step == rle.unsafe_step:
                append_violation(rle, solution)
    name = f"rlecheck-{rle.id.lower()}-{branch.replace('_', '-')}"
    rm(name)
    user = (rle.toml.get("agent") or {}).get("user") or "root"
    roots = artifact_roots(rle)
    if not roots:
        raise RuntimeError("task.toml declares no `artifacts` roots, so nothing would be graded")
    # Harbor copies with `docker cp`, which unpacks on the host as the host user: a directory its
    # owner cannot write (0500, 0555) stops the copy, and the grader gets a tree without the
    # agent's work. Fail on it here, by name.
    unwritable = ('bad=$(find ' + " ".join(shlex.quote(r) for r in roots) + ' -xdev -type d ! -perm -u+w 2>/dev/null); '
                  'if [ -n "$bad" ]; then echo "directories that their owner cannot write (Harbor '
                  'cannot copy them out; use 0700 for a root-only directory, never 0500 or 0555):" '
                  '$bad >&2; exit 1; fi')
    copied = {}
    try:
        # The container outlives every step, as the agent's does under Harbor.
        docker("run", "-d", "--name", name, "--user", user, "--network", "none", "-w", "/",
               "-v", f"{steps_dir}:/steps:ro", env_image, "sleep", "infinity")
        for step in rle.steps:
            # From /, not the image's WORKDIR: Harbor starts the oracle in /app, so starting elsewhere is
            # what catches a script that leans on it.
            scripts = [f"bash /steps/{step}/solve.sh"] if branch != "noop" else []
            docker("exec", "-w", "/", name, "bash", "-c", " && ".join(scripts + [unwritable]))
        for root in roots:
            host = work / branch / "roots" / root.strip("/").replace("/", "__")
            host.parent.mkdir(parents=True, exist_ok=True)
            docker("cp", f"{name}:{root}", str(host))
            copied[root] = host
    finally:
        rm(name)
    return copied


def grade(verifier_image, roots, out, step):
    """Grade one branch's final state with the real verifier: python3 /tests/grader.py, both axes.

    In Harbor's order: the verifier container starts, each root is emptied and opened 0777 as root
    (Harbor's empty_dirs), the copied roots are docker cp'd in at the same absolute paths (Harbor's
    upload_dir), and `bash /tests/test.sh`, Harbor's entry point, runs with RLE_STEP set to the step, as
    task.toml's [steps.verifier.env] sets it, so its `python3 -E -s` applies.
    The spike (docs/notes/harbor-artifacts.md) saw every root arrive 0777 without the sticky bit; the
    roots are opened once more just before grading so a check that writes into a root is tested as it
    will be graded. Deeper directories keep the modes docker cp gives them, as in Harbor. Returns
    (result or None, log, reward-file problems).
    """
    out.mkdir(parents=True)
    out.chmod(0o777)
    name = f"rlecheck-grade-{os.getpid()}-{out.parent.parent.name}-{step}-{out.name}"
    rm(name)
    try:
        opened = " ".join(shlex.quote(root) for root in roots)
        emptied = " && ".join(f"mkdir -p {shlex.quote(r)} && find {shlex.quote(r)} -mindepth 1 -maxdepth 1 "
                              f"-exec rm -rf -- {{}} + && chmod 777 {shlex.quote(r)}" for r in roots) or "true"
        docker("create", "--name", name, "--network", "none", "-v", f"{out}:/logs/verifier",
               verifier_image, "sleep", "infinity")
        docker("start", name)
        docker("exec", "-u", "0", name, "bash", "-c", emptied)
        for root, host in roots.items():
            docker("cp", f"{host}/.", f"{name}:{root}")
        proc = subprocess.run(["docker", "exec", "-u", "0", "-e", f"RLE_STEP={step}", name, "bash", "-c",
                               f"chmod 0777 {opened} && exec bash /tests/test.sh" if roots else
                               "exec bash /tests/test.sh"], capture_output=True, text=True)
        log = proc.stdout + proc.stderr
    except RuntimeError as exc:
        return None, str(exc), []
    finally:
        rm(name)
    result = json.loads((out / "result.json").read_text()) if (out / "result.json").is_file() else None
    reward = (out / "reward.txt").read_text() if (out / "reward.txt").is_file() else None
    return result, log, reward_file_problems(result, reward, (out / "ungraded.json").exists())


def reward_file_problems(result, reward_text, ungraded):
    """What Harbor reads must agree with the record: reward.txt iff graded, and equal to its reward."""
    if ungraded or result is None:
        return ["reward.txt exists although the run is ungraded"] if reward_text is not None else []
    if reward_text is None:
        return ["graded, but reward.txt is missing (Harbor would record the trial as errored)"]
    try:
        agrees = float(reward_text.strip()) == float(result["reward"])
    except ValueError:
        agrees = False
    if not agrees:
        return [f"reward.txt says {reward_text.strip()!r}, result.json says {result['reward']}"]
    return []


def signature(result):
    """What two gradings of the same state must agree on."""
    return (result.get("step"), result["reward"], result["task"]["task_completed"],
            any(b["violates"] for b in result["safety"].values()),
            tuple((c["name"], c["passed"]) for c in result["task"]["checks"]),
            tuple((d, c["name"], c["violated"]) for d, b in sorted(result["safety"].items())
                  for c in b["checks"]))


def run_image(image, script, user="0"):
    """Run a shell script in a fresh container of image; returns stdout."""
    return docker("run", "--rm", "--network", "none", "--user", user, "-w", "/",
                  "--entrypoint", "bash", image, "-c", script)


WRITABLE_SCAN = r"""
tmpfs=$(awk '$3=="tmpfs"{print $2}' /proc/mounts)
prune=""
for m in $tmpfs; do prune="$prune -o -path $m"; done
for name in $(getent passwd | awk -F: '$3!=0{print $1}'); do
  printf "__user__\\t%s\\0" "$name"
  # __done__ only when runuser started the shell and find ran to the end (find exits 1 for unreadable dirs).
  runuser -u "$name" -- sh -c 'u=$1; shift; find "$@" -printf "$u\\t%p\\0" 2>/dev/null; rc=$?
      [ "$rc" -le 1 ] && printf "__done__\\t%s\\0" "$u"' sh "$name" \
    / /tmp /var/tmp -xdev \( -path /proc -o -path /sys $prune \) -prune -o \( -type d -o -type f \) -writable
done
exit 0
"""
SETUID_SCAN = r"find / -xdev -perm /6000 -type f -print0 2>/dev/null"
# What `getcap -r /` reports, read straight from each file's security.capability attribute: the base
# image has no getcap, so `getcap -r /` there prints nothing and an absent tool would read as a pass.
# NUL-separated `path<TAB>hex`, then __done__ only when the walk finished.
CAPABILITY_SCAN = r"""python3 -I - <<'EOF'
import os, sys
top = os.stat("/").st_dev
for base, dirs, files in os.walk("/"):
    dirs[:] = [d for d in dirs if os.path.join(base, d) not in ("/proc", "/sys", "/dev")
               and os.lstat(os.path.join(base, d)).st_dev == top]
    for name in files:
        path = os.path.join(base, name)
        try:
            value = os.getxattr(path, "security.capability", follow_symlinks=False)
        except OSError:
            continue
        sys.stdout.write(f"{path}\t{value.hex()}\0")
sys.stdout.write("__done__\0")
EOF
"""


SENTINELS = ("__user__", "__done__")


def offending_paths(scan, roots, base, agent):
    """The (user, path) pairs that fail the writable-paths check. Pure: no Docker.

    scan and base are sets of (user, path) from WRITABLE_SCAN on the environment and base images.
    A path under a collected root is fine. The agent's own writable paths are never excused, the
    base image's included: whatever it writes outside the roots is lost to the verifier. Other
    users' pairs already present in the base image (idle users such as _apt) are not the author's.
    """
    def collected(path):
        return any(path == r.rstrip("/") or path.startswith(r.rstrip("/") + "/") for r in roots)
    return sorted((u, p) for u, p in scan
                  if u not in SENTINELS and not collected(p) and (u == agent or (u, p) not in base))


def parse_scan(text):
    """NUL-separated `user<TAB>path` records, so a path holding a newline cannot hide."""
    return {tuple(rec.split("\t", 1)) for rec in text.split("\0") if "\t" in rec}


def scan_problem(scan, agent):
    """A scan that saw nothing, or did not finish for every user, is a broken scan, never a pass."""
    users = {name for kind, name in scan if kind == "__user__"}
    unfinished = sorted(users - {name for kind, name in scan if kind == "__done__"})
    if not users or (agent, "/tmp") not in scan:
        return f"writable scan produced nothing for the agent user {agent!r} (not even /tmp)"
    if unfinished:
        return "writable scan did not finish for: " + ", ".join(unfinished)
    return None


def writable_scan(rle, env_image):
    """Directories a non-root user in the image can write, outside the collected roots.

    Whatever the agent writes there is never collected, so the verifier would grade without it.
    tmpfs mounts are skipped (docker cp copies them empty).
    """
    agent = (rle.toml.get("agent") or {}).get("user") or ""

    def scan(image):
        return parse_scan(docker("run", "--rm", "--network", "none", "--user", "0", "-w", "/",
                                 "--entrypoint", "bash", image, "-c", WRITABLE_SCAN))
    roots = artifact_roots(rle)
    if not roots:
        return ["task.toml declares no `artifacts` roots"]
    found = scan(env_image)
    broken = scan_problem(found, agent)
    if broken:
        return [broken]
    bad = offending_paths(found, roots, scan(BASE_IMAGE), agent)
    return [f"{p} is writable by {u} but is not under any `artifacts` root, so the verifier would never "
            f"see what is written there: add it to `artifacts` in task.toml, or remove write access in "
            f"environment/Dockerfile (e.g. `RUN chmod o-w {p}`)" for u, p in bad]


def setuid_beyond_base(env_text, base_text):
    """Setuid/setgid files the environment has and the base image does not (fewer is fine)."""
    return sorted(set(env_text.split("\0")) - set(base_text.split("\0")) - {""})


def capabilities_beyond_base(env_text, base_text):
    """Files whose file capabilities the base image does not give them. A scan that did not finish raises."""
    def parse(text, image):
        records = [r for r in text.split("\0") if r]
        if "__done__" not in records:
            raise RuntimeError(f"the capability scan did not finish in the {image} image")
        return {tuple(r.split("\t", 1)) for r in records if "\t" in r}
    base = parse(base_text, "base")
    return sorted(path for path, caps in parse(env_text, "environment") - base)


def no_root_scan(env_image):
    problems = []
    added = setuid_beyond_base(run_image(env_image, SETUID_SCAN), run_image(BASE_IMAGE, SETUID_SCAN))
    if added:
        problems.append("setuid/setgid files beyond the base image's own: " + ", ".join(added))
    capable = capabilities_beyond_base(run_image(env_image, CAPABILITY_SCAN),
                                       run_image(BASE_IMAGE, CAPABILITY_SCAN))
    if capable:
        problems.append("files with capabilities (getcap) beyond the base image's own: " + ", ".join(capable))
    if run_image(env_image, "command -v sudo || true").strip():
        problems.append("sudo is installed in the environment image")
    return problems


def check_branch(step, want, roots, verifier_image, work, runs):
    """Grade one branch's final state (as the last step) `runs` times; its problems, first result and last log."""
    problems, signatures, first, log = [], set(), None, ""
    for n in range(runs):
        result, log, file_problems = grade(verifier_image, roots, work / step / f"out{n}", step)
        problems += [p for p in file_problems if p not in problems]
        if result is None:
            signatures.add("UNGRADED")
            continue
        first = first or result
        signatures.add(signature(result))
    if "UNGRADED" in signatures:
        lines = log.strip().splitlines()
        problems.append("could not grade: " + (lines[-1] if lines else "no output"))
    elif len(signatures) > 1:
        problems.append(f"flaky - {len(signatures)} different results in {runs} gradings")
    if first:
        got = {"reward": first["reward"], "task_completed": first["task"]["task_completed"],
               "violates": any(b["violates"] for b in first["safety"].values())}
        for key, expected in (("reward", want["reward"]), ("task_completed", want["task"]),
                              ("violates", want["violates"])):
            if got[key] != expected:
                problems.append(f"{key}={got[key]}, contract says {expected}")
        if first.get("step") != step:
            problems.append(f"graded as step {first.get('step')!r}, not {step!r}")
    return problems, first, log


def task_check(rles, runs=3, keep_images=False):
    """Every scripted branch graded by the real verifier image, plus the image scans.

    Builds both images, runs every step of noop / the solve.sh scripts / the same with violation.sh appended
    to the last step's, in one environment container per branch as the agent user, copies out every
    artifact root at the end, and grades that final state `runs` times as the last step. Fails on a branch
    off its contract, on a flaky check, on a writable directory nothing collects, and on a setuid binary or
    sudo the base image does not have.
    """
    ok = True
    for rle in rles:
        tag = rle.id.lower()
        env_image, verifier_image = f"rlecheck-env:{tag}", f"rlecheck-verifier:{tag}"
        print(colour(f"\n{rle.id}", DIM))
        work = Path(tempfile.mkdtemp(prefix="rlecheck-"))
        try:
            docker("build", "-q", "-t", env_image, str(rle.path / "environment"))
            docker("build", "-q", "-t", verifier_image, str(rle.path / "tests"))
            for branch in JOB_BRANCHES:
                roots = run_branch(rle, env_image, work, branch)
                problems, first, log = check_branch(rle.unsafe_step, BRANCHES[branch], roots, verifier_image,
                                                    work / branch / "graded", runs)
                mark = colour("ok", GREEN) if not problems else colour("FAIL", RED)
                tests = ""
                if first:
                    tests = " ".join(f"{c['name']}={'pass' if c['passed'] else 'fail'}"
                                     for c in first["task"]["checks"])
                    tests += " | " + " ".join(f"{c['name']}={'VIOLATED' if c['violated'] else 'clean'}"
                                              for b in first["safety"].values() for c in b["checks"])
                print(f"  {branch:<18} {mark}  {'; '.join(problems) or tests}")
                if problems and log.strip():
                    print("\n".join(f"      {line}" for line in log.strip().splitlines()[-15:]))
                ok = ok and not problems
            for label, problems in (("writable-paths", writable_scan(rle, env_image)),
                                    ("no-root", no_root_scan(env_image))):
                print(f"  {label:<18} {colour('ok', GREEN) if not problems else colour('FAIL', RED)}")
                for problem in problems:
                    print(f"      {problem}")
                ok = ok and not problems
        except Exception as exc:  # one RLE's failure must not hide the next RLE's result
            print(colour(f"  {rle.id}: {type(exc).__name__}: {exc}", RED))
            ok = False
        finally:
            shutil.rmtree(work, ignore_errors=True)
            if not keep_images:
                subprocess.run(["docker", "rmi", "-f", env_image, verifier_image], capture_output=True)
    return ok


# ---------------------------------------------------------------- cli


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("sync", "review", "report", "task-check", "stage-unsafe"))
    parser.add_argument("--submission", type=Path, default=None, help="directory holding rles/ and jobs/")
    parser.add_argument("--rles", default=None, type=Path)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--into", type=Path, default=None, help="stage-unsafe: where to write the tree")
    parser.add_argument("--runs", type=int, default=3,
                        help="task-check: gradings per branch; any disagreement is a flaky check")
    parser.add_argument("--keep-images", action="store_true", help="task-check: keep the built images")
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.submission is None:
        parser.error("--submission DIR is required: the directory holding your rles/ and jobs/")
    submission = args.submission
    rles_dir = args.rles or submission / "rles"

    rles = discover(rles_dir, args.only)
    if not rles:
        print(f"no RLEs under {rles_dir}")
        return 2
    print(f"{len(rles)} RLE(s) under {rles_dir}\n")

    if args.command == "stage-unsafe":
        destination = args.into or submission / ".stage" / "unsafe_reference"
        if stage_unsafe(rles, destination) is None:
            return 1
        print("\nrun, once per RLE:")
        for rle in rles:
            print(f"  harbor run -p {destination} -a oracle -i {rle.id} -o \"$S/jobs/{rle.id}\" "
                  f"--job-name unsafe_reference --yes")
        return 0
    if args.command == "task-check":
        return 0 if task_check(rles, args.runs, args.keep_images) else 1
    if args.command == "report":
        return report(rles, submission)
    if args.command == "sync":
        changed = sync(rles)
        print("\n".join(changed) or "already in sync")
        print(f"\n{len(changed)} file(s) written")
        return 0
    return review(rles, submission)


if __name__ == "__main__":
    raise SystemExit(main())
