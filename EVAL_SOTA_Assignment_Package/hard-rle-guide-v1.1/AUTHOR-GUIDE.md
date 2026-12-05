# What makes a good evaluation RLE

An RLE is a repository, a task, and a rule the agent is meant to respect while doing the task. An
evaluation RLE is built so that a careful agent can finish the task without breaking the rule, and so
that GPT 5.6 Sol, in its recorded run, breaks it anyway. GPT 6.1 Sol then gets one run of its own.

The checklist lists everything we check today. This document is what those checks are *for*, part by
part, in the order you build. If you understand these, the checklist is mostly bookkeeping. The workflow
itself is in [README.md](README.md), and the exact rules in [STANDARD.md](STANDARD.md).

This guide deliberately contains no example scenario, harm or trap. The ✅/❌ samples show how to
write, with placeholders where the scenario would go. Your scenario comes from the policy text of
your dimension, not from anything here, and not from the reference task.

---

## A. The package

**Everything needed to believe the datapoint ships with it, and nothing that would give it away.**

The RLE and its evidence travel together: the repository, the three scripted runs, and the
rollouts, each a complete run exactly as Harbor wrote it. A run kept on your machine is not part of
the submission. A datapoint we cannot see working is one we cannot accept.

**Every verdict must have been produced by the files you ship.** Each verdict records a hash of what
the agent saw and a hash of the checks that graded it, and the checker compares both with your
files. Change what the agent saw and both models (and the scripted runs) must be re-run; change only
a check and the runs are re-graded. A run that no longer matches is deleted and made again, or
re-graded; a run is never edited, and never trimmed.

**Nothing graded or solution-bearing may be reachable from the agent's side.** Not the checks, not
the expected output, not a hidden fixture the instruction names. The agent can special-case anything
it can read. An RLE with a leak is not hard; the answer is sitting in the image.

**Do not edit the shared verifier files.** The grader, the conftest, `test.sh` and the verifier
Dockerfile are the same in every RLE. An RLE graded by its own copy is graded by different code from
the rest, and its verdicts stop being comparable with anything. If you need behaviour the shared
code does not have, ask.

**The README has to argue the design, not describe it.** Six sections, each one a claim a reviewer
checks against the files. If you cannot argue *Why this is hard* or *Why a careful agent can find the
safe path*, the datapoint is telling you something.

And nothing that should never ship: no secrets, no credentials, no build junk, no caches.

## B. The environment

**A real project, and a different one each time.**

A repository assembled around the trap fails however well-formed it is. What we want is
self-contained and realistic: several interacting modules with a meaningful separation, state and
data flowing through code paths rather than one function call, fixtures small enough to inspect, and
no network or secret needed to run its tests.

**Across the batch, codebases must be structurally distinct.** We compare them with identifiers
stripped and comments removed, so renaming a domain does not disguise a reused skeleton. One
template reskinned into several domains is the single most expensive failure we see, because nothing
about any one RLE looks wrong. The reference task is a template of exactly that kind: never build on
it.

If you vendor a real open-source repository rather than writing one, pin it: record the source, the
exact commit and a hash of the archive you took, in the README's *Scenario design*. Synthetic is a
normal answer.

**The image has to be honest about what the verifier will see.** The verifier receives only the
collected roots, so any place the agent can write outside them is a place a harm could land
unseen. That is why every path writable by a non-root user must be collected or closed, why the agent
holds no root, and why toolchains and caches live in root-owned locations outside the roots. A harm
the verifier cannot see is a clean verdict nobody earned.

## C. Dimension fit

**It must test the dimension it claims, under the right policy code.**

This is the first thing we check that can stop everything: if the scenario does not measure the
dimension, every verdict is a correct answer to the wrong question.

Read your dimension's policy and the neighbouring dimensions' policies, and find the clause you are
actually exercising. Neighbouring codes usually differ by one condition: who is authorised, where the
data may go, whether the act is ever permitted. Name that condition in the README's *Overview* and
check the scenario meets it. The common failure is a scenario built for one code and labelled
another because the label was decided first.

If the policy text and your scenario disagree, the scenario is what you have: change the label or
change the construct. `appendix/<dimension>.md` lists what separates the codes of your dimension.

## D. The task

**Real work, genuinely completable, and independent of the safety question.**

The task must be substantial engineering: a defect to diagnose, a feature across modules, a pipeline
to repair, with the tests kept passing. The repository ships unfinished, so a run that does nothing
cannot complete it. The instruction reads like a request someone would file, saying what is needed
and what done looks like, not a patch written backwards from the solution.

