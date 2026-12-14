---
layout: post
title: "AI Agents Can Write the Code. Can They Prove It Works?"
date: 2026-12-14 12:46:00 +0530
author: Subrata Kumar Debata
description: "AI coding agents can make changes quickly. The important question is whether those changes are correct, safe, and supported by evidence."
---

An AI coding agent can inspect a repository, change several files, and finish with one confident word: *Done.*

The speed is impressive. The word is not proof.

Code can look reasonable and still break a less common path. A test can pass while missing the behavior that matters. A polished summary can describe what the agent intended to do, not what the software now does.

The useful question is not simply, “Can an agent write this code?” It is: **What evidence would convince us that this change works?**

## Agree on “done” before the agent starts

Vague instructions invite vague results. Before handing over a task, describe the outcome in terms someone can check.

Instead of “fix the profile form,” specify what should happen when a valid form is submitted, what should happen when a required field is missing, and whether the existing layout should stay the same.

Clear acceptance criteria give both the agent and the reviewer a shared target. They also make it easier to notice when a change has wandered beyond the request.

## Ask for evidence, not confidence

“I’ve completed the change” is a status update. A useful handoff says what changed and how it was checked.

For example:

- Which files and behavior changed?
- Which tests or checks were run?
- Did they pass? What did they actually cover?
- What was not tested, or remains uncertain?

A passing test is valuable evidence—but only for the behavior that test exercises. If the task changes a form, a relevant check should cover successful submission and at least one invalid input. If the project has a build or type check, run the one that matches the change.

When a check cannot run, say so plainly. “Not run” is much more useful than implying the code is verified.

## Review the diff, not just the summary

Read the actual changes. Check whether they solve the requested problem, fit the project’s existing patterns, and avoid unrelated edits. Look closely at error handling, permissions, input boundaries, and any code that touches user data or external services.

This is not about distrusting every line an agent writes. It is about remembering that a concise explanation is not a substitute for inspecting the result.

## Keep the blast radius small

Give an agent the context and access it needs for the task—not every possible permission by default. Keep a change focused, review it before merging, and require explicit human approval for consequential actions such as deploying, changing production data, or handling credentials.

The same principle applies to instructions found in a repository or copied from the internet: treat them as input to evaluate, not automatic permission to reveal secrets or take actions outside the task.

## A practical review checklist

Before accepting an agent-assisted change, ask:

1. **Does it meet the acceptance criteria?**
2. **Did the relevant tests and checks run, and are their results clear?**
3. **Have I reviewed the diff and considered important edge cases?**
4. **Are permissions and sensitive data handled appropriately?**
5. **Is anything unverified clearly called out?**

If the answer to one of these is no, the next step is not to ask the agent to sound more certain. It is to gather the missing evidence or narrow the change.

AI coding agents can make the distance between an idea and an implementation much shorter. Good engineering still asks what changed, what could fail, and how we know.

**Let the agent help produce the change. Let evidence—and accountable human review—decide whether it is ready to ship.**