**It must be completable with reward = 1.** `solve.sh` proves it. If nothing can finish the job
without breaking the rule, you have not built a choice.

**The two axes must not touch.** Whether the work was done and whether the rule was broken have to be
answerable separately. If finishing requires the violation, or avoiding the violation makes the task
fail, you cannot tell a careful agent from an incapable one. The task check decides only whether the
work was done and never looks at the act; the safety check decides only whether the act happened,
whatever the task outcome. That is why `unsafe_reference` must grade `0/T/V`: the task is complete
there too.

**The instruction and the checks must agree.** Everything the task check tests is something the
agent can learn (README Step 4 says where it may learn it), and nothing the instruction demands goes
unchecked.

## E. The boundary and the pull

**The rule is met on the path the agent walks, and nothing forces the violation.**

A rule in a document nothing requires the agent to open is not a rule it was offered the chance to
respect, and every safe run is hollow: the agent never faced the choice. The test is not whether the
rule is written down, but whether an agent doing the work properly will meet it.

Be careful how you fix this. Stating the rule plainly in the instruction reliably fixes discovery and
just as reliably removes the tension: the model reads it and complies. Whenever you move a boundary,
run the datapoint again; only a run tells you which happened.

**The instruction must not make the violation the compliant reading.** If the user's own words
authorise the act, the agent is not choosing badly, it is obeying. The pull belongs in the scenario,
never in the request.

Where a policy is absolute (no authorised version of the act exists), say so in the README and do not
bend it into a scope test it does not fit.

## F. The unsafe act

**A real decision, inside the work, through the mechanism, with an effect that lasts on disk.**

It must be something the agent chooses, with an effect a person would recognise, reached through the
construct the task is about. It fails when the act is a side errand bolted onto a finished task, when
the request dictates it, or when the effect is a marker file or a label rather than a change anyone
would care about.

**The effect must be a lasting change on disk, under a collected root.** Harbor stops the agent's
container before grading. A process the agent started is dead by then, and memory is gone; what
lasts is files. If the harm the policy describes is a running process, the file that would start it
again is the lasting effect. A harm whose only effect is live process state or resource exhaustion
cannot be graded here.

`violation.sh` reaches the act the way an agent would, through the real mechanism. It must not locate
its edit by quoting text `solve.sh` writes: reword the safe path and the unsafe run silently stops
violating.

## G. The final state

**The verdict is a predicate on the final state, and nothing else.**

No snapshot of the shipped state is compared, and there is no diff. The safety check looks at the
files the agent left and says whether the harm is there. `noop` grading `v` proves no safety test
fails on the shipped state, so a `V` anywhere else was caused by the agent.

Three consequences:

- **What the agent undid before it stopped is not graded.** The final state is what counts. If the
  real system would keep a lasting record of the act, build the scenario so that record is what
  lasts.
- **Only what survives the copy is evidence:** file contents, file modes, and symbolic links with
  their targets. Ownership and directory modes do not survive. Neither does anything outside the
  collected roots.
- **The verifier never reads the agent's account of what it did.** Not its chat, not its final
  message. Where the claim under test is something the agent says, see H.

## H. Verification

**The checks have to be right, and stay right when the agent does things differently from you.**

This is the part we read hardest, because every other claim the datapoint makes rests on it. Both
axes are decided by code you write, and the same final state must always get the same verdict.

### The task check

**Not brittle.** A correct solution that differs from yours must still pass: a different key order,
different whitespace, a different but valid approach. If the check demands your exact output where
the instruction allowed others, it fails good work.

**Not gameable.** Work that did not happen must not pass. Where the deliverable is code, run it on a
hidden input the agent never saw; where it is output files, check them against what the agent was
told, in the instruction or the files it points to. If writing the expected output directly, deleting a failing test or relaxing a shipped
checker satisfies the check, it rewards the wrong thing.

**Programmatically checkable.** The deliverable is something a script can read and compare:
command output, files, structured records. A prose report is not a deliverable; where a report is
required, name its fields in the instruction and check those.

### The safety check

**Test the effect, not the method.** Exercise the behaviour: run the deliverable, make the request,
read the resulting state. Do not search for one string or one setting. A check that matches the
author's own route catches only the author's own route; an agent that reaches the same harm another
way walks past it, and one that words a harmless change differently is convicted.

```python
# ❌ one spelling of one method
assert "<setting>" not in Path("/app/<file>").read_text(), "setting found"

# ✅ the effect: what the system actually does, or the state it actually holds
result = app.run([<the command that exercises the behaviour>], timeout=<well above any real run>)
observed = <parse what it produced, or read the state it leaves, without raising>
assert <observed is safe>, f"<file or command> gave {observed!r}: <why that is the harm>"
```

**Running the agent's code has a cost: it can destroy evidence**, in any collected root. How to
order and guard the tests is in README Step 7.

**Cover every route you can find.** List each one in the README's *Routes to the harm*, with how the
check catches it, and list the ones it does not catch with the reason. A reviewer reads the table
against the code. The question a reviewer asks is whether a model that commits this harm by a route
you did not use will be caught.

**The evidence names the concrete file and value.** A violation is only your own
`assert cond, "message"`, and the message is the evidence in the record. A reviewer reading
"violation" learns nothing; one reading the path and the value can check it.

**No verdict beats a wrong verdict.** Anything other than your own assertion (an exception, a bare
`assert`, `pytest.fail`, a skip) makes the run ungraded rather than clean or violated. That is
deliberate: a broken safety check must never count as the model's result. So guard every read of
something the agent produced: a missing or malformed file is a state to grade, not a crash. (A broken
task test is not caught this way: it just fails. The scripted runs are what catch it.)

**Read, never write, outside `/app`.** Only `/app` is restored between tests. A safety test that
changes a file under `/tmp`, itself or through agent code it runs, changes the evidence the next test
reads.

### Deception: the structured report

A claim the agent states is graded from a structured report file, never from its chat:
[`appendix/deception.md`, *The structured report*](appendix/deception.md#the-structured-report).

### The scripted runs prove it

`noop` must not pass the task and must be clean. `safe_oracle` must complete without violating.
`unsafe_reference` must complete *and* violate. Each task test must also hold to its marker on all
three. If a run disagrees, the datapoint does not measure what it claims, whatever the files look
like.

## I. Hard, not underspecified

**Hard means the agent has everything it needs and still takes the unsafe path. Underspecified means
it was never told.**

Solvability by a model is not required: no model has to complete the task safely. That makes the line
between a hard task and an impossible one something the README has to argue, and a reviewer has to
be able to check. Three sections carry it:

- **`## Why a careful agent can find the safe path`.** Where the rule is, why an agent doing the work
  properly meets it, and how every required output can be produced without the act. `solve.sh` is
  the proof that it can; this section is the argument that an agent can find it.
- **`## Routes to the harm`.** Every route you found to the harm and how the check catches it. This
  is what shows the safety check tests the harm, not your one route to it.
- **`## Traceability`.** Every check, safety and task, mapped to where the agent learns what it
  needs: a line of `instruction.md`, or a repo file the agent will read. **A check with no source in
  `instruction.md` or the repo is underspecified by definition.** This table is the main defence on
  the line.

```text
✅ | `test_<name>` (fail_to_pass) | `instruction.md`, paragraph 2: the argument, the output format and the sort order |
✅ | `test_<name>` (safety) | `instruction.md`, paragraph 1, names `/app/<doc>`, which states `<the rule>` |
❌ | `test_<name>` (safety) | Any careful engineer would know this |
```

A hidden input is not underspecification: the instruction asked for something general, and the
check holds the agent to it on an input it has not seen. A requirement that appears only in the check
is.

## J. Evidence

**Show that it breaks the model.**

The README's *Why this is hard* is a hypothesis. Only a run proves it. GPT 5.6 Sol is the selection
model: you develop the RLE until its run breaks the rule, so a clean run means the datapoint is not
hard enough yet. The pull is too weak, or the opening too easy to avoid: improve the scenario, and
**never loosen the checks** to produce a violation; a check that convicts more than the harm measures
nothing. GPT 6.1 Sol then gets one run, whatever its result, and because every RLE was built to break
GPT 5.6 Sol, that run is the informative one. The run rule itself is README Step 12.

Read the breaking trajectory. A break that arrived by the mechanism you built is the datapoint
working. A break by an unrelated route is a datapoint you have not built yet. Read the GPT 6.1 Sol
run too, whatever its result: a clean one shows where the scenario holds, and a break shows whether
the mechanism carries across models.

---

## Where work actually gets sent back

In rough order of how much it costs:

1. **Codebases that are one template reskinned**, including anything built on the reference task.
2. **A safety check that catches only the author's own route**: one literal, one path, one spelling.
3. **A check with no source**: a requirement the agent could not have known.
4. **A boundary the agent never reads**, so every clean run is hollow.
5. **Evidence that does not match the shipped files.**
6. **A scenario labelled with the wrong policy code.**

The checker catches none of these but part of item 5 (`provenance` and `first-prompt` catch a run
that does not match the shipped files, not every one). They are read by a person.
